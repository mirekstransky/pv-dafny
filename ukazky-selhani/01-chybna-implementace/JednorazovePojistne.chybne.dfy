// UKÁZKA SELHÁNÍ 1 – chybná implementace
//
// Stejná metoda jako implementace/JednorazovePojistne.dfy, jen s jednou
// typickou chybou „o jedna“: bere úmrtnost o rok starší osoby.
// Specifikace je beze změny.
//
// Spuštění:  python pv.py selhani
// Očekávaný výsledek: Dafny ověření ODMÍTNE. Žádný test k tomu není potřeba.

include "../../formalni/Zaklady.dfy"
include "../../formalni/JednorazovePojistne.dfy"
include "../../formalni/Rezerva.dfy"
include "../../implementace/Lemmata.dfy"

module JednorazovePojistneChybne {
  import opened Zaklady
  import opened Algebra
  import opened Lemmata
  import Spec = JednorazovePojistneSpec

  method Vypocti(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int)
    returns (pojistneHalere: int)
    requires Spec.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    ensures pojistneHalere == Spec.Halere(qNa100000, urokBp, vek, doba, castkaHalere)
    ensures 0 <= pojistneHalere <= castkaHalere
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var q := Tabulka(qNa100000);
    var v := Diskont(urokBp);

    HodnotaNaKonci(q, v, vek + doba);
    var a := 1.0;
    var t := doba;
    while t > 0
      invariant 0 <= t <= doba
      invariant a == Spec.Hodnota(q, v, vek + t, doba - t)
    {
      HodnotaRekurze(q, v, vek + t - 1, doba - t + 1);
      a := KrokHodnoty(v, q[vek + t], a);   // CHYBA: správně je q[vek + t - 1]
      t := t - 1;
    }

    HodnotaVMezich(q, v, vek, doba);
    var castka := castkaHalere as real;
    NezapornySoucin(castka, a);
    SoucinNeprevysiCinitel(castka, a);
    ZaokrouhleniVMezich(castka * a, castkaHalere);
    pojistneHalere := ZaokrouhliNaHalere(castka * a);
  }
}
