// IMPLEMENTACE – pomocná tvrzení pro dočasné pojištění pro případ smrti
// Specifikace: formalni/DocasnePojisteniProPripadSmrti.dfy
//
// Tady je „matematika navíc“, kterou potřebuje důkaz: že sumu ze
// specifikace lze počítat po jednom roce odzadu a že pojistné leží mezi
// nulou a pojistným smíšeného pojištění. Každé tvrzení ověřuje stroj.

module DocasnePojisteniProPripadSmrtiLemmata {
  import opened Zaklady
  import opened Algebra
  import opened Lemmata
  import JP = JednorazovePojistneSpec
  import RC = RedukcePojistneCastkySpec
  import Spec = DocasnePojisteniProPripadSmrtiSpec

  // Jeden krok výpočtu odzadu. Implementace volá přesně tuto funkci.
  // A1_{x:n} z A1_{x+1:n−1}:   v · q_x + v · p_x · A1_další
  // Je zabalená, aby stroj mimo algebraická tvrzení neviděl součiny.
  opaque function KrokHodnotySmrti(v: real, qx: real, dalsi: real): real {
    v * qx + v * (1.0 - qx) * dalsi
  }

  // Krok výpočtu zapsaný pomocí funkce Posun ze sdílené knihovny.
  lemma AlgebraKrokuHodnotySmrti(v: real, qx: real, dalsi: real)
    ensures KrokHodnotySmrti(v, qx, dalsi) == v * qx + Posun(v, qx, dalsi)
  {
    reveal KrokHodnotySmrti();
    reveal Posun();
  }

  // Násobení nezápornou částkou zachovává pořadí:
  //   když 0 <= a <= smisene, pak 0 <= S · a <= S · smisene
  lemma AlgebraSoucinuCastky(castka: real, a: real, smisene: real)
    requires 0.0 <= castka
    requires 0.0 <= a <= smisene
    ensures 0.0 <= castka * a <= castka * smisene
  {
    NezapornySoucin(castka, a);
    SoucinRoste(castka, castka, a, smisene);
  }

  // Prázdný součet (žádný rok pojištění) je nula.
  lemma HodnotaSmrtiNaKonci(q: seq<real>, v: real, x: nat)
    requires x <= |q|
    ensures Spec.Hodnota(q, v, x, 0) == 0.0
  {
    assert JP.SoucetPlneniPriSmrti(q, v, x, 0) == 0.0;
  }

  // A1_{x:n} = v · q_x + v · p_x · A1_{x+1:n−1}
  // Díky tomu lze hodnotu pojištění počítat odzadu, rok po roce.
  lemma HodnotaSmrtiRekurze(q: seq<real>, v: real, x: nat, n: nat)
    requires 1 <= n
    requires x + n <= |q|
    ensures Spec.Hodnota(q, v, x, n)
         == KrokHodnotySmrti(v, q[x], Spec.Hodnota(q, v, x + 1, n - 1))
  {
    assert Spec.Hodnota(q, v, x, n) == JP.SoucetPlneniPriSmrti(q, v, x, n);
    assert Spec.Hodnota(q, v, x + 1, n - 1) == JP.SoucetPlneniPriSmrti(q, v, x + 1, n - 1);
    SoucetPlneniPosun(q, v, x, n);
    AlgebraKrokuHodnotySmrti(v, q[x], JP.SoucetPlneniPriSmrti(q, v, x + 1, n - 1));
  }

  // Plnění při dožití na 1 Kč (v^n · n_p_x) není záporné.
  lemma PlneniPriDozitiNeniZaporne(q: seq<real>, v: real, x: nat, n: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires x + n <= |q|
    ensures 0.0 <= JP.PlneniPriDoziti(q, v, x, n)
  {
    MocninaJeNezaporna(v, n);
    DozitiJePravdepodobnost(q, x, n);
    NezapornySoucin(Mocnina(v, n), Doziti(q, x, n));
  }

  // Hodnota dočasného pojištění pro případ smrti na 1 Kč není záporná
  // a nepřevýší hodnotu smíšeného pojištění (specifikace 01) pro tytéž
  // vstupy: smíšené pojištění má navíc nezáporné plnění při dožití.
  lemma HodnotaVMezichSmiseneho(q: seq<real>, v: real, x: nat, n: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires x + n <= |q|
    ensures 0.0 <= Spec.Hodnota(q, v, x, n) <= JP.Hodnota(q, v, x, n)
  {
    RC.SoucetPlneniPriSmrtiJeNezaporny(q, v, x, n);
    PlneniPriDozitiNeniZaporne(q, v, x, n);
    assert Spec.Hodnota(q, v, x, n) == JP.SoucetPlneniPriSmrti(q, v, x, n);
    assert JP.Hodnota(q, v, x, n)
        == JP.SoucetPlneniPriSmrti(q, v, x, n) + JP.PlneniPriDoziti(q, v, x, n);
  }

  // Co musí vždy platit (specifikace 04): pojistné není záporné a není
  // vyšší než pojistné smíšeného pojištění (specifikace 01) se stejnými
  // vstupy. Platí to pro přesné hodnoty a zaokrouhlení zachovává pořadí.
  lemma PojistneVMezichSmiseneho(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int)
    requires Spec.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    ensures 0 <= Spec.Halere(qNa100000, urokBp, vek, doba, castkaHalere)
    ensures Spec.Halere(qNa100000, urokBp, vek, doba, castkaHalere)
         <= JP.Halere(qNa100000, urokBp, vek, doba, castkaHalere)
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var q := Tabulka(qNa100000);
    var v := Diskont(urokBp);
    var castka := castkaHalere as real;
    var a := Spec.Hodnota(q, v, vek, doba);
    var smisene := JP.Hodnota(q, v, vek, doba);
    HodnotaVMezichSmiseneho(q, v, vek, doba);
    AlgebraSoucinuCastky(castka, a, smisene);
    ZaokrouhleniNezapornehoCisla(castka * a);
    ZaokrouhleniJeNeklesajici(castka * a, castka * smisene);
    assert Spec.Halere(qNa100000, urokBp, vek, doba, castkaHalere) == ZaokrouhliNaHalere(castka * a);
    assert JP.Halere(qNa100000, urokBp, vek, doba, castkaHalere) == ZaokrouhliNaHalere(castka * smisene);
  }
}
