// IMPLEMENTACE – pomocná tvrzení pro tarif kapitálového životního pojištění
// Specifikace: formalni/TarifBruttoARezerva.dfy
//
// Součiny proměnných jsou jen tady: vzorce jsou zabalené do neprůhledných
// funkcí a metody v implementace/TarifBruttoARezerva.dfy z tvrzení čtou jen
// hotové rovnosti a nerovnosti.

module TarifBruttoARezervaLemmata {
  import opened Zaklady
  import Lemmata
  import JP = JednorazovePojistneSpec
  import RS = RezervaSpec
  import BS = BruttoPojistneAZillmerovanaRezervaSpec
  import Spec = TarifBruttoARezervaSpec

  // ---------------------------------------------------------------------
  // Katalog: poslední řádek s kódem
  // ---------------------------------------------------------------------

  // Když řádek i má hledaný kód a žádný pozdější řádek ho nemá, jsou sazby
  // produktu podle specifikace právě sazby z řádku i.
  lemma PosledniRadekUrcujeNaklady(katalog: seq<BS.PolozkaKatalogu>, kod: string, i: nat)
    requires i < |katalog|
    requires katalog[i].kod == kod
    requires forall j :: i < j < |katalog| ==> katalog[j].kod != kod
    ensures BS.JeVKatalogu(katalog, kod)
    ensures Spec.NakladyProduktu(katalog, kod) == katalog[i].naklady
    decreases |katalog|
  {
    assert BS.JeVKatalogu(katalog, kod);
    if katalog[|katalog| - 1].kod != kod {
      var zbytek := katalog[..|katalog| - 1];
      assert i < |zbytek|;
      assert zbytek[i] == katalog[i];
      assert forall j :: i < j < |zbytek| ==> zbytek[j] == katalog[j];
      PosledniRadekUrcujeNaklady(zbytek, kod, i);
    }
  }

  // ---------------------------------------------------------------------
  // Vzorce zabalené do neprůhledných funkcí
  // ---------------------------------------------------------------------

  // B_přesné = S · (A + α + γ · ä_n) / ((1 − β) · ä_m)
  opaque function VzorecPojistneho(s: real, a: real, alfa: real, beta: real, gama: real,
                                   an: real, am: real): real
    requires beta != 1.0
    requires 1.0 <= am
  {
    Spec.SoucinNeniNula(1.0 - beta, am);
    s * (a + alfa + gama * an) / ((1.0 - beta) * am)
  }

  // R_t = S · A + γ · S · ä_z − (1 − β) · B · ä_z
  opaque function VzorecRezervy(s: real, a: real, beta: real, gama: real, b: real, az: real): real {
    s * a + gama * s * az - (1.0 - beta) * b * az
  }

