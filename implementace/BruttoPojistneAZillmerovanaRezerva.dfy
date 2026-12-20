// IMPLEMENTACE – brutto pojistné a průběh zillmerované rezervy
// Specifikace: formalni/BruttoPojistneAZillmerovanaRezerva.dfy
//
// Specifikace počítá každou hodnotu zvlášť ze sum. Implementace udělá
// průchod odzadu, při kterém si spočítá A(x+j, n−j) a ä(x+j, n−j) pro
// všechny roky, druhým průchodem ä(x+j, m−j) pro dobu placení, a z nich
// pak brutto pojistné a rezervy pro celý průběh pojištění.
// Náklady produktu si najde v katalogu dokázaným hledáním.

module BruttoPojistneAZillmerovanaRezerva {
  import opened Zaklady
  import opened Algebra
  import opened Lemmata
  import JP = JednorazovePojistneSpec
  import RS = RezervaSpec
  import Spec = BruttoPojistneAZillmerovanaRezervaSpec
  import Rezerva
  import OvereniKatalogu

  // Pro všechny roky j = 0 … k spočítá ä_{x+j : k−j}.
  method DuchodyProDobu(q: seq<real>, v: real, x: nat, k: nat) returns (duchody: array<real>)
    requires x + k <= |q|
    ensures fresh(duchody)
    ensures duchody.Length == k + 1
    ensures forall j :: 0 <= j <= k ==> duchody[j] == RS.Duchod(q, v, x + j, k - j)
  {
    duchody := new real[k + 1];
    duchody[k] := 0.0;
    var t := k;
    while t > 0
      invariant 0 <= t <= k
      invariant forall j :: t <= j <= k ==> duchody[j] == RS.Duchod(q, v, x + j, k - j)
    {
      t := t - 1;
      var duchodDalsi := duchody[t + 1];
      assert duchodDalsi == RS.Duchod(q, v, x + t + 1, k - t - 1);
      DuchodRekurze(q, v, x + t, k - t);
      var duchod := KrokDuchodu(v, q[x + t], duchodDalsi);
      assert duchod == RS.Duchod(q, v, x + t, k - t);
      duchody[t] := duchod;
    }
  }

  // Společný základ obou výpočtů: A a ä pro všechny roky, ä pro dobu
  // placení a nezaokrouhlené brutto pojistné B.
  method Podklady(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                  alfa: real, beta: real, gama: real)
    returns (pojistne: real, hodnoty: array<real>, duchody: array<real>, duchodyPlaceni: array<real>)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires beta < 1.0
    ensures fresh(hodnoty) && fresh(duchody) && fresh(duchodyPlaceni)
    ensures hodnoty.Length == n + 1 && duchody.Length == n + 1 && duchodyPlaceni.Length == m + 1
    ensures forall j :: 0 <= j <= n ==> hodnoty[j] == JP.Hodnota(q, v, x + j, n - j)
    ensures forall j :: 0 <= j <= n ==> duchody[j] == RS.Duchod(q, v, x + j, n - j)
    ensures forall j :: 0 <= j <= m ==> duchodyPlaceni[j] == RS.Duchod(q, v, x + j, m - j)
    ensures pojistne == Spec.BruttoPojistne(q, v, x, n, m, castka, alfa, beta, gama)
  {
    hodnoty, duchody := Rezerva.HodnotyADuchody(q, v, x, n);
    duchodyPlaceni := DuchodyProDobu(q, v, x, m);
    var hodnota := hodnoty[0];
    var duchod := duchody[0];
    var duchodPlaceni := duchodyPlaceni[0];
    assert hodnota == JP.Hodnota(q, v, x, n);
    assert duchod == RS.Duchod(q, v, x, n);
    assert duchodPlaceni == RS.Duchod(q, v, x, m);
    RS.DuchodJeAsponJedna(q, v, x, m);
    BruttoJeVzorec(q, v, x, n, m, castka, alfa, beta, gama);
    pojistne := VzorecBrutto(castka, hodnota, alfa, beta, gama, duchod, duchodPlaceni);
  }

