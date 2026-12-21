// FORMÁLNÍ SPECIFIKACE – odkupné a rozpad pojistného do splátek
// Zdroj: specifikace/03-odkupne-a-splatky.md

module OdkupneASplatkySpec {

  // Česky: Odkupné v haléřích.
  //  - V prvních dvou letech (rok 0 a 1) je odkupné nula.
  //  - Při nulové nebo záporné rezervě je odkupné nula.
  //  - Jinak rezerva snížená o srážku (v bazických bodech),
  //    zaokrouhleno na haléře DOLŮ.
  function Odkupne(rezervaHalere: int, rok: nat, srazkaBp: int): int
    requires 0 <= srazkaBp <= 10000
  {
    if rok < 2 || rezervaHalere <= 0 then 0
    else (rezervaHalere * (10000 - srazkaBp)) / 10000
  }

  // Česky: Povolený počet splátek za rok: 1, 2, 4 nebo 12.
  predicate PlatnyPocetSplatek(pocet: nat) {
    pocet == 1 || pocet == 2 || pocet == 4 || pocet == 12
  }

  // Česky: Vstup odkupného je platný, když srážka leží mezi 0 % a 100 %
  // včetně. Rezerva smí být libovolná, rok je 0 nebo více (zaručuje typ).
  predicate PlatnyVstupOdkupneho(rezervaHalere: int, rok: nat, srazkaBp: int) {
    0 <= srazkaBp <= 10000
  }

  // Česky: Vstup rozpadu do splátek je platný, když roční pojistné není
  // záporné a počet splátek je 1, 2, 4 nebo 12.
  predicate PlatnyVstupSplatek(rocniHalere: int, pocet: nat) {
    0 <= rocniHalere && PlatnyPocetSplatek(pocet)
  }

  // Česky: Součet všech splátek.
  function Soucet(s: seq<int>): int {
    if |s| == 0 then 0 else Soucet(s[..|s| - 1]) + s[|s| - 1]
  }

  // Česky: Rozpad ročního pojistného do splátek je správný, když
  //  1. splátek je přesně tolik, kolik má být,
  //  2. jejich součet se přesně rovná ročnímu pojistnému (ani haléř navíc),
  //  3. každá splátka je buď „podíl zaokrouhlený dolů“, nebo o haléř víc,
  //  4. vyšší splátky jdou první (žádná pozdější není vyšší než dřívější).
  // Specifikace neříká JAK splátky spočítat, jen co musí platit.
  predicate PlatneSplatky(s: seq<int>, rocniHalere: int, pocet: nat)
    requires pocet >= 1
  {
    && |s| == pocet
    && Soucet(s) == rocniHalere
    && (forall i :: 0 <= i < |s| ==> rocniHalere / pocet <= s[i] <= rocniHalere / pocet + 1)
    && (forall i, j :: 0 <= i < j < |s| ==> s[i] >= s[j])
  }


  // Česky: Co musí vždy platit pro odkupné – není záporné, není vyšší než
  // (nezáporná) rezerva a v prvních dvou letech je nula.
  predicate VlastnostiOdkupneho(rezervaHalere: int, rok: nat, srazkaBp: int, vysledek: int) {
    && 0 <= vysledek
    && (0 <= rezervaHalere ==> vysledek <= rezervaHalere)
    && (rok < 2 ==> vysledek == 0)
  }
}
