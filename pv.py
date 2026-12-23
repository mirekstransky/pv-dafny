#!/usr/bin/env python3
"""pv.py – pojistná matematika ze specifikací, dokázaná v Dafny (produkční varianta).

    python pv.py over                          ověří celý řetězec
    python pv.py stav                          co je zpracované a co čeká na schválení
    python pv.py zpracuj specifikace/<soubor>  nechá AI zpracovat specifikaci v oddělené kopii a přijme výsledek
    python pv.py prijmi <složka>               přijme práci agenta z jeho kopie (kontrola z této základny)
    python pv.py schval <Jednotka> --kdo "…"   zapíše schválení formální specifikace člověkem
    python pv.py vydej --verze X               vyrobí knihovnu a osvědčení (jen když je vše schválené)
    python pv.py rozeber <adaptér> …           stroj sestaví specifikaci ze starého kódu v C# (AI jen s --ai, --popis)
    python pv.py zmer <složka>                 kolik metod v tvém kódu C# by stroj zvládl (kód jen čte)
    python pv.py extrahuj <soubor.cs> …        nechá AI napsat specifikaci ze starého kódu v C#
    python pv.py diagnostikuj tikety/<tiket> … nechá AI najít příčinu tiketu ve specifikaci
    python pv.py zapracuj specifikace/<soubor> nechá AI zapracovat schválenou změnu specifikace a přijme výsledek
    python pv.py zmena <Jednotka>              jen otevře změnu (uloží předchozí verzi); zapracuj to dělá samo
    python pv.py rozdil <Jednotka>             rozdílový test proti starému kódu podle rozdil/<Jednotka>.toml
    python pv.py ukazka                        výpočet pro vzorovou smlouvu
    python pv.py selhani                       předvede, co stroj chytí a co ne
    python pv.py autotest [--uplne]            testy samotného nástroje (odolnost kontroly)

Potřebuje Python 3.11+, Dafny 4.11.0 a .NET 8 SDK. Žádné další balíčky.
Návrh a záruky: docs/produkcni-varianta.md.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit("pv.py potřebuje Python 3.11 nebo novější (kvůli čtení souborů TOML).")

from pvlib import Chyba, agenti, prijem, rozdil, rozhrani, schvaleni
from pvlib.extrakce import adapter as tvorba, mereni, prikaz as rozbor
from pvlib.retezec import Retezec, nadpis, najdi, odsad

KOREN = Path(__file__).resolve().parent
SPECIFIKACE = KOREN / "specifikace"
BUILD = KOREN / "build"


# ---------------------------------------------------------------------------
# over
# ---------------------------------------------------------------------------

def prikaz_over(argumenty: argparse.Namespace) -> int:
    retezec = Retezec(KOREN)
    retezec.vyzaduj_zmenu = argumenty.vyzaduj_zmenu or []
    vysledek = retezec.over(argumenty.seminka, argumenty.nahodna)
    for specifikace in argumenty.vyzaduj or []:
        if not any(m.specifikace == specifikace for m in vysledek.manifesty):
            raise Chyba(f"Specifikace {specifikace} nemá manifest v rozhrani/; není zpracovaná.")
        if vysledek.cekajici.get(specifikace):
            raise Chyba(f"{vysledek.cekajici[specifikace]} příkladů ze specifikace {specifikace} pořád ČEKÁ. "
                        "Manifest nepokrývá všechny výpočty, které specifikace uvádí.")
    nadpis("Hotovo")
    print("  Celý řetězec prošel: zdroje → brána → důkaz → C# → kontrolní příklady.")
    if vysledek.ceka:
        print(f"  {vysledek.ceka} příkladů čeká na zpracování své specifikace ({', '.join(sorted(vysledek.cekajici))}).")
    print("  Co je schválené člověkem, ukáže `python pv.py stav`.")
    return 0


# ---------------------------------------------------------------------------
# zmena
# ---------------------------------------------------------------------------

def prikaz_zmena(argumenty: argparse.Namespace) -> int:
    zapsane = rozhrani.otevri_zmenu(KOREN, argumenty.jednotka)
    nadpis(f"Změna jednotky {argumenty.jednotka} je otevřená")
    for rel in zapsane:
        print(f"  zapsáno: {rel}")
    print("  Dosavadní formální specifikace je uložená jako předchozí verze. Commitni ji.\n"
          "  Agent teď upraví formální specifikaci, implementaci a manifest; do manifestu ke každému\n"
          "  výpočtu doplní oddíl `zmena` (viz AGENTS.md). Příjem:\n"
          f"    python pv.py prijmi <složka> --uprava {argumenty.jednotka} --zapis")
    return 0


# ---------------------------------------------------------------------------
# ukazka a selhani
# ---------------------------------------------------------------------------

def prikaz_ukazka(_argumenty: argparse.Namespace) -> int:
    retezec = Retezec(KOREN)
    if not retezec.cli_dll.exists():
        print("Knihovna ještě není sestavená, spouštím nejdřív ověření…")
        retezec.over()
        print()
    vysledek = retezec.spust([najdi("dotnet"), str(retezec.cli_dll), "ukazka", str(retezec.tabulka)])
    print(vysledek.stdout, end="")
    if vysledek.returncode != 0:
        raise Chyba(vysledek.stderr.strip() or "Ukázka selhala.")
    return 0


def prikaz_selhani(_argumenty: argparse.Namespace) -> int:
    retezec = Retezec(KOREN)
    spust = retezec.spust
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


# ---------------------------------------------------------------------------
# autotest
# ---------------------------------------------------------------------------

def prikaz_autotest(argumenty: argparse.Namespace) -> int:
    prostredi = dict(os.environ)
    if argumenty.uplne:
        prostredi["PV_UPLNE"] = "1"
    return subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "testy", "-p", "test_*.py", "-v"],
                          cwd=KOREN, env=prostredi).returncode


def main() -> int:
    for proud in (sys.stdout, sys.stderr):
        if hasattr(proud, "reconfigure"):
            proud.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)

    parser = argparse.ArgumentParser(
        prog="pv.py", description="Pojistná matematika ze specifikací, dokázaná v Dafny (produkční varianta).")
    prikazy = parser.add_subparsers(dest="prikaz", required=True, metavar="příkaz")

    over = prikazy.add_parser("over", help="ověří celý řetězec (zdroje, brána, důkazy, překlad, příklady)")
    over.add_argument("--seminka", type=int, default=0, metavar="N",
                      help="ověřit důkazy navíc s N dalšími semínky řešiče (stabilita)")
    over.add_argument("--nahodna-seminka", action="store_true", dest="nahodna",
                      help="semínka vylosovat místo 1..N (tak to dělá příjem a vydání)")
    over.add_argument("--vyzaduj", action="append", metavar="SPECIFIKACE",
                      help="selhat, když příklady této specifikace čekají na zpracování")
    over.add_argument("--vyzaduj-zmenu", action="append", metavar="JEDNOTKA", dest="vyzaduj_zmenu",
                      help="selhat, když má jednotka otevřenou změnu a některému výpočtu chybí důkaz „jinde beze změny“")
    over.set_defaults(f=prikaz_over)

    zmena = prikazy.add_parser("zmena", help="otevře změnu jednotky: uloží dosavadní formální specifikaci jako předchozí")
    zmena.add_argument("jednotka")
    zmena.set_defaults(f=prikaz_zmena)

    rozd = prikazy.add_parser("rozdil", help="rozdílový test dokázané knihovny proti starému kódu (rozdil/<Jednotka>.toml)")
    rozd.add_argument("jednotka")
    rozd.add_argument("--pocet", type=int, default=20000, metavar="N", help="počet náhodných vstupů na výpočet")
    rozd.add_argument("--seminko", type=int, default=1, metavar="S")
    rozd.add_argument("--bez-overeni", action="store_true", dest="bez_overeni",
                      help="nepouštět předtím `over` (knihovna už je sestavená z aktuálních zdrojů)")
    rozd.set_defaults(f=lambda a: rozdil.prikaz_rozdil(KOREN, a.jednotka, a.pocet, a.seminko, not a.bez_overeni))

    prikazy.add_parser("stav", help="co je zpracované, schválené a co čeká") \
        .set_defaults(f=lambda a: schvaleni.prikaz_stav(KOREN))

    zpracuj = prikazy.add_parser("zpracuj", help="nechá AI agenta zpracovat specifikaci v oddělené kopii a přijme výsledek")
    zpracuj.add_argument("specifikace", help="soubor ze složky specifikace/")
    zpracuj.add_argument("--seminka", type=int, default=5, metavar="N")
    zpracuj.set_defaults(f=lambda a: agenti.zpracuj(KOREN, a.specifikace, a.seminka))

    rozeber = prikazy.add_parser("rozeber", help="cesta B: stroj bez AI sestaví specifikaci ze starého kódu v C#")
    rozeber.add_argument("adapter", help="složka s projektem adaptéru (například stare/TarifAdapter)")
    rozeber.add_argument("--jako", required=True, metavar="NN-nazev", help="jméno nové specifikace bez přípony")
    rozeber.add_argument("--vypocet", required=True, action="append", metavar="JMENO=METODA",
                         help="jméno výpočtu a metoda adaptéru; řada, jejíž první hodnota je rok 1, končí @1 (dá se opakovat)")
    rozeber.add_argument("--data", default="data", metavar="SLOŽKA", help="složka s daty pro adaptér")
    rozeber.add_argument("--trida", metavar="TRIDA", help="třída adaptéru (výchozí: <složka>.Adapter)")
    rozeber.add_argument("--kultura", default="cs-CZ", metavar="KULTURA", help="jazykové nastavení produkčního serveru: cs-CZ (výchozí), en-US, neutralni…")
    rozeber.add_argument("--popis", action="store_true", help="AI doplní názvy a popisy; vzorce ani příklady měnit nemůže")
    rozeber.add_argument("--ai", action="store_true", help="když stroj některému místu nerozumí, smí ho AI zapsat jednodušeji; výsledek ověří stroj")
    rozeber.add_argument("--ai-vzorec", action="store_true", help="když stroj kódu nerozumí, napíše vzorce česky AI; stroj je ověří proti původnímu programu")
    rozeber.add_argument("--zkus-vzorec", action="store_true", help="jen porovná extrakce/NN-nazev-vzorec.md s programem; nic nezapíše")
    rozeber.add_argument("--zkus", action="store_true", help="jen vyzkouší, jestli stroj kódu rozumí; nic nezapíše")
    rozeber.add_argument("--kontrola", action="store_true", help="jen ověří, že uložená specifikace pořád odpovídá kódu")
    rozeber.set_defaults(f=lambda a: rozbor.prikaz_rozeber(KOREN, a.adapter, a.jako, a.vypocet, a.data, a.trida, a.popis, a.kontrola, a.ai, a.zkus, a.kultura, a.ai_vzorec, a.zkus_vzorec))

    adapter = prikazy.add_parser("adapter", help="cesta B: stroj napíše adaptér ke staré metodě podle její hlavičky")
    adapter.add_argument("projekt", help="složka s projektem starého kódu (například stare/Provize)")
    adapter.add_argument("--metoda", required=True, metavar="TRIDA.METODA", help="metoda, která počítá")
    adapter.add_argument("--jako", metavar="JMENO", help="jméno složky a projektu adaptéru (výchozí: <Metoda>Adapter)")
    adapter.set_defaults(f=lambda a: tvorba.prikaz_adapter(KOREN, a.projekt, a.metoda, a.jako))

    zmer = prikazy.add_parser("zmer", help="cesta B: spočítá, kolik metod v cizí složce s C# by stroj zvládl (kód jen čte)")
    zmer.add_argument("slozka", nargs="+", help="složka se zdrojáky; může být kdekoli na disku")
    zmer.set_defaults(f=lambda a: mereni.prikaz_zmer(KOREN, a.slozka))

    extrahuj = prikazy.add_parser("extrahuj", help="cesta B: nechá AI agenta napsat specifikaci ze starého kódu v C#")
    extrahuj.add_argument("zdroj", help="soubor .cs se starou metodou (uvnitř repozitáře)")
    extrahuj.add_argument("--metoda", required=True, metavar="TRIDA.METODA")
    extrahuj.add_argument("--jako", required=True, metavar="NN-nazev", help="jméno nové specifikace bez přípony")
    extrahuj.add_argument("--vypocet", required=True, action="append", metavar="JMENO",
                          help="jméno výpočtu ve specifikaci; jde uvést víckrát")
    extrahuj.add_argument("--spusteni", metavar="PŘÍKAZ", help="jak starý kód spustit z příkazové řádky")
    extrahuj.set_defaults(f=lambda a: agenti.extrahuj(KOREN, a.zdroj, a.metoda, a.jako, a.vypocet, a.spusteni))

    diagnostikuj = prikazy.add_parser("diagnostikuj", help="cesta B: nechá AI agenta najít příčinu tiketu")
    diagnostikuj.add_argument("tiket", help="soubor ze složky tikety/")
    diagnostikuj.add_argument("--specifikace", required=True, help="soubor ze složky specifikace/")
    diagnostikuj.set_defaults(f=lambda a: agenti.diagnostikuj(KOREN, a.tiket, a.specifikace))

    zapracuj = prikazy.add_parser("zapracuj", help="cesta B: otevře změnu, nechá ji AI agenta zapracovat a přijme výsledek")
    zapracuj.add_argument("specifikace", help="upravená specifikace ze složky specifikace/")
    zapracuj.add_argument("--seminka", type=int, default=5, metavar="N")
    zapracuj.set_defaults(f=lambda a: agenti.zapracuj(KOREN, a.specifikace, a.seminka))

    prijmi = prikazy.add_parser("prijmi", help="přijme práci agenta z jeho kopie repozitáře")
    prijmi.add_argument("slozka", help="kopie repozitáře, ve které agent pracoval")
    prijmi.add_argument("--zapis", action="store_true", help="po úspěchu zapsat převzaté soubory sem")
    prijmi.add_argument("--uprava", action="append", default=[], metavar="JEDNOTKA",
                        help="povolit změnu existujících souborů této jednotky")
    prijmi.add_argument("--seminka", type=int, default=5, metavar="N",
                        help="počet vylosovaných semínek, se kterými se důkazy zopakují")
    prijmi.set_defaults(f=lambda a: prijem.prijmi(KOREN, Path(a.slozka), a.zapis, a.uprava, a.seminka))

    schval = prikazy.add_parser("schval", help="zapíše schválení formální specifikace člověkem")
    schval.add_argument("jednotka", help="jméno manifestu bez přípony, např. Rezerva")
    schval.add_argument("--kdo", required=True, help="jméno schvalovatele")
    schval.set_defaults(f=lambda a: schvaleni.prikaz_schval(KOREN, a.jednotka, a.kdo))

    vydej = prikazy.add_parser("vydej", help="vyrobí knihovnu a osvědčení; jen když je vše schválené")
    vydej.add_argument("--verze", required=True)
    vydej.add_argument("--seminka", type=int, default=10, metavar="N",
                       help="počet vylosovaných semínek, se kterými se důkazy zopakují")
    vydej.add_argument("--i-s-neulozenymi-zmenami", action="store_true", dest="neulozene",
                       help="nevyžadovat čistou pracovní kopii (jen na zkoušku)")
    vydej.set_defaults(f=lambda a: schvaleni.prikaz_vydej(KOREN, a.verze, a.seminka, a.neulozene))

    prikazy.add_parser("ukazka", help="výpočet pro vzorovou smlouvu").set_defaults(f=prikaz_ukazka)
    prikazy.add_parser("selhani", help="předvede chybnou implementaci a chybnou specifikaci").set_defaults(f=prikaz_selhani)
    autotest = prikazy.add_parser("autotest", help="testy samotného nástroje")
    autotest.add_argument("--uplne", action="store_true", help="včetně pomalých testů odolnosti (desítky minut)")
    autotest.set_defaults(f=prikaz_autotest)

    argumenty = parser.parse_args()
    try:
        return argumenty.f(argumenty)
    except Chyba as chyba:
        print(f"\nCHYBA: {chyba}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
