"""Příkaz `python pv.py zmer <složka>`: kolik výpočetních metod by strojová extrakce zvládla.

Zdrojáky jen přečte. Nic nepřekládá, nespouští a nikam neposílá, takže se dá
pustit i na kód, který nesmí opustit firmu. Výsledek je horní odhad: metoda bez
známé překážky může pořád narazit na něco, co měření nepozná.

Do souhrnu jdou jen počty, žádná jména ani kousky kódu. Podrobnosti (jména
metod a krátké úryvky) zůstanou v tabulkách vedle něj.
"""
from __future__ import annotations

import csv
import subprocess
from collections import Counter
from pathlib import Path

from .. import Chyba
from ..retezec import nadpis, najdi, odsad

NEJMENE_PRIKAZU = 8              # kratší metody se nepočítají, ty zvládne člověk od oka
# zápisy, které měření hledá a stroj je dnes umí
UMI = {"operator_overload": "operátory vlastních typů (Peníze + Peníze)", "polymorphism": "třídy za rozhraním a předefinované metody",
       "async": "async a await", "array_2d": "tabulky [,]", "date_input": "datum jako vstup", "with_expr": "záznam with { … }", "sorting": "řazení podle čísla"}
# překážky zvenku: učením nástroje se neodstraní, výpočet se od nich musí oddělit
VENKU = {"external_dependency": "typ nebo metoda mimo přečtenou složku", "io_db": "čtení z databáze, souboru nebo služby uprostřed výpočtu"}
NEUMI = {"other_library_call": "volání knihovny, kterou stroj nezná", "collection_ops": "jiné operace se seznamy (Remove, Insert, HashSet…)", "string_ops": "skládání a převody textů",
         "linq_other": "méně obvyklé LINQ (Zip, Distinct, Concat…)", "custom_indexer": "vlastní indexer", "type_test_cast": "zjišťování typu za běhu (is Typ, as)",
         "delegate": "delegáty a Func předávané jako údaj", "index_range_collexpr": "zápisy [^1], [1..3], [a, b]", "date_api": "méně obvyklé operace s datem, dnešní datum",
         "math_numeric_func": "méně obvyklé matematické funkce", "try_catch": "try / catch", "recursion": "rekurze", "anonymous_type": "anonymní typy new { … }",
         "using_dispose": "using", "dict_fill": "slovník plněný během výpočtu", "bit_ops": "bitové operace", "linq_groupby": "seskupování (GroupBy)", "linq_aggregate": "LINQ Aggregate",
         "logging": "logování uvnitř výpočtu", "coalesce_assign": "přiřazení ??=", "yield": "yield return", "goto": "goto", "sorting_text": "řazení podle textu nebo na místě",
         "static_state_write": "zápis do statické proměnné", "unsafe_span": "unsafe, stackalloc"}


def _tabulka(soubor: Path) -> list[dict]:
    with open(soubor, encoding="utf-8", newline="") as f: return list(csv.DictReader(f))


def prekazky(metody: list[dict], zapisy: list[dict], kde: set[str]) -> dict[str, set[str]]:
    """Číslo metody → zápisy, na kterých by stroj skončil. `kde`: {"body"}, nebo i metody, které volá („callee“)."""
    ven = {m["id"]: set() for m in metody}
    for z in zapisy:
        if z["scope"] in kde and not z["feature"].startswith("info:") and z["feature"] not in UMI and z["id"] in ven: ven[z["id"]].add(z["feature"])
    return ven


def souhrn(metody: list[dict], zapisy: list[dict]) -> list[str]:
    vybrane = [m for m in metody if int(m["stmts"]) >= NEJMENE_PRIKAZU]
    if not vybrane: return ["V zadané složce jsem nenašel žádnou výpočetní metodu (aspoň 8 příkazů a 3 početní operace)."]
    ven = [f"Výpočetních metod: {len(vybrane)} (aspoň {NEJMENE_PRIKAZU} příkazů a 3 početní operace).", "",
           "| metody | počet | bez překážky v metodě | bez překážky i v metodách, které volá |", "|---|---|---|---|"]
    skupiny = [("všechny", vybrane), ("počítají v decimal", [m for m in vybrane if m["money"] == "1"])]
    telo, vse = prekazky(vybrane, zapisy, {"body"}), prekazky(vybrane, zapisy, {"body", "callee"})
    def dil(a, n): return f"{a} ({100 * a / n:.0f} %)" if n else "–"
    for jm, sk in skupiny:
        n = len(sk)
        ven.append(f"| {jm} | {n} | {dil(sum(not telo[m['id']] for m in sk), n)} | {dil(sum(not vse[m['id']] for m in sk), n)} |")
    jmena = {**NEUMI, **VENKU}
    pocty = Counter(z for s in vse.values() for z in s)
    jedine = Counter(next(iter(s)) for s in vse.values() if len(s) == 1)
    ven += ["", "Na čem by stroj skončil (včetně volaných metod):", "", "| překážka | metod | z toho jediná překážka |", "|---|---|---|"]
    ven += [f"| {jmena.get(z, z)}{' – oddělit od výpočtu' if z in VENKU else ''} | {n} | {jedine[z]} |" for z, n in sorted(pocty.items(), key=lambda p: (-p[1], p[0]))]
    pouziva = Counter()
    for m, z in {(z["id"], z["feature"]) for z in zapisy if z["feature"] in UMI and z["id"] in vse}: pouziva[z] += 1
    if pouziva: ven += ["", "Novější zápisy, které stroj už umí a kód je používá: " + ", ".join(f"{UMI[z]} ({n}×)" for z, n in sorted(pouziva.items(), key=lambda p: (-p[1], p[0]))) + "."]
    ven += ["", "Je to horní odhad. Přesně to ukáže až `python pv.py rozeber … --zkus` na konkrétní metodě."]
    return ven


def prikaz_zmer(koren: Path, slozky: list[str]) -> int:
    cesty = [Path(s).expanduser().resolve() for s in slozky]
    for c in cesty:
        if not c.is_dir(): raise Chyba(f"Složka {c} neexistuje.")
    nadpis("Měření: co by zvládla strojová extrakce")
    print("  Zdrojáky jen čtu; nic nepřekládám, nespouštím ani neposílám.")
    projekt, kam = koren / "dotnet" / "Pv.Mereni", koren / "build" / "mereni"
    kam.mkdir(parents=True, exist_ok=True)
    beh = subprocess.run([najdi("dotnet"), "build", str(projekt), "-c", "Release", "-v", "quiet"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if beh.returncode: raise Chyba("Sestavení měření selhalo:\n" + odsad((beh.stdout + beh.stderr)[-2000:]))
    beh = subprocess.run([najdi("dotnet"), str(projekt / "bin/Release/net8.0/Pv.Mereni.dll"), str(kam), *map(str, cesty)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if beh.returncode: raise Chyba("Měření selhalo:\n" + odsad((beh.stdout + beh.stderr)[-2000:]))
    print(beh.stdout.rstrip())
    radky = souhrn(_tabulka(kam / "methods.csv"), _tabulka(kam / "features.csv"))
    (kam / "souhrn.md").write_text("# Co by zvládla strojová extrakce\n\n" + "\n".join(radky) + "\n", encoding="utf-8", newline="\n")
    print()
    print(odsad("\n".join(radky)))
    print("\n  Souhrn bez jmen a kódu: build/mereni/souhrn.md\n  Podrobnosti po metodách (obsahují jména a úryvky kódu, nech si je u sebe): build/mereni/features.csv")
    return 0
