"""Co ke strojové extrakci smí doplnit člověk (nebo AI): vlastní vstupy a potvrzené větve.

Specifikace se nevydá, dokud se každá větev starého kódu při zkoušení nespustí,
nebo dokud se neprokáže, že se do ní dojít nedá. Když stroj vstup nenajde:

  extrakce/NN-nazev-vstupy.csv    vstupy, které se mají zkusit navíc (stačí jeden na
                                  větev). Výsledek se nepíše, spočítá ho starý kód.
  extrakce/NN-nazev-vetve.toml    větve, u kterých člověk napsal, proč nevadí, že se
                                  nespustily. Důvod se opíše do poznámek.
"""
from __future__ import annotations

import csv
import re
import tomllib
from fractions import Fraction
from pathlib import Path

from .. import Chyba
from . import vyrazy as V
from .vzorky import na_text

HLAVICKA_VETVI = """# Větve starého kódu, které se při zkoušení nespustily, takže se v nich model s kódem neporovnal.
# Ke každé napiš do „proc“, proč to nevadí (například: smlouvu bez data volající nepustí dál).
# Lepší je najít vstup, který ji spustí, a zapsat ho do souboru se vstupy.
"""


def soubor_vstupu(koren: Path, jmeno: str) -> Path: return koren / "extrakce" / f"{jmeno}-vstupy.csv"
def soubor_vetvi(koren: Path, jmeno: str) -> Path: return koren / "extrakce" / f"{jmeno}-vetve.toml"


# -- vlastní vstupy ---------------------------------------------------------------------

def nacti_vstupy(cesta: Path) -> tuple[str, list[str], list[tuple[int, list[str]]]] | None:
    """(jméno souboru, názvy sloupců, řádky s čísly řádků), nebo None, když soubor není."""
    if not cesta.is_file(): return None
    try: text = cesta.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError: raise Chyba(f"extrakce/{cesta.name}: soubor musí být v UTF-8.") from None
    radky = [(i, [b.strip() for b in r]) for i, r in enumerate(csv.reader(text.splitlines(), delimiter=";"), 1) if r and not r[0].lstrip().startswith("#") and any(b.strip() for b in r)]
    if not radky: raise Chyba(f"extrakce/{cesta.name}: chybí první řádek s názvy vstupů.")
    return f"extrakce/{cesta.name}", radky[0][1], radky[1:]


def hlavicka_vstupu(vstupy: list[tuple[str, str]]) -> str: return ";".join(n for n, _ in vstupy) + "\n"


def pridej_vstupy(cesta: Path, vstupy: list[tuple[str, str]], nove: list[list[str]]):
    """Připíše vstupy, které našel stroj."""
    jmena = [n for n, _ in vstupy]
    if cesta.is_file() and nacti_vstupy(cesta)[1] != jmena: return              # člověk má sloupce jinak; jeho soubor se nepředělává
    text = cesta.read_text(encoding="utf-8-sig").rstrip("\n") + "\n" if cesta.is_file() else hlavicka_vstupu(vstupy)
    cesta.parent.mkdir(parents=True, exist_ok=True)
    bunka = lambda h, t: {"true": "ano", "false": "ne"}[h] if t == "bool" else h if t == "string" else h.replace(".", ",")
    radky = [";".join(bunka(h, t) if not re.search(r'[;"\r\n#]', h) else '"' + h.replace('"', '""') + '"' for h, (_, t) in zip(x, vstupy)) for x in nove]
    cesta.write_text(text + "# našel stroj přímo na původním programu\n" + "\n".join(radky) + "\n", encoding="utf-8", newline="\n")


def na_vstupy(nactene, vstupy: list[tuple[str, str]]) -> list[list[str]]:
    """Řádky souboru v pořadí a zápisu, ve kterém je bere starý kód."""
    if nactene is None: return []
    kde, sloupce, radky = nactene
    jmena = [n for n, _ in vstupy]
    if sorted(sloupce) != sorted(jmena): raise Chyba(f"{kde}: první řádek má být „{';'.join(jmena)}“ (na pořadí nezáleží), je tam „{';'.join(sloupce)}“.")
    ven = []
    for cislo, bunky in radky:
        if len(bunky) != len(sloupce): raise Chyba(f"{kde}, řádek {cislo}: čekám {len(sloupce)} hodnot, je jich {len(bunky)}.")
        podle = dict(zip(sloupce, bunky))
        ven.append([_hodnota(podle[n], t, f"{kde}, řádek {cislo}, {n}") for n, t in vstupy])
    return [x for i, x in enumerate(ven) if x not in ven[:i]]


