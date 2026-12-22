"""Rozdílový test (`python pv.py rozdil <Jednotka>`).

Porovná dokázanou knihovnu se starým kódem na náhodných vstupech. Slouží ke
dvěma věcem (docs/opravy-ze-stavajiciho-kodu.md):

  - po extrakci specifikace ze starého kódu: nula rozdílů znamená, že
    specifikace popisuje, co starý kód dělá (měření, ne důkaz),
  - po opravě: rozdíly smí být jen uvnitř oblasti změny; zpráva říká, kolika
    náhodných vstupů se oprava týká a o kolik.

Co se porovnává a jak se starý kód volá, říká rozdil/<Jednotka>.toml. Ten
soubor i adaptér ke starému kódu píše člověk a patří k důvěryhodné základně.
"""
from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from . import Chyba
from .extrakce.preklad import KULTURA
from .retezec import Retezec, nadpis, najdi, odsad

_JMENO = re.compile(r"^[A-Za-z][A-Za-z0-9_.]*$")
_MEZ = re.compile(r"^([a-z][A-Za-z0-9]*)(?: ?([+-]) ?(\d+))?$")


def _mez(kde: str, hodnota, znama: list[str]):
    """Mez rozsahu: číslo, nebo „parametr“, „parametr + k“, „parametr - k“ (dřív losovaný parametr)."""
    if isinstance(hodnota, bool):
        raise Chyba(f"{kde}: mez musí být číslo nebo jméno dříve uvedeného vstupu.")
    if isinstance(hodnota, (int, float)):
        return {"cislo": str(hodnota)}
    shoda = _MEZ.match(hodnota) if isinstance(hodnota, str) else None
    if not shoda or shoda.group(1) not in znama:
        raise Chyba(f"{kde}: mez musí být číslo nebo jméno dříve uvedeného vstupu (případně „vstup + číslo“).")
    posun = int(shoda.group(3) or 0) * (-1 if shoda.group(2) == "-" else 1)
    return {"vstup": shoda.group(1), "posun": posun}


