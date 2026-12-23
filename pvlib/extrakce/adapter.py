"""Příkaz `python pv.py adapter`: stroj napíše adaptér k metodě podle její hlavičky.

Adaptér překládá mezi prostými vstupy (čísla, texty, ano/ne, data) a objekty, které stará metoda chce.
Ručně psaný adaptér býval nejčastější důvod, proč strojová extrakce kódu nerozuměla.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from .. import Chyba
from ..retezec import najdi, nadpis
from . import preklad

PROJEKT = """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net8.0</TargetFramework>
    <ImplicitUsings>disable</ImplicitUsings>
    <NoWarn>$(NoWarn);CS8604;CS8625</NoWarn>
  </PropertyGroup>
  <ItemGroup>
    <ProjectReference Include="{cesta}" />
  </ItemGroup>
</Project>
"""


def prikaz_adapter(koren: Path, projekt: str, metoda: str, jmeno: str | None) -> int:
    slozka = Path(projekt).resolve()
    slozka = slozka.parent if slozka.suffix == ".csproj" else slozka
    if not slozka.is_dir() or koren.resolve() not in slozka.parents: raise Chyba(f"Čekám složku s projektem starého kódu uvnitř repozitáře, dostal jsem: {projekt}")
    csproj = preklad.projekt_adapteru(slozka)
    jmeno = jmeno or re.sub(r"\W", "", metoda.rsplit(".", 1)[-1]) + "Adapter"
    if not re.fullmatch(r"[A-Za-z]\w*", jmeno): raise Chyba(f"Jméno adaptéru „{jmeno}“ musí začínat písmenem a mít jen písmena a číslice.")
    cil = slozka.parent / jmeno
    if cil.exists(): raise Chyba(f"{cil.relative_to(koren.resolve()).as_posix()} už existuje; zvol jiné jméno (--jako).")
    dotnet, build = najdi("dotnet"), koren / "build"
    build.mkdir(parents=True, exist_ok=True)
    rozbor = koren / "dotnet" / "Pv.Rozbor"
    nadpis(f"Adaptér k metodě {metoda}")
    for p in (rozbor, slozka):
        beh = subprocess.run([dotnet, "build", str(p), "-c", "Release", "-v", "quiet"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if beh.returncode: raise Chyba(f"Sestavení {p.name} selhalo:\n{(beh.stdout + beh.stderr)[-2000:]}")
    vystup = build / f"adapter-{jmeno}.json"
    beh = subprocess.run([dotnet, str(rozbor / "bin/Release/net8.0/Pv.Rozbor.dll"), "adapter", str(preklad.zadani(koren, dotnet, slozka, build, f"adapter-{jmeno}")), metoda, jmeno, str(vystup)],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    if beh.returncode: raise Chyba("Adaptér se nepodařilo napsat:\n" + (beh.stdout + beh.stderr)[-2000:])
    d = json.loads(vystup.read_text(encoding="utf-8"))
    if "chyba" in d: raise Chyba(d["chyba"])
    cil.mkdir(parents=True)
    (cil / "Adapter.cs").write_text(d["kod"], encoding="utf-8", newline="\n")
    (cil / f"{jmeno}.csproj").write_text(PROJEKT.format(cesta="../" + csproj.relative_to(slozka.parent.resolve()).as_posix()), encoding="utf-8", newline="\n")
    rel = cil.relative_to(koren.resolve()).as_posix()
    print(f"  zapsáno: {rel}/Adapter.cs\n  vstupy: {', '.join(d['vstupy'])}")
    if d["vynechano"]: print(f"  z výsledku jsem vynechal, co není číslo: {', '.join(d['vynechano'])}")
    if d["chybi"]:
        nadpis("Adaptér je potřeba doplnit")
        print("  Tohle z hlavičky nepoznám, v kódu je na tom místě null:\n" + "\n".join(f"    - {x}" for x in d["chybi"]))
        print("  Data ze souborů se načítají v metodě `public static void Inicializuj(string slozka)`, kterou je potřeba dopsat.")
        return 1
    beh = subprocess.run([dotnet, "build", str(cil), "-c", "Release", "-v", "quiet"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if beh.returncode: raise Chyba(f"Napsaný adaptér nejde přeložit, uprav ho ručně:\n{(beh.stdout + beh.stderr)[-1500:]}")
    nadpis("Adaptér je hotový")
    print("  Dál:\n    python pv.py rozeber " + rel + " --jako NN-nazev " + " ".join(f"--vypocet {v}={v}" for v in d["vypocty"]))
    return 0
