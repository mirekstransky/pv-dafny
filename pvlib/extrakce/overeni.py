"""Obrácený stupeň: vzorce napíše AI česky a stroj je jen ověří proti původnímu programu.

Stroj kódu nemusí rozumět. Český text přečte samostatná čtečka (cteni.py) a co z něj vyjde, se porovná
s tím, co spočítá původní přeložený program. Vstupy hledá stroj přímo na programu (zkousky.py):

  - každá větev použitých metod se musí spustit (nebo ji potvrdí člověk),
  - každá část textu se musí při zkouškách použít,
  - každé číslo v textu musí být v původním kódu, jinak ho text musí zvlášť přiznat,
  - do programu se vkládají chyby; kterých by si zkoušky nevšimly, to stojí v poznámkách,
  - nakonec se zkouší i vstupy, které AI při psaní neviděla (jiné semínko).
"""
from __future__ import annotations

import itertools
import re
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from .. import Chyba
from . import cteni, doplneni, preklad, vyrazy as V, zapis, zkousky
from .most import Most
from .strojova import _ma_byt, _spust_stary_kod, _ukaz, rozloz
from .vykladac import Vykladac, holy_typ, prvek_typ, typy_ntice
from .vypocet import BezVelikosti, DataChyba

SEMINKO, PREVZETI = 1, 90001              # první vidí AI, druhé až při převzetí
PRACE = 10_000_000                        # kolik výrazů smí čtečka při porovnání vyhodnotit
PRACE_VSTUPU = 100_000                    # delší výpočet podle textu se vynechá a v poznámkách se to řekne
NEJMENE = 300                             # tolik vstupů se porovná vždycky
OTOCENI = 80                              # kolik kombinací se zkusí při hledání, jestli rozdíl způsobila jen přesnost
NEUMIM = re.compile(r"\s*Neumím:\s*(.+)", re.S)
ODDILY = ["## Co se počítá", "## Vzorec", "### Data, která výpočet načítá", "### Pevné tabulky v kódu", "### Pomocné funkce", "### Postup",
          "### Čísla, která v kódu nejsou", "## Vstupy a jejich rozsahy", "## Nedosažitelné větve"]


def soubor_vzorce(koren: Path, jmeno: str) -> Path: return koren / "extrakce" / f"{jmeno}-vzorec.md"


class Nesedi(Chyba):
    """Text neprošel. Zpráva je napsaná tak, aby podle ní šel opravit."""


def _hodnota(h, t: str = "", typy: dict | None = None):
    """Data ze starého programu (JSON) na hodnoty, se kterými počítá čtečka. `t` je typ v C#: jsou v něm jména údajů ntice."""
    if h is None or isinstance(h, bool): return h
    if isinstance(h, str): return cteni.cislo(h.replace(".", ","))
    t, typy = holy_typ(t), typy or {}
    if isinstance(h, list): return [_hodnota(x, prvek_typ(t), typy) for x in h]
    if "s" in h: return h["s"]
    if "d" in h: return int(h["d"])
    if "f" in h: return cteni._uklid(Decimal(h["f"]))
    if "slovnik" in h:
        klic = lambda k: tuple(_hodnota(x) for x in k["zaznam"].values()) if isinstance(k, dict) and "zaznam" in k else _hodnota(k)
        d = {klic(k): _hodnota(x, prvek_typ(t), typy) for k, x in h["slovnik"]}
        return BezVelikosti({k.upper(): x for k, x in d.items()}) if h.get("bezVelikosti") else d
    if t.startswith("("):                       # pojmenovaná ntice: za běhu jsou údaje jen Item1, Item2…
        casti = list(typy_ntice(t).items())
        if len(casti) == len(h["zaznam"]): return {jm: _hodnota(x, typ, typy) for (jm, typ), x in zip(casti, h["zaznam"].values())}
    pole = typy.get(t, {}).get("pole", {})
    return {k: _hodnota(x, pole.get(k, {}).get("t", ""), typy) for k, x in h["zaznam"].items()}


