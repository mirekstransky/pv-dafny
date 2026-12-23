"""Příkazy obráceného stupně: AI napíše vzorce česky, stroj je ověří (overeni.py).

AI nedostane jinou možnost než psát věty, které čtečka přečte (docs/jazyk-specifikace.md), a neplatí za správné
nic z toho, co tvrdí: o výsledku rozhoduje původní program. Uložený text zůstává v extrakce/NN-nazev-vzorec.md,
takže další spuštění AI nepotřebuje a dá znovu tutéž specifikaci.
"""
from __future__ import annotations

from pathlib import Path

from .. import Chyba
from ..retezec import najdi, nadpis
from . import doplneni, overeni

OPRAV = 2                       # kolikrát smí AI text opravit; pak je lepší začít načisto

ZADANI = """Přepiš výpočet ze starého programu v C# do českých vzorců. Program (stroj, žádná AI) tvůj text přečte a porovná
ho s původním programem na tisících vstupů, i na takových, které neuvidíš.

Kód: {kod}
Volá se přes adaptér {adapter}/ (třída {trida}). Výpočty a metody: {vypocty}.
Vstupy (značky musí být přesně tyhle): {vstupy}.

Napiš {soubor}. Jak má vypadat a jakým větám stroj rozumí, je v docs/jazyk-specifikace.md; přečti si to celé, jiné věty nepřečte.
- Popiš, co kód opravdu dělá, i když to vypadá jako chyba. Nic neopravuj a nic si nedomýšlej.
- Popiš i to, co dělá adaptér: jak ze vstupů skládá objekty, co převádí a co odmítá.
- Zapiš každou větev, každé zaokrouhlení i s pořadím a směrem, každou mez a každou podmínku, na které program skončí výjimkou.
- Data, která program drží v poli nebo čte ze souboru, neopisuj, ale odkaž na ně jako na data programu.
- Čísla smíš použít jen ta, která jsou v kódu.
- Potřebuješ-li zkusit určitý vstup (větev, do které se stroj nedostal), přidej ho do {vstupy_soubor}: první řádek jsou názvy
  vstupů oddělené středníkem ({hlavicka}), pod ním na každém řádku jeden vstup, desetinná čárka (nejvýš dvě místa), ano/ne. Výsledky nepiš.
- Když víš o vstupu, na kterém text s programem nesedí, a zkoušky ho neukázaly, napiš to do oddílu „Co se počítá“. Nezamlčuj to.
- Nic jiného neměň. Pomocné soubory piš jen do build/pomocne/.

Ověř to příkazem (ukáže, čemu nerozumí, kde text počítá něco jiného a které větve se nespustily):
{prikaz}

Hotovo je, až napíše „Text sedí s programem“. Větev, do které se žádným vstupem dojít nedá, do vzorců nepiš a do oddílu „Nedosažitelné větve“ napiš, proč se do ní dojít nedá.
Když některou část výpočtu tímhle jazykem zapsat nejde, nehádej ji: do souboru napiš místo všeho jen řádek
„Neumím: “ a co přesně nejde. Je to v pořádku a lepší než text, který sedí jen skoro."""

ZADANI_OPRAVA = """

Tvůj předchozí text je v {soubor}. Neprošel, když se zkoušel na vstupech, které jsi neviděl:

{chyby}

Najdi v kódu, čím to je, a text oprav. Nepřidávej výjimku jen pro uvedené příklady: pravidlo musí být v kódu."""


class ChybiVetve(Chyba):
    """Text sedí, ale některou větev programu nikdo nevyzkoušel ani nepotvrdil."""


def _tiskni(z: overeni.Zprava):
    for jm, u in z.data.items(): print(f"  data {jm}: {u}")
    for c in z.chyby[:12]: print(f"  - {c}")
    if len(z.chyby) > 12: print(f"  … a dalších {len(z.chyby) - 12}")


def _nespustene(zpravy: list[overeni.Zprava]) -> list[dict]:
    """Větve, které nespustilo žádné kolo."""
    spolecne = set.intersection(*({(b["projekt"], b["cislo"]) for b in z.nespustene} for z in zpravy))
    return [b for b in zpravy[0].nespustene if (b["projekt"], b["cislo"]) in spolecne]


def _vypis_vetvi(vetve: list[dict]) -> str: return "\n".join(f"  - {b['soubor']}, řádek {b['radek']}: {b['popis']}" for b in vetve)


