// FORMÁLNÍ SPECIFIKACE – jednorázové pojistné přes zaokrouhlená komutační čísla
// Zdroj: specifikace/08-jednorazove-pojistne-komutacni.md
//
// Značení jako ve zdroji: x věk, n pojistná doba, S pojistná částka,
// v diskontní faktor, l_k počet žijících, D_k a C_k komutační čísla.
//
// POZOR, čím se tento soubor liší od ostatních specifikací:
// tady se zaokrouhluje i UPROSTŘED výpočtu. Každé D_k a každé C_k se
// zaokrouhlí zvlášť na 6 desetinných míst; součet, podíl ani l_k a v^k
// se nezaokrouhlují. Výsledek proto obecně NENÍ stejný jako ve
// specifikaci 01.

module JednorazovePojistneKomutacniSpec {
  import opened Zaklady
  import JP = JednorazovePojistneSpec

  // Česky: Výsledek je právě jedna ze dvou možností:
  //  - jednorázové pojistné v haléřích,
  //  - kód NELZE: komutační číslo D_x, kterým se dělí, vyšlo po
  //    zaokrouhlení nula. Není to odmítnutí vstupu, je to řádný výsledek
  //    pro platný vstup.
  datatype Vysledek =
    | Pojistne(halere: int)
    | Nelze

  // Česky: Počet žijících ve věku 0:  l_0 = 100 000.
  const PocatecniPocetZijicich: real := 100000.0

  // Česky: Počet žijících ve věku k (nezaokrouhluje se):
  //   l_0 = 100 000
  //   l_{k+1} = l_k · (1 − q_k)
  // Je definovaný pro k od 0 do počtu věků v tabulce včetně.
  function PocetZijicich(q: seq<real>, k: nat): real
    requires k <= |q|
  {
    if k == 0 then PocatecniPocetZijicich
    else PocetZijicich(q, k - 1) * (1.0 - q[k - 1])
  }

  // Česky: Zaokrouhlení na 6 desetinných míst, od poloviny nahoru
  // (0,0000005 se zaokrouhlí na 0,000001): číslo se vynásobí milionem,
  // přičte se polovina, vezme se celá část a vydělí se zpět milionem.
  function ZaokrouhliNaSestMist(x: real): real {
    (x * 1000000.0 + 0.5).Floor as real / 1000000.0
  }

  // Česky: Komutační číslo D_k, zaokrouhlené na 6 desetinných míst:
  //   D_k = zaokrouhleno( l_k · v^k )
  // Je potřeba pro k od 0 do počtu věků v tabulce včetně.
  function CisloD(q: seq<real>, v: real, k: nat): real
    requires k <= |q|
  {
    ZaokrouhliNaSestMist(PocetZijicich(q, k) * Mocnina(v, k))
  }

  // Česky: Komutační číslo C_k, zaokrouhlené na 6 desetinných míst:
  //   C_k = zaokrouhleno( l_k · q_k · v^(k+1) )
  // Je potřeba pro věky v tabulce.
  function CisloC(q: seq<real>, v: real, k: nat): real
    requires k < |q|
  {
    ZaokrouhliNaSestMist(PocetZijicich(q, k) * q[k] * Mocnina(v, k + 1))
  }

  // Česky: Součet n po sobě jdoucích čísel C počínaje věkem x:
  //   C_x + C_{x+1} + … + C_{x+n−1}
  // Sčítají se už zaokrouhlená čísla C_k; součet se znovu nezaokrouhluje.
  // (Pro n = 0 je to 0.)
  function SoucetC(q: seq<real>, v: real, x: nat, n: nat): real
    requires x + n <= |q|
  {
    if n == 0 then 0.0
    else SoucetC(q, v, x, n - 1) + CisloC(q, v, x + n - 1)
  }

