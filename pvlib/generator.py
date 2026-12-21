"""Generuje z manifestů:

  Brana.dfy       – pro každý výpočet metodu, jejíž kontrakt píše STROJ:
                      platný vstup  <==>  branaOk
                      branaOk       ==>   výsledek odpovídá formální specifikaci
                    Dafny ji ověřuje spolu s kódem agenta. Když agentova metoda
                    nemá poctivý kontrakt, brána se nedokáže.
  Kalkulace.g.cs  – veřejnou fasádu knihovny (převody jednotek, volání brány).
  rozhrani.json   – popis výpočtů pro obecnou konzoli s příklady.
"""
from __future__ import annotations

import json

from .rozhrani import Manifest, Parametr, Vypocet

TYP_KATALOGU = "BruttoPojistneAZillmerovanaRezervaSpec.PolozkaKatalogu"

DAFNY_TYP = {"tabulka": "seq<int>", "katalog": f"seq<{TYP_KATALOGU}>", "text": "string",
             "kc": "int", "procenta": "int", "nat": "int", "cele": "int"}
CSHARP_TYP = {"tabulka": "UmrtnostniTabulka", "katalog": "KatalogNakladu", "text": "string",
              "kc": "decimal", "procenta": "decimal", "nat": "int", "cele": "int"}


# ---------------------------------------------------------------------------
# Dafny: brána
# ---------------------------------------------------------------------------

def _volani(cil: tuple[str, str, list[str]], nahrady: dict[str, str] | None = None) -> str:
    modul, jmeno, argumenty = cil
    nahrady = nahrady or {}
    return f"{modul}.{jmeno}({', '.join(nahrady.get(a, a) for a in argumenty)})"


def _delka(v: Vypocet) -> str:
    parametr, plus = v.delka
    return f"{parametr} + {plus}" if plus else parametr


def _podminka_platnosti(v: Vypocet) -> str:
    casti = [f"0 <= {p.jmeno}" for p in v.parametry if p.druh == "nat"]
    casti.append(_volani(v.platny_vstup))
    if v.tvar == "prvek":
        casti.append(f"0 <= {v.index.jmeno} < {_delka(v)}")
    return " && ".join(casti)


def _zabal(v: Vypocet) -> tuple[str, str]:
    """(jméno funkce, text funkce), která variantu převede na (kód, hodnoty)."""
    jmeno = f"Zabal{v.jmeno}"
    radky = [f"  function {jmeno}(branaV: {v.vysledek.typ}): (int, seq<int>) {{", "    match branaV"]
    if v.vysledek.castka:
        radky.append(f"    case {v.vysledek.castka}(branaCastka) => (0, [branaCastka])")
    for poradi, (konstruktor, _) in enumerate(v.vysledek.kody, start=1):
        radky.append(f"    case {konstruktor} => ({poradi}, [])")
    radky.append("  }")
    return jmeno, "\n".join(radky)


def _zaruka(v: Vypocet) -> str:
    if v.tvar == "prvek":
        return f"branaKod == 0 && branaHodnoty == [{_volani(v.zaruka, {'i': v.index.jmeno})}]"
    if v.tvar == "rada":
        return (f"branaKod == 0 && |branaHodnoty| == {_delka(v)} && "
                f"forall i :: 0 <= i < |branaHodnoty| ==> branaHodnoty[i] == {_volani(v.zaruka)}")
    if v.tvar == "predikat":
        if v.vysledek.druh == "kc":
            return (f"branaKod == 0 && |branaHodnoty| == 1 && "
                    f"{_volani(v.zaruka, {'vysledek': 'branaHodnoty[0]'})}")
        return f"branaKod == 0 && {_volani(v.zaruka, {'vysledek': 'branaHodnoty'})}"
    if v.vysledek.druh == "varianta":
        return f"(branaKod, branaHodnoty) == Zabal{v.jmeno}({_volani(v.zaruka)})"
    if v.vysledek.druh == "rada-kc":
        return f"branaKod == 0 && branaHodnoty == {_volani(v.zaruka)}"
    return f"branaKod == 0 && branaHodnoty == [{_volani(v.zaruka)}]"


