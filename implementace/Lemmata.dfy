// IMPLEMENTACE – pomocná tvrzení (lemmata)
//
// Tady je „matematika navíc“, kterou potřebuje důkaz: že sumu ze
// specifikace lze počítat po jednom roce odzadu. Každé tvrzení ověřuje
// stroj; nic se tu nepředpokládá bez důkazu.

// Čistá algebra: úpravy výrazů bez vazby na pojistnou matematiku.
// Každé tvrzení je malé a samostatné, aby ho stroj ověřil spolehlivě.
module Algebra {
  import opened Zaklady

  // Jeden krok výpočtu odzadu. Implementace volá přesně tyto dvě funkce.

  // A_{x:n} z A_{x+1:n−1}:   v · ( q_x + p_x · A_další )
  opaque function KrokHodnoty(v: real, qx: real, dalsi: real): real {
    v * (qx + (1.0 - qx) * dalsi)
  }

  // ä_{x:n} z ä_{x+1:n−1}:   1 + v · p_x · ä_další
  opaque function KrokDuchodu(v: real, qx: real, dalsi: real): real {
    1.0 + v * (1.0 - qx) * dalsi
  }

  // Posun o rok:   v · p_x · (hodnota pro osobu o rok starší)
  opaque function Posun(v: real, qx: real, dalsi: real): real {
    v * (1.0 - qx) * dalsi
  }

  lemma PosunNuly(v: real, qx: real)
    ensures Posun(v, qx, 0.0) == 0.0
  {
    reveal Posun();
  }

  lemma AlgebraDoziti(p: real, d: real, r: real, dPred: real, dDalsi: real)
    requires dPred == p * d
    requires dDalsi == d * r
    ensures dPred * r == p * dDalsi
  {
  }

  lemma AlgebraPlneniPriSmrti(v: real, m: real, qx: real, d: real, u: real,
                              mocnina: real, doziti: real, dalsi: real)
    requires mocnina == v * m
    requires doziti == (1.0 - qx) * d
    requires dalsi == m * d * u
    ensures mocnina * doziti * u == Posun(v, qx, dalsi)
  {
    reveal Posun();
  }

  lemma AlgebraPlneniPriDoziti(v: real, m: real, qx: real, d: real,
                               mocnina: real, doziti: real, dalsi: real)
    requires mocnina == v * m
    requires doziti == (1.0 - qx) * d
    requires dalsi == m * d
    ensures mocnina * doziti == Posun(v, qx, dalsi)
  {
    reveal Posun();
  }

  lemma AlgebraSouctu(v: real, qx: real, s: real, z: real,
                      soucetPred: real, plneni: real, soucetDalsi: real)
    requires soucetPred == v * qx + Posun(v, qx, s)
    requires plneni == Posun(v, qx, z)
    requires soucetDalsi == s + z
    ensures soucetPred + plneni == v * qx + Posun(v, qx, soucetDalsi)
  {
    reveal Posun();
  }

  lemma AlgebraHodnoty(v: real, qx: real, s: real, e: real,
                       soucet: real, doziti: real, dalsi: real)
    requires soucet == v * qx + Posun(v, qx, s)
    requires doziti == Posun(v, qx, e)
    requires dalsi == s + e
    ensures soucet + doziti == KrokHodnoty(v, qx, dalsi)
  {
    reveal Posun();
    reveal KrokHodnoty();
  }

  lemma AlgebraDuchodu(v: real, qx: real, a: real, m: real, d: real,
                       duchodPred: real, mocnina: real, doziti: real, dalsi: real)
    requires duchodPred == KrokDuchodu(v, qx, a)
    requires mocnina == v * m
    requires doziti == (1.0 - qx) * d
    requires dalsi == a + m * d
    ensures duchodPred + mocnina * doziti == KrokDuchodu(v, qx, dalsi)
  {
    reveal KrokDuchodu();
  }

  lemma KrokDuchoduZNuly(v: real, qx: real)
    ensures KrokDuchodu(v, qx, 0.0) == 1.0
  {
    reveal KrokDuchodu();
  }

  lemma KrokHodnotyVMezich(v: real, qx: real, dalsi: real)
    requires 0.0 <= v <= 1.0
    requires 0.0 <= qx <= 1.0
    requires 0.0 <= dalsi <= 1.0
    ensures 0.0 <= KrokHodnoty(v, qx, dalsi) <= 1.0
  {
    reveal KrokHodnoty();
    var p := 1.0 - qx;
    SoucinPravdepodobnosti(p, dalsi);
    var w := qx + p * dalsi;
    assert 0.0 <= w <= 1.0;
    SoucinPravdepodobnosti(v, w);
    assert KrokHodnoty(v, qx, dalsi) == v * w;
  }
}

// Tvrzení o funkcích ze specifikace. Úpravy součinů dodává výslovně
// vždy některé tvrzení z modulu Algebra.
module Lemmata {
  import opened Zaklady
  import opened Algebra
  import JP = JednorazovePojistneSpec
  import RS = RezervaSpec

