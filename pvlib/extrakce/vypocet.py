"""Z modelu udělá spustitelný výpočet (Python) v jedné ze tří aritmetik."""
from __future__ import annotations

import calendar
import datetime
import math
import os
import re
from contextlib import contextmanager
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from . import vyrazy as V
from .aritmetika import REZIMY, Selhani, celedel, zbytek
from .vykladac import holy_typ, prvek_typ, typy_ntice
from .vyrazy import CELE

LIMIT_KROKU = 200_000


RIZIKA = {"prvek", "slovnikPrvek", "data", "nastav", "volani", "vkroku", "soubor"}


def riskuje(e) -> bool:
    """Může výraz spadnout (index, chybějící klíč, dělení nulou)? Do definic nevstupuje."""
    return V.obsahuje(e, lambda x: x.op in RIZIKA or x.op in ("/", "%") and not (V.je_konst(x.a[1]) and x.a[1].a[0])
                      or x.op == "fce" and x.a[0] in ("vyrez", "mocnina", "naCislo"))


def _malicke(e, hloubka=0) -> bool:
    """Index smyčky, délka řady a malá čísla v kódu z rozsahu celého čísla vyjít nemohou; nemusí se hlídat."""
    if e.op == "konst": return abs(e.a[0]) < 2 ** 20
    if e.op in ("prom", "delka"): return True
    return e.op in ("+", "-") and hloubka < 4 and e.t in ("int", "long") and all(_malicke(x, hloubka + 1) for x in e.a)


class Odmitnuto(Exception):
    def __init__(self, poradi): self.poradi = poradi


class DataChyba(Exception):
    pass


class Neumi(NotImplementedError):
    """Hodnota, kterou model nemá čím spočítat (třeba celý objekt místo čísla)."""
    def __init__(self, e):
        super().__init__({"obj": "objekt", "zaznam": "záznam", "lambda": "funkce"}.get(e.op, e.op))
        self.e = e