def _vlastnosti(v: Vypocet) -> str | None:
    """Predikát „co musí vždy platit“ z formální specifikace, dosazený za výsledek.

    U záruky rovností s funkcí se dosadí přímo hodnota specifikace, takže jde
    o tvrzení o formální specifikaci samé: pro každý platný vstup má její
    výsledek požadované vlastnosti.
    """
    if not v.vlastnosti or v.tvar == "prvek":
        return None
    if v.tvar == "funkce":
        hodnota = _volani(v.zaruka)
    elif v.vysledek.druh == "kc":
        hodnota = "branaHodnoty[0]"
    else:
        hodnota = "branaHodnoty"
    return _volani(v.vlastnosti, {"vysledek": hodnota})


def _zabaleni_vysledku(v: Vypocet) -> list[str]:
    if v.tvar == "prvek":
        return [f"branaOk, branaKod, branaHodnoty := true, 0, [branaV[{v.index.jmeno}]];"]
    if v.vysledek.druh == "varianta":
        return [f"var branaZ := Zabal{v.jmeno}(branaV);",
                "branaOk, branaKod, branaHodnoty := true, branaZ.0, branaZ.1;"]
    if v.vysledek.druh == "rada-kc":
        return ["branaOk, branaKod, branaHodnoty := true, 0, branaV;"]
    return ["branaOk, branaKod, branaHodnoty := true, 0, [branaV];"]


def _zmena(v: Vypocet) -> list[str]:
    """Věta „mimo oblast změny je platnost vstupu i výsledek stejný jako v předchozí
    verzi“. Formuluje ji stroj; agent dodá jen důkaz (tvrzení `dukaz`). U změny
    s oblastí navíc spustitelný test oblasti pro zprávu o dopadu."""
    z = v.zmena
    parametry = ", ".join(f"{p.jmeno}: {DAFNY_TYP[p.druh]}" for p in v.parametry)
    argumenty = ", ".join(p.jmeno for p in v.parametry)
    nezaporne = [f"0 <= {p.jmeno}" for p in v.parametry if p.druh == "nat"]
    nova, pred = _volani(v.platny_vstup), _volani(z.pred_platny_vstup)
    if v.tvar == "rada":
        shoda = (f"forall i :: 0 <= i < {_delka(v)} ==> "
                 f"{_volani(v.zaruka)} == {_volani(z.pred_zaruka)}")
    else:
        shoda = f"{_volani(v.zaruka)} == {_volani(z.pred_zaruka)}"
    radky = ["", f"  // {v.jmeno}: změna proti předchozí verzi (zmeny/{v.manifest.removesuffix('.toml')}.json)",
             f"  lemma BranaZmena{v.jmeno}({parametry})"]
    radky += [f"    requires {podminka}" for podminka in nezaporne]
    if z.oblast:
        radky.append(f"    requires !{_volani(z.oblast)}")
    radky += [
        f"    ensures (({nova}) <==> ({pred})) && (({nova}) ==> ({shoda}))",
        "  {",
        f"    {z.dukaz[0]}.{z.dukaz[1]}({argumenty});",
        "  }",
    ]
    if z.oblast:
        podminka = " && ".join(nezaporne + [_volani(z.oblast)])
        radky += [
            "",
            f"  method BranaOblast{v.jmeno}({parametry}) returns (branaVOblasti: bool)",
            f"    ensures branaVOblasti <==> ({podminka})",
            "  {",
            f"    branaVOblasti := {podminka};",
            "  }",
        ]
    return radky


