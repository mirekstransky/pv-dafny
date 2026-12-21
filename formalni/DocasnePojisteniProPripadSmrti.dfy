// FORMÁLNÍ SPECIFIKACE – jednorázové netto pojistné dočasného pojištění
// pro případ smrti
// Zdroj: specifikace/04-docasne-pojisteni-pro-pripad-smrti.md
//
// Značení jako ve zdroji: x věk, n pojistná doba, v diskontní faktor,
// S pojistná částka. Zdroj říká, že vzorec je „první část vzorce ze
// specifikace 01 (bez plnění při dožití)“, proto se tu součet plnění při
// smrti nepíše znovu, ale bere se z formální specifikace 01.

module DocasnePojisteniProPripadSmrtiSpec {
  import opened Zaklady
  import JP = JednorazovePojistneSpec

  // Česky: Hodnota dočasného pojištění pro případ smrti na 1 Kč pojistné
  // částky (ve zdroji A1):
  //   A1 = součet přes k = 1 … n z  v^k · (k−1)_p_x · q_{x+k−1}
  // Je to součet plnění při smrti ze specifikace 01. Plnění při dožití
  // se nepřičítá: kdo se konce pojistné doby dožije, nedostane nic.
  function Hodnota(q: seq<real>, v: real, x: nat, n: nat): real
    requires x + n <= |q|
  {
    JP.SoucetPlneniPriSmrti(q, v, x, n)
  }

  // Česky: Povolené vstupy jsou stejné jako ve specifikaci 01 – platná
  // tabulka, věk 0 nebo více, doba aspoň 1 rok, věk + doba nepřesáhne
  // počet věků v tabulce, úroková míra není záporná, pojistná částka
  // není záporná.
  predicate PlatnyVstup(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int) {
    JP.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
  }

  // Česky: Jednorázové netto pojistné v haléřích
  //   JNP = S · A1, zaokrouhleno matematicky na haléře (od poloviny nahoru).
  // Do vzorce se dosadí tabulka jako zlomky, diskont z úrokové míry
  // a pojistná částka v haléřích.
  function Halere(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int): int
    requires PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
  {
    ZaokrouhliNaHalere(
      castkaHalere as real * Hodnota(Tabulka(qNa100000), Diskont(urokBp), vek, doba))
  }


  // Česky: Co musí vždy platit – pojistné není záporné a není vyšší než
  // pojistné smíšeného pojištění (specifikace 01) se stejnými vstupy.
  // (Doplněno při zavedení položky `vlastnosti` v manifestu; agent měl tytéž
  // vlastnosti jako `ensures` své metody.)
  predicate Vlastnosti(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int, vysledek: int)
    requires PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
  {
    0 <= vysledek <= JP.Halere(qNa100000, urokBp, vek, doba, castkaHalere)
  }
}
