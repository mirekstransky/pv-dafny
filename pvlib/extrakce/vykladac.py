"""Výklad starého kódu: ze stromu (dotnet/Pv.Rozbor) udělá model výpočtu.

Kód se „spustí“ s neznámými vstupy. Z podmínek a výjimek vzniknou rozsahy
vstupů, z přiřazení definice, ze smyček posloupnosti (součet, součin, mocnina,
řada po prvcích, jinak rekurence). Co výklad neumí, skončí chybou
Nepodporovano s řádkem kódu; nikdy se nic tiše nepřeskočí.
"""
from __future__ import annotations

import copy
import math
from fractions import Fraction

from . import vyrazy as V
from .vyrazy import ANO, CELE, E, NE, NECELE, NIC, a_, bin_, cmp_, kdyz, konst, ne, nebo


class Nepodporovano(Exception):
    def __init__(self, co, radek=None, soubor=None):
        super().__init__(co)
        self.co, self.radek, self.soubor = co, radek, soubor

    def __str__(self):
        kde = f"{self.soubor or ''}{', ' if self.soubor and self.radek else ''}{f'řádek {self.radek}' if self.radek else ''}"
        return self.co + (f" ({kde})" if kde else "")


_poradi = [0]


def _dalsi_poradi():
    _poradi[0] += 1
    return _poradi[0]


class Rozsah:
    def __init__(self, druh, jmeno, rodic=None):
        self.druh, self.jmeno, self.rodic = druh, jmeno, rodic
        self.definice, self.smycky, self.smycka = [], [], None


class Definice:
    def __init__(self, jmeno, vyraz, rozsah, radek):
        self.jmeno, self.vyraz, self.rozsah, self.radek = jmeno, vyraz, rozsah, radek
        self.poradi = _dalsi_poradi()
        self.jinak = None                     # tatáž hodnota zapsaná jako člen posloupnosti
        self.cesta = ANO                      # kdy se k ní běh vůbec dostane


class Stav:
    """Posloupnost, kterou smyčka počítá: hodnota proměnné na začátku kroku i."""
    def __init__(self, jmeno, t, smycka):
        self.jmeno, self.t, self.smycka = jmeno, t, smycka
        self.zacatek = self.dalsi = self.clen = self.zapis_na = None
        self.druh = "rekurence"


class Smycka:
    def __init__(self, rozsah, telo, radek):
        self.rozsah, self.telo, self.radek = rozsah, telo, radek
        self.ix = self.od = self.konec = None  # index, první hodnota, hodnota po poslední
        self.dokud = None                      # podmínka pokračování, když konec nejde spočítat předem
        self.stavy, self.jmeno_ix = [], "i"
        self.cesta, self.poradi = ANO, _dalsi_poradi()


class Funkce:
    def __init__(self, klic, jmeno, soubor, radek):
        self.klic, self.jmeno, self.soubor, self.radek = klic, jmeno, soubor, radek
        self.parametry, self.rozsah, self.vysledek = [], Rozsah("funkce", jmeno), None


class Udalost:
    """Uspořádaný seznam: první splněná podmínka rozhodne, čím výpočet skončí."""
    def __init__(self, druh, podm, hodnota=None, text="", radek=None, heap=None):
        self.druh, self.podm, self.hodnota, self.text, self.radek, self.heap = druh, podm, hodnota, text, radek, heap


class Model:
    def __init__(self):
        self.vstupy, self.odmitnuti, self.vysledky = [], [], []
        self.rozsah = Rozsah("vypocet", "výpočet")
        self.funkce, self.zdroje, self.tabulky = [], {}, {}
        self.data_dny: set = set()             # údaje z načtených dat, které jsou datem (vedou se jako pořadové číslo dne)
        self.datumy: list = []                 # vstupy, které dohromady tvoří datum: (rok, měsíc, den)
        self.hlidat = False                    # hlídá starý kód přetečení celých čísel (checked)?


class Tok:
    """Stav běhu: proměnné, objekty, podmínka cesty."""
    def __init__(self, env, heap, cesta):
        self.env, self.heap, self.cesta = env, heap, cesta

    def kopie(self, cesta=None):
        return Tok(dict(self.env), {k: dict(v) for k, v in self.heap.items()}, self.cesta if cesta is None else cesta)


_UKOLY = "System.Threading.Tasks.Task", "System.Threading.Tasks.ValueTask"


def holy_typ(t):
    """Typ bez otazníku; úloha (Task<decimal>) se bere jako její výsledek, tabulka [,] jako řada řad."""
    if t is None: return "?"
    t = t.strip().replace("[*,*]", "[,]").replace("[,]", "[][]")
    if t in _UKOLY: return "void"
    for u in _UKOLY:
        if t.startswith(u + "<"): return holy_typ(t[len(u) + 1:-1])
    if t.endswith("?") and t[:-1] not in V.CISLA | {"bool"}: t = t[:-1]
    return t


def _typ_s_otaznikem(t):
    """Jako holy_typ, ale u hodnotových typů zůstane vidět, že údaj smí chybět (DateOnly?)."""
    return holy_typ(t) + ("?" if str(t).strip().endswith("?") and not holy_typ(t).endswith("?") else "")


def typy_ntice(t) -> dict[str, str]:
    """„(int Vek, decimal Sazba)“ → {"Vek": "int", "Sazba": "decimal"}; bez jmen Item1, Item2…"""
    hloubka, casti = 0, [""]
    for z in t.strip().rstrip("?")[1:-1]:
        hloubka += (z in "<(") - (z in ">)")
        if z == "," and hloubka == 0: casti.append("")
        else: casti[-1] += z
    ven = {}
    for i, c in enumerate(casti):
        typ, mezera, jmeno = c.strip().rpartition(" ")
        if not mezera or jmeno.endswith((">", ")")): typ, jmeno = c.strip(), f"Item{i + 1}"
        ven[jmeno] = typ
    return ven


def _jmena_ntice(t) -> list[str]:
    """„(int Vek, decimal Sazba)“ → ["Vek", "Sazba"]; bez jmen prázdný seznam."""
    if not t.startswith("("): return []
    hloubka, casti = 0, [""]
    for z in t[1:-1]:
        hloubka += (z in "<(") - (z in ">)")
        if z == "," and hloubka == 0: casti.append("")
        else: casti[-1] += z
    jmena = [c.strip().rsplit(" ", 1)[-1] if " " in c.strip() else "" for c in casti]
    return jmena if all(jmena) else []


def prvek_typ(t):
    t = holy_typ(t)
    if t.endswith("[]"): return holy_typ(t[:-2])
    if "<" in t and t.endswith(">"):
        vnitrek, hloubka, casti = t[t.index("<") + 1:-1], 0, [""]
        for z in vnitrek:
            hloubka += (z in "<(") - (z in ">)")
            if z == "," and hloubka == 0: casti.append("")
            else: casti[-1] += z
        return holy_typ(casti[-1])
    return "?"


def je_rada(t):
    t = holy_typ(t)
    return t.endswith("[]") or t.split("<")[0] in (
        "System.Collections.Generic.List", "System.Collections.Generic.IList", "System.Collections.Generic.IReadOnlyList",
        "System.Collections.Generic.IEnumerable", "System.Collections.Generic.ICollection",
        "System.Collections.Generic.IReadOnlyCollection", "System.Collections.Generic.HashSet", "System.Collections.Generic.ISet", "System.Collections.Generic.IReadOnlySet",
        "System.Linq.IGrouping", "System.Collections.Immutable.ImmutableArray", "System.Collections.Immutable.ImmutableList", "System.Linq.IOrderedEnumerable", "System.Collections.ObjectModel.ReadOnlyCollection")


def je_slovnik(t):
    return holy_typ(t).split("<")[0] in ("System.Collections.Generic.Dictionary", "System.Collections.Generic.IDictionary",
                                         "System.Collections.Generic.IReadOnlyDictionary", "System.Collections.Generic.SortedDictionary")


OPERATORY = {"Add": "+", "Subtract": "-", "Multiply": "*", "Divide": "/", "Remainder": "%"}
VZTAHY = {"LessThan": "<", "LessThanOrEqual": "<=", "GreaterThan": ">", "GreaterThanOrEqual": ">=", "Equals": "==", "NotEquals": "!="}
REZIMY = {"ToEven": "kSude", "AwayFromZero": "odNuly", "ToZero": "kNule", "ToNegativeInfinity": "dolu", "ToPositiveInfinity": "nahoru"}
TEXTOVE = {"ToUpper": "velka", "ToUpperInvariant": "velka", "ToLower": "mala", "ToLowerInvariant": "mala", "Trim": "orez"}


class NemajiSpolecne(Exception):
    """Metody adaptéru nejsou různé výstupy jednoho výpočtu; každá se vyloží zvlášť."""


def _otisk(x, halda, objekty):
    """Co je v hodnotě, včetně obsahu objektů. `objekty` sbírá, v jakém pořadí se na ně narazilo."""
    if not isinstance(x, E): return repr(x)
    if x.op == "obj":
        if x.a[0] in objekty: return "tentýž", objekty.index(x.a[0])
        objekty.append(x.a[0])
        return "obj", tuple(sorted((str(n), _otisk(h, halda, objekty)) for n, h in halda.get(x.a[0], {}).items()))
    return "e", x.id, tuple(_otisk(y, halda, objekty) for y in V.deti(x) if y.op == "obj")


