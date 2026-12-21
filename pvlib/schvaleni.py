"""Schvalování formálních specifikací, přehled stavu a vydání.

Jednotka schválení = jeden manifest rozhrani/<Jednotka>.toml a s ním:
  - česká specifikace, kterou manifest jmenuje,
  - formální specifikace, kterou manifest jmenuje, a všechny formální
    specifikace, které (i nepřímo) dováží,
  - manifest sám.
Schválení je záznam s otisky těchto souborů. Když se kterýkoli změní,
schválení přestává platit.
"""
from __future__ import annotations

import datetime
import json
import re
import shutil
import subprocess
from pathlib import Path

from . import Chyba, rozhrani, skener
from .prijem import otisk
from .retezec import Retezec, Vysledek, nacti_priklady, najdi


def _formalni_zavislosti(koren: Path, soubor: str) -> list[str]:
    """Soubor formální specifikace a všechny, které (i nepřímo) dováží."""
    moduly = rozhrani.moduly_ve_slozce(koren / "formalni", koren)
    hotove, fronta = [], [f"formalni/{soubor}"]
    while fronta:
        rel = fronta.pop()
        if rel in hotove:
            continue
        hotove.append(rel)
        _, _, dovozy = skener.zkontroluj_soubor(koren / rel, koren)
        fronta += [moduly[d] for d in dovozy if d in moduly]
    return sorted(hotove)


def soubory_jednotky(koren: Path, manifest: rozhrani.Manifest) -> list[str]:
    soubory = {f"specifikace/{manifest.specifikace}", f"rozhrani/{manifest.soubor}",
               *_formalni_zavislosti(koren, manifest.formalni)}
    # Otevřená změna: ke schvalovanému patří i to, s čím se nová verze porovnává.
    if rozhrani.nacti_zaznam_zmeny(koren, manifest.jednotka) is not None:
        soubory |= {f"zmeny/{manifest.jednotka}.json", rozhrani.soubor_predchozi(manifest.jednotka)}
    return sorted(soubory)


def otisky_jednotky(koren: Path, manifest: rozhrani.Manifest) -> dict[str, str]:
    return {rel: otisk(koren / rel) for rel in soubory_jednotky(koren, manifest)}


