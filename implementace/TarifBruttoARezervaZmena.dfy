// IMPLEMENTACE – důkaz změny HD-4471 proti předchozí verzi specifikace
// Nová specifikace:     formalni/TarifBruttoARezerva.dfy     (Spec)
// Předchozí specifikace: formalni/TarifBruttoARezervaPred.dfy (Pred)
//
// Dokazuje se, že změna sahá jen tam, kam říká čeština:
//  - platnost vstupu je pro každý vstup stejná jako dřív,
//  - roční brutto pojistné je pro každý platný vstup stejné jako dřív,
//  - průběh rezervy je mimo oblast změny (Spec.OblastZmeny) v každém roce
//    stejný jako dřív.
// Větu, kterou tato tvrzení dokazují, formuluje stroj v bráně.

module TarifBruttoARezervaZmena {
  import opened Zaklady
  import RS = RezervaSpec
  import BS = BruttoPojistneAZillmerovanaRezervaSpec
  import Spec = TarifBruttoARezervaSpec
  import Pred = TarifBruttoARezervaPredSpec

  // ---------------------------------------------------------------------
  // Co se nezměnilo vůbec: katalog, platnost vstupu, roční brutto pojistné
  // ---------------------------------------------------------------------

  // Sazby produktu se v katalogu hledají stejně jako dřív.
  lemma StejneNaklady(katalog: seq<BS.PolozkaKatalogu>, kod: string)
    requires BS.JeVKatalogu(katalog, kod)
    ensures Spec.NakladyProduktu(katalog, kod) == Pred.NakladyProduktu(katalog, kod)
    decreases |katalog|
  {
    if katalog[|katalog| - 1].kod != kod {
      Spec.KodJeIBezPoslednihoRadku(katalog, kod);
      StejneNaklady(katalog[..|katalog| - 1], kod);
    }
  }

  // Platný je přesně ten vstup, který byl platný dřív.
  lemma StejnaPlatnostVstupu(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
                             urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int)
    ensures Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
       <==> Pred.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
  {
    if BS.JeVKatalogu(katalog, kod) {
      StejneNaklady(katalog, kod);
    }
  }

  // Roční brutto pojistné je pro každý platný vstup stejné jako dřív.
  lemma StejnePojistne(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
                       urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int)
    requires Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    ensures Pred.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    ensures Spec.BruttoPojistneHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
         == Pred.BruttoPojistneHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
  {
    StejnaPlatnostVstupu(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere);
    StejneNaklady(katalog, kod);
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var naklady := Spec.NakladyProduktu(katalog, kod);
    Spec.PodilNeniJedna(naklady.betaBp);
    assert Spec.BruttoPojistnePresne(Tabulka(qNa100000), Diskont(urokBp), vek, doba, dobaPlaceni,
                                     castkaHalere as real, BS.Podil(naklady.alfaBp),
                                     BS.Podil(naklady.betaBp), BS.Podil(naklady.gamaBp))
        == Pred.BruttoPojistnePresne(Tabulka(qNa100000), Diskont(urokBp), vek, doba, dobaPlaceni,
                                     castkaHalere as real, BS.Podil(naklady.alfaBp),
                                     BS.Podil(naklady.betaBp), BS.Podil(naklady.gamaBp));
  }

  // ---------------------------------------------------------------------
  // Rezerva mimo oblast změny
  // ---------------------------------------------------------------------

  // Při nulové sazbě je člen se sazbou nulový, ať se násobí čímkoli.
  lemma AlgebraNuloveSazby(g: real, s: real, a1: real, a2: real)
    requires g == 0.0
    ensures g * s * a1 == g * s * a2
  {
  }

  // Vzorec pro R_t dává totéž co dřív, když je γ = 0 (člen s γ vypadne),
  // nebo když m = n (zbývající doba placení je zbývající pojistná doba).
  lemma StejnaRezervaPredOriznutim(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                                   beta: real, gama: real, pojistne: real, t: nat)
    requires m <= n
    requires x + n <= |q|
    requires t <= n
    requires gama == 0.0 || m == n
    ensures Spec.RezervaPredOriznutim(q, v, x, n, m, castka, beta, gama, pojistne, t)
         == Pred.RezervaPredOriznutim(q, v, x, n, m, castka, beta, gama, pojistne, t)
  {
    var z := BS.ZbyvajiciDobaPlaceni(m, t);
    if m == n {
      assert z == n - t;
    } else {
      AlgebraNuloveSazby(gama, castka, RS.Duchod(q, v, x + t, n - t), RS.Duchod(q, v, x + t, z));
    }
  }

  // Mimo oblast změny je rezerva ke konci roku t stejná jako dřív.
  lemma StejnaRezerva(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
                      urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int, t: nat)
    requires Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    requires !Spec.OblastZmeny(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    requires t <= doba
    ensures Pred.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    ensures Spec.RezervaHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, t)
         == Pred.RezervaHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, t)
  {
    StejnePojistne(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere);
    StejneNaklady(katalog, kod);
    var naklady := Spec.NakladyProduktu(katalog, kod);
    var pojistne := Spec.BruttoPojistneHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni,
                                              castkaHalere) as real;
    // Mimo oblast je doba placení rovna pojistné době, nebo je γ nula.
    assert dobaPlaceni == doba || naklady.gamaBp == 0;
    assert naklady.gamaBp == 0 ==> BS.Podil(naklady.gamaBp) == 0.0;
    StejnaRezervaPredOriznutim(Tabulka(qNa100000), Diskont(urokBp), vek, doba, dobaPlaceni,
                               castkaHalere as real, BS.Podil(naklady.betaBp), BS.Podil(naklady.gamaBp),
                               pojistne, t);
    assert Spec.RezervaPresne(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, t)
        == Pred.RezervaPresne(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, t);
  }

  // ---------------------------------------------------------------------
  // Tvrzení, na která ukazuje manifest (oddíly `zmena`)
  // ---------------------------------------------------------------------

  // TarifBruttoPojistne: nemění se vůbec. Pro každý vstup je platnost stejná
  // a pro každý platný vstup je roční brutto pojistné stejné jako dřív.
  lemma BruttoPojistneBezeZmeny(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
                                urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int)
    ensures Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
       <==> Pred.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    ensures Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere) ==>
              (Spec.BruttoPojistneHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
                 == Pred.BruttoPojistneHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni,
                                              castkaHalere))
  {
    StejnaPlatnostVstupu(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere);
    if Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere) {
      StejnePojistne(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere);
    }
  }

  // TarifPrubehRezervy: mimo oblast změny je platnost vstupu stejná a rezerva
  // je v každém roce 0 … doba stejná jako dřív.
  lemma PrubehRezervyBezeZmenyMimoOblast(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
                                         urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat,
                                         castkaHalere: int)
    requires !Spec.OblastZmeny(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    ensures Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
       <==> Pred.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    ensures Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere) ==>
              forall i :: 0 <= i < doba + 1 ==>
                (Spec.RezervaHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, i)
                   == Pred.RezervaHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni,
                                         castkaHalere, i))
  {
    StejnaPlatnostVstupu(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere);
    if Spec.PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere) {
      forall i | 0 <= i < doba + 1
        ensures Spec.RezervaHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, i)
             == Pred.RezervaHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, i)
      {
        StejnaRezerva(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, i);
      }
    }
  }
}
