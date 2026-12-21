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
    return any(v.fullmatch(rel) for v in POVOLENE)


def patri_k_jednotce(rel: str, jednotky: list[str]) -> bool:
    kmen = Path(rel).stem
    return any(kmen.startswith(j) for j in jednotky)


def _git(slozka: Path, *argumenty: str) -> str | None:
    beh = subprocess.run(["git", "-C", str(slozka), *argumenty], capture_output=True)
    return beh.stdout.decode("utf-8", errors="replace") if beh.returncode == 0 else None


def zmeny_od_zacatku(kandidat: Path) -> dict[str, str] | None:
    """Co agent změnil od výchozího commitu své kopie: cesta → "novy" / "zmeneny" / "smazany".

    Vrací None, když kopie nemá git s výchozím commitem; pak se porovnává
    se základnou. Slouží jen k odhalení zásahů mimo povolené složky: převzít
    se stejně dají jen nové soubory ve třech složkách.
    """
    if not (kandidat / ".git").exists():
        return None
    koreny = _git(kandidat, "rev-list", "--max-parents=0", "HEAD")
    if not koreny or len(koreny.split()) != 1:
        return None
    zmeny: dict[str, str] = {}
    rozdil = _git(kandidat, "diff", "--name-status", "--no-renames", "-z", koreny.split()[0])
    nove = _git(kandidat, "ls-files", "-o", "--exclude-standard", "-z")
    if rozdil is None or nove is None:
        return None
    casti = rozdil.split("\0")
    for stav, rel in zip(casti[0::2], casti[1::2]):
        zmeny[rel] = {"A": "novy", "D": "smazany"}.get(stav[:1], "zmeneny")
    for rel in nove.split("\0"):
        if rel:
            zmeny[rel] = "novy"
    return zmeny


def porovnej(zaklad: Path, kandidat: Path, upravy: list[str]) -> tuple[list[str], list[str]]:
    """Vrátí (převzaté soubory, prohřešky)."""
    a = soubory(zaklad)
    zmeny = zmeny_od_zacatku(kandidat)
    if zmeny is None:
        # Kopie bez historie: změna je všechno, čím se liší od základny.
        b = soubory(kandidat)
        zmeny = {}
        for rel in set(a) | set(b):
            if rel not in a:
                zmeny[rel] = "novy"
            elif rel not in b:
                zmeny[rel] = "smazany"
            elif b[rel].is_symlink() or otisk(a[rel]) != otisk(b[rel]):
                zmeny[rel] = "zmeneny"
    prevzate, prohresky = [], []
    for rel, stav in sorted(zmeny.items()):
        cesta = kandidat / rel
        if cesta.is_symlink():
            prohresky.append(f"{rel}: symbolický odkaz")
        elif re.fullmatch(r"formalni/[A-Za-z0-9]*Pred\.dfy", rel):
            prohresky.append(f"{rel}: předchozí verzi specifikace smí zapsat jen nástroj (python pv.py zmena)")
        elif stav == "smazany":
            prohresky.append(f"{rel}: smazaný soubor")
        elif not je_povoleny(rel, upravy):
            prohresky.append(f"{rel}: " + ("nový soubor mimo povolené složky" if stav == "novy"
                                           else "změněný existující soubor"))
        elif stav == "novy" and rel not in a:
            prevzate.append(rel)
        elif patri_k_jednotce(rel, upravy):
            prevzate.append(rel)
        elif stav == "novy":
            prohresky.append(f"{rel}: soubor tohoto jména mezitím přibyl i v základně; zvol jiné jméno")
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
    for rel in prevzate:
        cil = pracovni / rel
        cil.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(kandidat / rel, cil)

    # Manifesty, kterých se práce týká: nové a ty u upravovaných jednotek
    # (oprava důkazu manifest nemění, ale jeho příklady se musí spočítat).
    manifesty = {rel for rel in prevzate if rel.startswith("rozhrani/")}
    for jednotka in upravy:
        if (pracovni / "rozhrani" / f"{jednotka}.toml").is_file():
            manifesty.add(f"rozhrani/{jednotka}.toml")
    if not manifesty:
        raise Chyba("Mezi převzatými soubory není žádný manifest rozhrani/*.toml; výpočet by nešel zavolat.")
    specifikace = set()
    for rel in sorted(manifesty):
        try:
            data = tomllib.loads((pracovni / rel).read_text(encoding="utf-8"))
            if isinstance(data.get("specifikace"), str):
                specifikace.add(data["specifikace"])
        except (tomllib.TOMLDecodeError, UnicodeDecodeError):
            pass   # nahlásí to kontrola rozhraní

    prikaz = [sys.executable, "pv.py", "over", "--seminka", str(seminka), "--nahodna-seminka"]
    for s in sorted(specifikace):
        prikaz += ["--vyzaduj", s]
    for jednotka in upravy:
        prikaz += ["--vyzaduj-zmenu", jednotka]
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
    # Schválení se váže na specifikaci, manifest a formální specifikaci.
    # Když se změnil jen důkaz, schválení platí dál.
    ke_schvaleni = sorted({Path(rel).stem for rel in prevzate
                           if rel.startswith(("rozhrani/", "formalni/"))})
    jen_dukaz = sorted(j for j in upravy
                       if not any(patri_k_jednotce(rel, [j]) and rel.startswith(("rozhrani/", "formalni/"))
                                  for rel in prevzate))
    for j in jen_dukaz:
        print(f"  Schválení jednotky {j} platí dál: změnil se jen důkaz, "
              "formální specifikace ani manifest ne.")
    ke_schvaleni = [j for j in ke_schvaleni if j not in jen_dukaz]
    if ke_schvaleni:
        print("  Teď je řada na člověku: přečíst formální specifikaci a manifest a schválit:")
        for j in ke_schvaleni:
            print(f"    python pv.py schval {j} --kdo \"Jméno Příjmení\"")
    return 0
