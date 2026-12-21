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
}
