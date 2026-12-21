"""Mutační test formální specifikace.

Otázka: kdyby AI přepsala českou specifikaci do formální s malou chybou,
poznaly by to kontrolní příklady matematika?

Postup: ve formálních specifikacích (formalni/*.dfy) udělá vždy JEDNU malou
změnu v těle funkce nebo predikátu („mutant“) a pustí kontrolní příklady ze
specifikací přímo proti zmutované formální specifikaci (ne proti implementaci).

  odhalen   aspoň jeden příklad nesedí, nebo výpočet spadne či se zacyklí
  přežil    všechny příklady sedí – taková chyba by prošla bez povšimnutí
  neplatný  mutant nejde přeložit; nepočítá se

Spuštění:  python nastroje/mutacni_test.py [--jen Soubor.dfy] [--limit N]
Výsledek:  build/mutace/vysledky.json a souhrn na výstupu.
Potřebuje Dafny a .NET stejně jako pv.py. Trvá desítky minut.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

KOREN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOREN))
from pvlib.retezec import Retezec, nacti_priklady, najdi  # noqa: E402  (čtení příkladů z Markdownu)

_RETEZEC = Retezec(KOREN)

FORMALNI = KOREN / "formalni"
PRACE = KOREN / "build" / "mutace"

TOKEN = re.compile(r"<==>|==>|<==|=>|<=|>=|==|!=|&&|\|\||[<>+\-*/]|\b\d+\.\d+\b|\b\d+\b")
ZAMENY = {
    "<=": ["<"], "<": ["<="], ">=": [">"], ">": [">="], "==": ["!="], "!=": ["=="],
    "&&": ["||"], "||": ["&&"], "+": ["-"], "-": ["+"], "*": ["+"], "/": ["*"],
}
VOLANI_TVRZENI = re.compile(r"^\s*[A-Za-z_][\w.]*\(.*\);\s*$")
HLAVICKA = re.compile(r"^(\s*)(opaque\s+)?(function|predicate)\s+(\w+)")


def zameny_cisla(text: str) -> list[str]:
    if "." in text:
        pevne = {"0.0": ["1.0"], "1.0": ["0.0", "2.0"], "0.5": ["0.0", "1.0"],
                 "10000.0": ["1000.0"], "100000.0": ["10000.0"]}
        return pevne.get(text, [str(float(text) + 1.0)])
    n = int(text)
    if n >= 1000:
        return [str(n // 10), str(n + 1)]
    return [str(n + 1)] + ([str(n - 1)] if n >= 1 else [])


def najdi_mutanty(soubor: Path) -> list[dict]:
    """Všechny jednotlivé změny v tělech (neghost) funkcí a predikátů."""
    radky = soubor.read_text(encoding="utf-8").splitlines()
    mutanty, funkce, odsazeni, v_tele = [], None, "", False
    for cislo, radek in enumerate(radky):
        if not v_tele:
            shoda = HLAVICKA.match(radek)
            if shoda and not radek.lstrip().startswith("ghost"):
                funkce, odsazeni = shoda.group(4), shoda.group(1)
                if radek.rstrip().endswith("{"):
                    v_tele = True
            elif funkce and radek.rstrip() == odsazeni + "{":
                v_tele = True
            elif funkce and re.match(r"^\s*(lemma|method|ghost|datatype|module|import)\b", radek):
                funkce = None
            continue
        if radek.rstrip() == odsazeni + "}":
            v_tele, funkce = False, None
            continue
        kod = radek.split("//")[0]
        if VOLANI_TVRZENI.match(kod):
            continue
        for shoda in TOKEN.finditer(kod):
            token = shoda.group(0)
            if token in ("<==>", "==>", "<==", "=>"):
                continue
            nahrady = ZAMENY.get(token) or (zameny_cisla(token) if token[0].isdigit() else [])
            for nahrada in nahrady:
                novy = radek[:shoda.start()] + nahrada + radek[shoda.end():]
                mutanty.append({"soubor": soubor.name, "radek": cislo + 1, "funkce": funkce,
                                "puvodne": radek.strip(), "nove": novy.strip(),
                                "zmena": f"{token} → {nahrada}", "_radky": cislo, "_text": novy})
    return mutanty


# ---------------------------------------------------------------------------
# Zkušební program: pustí příklady proti funkcím formální specifikace
# ---------------------------------------------------------------------------

def cislo(text: str) -> str:
    return text.replace(" ", "").replace("\u00a0", "").replace(",", ".")


def setiny(text: str) -> int:
    """Číslo s nejvýše dvěma desetinnými místy jako celé setiny (haléře, bazické body)."""
    cast = cislo(text)
    zaporne = cast.startswith("-")
    cela, _, des = cast.lstrip("-").partition(".")
    hodnota = int(cela) * 100 + int((des + "00")[:2])
    return -hodnota if zaporne else hodnota


halere = setiny
body = setiny


def sestav_zkousku() -> tuple[str, list[tuple[str, str]]]:
    """Vrátí zdroják Dafny a seznam (označení, očekávaný výstup)."""
    tabulka = [r.split(";")[1] for r in _RETEZEC.tabulka.read_text(encoding="utf-8").split()[1:]]
    katalog = [r.split(";") for r in (KOREN / "data" / "katalog-nakladu.csv").read_text(encoding="utf-8").split()[1:]]
    naklady = {k[0]: (k[1], k[2], k[3]) for k in katalog}
    kat_dafny = "[" + ", ".join(f'BS.PolozkaKatalogu("{k[0]}", BS.Naklady({k[1]}, {k[2]}, {k[3]}))' for k in katalog) + "]"

    tisky, ocekavano = [], []

    def pridej(oznaceni: str, vyraz: str, cekam: str) -> None:
        tisky.append(f'    print "{oznaceni}|", {vyraz}, "\\n";')
        ocekavano.append((oznaceni, cekam))

    pridej("katalog platný", f"BS.PlatnyKatalog({kat_dafny})", "true")
    for k in katalog:
        pridej(f"náklady {k[0]} platné", f"BS.PlatneNaklady(BS.Naklady({k[1]}, {k[2]}, {k[3]}))", "true")
    pridej("tabulka platná", "PlatnyVstupTabulky(Q) && PlatnaTabulka(Tabulka(Q))", "true")

    def nat(text: str) -> bool:
        return not cislo(text).startswith("-")

    def penize(text: str) -> bool:
        """Jde částku nebo procenta zapsat v celých haléřích / bazických bodech?"""
        return len(cislo(text).partition(".")[2]) <= 2

    def smlouva(h: dict) -> str | None:
        """Vstupy smíšeného pojištění v jednotkách formální specifikace, nebo None."""
        if not (nat(h["věk"]) and nat(h["doba"]) and penize(h["úrok %"]) and penize(h["pojistná částka Kč"])):
            return None
        return f'Q, {body(h["úrok %"])}, {h["věk"]}, {h["doba"]}, {halere(h["pojistná částka Kč"])}'

    for p in nacti_priklady(KOREN):
        h, kde = p["hodnoty"], f'{p["soubor"][:2]}:{p["radek"]}'
        vypocet, druh = p["vypocet"], p.get("druh", "vypocet")
        odmitnout = h.get("očekáváno Kč", "").strip() == "ODMÍTNOUT"

        if druh in ("platna-data", "neplatna-data"):
            cekam = "true" if druh == "platna-data" else "false"
            if vypocet == "UmrtnostniTabulka":
                text = h["hodnoty na 100 000"].strip()
                hodnoty = [] if text in ("", "prázdná") else [cislo(c) for c in text.split(";")]
                tab = "[" + ", ".join(hodnoty) + "]"
                if not hodnoty:
                    tab = "(var prazdna: seq<int> := []; prazdna)"
                pridej(f"{kde} tabulka", f"PlatnyVstupTabulky({tab})", cekam)
                pridej(f"{kde} tabulka ve zlomcích", f"PlatnaTabulka(Tabulka({tab}))", cekam)
            elif vypocet == "KatalogNakladu":
                radky = [r.strip().split(";") for r in h["řádky katalogu"].split("/")]
                kat = "[" + ", ".join(f'BS.PolozkaKatalogu("{r[0]}", BS.Naklady({r[1]}, {r[2]}, {r[3]}))'
                                      for r in radky) + "]"
                pridej(f"{kde} katalog", f"BS.PlatnyKatalog({kat})", cekam)
            continue

        if druh == "protipriklad":
            if vypocet == "Splatky":
                splatky = "[" + ", ".join(str(halere(c)) for c in h["nesprávný výsledek Kč"].split(";")) + "]"
                pridej(f"{kde} protipříklad",
                       f'OS.PlatneSplatky({splatky}, {halere(h["roční pojistné Kč"])}, {h["počet splátek"]})', "false")
            continue

        if vypocet in ("JednorazovePojistne", "RocniPojistne", "Rezerva"):
            arg = smlouva(h)
            if arg is None:
                continue
            if odmitnout:
                podminka = f"JP.PlatnyVstup({arg})" + (f' && {h["rok"]} <= {h["doba"]}' if vypocet == "Rezerva" else "")
                pridej(f"{kde} odmítnout", podminka, "false")
                continue
            pridej(f"{kde} vstup", f"JP.PlatnyVstup({arg})", "true")
            if vypocet == "JednorazovePojistne":
                pridej(kde, f"JP.Halere({arg})", str(halere(h["očekáváno Kč"])))
            elif vypocet == "RocniPojistne":
                pridej(kde, f"RS.RocniPojistneHalere({arg})", str(halere(h["očekáváno Kč"])))
            else:
                pridej(kde, f'RS.RezervaHalere({arg}, {h["rok"]})', str(halere(h["očekáváno Kč"])))
        elif vypocet == "Odkupne":
            if odmitnout:
                continue  # rozsah srážky je předpoklad funkce, ne predikát; hlídá ho fasáda
            pridej(kde, f'OS.Odkupne({halere(h["rezerva Kč"])}, {h["rok"]}, {body(h["srážka %"])})',
                   str(halere(h["očekáváno Kč"])))
        elif vypocet == "Splatky":
            pocet = h["počet splátek"]
            if odmitnout:
                if nat(h["roční pojistné Kč"]):
                    pridej(f"{kde} odmítnout", f"OS.PlatnyPocetSplatek({pocet})", "false")
                continue
            splatky = "[" + ", ".join(str(halere(c)) for c in h["očekáváno Kč"].split(";")) + "]"
            pridej(f"{kde} počet", f"OS.PlatnyPocetSplatek({pocet})", "true")
            pridej(kde, f'OS.PlatneSplatky({splatky}, {halere(h["roční pojistné Kč"])}, {pocet})', "true")
        elif vypocet in ("BruttoPojistne", "ZillmerovaRezerva"):
            if smlouva(h) is None or not nat(h["doba placení"]):
                continue
            vstup = (f'Q, {kat_dafny}, "{h["produkt"]}", {body(h["úrok %"])}, {h["věk"]}, {h["doba"]}, '
                     f'{h["doba placení"]}, {halere(h["pojistná částka Kč"])}')
            if odmitnout:
                podminka = f"BS.PlatnyVstup({vstup})" + (f' && {h["rok"]} <= {h["doba"]}'
                                                         if vypocet == "ZillmerovaRezerva" else "")
                pridej(f"{kde} odmítnout", podminka, "false")
                continue
            a, b, g = naklady[h["produkt"]]
            pridej(f"{kde} vstup", f"BS.PlatnyVstup({vstup})", "true")
            jadro = (f'Tabulka(Q), Diskont({body(h["úrok %"])}), {h["věk"]}, {h["doba"]}, {h["doba placení"]}, '
                     f'{halere(h["pojistná částka Kč"])} as real, BS.Podil({a}), BS.Podil({b}), BS.Podil({g})')
            if vypocet == "BruttoPojistne":
                pridej(kde, f"ZaokrouhliNaHalere(BS.BruttoPojistne({jadro}))", str(halere(h["očekáváno Kč"])))
            else:
                pridej(kde, f'ZaokrouhliNaHalere(BS.ZillmerovaRezerva({jadro}, {h["rok"]}))',
                       str(halere(h["očekáváno Kč"])))

    zdroj = "\n".join(
        [f'include "{s.name}"' for s in sorted(FORMALNI.glob("*.dfy"))]
        + ["", "module Zkouska {", "  import opened Zaklady", "  import JP = JednorazovePojistneSpec",
           "  import RS = RezervaSpec", "  import OS = OdkupneASplatkySpec",
           "  import BS = BruttoPojistneAZillmerovanaRezervaSpec",
           f"  const Q: seq<int> := [{', '.join(tabulka)}]", "", "  method Main() {"]
        + tisky + ["  }", "}", ""])
    return zdroj, ocekavano


PROJEKT = """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net8.0</TargetFramework>
    <RollForward>Major</RollForward>
    <Nullable>disable</Nullable>
    <NoWarn>CS0162;CS0164;CS0168;CS0219;CS1717;CS3021;CS8981;CS0105;CS8632</NoWarn>
  </PropertyGroup>
