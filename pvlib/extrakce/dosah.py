"""Větve původního kódu: najít vstup, který každou spustí, nebo dokázat, že žádný není.

Výklad si u každé větve starého kódu (if, switch, ?:, smyčka) zapsal podmínky, za
kterých se do ní dá dojít. Model sám takovou větev znát nemusí: větev, která jen
odmítne vstup, nebo stejný výsledek ve dvou větvích v něm splyne. Proto se hledá
podle těchhle podmínek, a co se opravdu spustilo, změří počítadlo ve starém kódu.
"""
from __future__ import annotations

import copy

from .. import Chyba
from . import vyrazy as V
from .resic import Resic, vsude
from .vykladac import Definice, Smycka, Stav
from .vypocet import Vypocet
from .vzorky import dohledej


PROJIT = 1_500_000        # kolik kroků smyček nejvýš, když se u vyzkoušených vstupů hledá, jestli větev už nespustily


def _kompilator(model, data):
    """Vrátí funkci, která z podmínek udělá program: vstup → 1/0 za každou podmínku."""
    def sestav(cile):
        m = copy.copy(model)
        m.odmitnuti = []
        m.vysledky = [(V.kdyz(c, V.konst(1, "int"), V.konst(0, "int")), "int") for c in cile]
        m.vysledek, m.typ_vysledku, m.poradi = *m.vysledky[0], 0
        stroj = Vypocet(m, "stroj", data, pokryti=True)
        stroj.jen_potrebne_vzdy()                            # co podmínka nepotřebuje, se nepočítá (mohlo by to spadnout)
        return stroj
    return sestav


def _volne_smycky(e) -> dict:
    """Smyčky, na jejichž kroku výraz závisí (id → smyčka)."""
    ven, vazane = {}, set()
    for x in vsude(e):
        if x.op in ("existuje", "nejaky", "vyber", "mapa", "serad", "vkroku"): vazane.add(id(x.a[0]))
        if x.op == "prom": ven[id(x.a[0])] = x.a[0]
        for y in x.a:                                        # hodnota spočtená uvnitř jiné smyčky závisí i na jejím kroku
            r = y.rozsah if isinstance(y, (Smycka, Definice)) else y.smycka.rozsah if isinstance(y, Stav) else None
            while r is not None and r.smycka is None: r = r.rodic
            if r is not None: ven[id(r.smycka)] = r.smycka
    return {k: q for k, q in ven.items() if k not in vazane}


def _cely_vypocet(podm):
    """Podmínku uvnitř smyčky převede na „platí v některém kroku“. None = závisí na parametru funkce."""
    podm = Resic.uzavri(podm)
    for q in sorted(_volne_smycky(podm).values(), key=lambda q: -q.poradi):        # od nejvnitřnější
        if q.konec is None: return None
        podm = V.E("existuje", (q, podm), "bool")
    return None if _volne_smycky(podm) or any(x.op in ("par", "stary") for x in vsude(podm)) else podm


def _zvladne(sestav, cile: list, vstup: list[str], kratky: int) -> list:
    """Podmínky, které jde spočítat (třeba bez objektů, které v modelu nemají číslo)."""
    if not cile: return []
    try:
        stroj = sestav(cile)
        with stroj.jen_kratke(kratky): stroj.kratce(stroj.spocti_vse, vstup)
        return cile
    except (NotImplementedError, NameError, KeyError, AttributeError, TypeError, SyntaxError, RecursionError):
        if len(cile) == 1: return []
        pul = len(cile) // 2
        return _zvladne(sestav, cile[:pul], vstup, kratky) + _zvladne(sestav, cile[pul:], vstup, kratky)


