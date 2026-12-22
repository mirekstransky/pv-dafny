"""Vstupy, na kterých se model porovnává se starým kódem, a výběr kontrolních příkladů.

Všechno je opakovatelné: rozsahy a hranice se odvozují z podmínek v kódu,
losuje se vlastním generátorem s pevným začátkem a pořadí je dané.
"""
from __future__ import annotations

import calendar
import datetime
import math
import re
from fractions import Fraction
from pathlib import Path

from . import vyrazy as V
from .vyrazy import CELE, E, NECELE

NEZNAMY = "NEEXISTUJE"


class Nahoda:
    """Vlastní generátor (xorshift64*), aby výsledek nezávisel na verzi Pythonu."""
    def __init__(self, zacatek=1): self.s = (zacatek * 0x9E3779B97F4A7C15 + 1) & (2 ** 64 - 1)

    def cele(self, od: int, do: int) -> int:
        x = self.s
        x ^= x >> 12; x ^= (x << 25) & (2 ** 64 - 1); x ^= x >> 27
        self.s = x
        return od + ((x * 0x2545F4914F6CDD1D) & (2 ** 64 - 1)) % (do - od + 1)

    def vyber(self, z): return z[self.cele(0, len(z) - 1)]


# -- lineární podmínky na vstupy ---------------------------------------------------

def linearni(e, volne_indexy=False):
    """e = Σ cᵢ·vstupᵢ + k → ({vstup: c}, k); jinak None."""
    o, a = e.op, e.a
    if o == "konst": return ({}, Fraction(a[0])) if isinstance(a[0], (int, Fraction)) and not isinstance(a[0], bool) else None
    if o == "vstup": return ({a[0]: Fraction(1)}, Fraction(0)) if e.t in V.CISLA else None
    if o == "def": return linearni(a[0].vyraz, volne_indexy)
    if o in ("prom", "sek") and volne_indexy: return {}, Fraction(0)
    if o == "prevod" and (e.t in NECELE or a[0].t in CELE): return linearni(a[0], volne_indexy)
    if o == "neg":
        x = linearni(a[0], volne_indexy)
        return x and ({n: -c for n, c in x[0].items()}, -x[1])
    if o in ("+", "-"):
        x, y = linearni(a[0], volne_indexy), linearni(a[1], volne_indexy)
        if x is None or y is None: return None
        z = 1 if o == "+" else -1
        c = dict(x[0])
        for n, k in y[0].items(): c[n] = c.get(n, 0) + z * k
        return {n: k for n, k in c.items() if k}, x[1] + z * y[1]
    if o in ("*", "/"):
        x, y = linearni(a[0], volne_indexy), linearni(a[1], volne_indexy)
        if x is None or y is None: return None
        if o == "*" and not x[0]: x, y = y, x
        if y[0] or (o == "/" and (y[1] == 0 or e.t in CELE)): return None
        k = y[1] if o == "*" else 1 / y[1]
        return {n: c * k for n, c in x[0].items() if c * k}, x[1] * k
    return None


def atomy(podm):
    """Jednotlivá porovnání uvnitř podmínky."""
    ven, fronta = [], [podm]
    while fronta:
        x = fronta.pop(0)
        if x.op == "cmp":
            if x not in ven: ven.append(x)
        elif x.op in ("a", "nebo", "ne"): fronta += V.deti(x)
    return ven


def _cisla_vetvi(e) -> list | None:
    """Čísla, mezi kterými hodnota podle podmínek vybírá; None, když to nejsou jen čísla."""
    while e.op == "def" or e.op == "prevod" and e.a[0].op in ("def", "kdyz"): e = e.a[0].vyraz if e.op == "def" else e.a[0]
    if V.je_konst(e) and e.t in V.CISLA: return [e]
    if e.op != "kdyz": return None
    x, y = _cisla_vetvi(e.a[1]), _cisla_vetvi(e.a[2])
    return None if x is None or y is None else x + [z for z in y if z not in x]


def _rozvin_tabulky(at):
    """hodnota ≥ Tabulka[i] nebo hodnota ≥ (5, když …; jinak 6) → jedno porovnání pro každé číslo."""
    for strana in (1, 2):
        listy = _cisla_vetvi(at.a[strana])
        if listy and len(listy) > 1:
            ven = [E("cmp", (at.a[0], *(y if i == strana else at.a[i] for i in (1, 2))), "bool") for y in listy[:25]]
            return [z for x in ven for z in _rozvin_tabulky(x)]
    tab = next((x for x in _uzly(at) if x.op == "prvek" and x.a[0].op == "radaPrvku" and x.a[0].a and all(V.je_konst(y) for y in x.a[0].a)), None)
    if tab is None: return [at]
    ven = [V.nahrad(at, {tab: y}) for y in tab.a[0].a[:25]]
    return [x for x in ven if x.op == "cmp"]


def linearni_atom(at):
    """c·vstupy op k (konstanta vpravo), nebo None."""
    op, x, y = at.a
    if x.t not in V.CISLA or y.t not in V.CISLA: return None
    d = linearni(E("-", (x, y), "decimal"))
    if d is None or not d[0]: return None
    return op, d[0], -d[1]


def _uzly_funkce(f) -> list:
    ven, videno = [], set()

    def rozsah(r):
        koreny = [d.vyraz for d in r.definice]
        for q in r.smycky:
            koreny += [x for s in q.stavy for x in (s.zacatek, s.dalsi, s.clen) if x is not None]
            koreny += rozsah(q.telo)
        return koreny
    fronta = [f.vysledek, *rozsah(f.rozsah)]
    while fronta:
        x = fronta.pop(0)
        if x.id in videno: continue
        videno.add(x.id)
        ven.append(x)
        fronta += V.deti(x)
    return ven


