"""Zpětné čtení: hotový český text specifikace se přečte zpátky a spočítá.

Model se porovnává se starým kódem, ale člověk (a po něm AI) čte český text.
Tahle čtečka ho čte stejně jako on, bez modelu: rozumí jen tomu, co je opravdu
napsané, a nic nesdílí s programem, který text píše (zapis.py). Když text říká
něco jiného než kód, extrakce skončí chybou a nic se nezapíše.

Co čtečka přečíst neumí, to řekne; nehádá.
"""
from __future__ import annotations

import calendar
import datetime
import decimal
import re
from decimal import Decimal

CTX = decimal.Context(prec=80, rounding=decimal.ROUND_HALF_EVEN, Emax=999999, Emin=-999999)
MALO = Decimal(10) ** -40
KROKU = 400_000


class Neprectu(Exception):
    """Čtečka větu nezná."""


class Dlouhe(Neprectu):
    """Výpočet podle textu trvá na tomhle vstupu moc dlouho."""


class Odmitnout(Exception):
    """Podle textu se vstup odmítne (nebo výpočet skončí chybou)."""


class KonecRady(Exception):
    """Rok je za posledním členem výsledné řady."""


# -- text na výrazy ------------------------------------------------------------------------

_TOKEN = re.compile(r"\s*(?:(?P<text>„[^“]*“)|(?P<zlomek>\d+/\d+)(?![\w,])|(?P<cislo>\d{1,3}(?: \d{3})+(?:,\d+)?(?!\d)|\d+(?:,\d+)?)"
                    r"|(?P<slovo>[^\W\d]\w*)|(?P<znak>[…·/+−\-()\[\]{};:,.^<≤>≥=≠]))")
VZTAHY = {"<", "≤", ">", "≥", "=", "≠"}
SPOJKY = {"a", "nebo", "pak", "jinak", "pro", "z", "platí", "kde", "doplněná", "sestupně", "vzestupně"}
FUNKCE = {("menší", "z"): "min", ("větší", "z"): "max", ("absolutní", "hodnota"): "abs", ("znaménko",): "sgn", ("exp",): "exp", ("ln",): "ln",
          ("odmocnina",): "sqrt", ("velkými", "písmeny"): "velka", ("malými", "písmeny"): "mala", ("bez", "krajních", "mezer"): "orez", ("délka",): "delka",
          ("část", "textu"): "vyrez", ("pořadové", "číslo", "dne"): "cisloDne", ("počet", "dní", "v", "měsíci"): "dniVMesici", ("rok", "dne"): "rokDne", ("měsíc", "dne"): "mesicDne", ("den", "dne"): "denDne", ("začíná", "na"): "zacina",
          ("končí", "na"): "konci", ("obsahuje",): "obsahuje", ("samé", "číslice"): "jenCislice", ("celá", "část"): "cela", ("součet",): "soucet", ("největší", "hodnota"): "nejvetsi",
          ("nejmenší", "hodnota"): "nejmensi", ("číslo",): "naCislo", ("zapsané", "celé", "číslo"): "jeCeleCislo", ("pozice", "v", "textu"): "poziceTextu", ("kód", "znaku"): "kodZnaku", ("za", "sebou"): "spojeni"}
SMERY = {"polovina k sudé číslici": decimal.ROUND_HALF_EVEN, "polovina směrem od nuly": decimal.ROUND_HALF_UP, "useknutím k nule": decimal.ROUND_DOWN,
         "dolů": decimal.ROUND_FLOOR, "nahoru": decimal.ROUND_CEILING}


def cislo(t: str):
    t = t.replace(" ", "").replace("\u00a0", "").replace(",", ".").replace("−", "-")
    return Decimal(t) if "." in t else int(t)


def _zaokrouhleni(t: str) -> tuple[int, str]:
    """„na 2 desetinná místa“, „na celé číslo“ → počet míst."""
    if t == "na celé číslo": return 0
    m = re.fullmatch(r"na (\d+) desetinn(?:é místo|á místa|ých míst)", t)
    if not m: raise Neprectu(t)
    return int(m[1])


def _smer(t: str) -> str:
    if t not in SMERY: raise Neprectu(t)
    return SMERY[t]


