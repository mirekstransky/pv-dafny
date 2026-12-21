// IMPLEMENTACE – zkušební výpočet pro testy nástroje, verze po změně

module ZkusebniSleva {
  import opened Zaklady
  import Spec = ZkusebniSlevaSpec
  import Pred = ZkusebniSlevaPredSpec

  method Vypocti(cenaHalere: int, slevaBp: int) returns (halere: int)
    requires Spec.PlatnyVstup(cenaHalere, slevaBp)
    ensures halere == Spec.Halere(cenaHalere, slevaBp)
    ensures 0 <= halere
  {
    var presne := Spec.Presne(cenaHalere, slevaBp);
    NezapornySoucin(cenaHalere as real, (10000 - Spec.UcinnaSleva(slevaBp)) as real);
    assert 0.0 <= presne;
    halere := ZaokrouhliNaHalere(presne);
  }

  // Mimo oblast změny (sleva nejvýš 50 %) je všechno jako dřív.
  lemma BezeZmenyMimoOblast(cenaHalere: int, slevaBp: int)
    requires !Spec.OblastZmeny(cenaHalere, slevaBp)
    ensures Spec.PlatnyVstup(cenaHalere, slevaBp) <==> Pred.PlatnyVstup(cenaHalere, slevaBp)
    ensures Spec.PlatnyVstup(cenaHalere, slevaBp) ==>
              Spec.Halere(cenaHalere, slevaBp) == Pred.Halere(cenaHalere, slevaBp)
  {
  }
}