class Program:
    """Původní program, jeho kopie s měřením a všechno, co se o něm dá zjistit bez výkladu."""

    def __init__(self, koren: Path, dotnet: str, adapter: Path, trida: str, data: Path, jmeno: str, zadani: list[str], build: Path | None = None,
                 hotove: bool = False, kultura: str = preklad.KULTURA):
        self.koren, self.jmeno, self.trida, self.data, self.vypocty, self.kultura = koren, jmeno, trida, data, rozloz(zadani), kultura
        dll, adll = preklad.knihovny(koren, adapter) if hotove else preklad.sestav(koren, dotnet, adapter)
        build = build or koren / "build"
        build.mkdir(parents=True, exist_ok=True)
        z = preklad.zadani(koren, dotnet, adapter, build, jmeno)
        self.strom = preklad.strom(dotnet, dll, z, build / f"rozbor-{jmeno}.json")
        hlavicky = []
        for v in self.vypocty:
            try: h = zkousky.vstupy_metody(self.strom, trida, v.metoda)
            except zkousky.Neznamy as e: raise Chyba(f"{v.jmeno}: {e}.") from None
            if h is None: raise Chyba(f"adaptér {trida} nemá metodu {v.metoda}")
            if h not in hlavicky: hlavicky.append(h)
        if len(hlavicky) > 1: raise Chyba("Metody adaptéru mají různé vstupy; zadej každou zvlášť.")
        self.vstupy = hlavicky[0]
        kopie, self.mapa = preklad.s_merenim(dotnet, dll, z, adll, build / f"zkousky-{jmeno}")
        self.most = _spust_stary_kod(dotnet, dll, adll, trida, data, kultura)
        try:
            self.zkousky = zkousky.Zkousky(Most(dotnet, dll, kopie, trida, data, kultura), self.mapa, self.strom, trida, list(dict.fromkeys(v.metoda for v in self.vypocty)), self.vstupy)
        except BaseException:
            self.most.zavri()
            raise
        zdroje = {self.strom["metody"][k]["soubor"] for k in self.zkousky.pouzite}
        self.zdrojaky = sorted(zdroje, key=lambda s: ("Adapter" in s, s))
        text = "\n".join((koren / s).read_text(encoding="utf-8-sig") for s in {k["soubor"] for k in self.strom["konstanty"]})
        self.slova = set(re.findall(r"\w+", text))
        self.dvojkove = bool(re.search(r"\b(double|float|Math\.(Pow|Exp|Log|Sqrt))\b", text))
        self.cisla = {Fraction(k["hodnota"]) for k in self.strom["konstanty"] if k["cislo"]} | {Fraction(0), Fraction(1)}
        self.texty = {k["hodnota"] for k in self.strom["konstanty"] if not k["cislo"]} | {""}

    def zavri(self):
        self.most.zavri()
        self.zkousky.zavri()

    def spocti(self, v, vstupy: list) -> list: return [_ma_byt(h) for h in self.most.volej(v.metoda, vstupy)]

    # -- data -----------------------------------------------------------------------------------

    def zdroj(self, kratke: str, plne: str, parametru: int) -> dict:
        """Odkud text bere data: pole, které program drží, nebo metoda, která je čte. Metoda, která počítá, to být nesmí."""
        typ, _, jm = plne.rpartition(".")
        pole = self.strom["typy"].get(typ, {}).get("pole", {})
        if jm in pole:
            if pole[jm].get("getter"): raise Nesedi(f"`{plne}` je vypočtená vlastnost, ne data; rozepiš, jak se počítá.")
            return {"kratke": kratke, "druh": "pole", "typ": typ, "jmeno": jm, "t": pole[jm]["t"]}
        w = Vykladac(self.strom)
        metody = [k for k, m in self.strom["metody"].items() if m["typ"] == typ and m["jmeno"] == jm and len(m["param"]) == parametru]
        if not metody: raise Nesedi(f"`{plne}` v kódu není. Čekám celé jméno pole (nebo metody, která čte data) i s názvem třídy a prostoru jmen.")
        if self.strom["metody"][metody[0]]["telo"] and not w.je_io(metody[0]): raise Nesedi(f"`{plne}` data nečte, ale počítá; rozepiš, co počítá.")
        return {"kratke": kratke, "druh": "metoda", "typ": typ, "jmeno": jm, "t": self.strom["metody"][metody[0]]["vraci"]}

    def text(self, md: str) -> cteni.Text:
        """Přečte text a napojí jeho zdroje dat na program."""
        self.most.zdroje, zdroje = {}, {}
        for m in re.finditer(r"^`(\w+)(?:\((.*?)\))?`[^`\n]*? v kódu `([^`]+)`", cteni._oddil(md, "### Data, která výpočet načítá"), re.M):
            kratke, par = m[1], [p for p in (m[2] or "").split(";") if p.strip()]
            self.most.zdroje[kratke] = self.zdroj(kratke, m[3], len(par))
            pamet: dict = {}

            def vezmi(*arg, jm=kratke, pamet=pamet):
                if arg not in pamet:
                    try: pamet[arg] = _hodnota(self.most.data(jm, arg), self.most.zdroje[jm]["t"], self.strom["typy"])
                    except DataChyba: pamet[arg] = DataChyba
                if pamet[arg] is DataChyba: raise cteni.Odmitnout("data")
                return pamet[arg]
            zdroje[kratke] = vezmi
        return cteni.Text(md, zdroje, lambda jm: (self.data / jm).read_text(encoding="utf-8-sig").splitlines())

    def ukazka(self, kratke: str) -> str:
        """Jak vypadá zdroj dat ve čtečce (pár prvních záznamů), ať jde poznat, jak se na něj ptát."""
        z = self.most.zdroje[kratke]
        if z["druh"] == "metoda": return "metoda; výsledek závisí na údajích v závorce"
        try: h = _hodnota(self.most.data(kratke, ()), z["t"], self.strom["typy"])
        except (DataChyba, Chyba) as e: return f"nejde přečíst: {e}"
        return _popis_dat(h)


