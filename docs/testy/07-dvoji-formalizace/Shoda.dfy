// SHODA DVOU FORMALIZACÍ – brutto pojistné a zillmerovaná rezerva
// Zdroj: specifikace/05-brutto-pojistne-a-zillmerovana-rezerva.md
//
// Dva autoři nezávisle na sobě přepsali tutéž českou specifikaci:
//   formalni/Brutto_A.dfy (modul BruttoSpecA)
//   formalni/Brutto_B.dfy (modul BruttoSpecB)
// Tento soubor nic nepočítá a žádné pravidlo nepřidává. Obsahuje jen
// tvrzení „obě formalizace říkají totéž“ a jejich důkazy, které ověřuje stroj.
//
// Co se tu tvrdí (hlavní tvrzení jsou v oddílech 3 až 5):
//   oddíl 3 – obě formalizace považují za platné stejné vstupy,
//   oddíl 4 – na platných vstupech vychází stejné brutto pojistné v haléřích,
//   oddíl 5 – na platných vstupech vychází stejná zillmerovaná rezerva
//             v haléřích pro každý rok t.
// Oddíl 6 je pojistka proti prázdnému tvrzení: konkrétní vstup, který obě
// formalizace přijmou, a konkrétní výsledek, který na něm obě dají.

module ShodaBruttoAB {
  import opened Zaklady
  import JP = JednorazovePojistneSpec
  import RS = RezervaSpec
  import A = BruttoSpecA
  import B = BruttoSpecB

  // ---------------------------------------------------------------------
  // 1. Kdy si dva katalogy odpovídají
  //
  // Autor A má řádek katalogu „plochý“ (kód, α, β, γ), autor B má
  // v řádku kód a vnořený záznam nákladů (α, β, γ). Jsou to různé datové
  // typy, takže se katalogy nedají porovnat rovnítkem.
  // ---------------------------------------------------------------------

  // Česky: Řádek katalogu autora A a řádek katalogu autora B si odpovídají,
  // když mají stejný kód produktu a stejné α, β i γ v bazických bodech.
  ghost predicate OdpovidaPolozka(pa: A.PolozkaKatalogu, pb: B.PolozkaKatalogu) {
    && pa.kod == pb.kod
    && pa.alfaBp == pb.naklady.alfaBp
    && pa.betaBp == pb.naklady.betaBp
    && pa.gamaBp == pb.naklady.gamaBp
  }

  // Česky: Dva katalogy si odpovídají, když mají stejný počet řádků
  // a řádky na stejných pozicích si odpovídají (první s prvním, druhý
  // s druhým, …). Je to tedy „tentýž soubor CSV načtený dvěma způsoby“.
  ghost predicate OdpovidaKatalog(ka: seq<A.PolozkaKatalogu>, kb: seq<B.PolozkaKatalogu>) {
    && |ka| == |kb|
    && (forall i :: 0 <= i < |ka| ==> OdpovidaPolozka(ka[i], kb[i]))
  }

  // Česky: Přepis řádku katalogu z tvaru autora A do tvaru autora B.
  ghost function PolozkaAnaB(pa: A.PolozkaKatalogu): B.PolozkaKatalogu {
    B.PolozkaKatalogu(pa.kod, B.Naklady(pa.alfaBp, pa.betaBp, pa.gamaBp))
  }

  // Česky: Přepis řádku katalogu z tvaru autora B do tvaru autora A.
  ghost function PolozkaBnaA(pb: B.PolozkaKatalogu): A.PolozkaKatalogu {
    A.PolozkaKatalogu(pb.kod, pb.naklady.alfaBp, pb.naklady.betaBp, pb.naklady.gamaBp)
  }

  // Česky: Přepis celého katalogu z tvaru A do tvaru B, řádek po řádku.
  ghost function KatalogAnaB(ka: seq<A.PolozkaKatalogu>): seq<B.PolozkaKatalogu> {
    seq(|ka|, i requires 0 <= i < |ka| => PolozkaAnaB(ka[i]))
  }

  // Česky: Přepis celého katalogu z tvaru B do tvaru A, řádek po řádku.
  ghost function KatalogBnaA(kb: seq<B.PolozkaKatalogu>): seq<A.PolozkaKatalogu> {
    seq(|kb|, i requires 0 <= i < |kb| => PolozkaBnaA(kb[i]))
  }

