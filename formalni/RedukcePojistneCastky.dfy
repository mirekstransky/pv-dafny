// FORMÁLNÍ SPECIFIKACE – redukce pojistné částky (převod do splaceného stavu)
// Zdroj: specifikace/06-redukce-pojistne-castky.md
//
// Značení jako ve zdroji: x věk, n pojistná doba, S pojistná částka,
// t rok, ke kterému se redukce počítá. A(x, n) je JP.Hodnota (specifikace 01),
// V_t je RS.RezervaVRoce (specifikace 02): rezerva NEzaokrouhlená, počítaná
// z NEzaokrouhleného ročního pojistného P.

module RedukcePojistneCastkySpec {
  import opened Zaklady
  import JP = JednorazovePojistneSpec
  import RS = RezervaSpec

  // Česky: Výsledek je právě jedna ze tří možností:
  //  - redukce se provede a nová pojistná částka je castkaHalere (v haléřích),
  //  - redukci provést nelze, pojištění trvá méně než dva roky (PRILIS-BRZY),
  //  - redukci provést nelze, redukovaná částka by byla nižší než minimum
  //    (POD-MINIMEM).
  datatype Vysledek =
    | Provedena(castkaHalere: int)
    | PrilisBrzy
    | PodMinimem

  // Česky: Nejnižší přípustná redukovaná částka je 10 000 Kč,
  // tedy 1 000 000 haléřů.
  const MinimalniCastkaHalere: int := 1000000

  // ---------------------------------------------------------------------
  // Vzorec (přesně, ve zlomcích; S v haléřích)
  // ---------------------------------------------------------------------

  // Česky: Redukovaná částka před zaokrouhlením je taková pojistná částka R,
  // pro kterou se jednorázové netto pojistné na zbývající dobu přesně rovná
  // rezervě, R · A(x+t, n−t) = V_t. Z toho:
  //   R = V_t / A(x+t, n−t)
  // V_t je netto rezerva původního pojištění (věk x, doba n, částka S)
  // na konci roku t. Po redukci je pojištěnému x + t let a zbývá n − t let.
  function RedukovanaCastka(q: seq<real>, v: real, x: nat, n: nat, castka: real, t: nat): real
    requires PlatnaTabulka(q)
    requires 0.0 < v <= 1.0
    requires 1 <= n
    requires x + n <= |q|
    requires t < n
  {
    HodnotaJeKladna(q, v, x + t, n - t);
    RS.RezervaVRoce(q, v, x, n, castka, t) / JP.Hodnota(q, v, x + t, n - t)
  }

  // Česky: Zaokrouhlení částky v haléřích na celé koruny DOLŮ
  // (ne matematicky). Výsledek je zase v haléřích, tedy násobek 100:
  // 95 901 656,4 haléře (959 016,564 Kč) dá 95 901 600 haléřů (959 016 Kč).
  function NaCeleKorunyDolu(halere: real): int {
    (halere / 100.0).Floor * 100
  }

  // ---------------------------------------------------------------------
  // Vstupy a výsledek v jednotkách, ve kterých přicházejí
  // (haléře, bazické body)
  // ---------------------------------------------------------------------

  // Česky: Povolené vstupy – údaje původního pojištění se stejnými rozsahy
  // jako ve specifikacích 01 a 02 (platná tabulka, věk 0 nebo více, doba
  // aspoň 1 rok, věk + doba se vejde do tabulky, úroková míra není záporná,
  // pojistná částka není záporná). Navíc rok t je 0 až n − 1; rok t = n
  // platný vstup není (není co redukovat).
  predicate PlatnyVstup(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int, rok: nat) {
    && JP.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    && rok < doba
  }