class Vykladac:
    def __init__(self, strom, za_behu=None):
        self.za_behu = za_behu                 # (typ, pole) → třída, kterou běžící starý kód v poli opravdu má
        self.toky: list = []                   # stavy před rozpracovanými smyčkami
        self.typy, self.metody = strom["typy"], strom["metody"]
        for m in self.metody.values():
            if str(m["vraci"]).startswith(_UKOLY): m["vraci"] = holy_typ(m["vraci"])
        self.model = Model()
        self.model.typy = self.typy
        self.funkce: dict[str, Funkce | None] = {}
        self.zasobnik: list[str] = []
        self.serazene: dict = {}
        self.stejne: dict = {}                 # (rozsah, jméno, výraz) → definice
        self.lokalni: list[str] = []           # rozpracované funkce zapsané uvnitř metody
        self.citac = 0
        self._io: dict[str, bool] = {}
        self.ramce: list[E] = []
        self.pouzite: set[str] = set()         # metody, kterými výklad prošel
        self.pocatky: dict = {}
        self.automaticke: dict = {}
        self.misto = None, None                # poslední příkaz, kam se výklad dostal (pro hlášku)
        self.vylozeno: dict = {}               # volání z adaptéru, která už výklad provedl
        self.drivejsi: list = []               # pro každou rozpracovanou metodu: vstup neodmítla žádná dřívější kontrola volajícího
        self.body: dict = {}                   # (soubor, místo, strana větve) → podmínky, za kterých se do větve dá dojít

    # -- vstup --------------------------------------------------------------

    def vyloz(self, trida: str, metoda: str) -> Model:
        return self.vyloz_spolecne(trida, [metoda])[0]

    def vyloz_spolecne(self, trida: str, metody: list[str]) -> list[Model]:
        """Výklad několika metod adaptéru, které vracejí různé výstupy téhož výpočtu: ten se vyloží jen jednou.
        Když společný výpočet nemají, vyhodí NemajiSpolecne."""
        vysledky, odmitnuti = [], None
        for poradi, metoda in enumerate(metody):
            vlastni = lambda: sum(getattr(q, "pres", None) is None for q in self.model.rozsah.smycky)     # bez výběrů z hotové řady
            drive = vlastni()
            h, typ, odm, vstupy = self._vyloz_metodu(trida, metoda)
            if poradi == 0: odmitnuti, self.model.vstupy = odm, vstupy
            elif vstupy != self.model.vstupy or [u.podm for u in odm] != [u.podm for u in odmitnuti] or vlastni() != drive \
                    or not self._zopakovano: raise NemajiSpolecne()
            vysledky.append((h, typ))
        self.model.odmitnuti = odmitnuti
        zjednodusene = self._zjednodus([h for h, _ in vysledky])
        self.model.funkce = [f for f in self.funkce.values() if f]
        self.model.vysledky, ven = [], []
        for h, (_, typ) in zip(zjednodusene, vysledky):
            m = copy.copy(self.model)              # výpočty sdílejí všechno kromě výsledku
            m.vysledek, m.typ_vysledku, m.poradi = h, typ, len(ven)
            self.model.vysledky.append((h, typ))
            ven.append(m)
            self._over_stav(m)
        return ven

    def _vyloz_metodu(self, trida: str, metoda: str):
        klic = next((k for k, m in self.metody.items() if m["typ"] == trida and m["jmeno"] == metoda), None)
        if klic is None: raise Nepodporovano(f"adaptér {trida} nemá metodu {metoda}")
        m = self.metody[klic]
        env, vstupy, self._zopakovano = {}, [], 0
        self.rozsah, self.udalosti = self.model.rozsah, []
        tok = Tok(env, self._prepisovana_pole(klic), ANO)
        self.soubor = m["soubor"]
        for p in m["param"]:
            t = holy_typ(p["t"])
            if self.typy.get(t, {}).get("druh") == "Enum": t = "int"
            if t in DATA:                                  # datum se zadává třemi čísly
                casti = [p["n"] + c for c in ("Rok", "Mesic", "Den")]
                if tuple(casti) not in self.model.datumy: self.model.datumy.append(tuple(casti))
                vstupy += [(c, "int") for c in casti]
                env["par:" + p["n"]] = self._datum(*[E("vstup", (c,), "int") for c in casti], t, tok, m["radek"])
                continue
            if t not in V.CISLA | {"bool", "string"}: raise Nepodporovano(f"vstup {p['n']} typu {t}; adaptér má brát jen čísla, texty, ano/ne a data", m["radek"], m["soubor"])
            env["par:" + p["n"]] = E("vstup", (p["n"],), t)
            vstupy.append((p["n"], t))
        self.pouzite.add(klic)
        h, konec = self._telo(m, tok)
        return self._hodnota_ven(h, konec), holy_typ(m["vraci"]), [u for u in self.udalosti if u.druh == "odmitni"], vstupy

    def _zjednodus(self, vysledky: list) -> list:
        """Co se odmítne, už dál nenastane: odstraní zbytečné podmínky z odmítnutí i z výsledku."""
        neplati: set[E] = set()
        ven = []
        pamet: dict = {}

        def uprav(e):
            """e za předpokladu, že nic z `neplati` neplatí."""
            klic = (e.id, len(neplati))
            if klic not in pamet: pamet[klic] = _uprav(e)
            return pamet[klic]

        def _uprav(e):
            if e.t == "bool" and e in neplati: return NE
            if e.t == "bool" and ne(e) in neplati: return ANO
            if e.op == "ne": return ne(uprav(e.a[0]))
            if e.op == "kdyz":
                c = uprav(e.a[0])
                return uprav(e.a[1]) if c is ANO else uprav(e.a[2]) if c is NE else kdyz(c, uprav(e.a[1]), uprav(e.a[2]))
            if not V.deti(e) or e.op == "def": return e
            return V.sloz(e.op, [uprav(x) if isinstance(x, E) else x for x in e.a], e.t)
        jednotlive = []
        for u in self.model.odmitnuti:
            for p in (u.podm.a if u.podm.op == "nebo" else (u.podm,)):
                jednotlive.append(Udalost("odmitni", p, text=u.text, radek=u.radek))
                jednotlive[-1].soubor = getattr(u, "soubor", None)
        self.model.odmitnuti = _spolecna_odmitnuti(jednotlive)
        # na pořadí odmítnutí nezáleží, takže nejdřív ta nejjednodušší
        serazena = sorted(self.model.odmitnuti, key=lambda u: (_hloubka_zaznamu(u.podm), _ze_smycky(u.podm), _velikost(u.podm)))
        self.model.podle_velikosti = [u for u in serazena]       # v tomhle pořadí se musí i počítat: pozdější podmínky spoléhají na dřívější
        for u in serazena:
            u.podm = uprav(u.podm)
            if u.podm is NE: continue
            ven.append(u)
            neplati |= set(u.podm.a) if u.podm.op == "nebo" else {u.podm}
        self.model.odmitnuti = [u for u in self.model.odmitnuti if u in ven]
        # definice, na kterých žádné odmítnutí nezávisí, počítají už jen s platným vstupem
        v_odmitnuti = _definice_v([u.podm for u in ven])
        for d in self.model.rozsah.definice:
            if d not in v_odmitnuti: d.vyraz = uprav(d.vyraz)
        # výsledek, který je jen pojmenované větvení, se zjednoduší taky
        def konecny(h):
            while h.op == "def" and h.a[0].vyraz.op == "kdyz" and uprav(h.a[0].vyraz) is not h.a[0].vyraz: h = h.a[0].vyraz
            return uprav(h)
        return [konecny(h) for h in vysledky]

    def _dosazitelne(self, klic) -> list[str]:
        """Metody, do kterých se výpočet může dostat (načítání dat se nepočítá)."""
        ven, fronta = [], [klic]
        while fronta:
            k = fronta.pop(0)
            if k in ven or k not in self.metody or self.je_io(k) and k != klic and self._jen_nacita(k): continue
            ven.append(k)
            uzly = [self.metody[k]["telo"]]
            while uzly:
                u = uzly.pop()
                if isinstance(u, list): uzly += u
                elif isinstance(u, dict):
                    if u.get("m"): fronta.append(u["m"])
                    if u.get("k") == "Clen" and u["typ"] in self.typy:
                        g = self.typy[u["typ"]]["pole"].get(u["n"], {}).get("getter")
                        if g: fronta.append(g)
                    uzly += [x for x in u.values() if isinstance(x, (dict, list))]
        return ven

    def _jen_nacita(self, k) -> bool:
        m = self.metody[k]
        return ".#c" in k or m["vraci"] == "void" or all(holy_typ(p["t"]) in V.CISLA | {"string", "bool"} for p in m["param"])

    def _prepisovana_pole(self, klic):
        """Pole, do kterých výpočet zapisuje (pracovní proměnné třídy). Na začátku mají hodnotu z minula."""
        halda = {}
        self.vypoctove = [k for k in self._dosazitelne(klic) if ".#c" not in k]
        for typ in sorted(self.typy):
            for n, c in self.typy[typ]["pole"].items():
                if c["konst"] or c.get("getter"): continue
                if any(_prirazuje(self.metody[k]["telo"], typ, n) for k in self.vypoctove):
                    halda.setdefault("Z:" + typ, {"$typ": typ})[n] = E("stary", (typ, n), holy_typ(c["t"]))
        return halda

    def _over_stav(self, m):
        """Závisí výsledek na hodnotě pole z předchozího volání?"""
        videno = set()
        fronta = [m.vysledek] + [u.podm for u in m.odmitnuti]
        while fronta:
            x = fronta.pop()
            if x is None or not isinstance(x, E) or x.id in videno: continue
            videno.add(x.id)
            if x.op == "stary":
                raise Nepodporovano(f"výsledek závisí na poli {x.a[0]}.{x.a[1]}, které si pamatuje hodnotu z předchozího volání")
            if x.op == "def": fronta.append(x.a[0].vyraz)
            for a in x.a:
                q = a if isinstance(a, Smycka) else a.smycka if isinstance(a, Stav) else None
                if q is not None: fronta += [q.od, q.dokud, getattr(q, "zastav", None)]
                if isinstance(a, Stav): fronta += [a.zacatek, a.dalsi]
                if isinstance(a, Funkce): fronta.append(a.vysledek)
            fronta += V.deti(x)

    def _hodnota_ven(self, h, tok):
        """Pole v haldě nahradí jejich obsahem."""
        if h.op == "obj": return self._hodnota_ven(tok.heap[h.a[0]]["$"], tok) if "$" in tok.heap[h.a[0]] else h
        if h.op == "kdyz": return kdyz(h.a[0], self._hodnota_ven(h.a[1], tok), self._hodnota_ven(h.a[2], tok))
        return h

    # -- metody ---------------------------------------------------------------

    def _telo(self, m, tok):
        """Provede tělo metody. Odmítnutí přidá do self.udalosti, vrátí (hodnotu, stav po návratu)."""
        puvodni, self.udalosti = self.udalosti, []
        soubor, self.soubor = getattr(self, "soubor", None), m["soubor"]
        cesta = tok.cesta
        self.ramce.append(self._plna_cesta(tok, puvodni))
        self.drivejsi.append(_neodmitnuto(puvodni))
        tok = tok.kopie(ANO)
        telo = m["telo"]
        if telo is None: raise Nepodporovano(f"metoda {m['jmeno']} nemá tělo", m["radek"], m["soubor"])
        if vynasi := "Vynes" in _druhy(m):
            typ = f"System.Collections.Generic.List<{prvek_typ(holy_typ(m['vraci']))}>"
            tok.env["$vynos"] = self._objekt({"$": E("radaPrvku", (), typ), "$typ": typ}, tok)
        konec = self._prikaz(telo, tok) if telo["k"] in ("Blok",) else self._vyraz_telo(telo, tok)
        self.ramce.pop()
        self.drivejsi.pop()
        moje, self.udalosti = self.udalosti, puvodni
        drive, navraty = [], []
        for u in moje:
            if u.druh == "odmitni":
                self.udalosti.append(Udalost("odmitni", a_(cesta, *[ne(d) for d in drive], u.podm), text=u.text, radek=u.radek))
                self.udalosti[-1].soubor = getattr(u, "soubor", m["soubor"])
            else:
                navraty.append(u)
                drive.append(u.podm)
        if konec is not None: navraty.append(Udalost("vrat", ANO, NIC, heap=konec))
        self.soubor = soubor
        if not navraty: return tok.env["$vynos"] if vynasi else NIC, tok
        h, t = navraty[-1].hodnota, navraty[-1].heap
        for u in reversed(navraty[:-1]):
            h = kdyz(u.podm, u.hodnota, h)
            t = self._sluc(u.podm, u.heap, t)
        t = t.kopie(cesta)
        if vynasi: h = t.env.pop("$vynos")
        return h, t

    def _plna_cesta(self, tok, udalosti=None):
        """Podmínka, za které se běh dostane až sem (včetně dřívějších návratů a volajících metod)."""
        udalosti = self.udalosti if udalosti is None else udalosti
        return a_(*self.ramce[-1:], tok.cesta, *[ne(u.podm) for u in udalosti if u.druh != "odmitni"])

    def _vyraz_telo(self, telo, tok):
        self.udalosti.append(Udalost("vrat", ANO, self.v(telo, tok), heap=tok))
        return None

    def _zavolej(self, klic, tento, argumenty, tok, radek):
        m = self.metody[klic]
        if klic in self.zasobnik: raise Nepodporovano(f"rekurzivní metoda {m['jmeno']}", radek, self.soubor)
        jednoduche = m["vraci"] != "void" and all(x.t in V.CISLA | {"string", "bool"} for x in argumenty)
        if self.je_io(klic) and jednoduche: return self._zdroj(klic, m, argumenty, tok, radek)
        self.pouzite.add(klic)
        f = self._cista(klic, m, tento) if not self.je_io(klic) else None
        if f is not None:
            hodnoty = [self._hodnota_ven(x, tok) for x in argumenty]
            return E("volani", (f, *hodnoty), holy_typ(m["vraci"]))
        # stejné volání z jiné metody adaptéru (jiný výstup téhož výpočtu) se nevykládá znovu
        poprve = not self.zasobnik and tok.cesta is ANO
        objekty: list = []
        opakovani = (klic, _otisk(tento, tok.heap, objekty), tuple(_otisk(x, tok.heap, objekty) for x in argumenty),
                     tuple((str(o), tuple(sorted((n, _otisk(x, tok.heap, objekty)) for n, x in pole.items())))
                           for o, pole in sorted(tok.heap.items(), key=lambda p: str(p[0])) if str(o).startswith("Z:"))) if poprve else None
        if poprve and opakovani in self.vylozeno:
            h, halda, self._vystupni, udalosti, puvodni = self.vylozeno[opakovani]
            tok.heap = {**tok.heap, **{k: dict(v) for k, v in halda.items()}}
            for novy, stary in zip(objekty, puvodni): tok.heap[novy] = dict(halda[stary])     # co volání udělalo s předanými objekty
            self.udalosti += udalosti
            self._zopakovano += 1
            return h
        udalosti_pred = len(self.udalosti)
        env = {"tento": tento}
        for p, x in zip(m["param"], argumenty): env["par:" + p["n"]] = x
        self.zasobnik.append(klic)
        try:
            vnitrni = Tok(env, tok.heap, tok.cesta)
            h, po = self._telo(m, vnitrni)
        finally:
            self.zasobnik.pop()
        tok.heap = {k: dict(v) for k, v in po.heap.items()}
        self._vystupni = {p["n"]: po.env.get("par:" + p["n"]) for p in m["param"] if p["ref"] != "None"}
        h = self._auto(m["jmeno"], h, tok, radek) if h.op == "kdyz" else h
        if poprve: self.vylozeno[opakovani] = (h, {k: dict(v) for k, v in tok.heap.items()}, self._vystupni, self.udalosti[udalosti_pred:], objekty)
        return h

    def _cista(self, klic, m, tento):
        """Pomocná funkce jen nad čísly a řadami čísel zůstane ve specifikaci pojmenovaná."""
        if klic in self.funkce: return self.funkce[klic]
        self.funkce[klic] = None
        zakladni = V.CISLA | {"bool", "string"}
        rady = {"decimal[]", "double[]", "int[]"}
        if holy_typ(m["vraci"]) not in zakladni - {"string"} or not m["param"]: return None
        if any(holy_typ(p["t"]) not in zakladni | rady or p["ref"] != "None" for p in m["param"]): return None
        if klic.startswith("lokalni:"): return None
        f = Funkce(klic, m["jmeno"], m["soubor"], m["radek"])
        env = {"tento": tento if tento is not None and tento.op == "zive" else None}
        for p in m["param"]:
            t = holy_typ(p["t"])
            e = E("par", (f, p["n"]), t)
            f.parametry.append((p["n"], t))
            f.rozsah.parametry = [n for n, _ in f.parametry]
            env["par:" + p["n"]] = e
        zaloha = (self.rozsah, self.udalosti, dict(self.model.zdroje), self.ramce, self.drivejsi)
        body = {k: list(x) for k, x in self.body.items()}
        self.rozsah, self.udalosti, self.ramce, self.drivejsi = f.rozsah, [], [], []
        self.zasobnik.append(klic)
        try:
            h, po = self._telo(m, Tok(env, {}, ANO))
            cista = not self.udalosti and h.op != "obj" and h is not NIC
        except _NeniCista:
            cista = False
        finally:
            self.zasobnik.pop()
            self.rozsah, self.udalosti, zdroje, self.ramce, self.drivejsi = zaloha
        if not cista:
            self.model.zdroje, self.body = zdroje, body
            return None
        if any(g is not None and g.jmeno == f.jmeno for g in self.funkce.values()):      # stejně pojmenovaná metoda jiné třídy
            f.jmeno = f"{f.jmeno}_{str(m['typ']).split('.')[-1]}"
        f.vysledek = h
        self.funkce[klic] = f
        return f

    # -- data -----------------------------------------------------------------

    def je_io(self, klic) -> bool:
        """Načítá metoda data zvenku (přímo, nebo přes metodu, která nic nevrací)?"""
        if klic in self._io: return self._io[klic]
        self._io[klic] = False
        nalez = False

        def projdi(u):
            nonlocal nalez
            if isinstance(u, list):
                for x in u: projdi(x)
            elif isinstance(u, dict):
                if u.get("k") == "Volani":
                    if not u["vlastni"] and str(u.get("typ")).startswith(("System.IO.", "System.Net", "System.Data", "System.Environment", "System.Console")):
                        nalez = True
                    if u["vlastni"] and u["m"] in self.metody and self.metody[u["m"]]["vraci"] == "void" and self.je_io(u["m"]):
                        nalez = True
                if u.get("k") == "NovyObj" and str(u.get("typ")).startswith("System.IO."): nalez = True
                for x in u.values(): projdi(x)
        projdi(self.metody[klic]["telo"])
        self._io[klic] = nalez
        return nalez

    def _zdroj(self, klic, m, argumenty, tok, radek):
        if m["vraci"] == "void":
            raise Nepodporovano(f"metoda {m['jmeno']} načítá data uprostřed výpočtu a nevrací je", radek, self.soubor)
        for x in argumenty:
            if x.t not in V.CISLA | {"string", "bool"}:
                raise Nepodporovano(f"načítání dat {m['jmeno']} má jiný argument než číslo nebo text", radek, self.soubor)
        jmeno = f"{m['typ']}.{m['jmeno']}"
        self.model.zdroje.setdefault(jmeno, {"kratke": self._jedinecne(m["jmeno"], m["typ"]), "druh": "metoda", "typ": m["typ"], "jmeno": m["jmeno"], "klic": klic,
                                             "parametry": [p["n"] for p in m["param"]], "vraci": holy_typ(m["vraci"]),
                                             "soubor": m["soubor"], "radek": m["radek"]})
        e = E("data", (jmeno, *argumenty), holy_typ(m["vraci"]))
        if argumenty:
            self._odmitni(tok, E("dataSelhala", (e,), "bool"), f"zdroj dat {m['jmeno']} pro zadaný klíč nic nemá", radek)
        return self._z_dat(e, m["vraci"])

    def _z_dat(self, e, typ):
        """Údaj z načtených dat. Datum se v datech vede jako pořadové číslo dne."""
        t = holy_typ(typ)
        if t not in DATA: return e
        den = E(e.op, e.a, "int")
        self.model.data_dny.add(den)
        return _ze_dne(den, t) if not str(typ).strip().endswith("?") else kdyz(cmp_("==", E(e.op, e.a, "int?"), NIC), NIC, _ze_dne(den, t))

    def _pole_zive(self, typ, jmeno, radek, tok):
        clen = self._clen_typu(typ, jmeno, radek)
        if jmeno in tok.heap.get("Z:" + typ, {}): return tok.heap["Z:" + typ][jmeno]
        if self._ve_funkci() and any(_prirazuje(self.metody[k]["telo"], typ, jmeno) for k in self.vypoctove): raise _NeniCista()
        if clen["konst"]: return self.v(clen["konst"], None)
        t = holy_typ(clen["t"])
        if clen["pocatek"] and self._nemenne(typ, jmeno, clen):
            klic = (typ, jmeno)
            if klic not in self.pocatky:
                tok = Tok({}, {}, ANO)
                puvodni = self.rozsah, self.toky              # počáteční hodnota nevzniká ve smyčce, ze které se čte
                self.rozsah, self.toky = Rozsah("vypocet", "počáteční hodnota"), []
                try: z = self._zmraz(self.v(clen["pocatek"], tok), tok)
                except (Nepodporovano, _NeniCista, _SeznamZaznamu): z = None      # hodnotu dodá běžící kód
                finally: self.rozsah, self.toky = puvodni
                self.pocatky[klic] = z
                if z is not None and z.op in ("radaPrvku", "slovnik") and z not in self.model.tabulky: self.model.tabulky[z] = self._jedinecne(jmeno, typ)
            if self.pocatky[klic] is not None: return self.pocatky[klic]
        if t in self.typy: return self._zive(t, typ, jmeno)
        if je_rada(t) and self.za_behu is not None and self.typy.get(prvek_typ(t), {}).get("druh") == "Interface":       # seznam pravidel: každé je jiná třída
            tridy = self.za_behu(typ, jmeno, True) or []
            if 0 < len(tridy) <= 20 and len(set(tridy)) == len(tridy) and all(x in self.typy for x in tridy): return E("radaPrvku", [E("zive", (x,), x) for x in tridy], t)
        plne = f"{typ}.{jmeno}"
        self.model.zdroje.setdefault(plne, {"kratke": self._jedinecne(jmeno, typ), "druh": "pole", "typ": typ, "jmeno": jmeno, "parametry": [], "vraci": t,
                                            "soubor": None, "radek": None})
        return self._z_dat(E("data", (plne,), t), clen["t"])

    def _jedinecne(self, jmeno: str, typ: str) -> str:
        """Jméno dat nebo tabulky ve specifikaci; když ho už má jiná třída, přidá se jméno třídy."""
        obsazena = {z["kratke"] for z in self.model.zdroje.values()} | set(self.model.tabulky.values())
        return jmeno if jmeno not in obsazena else f"{jmeno}_{typ.split('.')[-1]}"

    def _zive(self, t, typ=None, jmeno=None):
        """Objekt, který drží běžící starý kód. Když ho může plnit víc tříd, zeptá se běžícího kódu, která to je."""
        tridy = [n for n, d in self.typy.items() if d["druh"] != "Interface" and (t in d.get("rozhrani", []) or n != t and self._je_potomek(n, t))]
        if self.typy[t]["druh"] == "Interface" and len(tridy) == 1: t = tridy[0]
        elif tridy and self.za_behu is not None and typ is not None:
            skutecna = self.za_behu(typ, jmeno)
            if skutecna in self.typy: t = skutecna
        return E("zive", (t,), t)

    def _je_potomek(self, t, predek) -> bool:
        while t in self.typy:
            t = self.typy[t].get("predek")
            if t == predek: return True
        return False

    def _zmraz(self, h, tok):
        if h.op == "obj":
            o = tok.heap[h.a[0]]
            if "$" in o: return self._zmraz(o["$"], tok)
            return E("zaznam", (o["$typ"], tuple(sorted((k, self._zmraz(v, tok)) for k, v in o.items() if k != "$typ"))), o["$typ"])
        h = _vypsane_pripojeni(h)
        if h.op == "dvojice": return E("dvojice", (h.a[0], self._zmraz(h.a[1], tok)), h.t)
        if h.op == "ntice": return E("ntice", [self._zmraz(x, tok) for x in h.a], h.t)
        if h.op in ("radaPrvku", "slovnik"):
            return E(h.op, [self._zmraz(x, tok) if isinstance(x, E) else x for x in h.a], h.t)
        return h

    def _nemenne(self, typ, jmeno, clen):
        """Pole s počáteční hodnotou, kterou žádná metoda nemění."""
        for m in self.metody.values():
            if _prirazuje(m["telo"], typ, jmeno): return False
        return True

    def _clen_typu(self, typ, jmeno, radek):
        t = self.typy.get(typ)
        if t is None or jmeno not in t["pole"]:
            raise Nepodporovano(f"neznámý člen {typ}.{jmeno}", radek, self.soubor)
        return t["pole"][jmeno]

    # -- příkazy ----------------------------------------------------------------

    def _odmitni(self, tok, podm, text, radek):
        p = a_(tok.cesta, podm)
        if p is NE: return
        u = Udalost("odmitni", p, text=text, radek=radek)
        u.soubor = self.soubor
        self.udalosti.append(u)

    def _prikaz(self, u, tok):
        """Provede příkaz; vrátí nový stav, nebo None, když tudy běh dál nepokračuje."""
        k, r = u["k"], u.get("r")
        if r: self.misto = r, self.soubor
        if k == "Blok":
            for p in u["p"]:
                if tok is None: break
                tok = self._prikaz(p, tok)
            return tok
        if k == "Nic": return tok
        if k == "Hotovo": return u["f"](tok)
        if k == "Prom":
            if u["h"] is not None: self._priprav(u["n"], self.v(u["h"], tok), tok, r, u["t"])
            else: tok.env[u["n"]] = None
            return tok
        if k == "Vyraz":
            self.v(u["a"], tok, prikaz=True)
            return tok
        if k == "Vrat":
            h = self.v(u["a"], tok) if u["a"] is not None else NIC
            self.udalosti.append(Udalost("vrat", tok.cesta, h, radek=r, heap=tok))
            return None
        if k == "Vynes":                                     # yield return: metoda skládá seznam, který nakonec vrátí
            self._knihovni({"o": {"k": "Hotovo", "h": tok.env["$vynos"]}, "arg": [u["a"]], "ref": ["None"], "t": "void"}, tok, r, "Add", tok.env["$vynos"].t)
            return tok
        if k == "Vyhod":
            self._odmitni(tok, ANO, _zprava(u["a"]), r)
            return None
        if k == "Kdyz":
            c = self.v(u["c"], tok)
            self._bod(u, tok, c)
            return self._kdyz(c, u["a"], u["b"], tok, r)
        if k in ("Pro", "Dokud", "ProKazdy"): return self._smycka(u, tok)
        if k == "Prepinac": return self._prepinac(u, tok)
        if k in ("Prerus", "Pokracuj"):
            self.udalosti.append(Udalost(k, tok.cesta, heap=tok, radek=r))
            return None
        raise Nepodporovano(f"příkaz „{u.get('zdroj', k)}“ ({u.get('druh', k)}) výklad nezná", r, self.soubor)

    def _bod(self, u, tok, c, strany=(True, False)):
        """Zapamatuje si, za jaké podmínky se dá dojít do větve starého kódu. Prázdný seznam = výklad ví, že nijak."""
        if "poz" not in u: return
        for strana in strany:
            cile = self.body.setdefault((self.soubor, u["poz"], strana), [])
            cil = NE if c is NE and strana or c is ANO and not strana else a_(self._plna_cesta(tok), *(x for d in self.drivejsi for x in d), *_neodmitnuto(self.udalosti), c if strana else ne(c))
            if cil is not NE and cil not in cile: cile.append(cil)

    def _priprav(self, n, h, tok, radek, t=None):
        plati = tok.cesta.a if tok.cesta.op == "a" else (tok.cesta,)
        while h.op == "kdyz" and NIC in h.a[1:] and (h.a[0] in plati or ne(h.a[0]) in plati): h = h.a[1 if h.a[0] in plati else 2]
        if h.op == "kdyz" and NIC in h.a[1:]:                # nalezený záznam, nebo nic: samotný záznam dostane jméno
            i = 2 if h.a[1] is NIC else 1
            zaznam = h.a[i]
            if zaznam.op == "prvek" and zaznam.a[0].op in ("vyber", "serad") and zaznam.t in self.typy:
                puvodni, tok.cesta = tok.cesta, a_(tok.cesta, h.a[0] if i == 1 else ne(h.a[0]))
                zaznam = self._definuj(n, zaznam, tok, radek)
                tok.cesta = puvodni
                h = kdyz(h.a[0], zaznam, NIC) if i == 1 else kdyz(h.a[0], NIC, zaznam)
        if h.t in self.typy and self.typy[h.t]["druh"] == "Struct" and h.op in ("obj", "zaznam", "kdyz"): h = self._pojmenuj_cleny(n, h, tok, radek)
        tok.env[n] = self._definuj(n, h, tok, radek)

    def _pojmenuj_cleny(self, n, h, tok, radek):
        """Vlastní typ pro částku nebo procento (struct) je hodnota jako číslo: její údaje dostanou jméno proměnné."""
        cleny = self._cleny_vetvi(h, tok)
        if cleny is None: return h
        cisla = [k for k, x in cleny.items() if isinstance(x, E) and x.t in V.CISLA]
        for k in cisla: cleny[k] = self._definuj(n if len(cisla) == 1 else f"{n.split('@')[0]}{k}", cleny[k], tok, radek)
        return self._objekt(cleny, tok)

    def _pricti_kdyz(self, c, nova, stara, tok):
        """Krok sčítání, který se provede jen za podmínky: součet + (přírůstek, když c, jinak 0)."""
        if c is ANO: return nova
        if nova.t in V.CISLA:
            y = _prirustek(nova, stara, "+", self.rozsah)
            return kdyz(c, nova, stara) if y is None or y.t not in V.CISLA else bin_("+", stara, kdyz(c, y, konst(0, y.t)), nova.t)
        x, y = self._cleny_vetvi(nova, tok), self._cleny_vetvi(stara, tok)
        if x is None or y is None or x["$typ"] != y["$typ"] or self.typy.get(x["$typ"], {}).get("druh") != "Struct": return kdyz(c, nova, stara)
        return self._objekt({k: self._pricti_kdyz(c, h, y[k], tok) if isinstance(h, E) else h for k, h in x.items()}, tok)

    def _auto(self, n, h, tok, radek):
        """Jméno pro složitou hodnotu, která ho v kódu nemá (výsledek metody, předmět přepínače)."""
        if h.op not in ("kdyz", "+", "-", "*", "/", "fce", "agreg") or h.t not in V.CISLA: return h
        klic = (id(self.rozsah), n, h.id)
        if klic not in self.automaticke: self.automaticke[klic] = self._definuj(n, h, tok, radek)
        return self.automaticke[klic]

    def _definuj(self, n, h, tok, radek):
        """Složitější hodnota přiřazená do proměnné nebo pole dostane jméno (definici)."""
        if h.op in ("vyber", "mapa") or h.op == "prvek" and h.a[0].op in ("vyber", "serad") \
                or h.op in ("+", "-", "*", "/", "%", "kdyz", "zaokr", "fce", "neg", "prevod", "volani", "agreg") and (h.t in V.CISLA or h.t == "string" and h.op == "kdyz") \
                and not (h.t in CELE and h.op in "+-" and V.je_konst(h.a[1])):   # i + 1 jméno nepotřebuje
            if h.op == "kdyz" and _je_nic(h) is not NE: return h          # hodnota, která může chybět: „chybí“ jméno mít nemůže
            klic = (self.rozsah, n.split("@")[0], h.id)              # táž metoda se stejnými údaji podruhé: stačí jedno jméno
            d = self.stejne.get(klic)
            if d is not None and any(x is d for x in self.rozsah.definice):
                d.cesta = nebo(d.cesta, self._plna_cesta(tok))
                return E("def", (d,), h.t)
            d = self.stejne[klic] = Definice(n.split("@")[0], h, self.rozsah, radek)
            d.cesta, d.soubor = self._plna_cesta(tok), self.soubor
            self.rozsah.definice.append(d)
            h = E("def", (d,), h.t)
        return h

    def _kdyz(self, c, ano, jinak, tok, u_radek):
        if c is ANO: return self._prikaz(ano, tok)
        if c is NE: return self._prikaz(jinak, tok) if jinak else tok
        cesta, zacatek = tok.cesta, _poradi[0]
        t1 = self._prikaz(ano, tok.kopie(a_(cesta, c)))
        t2 = tok.kopie(a_(cesta, ne(c)))
        if jinak: t2 = self._prikaz(jinak, t2)
        if t1 is None and t2 is None: return None
        # Kde jedna větev skončila, pokračuje se se stavem druhé; pořadí událostí hlídá zbytek.
        if t1 is None or t2 is None:
            zbyla = t1 or t2
            for n, h in zbyla.env.items():                   # if (x == null) return …; dál už x chybět nemůže
                if h is not None and h.op == "kdyz" and h.a[0] in (c, ne(c)) and NIC in h.a[1:]: zbyla.env[n] = h.a[1 if (h.a[0] is c) == (t2 is None) else 2]
            zbyla.cesta = cesta if self._skoncila_navratem() else zbyla.cesta
            return zbyla
        t = self._sluc(c, t1, t2)
        t.cesta = cesta
        self._pojmenuj_spojene(c, t1, t2, t, u_radek, zacatek)
        return t

    def _pojmenuj_spojene(self, c, t1, t2, t, radek, zacatek):
        """Proměnná, kterou podmínka mění, dostane po podmínce jméno: x = … když c, … jinak.
        Větvení vzniklé uvnitř této podmínky (else if) se rozvine do jednoho."""
        spojena = lambda e, n: e.op == "def" and getattr(e.a[0], "spojena", False) and e.a[0].jmeno == n and e.a[0].poradi > zacatek
        for n, h in t.env.items():
            x, y = t1.env.get(n), t2.env.get(n)
            if h is None or h.op != "kdyz" or h.t not in V.CISLA | {"string"} or x is None or y is None or x is y or n.startswith(("par:", "$")): continue
            rozvin = lambda e: e.a[0].vyraz if spojena(e, n.split("@")[0]) else e
            self._priprav(n, kdyz(c, rozvin(x), rozvin(y)), t, radek)
            if t.env[n].op == "def": t.env[n].a[0].spojena = True
        for o, pole in t.heap.items():
            a, b = t1.heap.get(o), t2.heap.get(o)
            if a is None or b is None: continue
            for n, h in pole.items():
                if not isinstance(h, E) or h.op != "kdyz" or h.t not in V.CISLA | {"string"} or a[n] is b[n]: continue
                rozvin = lambda e: e.a[0].vyraz if spojena(e, n) else e
                pole[n] = self._definuj(n, kdyz(c, rozvin(a[n]), rozvin(b[n])), t, radek)
                if pole[n].op == "def": pole[n].a[0].spojena = True

    def _skoncila_navratem(self):
        # Návraty, odmítnutí i přerušení jsou v seznamu událostí před vším dalším, první splněná rozhoduje.
        return True

    def _sluc(self, c, t1, t2):
        if t1 is t2: return t1
        env = {}
        for n in list(t1.env) + [n for n in t2.env if n not in t1.env]:
            if n in t1.env and n in t2.env:
                x, y = t1.env[n], t2.env[n]
                env[n] = x if x is y else y if x is None else x if y is None else _spoj(c, x, y)
        heap = {}
        for o in list(t1.heap) + [o for o in t2.heap if o not in t1.heap]:
            if o in t1.heap and o in t2.heap:
                a, b = t1.heap[o], t2.heap[o]
                heap[o] = {n: (a[n] if a[n] is b[n] or not isinstance(a[n], E) else _spoj(c, a[n], b[n])) for n in a}
            else:
                heap[o] = dict(t1.heap.get(o) or t2.heap[o])
        return Tok(env, heap, t2.cesta)

    def _prepinac(self, u, tok):
        a = self.v(u["a"], tok)
        vetve, jinak = [], None
        for v in u["vetve"]:
            c = NE
            for z in v["vzory"]:
                if z.get("jinak"): jinak = v
                else: c = nebo(c, a_(self._vzor(z["vzor"], a, tok), self.v(z["kdyz"], tok) if z["kdyz"] else ANO))
            vetve.append((c, v))
            self._bod(v, tok, NE, (True,))
        puvodni, self.udalosti = self.udalosti, []

        def postupne(i, t):
            if t is None: return None
            if i == len(vetve):
                if jinak: self._bod(jinak, t, ANO, (True,))
                return telo(jinak, t) if jinak else t
            c, v = vetve[i]
            self._bod(v, t, c, (True,))
            if c is NE: return postupne(i + 1, t)
            if c is ANO: return telo(v, t)
            t1 = telo(v, t.kopie(a_(t.cesta, c)))
            t2 = postupne(i + 1, t.kopie(a_(t.cesta, ne(c))))
            if t1 is None or t2 is None: return t1 or t2
            s = self._sluc(c, t1, t2)
            return s

        def telo(v, t):
            zac = len(self.udalosti)
            po = self._prikaz({"k": "Blok", "p": v["telo"]}, t)
            # „break“ uvnitř větve přepínače končí jen přepínač
            moje, self.udalosti = self.udalosti[zac:], self.udalosti[:zac]
            konce = []
            for x in moje:
                if x.druh == "Prerus": konce.append(x)
                else: self.udalosti.append(x)
            if not konce: return po
            if po is None and len(konce) == 1: return konce[0].heap
            for x in reversed(konce):
                po = x.heap if po is None else self._sluc(x.podm, x.heap, po)
            return po
        cesta = tok.cesta
        po = postupne(0, tok.kopie())
        self.udalosti = puvodni + self.udalosti
        if po is not None:
            po.cesta = cesta
            for n, h in list(po.env.items()):
                if h is not None and h.op == "kdyz" and h.t in V.CISLA and h is not tok.env.get(n) and not n.startswith(("par:", "$")):
                    self._priprav(n, h, po, u.get("r"))
            for o, pole in po.heap.items():
                for n, h in pole.items():
                    if isinstance(h, E) and h.op == "kdyz" and h.t in V.CISLA and h is not tok.heap.get(o, {}).get(n):
                        pole[n] = self._definuj(n, h, po, u.get("r"))
        return po

    # -- smyčky -------------------------------------------------------------------

    def _smycka(self, u, tok):
        """Smyčka jako posloupnost. Když to nejde (třeba prochází pár vypsaných objektů), rozepíše se po krocích."""
        r, definic, smycek, udalosti = u.get("r"), len(self.rozsah.definice), len(self.rozsah.smycky), len(self.udalosti)
        self._bod(u, tok, ANO, (True,))
        zaloha, body = tok.kopie(), {k: list(x) for k, x in self.body.items()}
        try: return self._smycka_obecna(u, tok)
        except Nepodporovano as e:
            del self.rozsah.definice[definic:], self.rozsah.smycky[smycek:], self.udalosti[udalosti:]
            self.body = body
            try: return self._smycka_po_krocich(u, zaloha, r)
            except Nepodporovano as e2:
                if getattr(e2, "nejde_rozepsat", False): raise e from None
                raise

    def _smycka_po_krocich(self, u, tok, r):
        """Smyčka s pár kroky: tělo se provede pro každý krok zvlášť."""
        def nejde():
            e = Nepodporovano("smyčka nejde rozepsat", r, self.soubor)
            e.nejde_rozepsat = True
            return e
        preruseni = []                                       # (podmínka, stav) po break

        def telo(t):
            """Jeden krok; continue a break uvnitř se tu vyřídí."""
            zac = len(self.udalosti)
            po = self._prikaz(u["telo"], t)
            moje, drive, pokracuj = self.udalosti[zac:], [], []
            del self.udalosti[zac:]
            for x in moje:
                x.podm = a_(*[ne(d) for d in drive], x.podm)
                if x.druh == "Pokracuj": pokracuj.append(x)
                elif x.druh == "Prerus": preruseni.append((x.podm, x.heap))
                else: self.udalosti.append(x); continue
                drive.append(x.podm)
            for x in reversed(pokracuj): po = x.heap if po is None else self._sluc(x.podm, x.heap, po)
            return po
        cesta = tok.cesta

        def dalsi(t):
            """Po kroku, který mohl skončit přes break, se dál jde jen v opačném případě."""
            if t is not None and preruseni: t.cesta = a_(cesta, *[ne(c) for c, _ in preruseni])
            return t
        if u["k"] == "ProKazdy":
            polozky = self._vypsana(self._rada(self.v(u["a"], tok), tok, r), tok)
            if polozky is None: raise nejde()
            for c, x in polozky:
                def s_prvkem(t, x=x):
                    t.env[u["n"]] = x
                    return telo(t)
                tok = dalsi(self._kdyz(c, {"k": "Hotovo", "f": s_prvkem}, None, tok, r))
                if tok is None: break
        else:
            for p in u.get("pred") or []: tok = self._prikaz(p, tok)

            def od_kroku(t, kolikaty):
                """Další krok leží uvnitř podmínky toho předchozího, takže počítadlo smyčky zůstává známé číslo."""
                c = ANO if u["c"] is None or kolikaty == 0 and u["k"] == "Dokud" and not u["napred"] else self.v(u["c"], t)
                if c is NE: return t
                if kolikaty == 40 or c is not ANO and kolikaty >= 12: raise nejde()

                def krok(t1):
                    cesta1 = t1.cesta
                    po = telo(t1)
                    if po is None: return None
                    if preruseni: po.cesta = a_(cesta1, *[ne(c) for c, _ in preruseni])
                    for p in u.get("krok") or []: self.v(p["a"], po, prikaz=True) if p["k"] == "Vyraz" else self._prikaz(p, po)
                    return od_kroku(po, kolikaty + 1)
                return self._kdyz(c, {"k": "Hotovo", "f": krok}, None, t, r)
            tok = od_kroku(tok, 0)
        for c, t in reversed(preruseni): tok = t if tok is None else self._sluc(c, t, tok)
        if tok is not None: tok.cesta = cesta
        return tok

    def _smycka_obecna(self, u, tok):
        r = u.get("r")
        if u["k"] == "Pro":
            for p in u["pred"]: tok = self._prikaz(p, tok)
        rada = None
        dokud = None
        if u["k"] == "ProKazdy":
            zdroj = _bez_prevodu(u["a"])
            if zdroj["k"] == "Volani" and zdroj["n"] == "TakeWhile" and zdroj["typ"] == "System.Linq.Enumerable":
                dokud = zdroj["arg"][1]                      # podmínka se vyhodnocuje až v každém kroku
                u = dict(u, a=zdroj["arg"][0])
            rada = self._rada(self.v(u["a"], tok), tok, r)
            polozky = self._vypsana(rada, tok)
            if polozky is not None and dokud is None and not _obsahuje_skok(u["telo"]):
                for c, x in polozky:                         # prvky vypsané v kódu: tělo se provede pro každý zvlášť
                    tok.env[u["n"]] = x
                    tok = self._kdyz(c, u["telo"], None, tok, r)
                    if tok is None: return None
                return tok
            tok.env["$i"] = konst(0, "int")
        self.citac += 1
        cislo = self.citac
        menene: list = []
        typy_promennych: dict = {}
        rodic = self.rozsah
        if u["k"] == "Dokud" and not u["napred"] or u.get("opacne"):
            if u.get("opacne"): raise Nepodporovano("smyčka until", r, self.soubor)
            menene.append(("env", "$poprve"))
            tok.env["$poprve"] = ANO
        dny: dict = {}                         # proměnná s datem, které smyčka posouvá → skrytá proměnná s číslem dne
        sloty: dict = {}                       # proměnná s objektem, který se v každém kroku vymění za jiný → objekt, do kterého se členy kopírují
        while True:
            smycka = Smycka(rodic, Rozsah("smycka", f"smyčka {cislo}", rodic), r)
            smycka.cesta = self._plna_cesta(tok)
            smycka.telo.smycka = smycka
            ix = E("prom", (smycka,), "int")
            zac = tok.kopie(ANO)
            stavy = {}
            for druh, *kde in menene:
                puvodni = tok.env.get(kde[0]) if druh == "env" else tok.heap[kde[0]][kde[1]]
                # deklarovaná před smyčkou bez hodnoty; překladač hlídá, že se dřív zapíše, než čte
                if puvodni is None: puvodni = E("stary", ("proměnná", kde[0].split("@")[0]), typy_promennych[kde[0]])
                jm = kde[0].split("@")[0].removeprefix("par:") if druh == "env" else self._jmeno_objektu(tok, kde[0], kde[1])
                s = Stav(jm, puvodni.t, smycka)
                s.zacatek = puvodni
                stavy[(druh, *kde)] = s
                e = E("sek", (s, ix), puvodni.t)
                if druh == "env": zac.env[kde[0]] = e
                else: zac.heap[kde[0]][kde[1]] = e
            for n, skryta in dny.items(): zac.env[n] = _ze_dne(zac.env[skryta], tok.env[n].t)
            pred = dict(zac.env)
            self.drivejsi.append([self._plna_cesta(tok), *_neodmitnuto(self.udalosti)])      # co platí před smyčkou, platí i v ní
            udalosti, self.udalosti, self.rozsah = self.udalosti, [], smycka.telo
            ramce, self.ramce = self.ramce, []
            self.toky.append(tok)
            try:
                if u["k"] == "ProKazdy":
                    i = zac.env["$i"]
                    podm = cmp_("<", i, self._delka(rada))
                    zac.env[u["n"]] = self._prvek(rada, i, prvek_typ(rada.t))
                    if dokud is not None: podm = a_(podm, self.v(dokud, zac).a[0].zavolej([zac.env[u["n"]]], zac, r))
                elif u["c"] is None: podm = ANO
                else: podm = self.v(u["c"], zac)
                if ("env", "$poprve") in stavy: podm = nebo(zac.env["$poprve"], podm)
                po = self._prikaz(u["telo"], zac)
                po, zastav, navrat, odmitnuti = self._dotek(po, zac)
                if po is not None:
                    if u["k"] == "Pro":
                        for p in u["krok"]: self.v(p["a"], po, prikaz=True) if p["k"] == "Vyraz" else self._prikaz(p, po)
                    if u["k"] == "ProKazdy": po.env["$i"] = bin_("+", po.env["$i"], konst(1, "int"), "int")
                    if ("env", "$poprve") in stavy: po.env["$poprve"] = NE
            except _SeznamZaznamu as e:
                if e.o not in tok.heap or any(e.o in t.heap for t in self.toky[:-1]): raise
                self._po_clenech(tok, e.o, e.typ, r)
                menene, typy_promennych = [x for x in menene if x[0] == "env"], typy_promennych
                continue
            finally:
                self.toky.pop()
                self.drivejsi.pop()
                self.udalosti, self.rozsah, self.ramce = udalosti, rodic, ramce
            if po is None: po = zac
            nove = []
            for n, skryta in dny.items():
                po.env[skryta], po.env[n] = _cislo_dne(po.env[n]), tok.env[n]
            nova_data = [n for n, x in po.env.items() if n not in dny and n in tok.env and tok.env[n] is not None and tok.env[n].op == "datum"
                         and x is not None and x is not tok.env[n] and _datum_vetvi(x) is not None]
            if nova_data:
                for n in nova_data:
                    dny[n] = n.replace("@", "Den@", 1) if "@" in n else n + "Den"
                    tok.env[dny[n]] = _cislo_dne(tok.env[n])
                continue
            for n, slot in sloty.items():
                if po.env[n].op == "obj" and po.env[n].a[0] == slot: continue
                cleny = self._cleny_vetvi(po.env[n], po)
                if cleny is None or cleny["$typ"] != tok.heap[slot]["$typ"]: raise Nepodporovano(f"proměnná {n.split('@')[0]} s objektem, který smyčka mění", r, self.soubor)
                po.heap[slot], po.env[n] = cleny, tok.env[n]
            vymenene = [n for n, x in po.env.items() if n not in sloty and n in tok.env and tok.env[n] is not None and x is not None and x is not tok.env[n]
                        and tok.env[n].op in ("obj", "zaznam") and self._cleny_hodnoty(tok.env[n], tok) is not None and self._cleny_vetvi(x, po) is not None]
            if vymenene:
                for n in vymenene:
                    tok.env[n] = self._objekt(self._cleny_hodnoty(tok.env[n], tok), tok)
                    sloty[n] = tok.env[n].a[0]
                continue
            for n, x in po.env.items():
                if n in tok.env and ("env", n) not in stavy and x is not pred.get(n) and x is not tok.env[n]:
                    nove.append(("env", n))
                    typy_promennych[n] = x.t
            for o, clen in tok.heap.items():
                for n in clen:
                    if not isinstance(clen[n], E) and po.heap[o][n] == clen[n]: continue            # jméno třídy
                    if ("heap", o, n) not in stavy and po.heap[o][n] is not clen[n]: nove.append(("heap", o, n))
            if u["k"] == "ProKazdy": nove = [x for x in nove if x != ("env", u["n"])]
            if not nove: break
            menene += nove
            if len(menene) > 60: raise Nepodporovano("smyčka mění příliš mnoho proměnných", r, self.soubor)
        for (druh, *kde), s in stavy.items():
            s.dalsi = po.env[kde[0]] if druh == "env" else po.heap[kde[0]][kde[1]]
        self._zarad(smycka, stavy, podm, zastav, ix, rada is not None)
        dosad = lambda e: self._dosad(e, smycka.vzavrene, smycka.telo)
        for o in odmitnuti: o.podm = dosad(o.podm)
        if navrat is not None:
            h_ven = navrat[1] if navrat[1].op == "obj" and navrat[1].a[0] in tok.heap else None
            cleny = navrat[2] and {n: dosad(y) if isinstance(y, E) else y for n, y in navrat[2].items()}
            navrat = (dosad(navrat[0]), dosad(navrat[1]) if cleny is None and h_ven is None else NIC, cleny)
        rodic.smycky.append(smycka)

        konec = smycka.konec
        for (druh, *kde), s in stavy.items():
            h = V.nahrad(smycka.uzavrene[s], {smycka.ix: konec}) if s in smycka.uzavrene else E("sek", (s, konec), s.t)
            if druh == "env": tok.env[kde[0]] = h
            else: tok.heap[kde[0]][kde[1]] = h
        for n, skryta in dny.items(): tok.env[n] = _ze_dne(tok.env.pop(skryta), tok.env[n].t)
        for o in odmitnuti:
            if o.podm is NE or a_(o.podm, cmp_(">=", smycka.ix, smycka.od)) is NE: continue
            self._odmitni(tok, E("existuje", (smycka, o.podm), "bool"), o.text, o.radek)
        if navrat is not None:
            c, h, cleny = navrat
            posledni = bin_("-", konec, konst(1, "int"), "int")
            # Návrat ze smyčky: rozhodl poslední provedený krok.
            nastal = a_(cmp_("<", smycka.od, konec), E("vkroku", (smycka, posledni, c), "bool"))
            v_kroku = lambda y: E("datum", tuple(map(v_kroku, y.a)), y.t) if y.op == "datum" else y if V.je_konst(y) else E("vkroku", (smycka, posledni, y), y.t)
            t = tok.kopie()
            if h_ven is not None: h = h_ven          # objekt založený před smyčkou: co v něm je, říká stav po posledním kroku
            elif cleny is not None:                    # objekt: každý jeho člen je hodnota z posledního kroku
                if any(isinstance(y, E) and y.op == "obj" for y in cleny.values()): raise Nepodporovano("návrat objektu s dalšími objekty zevnitř smyčky", r, self.soubor)
                h = self._objekt({n: v_kroku(y) if isinstance(y, E) else y for n, y in cleny.items()}, t)
                tok.heap[h.a[0]] = t.heap[h.a[0]]
            elif h.op in ("obj", "kdyz") and h.t not in V.CISLA | {"bool", "string"}: raise Nepodporovano("návrat objektu zevnitř smyčky", r, self.soubor)
            else: h = v_kroku(h)
            self.udalosti.append(Udalost("vrat", a_(tok.cesta, nastal), h, heap=t, radek=r))
        tok.env.pop("$i", None)
        tok.env.pop("$poprve", None)
        return tok

    def _cleny_vetvi(self, h, tok) -> dict | None:
        """Členy objektu, i když ho vybírá podmínka (v každé větvi jiný objekt téže třídy)."""
        if h.op != "kdyz": return self._cleny_hodnoty(h, tok)
        x, y = self._cleny_vetvi(h.a[1], tok), self._cleny_vetvi(h.a[2], tok)
        if x is None or y is None or x["$typ"] != y["$typ"] or set(x) != set(y): return None
        return {n: x[n] if not isinstance(x[n], E) else _spoj(h.a[0], x[n], y[n]) for n in x}

    def _po_clenech(self, tok, o, typ, r):
        """Seznam objektů → samostatná řada pro každý člen."""
        obsah = _vypsane_pripojeni(tok.heap[o]["$"])
        if obsah.op != "radaPrvku": raise Nepodporovano("seznam objektů, do kterého se přidává ve smyčce", r, self.soubor)
        polozky = [self._cleny_vetvi(x, tok) for x in obsah.a]
        if any(p is None or p["$typ"] != typ for p in polozky): raise Nepodporovano("seznam s objekty různých tříd", r, self.soubor)
        pole = {"$typ": f"System.Collections.Generic.List<{typ}>", "$n": konst(len(polozky), "int")}
        if typ.startswith("("):
            for i, t in enumerate(typy_ntice(typ).values()):
                if t not in V.CISLA | {"bool", "string"}: raise Nepodporovano(f"seznam n-tic s hodnotou typu {t}", r, self.soubor)
                pole[f"Item{i + 1}"] = E("radaPrvku", [p[f"Item{i + 1}"] for p in polozky], t + "[]")
        polozky = [self._do_sloupcu(p, tok, r) for p in polozky]
        for n, t in self._sloupce_typu(typ, r).items():
            if n not in pole: pole[n] = E("radaPrvku", [p[n] for p in polozky], t + "[]")
        tok.heap[o] = pole

    def _sloupce_typu(self, typ, r, hloubka=0) -> dict[str, str]:
        """Údaje objektu, které se v seznamu vedou jako samostatné řady: jméno (i „Castka.Hodnota“) → typ."""
        ven, predek = {}, typ
        while predek in self.typy:
            for n, c in self.typy[predek]["pole"].items():
                if c["static"] or c.get("getter") or c["konst"] or n in ven: continue
                t = holy_typ(c["t"])
                if t in DATA or self.typy.get(t, {}).get("druh") == "Enum": t = "int"        # datum jako pořadové číslo dne
                if t in V.CISLA | {"bool", "string"}: ven[n] = t
                elif t in self.typy and self.typy[t].get("druh") != "Interface" and hloubka < 3 and (dalsi := self._sloupce_typu(t, r, hloubka + 1)):
                    ven.update({f"{n}.{k}": x for k, x in dalsi.items()})
                else: raise Nepodporovano(f"seznam objektů, které obsahují další objekty ({n})", r, self.soubor)
            predek = self.typy[predek].get("predek")
        return ven

    def _do_sloupcu(self, cleny, tok, r) -> dict:
        ven = {}
        for n, x in cleny.items():
            if not isinstance(x, E) or x is NIC: ven[n] = x
            elif x.t in DATA: ven[n] = self._den_do_seznamu(x, r)
            elif x.t not in V.CISLA | {"bool", "string"} and (dalsi := self._cleny_vetvi(x, tok)) is not None:
                ven.update({f"{n}.{k}": y for k, y in self._do_sloupcu(dalsi, tok, r).items() if k != "$typ"})
            else: ven[n] = x
        return ven

    def _ze_sloupcu(self, obj, n, typ, i, tok) -> E:
        """Vnořený objekt jedné položky seznamu složený zpátky ze sloupců."""
        ven = {"$typ": typ}
        for k in [k[len(n) + 1:] for k in obj if k.startswith(n + ".")]:
            prvni = k.split(".")[0]
            if prvni in ven: continue
            t = holy_typ(self._clen_typu(typ, prvni, None)["t"])
            x = obj.get(f"{n}.{prvni}")
            if x is None: ven[prvni] = self._ze_sloupcu(obj, f"{n}.{prvni}", t, i, tok)
            elif t in DATA: ven[prvni] = _ze_dne(self._prvek(x, i, "int"), t)
            else: ven[prvni] = x.a[1] if x.op == "novaRada" else self._prvek(x, i, prvek_typ(x.t))
        return self._objekt(ven, tok)

    def _den_do_seznamu(self, x, r):
        den = _datum_vetvi(x)
        if den is None: raise Nepodporovano("seznam objektů s datem, které může chybět", r, self.soubor)
        return _cislo_dne(den)

    def _pridej_objekt(self, o, x, tok, r):
        """seznam.Add(objekt)."""
        pole = tok.heap[o.a[0]]
        if x.op == "ntice": x = E("ntice", x.a, prvek_typ(pole["$typ"]))
        cleny = self._cleny_vetvi(x, tok)
        if cleny is None: raise Nepodporovano("přidání objektu, jehož hodnoty nejsou známé", r, self.soubor)
        if "$n" in pole or self.rozsah.druh == "smycka": cleny = self._do_sloupcu(cleny, tok, r)
        if "$n" not in pole:
            if self.rozsah.druh != "smycka": return False       # vypsaný seznam (i s podmíněnými prvky), stačí obyčejná řada
            if self.toky and any(o.a[0] in t.heap for t in self.toky): raise _SeznamZaznamu(o.a[0], cleny["$typ"])
            self._po_clenech(tok, o.a[0], cleny["$typ"], r)
            pole = tok.heap[o.a[0]]
        for n in pole:
            if n in ("$typ", "$n"): continue
            if n not in cleny: raise Nepodporovano("seznam s objekty různých tříd", r, self.soubor)
            pole[n] = E("pripoj", (pole[n], cleny[n]), pole[n].t)
        pole["$n"] = bin_("+", pole["$n"], konst(1, "int"), "int")
        return True

    def _dotek(self, po, zac):
        """Zpracuje break/continue/return/throw uvnitř těla smyčky."""
        zastav, navraty, odmitnuti, drive = NE, [], [], []
        konce = []
        for x in self.udalosti:
            c = a_(*[ne(d) for d in drive], x.podm)
            if x.druh == "odmitni":
                x.podm = c
                odmitnuti.append(x)
                continue
            if x.druh == "Pokracuj": konce.append((x.podm, x.heap))
            else:
                konce.append((x.podm, x.heap))
                zastav = nebo(zastav, c)
                if x.druh == "vrat": navraty.append((c, x.hodnota, self._cleny_vetvi(x.hodnota, x.heap) if x.heap is not None else None))
            drive.append(x.podm)
        for c, t in reversed(konce):
            po = t if po is None else self._sluc(c, t, po)
        navrat = None
        if navraty:
            c, h, cleny = navraty[-1]
            for c, x, jine in reversed(navraty[:-1]):
                h = kdyz(c, x, h)
                cleny = None if cleny is None or jine is None or cleny["$typ"] != jine["$typ"] else {n: y if not isinstance(y, E) else _spoj(c, jine[n], y) for n, y in cleny.items()}
            navrat = (nebo(*[c for c, _, _ in navraty]), h, cleny)
        return po, zastav, navrat, odmitnuti

    def _jmeno_objektu(self, tok, o, clen):
        if clen == "$":
            for n, h in tok.env.items():
                if h is not None and h.op == "obj" and h.a[0] == o and "@" in n: return n.split("@")[0]
            for p in tok.heap.values():
                for n, h in p.items():
                    if isinstance(h, E) and h.op == "obj" and h.a[0] == o: return n
            return "řada"
        return clen

    def _zarad(self, smycka, stavy, podm, zastav, ix, pres_prvky):
        """Pozná index, konec smyčky a druh každé posloupnosti."""
        telo = smycka.telo
        jen_index = lambda e: E("sek", (e, ix), e.t)
        meni_se = lambda x: (x.op == "sek" and x.a[0].smycka is smycka) or x is ix or (x.op == "def" and x.a[0].rozsah is telo) \
            or (x.op in ("sek", "def") and _uvnitr(x.a[0].smycka.rozsah if x.op == "sek" else x.a[0].rozsah, telo))
        # index: celé číslo, které v každém kroku roste o 1
        indexy = [s for s in stavy.values() if s.t in CELE and s.dalsi is bin_("+", jen_index(s), konst(1, "int"), s.t)]
        index = next((s for s in indexy if V.obsahuje(podm, jen_index(s))), indexy[0] if indexy else None)
        if index is not None:
            smycka.od, smycka.jmeno_ix = index.zacatek, index.jmeno if index.jmeno != "$i" else "i"
        else:
            smycka.od, smycka.jmeno_ix = konst(0, "int"), "krok"
        smycka.ix = ix
        vzavrene = {}
        for s in stavy.values():
            if s is index: s.druh, vzavrene[jen_index(s)] = "index", ix
            elif s.t in CELE and index is not s:
                d = _rozdil(s.dalsi, jen_index(s))
                if d is not None and not V.obsahuje(d, meni_se):
                    s.druh = "linearni"
                    kroku = bin_("-", ix, smycka.od, "int")
                    vzavrene[jen_index(s)] = bin_("+", s.zacatek, bin_("*", d, kroku, "int"), s.t) if not (V.je_konst(d) and d.a[0] < 0) \
                        else bin_("-", s.zacatek, bin_("*", konst(-d.a[0], "int"), kroku, "int"), s.t)
        for s in stavy.values():                             # while (seznam.Count < n) seznam.Add(…): délka roste o 1
            if s.dalsi.op == "pripoj" and s.dalsi.a[0] is jen_index(s) and smycka.od is konst(0, "int"):
                vzavrene[E("delka", (jen_index(s),), "int")] = bin_("+", self._delka(s.zacatek), ix, "int")
        smycka.vzavrene = vzavrene
        dosad = lambda e: self._dosad(e, vzavrene, telo)
        podm, zastav = dosad(podm), dosad(zastav)
        for d in telo.definice: d.vyraz, d.cesta = dosad(d.vyraz), dosad(d.cesta)
        for s in stavy.values(): s.dalsi = dosad(s.dalsi)
        smycka.stavy = [s for s in stavy.values() if s.druh not in ("index", "linearni")]
        smycka.uzavrene = {s: vzavrene[jen_index(s)] for s in stavy.values() if s.druh in ("index", "linearni")}
        # konec
        smycka.konec = None
        if zastav is NE and podm.op == "cmp":
            op, a, b = podm.a
            if b is ix or (V.obsahuje(b, ix) and not V.obsahuje(a, ix)): a, b, op = b, a, V.ZRCADLO[op]
            if a.op == "+" and a.a[1] is ix and not V.obsahuje(a.a[0], meni_se): a, b = ix, bin_("-", b, a.a[0], "int")
            if a is ix and not V.obsahuje(b, meni_se) and op in ("<", "<="):
                horni = b if op == "<" else bin_("+", b, konst(1, "int"), "int")
                smycka.konec = self._mez(smycka.od, horni)
            elif a.op == "-" and V.je_konst(b) and op in (">", ">=") and a.t in CELE and V.je_konst(smycka.od):
                # klesající smyčka: začátek − (krok − od) ≥ mez
                zacatek, zbytek = a.a
                kroku = zbytek if zbytek is ix or (zbytek.op == "-" and zbytek.a[0] is ix) else None
                if kroku is not None and not V.obsahuje(zacatek, meni_se):
                    pocet = bin_("-", zacatek, b if op == ">" else bin_("-", b, konst(1, "int"), "int"), "int")
                    smycka.konec = self._mez(smycka.od, bin_("+", smycka.od, pocet, "int"))
        if smycka.konec is None:
            smycka.dokud, smycka.zastav = podm, zastav
            smycka.konec = E("prvni", (smycka,), "int")
        # prvek, který smyčka v tomhle kroku teprve zapíše, má ještě hodnotu ze začátku
        for s in smycka.stavy:
            e = _rozbal(s.dalsi, jen_index(s), telo)
            if e.op != "nastav" or e.a[0] is not jen_index(s): continue
            posun = _rozdil(e.a[1], ix)
            if posun is None or V.obsahuje(posun, meni_se): continue
            z = s.zacatek
            stary = z.a[1] if z.op == "novaRada" else self._prvek(z, e.a[1], e.a[2].t)
            mapa = {E("prvek", (jen_index(s), e.a[1]), e.a[2].t): stary}
            for d in telo.definice: d.vyraz, d.cesta = V.nahrad(d.vyraz, mapa), V.nahrad(d.cesta, mapa)
            for q in smycka.stavy: q.dalsi = V.nahrad(q.dalsi, mapa)
            smycka.vzavrene = {**smycka.vzavrene, **mapa}
            if smycka.dokud is not None: smycka.dokud, smycka.zastav = V.nahrad(smycka.dokud, mapa), V.nahrad(smycka.zastav, mapa)
        # druhy posloupností
        for s in smycka.stavy:
            ja = jen_index(s)
            e = _rozbal(s.dalsi, ja, telo)
            plus, krat = _prirustek(e, ja, "+", telo), _prirustek(e, ja, "*", telo)
            if s.t in NECELE | CELE and plus is not None and not self._cte(plus, s, telo):
                s.druh, s.clen = "soucet", plus
            elif s.t in NECELE and krat is not None and not self._cte(krat, s, telo):
                s.clen = krat
                s.druh = "soucin" if V.obsahuje(krat, meni_se) else "mocnina"
            elif e.op == "nastav" and e.a[0] is ja and not V.obsahuje(e.a[2], lambda x: x is ja) and not self._cte(e.a[2], s, telo):
                posun = _rozdil(e.a[1], ix)
                if posun is not None and not V.obsahuje(posun, meni_se):
                    s.druh, s.clen, s.posun = "prvky", e.a[2], posun
                if s.druh == "rekurence" and posun is None: s.zapis_na = e
            elif e.op == "nastav" and e.a[0] is ja: s.zapis_na = e       # čte i prvky zapsané v dřívějších krocích
            elif e.op == "pripoj" and e.a[0] is ja and not self._cte(e.a[1], s, telo):
                s.druh, s.clen = "pripojovani", e.a[1]
        # stejná hodnota jako člen posloupnosti v dalším kroku
        for s in smycka.stavy:
            if s.dalsi.op == "def" and s.dalsi.a[0].rozsah is telo and s.druh in ("mocnina", "soucin", "rekurence"):
                s.dalsi.a[0].jinak = E("sek", (s, bin_("+", ix, konst(1, "int"), "int")), s.t)

    def _cte(self, e, stav, telo):
        videno, fronta = set(), [e]
        while fronta:
            x = fronta.pop()
            if x.id in videno: continue
            videno.add(x.id)
            if x.op == "sek" and x.a[0] is stav: return True
            if x.op == "def": fronta.append(x.a[0].vyraz)
            if x.op in ("sek",) and x.a[0].smycka is not stav.smycka and _uvnitr(x.a[0].smycka.rozsah, telo):
                fronta += [y for y in (x.a[0].zacatek, x.a[0].dalsi) if y is not None]
            fronta += V.deti(x)
        return False

    def _mez(self, od, horni):
        if V.je_konst(od) and V.je_konst(horni): return konst(max(od.a[0], horni.a[0]), "int")
        return E("mez", (od, horni), "int")

    def _dosad(self, e, mapa, telo):
        """Dosadí uzavřené tvary indexů do výrazu i do vnořených smyček těla."""
        if not mapa: return e
        for sm in telo.smycky:
            if getattr(sm, "_dosazeno", None) is mapa: continue
            sm._dosazeno = mapa
            for jm in ("od", "konec", "dokud", "zastav", "cesta"):
                if getattr(sm, jm, None) is not None and isinstance(getattr(sm, jm), E): setattr(sm, jm, V.nahrad(getattr(sm, jm), mapa))
            for s in sm.stavy:
                for jm in ("zacatek", "dalsi", "clen", "posun"):
                    if getattr(s, jm, None) is not None: setattr(s, jm, V.nahrad(getattr(s, jm), mapa))
            for d in sm.telo.definice: d.vyraz, d.cesta = V.nahrad(d.vyraz, mapa), V.nahrad(d.cesta, mapa)
            self._dosad(NIC, mapa, sm.telo)
        return V.nahrad(e, mapa)

    # -- výrazy ---------------------------------------------------------------------

    def v(self, u, tok, prikaz=False) -> E:
        h = self._v(u, tok)
        if h is None: raise Nepodporovano(f"výraz „{u.get('zdroj', u['k'])}“ nemá hodnotu", u.get("r"), self.soubor)
        return h

    def _v(self, u, tok):
        k, r = u["k"], u.get("r")
        if k == "Konst":
            t = holy_typ(u["t"])
            if u["v"] is None: return NIC
            if t in CELE or u.get("vycet") is not None or t in self.typy: return konst(int(u["v"]), "int")
            if t in NECELE: return konst(Fraction(u["v"]), t)
            return konst(u["v"], "bool" if isinstance(u["v"], bool) else "string")
        if k == "Text": return E("text", (u["zdroj"],), "string")
        if k == "Spoj":
            try: casti = [self.v(x, tok) for x in u["p"]]
            except Nepodporovano: return E("text", (u["zdroj"],), "string")            # nejspíš jen hlášení; použít ve výpočtu nepůjde
            return _spoj_texty(casti) or E("text", (u["zdroj"],), "string")
        if k == "Lok":
            if tok is None or u["n"] not in tok.env: raise Nepodporovano(f"proměnná {u['n'].split('@')[0]} není dostupná", r, self.soubor)
            h = tok.env[u["n"]]
            if h is None: raise Nepodporovano(f"proměnná {u['n'].split('@')[0]} nemá hodnotu", r, self.soubor)
            return h
        if k == "Par": return tok.env["par:" + u["n"]]
        if k in ("Tento", "Novy", "KdyzNeniCil"):
            h = tok.env.get({"Tento": "tento", "Novy": "novy", "KdyzNeniCil": "cil"}[k])
            if h is None:
                if self.rozsah.druh == "funkce" or self._ve_funkci(): raise _NeniCista()
                raise Nepodporovano("odkaz na objekt, který není znám", r, self.soubor)
            return h
        if k == "Hotovo": return u["f"](tok) if "f" in u else u["h"]
        if k == "Pockej": return self.v(u["a"], tok)               # await: na pořadí výpočtu nic nemění
        if k == "SeZmenou": return self._se_zmenou(self.v(u["a"], tok), u, tok, r)
        if k == "Clen": return self._clen(u, tok)
        if k == "Prvek":
            rada, i = self._rada(self.v(u["o"], tok), tok, r), None
            od_konce = _bez_prevodu(u["i"])
            if od_konce["k"] == "Un" and od_konce["op"] == "Hat": i = bin_("-", self._delka(rada), self.v(od_konce["a"], tok), "int")      # rada[^1]
            else: i = self.v(u["i"], tok)
            t = holy_typ(u["t"])
            if len(u.get("dalsi") or []) > 1: raise Nepodporovano("pole s víc než dvěma rozměry", r, self.soubor)
            if u.get("dalsi"): rada, i = self._prvek(rada, i, t + "[]"), self.v(u["dalsi"][0], tok)
            return self._prvek(rada, i, t)
        if k == "Index": return self._index(u, tok)
        if k == "Bin": return self._bin(u, tok)
        if k == "Un":
            a = self.v(u["a"], tok)
            if u["op"] == "Not": return ne(a)
            if u["op"] == "Minus": return konst(-a.a[0], a.t) if V.je_konst(a) else E("neg", (a,), a.t)
            if u["op"] == "Plus": return a
        if k == "Prevod" and _bez_prevodu(u)["k"] == "Vyhod": return self.v(_bez_prevodu(u), tok)
        if k == "Prevod": return self._prevod(self.v(u["a"], tok), holy_typ(u["t"]), holy_typ(u["z"]), r)
        if k == "Kdyz": return self._ternarni(u, tok)
        if k == "PrepinacVyraz": return self._prepinac_vyraz(u, tok)
        if k == "TextNaVycet":
            x, bez = E("fce", ("orez", self.v(u["a"], tok)), "string"), u["bezVelikosti"]
            if bez is not None and bez.get("k") != "Konst": raise Nepodporovano("Enum.Parse s vypočtenou volbou velikosti písmen", r, self.soubor)
            bez = bez is not None and str(bez["v"]).lower() == "true"
            if bez: x = self._velka(x)
            podm = [(cmp_("==", x, konst(h["n"].upper() if bez else h["n"], "string")), konst(int(h["h"]), "int")) for h in u["hodnoty"]]
            zna, h = nebo(*[c for c, _ in podm]), podm[-1][1]
            for c, y in reversed(podm[:-1]): h = kdyz(c, y, h)
            if not u["zkus"]:
                self._odmitni(tok, ne(zna), "text není název žádné hodnoty výčtu", r)
                return h
            self._uloz(u["cil"], kdyz(zna, h, konst(0, "int")), tok, r)
            return zna
        if k == "Sbirka":                                    # [.. řada, další]
            casti = [(x["rozbal"], self.v(x["a"], tok)) for x in u["p"]]
            polozky = []
            for rozbal, x in casti:
                if rozbal:
                    y = self._rada(x, tok, r)
                    vypsane = self._vypsana(y, tok)
                    if vypsane is None and len(casti) == 1: return self._objekt({"$": y, "$typ": holy_typ(u["t"])}, tok)
                    if vypsane is None: raise Nepodporovano("spojení řad, jejichž délka není předem známá", r, self.soubor)
                    polozky += vypsane
                else: polozky.append((ANO, x))
            return self._objekt({"$": _z_polozek(polozky, holy_typ(u["t"])), "$typ": holy_typ(u["t"])}, tok)
        if k == "VeVyctu":
            x = self.v(u["a"], tok)
            return nebo(*[cmp_("==", x, konst(int(h["v"]), x.t)) for h in u["hodnoty"]])
        if k == "Rozmezi":
            o = self.v(u["o"], tok)
            if o.t != "string": o = self._rada(o, tok, r)
            delka = E("fce", ("delkaTextu", o), "int") if o.t == "string" else self._delka(o)

            def kraj(x, jinak):
                if x is None: return jinak
                x = _bez_prevodu(x)
                return bin_("-", delka, self.v(x["a"], tok), "int") if x["k"] == "Un" and x["op"] == "Hat" else self.v(x, tok)
            od, do = kraj(u["od"], konst(0, "int")), kraj(u["do"], delka)
            if o.t == "string": return E("fce", ("vyrez", o, od, bin_("-", do, od, "int")), "string")
            self._odmitni(tok, nebo(cmp_("<", od, konst(0, "int")), cmp_("<", do, od), cmp_(">", do, delka)), "rozmezí mimo řadu", r)
            return E("usek", (E("usek", (o, do, konst(False, "bool")), o.t), od, konst(True, "bool")), o.t)
        if k == "Je": return self._vzor(u["vzor"], self.v(u["a"], tok), tok)
        if k in ("Prirad", "PriradOp", "Krok", "PriradKdyzNic"): return self._prirad(u, tok)
        if k == "Volani": return self._volani(u, tok)
        if k == "NovyObj": return self._novy(u, tok)
        if k == "NovePole": return self._nove_pole(u, tok)
        if k == "KdyzNic":
            a = self.v(u["a"], tok)
            nic = _je_nic(a)
            if nic is NE: return a
            t = tok.kopie(a_(tok.cesta, nic))
            b = self.v(u["b"], t)
            if u["b"]["k"] == "Vyhod" or u["b"]["k"] == "Prevod" and u["b"]["a"]["k"] == "Vyhod": return _bez_nic(a)
            self._prevezmi(tok, t if nic is ANO else self._sluc(nic, t, tok))
            return b if nic is ANO else kdyz(nic, b, _bez_nic(a))
        if k == "KdyzNeni":
            a = self.v(u["a"], tok)
            nic = _je_nic(a)
            if nic is ANO: return NIC
            t = tok.kopie(a_(tok.cesta, ne(nic)))
            t.env["cil"] = _bez_nic(a)
            h = self.v(u["b"], t)
            t.env.pop("cil")
            if "cil" in tok.env: t.env["cil"] = tok.env["cil"]
            self._prevezmi(tok, t if nic is NE else self._sluc(nic, tok, t))
            return kdyz(nic, NIC, h)
        if k == "Vychozi": return self._vychozi(_typ_s_otaznikem(u["t"]))
        if k == "Vyhod":
            self._odmitni(tok, ANO, _zprava(u["a"]), r)
            return self._vychozi(holy_typ(u.get("t") or "int"))
        if k == "Ntice":
            return E("ntice", [self.v(x, tok) for x in u["p"]], "ntice")
        if k == "Rozloz":
            h, cile = self.v(u["a"], tok), u["cil"]
            cile = cile["p"] if cile["k"] == "Ntice" else None
            if cile is None: raise Nepodporovano("rozložení hodnoty, která není n-tice", r, self.soubor)
            if u.get("cleny"):
                hodnoty = [self._clen_objektu(h, n, u["typ"], holy_typ(t), tok, r) for n, t in zip(u["cleny"], u["typy"])]
                for c, x in zip(cile, hodnoty): self._uloz(c, x, tok, r)
                return h
            for i, c in enumerate(cile): self._uloz(c, self._clen_objektu(h, f"Item{i + 1}", "ntice", "?", tok, r), tok, r)
            return h
        if k in ("Funkce", "OdkazMetoda"): return E("lambda", (_Lambda(u, tok, self),), "funkce")
        raise Nepodporovano(f"výraz „{u.get('zdroj', k)}“ ({u.get('druh', k)}) výklad nezná", r, self.soubor)

    def _se_zmenou(self, a, u, tok, r):
        """záznam with { Člen = … }: kopie s jinými hodnotami."""
        if a.op == "kdyz": return kdyz(a.a[0], self._se_zmenou(a.a[1], u, tok, r), self._se_zmenou(a.a[2], u, tok, r))
        pole = self._cleny_hodnoty(a, tok)
        if pole is None: raise Nepodporovano("kopie záznamu, jehož hodnoty nejsou známé", r, self.soubor)
        e = self._objekt(pole, tok)
        self._napln(e, u["naplneni"], tok)
        return e

    def _cleny_hodnoty(self, a, tok) -> dict | None:
        """Členy jednoho objektu nebo záznamu jako nový slovník; None, když hodnoty neznáme."""
        if a.op == "obj" and "$" not in tok.heap[a.a[0]] and "$n" not in tok.heap[a.a[0]]: return dict(tok.heap[a.a[0]])
        if a.op == "zaznam": return {"$typ": a.a[0], **dict(a.a[1])}
        if a.op == "ntice" and a.t.startswith("("): return {"$typ": a.t, **{f"Item{i + 1}": x for i, x in enumerate(a.a)}}
        return None

    def _napln(self, e, prirazeni, tok):
        for x in prirazeni or []:
            z = tok.env.get("novy")
            tok.env["novy"] = e
            if x["k"] == "NaplnClen": self._napln(self.v(x["clen"], tok), x["naplneni"], tok)
            else: self.v(x, tok) if x["k"] != "Vyraz" else self.v(x["a"], tok)
            if z is None: tok.env.pop("novy", None)
            else: tok.env["novy"] = z

    def _ve_funkci(self):
        r = self.rozsah
        while r is not None:
            if r.druh == "funkce": return True
            r = r.rodic
        return False

    def _vychozi(self, t):
        if t in CELE: return konst(0, "int")
        if t in NECELE: return konst(0, t)
        if t == "bool": return NE
        if t.endswith("?"): return NIC
        if t in DATA: return E("datum", (konst(1, "int"),) * 3, t)
        if self.typy.get(t, {}).get("druh") == "Enum": return konst(0, "int")
        if t.startswith("("): return E("ntice", [self._vychozi(x) for x in typy_ntice(t).values()], t)
        if self.typy.get(t, {}).get("druh") == "Struct":
            pole = {n: self._vychozi(_typ_s_otaznikem(c["t"])) for n, c in self.typy[t]["pole"].items() if not (c["static"] or c.get("getter") or c["konst"])}
            return E("zaznam", (t, tuple(sorted(pole.items()))), t)
        return NIC

    def _clen(self, u, tok):
        n, typ, r = u["n"], u["typ"], u.get("r")
        if u["o"] is None:                                   # statický člen
            if typ in self.typy:
                c = self._clen_typu(typ, n, r)
                if c.get("getter"): return self._zavolej(c["getter"], None, [], tok, r)
                return self._pole_zive(typ, n, r, tok)
            pevne = {("decimal", "Zero"): konst(0, "decimal"), ("decimal", "One"): konst(1, "decimal"), ("string", "Empty"): konst("", "string")}
            if (typ, n) in pevne: return pevne[(typ, n)]
            if typ in DATA and n in ("Now", "Today", "UtcNow"): raise Nepodporovano("výpočet závisí na dnešním datu; předej ho metodě jako vstup", r, self.soubor)
            if typ == "System.Threading.CancellationToken" or typ in _UKOLY: return NIC
            raise Nepodporovano(f"{typ}.{n}", r, self.soubor)
        o = self.v(u["o"], tok)
        if n == "Result" and typ.startswith(_UKOLY): return o
        if n == "Length" and str(u["o"].get("t")).rstrip("?").endswith("[,]"):
            o = self._rada(o, tok, r)
            return bin_("*", self._delka(o), self._delka(self._prvek(o, konst(0, "int"), prvek_typ(o.t))), "int")
        if u.get("zaklad") and self._clen_typu(typ, n, r).get("getter"): return self._zavolej(self._clen_typu(typ, n, r)["getter"], o, [], tok, r)
        return self._clen_objektu(o, n, typ, holy_typ(u["t"]), tok, r)

    def _clen_objektu(self, o, n, typ, t, tok, r):
        if o.op == "kdyz" and _je_nic(o) is not NE and n != "HasValue":
            self._odmitni(tok, _je_nic(o), f"čtení {n} z hodnoty, která chybí (null)", r)
            o = _bez_nic(o)
            return self._clen_objektu(o, n, typ, t, tok, r)
        if o.op == "kdyz":
            return kdyz(o.a[0], self._clen_objektu(o.a[1], n, typ, t, tok, r), self._clen_objektu(o.a[2], n, typ, t, tok, r))
        if o.op == "obj":
            obj = tok.heap[o.a[0]]
            if n in obj: return obj[n]
            if n in ("Length", "Count") and "$" in obj: return self._auto("pocet", self._delka(obj["$"]), tok, r) if obj["$"].op == "vybrane" else self._delka(obj["$"])
            if n == "Count" and "$n" in obj: return obj["$n"]
            if n in self.typy.get(obj["$typ"], {}).get("pole", {}): typ = obj["$typ"]          # vlastnost z rozhraní nebo předka
            c = self._clen_typu(typ, n, r)
            if c.get("getter"): return self._zavolej(self._skutecna(c["getter"], o, tok, r), o, [], tok, r)
            if c["konst"]: return self.v(c["konst"], tok)
            raise Nepodporovano(f"člen {n} objektu nemá hodnotu", r, self.soubor)
        if o.op == "vkroku" and o.a[2].op in ("slovnikPrvek", "prvek", "clen", "zaznam", "kdyz"):      # záznam nalezený ve smyčce: údaj se čte ve stejném kroku
            x = self._clen_objektu(o.a[2], n, typ, t, tok, r)
            v_kroku = lambda y: E("datum", tuple(map(v_kroku, y.a)), y.t) if y.op == "datum" else y if V.je_konst(y) else E("vkroku", (o.a[0], o.a[1], y), y.t)
            return v_kroku(x)
        if o.op == "odkaz":
            obj = tok.heap[o.a[0]]
            if n not in obj and any(k.startswith(n + ".") for k in obj): return self._ze_sloupcu(obj, n, holy_typ(self._clen_typu(typ, n, r)["t"]), o.a[1], tok)
            if n in obj and t in DATA: return _ze_dne(obj[n].a[1] if obj[n].op == "novaRada" else self._prvek(obj[n], o.a[1], "int"), t)
            if n in obj: return obj[n].a[1] if obj[n].op == "novaRada" else self._prvek(obj[n], o.a[1], prvek_typ(obj[n].t) if t == "?" else t)
            c = self._clen_typu(typ, n, r)
            if c.get("getter"): return self._zavolej(c["getter"], o, [], tok, r)
        if o.op == "prvek" and o.a[0].op == "radaPrvku":     # tabulka[i].Sazba: sloupec se bere jako samostatná řada
            sloupec = self._sloupec(o.a[0], n, typ, tok)
            if sloupec is not None: return self._prvek(sloupec, o.a[1], prvek_typ(sloupec.t))
            raise Nepodporovano("výběr objektu ze seznamu podle počítaného pořadí", r, self.soubor)
        if o.op == "zive":
            if n in self.typy.get(o.a[0], {}).get("pole", {}): typ = o.a[0]
            c = self._clen_typu(typ, n, r)
            if c.get("getter"): return self._zavolej(c["getter"], o, [], tok, r)
            return self._pole_zive(typ, n, r, tok)
        if o.op == "zaznam":
            if n in dict(o.a[1]): return dict(o.a[1])[n]
            c = self._clen_typu(o.a[0] if n in self.typy.get(o.a[0], {}).get("pole", {}) else typ, n, r)
            if c.get("getter"): return self._zavolej(self._skutecna(c["getter"], o, tok, r), o, [], tok, r)
            if c["konst"]: return self.v(c["konst"], tok)
            raise Nepodporovano(f"člen {n} záznamu nemá hodnotu", r, self.soubor)
        if o.op == "ntice" and n.startswith("Item"): return o.a[int(n[4:]) - 1]
        if o.op == "skupina" and n == "Key": return o.a[0]
        if o.op == "datum":
            if n in ("Year", "Month", "Day"): return o.a[("Year", "Month", "Day").index(n)]
            if n == "Date": return o
            if n == "DayNumber": return bin_("-", _cislo_dne(o), konst(1, "int"), "int")
            if n == "DayOfWeek": return bin_("%", _cislo_dne(o), konst(7, "int"), "int")          # 1. 1. 0001 bylo pondělí
            if n == "DayOfYear": return bin_("+", bin_("-", _cislo_dne(o), _cislo_dne(E("datum", (o.a[0], konst(1, "int"), konst(1, "int")), o.t)), "int"), konst(1, "int"), "int")
        if o.op == "dny":
            if n == "Days": return o.a[0]
            if n == "TotalDays": return self._prevod(o.a[0], "double", "int", r)
        if n in ("Length", "Count"):
            return E("fce", ("delkaTextu", o), "int") if o.t == "string" else self._delka(o)
        if n == "Value" and o.t.endswith("?"): return o
        if n == "HasValue": return ne(_je_nic(o))
        if n == "Value" and o.t.rstrip("?") in V.CISLA | {"bool"}: return o
        if n in ("Key", "Value") and o.op == "dvojice": return o.a[0 if n == "Key" else 1]
        if je_slovnik(o.t) and n in ("Keys", "Values"):
            k, h = _typy_slovniku(o.t)
            return E("klice" if n == "Keys" else "hodnoty", (o,), f"System.Collections.Generic.IEnumerable<{k if n == 'Keys' else h}>")
        if o.t.startswith(DVOJICE) and n in ("Key", "Value"): return E("clen", (o, n), _typy_slovniku(o.t)[0 if n == "Key" else 1])
        if n.startswith("Item") and o.t.startswith("(") and o.op in ("data", "clen", "prvek", "slovnikPrvek", "agreg", "def"):      # n-tice v načtených datech
            jmeno, typ_clenu = list(typy_ntice(o.t).items())[int(n[4:]) - 1]
            return self._z_dat(E("clen", (o, jmeno), holy_typ(typ_clenu)), typ_clenu)
        if typ in self.typy:
            c = self._clen_typu(typ, n, r)
            if c.get("getter"): return self._zavolej(c["getter"], o, [], tok, r)
            if o.op in ("data", "clen", "prvek", "slovnikPrvek", "agreg", "def"): return self._z_dat(E("clen", (o, n), t), c["t"])
        if o is NIC:                                         # sem se běh nedostane, nebo spadne
            self._odmitni(tok, ANO, f"čtení {n} z hodnoty, která chybí (null)", r)
            return self._vychozi(t)
        raise Nepodporovano(f"čtení {typ}.{n}", r, self.soubor)

    # řady a slovníky

    def _sloupec(self, rada, n, typ, tok) -> E | None:
        """Jeden údaj ze všech řádků tabulky vypsané v kódu; None, když ho některý řádek nemá."""
        ven = []
        for x in rada.a:
            if x.op == "ntice" and n.startswith("Item"): ven.append(x.a[int(n[4:]) - 1])
            else:
                cleny = self._cleny_hodnoty(x, tok)
                if cleny is None or n not in cleny: return None
                ven.append(cleny[n])
        if not ven or any(x.t != ven[0].t or x.t not in V.CISLA | {"bool", "string"} for x in ven): return None
        sloupec = E("radaPrvku", ven, ven[0].t + "[]")
        if all(map(V.je_konst, ven)) and rada in self.model.tabulky and sloupec not in self.model.tabulky:
            jmena = _jmena_ntice(prvek_typ(rada.t)) if n.startswith("Item") else []
            self.model.tabulky[sloupec] = f"{self.model.tabulky[rada]}_{jmena[int(n[4:]) - 1] if jmena else n}"
        return sloupec

    def _rada(self, e, tok, r):
        if e.op == "obj" and "$n" in tok.heap[e.a[0]]: return E("soa", (e.a[0], konst(0, "int"), tok.heap[e.a[0]]["$n"]), e.t)
        if e.op == "obj":
            if "$" not in tok.heap[e.a[0]]: raise Nepodporovano("objekt použitý jako řada", r, self.soubor)
            return tok.heap[e.a[0]]["$"]
        if e.op == "kdyz" and V.obsahuje(e, lambda x: x.op == "obj"):      # řadu vybírá podmínka
            return kdyz(e.a[0], self._rada(e.a[1], tok, r), self._rada(e.a[2], tok, r))
        if e.op == "skupina": return e.a[1]
        if je_slovnik(e.t): return E("dvojice_", (e,), f"System.Collections.Generic.IEnumerable<{DVOJICE}{', '.join(_typy_slovniku(e.t))}>>")
        if e.t == "string": return E("znaky", (e,), "char[]")
        if je_rada(e.t) or e.op in ("znaky", "serad", "soa", "soaf", "vybrane", "radaPrvku", "novaRada", "nastav", "pripoj", "rozsahCisel", "mapa", "vyber", "usek"): return e
        raise Nepodporovano(f"procházení hodnoty typu {e.t}", r, self.soubor)

    def _delka(self, e):
        if e.op == "soa": return e.a[2]
        if e.op == "znaky": return E("fce", ("delkaTextu", e.a[0]), "int")
        if e.op == "serad": return self._delka(e.a[1])
        if e.op == "radaPrvku": return konst(len(e.a), "int")
        if e.op == "vybrane":
            h = konst(0, "int")
            for c in e.a[::2]: h = bin_("+", h, kdyz(c, konst(1, "int"), konst(0, "int")), "int")
            return h
        if e.op == "novaRada": return e.a[0]
        if e.op in ("klice", "hodnoty", "dvojice_"): return self._delka(e.a[0])
        if e.op == "nastav": return self._delka(e.a[0])
        if e.op == "pripoj": return bin_("+", self._delka(e.a[0]), konst(1, "int"), "int")
        if e.op == "mapa": return self._delka(e.a[1])
        if e.op == "rozsahCisel": return self._mez(konst(0, "int"), e.a[1])
        if e.op in ("kdyz", "pripoj") and (polozky := self._vypsana(e, None)) and any(x.op in ("obj", "zaznam", "zive") for _, x in polozky):
            return self._delka(E("vybrane", [y for p in polozky for y in p], e.t))
        if e.op == "kdyz" and e.a[1].op == "pripoj" and e.a[1].a[0] is e.a[2]:       # seznam, do kterého se za podmínky něco přidalo
            return bin_("+", self._delka(e.a[2]), kdyz(e.a[0], konst(1, "int"), konst(0, "int")), "int")
        if e.op == "kdyz": return kdyz(e.a[0], self._delka(e.a[1]), self._delka(e.a[2]))
        if e.op == "sek" and (e.a[0].druh == "prvky" or e.t.endswith("[]")): return self._delka(e.a[0].zacatek)       # pole délku nemění
        return E("delka", (e,), "int")

    def _prvek(self, rada, i, t):
        if rada.op == "znaky": return E("fce", ("vyrez", rada.a[0], i, konst(1, "int")), "string")
        if rada.op == "soa": return E("odkaz", (rada.a[0], bin_("+", rada.a[1], i, "int")), t)
        if rada.op == "mapa" and not V.obsahuje(rada.a[2], lambda x: x.op in ("def", "sek")): return V.nahrad(rada.a[2], {rada.a[0].ix: i})
        if rada.op == "novaRada" and i.op == "sek": return rada.a[1]         # index smyčky je v mezích řady
        if rada.op == "radaPrvku" and V.je_konst(i) and 0 <= i.a[0] < len(rada.a): return rada.a[i.a[0]]
        if rada.op == "nastav" and rada.a[1] is i: return rada.a[2]
        if rada.op in ("vybrane", "pripoj", "radaPrvku", "kdyz") and (polozky := self._vypsana(rada, None)) and any(x.op in ("obj", "zaznam", "zive") for _, x in polozky):
            if not V.je_konst(i):
                if rada.op == "radaPrvku": return E("prvek", (rada, i), t)            # jednotlivé údaje se berou po sloupcích
                if rada.op == "kdyz" and all(x.op in ("radaPrvku", "kdyz") for x in rada.a[1:]): return kdyz(rada.a[0], self._prvek(rada.a[1], i, t), self._prvek(rada.a[2], i, t))
                raise Nepodporovano("výběr objektu ze seznamu podle počítaného pořadí", None, self.soubor)
            h = NIC
            for k in range(len(polozky) - 1, -1, -1):          # i-tý z těch, které tam jsou
                pred = konst(0, "int")
                for c, _ in polozky[:k]: pred = bin_("+", pred, kdyz(c, konst(1, "int"), konst(0, "int")), "int")
                h = kdyz(a_(polozky[k][0], cmp_("==", pred, i)), polozky[k][1], h)
            return h
        if rada.op == "kdyz": return kdyz(rada.a[0], self._prvek(rada.a[1], i, t), self._prvek(rada.a[2], i, t))
        if rada.op == "rozsahCisel": return bin_("+", rada.a[0], i, "int")
        return self._z_dat(E("prvek", (rada, i), t), t)

    def _index(self, u, tok):
        o, i, r = self.v(u["o"], tok), self.v(u["i"], tok), u.get("r")
        if o.op == "obj": o = tok.heap[o.a[0]].get("$", o)
        if o.t == "string":
            self._odmitni(tok, nebo(cmp_("<", i, konst(0, "int")), cmp_(">=", i, E("fce", ("delkaTextu", o), "int"))), "index mimo text", r)
            return E("fce", ("vyrez", o, i, konst(1, "int")), "string")
        if je_slovnik(o.t):
            self._odmitni(tok, ne(self._slovnik_ma(o, i)), "klíč není v tabulce", r)
            return self._ze_slovniku(o, i, holy_typ(u["t"]))
        return self._prvek(self._rada(o, tok, r), i, holy_typ(u["t"]))

    def _ze_slovniku(self, s, klic, t):
        klic = self._klic(klic)
        if s.op == "slovnik" and s.a and len(s.a) <= 40 and any(d.a[1].op in ("zaznam", "obj", "lambda", "ntice", "kdyz") for d in s.a):
            self.model.tabulky.pop(s, None)
            h = s.a[-1].a[1]                              # tabulka objektů: každý klíč vybírá jiný objekt
            for d in reversed(s.a[:-1]): h = kdyz(cmp_("==", klic, d.a[0]), d.a[1], h)
            return h
        return self._z_dat(E("slovnikPrvek", (s, klic), t), t)

    @staticmethod
    def _klic(e):
        """Klíč slovníku; datum se hledá podle pořadového čísla dne."""
        d = _datum_vetvi(e)
        return e if d is None else _cislo_dne(d)

    def _nove_pole(self, u, tok):
        if u["prvky"] is not None:
            prvky = [self.v(x, tok) for x in u["prvky"]]
            if any(x["k"] == "NovePole" and x["n"] is None for x in u["prvky"]): prvky = [tok.heap[x.a[0]]["$"] for x in prvky]     # řádky tabulky { { … }, { … } }
            obsah = E("radaPrvku", prvky, holy_typ(u.get("t") or "?[]"))
        else:
            if len(u["n"]) > 2: raise Nepodporovano("pole s víc než dvěma rozměry", u.get("r"), self.soubor)
            t = holy_typ(u["t"])
            prvek = self._vychozi(prvek_typ(t)) if len(u["n"]) == 1 else E("novaRada", (self.v(u["n"][1], tok), self._vychozi(prvek_typ(prvek_typ(t)))), prvek_typ(t))
            obsah = E("novaRada", (self.v(u["n"][0], tok), prvek), t)
        return self._objekt({"$": obsah, "$typ": obsah.t}, tok)

    def _objekt(self, pole, tok):
        self.citac += 1
        o = f"o{self.citac}"
        tok.heap[o] = pole
        return E("obj", (o,), pole["$typ"])

    def _konstruktor(self, klic, e, argumenty, tok):
        m = self.metody[klic]
        self.pouzite.add(klic)
        env = {"tento": e}
        for p, x in zip(m["param"], argumenty): env["par:" + p["n"]] = x
        z = m.get("zaklad")                                  # : base(…) nebo : this(…)
        while z is not None and z["k"] in ("Vyraz", "Prevod"): z = z["a"]
        if z is not None and z["m"] in self.metody:
            t = Tok(env, tok.heap, tok.cesta)
            self._konstruktor(z["m"], e, [self.v(x, t) for x in z["arg"]], t)
            tok.heap = t.heap
        elif z is not None and z["arg"]:                     # : this(…) na konstruktor z hlavičky třídy
            hlavicka = self.typy.get(holy_typ(z.get("typ")), {}).get("hlavicka") or []
            if len(hlavicka) != len(z["arg"]): raise Nepodporovano("konstruktor předka mimo zdrojový kód", z.get("r"), m["soubor"])
            self._z_hlavicky(e, holy_typ(z["typ"]), z["arg"], Tok(env, tok.heap, tok.cesta))
        _, po = self._telo(m, Tok(env, tok.heap, tok.cesta))
        tok.heap = {k: dict(v) for k, v in po.heap.items()}

    def _z_hlavicky(self, e, t, arg, tok):
        """class Sluzba(Sazebnik sazebnik): údaje z hlavičky třídy."""
        for p, x in zip(self.typy[t]["hlavicka"], arg):
            tok.heap[e.a[0]][p if p in self.typy[t]["pole"] else f"<{p}>P"] = self.v(x, tok)

    def _novy(self, u, tok):
        t, r = holy_typ(u["typ"]), u.get("r")
        if str(u["typ"]).startswith(_UKOLY) and len(u["arg"]) == 1: return self.v(u["arg"][0], tok)
        if t in self.typy:
            if self.je_io(u["m"]) if u["m"] in self.metody else False:
                raise Nepodporovano(f"objekt {t} při každém výpočtu znovu načítá data", r, self.soubor)
            pole = {"$typ": t}
            predek = t
            while predek in self.typy:
                for n, c in self.typy[predek]["pole"].items():
                    if c["static"] or c.get("getter") or c["konst"] or n in pole: continue
                    pole[n] = self.v(c["pocatek"], tok) if c["pocatek"] else self._vychozi(_typ_s_otaznikem(c["t"]))
                predek = self.typy[predek].get("predek")
            e = self._objekt(pole, tok)
            if u["m"] in self.metody:
                self._konstruktor(u["m"], e, [self.v(x, tok) for x in u["arg"]], tok)
            elif u["arg"]:
                if len(self.typy[t].get("hlavicka") or []) != len(u["arg"]): raise Nepodporovano(f"konstruktor třídy {t} mimo zdrojový kód", r, self.soubor)
                self._z_hlavicky(e, t, u["arg"], tok)
        elif je_rada(t):
            jina = next((a for a in u["arg"] if a and a["t"] != "int" and je_rada(_bez_prevodu(a)["t"])), None)
            if any(a["t"] not in ("int",) for a in u["arg"] if a and a is not jina): raise Nepodporovano(f"nový {t.split('.')[-1]} s těmito údaji", r, self.soubor)
            e = self._objekt({"$": self._rada(self.v(jina, tok), tok, r) if jina else E("radaPrvku", (), t), "$typ": t}, tok)
        elif je_slovnik(t):
            e = self._objekt({"$": E("slovnik", (), t), "$typ": t}, tok)
        elif t in DATA:
            if len(u["arg"]) != 3: raise Nepodporovano("datum s časem", r, self.soubor)
            return self._datum(*[self.v(x, tok) for x in u["arg"]], t, tok, r)
        elif "Exception" in t: return E("text", (_zprava(u),), "string")
        else: raise Nepodporovano(f"objekt typu {t}", r, self.soubor)
        self._napln(e, u["naplneni"], tok)
        return e

    def _datum(self, rok, mesic, den, t, tok, r):
        self._odmitni(tok, nebo(cmp_("<", rok, konst(1, "int")), cmp_(">", rok, konst(9999, "int")), cmp_("<", mesic, konst(1, "int")),
                                cmp_(">", mesic, konst(12, "int")), cmp_("<", den, konst(1, "int")),
                                cmp_(">", den, konst(28, "int")) if V.je_konst(den) and den.a[0] <= 28 else cmp_(">", den, E("fce", ("dniVMesici", rok, mesic), "int"))),
                      "neplatné datum", r)
        return E("datum", (rok, mesic, den), t)

    def _posun_mesicu(self, o, k, r):
        """AddMonths/AddYears; den se zkrátí na délku měsíce."""
        rok, mesic, den = o.a
        if V.je_konst(k) and k.a[0] % 12 == 0:
            rok2, mesic2 = bin_("+", rok, konst(k.a[0] // 12, "int"), "int"), mesic
        else:
            poradi = bin_("+", bin_("+", bin_("*", rok, konst(12, "int"), "int"), bin_("-", mesic, konst(1, "int"), "int"), "int"), k, "int")
            rok2, mesic2 = bin_("/", poradi, konst(12, "int"), "int"), bin_("+", bin_("%", poradi, konst(12, "int"), "int"), konst(1, "int"), "int")
        if not (V.je_konst(den) and den.a[0] <= 28): den = E("fce", ("min", den, E("fce", ("dniVMesici", rok2, mesic2), "int")), "int")
        return E("datum", (rok2, mesic2, den), o.t)

    # výpočty

    def _bin(self, u, tok):
        op, r = u["op"], u.get("r")
        if op in ("ConditionalAnd", "ConditionalOr"):
            a = self.v(u["a"], tok)
            t = Tok(tok.env, tok.heap, a_(tok.cesta, a if op == "ConditionalAnd" else ne(a)))
            b = self.v(u["b"], t)
            tok.heap = t.heap
            return a_(a, b) if op == "ConditionalAnd" else nebo(a, b)
        if op in ("Equals", "NotEquals"):                    # znak == 'N' porovnává překladač jako čísla
            for x, y in ((u["a"], u["b"]), (u["b"], u["a"])):
                if x["k"] == "Prevod" and x["z"] == "char" and x["t"] == "int" and (y["k"] == "Konst" or y["k"] == "Prevod" and y["z"] == "char"):
                    b = konst(chr(int(y["v"])), "string") if y["k"] == "Konst" else self.v(y["a"], tok)
                    return cmp_(VZTAHY[op], self.v(x["a"], tok), b)
        a, b = (_datum_vetvi(x) or x if x.t in DATA else x for x in (self.v(u["a"], tok), self.v(u["b"], tok)))
        if op in ("And", "Or") and a.t == "bool": return a_(a, b) if op == "And" else nebo(a, b)
        if any(x.op == "kdyz" and x.t in V.CISLA and _je_nic(x) is not NE for x in (a, b)) and NIC not in (a, b):      # číslo, které může chybět
            na, nb, x, y = _je_nic(a), _je_nic(b), _bez_nic(a), _bez_nic(b)
            if op in ("Equals", "NotEquals"):
                stejne = nebo(a_(na, nb), a_(ne(na), ne(nb), cmp_("==", x, y)))
                return stejne if op == "Equals" else ne(stejne)
            if op in VZTAHY: return a_(ne(na), ne(nb), cmp_(VZTAHY[op], x, y))
            t = holy_typ(u["t"]).rstrip("?")
            if op in OPERATORY and t in V.CISLA: return kdyz(nebo(na, nb), NIC, bin_(OPERATORY[op], x, y, t))
        if op in VZTAHY:
            if any(x.op == "kdyz" and x.t in DATA for x in (a, b)) and NIC not in (a, b):      # porovnání s datem, které může chybět
                chybi = [_je_nic(x) for x in (a, b)]
                x, y = (_datum_vetvi(_bez_nic(x)) for x in (a, b))
                if x is not None and y is not None:
                    stejne = a_(*map(ne, chybi), cmp_("==" if op == "NotEquals" else VZTAHY[op], _cislo_dne(x), _cislo_dne(y)))
                    return ne(nebo(stejne, a_(*chybi))) if op == "NotEquals" else nebo(stejne, a_(*chybi)) if op == "Equals" else stejne
            if a.op == "datum" and b.op == "datum": a, b = _cislo_dne(a), _cislo_dne(b)
            if a.op == "ntice" and b.op == "ntice":
                rovno = a_(*[cmp_("==", x, y) for x, y in zip(a.a, b.a)])
                return rovno if op == "Equals" else ne(rovno)
            if op in ("Equals", "NotEquals") and NIC in (a, b):
                nic = _je_nic(b if a is NIC else a)
                return nic if op == "Equals" else ne(nic)
            return cmp_(VZTAHY[op], a, b)
        t = holy_typ(u["t"])
        if a.op == "datum" and b.op == "datum" and op == "Subtract": return E("dny", (bin_("-", _cislo_dne(a), _cislo_dne(b), "int"),), t)
        if op in OPERATORY and t in V.CISLA:
            if OPERATORY[op] == "/" and V.je_konst(b) and b.a[0] == 0 and t not in ("double", "float"):
                self._odmitni(tok, ANO, "dělení nulou", r)
                return self._vychozi(t)
            return bin_(OPERATORY[op], a, b, t)
        if t == "string": return op == "Add" and _spoj_texty([a, b]) or E("text", ("spojení textů",), "string")
        raise Nepodporovano(f"operace {op} nad {t}", r, self.soubor)

    def _prevod(self, a, t, z, r):
        if t == z or a is NIC or t == "void" or a.op in ("ntice", "datum") or t.startswith("("): return a
        cil, zdroj = t.rstrip("?"), a.t.rstrip("?")
        if cil == zdroj: return a
        if cil in V.CISLA and zdroj in V.CISLA:
            if cil in CELE:
                (od, do), (zod, zdo) = V.MEZE[cil], V.MEZE.get(zdroj, (-math.inf, math.inf))
                if V.je_konst(a) and od <= int(a.a[0]) <= do: return konst(int(a.a[0]), cil)
                if od <= zod and zdo <= do: return a
                return E("prevod", (a,), cil)
            return konst(Fraction(a.a[0]), cil) if V.je_konst(a) else E("prevod", (a,), cil)
        if z == "char" and a.t == "string" and cil in V.CISLA:
            kod = _kod_znaku(a)
            return kod if cil == "int" else self._prevod(kod, cil, "int", r)
        if cil in V.CISLA and (zdroj in self.typy or z in self.typy) or t in self.typy and zdroj in CELE: return a
        if t in ("object", "System.IFormattable") or a.op in ("obj", "zive", "lambda", "text", "data", "clen", "prvek", "slovnikPrvek"): return a
        if je_slovnik(t) and je_slovnik(a.t): return a
        if t == "System.Collections.Generic.IEnumerable<char>" and a.t == "string": return E("znaky", (a,), "char[]")
        if zdroj == "string" and cil in ("char", "string"): return a                 # znak se vede jako text délky 1
        if (je_rada(t) or t == "System.Collections.IEnumerable") and (je_rada(a.t) or je_slovnik(a.t)): return a
        raise Nepodporovano(f"převod z {z} na {t}", r, self.soubor)

    def _ternarni(self, u, tok):
        c = self.v(u["c"], tok)
        self._bod(u, tok, c)
        if c is ANO: return self.v(u["a"], tok)
        if c is NE: return self.v(u["b"], tok)
        t1, t2 = tok.kopie(a_(tok.cesta, c)), tok.kopie(a_(tok.cesta, ne(c)))
        a, b = self.v(u["a"], t1), self.v(u["b"], t2)
        s = self._sluc(c, t1, t2)
        tok.env, tok.heap = s.env, s.heap
        if _bez_prevodu(u["a"])["k"] == "Vyhod": return b     # druhá větev skončila odmítnutím
        if _bez_prevodu(u["b"])["k"] == "Vyhod": return a
        return kdyz(c, a, b)

    def _vzor(self, p, a, tok):
        k = p["k"]
        if k == "Rovno":
            b = self.v(p["a"], tok)
            return _je_nic(a) if b is NIC else cmp_("==", a, b)
        if k == "Vztah":
            b = self.v(p["a"], tok)
            if a.t == b.t == "string": a, b = _kod_znaku(a), _kod_znaku(b)           # z is >= '0' and <= '9'
            return cmp_(VZTAHY[p["op"]], a, b)
        if k == "A": return a_(self._vzor(p["a"], a, tok), self._vzor(p["b"], a, tok))
        if k == "Nebo": return nebo(self._vzor(p["a"], a, tok), self._vzor(p["b"], a, tok))
        if k == "Ne": return ne(self._vzor(p["a"], a, tok))
        if k == "Cokoli": return ANO
        if k == "NticeVzor" and a.op == "ntice": return a_(*[self._vzor(x, y, tok) for x, y in zip(p["p"], a.a)])
        if k == "TypVzor" or k == "ClenVzor" and p.get("typ"):
            c, a = self._je_typu(a, holy_typ(p["typ"]))
            if c is not NE and k == "ClenVzor": c = a_(c, self._vzor(dict(p, typ=None), a, tok))
            elif c is not NE and p.get("n"): tok.env[p["n"]] = a
            return c
        if k == "ClenVzor":
            if p.get("n"): tok.env[p["n"]] = _bez_nic(a)
            return a_(ne(_je_nic(a)), *[self._vzor(x["vzor"], self._clen_objektu(a, x["n"], x["typ"], holy_typ(x["t"]), tok, None), tok) for x in p["p"]])
        if k == "Pojmenuj":
            tok.env[p["n"]] = a
            return ANO
        raise Nepodporovano(f"vzor „{p.get('zdroj', k)}“", None, self.soubor)

    def _je_typu(self, a, typ) -> tuple:
        """(podmínka, za které je hodnota daného typu; hodnota v tom případě)"""
        if a is NIC: return NE, a
        if a.op == "kdyz":
            (c1, x), (c2, y) = self._je_typu(a.a[1], typ), self._je_typu(a.a[2], typ)
            return nebo(a_(a.a[0], c1), a_(ne(a.a[0]), c2)), y if c1 is NE else x if c2 is NE else kdyz(a.a[0], x, y)
        t = holy_typ(a.t).rstrip("?")
        if t == typ.rstrip("?") or typ == "object" or t in self.typy and (self._je_potomek(t, typ) or typ in self.typy[t].get("rozhrani", [])): return ANO, a
        if t in V.CISLA | {"string", "bool"} and typ in V.CISLA | {"string", "bool"} or t in self.typy and typ in self.typy and a.op in ("obj", "zaznam"): return NE, a
        raise Nepodporovano(f"zjišťování, jestli je {a.t} typu {typ}", None, self.soubor)

    @staticmethod
    def _prevezmi(tok, t):
        """Stav po větvi (nebo po spojení větví) platí dál."""
        tok.env, tok.heap = t.env, t.heap

    def _prepinac_vyraz(self, u, tok):
        a = self._auto("hodnota", self.v(u["a"], tok), tok, u.get("r"))
        vetve, drive = [], []
        for v in u["vetve"]: self._bod(v, tok, NE, (True,))
        for v in u["vetve"]:
            t = tok.kopie()
            c = self._vzor(v["vzor"], a, t)
            if v["kdyz"]: c = a_(c, self.v(v["kdyz"], t))
            t.cesta = a_(tok.cesta, *[ne(d) for d in drive], c)
            self._bod(v, t, ANO, (True,))
            h = self.v(v["h"], t)
            konec = _bez_prevodu(v["h"])["k"] == "Vyhod"     # větev skončí odmítnutím, na její hodnotě nezáleží
            vetve.append((c, h, t, konec))
            drive.append(c)
            if c is ANO: break
        if any(not k for *_, k in vetve): vetve = [v for v in vetve if not v[3]]
        if nebo(*drive) is not ANO:
            self._odmitni(tok, a_(*[ne(d) for d in drive]), "přepínač nemá větev pro tuto hodnotu", u.get("r"))
        _, h, stav, _ = vetve[-1]
        for c, x, t, _ in reversed(vetve[:-1]): h, stav = kdyz(c, x, h), self._sluc(c, t, stav)
        self._prevezmi(tok, stav)
        return h

    def _prirad(self, u, tok):
        k, cil, r = u["k"], u["cil"], u.get("r")
        if k == "Krok":
            stara = self.v(cil, tok)
            nova = bin_("+" if u["o"] > 0 else "-", stara, konst(1, stara.t), stara.t)
            self._uloz(cil, nova, tok, r)
            return stara if u["za"] else nova
        if k == "PriradKdyzNic":
            h = self.v(u["a"], tok)
            if h.op == "data" and len(h.a) == 1: return h     # odložené načtení dat: hodnota je vždycky tatáž
            raise Nepodporovano("přiřazení ??= uvnitř výpočtu", r, self.soubor)
        h = self.v(u["a"], tok)
        if k == "PriradOp":
            stara = self.v(cil, tok)
            if u["op"] not in OPERATORY:
                if stara.t == "bool" and u["op"] in ("And", "Or"): h = a_(stara, h) if u["op"] == "And" else nebo(stara, h)
                else: raise Nepodporovano(f"přiřazení s operací {u['op']}", r, self.soubor)
            else:
                tl = u["tl"]
                if tl not in V.CISLA: raise Nepodporovano("spojování textů do proměnné", r, self.soubor)
                h = bin_(OPERATORY[u["op"]], self._prevod(stara, tl, stara.t, r), self._prevod(h, tl, h.t, r), tl)
                h = self._prevod(h, stara.t, tl, r)
        self._uloz(cil, h, tok, r)
        return h

    def _uloz(self, cil, h, tok, r):
        k = cil["k"]
        if k == "Lok": return self._priprav(cil["n"], h, tok, r)
        if k == "Zahod": return
        if k == "Par":
            tok.env["par:" + cil["n"]] = h
            return
        if k == "Clen":
            o = self.v(cil["o"], tok) if cil["o"] is not None else None
            if o is None or o.op == "zive":
                if self._ve_funkci(): raise _NeniCista()
                if cil["n"] in tok.heap.get("Z:" + cil["typ"], {}):
                    tok.heap["Z:" + cil["typ"]][cil["n"]] = self._definuj(cil["n"], h, tok, r)
                    return
            if o is not None and o.op == "odkaz":
                pole = tok.heap[o.a[0]]
                if cil["n"] not in pole: raise Nepodporovano(f"zápis do členu {cil['n']} v seznamu", r, self.soubor)
                pole[cil["n"]] = _nastav(pole[cil["n"]], o.a[1], h)
                return
            if o is None or o.op != "obj":
                if o is not None and self._ve_funkci() and o.op == "par": raise _NeniCista()
                raise Nepodporovano(f"výpočet mění sdílený stav {cil['typ']}.{cil['n']}; výsledek by mohl záviset na pořadí volání", r, self.soubor)
            tok.heap[o.a[0]][cil["n"]] = self._definuj(cil["n"], h, tok, r)
            return
        if k in ("Prvek", "Index"):
            o = self.v(cil["o"], tok)
            i = self.v(cil["i"], tok)
            if o.op != "obj":
                if o.op == "par": raise _NeniCista()
                raise Nepodporovano("výpočet mění načtená data", r, self.soubor)
            obj = tok.heap[o.a[0]]
            if cil.get("dalsi"):
                radek = E("prvek", (obj["$"], i), prvek_typ(obj["$"].t)) if obj["$"].op != "novaRada" else obj["$"].a[1]
                h = _nastav(radek, self.v(cil["dalsi"][0], tok), h)
            if je_slovnik(obj["$"].t):
                obj["$"] = self._do_slovniku(obj["$"], i, h, r)
            else:
                obj["$"] = _nastav(obj["$"], i, h)
            return
        raise Nepodporovano(f"přiřazení do „{k}“", r, self.soubor)

    def _do_slovniku(self, s, klic, h, r):
        klic = self._klic(klic)
        if s.op != "slovnik" or not V.je_konst(klic): raise Nepodporovano("slovník plněný za běhu výpočtu", r, self.soubor)
        dvojice = [x for x in s.a if x.a[0] is not klic]
        return E("slovnik", (*dvojice, E("dvojice", (klic, h), "dvojice")), s.t)

    # -- volání -------------------------------------------------------------------------

    def _volani(self, u, tok):
        r, n, typ = u.get("r"), u["n"], u["typ"]
        if u["m"].startswith("lokalni:") or u["vlastni"]:
            if u["m"] not in self.metody: raise Nepodporovano(f"metoda {n} nemá zdrojový kód", r, self.soubor)
            tento = self.v(u["o"], tok) if u["o"] is not None else tok.env.get("tento")
            if tento is not None and tento.op == "kdyz" and u["o"] is not None: return self._volani_vetvene(u, tento, tok, r)
            if not u.get("zaklad"): u = dict(u, m=self._skutecna(u["m"], tento, tok, r))
            vystupni = [(i, a) for i, (a, z) in enumerate(zip(u["arg"], u["ref"])) if z in ("Out", "Ref")]
            arg = [NIC if u["ref"][i] == "Out" else self.v(a, tok) for i, a in enumerate(u["arg"])]
            if u["m"].startswith("lokalni:"):
                m = self.metody[u["m"]]
                if u["m"] in self.lokalni: raise Nepodporovano(f"rekurzivní metoda {m['jmeno']}", r, self.soubor)
                env = dict(tok.env)
                for p, x in zip(m["param"], arg): env["par:" + p["n"]] = x
                self.lokalni.append(u["m"])
                try: h, po = self._telo(m, Tok(env, tok.heap, tok.cesta))
                finally: self.lokalni.pop()
                tok.heap = {k: dict(v) for k, v in po.heap.items()}
                for k in tok.env:
                    if not k.startswith("par:") and k in po.env: tok.env[k] = po.env[k]
                return h
            h = self._zavolej(u["m"], tento, arg, tok, r)
            if vystupni:
                jmena = [p["n"] for p in self.metody[u["m"]]["param"]]
                hodnoty = getattr(self, "_vystupni", {})
                for i, a in vystupni: self._uloz(a, hodnoty[jmena[i]], tok, r)
            return h
        return self._knihovni(u, tok, r, n, typ)

    def _volani_vetvene(self, u, tento, tok, r):
        """Volání na objektu, který vybrala podmínka: v každé větvi se zavolá metoda té třídy."""
        if _je_nic(tento) is not NE:
            self._odmitni(tok, _je_nic(tento), f"volání {u['n']} na hodnotě, která chybí (null)", r)
            tento = _bez_nic(tento)
        if tento.op != "kdyz": return self._volani(dict(u, o={"k": "Hotovo", "h": tento}), tok)
        c = tento.a[0]
        arg = [{"k": "Hotovo", "h": self.v(a, tok), "t": a.get("t")} if z not in ("Out", "Ref") else a for a, z in zip(u["arg"], u["ref"])]
        t1, t2 = tok.kopie(a_(tok.cesta, c)), tok.kopie(a_(tok.cesta, ne(c)))
        x = self._volani(dict(u, o={"k": "Hotovo", "h": tento.a[1]}, arg=arg), t1)
        y = self._volani(dict(u, o={"k": "Hotovo", "h": tento.a[2]}, arg=arg), t2)
        s = self._sluc(c, t1, t2)
        tok.env, tok.heap = s.env, s.heap
        return kdyz(c, x, y)

    def _skutecna(self, klic, tento, tok, r):
        """Metoda, která se opravdu zavolá (rozhraní, předefinovaná metoda předka)."""
        trida = None if tento is None else tok.heap[tento.a[0]]["$typ"] if tento.op == "obj" else tento.a[0] if tento.op in ("zaznam", "zive") else None
        if trida is not None and (tento.op != "zive" or self.typy.get(trida, {}).get("druh") != "Interface"):
            plni = self.typy.get(trida, {}).get("plni", {})
            for _ in range(10):                      # rozhraní → abstraktní metoda předka → její předefinování
                if plni.get(klic, klic) == klic: break
                klic = plni[klic]
            return klic
        jine = sorted({t["plni"][klic] for t in self.typy.values() if klic in t.get("plni", {})})
        if not jine: return klic
        moznosti = ([klic] if self.metody[klic]["telo"] is not None else []) + [k for k in jine if k != klic]
        if len(moznosti) > 1: raise Nepodporovano(f"metodu {self.metody[klic]['jmeno']} má víc tříd; která se zavolá, z kódu nepoznám", r, self.soubor)
        return moznosti[0]

    def _zavolej_funkci(self, f, argumenty, tok, r):
        """Zavolání funkce předané jako hodnota (Func, Action)."""
        if f.op == "lambda": return f.a[0].zavolej(argumenty, tok, r)
        if f is NIC:
            self._odmitni(tok, ANO, "volání funkce, která chybí (null)", r)
            return konst(0, "int")
        if f.op != "kdyz": raise Nepodporovano("volání funkce, která není známá", r, self.soubor)
        if NIC in f.a[1:]:
            i = 2 if f.a[1] is NIC else 1
            self._odmitni(tok, ne(f.a[0]) if i == 1 else f.a[0], "volání funkce, která chybí (null)", r)
            return self._zavolej_funkci(f.a[i], argumenty, tok, r)
        t1, t2 = tok.kopie(a_(tok.cesta, f.a[0])), tok.kopie(a_(tok.cesta, ne(f.a[0])))
        x, y = self._zavolej_funkci(f.a[1], argumenty, t1, r), self._zavolej_funkci(f.a[2], argumenty, t2, r)
        s = self._sluc(f.a[0], t1, t2)
        tok.env, tok.heap = s.env, s.heap
        return kdyz(f.a[0], x, y)

    def _knihovni(self, u, tok, r, n, typ):
        arg = u["arg"]
        a = lambda i: self.v(arg[i], tok)
        if n == "Invoke" and u["o"] is not None: return self._zavolej_funkci(self.v(u["o"], tok), [a(i) for i in range(len(arg))], tok, r)
        t = holy_typ(u.get("t"))
        if typ == "System.IO.Path" and n == "Combine": return E("fce", ("cesta", *[a(i) for i in range(len(arg))]), "string")
        if typ == "System.IO.File" and n in ("ReadAllLines", "ReadLines"):
            if len(arg) > 1: raise Nepodporovano("čtení souboru s určeným kódováním", r, self.soubor)
            return E("soubor", (a(0),), "string[]")
        if typ.startswith(_UKOLY) or typ.startswith("System.Runtime.CompilerServices.") and "TaskAwaiter" in typ:
            if n in ("ConfigureAwait", "GetAwaiter", "GetResult", "AsTask", "Preserve"): return self.v(u["o"], tok)
            if n == "FromResult": return a(0)
            if n == "Run" and len(arg) >= 1:
                f = a(0)
                if f.op == "lambda": return f.a[0].zavolej([], tok, r)
            if n in ("WhenAll", "Wait", "Delay") and t == "void":
                for x in arg: self.v(x, tok)                # čeká se na úlohy, které se tu už spočítaly
                return NIC
        if typ == "System.Threading.CancellationToken" and n == "ThrowIfCancellationRequested": return NIC
        if typ == "System.Array" and n == "GetLength" and V.je_konst(a(0)):
            o = self._rada(self.v(u["o"], tok), tok, r)
            return self._delka(o) if a(0).a[0] == 0 else self._delka(self._prvek(o, konst(0, "int"), prvek_typ(o.t)))
        if typ in ("double", "decimal", "int") and n == "Parse" and all(x["k"] == "Konst" or _bez_prevodu(x).get("n") == "InvariantCulture" for x in arg[1:]) \
                and (typ == "int" or len(arg) > 1):
            return E("fce", ("naCislo", a(0)), typ)
        if typ == "int" and n == "TryParse" and len(arg) == 2:
            x = a(0)
            je = E("fce", ("jeCeleCislo", x), "bool")
            self._uloz(arg[1], kdyz(je, E("fce", ("naCislo", x), "int"), konst(0, "int")), tok, r)
            return je
        if n == "CompareTo" and u["o"] is not None and len(arg) == 1:
            x, y = self.v(u["o"], tok), a(0)
            if x.t in V.CISLA and y.t in V.CISLA: return E("fce", ("sgn", bin_("-", x, y, x.t)), "int")
        if n == "GetValueOrDefault" and u["o"] is not None and len(arg) <= 1 and (str(u["o"].get("t")).endswith("?") or typ.startswith("System.Nullable")):
            x = self.v(u["o"], tok)
            return kdyz(_je_nic(x), a(0) if arg else self._vychozi(x.t.rstrip("?")), _bez_nic(x))
        if typ in DATA:
            if u["o"] is None and n == "DaysInMonth": return E("fce", ("dniVMesici", a(0), a(1)), "int")
            if u["o"] is None and n == "IsLeapYear": return cmp_("==", E("fce", ("dniVMesici", a(0), konst(2, "int")), "int"), konst(29, "int"))
            o = self.v(u["o"], tok) if u["o"] is not None else None
            if o is not None: o = _datum_vetvi(o) or o
            if n == "ToString" and o is not None and o.op == "datum" and arg and arg[0]["k"] == "Konst": return E("datumText", (*o.a, konst(arg[0]["v"], "string")), "string")
            if o is None and n in ("ParseExact", "TryParseExact"):
                x, f = a(0), _bez_prevodu(arg[1])
                if x.op != "datumText" or f["k"] != "Konst" or f["v"] != x.a[3].a[0]:
                    raise Nepodporovano(f"{n}: datum zadané textem. Ať adaptér bere DateTime a text z něj udělá sám (datum.ToString(\"{f.get('v') or 'yyyy-MM-dd'}\"))", r, self.soubor)
                d = E("datum", x.a[:3], typ)
                if n == "ParseExact": return d
                self._uloz(arg[-1], d, tok, r)
                return ANO
            if o is None and n in ("FromDateTime", "Compare", "Equals", "FromDayNumber"):
                x = [a(i) for i in range(len(arg))]
                if n == "FromDateTime": return E("datum", x[0].a, t)
                if n == "FromDayNumber": return _ze_dne(bin_("+", x[0], konst(1, "int"), "int"), t)
                rozdil = bin_("-", _cislo_dne(x[0]), _cislo_dne(x[1]), "int")
                return E("fce", ("sgn", rozdil), "int") if n == "Compare" else cmp_("==", _cislo_dne(x[0]), _cislo_dne(x[1]))
            if o is not None and o.op == "datum" and n == "AddDays":
                k = a(0)
                if k.t in NECELE and k.op == "prevod" and k.a[0].t in CELE: k = k.a[0]
                if V.je_konst(k) and k.t in NECELE and k.a[0].denominator == 1: k = konst(int(k.a[0]), "int")
                if k.t not in CELE: raise Nepodporovano("AddDays s necelým počtem dní", r, self.soubor)
                return _ze_dne(bin_("+", _cislo_dne(o), k, "int"), o.t)
            if o is not None and o.op == "datum" and n in ("Equals", "ToDateTime") and len(arg) == 1:
                return cmp_("==", _cislo_dne(o), _cislo_dne(a(0))) if n == "Equals" else E("datum", o.a, t)
            if o is not None and o.op == "datum" and n in ("AddMonths", "AddYears"):
                k = a(0)
                if k.t not in CELE: raise Nepodporovano(f"{n} s necelým počtem", r, self.soubor)
                return self._posun_mesicu(o, k if n == "AddMonths" else bin_("*", k, konst(12, "int"), "int"), r) if V.je_konst(k) or n == "AddMonths" \
                    else E("datum", (bin_("+", o.a[0], k, "int"), o.a[1], o.a[2] if V.je_konst(o.a[2]) and o.a[2].a[0] <= 28 else
                                     E("fce", ("min", o.a[2], E("fce", ("dniVMesici", bin_("+", o.a[0], k, "int"), o.a[1]), "int")), "int")), o.t)
            if o is not None and o.op == "datum" and n == "CompareTo": return E("fce", ("sgn", bin_("-", _cislo_dne(o), _cislo_dne(a(0)), "int")), "int")
            if o is not None and o.op == "datum" and n == "Subtract" and a(0).op == "datum": return E("dny", (bin_("-", _cislo_dne(o), _cislo_dne(a(0)), "int"),), t)
            raise Nepodporovano(f"{typ}.{n}", r, self.soubor)
        if typ in ("System.Math", "decimal", "double", "System.MathF"):
            if n == "Round":
                x, mist, rezim = a(0), konst(0, "int"), "kSude"
                for i in range(1, len(arg)):
                    if arg[i]["t"].endswith("MidpointRounding"):
                        rezim = REZIMY.get(arg[i].get("vycet"))
                        if rezim is None: raise Nepodporovano("způsob zaokrouhlení daný proměnnou", r, self.soubor)
                    else: mist = a(i)
                if not V.je_konst(mist): raise Nepodporovano("počet desetinných míst zaokrouhlení daný proměnnou", r, self.soubor)
                return E("zaokr", (x, mist.a[0], rezim), x.t)
            if n in ("Floor", "Ceiling", "Truncate"): return E("zaokr", (a(0), 0, {"Floor": "dolu", "Ceiling": "nahoru", "Truncate": "kNule"}[n]), a(0).t)
            if n in ("Min", "Max") and len(arg) == 2:
                x, y = a(0), a(1)
                if V._oba(x, y): return x if (x.a[0] <= y.a[0]) == (n == "Min") else y
                return E("fce", (n.lower(), x, y), t)
            if n == "Clamp" and len(arg) == 3:
                x, dole, nahore = a(0), a(1), a(2)
                self._odmitni(tok, cmp_(">", dole, nahore), "meze jsou prohozené", r)
                return E("fce", ("min", E("fce", ("max", x, dole), t), nahore), t)
            if n == "DivRem" and len(arg) == 3:
                x, y = a(0), a(1)
                self._uloz(arg[2], bin_("%", x, y, x.t), tok, r)
                return bin_("/", x, y, x.t)
            if n == "Abs": return E("fce", ("abs", a(0)), t)
            if n == "Sign": return E("fce", ("sgn", a(0)), "int")
            if n == "Pow": return E("fce", ("mocnina", a(0), a(1)), "double")
            if n in ("Exp", "Log", "Sqrt") and len(arg) == 1: return E("fce", (n.lower(), a(0)), "double")
            if typ == "decimal" and n in ("Add", "Subtract", "Multiply", "Divide"): return bin_(OPERATORY[n], a(0), a(1), "decimal")
            if typ == "decimal" and n == "Negate": return E("neg", (a(0),), "decimal")
            if typ == "decimal" and n in ("ToInt32", "ToDouble"): return self._prevod(a(0), t, "decimal", r)
            if n in ("Parse", "TryParse", "GetBits"): raise Nepodporovano(f"{typ}.{n} uvnitř výpočtu", r, self.soubor)
        if typ == "System.Convert" and n in ("ToDecimal", "ToDouble", "ToInt32") and len(arg) == 1:
            x = a(0)
            if x.t in NECELE and t in CELE: return E("prevod", (E("zaokr", (x, 0, "kSude"), x.t),), "int")
            if x.t in V.CISLA: return self._prevod(x, t, x.t, r)
        if typ == "string" or (u["o"] is not None and u["o"].get("t") == "string"):
            if n in ("IsNullOrEmpty", "IsNullOrWhiteSpace"):
                x = a(0)
                return cmp_("==", E("fce", ("orez", x), "string") if n.endswith("Space") else x, konst("", "string"))
            if n == "Equals":
                x, y = (self.v(u["o"], tok), a(0)) if u["o"] is not None else (a(0), a(1))
                zbytek = arg[1 if u["o"] is not None else 2:]
                if zbytek and "IgnoreCase" in str(zbytek[0].get("vycet")): x, y = E("fce", ("velka", x), "string"), self._velka(y)
                return cmp_("==", x, y)
            if u["o"] is not None:
                x = self.v(u["o"], tok)
                if n in TEXTOVE and not arg: return self._velka(x) if TEXTOVE[n] == "velka" else E("fce", (TEXTOVE[n], x), "string")
                if n in ("StartsWith", "EndsWith", "Contains") and len(arg) == 2 and str(arg[1].get("vycet")).endswith("IgnoreCase"):
                    return E("fce", ({"StartsWith": "zacina", "EndsWith": "konci", "Contains": "obsahuje"}[n], self._velka(x), self._velka(a(0))), "bool")
                if n == "IndexOf" and (len(arg) == 1 or len(arg) == 2 and arg[1].get("vycet") == "Ordinal"): return E("fce", ("poziceTextu", x, a(0)), "int")
                if n in ("StartsWith", "EndsWith", "Contains"):
                    if len(arg) > 1 and "Ordinal" != arg[1].get("vycet"): raise Nepodporovano(f"{n} s porovnáním {arg[1].get('vycet')}", r, self.soubor)
                    return E("fce", ({"StartsWith": "zacina", "EndsWith": "konci", "Contains": "obsahuje"}[n], x, a(0)), "bool")
                if n == "Split" and arg and arg[0]["k"] in ("Konst", "NovePole"):
                    if arg[0]["k"] == "NovePole" and len(arg[0]["prvky"] or []) != 1 or any(x["k"] != "Konst" or x["v"] not in (0, "0", None) for x in arg[1:]):
                        raise Nepodporovano("Split s více oddělovači nebo volbami", r, self.soubor)
                    odd = arg[0]["v"] if arg[0]["k"] == "Konst" else arg[0]["prvky"][0].get("v")
                    return E("fce", ("rozdel", x, konst(str(odd), "string")), "string[]")
                if n == "Replace" and len(arg) == 2: return E("fce", ("nahrad", x, a(0), self._bez_null(a(1))), "string")
                if n == "PadLeft" and len(arg) == 2: return E("fce", ("doplnZleva", x, a(0), a(1)), "string")
                if n == "Substring": return E("fce", ("vyrez", x, *[a(i) for i in range(len(arg))]), "string")
        if u["o"] is not None:
            o = self.v(u["o"], tok)
            obsah = tok.heap[o.a[0]].get("$") if o.op == "obj" else o
            if n == "Add" and o.op == "obj" and "$n" in tok.heap[o.a[0]]:
                self._pridej_objekt(o, a(0), tok, r)
                return NIC
            if obsah is not None and je_slovnik(obsah.t):
                if n == "ContainsKey": return self._slovnik_ma(obsah, a(0))
                if n == "TryGetValue":
                    klic, tv = a(0), prvek_typ(obsah.t)
                    ma = self._slovnik_ma(obsah, klic)
                    h = self._ze_slovniku(obsah, klic, tv)
                    self._uloz(arg[1], kdyz(ma, h, self._vychozi(tv)) if tv in V.CISLA | {"bool"} or h.op != "slovnikPrvek" else h, tok, r)
                    return ma
                if n == "Add" and o.op == "obj":
                    tok.heap[o.a[0]]["$"] = self._do_slovniku(obsah, a(0), a(1), r)
                    return NIC
            if obsah is not None and je_rada(obsah.t):
                if n == "Add" and o.op == "obj":
                    x = a(0)
                    if "HashSet" in typ or "SortedSet" in typ:                    # množina: podruhé se totéž nepřidá
                        polozky = self._vypsana(obsah, tok)
                        if polozky is None: raise Nepodporovano("přidávání do množiny, jejíž obsah není předem známý", r, self.soubor)
                        ma = nebo(*[a_(c, cmp_("==", x, y)) for c, y in polozky])
                        if ma is not ANO: tok.heap[o.a[0]]["$"] = E("vybrane", [z for p in (*polozky, (ne(ma), x)) for z in p], obsah.t)
                        return ne(ma)
                    if x.op == "ntice": x = E("ntice", x.a, prvek_typ(obsah.t))
                    if self._cleny_vetvi(x, tok) is not None and self._pridej_objekt(o, x, tok, r): return NIC
                    tok.heap[o.a[0]]["$"] = E("radaPrvku", (*obsah.a, x), obsah.t) if obsah.op == "radaPrvku" and tok.cesta is ANO and self.rozsah.druh != "smycka" \
                        else E("pripoj", (obsah, x), obsah.t)
                    return NIC
                if n in ("ToArray", "ToList"): return self._objekt({"$": obsah, "$typ": obsah.t}, tok)
                if n in _SEZNAM_LINQ: return self._linq(dict(u, n=_SEZNAM_LINQ[n], arg=[{"k": "Hotovo", "h": obsah}, *arg]), tok, r, _SEZNAM_LINQ[n], t)
                if n in ("FindIndex", "FindLastIndex") and len(arg) == 1: return self._hledej_index(obsah, a(0), n, tok, r)
                if n in ("Sort", "Insert", "RemoveAt", "Clear", "Reverse") and o.op == "obj":
                    self._zmen_seznam(o, obsah, n, [a(i) for i in range(len(arg))], tok, r)
                    return NIC
        if typ == "System.Linq.Enumerable": return self._linq(u, tok, r, n, t)
        if typ == "System.Array" and n in ("Copy", "ConstrainedCopy") and len(arg) in (3, 5):
            x = [a(i) for i in range(len(arg))]
            zdroj, od, cil, kam, kolik = x if len(x) == 5 else (x[0], konst(0, "int"), x[1], konst(0, "int"), x[2])
            zdroj = self._rada(zdroj, tok, r)
            if cil.op != "obj" or "$" not in tok.heap[cil.a[0]]: raise Nepodporovano("Array.Copy do pole, které výpočet nezaložil", r, self.soubor)
            mista = tok.heap[cil.a[0]]["$"]
            for c in (cmp_("<", kolik, konst(0, "int")), cmp_("<", od, konst(0, "int")), cmp_("<", kam, konst(0, "int")), cmp_(">", bin_("+", od, kolik, "int"), self._delka(zdroj)), cmp_(">", bin_("+", kam, kolik, "int"), self._delka(mista))):
                self._odmitni(tok, c, "kopírování mimo pole", r)
            if kam is konst(0, "int") and self._delka(mista) is kolik:
                h = zdroj if od is konst(0, "int") else E("usek", (zdroj, od, konst(True, "bool")), zdroj.t)
                tok.heap[cil.a[0]]["$"] = h if self._delka(h) is kolik else E("usek", (h, kolik, konst(False, "bool")), h.t)
                return NIC
            self.citac += 1
            i = f"i@A{self.citac}"

            def prepis(t):
                t.heap[cil.a[0]]["$"] = _nastav(t.heap[cil.a[0]]["$"], bin_("+", kam, t.env[i], "int"), self._prvek(zdroj, bin_("+", od, t.env[i], "int"), prvek_typ(zdroj.t)))
                return t
            self._prevezmi(tok, self._smycka({"k": "ProKazdy", "n": i, "a": {"k": "Hotovo", "h": E("rozsahCisel", (konst(0, "int"), kolik), "int[]")}, "telo": {"k": "Hotovo", "f": prepis}, "r": r}, tok))
            return NIC
        if typ == "System.Array" and n in _SEZNAM_LINQ: return self._linq(dict(u, n=_SEZNAM_LINQ[n]), tok, r, _SEZNAM_LINQ[n], t)
        if typ == "System.Array" and n in ("FindIndex", "FindLastIndex") and len(arg) == 2: return self._hledej_index(self._rada(a(0), tok, r), a(1), n, tok, r)
        if typ == "System.Array" and n in ("Sort", "Reverse") and len(arg) == 1:
            o = a(0)
            if o.op == "obj" and "$" in tok.heap[o.a[0]]:
                self._zmen_seznam(o, tok.heap[o.a[0]]["$"], n, [], tok, r)
                return NIC
        if n == "GetValueOrDefault" and typ == "System.Collections.Generic.CollectionExtensions":
            o, klic = self.v(arg[0], tok), a(1)
            if o.op == "obj": o = tok.heap[o.a[0]].get("$", o)
            return kdyz(self._slovnik_ma(o, klic), self._ze_slovniku(o, klic, t), a(2) if len(arg) > 2 else self._vychozi(t))
        if n == "Contains" and u["o"] is not None and je_rada(self.v(u["o"], tok).t): return self._linq(dict(u, arg=[u["o"], arg[0]]), tok, r, n, t)
        if typ in ("char", "string") and n == "ToString" and u["o"] is not None: return self.v(u["o"], tok)
        if typ in V.CELE and n == "ToString" and u["o"] is not None and not arg: return _spoj_texty([self.v(u["o"], tok)])
        if (typ == "System.Array" or je_rada(typ)) and n == "IndexOf":
            rada, hledane = (a(0), a(1)) if typ == "System.Array" else (self.v(u["o"], tok), a(0))
            polozky = self._vypsana(self._rada(rada, tok, r), tok)
            if len(arg) > (2 if typ == "System.Array" else 1) or polozky is None or any(c is not ANO for c, _ in polozky): raise Nepodporovano("IndexOf v řadě, která není vypsaná v kódu", r, self.soubor)
            h = konst(-1, "int")
            for i in range(len(polozky) - 1, -1, -1): h = kdyz(cmp_("==", hledane, polozky[i][1]), konst(i, "int"), h)
            return h
        if typ == "char" and n in ("IsDigit", "IsAsciiDigit", "IsNumber") and len(arg) == 1:
            return E("fce", ("jenCislice", a(0)), "bool")
        if typ == "System.Array" and n == "Empty": return self._objekt({"$": E("radaPrvku", (), t), "$typ": t}, tok)
        if typ in ("System.ArgumentNullException", "System.ArgumentException", "System.ArgumentOutOfRangeException") and n.startswith("ThrowIf"):
            if n in ("ThrowIfNull", "ThrowIfNullOrEmpty", "ThrowIfNullOrWhiteSpace"):
                x = a(0)
                if x.t == "string" and n != "ThrowIfNull": self._odmitni(tok, cmp_("==", x, konst("", "string")), "prázdný text", r)
                return NIC
            vztah = {"ThrowIfNegative": ("<", 0), "ThrowIfNegativeOrZero": ("<=", 0), "ThrowIfZero": ("==", 0)}.get(n)
            if vztah: self._odmitni(tok, cmp_(vztah[0], a(0), konst(0, a(0).t)), n, r); return NIC
            vztah = {"ThrowIfLessThan": "<", "ThrowIfGreaterThan": ">", "ThrowIfLessThanOrEqual": "<=", "ThrowIfGreaterThanOrEqual": ">="}.get(n)
            if vztah: self._odmitni(tok, cmp_(vztah, a(0), a(1)), n, r); return NIC
        raise Nepodporovano(f"volání {typ}.{n}", r, self.soubor)

    def _kolik_zacatkem(self, rada, fce, tok, r):
        """TakeWhile: kolik prvků od začátku řady podmínku splňuje. Totéž co smyčka s počítadlem."""
        self.citac += 1
        jm = f"kolik@A{self.citac}"
        tok.env[jm] = konst(0, "int")

        def dal(t):
            i = t.env[jm]
            t1 = t.kopie(a_(t.cesta, cmp_("<", i, self._delka(rada))))
            return a_(cmp_("<", i, self._delka(rada)), fce.a[0].zavolej([self._prvek(rada, i, prvek_typ(rada.t))], t1, r))

        def dalsi(t):
            t.env[jm] = bin_("+", t.env[jm], konst(1, "int"), "int")
            return t
        po = self._smycka({"k": "Dokud", "napred": True, "opacne": False, "c": {"k": "Hotovo", "f": dal}, "telo": {"k": "Hotovo", "f": dalsi}, "r": r}, tok)
        self._prevezmi(tok, po)
        return tok.env.pop(jm)

    def _hledej_index(self, rada, fce, n, tok, r):
        """FindIndex nad řadou vypsanou v kódu: pořadí prvního (posledního) vyhovujícího prvku, nebo −1."""
        polozky = self._vypsana(rada, tok)
        if polozky is None or any(c is not ANO for c, _ in polozky) or fce.op != "lambda": raise Nepodporovano(f"{n} v řadě, která není vypsaná v kódu", r, self.soubor)
        h, poradi = konst(-1, "int"), list(enumerate(polozky))
        for i, (_, x) in (poradi if n == "FindLastIndex" else reversed(poradi)): h = kdyz(fce.a[0].zavolej([x], tok, r), konst(i, "int"), h)
        return h

    def _zmen_seznam(self, o, obsah, n, x, tok, r):
        """Změna seznamu na místě. Řadit jde jen čísla: Sort při shodě pořadí nezaručuje, u stejných čísel to nevadí."""
        if n == "Clear": nove = E("radaPrvku", (), obsah.t)
        elif n == "Sort":
            if x or prvek_typ(obsah.t) not in V.CISLA: raise Nepodporovano("Sort podle vlastního pravidla (při shodě není pořadí dané)", r, self.soubor)
            nove = self._serad(obsah, None, None, False, False, tok, r)
        else:
            polozky = self._vypsana(obsah, tok)
            if polozky is None or any(c is not ANO for c, _ in polozky): raise Nepodporovano(f"{n} v seznamu, jehož délka není předem známá", r, self.soubor)
            prvky = [y for _, y in polozky]
            if n == "Reverse": prvky.reverse()
            else:
                if not V.je_konst(x[0]): raise Nepodporovano(f"{n} na místě, které závisí na vstupu", r, self.soubor)
                i = x[0].a[0]
                if not 0 <= i < len(prvky) + (n == "Insert"):
                    self._odmitni(tok, ANO, "index mimo řadu", r)
                    return
                prvky[i:i + (n == "RemoveAt")] = [x[1]] if n == "Insert" else []
            nove = E("radaPrvku", prvky, obsah.t)
        tok.heap[o.a[0]]["$"] = nove

    @staticmethod
    def _bez_null(x): return konst("", "string") if x is NIC else x

    def _velka(self, x):
        return konst(x.a[0].upper(), "string") if V.je_konst(x) and x.a[0] is not None else E("fce", ("velka", x), "string")

    def _slovnik_ma(self, s, klic):
        klic = self._klic(klic)
        if s.op == "slovnik": return nebo(*[cmp_("==", klic, d.a[0]) for d in s.a])
        return E("slovnikMa", (s, klic), "bool")

    def _seznam_objektu(self, rada, fce, t, tok, r):
        """Select(i => new Polozka { … }): seznam objektů se vede jako samostatná řada pro každý člen."""
        telo = fce.a[0].u["telo"]
        while telo and telo["k"] == "Blok" and len(telo["p"]) == 1: telo = telo["p"][0]
        u = _bez_prevodu(telo["a"] if telo["k"] == "Vrat" else telo)
        if u["k"] != "NovyObj" or holy_typ(u["typ"]) not in self.typy: return None
        prac = Tok(dict(tok.env), {k: dict(v) for k, v in tok.heap.items()}, ANO)
        smycka, h = self._pres_prvky(rada, fce, prac, r, None, prac)
        clenove = {n: x for n, x in prac.heap[h.a[0]].items() if isinstance(x, E)}
        if any(x.t not in V.CISLA | {"bool", "string"} for x in clenove.values()): raise Nepodporovano("seznam objektů, které obsahují další objekty", r, self.soubor)
        delka = self._delka(rada)
        pole = {"$typ": f"System.Collections.Generic.List<{holy_typ(u['typ'])}>", "$n": delka}
        for n, x in clenove.items():
            pole[n] = E("mapa", (smycka, rada, x), x.t + "[]") if V.obsahuje(x, smycka.ix) or V.obsahuje(x, lambda y: y.op == "def" and y.a[0].rozsah is smycka.telo) \
                else E("novaRada", (delka, x), x.t + "[]")
        return self._objekt(pole, tok)

    def _pres_prvky(self, rada, fce, tok, r, smycka=None, prac=None, vsechny=False):
        """`vsechny`: projdou se určitě všechny prvky, takže výjimka u kteréhokoli z nich je odmítnutí."""
        if len(fce.a[0].u.get("param", [0])) not in (1, 2): raise Nepodporovano("LINQ s neobvyklou funkcí", r, self.soubor)
        nova = smycka is None
        smycka = smycka or Smycka(self.rozsah, Rozsah("smycka", "řada", self.rozsah), r)
        if nova:
            smycka.telo.smycka = smycka
            smycka.ix, smycka.od = E("prom", (smycka,), "int"), konst(0, "int")
            smycka.konec = self._mez(smycka.od, self._delka(rada))
            smycka.pres = rada
        self.drivejsi.append([self._plna_cesta(tok), *_neodmitnuto(self.udalosti)])
        puvodni, self.rozsah = self.rozsah, smycka.telo
        ud, self.udalosti = self.udalosti, []
        ramce, self.ramce = self.ramce, []
        try:
            prvky = [self._prvek(rada, smycka.ix, prvek_typ(rada.t)), smycka.ix][:len(fce.a[0].u.get("param", [0]))]
            h = fce.a[0].zavolej(prvky, tok, r if prac is not None else None)
            vyjimky = self.udalosti
            if h.t in V.CISLA and h.op != "def" and V.obsahuje(h, lambda x: x.op == "def" and x.a[0].rozsah is smycka.telo):     # hodnota s mezivýsledky potřebuje vlastní jméno
                smycka.telo.definice.append(Definice("clen", h, smycka.telo, r))
                h = E("def", (smycka.telo.definice[-1],), h.t)
                h.a[0].soubor = self.soubor
            if any(u.druh != "odmitni" for u in vyjimky) or vyjimky and not vsechny: raise Nepodporovano("výjimka uvnitř výrazu LINQ", r, self.soubor)
        finally:
            self.rozsah, self.udalosti, self.ramce = puvodni, ud, ramce
            self.drivejsi.pop()
        if nova: self.rozsah.smycky.append(smycka)
        for u in vyjimky: self._odmitni(tok, E("nejaky", (smycka, u.podm), "bool"), u.text, u.radek)
        return smycka, h

    def _vypsana(self, rada, tok):
        """Řada s prvky vypsanými v kódu (i přidanými za podmínky) → [(podmínka, prvek)], jinak None."""
        rada = _vypsane_pripojeni(rada)
        if rada.op == "radaPrvku" and len(rada.a) <= 40: return [(ANO, x) for x in rada.a]
        if rada.op == "vybrane": return list(zip(rada.a[::2], rada.a[1::2]))
        if rada.op == "pripoj":
            zaklad = self._vypsana(rada.a[0], tok)
            return None if zaklad is None or len(zaklad) >= 40 else [*zaklad, (ANO, rada.a[1])]
        if rada.op == "kdyz" and (tok is None or tok.cesta is not None):
            x, y = self._vypsana(rada.a[1], tok), self._vypsana(rada.a[2], tok)
            if x is None or y is None: return None
            n = next((i for i, (p, q) in enumerate(zip(x, y)) if p[0] is not q[0] or p[1] is not q[1]), min(len(x), len(y)))
            ven = x[:n] + [(a_(rada.a[0], c), h) for c, h in x[n:]] + [(a_(ne(rada.a[0]), c), h) for c, h in y[n:]]
            return ven if len(ven) <= 40 else None
        return None

    def _linq_vypsana(self, polozky, fce, tok, r, n, t, rt):
        """LINQ nad vypsanou řadou: každý prvek zvlášť, s podmínkou, že tam je."""
        s_poradim = fce is not None and len(fce.a[0].u.get("param", [0])) == 2             # Select((x, i) => …)
        if s_poradim and n not in ("Select", "Where"): return None

        def volej(c, x, i=None):
            t1 = tok.kopie(a_(tok.cesta, c))
            h = fce.a[0].zavolej([x] if i is None else [x, i], t1, r)
            tok.heap = t1.heap
            return h
        spolu = lambda p: E("vybrane", [y for c, x in p for y in (c, x)], rt)
        if n in ("Where", "Any", "All", "Count", "First", "FirstOrDefault", "Single", "SingleOrDefault", "Last", "LastOrDefault") and fce is not None:
            if n == "All": return ne(nebo(*[a_(c, ne(volej(c, x))) for c, x in polozky]))
            polozky = [(a_(c, volej(c, x, i)), x) for (c, x), i in zip(polozky, _poradi_prvku(polozky) if s_poradim else [None] * len(polozky))]
            polozky = [(c, x) for c, x in polozky if c is not NE]
        if n == "Where": return spolu(polozky)
        if n == "Select":
            nove = [(c, volej(c, x, i)) for (c, x), i in zip(polozky, _poradi_prvku(polozky) if s_poradim else [None] * len(polozky))]
            return E("vybrane", [y for c, x in nove for y in (c, x)], t)
        if n == "Any": return nebo(*[c for c, _ in polozky])
        if n == "Count":
            h = konst(0, "int")
            for c, _ in polozky: h = bin_("+", h, kdyz(c, konst(1, "int"), konst(0, "int")), "int")
            return self._auto("pocet", h, tok, r)
        if n == "Sum":
            h = None
            for c, x in polozky:
                y = volej(c, x) if fce is not None else x
                y = kdyz(c, y, konst(0, y.t))
                h = y if h is None else bin_("+", h, y, t)
            return self._auto("soucet", h, tok, r) if h is not None else konst(0, t if t not in CELE else "int")
        if n in ("Max", "Min") and polozky and (fce is None or t in V.CISLA):
            h, je = None, NE
            for c, x in polozky:
                y = volej(c, x) if fce is not None else x
                if y.t not in V.CISLA: return None
                h = y if h is None else kdyz(c, kdyz(je, E("fce", (n.lower(), h, y), t), y), h)
                je = nebo(je, c)
            self._odmitni(tok, ne(je), "největší nebo nejmenší z ničeho", r)
            return h
        if n in ("MaxBy", "MinBy") and fce is not None and (x := self._serad_vypsane(polozky, [(self._klice_razeni(polozky, fce, tok, r), n == "MaxBy")], rt)) is not None:
            return self._linq_vypsana(x[0], None, tok, r, "First", t, rt)
        if n in ("Single", "SingleOrDefault"):
            dva = nebo(*[a_(polozky[i][0], polozky[j][0]) for i in range(len(polozky)) for j in range(i)])
            self._odmitni(tok, dva, "hledaný prvek je v řadě víckrát", r)
            return self._linq_vypsana(polozky, None, tok, r, "FirstOrDefault" if "Default" in n else "First", t, rt)
        if n in ("First", "FirstOrDefault", "Last", "LastOrDefault"):
            h = self._vychozi(prvek_typ(rt))
            for c, x in (reversed(polozky) if "First" in n else polozky): h = kdyz(c, x, h)
            if "Default" not in n: self._odmitni(tok, ne(nebo(*[c for c, _ in polozky])), "v řadě není hledaný prvek", r)
            return h
        return None

    def _linq_vic(self, polozky, n, arg, tok, r, t, rt):
        """Další LINQ nad vypsanou řadou: spojování, seskupení, převod na slovník. None = neumí."""
        f = lambda i: self.v(arg[i], tok)
        def volej(fce, c, *x):
            t1 = tok.kopie(a_(tok.cesta, c))
            h = self._zavolej_funkci(fce, list(x), t1, r)
            tok.heap = t1.heap
            return h
        spolu = lambda p, typ=rt: E("vybrane", [y for c, x in p for y in (c, x)], typ)
        def druha():
            ven = self._vypsana(self._rada(f(1), tok, r), tok)
            if ven is None: raise Nepodporovano(f"LINQ {n} s řadou, která není vypsaná v kódu", r, self.soubor)
            return ven
        if n == "Aggregate" and len(arg) in (3, 4):
            h, fce = f(1), f(2)
            for c, x in polozky: h = self._pricti_kdyz(c, volej(fce, c, h, x), h, tok)
            return self._zavolej_funkci(f(3), [h], tok, r) if len(arg) == 4 else self._auto("soucet", h, tok, r)
        if n == "Concat": return spolu(polozky + druha())
        if n in ("Append", "Prepend"): return spolu(polozky + [(ANO, f(1))] if n == "Append" else [(ANO, f(1)), *polozky])
        if n == "Reverse": return spolu(polozky[::-1])
        if n == "DefaultIfEmpty": return spolu([*polozky, (ne(nebo(*[c for c, _ in polozky])), f(1) if len(arg) > 1 else self._vychozi(prvek_typ(rt)))])
        if n == "SelectMany" and len(arg) == 2:
            ven, fce = [], f(1)
            for c, x in polozky:
                dalsi = self._vypsana(self._rada(volej(fce, c, x), tok, r), tok)
                if dalsi is None: return None
                ven += [(a_(c, d), y) for d, y in dalsi]
            return spolu(ven, t)
        if n == "Zip" and all(c is ANO for c, _ in polozky):
            y = druha()
            if any(c is not ANO for c, _ in y): return None
            fce = f(2) if len(arg) > 2 else None
            return spolu([(ANO, volej(fce, ANO, a, b) if fce is not None else E("ntice", (a, b), "ntice")) for (_, a), (_, b) in zip(polozky, y)], t)
        if n == "Join" and len(arg) == 5:
            y, kx, ky, fce = druha(), f(2), f(3), f(4)
            klice, ven = [(d, b, volej(ky, d, b)) for d, b in y], []
            for c, x in polozky:
                k = volej(kx, c, x)
                for d, b, kb in klice:
                    stejne = a_(c, d, cmp_("==", k, kb))
                    if stejne is not NE: ven.append((stejne, volej(fce, stejne, x, b)))
            return spolu(ven, t)
        if n in ("GroupBy", "ToDictionary", "ToLookup", "Distinct", "DistinctBy", "ToHashSet"):
            fce = f(1) if len(arg) > 1 else None
            klice = [volej(fce, c, x) if fce is not None else x for c, x in polozky]
            if not all(map(V.je_konst, klice)):
                raise Nepodporovano(f"LINQ {n} podle hodnoty, která závisí na vstupu", r, self.soubor)
            ruzne = list(dict.fromkeys(klice))
            podle = [[(c, x) for (c, x), k in zip(polozky, klice) if k is klic] for klic in ruzne]
            if n == "ToHashSet" or n.startswith("Distinct"):
                if any(len(p) > 1 and any(c is not ANO for c, _ in p) for p in podle): return None
                h = spolu([p[0] for p in podle])
                return h if n != "ToHashSet" else self._objekt({"$": E("radaPrvku", [x for _, x in (p[0] for p in podle)], t) if all(p[0][0] is ANO for p in podle) else h, "$typ": t}, tok)
            hodnota = f(2) if len(arg) > 2 else None
            if n == "GroupBy" and len(arg) == 2:
                return spolu([(nebo(*[c for c, _ in p]), E("skupina", (k, spolu(p)), prvek_typ(t))) for k, p in zip(ruzne, podle)], t)
            if n == "ToDictionary" and all(c is ANO for c, _ in polozky):
                if len(ruzne) < len(klice):
                    self._odmitni(tok, ANO, "klíč je v seznamu dvakrát", r)
                    return self._objekt({"$": E("slovnik", (), t), "$typ": t}, tok)
                return self._objekt({"$": E("slovnik", [E("dvojice", (k, volej(hodnota, c, x) if hodnota is not None else x), "dvojice") for k, ((c, x),) in zip(ruzne, podle)], t), "$typ": t}, tok)
        return None

    def _klice_razeni(self, polozky, fce, tok, r) -> list:
        klice = [fce.a[0].zavolej([x], tok.kopie(a_(tok.cesta, c)), r) for c, x in polozky]
        klice = [_cislo_dne(den) if (den := _datum_vetvi(k)) is not None else k for k in klice]
        if any(k.t not in V.CISLA for k in klice): raise Nepodporovano("řazení podle textu (pořadí závisí na jazykovém nastavení počítače)", r, self.soubor)
        return klice

    @staticmethod
    def _serad_vypsane(polozky, urovne, rt):
        """Seřazení vypsaných prvků podle hodnot závislých na vstupu → (prvky na prvním místě, všechny prvky po místech).
        `urovne`: [(klíč každého prvku, sestupně)]. Řazení je stabilní."""
        def pred(j, i):
            h = ANO if j < i else NE
            for klice, sestupne in reversed(urovne):
                x, y = klice[j], klice[i]
                ostre = cmp_(">" if sestupne else "<", x, y)
                h = ostre if h is NE else cmp_(">=" if sestupne else "<=", x, y) if h is ANO else nebo(ostre, a_(cmp_("==", x, y), h))
            return a_(polozky[j][0], h)
        n = len(polozky)
        prvni = [(a_(c, *[ne(pred(j, i)) for j in range(n) if j != i]), x) for i, (c, x) in enumerate(polozky)]
        if n * n > 40: return prvni, None
        misto = []
        for i in range(n):
            h = konst(0, "int")
            for j in range(n):
                if j != i: h = bin_("+", h, kdyz(pred(j, i), konst(1, "int"), konst(0, "int")), "int")
            misto.append(h)
        return prvni, prvni + [(a_(c, cmp_("==", misto[i], konst(k, "int"))), x) for k in range(1, n) for i, (c, x) in enumerate(polozky)]

    def _serad(self, rada, polozky, fce, sestupne, dalsi, tok, r):
        """OrderBy / ThenBy. Řazení v LINQ je stabilní: při shodě zůstává původní pořadí."""
        if polozky is not None and not dalsi:
            klice = [fce.a[0].zavolej([x], tok.kopie(a_(tok.cesta, c)), r) for c, x in polozky]
            if all(V.je_konst(k) and not isinstance(k.a[0], (str, type(None))) for k in klice):        # tabulka v kódu: pořadí je dané předem
                poradi = sorted(range(len(polozky)), key=lambda i: klice[i].a[0], reverse=sestupne)
                return E("vybrane", [y for i in poradi for y in polozky[i]], rada.t)
        puvodni = self.serazene.get(rada.id) if dalsi else (polozky, []) if polozky is not None else None
        if puvodni is not None and (puvodni[1] or any(c is not ANO or x.t not in V.CISLA for c, x in polozky)) and fce is not None:
            urovne = [*puvodni[1], (self._klice_razeni(puvodni[0], fce, tok, r), sestupne)]
            prvni, vse = self._serad_vypsane(puvodni[0], urovne, rada.t)
            h = E("vybrane", [y for p in vse or prvni for y in p], rada.t)
            self.serazene[h.id] = (puvodni[0], urovne, prvni, vse is not None)
            return h
        if rada.op == "vybrane": raise Nepodporovano("řazení vypsaných hodnot podle něčeho, co závisí na vstupu", r, self.soubor)
        zaklad, smycka = (rada.a[1], rada.a[0]) if dalsi and rada.op == "serad" else (rada, None)
        if fce is None: fce = E("lambda", (_Totoz(),), "funkce")
        smycka, h = self._pres_prvky(zaklad, fce, tok, r, smycka)
        if (den := _datum_vetvi(h)) is not None: h = _cislo_dne(den)
        if h.t not in V.CISLA: raise Nepodporovano("řazení podle textu (pořadí závisí na jazykovém nastavení počítače)", r, self.soubor)
        return E("serad", (*(rada.a if dalsi and rada.op == "serad" else (smycka, rada)), h, konst(sestupne, "bool")), rada.t)

    def _linq(self, u, tok, r, n, t):
        arg = u["arg"]
        if n == "Range":
            od, pocet = self.v(arg[0], tok), self.v(arg[1], tok)
            x, k = pocet, 0                                 # roky − 1 < 0 → roky < 1, ať jde poznat, že to vylučuje dřívější podmínka
            while x.op in ("+", "-") and len(x.a) == 2 and V.je_konst(x.a[1]): x, k = x.a[0], k + (x.a[1].a[0] if x.op == "-" else -x.a[1].a[0])
            malo = cmp_("<", x, konst(k, "int"))
            if a_(*[y for z in self.drivejsi for y in z], *_neodmitnuto(self.udalosti), malo) is not NE: self._odmitni(tok, malo, "záporný počet čísel", r)
            return E("rozsahCisel", (od, pocet), "System.Collections.Generic.IEnumerable<int>")
        if n == "Empty": return E("radaPrvku", (), t)
        rada = self._rada(self.v(arg[0], tok), tok, r)
        polozky = self._vypsana(rada, tok)
        if rada.id in self.serazene and n not in ("ThenBy", "ThenByDescending"):
            _, _, prvni, vse = self.serazene[rada.id]
            if n in ("First", "FirstOrDefault") and len(arg) == 1:
                if all(c is ANO for c, _ in self.serazene[rada.id][0]): prvni = [*prvni[:-1], (ANO, prvni[-1][1])]       # jeden z nich první je
                return self._linq_vypsana(prvni, None, tok, r, n, t, rada.t)
            if not vse: raise Nepodporovano("řazení delšího seznamu objektů podle něčeho, co závisí na vstupu", r, self.soubor)
        if polozky is not None:
            h = self._linq_vic(polozky, n, arg, tok, r, t, rada.t)
            if h is not None: return h
        fce = self.v(arg[1], tok) if len(arg) > 1 else None
        if polozky is not None and (fce is None or fce.op == "lambda"):
            h = self._linq_vypsana(polozky, fce, tok, r, n, t, rada.t)
            if h is not None: return h
        if n == "Aggregate" and len(arg) in (2, 3, 4):       # souhrn = totéž co smyčka s jednou proměnnou
            if len(arg) == 2:
                self._odmitni(tok, cmp_("==", self._delka(rada), konst(0, "int")), "souhrn prázdné řady", r)
                zacatek, krok, rada = self._prvek(rada, konst(0, "int"), prvek_typ(rada.t)), fce, E("usek", (rada, konst(1, "int"), konst(True, "bool")), rada.t)
            else: zacatek, krok = fce, self.v(arg[2], tok)
            self.citac += 1
            jm, prvek = f"souhrn@A{self.citac}", f"clen@A{self.citac}"
            tok.env[jm] = zacatek

            def pridej(t):
                t.env[jm] = self._zavolej_funkci(krok, [t.env[jm], t.env[prvek]], t, r)
                return t
            po = self._smycka({"k": "ProKazdy", "n": prvek, "a": {"k": "Hotovo", "h": rada}, "telo": {"k": "Hotovo", "f": pridej}, "r": r}, tok)
            self._prevezmi(tok, po)
            h = tok.env.pop(jm)
            return self._zavolej_funkci(self.v(arg[3], tok), [h], tok, r) if len(arg) == 4 else h
        if n in ("ElementAt", "ElementAtOrDefault") and len(arg) == 2 and rada.op != "soa":
            mimo = nebo(cmp_("<", fce, konst(0, "int")), cmp_(">=", fce, self._delka(rada)))
            prvek = self._prvek(rada, fce, prvek_typ(rada.t))
            if n == "ElementAt":
                self._odmitni(tok, mimo, "index mimo řadu", r)
                return prvek
            return kdyz(mimo, konst("", "string") if prvek.t == "string" and rada.op == "znaky" else self._vychozi(prvek_typ(rada.t)), prvek)
        if n == "Contains" and polozky is not None and len(arg) == 2: return nebo(*[a_(c, cmp_("==", fce, x)) for c, x in polozky])
        if n in ("ToArray", "ToList"): return self._objekt({"$": rada, "$typ": rada.t}, tok)
        if n == "Count" and fce is None: return self._delka(rada)
        if n in ("MaxBy", "MinBy") and fce is not None and fce.op == "lambda" and len(arg) == 2:
            serazene = self._serad(rada, polozky, fce, n == "MaxBy", False, tok, r)
            return self._linq(dict(u, arg=[{"k": "Hotovo", "h": serazene}]), tok, r, "First" if t in V.CISLA else "FirstOrDefault", t)
        if n in ("OrderBy", "OrderByDescending", "ThenBy", "ThenByDescending") and rada.op != "soa" and fce is not None and fce.op == "lambda" and len(arg) == 2:
            return self._serad(rada, polozky, fce, n.endswith("Descending"), n.startswith("Then"), tok, r)
        if n in ("OrderBy", "ThenBy") and rada.op == "soa" and fce is not None and fce.op == "lambda":
            zkus = E("sek", ("poradi", konst(0, "int")), "int")
            klic = [fce.a[0].zavolej([self._prvek(rada, i, prvek_typ(rada.t))], tok) for i in (zkus, bin_("+", zkus, konst(1, "int"), "int"))]
            (z1, c1), (z2, c2) = _zaklad_a_posun(klic[0]), _zaklad_a_posun(klic[1])
            if klic[0].t not in CELE or z1 is not z2 or c2 <= c1: raise Nepodporovano("řazení, u kterého z kódu neplyne pořadí", r, self.soubor)
            return rada                                       # už seřazené je
        if n == "Skip" and rada.op == "soa":
            return E("soa", (rada.a[0], bin_("+", rada.a[1], fce, "int"), self._mez(konst(0, "int"), bin_("-", rada.a[2], fce, "int"))), rada.t)
        if n == "DefaultIfEmpty":
            return kdyz(cmp_("==", self._delka(rada), konst(0, "int")), E("radaPrvku", (fce if fce is not None else self._vychozi(prvek_typ(rada.t)),), rada.t), rada)
        if n in ("Skip", "Take"):
            if fce is None or fce.t not in CELE: raise Nepodporovano(f"LINQ {n}", r, self.soubor)
            return E("usek", (rada, fce, konst(n == "Skip", "bool")), rada.t)
        if rada.op in ("soa", "soaf"):
            zaklad, smycka, c = (rada, None, ANO) if rada.op == "soa" else rada.a
            if n in ("ToList", "ToArray") and rada.op == "soa":
                puvodni = self.v(arg[0], tok)
                return puvodni if puvodni.op == "obj" else rada
            if rada.op == "soa" and n in ("First", "FirstOrDefault", "Last", "LastOrDefault") and fce is None:
                neni = cmp_("<=", rada.a[2], konst(0, "int"))
                if "Default" not in n: self._odmitni(tok, neni, "v řadě není hledaný prvek", r)
                x = self._prvek(rada, konst(0, "int") if "First" in n else bin_("-", rada.a[2], konst(1, "int"), "int"), prvek_typ(rada.t))
                return kdyz(neni, NIC, x) if "Default" in n else x
            if rada.op == "soa" and n == "TakeWhile" and fce is not None and fce.op == "lambda":
                return E("soa", (rada.a[0], rada.a[1], self._kolik_zacatkem(rada, fce, tok, r)), rada.t)
            if rada.op == "soa" and n == "Take" and fce is not None:
                return E("soa", (rada.a[0], rada.a[1], self._mez(konst(0, "int"), E("fce", ("min", rada.a[2], fce), "int"))), rada.t)
            if fce is not None and fce.op == "lambda" or n in ("Count", "Any"):
                if fce is not None: smycka, h = self._pres_prvky(zaklad, fce, tok, r, smycka)
                else: h = ANO
                if n == "Where": return E("soaf", (zaklad, smycka, a_(c, h)), rada.t)
                if smycka is None: return self._delka(zaklad) if n == "Count" else cmp_(">", self._delka(zaklad), konst(0, "int"))
                if n == "Any": return E("nejaky", (smycka, a_(c, h)), "bool")
                if n == "All": return ne(E("nejaky", (smycka, a_(c, ne(h))), "bool"))
                if n == "Count": c, h, t = a_(c, h), konst(1, "int"), "int"
                if n in ("Sum", "Count"):
                    return E("agreg", ("Sum", E("mapa", (smycka, zaklad, kdyz(c, h, konst(0, h.t))), f"System.Collections.Generic.IEnumerable<{h.t}>")), t)
                if c is ANO and n in ("Select", "Max", "Min"):
                    m = E("mapa", (smycka, zaklad, h), f"System.Collections.Generic.IEnumerable<{h.t}>")
                    return m if n == "Select" else E("agreg", (n, m), t)
            raise Nepodporovano(f"LINQ {n} nad seznamem objektů", r, self.soubor)
        if n == "TakeWhile" and fce is not None and fce.op == "lambda" and len(fce.a[0].u.get("param", [0])) == 1:
            return E("usek", (rada, self._kolik_zacatkem(rada, fce, tok, r), konst(False, "bool")), rada.t)
        if n == "Select" and fce is not None and fce.op == "lambda" and fce.a[0].u["k"] == "Funkce":
            h = self._seznam_objektu(rada, fce, t, tok, r)
            if h is not None: return h
        if n in ("Where", "First", "FirstOrDefault", "Single", "SingleOrDefault", "Last", "LastOrDefault", "Any", "All", "Count"):
            if fce is not None and fce.op != "lambda": raise Nepodporovano(f"LINQ {n} s výchozí hodnotou", r, self.soubor)
            if len(arg) > 2: raise Nepodporovano(f"LINQ {n} s výchozí hodnotou", r, self.soubor)
            if fce is not None:
                smycka, c = self._pres_prvky(rada, fce, tok, r)
                if n == "All": return ne(E("nejaky", (smycka, ne(c)), "bool"))
                if n == "Any": return E("nejaky", (smycka, c), "bool")
                rada = E("vyber", (smycka, rada, c), rada.t)
            elif n == "Any": return cmp_(">", self._delka(rada), konst(0, "int"))
            if n == "Where": return rada
            if n == "Count": return self._delka(rada)
            pt, neni = prvek_typ(rada.t), cmp_("==", self._delka(rada), konst(0, "int"))
            i = konst(0, "int") if "Last" not in n else bin_("-", self._delka(rada), konst(1, "int"), "int")
            prvni = E("prvek", (rada, i), pt)
            if "Default" not in n: self._odmitni(tok, neni, "v datech není hledaný záznam", r)
            if n == "Single" or n == "SingleOrDefault": self._odmitni(tok, cmp_(">", self._delka(rada), konst(1, "int")), "v datech je víc hledaných záznamů", r)
            return kdyz(neni, self._vychozi(pt), prvni) if "Default" in n else prvni
        if n == "Average" and (fce is None or fce.op == "lambda"):
            soucet = self._linq(dict(u, n="Sum", t=t), tok, r, "Sum", t)
            pocet = self._delka(rada)
            self._odmitni(tok, cmp_("==", pocet, konst(0, "int")), "průměr prázdné řady", r)
            return bin_("/", self._prevod(soucet, t, soucet.t, r), self._prevod(pocet, t, "int", r), t)
        if n in ("Select", "Sum", "Max", "Min") and (fce is None or fce.op == "lambda"):
            if fce is not None:
                smycka, h = self._pres_prvky(rada, fce, tok, r, vsechny=True)
                rada = E("mapa", (smycka, rada, h), f"System.Collections.Generic.IEnumerable<{h.t}>")
            if n == "Select": return rada
            return E("agreg", (n, rada), t)
        raise Nepodporovano(f"LINQ {n}", r, self.soubor)


DATA = ("System.DateTime", "System.DateOnly")
_SEZNAM_LINQ = {"Find": "FirstOrDefault", "FindLast": "LastOrDefault", "Exists": "Any", "FindAll": "Where", "TrueForAll": "All", "ConvertAll": "Select"}
DVOJICE = "System.Collections.Generic.KeyValuePair<"


def _typy_slovniku(t):
    vnitrek, hloubka, casti = t[t.index("<") + 1:t.rindex(">")], 0, [""]
    for z in vnitrek:
        hloubka += (z in "<(") - (z in ">)")
        if z == "," and hloubka == 0: casti.append("")
        else: casti[-1] += z
    return [holy_typ(c) for c in casti]


def _vypsane_pripojeni(rada) -> E:
    """Seznam naplněný voláním Add po jednom (new() { a, b }) → totéž jako vypsaná řada."""
    prvky, r = [], rada
    while r.op == "pripoj": prvky, r = [r.a[1], *prvky], r.a[0]
    return E("radaPrvku", [*r.a, *prvky], rada.t) if prvky and r.op == "radaPrvku" else rada


def _je_nic(e) -> E:
    """Podmínka, za které je hodnota null."""
    if e is NIC: return ANO
    if e.op == "kdyz": return nebo(a_(e.a[0], _je_nic(e.a[1])), a_(ne(e.a[0]), _je_nic(e.a[2])))
    if e.op in ("clen", "stary") and e.t not in V.CISLA | {"bool"}: return cmp_("==", e, NIC)
    if e.t.endswith("?"): return cmp_("==", e, NIC)
    return NE                                        # objekty, čísla a vstupy adaptéru null nejsou


def _bez_nic(e) -> E:
    if e.op != "kdyz": return e
    if e.a[1] is NIC: return _bez_nic(e.a[2])
    if e.a[2] is NIC: return _bez_nic(e.a[1])
    return kdyz(e.a[0], _bez_nic(e.a[1]), _bez_nic(e.a[2]))


def _nastav(rada, i, h):
    if rada.op == "nastav" and rada.a[1] is i: rada = rada.a[0]
    return E("nastav", (rada, i, h), rada.t)


def _jisty_index(i) -> bool: return V.je_konst(i) or i.op in ("prom", "sek") or i.op in "+-" and len(i.a) == 2 and V.je_konst(i.a[1]) and _jisty_index(i.a[0])


def _spoj(c, x, y):
    """Hodnota po podmínce; zápis na totéž místo řady z obou větví je jeden zápis s podmíněnou hodnotou."""
    if x.op == y.op == "nastav" and x.a[0] is y.a[0] and x.a[1] is y.a[1]: return E("nastav", (x.a[0], x.a[1], _spoj(c, x.a[2], y.a[2])), x.t)
    # index, který může ležet mimo řadu, se smí použít jen za podmínky zápisu
    if x.op == "nastav" and x.a[0] is y and _jisty_index(x.a[1]): return E("nastav", (y, x.a[1], kdyz(c, x.a[2], E("prvek", (y, x.a[1]), x.a[2].t))), x.t)
    if y.op == "nastav" and y.a[0] is x and _jisty_index(y.a[1]): return E("nastav", (x, y.a[1], kdyz(c, E("prvek", (x, y.a[1]), y.a[2].t), y.a[2])), y.t)
    if x.op == y.op == "pripoj" and x.a[0] is y.a[0]: return E("pripoj", (x.a[0], _spoj(c, x.a[1], y.a[1])), x.t)
    return kdyz(c, x, y)


def _obsahuje_skok(u) -> bool:
    if isinstance(u, list): return any(_obsahuje_skok(x) for x in u)
    if not isinstance(u, dict): return False
    if u.get("k") in ("Prerus", "Pokracuj", "Vrat"): return True
    if u.get("k") == "Funkce": return False
    return any(_obsahuje_skok(x) for x in u.values() if isinstance(x, (dict, list)))


def _bez_prevodu(u):
    while u["k"] == "Prevod": u = u["a"]
    return u


def _neodmitnuto(udalosti: list) -> list: return [ne(u.podm) for u in udalosti if u.druh == "odmitni"]


def _druhy(m) -> set:
    """Druhy příkazů v těle metody (jen jednou, metoda se volá i mnohokrát)."""
    if "$druhy" not in m:
        ven, fronta = set(), [m["telo"]]
        while fronta:
            u = fronta.pop()
            if isinstance(u, list): fronta += u
            elif isinstance(u, dict):
                if u.get("k") == "Funkce": continue
                ven.add(u.get("k"))
                fronta += [x for x in u.values() if isinstance(x, (dict, list))]
        m["$druhy"] = ven
    return m["$druhy"]


def _kod_znaku(e) -> E: return konst(ord(e.a[0]), "int") if V.je_konst(e) and len(e.a[0]) == 1 else E("fce", ("kodZnaku", e), "int")


def _z_polozek(polozky, t) -> E:
    if all(c is ANO for c, _ in polozky): return E("radaPrvku", [x for _, x in polozky], t)
    return E("vybrane", [y for p in polozky for y in p], t)


def _spoj_texty(casti) -> E | None:
    """Text složený z textů a celých čísel. Desetinné číslo se píše podle jazykového nastavení, to stroj nepřevezme."""
    ven = []
    for x in casti:
        x = konst("", "string") if x is NIC else x
        if x.t not in V.CELE | {"string"} or x.op == "text": return None
        for y in x.a[1:] if x.op == "fce" and x.a[0] == "spojeni" else (x,):
            if V.je_konst(y): y = konst(str(y.a[0]), "string")
            if ven and V.je_konst(y) and V.je_konst(ven[-1]): ven[-1] = konst(ven[-1].a[0] + y.a[0], "string")
            elif not (V.je_konst(y) and y.a[0] == ""): ven.append(y)
    if not ven: return konst("", "string")
    return ven[0] if len(ven) == 1 and ven[0].t == "string" else E("fce", ("spojeni", *ven), "string")


def _poradi_prvku(polozky: list) -> list:
    """Pořadí každého prvku mezi těmi, které v řadě opravdu jsou."""
    ven, h = [], konst(0, "int")
    for c, _ in polozky:
        ven.append(h)
        h = bin_("+", h, kdyz(c, konst(1, "int"), konst(0, "int")), "int")
    return ven


def _hloubka_zaznamu(e) -> int:
    """Kolik po sobě vyhledaných záznamů podmínka potřebuje (produkt → jeho riziko → pásmo rizika).
    Podmínka „záznam není“ se musí vyhodnotit dřív než podmínky, které z toho záznamu čtou."""
    nejvic, fronta, videno = 0, [e], set()
    while fronta:
        x = fronta.pop()
        if x.id in videno: continue
        videno.add(x.id)
        if x.op == "def" and x.a[0].vyraz.op == "prvek": nejvic = max(nejvic, 1 + _hloubka_zaznamu(x.a[0].vyraz))
        elif x.op == "def": fronta.append(x.a[0].vyraz)
        fronta += V.deti(x)
    return nejvic


def _ze_smycky(e) -> int:
    """Potřebuje podmínka výsledek smyčky? (2 = smyčky, která končí až podmínkou: s neplatným vstupem by nemusela skončit)"""
    ven, fronta, videno = 0, [e], set()
    while fronta:
        x = fronta.pop()
        if x.id in videno: continue
        videno.add(x.id)
        if x.op == "def": fronta.append(x.a[0].vyraz)
        for a in x.a:
            q = a if isinstance(a, Smycka) else a.smycka if isinstance(a, Stav) else None
            if q is not None: ven = max(ven, 1 if q.dokud is None else 2)
        fronta += V.deti(x)
    return ven


def _velikost(e) -> int: return 1 + sum(_velikost(x) for x in V.deti(e))


def _definice_v(vyrazy) -> set:
    """Definice, na kterých výrazy závisí (i přes smyčky)."""
    ven, videno, fronta = set(), set(), list(vyrazy)
    while fronta:
        x = fronta.pop()
        if x is None or x.id in videno: continue
        videno.add(x.id)
        if x.op == "def":
            ven.add(x.a[0])
            fronta.append(x.a[0].vyraz)
        for a in x.a:
            q = a if isinstance(a, Smycka) else a.smycka if isinstance(a, Stav) else None
            if q is not None: fronta += [q.od, q.dokud, getattr(q, "zastav", None)]
            if isinstance(a, Stav): fronta += [a.zacatek, a.dalsi]
        fronta += V.deti(x)
    return ven


def _cislo_dne(d):
    if d.op == "kdyz":
        x, y = _cislo_dne(d.a[1]), _cislo_dne(d.a[2])
        return kdyz(d.a[0], x, y)
    r, m, n = d.a
    if r.op == m.op == n.op == "fce" and (r.a[0], m.a[0], n.a[0]) == ("rokDne", "mesicDne", "denDne") and r.a[1] is m.a[1] is n.a[1]: return r.a[1]
    return E("fce", ("cisloDne", *d.a), "int")


def _datum_vetvi(h):
    """Datum, i když ho vybírá podmínka: části data, každá se svou podmínkou."""
    if h.op == "datum": return h
    if h.op != "kdyz": return None
    x, y = _datum_vetvi(h.a[1]), _datum_vetvi(h.a[2])
    return None if x is None or y is None else E("datum", tuple(kdyz(h.a[0], p, q) for p, q in zip(x.a, y.a)), x.t)


def _ze_dne(n, t):
    """Datum podle pořadového čísla dne."""
    if n.op == "+" and n.a[0].op == "fce" and n.a[0].a[0] == "cisloDne" and n.a[1] is konst(0, "int"): return E("datum", n.a[0].a[1:], t)
    return E("datum", tuple(E("fce", (f, n), "int") for f in ("rokDne", "mesicDne", "denDne")), t)


def _spolecna_odmitnuti(odmitnuti: list) -> list:
    """Tarif = A a X; tarif = B a X; tarif ≠ A a tarif ≠ B a X → jen X."""
    casti = lambda p: list(p.a) if p.op == "a" else [p]
    vyber = lambda p, op: p.op == "cmp" and p.a[0] == op and V.je_konst(p.a[2])
    ven = list(odmitnuti)
    for u in odmitnuti:
        if u not in ven: continue
        for v in [p for p in casti(u.podm) if vyber(p, "==")]:
            zbytek = {p for p in casti(u.podm) if p is not v}
            rovna, jinak = {}, None
            for w in ven:
                c = casti(w.podm)
                r = [p for p in c if vyber(p, "==") and p.a[1] is v.a[1]]
                n = [p for p in c if vyber(p, "!=") and p.a[1] is v.a[1]]
                if len(r) == 1 and set(c) - set(r) == zbytek: rovna[r[0].a[2]] = w
                elif n and set(c) - set(n) == zbytek: jinak = (w, {p.a[2] for p in n})
            if jinak is None or not jinak[1] <= set(rovna): continue
            u.podm = a_(*[p for p in casti(u.podm) if p is not v])
            ven = [w for w in ven if w is u or w is not jinak[0] and w not in rovna.values()]
            break
    return ven


class _NeniCista(Exception):
    pass


class _SeznamZaznamu(Exception):
    """Ve smyčce se do seznamu přidávají objekty: seznam se musí vést po členech a smyčka vyložit znovu."""
    def __init__(self, o, typ): self.o, self.typ = o, typ


class _Lambda:
    def __init__(self, u, tok, vykladac):
        self.u, self.tok, self.vykladac = u, tok, vykladac

    def zavolej(self, argumenty, tok, radek=None):
        v = self.vykladac
        if radek is not None and self.u["k"] == "Funkce":
            # vypsaný prvek: výjimka uvnitř je obyčejné odmítnutí na cestě tohoto prvku
            m = {"telo": self.u["telo"], "soubor": v.soubor, "radek": radek, "jmeno": "lambda"}
            t = Tok({**tok.env, **{"par:" + n: x for n, x in zip(self.u["param"], argumenty)}}, tok.heap, tok.cesta)
            h, po = v._telo(m, t)
            tok.heap = {k: dict(p) for k, p in po.heap.items()}
            return h
        if self.u["k"] == "OdkazMetoda" and not self.u["vlastni"]:                  # decimal.Parse, char.IsDigit
            hotove = [{"k": "Hotovo", "h": x, "t": t} for x, t in zip(argumenty, self.u["typy"])]
            return v._knihovni({"k": "Volani", "m": self.u["m"], "o": self.u["o"], "arg": hotove, "ref": ["None"] * len(hotove), "t": self.u["vraci"]}, tok, radek, self.u["n"], self.u["typ"])
        if self.u["k"] == "OdkazMetoda":
            return v._zavolej(self.u["m"], v.v(self.u["o"], tok) if self.u["o"] else tok.env.get("tento"), argumenty, tok, self.u.get("r"))
        env = dict(tok.env)
        for n, x in zip(self.u["param"], argumenty): env["par:" + n] = x
        m = {"telo": self.u["telo"], "soubor": v.soubor, "radek": self.u.get("r"), "jmeno": "lambda"}
        h, _ = v._telo(m, Tok(env, tok.heap, ANO))
        return h


class _Totoz:
    """x => x"""
    u = {"param": ["x"]}

    @staticmethod
    def zavolej(argumenty, tok, radek=None): return argumenty[0]


def _zprava(u) -> str:
    """Text výjimky ze zdroje: typ a pevné části zprávy."""
    if u is None: return "výjimka"
    while u["k"] == "Prevod": u = u["a"]
    typ = (u.get("typ") or u.get("t") or "výjimka").split(".")[-1]
    casti = []

    def sber(x):
        if not x: return
        if x["k"] == "Konst" and x["v"] is not None: casti.append(str(x["v"]))
        elif x["k"] == "Bin": sber(x["a"]); sber(x["b"])
        elif x["k"] == "Prevod": sber(x["a"])
        elif x["k"] == "Text": casti.append(x["zdroj"].lstrip("$").strip('"'))
        else: casti.append("…")
    for x in (u.get("arg") or [])[:1]: sber(x)
    return typ + (": " + "".join(casti) if casti else "")


def _prirazuje(u, typ, jmeno) -> bool:
    if isinstance(u, list): return any(_prirazuje(x, typ, jmeno) for x in u)
    if not isinstance(u, dict): return False
    if u.get("k") in ("Prirad", "PriradOp", "Krok", "PriradKdyzNic"):
        c = u["cil"]
        while c and c["k"] in ("Prvek", "Index"): c = c["o"]
        if c and c["k"] == "Clen" and c["typ"] == typ and c["n"] == jmeno: return True
    if u.get("k") == "Volani" and u["n"] in ("Add", "Remove", "Clear", "Sort", "Insert", "Reverse"):
        c = u["o"] or (u["arg"][0] if u["arg"] else None)
        if c and c["k"] == "Clen" and c["typ"] == typ and c["n"] == jmeno: return True
    return any(_prirazuje(x, typ, jmeno) for x in u.values() if isinstance(x, (dict, list)))


def _uvnitr(rozsah, predek) -> bool:
    while rozsah is not None:
        if rozsah is predek: return True
        rozsah = rozsah.rodic
    return False


def _rozdil(e, ja):
    """e = ja + d → d (jen pro celá čísla)."""
    if e is ja: return konst(0, "int")
    if e.op == "+" and e.a[0] is ja: return e.a[1]
    if e.op == "+" and e.a[1] is ja: return e.a[0]
    if e.op == "-" and e.a[0] is ja: return konst(-e.a[1].a[0], "int") if V.je_konst(e.a[1]) else None
    if e.op in "+-" and len(e.a) == 2 and e.t in CELE and V.je_konst(e.a[1]):
        d = _rozdil(e.a[0], ja)
        return None if d is None else bin_(e.op, d, e.a[1], "int")
    return None


def _zaklad_a_posun(e):
    """x + 3 → (x, 3)"""
    if e.op in "+-" and len(e.a) == 2 and V.je_konst(e.a[1]): return e.a[0], e.a[1].a[0] if e.op == "+" else -e.a[1].a[0]
    return e, 0


def _rozbal(e, ja, telo):
    """Rozbalí definice v těle smyčky, dokud obsahují předchozí hodnotu téže proměnné."""
    while e.op == "def" and e.a[0].rozsah is telo and (V.obsahuje(e.a[0].vyraz, ja) or V.obsahuje(e.a[0].vyraz, lambda x: x.op == "def" and x.a[0].rozsah is telo)):
        e = e.a[0].vyraz
    if e.op == "kdyz": return kdyz(e.a[0], _rozbal(e.a[1], ja, telo), _rozbal(e.a[2], ja, telo))
    return e


def _prirustek(e, ja, op, telo):
    """e = ja op T → T; podmíněné přičtení je přičtení podmíněné hodnoty."""
    neutral = konst(0 if op == "+" else 1, e.t if e.t in V.CISLA else "int")
    if e is ja: return neutral
    if e.op == "kdyz":
        a, b = _prirustek(e.a[1], ja, op, telo), _prirustek(e.a[2], ja, op, telo)
        return None if a is None or b is None else kdyz(e.a[0], a, b)
    if e.op == "def" and e.a[0].rozsah is telo: return _prirustek(e.a[0].vyraz, ja, op, telo)
    if e.op == op and e.t in V.CISLA:
        if e.a[0] is ja: return e.a[1]
        if e.a[1] is ja: return e.a[0]
        if op == "+":
            d = _prirustek(e.a[0], ja, op, telo) if e.a[0].op in ("+", "-", "def") else None
            if d is not None: return bin_("+", d, e.a[1], e.t)
    if op == "+" and e.op == "-" and e.t in V.CISLA:
        d = _prirustek(e.a[0], ja, op, telo)
        if d is not None: return bin_("-", d, e.a[1], e.t) if d is not neutral else E("neg", (e.a[1],), e.t)
    return None