def zkus(program: overeni.Program, soubor: Path, vstupy: Path) -> int:
    """Příkaz pro AI (i člověka) při psaní: jen vstupy s prvním semínkem, nic nezapisuje."""
    if not soubor.is_file(): raise Chyba(f"extrakce/{soubor.name} neexistuje.")
    z = overeni.over(program, soubor.read_text(encoding="utf-8-sig"), doplneni.nacti_vstupy(vstupy), vady=False)
    _tiskni(z)
    navrhy = overeni.navrhy(soubor.read_text(encoding="utf-8-sig"))
    priznane = [b for b in z.nespustene if (b["soubor"].rsplit("/", 1)[-1], b["radek"]) in navrhy]
    z.nespustene = [b for b in z.nespustene if b not in priznane]
    if z.nespustene: print(f"  Tyhle větve programu se nespustily (přidej vstupy do extrakce/{vstupy.name}):\n{_vypis_vetvi(z.nespustene)}")
    if z.chyby:
        nadpis("Text ještě nesedí")
        return 1
    for jm, (n, p) in z.zkouseno.items(): print(f"  {jm}: {n} vstupů ({p} platných), 0 rozdílů" + (f", {z.presnost.pocet} vysvětlila přesnost čísel" if z.presnost.pocet else ""))
    if z.presnost.priklad:
        v, x, ma, h = z.presnost.priklad
        print(f"    například {v.jmeno}: {overeni._ukaz_vstup(program, x)}: program {overeni._ukaz(ma)}, text {overeni._ukaz([overeni.Fraction(y) for y in h])}")
    if z.vynechanych: print(f"  {z.vynechanych} vstupů se vynechalo, výpočet podle textu u nich trvá moc dlouho.")
    if priznane: print(f"  O {len(priznane)} větvích z oddílu „Nedosažitelné větve“ rozhodne člověk.")
    nadpis("Text sedí s programem" + (", ale některé větve nikdo nevyzkoušel" if z.nespustene else ""))
    return 1 if z.nespustene else 0


def vydej(koren: Path, program: overeni.Program, md: str, zadane, kontrola: bool = False) -> int:
    """Obě kola zkoušek a zápis specifikace. Vrací návratový kód; když text nesedí, vyhodí Nesedi."""
    jmeno = program.jmeno
    zpravy = []
    for seminko in (overeni.SEMINKO, overeni.PREVZETI):
        z = overeni.over(program, md, zadane, seminko, vady=not zpravy)
        if z.chyby: raise overeni.Nesedi("\n".join(f"- {c}" for c in z.chyby[:8]))
        zpravy.append(z)
    vetve = doplneni.soubor_vetvi(koren, jmeno)
    potvrzene = doplneni.nacti_vetve(vetve)
    nespustene = _nespustene(zpravy)
    chybi, zbytecne = doplneni.potvrd(nespustene, potvrzene)
    for s, r, co in zbytecne: print(f"  Pozn.: potvrzení větve {s}, řádek {r} ({co}) už není potřeba, smaž ho z extrakce/{vetve.name}.")
    if chybi:
        if not kontrola: doplneni.zapis_vetve(vetve, chybi, potvrzene, navrhy := overeni.navrhy(md))
        else: navrhy = {}
        duvody = "".join(f"  AI k {s}, řádek {r}: {d}\n" for (s, r), d in navrhy.items() if any(b["soubor"].endswith(s) and b["radek"] == r for b in chybi))
        raise ChybiVetve(f"Text sedí na všech zkoušených vstupech, ale {len(chybi)} větví programu se ani jednou nespustilo:\n{_vypis_vetvi(chybi)}\n{duvody}"
                    "  V těch větvích text s programem nikdo neporovnal, proto specifikaci nevydávám. Buď:\n"
                    f"    - přidej vstup, který větev spustí, do extrakce/{doplneni.soubor_vstupu(koren, jmeno).name} (první řádek: {doplneni.hlavicka_vstupu(program.vstupy).strip()}),\n"
                    f"    - nebo do extrakce/{vetve.name} napiš, proč na větvi nezáleží (soubor je připravený).")
    priklady = overeni.vyber_priklady(program, zpravy[0])
    spec = overeni.specifikace(program, md, zpravy[0], priklady)
    overeni.over_hotovou(program, spec, priklady)
    pozn = overeni.poznamky(program, zpravy, md, nespustene)
    cil, cil_pozn = koren / f"specifikace/{jmeno}.md", koren / f"extrakce/{jmeno}-poznamky.md"
    if kontrola:
        stejne = cil.is_file() and cil.read_text(encoding="utf-8") == spec and cil_pozn.is_file() and cil_pozn.read_text(encoding="utf-8") == pozn
        nadpis("Specifikace odpovídá kódu" if stejne else "Specifikace NEODPOVÍDÁ tomu, co vyšlo teď")
        print("  Znak po znaku stejná." if stejne else "  Změnil se kód, data, text vzorců, nebo specifikace samotná.")
        return 0 if stejne else 1
    for s, t in ((cil, spec), (cil_pozn, pozn)):
        s.parent.mkdir(parents=True, exist_ok=True)
        s.write_text(t, encoding="utf-8", newline="\n")
    for v in program.vypocty: print(f"  {v.jmeno}: {sum(z.zkouseno[v.jmeno][0] for z in zpravy)} vstupů, 0 rozdílů")
    ocima = "Tohle zkontroluj očima" in pozn
    nadpis("Extrakce hotová")
    print(f"  zapsáno: specifikace/{jmeno}.md\n  zapsáno: extrakce/{jmeno}-poznamky.md")
    print("  Vzorce napsala AI, stroj je ověřil proti programu.\n  Dál:\n    1. přečti poznámky" + (", hlavně oddíl „Tohle zkontroluj očima“" if ocima else "")
          + f"\n    2. python pv.py zpracuj specifikace/{jmeno}.md\n    3. python pv.py rozdil <Jednotka>   (musí vyjít nula rozdílů)")
    return 0


