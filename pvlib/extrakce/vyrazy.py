"""Výrazy modelu. Neměnné uzly; stejný výraz je vždy tentýž objekt.

`t` je typ v C# („int“, „decimal“, „double“, „bool“, „string“, „decimal[]“, jméno třídy).
Podle něj se pozná, kde starý kód počítá celočíselně, v decimal a v double.
"""
from __future__ import annotations

from fractions import Fraction

MEZE = {"int": (-2 ** 31, 2 ** 31 - 1), "long": (-2 ** 63, 2 ** 63 - 1), "short": (-2 ** 15, 2 ** 15 - 1), "byte": (0, 255),
        "uint": (0, 2 ** 32 - 1), "sbyte": (-128, 127), "ushort": (0, 2 ** 16 - 1)}      # co se do celočíselného typu vejde
CELE = set(MEZE)
NECELE = {"decimal", "double", "float"}
CISLA = CELE | NECELE


class E:
    __slots__ = ("op", "a", "t", "id")
    _sklad: dict = {}

    def __new__(cls, op, a, t):
        klic = (op, tuple((type(x).__name__, x) if not isinstance(x, E) else x.id for x in a), t)
        e = cls._sklad.get(klic)
        if e is None:
            e = object.__new__(cls)
            e.op, e.a, e.t, e.id = op, tuple(a), t, len(cls._sklad)
            cls._sklad[klic] = e
        return e

    def __hash__(self):
        return self.id

    def __eq__(self, jine):
        return self is jine

    def __repr__(self):
        return f"{self.op}({', '.join(map(repr, self.a))})"


def konst(v, t):
    if t in NECELE and not isinstance(v, Fraction):
        v = Fraction(v)
    return E("konst", (v,), t)


ANO, NE = konst(True, "bool"), konst(False, "bool")
NIC = E("konst", (None,), "nic")


def je_konst(e):
    return e.op == "konst"


def deti(e):
    return [x for x in e.a if isinstance(x, E)]


def _oba(a, b):
    return je_konst(a) and je_konst(b) and a.a[0] is not None and b.a[0] is not None


