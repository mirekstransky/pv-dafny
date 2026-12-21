// FORMÁLNÍ SPECIFIKACE – běžné netto pojistné a netto rezerva
// Zdroj: specifikace/02-rezerva.md

module RezervaSpec {
  import opened Zaklady
  import JP = JednorazovePojistneSpec

  // Česky: Současná hodnota důchodu 1 Kč placeného předlhůtně (na začátku
  // každého roku), dokud pojištěný žije, nejdéle n let (v učebnicích ä_{x:n}):
  //   součet přes k = 0 … n−1 z  v^k · k_p_x
  function Duchod(q: seq<real>, v: real, x: nat, n: nat): real
    requires x + n <= |q|
  {
    if n == 0 then 0.0
    else Duchod(q, v, x, n - 1) + Mocnina(v, n - 1) * Doziti(q, x, n - 1)
  }

  // Pomocné tvrzení: důchod na aspoň jeden rok je aspoň 1 (první splátka
  // je jistá), takže jím lze dělit. Ověřuje stroj.
  lemma DuchodJeAsponJedna(q: seq<real>, v: real, x: nat, n: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= n
    requires x + n <= |q|
    ensures 1.0 <= Duchod(q, v, x, n)
  {
    if n == 1 {
      assert Duchod(q, v, x, 0) == 0.0;
      assert Mocnina(v, 0) == 1.0;
      assert Doziti(q, x, 0) == 1.0;
    } else {
      DuchodJeAsponJedna(q, v, x, n - 1);
      MocninaJeNezaporna(v, n - 1);
      DozitiJePravdepodobnost(q, x, n - 1);
      NezapornySoucin(Mocnina(v, n - 1), Doziti(q, x, n - 1));
    }
  }

  // Česky: Běžné roční netto pojistné (placené předlhůtně po celou dobu):
  //   P = S · A_{x:n} / ä_{x:n}        (princip ekvivalence)
  function RocniPojistne(q: seq<real>, v: real, x: nat, n: nat, castka: real): real
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= n
    requires x + n <= |q|
  {
    DuchodJeAsponJedna(q, v, x, n);
    castka * JP.Hodnota(q, v, x, n) / Duchod(q, v, x, n)
  }

  // Česky: Netto rezerva na konci t-tého roku (t = 0 … n), prospektivně:
  //   V_t = S · A_{x+t : n−t}  −  P · ä_{x+t : n−t}
  // tedy současná hodnota budoucích plnění minus současná hodnota
  // budoucího pojistného.
  function RezervaVRoce(q: seq<real>, v: real, x: nat, n: nat, castka: real, t: nat): real
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= n
    requires x + n <= |q|
    requires t <= n
  {
    castka * JP.Hodnota(q, v, x + t, n - t)
      - RocniPojistne(q, v, x, n, castka) * Duchod(q, v, x + t, n - t)
  }

  // Česky: Roční netto pojistné v haléřích, zaokrouhleno od poloviny nahoru.
  function RocniPojistneHalere(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int): int
    requires JP.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    ZaokrouhliNaHalere(
      RocniPojistne(Tabulka(qNa100000), Diskont(urokBp), vek, doba, castkaHalere as real))
  }

  // Česky: Rezerva v haléřích na konci roku t, zaokrouhleno od poloviny
  // nahoru. Počítá se z NEzaokrouhleného ročního pojistného.
  function RezervaHalere(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int, t: nat): int
    requires JP.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    requires t <= doba
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    ZaokrouhliNaHalere(
      RezervaVRoce(Tabulka(qNa100000), Diskont(urokBp), vek, doba, castkaHalere as real, t))
  }


  // Česky: Co musí vždy platit pro průběh rezervy – V_0 = 0 (na počátku se
  // plnění a pojistné rovnají) a V_n = S (na konci pojistné doby je rezerva
  // rovna pojistné částce).
  predicate VlastnostiPrubehu(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int, vysledek: seq<int>) {
    |vysledek| == doba + 1 && vysledek[0] == 0 && vysledek[doba] == castkaHalere
  }
}