class Veta:
    """Rozbor jednoho výrazu. Strom jsou n-tice (druh, …)."""

    def __init__(self, text: str):
        self.text, self.tok, self.i = text, [], 0
        poz = 0
        while text[poz:].strip():
            m = _TOKEN.match(text, poz)
            if not m: raise Neprectu(text)
            druh = m.lastgroup
            self.tok.append((druh, "−" if m[druh] == "-" else m[druh], m.start(druh), m.end(druh)))
            poz = m.end()

    def cely(self):
        ven = self.vyraz()
        if self.i < len(self.tok): raise self._nevim()
        return ven

    def _nevim(self) -> Neprectu:
        """Chyba i s místem, u kterého čtení skončilo."""
        t = self.dalsi()[1]
        return Neprectu(f"{self.text}“ (zastavila se u „{t}" if t else f"{self.text}“ (čekala pokračování za koncem")

    # pomocné
    def je(self, *slova) -> bool:
        return [t[1] for t in self.tok[self.i:self.i + len(slova)]] == list(slova) and all(t[0] != "text" for t in self.tok[self.i:self.i + len(slova)])

    def ber(self, *slova) -> bool:
        if not self.je(*slova): return False
        self.i += len(slova)
        return True

    def chci(self, *slova):
        if not self.ber(*slova): raise self._nevim()

    def dalsi(self): return self.tok[self.i] if self.i < len(self.tok) else (None, None, -1, -1)

    def slovo(self) -> str:
        t = self.dalsi()
        if t[0] != "slovo": raise self._nevim()
        self.i += 1
        return t[1]

    # od nejslabší vazby
    def vyraz(self):
        if self.ber("když"):
            c = self.spojky()
            self.chci(",", "pak")
            a = self.vztah()
            self.chci(",", "jinak")
            return ("kdyz", c, a, self.vztah())
        for slova, druh in ((("součet", "přes"), "soucet"), (("největší", "hodnota", "přes"), "nejvetsi"), (("nejmenší", "hodnota", "přes"), "nejmensi")):
            if self.ber(*slova):
                k = self.kroky()
                self.chci(":")
                return ("fce", druh, [("mapa", k, self.soucet())])
        if self.ber("řada", "délky"):
            n = self.soucet()
            self.chci("ze", "samých")
            return ("rada_ze", n, self.vyraz())
        if self.ber("celá", "čísla", "od"):
            od = self.vyraz()
            self.chci(",", "počet")
            return ("rozsah", od, self.vyraz())
        if self.ber("údaje", "řádku"):
            r = self.atom()
            self.chci("oddělené")
            return ("rozdel", r, self.vyraz())
        ven = self.spojky()
        if self.ber(",", "kde", "na", "místě"):
            i = self.vyraz()
            self.chci("je")
            return ("nastav", ven, i, self.vyraz())
        if self.ber("doplněná", "o"): return ("pripoj", ven, self.vyraz())
        if self.ber("s", "náhradou"):
            co = self.atom()
            self.chci("za")
            return ("fce", "nahrad", [ven, co, self.atom()])
        if self.ber("doplněný", "zleva", "znakem"):
            cim = self.atom()
            self.chci("na", "délku")
            return ("fce", "doplnZleva", [ven, self.atom(), cim])
        return ven

    def kroky(self):
        """„i = 1 … n“ nebo „r z Řada“."""
        jm = self.slovo()
        if self.ber("="):
            od = self.soucet()
            self.chci("…")
            return (jm, od, self.soucet())
        self.chci("z")
        return (jm, self.soucet())

    def spojky(self):
        casti = [self.vztah()]
        spojka = None
        while self.dalsi()[0] == "slovo" and self.dalsi()[1] in ("a", "nebo"):
            if spojka not in (None, self.dalsi()[1]): raise Neprectu(f"nejednoznačné „a“ a „nebo“ vedle sebe: {self.text}")
            spojka = self.slovo()
            casti.append(self.vztah())
        return casti[0] if spojka is None else (spojka, casti)

    def vztah(self):
        if self.ber("neplatí", "("):
            c = self.vyraz()
            self.chci(")")
            return ("ne", c)
        if self.ber("neplatí"): return ("ne", self.soucet())
        if self.je("ne") and self.i + 1 < len(self.tok) and (self.tok[self.i + 1][0] == "slovo" and self.tok[self.i + 1][1] not in SPOJKY or self.tok[self.i + 1][1] == "("):
            self.i += 1
            return ("ne", self.soucet())
        for slova, jak in ((("pro", "některé"), "nektery"), (("pro", "některý", "záznam"), "nektery")):
            if self.ber(*slova):
                k = self.kroky()
                self.chci("platí", ":")
                return ("nektery", k, self.spojky())
        if self.ber("zdroj", "dat"):
            x = self.soucet()
            self.chci("nemá", "záznam")
            return ("selhala", x)
        a = self.soucet()
        if self.dalsi()[1] in VZTAHY and self.dalsi()[0] == "znak":
            self.i += 1
            return ("vztah", self.tok[self.i - 1][1], a, self.soucet())
        if self.ber("obsahuje", "klíč"): return ("maKlic", a, self.soucet())
        if self.ber("nemá", "klíč"): return ("ne", ("maKlic", a, self.soucet()))
        return a

    def soucet(self):
        a = self.opis() or (("minus", self.soucin()) if self.ber("−") else self.soucin())
        while self.dalsi()[1] in ("+", "−") and self.dalsi()[0] == "znak":
            self.i += 1
            a = (self.tok[self.i - 1][1], a, self.opis() or self.soucin())
        return a

    def opis(self):
        """„počet záznamů X“, „první z klíčů X“, „řádky souboru X“…, jinak None."""
        for slova, druh in ((("první", "ze", "záznamů"), "prvni"), (("první", "záznam"), "prvniDvojice"), (("první", "z"), "prvni"), (("poslední", "záznam"), "posledniDvojice"),
                            (("poslední", "ze", "záznamů"), "posledni"), (("poslední", "z"), "posledni"), (("počet", "řádků", "souboru"), "pocetRadku"), (("počet", "záznamů"), "delka"), (("klíčů",), "klice"), (("hodnot",), "hodnoty")):
            if self.ber(*slova):
                if druh == "pocetRadku": return ("fce", "delka", [("soubor", self.jmeno_souboru())])
                return ("fce", druh, [self.opis() or self.atom()])
        if self.ber("znaky", "textu"): return ("fce", "znaky", [self.atom()])
        if self.je("údaje", "řádku"):
            zac = self.i
            self.i += 2
            r = self.atom()
            if self.ber("oddělené") and self.dalsi()[0] == "text": return ("rozdel", r, self.atom())
            self.i = zac
        if self.ber("řádky", "souboru"): return ("soubor", self.jmeno_souboru())
        if self.ber("údaj", "č", "."):
            i = self.atom()
            self.chci("(", "od", "nuly", ")", "řádku")
            r = self.atom()
            self.chci("děleného")
            return ("prvek", ("rozdel", r, self.atom()), i)
        for s in ("klíč", "hodnota"):
            if self.je(s, "("):
                self.i += 1
                return ("clen", self.atom(), "Key" if s == "klíč" else "Value")
        return None

    def jmeno_souboru(self) -> str:
        """Jméno souboru je napsané bez uvozovek: všechno až do mezery."""
        zac = self.dalsi()[2]
        m = re.compile(r"[^\s;\])]+").match(self.text, zac) if zac >= 0 else None
        if not m: raise self._nevim()
        while self.i < len(self.tok) and self.tok[self.i][2] < m.end(): self.i += 1
        return m[0]

    def soucin(self):
        a = self.mocnina()
        while self.dalsi()[1] in ("·", "/") and self.dalsi()[0] == "znak":
            self.i += 1
            a = (self.tok[self.i - 1][1], a, self.mocnina())
        return a

    def mocnina(self):
        a = self.atom()
        return ("^", a, self.atom()) if self.ber("^") else a

    def atom(self):
        a = self.zaklad()
        while True:
            t, pred = self.dalsi(), self.tok[self.i - 1]
            if t[1] == "[" and t[0] == "znak" and t[2] == pred[3]:
                self.i += 1
                a = ("prvek", a, self.vyraz())
                self.chci("]")
            elif t[1] == "." and t[0] == "znak" and t[2] == pred[3] and self.i + 1 < len(self.tok) and self.tok[self.i + 1][0] == "slovo" and self.tok[self.i + 1][2] == t[3]:
                self.i += 1
                a = ("clen", a, self.slovo())
            else: return a

    def seznam(self, konec: str) -> list:
        ven = []
        if self.ber(konec): return ven
        while True:
            ven.append(self.vyraz())
            if self.ber(konec): return ven
            self.chci(";")

    def zaklad(self):
        druh, t, _, _ = self.dalsi()
        if druh == "text": self.i += 1; return ("konst", t[1:-1])
        if druh == "cislo": self.i += 1; return ("konst", cislo(t))
        if druh == "zlomek":
            self.i += 1
            a, b = t.split("/")
            return ("/", ("konst", int(a)), ("konst", int(b)))
        if self.ber("("):
            a = self.vyraz()
            if self.ber(")"): return a
            polozky = [a]
            while self.ber(";"): polozky.append(self.vyraz())
            self.chci(")")
            if not all(p[0] == "vztah" and p[1] == "=" and p[2][0] == "jmeno" for p in polozky): return ("ntice", polozky)
            return ("zaznam", {p[2][1]: p[3] for p in polozky})
        if self.ber("["): return self.hranata()
        if self.ber("{"):
            ven = []
            while not self.ber("}"):
                k = self.vyraz()
                self.chci(":")
                ven.append((k, self.vyraz()))
                if not self.je("}"): self.chci(";")
            return ("slovnik", ven)
        if druh != "slovo": raise self._nevim()
        for s in ("klíč", "hodnota"):
            if self.je(s, "("):
                self.i += 1
                return ("clen", self.atom(), "Key" if s == "klíč" else "Value")
        if self.ber("zbytek", "("):
            a = self.vyraz()
            self.chci(":")
            b = self.vyraz()
            self.chci(")")
            return ("zbytek", a, b)
        if self.ber("zaokrouhleno", "("):
            a = self.vyraz()
            self.chci(";")
            zac = self.dalsi()[2]
            while not self.je(")"):
                if self.i >= len(self.tok): raise self._nevim()
                self.i += 1
            mist, smer = self.text[zac:self.dalsi()[2]].split("; ")
            self.chci(")")
            return ("zaokr", a, _zaokrouhleni(mist), _smer(smer))
        if self.ber("datum", "("):
            d = self.soucet()
            self.chci(".")
            m = self.soucet()
            self.chci(".")
            r = self.soucet()
            self.chci(")")
            return ("fce", "cisloDne", [r, m, d])
        for slova, jm in FUNKCE.items():
            if self.ber(*slova, "("): return ("fce", jm, self.seznam(")"))
        if self.ber("ano"): return ("konst", True)
        if self.ber("ne"): return ("konst", False)
        if self.ber("nic"): return ("konst", None)
        jm = self.slovo()
        t = self.dalsi()
        if t[1] == "(" and t[2] == self.tok[self.i - 1][3]:
            self.i += 1
            return ("volani", jm, self.seznam(")"))
        return ("jmeno", jm)

    def hranata(self):
        if self.ber("záznamy"):
            jm = self.slovo()
            self.chci("z")
            r = self.opis() or self.atom()
            if self.ber(",", "seřazené", "podle"):
                klice = []
                while True:
                    k = self.soucet()
                    klice.append((k, self.je("sestupně")))
                    if not self.ber("sestupně"): self.chci("vzestupně")
                    if self.ber("]"): return ("serad", (jm, r), klice)
                    self.chci(",", "pak", "podle")
            self.chci(",", "pro", "které")
            c = self.spojky()
            self.chci("]")
            return ("vyber", (jm, r), c)
        if self.ber("]"): return ("rada", [])
        a = self.vyraz()
        if self.ber("pro", "každé"): ven = ("mapa", self.kroky(), a)
        elif self.ber("bez", "prvních"): ven = ("bez", a, self.mocnina())
        elif self.ber("jen", "prvních"): ven = ("jen", a, self.mocnina())
        elif self.ber("v", "kroku"):
            jm = self.slovo()
            self.chci("=")
            ven = ("vkroku", a, jm, self.vyraz())
        elif self.ber("]"): return ("rada", [a])
        else:
            self.chci(";")
            return ("rada", [a, *self.seznam("]")])
        self.chci("]")
        return ven


