// FORMÁLNÍ SPECIFIKACE – brutto pojistné a zillmerovaná rezerva
// při zkrácené době placení
// Zdroj: specifikace/05-brutto-pojistne-a-zillmerovana-rezerva.md
//
// Vzorce jsou opsané ze specifikace bez úprav. A(x, n) je `JP.Hodnota`
// (specifikace 01), ä(x, k) je `R.Duchod` (specifikace 02).

module BruttoSpecA {
  import opened Zaklady
  import JP = JednorazovePojistneSpec
  import R = RezervaSpec

  // ---------------------------------------------------------------------
  // Katalog nákladů (oddíl „Katalog nákladů“)
  // ---------------------------------------------------------------------

  // Česky: Jeden řádek katalogu nákladů: kód produktu a tři parametry
  // nákladů v bazických bodech (1 bod = 0,01 %).
  // Pravidlo 4 „hodnoty jsou celé bazické body“ je splněné tím, že jsou
  // to celá čísla. Že tomu odpovídá soubor s daty, musí hlídat načítání CSV.
  datatype PolozkaKatalogu = PolozkaKatalogu(kod: string, alfaBp: int, betaBp: int, gamaBp: int)

  // Česky: Parametry jednoho řádku jsou v povolených mezích:
  //   α a γ mezi 0 % a 100 % včetně            (pravidlo 2)
  //   β aspoň 0 % a ostře menší než 100 %      (pravidlo 3)
  predicate PlatnaPolozka(p: PolozkaKatalogu) {
    && 0 <= p.alfaBp <= 10000
    && 0 <= p.betaBp < 10000
    && 0 <= p.gamaBp <= 10000
  }

  // Česky: Katalog je platný, když
  //  1. žádný kód produktu v něm není dvakrát (kódy se porovnávají přesně,
  //     znak po znaku, záleží na velikosti písmen),
  //  2. každý řádek má parametry v povolených mezích.
  // Prázdný katalog specifikace nezakazuje, proto ho nezakazuje ani tento
  // predikát (jen v něm není žádný produkt, se kterým by šlo počítat).
  predicate PlatnyKatalog(katalog: seq<PolozkaKatalogu>) {
    && (forall i, j :: 0 <= i < j < |katalog| ==> katalog[i].kod != katalog[j].kod)
    && (forall i :: 0 <= i < |katalog| ==> PlatnaPolozka(katalog[i]))
  }

  // Česky: Produkt s daným kódem v katalogu je (některý řádek má přesně
  // tento kód).
  predicate JeVKatalogu(katalog: seq<PolozkaKatalogu>, produkt: string) {
    exists i :: 0 <= i < |katalog| && katalog[i].kod == produkt
  }

  // Česky: Řádek katalogu s daným kódem produktu. Prochází se od začátku
  // a vezme se první shoda; v platném katalogu je shoda jen jedna (viz
  // tvrzení `PolozkaProduktuJeJedina` níže), takže na pořadí nezáleží.
  function PolozkaProduktu(katalog: seq<PolozkaKatalogu>, produkt: string): (p: PolozkaKatalogu)
    requires JeVKatalogu(katalog, produkt)
    ensures p in katalog
    ensures p.kod == produkt
  {
    if katalog[0].kod == produkt then katalog[0]
    else
      ProduktJeVeZbytkuKatalogu(katalog, produkt);
      PolozkaProduktu(katalog[1..], produkt)
  }

  // Česky: Parametry nákladů jako přesné zlomky (podíly), ne v bazických
  // bodech: α a γ jsou podíly z pojistné částky, β podíl z brutto pojistného.
  datatype Naklady = Naklady(alfa: real, beta: real, gama: real)

  // Česky: Stejné meze jako u řádku katalogu, jen pro zlomky:
  // α a γ mezi 0 a 1 včetně, β aspoň 0 a ostře menší než 1.
  predicate PlatneNaklady(naklady: Naklady) {
    && 0.0 <= naklady.alfa <= 1.0
    && 0.0 <= naklady.beta < 1.0
    && 0.0 <= naklady.gama <= 1.0
  }

  // Česky: Převod řádku katalogu z bazických bodů na zlomky:
  // 1 bod = 0,01 %, tedy hodnota dělená 10 000.
  function NakladyPolozky(p: PolozkaKatalogu): Naklady {
    Naklady(
      p.alfaBp as real / 10000.0,
      p.betaBp as real / 10000.0,
      p.gamaBp as real / 10000.0)
  }

