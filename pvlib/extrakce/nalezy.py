"""Podezřelá místa, která stroj pozná z kódu sám. Popisuje, nerozhoduje."""
from __future__ import annotations

from . import vyrazy as V
from .preklad import nazev_kultury
from .vyrazy import CELE
from .vzorky import _projdi_vse, atomy, linearni_atom
from .zapis import REZIM, _zaokrouhleni, cislo, mist_slovy, nevejde


DULEZITOST = ["kultura", "preteceni", "nevyzkousene", "mrtva-vetev", "dira", "chybi-vetev", "zaporny", "pad", "nahradni-data", "ruzna-doba", "hranice", "presnost", "double", "ruzna-zaokrouhleni", "bankerske", "text-kultura", "vycet-cislo",
              "mezivysledek", "celociselne", "useknuti", "nepouzity", "bez-kontroly"]


def _radky(strom, pouzite):
    """Všechny uzly metod, kterými výpočet prochází, spolu s metodou."""
    for klic in sorted(pouzite):
        m = strom["metody"][klic]
        fronta = [m["telo"]]
        while fronta:
            u = fronta.pop(0)
            if isinstance(u, list): fronta += u
            elif isinstance(u, dict):
                if "k" in u: yield u, m
                fronta += [x for x in u.values() if isinstance(x, (dict, list))]


def _ukaz(h) -> str:
    if h is None: return "odmítnutí"
    return "; ".join(cislo(x) for x in h[:3]) + (" …" if len(h) > 3 else "")