def nacti_zaznam(koren: Path, jednotka: str) -> dict | None:
    soubor = koren / "schvaleni" / f"{jednotka}.json"
    if not soubor.is_file():
        return None
    try:
        return json.loads(soubor.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {"poskozeny": True}


def stav_jednotky(koren: Path, manifest: rozhrani.Manifest) -> tuple[str, str]:
    """(stav, podrobnost): „schváleno“, „čeká na schválení“, „schválení propadlo“."""
    zaznam = nacti_zaznam(koren, manifest.jednotka)
    if zaznam is None:
        return "čeká na schválení", ""
    if zaznam.get("poskozeny") or not isinstance(zaznam.get("otisky"), dict):
        return "schválení propadlo", "záznam je poškozený"
    nyni = otisky_jednotky(koren, manifest)
    zmenene = sorted(rel for rel in set(nyni) | set(zaznam["otisky"]) if nyni.get(rel) != zaznam["otisky"].get(rel))
    if zmenene:
        return "schválení propadlo", "změnilo se: " + ", ".join(zmenene)
    return "schváleno", f"{zaznam.get('kdo', '?')}, {zaznam.get('kdy', '?')}"


# ---------------------------------------------------------------------------
# stav
# ---------------------------------------------------------------------------

def prikaz_stav(koren: Path) -> int:
    manifesty = rozhrani.nacti(koren)
    podle_specifikace: dict[str, list[rozhrani.Manifest]] = {}
    for m in manifesty:
        podle_specifikace.setdefault(m.specifikace, []).append(m)
    priklady = nacti_priklady(koren)
    print(f"{'specifikace':<52} {'výpočty':<38} stav")
    vse = True
    for soubor in sorted((koren / "specifikace").glob("*.md")):
        pocet = sum(1 for p in priklady if p["soubor"] == soubor.name)
        ms = podle_specifikace.get(soubor.name, [])
        if not ms:
            jmena = sorted({p["vypocet"] for p in priklady if p["soubor"] == soubor.name and p["druh"] == "vypocet"})
            if jmena:
                vse = False
                print(f"{soubor.name:<52} {', '.join(jmena):<38} NEZPRACOVÁNO ({pocet} příkladů čeká)")
            else:
                print(f"{soubor.name:<52} {'–':<38} společná pravidla, bez výpočtu")
            continue
        for m in ms:
            stav, podrobnost = stav_jednotky(koren, m)
            vse = vse and stav == "schváleno"
            jmena = ", ".join(v.jmeno for v in m.vypocty)
            print(f"{soubor.name:<52} {jmena:<38} {stav.upper()}" + (f" ({podrobnost})" if podrobnost else ""))
    print("\nVydat lze, až budou všechny zpracované výpočty schválené (`python pv.py vydej --verze X`)."
          if not vse else "\nVšechno je zpracované a schválené.")
    return 0


# ---------------------------------------------------------------------------
# schval
# ---------------------------------------------------------------------------

_VLASTNI_ZAOKROUHLENI = re.compile(r"\.Floor\b|\bFloor\b|\bCeiling\b|\bas int\b")


def upozorneni_pro_schvalovatele(koren: Path, manifest: rozhrani.Manifest) -> list[str]:
    """Na co se má člověk při čtení formální specifikace podívat zvlášť."""
    body = []
    soubor = koren / "formalni" / manifest.formalni
    for cislo, radek in enumerate(soubor.read_text(encoding="utf-8").splitlines(), start=1):
        kod = radek.split("//")[0]
        if _VLASTNI_ZAOKROUHLENI.search(kod):
            body.append(f"formalni/{manifest.formalni}:{cislo}: vlastní zaokrouhlení nebo převod na celé číslo "
                        f"(mimo Zaklady) – porovnej s oddílem „Zaokrouhlení“ ve specifikaci: {kod.strip()}")
    if rozhrani.nacti_zaznam_zmeny(koren, manifest.jednotka) is not None:
        for jmeno in rozhrani.chybi_dukaz_zmeny(koren, [manifest], manifest.jednotka):
            body.append(f"OTEVŘENÁ ZMĚNA BEZ DŮKAZU: výpočet {jmeno} nemá v manifestu oddíl `zmena`; "
                        "stroj nedokazuje, že se mimo zamýšlenou oblast nic nezměnilo")
        for v in manifest.vypocty:
            if v.zmena and v.zmena.oblast:
                body.append(f"změna výpočtu {v.jmeno}: mimo oblast `{v.zmena.oblast[0]}.{v.zmena.oblast[1]}` je "
                            "dokázaná stejná platnost vstupu i stejný výsledek jako v předchozí verzi. Přečti si "
                            "predikát oblasti: říká, kterých vstupů se změna týká. Kolika smluv, ukáže "
                            f"`python pv.py rozdil {manifest.jednotka}`")
            elif v.zmena:
                body.append(f"změna výpočtu {v.jmeno}: dokázáno, že se proti předchozí verzi nezměnil pro žádný vstup")
    priklady = [p for p in nacti_priklady(koren) if p["soubor"] == manifest.specifikace]
    for v in manifest.vypocty:
        if v.prvek_z is None and v.vlastnosti is None:
            body.append(f"výpočet {v.jmeno} nemá v manifestu `vlastnosti`: oddíl „Co musí vždy platit“ "
                        "stroj pro něj nevynucuje (zkontroluj, že tam pro tento výpočet nic není)")
        if v.prvek_z is None and v.tvar == "predikat":
            body.append(f"výpočet {v.jmeno}: záruka je predikát `{v.zaruka[0]}.{v.zaruka[1]}`, ne rovnost s funkcí. "
                        "Stroj dokazuje jen to, že ho výsledek splňuje – přečti si, že predikát určuje výsledek "
                        "jednoznačně (jinak by vyhověla i jiná hodnota)")
        moje = [p for p in priklady if p["vypocet"] == v.jmeno and p["druh"] == "vypocet"]
        odmitnute = [p for p in moje if p["hodnoty"].get("očekáváno Kč", "").strip() == "ODMÍTNOUT"]
        if v.prvek_z is None and not moje and not any(
                o.prvek_z == v.jmeno and [p for p in priklady if p["vypocet"] == o.jmeno] for o in manifest.vypocty):
            body.append(f"výpočet {v.jmeno} nemá ve specifikaci žádný kontrolní příklad")
        elif moje and not odmitnute:
            body.append(f"výpočet {v.jmeno} nemá žádný příklad s `ODMÍTNOUT`; rozsahy vstupů hlídá jen čtení")
    return body


def prikaz_schval(koren: Path, jednotka: str, kdo: str) -> int:
    manifesty = {m.jednotka: m for m in rozhrani.nacti(koren)}
    if jednotka not in manifesty:
        raise Chyba(f"Jednotku „{jednotka}“ neznám. Na výběr: {', '.join(sorted(manifesty))}.")
    if not kdo.strip():
        raise Chyba("Chybí jméno schvalovatele (`--kdo \"Jméno Příjmení\"`).")
    manifest = manifesty[jednotka]

    print(f"\n=== Schválení: {jednotka} ===")
    print("  Schvaluješ, že formální specifikace říká totéž co česká. Stroj tohle ověřit neumí.")
    print("  Soubory, na které se schválení váže:")
    for rel in soubory_jednotky(koren, manifest):
        print(f"    {rel}")
    print("  Co knihovna podle manifestu zaručuje:")
    for v in manifest.vypocty:
        modul, jmeno, argumenty = v.zaruka
        if v.tvar == "prvek":
            print(f"    {v.jmeno}: prvek řady {v.prvek_z} s indexem „{v.index.sloupec}“")
        else:
            tvar = {"funkce": "výsledek ==", "rada": "každý prvek ==", "predikat": "platí"}[v.tvar]
            print(f"    {v.jmeno}: {tvar} {modul}.{jmeno}(…); platný vstup: {v.platny_vstup[0]}.{v.platny_vstup[1]}(…)")
            if v.vlastnosti:
                print(f"      a vždy platí {v.vlastnosti[0]}.{v.vlastnosti[1]}(…)")
    body = upozorneni_pro_schvalovatele(koren, manifest)
    if body:
        print("  POZOR, zkontroluj zvlášť:")
        for bod in body:
            print(f"    - {bod}")
    if any(bod.startswith("OTEVŘENÁ ZMĚNA BEZ DŮKAZU") for bod in body):
        raise Chyba("Jednotku s otevřenou změnou nejde schválit, dokud změna není doložená důkazem.")

    zaznam = {
        "jednotka": jednotka,
        "kdo": kdo.strip(),
        "kdy": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "otisky": otisky_jednotky(koren, manifest),
    }
    (koren / "schvaleni").mkdir(exist_ok=True)
    (koren / "schvaleni" / f"{jednotka}.json").write_text(
        json.dumps(zaznam, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"\n  Zapsáno: schvaleni/{jednotka}.json ({kdo.strip()}). Záznam commitni spolu se soubory.")
    return 0


# ---------------------------------------------------------------------------
# vydej
# ---------------------------------------------------------------------------

def _git(koren: Path, *argumenty: str) -> str:
    beh = subprocess.run(["git", "-C", str(koren), *argumenty], capture_output=True, text=True)
    return beh.stdout.strip() if beh.returncode == 0 else ""


def prikaz_vydej(koren: Path, verze: str, seminka: int, i_s_neulozenym: bool) -> int:
    if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z._-]*", verze):
        raise Chyba("Verze smí obsahovat jen písmena, číslice, tečku, pomlčku a podtržítko.")
    zmeny = _git(koren, "status", "--porcelain")
    if zmeny and not i_s_neulozenym:
        raise Chyba("Pracovní kopie obsahuje necommitované změny. Vydává se jen z čistého stavu:\n"
                    + "\n".join("    " + r for r in zmeny.splitlines()[:20]))

    manifesty = rozhrani.nacti(koren)
    neschvalene = [(m.jednotka, *stav_jednotky(koren, m)) for m in manifesty
                   if stav_jednotky(koren, m)[0] != "schváleno"]
    if neschvalene:
        raise Chyba("Vydat nejde, tyto jednotky nejsou schválené:\n"
                    + "\n".join(f"    {j}: {s}" + (f" ({p})" if p else "") for j, s, p in neschvalene)
                    + "\n  Schválení:  python pv.py schval <Jednotka> --kdo \"Jméno Příjmení\"")

    retezec = Retezec(koren)
    vysledek: Vysledek = retezec.over(seminka, nahodna=True)

    cil = koren / "build" / "vydani" / verze
    if cil.exists():
        shutil.rmtree(cil)
    cil.mkdir(parents=True)
    dll = koren / "dotnet" / "PojistnaMatematika" / "bin" / "Release" / "net8.0" / "PojistnaMatematika.dll"
    shutil.copyfile(dll, cil / "PojistnaMatematika.dll")

    dafny = retezec.spust([najdi("dafny"), "--version"]).stdout.strip()
    dotnet = retezec.spust([najdi("dotnet"), "--version"]).stdout.strip()
    jednotky = []
    for m in manifesty:
        zaznam = nacti_zaznam(koren, m.jednotka)
        jednotky.append({
            "jednotka": m.jednotka,
            "specifikace": m.specifikace,
            "vypocty": [v.jmeno for v in m.vypocty],
            "schvalil": zaznam["kdo"],
            "schvaleno": zaznam["kdy"],
            "otisky": zaznam["otisky"],
        })
    osvedceni = {
        "verze": verze,
        "vydano": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "commit": _git(koren, "rev-parse", "HEAD") or None,
        "cisty_stav": not zmeny,
        "nastroje": {"dafny": dafny, "dotnet": dotnet},
        "dukazy": {"overenych_tvrzeni": vysledek.overeno, "chyb": 0, "varovani": 0,
                   "dalsi_seminka": vysledek.seminka},
        "priklady": {"sedi": vysledek.sedi, "ceka": vysledek.ceka},
        "knihovna": {"soubor": "PojistnaMatematika.dll", "sha256": otisk(cil / "PojistnaMatematika.dll")},
        "zdroje_dafny": {p.relative_to(koren).as_posix(): otisk(p)
                         for s in ("formalni", "implementace") for p in sorted((koren / s).glob("*.dfy"))},
        "jednotky": jednotky,
        "co_osvedceni_rika": (
            "Každá veřejná metoda třídy Kalkulace vrací pro každý vstup, který splňuje predikát platnosti "
            "z formální specifikace, hodnotu danou touto specifikací, a jiný vstup odmítne. Ověřil to stroj. "
            "Že formální specifikace odpovídá české, potvrdil uvedený schvalovatel a kontrolní příklady."),
    }
    (cil / "osvedceni.json").write_text(json.dumps(osvedceni, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"\n=== Vydáno {verze} ===")
    print(f"  build/vydani/{verze}/PojistnaMatematika.dll")
    print(f"  build/vydani/{verze}/osvedceni.json")
    if vysledek.ceka:
        print(f"  Pozor: {vysledek.ceka} příkladů patří nezpracovaným specifikacím; ve vydání tyto výpočty nejsou.")
    return 0
