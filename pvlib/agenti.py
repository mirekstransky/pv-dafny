"""Příkazy, které pouštějí AI agenta: zpracuj, extrahuj, diagnostikuj, zapracuj.

Agent nikdy nepracuje v důvěryhodné základně. Dostane vlastní kopii
v build/prace/ a nástroj si z ní vezme jen to, co k danému kroku patří:

  zpracuj, zapracuj  soubory ve formalni/, implementace/, rozhrani/ (přes příjem)
  extrahuj           jednu novou specifikaci a poznámky k ní
  diagnostikuj       nic; uloží se jen text zprávy

Výchozí agent je Claude Code. Jiného nastaví proměnná PV_AGENT, zadání se
přidá jako poslední argument. U příkazu diagnostikuj musí agent zprávu
vypsat na standardní výstup.
"""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

from . import Chyba, prijem, rozhrani
from .retezec import nacti_priklady, nadpis


def _agent(zadani: str) -> list[str]:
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
            "  Nebo agenta pusť ručně v kopii repozitáře (postup je v README).")
    return [program] + prikaz[1:]


def _kopie(koren: Path, jmeno: str, vynech: tuple[str, ...] = ()) -> Path:
    """Čistá kopie základny s jediným commitem, vůči kterému se pozná, co agent změnil."""
    kopie = koren / "build" / "prace" / jmeno
    if kopie.exists():
        shutil.rmtree(kopie)
    for rel, cesta in prijem.soubory(koren).items():
        if rel.startswith(vynech):
            continue
        cil = kopie / rel
        cil.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(cesta, cil)
    for git in (["init", "-q"], ["add", "-A"],
                ["-c", "user.name=pv", "-c", "user.email=pv@example.invalid", "commit", "-q", "-m", "Výchozí stav"]):
        subprocess.run(["git", "-C", str(kopie), *git], capture_output=True)
    return kopie


def _pust(koren: Path, kopie: Path, co: str, prikaz: list[str], zachyt: bool = False) -> str:
    nadpis(co)
    print(f"  Pracovní kopie: {kopie.relative_to(koren).as_posix()}")
    print(f"  Spouštím: {Path(prikaz[0]).name} …" + ("" if zachyt else "  (výstup agenta následuje)\n"))
    beh = subprocess.run(prikaz, cwd=kopie, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE if zachyt else None)
    vystup = beh.stdout.decode("utf-8", errors="replace").strip() if zachyt else ""
    if beh.returncode != 0:
        if zachyt or not prijem.zmeny_od_zacatku(kopie):
            raise Chyba(f"Agent skončil s návratovým kódem {beh.returncode} a nic použitelného neodevzdal.\n{vystup}")
        print(f"  Pozor: agent skončil s návratovým kódem {beh.returncode}.")
    return vystup


def _ve_slozce(koren: Path, slozka: str, hodnota: str) -> str:
    soubor = Path(hodnota).resolve()
    if not soubor.is_file() or koren / slozka not in soubor.parents:
        raise Chyba(f"Čekám soubor ze složky {slozka}/, dostal jsem: {hodnota}")
    return soubor.relative_to(koren).as_posix()


# -- cesta A ---------------------------------------------------------------

def zpracuj(koren: Path, specifikace: str, seminka: int) -> int:
    rel = _ve_slozce(koren, "specifikace", specifikace)
    prikaz = _agent(
        f"Zpracuj specifikaci {rel} přesně podle postupu v souboru AGENTS.md v kořeni "
        "repozitáře. Smíš jen PŘIDAT nové soubory do složek formalni/, implementace/ a rozhrani/; "
        "nic jiného neměň. Skonči, až projde `python pv.py over`, nebo až narazíš na nejasnost "
        "ve specifikaci – tu pak popiš a nic nepiš.")
    kopie = _kopie(koren, Path(rel).stem)
    _pust(koren, kopie, f"AI agent zpracovává {rel}", prikaz)
    return prijem.prijmi(koren, kopie, zapis=True, upravy=[], seminka=seminka)


# -- cesta B ---------------------------------------------------------------

