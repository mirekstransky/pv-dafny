"""Strojová extrakce specifikace ze starého kódu v C# (docs/strojova-extrakce.md).

  1. rozbor     překladač C# (Roslyn) → významový strom kódu
  2. výklad     strom → model výpočtu; co výklad neumí, skončí odmítnutím s řádkem
  3. porovnání  model se spustí vedle starého kódu; jediný rozdíl = nic se nezapíše
  4. zápis      specifikace, kontrolní příklady a podezřelá místa

Žádná AI. Stejný kód, data a popisy dají tentýž text.
"""
from __future__ import annotations

import datetime
import re
from fractions import Fraction
from pathlib import Path

from .. import Chyba
from . import cteni, doplneni, dosah, nalezy, preklad, prepis, vyrazy as V, zapis
from .aritmetika import Nejiste
from .most import Most
from .resic import Resic, najdi_z3
from .vykladac import NemajiSpolecne, Nepodporovano, Vykladac, je_rada
from .vypocet import DataChyba, Vypocet
from .vzorky import KRATKY, Nahoda, _projdi_vse, chudi, dohledej, hranice, k_rovnosti, kolem, losuj, najdi_platne, obory, prahy

NAHODNYCH = 3000          # horní mez; u výpočtů s mnoha kroky smyček méně, podle ROZPOCET
NEJMENE = 500
OBMEN = 60                # kolik obměn se zkusí ke každému vstupu, který zadal člověk
PRACE_CTENI = 1_500_000   # kolik výrazů smí zpětná čtečka na jeden výpočet vyhodnotit
KALENDAR = "neplatné datum"  # důvod pádu, když datum vyjde mimo roky 1 až 9999
TEXTU = 24                # kolik různých hodnot textových vstupů se řešičem projde
DLOUHY = 100_000          # vstup, jehož výpočet má víc kroků smyček, se přeskočí (rok 9999 ve výpočtu po dnech)
ROZPOCET = 200_000        # kroků smyček na všechny výpočty (počet, ne čas, aby to bylo opakovatelné)


# když se počítadlo do starého kódu vložit nepovede, neví se o větvích nic a musí to potvrdit člověk
NEZMERENO = {"soubor": "starý kód", "radek": 0, "popis": "které větve se spustily, se nepodařilo změřit"}


class Nerozumi(Chyba):
    """Místo v kódu, kterému strojový výklad nerozumí. Nic se nezapisuje (nehádá se)."""


class Vyp:
    """Jeden výpočet specifikace: jméno, metoda adaptéru a všechno, co se o něm zjistilo."""
    def __init__(self, jmeno, metoda, prvni_rok):
        self.jmeno, self.metoda, self.prvni_rok = jmeno, metoda, prvni_rok
        self.model, self.rada, self.priklady, self.pady, self.pady_nalez = None, False, [], [], []
        self.nepokryte, self.rozdily_presnosti, self.pocet_presne, self.nejvic = [], [], 0, Fraction(0)
        self.delka_slovy, self.vlastnosti, self.zaporny = "", [], None
        self.kalendar = False                                 # může datum ve výpočtu vyjít za konec kalendáře?
        self.kultura = preklad.KULTURA, "", None, None         # (kultura, zkoušená jiná, první rozdíl, proč se s jinou nespustí)


def rozloz(vypocty: list[str]) -> list[Vyp]:
    """„Jmeno=Metoda“ nebo „Jmeno=Metoda@1“ (řada, jejíž první prvek je rok 1)."""
    ven = []
    for t in vypocty:
        m = re.fullmatch(r"([A-Z][A-Za-z0-9]*)=([A-Za-z_][A-Za-z0-9_]*)(?:@(\d))?", t)
        if not m: raise Chyba(f"Výpočet „{t}“: čekám Jmeno=MetodaAdapteru, u řady případně Jmeno=MetodaAdapteru@1.")
        ven.append(Vyp(m[1], m[2], int(m[3] or 0)))
    return ven


def _ma_byt(h):
    """Odpověď starého kódu → None (výjimka), nebo seznam čísel."""
    if isinstance(h, dict) and "vyjimka" in h: return None
    if isinstance(h, dict) and "f" in h: return [Fraction(h["f"])]
    if isinstance(h, list): return [Fraction(x["f"] if isinstance(x, dict) else x) for x in h]
    return [Fraction(h)]


def _co_neumi(model, chyba) -> str:
    """Věta o hodnotě, kterou model neumí spočítat, i s místem, kde v kódu vznikla."""
    e, kde = getattr(chyba, "e", None), ""
    def hledej(r):
        for d in r.definice:
            if V.obsahuje(d.vyraz, e): return f"hodnota {d.jmeno}, {getattr(d, 'soubor', None) or ''}, řádek {d.radek}"
        for q in r.smycky:
            for s in q.stavy:
                if any(x is not None and V.obsahuje(x, e) for x in (s.zacatek, s.dalsi)): return f"hodnota {s.jmeno}, kterou počítá smyčka na řádku {q.radek}"
            if ven := hledej(q.telo): return ven
        return ""
    if e is not None: kde = hledej(model.rozsah) or next((x for f in model.funkce if (x := hledej(f.rozsah))), "") or "přímo ve výsledku nebo v podmínce odmítnutí"
    return f"ve výpočtu zůstal {chyba}, stroj tu umí jen čísla, texty a řady čísel" + (f" ({kde})" if kde else "")