def vsechny_podminky(model):
    """Podmínky, na kterých závisí průběh výpočtu: odmítnutí a větve (i uvnitř smyček a funkcí)."""
    odm, vetve, videno = [u.podm for u in model.odmitnuti], [], set()

    def projdi(e):
        fronta = [e]
        while fronta:
            x = fronta.pop(0)
            if x is None or x.id in videno: continue
            videno.add(x.id)
            if x.op == "kdyz": vetve.append(x.a[0])
            if x.op == "volani":                    # podmínky uvnitř funkce, vyjádřené jejími argumenty
                dosad = {E("par", (x.a[0], p), t): y for (p, t), y in zip(x.a[0].parametry, x.a[1:])}
                for y in _uzly_funkce(x.a[0]):
                    if y.op == "kdyz": vetve.append(V.nahrad(y.a[0], dosad))
            if x.op == "fce" and x.a[0] in ("min", "max"): vetve.append(E("cmp", ("<", x.a[1], x.a[2]), "bool"))
            fronta += V.deti(x)

    def rozsah(r):
        for d in r.definice: projdi(d.vyraz)
        for q in r.smycky:
            for x in (q.od, q.konec, q.dokud, getattr(q, "zastav", None)): projdi(x)
            for x in (q.dokud, getattr(q, "zastav", None)):
                if x is not None and not V.je_konst(x): vetve.append(x)
            for s in q.stavy:
                for x in (s.zacatek, s.dalsi, s.clen): projdi(x)
            rozsah(q.telo)
    rozsah(model.rozsah)
    for f in model.funkce:
        rozsah(f.rozsah)
        projdi(f.vysledek)
    for h, _ in model.vysledky: projdi(h)
    for p in odm: projdi(p)
    return odm, vetve


# -- obory vstupů ---------------------------------------------------------------------

class Obor:
    def __init__(self, jmeno, t):
        self.jmeno, self.t, self.hodnoty = jmeno, t, None
        self.krok = Fraction(1) if t in CELE else Fraction(1, 100)
        self.dole = self.nahore = None        # platné meze, když jdou z podmínek zjistit
        self.dole_z_kodu = self.nahore_z_kodu = False
        self.konstanty: list[Fraction] = []   # čísla, se kterými kód vstup porovnává
        self.vycet: list[Fraction] = []       # jediné povolené hodnoty (kód odmítá všechno, co není v seznamu)
        self.bezne = None                     # užší rozsah, když jsou platné meze nesmyslně široké (rok 1 až 9999)


def _udaje_z_dat(slozka: Path):
    texty, cisla = [], []
    for s in sorted(slozka.rglob("*")):
        if not s.is_file() or s.stat().st_size > 2_000_000: continue
        try: obsah = s.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError: obsah = s.read_text(encoding="cp1250", errors="replace")
        for x in re.split(r"[;,\t\r\n|\"]+", obsah):
            x = x.strip()
            if re.fullmatch(r"-?\d{1,6}", x):
                if int(x) not in cisla: cisla.append(int(x))
            elif x and len(x) <= 40 and not re.fullmatch(r"[-+\d.,% ]+", x) and x not in texty: texty.append(x)
    return texty[:300], sorted(cisla)[:800]


def _projdi_vse(model, vsechny_vystupy=False):
    videno, ven = set(), []
    def projdi(e):
        fronta = [e]
        while fronta:
            x = fronta.pop(0)
            if x is None or x.id in videno: continue
            videno.add(x.id)
            ven.append(x)
            fronta += V.deti(x)
    def rozsah(r):
        for d in r.definice: projdi(d.vyraz)
        for q in r.smycky:
            for x in (q.od, q.konec, q.dokud, getattr(q, "zastav", None)): projdi(x)
            for s in q.stavy:
                for x in (s.zacatek, s.dalsi, s.clen): projdi(x)
            rozsah(q.telo)
    for u in model.odmitnuti: projdi(u.podm)
    rozsah(model.rozsah)
    for f in model.funkce:
        rozsah(f.rozsah)
        projdi(f.vysledek)
    for h in [h for h, _ in model.vysledky] if vsechny_vystupy else [model.vysledek]: projdi(h)
    return ven


def _slovo(znaky: list[str], nahoda: Nahoda) -> str:
    """Náhodný text ze znaků, na které se kód ptá; jeden znak převažuje, aby vznikaly i delší stejné úseky."""
    hlavni = nahoda.vyber(znaky)
    return "".join(hlavni if nahoda.cele(0, 99) < 60 else nahoda.vyber(znaky) for _ in range(nahoda.cele(0, 45) if nahoda.cele(0, 1) else nahoda.cele(0, 8)))


def _jen_vstup(e):
    """Text odvozený z jediného textového vstupu (velká písmena, oříznutí) → jméno vstupu."""
    while e.op == "fce" and e.a[0] in ("velka", "mala", "orez", "nahrad", "doplnZleva") or e.op == "def": e = e.a[1] if e.op == "fce" else e.a[0].vyraz
    return e.a[0] if e.op == "vstup" and e.t == "string" else None


def _cislicove(vse, ven, most) -> dict:
    """Textové vstupy, které musí být z číslic (PSČ, číslo produktu) → vyhovující hodnoty: správná délka, začátky z dat."""
    def zaklad(e):
        while e.op == "prvek" or e.op == "fce" and e.a[0] == "vyrez": e = e.a[0] if e.op == "prvek" else e.a[1]
        return _jen_vstup(e.a[0] if e.op == "znaky" else e)
    jmena = list(dict.fromkeys(n for x in vse if x.op == "fce" and x.a[0] == "jenCislice" and (n := zaklad(x.a[1]))))
    hotove = {}
    for n in jmena:
        delky, zacatky, mezery = [], [""], False
        for x in vse:
            if x.op == "cmp":
                for p, q in ((x.a[1], x.a[2]), (x.a[2], x.a[1])):
                    if p.op == "fce" and p.a[0] == "delkaTextu" and _jen_vstup(p.a[1]) == n and V.je_konst(q) and 0 < q.a[0] < 40 and q.a[0] not in delky: delky.append(int(q.a[0]))
            if x.op == "fce" and x.a[0] == "zacina" and _jen_vstup(x.a[1]) == n:
                h = [x.a[2].a[0]] if V.je_konst(x.a[2]) else [y["s"] for y in _udaje_pole(x.a[2], most) if isinstance(y, dict) and "s" in y] if x.a[2].op == "clen" else []
                zacatky += [z for z in h if re.fullmatch(r"\d*", z) and z not in zacatky]
            if x.op == "fce" and x.a[0] == "nahrad" and _jen_vstup(x.a[1]) == n and x.a[2].a[0] == " ": mezery = True
        nah, hodnoty = Nahoda(13), []
        for z in zacatky * 3 if len(zacatky) > 5 else zacatky * 8:
            for d in delky or [6]:
                if len(z) > d: continue
                h = z + "".join(str(nah.cele(0, 9)) for _ in range(d - len(z)))
                if mezery and nah.cele(0, 3) == 0: h = h[:3] + " " + h[3:]
                if h not in hodnoty: hodnoty.append(h)
        hotove[n] = hodnoty[:120]
    return hotove


