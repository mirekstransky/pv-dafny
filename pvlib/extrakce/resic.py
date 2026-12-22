"""Řešič Z3 (je součástí Dafny) hledá vstupy, které náhoda netrefí.

Model se projde podél jednoho skutečného vstupu (vzoru), ale s neznámými čísly
místo zadaných. Vznikne soustava podmínek a řešič se zeptá: existuje platný
vstup, při kterém se tahle větev vykoná, obě strany porovnání se rovnají,
zaokrouhluje se přesně polovina, nebo celé číslo přeteče?

  - Když vstup najde, spustí se na něm starý kód i model jako na každém jiném;
    řešiči se tedy nevěří, jen napovídá.
  - Když dokáže, že takový vstup neexistuje, zapíše se to do poznámek. Důkaz
    platí jen tehdy, když se cestou nic nemuselo zafixovat podle vzoru.

Rozpočet je v krocích řešiče, ne v čase, aby vyšlo pokaždé totéž.
"""
from __future__ import annotations

import itertools
import math
import os
import re
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

from .. import Chyba
from . import vyrazy as V
from .aritmetika import Selhani, celedel
from .vypocet import DataChyba, _malicke
from .vykladac import Funkce, Rozsah, Smycka, Stav
from .vyrazy import CELE, NECELE

KROKU = 400_000                 # rozpočet řešiče na jednu otázku
NEVI = 40                       # po tolika otázkách bez odpovědi se už neptá
UZLU = 6_000                    # větší výpočet se řešiči nezadává
_JMENO = re.compile(r"\b[tvx]\d+\b")


def najdi_z3() -> str:
    """Z3 přibalený k Dafny; jiný jde zadat proměnnou PV_Z3."""
    if os.environ.get("PV_Z3"): return os.environ["PV_Z3"]
    dafny = shutil.which("dafny")
    if dafny:
        for slozka in (Path(dafny).resolve().parent, *Path(dafny).resolve().parents[1:3]):
            for vzor in ("z3/bin/z3-4.12.1*", "**/z3/bin/z3-4.12.1*") if slozka.name.startswith(("dafny", ".dafny")) else ("z3/bin/z3-4.12.1*",):
                nalez = sorted(p for p in slozka.glob(vzor) if p.is_file())
                if nalez: return str(nalez[0])
    raise Chyba("Nenašel jsem řešič Z3 4.12.1. Je součástí Dafny (složka z3/bin vedle programu dafny).\n"
                "  Když je jinde, zadej jeho cestu do proměnné prostředí PV_Z3.")


KROK_SMYCKY = 1000              # od tohohle čísla výš jsou neznámé pořadím kroku smyčky, ne vstupem
TEXTU_SPLNI = 8                 # pro kolik kombinací textů se hledá vstup, který podmínku splní
TEXTU_DUKAZ = 200               # nejvíc různých textů, pro které se důkaz zkouší


def vsude(e):
    """Výraz a všechno, z čeho se počítá, i přes pojmenované hodnoty."""
    fronta, videno = [e], set()
    while fronta:
        x = fronta.pop()
        if x.id in videno: continue
        videno.add(x.id)
        yield x
        if x.op == "def": fronta.append(x.a[0].vyraz)
        fronta += V.deti(x)


class Vynech(Exception):
    """Na téhle větvi vzor hodnotu nemá (třeba dělení nulou, kterému se kód vyhne)."""


class Nezvladnu(Exception):
    pass


class T:
    """Neznámá hodnota: jméno v zadání řešiče a hodnota, kterou má pro vzor (None = pro vzor se nespočítá)."""
    __slots__ = ("s", "druh", "h")

    def __init__(self, s, druh, h): self.s, self.druh, self.h = s, druh, h


def _lit(h, druh) -> str:
    if druh == "Bool": return "true" if h else "false"
    if druh == "Int": return str(h) if h >= 0 else f"(- {-h})"
    h = Fraction(h)
    t = f"{abs(h).numerator}.0" if h.denominator == 1 else f"(/ {abs(h).numerator}.0 {h.denominator}.0)"
    return t if h >= 0 else f"(- {t})"


def _spolu(*casti) -> str:
    casti = [c for c in casti if c != "true"]
    if "false" in casti: return "false"
    return "true" if not casti else casti[0] if len(casti) == 1 else f"(and {' '.join(casti)})"


def _aspon(casti) -> str:
    casti = list(dict.fromkeys(c for c in casti if c != "false"))
    if "true" in casti: return "true"
    return "false" if not casti else casti[0] if len(casti) == 1 else f"(or {' '.join(casti)})"


