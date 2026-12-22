"""Pojistka, když stroj některému místu starého kódu nerozumí: AI přepíše jen to místo.

AI nepíše specifikaci ani výsledek nepotvrzuje. Dostane kopii starého kódu
a místo, na kterém stroj skončil, a zapíše ho jednodušeji. Specifikaci pak zase
sestaví stroj a porovná ji s PŮVODNÍM kódem, takže přepis, který něco změnil,
neprojde. Přepsané soubory zůstanou v extrakce/NN-nazev-prepis/: další
spuštění AI nepotřebuje a dá znovu tentýž text.
"""
from __future__ import annotations

import difflib
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

from .. import Chyba

ZADANI = """Program (stroj, žádná AI) převádí starý výpočet v C# na specifikaci. Zastavil se tu:

{chyba}

Přepiš to místo jednodušeji, aby mu stroj rozuměl. Uprav jen soubory ve složce {slozka} (jsou to kopie starého kódu;
originály v {originaly} ani nic jiného neměň) a v nich jen to, co je nutné:
- Chování musí zůstat přesně stejné, do haléře a včetně chyb, zaokrouhlení, pořadí kroků a odmítnutých vstupů.
  Nic neopravuj, neuklízej a nepřejmenovávej. Stroj výsledek porovná s původním kódem na tisících vstupů.
- Stroj rozumí tomuhle: čísla, texty, bool, enum; if, switch, ?:, for, while, foreach s break a continue; vlastní metody
  a třídy s vlastnostmi; pole a List (Add, index, Count); Dictionary (ContainsKey, TryGetValue, index); Math.*;
  Where, Select, Sum, Min, Max, Any, All, Count, First, Skip, Take, TakeWhile; na textu ==, Trim, ToUpper, ToLower,
  StartsWith, EndsWith, Contains, Substring, Length; new DateTime(r, m, d), AddMonths, AddYears a rozdíl dvou dat ve dnech.
- Nerozumí třídění, rekurzi, regulárním výrazům, procházení textu po znacích, StringBuilderu ani reflexi. Nejlepší náhrada
  bývá obyčejná smyčka s proměnnou, například místo „seřaď a vezmi první“ smyčka, která si pamatuje největší.
- Pole a metody, které načítají data ze souborů, nech, jak jsou, a nové nepřidávej: data dodává původní program.

Po každé úpravě spusť:
{prikaz}
Když vypíše další místo, kterému nerozumí, pokračuj stejně. Hotovo je, až napíše „Zkouška prošla“. Když to nejde
zapsat bez změny chování, skonči a napiš proč."""


def slozka(koren: Path, jmeno: str) -> Path: return koren / "extrakce" / f"{jmeno}-prepis"


def _projekty(projekt: Path) -> list[Path]:
    """Projekt adaptéru a projekty, na které odkazuje."""
    ven, fronta = [], [projekt.resolve()]
    while fronta:
        p = fronta.pop(0)
        if p in ven: continue
        ven.append(p)
        for o in ET.parse(p).iter():
            if o.tag.split("}")[-1] == "ProjectReference": fronta.append((p.parent / o.attrib["Include"].replace("\\", "/")).resolve())
    return ven


def _zdrojaky(slozka: Path) -> list[Path]:
    return sorted(s for s in slozka.rglob("*") if s.is_file() and not s.is_symlink() and not {"bin", "obj"} & set(s.relative_to(slozka).parts))


def stary_kod(koren: Path, adapter: Path) -> dict[str, Path]:
    """Zdrojáky starého výpočtu bez adaptéru: cesta od kořene repozitáře → soubor."""
    projekt = projekt_adapteru(adapter)
    ven = {}
    for p in _projekty(projekt)[1:]:
        if koren.resolve() not in p.parents: raise Chyba(f"Projekt {p} leží mimo repozitář.")
        for s in _zdrojaky(p.parent):
            if s.suffix == ".cs": ven[s.relative_to(koren.resolve()).as_posix()] = s
    return ven


def projekt_adapteru(adapter: Path) -> Path:
    projekt = next(iter(sorted(adapter.glob("*.csproj"))), None)
    if projekt is None: raise Chyba(f"Ve složce {adapter} není projekt adaptéru (.csproj).")
    return projekt