def _porovnej(skupina: list[Vyp], most: Most, data: Path, rozpocet: int = ROZPOCET, prepsano: bool = False, vlastni=None):
    """Spustí model vedle starého kódu, zapamatuje si vyzkoušené vstupy a jejich pokrytí.

    `skupina` jsou různé výstupy téhož výpočtu: model se pro každý vstup projde jednou
    a porovnají se všechny výstupy. Vrátí záznamy pro každý výstup zvlášť a společné pády.
    """
    m = skupina[0].model
    jmena = ", ".join(v.jmeno for v in skupina)
    most.zdroje = m.zdroje
    ob = obory(m, most, data)
    try: stroj = Vypocet(m, "stroj", most.data, pokryti=True)
    except (NotImplementedError, KeyError, AttributeError) as e: raise Nerozumi(f"{jmena}: {_co_neumi(m, e)}.") from e
    presne = Vypocet(m, "presne", most.data)

    def stary(vstupy):
        """Pro každý vstup seznam hodnot všech výstupů, nebo None, když ho starý kód odmítne."""
        if not vstupy: return []
        ven = []
        for x, hodnoty in zip(vstupy, zip(*[[_ma_byt(h) for h in most.volej(v.metoda, vstupy)] for v in skupina])):
            if any(h is None for h in hodnoty) and any(h is not None for h in hodnoty):
                raise Chyba(f"{jmena}: starý kód pro tentýž vstup jeden výstup spočítá a jiný odmítne ({_vstup(m, x)}). Zadej výpočty každý zvlášť.")
            ven.append(None if hodnoty[0] is None else list(hodnoty))
        return ven
    nahoda = Nahoda(1)
    zadane = doplneni.na_vstupy(vlastni, m.vstupy)      # vstupy od člověka jdou napřed a zkusí se i jejich obměny
    vstupy = zadane + losuj(ob, nahoda, NAHODNYCH, prahy(m))
    vzorek = [x for x, h in zip(vstupy[:60], stary(vstupy[:60])) if h is not None]
    with stroj.jen_kratke(DLOUHY):
        for x in vzorek: stroj.kratce(stroj.spocti_vse, x)
    unese = rozpocet * max(1, len(vzorek)) // max(1, stroj.kroky[0])       # kolik výpočtů se vejde do rozpočtu kroků
    pocet = min(NAHODNYCH, max(NEJMENE, unese)) + len(zadane)
    if vzorek_zadanych := [x for x, h in zip(zadane, stary(zadane)) if h is not None]:
        vstupy = zadane + kolem(ob, vzorek_zadanych, nahoda, min(OBMEN * len(vzorek_zadanych), pocet // 2)) + vstupy[len(zadane):]
    vstupy = vstupy[:pocet]
    stare = stary(vstupy)
    platne = [x for x, h in zip(vstupy, stare) if h is not None]
    if len(platne) < 10:                                # náhoda na platné vstupy skoro nenarazila: hledají se cíleně
        with stroj.jen_kratke(KRATKY): nalezene = najdi_platne(stroj, ob, vstupy[:400], rozpocet)
        platne += [x for x, h in zip(nalezene, stary(nalezene)) if h is not None]
    if platne and len(platne) * 2 < len(vstupy):        # platných je málo: část vzorku se nahradí obměnami platných
        dil = pocet // 2
        vstupy = vstupy[:pocet - dil] + kolem(ob, platne, nahoda, dil)
        stare = stary(vstupy)
    if nalezene := chudi(stroj, ob, vstupy, [x for x, h in zip(vstupy, stare) if h is not None], rozpocet):
        kroku = stroj.kroky[0]
        for x in nalezene: stroj.spocti_vse(x)
        naraz = max(1, (stroj.kroky[0] - kroku) // len(nalezene))
        nalezene += kolem(ob, nalezene, nahoda, min(OBMEN * len(nalezene) // 2, rozpocet // 8 // naraz))
        vstupy, stare = vstupy + nalezene, stare + stary(nalezene)
    zaklady = _ruzne([x for x, h in zip(vstupy, stare) if h is not None], m)
    if not zaklady: raise Chyba(f"{jmena}: mezi {len(vstupy)} zkoušenými vstupy nebyl žádný platný; rozsahy vstupů se z kódu nepodařilo odhadnout.")
    kraje = hranice(m, ob, zaklady)
    stare += stary([x for _, x in kraje])
    vstupy = [(None, x) for x in vstupy] + kraje

    zaznamy, celkem, dlouhe = [], [set() for _ in stroj.vetve], []
    pady: dict = {}

    def zkus(puvod, x, h):
        for s in stroj.pokryto: s.clear()
        stroj.znamenka.clear()
        stroj.pulky.clear()
        stroj.preteklo.clear()
        kroku = stroj.kroky[0]
        with stroj.jen_kratke(DLOUHY): vysledek = stroj.kratce(stroj.spocti_vse, x)
        if vysledek is None:                                 # třeba rok 9999 ve výpočtu po dnech
            dlouhe.append(x)
            return
        druh, ma = vysledek
        kroku = stroj.kroky[0] - kroku
        vyslo = ma if druh == "hodnota" else None
        if vyslo != h:
            i = next(i for i in range(len(skupina)) if h is None or vyslo is None or vyslo[i] != h[i])
            raise Chyba(f"{skupina[i].jmeno}: model sestavený z kódu dává jiný výsledek než starý kód, proto nic nezapisuji.\n"
                        f"  vstup: {_vstup(m, x)}\n  starý kód: {_ukaz(h and h[i])}\n  model:     {_ukaz(vyslo and vyslo[i])}\n"
                        + ("  Přepsaný kód se nechová stejně jako původní." if prepsano else "  Je to chyba výkladu (nebo kód závisí na pořadí volání). Použij `python pv.py extrahuj` (specifikaci napíše AI)."))
        if druh == "spadne": pady.setdefault((ma[0], ma[1]), (x, h))
        kryje = frozenset((j, c) for j, s in enumerate(stroj.pokryto) for c in s)
        for j, c in kryje: celkem[j].add(c)
        zaznamy.append({"puvod": puvod, "vstup": x, "h": h, "kryje": kryje, "znamenka": frozenset(stroj.znamenka), "pulky": frozenset(stroj.pulky), "druh": druh, "kroku": kroku, "preteklo": frozenset(stroj.preteklo),
                        "kalendar": druh == "spadne" and ma[0] == KALENDAR})

    for (puvod, x), h in zip(vstupy, stare): zkus(puvod, x, h)
    # větve, které náhoda nevyvolala, se zkusí najít cíleně
    potrebne = {c.id for v in skupina for c in nalezy._potrebne_vetve(v)}
    platne = sorted((z for z in zaznamy if z["h"] is not None), key=lambda z: z["kroku"])       # krátké výpočty se hledají rychleji
    seminka, nehledane = [z["vstup"] for z in _vzorek(platne, 60)], set()
    kratky = max(KRATKY, 3 * platne[len(platne) * 9 // 10]["kroku"])        # o moc delší výpočty než obvykle se při hledání nedělají
    chybi = [(j, c) for j, vetev in enumerate(stroj.vetve) for c in (True, False) if vetev.id in potrebne and c not in celkem[j]]
    konec = stroj.kroky[0] + rozpocet
    for j, c in chybi:
        if c in celkem[j]: continue
        if stroj.kroky[0] >= konec:
            nehledane.add((stroj.vetve[j].id, c))
            continue
        with stroj.jen_potrebne(), stroj.jen_kratke(kratky): x = dohledej(stroj, j, c, ob, seminka, max(rozpocet // len(chybi), rozpocet // 20))
        if x is not None: zkus(None, x, stary([x])[0])
    # hranice, které závisí na mezivýsledku: vstup, při kterém jsou si obě strany porovnání přesně rovny
    znama = set().union(*[z["znamenka"] for z in zaznamy])
    platne = sorted((z for z in zaznamy if z["h"] is not None), key=lambda z: z["kroku"])
    konec = stroj.kroky[0] + rozpocet
    for j in range(len(stroj.vztahy)):
        if stroj.kroky[0] >= konec: break
        if not {(j, 0), (j, 1), (j, -1)} & znama: continue
        okolni = [z for z in platne if any(k == j for k, _ in z["znamenka"])]
        if not okolni: continue
        with stroj.jen_potrebne(), stroj.jen_kratke(kratky): blizke = k_rovnosti(stroj, j, ob, [z["vstup"] for z in _vzorek(okolni, 20)], max(rozpocet // len(stroj.vztahy), rozpocet // 50))
        for x, h in zip(blizke, stary(blizke)): zkus(None, x, h)

    # co pokusy nevyvolaly, zkusí najít řešič (nebo dokáže, že to nastat nemůže)
    zlomky = Vypocet(m, "zlomky", most.data)
    resic = Resic(najdi_z3(), m, zlomky, ob)
    nemozne = _resicem(resic, stroj, potrebne, zaznamy, celkem, lambda x: zkus(None, x, stary([x])[0]))

    # větve původního kódu, které v modelu nejsou vidět (třeba důvod odmítnutí)
    spusti = dosah.spust_vsechny(skupina[0].body, m, most.data, resic, ob, zaznamy, rozpocet, kratky, lambda x: zkus(None, x, stary([x])[0]))

    # přesný výpočet: co ze starého kódu způsobila jen přesnost čísel
    k_presnemu = [z for i, z in enumerate(zaznamy) if z["h"] is not None and (not pocet * 2 // 3 <= i < pocet or z["pulky"] or any(s == 0 for _, s in z["znamenka"]))]
    for z in k_presnemu:
        try: druh, h = presne.spocti_vse(z["vstup"])
        except Nejiste:
            druh, h = zlomky.spocti_vse(z["vstup"])
        z["presne"] = h if druh == "hodnota" else None
    ven = []
    for i, v in enumerate(skupina):
        moje, vetve = [], {c.id for c in nalezy._potrebne_vetve(v)}
        vetve = {j for j, c in enumerate(stroj.vetve) if c.id in vetve}     # jen ty, na kterých závisí tento výstup
        for z in zaznamy:
            y = {**z, "h": z["h"] and z["h"][i], "kryje": frozenset(k for k in z["kryje"] if k[0] in vetve), "ok": True}
            if "presne" in z:
                y["presne"] = z["presne"] and z["presne"][i]
                y["ok"] = y["presne"] == y["h"]
                v.pocet_presne += 1
                if not y["ok"]: _rozdil_presnosti(v, y)
            moje.append(y)
        zap = [(z["vstup"], j + v.prvni_rok, h) for z in moje if z["h"] is not None for j, h in enumerate(z["h"]) if h < 0]
        v.zaporny = zap[0] if zap else None
        v.nehledane, v.nemozne = nehledane, nemozne
        v.nepokryte = [(stroj.vetve[j], c) for j, s in enumerate(celkem) for c in (True, False) if c not in s]
        v.zkouseno, v.platnych, v.stroj, v.presne = len(zaznamy), sum(z["h"] is not None for z in zaznamy), stroj, presne
        v.rozpocet, v.obory, v.zadanych, v.dlouhych = rozpocet // len(skupina), ob, len(zadane), len(dlouhe)
        v.spusti, v.resic, v.zkousene_vstupy = spusti, resic, [z["vstup"] for z in zaznamy]
        v.rovnosti = {j for z in zaznamy for j, s in z["znamenka"] if s == 0}, {j for z in zaznamy for j, _ in z["znamenka"]}
        v.pulky = set().union(*[z["pulky"] for z in zaznamy])
        v.preteceni = {}                                        # místo → vstup, při kterém se číslo nevešlo a výsledek to změnilo
        for z in sorted(moje, key=lambda z: z["ok"]):
            for misto in sorted(z["preteklo"]): v.preteceni.setdefault(misto, z)
        ven.append(moje)
    return ven, pady


def _resicem(resic: Resic, stroj: Vypocet, potrebne: set, zaznamy: list[dict], celkem: list[set], zkus) -> set:
    """Pro všechno, co se zatím nevyvolalo, hledá vstup řešičem Z3. Vrátí cíle, u kterých dokázal, že žádný není."""
    platne = sorted((z for z in zaznamy if z["h"] is not None), key=lambda z: z["kroku"])
    texty = [i for i, (_, t) in enumerate(resic.model.vstupy) if t == "string"]
    znama = set().union(*[z["znamenka"] for z in zaznamy])
    podle_e: dict = {}
    for j, e in enumerate(stroj.vztahy_e): podle_e.setdefault(e, set()).add(j)
    cile = []                                 # (druh, výraz, požadovaný výsledek, vzory, je splněno?)
    for j, vetev in enumerate(stroj.vetve):
        for c in (True, False):
            if vetev.id in potrebne and c not in celkem[j]:
                cile.append(("vetev", vetev, c, [z for z in platne if (j, not c) in z["kryje"]] or platne, lambda j=j, c=c: c in celkem[j]))
    for e, js in podle_e.items():
        if any((j, 0) in znama for j in js) or not any(j in js for j, _ in znama): continue
        cile.append(("rovnost", e, None, [z for z in platne if any(j in js for j, _ in z["znamenka"])] or platne, lambda js=js: any((j, 0) in zaznamy[-1]["znamenka"] for j in js)))
    pulky = set().union(*[z["pulky"] for z in zaznamy])
    for i, e in enumerate(stroj.zaokrouhleni):
        if e.a[2] in ("kSude", "odNuly") and i not in pulky: cile.append(("pulka", e, None, platne, lambda i=i: i in zaznamy[-1]["pulky"]))
    preteklo = set().union(*[z["preteklo"] for z in zaznamy])
    for i, e in enumerate(stroj.mista):
        if e.t in V.CELE and e.op in ("+", "-", "*", "neg", "prevod") and i not in preteklo:
            cile.append(("preteceni", e, None, platne, lambda i=i: i in zaznamy[-1]["preteklo"] or zaznamy[-1]["druh"] == "spadne"))

    nemozne = set()
    for druh, e, chci, vzory, splneno in cile:
        if druh == "vetev" and splneno(): continue
        podle_textu: dict = {}
        for z in vzory: podle_textu.setdefault(tuple(z["vstup"][i] for i in texty), z)
        skupiny = [podle_textu[k] for k in sorted(podle_textu, key=lambda k: podle_textu[k]["kroku"])[:TEXTU]]
        skupiny += [z for z in vzory[:: max(1, len(vzory) // 3)] if z not in skupiny][:max(0, 3 - len(skupiny))]
        hotovo, dokazane = False, set()
        for z in skupiny:
            klic = tuple(z["vstup"][i] for i in texty)
            if klic in dokazane: continue
            for x in resic.najdi(z["vstup"], druh, e, chci):
                if x == "ne": dokazane.add(klic); break
                zkus(x)
                if splneno(): hotovo = True; break
            if hotovo: break
        mozne = {tuple(z["vstup"][i] for i in texty) for z in platne}
        if not hotovo and mozne <= dokazane: nemozne.add((druh, e.id, chci))
    return nemozne


def _vzorek(serazene: list, pocet: int) -> list:
    """Půlka ze začátku (nejkratší výpočty), půlka rovnoměrně ze zbytku."""
    zbytek = serazene[pocet // 2:]
    return serazene[:pocet // 2] + zbytek[:: max(1, len(zbytek) // (pocet // 2))][:pocet // 2]


def _rozdil_presnosti(v: Vyp, z: dict):
    h, p = z["h"], z["presne"]
    i = next((i for i, (a, b) in enumerate(zip(h, p or [])) if a != b), 0)
    v.nejvic = max(v.nejvic, abs(h[i] - p[i]) if p else Fraction(0))
    v.rozdily_presnosti.append((z["vstup"] + ([f"rok {i + v.prvni_rok}"] if v.rada else []), zapis.cislo(h[i]), zapis.cislo(p[i]) if p else "odmítne"))


def _vstup(m, x) -> str: return ", ".join(f"{n} = {t}" for (n, _), t in zip(m.vstupy, x))


def _ruzne(platne, m):
    """Několik co nejrůznějších platných vstupů, od kterých se hledají hranice."""
    texty = [i for i, (_, t) in enumerate(m.vstupy) if t in ("string", "bool")]
    ven, videne = [], set()
    for x in platne:
        k = tuple(x[i] for i in texty)
        if k not in videne: ven.append(x); videne.add(k)
        if len(ven) == 4: return ven
    return (ven + [x for x in platne if x not in ven])[:4]


def _ukaz(h):
    if h is None: return "odmítne"
    return "; ".join(zapis.cislo(x) for x in h[:6]) + (" …" if len(h) > 6 else "")


def _cesta_k(v: Vyp, e):
    """Za jakých podmínek se výpočet k místu dostane. NE = nezjištěno (místo je ve smyčce nebo ve funkci)."""
    def uvnitr(x, cesta):
        """Podmínky větví, uvnitř kterých e leží."""
        if x is e: return [cesta]
        if x.op == "kdyz":
            return uvnitr(x.a[0], cesta) + uvnitr(x.a[1], V.a_(cesta, x.a[0])) + uvnitr(x.a[2], V.a_(cesta, V.ne(x.a[0])))
        if x.op in ("a", "nebo"):                  # další část se vyhodnotí, jen když nerozhodly předchozí
            ven = []
            for y in x.a:
                ven += uvnitr(y, cesta)
                cesta = V.a_(cesta, y if x.op == "a" else V.ne(y))
            return ven
        return [c for y in V.deti(x) for c in uvnitr(y, cesta)]
    cesty = [c for d in v.model.rozsah.definice for c in uvnitr(d.vyraz, d.cesta)] + [c for u in v.model.odmitnuti for c in uvnitr(u.podm, V.ANO)]
    cesty += uvnitr(v.model.vysledek, V.ANO)
    return _spoj_cesty(cesty) if cesty else V.NE


def _spoj_cesty(cesty: list):
    """(A a B) nebo (A a ne B) → A"""
    casti = lambda c: list(c.a) if c.op == "a" else [] if c is V.ANO else [c]
    cesty = list(dict.fromkeys(cesty))
    for i, p in enumerate(cesty):
        for q in cesty[i + 1:]:
            spolecne = [x for x in casti(p) if x in casti(q)]
            zbyva = [V.a_(*[x for x in casti(c) if x not in spolecne]) for c in (p, q)]
            if V.ne(zbyva[0]) is zbyva[1] or V.ANO in zbyva: return _spoj_cesty([V.a_(*spolecne)] + [c for c in cesty if c not in (p, q)])
    return V.nebo(*cesty)


def _popis_padu(v: Vyp, pady: dict):
    for (duvod, misto), (x, _) in pady.items():
        if duvod == KALENDAR:
            v.kalendar = True
            continue
        if misto is None: veta = f"výpočet skončí chybou: {duvod}"
        else:
            e = v.stroj.mista[misto]
            z = v.zapis
            if e.op in ("/", "%"): veta = f"výpočet skončí chybou (dělení nulou), když {z.x(e.a[1])} = 0"
            elif e.op == "slovnikPrvek": veta = f"výpočet skončí chybou, když {z.x(e.a[0], 9)} nemá klíč {z.x(e.a[1])}"
            elif duvod == "přetečení": veta = f"výpočet skončí chybou (přetečení), když {zapis.nevejde(z, e)}"
            elif e.op == "prvek": veta = f"výpočet skončí chybou, když index {z.x(e.a[1])} leží mimo řadu {z.x(e.a[0], 9)}"
            else: veta = f"výpočet skončí chybou ({duvod})"
        cesta = V.NE if misto is None else _cesta_k(v, v.stroj.mista[misto])
        if cesta not in (V.ANO, V.NE): veta += f" (a zároveň {v.zapis.x(cesta, 1)})"
        if veta not in v.pady: v.pady.append(veta)
        popis = ", ".join(f"{n} = {t}" for (n, _), t in zip(v.model.vstupy, x))
        v.pady_nalez.append(f"Kód tu vstup neodmítne kontrolou, ale spadne za běhu: {veta}. Příklad: {popis}.")


def _vyber(v: Vyp, zaznamy: list[dict], pady: dict):
    """Kontrolní příklady: běžné případy, každá větev, obě strany hranic, směr zaokrouhlení, pády."""
    vybrane: list[dict] = []
    zaznamy = [z for z in zaznamy if not z["kalendar"]]          # konec kalendáře popisuje věta, příklad na něj není k ničemu
    pady = {k: p for k, p in pady.items() if k[0] != KALENDAR}

    def pridej(z):
        if z is not None and all(z["vstup"] != y["vstup"] for y in vybrane): vybrane.append(z)
    platne = [z for z in zaznamy if z["h"] is not None and z.get("presne") is not None and z["ok"]]
    texty = [i for i, (_, t) in enumerate(v.model.vstupy) if t in ("string", "bool")]
    # běžné případy: každá platná hodnota textového vstupu aspoň jednou, celkem nejmíň pět
    videne = set()
    for z in platne:
        k = {(i, z["vstup"][i]) for i in texty}
        if not k <= videne: pridej(z); videne |= k
    for z in platne:
        if len(vybrane) >= 5: break
        pridej(z)
    # větve, které ještě nikdo nevyvolal
    kryto = set().union(*[z["kryje"] for z in vybrane]) if vybrane else set()
    chybi = set().union(*[z["kryje"] for z in platne]) - kryto if platne else set()
    while chybi:
        z = max(platne, key=lambda z: len(z["kryje"] & chybi))
        if not z["kryje"] & chybi: break
        pridej(z)
        chybi -= z["kryje"]
    # hranice z obou stran
    podle: dict = {}
    for z in zaznamy:
        if z["puvod"] is not None: podle.setdefault((z["puvod"][0], z["puvod"][1].id, z["puvod"][2]), []).append(z)
    for cislo, (klic, skupina) in enumerate(podle.items()):
        nejlepsi, trojic = None, len(skupina) // 3
        for i in (3 * ((cislo + j) % trojic) for j in range(trojic)):     # pokaždé od jiného základu
            for a, b in ((skupina[i], skupina[i + 1]), (skupina[i + 1], skupina[i + 2])):
                if not a["ok"] or not b["ok"] or a["vstup"] == b["vstup"]: continue
                meni = (a["h"] is None) != (b["h"] is None)
                if klic[0] == "vetev": meni = a["h"] is not None and b["h"] is not None and a["kryje"] != b["kryje"]
                if meni and nejlepsi is None: nejlepsi = (a, b)
        if nejlepsi: pridej(nejlepsi[0]); pridej(nejlepsi[1])
    _hlidej_pravidla(v, vybrane, platne, [z for z in zaznamy if z["h"] is None and z["druh"] == "odmitnuto"])
    for x, h in pady.values(): pridej(next(z for z in zaznamy if z["vstup"] is x))
    odmitnute = [z for z in zaznamy if z["h"] is None and z["puvod"] is None]
    for i in texty:
        if v.model.vstupy[i][1] == "string":
            for z in odmitnute:
                if z["vstup"][i] in ("NEEXISTUJE",): pridej(z); break
    vybrane.sort(key=lambda z: z["h"] is None)
    # řady: vybrané roky
    if not v.rada:
        v.priklady = [(z["vstup"], None, z["h"][0] if z["h"] is not None else None) for z in vybrane]
        return
    for poradi, z in enumerate(vybrane):
        if z["h"] is None:
            v.priklady.append((z["vstup"], v.prvni_rok, None))
            continue
        n = len(z["h"])
        zlom = [i for i in range(1, n) if (z["h"][i] == 0) != (z["h"][i - 1] == 0)]
        roky = set(z.get("roky", ())) | {0, n - 1, n // 2} | ({1, 2, n // 4, 3 * n // 4, n - 2} if poradi < 3 else set()) | {i + d for i in zlom[:2] for d in (-1, 0)}
        for i in sorted(r for r in roky if 0 <= r < n): v.priklady.append((z["vstup"], i + v.prvni_rok, z["h"][i]))
        if poradi == 0: v.priklady.append((z["vstup"], n + v.prvni_rok, None))


def _hlidej_pravidla(v: Vyp, vybrane: list[dict], platne: list[dict], odmitnute: list[dict]):
    """Doplní příklady tak, aby poznaly chybu v každém pravidle, které výsledek ovlivňuje.

    Do modelu se dá postupně jedna chyba (jiná hranice, jiné číslo, jiný směr
    zaokrouhlení, vynechaná větev). Když si jí žádný vybraný příklad nevšimne,
    najde se mezi vyzkoušenými vstupy takový, který si jí všimne.
    """
    m = v.stroj.pro(v.model.poradi)
    opacne = {"<": "<=", "<=": "<", ">": ">=", ">=": ">", "==": "!=", "!=": "=="}
    vse = sorted(platne + odmitnute, key=lambda z: z["kroku"])      # jednoduché příklady napřed

    konec, zbyva = m.kroky[0] + v.rozpocet, 12_000

    def bez_chyby(z):
        nonlocal zbyva
        if "bez" not in z:
            zbyva -= 2
            z["bez"] = m.uzita(z["vstup"])
        return z["bez"]
    chyby = []                                   # (nastav, vrat, které záznamy může změnit, kolik jich zkusit)
    def pridej_chybu(seznam, i, jinak, muze, kolik):
        puvodni = seznam[i]
        def nastav(): seznam[i] = jinak
        def vrat(): seznam[i] = puvodni
        chyby.append((nastav, vrat, muze, kolik))
    for i, op in enumerate(m.vztahy):
        if op in ("==", "!="): pridej_chybu(m.vztahy, i, opacne[op], lambda z, i=i: any(j == i for j, _ in z["znamenka"]), 40)
        else: pridej_chybu(m.vztahy, i, opacne[op], lambda z, i=i: (i, 0) in z["znamenka"], 80)
    for i, e in enumerate(m.zaokrouhleni):
        for jiny in ("odNuly", "kSude", "dolu", "nahoru"):
            if jiny == m.rezimy[i]: continue
            if {jiny, m.rezimy[i]} == {"odNuly", "kSude"}: pridej_chybu(m.rezimy, i, jiny, lambda z, i=i: i in z["pulky"], 60)       # liší se jen u 2,5
            else: pridej_chybu(m.rezimy, i, jiny, lambda z, i=i: i in bez_chyby(z)[1]["Z"], 120)
    for i, h in enumerate(m.cisla): pridej_chybu(m.cisla, i, h * type(h)("1.01") if h else type(h)(1), lambda z, i=i: i in bez_chyby(z)[1]["K"], 60)
    for i, h in enumerate(m.cela): pridej_chybu(m.cela, i, h + 1, lambda z, i=i: i in bez_chyby(z)[1]["C"], 60)
    for i in range(len(m.vetve)):
        for c in (True, False):
            def nastav(i=i, c=c): m.vynucene[i] = c
            def vrat(i=i): m.vynucene.pop(i, None)
            chyby.append((nastav, vrat, lambda z, i=i, c=c: (i, not c) in z["kryje"], 60))

    with m.jen_potrebne():
        for nastav, vrat, muze, kolik in chyby:
            if zbyva <= 0 or m.kroky[0] >= konec: break
            uchazeci = [z for z in vybrane if muze(z)]
            for z in vse:
                if len(uchazeci) >= kolik + len(vybrane) or zbyva <= 0 or m.kroky[0] >= konec: break
                if muze(z): uchazeci.append(z)
            zaklady = [bez_chyby(z)[0] for z in uchazeci]
            nastav()
            nalez = None
            try:
                for z, zaklad in zip(uchazeci, zaklady):
                    zbyva -= 1
                    try: ma = m.spocti(z["vstup"])
                    except TypeError: ma = "pad", None                          # bez pravidla se počítá s hodnotou, která chybí
                    if ma[0] == zaklad[0] and (ma[0] != "hodnota" or ma[1] == zaklad[1]): continue
                    nalez = z
                    if v.rada and ma[0] == zaklad[0] == "hodnota":      # u řady je důležité, který rok se liší
                        i = next((i for i, (a, b) in enumerate(zip(ma[1], zaklad[1])) if a != b), None)
                        if i is not None: z.setdefault("roky", set()).add(i)
                    break
            finally: vrat()
            if nalez is not None and all(nalez["vstup"] != y["vstup"] for y in vybrane): vybrane.append(nalez)


def _soubory_v_kodu(strom: dict, zdroj: str) -> list[str]:
    """Jména datových souborů napsaná v kódu třídy, která data načítá (jen nápověda pro člověka)."""
    trida, ven = "M:" + zdroj.rsplit(".", 1)[0] + ".", []
    for k in sorted(strom["metody"]):
        if not k.startswith(trida) or "." in k[len(trida):].split("(")[0]: continue
        fronta = [strom["metody"][k]["telo"]]
        while fronta:
            u = fronta.pop(0)
            if isinstance(u, list): fronta += u
            elif isinstance(u, dict):
                if u.get("k") == "Konst" and isinstance(u.get("v"), str) and re.fullmatch(r"[^\n;|`]*\.(csv|txt|xml|json|dat|tab|xlsx?)", u["v"], re.I): ven.append(u["v"])
                fronta += [x for x in u.values() if isinstance(x, (dict, list))]
    return list(dict.fromkeys(ven))


def _ukazka_souboru(cesta: Path) -> list[str]:
    try: radky = cesta.read_bytes().decode("utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError): return []
    if len(radky) > 40: radky = radky[:40] + [f"… a dalších {len(radky) - 40} řádků"]
    return ["Stav v době extrakce (závazný je soubor):", "", "```", *radky, "```", ""]


def _den_slovy(n: int) -> str:
    d = datetime.date.fromordinal(n)
    return f"{d.day}. {d.month}. {d.year}"


def _ukazka_dat(z: dict, jmeno: str, model, most, zaznamy_klicu, slozka: Path) -> list[str]:
    """Stav dat v době extrakce: malé tabulky celé, řady zkráceně."""
    def bunka(h):
        if isinstance(h, dict) and "s" in h and str(slozka) in h["s"]: return "(složka s daty)" + h["s"].replace(str(slozka), "")
        if isinstance(h, dict) and "d" in h: return _den_slovy(int(h["d"]))
        if isinstance(h, dict) and "zaznam" in h: return "; ".join(bunka(x) for x in h["zaznam"].values())
        if isinstance(h, dict): return h.get("s") or (zapis.cislo(Fraction(h["f"])) if "f" in h else "…")
        return "…" if isinstance(h, list) else zapis.cislo(Fraction(h)) if h is not None and not isinstance(h, bool) else str(h)
    if not z["parametry"]:
        try: h = most.data(jmeno, ())
        except DataChyba: return []
        if isinstance(h, dict) and "slovnik" in h: polozky = [((k,), x) for k, x in h["slovnik"]]
        elif isinstance(h, list):
            if h and isinstance(h[0], dict) and "zaznam" in h[0]: polozky = [((str(i),), x) for i, x in enumerate(h)]
            else:
                return [f"Řada, {len(h)} hodnot (index 0 … {len(h) - 1}). Pro orientaci stav v době extrakce: "
                        + "; ".join(f"[{i}] = {bunka(h[i])}" for i in sorted({0, len(h) // 2, len(h) - 1}) if h) + ".", ""]
        else: return [f"Hodnota v době extrakce: {bunka(h)}.", ""]
        hlava = ["klíč" if isinstance(h, dict) else "index"]
    else:
        polozky = [(k, most.data(jmeno, k)) for k in zaznamy_klicu]
        hlava = list(z["parametry"])
    if not polozky: return []
    while isinstance(polozky[0][1], dict) and "slovnik" in polozky[0][1]:      # slovník ve slovníku
        polozky = [((*k, k2), x) for k, h in polozky for k2, x in h["slovnik"]]
        hlava.append("klíč" if len(hlava) == 0 else f"klíč {len(hlava) + 1}")
    prvni = polozky[0][1]
    if isinstance(prvni, dict) and "zaznam" in prvni:
        pole = [k for k in prvni["zaznam"]]
        radky = [[bunka(x) if isinstance(x, dict) else str(x) for x in k] + [bunka(h["zaznam"][p]) for p in pole] for k, h in polozky]
        hlava += pole
    else:
        radky = [[bunka(x) if isinstance(x, dict) else str(x) for x in k] + [bunka(h)] for k, h in polozky]
        hlava += ["hodnota"]
    ven = ["Stav v době extrakce (závazný je zdroj dat, ne tato tabulka):", "", "| " + " | ".join(hlava) + " |", "|---" * len(hlava) + "|"]
    ven += ["| " + " | ".join(r) + " |" for r in radky[:40]]
    if len(radky) > 40: ven += ["", f"… a dalších {len(radky) - 40} řádků."]
    return ven + [""]


class Vysledek:
    """Hotový rozbor. Text se z něj dá napsat opakovaně, pokaždé s jinými popisy."""
    def __init__(self, vypocty, nal, jmeno, zdroje, prepis_ai=(), pokryti=None):
        self._nezmereno = [dict(NEZMERENO)]
        self.pokryti = pokryti                    # (počet větví starého kódu, nespuštěné, všechny), None = nešlo změřit
        self.opatrne = False                      # vypsat i meze, které jsou skoro vždycky zbytečné
        self.cteni = {}                           # výpočet → (ověřeno vstupů, ověřeno příkladů) nebo věta, kterou čtečka přečíst neumí
        self.vypocty, self.nalezy, self.jmeno, self.zdroje, self.prepis_ai = vypocty, nal, jmeno, zdroje, list(prepis_ai)
        self.spec = self._spec({})

    @property
    def nespustene(self) -> list[dict]:
        """Větve starého kódu, které se při zkoušení nespustily (s důvodem, když je jisté, že nastat nemůžou)."""
        return self._nezmereno if self.pokryti is None else self.pokryti[1]

    def _spec(self, popis):
        autor = ", ".join(z for z in self.zdroje if "Adapter" not in z) or self.zdroje[0]
        return zapis.Specifikace(self.vypocty, popis, autor, {"cislo": self.jmeno[:2], "jmeno": self.jmeno, "prepis": bool(self.prepis_ai)}, self.opatrne)

    def specifikace(self, popis: dict | None = None) -> str: return self._spec(popis or {}).text()
    def poznamky(self, popis: dict | None = None) -> str: return _poznamky(self.vypocty, self.nalezy, popis or {}, self.jmeno, self.zdroje, self.prepis_ai, self.pokryti, self.cteni)
    def znacky(self) -> list[str]: return _znacky(self.spec)
    def vstupy(self) -> list[str]: return list(self.spec.sloupce)


def rozeber(koren: Path, dotnet: str, adapter: Path, trida: str, data: Path, jmeno: str, zadani: list[str],
            build: Path | None = None, hotove: bool = False, prepisy: dict[str, str] | None = None, kultura: str = preklad.KULTURA, vlastni=None) -> Vysledek:
    """Rozbor, výklad a porovnání se starým kódem. Při jakékoli nejistotě vyhodí Chyba.

    `prepisy`: soubory starého kódu, ve kterých AI zapsala nesrozumitelné místo jinak. Čte se
    z nich jen model; porovnává se vždycky s původním kódem.
    `vlastni`: vstupy, které se mají zkusit navíc (doplneni.nacti_vstupy).
    """
    vypocty = rozloz(zadani)
    dll, adapter_dll = preklad.knihovny(koren, adapter) if hotove else preklad.sestav(koren, dotnet, adapter)
    build = build or koren / "build"
    build.mkdir(parents=True, exist_ok=True)
    zadani_rozboru = preklad.zadani(koren, dotnet, adapter, build, jmeno, prepisy)
    strom = preklad.strom(dotnet, dll, zadani_rozboru, build / f"rozbor-{jmeno}.json")
    prepsane = {rel: f"extrakce/{jmeno}-prepis/{rel}" for rel in prepisy or {}}       # řádky pak platí pro přepsaný soubor
    for m in (*strom["metody"].values(), *strom["chyby"], *strom["pridane"]): m["soubor"] = prepsane.get(m["soubor"], m["soubor"])
    _over_prepis(strom, set(prepsane.values()))

    # metody, které volal původní kód a přepsaný už ne: jejich větve se musí spustit taky
    jen_puvodni = set()
    if prepisy:
        puvodni = preklad.strom(dotnet, dll, preklad.zadani(koren, dotnet, adapter, build, jmeno + "-puvodni"), build / f"rozbor-{jmeno}-puvodni.json")
        hlavicky = lambda s: {k for k, d in s["metody"].items() if d["typ"] == trida and d["jmeno"] in {v.metoda for v in vypocty}}
        if hlavicky(strom) != hlavicky(puvodni): raise Nerozumi("Přepis změnil jména nebo parametry veřejných metod adaptéru; ty musí zůstat.")
        jen_puvodni = _volane(puvodni, trida, vypocty) - _volane(strom, trida, vypocty)
    most = _spust_stary_kod(dotnet, dll, adapter_dll, trida, data, kultura)
    try:
        skupiny, pouzite = _vyloz(vypocty, strom, trida, most.trida)
        _do_puvodnich(vypocty, {b: prepis.puvodni_mista(koren, a, prepisy[a]) for a, b in prepsane.items()}, {b: a for a, b in prepsane.items()})
        for c in strom["chyby"]:
            if c["soubor"] in {strom["metody"][k]["soubor"] for k in pouzite}:
                raise Chyba(f"{c['soubor']}:{c['radek']}: rozbor kódu narazil na chybu překladu: {c['zprava']}\n  Model by nemusel být spolehlivý, proto nic nezapisuji.")
        souhrny = []
        for skupina in skupiny:
            zaznamy, pady = _porovnej(skupina, most, data, ROZPOCET // len(skupiny), bool(prepisy), vlastni)
            souhrny += [(z, pady) for z in zaznamy]
        _jina_kultura(vypocty, souhrny, kultura, lambda k: Most(dotnet, dll, adapter_dll, trida, data, k))
        pokryti = _pokryti_kodu(vypocty, souhrny, preklad.s_pocitadlem(dotnet, dll, zadani_rozboru, adapter_dll, build / f"pokryti-{jmeno}"),
                                lambda d: Most(dotnet, dll, d, trida, data, kultura), pouzite | jen_puvodni)
        if pokryti:
            dosah.over_vyklad(vypocty, pokryti[2], pokryti[1])
            dosah.doloz_nedosazitelne(vypocty, pokryti[1], most)
        zpet = {b: a for a, b in prepsane.items()}
        zdroje_kodu = sorted({zpet.get(s, s) for k in pouzite if (s := strom["metody"][k]["soubor"])}, key=lambda s: ("Adapter" in s, s))
        for v in vypocty:
            klice = _klice_dat(v, most)
            for jm, z in v.model.zdroje.items():
                most.zdroje = v.model.zdroje
                z["ze"] = _soubory_v_kodu(strom, jm)
                z["ukazka"] = _ukazka_dat(z, jm, v.model, most, klice.get(jm, []), data)
            v.soubory = {}
            for e in _projdi_vse(v.model):
                if e.op == "soubor" and e.a[0].op == "fce" and V.je_konst(e.a[0].a[-1]): v.soubory[e.a[0].a[-1].a[0]] = _ukazka_souboru(data / e.a[0].a[-1].a[0])
        vysledek = Vysledek(vypocty, [], jmeno, zdroje_kodu, prepis.rozdil(koren, adapter, prepisy) if prepisy else [], pokryti)
        for v, (zaznamy, pady) in zip(vypocty, souhrny):
            most.zdroje = v.model.zdroje
            _popis_padu(v, pady)
            _vyber(v, zaznamy, pady)
            v.vlastnosti = nalezy.vlastnosti(v)
            delky = sorted({len(z["h"]) for z in zaznamy if z["h"] is not None}) if v.rada else []
            v.delka_slovy = f"{delky[0]} až {delky[-1]} hodnot podle vstupů" if len(delky) > 1 else f"{delky[0]} hodnot" if delky else ""
            if v.rada: v.delka_slovy = _delka(v) or v.delka_slovy
        vysledek.nalezy = nalezy.najdi(vypocty, strom, pouzite, pokryti)
        try: vysledek.cteni = _precti(vysledek, souhrny, most, data)
        except JinyText:
            vysledek.opatrne = True
            vysledek.cteni = _precti(vysledek, souhrny, most, data)
        return vysledek
    finally:
        most.zavri()


def _vyloz(vypocty: list[Vyp], strom: dict, trida: str, za_behu=None) -> tuple[list[list[Vyp]], set[str]]:
    """Doplní výpočtům modely. Různé výstupy téhož výpočtu tvoří skupinu se společným modelem."""
    pouzite: set[str] = set()

    def zkus(skupina):
        vykladac = Vykladac(strom, za_behu)
        try: modely = vykladac.vyloz_spolecne(trida, [v.metoda for v in skupina])
        except (KeyError, IndexError, AttributeError, TypeError, ValueError, NotImplementedError, RecursionError) as e:
            raise Nepodporovano(f"zápis, na kterém výklad ztroskotal ({type(e).__name__})", *vykladac.misto) from e
        for v, m in zip(skupina, modely): v.model, v.rada, v.body, v.vylozene = m, je_rada(m.typ_vysledku), vykladac.body, vykladac.pouzite
        pouzite.update(vykladac.pouzite)
        hlidat = any(u.get("hlidat") and (u.get("t") or u.get("tl")) in V.CELE for u, _ in nalezy._radky(strom, vykladac.pouzite))
        for m in modely: m.hlidat = hlidat
    try:
        zkus(vypocty)
        return [vypocty], pouzite
    except (NemajiSpolecne, Nepodporovano): pass
    for v in vypocty:
        try: zkus([v])
        except Nepodporovano as e:
            raise Nerozumi(f"{v.jmeno}: {e}.") from None
    return [[v] for v in vypocty], pouzite


def _do_puvodnich(vypocty: list[Vyp], preved: dict, puvodni: dict):
    """Větve z přepsaných souborů převede na místa v původním kódu, kde se měří, co se spustilo."""
    for body, v in {id(v.body): (v.body, v) for v in vypocty}.values():
        z_prepisu = set()
        for misto in [m for m in body if m[0] in preved]:
            cile, poz = body.pop(misto), preved[misto[0]](misto[1])
            if poz is None: continue
            nove = puvodni[misto[0]], poz, misto[2]
            body[nove] = cile
            z_prepisu.add(nove)
        for w in vypocty:
            if w.body is body: w.z_prepisu = z_prepisu


def _over_prepis(strom: dict, prepsane: set[str]):
    """Přepis od AI se musí dát přeložit a nesmí přidat číslo ani text, který v původním souboru není."""
    for c in strom["chyby"]:
        if c["soubor"] in prepsane: raise Nerozumi(f"{c['soubor']}:{c['radek']}: přepsaný kód nejde přeložit: {c['zprava']}")
    if strom["pridane"]:
        raise Nerozumi("Přepis smí kód jen zapsat jinak. Tyhle hodnoty ale v původním souboru nejsou: "
                       + ", ".join(f"{p['hodnota']} ({p['soubor']}:{p['radek']})" for p in strom["pridane"][:5]))


def _spust_stary_kod(dotnet, dll, adapter_dll, trida, data, kultura) -> Most:
    most = Most(dotnet, dll, adapter_dll, trida, data, kultura)
    try: most.over()
    except Chyba as e:
        most.zavri()
        jina = "" if kultura else "cs-CZ"
        zkouska = Most(dotnet, dll, adapter_dll, trida, data, jina)
        try: zkouska.over()
        except Chyba: raise e from None
        finally: zkouska.zavri()
        raise Chyba(f"{e}\n  S kulturou „{preklad.nazev_kultury(jina)}“ se starý kód spustí. Jakou má produkční server? Zadej ji přepínačem --kultura "
                    f"(cs-CZ má desetinnou čárku, en-US tečku{', neutrální se zapíše jako --kultura neutralni' if not jina else ''}).") from None
    return most


def _precti(vysledek, souhrny: list, most: Most, data: Path) -> dict:
    """Přečte hotový text samostatnou čtečkou (cteni.py) a spočítá z něj tytéž vstupy. Rozdíl = text neříká, co dělá kód."""
    vypocty, zdroje, kratka = vysledek.vypocty, {}, {}
    for v in vypocty:
        for jm, z in v.model.zdroje.items(): kratka.setdefault(z["kratke"], set()).add((jm, v))
    for kratke, plna in kratka.items():
        if len({jm for jm, _ in plna}) > 1: return {v.jmeno: f"dva zdroje dat se v textu jmenují stejně: {kratke}" for v in vypocty}
        jm, v = min(plna, key=lambda p: p[0])

        def vezmi(*arg, jm=jm, v=v):
            try: return v.presne._jmenny["data"](jm, *arg)
            except DataChyba: raise cteni.Odmitnout("data") from None
        zdroje[kratke] = vezmi
    soubor = vypocty[0].presne._jmenny["soubor"]
    text = cteni.Text(vysledek.specifikace(), zdroje, lambda jm: soubor(str(data / jm)))
    ven = {}

    def shoda(ma, mam): return ma is None and mam is None or ma is not None and mam is not None and len(ma) == len(mam) \
        and all(abs(Fraction(a) - b) <= Fraction(1, 10 ** 15) * (1 + abs(b)) for a, b in zip(ma, mam))

    for v, (zaznamy, _) in zip(vypocty, souhrny):
        most.zdroje = v.model.zdroje
        if not text.cte(v.jmeno):
            ven[v.jmeno] = "nečitelná věta: „" + "; ".join(text.neprectene)[:200] + "“" if text.neprectene else "nenašla výsledek"
            continue

        def spocti(x, rok=None):
            vstup = {n: h if t == "string" else h == "true" if t == "bool" else int(h) if t in V.CELE else cteni.cislo(h.replace(".", ",")) for (n, t), h in zip(v.model.vstupy, x)}
            try: h = text.spocti(v.jmeno, vstup, rok, v.prvni_rok)
            except cteni.Odmitnout: return None
            return h if isinstance(h, list) else [h]
        try:
            text.kroku, priklady = 0, 0
            for (x, rok, h), bunky in zip(v.priklady, text.priklady[v.jmeno]):
                if len(bunky) != len(x) + 1 + v.rada or (bunky[-1] == "ODMÍTNOUT") != (h is None): raise Chyba(f"{v.jmeno}: tabulka příkladů neodpovídá spočteným hodnotám.")
                vyslo = spocti(x, rok)
                if not shoda(vyslo, None if h is None else [h]) or h is not None and Fraction(cteni.cislo(bunky[-1])) != h: raise _jiny_text(v, x, rok, vyslo, h)
                priklady += 1
            text.kroku = text.prace = kolik = 0
            for z in _k_precteni([z for z in zaznamy if z["h"] is None or "presne" in z]):
                if text.prace > PRACE_CTENI: break
                ma = None if z["h"] is None else z["presne"]
                vyslo = spocti(z["vstup"])
                if z["kalendar"]: continue
                if not shoda(vyslo, ma): raise _jiny_text(v, z["vstup"], None, vyslo, ma)
                kolik += 1
            ven[v.jmeno] = kolik, priklady
        except cteni.Neprectu as e: ven[v.jmeno] = f"nečitelná věta: „{str(e)[:200]}“"
    return ven


def _k_precteni(zaznamy: list) -> list:
    """Nejdřív vstupy, na kterých se pozná každá větev, hranice a přesná půlka, pak rovnoměrný vzorek ze zbytku."""
    videno, vybrane = set(), []
    for z in zaznamy:
        znaky = z["kryje"] | {("pulka", i) for i in z["pulky"]} | {("vztah", *k) for k in z["znamenka"]}
        if znaky - videno: vybrane.append(z)
        videno |= znaky
    uz = {id(z) for z in vybrane}
    zbytek = [z for z in zaznamy if id(z) not in uz]
    return vybrane + [z for i in range(7) for z in zbytek[i::7]]


class JinyText(Chyba):
    """Český text říká něco jiného, než počítá kód."""


def _jiny_text(v: Vyp, x, rok, vyslo, ma) -> JinyText:
    def ukaz(h): return "odmítne" if h is None else _ukaz([Fraction(y) for y in (h if isinstance(h, list) else [h])])
    return JinyText(f"{v.jmeno}: český text specifikace říká něco jiného, než počítá kód; nic nezapisuji.\n  vstup: {_vstup(v.model, x)}{f', rok {rok}' if rok is not None else ''}\n"
                 f"  podle textu: {ukaz(vyslo)}\n  podle kódu:  {ukaz(ma)}\n  Je to chyba nástroje. Použij `python pv.py extrahuj` (specifikaci napíše AI).")


def _volane(strom: dict, trida: str, vypocty: list[Vyp]) -> set[str]:
    """Všechny metody, které výpočty (i přes jiné metody) volají."""
    w = Vykladac(strom)
    return {m for k, d in strom["metody"].items() if d["typ"] == trida and d["jmeno"] in {v.metoda for v in vypocty} for m in (k, *w._dosazitelne(k))}


def _pokryti_kodu(vypocty: list[Vyp], souhrny: list, knihovna, spust, metody: set):
    """Zopakuje všechny vyzkoušené vstupy na starém kódu s počítadlem. Vrátí (počet větví, nespuštěné větve, všechny větve)."""
    if knihovna is None: return None
    adapter_dll, body = knihovna
    body = [b for b in body if b["metoda"] in metody]
    most = spust(adapter_dll)
    try:
        for v, (zaznamy, _) in zip(vypocty, souhrny):
            if [_ma_byt(h) for h in most.volej(v.metoda, [z["vstup"] for z in zaznamy])] != [z["h"] for z in zaznamy]: return None
        zasahy = most.pokryti()
    except Chyba: return None
    finally: most.zavri()
    return len(body), [b for b in body if zasahy[str(b["projekt"])][b["cislo"]] == "0"], body


def _jina_kultura(vypocty: list[Vyp], souhrny: list, kultura: str, spust):
    """Tytéž vstupy ještě jednou s jinou kulturou. Když vyjde něco jiného, výsledek závisí na nastavení serveru."""
    jina = "" if kultura else "cs-CZ"
    most = spust(jina)
    try:
        most.over()
        for v, (zaznamy, _) in zip(vypocty, souhrny):
            ted = [_ma_byt(h) for h in most.volej(v.metoda, [z["vstup"] for z in zaznamy])]
            v.kultura = kultura, jina, next(((z["vstup"], z["h"], h) for z, h in zip(zaznamy, ted) if z["h"] != h), None), None
    except Chyba as e:
        for v in vypocty: v.kultura = kultura, jina, None, str(e).splitlines()[-1].strip()
    finally: most.zavri()


def _delka(v: Vyp) -> str:
    """Délka řady jako vzorec, když ji jde z modelu vyčíst."""
    e = v.model.vysledek
    d = Vykladac({"typy": {}, "metody": {}})._delka(e)
    if d.op == "delka": return ""
    t = v.zapis.x(d.a[1] if d.op == "mez" else d)
    return f"řada má {t} hodnot" if t.isdigit() else f"počet hodnot je {t}"


def _klice_dat(v: Vyp, most: Most) -> dict:
    """Pro každý zdroj s parametry klíče, pro které má data."""
    ven: dict = {}
    for (jm, arg), o in most._pamet.items():
        if arg and jm in v.model.zdroje and "h" in o: ven.setdefault(jm, []).append(arg)
    def poradi(k): return tuple((0, int(x), "") if re.fullmatch(r"-?\d+", x) else (1, 0, x) for x in k)
    return {jm: sorted(k, key=poradi) for jm, k in ven.items()}


def _znacky(spec) -> list[str]:
    ven = []
    for v in spec.vypocty:
        ven += [f.jmeno for f in v.zapis.volane] + list(v.zapis.jmena.podle.values()) + [z["kratke"] for z in v.model.zdroje.values()] + list(v.model.tabulky.values())
    return list(dict.fromkeys(ven))


def _poznamky(vypocty, nal, popis, jmeno, zdroje, prepis_ai=(), pokryti=None, precteno=None) -> str:
    komentare = popis.get("podezrele") or {}
    t = [f"# {jmeno[:2]} – poznámky ke strojové extrakci", "", f"Zdroj: {', '.join(zdroje)}", "",
         "Vzorce, rozsahy a příklady sestavil stroj, ne AI. Text označený „AI:“ je komentář, který na výpočet nemá vliv.", "",
         "## Jak se model porovnal se starým kódem", ""]
    for v in vypocty:
        t.append(f"- `{v.jmeno}`: {v.zkouseno} vstupů ({v.platnych} platných{f', z toho {v.zadanych} zadaných ručně' if v.zadanych else ''}), 0 rozdílů při stejné přesnosti čísel; "
                 f"přesným výpočtem {v.pocet_presne} platných vstupů, rozdílů {len(v.rozdily_presnosti)}.")
        if v.dlouhych: t.append(f"  {v.dlouhych} dalších vstupů se neporovnalo: jejich výpočet má přes {DLOUHY} kroků (nejspíš nesmyslný rok nebo doba).")
    for s in dict.fromkeys(v.stroj for v in vypocty):
        v = next(v for v in vypocty if v.stroj is s)
        rovne, vsechny = map(len, v.rovnosti)
        nejde = sum(("rovnost", s.vztahy_e[j].id, None) in v.nemozne for j in v.rovnosti[1] - v.rovnosti[0])
        t.append(f"- Hranice: v kódu se porovnávají dvě čísla na {vsechny} místech; " + ("všude se vyzkoušela i přesná rovnost." if rovne == vsechny else
                 f"na {rovne} se vyzkoušela i přesná rovnost" + (f", na {nejde} řešič dokázal, že nastat nemůže" if nejde else "")
                 + (", na ostatních jen nejbližší hodnoty, které se našly." if rovne + nejde < vsechny else ".")))
        pul = {e: i for i, e in enumerate(s.zaokrouhleni) if e.a[2] in ("kSude", "odNuly")}
        bez = [(kde, ("pulka", e.id, None) in v.nemozne) for w in vypocty if w.stroj is s for kde, e, _, _ in zapis._zaokrouhleni(w) if e in pul and pul[e] not in v.pulky]
        nikdy, bez = [k for k, nejde in bez if nejde], [k for k, nejde in bez if not nejde]
        if nikdy: t.append(f"- Hodnota přesně v půli (2,5) u {', '.join(f'`{k}`' for k in dict.fromkeys(nikdy))} nastat nemůže (dokázal řešič), takže na směru zaokrouhlení poloviny tam nezáleží.")
        if bez: t.append(f"- Hodnota přesně v půli (2,5) při zkoušení nenastala u {', '.join(f'`{k}`' for k in dict.fromkeys(bez))}; "
                         "jestli se polovina zaokrouhluje nahoru, nebo k sudé, je tam jen přečtené z kódu.")
    t = [x for i, x in enumerate(t) if not x or x not in t[:i]]
    if pokryti is None: t.append("- Kolik větví původního kódu se při zkoušení spustilo, se tady nepodařilo změřit.")
    else:
        celkem, nespustene, _ = pokryti
        t.append(f"- Původní kód (měřeno přímo v něm, ne v modelu): z {celkem} větví použitých metod se spustilo {celkem - len(nespustene)}"
                 + (". Nespustily se:" if nespustene else "."))
        t += [f"  - {b['soubor']}, řádek {b['radek']}: {b['popis']}" + (f" – {b['duvod']}" if b.get("duvod") else f" – **nespustila se, potvrdil člověk:** {b['clovek']}" if b.get("clovek") else "")
              for b in nespustene]
    for jm, c in (precteno or {}).items():
        t.append(f"- `{jm}`: český text specifikace zpátky přečetla samostatná čtečka a spočítala z něj {c[0]} vstupů a {c[1]} příkladů z tabulky; všude vyšlo totéž." if isinstance(c, tuple)
                 else f"- `{jm}`: český text se strojem zpátky ověřit nepodařilo ({c}); přečti ho pozorněji.")
    t += ["", "Je to měření, ne důkaz.", ""]
    if prepis_ai:
        t += ["## Co ze starého kódu přepsala AI", "", "Těmto místům stroj nerozuměl, proto je AI zapsala jednodušeji (`extrakce/" + jmeno + "-prepis/`). "
              "Model se porovnával s původním kódem, ne s přepisem.", "", "```diff", *prepis_ai, "```", ""]
    t += ["## Podezřelá místa", ""]
    for i, n in enumerate(nal, 1):
        t.append(f"{i}. " + (f"**{n['kde']}** – " if n["kde"] else "") + n["text"])
        if komentare.get(str(i)): t.append(f"   - AI: {komentare[str(i)].strip()}")
    if not nal: t.append("Stroj žádné nenašel.")
    dalsi = popis.get("dalsi") or []
    if dalsi: t += ["", "### Další místa, kterých si všimla AI", ""] + [f"- AI: {d.strip()}" for d in dalsi]
    t += ["", "## Co stroj nehodnotí", "", "- Jestli je výpočet věcně správně. To pozná jen člověk, který ví, co měl kód dělat.",
          "- Komentáře v kódu; jestli komentář říká něco jiného než kód, stroj nepozná."]
    return "\n".join(t) + "\n"