class _Kod:
    def __init__(self, model, rezim, pokryti):
        self.model, self.rezim, self.pokryti = model, rezim, pokryti
        self.radky, self.cisla, self.konstanty = [], {}, []
        self.sloty: dict = {}
        self.vetve: list = []          # (id, podmínka) – pro měření pokrytí
        self._videno = set()
        self._samostatne: dict[int, bool] = {}
        self.mista: list = []          # výrazy, které mohou spadnout
        self.zaokrouhleni: list = []
        self.vztahy: list = []         # porovnání: [vztah] – dají se přepnout a zkusit, jestli si toho příklady všimnou
        self.vztahy_e: list = []       # totéž porovnání jako výraz modelu
        self.cela: list = []           # celá čísla zapsaná v kódu

    def c(self, o, p):
        klic = id(o)
        if klic not in self.cisla: self.cisla[klic] = (f"{p}{len(self.cisla)}", o)
        return self.cisla[klic][0]

    # sběr výrazů, které se počítají uvnitř kroku smyčky
    def sber(self, e):
        fronta = [e]
        while fronta:
            x = fronta.pop()
            if x is None or x.id in self._videno: continue
            self._videno.add(x.id)
            if x.op in ("existuje",):
                self.slot(x.a[0], x.a[1])
                if self.pokryti: self.slot(x.a[0], ("dalka", x.a[1]))
            if x.op == "vkroku": self.slot(x.a[0], x.a[2])
            if x.op in ("mapa", "vyber"): self.slot(x.a[0], x.a[2])
            if x.op == "serad":
                for klic in x.a[2::2]: self.slot(x.a[0], klic)
            if x.op == "nejaky": self.slot(x.a[0], x.a[1])
            fronta += V.deti(x)

    def slot(self, smycka, e):
        s = self.sloty.setdefault(id(smycka), [])
        if e not in s: s.append(e)
        return s.index(e)

    def cele(self, e, h: str) -> str:
        """Celé číslo v C# má pevný rozsah: co se nevejde, starý kód potichu zkreslí (nebo skončí chybou)."""
        if self.rezim != "stroj" or _malicke(e): return h
        return f"cele({h}, {e.t!r}, {self.misto(e)})"

    def misto(self, e):
        if e not in self.mista: self.mista.append(e)
        return self.mista.index(e)

    def rozsah_sber(self, r):
        for d in r.definice:
            self.sber(d.vyraz)
            self.sber(d.cesta)
        for q in r.smycky:
            for e in (q.od, q.konec, q.dokud, getattr(q, "zastav", None), q.cesta): self.sber(e)
            for s in q.stavy:
                for e in (s.zacatek, s.dalsi, s.clen, getattr(s, "posun", None)): self.sber(e)
            self.rozsah_sber(q.telo)

    def _samostatny(self, e) -> bool:
        """Závisí výběr z dat jen na vstupech (ne na kroku okolní smyčky)? Pak ho stačí spočítat jednou."""
        if e.id not in self._samostatne:
            vazane, promenne, ok, fronta, videno = set(), set(), True, [e], set()
            while fronta and ok:
                x = fronta.pop()
                if x.id in videno: continue
                videno.add(x.id)
                if x.op in ("vyber", "serad", "mapa", "nejaky"): vazane.add(id(x.a[0]))
                if x.op == "prom": promenne.add(id(x.a[0]))
                if x.op in ("sek", "par", "vkroku", "existuje") or x.op == "def" and x.a[0].rozsah.smycka is not None: ok = False
                fronta += V.deti(x)
            self._samostatne[e.id] = ok and promenne <= vazane
        return self._samostatne[e.id]

    # ----------------------------------------------------------------------
    def g(self, e) -> str:
        if e.op in ("vyber", "serad", "nejaky") and self._samostatny(e): return f"zapam(m1, {e.id}, lambda: {self._g(e)})"
        return self._g(e)

    def _g(self, e) -> str:
        o, a, t = e.op, e.a, e.t
        if o == "konst":
            if a[0] is None: return "None"
            if t in V.NECELE:
                self.konstanty.append((a[0], t))
                return f"K[{len(self.konstanty) - 1}]"
            if self.pokryti and t in CELE:
                self.cela.append(a[0])
                return f"C[{len(self.cela) - 1}]"
            return repr(a[0])
        if o == "vstup": return "x_" + a[0]
        if o == "par": return "p_" + a[1]
        if o == "prom": return self.c(a[0], "q") + "_i"
        if o == "def": return self.c(a[0], "d") + "()"
        if o == "sek": return f"{self.c(a[0], 's')}({self.g(a[1])})"
        if o in ("+", "-", "*", "/", "%"):
            x, y = self.g(a[0]), self.g(a[1])
            if t in CELE:
                if o == "/": return f"celedel({x}, {y}, {self.misto(e)})"
                if o == "%": return f"zbytek({x}, {y}, {self.misto(e)})"
                return self.cele(e, f"({x} {o} {y})")
            if o in "/%": return f"{'deleno' if o == '/' else 'zbyt'}({x}, {y}, {t!r}, {self.misto(e)})"
            return f"{ {'+': 'plus', '-': 'minus', '*': 'krat'}[o]}({x}, {y}, {t!r})"
        if o == "neg": return self.cele(e, f"(-{self.g(a[0])})") if t in CELE else f"(-{self.g(a[0])})"
        if o == "cmp":
            op, x, y = a
            if self.pokryti and x.t in V.CISLA and y.t in V.CISLA:
                self.vztahy.append(op)
                self.vztahy_e.append(e)
                j = len(self.vztahy) - 1
                return f"vztah({j}, {self.g(x)}, {self.g(y)})"
            if x.t in V.NECELE or y.t in V.NECELE: return f"(porovnej({self.g(x)}, {self.g(y)}) {op} 0)"
            return f"({self.g(x)} {op} {self.g(y)})"
        if o == "ne": return f"(not {self.g(a[0])})"
        if o in ("a", "nebo"): return "(" + (" and " if o == "a" else " or ").join(self.g(x) for x in a) + ")"
        if o == "kdyz":
            c = self.g(a[0])
            if self.pokryti:
                if a[0] not in self.vetve: self.vetve.append(a[0])
                c = f"kryj({self.vetve.index(a[0])}, {c}, lambda: {self.vzdalenost(a[0], True)}, lambda: {self.vzdalenost(a[0], False)})"
            return f"({self.g(a[1])} if {c} else {self.g(a[2])})"
        if o == "zaokr":
            if e not in self.zaokrouhleni: self.zaokrouhleni.append(e)
            i = self.zaokrouhleni.index(e)
            return f"zaokr({self.g(a[0])}, {a[1]}, Z[{i}], {t!r}{f', {i}' if self.pokryti else ''})"
        if o == "prevod":
            z = a[0].t
            if t in CELE and z in CELE: return self.cele(e, self.g(a[0]))
            if t in CELE: return f"na_cele({self.g(a[0])}, {z!r})" if self.rezim != "stroj" else f"na_cele({self.g(a[0])}, {z!r}, {t!r}, {self.misto(e)})"
            if z in CELE: return f"z_celeho({self.g(a[0])}, {t!r})"
            return f"preved({self.g(a[0])}, {z!r}, {t!r})"
        if o == "fce":
            n, arg = a[0], [self.g(x) for x in a[1:]]
            if n in ("min", "max"):
                if t in CELE: return f"{n}({arg[0]}, {arg[1]})"
                return f"mensi_vetsi({n!r}, {arg[0]}, {arg[1]})"
            if n == "abs": return f"abs({arg[0]})"
            if n == "sgn": return f"(porovnej({arg[0]}, 0 * {arg[0]}))" if a[1].t in V.NECELE else f"(({arg[0]} > 0) - ({arg[0]} < 0))"
            if n in ("cesta", "rozdel"): return f"{n}({', '.join(arg)})"
            if n == "naCislo": return f"na_cislo({arg[0]}, {t!r})"
            if n in ("cisloDne", "dniVMesici", "rokDne", "mesicDne", "denDne"): return f"{n}({', '.join(arg)})"
            if n in ("mocnina", "exp", "log", "sqrt"): return f"fce({n!r}, {', '.join(arg)})"
            if n == "velka": return f"{arg[0]}.upper()"
            if n == "mala": return f"{arg[0]}.lower()"
            if n == "orez": return f"{arg[0]}.strip()"
            if n == "zacina": return f"{arg[0]}.startswith({arg[1]})"
            if n == "konci": return f"{arg[0]}.endswith({arg[1]})"
            if n == "obsahuje": return f"({arg[1]} in {arg[0]})"
            if n == "delkaTextu": return f"len({arg[0]})"
            if n == "vyrez": return f"vyrez({', '.join(arg)})"
            if n == "nahrad": return f"{arg[0]}.replace({arg[1]}, {arg[2]})"
            if n == "jenCislice": return f"jen_cislice({arg[0]})"
            if n == "jeCeleCislo": return f"je_cele_cislo({arg[0]})"
            if n == "poziceTextu": return f"{arg[0]}.find({arg[1]})"
            if n == "kodZnaku": return f"kod_znaku({arg[0]})"
            if n == "spojeni": return "''.join((" + ", ".join(x if y.t == "string" else f"str({x})" for x, y in zip(arg, a[1:])) + ",))"
            if n == "doplnZleva": return f"{arg[0]}.rjust({arg[1]}, {arg[2]})"
        if o == "volani": return f"{self.c(a[0], 'f')}({', '.join(self.g(x) for x in a[1:])})"
        if o == "data": return f"data({a[0]!r}{''.join(', ' + self.g(x) for x in a[1:])})"
        if o == "dataSelhala": return f"data_selhala({a[0].a[0]!r}{''.join(', ' + self.g(x) for x in a[0].a[1:])})"
        if o == "clen": return f"{self.g(a[0])}[{a[1]!r}]"
        if o == "prvek": return f"prvek({self.g(a[0])}, {self.g(a[1])}, {self.misto(e)})"
        if o == "delka": return f"len({self.g(a[0])})"
        if o == "mez": return f"max({self.g(a[0])}, {self.g(a[1])})"
        if o == "prvni": return self.c(a[0], "q") + "_konec()"
        if o == "novaRada": return f"nova_rada({self.g(a[0])}, {self.g(a[1])})"
        if o == "radaPrvku": return "[" + ", ".join(self.g(x) for x in a) + "]"
        if o == "nastav": return f"nastav({', '.join(self.g(x) for x in a)}, {self.misto(e)})"
        if o == "pripoj": return f"({self.g(a[0])} + [{self.g(a[1])}])"
        if o == "rozsahCisel": return f"list(range({self.g(a[0])}, {self.g(a[0])} + {self.g(a[1])}))"
        if o == "slovnik": return "{" + ", ".join(f"{self.g(d.a[0])}: {self.g(d.a[1])}" for d in a) + "}"
        if o == "zaznam": return "{" + ", ".join(f"{k!r}: {self.g(x)}" for k, x in a[1]) + "}"
        if o == "slovnikPrvek": return f"ze_slovniku({self.g(a[0])}, {self.g(a[1])}, {self.misto(e)})"
        if o == "slovnikMa": return f"({self.g(a[1])} in {self.g(a[0])})"
        if o == "existuje":
            q = self.c(a[0], "q")
            return f"any({q}_telo(i)[{self.slot(a[0], a[1])}]() for i in range({self.g(a[0].od)}, {self.g(a[0].konec)}))"
        if o == "vkroku": return f"{self.c(a[0], 'q')}_telo({self.g(a[1])})[{self.slot(a[0], a[2])}]()"
        if o == "mapa": return f"[{self.c(a[0], 'q')}_telo(i)[{self.slot(a[0], a[2])}]() for i in range(len({self.g(a[1])}))]"
        if o == "vyber":
            r, q = self.g(a[1]), self.c(a[0], "q")
            return f"[y for i, y in enumerate({r}) if {q}_telo(i)[{self.slot(a[0], a[2])}]()]"
        if o == "znaky": return f"list({self.g(a[0])})"
        if o == "serad":
            q = self.c(a[0], "q")
            klice = ", ".join(f"(lambda i: {q}_telo(i)[{self.slot(a[0], k)}](), {s.a[0]})" for k, s in zip(a[2::2], a[3::2]))
            return f"serad({self.g(a[1])}, [{klice}])"
        if o == "nejaky":
            q = self.c(a[0], "q")
            return f"any({q}_telo(i)[{self.slot(a[0], a[1])}]() for i in range(len({self.g(a[0].pres)})))"
        if o == "stary": return "None"
        if o == "soa": return f"([None] * max(0, {self.g(a[2])}))"
        if o == "soubor": return f"soubor({self.g(a[0])})"
        if o == "klice": return f"list({self.g(a[0])}.keys())"
        if o == "hodnoty": return f"list({self.g(a[0])}.values())"
        if o == "dvojice_": return f"[{{'Key': k, 'Value': h}} for k, h in {self.g(a[0])}.items()]"
        if o == "usek": return f"{self.g(a[0])}[{'max(0, ' + self.g(a[1]) + '):' if a[2].a[0] else ':max(0, ' + self.g(a[1]) + ')'}]"
        if o == "agreg":
            return f"agreguj({a[0]!r}, {self.g(a[1])}, {t!r})"
        if o == "text": return "'?'"
        if o == "ntice": return "(" + "".join(self.g(x) + ", " for x in a) + ")"
        raise Neumi(e)

    def vzdalenost(self, c, ma_platit) -> str:
        """Jak daleko je podmínka od toho, aby platila (nebo neplatila); 0 = už to tak je."""
        if c.op == "ne": return self.vzdalenost(c.a[0], not ma_platit)
        if c.op in ("a", "nebo"):
            vsechny = (c.op == "a") == ma_platit
            return f"{'sum' if vsechny else 'min'}(({', '.join(self.vzdalenost(x, ma_platit) for x in c.a)},))"
        if c.op == "kdyz":
            p, x, y = c.a
            return f"min({self.vzdalenost(p, True)} + {self.vzdalenost(x, ma_platit)}, {self.vzdalenost(p, False)} + {self.vzdalenost(y, ma_platit)})"
        if c.op == "existuje" and ma_platit and self.pokryti:            # stačí jeden krok smyčky, rozhoduje ten nejbližší
            q = c.a[0]
            return f"min(({self.c(q, 'q')}_telo(i)[{self.slot(q, ('dalka', c.a[1]))}]() for i in range({self.g(q.od)}, {self.g(q.konec)})), default=1e9)"
        if c.op == "cmp" and c.a[1].t in V.CISLA and c.a[2].t in V.CISLA:
            op = c.a[0] if ma_platit else V._OPACNE[c.a[0]]
            return f"dalka({op!r}, {self.g(c.a[1])}, {self.g(c.a[2])})"
        return f"(0.0 if {'' if ma_platit else 'not '}{self.g(c)} else 1e9)"

    def r(self, odsazeni, text): self.radky.append("    " * odsazeni + text)

    def rozsah(self, r, o):
        for d in r.definice:
            n = self.c(d, "d")
            self.r(o, f"def {n}(_m=None):")
            self.r(o + 1, f"if '{n}' in m{o}: return m{o}['{n}']")
            self.r(o + 1, f"h = m{o}['{n}'] = {self.g(d.vyraz)}")
            self.r(o + 1, "return h")
        for q in r.smycky:
            n = self.c(q, "q")
            self.r(o, f"{n}_c = {{}}")
            self.r(o, f"def {n}_telo({n}_i):")
            self.r(o + 1, f"h = {n}_c.get({n}_i)")
            self.r(o + 1, "if h is not None: return h")
            self.r(o + 1, "KROKY[0] += 1")
            self.r(o + 1, f"m{o + 1} = {{}}")
            self.rozsah(q.telo, o + 1)
            casti = [self.vzdalenost(e[1], True) if isinstance(e, tuple) else self.g(e) for e in self.sloty.get(id(q), [])]
            pocet = len(casti)
            for s in q.stavy: casti += [self.g(s.dalsi), self.g(s.clen) if s.clen is not None else "None"]
            casti += [self.g(q.dokud) if q.dokud is not None else "True", self.g(q.zastav) if q.dokud is not None else "False"]
            vynut = self.vynut(q.telo, o + 1)
            if vynut: casti.append("vynut_()")
            self.r(o + 1, f"h = {n}_c[{n}_i] = (" + ", ".join(f"lambda: {c}" for c in casti) + ",)")
            self.r(o + 1, "return h")
            for i, s in enumerate(q.stavy):
                m = self.c(s, "s")
                dalsi, clen = pocet + 2 * i, pocet + 2 * i + 1
                self.r(o, f"{m}_c = []")
                self.r(o, f"{m}_r = {{}}")
                self.r(o, f"def {m}(k):")
                self.r(o + 1, f"od = {self.g(q.od)}")
                if s.druh in ("prvky", "pripojovani"):
                    self.r(o + 1, f"if k in {m}_r: return {m}_r[k]")
                    zapis = self.misto(s.dalsi)
                    self.r(o + 1, f"h = list({self.g(s.zacatek)})")
                    self.r(o + 1, "for i in range(od, k):")
                    if s.druh == "prvky":
                        # posun je mimo smyčku neměnný
                        self.r(o + 2, f"uloz(h, i + {self.g(s.posun)}, {n}_telo(i)[{clen}](), {zapis})")
                    else: self.r(o + 2, f"h.append({n}_telo(i)[{clen}]())")
                    self.r(o + 1, f"{m}_r[k] = h")
                    self.r(o + 1, "return h")
                    continue
                self.r(o + 1, f"if not {m}_c: {m}_c.append({self.g(s.zacatek)})")
                if s.druh == "mocnina" and self.rezim != "stroj":
                    self.r(o + 1, f"return {m}_c[0] if k == od else krat({m}_c[0], mocni({n}_telo(od)[{clen}](), k - od), {s.t!r})")
                    continue
                self.r(o + 1, f"while len({m}_c) <= k - od:")
                self.r(o + 2, f"i = od + len({m}_c) - 1")
                if s.druh in ("soucet", "soucin") and self.rezim != "stroj":
                    op = "+" if s.druh == "soucet" else "*"
                    x = f"{m}_c[-1] {op} {n}_telo(i)[{clen}]()" if s.t in CELE else \
                        f"{'plus' if op == '+' else 'krat'}({m}_c[-1], {n}_telo(i)[{clen}](), {s.t!r})"
                    self.r(o + 2, f"{m}_c.append({x})")
                else: self.r(o + 2, f"{m}_c.append({n}_telo(i)[{dalsi}]())")
                self.r(o + 1, f"return {m}_c[k - od]")
            if q.dokud is not None:
                self.r(o, f"def {n}_konec():")
                self.r(o + 1, f"if 'k' in {n}_c: return {n}_c['k']")
                self.r(o + 1, f"k = od = {self.g(q.od)}")
                self.r(o + 1, f"while not (k > od and {n}_telo(k - 1)[{pocet + 2 * len(q.stavy) + 1}]()) and {n}_telo(k)[{pocet + 2 * len(q.stavy)}]():")
                self.r(o + 2, "k += 1")
                self.r(o + 2, f"if k - od > {LIMIT_KROKU}: raise Selhani('smyčka neskončila')")
                self.r(o + 1, f"{n}_c['k'] = k")
                self.r(o + 1, "return k")
            q.vynuceni = vynut

    def vynut(self, r, o) -> bool:
        """C# počítá všechno po řadě, i co výsledek nepotřebuje; co může spadnout, se proto musí vyhodnotit taky."""
        prikazy = []
        for d in r.definice:
            if riskuje(d.vyraz): prikazy.append((d.cesta, f"{self.c(d, 'd')}()"))
        for q in r.smycky:
            if q.jmeno_ix == "?": continue
            if any(riskuje(e) for s in q.stavy for e in (s.dalsi, s.zacatek)) and q.stavy:
                prikazy.append((q.cesta, f"[{', '.join(self.c(s, 's') + '(kon)' for s in q.stavy)}]", q))
            if getattr(q, "vynuceni", False): prikazy.append((q.cesta, f"[{self.c(q, 'q')}_telo(i)[-1]() for i in range({self.g(q.od)}, kon)]", q))
        if not prikazy: return False
        self.r(o, "def vynut_():")
        self.r(o + 1, "if not VYNUT[0]: return")
        for c, p, *q in prikazy:
            self.r(o + 1, f"if {self.g(c)}:")
            if q: self.r(o + 2, f"kon = {self.g(q[0].konec)}")
            self.r(o + 2, p)
        return True

    def sestav(self):
        m = self.model
        for f in m.funkce:
            self.rozsah_sber(f.rozsah)
            self.sber(f.vysledek)
        self.rozsah_sber(m.rozsah)
        for u in m.odmitnuti: self.sber(u.podm)
        for h, _ in m.vysledky: self.sber(h)
        for f in m.funkce:
            n = self.c(f, "f")
            self.r(0, f"{n}_c = {{}}")
            self.r(0, f"def {n}({', '.join('p_' + p for p, _ in f.parametry)}):")
            klic = ", ".join(f"id(p_{p})" if t.endswith("[]") else f"p_{p}" for p, t in f.parametry)
            self.r(1, f"klic = ({klic},)")
            self.r(1, f"if klic in {n}_c: return {n}_c[klic][0]")
            self.r(1, "m1 = {}")
            self.rozsah(f.rozsah, 1)
            if self.vynut(f.rozsah, 1): self.r(1, "vynut_()")
            self.r(1, f"h = {self.g(f.vysledek)}")
            self.r(1, f"{n}_c[klic] = (h, {', '.join('p_' + p for p, _ in f.parametry)})")
            self.r(1, "return h")
        self.r(0, f"def vypocet({', '.join('x_' + n for n, _ in m.vstupy)}):")
        for f in m.funkce: self.r(1, f"{self.c(f, 'f')}_c.clear()")
        self.r(1, "m1 = {}")
        self.rozsah(m.rozsah, 1)
        for i, u in sorted(enumerate(m.odmitnuti), key=lambda p: m.podle_velikosti.index(p[1])):
            c = self.g(u.podm)
            if self.pokryti:
                self.r(1, f"if {c}:")
                self.r(2, f"if MERIT[0]: MERIT[1] = {self.vzdalenost(u.podm, False)}")
                self.r(2, f"raise Odmitnuto({i})")
            else: self.r(1, f"if {c}: raise Odmitnuto({i})")
        if self.vynut(m.rozsah, 1): self.r(1, "vynut_()")
        self.r(1, f"ven = ({' '.join(f'lambda: {self.g(h)},' for h, _ in m.vysledky)})")
        self.r(1, "return [h() for h in ven] if JEN[0] is None else [ven[JEN[0]]()]")
        return "\n".join(self.radky)


