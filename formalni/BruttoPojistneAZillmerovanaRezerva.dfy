// FORMÁLNÍ SPECIFIKACE – brutto pojistné a zillmerovaná rezerva
// při zkrácené době placení
// Zdroj: specifikace/05-brutto-pojistne-a-zillmerovana-rezerva.md
//
// Značení jako ve zdroji: x věk, n pojistná doba, m doba placení pojistného,
// S pojistná částka, α počáteční, β inkasní a γ správní náklady.
// A(x, n) je JP.Hodnota (specifikace 01), ä(x, k) je RS.Duchod (specifikace 02).

module BruttoPojistneAZillmerovanaRezervaSpec {
  import opened Zaklady
  import JP = JednorazovePojistneSpec
  import RS = RezervaSpec

  // ---------------------------------------------------------------------
  // Katalog nákladů
  // ---------------------------------------------------------------------

  // Česky: Náklady jednoho produktu. Všechny tři hodnoty jsou celé bazické
  // body (1 bod = 0,01 %): α počáteční, β inkasní, γ správní.
  // (Pravidlo 4 „hodnoty jsou celé bazické body“ je splněné typem int.
  // Že mu odpovídá soubor s daty, hlídá načítání CSV v ruční fasádě.)
  datatype Naklady = Naklady(alfaBp: int, betaBp: int, gamaBp: int)

  // Česky: Jeden řádek katalogu – kód produktu a jeho náklady.
  datatype PolozkaKatalogu = PolozkaKatalogu(kod: string, naklady: Naklady)

  // Česky: Náklady jsou platné, když α a γ leží mezi 0 % a 100 % včetně
  // (0 až 10 000 bodů) a β je aspoň 0 % a ostře menší než 100 %
  // (0 až 9 999 bodů). (Pravidla 2 a 3 pro katalog.)
  predicate PlatneNaklady(naklady: Naklady) {
    && 0 <= naklady.alfaBp <= 10000
    && 0 <= naklady.gamaBp <= 10000
    && 0 <= naklady.betaBp < 10000
  }

  // Česky: Katalog je platný, když se v něm žádný kód produktu neopakuje
  // (dva různé řádky mají různé kódy) a každý řádek má platné náklady.
  // Kódy se porovnávají přesně, znak po znaku, takže „A“ a „a“ jsou
  // dva různé kódy. (Pravidla 1 až 3 pro katalog.)
  predicate PlatnyKatalog(katalog: seq<PolozkaKatalogu>) {
    && (forall i, j :: 0 <= i < j < |katalog| ==> katalog[i].kod != katalog[j].kod)
    && (forall i :: 0 <= i < |katalog| ==> PlatneNaklady(katalog[i].naklady))
  }

  // Česky: Produkt je v katalogu, když některý řádek má přesně tento kód.
  predicate JeVKatalogu(katalog: seq<PolozkaKatalogu>, kod: string) {
    exists i :: 0 <= i < |katalog| && katalog[i].kod == kod
  }

  // Česky: Náklady produktu jsou náklady z toho řádku katalogu, který má
  // jeho kód. (V platném katalogu je takový řádek právě jeden.)
  ghost function NakladyProduktu(katalog: seq<PolozkaKatalogu>, kod: string): Naklady
    requires PlatnyKatalog(katalog)
    requires JeVKatalogu(katalog, kod)
  {
    var i :| 0 <= i < |katalog| && katalog[i].kod == kod;
    katalog[i].naklady
  }

  // Česky: Podíl zadaný v bazických bodech jako přesný zlomek:
  // body děleno 10 000 (350 bodů = 3,5 % = 0,035).
  function Podil(bp: int): real {
    bp as real / 10000.0
  }

  // ---------------------------------------------------------------------
  // Vzorce (přesně, ve zlomcích; S v haléřích, α, β, γ jako zlomky)
  // ---------------------------------------------------------------------