def spust_vsechny(body: dict, model, data, resic: Resic, obory: list, zaznamy: list[dict], rozpocet: int, kratky: int, zkus) -> dict:
    """Pro větve, jejichž podmínku žádný zkoušený vstup nesplnil, najde vstup cíleně a vyzkouší ho (zkus).
    Vrátí větve, u kterých ví, který zkoušený vstup je měl spustit (místo → vstup, None = žádný)."""
    vetve = {}                                              # místo → [(podmínka, totéž pro celý výpočet)]
    for misto, cile in sorted(body.items(), key=lambda p: (p[0][0], p[0][1], str(p[0][2]))):
        dvojice = [(p, _cely_vypocet(p)) for p in cile]
        if dvojice and all(c is not None for _, c in dvojice): vetve[misto] = dvojice
    if not vetve: return {}
    sestav = _kompilator(model, data)
    umi = set(_zvladne(sestav, list(dict.fromkeys(c for v in vetve.values() for _, c in v)), min(zaznamy, key=lambda z: z["kroku"])["vstup"], kratky))
    vetve = {misto: v for misto, v in vetve.items() if all(c in umi for _, c in v)}

    def splnene(stroj, cile, x):
        r = stroj.kratce(stroj.spocti_vse, x)
        if r is None: return set()
        if r[0] == "hodnota": return {c for c, y in zip(cile, r[1]) if y[0]}
        ven = set()                                          # některá podmínka u tohohle vstupu spadne: počítají se po jedné
        for i, c in enumerate(cile):
            r = stroj.kratce(stroj.pro(i).spocti, x)
            if r is not None and r[0] == "hodnota" and r[1][0]: ven.add(c)
        return ven
    vstupy, spusti = [z["vstup"] for z in zaznamy], dict.fromkeys(vetve)
    poradi, od = sorted(range(len(vstupy)), key=lambda i: (zaznamy[i]["kroku"], i)), 0       # krátké výpočty napřed
    for do in (60, 300, 1000, len(vstupy)):                  # jakmile je podmínka splněná, dál se nepočítá
        cile = list(dict.fromkeys(c for misto, v in vetve.items() if spusti[misto] is None for _, c in v))
        if not cile: return spusti
        stroj, chybi = sestav(cile), {misto for misto in vetve if spusti[misto] is None}
        with stroj.jen_kratke(kratky):
            konec = stroj.kroky[0] + PROJIT
            for i in poradi[od:do]:
                if not chybi or stroj.kroky[0] >= konec: break
                splneno = splnene(stroj, cile, vstupy[i])
                for misto in [m for m in chybi if any(c in splneno for _, c in vetve[m])]:
                    spusti[misto] = vstupy[i]
                    chybi.remove(misto)
        od = do

    platne = [z["vstup"] for z in sorted((z for z in zaznamy if z["h"] is not None), key=lambda z: z["kroku"])]
    seminka = platne[:20] + platne[20::max(1, len(platne) // 40)][:40]
    zbyva = {misto: [c for p, c in v if not resic.nenastane(p, vstupy)] for misto, v in vetve.items() if spusti[misto] is None}
    zbyva = {misto: v for misto, v in zbyva.items() if v}    # kam se dojít nedá, tam se nehledá
    for misto, v in zbyva.items():
        stroj, nalez = sestav(v), None
        kroku = max(3 * rozpocet // len(zbyva), rozpocet // 5) // len(v)
        with stroj.jen_kratke(kratky):
            for c in v:
                j = next((j for j, vetev in enumerate(stroj.vetve) if vetev is c or vetev is V.ne(c)), None)
                if j is None: continue
                nalez = dohledej(stroj, j, stroj.vetve[j] is c, obory, seminka, kroku)
                if nalez is not None: break
        if nalez is None:
            for c in v:
                nalez = next((x for x in resic.splni(c, seminka) if c in splnene(stroj, v, x)), None)
                if nalez is not None: break
        if nalez is not None:
            zkus(nalez)
            spusti[misto] = nalez
    return spusti


def over_vyklad(vypocty: list, body: list[dict], nespustene: list[dict]):
    """Výklad a počítadlo ve starém kódu se musí shodnout, do kterých větví se dá dojít. Neshoda = výklad kód nepochopil."""
    nespustene_mista = {(b["soubor"], b["poz"], b["strana"]) for b in nespustene}
    skupiny = list({id(v.body): v for v in vypocty}.values())
    for b in body:
        misto = b["soubor"], b["poz"], b["strana"]
        if any(misto in v.z_prepisu for v in skupiny): continue            # přepis mohl pořadí kroků zapsat jinak, tady shoda platit nemusí
        kde = f"{b['soubor']}, řádek {b['radek']} ({b['popis']})"
        if misto in nespustene_mista:
            if any(v.spusti.get(misto) is not None for v in skupiny):
                raise Chyba(f"{kde}: podle výkladu se větev měla spustit, ve starém kódu se nespustila. Je to chyba výkladu, proto nic nezapisuji.")
        elif (cile := [v.body[misto] for v in skupiny if misto in v.body]) and not any(cile) and all(misto in v.body for v in skupiny if b["metoda"] in v.vylozene):
            raise Chyba(f"{kde}: podle výkladu se do větve dojít nedá, starý kód ji ale spustil. Je to chyba výkladu, proto nic nezapisuji.")


def doloz_nedosazitelne(vypocty: list, nespustene: list[dict], most):
    """K větvím starého kódu, které se nespustily, doplní „duvod“, když je jisté, že se do nich dojít nedá.

    Když se do větve podle výkladu nedá dojít nijak, plyne to přímo z kódu; jinak musí řešič dokázat,
    že její podmínky nesplní žádný vstup. Co dokázat nejde, zůstane bez důvodu.
    """
    podle = {(b["projekt"], b["cislo"]): b for b in nespustene}
    skupiny = list({id(v.body): v for v in vypocty}.values())
    hotovo: dict = {}

    def nenastane(v, b) -> str | None:
        klic = id(v.body), b["projekt"], b["cislo"]
        if klic in hotovo: return hotovo[klic]
        hotovo[klic] = None
        cile = v.body.get((b["soubor"], b["poz"], b["strana"]))
        if cile is None:                                     # tak daleko se výklad vůbec nedostal
            venku = podle.get((b["projekt"], b["uvnitr"]))
            if venku is not None and nenastane(v, venku): hotovo[klic] = "leží uvnitř větve, do které se dojít nedá"
        elif not cile: hotovo[klic] = "přes adaptér se do ní dojít nedá, plyne to přímo z kódu"
        else:
            most.zdroje = v.model.zdroje
            if all(v.resic.nenastane(c, v.zkousene_vstupy) for c in cile):
                data = any(x.op in ("data", "soubor") for c in cile for x in vsude(c))
                hotovo[klic] = ("s dnešními daty " if data else "") + "se do ní dojít nedá, dokázal to řešič Z3"
        if hotovo[klic] and (b["soubor"], b["poz"], b["strana"]) in v.z_prepisu: hotovo[klic] += " (na kódu přepsaném od AI)"
        return hotovo[klic]
    for b in nespustene:
        duvody = [nenastane(v, b) for v in skupiny if b["metoda"] in v.vylozene]
        b["duvod"] = max(duvody, key=len) if duvody and all(duvody) else None