def zapam(pamet: dict, klic, f):
    if klic not in pamet: pamet[klic] = f()
    return pamet[klic]


def cislo_dne(rok, mesic, den):
    try: return datetime.date(rok, mesic, den).toordinal()
    except ValueError: raise Selhani("neplatné datum") from None


def dni_v_mesici(rok, mesic):
    try: return calendar.monthrange(rok, mesic)[1]
    except (ValueError, IndexError): raise Selhani("neplatné datum") from None


def _datum_dne(n: int) -> datetime.date:
    try: return datetime.date.fromordinal(n)
    except (ValueError, OverflowError): raise Selhani("neplatné datum") from None


def rok_dne(n): return _datum_dne(n).year
def mesic_dne(n): return _datum_dne(n).month
def den_dne(n): return _datum_dne(n).day


def kod_znaku(s: str) -> int: return ord(s) if len(s) == 1 else -1


def je_cele_cislo(s: str) -> bool:
    """int.TryParse: číslice, případně znaménko a mezery kolem, a musí se vejít do int."""
    return bool(re.fullmatch(r"[+-]?[0-9]+", s.strip())) and -2 ** 31 <= int(s) < 2 ** 31


def jen_cislice(s: str) -> bool: return bool(s) and all("0" <= z <= "9" for z in s)