def _popis_dat(h, hloubka=0) -> str:
    if isinstance(h, dict):
        tabulka = isinstance(h, BezVelikosti) or not all(isinstance(k, str) and re.fullmatch(r"[A-Za-z_]\w*", k) for k in h) or hloubka == 0
        polozky = list(h.items())[:2 if tabulka else 30]
        ven = ("; " if tabulka else "; ").join(f"{_popis_dat(k, 1)}{': ' if tabulka else ' = '}{_popis_dat(x, hloubka + 1)}" if tabulka else f"{k} = {_popis_dat(x, hloubka + 1)}" for k, x in polozky)
        return ("tabulka " if hloubka == 0 else "") + "{" + ven + ("; …" if len(h) > len(polozky) else "") + "}" + (f" ({len(h)} klíčů)" if tabulka else "")
    if isinstance(h, list): return ("řada " if hloubka == 0 else "") + "[" + "; ".join(_popis_dat(x, hloubka + 1) for x in h[:2]) + ("; …" if len(h) > 2 else "") + "]" + (f" ({len(h)} hodnot)" if hloubka < 2 else "")
    if isinstance(h, tuple): return "(" + "; ".join(_popis_dat(x, 2) for x in h) + ")"
    if h is None: return "nic"
    if isinstance(h, bool): return "ano" if h else "ne"
    return f"„{h}“" if isinstance(h, str) else zapis.cislo(Fraction(h))


# -- co text říká a odkud to má -------------------------------------------------------------------

def _uzly(e):
    fronta = [e]
    while fronta:
        x = fronta.pop()
        if isinstance(x, (tuple, list)):
            if isinstance(x, tuple) and x and isinstance(x[0], str): yield x
            fronta += [y for y in x if isinstance(y, (tuple, list, dict))]
        elif isinstance(x, dict): fronta += x.values()


def _konstanty(text: cteni.Text) -> list[tuple[str, tuple]]:
    """(věta, uzel) pro každé číslo a text napsané ve specifikaci."""
    return [(veta, u) for veta, e in text.vyrazy for u in _uzly(e) if u[0] == "konst" and u[1] is not None and not isinstance(u[1], bool)]


def _pocty_mist(text: cteni.Text):
    for veta, e in text.vyrazy:
        for u in _uzly(e):
            if u[0] == "zaokr": yield veta, u[2]
    for b in _bloky(text):
        for _, h in _jmena_hodnot(b):
            if h.zaokr: yield "zaokrouhleno na konci řádku", h.zaokr[0]


def _bloky(text):
    fronta = [p.blok for p in [*text.postupy.values(), *(p for _, p in text.funkce.values())] if p is not None]
    while fronta:
        b = fronta.pop()
        yield b
        fronta += [q.telo for q in b.smycky if q.telo is not None]


def _jmena_hodnot(b):
    yield from b.hodnoty.items()
    for jm, z in b.zacatky.items(): yield from ((jm, h) for _, h in z)
    for jm, (_, _, h) in b.kroky.items(): yield jm, h


def _over_puvod(program: Program, text: cteni.Text, md: str) -> list[str]:
    priznana = {Fraction(cteni.cislo(m[1])) for m in re.finditer(r"^- `(−?[\d ,]+)`: \S", cteni._oddil(md, "### Čísla, která v kódu nejsou"), re.M)}
    priznane = set(re.findall(r"^- „([^“]*)“: \S", cteni._oddil(md, "### Čísla, která v kódu nejsou"), re.M))
    chyby = []
    mista = [(veta, m) for veta, m in _pocty_mist(text) if m]
    for veta, h in [(v, u[1]) for v, u in _konstanty(text)] + mista:
        if isinstance(h, str):
            if h not in priznane and h not in program.texty and h not in program.slova and h.upper() not in {t.upper() for t in program.texty | program.slova} and h not in program.zkousky.v_pameti["texty"]:
                chyby.append(f"text „{h}“ v původním kódu ani v datech není („{veta[:90]}“)")
        elif Fraction(h) not in program.cisla and Fraction(h) not in priznana:
            chyby.append(f"číslo {zapis.cislo(Fraction(h))} v původním kódu není („{veta[:90]}“)")
    return list(dict.fromkeys(chyby))


# -- porovnání --------------------------------------------------------------------------------------

def _vstup(program: Program, x: list[str]) -> dict:
    return {n: h if t == "string" else h == "true" if t == "bool" else int(h) if t in V.CELE else cteni.cislo(h.replace(".", ",")) for (n, t), h in zip(program.vstupy, x)}


def _z_textu(text: cteni.Text, v, vstup: dict):
    text.kroku = 0
    try: h = text.spocti(v.jmeno, vstup, None, v.prvni_rok)
    except cteni.Odmitnout as e:
        text.duvod = str(e)
        return None
    except RecursionError: raise cteni.Neprectu("výpočet podle textu se nezastaví") from None
    return h if isinstance(h, list) else [h]


def _shoda(ma, vyslo, eps=Fraction(1, 10 ** 12)) -> bool:
    if ma is None or vyslo is None: return ma is vyslo
    return len(ma) == len(vyslo) and all(cteni._ciselne(b) and abs(Fraction(b) - a) <= eps * (1 + abs(a)) for a, b in zip(ma, vyslo))