_sber: list | None = None          # sem se při čtení textu ukládají všechny výrazy, aby šlo projít, která čísla v něm jsou


def _vyraz(t: str):
    e = Veta(t.strip()).cely()
    if _sber is not None: _sber.append((t.strip(), e))
    return e


# -- řádky postupu --------------------------------------------------------------------------

class Hodnota:
    """Pravá strana rovnice: větve [(výraz, podmínka)] a případné zaokrouhlení výsledku."""
    def __init__(self, vetve, zaokr): self.vetve, self.zaokr = vetve, zaokr


class Smycka:
    def __init__(self, jmeno, od, do, pres=None):
        self.jmeno, self.od, self.do, self.pres = jmeno, od, do, pres
        self.dokud = self.zastav = self.konec = None
        self.telo: Blok | None = None


class Blok:
    """Co je na jedné úrovni postupu pojmenované."""
    def __init__(self):
        self.hodnoty: dict[str, Hodnota] = {}
        self.zacatky: dict[str, list] = {}            # jméno → [(index, hodnota)]
        self.rady: dict[str, tuple] = {}              # jméno → (počáteční řada, zapisuje se postupně?)
        self.kroky: dict[str, tuple] = {}             # jméno → (smyčka, index, hodnota) nebo (smyčka, None, přírůstek)
        self.soucty: dict[str, tuple] = {}            # jméno → (začátek, + nebo ·, smyčka nebo None, výraz)
        self.smycky: list[Smycka] = []
        self.konce: dict[str, Smycka] = {}

    def zna(self, jm) -> bool: return any(jm in d for d in (self.hodnoty, self.zacatky, self.rady, self.kroky, self.soucty, self.konce))


_DOVETEK = re.compile(r"^(.*?),\s+zaokrouhleno (na .+?), (.+)$")
_VETEV = re.compile(r"^(.*?)\s{3,}(?:když (.+)|(jinak))$")
_JMENO = r"[^\W\d]\w*"


def _odsazeni(r: str) -> int: return len(r) - len(r.lstrip(" "))


class Postup:
    """Přečte blok řádků (Postup nebo pomocnou funkci)."""

    def __init__(self, radky: list[str]):
        self.radky, self.i = [r.rstrip() for r in radky if r.strip()], 0
        self.vysledky: dict[str, tuple] = {}
        self.blok = self.cti(0)
        if self.i < len(self.radky): raise Neprectu(self.radky[self.i].strip())

    def cti(self, od: int) -> Blok:
        b = Blok()
        while self.i < len(self.radky) and _odsazeni(self.radky[self.i]) == od:
            r = self.radky[self.i].strip()
            self.i += 1
            m = re.fullmatch(rf"Pro každé ({_JMENO}) (?:= (.+) … (.+)|z (.+)):", r)
            if m:
                q = Smycka(m[1], m[2] and _vyraz(m[2]), m[3] and _vyraz(m[3]), m[4] and _vyraz(m[4]))
                self._telo(b, q, od)
                continue
            m = re.fullmatch(rf"Postupně pro ({_JMENO}) = (.+?), (.+?), …(?:, dokud na začátku kroku platí (.+))?:", r)
            if m:
                q = Smycka(m[1], _vyraz(m[2]), None)
                q.dokud = _vyraz(m[4]) if m[4] else ("konst", True)
                while self.i < len(self.radky) and _odsazeni(self.radky[self.i]) == od + 2:
                    p = self.radky[self.i].strip()
                    self.i += 1
                    z = re.fullmatch(r"\(po kroku, ve kterém platí (.+), se skončí\)", p)
                    k = re.fullmatch(rf"({_JMENO}) je první {q.jmeno}, pro které už se krok nedělá", p)
                    if z: q.zastav = _vyraz(z[1])
                    elif k: b.konce[k[1]] = q
                    else: raise Neprectu(p)
                self._telo(b, q, od)
                continue
            self.radek(b, r, od)
        return b

    def _telo(self, b: Blok, q: Smycka, od: int):
        if self.i >= len(self.radky) or _odsazeni(self.radky[self.i]) != od + 4: q.telo = Blok()
        else: q.telo = self.cti(od + 4)
        b.smycky.append(q)
        # co se v těle píše s indexem nebo přičítá, patří o úroveň výš
        for jm, (_, i, h) in list(q.telo.kroky.items()):
            if _ is None:
                if jm in b.kroky: raise Neprectu(f"{jm} se počítá ve dvou smyčkách")
                b.kroky[jm] = (q, i, h)
                del q.telo.kroky[jm]

    def radek(self, b: Blok, r: str, od: int):
        m = re.fullmatch(rf"({_JMENO}): (?:přičte|vynásobí) se (.+)", r)
        if m: b.kroky[m[1]] = (None, None, Hodnota([(_vyraz(m[2]), None)], None)); return
        m = re.fullmatch(rf"({_JMENO}) = (?:(.+) [+·] )?(součet|součin) těchto (?:přírůstků|činitelů) přes všechna {_JMENO}", r)
        if m: b.soucty[m[1]] = (m[2] and _vyraz(m[2]), "+" if m[3] == "součet" else "·", None, None); return
        m = re.fullmatch(rf"({_JMENO}) = (?:(.+) [+·] )?(součet|součin) přes ({_JMENO}) (?:= (.+?) … (.+?)|z (.+?)) z \( (.+) \)", r)
        if m:
            q = Smycka(m[4], m[5] and _vyraz(m[5]), m[6] and _vyraz(m[6]), m[7] and _vyraz(m[7]))
            b.soucty[m[1]] = (m[2] and _vyraz(m[2]), "+" if m[3] == "součet" else "·", q, _vyraz(m[8]))
            return
        m = re.fullmatch(rf"({_JMENO}) je na začátku (.+); (co se níže nezapíše, zůstane|zapisuje se postupně a čtou se už zapsané hodnoty|další hodnoty se přidávají na konec)", r)
        if m:
            z = re.fullmatch(r"řada délky (.+), samé (.+)", m[2])
            b.rady[m[1]] = (("rada_ze", _vyraz(z[1]), _vyraz(z[2])) if z else _vyraz(m[2]), {"z": "postupně", "d": "přidává"}.get(m[3][0]))
            return
        m = re.fullmatch(rf"({_JMENO}) v roce rok = člen číslo (.+) \(počítáno od 0\) řady: (.+)", r)
        if m: self.vysledky[m[1]] = ("rada", _vyraz(m[2]), _vyraz(m[3])); return
        m = re.fullmatch(rf"({_JMENO}) v roce rok = (.+)", r)
        if m: self.vysledky[m[1]] = ("rok", _vyraz(m[2])); return
        m = re.fullmatch(rf"({_JMENO})(?:\[(.+?)\])? = (.+)", r)
        if not m: raise Neprectu(r)
        predpona = od + len(r) - len(m[3])
        zacatek = od == 0 or self._zacatek(m[1], od)
        h = self._hodnota(m[3], predpona, od)
        if m[2] is None:
            if b.zna(m[1]): raise Neprectu(f"{m[1]} má dvě různé hodnoty")
            b.hodnoty[m[1]] = h
        elif zacatek: b.zacatky.setdefault(m[1], []).append((_vyraz(m[2]), h))
        else: b.kroky[m[1]] = (None, _vyraz(m[2]), h)

    def _zacatek(self, jm: str, od: int) -> bool:
        """Uvnitř smyčky: patří „jm[…] = …“ k ní, nebo je to začátek posloupnosti pro smyčku vnořenou?"""
        for r in self.radky[self.i:]:
            if _odsazeni(r) < od: return False
            if _odsazeni(r) > od and re.match(rf"\s*{re.escape(jm)}(\[(?:[^\[\]]|\[[^\]]*\])*\] = |: )", r): return True
        return False

    def _hodnota(self, t: str, predpona: int, od: int) -> Hodnota:
        zaokr = None
        m = _DOVETEK.match(t)
        if m and not _VETEV.match(t): t, zaokr = m[1], (_zaokrouhleni(m[2]), _smer(m[3]))
        m = _VETEV.match(t)
        if not m: return Hodnota([(_vyraz(t), None)], zaokr)
        vetve = [(_vyraz(m[1]), _vyraz(m[2]))]
        while True:
            if self.i >= len(self.radky) or _odsazeni(self.radky[self.i]) <= od: raise Neprectu(f"{t} (chybí poslední větev „jinak“)")
            m = _VETEV.match(self.radky[self.i].strip())
            self.i += 1
            if not m: raise Neprectu(self.radky[self.i - 1].strip())
            vetve.append((_vyraz(m[1]), None if m[3] else _vyraz(m[2])))
            if m[3]: break
        if self.i < len(self.radky) and (m := re.fullmatch(rf" {{{od + 2}}}výsledek větví zaokrouhleno (na .+?), (.+)", self.radky[self.i])):
            zaokr = _zaokrouhleni(m[1]), _smer(m[2])
            self.i += 1
        return Hodnota(vetve, zaokr)