def brana_dfy(manifesty: list[Manifest]) -> str:
    vypocty = [v for m in manifesty for v in m.vypocty]
    moduly = sorted({modul for v in vypocty for modul in v.moduly}
                    | ({TYP_KATALOGU.split(".")[0]} if any(p.druh == "katalog" for v in vypocty
                                                             for p in v.parametry) else set()))
    radky = [
        "// VYGENEROVÁNO nástrojem pv.py z manifestů ve složce rozhrani/. Neupravovat.",
        "//",
        "// Brána: jediné místo, přes které knihovna volá dokázaný kód.",
        "// Kontrakt každé metody napsal stroj podle manifestu a Dafny ho ověřuje.",
        "module Brana {",
    ]
    radky += [f"  import {modul}" for modul in moduly]
    for v in vypocty:
        radky.append("")
        if v.vysledek.druh == "varianta":
            radky += [_zabal(v)[1], ""]
        parametry = [f"{p.jmeno}: {DAFNY_TYP[p.druh]}" for p in v.vsechny_parametry]
        podminka = _podminka_platnosti(v)
        radky += [
            f"  // {v.jmeno} (rozhrani/{v.manifest})",
            f"  method Brana{v.jmeno}({', '.join(parametry)})",
            "    returns (branaOk: bool, branaKod: int, branaHodnoty: seq<int>)",
            f"    ensures branaOk <==> ({podminka})",
            f"    ensures branaOk ==> {_zaruka(v)}",
        ]
        if _vlastnosti(v):
            radky.append(f"    ensures branaOk ==> {_vlastnosti(v)}")
        radky += [
            "    ensures !branaOk ==> branaKod == 0 && branaHodnoty == []",
            "  {",
            f"    if {podminka} {{",
            f"      var branaV := {v.metoda[0]}.{v.metoda[1]}({', '.join(p.jmeno for p in v.parametry)});",
        ]
        radky += ["      " + r for r in _zabaleni_vysledku(v)]
        radky += [
            "    } else {",
            "      branaOk, branaKod, branaHodnoty := false, 0, [];",
            "    }",
            "  }",
        ]
        if v.zmena:
            radky += _zmena(v)
    radky.append("}")
    return zkontroluj_vystup("\n".join(radky) + "\n", "Brana.dfy")


# ---------------------------------------------------------------------------
# C#: fasáda
# ---------------------------------------------------------------------------

def _csharp_vyraz(p: Parametr) -> str:
    return {
        "tabulka": f"{p.csharp}.Hodnoty",
        "katalog": f"{p.csharp}.Polozky",
        "text": f"Prevody.Text({p.csharp}, nameof({p.csharp}))",
        "kc": f"Prevody.Halere({p.csharp}, nameof({p.csharp}))",
        "procenta": f"Prevody.BazickeBody({p.csharp}, nameof({p.csharp}))",
        "nat": f"new BigInteger({p.csharp})",
        "cele": f"new BigInteger({p.csharp})",
    }[p.druh]


def _csharp_navrat(v: Vypocet) -> tuple[str, str]:
    """(návratový typ, výraz) – `h` je pole haléřů, `kod` číslo kódu."""
    if v.vysledek.druh == "kc":
        return "decimal", "Prevody.Kc(h[0])"
    if v.vysledek.druh == "rada-kc":
        return "IReadOnlyList<decimal>", "h.Select(Prevody.Kc).ToList()"
    kody = ", ".join(f'"{kod}"' for _, kod in v.vysledek.kody)
    return "Vysledek", (f"kod.IsZero ? Vysledek.SCastkou(Prevody.Kc(h[0])) "
                        f": Vysledek.SKodem(new[] {{ {kody} }}[(int)kod - 1])")