class Presnost:
    """Rozdíly, které způsobila jen konečná přesnost čísel starého programu, a doklad, že to nejsou špatně opsaná pravidla."""

    def __init__(self, program: Program):
        self.eps = Decimal("1e-10") if program.dvojkove else Decimal("1e-18")
        self.shoda = Fraction(1, 10 ** 9) if program.dvojkove else Fraction(1, 10 ** 12)
        self.pro: dict = {}
        self.proti: dict = {}
        self.pocet, self.nejvic, self.priklad = 0, Fraction(0), None

    def projdi(self, text, v, vstup, ma):
        """Zopakuje výpočet a otáčí rozhodnutí, u kterých byla hodnota na hraně. Vrátí otočená, None = přesností to není."""
        fronta, videne = [()], {()}
        for _ in range(OTOCENI):
            if not fronta: return None
            otoc = fronta.pop(0)
            text.sledovat = s = cteni.Sledovani(self.eps, otoc)
            try: h = _z_textu(text, v, vstup)
            finally: text.sledovat = None
            if otoc and _shoda(ma, h, self.shoda): return [s.hrany[i] for i in otoc if i < len(s.hrany)]
            for i in range(max(otoc, default=-1) + 1, min(len(s.hrany), 400)):
                if (*otoc, i) not in videne and len(otoc) < 5: videne.add((*otoc, i)); fronta.append((*otoc, i))
        return None

    def zapis(self, otocena):
        self.pocet += 1
        for druh, presne in otocena:
            if presne: self.proti[druh] = self.proti.get(druh, 0) + 1

    def over_hrany(self, text, v, vzorek):
        """Hodnota přesně na hraně, která se shoduje s programem a otočená by se neshodovala, svědčí pro pravidlo v textu."""
        for vstup, ma in vzorek:
            text.sledovat = s = cteni.Sledovani(self.eps)
            try: _z_textu(text, v, vstup)
            finally: text.sledovat = None
            for i, (druh, presne) in enumerate(s.hrany[:30]):
                if not presne or self.pro.get(druh, 0) > 3 * self.proti.get(druh, 0) + 3: continue
                text.sledovat = cteni.Sledovani(self.eps, (i,))
                try: h = _z_textu(text, v, vstup)
                finally: text.sledovat = None
                if not _shoda(ma, h, self.shoda): self.pro[druh] = self.pro.get(druh, 0) + 1

    def pochybne(self) -> list:
        """Pravidla, u kterých hodnoty přesně na hraně mluví spíš proti textu."""
        kolikrat = Fraction(1, 3) if self.eps > Decimal("1e-15") else 3
        return [d for d, n in self.proti.items() if self.pro.get(d, 0) < max(1, kolikrat * n)]


class Zprava:
    """Co ověření zjistilo. Text se smí vydat, jen když jsou `chyby` prázdné a žádná větev nechybí."""
    def __init__(self):
        self.chyby: list[str] = []
        self.nespustene: list[dict] = []
        self.vady: list[dict] = []
        self.bez_vlivu: list[str] = []
        self.zkouseno: dict[str, tuple[int, int]] = {}      # výpočet → (vstupů, platných)
        self.vyzkousene: list = []                          # (vstup, {výpočet: hodnoty nebo None}, sedí přesně?)
        self.presnost: Presnost | None = None
        self.data: dict[str, str] = {}
        self.zadanych = self.vynechanych = 0


