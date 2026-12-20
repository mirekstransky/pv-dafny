// IMPLEMENTACE – ověřený validátor úmrtnostní tabulky
// Specifikace: formalni/Zaklady.dfy (PlatnyVstupTabulky)
//
// Volá se po načtení dat z „katalogu“ (CSV). Je dokázáno, že vrátí true
// právě tehdy, když tabulka splňuje pravidla ze specifikace.

module OvereniTabulky {
  import opened Zaklady

  method JePlatna(qNa100000: seq<int>) returns (ok: bool)
    ensures ok <==> PlatnyVstupTabulky(qNa100000)
  {
    if |qNa100000| == 0 {
      return false;
    }
    var i := 0;
    while i < |qNa100000|
      invariant 0 <= i <= |qNa100000|
      invariant forall j :: 0 <= j < i ==> 0 <= qNa100000[j] <= 100000
    {
      if qNa100000[i] < 0 || qNa100000[i] > 100000 {
        return false;
      }
      i := i + 1;
    }
    ok := qNa100000[|qNa100000| - 1] == 100000;
  }
}