  // Česky: A(x+t, n−t) – hodnota smíšeného pojištění na 1 Kč pojistné částky
  // pro pojištěného po redukci (věk x + t) a zbývající dobu n − t.
  // Je to jmenovatel vzorce pro R.
  ghost function HodnotaPoRedukci(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int, rok: nat): real
    requires PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere, rok)
  {
    JP.Hodnota(Tabulka(qNa100000), Diskont(urokBp), vek + rok, doba - rok)
  }

  // Česky: V_t – netto rezerva původního pojištění na konci roku t
  // v haléřích, NEzaokrouhlená a počítaná z NEzaokrouhleného ročního
  // pojistného (specifikace 02). Je to čitatel vzorce pro R.
  ghost function RezervaPresne(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int, rok: nat): real
    requires PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere, rok)
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    RS.RezervaVRoce(Tabulka(qNa100000), Diskont(urokBp), vek, doba, castkaHalere as real, rok)
  }

  // Česky: R – redukovaná částka před zaokrouhlením, v haléřích:
  // do vzorce R = V_t / A(x+t, n−t) se dosadí tabulka jako zlomky,
  // diskont z úrokové míry a pojistná částka v haléřích.
  ghost function RedukovanaCastkaPresne(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int, rok: nat): real
    requires PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere, rok)
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    RedukovanaCastka(Tabulka(qNa100000), Diskont(urokBp), vek, doba, castkaHalere as real, rok)
  }

  // Česky: Rezerva stačí na pojistnou částku c (v haléřích), když jednorázové
  // netto pojistné za tuto částku na zbývající dobu není vyšší než rezerva:
  //   c · A(x+t, n−t) <= V_t        (nezaokrouhlené hodnoty)
  // Slouží jen k vlastnostem „rezerva na novou částku stačí“ a „zaokrouhlení
  // nevzalo klientovi celou korunu“; do výpočtu výsledku nevstupuje.
  ghost predicate RezervaStaciNa(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int, rok: nat,
                                 c: int)
    requires PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere, rok)
  {
    c as real * HodnotaPoRedukci(qNa100000, urokBp, vek, doba, castkaHalere, rok)
      <= RezervaPresne(qNa100000, urokBp, vek, doba, castkaHalere, rok)
  }

  // Česky: Výsledek redukce. Pravidla se vyhodnocují v tomto pořadí:
  //  1. Je-li rok menší než 2, redukci provést nelze (PRILIS-BRZY),
  //     ať by částka vyšla jakákoli.
  //  2. Jinak, je-li R (před zaokrouhlením) menší než 10 000 Kč, redukci
  //     provést nelze (POD-MINIMEM). Vyjde-li R přesně 10 000 Kč, redukce
  //     se provede.
  //  3. Jinak se redukce provede a nová pojistná částka je R zaokrouhlené
  //     na celé koruny dolů.
  ghost function Redukce(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int, rok: nat): Vysledek
    requires PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere, rok)
  {
    if rok < 2 then
      PrilisBrzy
    else if RedukovanaCastkaPresne(qNa100000, urokBp, vek, doba, castkaHalere, rok) < MinimalniCastkaHalere as real then
      PodMinimem
    else
      Provedena(NaCeleKorunyDolu(RedukovanaCastkaPresne(qNa100000, urokBp, vek, doba, castkaHalere, rok)))
  }

  // ---------------------------------------------------------------------
  // Pomocná tvrzení, která formální specifikace potřebuje, aby byla
  // dobře definovaná (aby šlo dělit hodnotou A). Nejsou to pravidla od
  // matematika, jsou to důsledky pravidel výše a stroj je ověřuje.
  // Zdroj k tomu říká: „Jmenovatel je vždy kladný, protože plnění je jisté
  // (smrt, nebo dožití) a diskontní faktor je kladný.“
  // ---------------------------------------------------------------------

  // Mocnina kladného čísla je kladná.
  lemma MocninaJeKladna(v: real, n: nat)
    requires 0.0 < v
    ensures 0.0 < Mocnina(v, n)
  {
  }

  // Součet plnění při smrti není záporný (sčítají se nezáporná čísla).
  lemma SoucetPlneniPriSmrtiJeNezaporny(q: seq<real>, v: real, x: nat, n: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires x + n <= |q|
    ensures 0.0 <= JP.SoucetPlneniPriSmrti(q, v, x, n)
  {
    if n > 0 {
      SoucetPlneniPriSmrtiJeNezaporny(q, v, x, n - 1);
      MocninaJeNezaporna(v, n);
      DozitiJePravdepodobnost(q, x, n - 1);
      NezapornySoucin(Mocnina(v, n), Doziti(q, x, n - 1));
      NezapornySoucin(Mocnina(v, n) * Doziti(q, x, n - 1), q[x + n - 1]);
    }
  }

  // Čistá algebra k tvrzení HodnotaJeAsponMocnina: značení m = v^(n−1),
  // d = (n−1)_p_x, u = q_{x+n−1}, s = součet plnění při smrti za n − 1 let.
  lemma AlgebraHodnotaJeAsponMocnina(v: real, m: real, d: real, u: real, s: real)
    requires 0.0 <= v <= 1.0
    requires 0.0 <= s
    requires m <= s + m * d
    ensures v * m <= s + (v * m) * d * u + (v * m) * (d * (1.0 - u))
  {
    var e := m * d;
    assert (v * m) * d * u + (v * m) * (d * (1.0 - u)) == v * e;
    SoucinNeprevysiCinitel(s, v);
    NezapornySoucin(v, s + e - m);
    assert v * (s + e - m) == s * v + v * e - v * m;
  }

  // Hodnota pojištění je aspoň v^n: plnění je jisté a vyplatí se nejpozději
  // za n let.
  lemma HodnotaJeAsponMocnina(q: seq<real>, v: real, x: nat, n: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v <= 1.0
    requires x + n <= |q|
    ensures Mocnina(v, n) <= JP.Hodnota(q, v, x, n)
  {
    if n == 0 {
      assert Mocnina(v, 0) == 1.0;
      assert Doziti(q, x, 0) == 1.0;
      assert JP.SoucetPlneniPriSmrti(q, v, x, 0) == 0.0;
    } else {
      HodnotaJeAsponMocnina(q, v, x, n - 1);
      SoucetPlneniPriSmrtiJeNezaporny(q, v, x, n - 1);
      var m := Mocnina(v, n - 1);
      var d := Doziti(q, x, n - 1);
      var u := q[x + n - 1];
      var s := JP.SoucetPlneniPriSmrti(q, v, x, n - 1);
      assert Mocnina(v, n) == v * m;
      assert Doziti(q, x, n) == d * (1.0 - u);
      assert JP.Hodnota(q, v, x, n - 1) == s + m * d;
      assert JP.SoucetPlneniPriSmrti(q, v, x, n) == s + (v * m) * d * u;
      assert JP.Hodnota(q, v, x, n) == s + (v * m) * d * u + (v * m) * (d * (1.0 - u));
      AlgebraHodnotaJeAsponMocnina(v, m, d, u, s);
    }
  }

  // Jmenovatel vzorce pro R je kladný: hodnota pojištění je aspoň v^n
  // a diskontní faktor je kladný.
  lemma HodnotaJeKladna(q: seq<real>, v: real, x: nat, n: nat)
    requires PlatnaTabulka(q)
    requires 0.0 < v <= 1.0
    requires x + n <= |q|
    ensures 0.0 < JP.Hodnota(q, v, x, n)
  {
    HodnotaJeAsponMocnina(q, v, x, n);
    MocninaJeKladna(v, n);
  }


  // Česky: Co musí vždy platit –
  //  - je-li rok menší než 2, je výsledek vždy PRILIS-BRZY (a jindy ne),
  //  - je-li redukce provedena, je nová částka v celých korunách, aspoň
  //    10 000 Kč a nižší než původní pojistná částka,
  //  - je-li redukce provedena, rezerva na novou částku stačí a na částku
  //    o korunu vyšší už nestačí (zaokrouhlení nevzalo celou korunu),
  //  - POD-MINIMEM nastane právě tehdy, když rok je aspoň 2 a R před
  //    zaokrouhlením je menší než 10 000 Kč; stejně by to vyšlo s částkou
  //    zaokrouhlenou na koruny dolů.
  ghost predicate Vlastnosti(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int, rok: nat, vysledek: Vysledek)
    requires PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere, rok)
  {
    && ((rok < 2) <==> (vysledek == PrilisBrzy))
    && (vysledek.Provedena? ==>
          && vysledek.castkaHalere % 100 == 0
          && MinimalniCastkaHalere <= vysledek.castkaHalere < castkaHalere
          && RezervaStaciNa(qNa100000, urokBp, vek, doba, castkaHalere, rok, vysledek.castkaHalere)
          && !RezervaStaciNa(qNa100000, urokBp, vek, doba, castkaHalere, rok, vysledek.castkaHalere + 100))
    && ((vysledek == PodMinimem) <==>
          (2 <= rok && RedukovanaCastkaPresne(qNa100000, urokBp, vek, doba, castkaHalere, rok) < MinimalniCastkaHalere as real))
    && ((vysledek == PodMinimem) <==>
          (2 <= rok && NaCeleKorunyDolu(RedukovanaCastkaPresne(qNa100000, urokBp, vek, doba, castkaHalere, rok)) < MinimalniCastkaHalere))
  }
}
