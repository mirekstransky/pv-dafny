"""Příjem práce agenta (`python pv.py prijmi <složka>`).

Zásada: kontrola běží z DŮVĚRYHODNÉ základny (tento repozitář), ne z kopie,
ve které pracoval agent. Z agentovy kopie se převezmou jen NOVÉ soubory ve
třech složkách. Cokoli jiného agent změnil, se nepřevezme a příjem skončí
chybou – ať už to byl nástroj, specifikace, data, C# nebo cizí výpočet.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from . import Chyba

POVOLENE = [
    re.compile(r"^formalni/[A-Z][A-Za-z0-9]*\.dfy$"),
    re.compile(r"^implementace/[A-Z][A-Za-z0-9]*\.dfy$"),
    re.compile(r"^rozhrani/[A-Z][A-Za-z0-9]*\.toml$"),
]
VYNECHANE_SLOZKY = {".git", "build", "bin", "obj", "__pycache__", "Generated", ".superpowers", "node_modules"}


def otisk(soubor: Path) -> str:
    return hashlib.sha256(soubor.read_bytes()).hexdigest()


def soubory(slozka: Path) -> dict[str, Path]:
    """Relativní cesta → soubor. Bere soubory, které by viděl git (sledované
    i nové, bez ignorovaných); ve složce bez gitu všechny mimo sestavení."""
    vysledek: dict[str, Path] = {}
    if (slozka / ".git").exists():
        beh = subprocess.run(["git", "-C", str(slozka), "ls-files", "-co", "--exclude-standard", "-z"],
                             capture_output=True)
        if beh.returncode == 0:
            for rel in beh.stdout.decode("utf-8", errors="replace").split("\0"):
                if rel and (slozka / rel).is_file() or (rel and (slozka / rel).is_symlink()):
                    vysledek[rel] = slozka / rel
            return vysledek
    for koren, slozky, jmena in os.walk(slozka):
        slozky[:] = [s for s in slozky if s not in VYNECHANE_SLOZKY]
        for jmeno in jmena:
            cesta = Path(koren) / jmeno
            vysledek[cesta.relative_to(slozka).as_posix()] = cesta
    return vysledek


def je_povoleny(rel: str, upravy: list[str]) -> bool:
    return any(v.match(rel) for v in POVOLENE)


def patri_k_jednotce(rel: str, jednotky: list[str]) -> bool:
    kmen = Path(rel).stem
    return any(kmen.startswith(j) for j in jednotky)


def porovnej(zaklad: Path, kandidat: Path, upravy: list[str]) -> tuple[list[str], list[str]]:
    """Vrátí (převzaté soubory, prohřešky)."""
    a, b = soubory(zaklad), soubory(kandidat)
    prevzate, prohresky = [], []
    for rel in sorted(set(a) | set(b)):
        if rel in b and b[rel].is_symlink():
            prohresky.append(f"{rel}: symbolický odkaz")
        elif rel not in a:
            if je_povoleny(rel, upravy):
                prevzate.append(rel)
            else:
                prohresky.append(f"{rel}: nový soubor mimo povolené složky")
        elif rel not in b:
            prohresky.append(f"{rel}: smazaný soubor")
        elif otisk(a[rel]) != otisk(b[rel]):
            if je_povoleny(rel, upravy) and patri_k_jednotce(rel, upravy):
                prevzate.append(rel)
            else:
                prohresky.append(f"{rel}: změněný existující soubor")
    return prevzate, prohresky


def prijmi(zaklad: Path, kandidat: Path, zapis: bool, upravy: list[str], seminka: int) -> int:
    kandidat = kandidat.resolve()
    if not kandidat.is_dir():
        raise Chyba(f"Složka s prací agenta neexistuje: {kandidat}")
    if kandidat == zaklad or zaklad in kandidat.parents and "build" not in kandidat.relative_to(zaklad).parts:
        raise Chyba("Práce agenta musí být v samostatné kopii repozitáře, ne v důvěryhodné základně.")

    print(f"\n=== Příjem: {kandidat} ===")
    prevzate, prohresky = porovnej(zaklad, kandidat, upravy)
    if prohresky:
        raise Chyba("Kopie agenta se od základny liší i jinde, než smí. Nic se nepřevzalo.\n"
                    + "\n".join("    " + p for p in prohresky)
                    + "\n  Agent smí jen PŘIDAT soubory do formalni/, implementace/ a rozhrani/."
                    + ("" if upravy else "\n  Úpravu existujícího výpočtu povolí `--uprava <Jednotka>`."))
    if not prevzate:
        raise Chyba("Kopie agenta neobsahuje žádný nový soubor k převzetí.")
    print("  K převzetí:")
    for rel in prevzate:
        print(f"    {rel}")

    # Čistá kopie základny + převzaté soubory. Kontrolu pouští nástroj ze základny.
    pracovni = zaklad / "build" / "prijem"
    if pracovni.exists():
        shutil.rmtree(pracovni)
    for rel, cesta in soubory(zaklad).items():
        cil = pracovni / rel
        cil.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(cesta, cil)
    specifikace = set()
    for rel in prevzate:
        cil = pracovni / rel
        cil.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(kandidat / rel, cil)
        if rel.startswith("rozhrani/"):
            try:
                data = tomllib.loads(cil.read_text(encoding="utf-8"))
                if isinstance(data.get("specifikace"), str):
                    specifikace.add(data["specifikace"])
            except (tomllib.TOMLDecodeError, UnicodeDecodeError):
                pass   # nahlásí to kontrola rozhraní
    if not any(rel.startswith("rozhrani/") for rel in prevzate):
        raise Chyba("Mezi převzatými soubory není žádný manifest rozhrani/*.toml; výpočet by nešel zavolat.")

    prikaz = [sys.executable, "pv.py", "over", "--seminka", str(seminka)]
    for s in sorted(specifikace):
        prikaz += ["--vyzaduj", s]
    print("\n  Spouštím kontrolu nástrojem ze základny nad čistou kopií…")
    navrat = subprocess.run(prikaz, cwd=pracovni).returncode
    if navrat != 0:
        raise Chyba("Práce agenta NEPROŠLA kontrolou. Nic se nepřevzalo.")

    print("\n=== Příjem prošel ===")
    if zapis:
        for rel in prevzate:
            cil = zaklad / rel
            cil.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(kandidat / rel, cil)
        print("  Soubory jsou zapsané do pracovní kopie základny (necommitované).")
    else:
        print("  Soubory zatím zůstaly jen u agenta; zapíše je `--zapis`.")
    jednotky = sorted(Path(rel).stem for rel in prevzate if rel.startswith("rozhrani/"))
    print("  Teď je řada na člověku: přečíst formální specifikaci a manifest a schválit:")
    for j in jednotky:
        print(f"    python pv.py schval {j} --kdo \"Jméno Příjmení\"")
    return 0