  // Česky: Náklady produktu = řádek katalogu s jeho kódem, převedený na zlomky.
  function NakladyProduktu(katalog: seq<PolozkaKatalogu>, produkt: string): Naklady
    requires JeVKatalogu(katalog, produkt)
  {
    NakladyPolozky(PolozkaProduktu(katalog, produkt))
  }

  // ---------------------------------------------------------------------
  // Vzorce (oddíl „Vzorce“)
  // ---------------------------------------------------------------------

  // Česky: Roční brutto pojistné, nezaokrouhlené:
  //   B = S · ( A(x, n) + α + γ · ä(x, n) ) / ( (1 − β) · ä(x, m) )
  // n je pojistná doba, m doba placení pojistného.
  function BruttoPojistne(q: seq<real>, v: real, x: nat, n: nat, m: nat,
                          castka: real, naklady: Naklady): real
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires PlatneNaklady(naklady)
  {
    JmenovatelJeKladny(q, v, x, m, naklady.beta);
    castka * (JP.Hodnota(q, v, x, n) + naklady.alfa + naklady.gama * R.Duchod(q, v, x, n))
      / ((1.0 - naklady.beta) * R.Duchod(q, v, x, m))
  }

  // Česky: Netto pojistné pro tutéž dobu placení m, nezaokrouhlené:
  //   S · A(x, n) / ä(x, m)
  // Je to hodnota, se kterou se brutto pojistné porovnává v oddílu
  // „Co musí vždy platit“ (brutto nesmí být nižší).
  function NettoPojistneProDobuPlaceni(q: seq<real>, v: real, x: nat, n: nat, m: nat,
                                       castka: real): real
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
  {
    R.DuchodJeAsponJedna(q, v, x, m);
    castka * JP.Hodnota(q, v, x, n) / R.Duchod(q, v, x, m)
  }

  // Česky: Zbývající doba placení na konci roku t:
  //   z = m − t pro t < m, jinak z = 0
  function ZbyvajiciDobaPlaceni(m: nat, t: nat): nat {
    if t < m then m - t else 0
  }

  // Česky: Rezerva před zastropením na konci roku t (t = 0 … n): budoucí
  // plnění a budoucí správní náklady minus budoucí pojistné snížené
  // o inkasní náklady:
  //   W_t = S · A(x+t, n−t) + γ · S · ä(x+t, n−t) − (1 − β) · B · ä(x+t, z)
  // B je NEzaokrouhlené brutto pojistné, z zbývající doba placení.
  function RezervaPredZastropenim(q: seq<real>, v: real, x: nat, n: nat, m: nat,
                                  castka: real, naklady: Naklady, t: nat): real
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires PlatneNaklady(naklady)
    requires t <= n
  {
    castka * JP.Hodnota(q, v, x + t, n - t)
      + naklady.gama * castka * R.Duchod(q, v, x + t, n - t)
      - (1.0 - naklady.beta) * BruttoPojistne(q, v, x, n, m, castka, naklady)
          * R.Duchod(q, v, x + t, ZbyvajiciDobaPlaceni(m, t))
  }

  // Česky: Větší ze dvou čísel.
  function Max(a: real, b: real): real {
    if a >= b then a else b
  }

  // Česky: Zillmerovaná rezerva na konci roku t, nezaokrouhlená –
  // rezerva před zastropením, zdola zastropená nulou:
  //   V_t = max(0, W_t)
  function ZillmerovanaRezerva(q: seq<real>, v: real, x: nat, n: nat, m: nat,
                               castka: real, naklady: Naklady, t: nat): real
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires PlatneNaklady(naklady)
    requires t <= n
  {
    Max(0.0, RezervaPredZastropenim(q, v, x, n, m, castka, naklady, t))
  }

  // ---------------------------------------------------------------------
  // Vstupy, jednotky a zaokrouhlení
  // (oddíly „Vstupy a jejich rozsahy“ a „Zaokrouhlení“)
  // ---------------------------------------------------------------------

  // Česky: Povolené vstupy:
  //  - věk, doba, úroková míra a pojistná částka jako ve specifikaci 01
  //    (platná tabulka, úrok aspoň 0, doba aspoň 1 rok, věk + doba se
  //    vejde do tabulky, částka aspoň 0),
  //  - platný katalog nákladů a produkt, který v něm je,
  //  - doba placení aspoň 1 rok a nejvýše pojistná doba.
  // Rok t (0 až doba) se kontroluje zvlášť u rezervy.
  predicate PlatnyVstup(qNa100000: seq<int>, katalog: seq<PolozkaKatalogu>, produkt: string,
                        urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int) {
    && JP.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    && PlatnyKatalog(katalog)
    && JeVKatalogu(katalog, produkt)
    && 1 <= dobaPlaceni <= doba
  }