  lemma MocninaJedna(v: real)
    ensures Mocnina(v, 1) == v
  {
    assert Mocnina(v, 0) == 1.0;
  }

  // k_p_x = p_x · (k−1)_p_{x+1}
  lemma DozitiPosun(q: seq<real>, x: nat, k: nat)
    requires 1 <= k
    requires x + k <= |q|
    ensures Doziti(q, x, k) == (1.0 - q[x]) * Doziti(q, x + 1, k - 1)
  {
    if k == 1 {
      assert Doziti(q, x, 0) == 1.0;
      assert Doziti(q, x + 1, 0) == 1.0;
    } else {
      DozitiPosun(q, x, k - 1);
      assert Doziti(q, x + 1, k - 1) == Doziti(q, x + 1, k - 2) * (1.0 - q[x + k - 1]);
      AlgebraDoziti(1.0 - q[x], Doziti(q, x + 1, k - 2), 1.0 - q[x + k - 1],
                    Doziti(q, x, k - 1), Doziti(q, x + 1, k - 1));
    }
  }

  // Plnění při smrti v k-tém roce = v · p_x · (plnění při smrti
  // v (k−1)-ním roce pro osobu o rok starší).
  lemma PlneniPriSmrtiPosun(q: seq<real>, v: real, x: nat, k: nat)
    requires 2 <= k
    requires x + k <= |q|
    ensures JP.PlneniPriSmrti(q, v, x, k)
         == Posun(v, q[x], JP.PlneniPriSmrti(q, v, x + 1, k - 1))
  {
    DozitiPosun(q, x, k - 1);
    assert Mocnina(v, k) == v * Mocnina(v, k - 1);
    AlgebraPlneniPriSmrti(v, Mocnina(v, k - 1), q[x], Doziti(q, x + 1, k - 2), q[x + k - 1],
                          Mocnina(v, k), Doziti(q, x, k - 1),
                          JP.PlneniPriSmrti(q, v, x + 1, k - 1));
  }

  lemma PlneniPriDozitiPosun(q: seq<real>, v: real, x: nat, n: nat)
    requires 1 <= n
    requires x + n <= |q|
    ensures JP.PlneniPriDoziti(q, v, x, n)
         == Posun(v, q[x], JP.PlneniPriDoziti(q, v, x + 1, n - 1))
  {
    DozitiPosun(q, x, n);
    assert Mocnina(v, n) == v * Mocnina(v, n - 1);
    AlgebraPlneniPriDoziti(v, Mocnina(v, n - 1), q[x], Doziti(q, x + 1, n - 1),
                           Mocnina(v, n), Doziti(q, x, n),
                           JP.PlneniPriDoziti(q, v, x + 1, n - 1));
  }

  lemma SoucetPlneniPosun(q: seq<real>, v: real, x: nat, n: nat)
    requires 1 <= n
    requires x + n <= |q|
    ensures JP.SoucetPlneniPriSmrti(q, v, x, n)
         == v * q[x] + Posun(v, q[x], JP.SoucetPlneniPriSmrti(q, v, x + 1, n - 1))
  {
    if n == 1 {
      MocninaJedna(v);
      assert Doziti(q, x, 0) == 1.0;
      assert JP.SoucetPlneniPriSmrti(q, v, x, 0) == 0.0;
      assert JP.SoucetPlneniPriSmrti(q, v, x + 1, 0) == 0.0;
      assert JP.PlneniPriSmrti(q, v, x, 1) == v * 1.0 * q[x];
      PosunNuly(v, q[x]);
    } else {
      SoucetPlneniPosun(q, v, x, n - 1);
      PlneniPriSmrtiPosun(q, v, x, n);
      assert JP.SoucetPlneniPriSmrti(q, v, x, n)
          == JP.SoucetPlneniPriSmrti(q, v, x, n - 1) + JP.PlneniPriSmrti(q, v, x, n);
      assert JP.SoucetPlneniPriSmrti(q, v, x + 1, n - 1)
          == JP.SoucetPlneniPriSmrti(q, v, x + 1, n - 2) + JP.PlneniPriSmrti(q, v, x + 1, n - 1);
      AlgebraSouctu(v, q[x],
                    JP.SoucetPlneniPriSmrti(q, v, x + 1, n - 2),
                    JP.PlneniPriSmrti(q, v, x + 1, n - 1),
                    JP.SoucetPlneniPriSmrti(q, v, x, n - 1),
                    JP.PlneniPriSmrti(q, v, x, n),
                    JP.SoucetPlneniPriSmrti(q, v, x + 1, n - 1));
    }
  }

