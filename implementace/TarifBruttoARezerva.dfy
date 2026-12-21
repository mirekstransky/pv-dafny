// IMPLEMENTACE – tarif kapitálového životního pojištění:
// roční brutto pojistné a průběh rezervy
// Specifikace: formalni/TarifBruttoARezerva.dfy
//
// Specifikace počítá každou hodnotu zvlášť ze sum. Implementace udělá
// průchod odzadu, při kterém si spočítá A(x+j, n−j) a ä(x+j, n−j) pro
// všechny roky, druhým průchodem ä(x+j, m−j) pro dobu placení, a z nich
// pak brutto pojistné a rezervy pro celý průběh pojištění.
// (Změna HD-4471: ä(x+j, n−j) se teď používá i v rezervě, u sazby γ.)
// Sazby produktu si najde v katalogu dokázaným hledáním od konce.

module TarifBruttoARezerva {
  import opened Zaklady
  import opened TarifBruttoARezervaLemmata
  import JP = JednorazovePojistneSpec
  import RS = RezervaSpec
  import BS = BruttoPojistneAZillmerovanaRezervaSpec
  import Spec = TarifBruttoARezervaSpec
  import Rezerva
  import BruttoPojistneAZillmerovanaRezerva

  // Sazby produktu: poslední řádek katalogu s hledaným kódem.
  method NajdiNaklady(katalog: seq<BS.PolozkaKatalogu>, kod: string) returns (naklady: BS.Naklady)
    requires BS.JeVKatalogu(katalog, kod)
    ensures naklady == Spec.NakladyProduktu(katalog, kod)
  {
    var i := |katalog| - 1;
    while katalog[i].kod != kod
      invariant 0 <= i < |katalog|
      invariant forall j :: i < j < |katalog| ==> katalog[j].kod != kod
      invariant exists j :: 0 <= j <= i && katalog[j].kod == kod
      decreases i
    {
      i := i - 1;
    }
    PosledniRadekUrcujeNaklady(katalog, kod, i);
    naklady := katalog[i].naklady;
  }

  // Společný základ obou výpočtů: A a ä pro všechny roky pojistné doby,
  // ä pro dobu placení a roční brutto pojistné zaokrouhlené na haléře.
  method Podklady(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                  alfa: real, beta: real, gama: real)
    returns (pojistneHalere: int, hodnoty: array<real>, duchody: array<real>,
             duchodyPlaceni: array<real>)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires beta != 1.0
    ensures fresh(hodnoty) && fresh(duchody) && fresh(duchodyPlaceni)
    ensures hodnoty.Length == n + 1 && duchody.Length == n + 1 && duchodyPlaceni.Length == m + 1
    ensures forall j :: 0 <= j <= n ==> hodnoty[j] == JP.Hodnota(q, v, x + j, n - j)
    ensures forall j :: 0 <= j <= n ==> duchody[j] == RS.Duchod(q, v, x + j, n - j)
    ensures forall j :: 0 <= j <= m ==> duchodyPlaceni[j] == RS.Duchod(q, v, x + j, m - j)
    ensures pojistneHalere
         == Spec.ZaokrouhliOdNuly(Spec.BruttoPojistnePresne(q, v, x, n, m, castka, alfa, beta, gama))
  {
    hodnoty, duchody := Rezerva.HodnotyADuchody(q, v, x, n);
    duchodyPlaceni := BruttoPojistneAZillmerovanaRezerva.DuchodyProDobu(q, v, x, m);
    var hodnota := hodnoty[0];
    var duchod := duchody[0];
    var duchodPlaceni := duchodyPlaceni[0];
    assert hodnota == JP.Hodnota(q, v, x, n);
    assert duchod == RS.Duchod(q, v, x, n);
    assert duchodPlaceni == RS.Duchod(q, v, x, m);
    RS.DuchodJeAsponJedna(q, v, x, m);
    PojistneJeVzorec(q, v, x, n, m, castka, alfa, beta, gama);
    var pojistne := VzorecPojistneho(castka, hodnota, alfa, beta, gama, duchod, duchodPlaceni);
    pojistneHalere := Spec.ZaokrouhliOdNuly(pojistne);
  }

  method BruttoPojistne(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
                        urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int)
    returns (pojistneHalere: int)
    requires Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    // Výsledek se rovná specifikaci. (Vlastnosti pro pojistné zdroj nežádá.)
    ensures pojistneHalere
         == Spec.BruttoPojistneHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var q := Tabulka(qNa100000);
    var v := Diskont(urokBp);
    var castka := castkaHalere as real;