def obory(model, most, slozka: Path) -> list[Obor]:
    from .vypocet import DataChyba
    ven = {n: Obor(n, t) for n, t in model.vstupy}
    vse = _projdi_vse(model, vsechny_vystupy=True)
    texty_dat, cisla_dat = _udaje_z_dat(slozka)
    meze: list = []                        # (op, {vstup: c}, k): platný vstup to splňuje
    for u in model.odmitnuti:
        for x in (u.podm.a if u.podm.op == "nebo" else (u.podm,)):
            a = linearni_atom(x) if x.op == "cmp" else None
            if a: meze.append((V._OPACNE[a[0]], a[1], a[2]))
        casti = u.podm.a if u.podm.op == "a" else ()
        if len(casti) > 1 and all(x.op == "cmp" and x.a[0] == "!=" and x.a[1] is casti[0].a[1] and V.je_konst(x.a[2]) for x in casti):
            a = linearni_atom(casti[0])
            if a and len(a[1]) == 1 and casti[0].a[1].op == "vstup": ven[casti[0].a[1].a[0]].vycet = [Fraction(x.a[2].a[0]) for x in casti]
    vsechna = [y for y in vse if y.op == "cmp"]
    for y in [at for p in vsechny_podminky(model)[1] for at in atomy(p)]:
        if y not in vsechna: vsechna.append(y)
    for x in [z for y in vsechna for z in _rozvin_tabulky(y)]:
        a = linearni_atom(x)
        if a and len(a[1]) == 1:
            (n, c), = a[1].items()
            if a[2] / c not in ven[n].konstanty: ven[n].konstanty.append(a[2] / c)
        for p, q in ((x.a[1], x.a[2]), (x.a[2], x.a[1])):
            n = _jen_vstup(p)
            if n and V.je_konst(q) and q.a[0]:
                o = ven[n]
                o.hodnoty = (o.hodnoty or []) + ([q.a[0]] if q.a[0] not in (o.hodnoty or []) else [])
    for x in vse:
        if x.op == "cmp":                       # složený text (kód + „-“ + číslo) se porovnává s konstantou: zkusí se její části
            for p, q in ((x.a[1], x.a[2]), (x.a[2], x.a[1])):
                if p.op == "fce" and p.a[0] == "kodZnaku" and p.a[1].op == "fce" and p.a[1].a[0] == "vyrez" and V.je_konst(q) and 32 <= q.a[0] < 127 and (n := _jen_vstup(p.a[1].a[1])):
                    z = chr(int(q.a[0]))
                    ven[n].hodnoty = list(dict.fromkeys([*(ven[n].hodnoty or []), z, z * 3, "A" + z + "x" + z]))
                if p.op != "fce" or p.a[0] != "spojeni" or not V.je_konst(q) or q.a[0] is None: continue
                casti = re.fullmatch("".join(re.escape(y.a[0]) if V.je_konst(y) else "(.*)" if y.t == "string" else "(-?[0-9]+)" for y in p.a[1:]), str(q.a[0]))
                for y, h in zip([y for y in p.a[1:] if not V.je_konst(y)], casti.groups() if casti else ()):
                    if (n := _jen_vstup(y)) and h: ven[n].hodnoty = list(dict.fromkeys([*(ven[n].hodnoty or []), h]))
                    elif y.op == "vstup" and y.t in CELE and Fraction(h) not in ven[y.a[0]].konstanty: ven[y.a[0]].konstanty.append(Fraction(h))
        if x.op != "fce" or not x.a[1:]: continue
        n = _jen_vstup(x.a[1])
        if n and x.a[0] in ("zacina", "konci", "obsahuje") and V.je_konst(x.a[2]) and x.a[2].a[0] and not any(getattr(y, "op", "") == "fce" and y.a[0] == "jenCislice" for y in vse):
            h = x.a[2].a[0]
            ven[n].hodnoty = list(dict.fromkeys([*(ven[n].hodnoty or []), h, h + "1" if x.a[0] == "zacina" else "1" + h]))
        if n and x.a[0] in ("naCislo", "jeCeleCislo"):          # text, ze kterého se čte číslo
            cisla = ["0", "1", "7", "12", "250", "-3"] + (["0.5", "99.95"] if x.a[0] == "naCislo" and x.t not in CELE else [])
            ven[n].hodnoty = list(dict.fromkeys([*(ven[n].hodnoty or []), *cisla]))
    # klíče do načtených dat
    for x in vse:
        if x.op == "data" and len(x.a) > 1:
            _klice_zdroje(x, ven, most, texty_dat, cisla_dat, meze)
        if x.op in ("slovnikPrvek", "slovnikMa") and x.a[0].op == "data" and len(x.a[0].a) == 1:
            try: h = most.data(x.a[0].a[0], ())
            except DataChyba: continue
            klice = [k for k, _ in h.get("slovnik", [])] if isinstance(h, dict) else []
            casti = [(x.a[1], klice)] if x.a[1].op != "ntice" else [(y, [list(k["zaznam"].values())[i] for k in klice]) for i, y in enumerate(x.a[1].a)]
            for y, k in casti:
                if k and isinstance(k[0], dict) and "d" in k[0]: _pouzij_dny(y, [int(z["d"]) for z in k], ven)
                elif all(not isinstance(z, dict) or "s" in z for z in k): _pouzij_klice(y, list(dict.fromkeys(z["s"] if isinstance(z, dict) else int(z) for z in k)), ven, meze)
        # vstup se porovnává s údajem v načtených záznamech
        if x.op == "cmp":
            for p, q in ((x.a[1], x.a[2]), (x.a[2], x.a[1])):
                while q.op == "fce" and q.a[0] in ("velka", "mala", "orez"): q = q.a[1]
                if q in model.data_dny and q.op == "clen": _pouzij_dny(p, [int(h["d"]) for h in _udaje_pole(q, most) if isinstance(h, dict) and "d" in h], ven)
                if q.op != "clen" or q in model.data_dny: continue
                n = _jen_vstup(p) or (p.a[0] if p.op == "vstup" and p.t in V.CISLA else None)
                if n is None: continue
                for h in _udaje_pole(q, most):
                    o = ven[n]
                    if isinstance(h, dict) and "s" in h:
                        if h["s"] not in (o.hodnoty or []): o.hodnoty = (o.hodnoty or []) + [h["s"]]
                    elif isinstance(h, str) and o.t in V.CISLA and Fraction(h) not in o.konstanty and len(o.konstanty) < 60: o.konstanty.append(Fraction(h))
    znaky = sorted({q.a[0] for x in vse if x.op == "cmp" for p, q in ((x.a[1], x.a[2]), (x.a[2], x.a[1]))
                    if p.op == "fce" and p.a[0] == "vyrez" and V.je_konst(q) and isinstance(q.a[0], str) and len(q.a[0]) == 1})
    cislicove = _cislicove(vse, ven, most)
    for o in ven.values():
        if o.t == "bool": o.hodnoty = ["true", "false"]
        elif cislicove.get(o.jmeno):
            o.zname = cislicove[o.jmeno]
            o.hodnoty = o.zname + [o.zname[0][:-1], o.zname[0] + "7", "A" + o.zname[0][1:], o.zname[0][:-1] + "x", ""]
        elif o.t == "string":
            zname = o.hodnoty or []
            o.zname = list(zname)
            if not zname and znaky:             # kód čte text po znacích (třeba odpovědi „ANNA“)
                nah = Nahoda(11)
                zname = o.hodnoty = [_slovo(znaky, nah) for _ in range(30)]
                o.znaky = znaky
            o.hodnoty = zname + [z.lower() for z in zname[:1] if z.lower() not in zname] + [f" {z}" for z in zname[:1]] + [NEZNAMY, ""]
    _sir_meze(ven, meze)
    for o in ven.values():
        if o.t in V.CISLA: _dopln_meze(o, max([Fraction(1_000_000), *(x.nahore for x in ven.values() if x.t in V.NECELE and x.nahore is not None and x.nahore <= 10 ** 9)]))
    rozestupy = sorted({int(q.a[0]) for x in vse if x.op == "cmp" for p, q in ((x.a[1], x.a[2]), (x.a[2], x.a[1]))
                        if V.je_konst(q) and q.t in CELE and 1 < q.a[0] < 4000 and _pocita_dny(p)}) if model.datumy else []
    for casti in model.datumy:
        if not all(n in ven for n in casti): continue
        for n, nejvic in ((casti[1], 12), (casti[2], 31)): ven[n].dole, ven[n].nahore = max(ven[n].dole, Fraction(1)), min(ven[n].nahore, Fraction(nejvic))
        ven[casti[0]].datum, ven[casti[0]].rozestupy = casti, rozestupy
    seznam = list(ven.values())
    for o in seznam: o.podminky = meze
    return seznam