  // ---------------------------------------------------------------------
  // 2. „Odpovídat si“ je vzájemně jednoznačné
  //
  // Ke každému katalogu autora A existuje právě jeden odpovídající katalog
  // autora B (jeho přepis) a naopak. Žádný katalog tedy nezůstane bez
  // protějšku a tvrzení v oddílech 3 až 5 pokrývají všechny katalogy
  // obou autorů, ne jen některé.
  // ---------------------------------------------------------------------

  // Katalogu A odpovídá jeho přepis do tvaru B a žádný jiný katalog B.
  lemma KataloguAOdpovidaPraveJehoPrepis(ka: seq<A.PolozkaKatalogu>, kb: seq<B.PolozkaKatalogu>)
    ensures OdpovidaKatalog(ka, KatalogAnaB(ka))
    ensures OdpovidaKatalog(ka, kb) <==> kb == KatalogAnaB(ka)
  {
  }

  // Katalogu B odpovídá jeho přepis do tvaru A a žádný jiný katalog A.
  lemma KataloguBOdpovidaPraveJehoPrepis(ka: seq<A.PolozkaKatalogu>, kb: seq<B.PolozkaKatalogu>)
    ensures OdpovidaKatalog(KatalogBnaA(kb), kb)
    ensures OdpovidaKatalog(ka, kb) <==> ka == KatalogBnaA(kb)
  {
  }

  // Přepis tam a zpět vrátí původní katalog (přepisem se nic neztratí).
  lemma PrepisTamAZpet(ka: seq<A.PolozkaKatalogu>, kb: seq<B.PolozkaKatalogu>)
    ensures KatalogBnaA(KatalogAnaB(ka)) == ka
    ensures KatalogAnaB(KatalogBnaA(kb)) == kb
  {
  }

  // ---------------------------------------------------------------------
  // 3. Obě formalizace považují za platné stejné vstupy
  // ---------------------------------------------------------------------

  // Odpovídající si katalogy jsou buď oba platné, nebo oba neplatné.
  lemma StejnePlatneKatalogy(ka: seq<A.PolozkaKatalogu>, kb: seq<B.PolozkaKatalogu>)
    requires OdpovidaKatalog(ka, kb)
    ensures A.PlatnyKatalog(ka) <==> B.PlatnyKatalog(kb)
  {
    if A.PlatnyKatalog(ka) {
      forall i | 0 <= i < |kb|
        ensures B.PlatneNaklady(kb[i].naklady)
      {
        assert OdpovidaPolozka(ka[i], kb[i]);
        assert A.PlatnaPolozka(ka[i]);
      }
      forall i, j | 0 <= i < j < |kb|
        ensures kb[i].kod != kb[j].kod
      {
        assert OdpovidaPolozka(ka[i], kb[i]);
        assert OdpovidaPolozka(ka[j], kb[j]);
      }
    }
    if B.PlatnyKatalog(kb) {
      forall i | 0 <= i < |ka|
        ensures A.PlatnaPolozka(ka[i])
      {
        assert OdpovidaPolozka(ka[i], kb[i]);
        assert B.PlatneNaklady(kb[i].naklady);
      }
      forall i, j | 0 <= i < j < |ka|
        ensures ka[i].kod != ka[j].kod
      {
        assert OdpovidaPolozka(ka[i], kb[i]);
        assert OdpovidaPolozka(ka[j], kb[j]);
      }
    }
  }

  // V odpovídajících si katalozích jsou stejné produkty: produkt je buď
  // v obou, nebo v žádném.
  lemma StejneProduktyVKatalogu(ka: seq<A.PolozkaKatalogu>, kb: seq<B.PolozkaKatalogu>, produkt: string)
    requires OdpovidaKatalog(ka, kb)
    ensures A.JeVKatalogu(ka, produkt) <==> B.JeVKatalogu(kb, produkt)
  {
    if A.JeVKatalogu(ka, produkt) {
      var i :| 0 <= i < |ka| && ka[i].kod == produkt;
      assert OdpovidaPolozka(ka[i], kb[i]);
      assert kb[i].kod == produkt;
    }
    if B.JeVKatalogu(kb, produkt) {
      var i :| 0 <= i < |kb| && kb[i].kod == produkt;
      assert OdpovidaPolozka(ka[i], kb[i]);
      assert ka[i].kod == produkt;
    }
  }