def najdi(vypocty, strom, pouzite: set, pokryti=None) -> list[dict]:
    ven: list[dict] = []

    def pridej(druh, kde, text):
        if not any(n["druh"] == druh and n["text"] == text and n["kde"] == kde for n in ven):
            ven.append({"druh": druh, "kde": kde, "text": text})

    for u, m in _radky(strom, pouzite):
        if u.get("k") == "TextNaVycet":
            pridej("vycet-cislo", f"{m['soubor']}:{u.get('r')}", f"`Enum.{'TryParse' if u['zkus'] else 'Parse'}` přijme kromě názvů ({', '.join(h['n'] for h in u['hodnoty'][:6])}) i číslo, třeba „{u['hodnoty'][0]['h']}“. Specifikace počítá jen s názvy.")
    vse = [(v, e) for v in vypocty for e in _projdi_vse(v.model)]
    for v in vypocty: v.potrebne = _potrebne_vetve(v)
    # 0. nastavení počítače
    for v in vypocty:
        ted, jina, rozdil, nejde = v.kultura
        a, b = nazev_kultury(ted), nazev_kultury(jina)
        if rozdil:
            x, h1, h2 = rozdil
            pridej("kultura", v.jmeno, f"Výsledek závisí na jazykovém nastavení počítače. Pro {', '.join(f'{n} = {t}' for (n, _), t in zip(v.model.vstupy, x))} "
                   f"vyjde s kulturou {a} {_ukaz(h1)}, s kulturou {b} {_ukaz(h2)}. Specifikace platí pro {a}; ověř, jakou má produkční server. "
                   "Nejčastější příčina: kód čte čísla z textu bez určení kultury, takže „1,25“ je jednou 1,25 a jindy 125.")
        elif nejde: pridej("kultura", "", f"Starý kód se spustí jen s některým jazykovým nastavením počítače: s kulturou {b} skončí chybou ({nejde}). "
                           f"Specifikace platí pro kulturu {a}; ověř, jakou má produkční server.")
    for v in vypocty:
        for misto, z in sorted(v.preteceni.items()):
            pridej("preteceni", "", f"Celé číslo přeteče: {nevejde(v.zapis, v.stroj.mista[misto])}. Starý kód to nepozná a počítá dál s nesmyslnou hodnotou"
                   + ("" if z["ok"] else ", takže se jeho výsledek od téhle specifikace liší") + f". Příklad: {', '.join(f'{n} = {t}' for (n, _), t in zip(v.model.vstupy, z['vstup']))}.")
    for u, m in _radky(strom, pouzite):
        if u["k"] == "Volani" and u["typ"] == "string" and u["n"] in ("StartsWith", "EndsWith", "Compare", "CompareTo", "IndexOf") and u["o"] is not None \
                and u["arg"] and u["arg"][0].get("t") == "string" and not any("StringComparison" in str(a.get("t")) for a in u["arg"]):
            pridej("text-kultura", f"{m['soubor']}, řádek {u.get('r')}", f"`{u['n']}` porovnává text podle jazykového nastavení počítače, protože není uvedeno `StringComparison`. "
                   "V češtině je „ch“ jedno písmeno: „chata“ tak nezačíná na „c“.")
    # 1. aritmetika
    mista: dict = {}
    for u, m in _radky(strom, pouzite):
        if u["k"] == "Prevod" and "double" in (u["t"], u["z"]) and u["z"] in V.NECELE and u["t"] in V.NECELE:
            mista.setdefault((m["soubor"], m["jmeno"]), set()).add(u.get("r"))
        if u["k"] in ("Bin", "PriradOp") and (u.get("t") or u.get("tl")) == "double": mista.setdefault((m["soubor"], m["jmeno"]), set()).add(u.get("r"))
    for (soubor, jm), radky in sorted(mista.items()):
        r = sorted(x for x in radky if x)
        pridej("double", f"{soubor}, řádek {r[0]}" if r else soubor,
               f"Metoda `{jm}` počítá (celá nebo zčásti) v `double`, ne v `decimal`. Double neumí přesně desetinná čísla, "
               "takže se výsledek může u hranice zaokrouhlení lišit od přesného výpočtu.")
    for v, e in vse:
        if e.op == "/" and e.t in CELE:
            z = v.zapis
            pridej("celociselne", "", f"Celočíselné dělení `{z.x(e)}`: zbytek se zahodí.")
        if e.op == "prevod" and e.t in CELE and e.a[0].t not in CELE and e.a[0].op != "zaokr":
            pridej("useknuti", "", f"Převod na celé číslo `{v.zapis.x(e)}` desetinnou část usekne, nezaokrouhlí.")
    # 2. zaokrouhlení
    videna = {}
    for v in vypocty:
        for kde, e, dal, _ in _zaokrouhleni(v): videna.setdefault((e.a[1], e.a[2]), []).append(kde)
    if len({r for _, r in videna}) > 1:
        popis = "; ".join(f"{', '.join(f'`{k}`' for k in dict.fromkeys(kde))}: {mist_slovy(m)}, {REZIM[r]}" for (m, r), kde in videna.items())
        pridej("ruzna-zaokrouhleni", "", f"Výpočet zaokrouhluje různými způsoby: {popis}.")
    vychozi = [(u.get("r"), m) for u, m in _radky(strom, pouzite)
               if u["k"] == "Volani" and u["n"] == "Round" and not any(a and a["t"].endswith("MidpointRounding") for a in u["arg"])]
    for r, m in sorted(vychozi, key=lambda x: (x[1]["soubor"], x[0] or 0)):
        pridej("bankerske", f"{m['soubor']}, řádek {r}", "`Math.Round` bez uvedeného způsobu zaokrouhluje polovinu k sudé číslici (2,5 → 2), ne nahoru.")
    mezi = list(dict.fromkeys(f"`{kde}`" for v in vypocty for kde, e, dal, _ in _zaokrouhleni(v) if dal))
    if mezi: pridej("mezivysledek", "", f"Dál se počítá z hodnot zaokrouhlených už uprostřed výpočtu: {', '.join(mezi)}.")
    # táž sazba násobí v jednom kódu různé hodnoty téže funkce
    for v in vypocty:
        dvojice: dict = {}
        for e in _projdi_vse(v.model):
            if e.op != "*": continue
            cinitele, fronta = [], [e]
            while fronta:
                x = fronta.pop(0)
                if x.op == "*": fronta += V.deti(x)
                else: cinitele.append(x)
            for s in [x for x in cinitele if x.op == "clen"]:
                for f in [x for x in cinitele if x.op == "volani"]:
                    dvojice.setdefault((v.zapis.x(s), f.a[0].jmeno), {})[f.a[-1]] = f
        for (s, f), hodnoty in dvojice.items():
            if len(hodnoty) > 1: pridej("ruzna-doba", "", f"Hodnota `{s}` se násobí funkcí `{f}` pokaždé s jiným posledním argumentem: "
                                        + ", ".join(f"`{v.zapis.x(h)}`" for h in hodnoty) + ".")
    # díra ve větvení: hodnota uprostřed, na kterou žádná podmínka nemyslí
    for v in vypocty:
        for e in _projdi_vse(v.model):
            if e.op == "kdyz": _dira(v, e, pridej)
    # výčet hodnot, který je v jednom větvení neúplný proti ostatním
    for v in vypocty:
        vycty: dict = {}
        for e in _projdi_vse(v.model):
            if e.op != "kdyz": continue
            hodnoty, co, x = [], None, e
            while x.op == "kdyz" and x.a[0].op == "cmp" and x.a[0].a[0] == "==" and V.je_konst(x.a[0].a[2]) and (co is None or x.a[0].a[1] is co):
                co = x.a[0].a[1]
                hodnoty.append(x.a[0].a[2])
                x = x.a[2]
            if co is not None and len(hodnoty) > 1: vycty.setdefault(co, []).append((frozenset(hodnoty), x))
        for co, seznamy in vycty.items():
            vsechny = frozenset().union(*[s for s, _ in seznamy])
            for s, jinak in seznamy:
                chybi = vsechny - s
                if chybi and not any(s < s2 and jinak is j2 for s2, j2 in seznamy):
                    pridej("chybi-vetev", "", f"Větvení podle `{v.zapis.x(co)}` má v jednom místě vlastní hodnotu pro {', '.join(sorted(v.zapis.x(h) for h in s))}, "
                                              f"ale pro {', '.join(sorted(v.zapis.x(h) for h in chybi))} ne (použije se `{v.zapis.x(jinak)}`), i když jinde ji má.")
    # náhradní hodnota místo chybějícího údaje
    for v in vypocty:
        for c in v.potrebne:
            for x in (c.a if c.op in ("a", "nebo") else (c,)):
                x = x.a[0] if x.op == "ne" else x
                if x.op == "slovnikMa" and not any(u.podm is V.ne(x) or u.podm.op == "existuje" and u.podm.a[1] is V.ne(x) for u in v.model.odmitnuti):
                    pridej("nahradni-data", "", f"Když `{v.zapis.x(V.ne(x))}`, výpočet se neodmítne a počítá s náhradní hodnotou.")
    # záporný výsledek
    for v in vypocty:
        if v.zaporny:
            vz, rok, h = v.zaporny
            pridej("zaporny", "", f"`{v.jmeno}` může vyjít záporné. Příklad: {', '.join(f'{n} = {t}' for (n, _), t in zip(v.model.vstupy, vz))}"
                                  + (f", rok {rok}" if v.rada else "") + f": {cislo(h)}.")
    # 3. vstupy
    for v in vypocty:
        pouzite_v = {e.a[0] for e in _projdi_vse(v.model) if e.op == "vstup"}
        kontrolovane = set()
        for u in v.model.odmitnuti: _vstupy(u.podm, kontrolovane)
        for n, t in v.model.vstupy:
            if n not in pouzite_v: pridej("nepouzity", "", f"Vstup `{n}` výpočet nepoužije, výsledek na něm nezávisí.")
            elif t in V.CISLA and n not in kontrolovane: pridej("bez-kontroly", "", f"Vstup `{n}` kód nijak nekontroluje.")
    # 4. nedosažitelné a nevyzkoušené větve
    zkousene = [{(v.zapis.x(c), chybi) for c, chybi in v.nepokryte} for v in vypocty]
    for v in vypocty:
        for c, chybi in v.nepokryte:
            if c not in v.potrebne: continue
            t = v.zapis.x(c)
            # podmínka, která jen opakuje odmítnutí vstupu
            if any(V.obsahuje(u.podm, lambda x: x is c or x is V.ne(c)) for u in v.model.odmitnuti): continue
            # když ji jiný výpočet téhož kódu vyvolal, není co hlásit
            if any((t, chybi) not in z and any(v2.zapis.x(d) == t for d in v2.stroj.vetve) for z, v2 in zip(zkousene, vypocty)): continue
            if ("vetev", c.id, chybi) in v.nemozne:
                pridej("mrtva-vetev", "", f"Podmínka `{t}`{_ve_funkci(c)} nemůže nikdy {'platit' if chybi else 'neplatit'}: řešič Z3 dokázal, že takový platný vstup neexistuje"
                       + (" (s dnešními daty)" if v.model.zdroje else "") + ". Ta větev je v kódu zbytečná, nebo měla podmínka znít jinak.")
                continue
            pridej("nevyzkousene", "", f"Podmínka `{t}`{_ve_funkci(c)} na zkoušených vstupech nikdy {'neplatila' if chybi else 'nepřestala platit'} "
                                       + ("(cíleně se už nehledala, výpočet je na to pomalý)" if (c.id, chybi) in v.nehledane else "a nepomohlo ani cílené hledání")
                                       + ". Větev je buď nedosažitelná, nebo vzácná; model se v ní s kódem neporovnal a příklad pro ni chybí.")
    nejiste = [b for b in pokryti[1] if not b.get("duvod")] if pokryti else []
    if nejiste and not any(n["druh"] in ("nevyzkousene", "mrtva-vetev") for n in ven):      # model si myslí, že prošel všechno
        prvni = nejiste[0]
        pridej("nevyzkousene", f"{prvni['soubor']}, řádek {prvni['radek']}", f"Větev původního kódu ({prvni['popis']}) se při zkoušení ani jednou nespustila"
               + (f" a s ní další {len(nejiste) - 1}" if len(nejiste) > 1 else "") + "; model o ní neví. Přečti si ji, seznam je výš.")
    # 5. pády místo odmítnutí
    for v in vypocty:
        for t in v.pady_nalez: pridej("pad", "", t)
    # 6. skok na hranici: ostrá a neostrá mez u téhož vstupu
    ostre: dict = {}
    for v in vypocty:
        kraj = {o.jmeno: (o.dole, o.nahore) for o in v.obory}         # krajní povolené hodnoty bývají včetně, to není rozpor
        for c in v.potrebne:
            for at in atomy(c):
                a = linearni_atom(at)
                if a and len(a[1]) == 1:
                    (n, k), = a[1].items()
                    op = a[0] if k > 0 else V.ZRCADLO[a[0]]
                    if a[2] / k in kraj[n] or op not in ("<", ">=", "<=", ">"): continue
                    ostre.setdefault(n, {})[a[2] / k] = "patří k vyšším" if op in ("<", ">=") else "patří k nižším"
    for n, h in ostre.items():
        if len(set(h.values())) > 1:
            pridej("hranice", "", f"Hranice vstupu `{n}` se berou nejednotně: " + ", ".join(f"{cislo(k)} {x} hodnotám" for k, x in sorted(h.items())) + ".")
    # 7. přesnost
    for v in vypocty:
        if v.rozdily_presnosti:
            vz = v.rozdily_presnosti[0]
            pridej("presnost", "", f"Výpočet `{v.jmeno}`: na {len(v.rozdily_presnosti)} z {v.pocet_presne} porovnaných platných vstupů vrátí starý kód jinou hodnotu "
                                   f"než přesný výpočet podle téhož vzorce (nejvíc o {cislo(v.nejvic)}). Způsobuje to {'rozsah celých čísel' if v.preteceni else 'přesnost čísel'} v C#, ne vzorec. "
                                   f"Příklad: {', '.join(f'{n} = {h}' for (n, _), h in zip(v.model.vstupy, vz[0]))}: kód {vz[1]}, přesně {vz[2]}.")
    return sorted(ven, key=lambda n: DULEZITOST.index(n["druh"]))