def serad(rada, klice):
    poradi = list(range(len(rada)))
    for klic, sestupne in reversed(klice): poradi.sort(key=klic, reverse=sestupne)       # řazení je stabilní, takže od posledního klíče
    return [rada[i] for i in poradi]


class BezVelikosti(dict):
    """Slovník, který nerozlišuje velikost písmen (StringComparer.OrdinalIgnoreCase)."""
    def __contains__(self, k): return super().__contains__(k.upper())
    def __getitem__(self, k): return super().__getitem__(k.upper())


class _Sledovany(list):
    """Seznam, který si pamatuje, které položky někdo četl."""
    def __init__(self, s):
        super().__init__(s)
        self.cteno: set = set()

    def __getitem__(self, i):
        self.cteno.add(i)
        return super().__getitem__(i)


class PrilisDlouhy(Exception): pass


class _Omezene(list):
    """Počítadlo kroků, které výpočet po překročení stropu přeruší."""
    strop = float("inf")

    def __setitem__(self, i, h):
        list.__setitem__(self, i, h)
        if h > self.strop: raise PrilisDlouhy()


class Vypocet:
    """Spustitelný model. `data(jméno, argumenty)` dodá načtená data starého kódu (viz most.py)."""

    def __init__(self, model, rezim, data, pokryti=False):
        self.model, self.rezim, self._data = model, rezim, data
        self._jen = [getattr(model, "poradi", 0)]     # který výstup se počítá; None = všechny
        A = self._A = REZIMY[rezim]
        kod = _Kod(model, rezim, pokryti)
        self.zdroj = kod.sestav()
        self.mista, self.zaokrouhleni = kod.mista, kod.zaokrouhleni
        self.rezimy = [e.a[2] for e in kod.zaokrouhleni]     # dá se přepnout a zkusit, co by udělal jiný směr
        self.vztahy, self.vztahy_e, self.cela = kod.vztahy, kod.vztahy_e, kod.cela
        self.znamenka: set = set()          # (porovnání, −1/0/1), kterých běh dosáhl
        self.pulky: set = set()             # zaokrouhlení, u kterých hodnota ležela přesně v půli
        self.vynucene: dict[int, bool] = {} # větev → výsledek podmínky, který se má předstírat
        self.vetve, self.pokryto = kod.vetve, [set() for _ in kod.vetve]
        pamet: dict = {}

        def vezmi(jmeno, *arg):
            klic = (jmeno, arg)
            if klic not in pamet:
                try: pamet[klic] = (True, self._preved(data(jmeno, arg), model.zdroje[jmeno]['vraci']))
                except DataChyba as e: pamet[klic] = (False, e)
            ok, h = pamet[klic]
            if not ok: raise h
            return h

        def selhala(jmeno, *arg):
            try: vezmi(jmeno, *arg)
            except DataChyba: return True
            return False

        def prvek(rada, i, misto):
            if not 0 <= i < len(rada): raise Selhani("index mimo řadu", misto)
            return rada[i]

        def uloz(rada, i, h, misto):
            if not 0 <= i < len(rada): raise Selhani("index mimo řadu", misto)
            rada[i] = h

        def nastav(rada, i, h, misto):
            rada = list(rada)
            uloz(rada, i, h, misto)
            return rada

        def s_mistem(f):
            def g(*a):
                try: return f(*a[:-1])
                except Selhani as e: raise Selhani(e.args[0], a[-1]) from None
            return g

        def nova_rada(n, h):
            if n < 0: raise Selhani("záporná délka pole")
            return [h] * n

        def ze_slovniku(s, k, misto):
            if k not in s: raise Selhani("klíč není v tabulce", misto)
            return s[k]

        def vyrez(s, od, n=None):
            if od < 0 or od > len(s) or (n is not None and (n < 0 or od + n > len(s))): raise Selhani("výřez mimo text")
            return s[od:] if n is None else s[od:od + n]

        self.preteklo: set = set()          # místa, kde se celé číslo při tomto běhu nevešlo do svého typu

        def cele(h, t, misto):
            od, do = V.MEZE[t]
            if od <= h <= do: return h
            if model.hlidat: raise Selhani("přetečení", misto)
            self.preteklo.add(misto)
            return od + (h - od) % (do - od + 1)

        def na_cele(h, z, t="int", misto=None):
            if z == "decimal" or rezim != "stroj" or h == h and abs(h) < 2 ** 63:
                n = A.na_cele(h, z)
                if rezim != "stroj" or V.MEZE[t][0] <= n <= V.MEZE[t][1]: return n
                if z == "decimal" or model.hlidat: raise Selhani("přetečení", misto)
            elif model.hlidat: raise Selhani("přetečení", misto)
            self.preteklo.add(misto)
            return V.MEZE["long" if t == "long" else "int"][0] if t in ("int", "long") else cele(int(h) if h == h and abs(h) < 2 ** 63 else 0, t, misto)

        self.cil, self.dalky = None, []

        def kryj(i, c, kdyz_ano, kdyz_ne):
            self.pokryto[i].add(bool(c))
            if i in self.vynucene: return self.vynucene[i]
            if self.cil is not None and self.cil[0] == i:
                d = 0.0 if bool(c) == self.cil[1] else (kdyz_ano if self.cil[1] else kdyz_ne)()
                if d not in self.dalky and len(self.dalky) < 400: self.dalky.append(d)
            return c

        def vztah(j, x, y):
            s = (x > y) - (x < y)
            self.znamenka.add((j, s))
            if self.cil is not None and self.cil == ("rovnost", j):
                d = float(x) - float(y)
                if s and not d: d = s * 1e-12        # rozdíl pod rozlišením float
                if d not in self.dalky and len(self.dalky) < 400: self.dalky.append(d)
            op = self.vztahy[j]
            return s < 0 if op == "<" else s <= 0 if op == "<=" else s > 0 if op == ">" else s >= 0 if op == ">=" else s == 0 if op == "==" else s != 0

        def dalka(op, x, y):
            d = float(x) - float(y)
            if op in ("<", "<="): return 0.0 if d < 0 or d == 0 and op == "<=" else d + 1e-9
            if op in (">", ">="): return 0.0 if d > 0 or d == 0 and op == ">=" else -d + 1e-9
            return abs(d) if op == "==" else 0.0 if d else 1e-9

        def mensi_vetsi(n, a, b):
            c = A.porovnej(a, b)
            return (a if c <= 0 else b) if n == "min" else (a if c >= 0 else b)

        soubory: dict = {}

        def soubor(cesta):
            if cesta not in soubory:
                try: s = Path(cesta).read_bytes().decode("utf-8-sig")
                except (OSError, UnicodeDecodeError): raise Selhani("soubor nejde přečíst") from None
                s = s.replace("\r\n", "\n").replace("\r", "\n")
                soubory[cesta] = s[:-1].split("\n") if s.endswith("\n") else s.split("\n") if s else []
            return soubory[cesta]

        def na_cislo(s, t):
            s = s.strip()
            if not re.fullmatch(r"[+-]?\d+" if t in CELE else r"[+-]?(\d+\.?\d*|\.\d+)", s): raise Selhani("text není číslo")
            return int(s) if t in CELE else A.z_textu(s, t)

        def agreguj(n, rada, t):
            if n == "Sum":
                h = 0 if t in CELE else A.z_celeho(0, t)
                for x in rada: h = h + x if t in CELE else A.plus(h, x, t)
                if rezim == "stroj" and t in CELE and not V.MEZE[t][0] <= h <= V.MEZE[t][1]: raise Selhani("přetečení")      # Sum hlídá vždycky
                return h
            if not rada: raise Selhani("prázdná řada")
            h = rada[0]
            for x in rada[1:]: h = mensi_vetsi("max" if n == "Max" else "min", h, x) if t not in CELE else (max if n == "Max" else min)(h, x)
            return h

        self.merit = [False, 0.0]           # při hledání platného vstupu: jak daleko je podmínka, která vstup odmítla
        self.kroky = [0]
        self._vynut = [True]
        self._jmenny = jmenny = {"VYNUT": self._vynut, "MERIT": self.merit, "JEN": self._jen, "C": self.cela, "vztah": vztah, "KROKY": self.kroky, "Z": self.rezimy, "K": [A.cislo(z, t) for z, t in kod.konstanty], "celedel": s_mistem(celedel), "zbytek": s_mistem(zbytek),
                  "deleno": s_mistem(A.deleno), "zbyt": s_mistem(A.zbyt), "Selhani": Selhani,
                  "Odmitnuto": Odmitnuto, "data": vezmi, "data_selhala": selhala, "prvek": prvek, "uloz": uloz, "nastav": nastav,
                  "nova_rada": nova_rada, "ze_slovniku": ze_slovniku, "vyrez": vyrez, "cele": cele, "na_cele": na_cele, "kryj": kryj, "dalka": dalka, "mensi_vetsi": mensi_vetsi,
                  "agreguj": agreguj, "cisloDne": cislo_dne, "soubor": soubor, "na_cislo": na_cislo,
                  "jen_cislice": jen_cislice, "je_cele_cislo": je_cele_cislo, "kod_znaku": kod_znaku, "zapam": zapam, "cesta": lambda *c: os.path.join(*c), "rozdel": lambda s, o: s.split(o), "dniVMesici": dni_v_mesici, "serad": serad, "rokDne": rok_dne, "mesicDne": mesic_dne, "denDne": den_dne}
        for n in ("plus", "minus", "krat", "mocni", "preved", "zaokr", "porovnej", "fce", "z_celeho"):
            jmenny[n] = getattr(A, n)
        if pokryti:
            def zaokr_sledovane(x, mist, zpusob, t, i, _z=A.zaokr):
                h = _z(x, mist, zpusob, t)
                if i not in self.pulky and not (isinstance(h, float) and not math.isfinite(h)):
                    d = x - h if isinstance(x, Decimal) and isinstance(h, Decimal) else Fraction(x) - Fraction(h)
                    # půlka, na které se pozná směr: „k sudé“ a „od nuly“ se liší jen u 2,5, ne u 3,5
                    if d and abs(Fraction(d)) * 2 * 10 ** mist == 1 and int(abs(Fraction(x)) * 10 ** mist) % 2 == 0: self.pulky.add(i)
                return h
            jmenny["zaokr"] = zaokr_sledovane
        self.cisla = jmenny["K"]
        exec(compile(self.zdroj, f"<model {rezim}>", "exec"), jmenny)
        self._f = jmenny["vypocet"]

    def _preved(self, h, t):
        """Data ze starého kódu (JSON) na hodnoty zvolené aritmetiky, podle typu v C#."""
        if h is None: return None
        t = holy_typ(t).rstrip("?")
        if isinstance(h, list): return [self._preved(x, prvek_typ(t)) for x in h]
        if isinstance(h, dict):
            if "s" in h: return h["s"]
            if "d" in h: return int(h["d"])                     # datum: pořadové číslo dne
            if "f" in h: return self._A.z_textu(h["f"], "double")
            if "slovnik" in h:
                klic = "string" if "<string" in t else "int"
                def na_klic(k):                                  # klíč z několika údajů (ntice) je v Pythonu tuple
                    return tuple(na_klic(x) for x in k["zaznam"].values()) if isinstance(k, dict) and "zaznam" in k else self._preved(k, "string" if isinstance(k, dict) else "decimal" if "." in str(k) else "int")
                klic = klic if klic == "string" else None
                d = {(self._preved(k, klic) if klic else na_klic(k)): self._preved(v, prvek_typ(t)) for k, v in h["slovnik"]}
                return BezVelikosti({k.upper(): v for k, v in d.items()}) if h.get("bezVelikosti") else d
            if "zaznam" in h:
                if t.startswith("("): return {jm: self._preved(v, typ) for (jm, typ), v in zip(typy_ntice(t).items(), h["zaznam"].values())}
                pole = self.model.typy.get(t, {}).get("pole", {})
                return {k: self._preved(v, pole[k]["t"]) for k, v in h["zaznam"].items() if k in pole}
        if isinstance(h, bool): return h
        return self._A.z_textu(h, "decimal") if t in V.NECELE else int(h)

    @contextmanager
    def jen_potrebne(self):
        """Počítá se jen to, na čem závisí výsledek (rychlejší); jinak všechno, co by spočítal C#."""
        self._vynut[0] = False
        try: yield
        finally: self._vynut[0] = True

    def jen_potrebne_vzdy(self): self._vynut[0] = False

    @contextmanager
    def jen_kratke(self, kroku: int):
        """Uvnitř se výpočet s víc než tolika kroky smyček přeruší a bere se jako nevhodný (rok 30000 místo částky 30000)."""
        puvodni = self.kroky
        self.kroky = self._jmenny["KROKY"] = _Omezene(puvodni)
        self.kroky.nejvic = kroku
        try: yield
        finally:
            puvodni[0] = self.kroky[0]
            self.kroky = self._jmenny["KROKY"] = puvodni

    def kratce(self, spocti, vstupy: list[str]):
        """Výsledek, nebo None, když by výpočet uvnitř jen_kratke trval moc dlouho."""
        if isinstance(self.kroky, _Omezene): self.kroky.strop = self.kroky[0] + self.kroky.nejvic
        try: return spocti(vstupy)
        except PrilisDlouhy: return None

    def jak_daleko(self, vstupy: list[str]) -> tuple:
        """(kolikáté odmítnutí vstup zastavilo, jak daleko od jeho podmínky je); platný vstup je (konec, 0). Větší pořadí je lepší."""
        self.merit[:] = [True, 0.0]
        if isinstance(self.kroky, _Omezene): self.kroky.strop = self.kroky[0] + self.kroky.nejvic
        try: druh, h = self.spocti_vse(vstupy)
        except (ValueError, OverflowError, TypeError, PrilisDlouhy): return 0, float("inf")
        finally: self.merit[0] = False
        if druh == "hodnota": return len(self.model.odmitnuti), 0.0
        if druh != "odmitnuto": return 0, float("inf")
        poradi = [u for u in self.model.podle_velikosti if u in self.model.odmitnuti]
        return poradi.index(self.model.odmitnuti[h]), self.merit[1]

    def pro(self, poradi: int):
        """Tentýž výpočet, ze kterého zajímá jen jeden výstup."""
        self._jen[0] = poradi
        return self

    def spocti_vse(self, vstupy: list[str]):
        """Jako spocti, ale hodnotou je seznam výsledků všech výstupů."""
        self._jen[0], puvodni = None, self._jen[0]
        try: return self._spocti(vstupy)
        finally: self._jen[0] = puvodni

    def uzita(self, vstupy: list[str]):
        """Výsledek a čísla, celá čísla a zaokrouhlení z kódu, na kterých u těchto vstupů závisí."""
        puvodni = {n: self._jmenny[n] for n in ("K", "C", "Z")}
        stopy = {n: _Sledovany(s) for n, s in puvodni.items()}
        self._jmenny.update(stopy)
        try: h = self.spocti(vstupy)
        finally: self._jmenny.update(puvodni)
        return h, {n: s.cteno for n, s in stopy.items()}

    def vzdalenosti(self, vstupy: list[str], vetev, vysledek) -> list[float]:
        """Jak daleko byla podmínka větve pokaždé, když na ni výpočet narazil, od žádaného výsledku (vzestupně).
        Pro vetev = "rovnost" rozdíl obou stran porovnání číslo `vysledek` (se znaménkem, od nejmenšího)."""
        self.cil, self.dalky = (vetev, vysledek), []
        if isinstance(self.kroky, _Omezene): self.kroky.strop = self.kroky[0] + self.kroky.nejvic
        try:
            druh, _ = self.spocti_vse(vstupy)
            staci = druh == "hodnota" or vetev == "rovnost" and druh == "odmitnuto"
            return sorted(self.dalky, key=abs) if staci and self.dalky else [float("inf")]
        except PrilisDlouhy: return [float("inf")]
        finally: self.cil = None

    def spocti(self, vstupy: list[str]):
        """Vrátí ("hodnota", [čísla]) / ("odmitnuto", pořadí) / ("spadne", důvod)."""
        druh, h = self._spocti(vstupy)
        return druh, h[0] if druh == "hodnota" else h

    def _spocti(self, vstupy: list[str]):
        arg = []
        for (n, t), h in zip(self.model.vstupy, vstupy):
            if t == "string": arg.append(h)
            elif t == "bool": arg.append(h == "true")
            elif t in CELE: arg.append(int(h))
            else: arg.append(self._A.z_textu(h, t))
        try:
            h = self._f(*arg)
        except Odmitnuto as e: return "odmitnuto", e.poradi
        except Selhani as e: return "spadne", (e.args[0], e.args[1] if len(e.args) > 1 else None)
        except DataChyba as e: return "spadne", (f"zdroj dat skončil chybou {e}", None)
        return "hodnota", [[Fraction(y) for y in x] if isinstance(x, list) else [Fraction(x)] for x in h]