  // Vzorec pro B_přesné ve formální specifikaci je přesně krok VzorecPojistneho.
  // (Předpoklad 1 <= ä(x, m) plyne z RS.DuchodJeAsponJedna; je tu jen proto,
  // aby šel závěr vůbec zapsat.)
  lemma PojistneJeVzorec(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                         alfa: real, beta: real, gama: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires beta != 1.0
    requires 1.0 <= RS.Duchod(q, v, x, m)
    ensures Spec.BruttoPojistnePresne(q, v, x, n, m, castka, alfa, beta, gama)
         == VzorecPojistneho(castka, JP.Hodnota(q, v, x, n), alfa, beta, gama,
                             RS.Duchod(q, v, x, n), RS.Duchod(q, v, x, m))
  {
    reveal VzorecPojistneho();
  }

  // Vzorec pro R_t ve formální specifikaci je přesně krok VzorecRezervy.
  lemma RezervaJeVzorec(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                        beta: real, gama: real, pojistne: real, t: nat)
    requires m <= n
    requires x + n <= |q|
    requires t <= n
    ensures Spec.RezervaPredOriznutim(q, v, x, n, m, castka, beta, gama, pojistne, t)
         == VzorecRezervy(castka, JP.Hodnota(q, v, x + t, n - t), beta, gama, pojistne,
                          RS.Duchod(q, v, x + t, BS.ZbyvajiciDobaPlaceni(m, t)))
  {
    reveal VzorecRezervy();
  }

  // ---------------------------------------------------------------------
  // Co musí vždy platit
  // ---------------------------------------------------------------------

  // Členy s nulovým důchodem ze vzorce vypadnou.
  lemma AlgebraRezervyBezPlateb(s: real, a: real, beta: real, gama: real, b: real)
    ensures s * a + gama * s * 0.0 - (1.0 - beta) * b * 0.0 == s * a
  {
  }

  // S · A leží mezi 0 a S, když S není záporné a A je mezi 0 a 1;
  // pro A = 1 je to přesně S.
  lemma AlgebraPodiluCastky(s: real, a: real)
    requires 0.0 <= s
    requires 0.0 <= a <= 1.0
    ensures 0.0 <= s * a <= s
    ensures a == 1.0 ==> s * a == s
  {
    NezapornySoucin(s, a);
    SoucinNeprevysiCinitel(s, a);
  }

  // Rezerva po oříznutí a zaokrouhlení není nikdy záporná.
  lemma OriznutaNeniZaporna(r: real)
    ensures 0 <= Spec.OriznutaAZaokrouhlena(r)
  {
  }

  // Oříznutí a zaokrouhlení čísla mezi 0 a celým c zůstane mezi 0 a c;
  // celé číslo c ≥ 0 se nezmění.
  lemma OriznutaVMezich(r: real, c: int)
    requires 0.0 <= r <= c as real
    ensures 0 <= Spec.OriznutaAZaokrouhlena(r) <= c
    ensures r == c as real ==> Spec.OriznutaAZaokrouhlena(r) == c
  {
  }

  // Rezerva není v žádném roce záporná.
  lemma RezervaNeniZaporna(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
                           urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int, t: nat)
    requires Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    requires t <= doba
    ensures 0 <= Spec.RezervaHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, t)
  {
    OriznutaNeniZaporna(
      Spec.RezervaPresne(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, t));
  }

  // Po skončení placení (t ≥ m) je z = 0, oba členy s důchodem jsou nulové
  // a zbývá R_t = S · A(x+t, n−t).
  lemma RezervaPoSkonceniPlaceniJeHodnota(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                                          beta: real, gama: real, pojistne: real, t: nat)
    requires m <= t <= n
    requires x + n <= |q|
    ensures Spec.RezervaPredOriznutim(q, v, x, n, m, castka, beta, gama, pojistne, t)
         == castka * JP.Hodnota(q, v, x + t, n - t)
  {
    assert BS.ZbyvajiciDobaPlaceni(m, t) == 0;
    assert RS.Duchod(q, v, x + t, 0) == 0.0;
    AlgebraRezervyBezPlateb(castka, JP.Hodnota(q, v, x + t, n - t), beta, gama, pojistne);
  }

  // Pro každý rok t ≥ m rezerva není vyšší než pojistná částka,
  // a ke konci pojistné doby (t = n) se jí rovná.
  lemma RezervaPoSkonceniPlaceni(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
                                 urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int,
                                 t: nat)
    requires Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    requires dobaPlaceni <= t <= doba
    ensures Spec.RezervaHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, t)
         <= castkaHalere
    ensures t == doba ==>
              (Spec.RezervaHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, t)
                 == castkaHalere)
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var q := Tabulka(qNa100000);
    var v := Diskont(urokBp);
    var castka := castkaHalere as real;
    var naklady := Spec.NakladyProduktu(katalog, kod);
    var pojistne := Spec.BruttoPojistneHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni,
                                              castkaHalere) as real;
    var r := Spec.RezervaPresne(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, t);
    var a := JP.Hodnota(q, v, vek + t, doba - t);

    RezervaPoSkonceniPlaceniJeHodnota(q, v, vek, doba, dobaPlaceni, castka,
                                      BS.Podil(naklady.betaBp), BS.Podil(naklady.gamaBp), pojistne, t);
    assert r == castka * a;

    Lemmata.HodnotaVMezich(q, v, vek + t, doba - t);
    if t == doba {
      Lemmata.HodnotaNaKonci(q, v, vek + doba);
    }
    AlgebraPodiluCastky(castka, a);
    OriznutaVMezich(r, castkaHalere);
  }
}