  method BruttoPojistne(qNa100000: seq<int>, katalog: seq<Spec.PolozkaKatalogu>, kod: string,
                        urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int)
    returns (pojistneHalere: int)
    requires Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    // Výsledek se rovná specifikaci:
    ensures pojistneHalere
         == Spec.BruttoPojistneHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    // Co musí vždy platit: brutto pojistné není nižší než netto pojistné
    // pro tutéž dobu placení (nezaokrouhlené hodnoty).
    ensures Spec.NettoPojistnePresne(qNa100000, urokBp, vek, doba, dobaPlaceni, castkaHalere)
         <= Spec.BruttoPojistnePresne(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    // Co musí vždy platit: při nulových nákladech a m = n se brutto pojistné
    // rovná ročnímu netto pojistnému ze specifikace 02.
    ensures (dobaPlaceni == doba && Spec.NakladyProduktu(katalog, kod) == Spec.Naklady(0, 0, 0))
              ==> pojistneHalere == RS.RocniPojistneHalere(qNa100000, urokBp, vek, doba, castkaHalere)
    // Vlastnosti navíc: totéž pořadí platí i po zaokrouhlení a pojistné
    // není záporné.
    ensures ZaokrouhliNaHalere(Spec.NettoPojistnePresne(qNa100000, urokBp, vek, doba, dobaPlaceni, castkaHalere))
         <= pojistneHalere
    ensures 0 <= pojistneHalere
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var q := Tabulka(qNa100000);
    var v := Diskont(urokBp);
    var castka := castkaHalere as real;

    var naklady := OvereniKatalogu.Najdi(katalog, kod);
    Spec.PodilyNakladuVMezich(naklady);
    var alfa := Spec.Podil(naklady.alfaBp);
    var beta := Spec.Podil(naklady.betaBp);
    var gama := Spec.Podil(naklady.gamaBp);

    var pojistne, hodnoty, duchody, duchodyPlaceni :=
      Podklady(q, v, vek, doba, dobaPlaceni, castka, alfa, beta, gama);
    assert pojistne
        == Spec.BruttoPojistnePresne(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere);

    ghost var netto := Spec.NettoPojistneProDobuPlaceni(q, v, vek, doba, dobaPlaceni, castka);
    assert netto == Spec.NettoPojistnePresne(qNa100000, urokBp, vek, doba, dobaPlaceni, castkaHalere);
    BruttoNeniNizsiNezNetto(q, v, vek, doba, dobaPlaceni, castka, alfa, beta, gama);
    ZaokrouhleniJeNeklesajici(netto, pojistne);
    ZaokrouhleniNezapornehoCisla(netto);

    if dobaPlaceni == doba && naklady == Spec.Naklady(0, 0, 0) {
      BruttoBezNakladuJeNetto(q, v, vek, doba, castka);
      assert alfa == 0.0 && beta == 0.0 && gama == 0.0;
      assert pojistne == RS.RocniPojistne(q, v, vek, doba, castka);
    }

    pojistneHalere := ZaokrouhliNaHalere(pojistne);
  }

  method PrubehRezervy(qNa100000: seq<int>, katalog: seq<Spec.PolozkaKatalogu>, kod: string,
                       urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int)
    returns (rezervy: seq<int>)
    requires Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    // Jedna rezerva pro každý rok 0 … doba a každá se rovná specifikaci:
    ensures |rezervy| == doba + 1
    ensures forall t :: 0 <= t <= doba ==>
              rezervy[t] == Spec.ZillmerovaRezervaHalere(qNa100000, katalog, kod, urokBp, vek, doba,
                                                         dobaPlaceni, castkaHalere, t)
    // Co musí vždy platit: rezerva není záporná, V_0 = 0, V_n = S.
    ensures forall t :: 0 <= t <= doba ==> 0 <= rezervy[t]
    ensures rezervy[0] == 0
    ensures rezervy[doba] == castkaHalere
    // Vlastnost navíc: při nulových nákladech a m = n je to netto rezerva
    // ze specifikace 02, jen zdola zastropená nulou.
    ensures (dobaPlaceni == doba && Spec.NakladyProduktu(katalog, kod) == Spec.Naklady(0, 0, 0))
              ==> (forall t :: 0 <= t <= doba ==>
                     rezervy[t] == (if RS.RezervaHalere(qNa100000, urokBp, vek, doba, castkaHalere, t) < 0 then 0
                                    else RS.RezervaHalere(qNa100000, urokBp, vek, doba, castkaHalere, t)))
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var q := Tabulka(qNa100000);
    var v := Diskont(urokBp);
    var castka := castkaHalere as real;

    var naklady := OvereniKatalogu.Najdi(katalog, kod);
    Spec.PodilyNakladuVMezich(naklady);
    var alfa := Spec.Podil(naklady.alfaBp);
    var beta := Spec.Podil(naklady.betaBp);
    var gama := Spec.Podil(naklady.gamaBp);

    var pojistne, hodnoty, duchody, duchodyPlaceni :=
      Podklady(q, v, vek, doba, dobaPlaceni, castka, alfa, beta, gama);