def _pouzij_dny(e, dny: list[int], ven):
    """Datum, které se hledá v načtených datech: u vstupů, ze kterých vzniká, se zapamatují zajímavé dny."""
    if not dny or e.op != "fce" or e.a[0] != "cisloDne": return
    for x in _uzly(e.a[1]):
        if x.op == "vstup" and x.a[0].endswith("Rok"):
            o = ven[x.a[0]]
            o.dny = sorted({*getattr(o, "dny", ()), *dny})


def _udaje_pole(q, most):
    """Hodnoty, které má člen záznamu (radek.Tarif) v načtených datech."""
    from .vypocet import DataChyba
    data = [x for x in _uzly(q) if x.op == "data" and len(x.a) == 1]
    ven = []
    for d in data:
        try: h = most.data(d.a[0], ())
        except DataChyba: continue
        fronta = [h]
        while fronta:
            z = fronta.pop(0)
            if isinstance(z, list): fronta += z[:2000]
            elif isinstance(z, dict) and "slovnik" in z: fronta += [v for _, v in z["slovnik"]]
            elif isinstance(z, dict) and "zaznam" in z:
                if q.a[1] in z["zaznam"]:
                    v = z["zaznam"][q.a[1]]
                    if v not in ven: ven.append(v)
                fronta += [v for v in z["zaznam"].values() if isinstance(v, list) or isinstance(v, dict) and ("zaznam" in v or "slovnik" in v)]
    return ven[:60]


def _uzly(e):
    videno, fronta = [], [e]
    while fronta:
        x = fronta.pop(0)
        if x in videno: continue
        videno.append(x)
        fronta += V.deti(x)
    return videno


def _klice_zdroje(x, ven, most, texty, cisla, meze):
    from .vypocet import DataChyba
    druhy = [a.t for a in x.a[1:]]
    pevne = [[a.a[0]] if V.je_konst(a) else (texty if a.t == "string" else cisla) for a in x.a[1:]]
    if any(t not in CELE | {"string"} for t in druhy) or any(not p for p in pevne): return
    kombinace = [()]
    for p in pevne: kombinace = [k + (h,) for k in kombinace for h in p][:6000]
    dobre = []
    for k in kombinace:
        try: most.data(x.a[0], k)
        except DataChyba: continue
        dobre.append(k)
    for i, a in enumerate(x.a[1:]):
        _pouzij_klice(a, sorted({k[i] for k in dobre}, key=lambda h: (isinstance(h, str), texty.index(h) if h in texty else h)), ven, meze)


def _pouzij_klice(e, klice, ven, meze):
    if not klice: return
    if isinstance(klice[0], str):
        n = _jen_vstup(e)
        if n: ven[n].hodnoty = (ven[n].hodnoty or []) + [k for k in klice if k not in (ven[n].hodnoty or [])]
        return
    d = linearni(e, volne_indexy=True)
    if d and len(d[0]) >= 1:
        meze.append((">=", d[0], min(klice) - d[1]))
        meze.append(("<=", d[0], max(klice) - d[1]))


def _sir_meze(ven, meze):
    """Z podmínek odvodí nejširší meze jednotlivých vstupů."""
    for _ in range(4):
        for op, c, k in meze:
            for n in c:
                d = _mez_pro(op, c, k, n, lambda m, dolni: (ven[m].dole if dolni else ven[m].nahore))
                if d is None: continue
                druh, h = d
                o = ven[n]
                if druh in ("dole", "obe") and (o.dole is None or h > o.dole): o.dole, o.dole_z_kodu = h, True
                if druh in ("nahore", "obe") and (o.nahore is None or h < o.nahore): o.nahore, o.nahore_z_kodu = h, True