def _dira(v, e, pridej):
    """Větvení podle jediné hodnoty: které body mezi krajními mezemi spadnou až do „jinak“?"""
    podminky, x = [], e
    while x.op == "kdyz":
        podminky.append(x.a[0])
        x = x.a[2]
    if len(podminky) < 2: return
    ats = [a for c in podminky for a in atomy(c)]
    if any(a.op != "cmp" or not V.je_konst(a.a[2]) or a.a[1].t not in V.CISLA for a in ats) or len({a.a[1] for a in ats}) != 1: return
    if any(a.a[0] in ("==", "!=") for a in ats): return
    if x is ats[0].a[1]: return             # omezení hodnoty zdola a shora: „jinak“ zůstane, jak je
    cele, meze = ats[0].a[1].t in CELE, sorted({a.a[2].a[0] for a in ats})
    if len(meze) < 2: return

    def plati(c, h):
        if c.op == "cmp": return {"<": h < c.a[2].a[0], "<=": h <= c.a[2].a[0], ">": h > c.a[2].a[0], ">=": h >= c.a[2].a[0]}[c.a[0]]
        if c.op == "ne": return not plati(c.a[0], h)
        return (all if c.op == "a" else any)(plati(y, h) for y in c.a)
    body = [int(m) + d for m in meze for d in (-1, 0, 1)] if cele else [m for m in meze] + [(a + b) / 2 for a, b in zip(meze, meze[1:])]
    spadle = sorted({b for b in body if meze[0] < b < meze[-1] or b == meze[-1]} & {b for b in body if not any(plati(c, b) for c in podminky)})
    # „jinak“ smí být jeden souvislý kus na kraji; díra je, když po ní zase něco platí
    dal = max(body) + 1
    for b in spadle:
        if any(plati(c, y) for c in podminky for y in [*body, dal] if y > b) and any(plati(c, y) for c in podminky for y in [*body, min(body) - 1] if y < b):
            pridej("dira", "", f"Ve větvení podle `{v.zapis.x(ats[0].a[1])}` na hodnotu {cislo(b)} žádná podmínka nemyslí, i když na nižší i vyšší hodnoty ano. "
                               "Použije se výchozí hodnota z větve „jinak“.")
            return


