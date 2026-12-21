// IMPLEMENTACE – pomocná tvrzení pro dočasný důchod

module DocasnyDuchodLemmata {
  import opened Zaklady
  import RS = RezervaSpec

  // ä_{x:n} není vyšší než n: každý z n sčítanců je mezi 0 a 1.
  lemma DuchodNeniVetsiNezDoba(q: seq<real>, v: real, x: nat, n: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v <= 1.0
    requires x + n <= |q|
    ensures RS.Duchod(q, v, x, n) <= n as real
  {
    if n > 0 {
      DuchodNeniVetsiNezDoba(q, v, x, n - 1);
      DozitiJePravdepodobnost(q, x, n - 1);
      MocninaJeMezi(v, n - 1);
      SoucinPravdepodobnosti(Mocnina(v, n - 1), Doziti(q, x, n - 1));
    }
  }

  lemma MocninaJeMezi(v: real, n: nat)
    requires 0.0 <= v <= 1.0
    ensures 0.0 <= Mocnina(v, n) <= 1.0
  {
    if n > 0 {
      MocninaJeMezi(v, n - 1);
      SoucinPravdepodobnosti(v, Mocnina(v, n - 1));
    }
  }

  // Zaokrouhlení nikdy nevyjde pod celé číslo, které x dosahuje.
  lemma ZaokrouhleniZdola(x: real, c: int)
    requires c as real <= x
    ensures c <= ZaokrouhliNaHalere(x)
  {
  }

  // D ≤ D·ä ≤ n·D pro 1 ≤ ä ≤ n, D ≥ 0.
  lemma SoucinVMezich(d: real, a: real, n: real)
    requires 0.0 <= d
    requires 1.0 <= a <= n
    ensures d <= d * a <= n * d
  {
    assert d * a - d == d * (a - 1.0);
    NezapornySoucin(d, a - 1.0);
    assert n * d - d * a == d * (n - a);
    NezapornySoucin(d, n - a);
  }

  // Zaokrouhlení nikdy nevyjde nad celé číslo, které x nepřesahuje.
  lemma ZaokrouhleniShora(x: real, c: int)
    requires x <= c as real
    ensures ZaokrouhliNaHalere(x) <= c
  {
  }

  // Součin dvou celých čísel převedený na reálné číslo je součin reálných.
  lemma SoucinCelychJakoRealny(m: int, k: int)
    ensures (m * k) as real == m as real * k as real
  {
  }

  // Meze výsledku v haléřích: D ≤ zaokrouhlené D·ä ≤ n·D pro 1 ≤ ä ≤ n.
  // Všechny součiny jsou jen tady; metoda z tvrzení čte hotové nerovnosti
  // mezi celými čísly.
  lemma MezeVysledku(duchodHalere: int, a: real, doba: nat)
    requires 0 <= duchodHalere
    requires 1.0 <= a <= doba as real
    ensures duchodHalere <= ZaokrouhliNaHalere(duchodHalere as real * a) <= doba * duchodHalere
  {
    var d := duchodHalere as real;
    var x := d * a;
    SoucinVMezich(d, a, doba as real);
    assert d <= x <= doba as real * d;
    SoucinCelychJakoRealny(doba, duchodHalere);
    assert x <= (doba * duchodHalere) as real;
    ZaokrouhleniZdola(x, duchodHalere);
    ZaokrouhleniShora(x, doba * duchodHalere);
  }
}
