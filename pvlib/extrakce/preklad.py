"""Sestavení starého kódu a jeho významový strom, se stejným nastavením jako v ostrém sestavení.

Volby překladače (`#if`, kontrola přetečení, verze jazyka, knihovny) se neodhadují:
vypíše je MSBuild pro každý projekt tak, jak by je dal překladači.
"""
from __future__ import annotations

import json
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from .. import Chyba

KULTURA = "cs-CZ"               # výchozí kultura, se kterou starý kód běží
_ZNAMKY = "-noconfig", "/noconfig"


def nazev_kultury(k: str) -> str: return k or "neutrální"


def projekt_adapteru(adapter: Path) -> Path:
    projekt = next(iter(sorted(adapter.glob("*.csproj"))), None)
    if projekt is None: raise Chyba(f"Ve složce {adapter} není projekt adaptéru (.csproj).")
    return projekt.resolve()


def projekty(projekt: Path) -> list[Path]:
    """Projekt adaptéru a projekty, na které odkazuje (i nepřímo)."""
    ven, fronta = [], [projekt.resolve()]
    while fronta:
        p = fronta.pop(0)
        if p in ven: continue
        ven.append(p)
        for o in ET.parse(p).iter():
            if o.tag.split("}")[-1] == "ProjectReference" and "Include" in o.attrib:
                fronta.append((p.parent / o.attrib["Include"].replace("\\", "/")).resolve())
    return ven


def _po_zavislostech(projekt: Path) -> list[Path]:
    """Totéž, ale závislosti napřed."""
    ven: list[Path] = []

    def projdi(p, cesta):
        if p in ven: return
        if p in cesta: raise Chyba(f"Projekty na sebe odkazují dokola: {p.name}")
        for q in projekty(p)[1:]: projdi(q, (*cesta, p))
        ven.append(p)
    projdi(projekt.resolve(), ())
    return ven


def sestav(koren: Path, dotnet: str, adapter: Path) -> tuple[Path, Path]:
    """Sestaví rozbor a adaptér, vrátí jejich knihovny."""
    rozbor = koren / "dotnet" / "Pv.Rozbor"
    for projekt in (rozbor, adapter):
        beh = subprocess.run([dotnet, "build", str(projekt), "-c", "Release", "-v", "quiet"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if beh.returncode: raise Chyba(f"Sestavení {projekt.name} selhalo:\n{(beh.stdout + beh.stderr)[-3000:]}")
    return knihovny(koren, adapter)


def knihovny(koren: Path, adapter: Path) -> tuple[Path, Path]:
    return koren / "dotnet/Pv.Rozbor/bin/Release/net8.0/Pv.Rozbor.dll", adapter / f"bin/Release/net8.0/{projekt_adapteru(adapter).stem}.dll"


def _argumenty(dotnet: str, projekt: Path) -> list[str]:
    """Příkazová řádka překladače pro projekt. Překladač sám se nespustí a nic se nepřepíše."""
    def zeptej(*navic):
        beh = subprocess.run([dotnet, "msbuild", str(projekt), "-t:Compile", "-p:Configuration=Release", "-p:DesignTimeBuild=true",
                              "-p:BuildProjectReferences=false", "-p:SkipCompilerExecution=true", "-p:ProvideCommandLineArgs=true",
                              "-p:NonExistentFile=__vzdy__", "-getItem:CscCommandLineArgs", *navic], capture_output=True, text=True, encoding="utf-8", errors="replace")
        try: return [p["Identity"] for p in json.loads(beh.stdout[beh.stdout.index("{"):])["Items"]["CscCommandLineArgs"]], beh
        except (ValueError, KeyError): return [], beh
    polozky, beh = zeptej()
    if not polozky:                    # projekt pro víc verzí .NET: ta, kterou použije adaptér
        ramce = subprocess.run([dotnet, "msbuild", str(projekt), "-getProperty:TargetFrameworks"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        z = [r.strip() for r in ramce.stdout.split(";") if r.strip()] if ramce.returncode == 0 else []
        ramec = next((r for zacatek in ("net8", "net7", "net6", "netstandard2.1", "netstandard") for r in z if r.startswith(zacatek)), None)
        if ramec: polozky, beh = zeptej(f"-p:TargetFramework={ramec}")
    if not polozky: raise Chyba(f"Nastavení překladu projektu {projekt.name} se nepodařilo zjistit:\n{(beh.stdout + beh.stderr)[-2000:]}")
    return [p for p in polozky if p not in _ZNAMKY]


def zadani(koren: Path, dotnet: str, adapter: Path, build: Path, jmeno: str, nahrady: dict[str, str] | None = None) -> Path:
    """Zadání pro Pv.Rozbor. `nahrady`: cesta od kořene repozitáře → text, který se má číst místo původního souboru."""
    projekt = projekt_adapteru(adapter)
    mapa = {}
    for i, (rel, text) in enumerate(sorted((nahrady or {}).items())):
        cil = build / f"prepis-{jmeno}-{i}.cs"
        cil.write_text(text, encoding="utf-8", newline="\n")
        mapa[str((koren / rel).resolve())] = str(cil)
    d = {"koren": str(koren.resolve()), "nahrady": mapa,
         "projekty": [{"slozka": str(p.parent), "argumenty": _argumenty(dotnet, p), "adapter": p == projekt} for p in _po_zavislostech(projekt)]}
    soubor = build / f"zadani-{jmeno}.json"
    soubor.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return soubor


def strom(dotnet: str, dll: Path, soubor_zadani: Path, vystup: Path) -> dict:
    beh = subprocess.run([dotnet, str(dll), "strom", str(soubor_zadani), str(vystup)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if beh.returncode: raise Chyba("Rozbor kódu selhal:\n" + (beh.stdout + beh.stderr)[-3000:])
    return json.loads(vystup.read_text(encoding="utf-8"))


def s_pocitadlem(dotnet: str, dll: Path, soubor_zadani: Path, adapter_dll: Path, kam: Path) -> tuple[Path, list] | None:
    """Starý kód přeložený znovu s počítadlem v každé větvi; None, když se takhle přeložit nedá."""
    mapa = kam.with_suffix(".json")
    beh = subprocess.run([dotnet, str(dll), "pokryti", str(soubor_zadani), str(adapter_dll.parent), str(kam), str(mapa)],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    if beh.returncode: return None
    return kam / adapter_dll.name, json.loads(mapa.read_text(encoding="utf-8"))


def s_merenim(dotnet: str, dll: Path, soubor_zadani: Path, adapter_dll: Path, kam: Path) -> tuple[Path, dict]:
    """Starý kód přeložený s měřením u každé větve a porovnání a s místy, kde jde zapnout vada (zkousky.py)."""
    mapa = kam.with_suffix(".json")
    beh = subprocess.run([dotnet, str(dll), "zkousky", str(soubor_zadani), str(adapter_dll.parent), str(kam), str(mapa)],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    if beh.returncode: raise Chyba("Kopii starého kódu s měřením se nepodařilo přeložit:\n  " + (beh.stdout + beh.stderr).strip()[-1500:])
    return kam / adapter_dll.name, json.loads(mapa.read_text(encoding="utf-8"))