</Project>
"""


def pust(slozka: Path, ocekavano: list[tuple[str, str]], limit_s: int = 60) -> tuple[str, str]:
    """Přeloží a spustí zkoušku ve složce. Vrací (stav, podrobnost)."""
    dafny, dotnet = najdi("dafny"), najdi("dotnet")
    cil = slozka / "cs"
    shutil.rmtree(cil, ignore_errors=True)
    cil.mkdir()
    (cil / "Zkouska.csproj").write_text(PROJEKT, encoding="utf-8")
    preklad = _RETEZEC.spust([dafny, "translate", "cs", str(slozka / "Zkouska.dfy"), "--no-verify",
                        "--allow-warnings", "--include-runtime", "--output", str(cil / "Program")])
    if preklad.returncode != 0:
        return "neplatný", (preklad.stdout + preklad.stderr).strip().splitlines()[0][:200]
    sestaveni = _RETEZEC.spust([dotnet, "build", str(cil), "-c", "Release", "-v", "quiet"])
    if sestaveni.returncode != 0:
        return "neplatný", "C# nejde sestavit"
    try:
        beh = subprocess.run([dotnet, str(cil / "bin" / "Release" / "net8.0" / "Zkouska.dll")],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=limit_s)
    except subprocess.TimeoutExpired:
        return "odhalen", "výpočet se zacyklil (časový limit)"
    vystup = dict(r.split("|", 1) for r in beh.stdout.splitlines() if "|" in r)
    if beh.returncode != 0:
        return "odhalen", "výpočet spadl"
    for oznaceni, cekam in ocekavano:
        if vystup.get(oznaceni) != cekam:
            return "odhalen", f"{oznaceni}: očekáváno {cekam}, vyšlo {vystup.get(oznaceni)}"
    return "přežil", ""


def main() -> int:
    for proud in (sys.stdout, sys.stderr):
        if hasattr(proud, "reconfigure"):
            proud.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Mutační test formální specifikace.")
    parser.add_argument("--jen", help="mutovat jen tento soubor z formalni/")
    parser.add_argument("--limit", type=int, help="nejvýše N mutantů (na zkoušku)")
    argumenty = parser.parse_args()

    zdroj, ocekavano = sestav_zkousku()
    slozka = PRACE / "prace"
    shutil.rmtree(PRACE, ignore_errors=True)
    slozka.mkdir(parents=True)

    def priprav(mutant: dict | None) -> None:
        for soubor in FORMALNI.glob("*.dfy"):
            radky = soubor.read_text(encoding="utf-8").splitlines()
            if mutant and mutant["soubor"] == soubor.name:
                radky[mutant["_radky"]] = mutant["_text"]
            (slozka / soubor.name).write_text("\n".join(radky) + "\n", encoding="utf-8")
        (slozka / "Zkouska.dfy").write_text(zdroj, encoding="utf-8")

    priprav(None)
    stav, podrobnost = pust(slozka, ocekavano)
    if stav != "přežil":
        print(f"Výchozí (nezmutovaná) specifikace neprošla příklady: {stav} – {podrobnost}", file=sys.stderr)
        return 1
    print(f"Výchozí specifikace: všech {len(ocekavano)} kontrol sedí. Začínám mutovat.")

    mutanty = []
    for soubor in sorted(FORMALNI.glob("*.dfy")):
        if not argumenty.jen or argumenty.jen == soubor.name:
            mutanty += najdi_mutanty(soubor)
    if argumenty.limit:
        mutanty = mutanty[:argumenty.limit]

    zacatek = time.time()
    for poradi, mutant in enumerate(mutanty, start=1):
        priprav(mutant)
        mutant["stav"], mutant["podrobnost"] = pust(slozka, ocekavano)
        print(f"[{poradi}/{len(mutanty)}] {mutant['stav']:9} {mutant['soubor']}:{mutant['radek']} "
              f"{mutant['funkce']}  {mutant['zmena']}", flush=True)

    vysledky = [{k: v for k, v in m.items() if not k.startswith("_")} for m in mutanty]
    (PRACE / "vysledky.json").write_text(json.dumps(vysledky, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"\nHotovo za {int(time.time() - zacatek)} s.")
    for soubor in sorted({m["soubor"] for m in vysledky}):
        cast = [m for m in vysledky if m["soubor"] == soubor and m["stav"] != "neplatný"]
        odhaleno = sum(m["stav"] == "odhalen" for m in cast)
        if cast:
            print(f"  {soubor:45} odhaleno {odhaleno}/{len(cast)} ({100 * odhaleno // len(cast)} %)")
    platne = [m for m in vysledky if m["stav"] != "neplatný"]
    odhaleno = sum(m["stav"] == "odhalen" for m in platne)
    print(f"  CELKEM odhaleno {odhaleno}/{len(platne)}; přežilo {len(platne) - odhaleno}; "
          f"neplatných {len(vysledky) - len(platne)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
