// IMPLEMENTACE – redukce pojistné částky (převod do splaceného stavu)
// Specifikace: formalni/RedukcePojistneCastky.dfy
//
// Specifikace počítá rezervu V_t a hodnotu A(x+t, n−t) ze sum. Implementace
// udělá jeden průchod odzadu (stejný jako u rezervy ve specifikaci 02),
// při kterém si spočítá A a ä pro všechny roky, a z nich nezaokrouhlené
// roční pojistné, nezaokrouhlenou rezervu a redukovanou částku.

module RedukcePojistneCastky {
  import opened Zaklady
  import opened Algebra
  import opened Lemmata
  import JP = JednorazovePojistneSpec
  import RS = RezervaSpec
  import Spec = RedukcePojistneCastkySpec
  import Rezerva

  method Vypocti(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int, rok: nat)
    returns (vysledek: Spec.Vysledek)
    requires Spec.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere, rok)
    // Výsledek se rovná specifikaci:
    ensures vysledek == Spec.Redukce(qNa100000, urokBp, vek, doba, castkaHalere, rok)
    // Co musí vždy platit: je-li rok menší než 2, je výsledek vždy PRILIS-BRZY.
    ensures rok < 2 ==> vysledek == Spec.PrilisBrzy
    // Co musí vždy platit: je-li redukce provedena, je nová částka v celých
    // korunách a je aspoň 10 000 Kč.
    ensures vysledek.Provedena? ==> vysledek.castkaHalere % 100 == 0
    ensures vysledek.Provedena? ==> Spec.MinimalniCastkaHalere <= vysledek.castkaHalere
    // Co musí vždy platit: je-li redukce provedena, je nová částka nižší
    // než původní pojistná částka.
    ensures vysledek.Provedena? ==> vysledek.castkaHalere < castkaHalere
    // Co musí vždy platit: je-li redukce provedena, rezerva na novou částku
    // stačí, S_red · A(x+t, n−t) <= V_t (nezaokrouhlené hodnoty).
    ensures vysledek.Provedena? ==>
              Spec.RezervaStaciNa(qNa100000, urokBp, vek, doba, castkaHalere, rok, vysledek.castkaHalere)
    // Co musí vždy platit: je-li redukce provedena, zaokrouhlení nevzalo
    // klientovi celou korunu, (S_red + 1 Kč) · A(x+t, n−t) > V_t
    // (na částku o korunu vyšší už rezerva nestačí).
    ensures vysledek.Provedena? ==>
              !Spec.RezervaStaciNa(qNa100000, urokBp, vek, doba, castkaHalere, rok, vysledek.castkaHalere + 100)
    // Co musí vždy platit: POD-MINIMEM nastane právě tehdy, když rok je
    // aspoň 2 a R (před zaokrouhlením) je menší než 10 000 Kč.
    ensures vysledek == Spec.PodMinimem
       <==> (2 <= rok
             && Spec.RedukovanaCastkaPresne(qNa100000, urokBp, vek, doba, castkaHalere, rok)
                < Spec.MinimalniCastkaHalere as real)
    // … a vyšlo by to stejně, kdyby se s minimem porovnávala částka
    // zaokrouhlená na koruny dolů.
    ensures vysledek == Spec.PodMinimem
       <==> (2 <= rok
             && Spec.NaCeleKorunyDolu(
                  Spec.RedukovanaCastkaPresne(qNa100000, urokBp, vek, doba, castkaHalere, rok))
                < Spec.MinimalniCastkaHalere)
    // Vlastnost navíc: PRILIS-BRZY nenastane v žádném jiném případě než
    // v prvních dvou letech.
    ensures vysledek == Spec.PrilisBrzy ==> rok < 2
  {
    if rok < 2 {
      return Spec.PrilisBrzy;
    }

    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var q := Tabulka(qNa100000);
    var v := Diskont(urokBp);
    var castka := castkaHalere as real;

    // A(x+j, n−j) a ä(x+j, n−j) pro všechny roky j = 0 … n.
    var hodnoty, duchody := Rezerva.HodnotyADuchody(q, v, vek, doba);

    // Nezaokrouhlené roční pojistné P = S · A / ä.
    RS.DuchodJeAsponJedna(q, v, vek, doba);
    var pojistne := castka * hodnoty[0] / duchody[0];
    assert pojistne == RS.RocniPojistne(q, v, vek, doba, castka);

    // Nezaokrouhlená rezerva V_t = S · A(x+t, n−t) − P · ä(x+t, n−t).
    var hodnota := hodnoty[rok];
    var duchod := duchody[rok];
    assert hodnota == JP.Hodnota(q, v, vek + rok, doba - rok);
    assert duchod == RS.Duchod(q, v, vek + rok, doba - rok);
    var rezerva := castka * hodnota - pojistne * duchod;
    assert rezerva == RS.RezervaVRoce(q, v, vek, doba, castka, rok);
    assert rezerva == Spec.RezervaPresne(qNa100000, urokBp, vek, doba, castkaHalere, rok);
    assert hodnota == Spec.HodnotaPoRedukci(qNa100000, urokBp, vek, doba, castkaHalere, rok);

    // R = V_t / A(x+t, n−t); jmenovatel je kladný.
    Spec.HodnotaJeKladna(q, v, vek + rok, doba - rok);
    var r := rezerva / hodnota;
    assert r == Spec.RedukovanaCastka(q, v, vek, doba, castka, rok);
    assert r == Spec.RedukovanaCastkaPresne(qNa100000, urokBp, vek, doba, castkaHalere, rok);

    NaCeleKorunyDoluVlastnosti(r);
    NaCeleKorunyDoluAMinimum(r);

    if r < Spec.MinimalniCastkaHalere as real {
      vysledek := Spec.PodMinimem;
    } else {
      var nova := Spec.NaCeleKorunyDolu(r);
      // Nová částka je nižší než původní: R <= S, a protože R je aspoň
      // minimum, je S kladná a R < S.
      RedukceNeprevysiCastku(q, v, vek, doba, castka, rok);
      assert 0.0 < castka;
      assert r < castka;
      // Rezerva na novou částku stačí, na částku o korunu vyšší už ne.
      ZaokrouhlenaRedukceARezerva(qNa100000, urokBp, vek, doba, castkaHalere, rok);
      vysledek := Spec.Provedena(nova);
    }
  }
}