def extrahuj(koren: Path, zdroj: str, metoda: str, jmeno: str, vypocty: list[str], spusteni: str | None) -> int:
    soubor = Path(zdroj).resolve()
    if not soubor.is_file() or koren not in soubor.parents:
        raise Chyba(f"Čekám soubor se starým kódem uvnitř repozitáře (například ve stare/), dostal jsem: {zdroj}")
    rel = soubor.relative_to(koren).as_posix()
    if rel not in prijem.soubory(koren):
        raise Chyba(f"{rel} git ignoruje, do kopie pro agenta by se nedostal.")
    if not re.fullmatch(r"\d\d-[a-z0-9]+(-[a-z0-9]+)*", jmeno):
        raise Chyba("Jméno specifikace musí mít tvar NN-nazev bez diakritiky a přípony, například 11-odkupne-tarif.")
    for v in vypocty:
        if not re.fullmatch(r"[A-Z][A-Za-z0-9]*", v):
            raise Chyba(f"Jméno výpočtu „{v}“ musí začínat velkým písmenem a mít jen písmena bez diakritiky a číslice.")
    obsazene = [s.name for s in (koren / "specifikace").glob(f"{jmeno[:2]}-*.md")]
    if obsazene:
        raise Chyba(f"Číslo {jmeno[:2]} už má specifikace {obsazene[0]}; zvol jiné.")
    cil, poznamky = f"specifikace/{jmeno}.md", f"extrakce/{jmeno}-poznamky.md"
    if (koren / poznamky).exists():
        raise Chyba(f"{poznamky} už existuje; zvol jiné jméno.")
    existujici = {p["vypocet"] for p in nacti_priklady(koren)}
    if existujici & set(vypocty):
        raise Chyba(f"Výpočet {sorted(existujici & set(vypocty))[0]} už v některé specifikaci je; zvol jiné jméno.")

    prikaz = _agent(
        f"Napiš specifikaci metody {metoda} ze souboru {rel} přesně podle pravidel "
        f"v docs/extrakce-specifikace.md. Odevzdej jen dva nové soubory: {cil} a {poznamky}. "
        f"Výpočty pojmenuj přesně takto: {', '.join(vypocty)}. "
        + (f"Starý kód se spouští takto: {spusteni}. " if spusteni else
           "Jak starý kód spustit, zjisti z projektů vedle něj. ")
        + "Nic neopravuj a žádný existující soubor neměň. Pomocné skripty piš jen do build/pomocne/.")
    kopie = _kopie(koren, f"extrakce-{jmeno}")
    _pust(koren, kopie, f"AI agent píše specifikaci metody {metoda}", prikaz)

    zmeny = prijem.zmeny_od_zacatku(kopie)
    if zmeny is None:
        raise Chyba("Kopie agenta nemá čitelnou historii gitu; výsledek nepřebírám.")
    prohresky = [r for r, stav in sorted(zmeny.items())
                 if r not in (cil, poznamky) or stav != "novy" or (kopie / r).is_symlink()]
    if prohresky:
        raise Chyba("Agent měl jen přidat specifikaci a poznámky, ale změnil i něco jiného; nepřebírám nic:\n    "
                    + "\n    ".join(prohresky))
    chybi = [r for r in (cil, poznamky) if r not in zmeny]
    if chybi:
        raise Chyba(f"Agent neodevzdal {', '.join(chybi)}. Co napsal, je výše.")
    maji = {p["vypocet"] for p in nacti_priklady(kopie)
            if p["soubor"] == f"{jmeno}.md" and p["druh"] == "vypocet"}
    if maji != set(vypocty):
        raise Chyba(f"Specifikace má mít kontrolní příklady právě pro {', '.join(sorted(vypocty))}, "
                    f"má pro {', '.join(sorted(maji)) or 'žádný výpočet'}. Nepřebírám.")
    for r in (cil, poznamky):
        (koren / r).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(kopie / r, koren / r)

    nadpis("Extrakce převzata")
    print(f"  zapsáno: {cil}\n  zapsáno: {poznamky}\n"
          "  Pozor: jestli specifikace opravdu popisuje starý kód, ještě nikdo neověřil. Dál:\n"
          "    1. přečti poznámky, hlavně podezřelá místa\n"
          f"    2. python pv.py zpracuj {cil}\n"
          "    3. python pv.py rozdil <Jednotka>   (musí vyjít nula rozdílů)")
    return 0