def _potrebne_vetve(v) -> list:
    """Podmínky větví, na kterých výsledek opravdu závisí."""
    ven, videno = [], set()
    fronta = [v.model.vysledek] + [u.podm for u in v.model.odmitnuti]
    while fronta:
        x = fronta.pop(0)
        if x is None or x.id in videno: continue
        videno.add(x.id)
        if x.op == "kdyz" and x.a[0] not in ven: ven.append(x.a[0])
        if x.op == "def": fronta.append(x.a[0].vyraz)
        if x.op == "volani": fronta.append(x.a[0].vysledek)
        if x.op == "sek":
            s = x.a[0]
            fronta += [s.zacatek, s.clen if s.clen is not None else s.dalsi, s.smycka.od, s.smycka.dokud, getattr(s.smycka, "zastav", None)]
        fronta += V.deti(x)
    return ven


def _ve_funkci(c) -> str:
    fronta = [c]
    while fronta:
        x = fronta.pop()
        if x.op == "par": return f" ve funkci `{x.a[0].jmeno}`"
        fronta += V.deti(x)
    return ""


def _vstupy(e, ven):
    fronta, videno = [e], set()
    while fronta:
        x = fronta.pop()
        if x.id in videno: continue
        videno.add(x.id)
        if x.op == "vstup": ven.add(x.a[0])
        if x.op == "def": fronta.append(x.a[0].vyraz)
        fronta += V.deti(x)