    // Vzorec pro W_t ze specifikace je pro každý rok krok VzorecRezervy.
    // (Tvrzení se volá před cyklem, ne v něm: volání uvnitř cyklu by
    // stroji zakrylo, co už ví o obsahu polí.)
    forall j | 0 <= j <= doba
      ensures Spec.RezervaPredZastropenim(q, v, vek, doba, dobaPlaceni, castka, alfa, beta, gama, j)
           == VzorecRezervy(castka, JP.Hodnota(q, v, vek + j, doba - j), beta, gama,
                            RS.Duchod(q, v, vek + j, doba - j), pojistne,
                            RS.Duchod(q, v, vek + j, Spec.ZbyvajiciDobaPlaceni(dobaPlaceni, j)))
    {
      RezervaJeVzorec(q, v, vek, doba, dobaPlaceni, castka, alfa, beta, gama, j);
    }

    rezervy := [];
    var t := 0;
    while t <= doba
      invariant 0 <= t <= doba + 1
      invariant |rezervy| == t
      invariant forall j :: 0 <= j < t ==>
                  rezervy[j] == Spec.ZillmerovaRezervaHalere(qNa100000, katalog, kod, urokBp, vek, doba,
                                                             dobaPlaceni, castkaHalere, j)
    {
      // ä pro zbývající dobu placení; po skončení placení je nulový.
      var duchodPlaceni := if t < dobaPlaceni then duchodyPlaceni[t] else 0.0;
      assert duchodPlaceni == RS.Duchod(q, v, vek + t, Spec.ZbyvajiciDobaPlaceni(dobaPlaceni, t));
      var hodnota := hodnoty[t];
      var duchod := duchody[t];
      assert hodnota == JP.Hodnota(q, v, vek + t, doba - t);
      assert duchod == RS.Duchod(q, v, vek + t, doba - t);
      var w := VzorecRezervy(castka, hodnota, beta, gama, duchod, pojistne, duchodPlaceni);
      assert w == Spec.RezervaPredZastropenim(q, v, vek, doba, dobaPlaceni, castka, alfa, beta, gama, t);
      assert w == Spec.RezervaPredZastropenimPresne(qNa100000, katalog, kod, urokBp, vek, doba,
                                                    dobaPlaceni, castkaHalere, t);
      rezervy := rezervy + [ZaokrouhliNaHalere(Spec.Max(0.0, w))];
      t := t + 1;
    }

    // Rezerva není záporná.
    forall j | 0 <= j <= doba
      ensures 0 <= rezervy[j]
    {
      ZaokrouhleniNezapornehoCisla(
        Spec.Max(0.0, Spec.RezervaPredZastropenimPresne(qNa100000, katalog, kod, urokBp, vek, doba,
                                                        dobaPlaceni, castkaHalere, j)));
    }

    // V_0 = 0: W_0 = −α·S není kladné, po zastropení je to nula.
    ZillmerNaPocatku(q, v, vek, doba, dobaPlaceni, castka, alfa, beta, gama);
    NezapornySoucin(alfa, castka);
    assert Spec.RezervaPredZastropenimPresne(qNa100000, katalog, kod, urokBp, vek, doba,
                                             dobaPlaceni, castkaHalere, 0) <= 0.0;
    ZaokrouhleniCelehoCisla(0);

    // V_n = S: W_n = S není záporné, zastropení ho nezmění.
    ZillmerNaKonci(q, v, vek, doba, dobaPlaceni, castka, alfa, beta, gama);
    assert Spec.RezervaPredZastropenimPresne(qNa100000, katalog, kod, urokBp, vek, doba,
                                             dobaPlaceni, castkaHalere, doba) == castka;
    ZaokrouhleniCelehoCisla(castkaHalere);

    // Bez nákladů a s m = n: netto rezerva ze specifikace 02 zastropená nulou.
    if dobaPlaceni == doba && naklady == Spec.Naklady(0, 0, 0) {
      assert alfa == 0.0 && beta == 0.0 && gama == 0.0;
      forall j | 0 <= j <= doba
        ensures rezervy[j] == (if RS.RezervaHalere(qNa100000, urokBp, vek, doba, castkaHalere, j) < 0 then 0
                               else RS.RezervaHalere(qNa100000, urokBp, vek, doba, castkaHalere, j))
      {
        ZillmerBezNakladuJeNettoRezerva(q, v, vek, doba, castka, j);
        ZaokrouhleniZastropeneho(RS.RezervaVRoce(q, v, vek, doba, castka, j));
      }
    }
  }
}