def vynucene_meze(model) -> dict:
    """Meze vstupů, které plynou jen z odmítnutí v kódu: jméno → (dole, nahoře), None = žádná."""
    ven, meze = {n: Obor(n, t) for n, t in model.vstupy}, []
    for u in model.odmitnuti:
        for x in (u.podm.a if u.podm.op == "nebo" else (u.podm,)):
            a = linearni_atom(x) if x.op == "cmp" else None
            if a: meze.append((V._OPACNE[a[0]], a[1], a[2]))
    _sir_meze(ven, meze)
    return {n: (o.dole, o.nahore) for n, o in ven.items()}


def nejmene(e, meze: dict):
    """Dolní mez lineárního výrazu ve vstupech, nebo None."""
    d = linearni(e)
    if d is None: return None
    ven = d[1]
    for n, c in d[0].items():
        kraj = meze[n][0 if c > 0 else 1]
        if kraj is None: return None
        ven += c * kraj
    return ven


def _mez_pro(op, c, k, n, hodnota):
    """Z c·x op k spočítá mez vstupu n; ostatní vstupy na nejpříznivější krajní hodnotě."""
    if op == "!=": return None
    cn, zbytek = c[n], k
    nahoru = (op in ("<", "<=")) == (cn > 0)     # omezuje shora?
    for m, cm in c.items():
        if m == n: continue
        # chceme co nejvolnější mez
        if op == "==": return None
        dolni = (cm > 0) if op in ("<", "<=") else (cm < 0)
        h = hodnota(m, dolni)
        if h is None: return None
        zbytek -= cm * h
    h = zbytek / cn
    if op == "==": return "obe", h
    return ("nahore" if nahoru else "dole"), h


def _dopln_meze(o: Obor, castka: Fraction = Fraction(1_000_000)):
    """`castka`: největší částka, kterou kód u jiného vstupu připouští; bez vlastní meze se zkouší až do ní."""
    nazev = o.jmeno.lower()
    kladne = sorted(k for k in o.konstanty)
    if o.t in CELE:
        if o.dole is None: o.dole = min([Fraction(0), *kladne]) if o.nahore is None or o.nahore >= 0 else o.nahore - 20
        if o.nahore is None: o.nahore = max([o.dole + 40, *[k + 5 for k in kladne]])
        o.dole, o.nahore = Fraction(math.ceil(o.dole)), Fraction(math.floor(o.nahore))
        uvnitr = [k for k in kladne if o.dole < k < o.nahore]
        if o.nahore - o.dole > 500 and (uvnitr or "rok" in nazev):
            stred = uvnitr or [Fraction(2000), Fraction(2030)]
            if max(stred) - min(stred) < 200: o.bezne = max(o.dole, Fraction(math.floor(min(stred)) - 15)), min(o.nahore, Fraction(math.ceil(max(stred)) + 15))
    else:
        vychozi = Fraction(10) if "proc" in nazev or "sazb" in nazev or "urok" in nazev or "tum" in nazev else castka
        if o.dole is None: o.dole = Fraction(0) if o.nahore is None or o.nahore > 0 else o.nahore - vychozi
        if o.nahore is None: o.nahore = max([vychozi, o.dole * 200, *[k * 3 for k in kladne]])
    if o.nahore < o.dole: o.nahore = o.dole


CHUDY = 5                 # hodnota textu s méně platnými vstupy se hledá cíleně
KRATKY = 3000             # nejvíc kroků smyček v jednom pokusu při cíleném hledání
CHUDYCH = 12              # nejvíc kolik hodnot jednoho vstupu


# -- losování -----------------------------------------------------------------------------

def _zapis(o: Obor, h) -> str: return na_text(h, o.t)


def na_text(h, t: str) -> str:
    """Číslo v zápisu, ve kterém ho dostane starý kód."""
    if t in CELE: return str(min(max(int(h), V.MEZE[t][0]), V.MEZE[t][1]))         # mez z kódu může být int.MaxValue a zkouší se i o kus dál
    c = Fraction(h) / Fraction(1, 100)
    c = math.floor(c + Fraction(1, 2))
    z = "-" if c < 0 else ""
    c = abs(c)
    return f"{z}{c // 100}.{c % 100:02d}" if c % 100 else f"{z}{c // 100}"


def losuj(obory: list[Obor], nahoda: Nahoda, pocet: int, prahy=()) -> list[list[str]]:
    """`prahy`: porovnání, která spojují víc vstupů; část vzorku se dá těsně k nim."""
    ven = []
    podle = {o.jmeno: o for o in obory}
    cisla = [o for o in obory if o.t in V.CISLA]
    for _ in range(pocet):
        zvolene: dict = {}
        poradi = list(cisla)
        for i in range(len(poradi) - 1, 0, -1):
            j = nahoda.cele(0, i)
            poradi[i], poradi[j] = poradi[j], poradi[i]
        poslusne = nahoda.cele(0, 99) < 75       # většina vstupů má být platná
        for o in poradi:
            dole, nahore = o.dole, o.nahore
            if poslusne:
                for op, c, k in o.podminky:
                    if o.jmeno not in c: continue
                    d = _mez_pro(op, c, k, o.jmeno, lambda m, dolni: zvolene.get(m, podle[m].dole if dolni else podle[m].nahore))
                    if d is None: continue
                    if d[0] in ("dole", "obe"): dole = max(dole, d[1])
                    if d[0] in ("nahore", "obe"): nahore = min(nahore, d[1])
                if nahore < dole: dole, nahore = o.dole, o.nahore
            if o.bezne and nahoda.cele(0, 99) < 85:
                uzsi = max(dole, o.bezne[0]), min(nahore, o.bezne[1])
                if uzsi[0] <= uzsi[1]: dole, nahore = uzsi
            los, sire = nahoda.cele(0, 99), nahore - dole
            if o.vycet and poslusne: h = nahoda.vyber(o.vycet)
            elif o.konstanty and los < 12:
                h = nahoda.vyber(o.konstanty) + nahoda.cele(-1, 1) * o.krok
                if poslusne: h = min(max(h, dole), nahore)
            elif not poslusne and los < 30:
                presah = max(2 * o.krok, sire / 20)
                n = max(1, math.floor(presah / o.krok))
                h = dole - nahoda.cele(1, n) * o.krok if nahoda.cele(0, 1) else nahore + nahoda.cele(1, n) * o.krok
            else:
                hruby = o.krok
                if o.t in NECELE and los < 60:   # kulatá čísla, jaká se opravdu zadávají
                    hruby = next(k for k in (Fraction(10000), Fraction(1000), Fraction(100), Fraction(1, 2), o.krok) if k * 20 <= sire or k == o.krok)
                od = math.ceil(dole / hruby)
                do = math.floor(nahore / hruby)
                if do < od: hruby, od, do = o.krok, math.ceil(dole / o.krok), max(math.ceil(dole / o.krok), math.floor(nahore / o.krok))
                h = nahoda.cele(od, do) * hruby
            zvolene[o.jmeno] = Fraction(_zapis(o, h))
        if poslusne: _slad_data(obory, podle, zvolene, nahoda)
        if prahy and nahoda.cele(0, 99) < 35:
            _, c, k = nahoda.vyber(prahy)
            n = nahoda.vyber(sorted(c))
            o = podle[n]
            h = (k - sum(cm * zvolene[m] for m, cm in c.items() if m != n)) / c[n]
            h = math.floor(h / o.krok) * o.krok + nahoda.cele(-3, 3) * o.krok
            if o.dole <= h <= o.nahore: zvolene[n] = h
        radek = []
        for o in obory:
            if o.t in V.CISLA: radek.append(_zapis(o, zvolene[o.jmeno]))
            elif getattr(o, "znaky", None) and (poslusne or nahoda.cele(0, 2)): radek.append(_slovo(o.znaky, nahoda))
            elif o.t == "string" and getattr(o, "zname", None) and (poslusne or nahoda.cele(0, 2)): radek.append(nahoda.vyber(o.zname))
            else: radek.append(nahoda.vyber(o.hodnoty))
        ven.append(radek)
    return ven


