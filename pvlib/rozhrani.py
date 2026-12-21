"""Manifesty rozhraní (rozhrani/*.toml): načtení a přísná kontrola tvaru.

Manifest píše agent, takže se mu nevěří. Smí jen:
  - pojmenovat výpočet a metodu v implementace/,
  - říct, kterým predikátem z formalni/ se pozná platný vstup,
  - říct, které funkci nebo predikátu z formalni/ se má výsledek rovnat,
    a to v jednom ze tří pevných tvarů,
  - přiřadit parametrům jednotky a sloupce tabulky příkladů.
Tvrzení jako „true“ do něj napsat nejde.
"""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from . import Chyba
from .skener import zkontroluj_soubor

DRUHY_PARAMETRU = ("tabulka", "katalog", "text", "kc", "procenta", "nat", "cele")
BEZ_SLOUPCE = ("tabulka", "katalog")
REZERVOVANA_JMENA = {"vysledek", "i"}

_JMENO_VYPOCTU = re.compile(r"^[A-Z][A-Za-z0-9]*$")
_JMENO_PARAMETRU = re.compile(r"^[a-z][A-Za-z0-9]*$")
_METODA = re.compile(r"^([A-Z][A-Za-z0-9]*)\.([A-Za-z][A-Za-z0-9]*)$")
_VOLANI = re.compile(r"^([A-Z][A-Za-z0-9]*)\.([A-Za-z][A-Za-z0-9]*)\(([^()]*)\)$")
_TYP = re.compile(r"^([A-Z][A-Za-z0-9]*)\.([A-Z][A-Za-z0-9]*)$")
_DELKA = re.compile(r"^([a-z][A-Za-z0-9]*)(?: \+ (\d+))?$")
_KOD = re.compile(r"^[A-Z][A-Z0-9-]*$")
_SOUBOR = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
# Popis je jen pro lidi (přehledy). Do vygenerovaného kódu se nevkládá; přesto
# má povolený seznam znaků: žádné řídicí znaky ani konce řádků, žádné značky.
# (Nezávislá prověrka našla vstřik kódu přes znak CR v popisu, viz
# docs/testy/produkce-v1-vysledky.md.)
_POPIS = re.compile(r"^[0-9A-Za-zÀ-ž ,.;:()%+\-–/„“=·×]{1,200}$")


@dataclass
class Parametr:
    jmeno: str            # jméno v Dafny
    druh: str
    sloupec: str | None   # sloupec v tabulce příkladů
    csharp: str           # jméno ve veřejném rozhraní C#


@dataclass
class Vysledek:
    druh: str                                  # "kc", "rada-kc", "varianta"
    typ: str | None = None                     # Modul.Typ u varianty
    castka: str | None = None                  # konstruktor nesoucí částku
    kody: list[tuple[str, str]] = field(default_factory=list)   # (konstruktor, kód)


@dataclass
class Vypocet:
    jmeno: str
    popis: str
    manifest: str                 # jméno souboru manifestu
    specifikace: str
    parametry: list[Parametr]
    vysledek: Vysledek
    metoda: tuple[str, str]       # (modul, metoda) v implementace/
    platny_vstup: tuple[str, str, list[str]]     # (modul, predikát, argumenty)
    tvar: str                     # "funkce", "predikat", "rada"
    zaruka: tuple[str, str, list[str]]           # (modul, jméno, argumenty)
    delka: tuple[str, int] | None = None         # u řady: (parametr, přírůstek)
    prvek_z: str | None = None                   # u prvku řady: jméno řady
    index: Parametr | None = None
    vlastnosti: tuple[str, str, list[str]] | None = None   # predikát „co musí vždy platit“

    @property
    def moduly(self) -> set[str]:
        m = {self.metoda[0], self.platny_vstup[0], self.zaruka[0]}
        if self.vlastnosti:
            m.add(self.vlastnosti[0])
        if self.vysledek.typ:
            m.add(self.vysledek.typ.split(".")[0])
        return m

    @property
    def vsechny_parametry(self) -> list[Parametr]:
        return self.parametry + ([self.index] if self.index else [])


@dataclass
class Manifest:
    soubor: str            # např. "Rezerva.toml"
    specifikace: str       # např. "02-rezerva.md"
    formalni: str          # např. "Rezerva.dfy"
    vypocty: list[Vypocet]

    @property
    def jednotka(self) -> str:
        return Path(self.soubor).stem


