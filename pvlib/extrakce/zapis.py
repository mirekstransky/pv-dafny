"""Z modelu napíše českou specifikaci. Stejný model a stejné popisy = stejný text, znak po znaku."""
from __future__ import annotations

import re
from fractions import Fraction

from . import vyrazy as V
from .vykladac import Smycka
from .vyrazy import CELE, E, NECELE
from .vzorky import _projdi_vse, linearni_atom, nejmene, vynucene_meze

REZIM = {"kSude": "polovina k sudé číslici", "odNuly": "polovina směrem od nuly", "kNule": "useknutím k nule",
         "dolu": "dolů", "nahoru": "nahoru"}
VZTAH = {"<": "<", "<=": "≤", ">": ">", ">=": "≥", "==": "=", "!=": "≠"}
SLOVA = {"vek": "věk", "castka": "částka", "castky": "částky", "castek": "částek", "urok": "úrok", "urokova": "úroková", "mira": "míra",
         "sazba": "sazba", "placeni": "placení", "rocni": "roční", "mesicni": "měsíční", "mesic": "měsíc", "mesicu": "měsíců",
         "pojistna": "pojistná", "pojistne": "pojistné", "pojisteni": "pojištění", "pocatku": "počátku", "pocatek": "počátek",
         "zacatku": "začátku", "zacatek": "začátek", "pocet": "počet", "splatek": "splátek", "splatka": "splátka", "zpusob": "způsob",
         "castecny": "částečný", "vyplata": "výplata", "pujcka": "půjčka", "vyse": "výše", "duchod": "důchod", "duchodu": "důchodu",
         "skupina": "skupina", "rizikova": "riziková", "kurak": "kuřák", "zena": "žena", "muz": "muž", "pohlavi": "pohlaví",
         "zamestnanec": "zaměstnanec", "tum": "TÚM", "storna": "storna", "konec": "konec", "delka": "délka", "mesice": "měsíce",
         "kod": "kód", "clen": "člen", "srazka": "srážka", "danova": "daňová", "dan": "daň", "smlouvy": "smlouvy"}


def cislo(z, skupiny=True) -> str:
    z = Fraction(z)
    znam, z = ("−" if z < 0 else ""), abs(z)
    jm, mist = z.denominator, 0
    while jm % 10 == 0: jm //= 10; mist += 1
    while jm % 2 == 0: jm //= 2; mist += 1
    p = 0
    while jm % 5 == 0: jm //= 5; p += 1
    if jm != 1: return f"{znam}{z.numerator}/{z.denominator}"
    mist = max(mist + p, 0)
    while mist and z * 10 ** (mist - 1) == int(z * 10 ** (mist - 1)): mist -= 1
    c = int(z * 10 ** mist)
    cela, zl = divmod(c, 10 ** mist)
    t = f"{cela:,}".replace(",", " ") if skupiny and cela >= 10000 else str(cela)
    return znam + t + (f",{zl:0{mist}d}" if mist else "")


def castka(z) -> str:
    z = Fraction(z)
    h = z * 100
    if h.denominator != 1: return cislo(z)
    h = abs(int(h))
    return ("-" if z < 0 else "") + f"{h // 100:,}".replace(",", " ") + f",{h % 100:02d}"


