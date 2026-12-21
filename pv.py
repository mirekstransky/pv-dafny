#!/usr/bin/env python3
"""pv.py – jediný vstupní bod pilotu „pojistná matematika ze specifikací“.

    python pv.py over                          ověří celý řetězec
    python pv.py zpracuj specifikace/<soubor>  nechá AI zpracovat specifikaci, pak ověří
    python pv.py ukazka                        výpočet pro vzorovou smlouvu
    python pv.py selhani                       předvede, co stroj chytí a co ne

Potřebuje jen Python 3.9+, Dafny 4.11 a .NET 8 SDK. Žádné další balíčky.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

KOREN = Path(__file__).resolve().parent
SPECIFIKACE = KOREN / "specifikace"
BUILD = KOREN / "build"
TABULKA = KOREN / "data" / "umrtnostni-tabulka-ilustrativni.csv"
GENEROVANY = KOREN / "dotnet" / "PojistnaMatematika" / "Generated" / "PojistnaMatematika"
CLI_PROJEKT = KOREN / "dotnet" / "Pv.Cli"
CLI_DLL = CLI_PROJEKT / "bin" / "Release" / "net8.0" / "Pv.Cli.dll"

# Konstrukce, kterými by šlo důkaz obejít. V kódu se nesmí objevit.
ZAKAZANE = [
    (r"\bassume\b", "assume (tvrzení bez důkazu)"),
    (r"\{:\s*axiom\b", "{:axiom} (tvrzení bez důkazu)"),
    (r"\{:\s*verify\s+false", "{:verify false} (vypnuté ověření)"),
    (r"\{:\s*extern\b", "{:extern} (neověřený cizí kód)"),
    (r"\{:\s*termination\s+false", "{:termination false} (vypnutá kontrola ukončení)"),
    (r"\bexpect\b", "expect (kontrola až za běhu místo důkazu)"),
]


class Chyba(Exception):
    """Srozumitelná chyba pro uživatele (bez výpisu zásobníku)."""


# ---------------------------------------------------------------------------
# Pomocné funkce
# ---------------------------------------------------------------------------

def nadpis(text: str) -> None:
    print(f"\n=== {text} ===")


def najdi(nastroj: str) -> str:
    cesta = shutil.which(nastroj)
    if cesta:
        return cesta
    rady = {
        "dafny": "Stáhni Dafny 4.11.0 (ZIP pro svůj systém, obsahuje i Z3) z\n"
                 "  https://github.com/dafny-lang/dafny/releases/tag/v4.11.0\n"
                 "  rozbal ho a složku přidej do PATH; pak zkus `dafny --version`.",
        "dotnet": "Nainstaluj .NET 8 SDK:  https://dotnet.microsoft.com/download/dotnet/8.0",
    }
    raise Chyba(f"Nenašel jsem příkaz `{nastroj}`.\n  {rady.get(nastroj, '')}")


def spust(prikaz: list[str]) -> subprocess.CompletedProcess:
    prostredi = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1")
    return subprocess.run(
        prikaz, cwd=KOREN, env=prostredi, capture_output=True,
        text=True, encoding="utf-8", errors="replace",
    )


def odsad(text: str) -> str:
    return "\n".join("    " + radek for radek in text.strip("\r\n").splitlines())


# ---------------------------------------------------------------------------
# Jednotlivé kroky řetězce
# ---------------------------------------------------------------------------

def bez_komentaru(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def bez_komentaru_toml(text: str) -> str:
    return re.sub(r"#[^\n]*", "", text)


def krok_zakazane_konstrukce() -> None:
    nalezy = []
    for slozka in ("formalni", "implementace"):
        for soubor in sorted((KOREN / slozka).glob("*.dfy")):
            radky = bez_komentaru(soubor.read_text(encoding="utf-8")).splitlines()
            for cislo, radek in enumerate(radky, start=1):
                for vzor, popis in ZAKAZANE:
                    if re.search(vzor, radek):
                        nalezy.append(f"{soubor.relative_to(KOREN).as_posix()}:{cislo}: {popis}")
    nastaveni = bez_komentaru_toml((KOREN / "dfyconfig.toml").read_text(encoding="utf-8"))
    for volba in ("allow-warnings", "allow-axioms", "no-verify"):
        if volba in nastaveni:
            nalezy.append(f"dfyconfig.toml: volba {volba} (vypíná kontroly Dafny)")
    if nalezy:
        raise Chyba("V kódu je konstrukce, která obchází důkaz:\n" + odsad("\n".join(nalezy)))
    print("  V pořádku: žádné assume, axiom, verify false, extern ani expect.")


def krok_dukazy() -> None:
    vysledek = spust([najdi("dafny"), "verify", "dfyconfig.toml"])
    vystup = (vysledek.stdout + vysledek.stderr).strip()
    shrnuti = re.search(r"(\d+) verified, (\d+) errors?", vystup)
    if vysledek.returncode != 0 or not shrnuti or shrnuti.group(2) != "0":
        raise Chyba(
            "Důkaz NEPROŠEL. Stroj neumí potvrdit, že implementace odpovídá specifikaci.\n"
            "Buď je chyba v implementaci, nebo důkazu chybí krok. Výpis Dafny:\n" + odsad(vystup))
    print(f"  V pořádku: {shrnuti.group(1)} tvrzení ověřeno, 0 chyb.")


def krok_preklad() -> None:
    GENEROVANY.parent.mkdir(parents=True, exist_ok=True)
    vysledek = spust([najdi("dafny"), "translate", "cs", "dfyconfig.toml", "--no-verify",
                      "--include-runtime", "--output", str(GENEROVANY)])
    if vysledek.returncode != 0:
        raise Chyba("Překlad do C# selhal:\n" + odsad(vysledek.stdout + vysledek.stderr))
    print(f"  V pořádku: {GENEROVANY.relative_to(KOREN).as_posix()}.cs")


def krok_sestaveni() -> None:
    vysledek = spust([najdi("dotnet"), "build", str(CLI_PROJEKT), "-c", "Release", "-v", "quiet"])
    if vysledek.returncode != 0:
        raise Chyba("Sestavení C# selhalo:\n" + odsad(vysledek.stdout + vysledek.stderr))
    print("  V pořádku: knihovna PojistnaMatematika a konzole Pv.Cli.")


def bunky(radek: str) -> list[str]:
    return [b.strip() for b in radek.strip().strip("|").split("|")]


DRUHY_TABULEK = {
    "Výpočet": "vypocet",            # vstupy a očekávaný výsledek (nebo ODMÍTNOUT)
    "Protipříklad": "protipriklad",  # vstupy a výsledek, který je ŠPATNĚ
    "Platná data": "platna-data",    # data, která se musí přijmout
    "Neplatná data": "neplatna-data",  # data, která se musí odmítnout
}


def nacti_priklady() -> list[dict]:
    """Vytáhne kontrolní příklady z tabulek ve specifikacích.

    Tabulku uvozuje řádek  Výpočet: `Jmeno`  (případně Protipříklad:,
    Platná data:, Neplatná data:). Význam je v docs/sablona-specifikace.md.
    """
    vzor = re.compile(r"^(" + "|".join(DRUHY_TABULEK) + r"):\s*`(\w+)`\s*$")
    priklady = []
    for soubor in sorted(SPECIFIKACE.glob("*.md")):
        radky = soubor.read_text(encoding="utf-8").splitlines()
        i = 0
        while i < len(radky):
            shoda = vzor.match(radky[i].strip())
            if not shoda:
                i += 1
                continue
            j = i + 1
            while j < len(radky) and not radky[j].strip():
                j += 1
            if j + 1 >= len(radky) or not radky[j].lstrip().startswith("|") \
                    or not re.match(r"^\s*\|[\s:|-]+\|\s*$", radky[j + 1]):
                raise Chyba(f"{soubor.name}, řádek {i + 1}: za „{shoda.group(1)}: `{shoda.group(2)}`“ "
                            "čekám tabulku s hlavičkou a oddělovacím řádkem.")
            hlavicka = bunky(radky[j])
            j += 2
            while j < len(radky) and radky[j].lstrip().startswith("|"):
                hodnoty = bunky(radky[j])
                if len(hodnoty) != len(hlavicka):
                    raise Chyba(f"{soubor.name}, řádek {j + 1}: řádek má {len(hodnoty)} sloupců, "
                                f"hlavička {len(hlavicka)}.")
                priklady.append({"soubor": soubor.name, "radek": j + 1, "druh": DRUHY_TABULEK[shoda.group(1)],
                                 "vypocet": shoda.group(2), "hodnoty": dict(zip(hlavicka, hodnoty))})
                j += 1
            i = j
    return priklady


def krok_priklady() -> None:
    priklady = nacti_priklady()
    if not priklady:
        raise Chyba("Ve specifikacích jsem nenašel žádné kontrolní příklady.")
    BUILD.mkdir(exist_ok=True)
    soubor = BUILD / "priklady.json"
    soubor.write_text(json.dumps(priklady, ensure_ascii=False, indent=1), encoding="utf-8")
    vysledek = spust([najdi("dotnet"), str(CLI_DLL), "priklady", str(soubor), str(TABULKA)])
    print(odsad(vysledek.stdout))
    if vysledek.returncode != 0:
        raise Chyba(
            "Kontrolní příklady NESEDÍ" + (":\n" + odsad(vysledek.stderr) if vysledek.stderr.strip() else ".") + "\n"
            "Výpočet je dokázaný proti formální specifikaci, takže chyba je jinde:\n"
            "formální specifikace neodpovídá české, příklad je špatně,\n"
            "nebo chybuje ruční (nedokázaná) fasáda při převodu jednotek.")


def krok_fasada() -> None:
    vysledek = spust([najdi("dotnet"), str(CLI_DLL), "kontroly", str(TABULKA)])
    print(odsad(vysledek.stdout))
    if vysledek.returncode != 0:
        raise Chyba("Fasáda nepropustila kontroly neplatných vstupů:\n" + odsad(vysledek.stderr))


KROKY = [
    ("Zakázané konstrukce (nikdo neobchází důkaz)", krok_zakazane_konstrukce),
    ("Důkazy (dafny verify)", krok_dukazy),
    ("Překlad dokázaného kódu do C#", krok_preklad),
    ("Sestavení C# knihovny", krok_sestaveni),
    ("Kontrolní příklady matematika ze specifikací", krok_priklady),
    ("Ruční fasáda odmítá neplatné vstupy", krok_fasada),
]


# ---------------------------------------------------------------------------
# Příkazy
# ---------------------------------------------------------------------------

def prikaz_over(_argumenty: argparse.Namespace | None = None) -> int:
    for poradi, (nazev, krok) in enumerate(KROKY, start=1):
        nadpis(f"{poradi}/{len(KROKY)} {nazev}")
        krok()
    nadpis("Hotovo")
    print("  Celý řetězec prošel: specifikace → důkaz → C# → kontrolní příklady.")
    return 0


def prikaz_ukazka(_argumenty: argparse.Namespace) -> int:
    if not CLI_DLL.exists():
        print("Knihovna ještě není sestavená, spouštím nejdřív ověření…")
        prikaz_over()
        print()
    vysledek = spust([najdi("dotnet"), str(CLI_DLL), "ukazka", str(TABULKA)])
    print(vysledek.stdout, end="")
    if vysledek.returncode != 0:
        raise Chyba(vysledek.stderr.strip() or "Ukázka selhala.")
    return 0


def otisk_specifikaci() -> dict[str, str]:
    return {soubor.relative_to(KOREN).as_posix(): hashlib.sha256(soubor.read_bytes()).hexdigest()
            for soubor in sorted(SPECIFIKACE.rglob("*")) if soubor.is_file()}


def prikaz_zpracuj(argumenty: argparse.Namespace) -> int:
    specifikace = Path(argumenty.specifikace).resolve()
    if not specifikace.is_file() or SPECIFIKACE not in specifikace.parents:
        raise Chyba(f"Čekám soubor ze složky specifikace/, dostal jsem: {argumenty.specifikace}")
    relativni = specifikace.relative_to(KOREN).as_posix()

    zadani = (f"Zpracuj specifikaci {relativni} přesně podle postupu v souboru AGENTS.md "
              "v kořeni repozitáře. Nic ve složce specifikace/ neměň. Skonči, až projde "
              "`python pv.py over`, nebo až narazíš na nejasnost ve specifikaci – tu pak popiš.")

    vlastni = os.environ.get("PV_AGENT")
    if vlastni:
        prikaz = shlex.split(vlastni, posix=(os.name != "nt")) + [zadani]
    else:
        prikaz = ["claude", "-p", zadani, "--permission-mode", "acceptEdits", "--allowedTools",
                  "Bash(dafny *),Bash(dotnet *),Bash(python *),Bash(python3 *)"]

    program = shutil.which(prikaz[0])
    if not program:
        raise Chyba(
            f"Nenašel jsem příkaz AI agenta `{prikaz[0]}`.\n"
            "  Můžeš nastavit jiný proměnnou PV_AGENT (zadání se přidá jako poslední argument),\n"
            "  například:  PV_AGENT=\"opencode run\"\n"
            "  Nebo otevři repozitář v Claude Code či OpenCode a napiš agentovi ručně:\n"
            f"    {zadani}")

    pred = otisk_specifikaci()
    nadpis(f"AI agent zpracovává {relativni}")
    print(f"  Spouštím: {prikaz[0]} …  (výstup agenta následuje)\n")
    navrat = subprocess.run([program] + prikaz[1:], cwd=KOREN).returncode
    po = otisk_specifikaci()

    if pred != po:
        zmenene = sorted(set(pred) ^ set(po) | {s for s in pred.keys() & po.keys() if pred[s] != po[s]})
        raise Chyba("Agent ZMĚNIL specifikaci matematika. To nesmí – výsledek neber.\n"
                    + odsad("\n".join(zmenene))
                    + "\n  Vrať změny:  git checkout -- specifikace/")
    print("\n  Specifikace matematika zůstaly beze změny.")
    if navrat != 0:
        print(f"  Pozor: agent skončil s návratovým kódem {navrat}.")

    navrat_overeni = prikaz_over()
    ceka = pocet_cekajicich(specifikace.name)
    if ceka:
        raise Chyba(f"Ověření prošlo, ale {ceka} příkladů ze specifikace {specifikace.name} pořád "
                    "ČEKÁ na zpracování.\n  Agent specifikaci nezpracoval (nebo nenapojil výpočet na konzoli).")
    return navrat_overeni


def pocet_cekajicich(jmeno_specifikace: str) -> int:
    """Kolik příkladů dané specifikace hlásí konzole jako nezpracované."""
    vysledek = spust([najdi("dotnet"), str(CLI_DLL), "priklady", str(BUILD / "priklady.json"), str(TABULKA)])
    ceka, v_souboru = 0, False
    for radek in vysledek.stdout.splitlines():
        if not radek.startswith(" "):
            v_souboru = radek.startswith(jmeno_specifikace)
        elif v_souboru and radek.lstrip().startswith("ČEKÁ"):
            ceka += 1
    return ceka


def prikaz_selhani(_argumenty: argparse.Namespace) -> int:
    dafny, dotnet = najdi("dafny"), najdi("dotnet")
    slozka1 = "ukazky-selhani/01-chybna-implementace"
    slozka2 = "ukazky-selhani/02-chybna-specifikace"
    v_poradku = True

    nadpis("Ukázka 1: chybná implementace")
    print("  Implementace má v jednom indexu chybu o jedna. Žádný test se nepouští.\n")
    vysledek = spust([dafny, "verify", f"{slozka1}/JednorazovePojistne.chybne.dfy"])
    vystup = (vysledek.stdout + vysledek.stderr).strip()
    print(odsad(vystup))
    if vysledek.returncode != 0 and "Error" in vystup:
        print("\n  → Stroj chybnou implementaci ODMÍTL. Do C# se vůbec nedostane.")
    else:
        v_poradku = False
        print("\n  → NEČEKANÉ: chybná implementace prošla ověřením!")

    nadpis("Ukázka 2: chybná specifikace")
    print("  Formální specifikace říká „rok <= 2“, česká specifikace „první dva roky“ (rok < 2).")
    print("  Implementace je proti té chybné formální specifikaci správně dokázaná.\n")
    vysledek = spust([dafny, "verify", f"{slozka2}/Odkupne.dfy"])
    vystup = (vysledek.stdout + vysledek.stderr).strip()
    print(odsad(vystup))
    if vysledek.returncode != 0:
        v_poradku = False
        print("\n  → NEČEKANÉ: ukázka 2 neprošla ověřením.")
    else:
        print("\n  → Důkaz PROŠEL. Stroj neví, co matematik myslel; hlídá jen shodu kódu se specifikací.")
        print("  Teď kontrolní příklady matematika (ze specifikace v téže složce):\n")
        cil = BUILD / "selhani-02"
        cil.mkdir(parents=True, exist_ok=True)
        (cil / "Selhani02.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk">\n  <PropertyGroup>\n'
            "    <OutputType>Exe</OutputType>\n    <TargetFramework>net8.0</TargetFramework>\n"
            "    <RollForward>Major</RollForward>\n    <Nullable>disable</Nullable>\n"
            "    <NoWarn>CS0162;CS0164;CS0168;CS0219;CS1717;CS3021;CS8981;CS0105;CS8632</NoWarn>\n"
            "  </PropertyGroup>\n</Project>\n", encoding="utf-8")
        preklad = spust([dafny, "translate", "cs", f"{slozka2}/Odkupne.dfy", "--no-verify",
                         "--include-runtime", "--output", str(cil / "Program")])
        sestaveni = spust([dotnet, "build", str(cil), "-c", "Release", "-v", "quiet"]) \
            if preklad.returncode == 0 else preklad
        if sestaveni.returncode != 0:
            raise Chyba("Ukázku 2 se nepodařilo sestavit:\n" + odsad(sestaveni.stdout + sestaveni.stderr))
        beh = spust([dotnet, str(cil / "bin" / "Release" / "net8.0" / "Selhani02.dll")])
        print(odsad(beh.stdout))
        if "NESEDÍ" in beh.stdout:
            print("\n  → Chybu ve specifikaci odhalily až kontrolní příklady matematika.")
        else:
            v_poradku = False
            print("\n  → NEČEKANÉ: příklady chybu neodhalily.")

    nadpis("Shrnutí")
    print("  Chybu v kódu chytí stroj sám. Chybu ve specifikaci chytí jen člověk a jeho příklady.")
    return 0 if v_poradku else 1


def main() -> int:
    for proud in (sys.stdout, sys.stderr):
        if hasattr(proud, "reconfigure"):
            proud.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        prog="pv.py", description="Pilot: pojistná matematika ze specifikací, dokázaná v Dafny.")
    prikazy = parser.add_subparsers(dest="prikaz", required=True, metavar="příkaz")
    prikazy.add_parser("over", help="ověří celý řetězec (důkazy, překlad, příklady)").set_defaults(f=prikaz_over)
    zpracuj = prikazy.add_parser("zpracuj", help="nechá AI agenta zpracovat specifikaci a pak ověří")
    zpracuj.add_argument("specifikace", help="soubor ze složky specifikace/")
    zpracuj.set_defaults(f=prikaz_zpracuj)
    prikazy.add_parser("ukazka", help="výpočet pro vzorovou smlouvu").set_defaults(f=prikaz_ukazka)
    prikazy.add_parser("selhani", help="předvede chybnou implementaci a chybnou specifikaci").set_defaults(f=prikaz_selhani)
    argumenty = parser.parse_args()

    try:
        return argumenty.f(argumenty)
    except Chyba as chyba:
        print(f"\nCHYBA: {chyba}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