def over(program: Program, md: str, zadane=None, seminko: int = SEMINKO, vady: bool = True) -> Zprava:
    """Porovná český text s původním programem. Nic nezapisuje."""
    z = Zprava()
    if m := NEUMIM.match(md): raise Chyba("AI napsala, že to neumí: " + " ".join(m[1].split())[:600])
    cizi = [r for r in re.findall(r"^#{1,6} .*$", re.sub(r"^```.*?^```", "", md, flags=re.S | re.M), re.M) if r.strip() not in ODDILY]
    if cizi: z.chyby.append(f"nadpis „{cizi[0]}“ sem nepatří; povolené: " + ", ".join(ODDILY))
    try: text = program.text(md)
    except Nesedi as e:
        z.chyby.append(str(e))
        return z
    z.data = {jm: program.ukazka(jm) for jm in program.most.zdroje}
    z.chyby += [f"téhle větě čtečka nerozumí: „{t[:300]}“" for t in text.neprectene]
    jmena = [n for n, _ in program.vstupy]
    if sorted(text.nazvy) != sorted(jmena): z.chyby.append(f"tabulka v oddílu „Vstupy a jejich rozsahy“ má mít řádek pro každý vstup: {', '.join(jmena)}; má: {', '.join(text.nazvy) or 'nic'}")
    if z.chyby: return z
    z.chyby += [f"nenašla jsem výsledek `{v.jmeno}`; na konci postupu čekám řádek „{v.jmeno} = …“ (u řady „{v.jmeno} v roce rok = …“)" for v in program.vypocty if not text.cte(v.jmeno)]
    z.chyby += _over_puvod(program, text, md)
    if z.chyby: return z

    zadane = doplneni.na_vstupy(zadane, program.vstupy)
    z.zadanych = len(zadane)
    meze = {n: tuple(m) for n, m in text.meze.items()}
    nalez = program.zkousky.hledej(seminko, zadane, meze)
    # napřed vstupy, které ukázaly něco nového, pak ostatní rovnoměrně
    nove, ostatni = [h["vstup"] for h in nalez["h"] if h["nove"]], [h for h in nalez["h"] if not h["nove"]]
    platne, neplatne = [h["vstup"] for h in ostatni if h["platny"]], [h["vstup"] for h in ostatni if not h["platny"]]
    poradi = nove + [x for dvojice in itertools.zip_longest(platne[::2], platne[1::2], neplatne) for x in dvojice if x is not None]
    z.nespustene = nalez["nespustene"]
    ma_byt = {v.jmeno: program.spocti(v, poradi) for v in program.vypocty}
    if not any(h is not None for h in ma_byt[program.vypocty[0].jmeno]):
        z.chyby.append(f"mezi {len(poradi)} zkoušenými vstupy program žádný nepřijal; napiš pár platných do souboru se vstupy")
        return z

    presnost = z.presnost = Presnost(program)
    stopy: dict = {}
    text.prace = 0
    strop = _strop(program, text, platne)
    rozdily, presne, zkouseno, vynechane = [], {}, len(poradi), []
    for i, x in enumerate(poradi):
        if i >= max(NEJMENE, len(nove) + len(zadane)) and text.prace > PRACE:
            zkouseno = i
            break
        if text.prace > 6 * PRACE:
            z.chyby.append(f"počítání podle textu trvá moc dlouho: porovnalo se jen {i} vstupů. Vynech vstupy s extrémně dlouhým výpočtem, nebo vzorec zapiš úsporněji")
            return z
        vstup, sedi = _vstup(program, x), True
        for v in program.vypocty:
            ma = ma_byt[v.jmeno][i]
            text.stopa, text.strop = set(), text.prace + strop
            try: vyslo = _z_textu(text, v, vstup)
            except cteni.Dlouhe:
                vynechane.append(x)
                break
            except cteni.Neprectu as e:
                z.chyby.append(f"`{v.jmeno}` nejde podle textu spočítat ({e}) pro vstup {_ukaz_vstup(program, x)}")
                return z
            finally: stopa, text.stopa, text.strop = text.stopa, None, None
            for s in stopa:
                if len(k := stopy.setdefault(s, [])) < 40: k.append((v, x))
            if _shoda(ma, vyslo): continue
            sedi = False
            otocena = presnost.projdi(text, v, vstup, ma)
            if otocena is None:
                if vyslo is None: _z_textu(text, v, vstup)
                rozdily.append((v, x, ma, vyslo, "" if vyslo is not None else f" ({text.duvod})"))
            else:
                presnost.zapis(otocena)
                if ma and vyslo:
                    r = max((abs(a - Fraction(b)) for a, b in zip(ma, vyslo)), default=Fraction(0))
                    if r > presnost.nejvic: presnost.nejvic, presnost.priklad = r, (v, x, ma, vyslo)
        if vynechane and vynechane[-1] is x: continue
        presne[i] = sedi
        if len(rozdily) >= 30: break
    if rozdily:
        z.chyby.append(_popis_rozdilu(program, rozdily, i + 1))
        return z
    vzorek = [(v, _vstup(program, x), ma_byt[v.jmeno][i]) for i, x in enumerate(poradi[:zkouseno]) if presne.get(i) for v in program.vypocty]
    if presnost.proti:
        for v in program.vypocty: presnost.over_hrany(text, v, [(x, ma) for w, x, ma in vzorek[:1500] if w is v])
    for druh, pravidlo in presnost.pochybne():
        z.chyby.append(f"{druh} („{_slovy(pravidlo)}“): u hodnot přesně na hraně vychází programu opačný výsledek; zkontroluj směr zaokrouhlení nebo znaménko")
    z.vyzkousene = [(x, {v.jmeno: ma_byt[v.jmeno][i] for v in program.vypocty}, presne[i]) for i, x in enumerate(poradi[:zkouseno]) if i in presne]
    z.zkouseno = {v.jmeno: (len(presne), sum(ma_byt[v.jmeno][i] is not None for i in presne)) for v in program.vypocty}
    z.vynechanych = len(vynechane)
    z.nespustene = program.zkousky.nespustene([x for x, _, _ in z.vyzkousene])       # počítá se jen to, co se opravdu porovnalo
    if vynechane and len(vynechane) * 5 > len(presne): z.chyby.append(f"výpočet podle textu trval u {len(vynechane)} vstupů moc dlouho (například {_ukaz_vstup(program, vynechane[0])}); zapiš vzorec úsporněji")
    if z.chyby: return z
    _co_text_neukazal(program, text, stopy, z)
    if vady:
        z.vady = program.zkousky.vady([x for x, _, _ in z.vyzkousene])
    return z


