// IMPLEMENTACE – jednorázové netto pojistné dočasného pojištění pro případ smrti
// Specifikace: formalni/DocasnePojisteniProPripadSmrti.dfy
//
// Specifikace je suma přes všechny roky. Implementace jde odzadu a každý
// rok udělá jeden krok:  A1 := v · q + v · p · A1   (funkce KrokHodnotySmrti).
// Stroj ověřuje, že výsledek je pro VŠECHNY platné vstupy stejný jako suma.

module DocasnePojisteniProPripadSmrti {
  import opened Zaklady
  import opened DocasnePojisteniProPripadSmrtiLemmata
  import JP = JednorazovePojistneSpec
  import Spec = DocasnePojisteniProPripadSmrtiSpec

  method Vypocti(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int)
    returns (pojistneHalere: int)
    requires Spec.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    // Výsledek se rovná specifikaci:
    ensures pojistneHalere == Spec.Halere(qNa100000, urokBp, vek, doba, castkaHalere)
    // Co musí vždy platit: pojistné není záporné.
    ensures 0 <= pojistneHalere
    // Co musí vždy platit: pojistné není vyšší než pojistné smíšeného
    // pojištění (specifikace 01) se stejnými vstupy.
    ensures pojistneHalere <= JP.Halere(qNa100000, urokBp, vek, doba, castkaHalere)
  {
    var q := Tabulka(qNa100000);
    var v := Diskont(urokBp);

    HodnotaSmrtiNaKonci(q, v, vek + doba);
    var a := 0.0;
    var t := doba;
    while t > 0
      invariant 0 <= t <= doba
      invariant a == Spec.Hodnota(q, v, vek + t, doba - t)
    {
      t := t - 1;
      HodnotaSmrtiRekurze(q, v, vek + t, doba - t);
      a := KrokHodnotySmrti(v, q[vek + t], a);
    }

    PojistneVMezichSmiseneho(qNa100000, urokBp, vek, doba, castkaHalere);
    pojistneHalere := ZaokrouhliNaHalere(castkaHalere as real * a);
  }
}
