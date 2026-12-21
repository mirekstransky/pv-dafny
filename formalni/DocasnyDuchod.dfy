// FORMÁLNÍ SPECIFIKACE – současná hodnota dočasného důchodu placeného ročně předem
// Zdroj: specifikace/09-docasny-duchod.md

module DocasnyDuchodSpec {
  import opened Zaklady
  import RS = RezervaSpec

  // Česky: Důchod ä = součet přes k = 0 … n−1 z v^k · k_p_x. Je to tentýž
  // důchod jako ve specifikaci 02, proto se jen odkazuje na RezervaSpec.Duchod
  // (nic se nekopíruje).
  function Duchod(q: seq<real>, v: real, x: nat, n: nat): real
    requires x + n <= |q|
  {
    RS.Duchod(q, v, x, n)
  }

  // Česky: Povolené vstupy – platná tabulka, úrok 0 % nebo více, věk 0 nebo
  // více, doba aspoň 1 rok, věk na konci výplat se vejde do tabulky
  // (x + n ≤ počet věků v tabulce), roční důchod 0 Kč nebo více.
  predicate PlatnyVstup(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, duchodHalere: int) {
    && PlatnyVstupTabulky(qNa100000)
    && 0 <= urokBp
    && 1 <= doba
    && vek + doba <= |qNa100000|
    && 0 <= duchodHalere
  }

  // Česky: PV = D · ä, zaokrouhleno matematicky na haléře (od poloviny
  // nahoru). Samotné ä se nezaokrouhluje.
  function Halere(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, duchodHalere: int): int
    requires PlatnyVstup(qNa100000, urokBp, vek, doba, duchodHalere)
  {
    ZaokrouhliNaHalere(
      duchodHalere as real * Duchod(Tabulka(qNa100000), Diskont(urokBp), vek, doba))
  }


  // Česky: Co musí vždy platit – současná hodnota není nižší než jedna roční
  // výplata D a není vyšší než n · D.
  // (Doplněno při zavedení položky `vlastnosti` v manifestu; agent měl tytéž
  // vlastnosti jako `ensures` své metody.)
  predicate Vlastnosti(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, duchodHalere: int, vysledek: int) {
    duchodHalere <= vysledek <= doba * duchodHalere
  }
}
