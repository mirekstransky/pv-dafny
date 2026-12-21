"""Kroky ověření (`python pv.py over`).

Proti pilotu se změnilo:
  - zdroje se kontrolují lexikálně a platí povolený seznam (skener.py),
  - větu „výsledek odpovídá formální specifikaci“ formuluje stroj (brána),
  - Dafny se pouští s výslovným seznamem souborů; dfyconfig.toml se nečte,
  - C# fasádu generuje stroj, konzole s příklady je obecná.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from . import Chyba, generator, rozhrani, skener

VERZE_DAFNY = "4.11.0"
CAS_PRIKLADY_S = 900

DRUHY_TABULEK = {
    "Výpočet": "vypocet",            # vstupy a očekávaný výsledek (nebo ODMÍTNOUT)
    "Protipříklad": "protipriklad",  # vstupy a výsledek, který je ŠPATNĚ
    "Platná data": "platna-data",    # data, která se musí přijmout
    "Neplatná data": "neplatna-data",  # data, která se musí odmítnout
}

# Jména modulů, která by se v C# srazila s něčím jiným než s kódem z Dafny.
REZERVOVANE_MODULY = {"Brana", "Dafny", "System", "PojistnaMatematika", "Microsoft", "Internal", "Kalkulace", "Program"}
_TYP_CSHARP = re.compile(r"\b(?:class|struct|record|enum|interface|namespace)\s+(?:struct\s+|class\s+)?([A-Z][A-Za-z0-9_]*)")


def rezervovane_moduly(koren: Path) -> set[str]:
    """Jména, která modul agenta mít nesmí: pevný seznam a všechny typy
    a jmenné prostory ručně psaného C# (základ knihovny a konzole)."""
    jmena = set(REZERVOVANE_MODULY)
    for slozka in (koren / "dotnet" / "PojistnaMatematika" / "Zaklad", koren / "dotnet" / "Pv.Cli"):
        for soubor in sorted(slozka.glob("*.cs")):
            jmena.update(_TYP_CSHARP.findall(soubor.read_text(encoding="utf-8")))
    return jmena


@dataclass
class Vysledek:
    """Co ověření zjistilo; používá ho příjem, stav a vydání."""
    overeno: int = 0
    seminka: list[int] = field(default_factory=list)
    sedi: int = 0
    ceka: int = 0
    cekajici: dict[str, int] = field(default_factory=dict)    # specifikace → počet čekajících řádků
    manifesty: list[rozhrani.Manifest] = field(default_factory=list)


def nadpis(text: str) -> None:
    print(f"\n=== {text} ===")


def odsad(text: str) -> str:
    return "\n".join("    " + radek for radek in text.strip("\r\n").splitlines())


def najdi(nastroj: str) -> str:
    cesta = shutil.which(nastroj)
    if cesta:
        return cesta
    rady = {
        "dafny": f"Stáhni Dafny {VERZE_DAFNY} (ZIP pro svůj systém, obsahuje i Z3) z\n"
                 f"  https://github.com/dafny-lang/dafny/releases/tag/v{VERZE_DAFNY}\n"
                 "  rozbal ho a složku přidej do PATH; pak zkus `dafny --version`.",
        "dotnet": "Nainstaluj .NET 8 SDK:  https://dotnet.microsoft.com/download/dotnet/8.0",
    }
    raise Chyba(f"Nenašel jsem příkaz `{nastroj}`.\n  {rady.get(nastroj, '')}")