def _dni_v_mesici(rok: int, mesic: int) -> int: return calendar.monthrange(rok, mesic)[1]


def _slad_data(obory, podle, zvolene, nahoda):
    """Data smluv spolu souvisejí: lhůty a výročí se vyzkoušejí, jen když jsou od sebe o pár dní, měsíců nebo přesných let."""
    hotova: list[datetime.date] = []
    for o in obory:
        if getattr(o, "datum", None) is None: continue
        rok, mesic, den = (podle[n] for n in o.datum)
        r, m = int(zvolene[rok.jmeno]), min(12, max(1, int(zvolene[mesic.jmeno])))
        if not 1 <= r <= 9999: continue
        d = datetime.date(r, m, min(max(1, int(zvolene[den.jmeno])), _dni_v_mesici(r, m)))
        try:
            if hotova and nahoda.cele(0, 99) < 70:
                od, jak, znam = nahoda.vyber(hotova), nahoda.cele(0, 5), 1 if nahoda.cele(0, 3) else -1
                if jak == 0: d = od + datetime.timedelta(znam * nahoda.cele(0, 60))
                elif jak == 1 and o.rozestupy: d = od + datetime.timedelta(znam * (nahoda.vyber(o.rozestupy) + nahoda.cele(-1, 1)))
                elif jak <= 3:                                     # celé měsíce a roky, případně o den vedle
                    k = od.year * 12 + od.month - 1 + znam * (nahoda.cele(0, 13) if jak == 2 else 12 * nahoda.cele(0, 12))
                    d = datetime.date(k // 12, k % 12 + 1, min(od.day, _dni_v_mesici(k // 12, k % 12 + 1))) + datetime.timedelta(nahoda.cele(-1, 1))
                    if nahoda.cele(0, 1): d -= datetime.timedelta(nahoda.vyber(o.rozestupy or [0]))
            elif getattr(o, "dny", None) and nahoda.cele(0, 99) < 70:
                d = datetime.date.fromordinal(nahoda.vyber(o.dny) + nahoda.vyber([-1, 0, 0, 0, 1, 14]))
        except (ValueError, OverflowError): pass
        if not (rok.dole <= d.year <= rok.nahore and mesic.dole <= d.month <= mesic.nahore and den.dole <= d.day <= den.nahore): continue
        hotova.append(d)
        zvolene[rok.jmeno], zvolene[mesic.jmeno], zvolene[den.jmeno] = Fraction(d.year), Fraction(d.month), Fraction(d.day)


def _pocita_dny(e) -> bool:
    """Závisí hodnota na počtu dní mezi daty?"""
    videno, fronta = set(), [e]
    while fronta:
        x = fronta.pop()
        if x.id in videno: continue
        videno.add(x.id)
        if x.op == "fce" and x.a[0] == "cisloDne": return True
        if x.op == "def": fronta.append(x.a[0].vyraz)
        fronta += V.deti(x)
    return False


class _Meze:
    """Hledání smí spotřebovat jen tolik kroků smyček a výpočtů (počty, ne čas, aby vyšlo pokaždé stejně)."""
    def __init__(self, vypocet, kroku: int, nejvic: int = 3000):
        self.vypocet, self.konec, self.zbyva = vypocet, vypocet.kroky[0] + kroku, nejvic

    def dal(self) -> bool:
        self.zbyva -= 1
        return self.zbyva > 0 and self.vypocet.kroky[0] < self.konec


def _posuny(obory: list[Obor], x: list[str], d):
    """Vstupy, které se od x liší v jednom údaji: velké skoky, skoky podle vzdálenosti d od cíle a nejmenší kroky."""
    navrhy = []
    for j, o in enumerate(obory):
        if o.t in V.CISLA:
            h, sire = Fraction(x[j]), o.nahore - o.dole
            horni = o.nahore if o.nahore_z_kodu else o.nahore * 30      # mez, kterou kód nemá, jen odhad
            podle_cile = [Fraction(math.floor(Fraction(abs(y)) / o.krok + k)) * o.krok for y in dict.fromkeys(d) if abs(y) < 1e12 for k in (0, 1)]
            skoky = podle_cile + [math.ceil(sire / k / o.krok) * o.krok for k in (2, 7, 30, 1000)] + [k * o.krok for k in (1, 10, 100, 10_000)]
            moznosti = [_zapis(o, h + z * s) for s in skoky for z in (-1, 1) if o.dole <= h + z * s <= horni]
            moznosti = [_zapis(o, k) for k in (o.dole, o.nahore, *o.vycet)] + moznosti
        else: moznosti = o.hodnoty
        navrhy.append([[*x[:j], m, *x[j + 1:]] for m in dict.fromkeys(moznosti) if m != x[j]])
    # vstupy se střídají, aby se na každý dostalo dřív, než dojde počet pokusů
    for i in range(max(map(len, navrhy))):
        yield from (n[i] for n in navrhy if i < len(n))


def _setrvacne(obory: list[Obor], stary: list[str], novy: list[str]):
    """Když změna jednoho čísla pomohla, zkouší se stejným směrem dvojnásobná, čtyřnásobná…"""
    j = next(j for j, (a, b) in enumerate(zip(stary, novy)) if a != b)
    o = obory[j]
    if o.t not in V.CISLA: return
    h, krok = Fraction(novy[j]), Fraction(novy[j]) - Fraction(stary[j])
    horni = o.nahore if o.nahore_z_kodu else o.nahore * 30
    while True:
        krok *= 2
        h += krok
        if not o.dole <= h <= horni: return
        yield [*novy[:j], _zapis(o, h), *novy[j + 1:]]


def dohledej(vypocet, vetev, vysledek, obory: list[Obor], zaklady: list[list[str]], kroku: int) -> list[str] | None:
    """Cílené hledání vstupu, který vyvolá nevyzkoušenou větev: po jednom vstupu se blíží k její podmínce."""
    # Podmínka se může vyhodnotit víckrát (v každém kroku smyčky). „Těsně vedle“ (rovnost místo ostré nerovnosti)
    # umí být slepá ulička, proto se hledá i podle nejbližšího místa, kde je vzdálenost opravdová.
    prosta = lambda d: d[0]
    dalsi = lambda d: 0.0 if d[0] == 0 else min((y for y in d if y > 1e-6), default=float("inf"))
    zmerene = [(vypocet.vzdalenosti(x, vetev, vysledek), i) for i, x in enumerate(zaklady)]
    # jednou od nejbližších vstupů, jednou od nejkratších výpočtů (`zaklady` jsou podle délky výpočtu seřazené)
    for metrika, nejblizsi in ((dalsi, False), (prosta, True), (dalsi, True)):
        zebricek = sorted(((metrika(d), i, d) for d, i in zmerene), key=lambda z: z if nejblizsi else z[1])
        meze = _Meze(vypocet, kroku // 3)
        for _, i, d in [z for z in zebricek if z[0] != float("inf")][:25]:
            x = list(zaklady[i])
            while d[0] > 0 and meze.dal():
                lepsi = None
                for y in _posuny(obory, x, (*d[:4], *d[-2:])):
                    if not meze.dal(): break
                    d2 = vypocet.vzdalenosti(y, vetev, vysledek)
                    if d2[0] == 0: return y
                    if metrika(d2) < (metrika(lepsi[0]) if lepsi else metrika(d)):
                        lepsi = (d2, y)
                        if metrika(d2) < 0.6 * metrika(d): break      # znatelné přiblížení se bere hned
                if lepsi is None: break
                for y in _setrvacne(obory, x, lepsi[1]):
                    if not meze.dal(): break
                    d2 = vypocet.vzdalenosti(y, vetev, vysledek)
                    if d2[0] == 0: return y
                    if metrika(d2) >= metrika(lepsi[0]): break
                    lepsi = d2, y
                d, x = lepsi
    return None


def najdi_platne(vypocet, obory: list[Obor], zacatky: list[list[str]], kroku: int, kolik: int = 12, pevny: int | None = None, pokusu: int = 40_000) -> list[list[str]]:
    """Když náhoda platný vstup nenašla: po jednom údaji se vstup posouvá, dokud ho neodmítají čím dál pozdější podmínky a nakonec žádná.
    `pevny`: údaj, který se měnit nesmí."""
    ven, meze = [], _Meze(vypocet, kroku, pokusu)
    zmerene = sorted(((vypocet.jak_daleko(x), i) for i, x in enumerate(zacatky)), key=lambda z: (-z[0][0], z[0][1], z[1]))
    for skore, i in zmerene:
        if len(ven) >= kolik or not meze.dal(): break
        x, konec = list(zacatky[i]), len(vypocet.model.odmitnuti)
        for _ in range(40):
            if skore[0] == konec: break
            lepsi = None
            for y in _posuny(obory, x, (skore[1],)):
                if pevny is not None and y[pevny] != x[pevny]: continue
                if not meze.dal(): break
                s = vypocet.jak_daleko(y)
                if (-s[0], s[1]) < (-(lepsi or (skore,))[0][0], (lepsi or (skore,))[0][1]):
                    lepsi = s, y
                    if s[0] > skore[0] or s[1] < 0.6 * skore[1]: break
            if lepsi is None: break
            skore, x = lepsi
        if skore[0] == konec and x not in ven: ven.append(x)
    return ven


def chudi(vypocet, obory: list[Obor], vstupy: list[list[str]], platne: list[list[str]], kroku: int) -> list[list[str]]:
    """Každá hodnota textového vstupu (druh změny, tarif) má mít aspoň pár platných vstupů: význam ostatních údajů na ní
    může záviset (nová hodnota je jednou částka, jindy počet let). Kde jich náhoda našla málo, hledá se cíleně."""
    hodnoty = []
    for i, (_, t) in enumerate(vypocet.model.vstupy):
        if t != "string": continue
        platnych = {}
        for x in platne: platnych[x[i]] = platnych.get(x[i], 0) + 1
        ruzne = [h for h in dict.fromkeys(x[i] for x in vstupy) if platnych.get(h, 0) < CHUDY and h in obory[i].zname]
        hodnoty += [(i, h) for h in ruzne[:CHUDYCH]]
    with vypocet.jen_kratke(KRATKY): return _chudi(vypocet, obory, vstupy, hodnoty, kroku)


def _chudi(vypocet, obory, vstupy, hodnoty, kroku):
    ven, nadejne = [], []
    for poradi, (i, h) in enumerate(hodnoty):
        zacatky = [x for x in vstupy if x[i] == h][:60]
        mery = {vypocet.jak_daleko(x) for x in zacatky}
        # neznámý kód odmítne vždycky tatáž podmínka, ať jsou čísla jakákoli: hledat nemá cenu
        if len(mery) > 1: nadejne.append((max(m[0] for m in mery), -poradi, i, zacatky))
    konec, pokusu = vypocet.kroky[0] + kroku, 40_000
    for _, _, i, zacatky in sorted(nadejne, reverse=True):   # každá další hodnota dostane polovinu toho, co zbývá
        ven += [x for x in najdi_platne(vypocet, obory, zacatky, (konec - vypocet.kroky[0]) // 2, 6, i, pokusu // 2) if x not in ven]
        pokusu //= 2
    return ven


def _pulenim(obory: list[Obor], zaklady: list[list[str]], rozdil, meze):
    """Z daného vstupu mění vždy jeden údaj a půlením hledá místo, kde se hranice překročí nejmenším krokem toho údaje.
    Nejdřív údaje s nejjemnějším krokem, ty se k hranici dostanou nejblíž."""
    cisla = sorted((o.krok, j) for j, o in enumerate(obory) if o.t in V.CISLA)
    for x in zaklady:
        d0 = rozdil(x)
        for _, j in cisla:
            o = obory[j]
            zmen = lambda h: [*x[:j], _zapis(o, h), *x[j + 1:]]
            # konec úseku: totéž místo u ostatních vstupů, krajní hodnoty (když je krajní už neplatná, hned vedlejší)
            for kraj in dict.fromkeys([*(Fraction(y[j]) for y in zaklady if y[j] != x[j]), o.dole, o.dole + o.krok, o.nahore, o.nahore - o.krok]):
                if not meze.dal(): return
                d = rozdil(zmen(kraj))
                if d == 0: return
                if abs(d) == float("inf") or (d > 0) == (d0 > 0): continue
                blizko, daleko = Fraction(x[j]), kraj
                while abs(daleko - blizko) > o.krok and meze.dal():
                    stred = math.floor((blizko + daleko) / 2 / o.krok) * o.krok
                    if stred in (blizko, daleko): break
                    d = rozdil(zmen(stred))
                    if d == 0: return
                    if abs(d) == float("inf") or (d > 0) != (d0 > 0): daleko = stred
                    else: blizko = stred


def k_rovnosti(vypocet, porovnani: int, obory: list[Obor], zaklady: list[list[str]], kroku: int) -> list[list[str]]:
    """Vstupy, při kterých jsou si obě strany porovnání rovny, nebo co nejblíž z obou stran."""
    nej: dict = {}
    meze = _Meze(vypocet, kroku, 400)

    def zmer(x):
        ds = vypocet.vzdalenosti(x, "rovnost", porovnani)
        for d in ds:
            s = (d > 0) - (d < 0)
            if abs(d) != float("inf") and (s not in nej or abs(d) < nej[s][0]): nej[s] = (abs(d), x)
        return ds

    poradi = sorted((abs(zmer(x)[0]), i) for i, x in enumerate(zaklady))
    for _, i in poradi[:3]:
        x = zaklady[i]
        d = zmer(x)
        while meze.dal() and 0 not in nej:
            lepsi = None
            for y in _posuny(obory, x, d[:4]):
                if not meze.dal(): break
                d2 = zmer(y)
                if abs(d2[0]) < abs((lepsi[0] if lepsi else d)[0]):
                    lepsi = (d2, y)
                    if abs(d2[0]) < 0.6 * abs(d[0]): break
            if lepsi is None: break
            d, x = lepsi
    if 0 not in nej: _pulenim(obory, [nej[s][1] for s in (1, -1) if s in nej], lambda x: zmer(x)[0], _Meze(vypocet, kroku, 250))
    # nejbližší sousedé z obou stran a tatáž hranice s jiným textem nebo přepínačem (kde se projeví)
    ven = [nej[s][1] for s in (0, -1, 1) if s in nej]
    stred = ven[0] if ven else None
    if stred is not None:
        meze = _Meze(vypocet, kroku, 120)
        for y in _posuny(obory, stred, [0.0]):
            if not meze.dal(): break
            zmer(y)
        ven += [nej[s][1] for s in (0, -1, 1) if s in nej]
        ven += [[*stred[:j], m, *stred[j + 1:]] for j, o in enumerate(obory) if o.t not in V.CISLA for m in (getattr(o, "zname", None) or o.hodnoty) if m != stred[j]]
    return [list(t) for t in dict.fromkeys(tuple(x) for x in ven)]


def kolem(obory: list[Obor], platne: list[list[str]], nahoda: Nahoda, pocet: int) -> list[list[str]]:
    """Vstupy vzniklé z platných změnou jednoho až tří údajů (když je platných málo)."""
    jine, ven = losuj(obory, nahoda, pocet), []
    for x in jine:
        y = list(nahoda.vyber(platne))
        for _ in range(nahoda.cele(1, 3)):
            j = nahoda.cele(0, len(obory) - 1)
            y[j] = x[j]
        ven.append(y)
    return ven


def prahy(model) -> list[tuple]:
    odm, vetve = vsechny_podminky(model)
    ven = []
    for p in odm + vetve:
        for at in [y for x in atomy(p) for y in _rozvin_tabulky(x)]:
            a = linearni_atom(at)
            if a and len(a[1]) > 1 and a not in ven: ven.append(a)
    return ven[:60]


def hranice(model, obory: list[Obor], zaklady: list[list[str]]) -> list[tuple]:
    """Ke každému lineárnímu porovnání se vstupem sousední hodnoty z obou stran."""
    odm, vetve = vsechny_podminky(model)
    videno, ven = [], []
    poradi = {o.jmeno: i for i, o in enumerate(obory)}
    for druh, seznam in (("odmitnuti", odm), ("vetev", vetve)):
        for p in seznam:
            for at in [y for x in atomy(p) for y in _rozvin_tabulky(x)]:
                a = linearni_atom(at)
                if a is None or (a[1], a[2]) in videno: continue
                videno.append((a[1], a[2]))
                for n in a[1]:
                    o = obory[poradi[n]]
                    for zaklad in zaklady:
                        zbytek = a[2] - sum(c * Fraction(zaklad[poradi[m]]) for m, c in a[1].items() if m != n)
                        h = zbytek / a[1][n]
                        stred = math.floor(h / o.krok) * o.krok
                        for k in (-1, 0, 1):
                            radek = list(zaklad)
                            radek[poradi[n]] = _zapis(o, stred + k * o.krok)
                            ven.append(((druh, at, n), radek))
    return ven