  // Česky: Roční brutto pojistné v haléřích, zaokrouhleno matematicky
  // (od poloviny nahoru).
  function BruttoPojistneHalere(qNa100000: seq<int>, katalog: seq<PolozkaKatalogu>, produkt: string,
                                urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat,
                                castkaHalere: int): int
    requires PlatnyVstup(qNa100000, katalog, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere)
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    NakladyProduktuJsouPlatne(katalog, produkt);
    ZaokrouhliNaHalere(
      BruttoPojistne(Tabulka(qNa100000), Diskont(urokBp), vek, doba, dobaPlaceni,
                     castkaHalere as real, NakladyProduktu(katalog, produkt)))
  }

  // Česky: Zillmerovaná rezerva v haléřích na konci roku t. Počítá se
  // z NEzaokrouhleného brutto pojistného, nejdřív se zastropí nulou
  // a teprve potom zaokrouhlí matematicky (od poloviny nahoru).
  function ZillmerovanaRezervaHalere(qNa100000: seq<int>, katalog: seq<PolozkaKatalogu>, produkt: string,
                                     urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat,
                                     castkaHalere: int, t: nat): int
    requires PlatnyVstup(qNa100000, katalog, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    requires t <= doba
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    NakladyProduktuJsouPlatne(katalog, produkt);
    ZaokrouhliNaHalere(
      ZillmerovanaRezerva(Tabulka(qNa100000), Diskont(urokBp), vek, doba, dobaPlaceni,
                          castkaHalere as real, NakladyProduktu(katalog, produkt), t))
  }

  // ---------------------------------------------------------------------
  // Pomocná tvrzení, která formální specifikace potřebuje, aby byla
  // dobře definovaná (aby šlo dělit a aby hledání v katalogu vždy něco
  // našlo). Nejsou to pravidla od matematika, jsou to důsledky pravidel
  // výše a stroj je ověřuje.
  // ---------------------------------------------------------------------

  // Když produkt v katalogu je a není to první řádek, je ve zbytku katalogu.
  lemma ProduktJeVeZbytkuKatalogu(katalog: seq<PolozkaKatalogu>, produkt: string)
    requires JeVKatalogu(katalog, produkt)
    requires katalog[0].kod != produkt
    ensures JeVKatalogu(katalog[1..], produkt)
  {
    var i :| 0 <= i < |katalog| && katalog[i].kod == produkt;
    assert katalog[1..][i - 1].kod == produkt;
  }

  // V platném katalogu je řádek s daným kódem jen jeden, takže
  // `PolozkaProduktu` nezávisí na tom, že bere první shodu.
  lemma PolozkaProduktuJeJedina(katalog: seq<PolozkaKatalogu>, produkt: string, i: nat)
    requires PlatnyKatalog(katalog)
    requires i < |katalog|
    requires katalog[i].kod == produkt
    ensures JeVKatalogu(katalog, produkt)
    ensures PolozkaProduktu(katalog, produkt) == katalog[i]
  {
    var p := PolozkaProduktu(katalog, produkt);
    var j :| 0 <= j < |katalog| && katalog[j] == p;
    if j != i {
      assert katalog[i].kod == katalog[j].kod;
      assert false;
    }
  }

  // Náklady produktu z platného katalogu jsou v povolených mezích.
  lemma NakladyProduktuJsouPlatne(katalog: seq<PolozkaKatalogu>, produkt: string)
    requires PlatnyKatalog(katalog)
    requires JeVKatalogu(katalog, produkt)
    ensures PlatneNaklady(NakladyProduktu(katalog, produkt))
  {
    var p := PolozkaProduktu(katalog, produkt);
    var j :| 0 <= j < |katalog| && katalog[j] == p;
    assert PlatnaPolozka(katalog[j]);
  }

  // Jmenovatel ve vzorci pro brutto pojistné je kladný: (1 − β) je kladné,
  // protože β < 1, a důchod na aspoň jeden rok je aspoň 1.
  lemma JmenovatelJeKladny(q: seq<real>, v: real, x: nat, m: nat, beta: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m
    requires x + m <= |q|
    requires beta < 1.0
    ensures 0.0 < (1.0 - beta) * R.Duchod(q, v, x, m)
  {
    R.DuchodJeAsponJedna(q, v, x, m);
    var a := 1.0 - beta;
    var d := R.Duchod(q, v, x, m);
    NezapornySoucin(a, d - 1.0);
    assert a * d == a + a * (d - 1.0);
  }
}