def kalkulace_cs(manifesty: list[Manifest]) -> str:
    radky = [
        "// VYGENEROVÁNO nástrojem pv.py z manifestů ve složce rozhrani/. Neupravovat.",
        "//",
        "// Veřejná fasáda knihovny. Nic nepočítá: převede jednotky, zavolá bránu",
        "// (dokázaný kód) a převede výsledek zpět. Neplatný vstup pozná brána.",
        "#nullable enable",
        "using System;",
        "using System.Collections.Generic;",
        "using System.Linq;",
        "using System.Numerics;",
        "",
        "namespace PojistnaMatematika;",
        "",
        "public static class Kalkulace",
        "{",
    ]
    prvni = True
    for m in manifesty:
        for v in m.vypocty:
            if not prvni:
                radky.append("")
            prvni = False
            typ, vyraz = _csharp_navrat(v)
            parametry = ", ".join(f"{CSHARP_TYP[p.druh]} {p.csharp}" for p in v.vsechny_parametry)
            argumenty = ", ".join(_csharp_vyraz(p) for p in v.vsechny_parametry)
            podminka = _podminka_platnosti(v).replace('"', "'")
            radky += [
                # Do zdroje jdou jen jména ověřená proti vzoru, žádný volný text z manifestu.
                f"    /// <summary>Výpočet {v.jmeno}, rozhrani/{m.jednotka}.toml.</summary>",
                f"    public static {typ} {v.jmeno}({parametry})",
                "    {",
            ]
            radky += [f"        ArgumentNullException.ThrowIfNull({p.csharp});"
                      for p in v.vsechny_parametry if p.druh in ("tabulka", "katalog", "text")]
            radky += [
                f"        global::Brana.__default.Brana{v.jmeno}({argumenty}, out var ok, out var kod, out var hodnoty);",
                "        if (!ok)",
                "        {",
                f'            throw new ArgumentException("Vstup výpočtu {v.jmeno} není platný. Musí platit: {podminka}");',
                "        }",
                "",
                "        var h = hodnoty.CloneAsArray();",
                f"        return {vyraz};",
                "    }",
            ]
            if v.zmena and v.zmena.oblast:
                parametry = ", ".join(f"{CSHARP_TYP[p.druh]} {p.csharp}" for p in v.parametry)
                argumenty = ", ".join(_csharp_vyraz(p) for p in v.parametry)
                radky += [
                    "",
                    f"    /// <summary>Leží vstup v oblasti, kde otevřená změna výpočtu {v.jmeno} smí změnit výsledek?</summary>",
                    f"    public static bool {v.jmeno}VOblastiZmeny({parametry})",
                    "    {",
                ]
                radky += [f"        ArgumentNullException.ThrowIfNull({p.csharp});"
                          for p in v.parametry if p.druh in ("tabulka", "katalog", "text")]
                radky += [
                    f"        return global::Brana.__default.BranaOblast{v.jmeno}({argumenty});",
                    "    }",
                ]
    radky.append("}")
    return zkontroluj_vystup("\n".join(radky) + "\n", "Kalkulace.g.cs")


# ---------------------------------------------------------------------------
# Popis pro konzoli
# ---------------------------------------------------------------------------

def zkontroluj_vystup(text: str, co: str) -> str:
    """Pojistka generátoru: do vygenerovaného zdroje se nesmí dostat řídicí znak
    ani konec řádku, který tam nedal generátor sám."""
    for cislo, radek in enumerate(text.split("\n"), start=1):
        for znak in radek:
            if ord(znak) < 32 or znak in "\x7f\x85\u2028\u2029\ufeff":
                raise ValueError(f"{co}, řádek {cislo}: nedovolený znak U+{ord(znak):04X} ve vygenerovaném zdroji")
    return text


def rozhrani_json(manifesty: list[Manifest]) -> str:
    vypocty = []
    for m in manifesty:
        for v in m.vypocty:
            vypocty.append({
                "jmeno": v.jmeno,
                "specifikace": m.specifikace,
                "vysledek": v.vysledek.druh,
                "kody": [kod for _, kod in v.vysledek.kody],
                "oblast": bool(v.zmena and v.zmena.oblast),
                "parametry": [{"jmeno": p.csharp, "druh": p.druh, "sloupec": p.sloupec}
                              for p in v.vsechny_parametry],
            })
    return json.dumps(vypocty, ensure_ascii=False, indent=1) + "\n"
