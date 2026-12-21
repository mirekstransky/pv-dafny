// IMPLEMENTACE – současná hodnota dočasného důchodu placeného ročně předem
// Specifikace: formalni/DocasnyDuchod.dfy
//
// Důchod ä se počítá odzadu jedním krokem za rok (KrokDuchodu), ne sumou.
// Stroj ověřuje, že výsledek je pro všechny platné vstupy totéž co suma.

module DocasnyDuchod {
  import opened Zaklady
  import opened Algebra
  import opened Lemmata
  import opened DocasnyDuchodLemmata
  import RS = RezervaSpec
  import Spec = DocasnyDuchodSpec

  method Vypocti(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, duchodHalere: int)
    returns (pvHalere: int)
    requires Spec.PlatnyVstup(qNa100000, urokBp, vek, doba, duchodHalere)
    ensures pvHalere == Spec.Halere(qNa100000, urokBp, vek, doba, duchodHalere)
    // Co musí vždy platit: není nižší než jedna roční výplata,
    ensures duchodHalere <= pvHalere
    // a není vyšší než n výplat.
    ensures pvHalere <= doba * duchodHalere
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var q := Tabulka(qNa100000);
    var v := Diskont(urokBp);

    var a := 0.0;
    var t := doba;
    while t > 0
      invariant 0 <= t <= doba
      invariant a == RS.Duchod(q, v, vek + t, doba - t)
    {
      t := t - 1;
      DuchodRekurze(q, v, vek + t, doba - t);
      a := KrokDuchodu(v, q[vek + t], a);
    }

    RS.DuchodJeAsponJedna(q, v, vek, doba);
    DuchodNeniVetsiNezDoba(q, v, vek, doba);
    var d := duchodHalere as real;
    SoucinVMezich(d, a, doba as real);
    assert doba as real * d == (doba * duchodHalere) as real;
    ZaokrouhleniZdola(d * a, duchodHalere);
    ZaokrouhleniVMezich(d * a, doba * duchodHalere);
    pvHalere := ZaokrouhliNaHalere(d * a);
  }
}