class Beh:
    """Jeden průchod modelem podél vzoru. Pamatuje si, kde a za jaké podmínky se co vyhodnotilo."""

    def __init__(self, model, zlomky, vstup: list[str], jen=None):
        self.model, self.zlomky, self.vstup = model, zlomky._jmenny, vstup
        self.radky: dict[str, tuple[str, str, tuple]] = {}       # jméno → (druh, výraz, na čem závisí)
        self.nutne: list[str] = []                               # co se zafixovalo podle vzoru
        self.uplne = True
        self.cesta: tuple = ()
        self.volby: dict[str, list[str]] = {}                    # odkud všude se hodnota čte
        self.vyskyty: dict = {}
        self.pamet: dict = {}
        self.vlastnik = {id(f.rozsah): f for f in model.funkce}
        self.vstupy = []
        ctx: dict = {}
        self.hodnoty_vstupu = {}
        for i, ((n, t), h) in enumerate(zip(model.vstupy, vstup)):
            if t == "string": self.hodnoty_vstupu[n] = h; continue
            if t == "bool": self.hodnoty_vstupu[n] = T(f"x{i}", "Bool", h == "true")
            elif t in CELE: self.hodnoty_vstupu[n] = T(f"x{i}", "Int", int(h))
            elif t in NECELE: self.hodnoty_vstupu[n] = self._novy("Real", f"(/ (to_real x{i}) 100.0)", Fraction(h))
            else: raise Nezvladnu(t)
            self.vstupy.append((i, n, t, h))
        self.odmitnuti = []
        if jen is not None:                                      # stačí podmínky (musí platit všechny), zbytek výpočtu ne
            self.podminka = self._soucasne(jen, ctx)
            return
        for u in model.odmitnuti:
            c = self.bool_(self.h(u.podm, ctx))
            self.odmitnuti.append(c)
            self.cesta = (*self.cesta, self._ne(c))           # další podmínka se zkouší, jen když předchozí neplatí
        self.vysledky = [self.h(e, ctx) for e, _ in model.vysledky]

    def _soucasne(self, podminky: list, ctx: dict) -> str:
        """Podmínky, které platí najednou. Tu, kterou řešiči zapsat nejde, vynechá: nedosažitelnost se tím dokazuje jen hůř."""
        smycky = {id(x.a[0]): x.a[0] for p in podminky for x in vsude(p) if x.op == "prom"}
        for i, q in enumerate(sorted(smycky.values(), key=lambda q: q.poradi)):       # pořadí kroku smyčky je další neznámá
            krok = ctx[id(q)] = T(f"x{KROK_SMYCKY + i}", "Int", 0)
            self.vstupy.append((KROK_SMYCKY + i, krok.s, "int", "0"))
            konec = q.konec.a[1] if q.konec is not None and q.konec.op == "mez" else q.konec          # mez(od, x) = větší z nich
            for mez, vztah in ((q.od, "<="), (konec, ">")):
                if mez is not None and (m := self._zkus(mez, ctx)) is not None: self.nutne.append(f"({vztah} {self.s(m, 'Int')} {krok.s})")
        casti = [self._zkus(p, ctx) for p in podminky]
        return _spolu(*(self.s(c) for c in casti if c is not None))

    def _zkus(self, e, ctx):
        """Hodnota, nebo None, když ji řešiči nejde zapsat úplně přesně."""
        nutne, self.uplne = len(self.nutne), True
        try: h = self.h(e, ctx)
        except (Nezvladnu, Vynech, RecursionError, TypeError, KeyError, AttributeError, IndexError, ValueError): h = None
        if self.uplne and h is not None: return h
        del self.nutne[nutne:]
        self.pamet.clear()
        self.uplne = True
        return None

    # -- stavební kameny ---------------------------------------------------------------

    def _novy(self, druh, vyraz, h) -> T:
        if len(self.radky) >= UZLU: raise Nezvladnu("moc velký výpočet")
        jm = f"t{len(self.radky)}"
        self.radky[jm] = (druh, vyraz, tuple(_JMENO.findall(vyraz)))
        return T(jm, druh, h)

    def s(self, x, druh=None) -> str:
        """Zápis hodnoty pro řešič."""
        if isinstance(x, T): return f"(to_real {x.s})" if druh == "Real" and x.druh == "Int" else x.s
        if isinstance(x, bool): return _lit(x, "Bool")
        if isinstance(x, int) and druh != "Real": return _lit(x, "Int")
        if isinstance(x, (int, Fraction)): return _lit(x, "Real")
        raise Nezvladnu(f"hodnota {type(x).__name__}")

    @staticmethod
    def k(x):
        """Hodnota pro vzor."""
        if not isinstance(x, T): return x
        if x.h is None: raise Vynech()
        return x.h

    def bool_(self, x) -> str: return self.s(x)

    @staticmethod
    def _ne(c: str) -> str: return "false" if c == "true" else "true" if c == "false" else f"(not {c})"

    def pevne(self, x):
        """Zafixuje neznámou na hodnotu, jakou má pro vzor."""
        if not isinstance(x, T): return x
        h = self.k(x)
        self.uplne = False
        cesta = _spolu(*self.cesta)
        rovno = x.s if h is True else f"(not {x.s})" if h is False else f"(= {x.s} {_lit(h, x.druh)})"
        self.nutne.append(rovno if cesta == "true" else f"(=> {cesta} {rovno})")
        return h

    def nutno(self, podm: str):
        """Bez téhle podmínky by výpočet skončil chybou; takový vstup se nehledá."""
        cesta = _spolu(*self.cesta)
        self.nutne.append(podm if cesta == "true" else f"(=> {cesta} {podm})")

    def _spocti(self, f, *a):
        """Hodnota pro vzor, nebo None, když pro něj vyjít nemůže."""
        try: return f(*[self.k(x) for x in a])
        except (Vynech, Selhani, ZeroDivisionError): return None

    def _vyskyt(self, druh, e, *co): self.vyskyty.setdefault((druh, e), []).append((_spolu(*self.cesta), *co))

    # -- paměť s podmínkou, za které se hodnota čte ----------------------------------------

    def _klic(self, rozsah, ctx) -> tuple:
        ven = []
        while rozsah is not None:
            if rozsah.smycka is not None: ven.append(ctx[id(rozsah.smycka)])
            f = self.vlastnik.get(id(rozsah))
            if f is not None: ven.append(ctx[id(f)][0])
            rozsah = rozsah.rodic
        return tuple(ven)

    def _jednou(self, klic, vypocti):
        zaznam = self.pamet.get(klic)
        if zaznam is None:
            ted = _spolu(*self.cesta)
            if ted == "true": volba = None
            else:
                volba = f"v{len(self.volby)}"
                self.volby[volba] = [ted]
            zaznam = self.pamet[klic] = [volba, None, False]
            puvodni, self.cesta = self.cesta, (volba,) if volba else ()
            try: zaznam[1] = vypocti()
            except Vynech:
                del self.pamet[klic]
                raise
            finally: self.cesta = puvodni
            zaznam[2] = True
        else:
            if not zaznam[2]: raise Nezvladnu("hodnota závisí sama na sobě")
            if zaznam[0]: self.volby[zaznam[0]].append(_spolu(*self.cesta))
        return zaznam[1]

    # -- výrazy ---------------------------------------------------------------------------

    def h(self, e, ctx):
        o, a, t = e.op, e.a, e.t
        f = getattr(self, "_o_" + o, None)
        if f is not None: return f(e, a, t, ctx)
        if o in ("+", "-", "*", "/", "%"): return self._pocty(e, self.h(a[0], ctx), self.h(a[1], ctx))
        raise Nezvladnu(o)

    def _o_konst(self, e, a, t, ctx): return a[0]
    def _o_vstup(self, e, a, t, ctx): return self.hodnoty_vstupu[a[0]]
    def _o_par(self, e, a, t, ctx): return ctx[id(a[0])][1][a[1]]
    def _o_prom(self, e, a, t, ctx): return ctx[id(a[0])]
    def _o_text(self, e, a, t, ctx): return "?"
    def _o_stary(self, e, a, t, ctx): return None

    def _o_def(self, e, a, t, ctx):
        d = a[0]
        return self._jednou((id(d), self._klic(d.rozsah, ctx)), lambda: self.h(d.vyraz, ctx))

    def _pocty(self, e, x, y):
        o, t = e.op, e.t
        if t in ("double", "float"): self.uplne = False          # double počítá nepřesně, důkaz s přesnými čísly by neplatil
        if not isinstance(x, T) and not isinstance(y, T):
            try: return self._cisla(o, x, y, t)
            except (Selhani, ZeroDivisionError): raise Vynech() from None
        druh = "Int" if t in CELE else "Real"
        sx, sy = self.s(x, druh), self.s(y, druh)
        if o in "/%": self.nutno(f"(not (= {sy} {_lit(0, druh)}))")
        if druh == "Int" and o in "/%":
            podil = f"(ite (>= {sx} 0) (div {sx} {sy}) (- (div (- {sx}) {sy})))"
            vyraz = podil if o == "/" else f"(- {sx} (* {sy} {podil}))"
        elif o == "%":
            q = self._novy("Real", f"(/ {sx} {sy})", None).s
            vyraz = f"(- {sx} (* {sy} (to_real (ite (>= {q} 0.0) (to_int {q}) (- (to_int (- {q})))))))"
        else: vyraz = f"({o} {sx} {sy})"
        ven = self._novy(druh, vyraz, self._spocti(lambda p, q: self._cisla(o, p, q, t), x, y))
        if druh == "Int" and o in "+-*" and not _malicke(e): self._vyskyt("preteceni", e, ven, t)
        return ven

    @staticmethod
    def _cisla(o, x, y, t):
        if t in CELE:
            if o == "/": return celedel(x, y)
            if o == "%": return x - y * celedel(x, y)
        elif o in "/%":
            if y == 0: raise Selhani("dělení nulou")
            p = Fraction(x) / y
            return p if o == "/" else x - y * int(p)
        return x + y if o == "+" else x - y if o == "-" else x * y

    def _o_neg(self, e, a, t, ctx):
        x = self.h(a[0], ctx)
        if not isinstance(x, T): return -x
        ven = self._novy(x.druh, f"(- {x.s})", None if x.h is None else -x.h)
        if x.druh == "Int": self._vyskyt("preteceni", e, ven, t)
        return ven

    def _o_cmp(self, e, a, t, ctx):
        op, x, y = a[0], self.h(a[1], ctx), self.h(a[2], ctx)
        cisla = a[1].t in V.CISLA and a[2].t in V.CISLA
        plati = {"<": lambda p, q: p < q, "<=": lambda p, q: p <= q, ">": lambda p, q: p > q, ">=": lambda p, q: p >= q,
                 "==": lambda p, q: p == q, "!=": lambda p, q: p != q}[op]
        if not isinstance(x, T) and not isinstance(y, T):
            if cisla: self._vyskyt("rovnost", e, "true" if x == y else "false")
            return plati(x, y)
        if x is None or y is None: return op == "!="          # číslo se nikdy nerovná ničemu
        druh = "Bool" if (x if isinstance(x, T) else y).druh == "Bool" else "Real" if a[1].t in NECELE or a[2].t in NECELE else "Int"
        sx, sy = self.s(x, druh), self.s(y, druh)
        if cisla: self._vyskyt("rovnost", e, f"(= {sx} {sy})")
        vyraz = f"(= {sx} {sy})" if op == "==" else f"(not (= {sx} {sy}))" if op == "!=" else f"({op} {sx} {sy})"
        return self._novy("Bool", vyraz, self._spocti(plati, x, y))

    def _o_ne(self, e, a, t, ctx):
        x = self.h(a[0], ctx)
        return self._novy("Bool", f"(not {x.s})", None if x.h is None else not x.h) if isinstance(x, T) else not x

    def _spojka(self, e, ctx, je_a):
        """`a` / `nebo` se vyhodnocuje zleva a zbytek se vynechá, když je už rozhodnuto."""
        puvodni, casti = self.cesta, []
        try:
            for y in e.a:
                x = self.h(y, ctx)
                if not isinstance(x, T):
                    if x != je_a: casti.append(x); break
                    continue
                casti.append(x)
                self.cesta = (*self.cesta, x.s if je_a else f"(not {x.s})")
        except Vynech:                         # vzor sem nedošel, protože rozhodla dřívější podmínka
            if not casti: raise
            self.cesta = puvodni
            self.uplne = False
            self.nutno(self._ne(_spolu(*(x.s for x in casti))) if je_a else _aspon(x.s for x in casti))
            return not je_a
        finally: self.cesta = puvodni
        if not casti: return je_a
        if len(casti) == 1: return casti[0]
        spolu = "and" if je_a else "or"
        hodnoty = [x.h if isinstance(x, T) else x for x in casti]
        h = (not je_a) if (not je_a) in hodnoty else None if None in hodnoty else je_a
        return self._novy("Bool", f"({spolu} {' '.join(self.s(x) for x in casti)})", h)

    def _o_a(self, e, a, t, ctx): return self._spojka(e, ctx, True)
    def _o_nebo(self, e, a, t, ctx): return self._spojka(e, ctx, False)

    def _o_kdyz(self, e, a, t, ctx):
        c = self.h(a[0], ctx)
        self._vyskyt("vetev", a[0], c)
        if not isinstance(c, T): return self.h(a[1] if c else a[2], ctx)
        puvodni, vetve = self.cesta, []
        for y, podm in ((a[1], c.s), (a[2], f"(not {c.s})")):
            self.cesta = (*puvodni, podm)
            try: vetve.append(self.h(y, ctx))
            except Vynech: vetve.append(Vynech)
            finally: self.cesta = puvodni
        x, y = vetve
        if x is Vynech and y is Vynech: raise Vynech()
        if x is Vynech or y is Vynech:         # větev, kterou vzor nejde a spočítat ji neumím, se zakáže
            self.uplne = False
            self.nutno(f"(not {c.s})" if x is Vynech else c.s)
            return y if x is Vynech else x
        return self._ite(c, x, y)

    def _ite(self, c, x, y):
        if x is y: return x
        if isinstance(x, list) and isinstance(y, list) and len(x) == len(y): return [self._ite(c, p, q) for p, q in zip(x, y)]
        if any(z is None or isinstance(z, (str, list, dict)) for z in (x, y)):
            return x if x == y and not isinstance(x, (list, dict)) else (x if self.pevne(c) else y)
        if not isinstance(x, T) and not isinstance(y, T) and type(x) is type(y) and x == y: return x
        druhy = {z.druh if isinstance(z, T) else "Bool" if isinstance(z, bool) else "Int" if isinstance(z, int) else "Real" for z in (x, y)}
        druh = druhy.pop() if len(druhy) == 1 else "Real"
        vybrana = None if c.h is None else x if c.h else y
        return self._novy(druh, f"(ite {c.s} {self.s(x, druh)} {self.s(y, druh)})", vybrana.h if isinstance(vybrana, T) else vybrana)

    def _na_cele(self, x):
        """Useknutí k nule."""
        if not isinstance(x, T): return int(x)
        if x.druh == "Int": return x
        return self._novy("Int", f"(ite (>= {x.s} 0.0) (to_int {x.s}) (- (to_int (- {x.s}))))", None if x.h is None else int(x.h))

    def _o_prevod(self, e, a, t, ctx):
        x = self.h(a[0], ctx)
        if t not in CELE: return self._novy("Real", f"(to_real {x.s})", None if x.h is None else Fraction(x.h)) if isinstance(x, T) and x.druh == "Int" \
            else x if isinstance(x, T) else Fraction(x)
        ven = self._na_cele(x)
        if isinstance(ven, T): self._vyskyt("preteceni", e, ven, t)
        return ven

    def _o_zaokr(self, e, a, t, ctx):
        x, mist, rezim = self.h(a[0], ctx), a[1], a[2]
        spocti = lambda z: self.zlomky["zaokr"](Fraction(z), mist, rezim, t)
        if not isinstance(x, T): return spocti(x)
        y = self._novy("Real", f"(* {self.s(x, 'Real')} {_lit(10 ** mist, 'Real')})", None if x.h is None else x.h * 10 ** mist)
        d = self._novy("Int", f"(to_int {y.s})", None)
        if rezim in ("kSude", "odNuly"): self._vyskyt("pulka", e, f"(and (= (- {y.s} (to_real {d.s})) 0.5) (= (mod (ite (>= {y.s} 0.0) {d.s} (+ {d.s} 1)) 2) 0))")
        c = {"dolu": d.s, "nahoru": f"(- (to_int (- {y.s})))", "kNule": f"(ite (>= {y.s} 0.0) {d.s} (- (to_int (- {y.s}))))",
             "odNuly": f"(ite (>= {y.s} 0.0) (to_int (+ {y.s} 0.5)) (- (to_int (+ (- {y.s}) 0.5))))",
             "kSude": f"(let ((r (- {y.s} (to_real {d.s})))) (ite (< r 0.5) {d.s} (ite (> r 0.5) (+ {d.s} 1) (+ {d.s} (mod {d.s} 2)))))"}[rezim]
        return self._novy("Real", f"(/ (to_real {c}) {_lit(10 ** mist, 'Real')})" if mist else f"(to_real {c})", self._spocti(spocti, x))

    def _o_fce(self, e, a, t, ctx):
        n, arg = a[0], [self.h(x, ctx) for x in a[1:]]
        if n in ("min", "max") and any(isinstance(x, T) for x in arg):
            druh = "Int" if t in CELE else "Real"
            x, y = (self.s(z, druh) for z in arg)
            return self._novy(druh, f"(ite ({'<=' if n == 'min' else '>='} {x} {y}) {x} {y})", self._spocti(min if n == "min" else max, *arg))
        if n in ("abs", "sgn") and isinstance(arg[0], T):
            x, nula = arg[0], _lit(0, arg[0].druh)
            if n == "abs": return self._novy(x.druh, f"(ite (>= {x.s} {nula}) {x.s} (- {x.s}))", None if x.h is None else abs(x.h))
            return self._novy("Int", f"(ite (> {x.s} {nula}) 1 (ite (< {x.s} {nula}) (- 1) 0))", None if x.h is None else (x.h > 0) - (x.h < 0))
        if n == "mocnina" and isinstance(arg[0], T) and not isinstance(arg[1], T) and Fraction(arg[1]).denominator == 1 and 0 <= arg[1] <= 40:
            return self._mocnina(arg[0], int(arg[1]))
        if n == "dniVMesici" and any(isinstance(x, T) for x in arg):
            r, m = (self.s(x, "Int") for x in arg)
            self.nutno(f"(and (<= 1 {m} 12) (<= 1 {r} 9999))")
            return self._novy("Int", f"(ite (= {m} 2) (ite (and (= (mod {r} 4) 0) (or (not (= (mod {r} 100) 0)) (= (mod {r} 400) 0))) 29 28) (ite (or (= {m} 4) (= {m} 6) (= {m} 9) (= {m} 11)) 30 31))",
                              self._spocti(self.zlomky["dniVMesici"], *arg))
        if n == "cisloDne" and any(isinstance(x, T) for x in arg):
            r, m, d = (self.s(x, "Int") for x in arg)
            self.nutno(f"(and (<= 1 {m} 12) (<= 1 {r} 9999) (<= 1 {d} 31))")
            y = self._novy("Int", f"(ite (<= {m} 2) (- {r} 1) {r})", None).s
            return self._novy("Int", f"(+ (* 365 {y}) (div {y} 4) (- (div {y} 100)) (div {y} 400) (div (+ (* 153 (ite (> {m} 2) (- {m} 3) (+ {m} 9))) 2) 5) {d} (- 306))",
                              self._spocti(self.zlomky["cisloDne"], *arg))
        arg = [self.pevne(x) for x in arg]
        try: return self._konkretni_fce(n, arg, t)
        except (Selhani, ZeroDivisionError): raise Vynech() from None

    def _konkretni_fce(self, n, x, t):
        z = self.zlomky
        if n in ("min", "max"): return (min if n == "min" else max)(*x)
        if n == "abs": return abs(x[0])
        if n == "sgn": return (x[0] > 0) - (x[0] < 0)
        if n in ("cesta", "rozdel", "vyrez", "cisloDne", "dniVMesici", "rokDne", "mesicDne", "denDne"): return z[n](*x)
        if n == "naCislo": return z["na_cislo"](x[0], t)
        if n in ("mocnina", "exp", "log", "sqrt"):
            if n != "mocnina" or Fraction(x[1]).denominator != 1: self.uplne = False
            return z["fce"](n, *[Fraction(y) for y in x])
        return {"velka": lambda s: s.upper(), "mala": lambda s: s.lower(), "orez": lambda s: s.strip(), "zacina": lambda s, k: s.startswith(k),
                "konci": lambda s, k: s.endswith(k), "obsahuje": lambda s, k: k in s, "delkaTextu": len}[n](*x)

    def _mocnina(self, x, n: int):
        if not isinstance(x, T): return x ** n
        if n == 0: return Fraction(1) if x.druh == "Real" else 1
        ven = x
        for _ in range(n - 1): ven = self._novy(x.druh, f"(* {ven.s} {x.s})", None if ven.h is None else ven.h * x.h)
        return ven

    # -- řady, slovníky, data --------------------------------------------------------------

    @staticmethod
    def _otisk(x):
        if isinstance(x, T): return ("?", x.s)
        if isinstance(x, list): return tuple(Beh._otisk(y) for y in x)
        return (type(x).__name__, id(x) if isinstance(x, dict) else x)

    def _o_volani(self, e, a, t, ctx):
        f, arg = a[0], [self.h(x, ctx) for x in a[1:]]
        klic = tuple(self._otisk(x) for x in arg)
        dovnitr = {id(f): (klic, {n: x for (n, _), x in zip(f.parametry, arg)})}
        return self._jednou((id(f), klic), lambda: self.h(f.vysledek, dovnitr))

    def _zdroj(self, f, *arg):
        try: return f(*arg)
        except (Selhani, DataChyba): raise Vynech() from None

    def _o_data(self, e, a, t, ctx):
        arg = [self.h(x, ctx) for x in a[1:]]
        nezname = [i for i, x in enumerate(arg) if isinstance(x, T)]
        if len(nezname) == 1 and arg[nezname[0]].druh == "Int" and arg[nezname[0]].h is not None:
            # údaj pro jeden neznámý klíč: rozepíše se pro klíče v okolí vzoru, které data mají
            i, polozky = nezname[0], []
            for k in range(arg[i].h - 60, arg[i].h + 60):
                try: polozky.append((k, self.zlomky["data"](a[0], *arg[:i], k, *arg[i + 1:])))
                except DataChyba: continue
            if polozky and all(isinstance(h, (int, Fraction)) and not isinstance(h, bool) for _, h in polozky):
                self.uplne = False
                return self._z_tabulky(polozky, arg[i], None)
        return self._zdroj(self.zlomky["data"], a[0], *[self.pevne(x) for x in arg])

    def _o_dataSelhala(self, e, a, t, ctx): return self.zlomky["data_selhala"](a[0].a[0], *[self.pevne(self.h(x, ctx)) for x in a[0].a[1:]])
    def _o_soubor(self, e, a, t, ctx): return self._zdroj(self.zlomky["soubor"], self.h(a[0], ctx))

    def _o_clen(self, e, a, t, ctx):
        x = self.h(a[0], ctx)
        if not isinstance(x, dict) or a[1] not in x: raise Vynech()
        return x[a[1]]

    def _z_tabulky(self, polozky, klic, najit):
        """Výběr z tabulky podle neznámého klíče: rozepíše se po jednotlivých klíčích."""
        if any(h is None or isinstance(h, (str, list, dict)) for _, h in polozky) or not polozky or len(polozky) > 120: return najit(self.pevne(klic))
        self.nutno(_aspon(f"(= {klic.s} {_lit(k, 'Int')})" for k, _ in polozky))
        ven = polozky[-1][1]
        for k, h in reversed(polozky[:-1]):
            if h is ven: continue
            c = T(f"(= {klic.s} {_lit(k, 'Int')})", "Bool", None if klic.h is None else klic.h == k)
            ven = self._ite(c, h, ven)
        if isinstance(ven, T) and klic.h is not None and all(k != klic.h for k, _ in polozky): ven = self._novy(ven.druh, ven.s, None)
        return ven

    def _o_prvek(self, e, a, t, ctx):
        r, i = self.h(a[0], ctx), self.h(a[1], ctx)

        def najit(i):
            if not 0 <= i < len(r): raise Vynech()
            return r[i]
        return self._z_tabulky(list(enumerate(r)), i, najit) if isinstance(i, T) else najit(i)

    def _o_slovnikPrvek(self, e, a, t, ctx):
        s, k = self.h(a[0], ctx), self.h(a[1], ctx)

        def najit(k):
            if k not in s: raise Vynech()
            return s[k]
        return self._z_tabulky(sorted(s.items()), k, najit) if isinstance(k, T) and k.druh == "Int" else najit(self.pevne(k))

    def _o_slovnikMa(self, e, a, t, ctx):
        s, k = self.h(a[0], ctx), self.h(a[1], ctx)
        if not isinstance(k, T): return k in s
        if k.druh != "Int" or len(s) > 400: return self.pevne(k) in s
        return self._novy("Bool", _aspon(f"(= {k.s} {_lit(x, 'Int')})" for x in sorted(s)), None if k.h is None else k.h in s) if s else False

    def _o_delka(self, e, a, t, ctx): return len(self.h(a[0], ctx))
    def _o_radaPrvku(self, e, a, t, ctx): return [self.h(x, ctx) for x in a]
    def _o_slovnik(self, e, a, t, ctx): return {self.pevne(self.h(d.a[0], ctx)): self.h(d.a[1], ctx) for d in a}
    def _o_zaznam(self, e, a, t, ctx): return {k: self.h(x, ctx) for k, x in a[1]}
    def _o_pripoj(self, e, a, t, ctx): return self.h(a[0], ctx) + [self.h(a[1], ctx)]
    def _o_soa(self, e, a, t, ctx): return [None] * max(0, self.pevne(self.h(a[2], ctx)))
    def _o_znaky(self, e, a, t, ctx): return list(self.h(a[0], ctx))

    def _o_serad(self, e, a, t, ctx):
        r = self.h(a[1], ctx)
        klice = [(lambda i, k=k: self.pevne(self.h(k, self._krok(a[0], i, ctx))), s.a[0]) for k, s in zip(a[2::2], a[3::2])]
        return self.zlomky["serad"](r, klice)

    def _o_klice(self, e, a, t, ctx): return list(self.h(a[0], ctx).keys())
    def _o_hodnoty(self, e, a, t, ctx): return list(self.h(a[0], ctx).values())
    def _o_dvojice_(self, e, a, t, ctx): return [{"Key": k, "Value": h} for k, h in self.h(a[0], ctx).items()]

    def _o_novaRada(self, e, a, t, ctx):
        n = self.pevne(self.h(a[0], ctx))
        if n < 0 or n > 5000: raise Vynech()
        return [self.h(a[1], ctx)] * n

    def _o_rozsahCisel(self, e, a, t, ctx):
        od, n = self.pevne(self.h(a[0], ctx)), self.pevne(self.h(a[1], ctx))
        return list(range(od, od + n))

    def _o_nastav(self, e, a, t, ctx):
        r, i = list(self.h(a[0], ctx)), self.pevne(self.h(a[1], ctx))
        if not 0 <= i < len(r): raise Vynech()
        r[i] = self.h(a[2], ctx)
        return r

    def _o_usek(self, e, a, t, ctx):
        n = max(0, self.pevne(self.h(a[1], ctx)))
        r = self.h(a[0], ctx)
        return r[n:] if a[2].a[0] else r[:n]

    def _o_mez(self, e, a, t, ctx):
        x, y = self.h(a[0], ctx), self.h(a[1], ctx)
        return max(self.pevne(x), self.pevne(y))

    def _o_agreg(self, e, a, t, ctx):
        r = self.h(a[1], ctx)
        if a[0] == "Sum":
            ven = 0 if t in CELE else Fraction(0)
            for x in r: ven = self._pocty(V.E("+", (e, e), t), ven, x)
            return ven
        if not r: raise Vynech()
        ven = r[0]
        for x in r[1:]:
            if not isinstance(ven, T) and not isinstance(x, T): ven = (max if a[0] == "Max" else min)(ven, x); continue
            c = self._novy("Bool", f"({'>=' if a[0] == 'Max' else '<='} {self.s(ven, 'Real')} {self.s(x, 'Real')})", self._spocti(lambda p, q: p >= q if a[0] == "Max" else p <= q, ven, x))
            ven = self._ite(c, ven, x)
        return ven

    # -- smyčky ----------------------------------------------------------------------------

    def _krok(self, q, i, ctx): return {**ctx, id(q): i}

    def _aspon_jeden(self, q, e, kroky, ctx):
        casti = [self.h(e, self._krok(q, i, ctx)) for i in kroky]
        if True in [x for x in casti if not isinstance(x, T)]: return True
        casti = [x for x in casti if isinstance(x, T)]
        if not casti: return False
        hodnoty = [x.h for x in casti]
        return self._novy("Bool", _aspon(x.s for x in casti), True if True in hodnoty else None if None in hodnoty else False)

    def _o_existuje(self, e, a, t, ctx):
        q = a[0]
        return self._aspon_jeden(q, a[1], range(self.pevne(self.h(q.od, ctx)), self.pevne(self.h(q.konec, ctx))), ctx)

    def _o_nejaky(self, e, a, t, ctx): return self._aspon_jeden(a[0], a[1], range(len(self.h(a[0].pres, ctx))), ctx)
    def _o_vkroku(self, e, a, t, ctx): return self.h(a[2], self._krok(a[0], self.pevne(self.h(a[1], ctx)), ctx))
    def _o_mapa(self, e, a, t, ctx): return [self.h(a[2], self._krok(a[0], i, ctx)) for i in range(len(self.h(a[1], ctx)))]
    def _o_vyber(self, e, a, t, ctx): return [y for i, y in enumerate(self.h(a[1], ctx)) if self.pevne(self.h(a[2], self._krok(a[0], i, ctx)))]

    def _o_prvni(self, e, a, t, ctx):
        q = a[0]

        def projdi():
            k = od = self.pevne(self.h(q.od, ctx))
            while not (k > od and self.pevne(self.h(q.zastav, self._krok(q, k - 1, ctx)))) and self.pevne(self.h(q.dokud, self._krok(q, k, ctx))): k += 1
            return k
        return self._jednou((id(q), "konec", self._klic(q.rozsah, ctx)), projdi)

    def _o_sek(self, e, a, t, ctx):
        s, q, k = a[0], a[0].smycka, self.pevne(self.h(a[1], ctx))
        zaklad = (id(s), self._klic(q.rozsah, ctx))
        od = self.pevne(self.h(q.od, ctx))
        if s.druh in ("prvky", "pripojovani"):
            def rada():
                r = list(self.h(s.zacatek, ctx))
                posun = self.pevne(self.h(s.posun, ctx)) if s.druh == "prvky" else 0
                for i in range(od, k):
                    x = self.h(s.clen, self._krok(q, i, ctx))
                    if s.druh == "pripojovani": r.append(x)
                    elif 0 <= i + posun < len(r): r[i + posun] = x
                    else: raise Vynech()
                return r
            return self._jednou((*zaklad, k), rada)
        if s.druh == "mocnina":
            zac = self.h(s.zacatek, ctx)
            if k == od: return zac
            return self._pocty(V.E("*", (s.zacatek, s.zacatek), s.t), zac, self._mocnina(self.h(s.clen, self._krok(q, od, ctx)), k - od))
        for i in range(od, k + 1):              # odspodu, ať se nezanořuje do hloubky
            if i == od: ven = self._jednou((*zaklad, i), lambda: self.h(s.zacatek, ctx))
            else:
                c2, predchozi = self._krok(q, i - 1, ctx), ven
                if s.druh in ("soucet", "soucin"):
                    op = "+" if s.druh == "soucet" else "*"
                    ven = self._jednou((*zaklad, i), lambda: self._pocty(V.E(op, (s.dalsi, s.clen), s.t), predchozi, self.h(s.clen, c2)))
                else: ven = self._jednou((*zaklad, i), lambda: self.h(s.dalsi, c2))
        if k < od: raise Vynech()
        return ven

    # -- otázka pro řešič --------------------------------------------------------------------

    def cil(self, druh, e, chci=None) -> str:
        """Podmínka, že se cíl aspoň jednou vyvolá."""
        ven = []
        for cesta, *co in self.vyskyty.get((druh, e), ()):
            if druh == "vetev":
                c = self.bool_(co[0])
                podm = c if chci else self._ne(c)
            elif druh == "preteceni": podm = f"(or (< {co[0].s} {_lit(V.MEZE[co[1]][0], 'Int')}) (> {co[0].s} {_lit(V.MEZE[co[1]][1], 'Int')}))"
            else: podm = co[0]
            ven.append(_spolu(cesta, podm))
        return _aspon(ven)

    def otazka(self, cil: str, meze: list[str]) -> str:
        """Úplné zadání pro Z3: definice, na kterých cíl závisí, platnost vstupu a cíl."""
        tvrzeni = [cil, *(self._ne(c) for c in self.odmitnuti), *self.nutne, *meze]
        tvrzeni = [x for x in tvrzeni if x != "true"]
        potreba, volby, fronta = set(), [], [j for x in tvrzeni for j in _JMENO.findall(x)]
        while fronta:
            j = fronta.pop()
            if j in potreba or j[0] == "x": continue
            potreba.add(j)
            if j[0] == "v":
                podm = _aspon(self.volby[j])
                volby.append((int(j[1:]), f"(assert (= {j} {podm}))"))
                fronta += _JMENO.findall(podm)
            else: fronta += self.radky[j][2]
        r = [f"(set-option :rlimit {KROKU})", "(set-option :pp.decimal false)"]
        r += [f"(declare-const x{i} {'Bool' if t == 'bool' else 'Int'})" for i, _, t, _ in self.vstupy]
        r += [f"(declare-const v{i} Bool)" for i, _ in sorted(volby)]
        r += [f"(define-fun t{i} () {self.radky[f't{i}'][0]} {self.radky[f't{i}'][1]})" for i in sorted(int(j[1:]) for j in potreba if j[0] == "t")]
        r += [x for _, x in sorted(volby)] + [f"(assert {x})" for x in tvrzeni]
        return "\n".join([*r, "(check-sat)", f"(get-value ({' '.join(f'x{i}' for i, *_ in self.vstupy)}))", ""])