  // Česky: Roční brutto pojistné z principu ekvivalence:
  //   B = S · ( A(x, n) + α + γ · ä(x, n) ) / ( (1 − β) · ä(x, m) )
  // Správní náklady γ se počítají po celou pojistnou dobu n,
  // pojistné a inkasní náklady β jen po dobu placení m.
  function BruttoPojistne(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                          alfa: real, beta: real, gama: real): real
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires beta < 1.0
  {
    JmenovatelJeKladny(q, v, x, m, beta);
    castka * (JP.Hodnota(q, v, x, n) + alfa + gama * RS.Duchod(q, v, x, n))
      / ((1.0 - beta) * RS.Duchod(q, v, x, m))
  }

  // Česky: Netto pojistné pro tutéž dobu placení m (bez nákladů):
  //   S · A(x, n) / ä(x, m)
  // Slouží jen k porovnání „brutto není nižší než netto“.
  function NettoPojistneProDobuPlaceni(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real): real
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
  {
    RS.DuchodJeAsponJedna(q, v, x, m);
    castka * JP.Hodnota(q, v, x, n) / RS.Duchod(q, v, x, m)
  }

  // Česky: Zbývající doba placení na konci roku t:
  //   z = m − t pro t < m, jinak z = 0.
  function ZbyvajiciDobaPlaceni(m: nat, t: nat): nat {
    if t < m then m - t else 0
  }

  // Česky: Rezerva před zastropením na konci roku t (t = 0 … n):
  //   W_t = S · A(x+t, n−t) + γ · S · ä(x+t, n−t) − (1 − β) · B · ä(x+t, z)
  // tedy budoucí plnění a budoucí správní náklady minus budoucí pojistné
  // snížené o inkasní náklady. B je NEzaokrouhlené brutto pojistné.
  // Pro z = 0 je ä(x+t, 0) = 0 (tak je definovaný RS.Duchod).
  function RezervaPredZastropenim(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                                  alfa: real, beta: real, gama: real, t: nat): real
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires beta < 1.0
    requires t <= n
  {
    castka * JP.Hodnota(q, v, x + t, n - t)
      + gama * castka * RS.Duchod(q, v, x + t, n - t)
      - (1.0 - beta) * BruttoPojistne(q, v, x, n, m, castka, alfa, beta, gama)
          * RS.Duchod(q, v, x + t, ZbyvajiciDobaPlaceni(m, t))
  }

  // Česky: Větší ze dvou čísel (max).
  function Max(a: real, b: real): real {
    if a >= b then a else b
  }

  // Česky: Zillmerovaná rezerva – rezerva zdola zastropená nulou:
  //   V_t = max(0, W_t)
  function ZillmerovaRezerva(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                             alfa: real, beta: real, gama: real, t: nat): real
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires beta < 1.0
    requires t <= n
  {
    Max(0.0, RezervaPredZastropenim(q, v, x, n, m, castka, alfa, beta, gama, t))
  }

  // ---------------------------------------------------------------------
  // Vstupy a výsledky v jednotkách, ve kterých přicházejí
  // (haléře, bazické body, kód produktu)
  // ---------------------------------------------------------------------

  // Česky: Povolené vstupy – platná tabulka, platný katalog, produkt je
  // v katalogu, a stejné rozsahy jako ve specifikaci 01 (věk 0 nebo více,
  // doba aspoň 1 rok, věk + doba se vejde do tabulky, úroková míra není
  // záporná, pojistná částka není záporná). Navíc doba placení je aspoň
  // 1 rok a nejvýše pojistná doba.
  predicate PlatnyVstup(qNa100000: seq<int>, katalog: seq<PolozkaKatalogu>, kod: string,
                        urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int) {
    && JP.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    && PlatnyKatalog(katalog)
    && JeVKatalogu(katalog, kod)
    && 1 <= dobaPlaceni <= doba
  }

