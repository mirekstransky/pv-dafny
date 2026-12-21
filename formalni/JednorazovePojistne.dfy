// FORMÁLNÍ SPECIFIKACE – jednorázové netto pojistné smíšeného pojištění
// Zdroj: specifikace/01-jednorazove-pojistne.md

module JednorazovePojistneSpec {
  import opened Zaklady

  // Česky: Současná hodnota plnění 1 Kč, pokud pojištěný zemře v k-tém
  // roce pojištění (k = 1 … n). Plnění se vyplácí na konci roku úmrtí:
  //   v^k · (k−1)_p_x · q_{x+k−1}
  function PlneniPriSmrti(q: seq<real>, v: real, x: nat, k: nat): real
    requires 1 <= k
    requires x + k <= |q|
  {
    Mocnina(v, k) * Doziti(q, x, k - 1) * q[x + k - 1]
  }

  // Česky: Součet plnění při smrti přes všechny roky 1 … n.
  function SoucetPlneniPriSmrti(q: seq<real>, v: real, x: nat, n: nat): real
    requires x + n <= |q|
  {
    if n == 0 then 0.0
    else SoucetPlneniPriSmrti(q, v, x, n - 1) + PlneniPriSmrti(q, v, x, n)
  }

  // Česky: Současná hodnota plnění 1 Kč při dožití konce pojištění:
  //   v^n · n_p_x
  function PlneniPriDoziti(q: seq<real>, v: real, x: nat, n: nat): real
    requires x + n <= |q|
  {
    Mocnina(v, n) * Doziti(q, x, n)
  }

  // Česky: Hodnota smíšeného pojištění na 1 Kč pojistné částky
  // (v učebnicích A_{x:n}) = plnění při smrti + plnění při dožití.
  function Hodnota(q: seq<real>, v: real, x: nat, n: nat): real
    requires x + n <= |q|
  {
    SoucetPlneniPriSmrti(q, v, x, n) + PlneniPriDoziti(q, v, x, n)
  }

  // Česky: Povolené vstupy – platná tabulka, nezáporná úroková míra,
  // doba aspoň 1 rok, věk na konci pojištění se vejde do tabulky,
  // pojistná částka není záporná.
  predicate PlatnyVstup(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int) {
    && PlatnyVstupTabulky(qNa100000)
    && 0 <= urokBp
    && 1 <= doba
    && vek + doba <= |qNa100000|
    && 0 <= castkaHalere
  }

  // Česky: Jednorázové netto pojistné v haléřích
  //   = pojistná částka · A_{x:n}, zaokrouhleno na haléře od poloviny nahoru.
  function Halere(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int): int
    requires PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
  {
    ZaokrouhliNaHalere(
      castkaHalere as real * Hodnota(Tabulka(qNa100000), Diskont(urokBp), vek, doba))
  }


  // Česky: Co musí vždy platit – pojistné není záporné a není vyšší než
  // pojistná částka. Stroj dokazuje, že to pro každý platný vstup splňuje
  // hodnota funkce Halere.
  predicate Vlastnosti(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int, vysledek: int) {
    0 <= vysledek <= castkaHalere
  }
}
