// IMPLEMENTACE – roční netto pojistné a průběh netto rezervy
// Specifikace: formalni/Rezerva.dfy
//
// Specifikace počítá každou rezervu zvlášť ze sum. Implementace udělá
// jeden průchod odzadu, při kterém si spočítá A a ä pro všechny roky,
// a z nich pak rezervy pro celý průběh pojištění.

module Rezerva {
  import opened Zaklady
  import opened Algebra
  import opened Lemmata
  import JP = JednorazovePojistneSpec
  import Spec = RezervaSpec

  // Pro všechny roky j = 0 … n spočítá A_{x+j : n−j} a ä_{x+j : n−j}.
  method HodnotyADuchody(q: seq<real>, v: real, x: nat, n: nat)
    returns (hodnoty: array<real>, duchody: array<real>)
    requires x + n <= |q|
    ensures fresh(hodnoty) && fresh(duchody)
    ensures hodnoty.Length == n + 1 && duchody.Length == n + 1
    ensures forall j :: 0 <= j <= n ==> hodnoty[j] == JP.Hodnota(q, v, x + j, n - j)
    ensures forall j :: 0 <= j <= n ==> duchody[j] == Spec.Duchod(q, v, x + j, n - j)
  {
    hodnoty := new real[n + 1];
    duchody := new real[n + 1];
    HodnotaNaKonci(q, v, x + n);
    hodnoty[n] := 1.0;
    duchody[n] := 0.0;
    var t := n;
    while t > 0
      invariant 0 <= t <= n
      invariant forall j :: t <= j <= n ==> hodnoty[j] == JP.Hodnota(q, v, x + j, n - j)
      invariant forall j :: t <= j <= n ==> duchody[j] == Spec.Duchod(q, v, x + j, n - j)
    {
      t := t - 1;
      var hodnotaDalsi := hodnoty[t + 1];
      var duchodDalsi := duchody[t + 1];
      assert hodnotaDalsi == JP.Hodnota(q, v, x + t + 1, n - t - 1);
      assert duchodDalsi == Spec.Duchod(q, v, x + t + 1, n - t - 1);
      HodnotaRekurze(q, v, x + t, n - t);
      DuchodRekurze(q, v, x + t, n - t);
      var hodnota := KrokHodnoty(v, q[x + t], hodnotaDalsi);
      var duchod := KrokDuchodu(v, q[x + t], duchodDalsi);
      assert hodnota == JP.Hodnota(q, v, x + t, n - t);
      assert duchod == Spec.Duchod(q, v, x + t, n - t);
      hodnoty[t] := hodnota;
      duchody[t] := duchod;
    }
  }

  method RocniPojistne(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int)
    returns (pojistneHalere: int)
    requires JP.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    ensures pojistneHalere == Spec.RocniPojistneHalere(qNa100000, urokBp, vek, doba, castkaHalere)
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var q := Tabulka(qNa100000);
    var v := Diskont(urokBp);
    var hodnoty, duchody := HodnotyADuchody(q, v, vek, doba);
    Spec.DuchodJeAsponJedna(q, v, vek, doba);
    var pojistne := castkaHalere as real * hodnoty[0] / duchody[0];
    assert pojistne == Spec.RocniPojistne(q, v, vek, doba, castkaHalere as real);
    pojistneHalere := ZaokrouhliNaHalere(pojistne);
  }

  method Prubeh(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int)
    returns (rezervy: seq<int>)
    requires JP.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    // Jedna rezerva pro každý rok 0 … doba a každá se rovná specifikaci:
    ensures |rezervy| == doba + 1
    ensures forall t :: 0 <= t <= doba ==>
              rezervy[t] == Spec.RezervaHalere(qNa100000, urokBp, vek, doba, castkaHalere, t)
    // Vlastnosti navíc: na počátku nula, na konci pojistná částka.
    ensures rezervy[0] == 0
    ensures rezervy[doba] == castkaHalere
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var q := Tabulka(qNa100000);
    var v := Diskont(urokBp);
    var castka := castkaHalere as real;
    var hodnoty, duchody := HodnotyADuchody(q, v, vek, doba);
    Spec.DuchodJeAsponJedna(q, v, vek, doba);
    var pojistne := castka * hodnoty[0] / duchody[0];
    assert pojistne == Spec.RocniPojistne(q, v, vek, doba, castka);

    rezervy := [];
    var t := 0;
    while t <= doba
      invariant 0 <= t <= doba + 1
      invariant |rezervy| == t
      invariant forall j :: 0 <= j < t ==>
                  rezervy[j] == Spec.RezervaHalere(qNa100000, urokBp, vek, doba, castkaHalere, j)
    {
      rezervy := rezervy + [ZaokrouhliNaHalere(castka * hodnoty[t] - pojistne * duchody[t])];
      t := t + 1;
    }

    RezervaNaPocatkuJeNula(q, v, vek, doba, castka);
    RezervaNaKonciJeCastka(q, v, vek, doba, castka);
    ZaokrouhleniCelehoCisla(0);
    ZaokrouhleniCelehoCisla(castkaHalere);
  }
}