  // Česky: Nezaokrouhlené roční brutto pojistné v haléřích pro produkt
  // z katalogu: do vzorce pro B se dosadí tabulka jako zlomky, diskont
  // z úrokové míry a α, β, γ produktu převedené z bazických bodů na zlomky.
  ghost function BruttoPojistnePresne(qNa100000: seq<int>, katalog: seq<PolozkaKatalogu>, kod: string,
                                      urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int): real
    requires PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    NakladyProduktuJsouPlatne(katalog, kod);
    var naklady := NakladyProduktu(katalog, kod);
    PodilyNakladuVMezich(naklady);
    BruttoPojistne(Tabulka(qNa100000), Diskont(urokBp), vek, doba, dobaPlaceni, castkaHalere as real,
                   Podil(naklady.alfaBp), Podil(naklady.betaBp), Podil(naklady.gamaBp))
  }

  // Česky: Roční brutto pojistné v haléřích, zaokrouhleno matematicky
  // (od poloviny nahoru).
  ghost function BruttoPojistneHalere(qNa100000: seq<int>, katalog: seq<PolozkaKatalogu>, kod: string,
                                      urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int): int
    requires PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
  {
    ZaokrouhliNaHalere(
      BruttoPojistnePresne(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere))
  }

  // Česky: Nezaokrouhlené netto pojistné v haléřích pro tutéž dobu placení
  // (jen k porovnání s brutto pojistným; na produktu nezávisí).
  ghost function NettoPojistnePresne(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat,
                                     dobaPlaceni: nat, castkaHalere: int): real
    requires JP.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    requires 1 <= dobaPlaceni <= doba
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    NettoPojistneProDobuPlaceni(Tabulka(qNa100000), Diskont(urokBp), vek, doba, dobaPlaceni,
                                castkaHalere as real)
  }

  // Česky: Rezerva před zastropením W_t v haléřích pro produkt z katalogu,
  // nezaokrouhlená. Počítá se z NEzaokrouhleného brutto pojistného.
  ghost function RezervaPredZastropenimPresne(qNa100000: seq<int>, katalog: seq<PolozkaKatalogu>, kod: string,
                                              urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat,
                                              castkaHalere: int, t: nat): real
    requires PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    requires t <= doba
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    NakladyProduktuJsouPlatne(katalog, kod);
    var naklady := NakladyProduktu(katalog, kod);
    PodilyNakladuVMezich(naklady);
    RezervaPredZastropenim(Tabulka(qNa100000), Diskont(urokBp), vek, doba, dobaPlaceni, castkaHalere as real,
                           Podil(naklady.alfaBp), Podil(naklady.betaBp), Podil(naklady.gamaBp), t)
  }

  // Česky: Zillmerovaná rezerva v haléřích na konci roku t (t = 0 … n).
  // Nejdřív se rezerva zastropí nulou, V_t = max(0, W_t), a teprve pak
  // se zaokrouhlí matematicky na haléře.
  ghost function ZillmerovaRezervaHalere(qNa100000: seq<int>, katalog: seq<PolozkaKatalogu>, kod: string,
                                         urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat,
                                         castkaHalere: int, t: nat): int
    requires PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    requires t <= doba
  {
    ZaokrouhliNaHalere(
      Max(0.0, RezervaPredZastropenimPresne(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni,
                                            castkaHalere, t)))
  }

  // ---------------------------------------------------------------------
  // Pomocná tvrzení, která formální specifikace potřebuje, aby byla
  // dobře definovaná (aby šlo dělit a aby náklady produktu byly platné).
  // Nejsou to pravidla od matematika, jsou to důsledky pravidel výše
  // a stroj je ověřuje.
  // ---------------------------------------------------------------------

  lemma KladnySoucin(a: real, b: real)
    requires 0.0 < a
    requires 0.0 < b
    ensures 0.0 < a * b
  {
  }

  // Jmenovatel (1 − β) · ä(x, m) je kladný: β < 100 % a důchod na aspoň
  // jeden rok je aspoň 1.
  lemma JmenovatelJeKladny(q: seq<real>, v: real, x: nat, m: nat, beta: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m
    requires x + m <= |q|
    requires beta < 1.0
    ensures 0.0 < (1.0 - beta) * RS.Duchod(q, v, x, m)
  {
    RS.DuchodJeAsponJedna(q, v, x, m);
    KladnySoucin(1.0 - beta, RS.Duchod(q, v, x, m));
  }

  // Náklady produktu z platného katalogu jsou platné a jsou to náklady
  // z kteréhokoli (tedy jediného) řádku s jeho kódem.
  lemma NakladyProduktuJsouPlatne(katalog: seq<PolozkaKatalogu>, kod: string)
    requires PlatnyKatalog(katalog)
    requires JeVKatalogu(katalog, kod)
    ensures PlatneNaklady(NakladyProduktu(katalog, kod))
    ensures forall i :: 0 <= i < |katalog| && katalog[i].kod == kod
              ==> NakladyProduktu(katalog, kod) == katalog[i].naklady
  {
  }

  // Platné náklady převedené na zlomky: α a γ jsou mezi 0 a 1, β je
  // aspoň 0 a ostře menší než 1, takže vzorec pro B má smysl (nedělí se nulou).
  lemma PodilyNakladuVMezich(naklady: Naklady)
    requires PlatneNaklady(naklady)
    ensures 0.0 <= Podil(naklady.alfaBp) <= 1.0
    ensures 0.0 <= Podil(naklady.betaBp) < 1.0
    ensures 0.0 <= Podil(naklady.gamaBp) <= 1.0
  {
  }


  // Česky: Co musí vždy platit pro brutto pojistné –
  //  - není nižší než netto pojistné pro tutéž dobu placení (nezaokrouhlené
  //    hodnoty) a totéž pořadí platí i po zaokrouhlení,
  //  - při nulových nákladech a m = n se rovná ročnímu netto pojistnému ze
  //    specifikace 02,
  //  - není záporné.
  ghost predicate VlastnostiPojistneho(qNa100000: seq<int>, katalog: seq<PolozkaKatalogu>, kod: string,
      urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int, vysledek: int)
    requires PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
  {
    && NettoPojistnePresne(qNa100000, urokBp, vek, doba, dobaPlaceni, castkaHalere)
         <= BruttoPojistnePresne(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    && ZaokrouhliNaHalere(NettoPojistnePresne(qNa100000, urokBp, vek, doba, dobaPlaceni, castkaHalere)) <= vysledek
    && ((dobaPlaceni == doba && NakladyProduktu(katalog, kod) == Naklady(0, 0, 0))
          ==> vysledek == RS.RocniPojistneHalere(qNa100000, urokBp, vek, doba, castkaHalere))
    && 0 <= vysledek
  }

  // Česky: Co musí vždy platit pro zillmerovanou rezervu –
  //  - rezerva není v žádném roce záporná, V_0 = 0 a V_n = S,
  //  - při nulových nákladech a m = n je to netto rezerva ze specifikace 02,
  //    jen zdola zastropená nulou.
  ghost predicate VlastnostiRezervy(qNa100000: seq<int>, katalog: seq<PolozkaKatalogu>, kod: string,
      urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int, vysledek: seq<int>)
    requires PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
  {
    && |vysledek| == doba + 1
    && (forall t :: 0 <= t <= doba ==> 0 <= vysledek[t])
    && vysledek[0] == 0
    && vysledek[doba] == castkaHalere
    && ((dobaPlaceni == doba && NakladyProduktu(katalog, kod) == Naklady(0, 0, 0))
          ==> (forall t :: 0 <= t <= doba ==>
                 vysledek[t] == (if RS.RezervaHalere(qNa100000, urokBp, vek, doba, castkaHalere, t) < 0 then 0
                                 else RS.RezervaHalere(qNa100000, urokBp, vek, doba, castkaHalere, t))))
  }
}