def nacti(koren: Path, jmeno: str, adapter: Path) -> dict[str, str]:
    """Uložené přepisy: cesta původního souboru → přepsaný text (jen soubory, které se opravdu liší)."""
    kde = slozka(koren, jmeno)
    if not kde.is_dir(): return {}
    puvodni, ven = stary_kod(koren, adapter), {}
    for s in sorted(kde.rglob("*")):
        if s.is_symlink(): raise Chyba(f"{s.relative_to(koren).as_posix()} je odkaz; přepis musí být obyčejný soubor.")
        if s.is_dir(): continue
        rel = s.relative_to(kde).as_posix()
        if rel not in puvodni: raise Chyba(f"{s.relative_to(koren).as_posix()}: takový soubor starý výpočet nemá (adaptér přepsat nejde).")
        text = s.read_text(encoding="utf-8-sig")
        if text.replace("\r\n", "\n") != puvodni[rel].read_text(encoding="utf-8-sig").replace("\r\n", "\n"): ven[rel] = text
    return ven


def projekt_s_prepisem(koren: Path, adapter: Path, prepisy: dict[str, str], kam: Path) -> Path:
    """Kopie zdrojáků s přepsanými soubory, jen pro rozbor. Spouští se vždy původní kód."""
    projekt = projekt_adapteru(adapter).resolve()
    if not prepisy: return projekt
    if kam.exists(): shutil.rmtree(kam)
    for p in _projekty(projekt):
        for s in _zdrojaky(p.parent):
            cil = kam / s.relative_to(koren.resolve())
            cil.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(s, cil)
    for rel, text in prepisy.items(): (kam / rel).write_text(text, encoding="utf-8", newline="\n")
    return kam / projekt.relative_to(koren.resolve())


def rozdil(koren: Path, adapter: Path, prepisy: dict[str, str]) -> list[str]:
    """Co se přepsalo, jako obvyklý výpis rozdílů."""
    puvodni, ven = stary_kod(koren, adapter), []
    for rel, text in prepisy.items():
        a, b = (t.replace("\r\n", "\n").splitlines() for t in (puvodni[rel].read_text(encoding="utf-8-sig"), text))
        ven += difflib.unified_diff(a, b, rel, "přepis", lineterm="", n=2)
    return ven


def zalozit(koren: Path, kopie: Path, jmeno: str, adapter: Path, prepisy: dict[str, str]):
    """Připraví v kopii složku se starým kódem, do které smí AI psát."""
    for rel, s in stary_kod(koren, adapter).items():
        cil = slozka(kopie, jmeno) / rel
        cil.parent.mkdir(parents=True, exist_ok=True)
        if rel in prepisy: cil.write_text(prepisy[rel], encoding="utf-8", newline="\n")
        else: shutil.copyfile(s, cil)


def prevezmi(koren: Path, kopie: Path, jmeno: str, adapter: Path, zmeny: dict[str, str]) -> dict[str, str]:
    """Vezme z kopie jen přepsané soubory starého výpočtu. Cokoli jiného změněného znamená odmítnout všechno."""
    zaklad = slozka(kopie, jmeno).relative_to(kopie).as_posix() + "/"
    cizi = [z for z in zmeny if not z.startswith(zaklad)]
    if cizi: raise Chyba("AI měla přepsat jen kopii starého kódu, ale změnila i: " + ", ".join(sorted(cizi)[:5]))
    prepisy = nacti(kopie, jmeno, kopie / adapter.resolve().relative_to(koren.resolve()))
    if not prepisy: raise Chyba("AI na starém kódu nic nezměnila.")
    return prepisy


def uloz(koren: Path, jmeno: str, prepisy: dict[str, str]):
    kde = slozka(koren, jmeno)
    if kde.exists(): shutil.rmtree(kde)
    for rel, text in prepisy.items():
        (kde / rel).parent.mkdir(parents=True, exist_ok=True)
        (kde / rel).write_text(text.replace("\r\n", "\n"), encoding="utf-8", newline="\n")