# -- výpočet ------------------------------------------------------------------------------------

def _ciselne(x) -> bool: return isinstance(x, (int, Decimal)) and not isinstance(x, bool)


def _rovno(a, b) -> bool:
    if type(a) is int and type(b) is int: return a == b
    if _ciselne(a) and _ciselne(b): return a == b if isinstance(a, int) and isinstance(b, int) else CTX.subtract(Decimal(a), Decimal(b)).copy_abs() < MALO
    return a == b


def _mensi(a, b) -> bool: return not _rovno(a, b) and a < b


def _uklid(x: Decimal):
    """Hodnota na dosah celého čísla je celé číslo (80 míst stačí s velkou rezervou)."""
    c = x.to_integral_value(decimal.ROUND_HALF_EVEN, CTX)
    return int(c) if CTX.subtract(x, c).copy_abs() < MALO else x


# co pokládá za mezeru Trim v .NET (Python by ubral i řídicí znaky 28 až 31)
MEZERY = "".join(c for c in map(chr, range(0x3001)) if c.isspace() and not 28 <= ord(c) <= 31)


def _velikost(t: str, jak) -> str:
    """Velká a malá písmena jako ToUpperInvariant: znak po znaku, co by se rozpadlo na víc písmen (ß, ﬁ), zůstane."""
    return "".join(c if c == "ı" or len(jak(c)) != 1 else jak(c) for c in t)


class Misto:
    """Úroveň výpočtu: blok, hodnoty parametrů a krok smyčky."""
    def __init__(self, blok: Blok, rodic, parametry: dict):
        self.blok, self.rodic, self.parametry = blok, rodic, parametry
        self.pamet: dict = {}
        self.kroky: dict = {}