  // Česky: Hodnota pojištění na 1 Kč pojistné částky:
  //   A = ( C_x + C_{x+1} + … + C_{x+n−1} + D_{x+n} ) / D_x
  // Podíl se nezaokrouhluje. Dělit jde, jen když zaokrouhlené D_x není nula.
  function Hodnota(q: seq<real>, v: real, x: nat, n: nat): real
    requires x + n <= |q|
    requires CisloD(q, v, x) != 0.0
  {
    (SoucetC(q, v, x, n) + CisloD(q, v, x + n)) / CisloD(q, v, x)
  }

  // Česky: Povolené vstupy – stejné jako ve specifikaci 01: platná tabulka,
  // věk 0 nebo více, doba aspoň 1 rok, věk + doba nepřesáhne počet věků
  // v tabulce, úroková míra není záporná, pojistná částka není záporná.
  predicate PlatnyVstup(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int) {
    JP.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
  }

  // Česky: Zaokrouhlené D_x pro vstupy v jednotkách, ve kterých přicházejí
  // (tabulka „na 100 000“, úroková míra v bazických bodech). Je to číslo,
  // kterým se ve vzorci pro A dělí.
  function Delitel(qNa100000: seq<int>, urokBp: int, vek: nat): real
    requires PlatnyVstupTabulky(qNa100000)
    requires 0 <= urokBp
    requires vek <= |qNa100000|
  {
    CisloD(Tabulka(qNa100000), Diskont(urokBp), vek)
  }

  // Česky: Výsledek metody.
  //  - Když je D_x po zaokrouhlení rovno 0, dělit nejde a výsledek je NELZE
  //    (ať je pojistná částka jakákoli).
  //  - Jinak je výsledek jednorázové pojistné  JNP = S · A,
  //    zaokrouhlené matematicky na haléře (od poloviny nahoru).
  function KomutacniPojistne(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int): Vysledek
    requires PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
  {
    if Delitel(qNa100000, urokBp, vek) == 0.0 then
      Nelze
    else
      Pojistne(ZaokrouhliNaHalere(
        castkaHalere as real * Hodnota(Tabulka(qNa100000), Diskont(urokBp), vek, doba)))
  }

  // Česky: O kolik haléřů se výsledek smí nejvýš lišit od jednorázového
  // pojistného podle specifikace 01, když je zaokrouhlené D_x aspoň 1:
  //   S · (n + 2) / 2 000 000  plus 1 haléř
  // (S v haléřích, takže i mez je v haléřích; sama se nezaokrouhluje).
  // Slouží jen k vlastnosti z oddílu „Co musí vždy platit“; do výpočtu
  // výsledku nevstupuje.
  function PovolenaOdchylka(castkaHalere: int, doba: nat): real {
    castkaHalere as real * (doba + 2) as real / 2000000.0 + 1.0
  }


  // Česky: Co musí vždy platit –
  //  - výsledek je NELZE právě tehdy, když je zaokrouhlené D_x rovno 0,
  //  - když výsledek není NELZE, pojistné není záporné,
  //  - když je zaokrouhlené D_x aspoň 1, liší se výsledek od jednorázového
  //    pojistného podle specifikace 01 (stejné vstupy, obojí zaokrouhlené na
  //    haléře) nejvýš o S · (n + 2) / 2 000 000 plus 1 haléř.
  ghost predicate Vlastnosti(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int, vysledek: Vysledek)
    requires PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
  {
    && ((vysledek.Nelze?) <==> (Delitel(qNa100000, urokBp, vek) == 0.0))
    && (vysledek.Pojistne? ==> 0 <= vysledek.halere)
    && (1.0 <= Delitel(qNa100000, urokBp, vek) ==>
          && vysledek.Pojistne?
          && -PovolenaOdchylka(castkaHalere, doba)
             <= (vysledek.halere - JP.Halere(qNa100000, urokBp, vek, doba, castkaHalere)) as real
             <= PovolenaOdchylka(castkaHalere, doba))
  }
}