def _hodnota(h: str, t: str, kde: str) -> str:
    if t == "string": return h
    if t == "bool":
        if h.lower() in ("ano", "true"): return "true"
        if h.lower() in ("ne", "false"): return "false"
        raise Chyba(f"{kde}: čekám ano, nebo ne; je tam „{h}“.")
    cislo = re.sub(r"[\s\u00a0\u202f]", "", h).replace(",", ".")
    if t in V.CELE:
        if not re.fullmatch(r"-?\d+", cislo) or not V.MEZE[t][0] <= int(cislo) <= V.MEZE[t][1]: raise Chyba(f"{kde}: čekám celé číslo, je tam „{h}“.")
        return str(int(cislo))
    if not re.fullmatch(r"-?\d+(\.\d{1,2})?", cislo): raise Chyba(f"{kde}: čekám číslo nejvýš se dvěma desetinnými místy, je tam „{h}“.")
    return na_text(Fraction(cislo), t)


# -- potvrzené větve ----------------------------------------------------------------------

def _klic(b: dict) -> tuple: return b["soubor"], b["radek"], b["popis"]


def nacti_vetve(cesta: Path) -> dict[tuple, str]:
    """Větev → důvod, proč nevadí, že se nespustila. Větev bez důvodu se nepočítá."""
    if not cesta.is_file(): return {}
    kde = f"extrakce/{cesta.name}"
    try: d = tomllib.loads(cesta.read_text(encoding="utf-8-sig"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e: raise Chyba(f"{kde}: soubor nejde přečíst jako TOML: {e}") from None
    ven = {}
    if set(d) - {"vetev"} or not isinstance(d.get("vetev", []), list): raise Chyba(f"{kde}: čekám jen oddíly [[vetev]].")
    for i, v in enumerate(d.get("vetev", []), 1):
        if set(v) != {"soubor", "radek", "popis", "proc"} or not isinstance(v["radek"], int) or not all(isinstance(v[k], str) for k in ("soubor", "popis", "proc")):
            raise Chyba(f"{kde}, {i}. větev: čekám soubor, radek, popis a proc.")
        proc = " ".join(v["proc"].split())
        if len(proc) > 300: raise Chyba(f"{kde}, {i}. větev: důvod je delší než 300 znaků.")
        if proc: ven[_klic(v)] = proc
    return ven


def potvrd(nespustene: list[dict], potvrzene: dict[tuple, str]) -> tuple[list[dict], list[tuple]]:
    """Doplní k větvím důvody od člověka. Vrátí větve, které pořád chybí, a potvrzení, která už k ničemu nejsou."""
    chybi = {_klic(b) for b in nespustene if not b.get("duvod")}
    for b in nespustene:
        if not b.get("duvod") and _klic(b) in potvrzene: b["clovek"] = potvrzene[_klic(b)]
    return [b for b in nespustene if not b.get("duvod") and not b.get("clovek")], [k for k in potvrzene if k not in chybi]


def zapis_vetve(cesta: Path, chybi: list[dict], potvrzene: dict[tuple, str], navrhy: dict | None = None):
    """Připraví soubor, do kterého člověk dopíše důvody; co už v něm napsal, zůstane."""
    def t(s): return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
    ven = [HLAVICKA_VETVI]
    for (soubor, radek, popis), proc in [*potvrzene.items(), *((_klic(b), "") for b in chybi)]:
        navrh = (navrhy or {}).get((soubor.rsplit("/", 1)[-1], radek))
        if navrh and not proc: ven.append("# AI navrhuje (ověř v kódu a když souhlasíš, opiš do „proc“): " + navrh)
        ven.append(f"[[vetev]]\nsoubor = {t(soubor)}\nradek = {radek}\npopis = {t(popis)}\nproc = {t(proc)}\n")
    cesta.parent.mkdir(parents=True, exist_ok=True)
    cesta.write_text("\n".join(ven), encoding="utf-8", newline="\n")