# -- vlastnosti, které jdou odvodit jen ze znamének ---------------------------------------

class Znamenka:
    """Dolní odhad „není záporné“. Když si není jistý, odpoví ne."""
    def __init__(self, model):
        self.model, self.pamet = model, {}
        self.vstupy = set()
        for u in model.odmitnuti:
            for p in (u.podm.a if u.podm.op == "nebo" else (u.podm,)):
                a = linearni_atom(p) if p.op == "cmp" else None
                if a and len(a[1]) == 1:
                    (n, c), = a[1].items()
                    op = a[0] if c > 0 else V.ZRCADLO[a[0]]
                    if op in ("<", "<=") and a[2] / c >= 0: self.vstupy.add(n)

    def nezaporne(self, e, predpoklad=()) -> bool:
        klic = (e.id, tuple(p.id for p in predpoklad))
        if klic not in self.pamet:
            self.pamet[klic] = False
            self.pamet[klic] = self._n(e, predpoklad)
        return self.pamet[klic]

    def _n(self, e, p) -> bool:
        o, a = e.op, e.a
        n = lambda x: self.nezaporne(x, p)
        if any(q.op == "cmp" and q.a[1] is e and q.a[0] in (">=", ">", "==") and V.je_konst(q.a[2]) and q.a[2].a[0] >= 0 for q in p): return True
        if o == "konst": return not isinstance(a[0], (str, type(None), bool)) and a[0] >= 0
        if o == "vstup": return a[0] in self.vstupy
        if o == "prom": return n(a[0].od)
        if o == "def": return n(a[0].vyraz)
        if o in ("+", "*", "/", "%"): return n(a[0]) and n(a[1])
        if o == "zaokr" or o == "prevod": return n(a[0])
        if o == "kdyz":
            return self.nezaporne(a[1], (*p, *_casti(a[0]))) and self.nezaporne(a[2], (*p, *_casti(V.ne(a[0]))))
        if o == "fce":
            if a[0] in ("abs", "exp", "sqrt", "delkaTextu"): return True
            if a[0] == "max": return n(a[1]) or n(a[2])
            if a[0] == "min": return n(a[1]) and n(a[2])
            if a[0] == "mocnina": return n(a[1])
        if o == "volani": return False
        if o == "sek":
            s = a[0]
            if s.druh == "prvky": return self.nezaporne(s.clen, ()) and s.zacatek.op == "novaRada" and self.nezaporne(s.zacatek.a[1], ())
            if s.druh in ("soucet", "soucin", "mocnina"): return self.nezaporne(s.zacatek, ()) and self.nezaporne(s.clen, ())
            if s.druh == "pripojovani": return s.zacatek.op == "radaPrvku" and all(self.nezaporne(x, ()) for x in s.zacatek.a) and self.nezaporne(s.clen, ())
        if o in ("radaPrvku",): return all(n(x) for x in a)
        if o == "mapa": return self.nezaporne(a[2], ())
        if o == "agreg": return n(a[1])
        if o in ("prvek", "slovnikPrvek"): return a[0].op in ("radaPrvku", "slovnik") and all(self.nezaporne(x.a[1] if x.op == "dvojice" else x, ()) for x in a[0].a)
        if o in ("mez", "prvni", "delka"): return True
        return False


def _casti(c): return list(c.a) if c.op == "a" else [c]


def vlastnosti(v) -> list[str]:
    if Znamenka(v.model).nezaporne(v.model.vysledek):
        return [f"`{v.jmeno}` není nikdy záporné" + (" (v žádném roce)." if v.rada else ".")]
    return []
