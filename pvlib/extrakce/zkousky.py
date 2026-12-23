"""Zkoušky přímo na starém programu, bez výkladu kódu.

Do kopie starého programu se přeloží měření (dotnet/Pv.Rozbor/Zkousky.cs, PvBeh.cs). Díky němu se dá:

  hledej  najít vstupy, které spustí každou větev a dostanou obě strany každého porovnání
          na dohled i na přesnou rovnost (losování a pak cílené přibližování),
  vady    vložit do programu po jedné malé chyby (jiná hranice, jiné číslo, opačný znak,
          vynechaná podmínka, jiné zaokrouhlení) a zjistit, jestli by si jich zkoušky všimly.

Nic z toho nepotřebuje rozumět kódu, takže to funguje i tam, kde výklad (vykladac.py) končí.
Rozpočty jsou počty, ne čas: stejný program dá vždycky stejné vstupy.
"""
from __future__ import annotations

import random
import re
from pathlib import Path

from . import vyrazy as V
from .most import Most
from .vykladac import DATA, Vykladac, holy_typ

LOSOVAT = 3000
NA_CIL = 3000               # volání programu na jedno porovnání
KROKU = 300_000_000         # kroků (větví a smyček) na celé hledání
KROKU_VOLANI = 3_000_000    # delší výpočet se přeskočí
NA_DOBITI = 300             # pokusů najít vstup, na kterém se vložená chyba pozná
NA_VADU = 400               # vstupů na jednu vadu


class Neznamy(Exception):
    """Vstup typu, který zkoušet neumíme."""


def vstupy_metody(strom: dict, trida: str, metoda: str) -> list[tuple[str, str]] | None:
    """Vstupy z hlavičky metody adaptéru; datum jsou tři čísla (jako ve strojové extrakci)."""
    m = next((m for m in strom["metody"].values() if m["typ"] == trida and m["jmeno"] == metoda), None)
    if m is None: return None
    ven = []
    for p in m["param"]:
        t = holy_typ(p["t"])
        if strom["typy"].get(t, {}).get("druh") == "Enum": t = "int"
        if t in DATA: ven += [(p["n"] + c, "int") for c in ("Rok", "Mesic", "Den")]
        elif t in V.CISLA | {"bool", "string"}: ven.append((p["n"], t))
        else: raise Neznamy(f"vstup {p['n']} typu {t}; adaptér má brát jen čísla, texty, ano/ne a data")
    return ven


def dosazitelne(strom: dict, trida: str, metody: set[str]) -> set[str]:
    """Metody, do kterých se výpočet může dostat; u volání přes rozhraní všechny, které se tak jmenují."""
    w = Vykladac(strom)
    fronta, ven = [k for k, d in strom["metody"].items() if d["typ"] == trida and d["jmeno"] in metody], set()
    jmeno = lambda k: k.split("(")[0].rsplit(".", 1)[-1]
    podle: dict = {}
    for k, d in strom["metody"].items(): podle.setdefault((jmeno(k), len(d["param"])), []).append(k)
    while fronta:
        k = fronta.pop()
        if k in ven: continue
        ven.add(k)
        for x in w._dosazitelne(k):
            if x not in ven: fronta.append(x)
        if not strom["metody"][k]["telo"]: fronta += [y for y in podle[jmeno(k), len(strom["metody"][k]["param"])] if y not in ven and not w.je_io(y)]
    return ven


def _cisty(x) -> str:
    t = format(x, "f") if not isinstance(x, (int, str)) else str(x)
    return t.rstrip("0").rstrip(".") if "." in t else t