def moduly_ve_slozce(slozka: Path, koren: Path) -> dict[str, str]:
    """Jméno modulu → soubor (relativně ke kořeni), pro všechny .dfy ve složce."""
    moduly: dict[str, str] = {}
    for soubor in sorted(slozka.glob("*.dfy")):
        _, jmena, _ = zkontroluj_soubor(soubor, koren)
        for jmeno in jmena:
            moduly[jmeno] = soubor.relative_to(koren).as_posix()
    return moduly


def _argumenty(text: str) -> list[str]:
    return [a.strip() for a in text.split(",")] if text.strip() else []


def _over_argumenty(kde: str, argumenty: list[str], ocekavane: list[str]) -> None:
    """Argumenty jsou právě parametry výpočtu (každý jednou) ve stejném pořadí
    jako v manifestu; `vysledek` a `i` smí stát kdekoli. Pořadí se hlídá, aby
    nešlo potichu prohodit dva parametry stejného typu (věk a doba)."""
    if sorted(argumenty) != sorted(ocekavane):
        raise Chyba(f"{kde}: argumenty musí být právě {', '.join(ocekavane)} (každý jednou), "
                    f"jsou {', '.join(argumenty) or '(žádné)'}.")
    zvlastni = ("vysledek", "i")
    if [a for a in argumenty if a not in zvlastni] != [a for a in ocekavane if a not in zvlastni]:
        raise Chyba(f"{kde}: pořadí argumentů musí být pořadí parametrů v manifestu "
                    f"({', '.join(a for a in ocekavane if a not in zvlastni)}), "
                    f"je {', '.join(argumenty)}.")


def _volani(kde: str, text: str, formalni_moduly: dict[str, str]) -> tuple[str, str, list[str]]:
    shoda = _VOLANI.match(text.strip())
    if not shoda:
        raise Chyba(f"{kde}: čekám tvar `Modul.Jmeno(argument, …)`, je „{text}“.")
    modul, jmeno, argumenty = shoda.group(1), shoda.group(2), _argumenty(shoda.group(3))
    if modul not in formalni_moduly:
        raise Chyba(f"{kde}: modul `{modul}` není ve formalni/. Záruka se smí odkazovat jen na "
                    "formální specifikaci, kterou schvaluje člověk.")
    return modul, jmeno, argumenty


def _parametr(kde: str, data: dict) -> Parametr:
    neznama = set(data) - {"jmeno", "druh", "sloupec", "csharp"}
    if neznama:
        raise Chyba(f"{kde}: neznámé položky {sorted(neznama)}.")
    jmeno, druh = data.get("jmeno", ""), data.get("druh", "")
    if not _JMENO_PARAMETRU.match(jmeno) or jmeno in REZERVOVANA_JMENA or jmeno.startswith("brana"):
        raise Chyba(f"{kde}: jméno parametru „{jmeno}“ není povolené "
                    "(malé písmeno na začátku, jen písmena a číslice, ne `vysledek`, `i` ani `brana…`).")
    if druh not in DRUHY_PARAMETRU:
        raise Chyba(f"{kde}: druh parametru `{jmeno}` musí být jeden z {', '.join(DRUHY_PARAMETRU)}.")
    sloupec = data.get("sloupec")
    if druh in BEZ_SLOUPCE:
        if sloupec is not None:
            raise Chyba(f"{kde}: parametr `{jmeno}` druhu {druh} nemá sloupec; data dodává konzole.")
    elif not isinstance(sloupec, str) or not sloupec.strip():
        raise Chyba(f"{kde}: parametru `{jmeno}` chybí `sloupec` (název sloupce v tabulce příkladů).")
    vychozi = {"tabulka": "tabulka", "katalog": "katalog"}.get(druh, jmeno)
    csharp = data.get("csharp", vychozi)
    if not _JMENO_PARAMETRU.match(csharp):
        raise Chyba(f"{kde}: jméno `csharp` parametru `{jmeno}` není povolené.")
    return Parametr(jmeno, druh, sloupec, csharp)