class Pocitac:
    def __init__(self, spec: "Text", vstup: dict):
        self.spec, self.vstup = spec, vstup
        self.koren = Misto(spec.postup.blok, None, vstup)

    def krok(self, m: Misto, q: Smycka, i, prvek=None) -> Misto:
        klic = (id(q), i)
        if klic not in m.kroky:
            self.spec.kroku += 1
            if self.spec.kroku > KROKU: raise Dlouhe("moc dlouhý výpočet")
            m.kroky[klic] = Misto(q.telo or Blok(), m, {q.jmeno: i if q.pres is None else prvek})
        return m.kroky[klic]

    def meze(self, m: Misto, q: Smycka, od: int = 0):
        """Kroky smyčky od daného pořadí; u „dokud“ se neví dopředu, kolik jich bude. Co už se zjistilo, se nepočítá znovu."""
        stav = m.pamet.setdefault((id(q), "kroky"), {"kroky": [], "konec": False})
        while True:
            if od < len(stav["kroky"]):
                yield stav["kroky"][od]
                od += 1
            elif stav["konec"] or not self.dalsi_krok(m, q, stav): return

    def dalsi_krok(self, m: Misto, q: Smycka, stav: dict) -> bool:
        kroky, i = stav["kroky"], len(stav["kroky"])
        if q.pres is not None:
            for j, x in enumerate(self.h(q.pres, m)):
                if j >= i: kroky.append((j, self.krok(m, q, j, x)))
            stav["konec"] = True
            return len(kroky) > i
        dal = True
        if i and q.zastav is not None and self.h(q.zastav, kroky[-1][1]): dal = False
        i = self.cele(self.h(q.od, m)) + i
        if dal and q.do is not None and i > self.cele(self.h(q.do, m)): dal = False
        k = self.krok(m, q, i) if dal else None
        if dal and q.dokud is not None and not self.h(q.dokud, k): dal = False
        if dal: kroky.append((i, k))
        else: stav["konec"] = True
        return dal

    @staticmethod
    def cele(x) -> int:
        if isinstance(x, Decimal): x = _uklid(x)
        if not isinstance(x, int): raise Neprectu("index není celé číslo")
        return x

    def hodnota(self, h: Hodnota, m: Misto):
        for i, (e, c) in enumerate(h.vetve):
            if c is None or self.h(c, m):
                if self.spec.stopa is not None and len(h.vetve) > 1: self.spec.stopa.add((id(h), i))
                x = self.h(e, m)
                return self.zaokr(x, *h.zaokr) if h.zaokr else x
        raise Neprectu("žádná větev neplatí")

    def zaokr(self, x, mist, smer):
        x = CTX.scaleb(Decimal(x), mist)
        if self.spec.sledovat is not None: x = self._na_hrane(x, smer)
        blizko = _uklid(CTX.multiply(x, 2))    # půlka i celé číslo musí být přesně, ne o 1e-70 vedle
        if isinstance(blizko, int): x = CTX.divide(Decimal(blizko), 2)
        return _uklid(CTX.scaleb(x.to_integral_value(smer, CTX), -mist))

    # čísla starého programu mají konečnou přesnost: kde je hodnota na hraně, mohl se rozhodnout jinak ------------

    def _jinak(self, druh, presne: bool) -> bool:
        """Zapíše rozhodnutí na hraně a řekne, jestli se má (při hledání vysvětlení rozdílu) otočit."""
        s = self.spec.sledovat
        s.hrany.append((druh, presne))
        return len(s.hrany) - 1 in s.otocit

    def _na_hrane(self, x, smer):
        """x, nebo (když se má rozhodnutí otočit) hodnota kousek za hranou, u které leží."""
        pul = smer in (decimal.ROUND_HALF_EVEN, decimal.ROUND_HALF_UP)
        y = CTX.multiply(x, 2) if pul else x
        c = y.to_integral_value(decimal.ROUND_HALF_EVEN, CTX)
        d = CTX.subtract(y, c)
        if pul and int(c) % 2 == 0 or d.copy_abs() > self.spec.sledovat.eps * (1 + y.copy_abs()): return x
        if not self._jinak(("zaokrouhlení", smer), d.copy_abs() < MALO): return x
        hrana = CTX.divide(c, 2) if pul else c
        if d.copy_abs() >= MALO: nahoru = d < 0
        elif pul: nahoru = hrana.to_integral_value(smer, CTX) < hrana
        else: nahoru = smer == decimal.ROUND_CEILING or smer == decimal.ROUND_DOWN and hrana < 0
        return CTX.add(hrana, Decimal("0.25") if nahoru else Decimal("-0.25"))

    # hledání jména ------------------------------------------------------------------------

    def jmeno(self, jm: str, m: Misto):
        p = m
        while p is not None:
            if jm in p.parametry: return p.parametry[jm]
            if p.blok.zna(jm): return self.cela_hodnota(jm, p)
            p = p.rodic
        if jm in self.spec.tabulky: return self.spec.tabulky[jm]
        if jm in self.spec.data: return self.spec.data[jm]()
        if jm in self.spec.vysledne: return self.spec.vysledne[jm](self)
        raise Neprectu(f"značka {jm} není nikde zavedená")

    def cela_hodnota(self, jm: str, p: Misto):
        klic = (jm, None)
        if klic in p.pamet:
            if p.pamet[klic] is Neprectu: raise Neprectu(f"{jm} závisí samo na sobě")
            return p.pamet[klic]
        b = p.blok
        if jm in b.rady and b.rady[jm][1] == "postupně": return self.postupna(jm, p)
        p.pamet[klic] = Neprectu
        try:
            if jm in b.hodnoty: ven = self.hodnota(b.hodnoty[jm], p)
            elif jm in b.konce:
                q, ven = b.konce[jm], None
                ven = self.cele(self.h(q.od, p))
                for i, _ in self.meze(p, q): ven = i + 1
            elif jm in b.soucty: ven = self.soucet(jm, p)
            elif jm in b.kroky and b.kroky[jm][1] is not None: ven = self.rada(jm, p)
            else: raise Neprectu(f"{jm} bez indexu nemá hodnotu")
        except BaseException:
            del p.pamet[klic]
            raise
        p.pamet[klic] = ven
        return ven

    def soucet(self, jm: str, p: Misto):
        zac, op, q, clen = p.blok.soucty[jm]
        ven = self.h(zac, p) if zac is not None else 0 if op == "+" else 1
        if q is None:
            if jm not in p.blok.kroky: raise Neprectu(f"{jm}: chybí, co se sčítá")
            q, _, h = p.blok.kroky[jm]
            for _, k in self.meze(p, q): ven = self.pocty(op, ven, self.hodnota(h, k))
        else:
            for _, k in self.meze(p, q): ven = self.pocty(op, ven, self.h(clen, k))
        return ven

    def rada(self, jm: str, p: Misto) -> list:
        """Řada zapsaná po prvcích ve smyčce."""
        q, index, h = p.blok.kroky[jm]
        ven = list(self.h(p.blok.rady[jm][0], p)) if jm in p.blok.rady else []
        for kde, x in p.blok.zacatky.get(jm, ()):
            if self.cele(self.h(kde, p)) != len(ven): raise Neprectu(f"{jm}: prvky nejdou po řadě")
            ven.append(self.hodnota(x, p))
        pridava = jm not in p.blok.rady or p.blok.rady[jm][1] == "přidává"
        for _, k in self.meze(p, q):
            i = self.cele(self.h(index, k))
            if pridava:
                if i != len(ven): raise Neprectu(f"{jm}: prvky nejdou po řadě")
                ven.append(self.hodnota(h, k))
            elif 0 <= i < len(ven): ven[i] = self.hodnota(h, k)
            else: raise Odmitnout("index mimo řadu")
        return ven

    def postupna(self, jm: str, p: Misto) -> list:
        """Řada, ze které se čte, i když ještě není celá zapsaná."""
        stav = p.pamet.setdefault((jm, "stav"), {"rada": None, "hotovo": False})
        if stav["rada"] is None:
            q, index, h = p.blok.kroky[jm]
            stav["rada"] = list(self.h(p.blok.rady[jm][0], p))
            for _, k in self.meze(p, q):
                i = self.cele(self.h(index, k))
                x = self.hodnota(h, k)
                if not 0 <= i < len(stav["rada"]): raise Odmitnout("index mimo řadu")
                stav["rada"] = [*stav["rada"][:i], x, *stav["rada"][i + 1:]]
        return stav["rada"]

    def clen(self, jm: str, p: Misto, i: int):
        """jm[i]: člen posloupnosti nebo prvek řady."""
        b = p.blok
        if jm not in b.zacatky:
            if jm in b.kroky and b.kroky[jm][1] is not None and jm not in b.rady:      # prvek řady: jen ten krok, který ho zapsal
                klic = (jm, i)
                if klic not in p.pamet:
                    q, index, h = b.kroky[jm]
                    krok = next((k for _, k in self.meze(p, q) if self.cele(self.h(index, k)) == i), None)
                    if krok is None: raise Odmitnout("index mimo řadu")
                    p.pamet[klic] = self.hodnota(h, krok)
                return p.pamet[klic]
            return self.prvek(self.cela_hodnota(jm, p), i)
        rada = p.pamet.setdefault((jm, "clenove"), {})
        if i in rada: return rada[i]
        for index, h in b.zacatky[jm]:
            k = self.cele(self.h(index, p))
            if k not in rada: rada[k] = self.hodnota(h, p)
        if i in rada: return rada[i]
        if jm not in b.kroky: raise Odmitnout("index mimo řadu")
        q, index, h = b.kroky[jm]
        poradi = p.pamet.setdefault((jm, "poradi"), [0])
        for _, krok in self.meze(p, q, poradi[0]):          # popořadě, ať se nezanořuje do hloubky
            k = self.cele(self.h(index, krok))
            if k not in rada: rada[k] = self.hodnota(h, krok)
            poradi[0] += 1
            if k == i: return rada[i]
        raise Odmitnout("index mimo řadu")

    def prvek(self, r, i):
        if self.spec.stopa is not None and id(r) in self.spec.cisla_tabulek: self.spec.stopa.add((id(r), i if isinstance(r, dict) else self.cele(i)))
        return self._prvek(r, i)

    @staticmethod
    def _prvek(r, i):
        if isinstance(r, dict):
            if i not in r: raise Odmitnout("klíč není v tabulce")
            return r[i]
        if not isinstance(r, list): raise Neprectu("index u hodnoty, která není řada")
        i = Pocitac.cele(i)
        if not 0 <= i < len(r): raise Odmitnout("index mimo řadu")
        return r[i]

    # výrazy -----------------------------------------------------------------------------------

    @staticmethod
    def pocty(op, a, b):
        if not _ciselne(a) or not _ciselne(b): raise Neprectu(f"počítá se s něčím, co není číslo ({a!r} {op} {b!r})")
        if op == "/":
            if _rovno(b, 0): raise Odmitnout("dělení nulou")
            if isinstance(a, int) and isinstance(b, int) and a % b == 0: return a // b
            return CTX.divide(Decimal(a), Decimal(b))
        if isinstance(a, int) and isinstance(b, int): return a + b if op == "+" else a - b if op in "−-" else a * b
        a, b = Decimal(a), Decimal(b)
        return CTX.add(a, b) if op == "+" else CTX.subtract(a, b) if op in "−-" else CTX.multiply(a, b)

    def h(self, e, m: Misto):
        self.spec.prace += 1
        if self.spec.strop is not None and self.spec.prace > self.spec.strop: raise Dlouhe("moc dlouhý výpočet")
        d = e[0]
        if d == "konst":
            if self.spec.stopa is not None: self.spec.stopa.add(id(e))
            return e[1]
        if d == "jmeno": return self.jmeno(e[1], m)
        if d in ("+", "−", "·", "/"): return self.pocty(d, self.h(e[1], m), self.h(e[2], m))
        if d == "minus": return self.pocty("−", 0, self.h(e[1], m))
        if d == "vztah": return self.vztah(e[1], self.h(e[2], m), self.h(e[3], m))
        if d == "a": return all(self.h(x, m) for x in e[1])
        if d == "nebo": return any(self.h(x, m) for x in e[1])
        if d == "ne": return not self.h(e[1], m)
        if d == "kdyz":
            c = bool(self.h(e[1], m))
            if self.spec.stopa is not None: self.spec.stopa.add((id(e), c))
            return self.h(e[2] if c else e[3], m)
        if d == "zaokr": return self.zaokr(self.h(e[1], m), e[2], e[3])
        if d == "zbytek":
            a, b = self.h(e[1], m), self.h(e[2], m)
            if _rovno(b, 0): raise Odmitnout("dělení nulou")
            return self.pocty("−", a, self.pocty("·", b, self.fce("cela", [self.pocty("/", a, b)])))
        if d == "^":
            a, b = self.h(e[1], m), self.h(e[2], m)
            if isinstance(b, Decimal): b = _uklid(b)
            if _rovno(a, 0) and b < 0: raise Odmitnout("dělení nulou")
            if isinstance(a, int) and isinstance(b, int) and b >= 0: return a ** b
            return _uklid(CTX.power(Decimal(a), Decimal(b))) if b != 0 else 1
        if d == "prvek":
            if e[1][0] == "jmeno":                       # člen posloupnosti se hledá i se svým indexem
                p = m
                while p is not None and e[1][1] not in p.parametry:
                    if p.blok.zna(e[1][1]): return self.clen(e[1][1], p, self.cele(self.h(e[2], m)))
                    p = p.rodic
            r = self.h(e[1], m)
            return self.prvek(r, self.h(e[2], m))
        if d == "clen":
            r = self.h(e[1], m)
            if isinstance(r, dict) and e[2] not in r and (n := re.fullmatch(r"Item(\d)", e[2])) and int(n[1]) <= len(r): return list(r.values())[int(n[1]) - 1]
            if not isinstance(r, dict) or e[2] not in r: raise Neprectu(f"údaj {e[2]} v záznamu není" + (f"; má: {', '.join(map(str, list(r)[:20]))}" if isinstance(r, dict) else ", je to číslo, text nebo řada"))
            return r[e[2]]
        if d == "volani": return self.volani(e[1], [self.h(x, m) for x in e[2]])
        if d == "fce":
            x = [self.h(x, m) for x in e[2]]
            if e[1] == "cela" and self.spec.sledovat is not None and isinstance(x[0], Decimal): x = [_uklid(self._na_hrane(x[0], decimal.ROUND_DOWN))]
            return int(x[0].to_integral_value(decimal.ROUND_DOWN)) if e[1] == "cela" and isinstance(x[0], Decimal) else self.fce(e[1], x)
        if d == "maKlic": return self.h(e[2], m) in self.h(e[1], m)
        if d == "selhala":
            try: self.h(e[1], m)
            except Odmitnout: return True
            return False
        if d == "rada": return [self.h(x, m) for x in e[1]]
        if d == "ntice": return tuple(self.h(x, m) for x in e[1])
        if d == "zaznam": return {k: self.h(x, m) for k, x in e[1].items()}
        if d == "slovnik": return {self.h(k, m): self.h(x, m) for k, x in e[1]}
        if d == "rada_ze":
            n = self.cele(self.h(e[1], m))
            if n < 0: raise Odmitnout("záporná délka")
            return [self.h(e[2], m)] * n
        if d == "rozsah":
            od = self.cele(self.h(e[1], m))
            return list(range(od, od + self.cele(self.h(e[2], m))))
        if d == "nastav":
            r, i = list(self.h(e[1], m)), self.cele(self.h(e[2], m))
            if not 0 <= i < len(r): raise Odmitnout("index mimo řadu")
            r[i] = self.h(e[3], m)
            return r
        if d == "pripoj": return self.h(e[1], m) + [self.h(e[2], m)]
        if d == "bez": return self.h(e[1], m)[max(0, self.cele(self.h(e[2], m))):]
        if d == "jen": return self.h(e[1], m)[:max(0, self.cele(self.h(e[2], m)))]
        if d in ("nektery", "mapa", "vyber"): return self.pres(d, e[1], e[2], m)
        if d == "serad":
            ven = list(self.h(e[1][1], m))
            for klic, sestupne in reversed(e[2]): ven.sort(key=lambda x: self.h(klic, Misto(Blok(), m, {e[1][0]: x})), reverse=sestupne)
            return ven
        if d == "vkroku":
            p, k = m, self.cele(self.h(e[3], m))
            while p is not None:
                smycky = [q for q in p.blok.smycky if q.jmeno == e[2]]
                if len(smycky) > 1: smycky = [q for jm, q in p.blok.konce.items() if q in smycky and f"'{jm}'" in repr(e[3])] or smycky       # „v kroku i = konec_i_2 − 1“
                if len(smycky) == 1: return self.h(e[1], self.krok(p, smycky[0], k))
                if smycky: break
                p = p.rodic
            raise Neprectu(f"nejasné, ve které smyčce je krok {e[2]}")
        if d == "soubor": return self.spec.soubor(e[1])
        if d == "rozdel": return self.h(e[1], m).split(self.h(e[2], m))
        raise Neprectu(d)

    def _smycka_kroku(self, m, jm, kroky):
        """Smyčka z postupu, o jejíchž krocích věta mluví: má stejný index a její konec je v mezích věty."""
        p = m
        while p is not None:
            for konec, q in p.blok.konce.items():
                if q.jmeno == jm and f"'{konec}'" in repr(kroky[2]): return p, q
            p = p.rodic
        return None

    def pres(self, d, kroky, e, m: Misto):
        jm = kroky[0]
        if len(kroky) == 3: hodnoty = range(self.cele(self.h(kroky[1], m)), self.cele(self.h(kroky[2], m)) + 1)
        else:
            hodnoty = self.h(kroky[1], m)
            if isinstance(hodnoty, dict): hodnoty = [{"Key": k, "Value": x} for k, x in hodnoty.items()]
        mista = ((x, Misto(Blok(), m, {jm: x})) for x in hodnoty)
        if len(kroky) == 3 and (q := self._smycka_kroku(m, jm, kroky)) is not None:          # „pro některé m = 1 … konec_m − 1 platí“ mluví o hodnotách uvnitř té smyčky
            p, smycka = q
            mista = ((x, self.krok(p, smycka, x)) for x in hodnoty)
        if d == "nektery": return any(self.h(e, p) for _, p in mista)
        if d == "mapa": return [self.h(e, p) for _, p in mista]
        return [x for x, p in mista if self.h(e, p)]

    def vztah(self, op, a, b):
        if self.spec.sledovat is not None and (isinstance(a, Decimal) or isinstance(b, Decimal)) and _ciselne(a) and _ciselne(b):
            d = CTX.subtract(Decimal(a), Decimal(b)).copy_abs()
            if d <= self.spec.sledovat.eps * (1 + Decimal(a).copy_abs()) and self._jinak(("porovnání", op), d < MALO):
                if d < MALO: return {"=": False, "≠": True, "≤": False, "≥": False, "<": True, ">": True}[op]
                return op in "=≤≥"                                      # skoro stejná čísla se programu mohla srovnat na stejná
        if op == "=": return _rovno(a, b)
        if op == "≠": return not _rovno(a, b)
        if not _ciselne(a) or not _ciselne(b): raise Neprectu(f"porovnává se {a!r} a {b!r}")
        if op in "<≥": return _mensi(a, b) == (op == "<")
        return _mensi(b, a) == (op == ">")

    def volani(self, jm, arg):
        if jm in self.spec.data: return self.spec.data[jm](*arg)
        if jm not in self.spec.funkce: raise Neprectu(f"funkce {jm} není popsaná")
        parametry, postup = self.spec.funkce[jm]
        if len(parametry) != len(arg): raise Neprectu(f"funkce {jm} má jiný počet údajů")
        klic = (jm, repr(arg))
        if klic not in self.koren.pamet:
            m = Misto(postup.blok, None, dict(zip(parametry, arg)))
            self.koren.pamet[klic] = self.cela_hodnota(jm, m)
        return self.koren.pamet[klic]

    @staticmethod
    def fce(n, x):
        if n in ("min", "max"): return (x[0] if _mensi(x[0], x[1]) == (n == "min") else x[1]) if not _rovno(*x) else x[0]
        if n == "abs": return abs(x[0]) if isinstance(x[0], int) else x[0].copy_abs()
        if n == "sgn": return 0 if _rovno(x[0], 0) else 1 if x[0] > 0 else -1
        if n == "cela": return x[0] if isinstance(x[0], int) else int(_uklid(x[0]))
        if n == "exp": return CTX.exp(Decimal(x[0]))
        if n == "ln": return CTX.ln(Decimal(x[0]))
        if n == "sqrt": return _uklid(CTX.sqrt(Decimal(x[0])))
        if n == "velka": return _velikost(x[0], str.upper)
        if n == "mala": return _velikost(x[0], str.lower)
        if n == "orez": return x[0].strip(MEZERY)
        if n == "nahrad": return x[0].replace(x[1], x[2])
        if n == "doplnZleva": return x[0].rjust(x[1], x[2])
        if n == "jenCislice": return x[0] != "" and all(z in "0123456789" for z in x[0])
        if n == "jeCeleCislo": return re.fullmatch("[+-]?[0-9]+", x[0].strip("\t\n\v\f\r ")) is not None and abs(2 * int(x[0]) + 1) < 2 ** 32
        if n == "poziceTextu": return x[0].find(x[1])
        if n == "kodZnaku": return ord(x[0])
        if n == "spojeni": return "".join(map(str, x))
        if n == "zacina": return x[0].startswith(x[1])
        if n == "konci": return x[0].endswith(x[1])
        if n == "obsahuje": return x[1] in x[0]
        if n == "delka": return len(x[0])
        if n == "vyrez":
            od, kolik = x[1], x[2] if len(x) > 2 else len(x[0]) - x[1]
            if od < 0 or kolik < 0 or od + kolik > len(x[0]): raise Odmitnout("výřez mimo text")
            return x[0][od:od + kolik]
        if n == "naCislo":
            t = x[0].strip()
            if not re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)", t): raise Odmitnout("text není číslo")
            return cislo(t)
        if n == "cisloDne":
            try: return datetime.date(*x).toordinal()
            except ValueError: raise Odmitnout("neplatné datum") from None
        if n in ("rokDne", "mesicDne", "denDne"):
            try: d = datetime.date.fromordinal(x[0])
            except (ValueError, OverflowError): raise Odmitnout("neplatné datum") from None
            return {"rokDne": d.year, "mesicDne": d.month, "denDne": d.day}[n]
        if n == "dniVMesici":
            try: return calendar.monthrange(*x)[1]
            except (ValueError, IndexError): raise Odmitnout("neplatné datum") from None
        if n == "soucet":
            ven = 0
            for y in x[0]: ven = Pocitac.pocty("+", ven, y)
            return ven
        if n in ("nejvetsi", "nejmensi"):
            if not x[0]: raise Odmitnout("prázdná řada")
            ven = x[0][0]
            for y in x[0][1:]: ven = Pocitac.fce("max" if n == "nejvetsi" else "min", [ven, y])
            return ven
        if n == "znaky": return list(x[0])
        if n in ("klice", "hodnoty"): return list(x[0].keys() if n == "klice" else x[0].values())
        if n in ("prvni", "posledni"): return Pocitac._prvek(x[0], 0 if n == "prvni" else len(x[0]) - 1)
        if n in ("prvniDvojice", "posledniDvojice"):
            if not x[0]: raise Odmitnout("prázdná tabulka")
            k = list(x[0])[0 if n == "prvniDvojice" else -1]
            return {"Key": k, "Value": x[0][k]}
        raise Neprectu(n)


