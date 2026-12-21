// FORMÁLNÍ SPECIFIKACE – tarif kapitálového životního pojištění:
// roční brutto pojistné a rezerva
// Zdroj: specifikace/10-tarif-brutto-a-rezerva.md
//
// Značení jako ve zdroji: x věk, n pojistná doba, m doba placení pojistného,
// S pojistná částka, α, β, γ sazby nákladů produktu z katalogu.
// A(y, d) je JP.Hodnota (specifikace 01), ä(y, d) je RS.Duchod (specifikace 02).
// Obě funkce jsou definované i pro dobu 0 a dávají přesně to, co zdroj žádá:
// A(y, 0) = 1 a ä(y, 0) = 0.
//
// Specifikace popisuje, co počítá stávající kód. Od specifikace 05 se liší:
// sazby nákladů se nekontrolují, při opakovaném kódu platí poslední řádek
// katalogu, rezerva se počítá ze ZAOKROUHLENÉHO pojistného a zaokrouhluje se
// od poloviny směrem od nuly.
//
// Změna HD-4471: γ se v rezervě násobí důchodem na zbývající POJISTNOU dobu
// n − t (dřív na zbývající dobu placení z). Kterých vstupů se změna týká,
// říká predikát OblastZmeny níže.

module TarifBruttoARezervaSpec {
  import opened Zaklady
  import JP = JednorazovePojistneSpec
  import RS = RezervaSpec
  import BS = BruttoPojistneAZillmerovanaRezervaSpec

  // ---------------------------------------------------------------------
  // Katalog nákladů
  // (řádek katalogu BS.PolozkaKatalogu, sazby BS.Naklady v bazických bodech,
  // „produkt je v katalogu“ BS.JeVKatalogu a převod bodů na zlomek BS.Podil
  // jsou ze specifikace 05; nic se nekopíruje)
  // ---------------------------------------------------------------------

  // Česky: Sazby nákladů produktu jsou sazby z POSLEDNÍHO řádku katalogu,
  // který má přesně tento kód. Katalog se prochází od konce: když má poslední
  // řádek hledaný kód, platí jeho sazby; jinak se hledá stejně v katalogu bez
  // posledního řádku. Kódy se porovnávají přesně, znak po znaku (záleží na
  // velikosti písmen, nic se neořezává).
  function NakladyProduktu(katalog: seq<BS.PolozkaKatalogu>, kod: string): BS.Naklady
    requires BS.JeVKatalogu(katalog, kod)
    decreases |katalog|
  {
    var posledni := katalog[|katalog| - 1];
    if posledni.kod == kod then posledni.naklady
    else
      KodJeIBezPoslednihoRadku(katalog, kod);
      NakladyProduktu(katalog[..|katalog| - 1], kod)
  }

  // ---------------------------------------------------------------------
  // Zaokrouhlení
  // ---------------------------------------------------------------------

  // Česky: Zaokrouhlení na celé haléře od poloviny směrem od nuly.
  // Pro nezáporné číslo je to matematické zaokrouhlení ze specifikace 00
  // (od poloviny nahoru). Záporné číslo se zaokrouhlí jako jeho absolutní
  // hodnota a znaménko se vrátí: −0,5 haléře dá −1 haléř.
  function ZaokrouhliOdNuly(x: real): int {
    if x >= 0.0 then ZaokrouhliNaHalere(x) else -ZaokrouhliNaHalere(-x)
  }

  // ---------------------------------------------------------------------
  // Vzorce (přesně, ve zlomcích; S v haléřích, α, β, γ jako zlomky)
  // ---------------------------------------------------------------------

  // Česky: Krok 1 – nezaokrouhlené roční brutto pojistné:
  //   B_přesné = S · ( A(x, n) + α + γ · ä(x, n) ) / ( (1 − β) · ä(x, m) )
  // V čitateli je důchod na celou pojistnou dobu n, ve jmenovateli důchod na
  // dobu placení m. Sazby nejsou nijak omezené, jen β nesmí být přesně 100 %
  // (jinak by byl jmenovatel nula).
  function BruttoPojistnePresne(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                                alfa: real, beta: real, gama: real): real
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires beta != 1.0
  {
    JmenovatelNeniNula(q, v, x, m, beta);
    castka * (JP.Hodnota(q, v, x, n) + alfa + gama * RS.Duchod(q, v, x, n))
      / ((1.0 - beta) * RS.Duchod(q, v, x, m))
  }