def diagnostikuj(koren: Path, tiket: str, specifikace: str) -> int:
    rel_tiket = _ve_slozce(koren, "tikety", tiket)
    rel_spec = _ve_slozce(koren, "specifikace", specifikace)
    prikaz = _agent(
        f"Diagnostikuj tiket {rel_tiket} přesně podle pravidel v docs/oprava-chyby.md. "
        f"Specifikace metody je {rel_spec}. Žádný existující soubor neměň; pomocné výpočty piš jen do "
        "build/pomocne/. Celou zprávu podle oddílu „Co odevzdáš“ vypiš jako svou závěrečnou odpověď v Markdownu.")
    # Starý kód agent nedostane: platí specifikace, ne to, co z ní dávno nahradil dokázaný kód.
    kopie = _kopie(koren, f"diagnoza-{Path(rel_tiket).stem}", vynech=("stare/",))
    zprava = _pust(koren, kopie, f"AI agent diagnostikuje {rel_tiket}", prikaz, zachyt=True)
    if not zprava:
        raise Chyba("Agent nevrátil žádnou zprávu.")
    zmeny = prijem.zmeny_od_zacatku(kopie)
    varovani = ""
    if zmeny is None or zmeny:
        varovani = ("> **Pozor:** agent měl jen číst, ale ve své kopii změnil soubory ("
                    + ", ".join(sorted(zmeny or {"historie gitu"})) + "). Do repozitáře se nic nepřevzalo, "
                    "zpráva ale může vycházet z upravených podkladů.\n\n")
    cil = koren / "diagnozy" / f"{Path(rel_tiket).stem}.md"
    cil.parent.mkdir(exist_ok=True)
    cil.write_text(f"> Návrh AI agenta k tiketu `{rel_tiket}`, specifikace `{rel_spec}`.\n"
                   "> Neschválený: o změně rozhoduje pojistný matematik.\n\n" + varovani + zprava + "\n",
                   encoding="utf-8")
    print("\n" + varovani + zprava)
    nadpis("Diagnóza uložena")
    print(f"  zapsáno: {cil.relative_to(koren).as_posix()}\n"
          "  Specifikace se nezměnila. Když matematik návrh schválí, zapíše ho do ní i s příklady a pak:\n"
          f"    python pv.py zapracuj {rel_spec}")
    return 0


def zapracuj(koren: Path, specifikace: str, seminka: int) -> int:
    rel = _ve_slozce(koren, "specifikace", specifikace)
    jednotky = [m.jednotka for m in rozhrani.nacti(koren) if m.specifikace == Path(rel).name]
    if len(jednotky) != 1:
        raise Chyba(f"Specifikace {rel} ještě není zpracovaná, není co měnit. "
                    f"Nejdřív: python pv.py zpracuj {rel}")
    jednotka = jednotky[0]
    prikaz = _agent(
        f"Zapracuj změnu specifikace {rel} přesně podle souboru AGENTS.md v kořeni repozitáře, hlavně podle "
        f"oddílu „Změna existujícího výpočtu“. Česká specifikace už je upravená a schválená, předchozí verze "
        f"formální specifikace je {rozhrani.soubor_predchozi(jednotka)}. Měň jen soubory jednotky {jednotka}. "
        f"Skonči, až projde `python pv.py over --seminka 3 --vyzaduj-zmenu {jednotka}`, nebo až narazíš na "
        "nejasnost ve specifikaci – tu pak popiš a nic nepiš.")
    # Základna drží poslední přijatou verzi, takže „předchozí“ je vždy to, co v ní teď je.
    zapsane = rozhrani.otevri_zmenu(koren, jednotka)
    nadpis(f"Změna jednotky {jednotka} je otevřená")
    for r in zapsane:
        print(f"  zapsáno: {r}")
    kopie = _kopie(koren, f"zmena-{Path(rel).stem}")
    _pust(koren, kopie, f"AI agent zapracovává změnu {rel}", prikaz)
    navrat = prijem.prijmi(koren, kopie, zapis=True, upravy=[jednotka], seminka=seminka)
    print(f"  Dopad změny proti starému kódu ukáže: python pv.py rozdil {jednotka}")
    return navrat