  // A_{x:n} = v · ( q_x + p_x · A_{x+1:n−1} )
  // Díky tomu lze hodnotu pojištění počítat odzadu, rok po roce.
  lemma HodnotaRekurze(q: seq<real>, v: real, x: nat, n: nat)
    requires 1 <= n
    requires x + n <= |q|
    ensures JP.Hodnota(q, v, x, n)
         == KrokHodnoty(v, q[x], JP.Hodnota(q, v, x + 1, n - 1))
  {
    SoucetPlneniPosun(q, v, x, n);
    PlneniPriDozitiPosun(q, v, x, n);
    AlgebraHodnoty(v, q[x],
                   JP.SoucetPlneniPriSmrti(q, v, x + 1, n - 1),
                   JP.PlneniPriDoziti(q, v, x + 1, n - 1),
                   JP.SoucetPlneniPriSmrti(q, v, x, n),
                   JP.PlneniPriDoziti(q, v, x, n),
                   JP.Hodnota(q, v, x + 1, n - 1));
  }

  lemma HodnotaNaKonci(q: seq<real>, v: real, x: nat)
    requires x <= |q|
    ensures JP.Hodnota(q, v, x, 0) == 1.0
  {
    assert Mocnina(v, 0) == 1.0;
    assert Doziti(q, x, 0) == 1.0;
  }

  // Hodnota pojištění na 1 Kč je vždy mezi 0 a 1:
  // pojistné nikdy nepřesáhne pojistnou částku.
  lemma HodnotaVMezich(q: seq<real>, v: real, x: nat, n: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v <= 1.0
    requires x + n <= |q|
    ensures 0.0 <= JP.Hodnota(q, v, x, n) <= 1.0
    decreases n
  {
    if n == 0 {
      HodnotaNaKonci(q, v, x);
    } else {
      HodnotaVMezich(q, v, x + 1, n - 1);
      HodnotaRekurze(q, v, x, n);
      assert 0.0 <= q[x] <= 1.0;
      KrokHodnotyVMezich(v, q[x], JP.Hodnota(q, v, x + 1, n - 1));
    }
  }

  // ä_{x:n} = 1 + v · p_x · ä_{x+1:n−1}
  lemma DuchodRekurze(q: seq<real>, v: real, x: nat, n: nat)
    requires 1 <= n
    requires x + n <= |q|
    ensures RS.Duchod(q, v, x, n)
         == KrokDuchodu(v, q[x], RS.Duchod(q, v, x + 1, n - 1))
  {
    if n == 1 {
      assert RS.Duchod(q, v, x, 0) == 0.0;
      assert RS.Duchod(q, v, x + 1, 0) == 0.0;
      assert Mocnina(v, 0) == 1.0;
      assert Doziti(q, x, 0) == 1.0;
      assert RS.Duchod(q, v, x, 1) == 1.0;
      KrokDuchoduZNuly(v, q[x]);
    } else {
      DuchodRekurze(q, v, x, n - 1);
      DozitiPosun(q, x, n - 1);
      assert Mocnina(v, n - 1) == v * Mocnina(v, n - 2);
      assert RS.Duchod(q, v, x, n)
          == RS.Duchod(q, v, x, n - 1) + Mocnina(v, n - 1) * Doziti(q, x, n - 1);
      assert RS.Duchod(q, v, x + 1, n - 1)
          == RS.Duchod(q, v, x + 1, n - 2) + Mocnina(v, n - 2) * Doziti(q, x + 1, n - 2);
      AlgebraDuchodu(v, q[x],
                     RS.Duchod(q, v, x + 1, n - 2),
                     Mocnina(v, n - 2),
                     Doziti(q, x + 1, n - 2),
                     RS.Duchod(q, v, x, n - 1),
                     Mocnina(v, n - 1),
                     Doziti(q, x, n - 1),
                     RS.Duchod(q, v, x + 1, n - 1));
    }
  }

  lemma ZaokrouhleniCelehoCisla(c: int)
    ensures ZaokrouhliNaHalere(c as real) == c
  {
  }

  // Zaokrouhlení čísla mezi 0 a c (c celé) zůstane mezi 0 a c.
  lemma ZaokrouhleniVMezich(x: real, c: int)
    requires 0.0 <= x <= c as real
    ensures 0 <= ZaokrouhliNaHalere(x) <= c
  {
  }

  // V_0 = 0: na počátku se budoucí plnění a budoucí pojistné rovnají
  // (princip ekvivalence).
  lemma RezervaNaPocatkuJeNula(q: seq<real>, v: real, x: nat, n: nat, castka: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= n
    requires x + n <= |q|
    ensures RS.RezervaVRoce(q, v, x, n, castka, 0) == 0.0
  {
    RS.DuchodJeAsponJedna(q, v, x, n);
    var a := castka * JP.Hodnota(q, v, x, n);
    var d := RS.Duchod(q, v, x, n);
    assert (a / d) * d == a;
  }

  // V_n = S: na konci smíšeného pojištění je rezerva rovna pojistné částce.
  lemma RezervaNaKonciJeCastka(q: seq<real>, v: real, x: nat, n: nat, castka: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= n
    requires x + n <= |q|
    ensures RS.RezervaVRoce(q, v, x, n, castka, n) == castka
  {
    HodnotaNaKonci(q, v, x + n);
    assert RS.Duchod(q, v, x + n, 0) == 0.0;
  }
}