def _deleni(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def bin_(op, a, b, t):
    """Aritmetika: + - * / %. U celých čísel je / dělení s oříznutím k nule."""
    if t in CISLA and _oba(a, b) and t != "double" and t != "float":
        x, y = a.a[0], b.a[0]
        if op in "+-*":
            h = x + y if op == "+" else x - y if op == "-" else x * y
            if t in CELE and not MEZE[t][0] <= h <= MEZE[t][1]: return E(op, (a, b), t)       # přetečení ať je vidět
            return konst(h, t)
        if op == "/" and y != 0: return konst(_deleni(x, y) if t in CELE else Fraction(x) / y, t)
    if t in CISLA:
        if op == "+" and je_konst(a) and a.a[0] == 0: return b
        if op in "+-" and b.op == "neg": return bin_("-" if op == "+" else "+", a, b.a[0], t)
        if op == "+" and t in CELE and je_konst(a) and not je_konst(b): a, b = b, a
        if op in "+-" and je_konst(b) and b.a[0] == 0: return a
        if op == "*" and je_konst(a) and a.a[0] == 1: return b
        if op in "*/" and je_konst(b) and b.a[0] == 1: return a
        if t in CELE and op in "+-" and je_konst(b):
            c = b.a[0] if op == "+" else -b.a[0]
            if a.op in "+-" and len(a.a) == 2 and je_konst(a.a[1]):
                c += a.a[1].a[0] if a.op == "+" else -a.a[1].a[0]
                a = a.a[0]
                if c == 0: return a
            if c < 0: return E("-", (a, konst(-c, t)), t)
            return E("+", (a, konst(c, t)), t)
        if t in CELE and op == "-" and a is b: return konst(0, t)
        if t in CELE and op == "-":                          # rozdíl dvou dat: DayNumber je pořadové číslo − 1, jedničky se odečtou
            (p, c), (q, d) = _bez_posunu(a), _bez_posunu(b)
            if (c or d) and all(x.op == "fce" and x.a[0] == "cisloDne" for x in (p, q)): return bin_("+", E("-", (p, q), t), konst(c - d, t), t)
    return E(op, (a, b), t)


def _bez_posunu(e):
    """x + 3 → (x, 3)"""
    if e.op in ("+", "-") and len(e.a) == 2 and je_konst(e.a[1]): return e.a[0], e.a[1].a[0] if e.op == "+" else -e.a[1].a[0]
    return e, 0


_OPACNE = {"<": ">=", "<=": ">", ">": "<=", ">=": "<", "==": "!=", "!=": "=="}
ZRCADLO = {"<": ">", "<=": ">=", ">": "<", ">=": "<=", "==": "==", "!=": "!="}


def _jen_konstanty(e):
    if e.op == "def": return _jen_konstanty(e.a[0].vyraz)
    return je_konst(e) or e.op == "kdyz" and _jen_konstanty(e.a[1]) and _jen_konstanty(e.a[2])


def _pres_vetve(op, e, b):
    if e.op == "def": e = e.a[0].vyraz
    return cmp_(op, e, b) if je_konst(e) else kdyz(e.a[0], _pres_vetve(op, e.a[1], b), _pres_vetve(op, e.a[2], b))


def _maly_pocet(e, listu=16):
    """1 + (1, když je partner; jinak 0) → větvení s hotovými čísly; None, když to není součet pár podmíněných čísel."""
    def rozepis(e):
        if e.op == "def": return rozepis(e.a[0].vyraz)
        if je_konst(e): return e
        if e.op == "kdyz":
            x, y = rozepis(e.a[1]), rozepis(e.a[2])
            return None if x is None or y is None else kdyz(e.a[0], x, y)
        if e.op == "+":
            x, y = rozepis(e.a[0]), rozepis(e.a[1])
            return None if x is None or y is None else secti(x, y)
        return None

    def secti(x, y):
        if x.op == "kdyz": return kdyz(x.a[0], secti(x.a[1], y), secti(x.a[2], y))
        if y.op == "kdyz": return kdyz(y.a[0], secti(x, y.a[1]), secti(x, y.a[2]))
        return bin_("+", x, y, e.t)

    def pocet(e): return 1 if e.op != "kdyz" else pocet(e.a[1]) + pocet(e.a[2])
    if e.op == "def": e = e.a[0].vyraz
    if e.op not in ("+", "kdyz") or _podminenych(e) > 4: return None
    h = rozepis(e)
    return h if h is not None and pocet(h) <= listu else None


def _podminenych(e) -> int:
    if e.op == "def": return _podminenych(e.a[0].vyraz)
    return 0 if je_konst(e) else 1 + _podminenych(e.a[1]) + _podminenych(e.a[2]) if e.op == "kdyz" else _podminenych(e.a[0]) + _podminenych(e.a[1]) if e.op == "+" else 99


def _neprazdna(r):
    """Má řada aspoň jeden prvek? (Seznam chyb, který se plní a pak se jen zeptá, jestli něco obsahuje.)"""
    if r.op == "pripoj": return ANO
    if r.op == "radaPrvku": return ANO if r.a else NE
    if r.op == "kdyz":
        x, y = _neprazdna(r.a[1]), _neprazdna(r.a[2])
        return nebo(a_(r.a[0], x), y if x is ANO else a_(ne(r.a[0]), y))
    if r.op == "def": return _neprazdna(r.a[0].vyraz) if r.a[0].vyraz.op in ("kdyz", "pripoj", "radaPrvku") else E("cmp", (">", E("delka", (r,), "int"), konst(0, "int")), "bool")
    return E("cmp", (">", E("delka", (r,), "int"), konst(0, "int")), "bool")


def cmp_(op, a, b):
    if a.op == "delka" and je_konst(b) and a.a[0].op in ("kdyz", "def") and (op, b.a[0]) in ((">", 0), ("!=", 0), (">=", 1), ("==", 0), ("<=", 0), ("<", 1)):
        h = _neprazdna(a.a[0])
        return h if op in (">", "!=", ">=") else ne(h)
    if a.op == "obj" or b.op == "obj":
        stejne = a is b
        if a.op == "obj" and b.op == "obj" or NIC in (a, b):
            return ANO if (stejne if op == "==" else not stejne) else NE
    if je_konst(a) and je_konst(b):
        x, y = a.a[0], b.a[0]
        if x is None or y is None:
            r = (x is None and y is None)
            return ANO if (r if op == "==" else not r) else NE
        r = {"<": lambda: x < y, "<=": lambda: x <= y, ">": lambda: x > y, ">=": lambda: x >= y,
             "==": lambda: x == y, "!=": lambda: x != y}[op]()
        return ANO if r else NE
    if a is b and a.t not in ("double", "float"):
        return ANO if op in ("==", "<=", ">=") else NE
    if a.t in CELE and je_konst(b) and (pocet := _maly_pocet(a)) is not None: return _pres_vetve(op, pocet, b)
    if b.t in CELE and je_konst(a) and (pocet := _maly_pocet(b)) is not None: return _pres_vetve(ZRCADLO[op], pocet, a)
    if je_konst(b) and b.a[0] is not None:          # kód chyby: porovnání větvení, které dává jen čísla
        v = a.a[0].vyraz if a.op == "def" else a
        if v.op == "kdyz" and _jen_konstanty(v): return _pres_vetve(op, v, b)
    if a.t == "bool" and op in ("==", "!=") and je_konst(b):
        return a if (b.a[0] == (op == "==")) else ne(a)
    if je_konst(a) and not je_konst(b):
        a, b, op = b, a, ZRCADLO[op]
    return E("cmp", (op, a, b), "bool")


def ne(a):
    if a is ANO: return NE
    if a is NE: return ANO
    if a.op == "ne": return a.a[0]
    if a.op == "cmp": return E("cmp", (_OPACNE[a.a[0]], a.a[1], a.a[2]), "bool")
    if a.op == "a": return nebo(*[ne(x) for x in a.a])
    if a.op == "nebo": return a_(*[ne(x) for x in a.a])
    return E("ne", (a,), "bool")


def _spoj(op, neutral, pohlti, casti):
    ven = []
    for x in casti:
        for y in (x.a if x.op == op else (x,)):
            if y is pohlti: return pohlti
            if y is not neutral and y not in ven: ven.append(y)
    if not ven: return neutral
    # x = A už říká, že x ≠ B; a naopak „x = A nebo x ≠ B“ je jen x ≠ B
    silny, slaby = ("==", "!=") if op == "a" else ("!=", "==")
    pevne = {y.a[1]: y.a[2] for y in ven if y.op == "cmp" and y.a[0] == silny and je_konst(y.a[2]) and y.a[2].a[0] is not None}
    if pevne:
        if any(y.op == "cmp" and y.a[0] == silny and y.a[1] in pevne and je_konst(y.a[2]) and y.a[2].a[0] != pevne[y.a[1]].a[0] for y in ven): return pohlti
        ven = [y for y in ven if not (y.op == "cmp" and y.a[0] == slaby and y.a[1] in pevne and je_konst(y.a[2]) and y.a[2].a[0] is not None
                                      and y.a[2].a[0] != pevne[y.a[1]].a[0])]
    if any(ne(y) in ven for y in ven if y.op in ("cmp", "ne")): return pohlti
    return ven[0] if len(ven) == 1 else E(op, ven, "bool")


def a_(*casti):
    ven = _spoj("a", ANO, NE, casti)
    if ven.op != "a": return ven
    jiste = [c for c in ven.a if c.op == "cmp"]
    if _vylucuji_se(jiste): return NE
    nove = []
    zbytecne = _slabsi(jiste, True)
    for c in (c for c in ven.a if c not in zbytecne):                                          # (x < 1 nebo x ≥ 5) a x < 5 → x < 1 a x < 5
        if c.op == "nebo" and jiste:
            zbyle = [y for y in c.a if not _vylucuji_se([*jiste, *(y.a if y.op == "a" else (y,))])]
            if len(zbyle) < len(c.a): c = nebo(*zbyle)
        nove.append(c)
    return ven if len(nove) == len(ven.a) and all(x is y for x, y in zip(nove, ven.a)) else a_(*nove)


def _vylucuji_se(casti) -> bool:
    """x ≥ 10 a zároveň x < 5: meze téhož čísla, které najednou platit nemůžou."""
    meze: dict = {}                                          # výraz → [(dolní mez, ostře?), (horní mez, ostře?)]
    for c in casti:
        if c.op != "cmp" or c.a[0] == "!=" or not je_konst(c.a[2]) or c.a[1].t not in CISLA or c.a[2].a[0] is None: continue
        op, x, k = c.a[0], c.a[1], Fraction(c.a[2].a[0])
        dole, nahore = meze.setdefault(x.id, [None, None])
        if op in (">", ">=", "=="): dole = max(dole or (k, 0), (k, int(op == ">")))
        if op in ("<", "<=", "=="): nahore = min(nahore or (k, 0), (k, -int(op == "<")))
        meze[x.id] = [dole, nahore]
        if dole and nahore and (dole[0] > nahore[0] or dole[0] == nahore[0] and (dole[1] or nahore[1])): return True
    return False


def _slabsi(casti, a: bool) -> list:
    """x ≤ 0 a x < 0: první podmínka je zbytečná. U „nebo“ je naopak zbytečná ta přísnější."""
    podle: dict = {}
    for c in casti:
        if c.op == "cmp" and c.a[0] != "!=" and je_konst(c.a[2]) and c.a[1].t in CISLA and c.a[2].a[0] is not None: podle.setdefault(c.a[1].id, []).append(c)
    ven = []
    for stejne in podle.values():
        for x in stejne:
            for y in stejne:
                if x is not y and x not in ven and y not in ven and _plyne(x, y): ven.append(y if a else x)
    return ven


def _plyne(x, y) -> bool:
    """Když platí x, platí i y (obě porovnávají totéž číslo s konstantou)."""
    (op, _, k), (oq, _, m) = x.a, y.a
    k, m = Fraction(k.a[0]), Fraction(m.a[0])
    if op == "==": return {"<": k < m, "<=": k <= m, ">": k > m, ">=": k >= m, "==": k == m}[oq]
    if op[0] != oq[0] or oq == "==": return False
    return k == m and (op == oq or len(op) == 1) or (k < m if op[0] == "<" else k > m)


def nebo(*casti):
    ven = _spoj("nebo", NE, ANO, casti)
    if ven.op != "nebo" or not (zbytecne := _slabsi(ven.a, False)): return ven
    return nebo(*[c for c in ven.a if c not in zbytecne])


def kdyz(c, a, b):
    if c is ANO or a is b: return a
    if c is NE: return b
    if c.op == "ne": return kdyz(c.a[0], b, a)
    if a is ANO and b is NE: return c
    if a is NE and b is ANO: return ne(c)
    if a.t == "bool" and b is NE: return a_(c, a)
    if a.t == "bool" and a is ANO: return nebo(c, b)
    if a.t == "bool" and a is NE: return a_(ne(c), b)
    if a.t == "bool" and b is ANO: return nebo(ne(c), a)
    if a.t == "bool" and all(x in (c.a if c.op == "a" else (c,)) for x in (a.a if a.op == "a" else (a,))): return nebo(c, b)      # (p a X), pak X → stačí p a X
    if b.op == "kdyz" and b.a[2] is a: return kdyz(a_(ne(c), b.a[0]), b.a[1], a)
    # uvnitř větve už podmínka platí
    if a.op == "kdyz" and a.a[0] is c: a = a.a[1]
    if b.op == "kdyz" and b.a[0] is c: b = b.a[2]
    if a is b: return a
    return E("kdyz", (c, a, b), a.t if a is not NIC else b.t)


def obsahuje(e, co, _videno=None) -> bool:
    """Je uzel `co` (nebo některý z množiny) uvnitř e? Do definic nevstupuje."""
    videno = set()
    fronta = [e]
    while fronta:
        x = fronta.pop()
        if x.id in videno: continue
        videno.add(x.id)
        if x is co or (callable(co) and co(x)): return True
        fronta += deti(x)
    return False


def nahrad(e, mapa, pamet=None):
    """Nahradí uzly podle mapy (uzel → uzel) a výraz znovu složí."""
    pamet = {} if pamet is None else pamet
    if e in mapa: return mapa[e]
    if e.id in pamet: return pamet[e.id]
    if not deti(e):
        r = e
    else:
        r = sloz(e.op, [nahrad(x, mapa, pamet) if isinstance(x, E) else x for x in e.a], e.t)
    pamet[e.id] = r
    return r


def sloz(op, a, t):
    if op in ("+", "-", "*", "/", "%"): return bin_(op, a[0], a[1], t)
    if op == "cmp": return cmp_(*a)
    if op == "ne": return ne(a[0])
    if op == "a": return a_(*a)
    if op == "nebo": return nebo(*a)
    if op == "kdyz": return kdyz(*a)
    if op in ("nejaky", "existuje") and a[1] is NE: return NE
    if op == "mez" and _oba(a[0], a[1]): return konst(max(a[0].a[0], a[1].a[0]), t)
    return E(op, a, t)
