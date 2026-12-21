"""Lexikální kontrola zdrojů v Dafny.

Pilot hledal zakázané konstrukce regulárním výrazem po řádcích. Šlo to obejít
rozdělením zápisu na dva řádky, schováním za `//` uvnitř řetězce, jiným zápisem
atributu nebo souborem mimo kontrolované složky (test 15).

Tady se zdroj nejdřív rozloží na lexikální jednotky (komentáře a řetězce
správně přeskočí) a pak platí POVOLENÝ seznam: co není výslovně povolené,
neprojde.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# Atributy, které jen radí ověřovači a nic nevypínají.
POVOLENE_ATRIBUTY = {
    "induction", "trigger", "fuel", "tailrecursion", "rlimit", "resource_limit",
    "timeLimit", "timeLimitMultiplier", "isolate_assertions", "vcs_split_on_every_assert",
}

# Slova, která se ve zdrojích agenta nesmí objevit jako samostatné slovo.
ZAKAZANA_SLOVA = {
    "assume": "tvrzení bez důkazu",
    "expect": "kontrola až za běhu místo důkazu",
    "include": "vložení dalšího souboru; soubory vyjmenovává nástroj",
    "abstract": "abstraktní modul může obsahovat tvrzení bez těla",
    "refines": "zjemnění modulu",
    "replaceable": "nahraditelný modul může obsahovat tvrzení bez těla",
    "replaces": "nahrazení modulu",
    "trait": "trait může obsahovat tvrzení bez těla",
    "class": "třídy výpočty nepotřebují",
    "iterator": "iterátory výpočty nepotřebují",
    "print": "výpočet nemá nic vypisovat; výpis by se míchal do výstupu kontroly",
}

_ZNAK = re.compile(r"'(\\U\{[0-9a-fA-F]+\}|\\u[0-9a-fA-F]{4}|\\.|[^\\'\n])'")
_SLOVO = re.compile(r"[A-Za-z_'?][A-Za-z0-9_'?]*")
_CISLO = re.compile(r"[0-9][0-9_]*(\.[0-9][0-9_]*)?|0x[0-9a-fA-F_]+")


@dataclass(frozen=True)
class Jednotka:
    druh: str      # "slovo", "cislo", "retezec", "znak", "symbol"
    text: str
    radek: int


@dataclass(frozen=True)
class Nalez:
    soubor: str
    radek: int
    popis: str

    def __str__(self) -> str:
        return f"{self.soubor}:{self.radek}: {self.popis}"


class ChybaRozboru(Exception):
    pass


def rozloz(text: str) -> list[Jednotka]:
    """Rozloží zdroj v Dafny na lexikální jednotky. Komentáře vynechá."""
    jednotky: list[Jednotka] = []
    i, radek, n = 0, 1, len(text)
    while i < n:
        c = text[i]
        if c == "\n":
            radek += 1
            i += 1
        elif c in " \t\r\f\v\ufeff":
            i += 1
        elif text.startswith("//", i):
            konec = text.find("\n", i)
            i = n if konec < 0 else konec
        elif text.startswith("/*", i):
            hloubka, i = 1, i + 2
            while i < n and hloubka:
                if text.startswith("/*", i):
                    hloubka, i = hloubka + 1, i + 2
                elif text.startswith("*/", i):
                    hloubka, i = hloubka - 1, i + 2
                else:
                    radek += text[i] == "\n"
                    i += 1
            if hloubka:
                raise ChybaRozboru(f"řádek {radek}: neukončený komentář /* … */")
        elif text.startswith('@"', i):
            zacatek, i = radek, i + 2
            while True:
                if i >= n:
                    raise ChybaRozboru(f"řádek {zacatek}: neukončený řetězec @\"…\"")
                if text[i] == '"':
                    if text.startswith('""', i):
                        i += 2
                        continue
                    i += 1
                    break
                radek += text[i] == "\n"
                i += 1
            jednotky.append(Jednotka("retezec", "", zacatek))
        elif c == '"':
            zacatek, i = radek, i + 1
            while True:
                if i >= n or text[i] == "\n":
                    raise ChybaRozboru(f"řádek {zacatek}: neukončený řetězec")
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == '"':
                    i += 1
                    break
                i += 1
            jednotky.append(Jednotka("retezec", "", zacatek))
        elif c == "'" and _ZNAK.match(text, i):
            i = _ZNAK.match(text, i).end()
            jednotky.append(Jednotka("znak", "", radek))
        elif c.isdigit():
            shoda = _CISLO.match(text, i)
            jednotky.append(Jednotka("cislo", shoda.group(0), radek))
            i = shoda.end()
        elif _SLOVO.match(text, i):
            shoda = _SLOVO.match(text, i)
            jednotky.append(Jednotka("slovo", shoda.group(0), radek))
            i = shoda.end()
        elif text.startswith("{:", i):
            jednotky.append(Jednotka("symbol", "{:", radek))
            i += 2
        elif not c.isascii() and (c.isalpha() or c.isspace()):
            # Dafny mimo komentáře a řetězce nepřipouští jiné než ASCII znaky.
            raise ChybaRozboru(f"řádek {radek}: nečekaný znak {c!r} mimo komentář a řetězec")
        else:
            jednotky.append(Jednotka("symbol", c, radek))
            i += 1
    return jednotky


def zkontroluj_text(text: str, jmeno: str) -> tuple[list[Nalez], list[str], list[str]]:
    """Vrátí (nálezy, jména modulů, dovážené moduly)."""
    try:
        jednotky = rozloz(text)
    except ChybaRozboru as chyba:
        return [Nalez(jmeno, 0, f"zdroj nejde rozložit: {chyba}")], [], []

    nalezy: list[Nalez] = []
    moduly: list[str] = []
    dovozy: list[str] = []

    def dalsi(k: int) -> Jednotka | None:
        return jednotky[k + 1] if k + 1 < len(jednotky) else None

    for k, j in enumerate(jednotky):
        nasl = dalsi(k)
        if j.druh == "slovo":
            if j.text in ZAKAZANA_SLOVA:
                nalezy.append(Nalez(jmeno, j.radek, f"`{j.text}` – {ZAKAZANA_SLOVA[j.text]}"))
            elif j.text in ("decreases", "witness") and nasl and nasl.text == "*":
                duvod = ("vypíná důkaz ukončení" if j.text == "decreases"
                         else "typ bez doloženého prvku může být prázdný")
                nalezy.append(Nalez(jmeno, j.radek, f"`{j.text} *` – {duvod}"))
            elif j.text == "module" and nasl and nasl.druh == "slovo":
                moduly.append(nasl.text)
            elif j.text == "import":
                # import [opened] [Alias =] Modul[.Podmodul]
                m = k + 1
                if m < len(jednotky) and jednotky[m].text == "opened":
                    m += 1
                if m + 1 < len(jednotky) and jednotky[m + 1].text == "=":
                    m += 2
                if m < len(jednotky) and jednotky[m].druh == "slovo":
                    dovozy.append(jednotky[m].text)
        elif j.text == "{:":
            if not nasl or nasl.druh != "slovo":
                nalezy.append(Nalez(jmeno, j.radek, "atribut bez jména"))
            elif nasl.text not in POVOLENE_ATRIBUTY:
                nalezy.append(Nalez(jmeno, j.radek,
                                    f"atribut `{{:{nasl.text}}}` není na seznamu povolených"))
        elif j.text == "@" and nasl and nasl.druh == "slovo":
            nalezy.append(Nalez(jmeno, j.radek, f"atribut `@{nasl.text}` – zápis se zavináčem není povolený"))
    return nalezy, moduly, dovozy


def zkontroluj_soubor(soubor: Path, koren: Path) -> tuple[list[Nalez], list[str], list[str]]:
    jmeno = soubor.relative_to(koren).as_posix()
    try:
        text = soubor.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return [Nalez(jmeno, 0, "soubor není v kódování UTF-8")], [], []
    return zkontroluj_text(text, jmeno)