def _strop(program, text, platne) -> int:
    """Kolik výrazů smí výpočet na jednom vstupu vyhodnotit: dvacetkrát víc než obvyklý vstup, aby zkoušky nezdržel třeba rok 9999."""
    obvykle = []
    for x in platne[:20]:
        for v in program.vypocty:
            text.prace, text.strop = 0, 20 * PRACE_VSTUPU
            try: _z_textu(text, v, _vstup(program, x))
            except cteni.Neprectu: pass
            finally: text.strop = None
            obvykle.append(text.prace)
    text.prace = 0
    return max(PRACE_VSTUPU, 20 * sorted(obvykle)[len(obvykle) // 2] if obvykle else 0)


def _slovy(p) -> str: return next((k for k, s in cteni.SMERY.items() if s == p), p)


def _ukaz_vstup(program, x) -> str: return ", ".join(f"{n} = {h or '(prázdný text)'}" for (n, _), h in zip(program.vstupy, x))


def _popis_rozdilu(program, rozdily, zkouseno) -> str:
    """Pár co nejjednodušších příkladů, kde text říká něco jiného než program."""
    ven, videne = [f"text dává jiný výsledek než program ({len(rozdily)}× na prvních {zkouseno} vstupech). Příklady:"], set()
    for v, x, ma, vyslo, duvod in sorted(rozdily, key=lambda r: (r[2] is None or r[3] is None, len(" ".join(r[1])))):
        klic = v.jmeno, ma is None, vyslo is None
        if klic in videne and len(videne) > 1 or tuple(x) in videne or len(ven) > 6: continue
        videne |= {klic, tuple(x)}
        ukaz = lambda h: _ukaz([Fraction(y) for y in h]) if h is not None and all(map(cteni._ciselne, h)) else _ukaz(None) if h is None else repr(h)[:80]
        kde = ""
        if ma and vyslo and len(ma) > 1:
            i = next((i for i, (a, b) in enumerate(zip(ma, vyslo)) if not _shoda([a], [b])), min(len(ma), len(vyslo)))
            kde = f" (první rozdíl na pozici {i}: program {_ukaz(ma[i:i + 1])}, text {_ukaz([Fraction(y) for y in vyslo[i:i + 1]])}; hodnot {len(ma)} a {len(vyslo)})"
        ven.append(f"    {v.jmeno}: {_ukaz_vstup(program, x)}\n      program: {ukaz(ma)}\n      text:    {ukaz(vyslo)}{duvod}{kde}")
    return "\n".join(ven)


def _co_text_neukazal(program, text, stopy, z: Zprava):
    """Část textu, kterou žádný vstup nepoužil, nikdo neověřil; číslo, které nic nezmění, stojí za pozornost."""
    for veta, e in text.vyrazy:
        for u in _uzly(e):
            if u[0] == "kdyz":
                for c, co in ((True, "první možnost (podmínka platí)"), (False, "část za „jinak“")):
                    if (id(u), c) not in stopy: z.chyby.append(f"ve větě „{veta[:140]}“ se nikdy nepoužila {co}; buď ji vyhoď, nebo přidej vstup, který ji použije")
    for b in _bloky(text):
        for jm, h in _jmena_hodnot(b):
            for i in range(len(h.vetve)) if len(h.vetve) > 1 else ():
                if (id(h), i) not in stopy: z.chyby.append(f"`{jm}`: {i + 1}. větev z {len(h.vetve)} se nikdy nepoužila; buď ji vyhoď (a zapiš ji do oddílu „Nedosažitelné větve“), nebo přidej vstup, který ji použije")
    for t, jm in text.cisla_tabulek.items():
        r = text.tabulky[jm]
        klice = list(r) if isinstance(r, dict) else range(len(r))
        if any(isinstance(s, tuple) and s[0] == t for s in stopy):
            nectene = [k for k in klice if (t, k) not in stopy]
            if nectene: z.chyby.append(f"tabulka {jm}: řádky {', '.join(str(k) for k in nectene[:12])} žádný vstup nepoužil. Když je tabulka v poli programu, uveď ji raději v oddílu „Data, která výpočet načítá“.")
    z.bez_vlivu = [f"„{u[1] if isinstance(u[1], str) else zapis.cislo(Fraction(u[1]))}“ ve větě „{veta[:120]}“" for veta, u in _konstanty(text) if id(u) not in stopy and u[1] != "" and not _v_rozsahu(text, veta)]


def _v_rozsahu(text, veta) -> bool: return any(veta in map(str, m) for m in text.meze.values())


# -- hotová specifikace --------------------------------------------------------------------------------

def vyber_priklady(program: Program, z: Zprava) -> dict[str, list]:
    """Kontrolní příklady: běžné případy, a pak ty, na kterých se pozná chyba vložená do programu."""
    dobre = [(x, h) for x, h, presne in z.vyzkousene if presne]
    platne = [x for x, h in dobre if all(y is not None for y in h.values())]
    podle = {tuple(x): h for x, h in dobre}
    vybrane = platne[:5]
    zbytek = [x for x, _ in dobre]
    for _ in range(2):                                          # podruhé už jen z vybraných: co stihne jeden vstup, nemusí druhý
        vady = program.zkousky.vady(zbytek)
        zbytek = [zbytek[i] for i in sorted({v["nalez"] for v in vady if v["nalez"] >= 0})]
    vybrane += [x for x in zbytek if x not in vybrane]
    if not any(podle[tuple(x)][program.vypocty[0].jmeno] is None for x in vybrane): vybrane += [x for x, h in dobre if h[program.vypocty[0].jmeno] is None][:2]
    vybrane.sort(key=lambda x: podle[tuple(x)][program.vypocty[0].jmeno] is None)
    ven = {}
    for v in program.vypocty:
        rada = any(h[v.jmeno] is not None and len(h[v.jmeno]) != 1 for _, h in dobre)
        radky = []
        for poradi, x in enumerate(vybrane):
            h = podle[tuple(x)][v.jmeno]
            if not rada: radky.append((x, None, h and h[0])); continue
            if h is None: radky.append((x, v.prvni_rok, None)); continue
            n = len(h)
            roky = {0, n // 2, n - 1} | ({1, 2, n // 4, 3 * n // 4, n - 2} if poradi < 3 else set())
            radky += [(x, i + v.prvni_rok, h[i]) for i in sorted(roky) if 0 <= i < n]
            if poradi == 0: radky.append((x, n + v.prvni_rok, None))
        ven[v.jmeno] = radky
    return ven


def _oddil(md: str, nadpis: str) -> str: return cteni._oddil(md, nadpis).strip("\n")


def navrhy(md: str) -> dict[tuple[str, int], str]:
    """Proč se podle AI do větve nedá dojít: (jméno souboru, řádek) → důvod. Nic to nepotvrzuje, jen se to nabídne člověku."""
    return {(m[1].rsplit("/", 1)[-1], int(m[2])): m[3].strip()[:280] for m in re.finditer(r"^- `([^`:]+):(\d+)`: (.+)$", cteni._oddil(md, "## Nedosažitelné větve"), re.M)}


def specifikace(program: Program, md: str, z: Zprava, priklady: dict) -> str:
    text = program.text(md)
    autor = ", ".join(s for s in program.zdrojaky if "Adapter" not in s) or program.zdrojaky[0]
    t = [f"# {program.jmeno[:2]} – {program.vypocty[0].jmeno}", "", f"Autor: vzorce zapsala AI z kódu {autor}; stroj je ověřil proti původnímu programu", "Stav: čeká na zpracování", "",
         "Specifikace popisuje, co stávající kód dělá, ne co by dělat měl. Vzorce a rozsahy napsala AI,", "příklady spočítal původní program. Jak se to ověřilo a co ověřit nešlo, je v",
         f"`extrakce/{program.jmeno}-poznamky.md`.", "", "## Co se počítá", ""]
    if uvod := re.split(r"^### ", _oddil(md, "## Co se počítá"), maxsplit=1, flags=re.M)[0].strip(): t += [uvod.strip(), ""]
    t += ["Výpočty: " + ", ".join(f"`{v.jmeno}`" for v in program.vypocty) + ".", "", "## Vzorec", "",
          "Značky jsou jména z kódu. Prázdný součet je 0, prázdný součin 1. Řady se indexují od nuly.", "„Celá část“ znamená useknutí směrem k nule.", ""]
    for n in ODDILY[2:7]:
        if o := _oddil(md, n): t += [n, "", o.strip("\n"), ""]
        if n == ODDILY[2]:
            for jm, u in z.data.items(): t += [f"`{jm}` v době extrakce (závazný je zdroj dat, ne tahle ukázka): {u}", ""]
    t += [ODDILY[7], "", _oddil(md, ODDILY[7]).strip("\n"), "", "Vstup, který některou podmínku nesplňuje, výpočet odmítne a nic nespočítá.", "", "## Zaokrouhlení", ""]
    zaokr = [r.strip() for n in ("### Postup", "### Pomocné funkce") for r in _oddil(md, n).splitlines() if "zaokrouhleno" in r]
    t += (["Zaokrouhluje se jen na těchto místech postupu:", ""] + [f"- `{r}`" for r in zaokr] + ["", "Dál se počítá ze zaokrouhlené hodnoty. Všechno ostatní se počítá přesně."] if zaokr else ["Nikde se nezaokrouhluje; všechno se počítá přesně."])
    t += ["", "## Co musí vždy platit", "", "Stroj z vzorce žádnou vlastnost neodvodil. Doplní pojistný matematik, jestli nějakou chce dokázat.", "",
          "## Kontrolní příklady", "", "Očekávané hodnoty spočítal stávající kód.", ""]
    for v in program.vypocty:
        rada = any(r is not None for _, r, _ in priklady[v.jmeno])
        hl = [text.nazvy[n] for n, _ in program.vstupy] + (["rok"] if rada else []) + ["očekáváno Kč"]
        t += [f"Výpočet: `{v.jmeno}`", "", "| " + " | ".join(hl) + " |", "|---" * len(hl) + "|"]
        for x, rok, h in priklady[v.jmeno]:
            b = [zapis.Specifikace._bunka(n, tp, y) for (n, tp), y in zip(program.vstupy, x)]
            t.append("| " + " | ".join(b + ([str(rok)] if rada else []) + ["ODMÍTNOUT" if h is None else zapis.castka(h)]) + " |")
        t.append("")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(t)).rstrip() + "\n"


def over_hotovou(program: Program, hotova: str, priklady: dict):
    """Celá specifikace se ještě jednou přečte a spočítají se z ní příklady: složením se nic nesmělo změnit."""
    text = program.text(hotova)
    if text.neprectene: raise Chyba(f"hotovou specifikaci čtečka nepřečte: „{text.neprectene[0][:200]}“")
    for v in program.vypocty:
        for (x, rok, h), bunky in zip(priklady[v.jmeno], text.priklady[v.jmeno], strict=True):
            try: vyslo = [text.spocti(v.jmeno, _vstup(program, x), rok, v.prvni_rok)]
            except cteni.Odmitnout: vyslo = None
            if not _shoda(None if h is None else [h], vyslo) or (bunky[-1] == "ODMÍTNOUT") != (h is None): raise Chyba(f"{v.jmeno}: příklad v hotové specifikaci nesedí ({_ukaz_vstup(program, x)}).")


def poznamky(program: Program, zpravy: list[Zprava], md: str, potvrzene: list[dict] = ()) -> str:
    z = zpravy[0]
    prezily = zkousky.prezily(z.vady)
    t = [f"# {program.jmeno[:2]} – poznámky k extrakci, kterou napsala AI", "", f"Zdroj: {', '.join(program.zdrojaky)}", "",
         "Kódu stroj nerozuměl, proto vzorce, rozsahy a popisy napsala AI. Stroj je přečetl a spočítané", "hodnoty porovnal s původním programem. Je to měření, ne důkaz.", "", "## Jak se text ověřil", ""]
    for v in program.vypocty:
        t.append(f"- `{v.jmeno}`: {z.zkouseno[v.jmeno][0]} vstupů ({z.zkouseno[v.jmeno][1]} platných), které AI při psaní mohla vidět, a {sum(y.zkouseno[v.jmeno][0] for y in zpravy[1:])} "
                 "nových při převzetí; všude vyšlo totéž co v programu.")
    if z.zadanych: t.append(f"- Z toho {z.zadanych} vstupů zadala AI nebo člověk (`extrakce/{program.jmeno}-vstupy.csv`).")
    if n := sum(y.vynechanych for y in zpravy): t.append(f"- {n} vstupů se neporovnalo: výpočet podle textu u nich trval moc dlouho (nejspíš nesmyslný rok nebo doba).")
    nejvic = max((y.presnost for y in zpravy), key=lambda p: p.nejvic)
    if n := sum(y.presnost.pocet for y in zpravy):
        t.append(f"- U {n} vstupů se výsledek liší jen kvůli konečné přesnosti čísel ve starém programu (nejvíc o {zapis.cislo(nejvic.nejvic)}): hodnota ležela přesně na hraně "
                 "zaokrouhlení nebo porovnání. Specifikace počítá přesně.")
        if nejvic.priklad: t.append(f"  Příklad: {_ukaz_vstup(program, nejvic.priklad[1])}: program {_ukaz(nejvic.priklad[2])}, přesně {_ukaz([Fraction(y) for y in nejvic.priklad[3]])}.")
    t.append(f"- Původní kód: spustilo se {len(program.zkousky.body) - len(potvrzene)} z {len(program.zkousky.body)} větví" + (". Nespustily se:" if potvrzene else "."))
    t += [f"  - {b['soubor']}, řádek {b['radek']}: {b['popis']} – **potvrdil člověk:** {b['clovek']}" for b in potvrzene]
    doslo = [v for v in z.vady if v["doslo"]]
    t += [f"- Do programu se postupně vložilo {len(doslo)} drobných chyb (jiná hranice, jiné číslo, opačný znak, vynechaná podmínka, jiné zaokrouhlení); zkoušky si všimly {len(doslo) - len(prezily)}.", ""]
    if prezily or z.bez_vlivu:
        t += ["## Tohle zkontroluj očima", "", "Tady by si zkoušky chyby v textu nevšimly. Porovnej tahle místa s kódem.", ""]
        t += [f"- {v['soubor']}, řádek {v['radek']}: {v['popis']} – {v['proc']}" for v in prezily]
        t += [f"- v textu {b}: při zkouškách se nikdy nepoužilo" for b in z.bez_vlivu] + [""]
    if cisla := _oddil(md, ODDILY[6]): t += ["## Čísla, která v kódu nejsou", "", "Přiznala je AI; ověř, že jsou správně.", "", cisla.strip(), ""]
    t += ["## Co stroj nehodnotí", "", "- Jestli je výpočet věcně správně. To pozná jen člověk, který ví, co měl kód dělat."]
    return "\n".join(t) + "\n"
