// IMPLEMENTACE – zkušební výpočet pro testy nástroje

module ZkusebniSleva {
  import opened Zaklady
  import Spec = ZkusebniSlevaSpec

  method Vypocti(cenaHalere: int, slevaBp: int) returns (halere: int)
    requires Spec.PlatnyVstup(cenaHalere, slevaBp)
    ensures halere == Spec.Halere(cenaHalere, slevaBp)
    ensures 0 <= halere
  {
    var presne := Spec.Presne(cenaHalere, slevaBp);
    NezapornySoucin(cenaHalere as real, (10000 - slevaBp) as real);
    assert 0.0 <= presne;
    halere := ZaokrouhliNaHalere(presne);
  }
}