def nacti_nastaveni(koren: Path, jednotka: str, manifest) -> dict:
    soubor = koren / "rozdil" / f"{jednotka}.toml"
    kde = f"rozdil/{jednotka}.toml"
    if not soubor.is_file():
        raise Chyba(f"Chybí {kde}: popis, jak zavolat starý kód a jak losovat vstupy "
                    "(vzor je v docs/opravy-ze-stavajiciho-kodu.md).")
    try:
        data = tomllib.loads(soubor.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as chyba:
        raise Chyba(f"{kde}: soubor nejde přečíst jako TOML: {chyba}") from None
    projekt, trida = data.get("projekt", ""), data.get("trida", "")
    if not isinstance(projekt, str) or not (koren / projekt).is_dir() or ".." in Path(projekt).parts:
        raise Chyba(f"{kde}: `projekt` musí být složka s projektem C# starého kódu (adaptéru) v repozitáři.")
    if not isinstance(trida, str) or not _JMENO.match(trida):
        raise Chyba(f"{kde}: `trida` musí být plné jméno statické třídy adaptéru.")

    kultura = data.get("kultura", KULTURA)
    if not isinstance(kultura, str) or not re.fullmatch(r"([a-z]{2,3}(-[A-Za-z0-9]{2,8})*)?", kultura):
        raise Chyba(f'{kde}: `kultura` musí být jméno kultury produkčního serveru, například "cs-CZ" ("" = neutrální).')

    podle_jmena = {v.jmeno: v for v in manifest.vypocty}
    vypocty = []
    for polozka in data.get("vypocet") or []:
        v = podle_jmena.get(polozka.get("jmeno"))
        if v is None or v.tvar == "prvek" or v.vysledek.druh == "varianta":
            raise Chyba(f"{kde}: výpočet „{polozka.get('jmeno')}“ v manifestu jednotky není, nebo ho neumím "
                        "porovnávat (prvek řady se porovná přes řadu; výsledky s kódy zatím ne).")
        hodnotove = [p.csharp for p in v.parametry if p.sloupec]
        argumenty = polozka.get("argumenty")
        if not isinstance(argumenty, list) or sorted(argumenty) != sorted(hodnotove):
            raise Chyba(f"{kde}, {v.jmeno}: `argumenty` musí vyjmenovat právě {', '.join(hodnotove)} "
                        "v pořadí, v jakém je bere metoda adaptéru.")
        if not _JMENO.match(polozka.get("metoda", "")):
            raise Chyba(f"{kde}, {v.jmeno}: chybí `metoda` (statická metoda adaptéru).")
        vypocty.append({"jmeno": v.jmeno, "metoda": polozka["metoda"], "argumenty": argumenty})
    if not vypocty:
        raise Chyba(f"{kde}: není uveden žádný výpočet k porovnání.")

    potrebne = {a for v in vypocty for a in v["argumenty"]}
    vstupy, znama = [], []
    for jmeno, pravidlo in (data.get("vstupy") or {}).items():
        misto = f"{kde}, vstup `{jmeno}`"
        if isinstance(pravidlo, list) and pravidlo and all(isinstance(h, (str, int, float)) and not isinstance(h, bool)
                                                           for h in pravidlo):
            vstupy.append({"jmeno": jmeno, "hodnoty": [str(h) for h in pravidlo]})
        elif isinstance(pravidlo, dict) and {"od", "do"} <= set(pravidlo) <= {"od", "do", "krok"}:
            krok = pravidlo.get("krok", 1)
            if isinstance(krok, bool) or not isinstance(krok, (int, float)) or krok <= 0:
                raise Chyba(f"{misto}: `krok` musí být kladné číslo.")
            vstupy.append({"jmeno": jmeno, "od": _mez(misto, pravidlo["od"], znama),
                           "do": _mez(misto, pravidlo["do"], znama), "krok": str(krok)})
        else:
            raise Chyba(f"{misto}: čekám seznam hodnot, nebo rozsah {{ od = …, do = …, krok = … }}.")
        znama.append(jmeno)
    if potrebne - set(znama):
        raise Chyba(f"{kde}: v oddílu [vstupy] chybí pravidlo pro {', '.join(sorted(potrebne - set(znama)))}.")
    return {"projekt": projekt, "trida": trida, "kultura": kultura, "data": data.get("data", "data"),
            "vypocty": vypocty, "vstupy": vstupy}


def prikaz_rozdil(koren: Path, jednotka: str, pocet: int, seminko: int, overit: bool) -> int:
    retezec = Retezec(koren)
    if overit:
        vysledek = retezec.over()
        manifesty = vysledek.manifesty
    else:
        from . import rozhrani
        manifesty = rozhrani.nacti(koren)
    manifest = next((m for m in manifesty if m.jednotka == jednotka), None)
    if manifest is None:
        raise Chyba(f"Jednotku „{jednotka}“ neznám (není rozhrani/{jednotka}.toml).")
    nastaveni = nacti_nastaveni(koren, jednotka, manifest)

    nadpis(f"Rozdílový test: {jednotka} proti {nastaveni['projekt']}")
    projekt = koren / nastaveni["projekt"]
    beh = retezec.spust([najdi("dotnet"), "build", str(projekt), "-c", "Release", "-v", "quiet"])
    if beh.returncode != 0:
        raise Chyba("Sestavení starého kódu selhalo:\n" + odsad(beh.stdout + beh.stderr))
    knihovny = sorted((projekt / "bin" / "Release" / "net8.0").glob(f"{projekt.name}.dll"))
    if not knihovny:
        raise Chyba(f"Po sestavení jsem nenašel {projekt.name}.dll.")
    nastaveni.update({"knihovna": str(knihovny[0]), "pocet": pocet, "seminko": seminko,
                      "data": str(koren / nastaveni["data"])})
    soubor = retezec.build / f"rozdil-{jednotka}.json"
    zprava = retezec.build / f"rozdil-{jednotka}-vysledek.json"
    soubor.write_text(json.dumps(nastaveni, ensure_ascii=False, indent=1), encoding="utf-8")
    beh = retezec.spust([najdi("dotnet"), str(retezec.cli_dll), "rozdil", str(soubor),
                         str(retezec.build / "rozhrani.json"), str(retezec.tabulka), str(zprava)], cas=3600)
    print(odsad(beh.stdout))
    if beh.returncode == 2 or not zprava.is_file():
        raise Chyba("Rozdílový test se nepodařilo spustit:\n" + odsad(beh.stderr or beh.stdout))
    if beh.returncode != 0:
        raise Chyba("Rozdílový test NAŠEL ROZDÍLY, které tam být nemají (viz výše).\n"
                    "  Bez otevřené změny: specifikace nepopisuje přesně, co starý kód dělá.\n"
                    "  S otevřenou změnou: výsledek se liší i mimo oblast změny.")
    print(f"\n  Podrobnosti: build/{zprava.name}")
    return 0