  // Česky: Krok 2 – rezerva ke konci roku t před oříznutím a zaokrouhlením:
  //   R_t = S · A(x+t, n−t) + γ · S · ä(x+t, n−t) − (1 − β) · B · ä(x+t, z)
  // kde z je zbývající počet plateb pojistného: z = m − t pro t < m, jinak
  // z = 0 (BS.ZbyvajiciDobaPlaceni). Parametr `pojistne` je roční brutto
  // pojistné B dosazené do vzorce; sazba α ve vzorci není. Sazba γ se násobí
  // důchodem na zbývající pojistnou dobu n − t (změna HD-4471); důchodem na
  // zbývající dobu placení z se násobí jen člen s pojistným B.
  function RezervaPredOriznutim(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                                beta: real, gama: real, pojistne: real, t: nat): real
    requires m <= n
    requires x + n <= |q|
    requires t <= n
  {
    var z := BS.ZbyvajiciDobaPlaceni(m, t);
    castka * JP.Hodnota(q, v, x + t, n - t)
      + gama * castka * RS.Duchod(q, v, x + t, n - t)
      - (1.0 - beta) * pojistne * RS.Duchod(q, v, x + t, z)
  }

  // Česky: Výsledná rezerva z rezervy před oříznutím:
  //   V_t = R_t zaokrouhlené na haléře (od poloviny směrem od nuly), když R_t ≥ 0,
  //   V_t = 0, když R_t < 0.
  // Je to totéž jako „nejdřív oříznout zápornou hodnotu na nulu a pak
  // zaokrouhlit“.
  function OriznutaAZaokrouhlena(r: real): int {
    if r >= 0.0 then ZaokrouhliOdNuly(r) else 0
  }

  // ---------------------------------------------------------------------
  // Vstupy a výsledky v jednotkách, ve kterých přicházejí
  // (haléře, bazické body, kód produktu)
  // ---------------------------------------------------------------------

  // Česky: Povolené vstupy, společné pro pojistné i rezervu –
  //  - úmrtnostní tabulka je platná podle specifikace 00 a obsahuje všechny
  //    věky, které výpočet čte (x až x + n − 1, tedy má aspoň x + n věků),
  //  - produkt je v katalogu nákladů (přesná shoda kódu),
  //  - sazba β produktu není přesně 100 % (10 000 bodů); jiná kontrola sazeb
  //    není, smí být i záporné nebo nad 100 %,
  //  - věk je nejméně 18,
  //  - doba je nejméně 5 let a věk + doba je nejvýše 85,
  //  - doba placení je od 1 do doby včetně,
  //  - úroková míra je od 0 % do 6 % včetně (0 až 600 bodů),
  //  - pojistná částka je nejméně 10 000,00 Kč (1 000 000 haléřů); horní mez
  //    není.
  predicate PlatnyVstup(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
                        urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int) {
    && PlatnyVstupTabulky(qNa100000)
    && vek + doba <= |qNa100000|
    && BS.JeVKatalogu(katalog, kod)
    && NakladyProduktu(katalog, kod).betaBp != 10000
    && 18 <= vek
    && 5 <= doba
    && vek + doba <= 85
    && 1 <= dobaPlaceni <= doba
    && 0 <= urokBp <= 600
    && 1000000 <= castkaHalere
  }