# -- celá specifikace ----------------------------------------------------------------------------

def _oddil(text: str, nadpis: str) -> str:
    m = re.search(rf"^{re.escape(nadpis)}$\n(.*?)(?=^#{{1,{nadpis.count('#', 0, 4)}}} |\Z)", text, re.S | re.M)
    return m[1] if m else ""


def _tabulka(radky: list[str]) -> tuple[list[str], list[list[str]]]:
    bunky = [[b.strip() for b in r.strip().strip("|").split(" | ")] for r in radky if r.startswith("|") and not r.startswith("|---")]
    return bunky[0], bunky[1:]


class Sledovani:
    """Rozhodnutí, u kterých byla hodnota na hraně (půlka, celé číslo, rovnost), a která z nich se mají otočit."""
    def __init__(self, eps, otocit=()): self.eps, self.otocit, self.hrany = eps, frozenset(otocit), []


class Text:
    """Přečtená specifikace. `neprectene` = věty, kterým čtečka nerozumí."""

    def __init__(self, text: str, data: dict | None = None, soubory=None):
        self.data, self._soubory = data or {}, soubory
        self.neprectene: list[str] = []
        self.kroku = self.prace = 0
        self.vysledne: dict = {}
        self.strop: int | None = None                 # kolik výrazů smí jeden výpočet vyhodnotit
        self.sledovat: Sledovani | None = None        # hledá se, jestli rozdíl způsobila jen přesnost čísel
        self.stopa: set | None = None                 # co se z textu při výpočtu použilo
        self.popisy: dict[int, str] = {}               # podmínka → její text
        self.meze: dict[str, list] = {}               # vstup → [nejméně, nejvýše, hodnoty] z tabulky vstupů
        self.nazvy: dict[str, str] = {}               # vstup → název sloupce
        global _sber
        _sber = self.vyrazy = []
        try: self._precti(text)
        finally: _sber = None
        self.cisla_tabulek = {id(t): jm for jm, t in self.tabulky.items()}

    def _precti(self, text: str):
        self.tabulky = self._tabulky(_oddil(text, "### Pevné tabulky v kódu"))
        self.funkce = {}
        for m in re.finditer(r"^`(\w+)\((.*?)\)`.*?\n\n```\n(.*?)\n```$", _oddil(text, "### Pomocné funkce"), re.S | re.M):
            self.funkce[m[1]] = (m[2].split("; ") if m[2] else [], self._zkus(lambda t=m[3]: Postup(t.split("\n")), m[1]))
        blok = re.search(r"^```\n(.*?)\n```$", _oddil(text, "### Postup"), re.S | re.M)
        self.postupy = self._postupy(blok[1].split("\n") if blok else [])
        self.rozsahy = self._rozsahy(_oddil(text, "## Vstupy a jejich rozsahy"))
        self.priklady = self._priklady(_oddil(text, "## Kontrolní příklady"))

    def _zkus(self, f, co):
        try: return f()
        except Neprectu as e:
            self.neprectene.append(str(e) or co)
            return None

    def _postupy(self, radky: list[str]) -> dict:
        """Jméno výpočtu → postup. Když se postupy liší, má každý svůj nadpis „— Jméno —“ a výsledky jsou na konci."""
        casti, ted = {None: []}, None
        for r in radky:
            m = re.fullmatch(rf"— ({_JMENO}) —", r)
            if m: ted = m[1]; casti[ted] = []
            elif not r.strip() and ted is not None: ted = None      # za prázdným řádkem jsou společné výsledky
            else: casti[ted].append(r)
        if len(casti) == 1: return {None: self._zkus(lambda: Postup(casti[None]), "postup")}
        ven = {}
        for jm, t in casti.items():
            if jm is None: continue
            zaver, bere = [], False
            for r in casti[None]:
                m = re.match(rf"({_JMENO})( v roce rok)? = ", r)
                if m: bere = m[1] == jm
                if bere: zaver.append(r)
            ven[jm] = self._zkus(lambda: Postup(t + zaver), jm)
        return ven

    def _tabulky(self, t: str) -> dict:
        ven = {}
        for m in re.finditer(r"^`(\w+)`.*?:\n\n((?:\|.*\n)+)", t, re.M):
            hlava, radky = _tabulka(m[2].splitlines())

            def hodnota(b): return self._konstanta(_vyraz(b))
            try:
                polozky = [(hodnota(r[0]), hodnota(r[1]) if hlava[1:] == ["hodnota"] else {k: hodnota(b) for k, b in zip(hlava[1:], r[1:])}) for r in radky]
            except Neprectu as e: self.neprectene.append(str(e)); continue
            ven[m[1]] = [h for _, h in polozky] if hlava[0] == "index" else dict(polozky)
        return ven

    def _konstanta(self, e):
        """Hodnota v tabulce: číslo, text, případně zlomek nebo seznam; nic, co by se počítalo ze vstupů."""
        if e[0] == "konst": return e[1]
        if e[0] == "minus": return -self._konstanta(e[1])
        if e[0] == "/": return Pocitac.pocty("/", self._konstanta(e[1]), self._konstanta(e[2]))
        if e[0] == "rada": return [self._konstanta(x) for x in e[1]]
        if e[0] == "zaznam": return {k: self._konstanta(x) for k, x in e[1].items()}
        if e[0] == "slovnik": return {self._konstanta(k): self._konstanta(x) for k, x in e[1]}
        raise Neprectu("hodnota v tabulce")

    def _rozsahy(self, t: str) -> list:
        """[(jména výpočtů nebo None, podmínky)]; podmínka je funkce (Pocitac) → smí vstup projít?"""
        ven = []
        casti = re.split(r"^Pro (`.+`):$", t, flags=re.M)
        dvojice = [(None, casti[0])] if len(casti) == 1 else [(re.findall(r"`(\w+)`", casti[i]), casti[i + 1]) for i in range(1, len(casti), 2)]
        for jmena, u in dvojice:
            podminky = []
            _, radky = _tabulka(u.splitlines()) if "|" in u else ([], [])
            for r in radky:
                if len(r) != 3:
                    self.neprectene.append(" | ".join(r))
                    continue
                znacka, popis = r[1].strip("`"), r[2]
                self.nazvy.setdefault(znacka, r[0])
                self.meze.setdefault(znacka, [None, None, None])
                for c in re.split(r"; |, (?=nejméně|nejvýše|ostře|právě|ne |nesmí|jedna z|hodnota, pro)", popis):
                    p = self._zkus(lambda: self._rozsah(znacka, c), c)
                    if p: podminky.append(p); self.popisy[id(p)] = f"{znacka} {c}"
            for m in re.finditer(r"^- (.+)$", u, re.M):
                p = self._zkus(lambda: self._podminka(m[1]), m[1])
                if p: podminky.append(p); self.popisy[id(p)] = m[1]
            ven.append((jmena, podminky))
        return ven

    def _rozsah(self, z: str, c: str):
        if c in ("celé číslo", "ano, nebo ne", "text", "ano", "viz další podmínky", "kód jiné omezení nemá") or c.startswith("číslo, s přesností na 0,01") \
                or c == "s přesností na 0,01" or c.startswith("číslo"): return None
        m = re.fullmatch(r"(nejméně|nejvýše|ostře více než|ostře méně než|právě|ne) (−?[\d ,/]+?)( včetně)?", c)
        if m:
            op = {"nejméně": "≥", "nejvýše": "≤", "ostře více než": ">", "ostře méně než": "<", "právě": "=", "ne": "≠"}[m[1]]
            if (m[1] in ("nejméně", "nejvýše")) != bool(m[3]): raise Neprectu(c)
            hranice = _vyraz(m[2])
            h = self._konstanta(hranice)
            if op in "≥>=": self.meze[z][0] = h
            if op in "≤<=": self.meze[z][1] = h
            return lambda p: p.vztah(op, p.vstup[z], p.h(hranice, p.koren))
        m = re.fullmatch(r"jedna z hodnot ((?:`[^`]*`(?:, )?)+) \((.+)\)", c)
        if m:
            hodnoty, jak = re.findall(r"`([^`]*)`", m[1]), m[2].split(", ")
            self.meze[z][2] = hodnoty
            if not set(jak) <= {"přesná shoda", "na velikosti písmen nezáleží", "krajní mezery se ignorují"}: raise Neprectu(c)

            def sedi(p):
                h = p.vstup[z]
                if "krajní mezery se ignorují" in jak: h = h.strip(MEZERY)
                return h in hodnoty or "na velikosti písmen nezáleží" in jak and _velikost(h, str.upper) in [_velikost(x, str.upper) for x in hodnoty]
            return sedi
        if c == "nesmí být prázdný text": return lambda p: p.vstup[z] != ""
        m = re.fullmatch(r"nesmí být `(.+)`", c)
        if m: return lambda p: p.vstup[z] != m[1]
        m = re.fullmatch(r"hodnota, pro kterou je záznam ve zdroji dat `(\w+)` \(přesná shoda\)", c)
        if m: return lambda p: not p.h(("selhala", ("volani", m[1], [("jmeno", z)])), p.koren)
        raise Neprectu(c)

    @staticmethod
    def _podminka(t: str):
        m = re.fullmatch(r"odmítne se, když (.+)", t)
        if m:
            c = _vyraz(m[1])
            return lambda p: not p.h(c, p.koren)
        m = re.fullmatch(r"musí platit `(.+)`", t)
        if m:
            c = _vyraz(m[1])
            return lambda p: p.h(c, p.koren)
        m = re.fullmatch(r"data `(.+)` nesmí být prázdná", t)
        if m:
            c = _vyraz(m[1])
            return lambda p: len(p.h(c, p.koren)) > 0
        m = re.fullmatch(r"výpočet skončí chybou(?: \(.+?\))?, když (.+)", t)
        if m:
            c = Text._kdy_skonci(m[1])

            def neskonci(p):
                try: return not c(p)
                except Neprectu: return True        # podmínka mluví o hodnotě uvnitř smyčky; na chybu se narazí při výpočtu
            return neskonci
        if t.startswith("výpočet skončí chybou"): return None
        raise Neprectu(t)

    @staticmethod
    def _kdy_skonci(t: str):
        m = re.fullmatch(r"(.+) \(a zároveň (.+)\)", t)
        if m:
            jadro, cesta = Text._kdy_skonci(m[1]), _vyraz(m[2])
            return lambda p: p.h(cesta, p.koren) and jadro(p)
        m = re.fullmatch(r"(.+) je menší než (−?[\d ]+) nebo větší než (−?[\d ]+) \(nevejde se do typu \w+\)", t)
        if m:
            x, od, do = _vyraz(m[1]), cislo(m[2]), cislo(m[3])
            return lambda p: not od <= p.h(x, p.koren) <= do
        m = re.fullmatch(r"index (.+) leží mimo řadu (.+)", t)
        if m:
            i, r = _vyraz(m[1]), _vyraz(m[2])
            return lambda p: not 0 <= p.h(i, p.koren) < len(p.h(r, p.koren))
        c = _vyraz(t)
        return lambda p: p.h(c, p.koren)

    def _priklady(self, t: str) -> dict:
        ven = {}
        for m in re.finditer(r"^Výpočet: `(\w+)`\n\n((?:\|.*\n?)+)", t, re.M):
            _, radky = _tabulka(m[2].splitlines())
            ven[m[1]] = radky
        return ven

    def soubor(self, jmeno: str) -> list[str]:
        if self._soubory is None: raise Neprectu(f"soubor {jmeno}")
        return self._soubory(jmeno)

    # počítání ---------------------------------------------------------------------------------

    def cte(self, jmeno: str) -> bool:
        """Je přečtené všechno, co výpočet potřebuje?"""
        postup = self.postupy.get(jmeno, self.postupy.get(None))
        return not self.neprectene and postup is not None and jmeno in postup.vysledky or not self.neprectene and postup is not None and jmeno in postup.blok.hodnoty

    def spocti(self, jmeno: str, vstup: dict, rok: int | None = None, prvni_rok: int = 0):
        """Číslo nebo řada čísel podle textu; Odmitnout, když vstup neprojde."""
        self.postup = self.postupy.get(jmeno, self.postupy.get(None))
        p = Pocitac(self, vstup)
        for jmena, podminky in self.rozsahy:
            if jmena is None or jmeno in jmena:
                for podm in podminky:
                    if not podm(p): raise Odmitnout("podmínka: " + self.popisy.get(id(podm), "rozsah"))
        if jmeno in self.postup.blok.hodnoty: return p.cela_hodnota(jmeno, p.koren)
        druh, *co = self.postup.vysledky[jmeno]
        if rok is not None:
            try: return self._v_roce(p, druh, co, rok)
            except KonecRady: raise Odmitnout("rok") from None
        ven = []
        while True:
            try: ven.append(self._v_roce(p, druh, co, prvni_rok + len(ven)))
            except KonecRady: return ven

    @staticmethod
    def _v_roce(p, druh, co, rok):
        """Člen výsledné řady. Řada, která je celá zapsaná, má pevnou délku; posloupnost končí tam, kde smyčka."""
        m = Misto(Blok(), p.koren, {"rok": rok})
        if druh == "rok" and co[0][0] != "prvek": raise Neprectu("výsledek v roce")
        rada, index = (co[0][1], co[0][2]) if druh == "rok" else (co[1], co[0])
        i = p.cele(p.h(index, m))
        if rada[0] == "jmeno" and rada[1] in p.koren.blok.zacatky and rada[1] in p.koren.blok.kroky:
            try: return p.clen(rada[1], p.koren, i)
            except Odmitnout as e:
                if str(e) == "index mimo řadu": raise KonecRady() from None
                raise
        try: r = p.h(rada, p.koren)
        except Neprectu as e:
            if "nejdou po řadě" not in str(e) or rada[0] != "jmeno": raise
            try: return p.clen(rada[1], p.koren, i)              # řada zapsaná až od jedničky
            except Odmitnout as e2:
                if str(e2) == "index mimo řadu": raise KonecRady() from None
                raise
        if not 0 <= i < len(r): raise KonecRady()
        return r[i]