  // HLAVNÍ TVRZENÍ 3 (brutto pojistné): pro odpovídající si katalogy
  // a jinak stejné vstupy řeknou obě formalizace o platnosti vstupu totéž.
  lemma StejnePlatneVstupy(qNa100000: seq<int>,
                           ka: seq<A.PolozkaKatalogu>, kb: seq<B.PolozkaKatalogu>, produkt: string,
                           urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int)
    requires OdpovidaKatalog(ka, kb)
    ensures A.PlatnyVstup(qNa100000, ka, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere)
       <==> B.PlatnyVstup(qNa100000, kb, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere)
  {
    StejnePlatneKatalogy(ka, kb);
    StejneProduktyVKatalogu(ka, kb, produkt);
  }

  // Česky: Vstup pro rezervu podle autora A je platný, když je platný vstup
  // pro brutto pojistné a rok t je nejvýše pojistná doba. (Jsou to přesně
  // předpoklady funkce A.ZillmerovanaRezervaHalere.)
  ghost predicate PlatnyVstupRezervyA(qNa100000: seq<int>, ka: seq<A.PolozkaKatalogu>, produkt: string,
                                urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat,
                                castkaHalere: int, t: nat) {
    && A.PlatnyVstup(qNa100000, ka, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    && t <= doba
  }

  // Česky: Totéž podle autora B. (Jsou to přesně předpoklady funkce
  // B.ZillmerovaRezervaHalere.)
  ghost predicate PlatnyVstupRezervyB(qNa100000: seq<int>, kb: seq<B.PolozkaKatalogu>, produkt: string,
                                urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat,
                                castkaHalere: int, t: nat) {
    && B.PlatnyVstup(qNa100000, kb, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    && t <= doba
  }

  // HLAVNÍ TVRZENÍ 3 (rezerva): totéž včetně roku t.
  lemma StejnePlatneVstupyRezervy(qNa100000: seq<int>,
                                  ka: seq<A.PolozkaKatalogu>, kb: seq<B.PolozkaKatalogu>, produkt: string,
                                  urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat,
                                  castkaHalere: int, t: nat)
    requires OdpovidaKatalog(ka, kb)
    ensures PlatnyVstupRezervyA(qNa100000, ka, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere, t)
       <==> PlatnyVstupRezervyB(qNa100000, kb, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere, t)
  {
    StejnePlatneVstupy(qNa100000, ka, kb, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere);
  }

  // ---------------------------------------------------------------------
  // 4. Stejné brutto pojistné
  // ---------------------------------------------------------------------

  // Vzorec pro brutto pojistné (v přesných zlomcích, před zaokrouhlením)
  // je u obou autorů tentýž: pro každé α, β, γ, které autor A připouští,
  // připouští vzorec i autor B a vyjde stejné číslo.
  lemma ShodaVzorceBrutto(q: seq<real>, v: real, x: nat, n: nat, m: nat,
                          castka: real, naklady: A.Naklady)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires A.PlatneNaklady(naklady)
    ensures A.BruttoPojistne(q, v, x, n, m, castka, naklady)
         == B.BruttoPojistne(q, v, x, n, m, castka, naklady.alfa, naklady.beta, naklady.gama)
  {
  }

  // Vzorec pro netto pojistné pro tutéž dobu placení (se kterým se brutto
  // pojistné porovnává) je u obou autorů tentýž.
  lemma ShodaVzorceNetto(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    ensures A.NettoPojistneProDobuPlaceni(q, v, x, n, m, castka)
         == B.NettoPojistneProDobuPlaceni(q, v, x, n, m, castka)
  {
  }

  // Obě formalizace najdou pro produkt stejné náklady, kdykoli má řádek
  // produktu v obou katalozích stejné hodnoty. Autor A hledá první řádek
  // s daným kódem, autor B bere „některý“ řádek s daným kódem; v platném
  // katalogu je takový řádek jediný, takže oba najdou totéž.
  // (Řádek smí být v každém katalogu na jiné pozici: i v katalogu A, j v B.)
  lemma ShodaNakladuProduktu(ka: seq<A.PolozkaKatalogu>, kb: seq<B.PolozkaKatalogu>, produkt: string,
                             i: nat, j: nat)
    requires A.PlatnyKatalog(ka)
    requires B.PlatnyKatalog(kb)
    requires i < |ka| && ka[i].kod == produkt
    requires j < |kb| && OdpovidaPolozka(ka[i], kb[j])
    ensures A.JeVKatalogu(ka, produkt)
    ensures B.JeVKatalogu(kb, produkt)
    ensures A.PlatneNaklady(A.NakladyProduktu(ka, produkt))
    ensures B.PlatneNaklady(B.NakladyProduktu(kb, produkt))
    ensures A.NakladyProduktu(ka, produkt).alfa == B.Podil(B.NakladyProduktu(kb, produkt).alfaBp)
    ensures A.NakladyProduktu(ka, produkt).beta == B.Podil(B.NakladyProduktu(kb, produkt).betaBp)
    ensures A.NakladyProduktu(ka, produkt).gama == B.Podil(B.NakladyProduktu(kb, produkt).gamaBp)
  {
    A.PolozkaProduktuJeJedina(ka, produkt, i);
    assert A.PolozkaProduktu(ka, produkt) == ka[i];
    A.NakladyProduktuJsouPlatne(ka, produkt);
    assert kb[j].kod == produkt;
    B.NakladyProduktuJsouPlatne(kb, produkt);
    assert B.NakladyProduktu(kb, produkt) == kb[j].naklady;
  }

  // HLAVNÍ TVRZENÍ 1: pro každý vstup, který obě formalizace považují
  // za platný (s odpovídajícími si katalogy), vychází stejné brutto
  // pojistné v haléřích.
  lemma ShodaBruttoPojistnehoHalere(qNa100000: seq<int>,
                                    ka: seq<A.PolozkaKatalogu>, kb: seq<B.PolozkaKatalogu>, produkt: string,
                                    urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat, castkaHalere: int)
    requires OdpovidaKatalog(ka, kb)
    requires A.PlatnyVstup(qNa100000, ka, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    requires B.PlatnyVstup(qNa100000, kb, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    ensures A.BruttoPojistneHalere(qNa100000, ka, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere)
         == B.BruttoPojistneHalere(qNa100000, kb, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere)
  {
    var i :| 0 <= i < |ka| && ka[i].kod == produkt;
    assert OdpovidaPolozka(ka[i], kb[i]);
    ShodaNakladuProduktu(ka, kb, produkt, i, i);
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    ShodaVzorceBrutto(Tabulka(qNa100000), Diskont(urokBp), vek, doba, dobaPlaceni,
                      castkaHalere as real, A.NakladyProduktu(ka, produkt));
  }

  // ---------------------------------------------------------------------
  // 5. Stejná zillmerovaná rezerva
  // ---------------------------------------------------------------------

  // Vzorce pro rezervu (v přesných zlomcích, před zaokrouhlením) jsou
  // u obou autorů tytéž: zbývající doba placení, rezerva před zastropením
  // W_t i zillmerovaná rezerva V_t = max(0, W_t).
  lemma ShodaVzorceRezervy(q: seq<real>, v: real, x: nat, n: nat, m: nat,
                           castka: real, naklady: A.Naklady, t: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires A.PlatneNaklady(naklady)
    requires t <= n
    ensures A.ZbyvajiciDobaPlaceni(m, t) == B.ZbyvajiciDobaPlaceni(m, t)
    ensures A.RezervaPredZastropenim(q, v, x, n, m, castka, naklady, t)
         == B.RezervaPredZastropenim(q, v, x, n, m, castka, naklady.alfa, naklady.beta, naklady.gama, t)
    ensures A.ZillmerovanaRezerva(q, v, x, n, m, castka, naklady, t)
         == B.ZillmerovaRezerva(q, v, x, n, m, castka, naklady.alfa, naklady.beta, naklady.gama, t)
  {
    ShodaVzorceBrutto(q, v, x, n, m, castka, naklady);
  }

  // HLAVNÍ TVRZENÍ 2: pro každý vstup, který obě formalizace považují
  // za platný (s odpovídajícími si katalogy), a pro každý rok t od 0 do
  // pojistné doby vychází stejná zillmerovaná rezerva v haléřích.
  lemma ShodaZillmerovaneRezervyHalere(qNa100000: seq<int>,
                                       ka: seq<A.PolozkaKatalogu>, kb: seq<B.PolozkaKatalogu>, produkt: string,
                                       urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat,
                                       castkaHalere: int, t: nat)
    requires OdpovidaKatalog(ka, kb)
    requires A.PlatnyVstup(qNa100000, ka, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    requires B.PlatnyVstup(qNa100000, kb, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    requires t <= doba
    ensures A.ZillmerovanaRezervaHalere(qNa100000, ka, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere, t)
         == B.ZillmerovaRezervaHalere(qNa100000, kb, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere, t)
  {
    var i :| 0 <= i < |ka| && ka[i].kod == produkt;
    assert OdpovidaPolozka(ka[i], kb[i]);
    ShodaNakladuProduktu(ka, kb, produkt, i, i);
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    ShodaVzorceRezervy(Tabulka(qNa100000), Diskont(urokBp), vek, doba, dobaPlaceni,
                       castkaHalere as real, A.NakladyProduktu(ka, produkt), t);
  }

  // Totéž pro všechny roky najednou: celá řada rezerv V_0 … V_n je
  // u obou formalizací stejná.
  lemma ShodaZillmerovaneRezervyVeVsechLetech(qNa100000: seq<int>,
                                              ka: seq<A.PolozkaKatalogu>, kb: seq<B.PolozkaKatalogu>,
                                              produkt: string,
                                              urokBp: int, vek: nat, doba: nat, dobaPlaceni: nat,
                                              castkaHalere: int)
    requires OdpovidaKatalog(ka, kb)
    requires A.PlatnyVstup(qNa100000, ka, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    requires B.PlatnyVstup(qNa100000, kb, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere)
    ensures forall t: nat | t <= doba :: (
                A.ZillmerovanaRezervaHalere(qNa100000, ka, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere, t)
             == B.ZillmerovaRezervaHalere(qNa100000, kb, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere, t))
  {
    forall t: nat | t <= doba
      ensures A.ZillmerovanaRezervaHalere(qNa100000, ka, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere, t)
           == B.ZillmerovaRezervaHalere(qNa100000, kb, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere, t)
    {
      ShodaZillmerovaneRezervyHalere(qNa100000, ka, kb, produkt, urokBp, vek, doba, dobaPlaceni, castkaHalere, t);
    }
  }

  // ---------------------------------------------------------------------
  // 6. Pojistka proti prázdnému tvrzení
  //
  // Tvrzení „pro všechny platné vstupy platí …“ by bylo bezcenné, kdyby
  // žádný platný vstup neexistoval. Proto jeden konkrétní vstup:
  //   tabulka s jediným věkem 0 (q_0 = 1), úrok 0 %, věk 0, doba 1 rok,
  //   doba placení 1 rok, pojistná částka 10,00 Kč,
  //   produkt „P“ s α = 5 %, β = 50 %, γ = 1 %.
  // Ručně: A(0, 1) = 1, ä(0, 1) = 1, tedy
  //   B = 1000 · (1 + 0,05 + 0,01) / ((1 − 0,5) · 1) = 2120 haléřů,
  //   W_0 = 1000 + 0,01 · 1000 − 0,5 · 2120 · 1 = −50, tedy V_0 = 0,
  //   W_1 = 1000 (nic dalšího už nezbývá),          tedy V_1 = 1000 haléřů.
  // ---------------------------------------------------------------------

  lemma PrikladPlatnehoVstupu()
    ensures
      var q := [100000];
      var ka := [A.PolozkaKatalogu("P", 500, 5000, 100)];
      var kb := [B.PolozkaKatalogu("P", B.Naklady(500, 5000, 100))];
      && OdpovidaKatalog(ka, kb)
      && A.PlatnyVstup(q, ka, "P", 0, 0, 1, 1, 1000)
      && B.PlatnyVstup(q, kb, "P", 0, 0, 1, 1, 1000)
      && A.BruttoPojistneHalere(q, ka, "P", 0, 0, 1, 1, 1000) == 2120
      && B.BruttoPojistneHalere(q, kb, "P", 0, 0, 1, 1, 1000) == 2120
      && A.ZillmerovanaRezervaHalere(q, ka, "P", 0, 0, 1, 1, 1000, 0) == 0
      && B.ZillmerovaRezervaHalere(q, kb, "P", 0, 0, 1, 1, 1000, 0) == 0
      && A.ZillmerovanaRezervaHalere(q, ka, "P", 0, 0, 1, 1, 1000, 1) == 1000
      && B.ZillmerovaRezervaHalere(q, kb, "P", 0, 0, 1, 1, 1000, 1) == 1000
  {
    var q := [100000];
    var ka := [A.PolozkaKatalogu("P", 500, 5000, 100)];
    var kb := [B.PolozkaKatalogu("P", B.Naklady(500, 5000, 100))];

    // Vstup je platný v obou formalizacích.
    assert ka[0].kod == "P";
    assert kb[0].kod == "P";
    assert OdpovidaPolozka(ka[0], kb[0]);
    assert OdpovidaKatalog(ka, kb);
    assert A.PlatnyVstup(q, ka, "P", 0, 0, 1, 1, 1000);
    assert B.PlatnyVstup(q, kb, "P", 0, 0, 1, 1, 1000);

    // Stačí spočítat hodnoty podle autora A; hodnoty podle autora B se
    // rovnají podle hlavních tvrzení 1 a 2.
    ShodaBruttoPojistnehoHalere(q, ka, kb, "P", 0, 0, 1, 1, 1000);
    ShodaZillmerovaneRezervyHalere(q, ka, kb, "P", 0, 0, 1, 1, 1000, 0);
    ShodaZillmerovaneRezervyHalere(q, ka, kb, "P", 0, 0, 1, 1, 1000, 1);

    var tab := Tabulka(q);
    var v := Diskont(0);
    TabulkaJePlatna(q);
    assert tab[0] == 1.0;
    assert v == 1.0;

    // Náklady produktu „P“: α = 0,05, β = 0,5, γ = 0,01.
    A.PolozkaProduktuJeJedina(ka, "P", 0);
    var naklady := A.NakladyProduktu(ka, "P");
    assert naklady == A.Naklady(0.05, 0.5, 0.01);

    // A(0, 1) = 1, ä(0, 1) = 1; na konci pojištění A(1, 0) = 1 a ä(1, 0) = 0.
    assert Mocnina(v, 0) == 1.0;
    assert Mocnina(v, 1) == 1.0;
    assert Doziti(tab, 0, 0) == 1.0;
    assert Doziti(tab, 0, 1) == 0.0;
    assert Doziti(tab, 1, 0) == 1.0;
    assert JP.SoucetPlneniPriSmrti(tab, v, 0, 0) == 0.0;
    assert JP.PlneniPriSmrti(tab, v, 0, 1) == 1.0;
    assert JP.SoucetPlneniPriSmrti(tab, v, 0, 1) == 1.0;
    assert JP.Hodnota(tab, v, 0, 1) == 1.0;
    assert JP.Hodnota(tab, v, 1, 0) == 1.0;
    assert RS.Duchod(tab, v, 0, 0) == 0.0;
    assert RS.Duchod(tab, v, 0, 1) == 1.0;
    assert RS.Duchod(tab, v, 1, 0) == 0.0;

    // Brutto pojistné 2120 haléřů.
    var brutto := A.BruttoPojistne(tab, v, 0, 1, 1, 1000.0, naklady);
    assert brutto == 2120.0;
    assert ZaokrouhliNaHalere(2120.0) == 2120;

    // Rezerva v roce 0: W_0 = −50, po zastropení 0.
    assert A.ZbyvajiciDobaPlaceni(1, 0) == 1;
    assert A.RezervaPredZastropenim(tab, v, 0, 1, 1, 1000.0, naklady, 0) == -50.0;
    assert A.ZillmerovanaRezerva(tab, v, 0, 1, 1, 1000.0, naklady, 0) == 0.0;
    assert ZaokrouhliNaHalere(0.0) == 0;

    // Rezerva v roce 1 (konec pojištění): pojistná částka.
    assert A.ZbyvajiciDobaPlaceni(1, 1) == 0;
    assert A.RezervaPredZastropenim(tab, v, 0, 1, 1, 1000.0, naklady, 1) == 1000.0;
    assert A.ZillmerovanaRezerva(tab, v, 0, 1, 1, 1000.0, naklady, 1) == 1000.0;
    assert ZaokrouhliNaHalere(1000.0) == 1000;
  }
}