    var naklady := NajdiNaklady(katalog, kod);
    Spec.PodilNeniJedna(naklady.betaBp);
    var alfa := BS.Podil(naklady.alfaBp);
    var beta := BS.Podil(naklady.betaBp);
    var gama := BS.Podil(naklady.gamaBp);

    var hodnoty, duchody, duchodyPlaceni;
    pojistneHalere, hodnoty, duchody, duchodyPlaceni :=
      Podklady(q, v, vek, doba, dobaPlaceni, castka, alfa, beta, gama);
  }

  method PrubehRezervy(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
                       urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int)
    returns (rezervy: seq<int>)
    requires Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    // Jedna rezerva pro každý rok 0 … doba a každá se rovná specifikaci:
    ensures |rezervy| == doba + 1
    ensures forall t :: 0 <= t <= doba ==>
              rezervy[t] == Spec.RezervaHalere(qNa100000, katalog, kod, urokBp, vek, doba,
                                               dobaPlaceni, castkaHalere, t)
    // Co musí vždy platit: rezerva není záporná a V_n = S.
    ensures Spec.VlastnostiRezervy(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere,
                                   rezervy)
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var q := Tabulka(qNa100000);
    var v := Diskont(urokBp);
    var castka := castkaHalere as real;

    var naklady := NajdiNaklady(katalog, kod);
    Spec.PodilNeniJedna(naklady.betaBp);
    var alfa := BS.Podil(naklady.alfaBp);
    var beta := BS.Podil(naklady.betaBp);
    var gama := BS.Podil(naklady.gamaBp);

    var pojistneHalere, hodnoty, duchody, duchodyPlaceni :=
      Podklady(q, v, vek, doba, dobaPlaceni, castka, alfa, beta, gama);
    assert pojistneHalere
        == Spec.BruttoPojistneHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere);
    // Do rezervy vstupuje pojistné už zaokrouhlené na haléře.
    var pojistne := pojistneHalere as real;

    // Vzorec pro R_t ze specifikace je pro každý rok krok VzorecRezervy.
    // (Tvrzení se volá před cyklem, ne v něm: volání uvnitř cyklu by
    // stroji zakrylo, co už ví o obsahu polí.)
    forall j | 0 <= j <= doba
      ensures Spec.RezervaPredOriznutim(q, v, vek, doba, dobaPlaceni, castka, beta, gama, pojistne, j)
           == VzorecRezervy(castka, JP.Hodnota(q, v, vek + j, doba - j), beta, gama, pojistne,
                            RS.Duchod(q, v, vek + j, doba - j),
                            RS.Duchod(q, v, vek + j, BS.ZbyvajiciDobaPlaceni(dobaPlaceni, j)))
    {
      RezervaJeVzorec(q, v, vek, doba, dobaPlaceni, castka, beta, gama, pojistne, j);
    }

    rezervy := [];
    var t := 0;
    while t <= doba
      invariant 0 <= t <= doba + 1
      invariant |rezervy| == t
      invariant forall j :: 0 <= j < t ==>
                  rezervy[j] == Spec.RezervaHalere(qNa100000, katalog, kod, urokBp, vek, doba,
                                                   dobaPlaceni, castkaHalere, j)
    {
      // ä pro zbývající dobu placení; po skončení placení je nulový.
      var duchodPlaceni := if t < dobaPlaceni then duchodyPlaceni[t] else 0.0;
      assert duchodPlaceni == RS.Duchod(q, v, vek + t, BS.ZbyvajiciDobaPlaceni(dobaPlaceni, t));
      var hodnota := hodnoty[t];
      assert hodnota == JP.Hodnota(q, v, vek + t, doba - t);
      // ä pro zbývající pojistnou dobu (správní náklady γ).
      var duchod := duchody[t];
      assert duchod == RS.Duchod(q, v, vek + t, doba - t);
      var r := VzorecRezervy(castka, hodnota, beta, gama, pojistne, duchod, duchodPlaceni);
      assert r == Spec.RezervaPredOriznutim(q, v, vek, doba, dobaPlaceni, castka, beta, gama, pojistne, t);
      assert r == Spec.RezervaPresne(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni,
                                     castkaHalere, t);
      rezervy := rezervy + [Spec.OriznutaAZaokrouhlena(r)];
      t := t + 1;
    }

    // Rezerva není v žádném roce záporná.
    forall j | 0 <= j <= doba
      ensures 0 <= rezervy[j]
    {
      RezervaNeniZaporna(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, j);
    }

    // V_n = S.
    RezervaNaKonci(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere);
  }
}
