// IMPLEMENTACE – ověřený validátor katalogu nákladů a hledání produktu
// Specifikace: formalni/BruttoPojistneAZillmerovanaRezerva.dfy
//              (PlatnyKatalog, JeVKatalogu, NakladyProduktu)
//
// Volá se po načtení katalogu z CSV. Je dokázáno, že JePlatny vrátí true
// právě tehdy, když katalog splňuje pravidla ze specifikace 05, a že
// hledání produktu vrací přesně to, co říká specifikace.

module OvereniKatalogu {
  import opened BruttoPojistneAZillmerovanaRezervaSpec

  method JePlatny(katalog: seq<PolozkaKatalogu>) returns (ok: bool)
    ensures ok <==> PlatnyKatalog(katalog)
  {
    var i := 0;
    while i < |katalog|
      invariant 0 <= i <= |katalog|
      invariant forall a :: 0 <= a < i ==> PlatneNaklady(katalog[a].naklady)
      invariant forall a, b :: 0 <= a < b < i ==> katalog[a].kod != katalog[b].kod
    {
      if !PlatneNaklady(katalog[i].naklady) {
        return false;
      }
      // Kód na řádku i se nesmí shodovat s žádným dřívějším řádkem.
      var j := 0;
      while j < i
        invariant 0 <= j <= i
        invariant forall a :: 0 <= a < j ==> katalog[a].kod != katalog[i].kod
      {
        if katalog[j].kod == katalog[i].kod {
          return false;
        }
        j := j + 1;
      }
      i := i + 1;
    }
    return true;
  }

  method Obsahuje(katalog: seq<PolozkaKatalogu>, kod: string) returns (ano: bool)
    ensures ano <==> JeVKatalogu(katalog, kod)
  {
    var i := 0;
    while i < |katalog|
      invariant 0 <= i <= |katalog|
      invariant forall j :: 0 <= j < i ==> katalog[j].kod != kod
    {
      if katalog[i].kod == kod {
        return true;
      }
      i := i + 1;
    }
    return false;
  }

  method Najdi(katalog: seq<PolozkaKatalogu>, kod: string) returns (naklady: Naklady)
    requires PlatnyKatalog(katalog)
    requires JeVKatalogu(katalog, kod)
    ensures naklady == NakladyProduktu(katalog, kod)
    ensures PlatneNaklady(naklady)
  {
    var i := 0;
    while katalog[i].kod != kod
      invariant 0 <= i < |katalog|
      invariant forall j :: 0 <= j < i ==> katalog[j].kod != kod
      decreases |katalog| - i
    {
      i := i + 1;
    }
    NakladyProduktuJsouPlatne(katalog, kod);
    naklady := katalog[i].naklady;
  }
}
