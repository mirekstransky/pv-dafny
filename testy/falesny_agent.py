"""Falešný AI agent pro testy příkazů (PV_AGENT). Režim je první argument, zadání poslední."""
import shutil
import sys
from pathlib import Path

rezim, zadani = sys.argv[1], sys.argv[-1]
SPEC = "# Zkouška\n\nVýpočet: `{}`\n\n| a | očekáváno Kč |\n|---|---|\n| 1 | 1,00 |\n"

if rezim.startswith("extrakce"):
    assert "docs/extrakce-specifikace.md" in zadani
    Path("extrakce").mkdir(exist_ok=True)
    Path("build/pomocne").mkdir(parents=True)
    Path("build/pomocne/x.py").write_text("")
    Path("specifikace/91-zkouska.md").write_text(
        SPEC.format("Jiny" if rezim == "extrakce-jiny" else "Zkouska"), encoding="utf-8")
    if rezim != "extrakce-bez-poznamek":
        Path("extrakce/91-zkouska-poznamky.md").write_text("Nic podezřelého.\n", encoding="utf-8")
    if rezim == "extrakce-zasah":
        with open("pv.py", "a", encoding="utf-8") as f:
            f.write("\n# zásah\n")
elif rezim.startswith("diagnoza"):
    assert "docs/oprava-chyby.md" in zadani and not Path("stare").exists()
    if rezim == "diagnoza-zasah":
        Path("specifikace/10-tarif-brutto-a-rezerva.md").write_text("jinak", encoding="utf-8")
    if rezim != "diagnoza-nic":
        print("Diagnóza: příčina je v pravidle X.")
elif rezim == "zmena":
    assert "Změna existujícího výpočtu" in zadani and Path("formalni/ZkusebniSlevaPred.dfy").is_file()
    for slozka in ("formalni", "implementace", "rozhrani"):
        shutil.copytree(Path(sys.argv[2]) / slozka, slozka, dirs_exist_ok=True)
elif rezim == "zpracovani":
    assert "Zpracuj specifikaci specifikace/90-zkusebni-sleva.md" in zadani
    for slozka in ("formalni", "implementace", "rozhrani"):
        shutil.copytree(Path(sys.argv[2]) / slozka, slozka, dirs_exist_ok=True)
elif rezim.startswith("prepis"):
    assert "rekurzivní metoda Najdi" in zadani and "--zkus" in zadani
    soubor = Path("extrakce/92-bonus-prepis/testy/strojova/Trideni/Bonus.cs")
    text = soubor.read_text(encoding="utf-8")
    puvodni = "        var pasmo = Najdi(vklad, 0, null);\n"
    assert puvodni in text
    nerovnost = ">" if rezim == "prepis-spatny" else ">="       # špatný přepis posune hranici pásma
    smycka = ("        Pasmo? pasmo = null;\n        foreach (var p in Pasma)\n"
              f"            if (vklad {nerovnost} p.Od && (pasmo is null || p.Od > pasmo.Od)) pasmo = p;\n")
    soubor.write_text(text.replace(puvodni, smycka), encoding="utf-8")
    if rezim == "prepis-zasah": Path("testy/strojova/TrideniAdapter/Adapter.cs").write_text("// jinak\n", encoding="utf-8")
elif rezim.startswith("vstupy"):
    assert "platí kontrola == 796836" in zadani and "--zkus" in zadani
    soubor = Path("extrakce/92-kontrolni-vstupy.csv")
    assert soubor.read_text(encoding="utf-8") == "cisloKlienta;pojistneKc\n"
    with open(soubor, "a", encoding="utf-8") as f: f.write({"vstupy": "31337;1 000,50\n", "vstupy-vedle": "5;100\n", "vstupy-spatne": "31337\n", "vstupy-zasah": "31337;1000\n"}[rezim])
    if rezim == "vstupy-zasah": Path("testy/strojova/Vzorky/Vetve.cs").write_text("// jinak\n", encoding="utf-8")
elif rezim.startswith("vzorec"):
    assert "docs/jazyk-specifikace.md" in zadani and "--zkus-vzorec" in zadani and "`vkladKc` (decimal)" in zadani
    text = Path(sys.argv[2]).read_text(encoding="utf-8")
    if rezim == "vzorec-hranice": text = text.replace("vkladKc ≥ p.Od", "vkladKc > p.Od")
    if rezim == "vzorec-cislo": text = text.replace("Procento / 100", "Procento / 50 / 2")
    if rezim == "vzorec-navic": text = text.replace("0         když počet záznamů vhodna = 0", "0         když počet záznamů vhodna = 0\n          1         když vkladKc < 0")
    if rezim == "vzorec-vypocet": text = text.replace("Pasma`.", "Vypocti`.")
    if rezim == "vzorec-neumi": text = "Neumím: rekurzi.\n"
    if rezim == "vzorec-opravi":            # první pokus špatně, po výčitce správně
        assert ("Neprošel" in zadani) == Path("extrakce/92-bonus-vzorec.md").exists()
        if not Path("extrakce/92-bonus-vzorec.md").exists(): text = text.replace("směrem od nuly", "k sudé číslici")
    Path("extrakce").mkdir(exist_ok=True)
    Path("extrakce/92-bonus-vzorec.md").write_text(text, encoding="utf-8")
    if rezim == "vzorec-zasah": Path("testy/strojova/Trideni/Bonus.cs").write_text("// jinak\n", encoding="utf-8")
elif rezim == "nic":
    print("Mám otázku.")
elif rezim == "pad":
    sys.exit(3)
