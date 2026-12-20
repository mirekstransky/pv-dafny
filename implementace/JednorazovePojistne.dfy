// IMPLEMENTACE – jednorázové netto pojistné smíšeného pojištění
// Specifikace: formalni/JednorazovePojistne.dfy
//
// Specifikace je suma přes všechny roky. Implementace jde odzadu a každý
// rok udělá jeden krok:  A := v · (q + p · A)   (funkce KrokHodnoty).
// Stroj ověřuje, že výsledek je pro VŠECHNY platné vstupy stejný jako suma.

module JednorazovePojistne {
  import opened Zaklady
  import opened Algebra
  import opened Lemmata
  import Spec = JednorazovePojistneSpec

  method Vypocti(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int)
    returns (pojistneHalere: int)
    requires Spec.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    // Výsledek se rovná specifikaci:
    ensures pojistneHalere == Spec.Halere(qNa100000, urokBp, vek, doba, castkaHalere)
    // Vlastnost navíc: pojistné je mezi nulou a pojistnou částkou.
    ensures 0 <= pojistneHalere <= castkaHalere
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var q := Tabulka(qNa100000);
    var v := Diskont(urokBp);

    HodnotaNaKonci(q, v, vek + doba);
    var a := 1.0;
    var t := doba;
    while t > 0
      invariant 0 <= t <= doba
      invariant a == Spec.Hodnota(q, v, vek + t, doba - t)
    {
      t := t - 1;
      HodnotaRekurze(q, v, vek + t, doba - t);
      a := KrokHodnoty(v, q[vek + t], a);
    }

    HodnotaVMezich(q, v, vek, doba);
    var castka := castkaHalere as real;
    NezapornySoucin(castka, a);
    SoucinNeprevysiCinitel(castka, a);
    ZaokrouhleniVMezich(castka * a, castkaHalere);
    pojistneHalere := ZaokrouhliNaHalere(castka * a);
  }
}
