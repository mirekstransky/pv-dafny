// FORMÁLNÍ SPECIFIKACE – základní pojmy
// Zdroj: specifikace/00-umrtnostni-tabulka.md
//
// Tento soubor je přepis české specifikace do jazyka, kterému rozumí stroj.
// Nic se tu nepočítá „chytře“: funkce jsou zapsané tak, aby šly porovnat
// se vzorcem ve specifikaci řádek po řádku.

module Zaklady {

  // Česky: Úmrtnostní tabulka přichází jako celá čísla „počet zemřelých
  // na 100 000“. Je platná, když není prázdná, každá hodnota leží mezi
  // 0 a 100 000 a poslední věk má hodnotu 100 000 (jistá smrt).
  // (specifikace 00, oddíl „Pravidla pro tabulku“)
  // Pravidlo „věky jdou od 0 po jedné bez mezer“ je splněné tím, že
  // tabulka je posloupnost: pozice v ní je věk. Že tomu odpovídá soubor
  // s daty, hlídá načítání CSV v ruční fasádě (UmrtnostniTabulka.NactiCsv).
  predicate PlatnyVstupTabulky(qNa100000: seq<int>) {
    && |qNa100000| >= 1
    && (forall i :: 0 <= i < |qNa100000| ==> 0 <= qNa100000[i] <= 100000)
    && qNa100000[|qNa100000| - 1] == 100000
  }

  // Česky: q_x jako přesný zlomek, tedy hodnota z tabulky dělená 100 000.
  function Tabulka(qNa100000: seq<int>): seq<real> {
    seq(|qNa100000|, i requires 0 <= i < |qNa100000| => qNa100000[i] as real / 100000.0)
  }

  // Česky: Totéž pravidlo pro tabulku převedenou na zlomky:
  // každé q_x je pravděpodobnost (0 až 1) a poslední je 1.
  predicate PlatnaTabulka(q: seq<real>) {
    && |q| >= 1
    && (forall i :: 0 <= i < |q| ==> 0.0 <= q[i] <= 1.0)
    && q[|q| - 1] == 1.0
  }

  // Česky: Diskontní faktor v = 1 / (1 + i). Úroková míra je zadaná
  // v bazických bodech (1 bod = 0,01 %), takže i = urokBp / 10 000.
  function Diskont(urokBp: int): real
    requires 0 <= urokBp
  {
    10000.0 / (10000.0 + urokBp as real)
  }

  // Česky: v^n (v krát v krát … n-krát).
  function Mocnina(v: real, n: nat): real {
    if n == 0 then 1.0 else v * Mocnina(v, n - 1)
  }

  // Česky: Pravděpodobnost, že osoba ve věku x přežije k let:
  //   k_p_x = (1 − q_x) · (1 − q_{x+1}) · … · (1 − q_{x+k−1})
  function Doziti(q: seq<real>, x: nat, k: nat): real
    requires x + k <= |q|
  {
    if k == 0 then 1.0 else Doziti(q, x, k - 1) * (1.0 - q[x + k - 1])
  }

  // Česky: Zaokrouhlení na celé haléře matematicky – od poloviny nahoru.
  // (Částky jsou v celém pilotu vedené v haléřích.)
  function ZaokrouhliNaHalere(x: real): int {
    (x + 0.5).Floor
  }

  // ---------------------------------------------------------------------
  // Pomocná tvrzení, která formální specifikace potřebuje, aby byla
  // dobře definovaná (například aby šlo dělit). Nejsou to pravidla od
  // matematika, jsou to důsledky pravidel výše a stroj je ověřuje.
  // ---------------------------------------------------------------------

  lemma NezapornySoucin(a: real, b: real)
    requires 0.0 <= a
    requires 0.0 <= b
    ensures 0.0 <= a * b
  {
  }

  lemma SoucinNeprevysiCinitel(a: real, b: real)
    requires 0.0 <= a
    requires 0.0 <= b <= 1.0
    ensures a * b <= a
  {
    var zbytek := a * (1.0 - b);
    NezapornySoucin(a, 1.0 - b);
    assert zbytek == a - a * b;
  }

  lemma SoucinPravdepodobnosti(a: real, b: real)
    requires 0.0 <= a <= 1.0
    requires 0.0 <= b <= 1.0
    ensures 0.0 <= a * b <= 1.0
    ensures a * b <= a
    ensures a * b <= b
  {
    NezapornySoucin(a, b);
    SoucinNeprevysiCinitel(a, b);
    SoucinNeprevysiCinitel(b, a);
    assert b * a == a * b;
  }

  lemma TabulkaJePlatna(qNa100000: seq<int>)
    requires PlatnyVstupTabulky(qNa100000)
    ensures PlatnaTabulka(Tabulka(qNa100000))
    ensures |Tabulka(qNa100000)| == |qNa100000|
  {
  }

  lemma DiskontJeMeziNulouAJednou(urokBp: int)
    requires 0 <= urokBp
    ensures 0.0 < Diskont(urokBp) <= 1.0
  {
  }

  lemma MocninaJeNezaporna(v: real, n: nat)
    requires 0.0 <= v
    ensures 0.0 <= Mocnina(v, n)
  {
  }

  lemma DozitiJePravdepodobnost(q: seq<real>, x: nat, k: nat)
    requires PlatnaTabulka(q)
    requires x + k <= |q|
    ensures 0.0 <= Doziti(q, x, k) <= 1.0
  {
    if k > 0 {
      DozitiJePravdepodobnost(q, x, k - 1);
      SoucinPravdepodobnosti(Doziti(q, x, k - 1), 1.0 - q[x + k - 1]);
    }
  }
}