class Zkousky:
    """Kopie starého programu s měřením."""

    def __init__(self, most: Most, mapa: dict, strom: dict, trida: str, metody: list[str], vstupy: list[tuple[str, str]]):
        self.most, self.mapa, self.metody, self.vstupy = most, mapa, metody, vstupy
        pouzite = dosazitelne(strom, trida, set(metody))
        self.pouzite = pouzite
        self.v_pameti = most._dotaz({"co": "hodnoty"})
        zdroje = {strom["metody"][k]["soubor"] for k in pouzite}
        konstanty = [k for k in strom["konstanty"] if k["soubor"] in zdroje]
        self.cisla = list(dict.fromkeys([k["hodnota"] for k in konstanty if k["cislo"]] + self.v_pameti["cisla"]))
        self.oddelovace = [k["hodnota"] for k in konstanty if not k["cislo"] and len(k["hodnota"]) == 1 and k["hodnota"] in ";,|+/- :"]
        self.texty = [t for t in dict.fromkeys([k["hodnota"] for k in konstanty if not k["cislo"] and not k["hlaska"]] + self.v_pameti["texty"])
                      if len(t) <= 40 and "\n" not in t and "{" not in t]

    def obory(self, meze: dict | None = None) -> list[dict]:
        """Odkud se losuje: konstanty z kódu, data v paměti a rozsahy, když je někdo napsal (`meze`: vstup → (od, do, hodnoty))."""
        meze, ven, i, nahoda = meze or {}, [], 0, random.Random(7)
        slova = self.texty[:160]
        cislice = ["1234567890123"[:int(x)] for x in self.cisla if re.fullmatch(r"\d{1,2}", x) and 0 < int(x) <= 13]        # PSČ, IČO…
        delit = [o for o in dict.fromkeys(self.oddelovace) if o in ";,|+/"]
        seznamy = [o.join(nahoda.choice(slova) for _ in range(nahoda.randint(2, 4))) for o in delit for _ in range(40)] if slova else []
        while i < len(self.vstupy):
            n, t = self.vstupy[i]
            od, do, hodnoty = meze.get(n, (None, None, None))
            if t == "int" and n.endswith("Rok") and [x for x, _ in self.vstupy[i:i + 3]] == [n[:-3] + c for c in ("Rok", "Mesic", "Den")]:
                roky = [int(x) for x in self.cisla if re.fullmatch(r"(19|20)\d\d", x)]
                dny = [int(x) for x in self.v_pameti["data"]] + [_den(r) for r in roky]
                stred = [d for d in dny if _den(1930) < d < _den(2090)]
                ven.append({"druh": "datum", "min": str(min(stred + [_den(1995)])), "max": str(max(stred + [_den(2030)])), "krok": "1", "cisla": [str(d) for d in dict.fromkeys(dny)], "texty": []})
                i += 3
                continue
            i += 1
            if t == "string":
                vlastni = list(hodnoty or [])
                ven.append({"druh": "text", "min": "0", "max": "0", "krok": "1", "cisla": [], "texty": list(dict.fromkeys(
                    vlastni + ["", "NEEXISTUJE"] + [y for x in vlastni[:12] for y in (x.lower(), f" {x} ")] + (slova + cislice + seznamy + [y for x in slova[:20] for y in (x.lower(), f" {x} ")] if not vlastni else [])))})
            elif t == "bool": ven.append({"druh": "bool", "min": "0", "max": "1", "krok": "1", "cisla": [], "texty": []})
            else:
                cele = t in V.CELE
                krok = "1" if cele else "0.01"
                lo, hi = ("0" if od is None else _cisty(od)), (("100000" if cele else "10000000") if do is None else _cisty(do))
                if float(lo) > float(hi): lo, hi = hi, lo
                cisla = [x for x in self.cisla if (not cele or re.fullmatch(r"-?\d+", x)) and abs(float(x)) < 1e12]
                if cele: cisla = [x for x in cisla if V.MEZE[t][0] <= int(x) <= V.MEZE[t][1]]
                ven.append({"druh": "cislo", "min": lo, "max": hi, "krok": krok, "cisla": cisla[:200], "texty": []})
        return ven

    def hledej(self, seminko: int, zadane=(), meze=None, losovat: int = LOSOVAT, na_cil: int = NA_CIL, kroku: int = KROKU) -> dict:
        """Vstupy (všechny vylosované a pak ty, které ukázaly něco nového) a co se spustilo."""
        body = self.mapa["body"]
        o = self.most._dotaz({"co": "hledej", "metody": self.metody, "vetvi": len(body), "vztahu": len(self.mapa["vztahy"]), "vad": len(self.mapa["vady"]),
                              "obory": self.obory(meze), "seminko": seminko, "kroku": kroku, "krokuNaVolani": KROKU_VOLANI, "losovat": losovat, "naCil": na_cil,
                              "zadane": [list(x) for x in zadane], "uvnitr": [b["uvnitr"] for b in body],
                              "vztahVady": [v["vztah"] for v in self.mapa["vady"]], "mimoVady": [False] * len(self.mapa["vady"]), "naVadu": NA_DOBITI,
                              "mimo": [False] * len(self.mapa["vztahy"])})
        # co se za běhu volalo, patří k výpočtu, i kdyby to rozbor kódu nepoznal (virtuální metody, vnitřní funkce)
        self.pouzite |= {b["metoda"] for b, z in zip(body, o["vetve"]) if z == "1"} | {v["metoda"] for i, v in enumerate(self.mapa["vztahy"]) if "1" in o["vztahy"][3 * i:3 * i + 3]}
        self.body = [i for i, b in enumerate(body) if b["metoda"] in self.pouzite]
        o["nespustene"] = [body[i] for i in self.body if o["vetve"][i] == "0"]
        return o

    def nespustene(self, vstupy: list) -> list[dict]:
        """Větve, které nespustil žádný z těchhle vstupů."""
        vetve = self._vady(vstupy, 0, 0)["vetve"]
        return [self.mapa["body"][i] for i in self.body if vetve[i] == "0"]

    def _vady(self, vstupy, na_vadu, kroku) -> dict:
        return self.most._dotaz({"co": "vady", "metody": self.metody, "vetvi": len(self.mapa["body"]), "vztahu": len(self.mapa["vztahy"]), "vad": len(self.mapa["vady"]),
                                 "vztahVady": [v["vztah"] for v in self.mapa["vady"]], "vstupy": [list(x) for x in vstupy], "naVadu": na_vadu, "kroku": kroku, "krokuNaVolani": KROKU_VOLANI})

    def vady(self, vstupy: list, kroku: int = KROKU) -> list[dict]:
        """Pro každou vadu v použitých metodách: všiml by si jí některý ze vstupů? `nalez` = pořadí vstupu, -1 = ne."""
        o = self._vady(vstupy, NA_VADU, kroku)
        ven = []
        for v, h in zip(self.mapa["vady"], o["h"]):
            if v["metoda"] not in self.pouzite: continue
            rovno = v["vztah"] >= 0 and o["vztahy"][3 * v["vztah"] + 1] == "1"
            ven.append({**v, **h, "rovno": rovno})
        return ven

    def zavri(self): self.most.zavri()


def _den(rok: int) -> int: return 365 * (rok - 1) + (rok - 1) // 4 - (rok - 1) // 100 + (rok - 1) // 400


def prezily(vady: list[dict]) -> list[dict]:
    """Vady, kterých si nikdo nevšiml, i když se k nim došlo, a proč to stojí za pozornost."""
    ven = []
    for v in vady:
        if v["nalez"] >= 0 or not v["doslo"]: continue
        if v["druh"] == "hranice" and not v["rovno"]: proc = "obě strany se nikdy přesně nerovnaly"
        elif v["druh"] == "smer" and v["vztah"] >= 0 and not v["rovno"]: proc = "hodnota přesně v půli nikdy nevyšla"
        else: proc = "na žádném zkoušeném vstupu se výsledek nezměnil"
        ven.append({**v, "proc": proc})
    return ven