  // Česky: Roční brutto pojistné B v haléřích: do vzorce pro B_přesné se
  // dosadí tabulka jako zlomky, diskont z úrokové míry a sazby α, β, γ
  // produktu převedené z bazických bodů na zlomky. Výsledek se zaokrouhlí na
  // haléře od poloviny směrem od nuly.
  ghost function BruttoPojistneHalere(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
                                      urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int): int
    requires PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var naklady := NakladyProduktu(katalog, kod);
    PodilNeniJedna(naklady.betaBp);
    ZaokrouhliOdNuly(
      BruttoPojistnePresne(Tabulka(qNa100000), Diskont(urokBp), vek, doba, dobaPlaceni, castkaHalere as real,
                           BS.Podil(naklady.alfaBp), BS.Podil(naklady.betaBp), BS.Podil(naklady.gamaBp)))
  }

  // Česky: Rezerva R_t v haléřích před oříznutím a zaokrouhlením. Za B se do
  // vzorce dosazuje roční brutto pojistné UŽ ZAOKROUHLENÉ na haléře
  // (BruttoPojistneHalere), ne B_přesné.
  ghost function RezervaPresne(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
                               urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int,
                               t: nat): real
    requires PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    requires t <= doba
  {
    var naklady := NakladyProduktu(katalog, kod);
    RezervaPredOriznutim(Tabulka(qNa100000), Diskont(urokBp), vek, doba, dobaPlaceni, castkaHalere as real,
                         BS.Podil(naklady.betaBp), BS.Podil(naklady.gamaBp),
                         BruttoPojistneHalere(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni,
                                              castkaHalere) as real,
                         t)
  }

  // Česky: Rezerva V_t v haléřích ke konci roku t (t = 0 … n): záporná R_t se
  // nahradí nulou, nezáporná se zaokrouhlí na haléře od poloviny směrem od
  // nuly.
  ghost function RezervaHalere(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
                               urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int,
                               t: nat): int
    requires PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    requires t <= doba
  {
    OriznutaAZaokrouhlena(
      RezervaPresne(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere, t))
  }

  // Česky: Co musí vždy platit pro průběh rezervy (jedna hodnota pro každý
  // rok 0 … n) –
  //  - rezerva není v žádném roce záporná,
  //  - V_n = S (ke konci pojistné doby je rezerva rovna pojistné částce).
  // Pro roční brutto pojistné zdroj žádnou vlastnost nežádá.
  // (Vlastnost „pro t ≥ m rezerva není vyšší než pojistná částka“ změna
  // HD-4471 zrušila.)
  ghost predicate VlastnostiRezervy(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
      urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int, vysledek: seq<int>)
  {
    && |vysledek| == doba + 1
    && (forall t :: 0 <= t <= doba ==> 0 <= vysledek[t])
    && vysledek[doba] == castkaHalere
  }

  // ---------------------------------------------------------------------
  // Oblast změny HD-4471 proti předchozí verzi
  // (formalni/TarifBruttoARezervaPred.dfy)
  // ---------------------------------------------------------------------

  // Česky: Vstupy, u kterých se průběh rezervy smí lišit od předchozí verze –
  //  - vstup je platný (neplatný vstup obě verze odmítnou stejně),
  //  - doba placení je kratší než pojistná doba (m < n),
  //  - sazba γ produktu z katalogu není nula.
  // Pro všechny ostatní vstupy je průběh rezervy v každém roce stejný jako
  // dřív. Roční brutto pojistné se nemění pro žádný vstup, proto pro něj
  // oblast není. Uvnitř oblasti se mění jen roky před koncem pojištění
  // (t < n); ke konci pojistné doby je rezerva dál rovna pojistné částce.
  predicate OblastZmeny(qNa100000: seq<int>, katalog: seq<BS.PolozkaKatalogu>, kod: string,
                        urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int) {
    && PlatnyVstup(qNa100000, katalog, kod, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    && dobaPlaceni < doba
    && NakladyProduktu(katalog, kod).gamaBp != 0
  }

  // ---------------------------------------------------------------------
  // Pomocná tvrzení, která formální specifikace potřebuje, aby byla
  // dobře definovaná (aby hledání v katalogu skončilo a aby šlo dělit).
  // Nejsou to pravidla ze zdroje, jsou to důsledky pravidel výše a stroj
  // je ověřuje.
  // ---------------------------------------------------------------------

  // Když je produkt v katalogu a poslední řádek má jiný kód, je produkt
  // i v katalogu bez posledního řádku.
  lemma KodJeIBezPoslednihoRadku(katalog: seq<BS.PolozkaKatalogu>, kod: string)
    requires BS.JeVKatalogu(katalog, kod)
    requires katalog[|katalog| - 1].kod != kod
    ensures BS.JeVKatalogu(katalog[..|katalog| - 1], kod)
  {
    var i :| 0 <= i < |katalog| && katalog[i].kod == kod;
    assert katalog[..|katalog| - 1][i].kod == kod;
  }

  // Sazba, která není 10 000 bodů, není jako zlomek rovna 1.
  lemma PodilNeniJedna(bp: int)
    requires bp != 10000
    ensures BS.Podil(bp) != 1.0
  {
  }

  // Součin nenulového čísla a čísla aspoň 1 není nula.
  lemma SoucinNeniNula(a: real, b: real)
    requires a != 0.0
    requires 1.0 <= b
    ensures a * b != 0.0
  {
    if a > 0.0 {
      BS.KladnySoucin(a, b);
    } else {
      BS.KladnySoucin(-a, b);
      assert (-a) * b == -(a * b);
    }
  }

  // Jmenovatel (1 − β) · ä(x, m) není nula: β není 100 % a důchod na aspoň
  // jeden rok je aspoň 1.
  lemma JmenovatelNeniNula(q: seq<real>, v: real, x: nat, m: nat, beta: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m
    requires x + m <= |q|
    requires beta != 1.0
    ensures (1.0 - beta) * RS.Duchod(q, v, x, m) != 0.0
  {
    RS.DuchodJeAsponJedna(q, v, x, m);
    SoucinNeniNula(1.0 - beta, RS.Duchod(q, v, x, m));
  }
}
