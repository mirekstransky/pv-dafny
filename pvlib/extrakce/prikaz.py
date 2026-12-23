"""Příkaz `python pv.py rozeber`: strojová extrakce; AI jen tam, kde stroj nestačí.

Specifikaci píše vždycky stroj a vydá ji, jen když se spustila každá větev starého kódu,
nebo když je jisté (či to potvrdil člověk), že na nespuštěné nezáleží. AI se pustí jen na výslovné přání a jen pro dvě věci:

--ai     Když stroj některému místu kódu nerozumí, napíše vzorce česky AI a stroj je jen ověří
         proti původnímu programu (vzorec.py, overeni.py). Když stroj nenajde vstup, který
         spustí některou větev starého kódu, smí ho navrhnout AI (doplneni.py).
--ai-prepis  Starší cesta: AI nesrozumitelné místo jen přepíše jednodušším C# (prepis.py).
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
from . import doplneni, overeni, prepis, strojova, vzorec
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


ZADANI_VSTUPY = """Program (stroj, žádná AI) převedl starý výpočet v C# na model a porovnává je na tisících vstupů.
Tyhle větve starého kódu se mu ale nepodařilo spustit:

{vetve}

Přečti si kód a najdi vstupy, při kterých se spustí. Zapiš je do {soubor}; nic jiného neměň:
- první řádek (názvy vstupů oddělené středníkem) nech, jak je, a pod něj napiš na každý řádek jeden vstup,
- čísla s desetinnou čárkou, ano/ne u přepínačů, texty bez uvozovek; volání je v {adapter}/,
- drž se vstupů, jaké by opravdu mohly přijít (běžné částky, věk a data),
- výsledky nepiš, spočítá je původní program,
- pro větev, do které se žádným vstupem dojít nedá, nepiš nic a napiš do odpovědi, proč to nejde.