def zadani(program: overeni.Program, adapter: str, prikaz: str, chyby: str | None = None) -> str:
    soubor = f"extrakce/{program.jmeno}-vzorec.md"
    return ZADANI.format(kod=", ".join(s for s in program.zdrojaky if not s.startswith(adapter)) or adapter, adapter=adapter, trida=program.trida, soubor=soubor,
                         vypocty=", ".join(f"`{v.jmeno}` = {v.metoda}" + (f" (první rok řady je {v.prvni_rok})" if v.prvni_rok else "") for v in program.vypocty),
                         vstupy=", ".join(f"`{n}` ({ {'string': 'text', 'bool': 'ano/ne'}.get(t, t) })" for n, t in program.vstupy),
                         vstupy_soubor=f"extrakce/{program.jmeno}-vstupy.csv", hlavicka=doplneni.hlavicka_vstupu(program.vstupy).strip(), prikaz=prikaz) \
        + (ZADANI_OPRAVA.format(soubor=soubor, chyby=chyby) if chyby else "")


def od_ai(koren: Path, program: overeni.Program, adapter: str, prikaz: str) -> int:
    """AI napíše text, stroj ho ověří na vstupech, které neviděla; nejvýš OPRAV oprav."""
    from .. import agenti, prijem
    soubor, vstupy = overeni.soubor_vzorce(koren, program.jmeno), doplneni.soubor_vstupu(koren, program.jmeno)
    rel = [p.relative_to(koren).as_posix() for p in (soubor, vstupy)]
    hotovo: dict[str, str] = {r: p.read_text(encoding="utf-8-sig") for r, p in zip(rel, (soubor, vstupy)) if p.is_file()}
    chyby = None
    for pokus in range(1 + OPRAV):
        agent = agenti._agent(zadani(program, adapter, prikaz, chyby))
        kopie = agenti._kopie(koren, f"vzorec-{program.jmeno}")
        for r, t in hotovo.items():
            (kopie / r).parent.mkdir(parents=True, exist_ok=True)
            (kopie / r).write_text(t, encoding="utf-8", newline="\n")
        zaklad = prijem.zmeny_od_zacatku(kopie)
        agenti._pust(koren, kopie, "AI píše vzorce česky" if pokus == 0 else f"AI opravuje vzorce ({pokus}. oprava)", agent)
        zmeny = prijem.zmeny_od_zacatku(kopie)
        if zmeny is None or (cizi := set(zmeny) - set(zaklad or {}) - set(rel)):
            raise Chyba("AI měla napsat jen vzorce a vstupy, ale změnila i: " + ", ".join(sorted(cizi if zmeny is not None else ["(nejde zkontrolovat)"])[:5]))
        if any((kopie / r).is_symlink() for r in rel): raise Chyba("Soubor od AI je odkaz; nepřebírám ho.")
        if not (kopie / rel[0]).is_file(): raise Chyba("AI vzorce neodevzdala. Co napsala, je výše.")
        hotovo = {r: (kopie / r).read_text(encoding="utf-8-sig") for r in rel if (kopie / r).is_file()}
        nadpis("Stroj ověřuje text proti původnímu programu")
        zadane = doplneni.nacti_vstupy(kopie / rel[1])
        try:
            nove = overeni.over(program, hotovo[rel[0]], zadane, overeni.PREVZETI + 1 + pokus, vady=False)
            if nove.chyby: raise overeni.Nesedi("\n".join(f"- {c}" for c in nove.chyby[:8]))
            kod = vydej(koren, program, hotovo[rel[0]], zadane)
            _uloz(koren, hotovo)
            return kod
        except ChybiVetve:                     # text je ověřený, čeká jen na člověka: příště už AI nebude potřeba
            _uloz(koren, hotovo)
            raise
        except overeni.Nesedi as e:
            chyby = str(e)
            print(f"  Text neprošel:\n{chyby}")
    raise Chyba(f"Text od AI neprošel ani po {OPRAV} opravách, nic nezapisuji. Spusť příkaz znovu (začne načisto), nebo zbývá `python pv.py extrahuj`.")


def _uloz(koren: Path, hotovo: dict[str, str]):
    for r, t in hotovo.items():
        (koren / r).parent.mkdir(parents=True, exist_ok=True)
        (koren / r).write_text(t.replace("\r\n", "\n"), encoding="utf-8", newline="\n")
