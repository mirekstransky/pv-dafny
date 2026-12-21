// IMPLEMENTACE – jednorázové pojistné přes zaokrouhlená komutační čísla
// Specifikace: formalni/JednorazovePojistneKomutacni.dfy
//
// Implementace jde věk po věku od 0 a nese s sebou počet žijících l_k
// a mocninu diskontu v^k:
//
//   1. dojde k věku x a spočítá zaokrouhlené D_x; když je nula, končí
//      výsledkem NELZE,
//   2. pokračuje k věku x + n a cestou sčítá zaokrouhlená C_k,
//   3. přičte zaokrouhlené D_{x+n}, vydělí D_x, vynásobí pojistnou částkou
//      a zaokrouhlí na haléře.
//
// Zaokrouhluje se přesně tam, kde říká specifikace, a počítá se ve
// zlomcích, takže se nic neztrácí jinde. Stroj ověřuje, že výsledek je
// pro VŠECHNY platné vstupy stejný jako ve formální specifikaci.

module JednorazovePojistneKomutacni {
  import opened Zaklady
  import opened Algebra
  import opened Lemmata
  import JP = JednorazovePojistneSpec
  import Spec = JednorazovePojistneKomutacniSpec

  method Vypocti(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int)
    returns (vysledek: Spec.Vysledek)
    requires Spec.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    // Výsledek se rovná specifikaci:
    ensures vysledek == Spec.KomutacniPojistne(qNa100000, urokBp, vek, doba, castkaHalere)
    // Co musí vždy platit: výsledek je NELZE právě tehdy, když je
    // zaokrouhlené D_x rovno 0.
    ensures vysledek.Nelze? <==> Spec.Delitel(qNa100000, urokBp, vek) == 0.0
    // Co musí vždy platit: když výsledek není NELZE, pojistné není záporné.
    ensures !vysledek.Nelze? ==> vysledek.Pojistne? && 0 <= vysledek.halere
    // Co musí vždy platit: když je zaokrouhlené D_x aspoň 1, liší se výsledek
    // od jednorázového pojistného podle specifikace 01 (stejné vstupy, obojí
    // zaokrouhlené na haléře) nejvýš o S · (n + 2) / 2 000 000 plus 1 haléř.
    ensures 1.0 <= Spec.Delitel(qNa100000, urokBp, vek) ==>
              && vysledek.Pojistne?
              && -Spec.PovolenaOdchylka(castkaHalere, doba)
                 <= (vysledek.halere - JP.Halere(qNa100000, urokBp, vek, doba, castkaHalere)) as real
                 <= Spec.PovolenaOdchylka(castkaHalere, doba)
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    var q := Tabulka(qNa100000);
    var v := Diskont(urokBp);

    // Vlastnosti z oddílu „Co musí vždy platit“ plynou z rovnosti se
    // specifikací a z těchto dvou tvrzení.
    KomutacniPojistneNeniZaporne(qNa100000, urokBp, vek, doba, castkaHalere);
    if 1.0 <= Spec.Delitel(qNa100000, urokBp, vek) {
      KomutacniPojistneJeBlizko(qNa100000, urokBp, vek, doba, castkaHalere);
    }

    // 1. Od věku 0 k věku x:  l_k a v^k.
    var zijici := Spec.PocatecniPocetZijicich;
    var mocnina := 1.0;
    var k := 0;
    while k < vek
      invariant 0 <= k <= vek
      invariant zijici == Spec.PocetZijicich(q, k)
      invariant mocnina == Mocnina(v, k)
    {
      KomutacniCislaJsouKroky(q, v, k);
      zijici := DalsiPocetZijicich(zijici, q[k]);
      mocnina := DalsiMocnina(v, mocnina);
      k := k + 1;
    }

    // D_x = zaokrouhleno( l_x · v^x ). Když je nula, dělit nejde.
    KomutacniCislaJsouKroky(q, v, vek);
    var delitel := Spec.ZaokrouhliNaSestMist(SoucinKomutacnihoD(zijici, mocnina));
    assert delitel == Spec.CisloD(q, v, vek);
    if delitel == 0.0 {
      return Spec.Nelze;
    }

    // 2. Od věku x k věku x + n:  součet C_k = zaokrouhleno( l_k · q_k · v^(k+1) ).
    var soucet := 0.0;
    while k < vek + doba
      invariant vek <= k <= vek + doba
      invariant zijici == Spec.PocetZijicich(q, k)
      invariant mocnina == Mocnina(v, k)
      invariant soucet == Spec.SoucetC(q, v, vek, k - vek)
    {
      KomutacniCislaJsouKroky(q, v, k);
      var dalsiMocnina := DalsiMocnina(v, mocnina);
      soucet := soucet + Spec.ZaokrouhliNaSestMist(SoucinKomutacnihoC(zijici, q[k], dalsiMocnina));
      zijici := DalsiPocetZijicich(zijici, q[k]);
      mocnina := dalsiMocnina;
      k := k + 1;
    }

    // 3. A = ( součet C + D_{x+n} ) / D_x,  JNP = S · A  na haléře.
    KomutacniCislaJsouKroky(q, v, vek + doba);
    var citatel := soucet + Spec.ZaokrouhliNaSestMist(SoucinKomutacnihoD(zijici, mocnina));
    assert citatel == Spec.SoucetC(q, v, vek, doba) + Spec.CisloD(q, v, vek + doba);
    KomutacniHodnotaJePodil(q, v, vek, doba);
    var hodnota := Podil(citatel, delitel);
    assert hodnota == Spec.Hodnota(q, v, vek, doba);
    KomutacniPojistneJeNasobek(qNa100000, urokBp, vek, doba, castkaHalere);
    vysledek := Spec.Pojistne(ZaokrouhliNaHalere(Nasobek(castkaHalere as real, hodnota)));
  }
}
