"""Příkaz `python pv.py rozeber`: strojová extrakce; AI jen tam, kde stroj nestačí.

Specifikaci píše vždycky stroj. AI se pustí jen na výslovné přání a jen pro dvě věci:

--ai     Když stroj některému místu kódu nerozumí, AI ho zapíše jednodušeji (viz
         prepis.py). Model se pak stejně porovná s původním kódem.
--popis  AI pojmenuje, co stroj z kódu neví. Dostane hotovou specifikaci a smí vyplnit jen
         extrakce/NN-nazev-popis.toml: název, úvodní odstavec, význam značek, názvy sloupců
         a komentáře k podezřelým místům. Vzorce, rozsahy ani příklady změnit nemůže.

Obojí se ukládá do repozitáře, takže další spuštění AI nepotřebuje a dá znovu tentýž text.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

from .. import Chyba
from ..retezec import nacti_priklady, najdi, nadpis
from . import prepis, strojova
from .preklad import KULTURA, nazev_kultury

_JMENO = re.compile(r"\d\d-[a-z0-9]+(-[a-z0-9]+)*")


def over_popis(text: str, vysledek: strojova.Vysledek, kde: str) -> dict:
    """Popisy jsou jen text: nic z nich nesmí vypadat jako část specifikace, kterou čte stroj."""
    try: d = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e: raise Chyba(f"{kde}: soubor nejde přečíst jako TOML: {e}") from None
    povolene = {"nazev", "co_se_pocita", "vstupy", "znacky", "podezrele", "dalsi"}
    if set(d) - povolene: raise Chyba(f"{kde}: neznámý klíč {sorted(set(d) - povolene)[0]}.")

    def veta(co, h, delka, radky=False):
        if not isinstance(h, str): raise Chyba(f"{kde}, {co}: čekám text.")
        if len(h) > delka: raise Chyba(f"{kde}, {co}: text je delší než {delka} znaků.")
        if not radky and "\n" in h.strip(): raise Chyba(f"{kde}, {co}: čekám jeden řádek.")
        if re.search(r"^\s*(#|\||```|Výpočet:|Protipříklad:|Platná data:|Neplatná data:)", h, re.M) or "|" in h:
            raise Chyba(f"{kde}, {co}: text nesmí obsahovat nadpis, tabulku ani řádek „Výpočet:“.")
    if "nazev" in d: veta("nazev", d["nazev"], 120)
    if "co_se_pocita" in d: veta("co_se_pocita", d["co_se_pocita"], 1500, radky=True)
    zname = {"vstupy": set(vysledek.vstupy()), "znacky": set(vysledek.znacky()),
             "podezrele": {str(i + 1) for i in range(len(vysledek.nalezy))}}
    for oddil, klice in zname.items():
        o = d.get(oddil, {})
        if not isinstance(o, dict): raise Chyba(f"{kde}: `{oddil}` musí být oddíl.")
        for k, h in o.items():
            if k not in klice: raise Chyba(f"{kde}, [{oddil}]: „{k}“ ve specifikaci není.")
            veta(f"[{oddil}] {k}", h, 600 if oddil == "podezrele" else 40 if oddil == "vstupy" else 200)
    for n, h in (d.get("vstupy") or {}).items():
        jednotka = strojova.zapis.sloupec(n)[-2:]
        if jednotka in ("Kč", " %") and not h.endswith(jednotka): raise Chyba(f"{kde}, [vstupy] {n}: název musí končit „{jednotka.strip()}“ jako vstup.")
    dalsi = d.get("dalsi", [])
    if not isinstance(dalsi, list): raise Chyba(f"{kde}: `dalsi` musí být seznam vět.")
    for i, h in enumerate(dalsi): veta(f"dalsi {i + 1}", h, 800)
    return d


def sablona_popisu(v: strojova.Vysledek) -> str:
    t = ['# Popisy ke strojové extrakci. Výpočet nemění, jen ho vysvětlují.', 'nazev = ""', 'co_se_pocita = """', '"""',
         "# Místa v kódu, kterých si stroj nevšiml (například komentář, který neodpovídá kódu).", "dalsi = []", "", "[vstupy]"]
    t += [f'{n} = "{s}"' for n, s in v.spec.sloupce.items()]
    t += ["", "[znacky]"] + [f'{z} = ""' if re.fullmatch(r"[A-Za-z0-9_]+", z) else f'"{z}" = ""' for z in v.znacky()]
    t += ["", "[podezrele]"] + [f'{i} = ""   # {n["druh"]}' for i, n in enumerate(v.nalezy, 1)]
    return "\n".join(t) + "\n"


ZADANI = """Přečti {spec} a {pozn}. Sestavil je stroj ze starého kódu ({zdroje}); přečti si i ten kód.
Doplň jen soubor {popis}. Nic jiného neměň a nic neopravuj:
- `nazev`: krátký český název metody,
- `co_se_pocita`: dvě až pět vět běžnou řečí, jaký produkt nebo situace to je a co je výsledek; jen to, co z kódu plyne,
- `[vstupy]`: srozumitelné názvy sloupců (jednotku Kč nebo % na konci nech),
- `[znacky]`: ke každé značce pár slov, co znamená; když to z kódu nejde poznat, nech prázdné,
- `[podezrele]`: ke každému číslu jedna až dvě věty, proč na tom záleží, nebo že je to nejspíš záměr,
- `dalsi`: místa, kterých si stroj nevšiml, hlavně kde komentář nebo název říká něco jiného, než kód dělá; s řádkem kódu.
Vzorce, čísla ani rozsahy znovu neopisuj. V textech nepoužívej svislou čáru, nadpisy ani tabulky."""


def prikaz_rozeber(koren: Path, adapter: str, jmeno: str, zadani: list[str], data: str, trida: str | None, popis_ai: bool, kontrola: bool,
                   smi_ai: bool = False, zkus: bool = False, kultura: str = KULTURA) -> int:
    slozka = Path(adapter).resolve()
    if not slozka.is_dir() or koren not in slozka.parents: raise Chyba(f"Čekám složku s projektem adaptéru uvnitř repozitáře, dostal jsem: {adapter}")
    if not _JMENO.fullmatch(jmeno): raise Chyba("Jméno specifikace musí mít tvar NN-nazev bez diakritiky a přípony, například 11-odkupne-tarif.")
    cil, pozn, popis = (koren / p for p in (f"specifikace/{jmeno}.md", f"extrakce/{jmeno}-poznamky.md", f"extrakce/{jmeno}-popis.toml"))
    vypocty = strojova.rozloz(zadani)
    if kultura == "neutralni": kultura = ""
    elif not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*", kultura): raise Chyba(f"Kultura „{kultura}“: čekám například cs-CZ, en-US nebo neutralni.")
    if not kontrola and not zkus:
        if cil.exists(): raise Chyba(f"{cil.relative_to(koren)} už existuje. Jestli pořád odpovídá kódu, ukáže přepínač --kontrola.")
        obsazene = [s.name for s in (koren / "specifikace").glob(f"{jmeno[:2]}-*.md")]
        if obsazene: raise Chyba(f"Číslo {jmeno[:2]} už má specifikace {obsazene[0]}; zvol jiné.")
        existujici = {p["vypocet"] for p in nacti_priklady(koren)} & {v.jmeno for v in vypocty}
        if existujici: raise Chyba(f"Výpočet {sorted(existujici)[0]} už v některé specifikaci je; zvol jiné jméno.")
    elif kontrola and not cil.exists(): raise Chyba(f"{cil.relative_to(koren)} neexistuje, není co kontrolovat.")

    nadpis(f"Strojová extrakce: {slozka.relative_to(koren).as_posix()}")
    print("  Rozebírám kód a porovnávám model se starým kódem. Bez AI, řádově minuta…")
    prepisy = prepis.nacti(koren, jmeno, slozka)
    if prepisy: print(f"  Používám uložený přepis: {', '.join(prepisy)}")

    def rozeber(): return strojova.rozeber(koren, najdi("dotnet"), slozka, trida or f"{slozka.name}.Adapter", koren / data, jmeno, zadani, prepisy=prepisy, kultura=kultura)
    try: v = rozeber()
    except strojova.Nerozumi as e:
        if zkus: raise Chyba(f"{e}\n  Tomuto místu stroj nerozumí.") from None
        if not smi_ai or kontrola:
            raise Chyba(f"{e}\n  Tomuto místu stroj nerozumí, proto nic nezapisuji (nehádám).\n"
                        "  Spusť znovu s --ai: AI zapíše jednodušeji jen tohle místo a stroj výsledek ověří proti původnímu kódu.\n"
                        "  Celou specifikaci napíše AI až příkazem `python pv.py extrahuj` (pomalejší, pokaždé trochu jiná).") from None
        print(f"\n  Stroj nestačí: {e}")
        prepisy = _prepis_ai(koren, slozka, jmeno, zadani, data, trida, prepisy, str(e), kultura)
        nadpis("Stroj ověřuje přepis proti původnímu kódu")
        try: v = rozeber()
        except strojova.Nerozumi as e2: raise Chyba(f"{e2}\n  Ani po přepisu od AI tomuhle místu stroj nerozumí. Zbývá `python pv.py extrahuj`.") from None
        prepis.uloz(koren, jmeno, prepisy)
    for x in v.vypocty: print(f"  {x.jmeno}: {x.zkouseno} vstupů ({x.platnych} platných), 0 rozdílů")
    if any(n["druh"] == "kultura" for n in v.nalezy):
        print(f"\n  POZOR: starý kód se chová jinak podle jazykového nastavení počítače. Tahle specifikace platí pro {nazev_kultury(kultura)}.\n"
              "  Ověř, jakou kulturu má produkční server; jinou zadáš přepínačem --kultura. Podrobnosti jsou v poznámkách.")
    if zkus:
        nadpis("Zkouška prošla")
        print("  Nic se nezapsalo.")
        return 0
    hotovy = over_popis(popis.read_text(encoding="utf-8"), v, f"extrakce/{popis.name}") if popis.is_file() else {}

    if kontrola:
        stejne = cil.read_text(encoding="utf-8") == v.specifikace(hotovy) and pozn.is_file() and pozn.read_text(encoding="utf-8") == v.poznamky(hotovy)
        nadpis("Specifikace odpovídá kódu" if stejne else "Specifikace NEODPOVÍDÁ tomu, co stroj z kódu sestavil teď")
        print("  Znak po znaku stejná." if stejne else "  Změnil se kód, data, popisy, nebo specifikace samotná.")
        return 0 if stejne else 1

    def zapis():
        for s, t in ((cil, v.specifikace(hotovy)), (pozn, v.poznamky(hotovy))):
            s.parent.mkdir(parents=True, exist_ok=True)
            s.write_text(t, encoding="utf-8", newline="\n")
    zapis()
    if popis_ai and not hotovy:
        try: hotovy = _popis_ai(koren, v, cil, pozn, popis)
        except Chyba as e: print(f"\n  Popisy od AI se nepovedly, specifikace zůstává bez nich:\n  {e}")
        else: zapis()
    nadpis("Extrakce hotová")
    print(f"  zapsáno: {cil.relative_to(koren).as_posix()}\n  zapsáno: {pozn.relative_to(koren).as_posix()}")
    print("  Dál:\n    1. přečti poznámky, hlavně podezřelá místa\n"
          f"    2. python pv.py zpracuj {cil.relative_to(koren).as_posix()}\n"
          "    3. python pv.py rozdil <Jednotka>   (musí vyjít nula rozdílů)")
    return 0


def _zadani_cli(adapter: str, jmeno: str, zadani: list[str], data: str, trida: str | None, kultura: str) -> str:
    return " ".join(["python", "pv.py", "rozeber", adapter, "--jako", jmeno, *(f"--vypocet {t}" for t in zadani),
                     *(["--data", data] if data != "data" else []), *(["--trida", trida] if trida else []),
                     *(["--kultura", kultura or "neutralni"] if kultura != KULTURA else []), "--zkus"])


def _prepis_ai(koren: Path, slozka: Path, jmeno: str, zadani: list[str], data: str, trida: str | None, prepisy: dict[str, str], chyba: str, kultura: str) -> dict[str, str]:
    from .. import agenti, prijem
    adapter = slozka.relative_to(koren).as_posix()
    prikaz = agenti._agent(prepis.ZADANI.format(chyba=chyba, slozka=f"extrakce/{jmeno}-prepis", originaly=slozka.parent.relative_to(koren).as_posix() + "/",
                                                prikaz=_zadani_cli(adapter, jmeno, zadani, data, trida, kultura)))
    kopie = agenti._kopie(koren, f"prepis-{jmeno}")
    prepis.zalozit(koren, kopie, jmeno, slozka, prepisy)
    agenti._pust(koren, kopie, "AI zapisuje jednodušeji místo, kterému stroj nerozumí", prikaz)
    zmeny = prijem.zmeny_od_zacatku(kopie)
    if zmeny is None: raise Chyba("Kopii pro AI nejde zkontrolovat (chybí git), přepis nepřebírám.")
    return prepis.prevezmi(koren, kopie, jmeno, slozka, zmeny)


def _popis_ai(koren: Path, v: strojova.Vysledek, cil: Path, pozn: Path, popis: Path) -> dict:
    from .. import agenti, prijem
    rel = {k: p.relative_to(koren).as_posix() for k, p in (("spec", cil), ("pozn", pozn), ("popis", popis))}
    prikaz = agenti._agent(ZADANI.format(zdroje=", ".join(v.zdroje), **rel))
    popis.write_text(sablona_popisu(v), encoding="utf-8", newline="\n")
    try:
        kopie = agenti._kopie(koren, f"popis-{v.jmeno}")
        agenti._pust(koren, kopie, "AI doplňuje názvy a popisy", prikaz)
        zmeny = prijem.zmeny_od_zacatku(kopie)
        if zmeny is None or set(zmeny) != {rel["popis"]}:
            raise Chyba("Agent měl vyplnit jen soubor s popisy, ale výsledek neodpovídá: " + (", ".join(sorted(zmeny or {})) or "nezměnil nic"))
        soubor = kopie / rel["popis"]
        if soubor.is_symlink(): raise Chyba("Soubor s popisy je odkaz; nepřebírám ho.")
        text = soubor.read_text(encoding="utf-8")
        hotovy = over_popis(text, v, rel["popis"])
        popis.write_text(text, encoding="utf-8", newline="\n")
        return hotovy
    except Chyba:
        popis.unlink(missing_ok=True)
        raise
