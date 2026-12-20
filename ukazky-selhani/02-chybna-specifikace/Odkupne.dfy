// UKÁZKA SELHÁNÍ 2 – chybná formální specifikace
//
// Česká specifikace (specifikace.md v této složce) říká: v prvních dvou
// letech, tedy pro rok 0 a 1, je odkupné nula. Formální specifikace níže
// má omylem „rok <= 2“.
//
// Spuštění:  python pv.py selhani
// Očekávaný výsledek: důkaz PROJDE (kód odpovídá formální specifikaci),
// ale kontrolní příklad matematika pro rok 2 NESEDÍ.

module OdkupneChybnaSpec {
  function Odkupne(rezervaHalere: int, rok: nat, srazkaBp: int): int
    requires 0 <= srazkaBp <= 10000
  {
    if rok <= 2 || rezervaHalere <= 0 then 0   // CHYBA PŘEPISU: správně je rok < 2
    else (rezervaHalere * (10000 - srazkaBp)) / 10000
  }
}

module OdkupneDokazanaImplementace {
  import Spec = OdkupneChybnaSpec

  method Odkupne(rezervaHalere: int, rok: nat, srazkaBp: int) returns (odkupneHalere: int)
    requires 0 <= srazkaBp <= 10000
    ensures odkupneHalere == Spec.Odkupne(rezervaHalere, rok, srazkaBp)
  {
    if rok <= 2 || rezervaHalere <= 0 {
      odkupneHalere := 0;
    } else {
      odkupneHalere := (rezervaHalere * (10000 - srazkaBp)) / 10000;
    }
  }
}

// Kontrolní příklady z tabulky ve specifikace.md, převedené na haléře
// a bazické body: (rezerva, rok, srážka, očekávané odkupné).
method Zkontroluj(rezervaHalere: int, rok: nat, srazkaBp: int, ocekavanoHalere: int)
  requires 0 <= srazkaBp <= 10000
{
  var spocteno := OdkupneDokazanaImplementace.Odkupne(rezervaHalere, rok, srazkaBp);
  if spocteno == ocekavanoHalere {
    print "OK     rok ", rok, ": ", spocteno, " haléřů\n";
  } else {
    print "NESEDÍ rok ", rok, ": očekáváno ", ocekavanoHalere, ", spočteno ", spocteno, " haléřů\n";
  }
}

method Main() {
  Zkontroluj(10000000, 0, 500, 0);
  Zkontroluj(10000000, 1, 500, 0);
  Zkontroluj(10000000, 2, 500, 9500000);
  Zkontroluj(12345678, 5, 350, 11913579);
}