class Retezec:
    def __init__(self, koren: Path):
        self.koren = koren
        self.build = koren / "build"
        self.staging = self.build / "overeni"
        self.generated = koren / "dotnet" / "PojistnaMatematika" / "Generated"
        self.cli_projekt = koren / "dotnet" / "Pv.Cli"
        self.cli_dll = self.cli_projekt / "bin" / "Release" / "net8.0" / "Pv.Cli.dll"
        self.tabulka = koren / "data" / "umrtnostni-tabulka-ilustrativni.csv"
        self.vysledek = Vysledek()
        self.vyzaduj_zmenu: list[str] = []     # jednotky, u kterých musí být změna doložená důkazem
        self._soubory: list[Path] = []

    # -- pomocné ------------------------------------------------------------

    def spust(self, prikaz: list[str], cas: int | None = None) -> subprocess.CompletedProcess:
        prostredi = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1")
        try:
            return subprocess.run(prikaz, cwd=self.koren, env=prostredi, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=cas)
        except subprocess.TimeoutExpired:
            raise Chyba(f"Příkaz `{Path(prikaz[0]).name} {prikaz[1] if len(prikaz) > 1 else ''}` "
                        f"neskončil do {cas} s. Výpočet se pravděpodobně zacyklil.") from None

    def _bez_stagingu(self, text: str) -> str:
        return text.replace(self.staging.as_posix() + "/", "").replace(str(self.staging) + os.sep, "")

    # -- 1. zdroje ----------------------------------------------------------

    def krok_zdroje(self) -> None:
        nalezy: list[skener.Nalez] = []
        rezervovane = rezervovane_moduly(self.koren)
        moduly: dict[str, str] = {}
        pocet = 0
        for slozka in ("formalni", "implementace"):
            for cesta in sorted((self.koren / slozka).rglob("*")):
                if cesta.is_dir():
                    nalezy.append(skener.Nalez(cesta.relative_to(self.koren).as_posix(), 0,
                                               "podsložky nejsou povolené"))
                    continue
                rel = cesta.relative_to(self.koren).as_posix()
                if cesta.suffix != ".dfy" or not re.fullmatch(r"[A-Z][A-Za-z0-9]*\.dfy", cesta.name):
                    nalezy.append(skener.Nalez(rel, 0, "ve složce smí být jen soubory Jmeno.dfy"))
                    continue
                pocet += 1
                n, jmena, _ = skener.zkontroluj_soubor(cesta, self.koren)
                nalezy += n
                for jmeno in jmena:
                    if jmeno in rezervovane or not re.fullmatch(r"[A-Z][A-Za-z0-9]*", jmeno):
                        nalezy.append(skener.Nalez(rel, 0, f"jméno modulu `{jmeno}` není povolené"))
                    elif jmeno in moduly:
                        nalezy.append(skener.Nalez(rel, 0, f"modul `{jmeno}` už definuje {moduly[jmeno]}"))
                    elif not jmeno.startswith(cesta.stem) and (cesta.name, jmeno) != ("Lemmata.dfy", "Algebra"):
                        nalezy.append(skener.Nalez(
                            rel, 0, f"modul `{jmeno}`: jméno modulu musí začínat jménem souboru ({cesta.stem})"))
                    elif (jmeno.endswith("Spec") or jmeno == "Zaklady") != (slozka == "formalni"):
                        nalezy.append(skener.Nalez(
                            rel, 0, f"modul `{jmeno}`: moduly formální specifikace (jméno končí „Spec“) patří "
                                    "do formalni/, ostatní do implementace/"))
                    else:
                        moduly[jmeno] = rel
        # Předchozí verze specifikace smí zapsat jen nástroj při otevření změny.
        for cesta in sorted((self.koren / "formalni").glob("*Pred.dfy")):
            jednotka = cesta.stem[:-len("Pred")]
            if rozhrani.nacti_zaznam_zmeny(self.koren, jednotka) is None:
                nalezy.append(skener.Nalez(cesta.relative_to(self.koren).as_posix(), 0,
                                           "předchozí verze specifikace bez otevřené změny (zmeny/"
                                           f"{jednotka}.json); zapisuje ji jen `python pv.py zmena`"))
        if nalezy:
            raise Chyba("Zdroje v Dafny obsahují něco, co není povolené:\n"
                        + odsad("\n".join(str(n) for n in nalezy)))
        print(f"  V pořádku: {pocet} souborů, jen povolené konstrukce a atributy.")

    # -- 2. rozhraní a brána ------------------------------------------------

    def krok_rozhrani(self) -> None:
        manifesty = rozhrani.nacti(self.koren)
        self.vysledek.manifesty = manifesty
        if self.staging.exists():
            shutil.rmtree(self.staging)
        self._soubory = []
        for slozka in ("formalni", "implementace"):
            (self.staging / slozka).mkdir(parents=True)
            for cesta in sorted((self.koren / slozka).glob("*.dfy")):
                cil = self.staging / slozka / cesta.name
                shutil.copyfile(cesta, cil)
                self._soubory.append(cil)
        brana = self.staging / "Brana.dfy"
        brana.write_text(generator.brana_dfy(manifesty), encoding="utf-8")
        self._soubory.append(brana)
        (self.build / "rozhrani.json").write_text(generator.rozhrani_json(manifesty), encoding="utf-8")
        pocet = sum(len(m.vypocty) for m in manifesty)
        for jednotka in self.vyzaduj_zmenu:
            if rozhrani.nacti_zaznam_zmeny(self.koren, jednotka) is None:
                continue
            chybi = rozhrani.chybi_dukaz_zmeny(self.koren, manifesty, jednotka)
            if chybi:
                raise Chyba(f"Jednotka {jednotka} má otevřenou změnu, ale těmto výpočtům chybí v manifestu oddíl "
                            f"`zmena` s důkazem, že se mimo oblast nic nezměnilo: {', '.join(chybi)}.")
        zmen = sum(1 for m in manifesty for v in m.vypocty if v.zmena)
        print(f"  V pořádku: {len(manifesty)} manifestů, {pocet} výpočtů; brána vygenerována."
              + (f" Změn proti předchozí verzi k dokázání: {zmen}." if zmen else ""))

    # -- 3. důkazy ----------------------------------------------------------

    def _dafny(self) -> str:
        dafny = najdi("dafny")
        verze = self.spust([dafny, "--version"]).stdout.strip()
        if not verze.startswith(VERZE_DAFNY):
            raise Chyba(f"Čekám Dafny {VERZE_DAFNY}, nainstalované je {verze or '(neznámá verze)'}.\n"
                        "  Důkazy jsou citlivé na verzi ověřovače, proto je připnutá.")
        return dafny

    def _over_jednou(self, dafny: str, seminko: int | None) -> int:
        prikaz = [dafny, "verify"] + [str(s) for s in self._soubory]
        if seminko is not None:
            prikaz += ["--boogie", f"/randomSeed:{seminko}"]
        beh = self.spust(prikaz)
        vystup = self._bez_stagingu((beh.stdout + beh.stderr).strip())
        shrnuti = re.search(r"(\d+) verified, (\d+) errors?", vystup)
        popis = "" if seminko is None else f" (semínko {seminko})"
        if beh.returncode != 0 or not shrnuti or shrnuti.group(2) != "0":
            raise Chyba(
                f"Důkaz NEPROŠEL{popis}. Stroj neumí potvrdit, že implementace odpovídá specifikaci.\n"
                "Buď je chyba v implementaci, důkazu chybí krok, nebo metoda nemá kontrakt,\n"
                "který brána potřebuje. Výpis Dafny:\n" + odsad(vystup))
        if re.search(r"\bWarning\b", vystup) or int(shrnuti.group(1)) == 0:
            raise Chyba(f"Dafny{popis} hlásí varování nebo nic neověřilo. V produkční variantě se "
                        "varování nepřipouští:\n" + odsad(vystup))
        return int(shrnuti.group(1))

    def krok_dukazy(self, seminka: int = 0, nahodna: bool = False) -> None:
        """Ověří důkazy; navíc je zopakuje s `seminka` dalšími semínky řešiče.

        Bez `nahodna` jsou semínka 1..N (opakovatelné, pro ladění). S `nahodna`
        se losují: příjem a vydání tak zkoušejí jiná semínka než ten, kdo důkaz
        psal, a důkaz nejde vyladit na předem známou sadu.
        """
        dafny = self._dafny()
        self.vysledek.overeno = self._over_jednou(dafny, None)
        if nahodna:
            sada = sorted(secrets.SystemRandom().sample(range(1000, 1_000_000), seminka))
        else:
            sada = list(range(1, seminka + 1))
        for seminko in sada:
            self._over_jednou(dafny, seminko)
            self.vysledek.seminka.append(seminko)
        audit = self.spust([dafny, "audit"] + [str(s) for s in self._soubory])
        vystup = self._bez_stagingu((audit.stdout + audit.stderr).strip())
        if "0 findings" not in vystup:
            raise Chyba("`dafny audit` našel v kódu nedoložený předpoklad:\n" + odsad(vystup))
        navic = ""
        if sada:
            druh = "vylosovaných " if nahodna else ""
            navic = (f", stabilní při {len(sada)} dalších {druh}semínkách"
                     + (f" ({', '.join(map(str, sada))})" if nahodna else ""))
        print(f"  V pořádku: {self.vysledek.overeno} tvrzení ověřeno, 0 chyb, 0 varování{navic}; audit bez nálezu.")

    # -- 4. překlad ---------------------------------------------------------

    def krok_preklad(self) -> None:
        if self.generated.exists():
            shutil.rmtree(self.generated)
        self.generated.mkdir(parents=True)
        beh = self.spust([najdi("dafny"), "translate", "cs"] + [str(s) for s in self._soubory]
                         + ["--no-verify", "--include-runtime", "--output",
                            str(self.generated / "PojistnaMatematika")])
        if beh.returncode != 0 or not (self.generated / "PojistnaMatematika.cs").is_file():
            raise Chyba("Překlad do C# selhal:\n" + odsad(self._bez_stagingu(beh.stdout + beh.stderr)))
        (self.generated / "Kalkulace.g.cs").write_text(
            generator.kalkulace_cs(self.vysledek.manifesty), encoding="utf-8")
        for zbytek in self.generated.iterdir():
            if zbytek.name not in ("PojistnaMatematika.cs", "Kalkulace.g.cs"):
                zbytek.unlink()
        print("  V pořádku: dokázaný kód a vygenerovaná fasáda v dotnet/PojistnaMatematika/Generated/.")

    # -- 5. sestavení -------------------------------------------------------

    def krok_sestaveni(self) -> None:
        beh = self.spust([najdi("dotnet"), "build", str(self.cli_projekt), "-c", "Release", "-v", "quiet"])
        if beh.returncode != 0:
            raise Chyba("Sestavení C# selhalo:\n" + odsad(beh.stdout + beh.stderr))
        print("  V pořádku: knihovna PojistnaMatematika a konzole Pv.Cli.")

    # -- 6. příklady --------------------------------------------------------

    def krok_priklady(self) -> None:
        priklady = nacti_priklady(self.koren)
        if not priklady:
            raise Chyba("Ve specifikacích jsem nenašel žádné kontrolní příklady.")
        # Každý výpočet z manifestu musí mít ve své specifikaci aspoň jeden
        # kontrolní příklad (řadě stačí příklady výpočtu „prvek řady“).
        # Výpočet, který specifikace nežádá, se tak do knihovny nedostane.
        maji = {(p["soubor"], p["vypocet"]) for p in priklady if p["druh"] == "vypocet"}
        bez = []
        for m in self.vysledek.manifesty:
            for v in m.vypocty:
                pres_prvek = any(o.prvek_z == v.jmeno and (m.specifikace, o.jmeno) in maji for o in m.vypocty)
                if (m.specifikace, v.jmeno) not in maji and not pres_prvek:
                    bez.append(f"    {v.jmeno} (rozhrani/{m.jednotka}.toml, specifikace/{m.specifikace})")
        if bez:
            raise Chyba("Tyto výpočty nemají ve své specifikaci žádný kontrolní příklad:\n" + "\n".join(bez)
                        + "\n  Výpočet musí být ve specifikaci uvedený řádkem „Výpočet: `Jmeno`“ s tabulkou příkladů.\n"
                        "  Výpočet, který specifikace nežádá, do manifestu nepatří.")
        soubor = self.build / "priklady.json"
        soubor.write_text(json.dumps(priklady, ensure_ascii=False, indent=1), encoding="utf-8")
        beh = self.spust([najdi("dotnet"), str(self.cli_dll), "priklady", str(soubor),
                          str(self.build / "rozhrani.json"), str(self.tabulka)], cas=CAS_PRIKLADY_S)
        print(odsad(beh.stdout))
        shrnuti = re.search(r"Kontrolní příklady: (\d+) sedí, (\d+) nesedí, (\d+) čeká", beh.stdout)
        if beh.returncode != 0 or not shrnuti or shrnuti.group(2) != "0":
            raise Chyba(
                "Kontrolní příklady NESEDÍ" + (":\n" + odsad(beh.stderr) if beh.stderr.strip() else ".") + "\n"
                "Výpočet je dokázaný proti formální specifikaci, takže chyba je jinde:\n"
                "formální specifikace neodpovídá české, příklad je špatně,\n"
                "nebo manifest přiřazuje sloupce a jednotky jinak, než říká specifikace.")
        self.vysledek.sedi, self.vysledek.ceka = int(shrnuti.group(1)), int(shrnuti.group(3))
        skupina = None
        for radek in beh.stdout.splitlines():
            if radek and not radek.startswith(" "):
                skupina = radek.split(" – ")[0]
            elif skupina and radek.lstrip().startswith("ČEKÁ"):
                self.vysledek.cekajici[skupina] = self.vysledek.cekajici.get(skupina, 0) + 1

    # -- 7. převody ---------------------------------------------------------

    def krok_prevody(self) -> None:
        beh = self.spust([najdi("dotnet"), str(self.cli_dll), "prevody", str(self.build / "priklady.json"),
                          str(self.build / "rozhrani.json"), str(self.tabulka)], cas=CAS_PRIKLADY_S)
        print(odsad(beh.stdout))
        if beh.returncode != 0:
            raise Chyba("Knihovna přijala částku nebo procenta, které nejdou přesně převést:\n"
                        + odsad(beh.stderr))

    # -- celý řetězec -------------------------------------------------------

    def over(self, seminka: int = 0, nahodna: bool = False) -> Vysledek:
        kroky = [
            ("Zdroje v Dafny (jen povolené konstrukce)", self.krok_zdroje),
            ("Rozhraní výpočtů a brána", self.krok_rozhrani),
            ("Důkazy včetně brány (dafny verify, dafny audit)", lambda: self.krok_dukazy(seminka, nahodna)),
            ("Překlad dokázaného kódu do C# a fasáda", self.krok_preklad),
            ("Sestavení C# knihovny", self.krok_sestaveni),
            ("Kontrolní příklady matematika ze specifikací", self.krok_priklady),
            ("Převody jednotek odmítají nepřesné vstupy", self.krok_prevody),
        ]
        for poradi, (nazev, krok) in enumerate(kroky, start=1):
            nadpis(f"{poradi}/{len(kroky)} {nazev}")
            krok()
        return self.vysledek


# ---------------------------------------------------------------------------
# Kontrolní příklady ze specifikací
# ---------------------------------------------------------------------------

def bunky(radek: str) -> list[str]:
    return [b.strip() for b in radek.strip().strip("|").split("|")]


def nacti_priklady(koren: Path) -> list[dict]:
    """Vytáhne kontrolní příklady z tabulek ve specifikacích.

    Tabulku uvozuje řádek  Výpočet: `Jmeno`  (případně Protipříklad:,
    Platná data:, Neplatná data:). Význam je v docs/sablona-specifikace.md.
    """
    vzor = re.compile(r"^(" + "|".join(DRUHY_TABULEK) + r"):\s*`(\w+)`\s*$")
    priklady = []
    for soubor in sorted((koren / "specifikace").glob("*.md")):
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