Ověř to příkazem:
{prikaz}
Vypíše, které větve ještě chybí."""


def _vstupy_strojem(koren: Path, slozka: Path, jmeno: str, zadani: list[str], data: str, trida: str | None, chybi: list[dict], kultura: str) -> list[list[str]]:
    """Větve, které nenašel ani řešič, zkusí najít hledání přímo na programu (zkousky.py). AI je až další na řadě."""
    try: program = overeni.Program(koren, najdi("dotnet"), slozka, trida or f"{slozka.name}.Adapter", koren / data, jmeno, zadani, hotove=True, kultura=kultura)
    except Chyba: return []                    # kopie s měřením nejde přeložit; nic se neděje, jen se nehledá
    try:
        o = program.zkousky.hledej(overeni.SEMINKO)
        klic = lambda b: (b["soubor"], b["radek"], b["popis"])
        hledane, ven = {klic(b) for b in chybi}, []
        for cislo, x in o["spustil"].items():
            if klic(program.mapa["body"][int(cislo)]) in hledane and x not in ven: ven.append(x)
        return ven
    finally: program.zavri()


def _vypis_vetvi(vetve: list[dict]) -> str: return "\n".join(f"  - {b['soubor']}, řádek {b['radek']}: {b['popis']}" for b in vetve)


def prikaz_rozeber(koren: Path, adapter: str, jmeno: str, zadani: list[str], data: str, trida: str | None, popis_ai: bool, kontrola: bool,
                   smi_ai: bool = False, zkus: bool = False, kultura: str = KULTURA, ai_prepis: bool = False, zkus_vzorec: bool = False) -> int:
    slozka = Path(adapter).resolve()
    if not slozka.is_dir() or koren not in slozka.parents: raise Chyba(f"Čekám složku s projektem adaptéru uvnitř repozitáře, dostal jsem: {adapter}")
    if not _JMENO.fullmatch(jmeno): raise Chyba("Jméno specifikace musí mít tvar NN-nazev bez diakritiky a přípony, například 11-odkupne-tarif.")
    cil, pozn, popis = (koren / p for p in (f"specifikace/{jmeno}.md", f"extrakce/{jmeno}-poznamky.md", f"extrakce/{jmeno}-popis.toml"))
    vypocty = strojova.rozloz(zadani)
    if kultura == "neutralni": kultura = ""
    elif not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*", kultura): raise Chyba(f"Kultura „{kultura}“: čekám například cs-CZ, en-US nebo neutralni.")
    if not kontrola and not zkus and not zkus_vzorec:
        if cil.exists(): raise Chyba(f"{cil.relative_to(koren)} už existuje. Jestli pořád odpovídá kódu, ukáže přepínač --kontrola.")
        obsazene = [s.name for s in (koren / "specifikace").glob(f"{jmeno[:2]}-*.md")]
        if obsazene: raise Chyba(f"Číslo {jmeno[:2]} už má specifikace {obsazene[0]}; zvol jiné.")
        existujici = {p["vypocet"] for p in nacti_priklady(koren)} & {v.jmeno for v in vypocty}
        if existujici: raise Chyba(f"Výpočet {sorted(existujici)[0]} už v některé specifikaci je; zvol jiné jméno.")
    elif kontrola and not zkus_vzorec and not cil.exists(): raise Chyba(f"{cil.relative_to(koren)} neexistuje, není co kontrolovat.")

    # Vzorce, které už AI napsala, se jen znovu ověří: stroj, který kódu nerozumí, by zase skončil odmítnutím.
    napsane = overeni.soubor_vzorce(koren, jmeno)

    def obracene(prace):
        nadpis(f"Vzorce proti původnímu programu: {slozka.relative_to(koren).as_posix()}")
        program = overeni.Program(koren, najdi("dotnet"), slozka, trida or f"{slozka.name}.Adapter", koren / data, jmeno, zadani, kultura=kultura)
        try: return prace(program)
        finally: program.zavri()
    if zkus_vzorec: return obracene(lambda p: vzorec.zkus(p, napsane, doplneni.soubor_vstupu(koren, jmeno)))
    if napsane.is_file() and not zkus:
        try: return obracene(lambda p: vzorec.vydej(koren, p, napsane.read_text(encoding="utf-8-sig"), doplneni.nacti_vstupy(doplneni.soubor_vstupu(koren, jmeno)), kontrola))
        except overeni.Nesedi as e: raise Chyba(f"extrakce/{napsane.name} nesedí s programem:\n{e}\n  Nic nezapisuji. Změnil se kód, data, nebo text?") from None

    nadpis(f"Strojová extrakce: {slozka.relative_to(koren).as_posix()}")
    print("  Rozebírám kód a porovnávám model se starým kódem. Bez AI, řádově minuta…")
    prepisy = prepis.nacti(koren, jmeno, slozka)
    if prepisy: print(f"  Používám uložený přepis: {', '.join(prepisy)}")

    vstupy, vetve = doplneni.soubor_vstupu(koren, jmeno), doplneni.soubor_vetvi(koren, jmeno)
    if vstupy.is_file(): print(f"  Zkouším i vstupy ze souboru extrakce/{vstupy.name}")

    def rozeber():
        return strojova.rozeber(koren, najdi("dotnet"), slozka, trida or f"{slozka.name}.Adapter", koren / data, jmeno, zadani, prepisy=prepisy, kultura=kultura,
                                vlastni=doplneni.nacti_vstupy(vstupy))
    try: v = rozeber()
    except strojova.Nerozumi as e:
        if zkus: raise Chyba(f"{e}\n  Tomuto místu stroj nerozumí.") from None
        if smi_ai and not ai_prepis and not kontrola:
            print(f"\n  Stroj nestačí: {e}")
            prikaz = _zadani_cli(slozka.relative_to(koren).as_posix(), jmeno, zadani, data, trida, kultura).replace("--zkus", "--zkus-vzorec")
            return obracene(lambda p: vzorec.od_ai(koren, p, slozka.relative_to(koren).as_posix(), prikaz))
        if not ai_prepis or kontrola:
            raise Chyba(f"{e}\n  Tomuto místu stroj nerozumí, proto nic nezapisuji (nehádám).\n"
                        "  Spusť znovu s --ai: vzorce napíše česky AI a stroj je ověří proti původnímu programu.\n"
                        "  Celou specifikaci napíše AI až příkazem `python pv.py extrahuj` (pomalejší, pokaždé trochu jiná).") from None
        print(f"\n  Stroj nestačí: {e}")
        prepisy = _prepis_ai(koren, slozka, jmeno, zadani, data, trida, prepisy, str(e), kultura)
        nadpis("Stroj ověřuje přepis proti původnímu kódu")
        try: v = rozeber()
        except strojova.Nerozumi as e2: raise Chyba(f"{e2}\n  Ani po přepisu od AI tomuhle místu stroj nerozumí. Zbývá `python pv.py extrahuj`.") from None
        prepis.uloz(koren, jmeno, prepisy)
    potvrzene = doplneni.nacti_vetve(vetve)
    chybi, zbytecne = doplneni.potvrd(v.nespustene, potvrzene)
    if chybi and not zkus and not kontrola and chybi != [strojova.NEZMERENO] and (nalezene := _vstupy_strojem(koren, slozka, jmeno, zadani, data, trida, chybi, kultura)):
        print(f"  Stroj našel vstupy pro nespuštěné větve přímo na původním programu, zapsal je do extrakce/{vstupy.name}")
        doplneni.pridej_vstupy(vstupy, v.vypocty[0].model.vstupy, nalezene)
        v = rozeber()
        chybi, zbytecne = doplneni.potvrd(v.nespustene, potvrzene)
    if chybi and smi_ai and not zkus and not kontrola and chybi != [strojova.NEZMERENO]:
        print(f"\n  Stroj nenašel vstup pro {len(chybi)} větví starého kódu:\n{_vypis_vetvi(chybi)}")
        if _vstupy_ai(koren, slozka, jmeno, zadani, data, trida, chybi, v, prepisy, kultura):
            nadpis("Stroj zkouší vstupy od AI na původním kódu")
            v = rozeber()
            chybi, zbytecne = doplneni.potvrd(v.nespustene, potvrzene)
    for x in v.vypocty: print(f"  {x.jmeno}: {x.zkouseno} vstupů ({x.platnych} platných), 0 rozdílů")
    for soubor, radek, co in zbytecne: print(f"  Pozn.: potvrzení větve {soubor}, řádek {radek} ({co}) už není potřeba, smaž ho z extrakce/{vetve.name}.")
    if chybi:
        veta = f"Stroj kódu rozumí a na zkoušených vstupech souhlasí, ale {len(chybi)} větví starého kódu se ani jednou nespustilo:\n{_vypis_vetvi(chybi)}\n"
        if zkus: raise Chyba(veta + "  Bez vstupu, který je spustí, by se specifikace nevydala.")
        if not kontrola: doplneni.zapis_vetve(vetve, chybi, potvrzene)
        raise Chyba(veta + "  V těch větvích model s kódem nikdo neporovnal, proto specifikaci nevydávám. Buď:\n"
                    f"    - přidej vstup, který větev spustí, do extrakce/{vstupy.name} (první řádek: {doplneni.hlavicka_vstupu(v.vypocty[0].model.vstupy).strip()}),\n"
                    + ("" if smi_ai else "    - nebo spusť znovu s --ai: vstupy zkusí najít AI,\n")
                    + f"    - nebo do extrakce/{vetve.name} napiš, proč na větvi nezáleží (soubor je připravený).")
    if neprectene := {jm: c for jm, c in v.cteni.items() if isinstance(c, str)}:
        raise Chyba("Stroj kódu rozumí a na zkoušených vstupech souhlasí, ale český text si neumí přečíst zpátky, takže není jisté, že říká totéž:\n"
                    + "\n".join(f"  - {jm}: {c}" for jm, c in neprectene.items())
                    + "\n  Neověřený text nevydávám. Je to mez nástroje, ne chyba v kódu; zbývá `python pv.py extrahuj`.")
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
    prikaz = agenti._agent(prepis.ZADANI.format(chyba=chyba, slozka=f"extrakce/{jmeno}-prepis", originaly=slozka.parent.relative_to(koren).as_posix() + "/", trida=trida or f"{slozka.name}.Adapter",
                                                prikaz=_zadani_cli(adapter, jmeno, zadani, data, trida, kultura)))
    kopie = agenti._kopie(koren, f"prepis-{jmeno}")
    prepis.zalozit(koren, kopie, jmeno, slozka, prepisy)
    agenti._pust(koren, kopie, "AI zapisuje jednodušeji místo, kterému stroj nerozumí", prikaz)
    zmeny = prijem.zmeny_od_zacatku(kopie)
    if zmeny is None: raise Chyba("Kopii pro AI nejde zkontrolovat (chybí git), přepis nepřebírám.")
    return prepis.prevezmi(koren, kopie, jmeno, slozka, zmeny)


def _vstupy_ai(koren: Path, slozka: Path, jmeno: str, zadani: list[str], data: str, trida: str | None, chybi: list[dict], v: strojova.Vysledek, prepisy: dict, kultura: str) -> bool:
    """AI navrhne vstupy pro větve, které stroj nespustil. Převezme se jen soubor se vstupy; co s nimi vyjde, určí starý kód."""
    from .. import agenti, prijem
    soubor = doplneni.soubor_vstupu(koren, jmeno)
    rel, model_vstupy = soubor.relative_to(koren).as_posix(), v.vypocty[0].model.vstupy
    adapter = slozka.relative_to(koren).as_posix()
    prikaz = agenti._agent(ZADANI_VSTUPY.format(vetve=_vypis_vetvi(chybi), soubor=rel, adapter=adapter, prikaz=_zadani_cli(adapter, jmeno, zadani, data, trida, kultura)))
    kopie = agenti._kopie(koren, f"vstupy-{jmeno}")
    prepis.uloz(kopie, jmeno, prepisy)
    (kopie / rel).parent.mkdir(parents=True, exist_ok=True)
    if not (kopie / rel).is_file(): (kopie / rel).write_text(doplneni.hlavicka_vstupu(model_vstupy), encoding="utf-8", newline="\n")
    zaklad = prijem.zmeny_od_zacatku(kopie)
    agenti._pust(koren, kopie, "AI hledá vstupy pro nespuštěné větve", prikaz)
    zmeny = prijem.zmeny_od_zacatku(kopie)
    if zmeny is None or set(zmeny) - set(zaklad or {}) - {rel}: raise Chyba("AI měla napsat jen soubor se vstupy, ale změnila i: " + ", ".join(sorted(set(zmeny or {"(nejde zkontrolovat)"}) - {rel})[:5]))
    if (kopie / rel).is_symlink(): raise Chyba("Soubor se vstupy je odkaz; nepřebírám ho.")
    if not doplneni.na_vstupy(doplneni.nacti_vstupy(kopie / rel), model_vstupy): return False
    soubor.parent.mkdir(parents=True, exist_ok=True)
    soubor.write_text((kopie / rel).read_text(encoding="utf-8-sig"), encoding="utf-8", newline="\n")
    return True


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