def sloupec(jmeno: str) -> str:
    """castkaKc → „částka Kč“, urokProcent → „úrok %“."""
    casti = [c.lower() for c in re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", jmeno)] or [jmeno]
    konec = ""
    if casti[-1] == "kc": casti, konec = casti[:-1], " Kč"
    elif casti[-1] in ("procent", "procenta", "proc"): casti, konec = casti[:-1], " %"
    return " ".join(SLOVA.get(c, c) for c in casti) + konec


def nevejde(z, e) -> str:
    """Slovy: hodnota je mimo rozsah celočíselného typu, do kterého ji starý kód ukládá."""
    dole, nahore = V.MEZE[e.t]
    return f"{z.x(e)} je menší než {cislo(dole)} nebo větší než {cislo(nahore)} (nevejde se do typu {e.t})"


def mist_slovy(n: int) -> str:
    return "na celé číslo" if n == 0 else f"na {n} desetinn{'é místo' if n == 1 else 'á místa' if n < 5 else 'ých míst'}"


class Jmena:
    """Značky: jména z kódu, opakovaná se odliší pořadovým číslem."""
    def __init__(self):
        self.pouzita: dict[str, list] = {}
        self.podle: dict[int, str] = {}

    def pridej(self, o, jmeno):
        jmeno = "prvni_krok" if jmeno == "$poprve" else re.sub(r"\W", "", jmeno)       # <sazba>P a podobná vnitřní jména
        self.pouzita.setdefault(jmeno, []).append(o)

    def uzavri(self, obsazena=()):
        """`obsazena`: jména vstupů; proměnná, která se v kódu jmenuje stejně, dostane číslo."""
        dana = set(obsazena)
        for jm, seznam in self.pouzita.items():
            poradi = 0
            for o in seznam:
                nove = jm
                while len(seznam) > 1 and nove == jm or nove in dana:
                    poradi += 1
                    nove = f"{jm}_{poradi}"
                self.podle[id(o)] = nove
                dana.add(nove)

    def __getitem__(self, o): return self.podle.get(id(o), getattr(o, "jmeno", "?"))


def _volne(jmeno: str, obsazena) -> str:
    """Jméno indexu, které na tom místě ještě nic neznamená."""
    if jmeno not in obsazena: return jmeno
    return next(x for x in ("i", "j", "k", "l", "m", "n", *(f"i{c}" for c in range(1, 100))) if x not in obsazena)


class Zapis:
    """Zápis jednoho rozsahu (hlavní výpočet nebo pomocná funkce)."""

    def __init__(self, model, rozsah, koreny, opatrne=False):
        self.model, self.rozsah, self.opatrne = model, rozsah, opatrne
        self.jmena, self.ix = Jmena(), {}
        self.potreba: set[int] = set()
        self.volane: list = []
        self.po_prvcich: set[int] = set()          # hodnoty počítané ve smyčce, které se pak čtou jako řada
        for e in koreny: self._potrebuj(e)
        self._pojmenuj_vse()

    def dopln(self, dalsi: set):
        self.potreba |= dalsi
        self.jmena, self.ix = Jmena(), {}
        self.__dict__.pop("_uvnitr", None)
        self._pojmenuj_vse()

    def _pojmenuj_vse(self):
        r = self.rozsah
        self.obsazena = {n for n, _ in self.model.vstupy} if r.druh != "funkce" else set(getattr(r, "parametry", ()))
        self.obsazena |= {z["kratke"] for z in self.model.zdroje.values()} | set(self.model.tabulky.values()) | {f.jmeno for f in self.volane}
        self._pojmenuj(r, self.obsazena)
        self.jmena.uzavri(self.obsazena)
        self.vsechna = self.obsazena | set(self.jmena.podle.values())
        self._vlastni, self.venkovni = set(), set()
        self.aktivni: list = []                # indexy, které právě platí („pro každé i“ uvnitř „pro každé j“)

    # co je pro výsledek potřeba
    def _potrebuj(self, koren):
        fronta, videno = [koren], set()
        while fronta:
            e = fronta.pop()
            if e is None or e.id in videno: continue
            videno.add(e.id)
            if e.op == "def" and id(e.a[0]) not in self.potreba:
                self.potreba.add(id(e.a[0]))
                fronta += [e.a[0].vyraz]
            if e.op == "sek" and id(e.a[0]) not in self.potreba:
                s = e.a[0]
                self.potreba |= {id(s), id(s.smycka)}
                fronta += [s.zacatek, s.clen if s.clen is not None else s.dalsi, s.smycka.od]
                if s.smycka.dokud is not None: fronta += [s.smycka.dokud, s.smycka.zastav]
            for x in e.a:
                if isinstance(x, Smycka) and id(x) not in self.potreba:
                    self.potreba.add(id(x))
                    fronta += [x.od, x.dokud, getattr(x, "zastav", None)]
            if e.op == "mapa" and e.a[2].op == "def": self.po_prvcich.add(id(e.a[2].a[0]))
            if e.op == "volani" and e.a[0] not in self.volane: self.volane.append(e.a[0])
            fronta += V.deti(e)

    def _pojmenuj(self, r, obsazena):
        for d in r.definice:
            if id(d) in self.potreba: self.jmena.pridej(d, d.jmeno)
        for q in r.smycky:
            if id(q) not in self.potreba: continue
            self.ix[id(q)] = _volne(q.jmeno_ix if q.jmeno_ix != "$i" else "i", obsazena)
            if q.dokud is not None: self.jmena.pridej(q, f"konec_{self.ix[id(q)]}")
            for s in q.stavy:
                if id(s) in self.potreba and s.druh != "mocnina": self.jmena.pridej(s, s.jmeno)
            self._pojmenuj(q.telo, obsazena | {self.ix[id(q)]})

    # -- výrazy ---------------------------------------------------------------------

    def x(self, e, prednost=0) -> str:
        t, p = self._x(e)
        return f"({t})" if p < prednost else t

    def _x(self, e):
        """(text, síla vazby): 1 podmínka, 2 porovnání, 3 součet, 4 součin, 5 mocnina, 9 atom."""
        q = e.a[1].a[0] if e.op == "agreg" and e.a[1].op == "mapa" else e.a[0] if e.op in ("existuje", "mapa", "vyber", "nejaky", "serad") else None
        if q is None or id(q) in self.aktivni: return self._bez_indexu(e)
        if id(q) not in self.ix or id(q) in self._vlastni:         # smyčka, která v postupu není: jméno indexu se zvolí tady
            self._vlastni.add(id(q))
            venku = {self.ix[i] for i in self.aktivni} | self.venkovni
            self.ix[id(q)] = _volne("i" if q.jmeno_ix in ("$i", "?") else q.jmeno_ix, self.vsechna | venku)
        self.aktivni.append(id(q))
        try: return self._bez_indexu(e)
        finally: self.aktivni.pop()

    def _bez_indexu(self, e):
        o, a = e.op, e.a
        if e in self.model.tabulky: return self.model.tabulky[e], 9
        if o == "konst":
            if a[0] is None: return "nic", 9
            if e.t == "bool": return ("ano" if a[0] else "ne"), 9
            if e.t == "string": return f"„{a[0]}“", 9
            return cislo(a[0]), 9 if a[0] >= 0 else 3
        if o == "vstup": return a[0], 9
        if o == "par": return a[1], 9
        if o == "prom": return self.ix.get(id(a[0]), a[0].jmeno_ix), 9
        if o == "def":
            d = a[0]
            if d.jinak is not None and d.jinak.a[0].druh == "mocnina": return self._x(d.jinak)
            if id(d) in self.po_prvcich and d.rozsah.smycka is not None: return f"{self.jmena[d]}[{self.ix[id(d.rozsah.smycka)]}]", 9
            return self.jmena[d], 9
        if o == "sek": return self._sek(e)
        if o in ("+", "-"):
            return f"{self.x(a[0], 3)} {'+' if o == '+' else '−'} {self.x(a[1], 4 if o == '-' else 3)}", 3
        if o == "*": return f"{self.x(a[0], 4)} · {self.x(a[1], 4)}", 4
        if o == "/":
            if e.t in CELE: return f"celá část({self.x(a[0], 4)} / {self.x(a[1], 5)})", 9
            return f"{self.x(a[0], 4)} / {self.x(a[1], 5)}", 4
        if o == "%": return f"zbytek({self.x(a[0])} : {self.x(a[1])})", 9
        if o == "neg": return f"−{self.x(a[0], 5)}", 3
        if o == "cmp" and any(y.op == "fce" and y.a[0] == "cisloDne" for y in a[1:]) and all(map(self._je_datum, a[1:])):
            return f"{self._datum(a[1])} {VZTAH[a[0]]} {self._datum(a[2])}", 2
        if o == "cmp":
            if a[1].t == "bool" and V.je_konst(a[2]): return f"{self.x(a[1], 3)} {VZTAH[a[0]]} {self.x(a[2], 3)}", 2
            return f"{self.x(a[1], 3)} {VZTAH[a[0]]} {self.x(a[2], 3)}", 2
        if o == "ne" and a[0].op == "slovnikMa" and not self._je_datum(a[0].a[1]): return f"{self.x(a[0].a[0], 9)} nemá klíč {self.x(a[0].a[1], 3)}", 2
        if o == "ne" and a[0].op == "slovnikMa" and self._je_datum(a[0].a[1]): return f"{self.x(a[0].a[0], 9)} nemá klíč {self._datum(a[0].a[1])}", 2
        if o == "ne": return (f"{self.x(a[0])} = ne" if a[0].op in ("vstup", "par") else f"neplatí ({self.x(a[0])})"), 2       # „ne x a y“ jde číst dvojím způsobem
        if o in ("a", "nebo"): return f" {'a' if o == 'a' else 'nebo'} ".join(self.x(y, 2) for y in a), 1
        if o == "kdyz": return f"když {self.x(a[0])}, pak {self.x(a[1], 2)}, jinak {self.x(a[2], 2)}", 0
        if o == "prvek" and a[0].op == "sek" and a[0].a[0].zapis_na is not None: return f"{self.jmena[a[0].a[0]]}[{self.x(a[1])}]", 9
        if o == "prvek" and a[0].op == "mapa" and a[0].a[2].op == "def": return f"{self.jmena[a[0].a[2].a[0]]}[{self.x(a[1])}]", 9
        if o == "prvek" and a[0].op == "fce" and a[0].a[0] == "rozdel":
            return f"údaj č. {self.x(a[1], 9)} (od nuly) řádku {self.x(a[0].a[1], 9)} děleného {self.x(a[0].a[2], 9)}", 3
        if o == "fce" and a[0] == "rozdel": return f"údaje řádku {self.x(a[1], 9)} oddělené {self.x(a[2])}", 0
        if o == "prvek" and V.je_konst(a[1]) and a[1].a[0] == 0 and a[0].op in ("klice", "hodnoty", "dvojice_"):
            return f"první z {self.x(a[0])}" if a[0].op != "dvojice_" else f"první záznam {self.x(a[0], 9)}", 3
        if o == "prvek" and a[0].op in ("klice", "hodnoty", "dvojice_") and a[1].op == "-" and a[1].a[0].op == "delka" and a[1].a[0].a[0] in (a[0], a[0].a[0]) \
                and V.je_konst(a[1].a[1]) and a[1].a[1].a[0] == 1:
            return f"poslední z {self.x(a[0])}" if a[0].op != "dvojice_" else f"poslední záznam {self.x(a[0], 9)}", 3
        if o == "zaokr": return f"zaokrouhleno({self.x(a[0])}; {mist_slovy(a[1])}; {REZIM[a[2]]})", 9
        if o == "prevod":
            if e.t in CELE and a[0].t not in CELE: return f"celá část({self.x(a[0])})", 9
            return self._x(a[0])
        if o == "fce":
            n, r = a[0], a[1:]
            if n == "mocnina": return f"{self.x(r[0], 9)}^{self.x(r[1], 9)}", 5
            jm = {"min": "menší z", "max": "větší z", "abs": "absolutní hodnota", "sgn": "znaménko", "exp": "exp", "log": "ln", "sqrt": "odmocnina",
                  "velka": "velkými písmeny", "mala": "malými písmeny", "orez": "bez krajních mezer", "delkaTextu": "délka", "vyrez": "část textu",
                  "cisloDne": "pořadové číslo dne", "dniVMesici": "počet dní v měsíci", "rokDne": "rok dne", "mesicDne": "měsíc dne", "denDne": "den dne", "naCislo": "číslo", "cesta": "cesta", "zacina": "začíná na", "konci": "končí na", "obsahuje": "obsahuje", "jenCislice": "samé číslice",
                  "jeCeleCislo": "zapsané celé číslo", "poziceTextu": "pozice v textu", "kodZnaku": "kód znaku", "spojeni": "za sebou"}
            if n == "nahrad": return f"{self.x(r[0], 9)} s náhradou {self.x(r[1], 9)} za {self.x(r[2], 9)}", 3
            if n == "doplnZleva": return f"{self.x(r[0], 9)} doplněný zleva znakem {self.x(r[2], 9)} na délku {self.x(r[1], 9)}", 3
            jm = jm[n]
            return f"{jm}({'; '.join(self.x(y) for y in r)})", 9
        if o == "volani": return f"{a[0].jmeno}({'; '.join(self.x(y) for y in a[1:])})", 9
        if o == "data":
            jm = self.model.zdroje[a[0]]["kratke"]
            return jm + (f"({'; '.join(self.x(y) for y in a[1:])})" if len(a) > 1 else ""), 9
        if o == "dataSelhala": return f"zdroj dat {self.x(a[0])} nemá záznam", 2
        if o == "clen" and a[0].op == "prvek" and a[0].a[0].op == "dvojice_":
            t = self.x(a[0])
            return f"{'klíč' if a[1] == 'Key' else 'hodnota'} ({t})", 3
        if o == "clen": return f"{self.x(a[0], 9)}.{a[1]}", 9
        if o == "prvek" and a[1].op == "prom" and getattr(a[1].a[0], "pres", None) is a[0] and a[0].op != "soa":
            return self.ix.setdefault(id(a[1].a[0]), "i"), 9          # prvek procházené řady
        if o == "prvek" and a[0].op in ("vyber", "serad") and V.je_konst(a[1]) and a[1].a[0] == 0: return f"první ze záznamů {self.x(a[0])}", 3
        if o in ("slovnikPrvek", "slovnikMa") and self._je_datum(a[1]):
            return (f"{self.x(a[0], 9)}[{self._datum(a[1])}]", 9) if o == "slovnikPrvek" else (f"{self.x(a[0], 9)} obsahuje klíč {self._datum(a[1])}", 2)
        if o in ("prvek", "slovnikPrvek"): return f"{self.x(a[0], 9)}[{self.x(a[1])}]", 9
        if o == "slovnikMa": return f"{self.x(a[0], 9)} obsahuje klíč {self.x(a[1], 3)}", 2
        if o == "delka" and a[0].op == "soubor": return f"počet řádků souboru {self.x(a[0]).removeprefix('řádky souboru ')}", 3
        if o == "serad":
            podle = ", pak podle ".join(f"{self.x(k, 3)} {'sestupně' if s.a[0] else 'vzestupně'}" for k, s in zip(a[2::2], a[3::2]))
            return f"[záznamy {self.ix.setdefault(id(a[0]), 'i')} z {self.x(a[1])}, seřazené podle {podle}]", 9
        if o == "znaky": return f"znaky textu {self.x(a[0], 9)}", 3
        if o == "delka" and a[0].op == "vyber": return f"počet záznamů {self.x(a[0])}", 3
        if o == "delka" and a[0].op == "data": return f"počet záznamů {self.x(a[0])}", 3
        if o == "delka": return f"délka({self.x(a[0])})", 9
        if o == "mez" and self._dosahne(a[1], a[0]): return self._x(a[1])
        if o == "mez": return f"větší z({self.x(a[0])}; {self.x(a[1])})", 9
        if o == "prvni": return self.jmena.podle.get(id(a[0]), f"konec_{a[0].jmeno_ix}"), 9
        if o == "novaRada": return f"řada délky {self.x(a[0], 3)} ze samých {self.x(a[1])}", 0
        if o == "radaPrvku": return f"[{'; '.join(self.x(y) for y in a)}]", 9
        if o == "slovnik": return "{" + "; ".join(f"{self.x(d.a[0])}: {self.x(d.a[1])}" for d in a) + "}", 9
        if o == "zaznam": return "(" + "; ".join(f"{k} = {self.x(y)}" for k, y in a[1] if isinstance(y, E)) + ")", 9
        if o == "nastav": return f"{self.x(a[0], 1)}, kde na místě {self.x(a[1])} je {self.x(a[2])}", 0
        if o == "pripoj": return f"{self.x(a[0], 1)} doplněná o {self.x(a[1])}", 0
        if o == "existuje": return f"pro některé {self._kroky(a[0])} platí: {self.x(a[1], 1)}", 1
        if o == "vkroku": return f"[{self.x(a[2])} v kroku {self.ix.get(id(a[0]), 'i')} = {self.x(a[1])}]", 9
        if o == "mapa": return f"[{self.x(a[2], 1)} pro každé {self._kroky(a[0])}]", 9
        if o == "vyber": return f"[záznamy {self.ix.setdefault(id(a[0]), 'i')} z {self.x(a[1])}, pro které {self.x(a[2], 1)}]", 9
        if o == "soubor":
            jm = [y for y in a[0].a if isinstance(y, E) and V.je_konst(y)] if a[0].op == "fce" else [a[0]] if V.je_konst(a[0]) else []
            return f"řádky souboru {jm[-1].a[0]}" if jm else f"řádky souboru {self.x(a[0])}", 3
        if o == "klice": return f"klíčů {self.x(a[0], 9)}", 3
        if o == "hodnoty": return f"hodnot {self.x(a[0], 9)}", 3
        if o == "dvojice_": return self._x(a[0])
        if o == "usek": return f"[{self.x(a[0])} {'bez prvních' if a[2].a[0] else 'jen prvních'} {self.x(a[1], 5)}]", 9
        if o == "soa": return f"0 … {self.x(V.bin_('-', a[2], V.konst(1, 'int'), 'int'))}", 9
        if o == "nejaky": return f"pro některý záznam {self._kroky(a[0])} platí: {self.x(a[1], 1)}", 1
        if o == "ntice": return "(" + "; ".join(self.x(y) for y in a) + ")", 9
        if o == "agreg":
            jm = {"Sum": "součet", "Max": "největší hodnota", "Min": "nejmenší hodnota"}[a[0]]
            if a[1].op == "mapa": return f"{jm} přes {self._kroky(a[1].a[0])}: {self.x(a[1].a[2], 3)}", 0
            return f"{jm}({self.x(a[1])})", 9
        if o == "rozsahCisel": return f"celá čísla od {self.x(a[0])}, počet {self.x(a[1])}", 0
        if o == "text": return "text", 9
        raise NotImplementedError(o)

    def _nezaporne(self, e) -> bool:
        from .nalezy import Znamenka
        if not hasattr(self, "_znamenka"): self._znamenka = Znamenka(self.model)
        return self._znamenka.nezaporne(e)

    def _je_datum(self, e) -> bool: return e.op == "fce" and e.a[0] == "cisloDne" or e in self.model.data_dny

    def _datum(self, e) -> str: return self.x(e, 9) if e in self.model.data_dny else f"datum({'. '.join(self.x(y, 5) for y in (e.a[3], e.a[2], e.a[1]))})"

    def _konec(self, q) -> str:
        """Poslední krok smyčky (včetně)."""
        k = q.konec
        if k.op == "mez": k = k.a[1]
        if k.op == "prvni": return f"{self.jmena[q]} − 1"
        return self.x(V.bin_("-", k, V.konst(1, "int"), "int"))

    def _kroky(self, q) -> str:
        if getattr(q, "pres", None) is not None and q.pres.op in ("soa", "rozsahCisel", "znaky"):
            return f"{self.ix.setdefault(id(q), 'i')} = {self.x(q.od)} … {self._konec(q)}"
        if getattr(q, "pres", None) is not None: return f"{self.ix.setdefault(id(q), 'i')} z {self.x(q.pres)}"
        return f"{self.ix.setdefault(id(q), q.jmeno_ix)} = {self.x(q.od)} … {self._konec(q)}"

    def _sek(self, e):
        s, i = e.a
        q = s.smycka
        if s.druh == "mocnina":
            n = V.bin_("-", i.a[1] if i.op == "mez" and self._dosahne(i.a[1], i.a[0]) else i, q.od, "int")
            m = f"{self.x(s.clen, 9)}^{self.x(n, 9)}"
            if s.zacatek.op == "konst" and s.zacatek.a[0] == 1: return m, 5
            return f"{self.x(s.zacatek, 4)} · {m}", 4
        jm = self.jmena[s]
        if i is q.konec and self._jen_konec(s) or s.zapis_na is not None: return jm, 9
        if s.druh in ("prvky", "pripojovani"): return jm, 9
        return f"{jm}[{self.x(i.a[1] if i.op == 'mez' and self._dosahne(i.a[1], i.a[0]) else i)}]", 9

    def _dosahne(self, konec, od) -> bool:
        """Udělá smyčka vždycky aspoň nula kroků? Když ne (doba −1), je její konec dřív než začátek a musí to v textu být."""
        if self.rozsah.druh == "funkce" and not self.opatrne: return True          # opatrne: čtečka narazila na rozdíl
        if V.je_konst(od) and od.a[0] == 0 and self._nezaporne(konec): return True
        if not hasattr(self, "_meze"): self._meze = vynucene_meze(self.model)
        k = nejmene(V.E("-", (konec, od), "int"), self._meze)
        return k is not None and k >= 0

    def _jen_konec(self, s) -> bool:
        """Čte se z posloupnosti jen její poslední hodnota?"""
        if not hasattr(self, "_uvnitr"):
            self._uvnitr = set()
            def projdi(e):
                fronta, videno = [e], set()
                while fronta:
                    x = fronta.pop()
                    if x is None or x.id in videno: continue
                    videno.add(x.id)
                    if x.op == "sek" and x.a[1] is not x.a[0].smycka.konec: self._uvnitr.add(id(x.a[0]))
                    fronta += V.deti(x)
            def rozsah(r):
                for d in r.definice:
                    if id(d) in self.potreba: projdi(d.vyraz)
                for q in r.smycky:
                    if id(q) not in self.potreba: continue
                    for s in q.stavy:
                        if id(s) in self.potreba:
                            projdi(s.clen if s.clen is not None else s.dalsi)
                            if s.druh == "rekurence": self._uvnitr.add(id(s))
                    for x in (q.dokud, getattr(q, "zastav", None)): projdi(x)
                    rozsah(q.telo)
            rozsah(self.rozsah)
        return id(s) not in self._uvnitr

    # -- definice ---------------------------------------------------------------------

    def rovnice(self, leva, e, odsazeni="") -> list[str]:
        """leva = e; zaokrouhlení a větve se vypíšou slovy."""
        prefix = f"{odsazeni}{leva} = "
        dovetek = ""
        if e.op == "zaokr":
            dovetek = f",  zaokrouhleno {mist_slovy(e.a[1])}, {REZIM[e.a[2]]}"
            e = e.a[0]
        if e.op != "kdyz": return [prefix + self.x(e, 1 if dovetek else 0) + dovetek]
        vetve = []
        while e.op == "kdyz":
            vetve.append((self.x(e.a[1], 1), "když " + self.x(e.a[0])))
            e = e.a[2]
        vetve.append((self.x(e, 1), "jinak"))
        sire = min(max(len(h) for h, _ in vetve), 60)
        radky = [(prefix if i == 0 else " " * len(prefix)) + f"{h.ljust(sire)}   {c}" for i, (h, c) in enumerate(vetve)]
        if dovetek: radky.append(f"{odsazeni}  výsledek větví {dovetek.strip(', ')}")
        return radky

    def bloky(self, r=None, odsazeni="") -> list[list[str]]:
        r = r or self.rozsah
        polozky = [(d.poradi, d) for d in r.definice if id(d) in self.potreba] + [(q.poradi, q) for q in r.smycky if id(q) in self.potreba]
        ven = []
        for _, p in sorted(polozky, key=lambda z: z[0]):
            if isinstance(p, Smycka): ven += self._smycka(p, odsazeni)
            elif p.jinak is not None and (p.jinak.a[0].druh == "mocnina" or id(p.jinak.a[0]) in self.potreba and p.jinak.a[0].druh == "rekurence"
                                          and p.jinak.a[0].dalsi.op == "def" and p.jinak.a[0].dalsi.a[0] is p and False): continue
            else:
                index = f"[{self.ix[id(p.rozsah.smycka)]}]" if id(p) in self.po_prvcich and p.rozsah.smycka is not None else ""
                ven.append(self.rovnice(self.jmena[p] + index, p.vyraz, odsazeni))
        return ven

    def _zapise_vse(self, q, s) -> bool:
        """Přepíše smyčka všechny prvky řady?"""
        z, konec = s.zacatek, q.konec
        if q.dokud is not None or z.op != "novaRada" or not V.je_konst(q.od) or not V.je_konst(s.posun) or q.od.a[0] + s.posun.a[0] != 0: return False
        delka = V.bin_("-", konec.a[1] if konec.op == "mez" else konec, q.od, "int")
        return delka is (z.a[0].a[1] if z.a[0].op == "mez" else z.a[0])

    def _smycka(self, q, odsazeni) -> list[list[str]]:
        ix = self.ix[id(q)]
        stavy = sorted((s for s in q.stavy if id(s) in self.potreba and s.druh != "mocnina"), key=lambda s: s.druh == "soucet")
        telo = self.bloky(q.telo, odsazeni + "    ")
        zacatky, krokove, po = [], [], []
        for s in stavy:
            jm = self.jmena[s]
            if s.druh in ("soucet", "soucin"):
                slovo = "součet" if s.druh == "soucet" else "součin"
                neutral = 0 if s.druh == "soucet" else 1
                zac = "" if V.je_konst(s.zacatek) and s.zacatek.a[0] == neutral else f"{self.x(s.zacatek, 4)} {'+' if neutral == 0 else '·'} "
                if self._jen_konec(s):
                    if telo or V.obsahuje(s.clen, lambda x: x.op == "def"):
                        krokove.append([f"{odsazeni}    {jm}: přičte se {self.x(s.clen)}" if neutral == 0 else f"{odsazeni}    {jm}: vynásobí se {self.x(s.clen)}"])
                        po.append([f"{odsazeni}{jm} = {zac}{slovo} těchto {'přírůstků' if neutral == 0 else 'činitelů'} přes všechna {ix}"])
                    else: po.append([f"{odsazeni}{jm} = {zac}{slovo} přes {self._kroky(q)} z ( {self.x(s.clen)} )"])
                elif s.dalsi.op == "def" and id(s.dalsi.a[0]) in self.potreba:      # hodnota už jméno má
                    zacatky.append([f"{odsazeni}{jm}[{self.x(q.od)}] = {self.x(s.zacatek)}"])
                    krokove.append([f"{odsazeni}    {jm}[{ix} + 1] = {self.jmena[s.dalsi.a[0]]}"])
                else:
                    zacatky.append([f"{odsazeni}{jm}[{self.x(q.od)}] = {self.x(s.zacatek)}"])
                    krokove.append([f"{odsazeni}    {jm}[{ix} + 1] = {jm}[{ix}] {'+' if neutral == 0 else '·'} {self.x(s.clen, 4 if neutral == 0 else 5)}"])
            elif s.druh == "prvky":
                if not self._zapise_vse(q, s):
                    z = s.zacatek
                    zacatky.append([f"{odsazeni}{jm} je na začátku " + (f"řada délky {self.x(z.a[0])}, samé {self.x(z.a[1])}" if z.op == "novaRada" else self.x(z))
                                    + "; co se níže nezapíše, zůstane"])
                misto = self.x(V.bin_("+", V.E("prom", (q,), "int"), s.posun, "int"))
                krokove.append(self.rovnice(f"{jm}[{misto}]", s.clen, odsazeni + "    "))
            elif s.zapis_na is not None:
                z = s.zacatek
                zacatky.append([f"{odsazeni}{jm} je na začátku " + (f"řada délky {self.x(z.a[0])}, samé {self.x(z.a[1])}" if z.op == "novaRada" else self.x(z))
                                + "; zapisuje se postupně a čtou se už zapsané hodnoty"])
                krokove.append(self.rovnice(f"{jm}[{self.x(s.zapis_na.a[1])}]", s.zapis_na.a[2], odsazeni + "    "))
            elif s.druh == "pripojovani":
                posun = V.bin_("-", V.E("prom", (q,), "int"), q.od, "int")
                if s.zacatek.op == "radaPrvku":         # co v seznamu bylo už před smyčkou
                    zacatky += [[f"{odsazeni}{jm}[{i}] = {self.x(y)}"] for i, y in enumerate(s.zacatek.a)]
                    misto = self.x(V.bin_("+", posun, V.konst(len(s.zacatek.a), "int"), "int"))
                else:
                    zacatky.append([f"{odsazeni}{jm} je na začátku {self.x(s.zacatek)}; další hodnoty se přidávají na konec"])
                    misto = self.x(V.bin_("+", V.E("delka", (s.zacatek,), "int"), posun, "int"))
                krokove.append(self.rovnice(f"{jm}[{misto}]", s.clen, odsazeni + "    "))
            else:
                zacatky.append([f"{odsazeni}{jm}[{self.x(q.od)}] = {self.x(s.zacatek)}"])
                krokove.append(self.rovnice(f"{jm}[{ix} + 1]", s.dalsi, odsazeni + "    "))
        ven = zacatky
        if telo or krokove or q.dokud is not None:
            if q.dokud is None: ven.append([f"{odsazeni}Pro každé {self._kroky(q)}:"])
            else:
                hl = [f"{odsazeni}Postupně pro {ix} = {self.x(q.od)}, {self.x(V.bin_('+', q.od, V.konst(1, 'int'), 'int'))}, …"
                      + ("" if q.dokud is V.ANO else f", dokud na začátku kroku platí {self.x(q.dokud)}") + ":"]
                if q.zastav is not V.NE: hl.append(f"{odsazeni}  (po kroku, ve kterém platí {self.x(q.zastav)}, se skončí)")
                hl.append(f"{odsazeni}  {self.jmena[q]} je první {ix}, pro které už se krok nedělá")
                ven.append(hl)
            ven += telo + krokove
        return ven + po


def _vstupy_v(e) -> set:
    ven, videno, fronta = set(), set(), [e]
    while fronta:
        x = fronta.pop()
        if x.id in videno: continue
        videno.add(x.id)
        if x.op == "vstup": ven.add(x.a[0])
        if x.op == "def": fronta.append(x.a[0].vyraz)
        fronta += V.deti(x)
    return ven


def _vsechno(r) -> list:
    """Všechny definice, smyčky a posloupnosti v pevném pořadí."""
    ven = list(r.definice)
    for q in r.smycky: ven += [q, *q.stavy, *_vsechno(q.telo)]
    return ven


def _deleni_podminky(p):
    return list(p.a) if p.op == "nebo" else [p]


class Specifikace:
    """Skládá celý text. `vypocty` je seznam (jméno výpočtu, model, příklady, první rok řady)."""

    def __init__(self, vypocty, popis: dict, zdroj: str, nalezy: dict, opatrne=False):
        self.opatrne = opatrne
        self.vypocty, self.popis, self.zdroj, self.nalezy = vypocty, popis or {}, zdroj, nalezy
        self.sloupce = {}
        for v in vypocty:
            for n, _ in v.model.vstupy: self.sloupce[n] = (self.popis.get("vstupy") or {}).get(n) or sloupec(n)
        if len(set(self.sloupce.values())) != len(self.sloupce): self.sloupce = {n: n for n in self.sloupce}
        for v in vypocty:
            v.zapis = Zapis(v.model, v.model.rozsah, [v.model.vysledek] + [u.podm for u in v.model.odmitnuti], opatrne)
        # výpočty stejného kódu se zapíšou jedním postupem: každý ukáže, co potřebuje kterýkoli z nich
        casti = [_vsechno(v.model.rozsah) for v in vypocty]
        if len({tuple(getattr(c, "jmeno", "smyčka") for c in cast) for cast in casti}) == 1:
            potreba = {i for v, cast in zip(vypocty, casti) for i, c in enumerate(cast) if id(c) in v.zapis.potreba}
            rady = {i for v, cast in zip(vypocty, casti) for i, c in enumerate(cast) if id(c) in v.zapis.po_prvcich}
            for v, cast in zip(vypocty, casti):
                v.zapis.po_prvcich = {id(cast[i]) for i in rady}
                v.zapis.dopln({id(cast[i]) for i in potreba})

        vysledna = set()
        for v in vypocty:
            fronta = [v.model.vysledek]
            while fronta:
                e = fronta.pop()
                if e.op in ("def", "sek"): vysledna.add(v.zapis.jmena[e.a[0]])
                if e.op == "kdyz": fronta += [e.a[1], e.a[2]]
        for v in vypocty: v.vysledna = vysledna

    # vzorec
    def vzorec(self) -> list[str]:
        ven, funkce = [], []
        postupy = [v.zapis.bloky() for v in self.vypocty]
        if all(p == postupy[0] for p in postupy): bloky = postupy[0]
        else:                                     # výpočty se liší i v postupu: každý zvlášť
            bloky = [b for v, p in zip(self.vypocty, postupy) for b in ([[f"— {v.jmeno} —"]] + p)]
        fronta = [f for v in self.vypocty for f in v.zapis.volane]
        while fronta:
            f = fronta.pop(0)
            if any(g.klic == f.klic for g in funkce): continue
            f.zapis = Zapis(self.vypocty[0].model, f.rozsah, [f.vysledek], self.opatrne)
            funkce.append(f)
            fronta += f.zapis.volane
        ven += self._data() + self._tabulky()
        if funkce:
            ven += ["### Pomocné funkce", ""]
            for f in funkce:
                ven += [f"`{f.jmeno}({'; '.join(p for p, _ in f.parametry)})`" + self._vyznam(f.jmeno), "", "```"]
                for b in f.zapis.bloky(): ven += b
                ven += f.zapis.rovnice(f.jmeno, f.vysledek) + ["```", ""]
        ven += ["### Postup", "", "```"]
        for b in bloky: ven += b
        ven += [""] if bloky else []
        for v in self.vypocty: ven += self._vysledek(v)
        ven += ["```", ""]
        znacky = [(z, t) for z, t in (self.popis.get("znacky") or {}).items() if t]
        if znacky:
            ven += ["Význam značek:", "", "| značka | význam |", "|---|---|"] + [f"| `{z}` | {t} |" for z, t in znacky] + [""]
        return ven

    def _vyznam(self, jmeno):
        t = (self.popis.get("znacky") or {}).get(jmeno)
        return f" – {t}" if t else ""

    def _vysledek(self, v) -> list[str]:
        e = v.model.vysledek
        if not v.rada: return v.zapis.rovnice(v.jmeno, e)
        posun = v.prvni_rok
        r = f"rok − {posun}" if posun else "rok"
        if e.op == "sek": return [f"{v.jmeno} v roce rok = {v.zapis.x(e)}[{r}]"]
        return [f"{v.jmeno} v roce rok = člen číslo {r} (počítáno od 0) řady: {v.zapis.x(e)}"]

    def _data(self) -> list[str]:
        zdroje = {}
        for v in self.vypocty:
            for jm, z in v.model.zdroje.items(): zdroje.setdefault(jm, z)
        soubory = {jm: t for v in self.vypocty for jm, t in getattr(v, "soubory", {}).items()}
        zdroje = {jm: z for jm, z in zdroje.items() if not any("(složka s daty)" in r for r in z.get("ukazka", []))}
        if not zdroje and not soubory: return []
        ven = ["### Data, která výpočet načítá", ""]
        for jm, z in zdroje.items():
            kratke = z["kratke"]
            par = f"({'; '.join(z['parametry'])})" if z["parametry"] else ""
            ven += [f"`{kratke}{par}`{self._vyznam(kratke)} – v kódu `{jm}`" + (f", {z['soubor']}, řádek {z['radek']}" if z["soubor"] else "") + "."
                    + (f" Kód, který data načítá, čte {', '.join(f'`{s}`' for s in z['ze'])}." if z.get("ze") else " Odkud se data plní, z kódu třídy vidět není: doplň."), ""]
            ven += z.get("ukazka", [])
        for jm, t in soubory.items(): ven += [f"Soubor `{jm}`, který výpočet čte po řádcích.", ""] + t
        return ven

    def _tabulky(self) -> list[str]:
        tab = {}
        for v in self.vypocty:
            uzite = set(_projdi_vse(v.model, vsechny_vystupy=True))
            for e, jm in v.model.tabulky.items():
                if e in uzite: tab.setdefault(jm, (e, v.zapis))
        if not tab: return []
        ven = ["### Pevné tabulky v kódu", ""]
        for jm, (e, z) in tab.items():
            ven += [f"`{jm}`{self._vyznam(jm)}:", ""]
            prvky = [(z.x(d.a[0]), d.a[1]) for d in e.a] if e.op == "slovnik" else [(str(i), x) for i, x in enumerate(e.a)]
            pole = [k for k, _ in prvky[0][1].a[1]] if prvky and prvky[0][1].op == "zaznam" else None
            ven += ["| " + ("klíč" if e.op == "slovnik" else "index") + " | " + " | ".join(pole or ["hodnota"]) + " |", "|---" * (1 + len(pole or [1])) + "|"]
            for k, x in prvky:
                ven.append(f"| {k} | " + (" | ".join(z.x(h) for _, h in x.a[1]) if pole else z.x(x)) + " |")
            ven.append("")
        return ven

    # vstupy
    def vstupy(self) -> list[str]:
        skupiny = []
        for v in self.vypocty:
            radky = self._rozsahy(v)
            for s in skupiny:
                if s[1] == radky: s[0].append(v.jmeno); break
            else: skupiny.append(([v.jmeno], radky))
        ven = []
        for jmena, radky in skupiny:
            if len(skupiny) > 1: ven += [f"Pro {', '.join(f'`{j}`' for j in jmena)}:", ""]
            ven += radky
        for v in self.vypocty:
            if v.rada: ven += [f"`{v.jmeno}` je řada hodnot po letech: `rok` je celé číslo od {v.prvni_rok} včetně, {v.delka_slovy}. Rok mimo řadu se odmítne.", ""]
        if any(v.kalendar for v in self.vypocty):
            ven += ["Kalendář v C# končí 31. 12. 9999. Když za něj vyjde datum, které výpočet cestou potřebuje, výpočet skončí chybou.", ""]
        return ven + ["Vstup, který některou podmínku nesplňuje, výpočet odmítne a nic nespočítá.", ""]

    def _rozsahy(self, v) -> list[str]:
        meze, vety, z = {n: [] for n, _ in v.model.vstupy}, [], v.zapis
        for u in v.model.odmitnuti:
            for p in _deleni_podminky(u.podm):
                a = linearni_atom(p) if p.op == "cmp" else None
                if a and len(a[1]) == 1:
                    (n, c), = a[1].items()
                    op = V._OPACNE[a[0]] if c > 0 else V.ZRCADLO[V._OPACNE[a[0]]]
                    slovo = {"<": "ostře méně než {}", "<=": "nejvýše {} včetně", ">": "ostře více než {}", ">=": "nejméně {} včetně",
                             "==": "právě {}", "!=": "ne {}"}[op].format(cislo(a[2] / c))
                    if slovo not in meze[n]: meze[n].append(slovo)
                    continue
                if p.op == "dataSelhala" and len(p.a[0].a) == 2 and p.a[0].a[1].op == "vstup":
                    meze[p.a[0].a[1].a[0]].append(f"hodnota, pro kterou je záznam ve zdroji dat `{p.a[0].a[0].split('.')[-1]}` (přesná shoda)")
                    continue
                m = self._vycet(p)
                if m:
                    meze[m[0]].append("jedna z hodnot " + ", ".join(f"`{h}`" for h in m[1]) + m[2])
                    continue
                if p.op == "cmp" and p.a[1].op == "vstup" and V.je_konst(p.a[2]) and p.a[1].t == "string" and p.a[0] == "==":
                    meze[p.a[1].a[0]].append("nesmí být prázdný text" if p.a[2].a[0] == "" else f"nesmí být `{p.a[2].a[0]}`")
                    continue
                if p.op == "cmp" and p.a[0] == "==" and p.a[1].op == "delka" and p.a[1].a[0].op == "data" and V.je_konst(p.a[2]) and p.a[2].a[0] == 0:
                    vety.append(f"data `{z.x(p.a[1].a[0])}` nesmí být prázdná")
                    continue
                if a:
                    vety.append(f"musí platit `{z.x(V.ne(p))}`")
                    continue
                vety.append(f"odmítne se, když {z.x(p)}")
        ven = ["| vstup | značka | rozsah |", "|---|---|---|"]
        for n, t in v.model.vstupy:
            jednotka = {"bool": "ano, nebo ne", "string": "text"}.get(t) or ("celé číslo" if t in CELE else "číslo, s přesností na 0,01" + (" (haléře)" if n.endswith("Kc") else ""))
            zminen = any(n in _vstupy_v(p) for u in v.model.odmitnuti for p in [u.podm])
            omezeni = ", ".join(meze[n]) or ("viz další podmínky" if zminen else "" if t == "bool" else "kód jiné omezení nemá")
            ven.append(f"| {self.sloupce[n]} | `{n}` | {jednotka}{'; ' if omezeni else ''}{omezeni} |")
        ven.append("")
        vety += v.pady
        if vety: ven += ["Další podmínky:", ""] + [f"- {t}" for t in dict.fromkeys(vety)] + [""]
        return ven

    @staticmethod
    def _vycet(p):
        casti = list(p.a) if p.op == "a" else [p]
        vstup, hodnoty, jak = None, [], ""
        for c in casti:
            if c.op != "cmp" or c.a[0] != "!=" or not V.je_konst(c.a[2]) or c.a[2].t != "string": return None
            x, pozn = c.a[1], []
            while x.op == "fce" and x.a[0] in ("velka", "mala", "orez"):
                pozn.append("na velikosti písmen nezáleží" if x.a[0] != "orez" else "krajní mezery se ignorují")
                x = x.a[1]
            if x.op != "vstup" or (vstup and vstup != x.a[0]): return None
            vstup, jak = x.a[0], (f" ({', '.join(dict.fromkeys(pozn))})" if pozn else " (přesná shoda)")
            hodnoty.append(c.a[2].a[0])
        return (vstup, hodnoty, jak) if vstup else None

    # zaokrouhlení
    def zaokrouhleni(self) -> list[str]:
        radky = []
        sebrane: dict = {}
        for v in self.vypocty:
            for kde, e, dal, uvnitr in _zaokrouhleni(v):
                co = f"`{kde}`" if uvnitr is None else f"uvnitř výpočtu `{kde}` se zaokrouhlí jen `{uvnitr}`"
                k = f"- {co}: {mist_slovy(e.a[1])}, {REZIM[e.a[2]]}."
                sebrane[k] = sebrane.get(k, False) or dal
        radky = [k + (" Dál se počítá ze zaokrouhlené hodnoty." if dal else "") for k, dal in sebrane.items()] or ["- Výpočet nic nezaokrouhluje."]
        radky.append("- Nikde jinde se nezaokrouhluje; všechno ostatní se počítá přesně.")
        for v in self.vypocty:
            if v.rozdily_presnosti:
                radky.append(f"- **Pozor:** stávající kód u `{v.jmeno}` nepočítá přesně (viz poznámky). Na {len(v.rozdily_presnosti)} z {v.pocet_presne} zkoušených "
                             f"platných vstupů vrátil jinou hodnotu, než dává tato specifikace, nejvíc o {cislo(v.nejvic)}. Příklady v tabulkách jsou jen ty, kde se shodují.")
        return radky + [""]

    # celek
    def text(self) -> str:
        p = self.popis
        nazev = p.get("nazev") or self.vypocty[0].jmeno
        t = [f"# {self.nalezy['cislo']} – {nazev}", "", f"Autor: strojová extrakce z kódu {self.zdroj}", "Stav: čeká na zpracování", "",
             "Specifikace popisuje, co stávající kód dělá, ne co by dělat měl. Vzorce, rozsahy,",
             "zaokrouhlení a příklady sestavil stroj z kódu; podezřelá místa jsou v",
             f"`extrakce/{self.nalezy['jmeno']}-poznamky.md`."]
        if self.nalezy.get("prepis"):
            t += ["Části kódu stroj nerozuměl; zapsala ji jednodušeji AI a stroj ověřil, že se výsledek", "neliší od původního kódu (co se změnilo, je v poznámkách)."]
        t += ["", "## Co se počítá", ""]
        t += [p["co_se_pocita"].strip(), ""] if p.get("co_se_pocita") else \
             [f"Výpočt{'y' if len(self.vypocty) > 1 else ''}: ".replace("Výpočt:", "Výpočet:") + ", ".join(f"`{v.jmeno}`" for v in self.vypocty) + ".", ""]
        t += ["## Vzorec", "", "Značky jsou jména z kódu. Prázdný součet je 0, prázdný součin 1. Řady se indexují od nuly.",
              "„Celá část“ znamená useknutí směrem k nule."]
        vzorec, vstupy = self.vzorec(), self.vstupy()
        if re.search(r"číslo dne\(|(rok|měsíc|den) dne\(", "\n".join(vzorec + vstupy)):
            t += ["Pořadové číslo dne je počet dní od 1. 1. roku 1 (ten má číslo 1); „rok dne“, „měsíc dne“", "a „den dne“ jsou naopak části data, které to číslo má."]
        t += ["", *vzorec]
        t += ["## Vstupy a jejich rozsahy", ""] + vstupy
        t += ["## Zaokrouhlení", ""] + self.zaokrouhleni()
        t += ["## Co musí vždy platit", ""]
        vl = [f"- {x}" for v in self.vypocty for x in v.vlastnosti]
        t += (vl or ["Stroj z vzorce žádnou vlastnost neodvodil. Doplní pojistný matematik, jestli nějakou chce dokázat."]) + [""]
        t += ["## Kontrolní příklady", "", "Očekávané hodnoty spočítal stávající kód. Příklady jsou z obou stran každé hranice a pro každou",
              "větev výpočtu, kterou se podařilo vyvolat.", ""]
        for v in self.vypocty: t += self._priklady(v)
        return "\n".join(t).rstrip() + "\n"

    def _priklady(self, v) -> list[str]:
        hl = [self.sloupce[n] for n, _ in v.model.vstupy] + (["rok"] if v.rada else []) + ["očekáváno Kč"]
        ven = [f"Výpočet: `{v.jmeno}`", "", "| " + " | ".join(hl) + " |", "|---" * len(hl) + "|"]
        for vstup, rok, h in v.priklady:
            b = [self._bunka(n, t, x) for (n, t), x in zip(v.model.vstupy, vstup)]
            ven.append("| " + " | ".join(b + ([str(rok)] if v.rada else []) + ["ODMÍTNOUT" if h is None else castka(h)]) + " |")
        return ven + [""]

    @staticmethod
    def _bunka(n, t, x):
        if t == "bool": return "ano" if x == "true" else "ne"
        if t in NECELE: return castka(Fraction(x)) if n.endswith("Kc") else cislo(Fraction(x)).replace("−", "-")
        return x


def _zaokrouhleni(v):
    """(jméno hodnoty, uzel zaokrouhlení, počítá se z ní dál?, zaokrouhlovaný výraz, když to není celá hodnota)."""
    ven = []
    def z_vyrazu(jm, e, dal, zap):
        fronta, videno = [e], set()
        while fronta:
            x = fronta.pop(0)
            if x.id in videno: continue
            videno.add(x.id)
            if x.op == "zaokr": ven.append((jm, x, dal or x is not e, None if x is e else zap.x(x.a[0])))
            fronta += V.deti(x)
    def rozsah(zap, r, vysledne):
        for p in sorted([*r.definice, *r.smycky], key=lambda p: p.poradi):
            if id(p) not in zap.potreba: continue
            if isinstance(p, Smycka):
                rozsah(zap, p.telo, vysledne)
                for s in p.stavy:
                    if id(s) in zap.potreba: z_vyrazu(zap.jmena[s], s.clen if s.clen is not None else s.dalsi, id(s) not in vysledne and zap.jmena[s] not in v.vysledna, zap)
            else: z_vyrazu(zap.jmena[p], p.vyraz, id(p) not in vysledne and zap.jmena[p] not in v.vysledna, zap)
    e = v.model.vysledek
    vysledne = {id(x.a[0]) for x in [e, *([e.a[1], e.a[2]] if e.op == "kdyz" else [])] if x.op in ("def", "sek")}
    videne = []
    fronta = list(v.zapis.volane)
    while fronta:
        f = fronta.pop(0)
        if f in videne: continue
        videne.append(f)
        z = Zapis(v.model, f.rozsah, [f.vysledek])
        rozsah(z, f.rozsah, set())
        z_vyrazu(f.jmeno, f.vysledek, True, z)
        fronta += z.volane
    rozsah(v.zapis, v.model.rozsah, vysledne)
    z_vyrazu(v.jmeno, e, False, v.zapis)
    return ven