def _vysledek(kde: str, data, formalni_moduly: dict[str, str]) -> Vysledek:
    if data in ("kc", "rada-kc"):
        return Vysledek(data)
    if not isinstance(data, dict):
        raise Chyba(f"{kde}: `vysledek` musí být \"kc\", \"rada-kc\", nebo tabulka s položkami typ, castka, kody.")
    neznama = set(data) - {"typ", "castka", "kody"}
    if neznama:
        raise Chyba(f"{kde}: neznámé položky výsledku {sorted(neznama)}.")
    typ = data.get("typ", "")
    shoda = _TYP.match(typ)
    if not shoda or shoda.group(1) not in formalni_moduly:
        raise Chyba(f"{kde}: `typ` výsledku musí být `Modul.Typ` z formalni/, je „{typ}“.")
    castka = data.get("castka")
    if castka is not None and not _JMENO_VYPOCTU.match(castka):
        raise Chyba(f"{kde}: `castka` má být jméno konstruktoru, je „{castka}“.")
    kody = []
    for konstruktor, kod in (data.get("kody") or {}).items():
        if not _JMENO_VYPOCTU.match(konstruktor) or not isinstance(kod, str) or not _KOD.match(kod) \
                or kod == "ODMITNOUT":
            raise Chyba(f"{kde}: kód výsledku `{konstruktor} = {kod!r}` není povolený "
                        "(konstruktor s velkým písmenem, kód jen z velkých písmen, číslic a pomlček).")
        kody.append((konstruktor, kod))
    jmena = [k for k, _ in kody] + ([castka] if castka else [])
    if len(set(jmena)) != len(jmena) or len({k for _, k in kody}) != len(kody) or not jmena:
        raise Chyba(f"{kde}: konstruktory i kódy výsledku se nesmí opakovat a aspoň jeden musí být uveden.")
    return Vysledek("varianta", typ, castka, kody)


def _vypocet(kde: str, data: dict, manifest: str, specifikace: str,
             formalni_moduly: dict[str, str], impl_moduly: dict[str, str],
             predchozi: dict[str, Vypocet]) -> Vypocet:
    jmeno = data.get("jmeno", "")
    if not _JMENO_VYPOCTU.match(jmeno):
        raise Chyba(f"{kde}: jméno výpočtu „{jmeno}“ není povolené (velké písmeno, pak písmena a číslice).")
    kde = f"{kde} „{jmeno}“"
    popis = data.get("popis", jmeno)
    if not isinstance(popis, str) or not _POPIS.match(popis):
        raise Chyba(f"{kde}: `popis` smí být jen jeden řádek běžného textu (písmena, číslice, mezery "
                    "a základní interpunkce, nejvýš 200 znaků).")

    if "prvek_z" in data:
        neznama = set(data) - {"jmeno", "popis", "prvek_z", "index"}
        if neznama:
            raise Chyba(f"{kde}: u prvku řady neznámé položky {sorted(neznama)}.")
        rada = predchozi.get(data["prvek_z"])
        if rada is None or rada.manifest != manifest or rada.tvar != "rada":
            raise Chyba(f"{kde}: `prvek_z` musí jmenovat řadu po prvcích definovanou výše v témže souboru.")
        index = _parametr(kde + ", index", {**data.get("index", {}), "druh": "cele"})
        if index.jmeno in {p.jmeno for p in rada.parametry} or index.csharp in {p.csharp for p in rada.parametry}:
            raise Chyba(f"{kde}: jméno indexu se kryje s parametrem řady.")
        return Vypocet(jmeno, popis, manifest, specifikace, rada.parametry, Vysledek("kc"), rada.metoda,
                       rada.platny_vstup, "prvek", rada.zaruka, rada.delka, rada.jmeno, index)

    neznama = set(data) - {"jmeno", "popis", "metoda", "platny_vstup", "zaruka", "delka", "vysledek",
                           "parametry", "vlastnosti"}
    if neznama:
        raise Chyba(f"{kde}: neznámé položky {sorted(neznama)}.")

    shoda = _METODA.match(data.get("metoda", ""))
    if not shoda:
        raise Chyba(f"{kde}: `metoda` musí mít tvar `Modul.Metoda`.")
    if shoda.group(1) not in impl_moduly:
        raise Chyba(f"{kde}: modul `{shoda.group(1)}` není v implementace/.")
    metoda = (shoda.group(1), shoda.group(2))

    parametry = [_parametr(f"{kde}, parametr {k + 1}", p) for k, p in enumerate(data.get("parametry") or [])]
    if not parametry:
        raise Chyba(f"{kde}: chybí `parametry`.")
    for vlastnost in ("jmeno", "csharp"):
        hodnoty = [getattr(p, vlastnost) for p in parametry]
        if len(set(hodnoty)) != len(hodnoty):
            raise Chyba(f"{kde}: jména parametrů se nesmí opakovat.")
    sloupce = [p.sloupec for p in parametry if p.sloupec]
    if len(set(sloupce)) != len(sloupce):
        raise Chyba(f"{kde}: dva parametry mají stejný sloupec.")
    jmena = [p.jmeno for p in parametry]

    platny = _volani(f"{kde}, platny_vstup", data.get("platny_vstup", ""), formalni_moduly)
    _over_argumenty(f"{kde}, platny_vstup", platny[2], jmena)

    vysledek = _vysledek(kde, data.get("vysledek"), formalni_moduly)
    text = data.get("zaruka", "").strip()
    delka = None
    if text.startswith("vysledek == "):
        tvar = "funkce"
        zaruka = _volani(f"{kde}, zaruka", text[len("vysledek == "):], formalni_moduly)
        _over_argumenty(f"{kde}, zaruka", zaruka[2], jmena)
    elif text.startswith("vysledek[i] == "):
        tvar = "rada"
        zaruka = _volani(f"{kde}, zaruka", text[len("vysledek[i] == "):], formalni_moduly)
        _over_argumenty(f"{kde}, zaruka", zaruka[2], jmena + ["i"])
        shoda = _DELKA.match(data.get("delka", ""))
        if not shoda or shoda.group(1) not in {p.jmeno for p in parametry if p.druh in ("nat", "cele")}:
            raise Chyba(f"{kde}: řada po prvcích potřebuje `delka` ve tvaru `parametr` nebo `parametr + číslo`.")
        delka = (shoda.group(1), int(shoda.group(2) or 0))
        if vysledek.druh != "rada-kc":
            raise Chyba(f"{kde}: záruka po prvcích vyžaduje výsledek \"rada-kc\".")
    else:
        tvar = "predikat"
        zaruka = _volani(f"{kde}, zaruka", text, formalni_moduly)
        _over_argumenty(f"{kde}, zaruka", zaruka[2], jmena + ["vysledek"])
        if vysledek.druh == "varianta":
            raise Chyba(f"{kde}: výsledek s kódy vyžaduje záruku ve tvaru `vysledek == Modul.Funkce(…)`.")
    if "delka" in data and tvar != "rada":
        raise Chyba(f"{kde}: `delka` patří jen k záruce po prvcích.")
    vlastnosti = None
    if "vlastnosti" in data:
        vlastnosti = _volani(f"{kde}, vlastnosti", data["vlastnosti"], formalni_moduly)
        _over_argumenty(f"{kde}, vlastnosti", vlastnosti[2], jmena + ["vysledek"])
        if tvar == "predikat" and vlastnosti[:2] == zaruka[:2]:
            raise Chyba(f"{kde}: `zaruka` a `vlastnosti` jmenují tentýž predikát. Záruka má říkat, čemu se "
                        "výsledek rovná; „co musí vždy platit“ je jen vlastnost navíc.")
    return Vypocet(jmeno, popis, manifest, specifikace, parametry, vysledek, metoda, platny, tvar, zaruka, delka,
                   vlastnosti=vlastnosti)


