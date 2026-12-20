// IMPLEMENTACE – odkupné a rozpad pojistného do splátek
// Specifikace: formalni/OdkupneASplatky.dfy

module OdkupneASplatky {
  import Spec = OdkupneASplatkySpec

  lemma NezapornySoucinCelych(a: int, b: int)
    requires 0 <= a
    requires 0 <= b
    ensures 0 <= a * b
  {
  }

  lemma SrazkaNezvysujeRezervu(rezerva: int, srazkaBp: int)
    requires 0 <= rezerva
    requires 0 <= srazkaBp <= 10000
    ensures 0 <= rezerva * (10000 - srazkaBp) <= rezerva * 10000
  {
    NezapornySoucinCelych(rezerva, srazkaBp);
    NezapornySoucinCelych(rezerva, 10000 - srazkaBp);
    assert rezerva * 10000 - rezerva * (10000 - srazkaBp) == rezerva * srazkaBp;
  }

  method Odkupne(rezervaHalere: int, rok: nat, srazkaBp: int) returns (odkupneHalere: int)
    requires 0 <= srazkaBp <= 10000
    // Výsledek se rovná specifikaci:
    ensures odkupneHalere == Spec.Odkupne(rezervaHalere, rok, srazkaBp)
    // Vlastnosti navíc: nikdy záporné, nikdy vyšší než (nezáporná) rezerva,
    // v prvních dvou letech nula.
    ensures 0 <= odkupneHalere
    ensures 0 <= rezervaHalere ==> odkupneHalere <= rezervaHalere
    ensures rok < 2 ==> odkupneHalere == 0
  {
    if rok < 2 || rezervaHalere <= 0 {
      odkupneHalere := 0;
    } else {
      SrazkaNezvysujeRezervu(rezervaHalere, srazkaBp);
      odkupneHalere := (rezervaHalere * (10000 - srazkaBp)) / 10000;
    }
  }

  lemma SoucetPoPridani(s: seq<int>, x: int)
    ensures Spec.Soucet(s + [x]) == Spec.Soucet(s) + x
  {
    assert (s + [x])[..|s|] == s;
  }

  method Splatky(rocniHalere: int, pocet: nat) returns (splatky: seq<int>)
    requires 0 <= rocniHalere
    requires Spec.PlatnyPocetSplatek(pocet)
    ensures Spec.PlatneSplatky(splatky, rocniHalere, pocet)
  {
    var zaklad := rocniHalere / pocet;
    var zbytek := rocniHalere % pocet;
    splatky := [];
    var i := 0;
    while i < pocet
      invariant 0 <= i <= pocet
      invariant |splatky| == i
      invariant forall j :: 0 <= j < i ==>
                  splatky[j] == (if j < zbytek then zaklad + 1 else zaklad)
      invariant Spec.Soucet(splatky) == zaklad * i + (if i <= zbytek then i else zbytek)
    {
      var splatka := if i < zbytek then zaklad + 1 else zaklad;
      SoucetPoPridani(splatky, splatka);
      splatky := splatky + [splatka];
      i := i + 1;
    }
  }
}