def _na_celou(o, h) -> int:
    """Hodnota vstupu v jednotkách, ve kterých ji zná řešič (číslo s desetinami v setinách)."""
    return int(Fraction(h)) if o.t in CELE else int(Fraction(h) * 100)


class Resic:
    """Hledá pro model jednoho výpočtu vstupy, které splní zadaný cíl."""

    def __init__(self, z3: str, model, zlomky, obory):
        self.z3, self.model, self.zlomky, self.obory = z3, model, zlomky, obory
        self.behy: dict = {}
        self.dokazane: dict[int, bool] = {}   # podmínka → dokázáno, že ji nesplní žádný vstup
        self.nevi = 0                     # kolikrát odpověď nenašel

    def beh(self, vzor: list[str]) -> Beh | None:
        k = tuple(vzor)
        if k not in self.behy:
            try: self.behy[k] = Beh(self.model, self.zlomky, vzor)
            except (Nezvladnu, Vynech, RecursionError, TypeError, KeyError, AttributeError, IndexError, ValueError): self.behy[k] = None
        return self.behy[k]

    @staticmethod
    def uzavri(podm):
        """Počítadla smyček vyjádří pořadím kroku."""
        for _ in range(5):
            nova = podm
            for q in {id(x.a[0]): x.a[0] for x in vsude(podm) if x.op == "prom"}.values(): nova = V.nahrad(nova, getattr(q, "vzavrene", {}))
            if nova is podm: break
            podm = nova
        return podm

    def splni(self, podm, vzory: list[list[str]]):
        """Vstupy, které by podmínku mohly splnit (řešiči se nevěří, volající je musí vyzkoušet)."""
        casti = list(podm.a) if podm.op == "a" else [podm]
        texty = [i for i, (_, t) in enumerate(self.model.vstupy) if t == "string"]
        for vzor in list({tuple(x[i] for i in texty): x for x in reversed(vzory)}.values())[:TEXTU_SPLNI]:
            if self.nevi >= NEVI: return
            try: b = Beh(self.model, self.zlomky, vzor, casti)
            except (Nezvladnu, ValueError): return
            if b.podminka == "false": continue
            for siroke in (False, True):
                h = self._zeptej(b.otazka(b.podminka, self._meze(b, siroke, None)))
                if isinstance(h, dict): yield self._vstup(b, h)
                if h != "ne": break

    def nenastane(self, podm, vzory: list[list[str]]) -> bool:
        """Dokáže, že podmínka neplatí pro žádný vstup (ani pro neplatný). False = neví, nebo platit může.
        `vzory` jsou vyzkoušené vstupy: texty se z nich vezmou ve všech kombinacích, čísla jsou neznámá."""
        if podm.id not in self.dokazane: self.dokazane[podm.id] = self._nenastane(podm, vzory)
        return self.dokazane[podm.id]

    def _nenastane(self, podm, vzory) -> bool:
        podm = self.uzavri(podm)
        casti = [p for p in (podm.a if podm.op == "a" else (podm,)) if not any(x.op in ("par", "stary") for x in vsude(p))]
        vsechny = {n for n, t in self.model.vstupy if t == "string"}

        def texty_v(p) -> set:
            if any(x.op != "def" and any(isinstance(y, (Rozsah, Smycka, Stav, Funkce)) for y in x.a) for x in vsude(p)): return vsechny      # hodnota ze smyčky nebo funkce může záviset na čemkoli
            return vsechny & {x.a[0] for x in vsude(p) if x.op == "vstup"}
        podle_casti = [(p, texty_v(p)) for p in casti]
        jmena = set().union(*[t for _, t in podle_casti])
        texty = [i for i, (n, t) in enumerate(self.model.vstupy) if n in jmena]
        hodnoty = [list(dict.fromkeys(x[i] for x in vzory)) for i in texty]
        if math.prod(map(len, hodnoty)) > TEXTU_DUKAZ:           # moc kombinací: stačí, když spolu nejdou podmínky na jeden text
            for n in sorted(jmena):
                jen = [p for p, t in podle_casti if t <= {n}]
                if 0 < len(jen) < len(casti) and any(n in t for p, t in podle_casti if p in jen) and self.nenastane(V.a_(*jen), vzory): return True
            return False
        for kombinace in itertools.product(*hodnoty):            # i ty, které se zrovna nezkusily
            vzor = list(vzory[0])
            for i, h in zip(texty, kombinace): vzor[i] = h
            try: b = Beh(self.model, self.zlomky, vzor, casti)
            except (Nezvladnu, ValueError): return False         # vstup, který řešič nezná
            if b.podminka == "false": continue
            if b.podminka == "true" or self._zeptej(b.otazka(b.podminka, self._meze(b, True, None))) != "ne": return False
        return True

    def _zeptej(self, zadani: str):
        """„ne“ (dokázaně žádný vstup), None (neví), nebo hodnoty vstupů."""
        # starší aritmetika Z3 rozpočet opravdu dodržuje, novější umí na součinech uváznout
        beh = subprocess.run([self.z3, "-smt2", "smt.arith.solver=2", "-in"], input=zadani, capture_output=True, text=True, encoding="utf-8", errors="replace")
        prvni = beh.stdout.split("\n", 1)[0].strip()
        if prvni == "unsat": return "ne"
        if prvni != "sat":
            self.nevi += 1
            return None
        return {int(i): (h if h in ("true", "false") else int(re.sub(r"[() ]", "", h))) for i, h in re.findall(r"\(x(\d+) (true|false|-?\d+|\(- \d+\))\)", beh.stdout)}

    def _meze(self, b: Beh, siroke: bool, volne: set | None, velke: bool = False) -> list[str]:
        """`velke`: vstupy, které kód shora nehlídá, smějí být až milion (částky miliarda)."""
        ven = []
        for i, n, t, h in b.vstupy:
            if i >= KROK_SMYCKY:                                 # není to vstup, ale pořadí kroku smyčky
                ven.append(f"(<= (- 2147483648) x{i} 2147483647)" if siroke else f"(<= 0 x{i} 1000)")
            elif volne is not None and n not in volne:
                ven.append((f"x{i}" if h == "true" else f"(not x{i})") if t == "bool" else f"(= x{i} {_lit(_na_celou(self.obory[i], h), 'Int')})")
            elif t in CELE and siroke: ven.append(f"(<= {_lit(V.MEZE[t][0], 'Int')} x{i} {_lit(V.MEZE[t][1], 'Int')})")
            elif t in V.CISLA and not siroke:
                o = self.obory[i]
                nahore = o.nahore if o.nahore_z_kodu else max(o.nahore * 30, 10 ** 6 if t in CELE else 10 ** 9) if velke else o.nahore * 30
                ven.append(f"(<= {_lit(_na_celou(o, o.dole), 'Int')} x{i} {_lit(_na_celou(o, nahore), 'Int')})")
        return ven

    def _vstup(self, b: Beh, h: dict) -> list[str]:
        ven = list(b.vstup)
        for i, _, t, _ in b.vstupy:
            if i not in h or i >= KROK_SMYCKY: continue
            if t == "bool" or t in CELE: ven[i] = str(h[i])
            else:
                z, c = "-" if h[i] < 0 else "", abs(h[i])
                ven[i] = f"{z}{c // 100}.{c % 100:02d}" if c % 100 else f"{z}{c // 100}"
        return ven

    def najdi(self, vzor: list[str], druh: str, e, chci=None):
        """Postupně vrací vstupy, které by cíl měly vyvolat; na konci případně „ne“ (dokázaně žádný není)."""
        b = self.beh(vzor) if self.nevi < NEVI else None
        if b is None: return
        cil = b.cil(druh, e, chci)
        if cil == "false":
            if b.uplne: yield "ne"
            return
        jmena = [n for _, n, _, _ in b.vstupy]
        pokusy = [(False, {n}) for n in jmena] if len(jmena) > 1 and druh != "preteceni" else []
        for siroke, volne in (*pokusy, (False, None), *([(True, None)] if druh != "preteceni" else [])):
            h = self._zeptej(b.otazka(cil, self._meze(b, siroke, volne, druh == "preteceni")))
            if h is None: return                       # těžší varianty téže otázky už by nezodpověděl
            if h != "ne": yield self._vstup(b, h)
            elif siroke and b.uplne: yield "ne"