def nacti(koren: Path) -> list[Manifest]:
    """Načte a zkontroluje všechny manifesty. Chyba při prvním prohřešku."""
    formalni_moduly = moduly_ve_slozce(koren / "formalni", koren)
    impl_moduly = moduly_ve_slozce(koren / "implementace", koren)
    manifesty: list[Manifest] = []
    vsechny: dict[str, Vypocet] = {}
    for soubor in sorted((koren / "rozhrani").glob("*.toml")):
        kde = f"rozhrani/{soubor.name}"
        try:
            data = tomllib.loads(soubor.read_text(encoding="utf-8"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as chyba:
            raise Chyba(f"{kde}: soubor nejde přečíst jako TOML: {chyba}") from None
        neznama = set(data) - {"specifikace", "formalni", "vypocet"}
        if neznama:
            raise Chyba(f"{kde}: neznámé položky {sorted(neznama)}.")
        specifikace, formalni = data.get("specifikace", ""), data.get("formalni", "")
        if not _SOUBOR.match(specifikace) or not (koren / "specifikace" / specifikace).is_file():
            raise Chyba(f"{kde}: `specifikace` musí být jméno souboru ve složce specifikace/.")
        if not _SOUBOR.match(formalni) or not (koren / "formalni" / formalni).is_file():
            raise Chyba(f"{kde}: `formalni` musí být jméno souboru ve složce formalni/.")
        vypocty = []
        for poradi, polozka in enumerate(data.get("vypocet") or [], start=1):
            v = _vypocet(f"{kde}, výpočet {poradi}", polozka, soubor.name, specifikace,
                         formalni_moduly, impl_moduly, vsechny)
            if v.jmeno in vsechny:
                raise Chyba(f"{kde}: výpočet „{v.jmeno}“ už definuje rozhrani/{vsechny[v.jmeno].manifest}.")
            vsechny[v.jmeno] = v
            vypocty.append(v)
        if not vypocty:
            raise Chyba(f"{kde}: soubor nedefinuje žádný výpočet.")
        manifesty.append(Manifest(soubor.name, specifikace, formalni, vypocty))
    return manifesty
