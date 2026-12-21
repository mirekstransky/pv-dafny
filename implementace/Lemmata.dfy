// IMPLEMENTACE – pomocná tvrzení (lemmata)
//
// Tady je „matematika navíc“, kterou potřebuje důkaz: že sumu ze
// specifikace lze počítat po jednom roce odzadu. Každé tvrzení ověřuje
// stroj; nic se tu nepředpokládá bez důkazu.

// Čistá algebra: úpravy výrazů bez vazby na pojistnou matematiku.
// Každé tvrzení je malé a samostatné, aby ho stroj ověřil spolehlivě.
module Algebra {
  import opened Zaklady
  import BS = BruttoPojistneAZillmerovanaRezervaSpec

  // Jeden krok výpočtu odzadu. Implementace volá přesně tyto dvě funkce.

  // A_{x:n} z A_{x+1:n−1}:   v · ( q_x + p_x · A_další )
  opaque function KrokHodnoty(v: real, qx: real, dalsi: real): real {
    v * (qx + (1.0 - qx) * dalsi)
  }

  // ä_{x:n} z ä_{x+1:n−1}:   1 + v · p_x · ä_další
  opaque function KrokDuchodu(v: real, qx: real, dalsi: real): real {
    1.0 + v * (1.0 - qx) * dalsi
  }

  // Posun o rok:   v · p_x · (hodnota pro osobu o rok starší)
  opaque function Posun(v: real, qx: real, dalsi: real): real {
    v * (1.0 - qx) * dalsi
  }

  lemma PosunNuly(v: real, qx: real)
    ensures Posun(v, qx, 0.0) == 0.0
  {
    reveal Posun();
  }

  lemma AlgebraDoziti(p: real, d: real, r: real, dPred: real, dDalsi: real)
    requires dPred == p * d
    requires dDalsi == d * r
    ensures dPred * r == p * dDalsi
  {
  }

  lemma AlgebraPlneniPriSmrti(v: real, m: real, qx: real, d: real, u: real,
                              mocnina: real, doziti: real, dalsi: real)
    requires mocnina == v * m
    requires doziti == (1.0 - qx) * d
    requires dalsi == m * d * u
    ensures mocnina * doziti * u == Posun(v, qx, dalsi)
  {
    reveal Posun();
  }

  lemma AlgebraPlneniPriDoziti(v: real, m: real, qx: real, d: real,
                               mocnina: real, doziti: real, dalsi: real)
    requires mocnina == v * m
    requires doziti == (1.0 - qx) * d
    requires dalsi == m * d
    ensures mocnina * doziti == Posun(v, qx, dalsi)
  {
    reveal Posun();
  }

  lemma AlgebraSouctu(v: real, qx: real, s: real, z: real,
                      soucetPred: real, plneni: real, soucetDalsi: real)
    requires soucetPred == v * qx + Posun(v, qx, s)
    requires plneni == Posun(v, qx, z)
    requires soucetDalsi == s + z
    ensures soucetPred + plneni == v * qx + Posun(v, qx, soucetDalsi)
  {
    reveal Posun();
  }

  lemma AlgebraHodnoty(v: real, qx: real, s: real, e: real,
                       soucet: real, doziti: real, dalsi: real)
    requires soucet == v * qx + Posun(v, qx, s)
    requires doziti == Posun(v, qx, e)
    requires dalsi == s + e
    ensures soucet + doziti == KrokHodnoty(v, qx, dalsi)
  {
    reveal Posun();
    reveal KrokHodnoty();
  }

  lemma AlgebraDuchodu(v: real, qx: real, a: real, m: real, d: real,
                       duchodPred: real, mocnina: real, doziti: real, dalsi: real)
    requires duchodPred == KrokDuchodu(v, qx, a)
    requires mocnina == v * m
    requires doziti == (1.0 - qx) * d
    requires dalsi == a + m * d
    ensures duchodPred + mocnina * doziti == KrokDuchodu(v, qx, dalsi)
  {
    reveal KrokDuchodu();
  }

  lemma KrokDuchoduZNuly(v: real, qx: real)
    ensures KrokDuchodu(v, qx, 0.0) == 1.0
  {
    reveal KrokDuchodu();
  }

  lemma KrokHodnotyVMezich(v: real, qx: real, dalsi: real)
    requires 0.0 <= v <= 1.0
    requires 0.0 <= qx <= 1.0
    requires 0.0 <= dalsi <= 1.0
    ensures 0.0 <= KrokHodnoty(v, qx, dalsi) <= 1.0
  {
    reveal KrokHodnoty();
    var p := 1.0 - qx;
    SoucinPravdepodobnosti(p, dalsi);
    var w := qx + p * dalsi;
    assert 0.0 <= w <= 1.0;
    SoucinPravdepodobnosti(v, w);
    assert KrokHodnoty(v, qx, dalsi) == v * w;
  }

  // -------------------------------------------------------------------
  // Brutto pojistné a zillmerovaná rezerva (specifikace 05)
  // -------------------------------------------------------------------

  // Vzorce specifikace 05 jako kroky výpočtu. Implementace volá přesně
  // tyto funkce; že se rovnají vzorcům ve formální specifikaci, říkají
  // tvrzení BruttoJeVzorec, NettoJeVzorec a RezervaJeVzorec v modulu Lemmata.

  // B = S · (A + α + γ·ä_n) / ((1 − β)·ä_m)
  opaque function VzorecBrutto(s: real, a: real, alfa: real, beta: real, gama: real,
                               an: real, am: real): real
    requires beta < 1.0
    requires 1.0 <= am
  {
    BS.KladnySoucin(1.0 - beta, am);
    s * (a + alfa + gama * an) / ((1.0 - beta) * am)
  }

  // Netto pojistné:   S·A / ä_m
  opaque function VzorecNetto(s: real, a: real, am: real): real
    requires 1.0 <= am
  {
    s * a / am
  }

  // W = S·A + γ·S·ä − (1 − β)·B·ä_z
  opaque function VzorecRezervy(s: real, a: real, beta: real, gama: real,
                                an: real, b: real, az: real): real
  {
    s * a + gama * s * an - (1.0 - beta) * b * az
  }

  // Podíl se nezmenší, když se zvětší čitatel (jmenovatel je kladný).
  lemma PodilRosteSCitatelem(a: real, b: real, d: real)
    requires a <= b
    requires 0.0 < d
    ensures a / d <= b / d
  {
    var pa := a / d;
    var pb := b / d;
    assert pa * d == a;
    assert pb * d == b;
    if pb < pa {
      BS.KladnySoucin(pa - pb, d);
      assert (pa - pb) * d == pa * d - pb * d;
      assert false;
    }
  }

  // Podíl se nezmenší, když se zmenší kladný jmenovatel (čitatel není záporný).
  lemma PodilKlesaSJmenovatelem(a: real, d1: real, d2: real)
    requires 0.0 <= a
    requires 0.0 < d1 <= d2
    ensures a / d2 <= a / d1
  {
    var p1 := a / d1;
    var p2 := a / d2;
    assert p1 * d1 == a;
    assert p2 * d2 == a;
    if p1 < p2 {
      if p1 < 0.0 {
        BS.KladnySoucin(0.0 - p1, d1);
        assert (0.0 - p1) * d1 == 0.0 - p1 * d1;
        assert false;
      }
      NezapornySoucin(p1, d2 - d1);
      assert p1 * (d2 - d1) == p1 * d2 - p1 * d1;
      BS.KladnySoucin(p2 - p1, d2);
      assert (p2 - p1) * d2 == p2 * d2 - p1 * d2;
      assert false;
    }
  }

  // Brutto pojistné není nižší než netto pojistné pro tutéž dobu placení
  // a netto pojistné není záporné:
  //   0  <=  S·A / ä_m  <=  S·(A + α + γ·ä_n) / ((1 − β)·ä_m)
  // Čitatel se náklady α, γ nezmenší, jmenovatel se náklady β nezvětší.
  lemma AlgebraBruttoNeniNizsiNezNetto(s: real, a: real, alfa: real, beta: real, gama: real,
                                       an: real, am: real)
    requires 0.0 <= s
    requires 0.0 <= a
    requires 0.0 <= alfa
    requires 0.0 <= beta < 1.0
    requires 0.0 <= gama
    requires 0.0 <= an
    requires 1.0 <= am
    ensures 0.0 <= VzorecNetto(s, a, am)
    ensures VzorecNetto(s, a, am) <= VzorecBrutto(s, a, alfa, beta, gama, an, am)
  {
    var d := (1.0 - beta) * am;
    BS.KladnySoucin(1.0 - beta, am);
    SoucinNeprevysiCinitel(am, 1.0 - beta);
    assert am * (1.0 - beta) == d;
    assert 0.0 < d <= am;

    var netto := s * a;
    var brutto := s * (a + alfa + gama * an);
    NezapornySoucin(s, a);
    NezapornySoucin(gama, an);
    NezapornySoucin(s, alfa + gama * an);
    assert brutto == netto + s * (alfa + gama * an);
    assert 0.0 <= netto <= brutto;

    PodilRosteSCitatelem(0.0, netto, am);
    assert 0.0 / am == 0.0;
    PodilKlesaSJmenovatelem(netto, d, am);
    PodilRosteSCitatelem(netto, brutto, d);
    assert 0.0 <= netto / am <= brutto / d;

    assert VzorecNetto(s, a, am) == netto / am by {
      reveal VzorecNetto();
    }
    assert VzorecBrutto(s, a, alfa, beta, gama, an, am) == brutto / d by {
      reveal VzorecBrutto();
    }
  }

  // Bez nákladů (α = β = γ = 0) zbude ze vzorce pro brutto pojistné
  // netto pojistné S·A / ä.
  lemma AlgebraBruttoBezNakladu(s: real, a: real, an: real, am: real)
    requires 1.0 <= am
    ensures VzorecBrutto(s, a, 0.0, 0.0, 0.0, an, am) == VzorecNetto(s, a, am)
  {
    reveal VzorecBrutto();
    reveal VzorecNetto();
  }

  // Bez nákladů zbude z rezervy před zastropením netto rezerva S·A − P·ä.
  lemma AlgebraRezervyBezNakladu(s: real, a: real, an: real, b: real, az: real)
    ensures VzorecRezervy(s, a, 0.0, 0.0, an, b, az) == s * a - b * az
  {
    reveal VzorecRezervy();
  }

  // W_0 = −α·S: na počátku se budoucí pojistné (po odečtení inkasních
  // nákladů) rovná plnění, správním nákladům a počátečním nákladům.
  lemma AlgebraZillmerNaPocatku(s: real, a: real, alfa: real, beta: real, gama: real,
                                an: real, am: real)
    requires beta < 1.0
    requires 1.0 <= am
    ensures VzorecRezervy(s, a, beta, gama, an, VzorecBrutto(s, a, alfa, beta, gama, an, am), am)
         == 0.0 - alfa * s
  {
    var d := (1.0 - beta) * am;
    BS.KladnySoucin(1.0 - beta, am);
    var c := s * (a + alfa + gama * an);
    var b := VzorecBrutto(s, a, alfa, beta, gama, an, am);
    assert b == c / d by {
      reveal VzorecBrutto();
    }
    assert (c / d) * d == c;
    assert b * d == c;
    assert (1.0 - beta) * b * am == b * d;
    assert c == s * a + alfa * s + gama * s * an;
    assert VzorecRezervy(s, a, beta, gama, an, b, am)
        == s * a + gama * s * an - (1.0 - beta) * b * am by {
      reveal VzorecRezervy();
    }
  }

  // W_n = S: na konci je A = 1 a oba důchody jsou nulové.
  lemma AlgebraZillmerNaKonci(s: real, beta: real, gama: real, b: real)
    ensures VzorecRezervy(s, 1.0, beta, gama, 0.0, b, 0.0) == s
  {
    reveal VzorecRezervy();
  }

  // -------------------------------------------------------------------
  // Redukce pojistné částky (specifikace 06)
  // -------------------------------------------------------------------

  // Podíl nezáporného čitatele a kladného jmenovatele není záporný.
  lemma PodilJeNezaporny(a: real, d: real)
    requires 0.0 <= a
    requires 0.0 < d
    ensures 0.0 <= a / d
  {
    PodilRosteSCitatelem(0.0, a, d);
    assert 0.0 / d == 0.0;
  }

  // Podíl dvou kladných čísel je kladný.
  lemma PodilJeKladny(a: real, d: real)
    requires 0.0 < a
    requires 0.0 < d
    ensures 0.0 < a / d
  {
    var p := a / d;
    assert p * d == a;
    if p <= 0.0 {
      NezapornySoucin(0.0 - p, d);
      assert (0.0 - p) * d == 0.0 - p * d;
      assert false;
    }
  }

  // Redukovaná částka nepřevýší původní pojistnou částku:
  //   R = (S·A_t − P·ä_t) / A_t  <=  S,   kde P = S·A_0 / ä_0.
  // Je-li S kladná, je R ostře nižší (odečítá se kladné budoucí pojistné).
  // Značení: a0, d0 jsou A a ä na počátku, aZbyva, dZbyva pro zbývající dobu.
  lemma AlgebraRedukceNeprevysiCastku(s: real, a0: real, d0: real, aZbyva: real, dZbyva: real)
    requires 0.0 <= s
    requires 0.0 < a0
    requires 1.0 <= d0
    requires 0.0 < aZbyva
    requires 1.0 <= dZbyva
    ensures (s * aZbyva - VzorecNetto(s, a0, d0) * dZbyva) / aZbyva <= s
    ensures 0.0 < s ==> (s * aZbyva - VzorecNetto(s, a0, d0) * dZbyva) / aZbyva < s
  {
    var p := VzorecNetto(s, a0, d0);
    assert p == s * a0 / d0 by {
      reveal VzorecNetto();
    }
    NezapornySoucin(s, a0);
    PodilJeNezaporny(s * a0, d0);
    assert 0.0 <= p;
    NezapornySoucin(p, dZbyva);
    var c := p * dZbyva;
    assert 0.0 <= c;
    var w := s * aZbyva - c;
    var r := w / aZbyva;
    assert r * aZbyva == w;
    if s < r {
      BS.KladnySoucin(r - s, aZbyva);
      assert (r - s) * aZbyva == r * aZbyva - s * aZbyva;
      assert false;
    }
    if 0.0 < s {
      BS.KladnySoucin(s, a0);
      PodilJeKladny(s * a0, d0);
      assert 0.0 < p;
      BS.KladnySoucin(p, dZbyva);
      assert 0.0 < c;
      if s <= r {
        NezapornySoucin(r - s, aZbyva);
        assert (r - s) * aZbyva == r * aZbyva - s * aZbyva;
        assert false;
      }
    }
  }

  // Částka c, která nepřevyšuje R = V / A, se dá z rezervy V zaplatit:
  //   c · A <= V.
  lemma AlgebraRezervaStaci(c: real, r: real, w: real, a: real)
    requires 0.0 < a
    requires r == w / a
    requires c <= r
    ensures c * a <= w
  {
    assert r * a == w;
    NezapornySoucin(r - c, a);
    assert (r - c) * a == r * a - c * a;
  }

  // Na částku c vyšší než R = V / A rezerva V nestačí:
  //   c · A > V.
  lemma AlgebraRezervaNestaci(c: real, r: real, w: real, a: real)
    requires 0.0 < a
    requires r == w / a
    requires r < c
    ensures w < c * a
  {
    assert r * a == w;
    BS.KladnySoucin(c - r, a);
    assert (c - r) * a == c * a - r * a;
  }

  // -------------------------------------------------------------------
  // Měsíční jistý důchod (specifikace 07)
  // -------------------------------------------------------------------

  // Násobení kladným číslem zachovává pořadí, a to oběma směry.
  lemma PoradiPoVynasobeni(a: real, b: real, k: real)
    requires 0.0 < k
    ensures a >= b <==> a * k >= b * k
  {
    if a >= b {
      NezapornySoucin(a - b, k);
      assert (a - b) * k == a * k - b * k;
    } else {
      BS.KladnySoucin(b - a, k);
      assert (b - a) * k == b * k - a * k;
    }
  }

  // Součin nezáporných čísel se nezmenší, když se nezmenší oba činitelé.
  lemma SoucinRoste(a: real, b: real, c: real, d: real)
    requires 0.0 <= a <= b
    requires 0.0 <= c <= d
    ensures a * c <= b * d
  {
    NezapornySoucin(a, d - c);
    assert a * (d - c) == a * d - a * c;
    assert a * c <= a * d;
    NezapornySoucin(b - a, d);
    assert (b - a) * d == b * d - a * d;
    assert a * d <= b * d;
  }

  // Totéž ostře: první činitel se zvětší a druhý je na konci kladný.
  lemma SoucinRosteOstre(a: real, b: real, c: real, d: real)
    requires 0.0 <= a < b
    requires 0.0 <= c <= d
    requires 0.0 < d
    ensures a * c < b * d
  {
    NezapornySoucin(a, d - c);
    assert a * (d - c) == a * d - a * c;
    assert a * c <= a * d;
    BS.KladnySoucin(b - a, d);
    assert (b - a) * d == b * d - a * d;
    assert a * d < b * d;
  }

  lemma AlgebraAsociativita(a: real, b: real, c: real)
    ensures (a * b) * c == a * (b * c)
  {
  }

  // Součet řady vynásobený (1 − w):   s · (1 − w)
  // Zabalené do jedné funkce, aby stroj v tvrzeních o řadě neviděl součin.
  opaque function SoucetKratDoplnek(s: real, w: real): real {
    s * (1.0 - w)
  }

  // Prázdná řada: 0 · (1 − w) = 0
  lemma AlgebraPrazdneRady(w: real)
    ensures SoucetKratDoplnek(0.0, w) == 0.0
  {
    reveal SoucetKratDoplnek();
  }

  // Jeden člen geometrické řady navíc:
  //   když  s · (1 − w) = 1 − m,  pak  (s + m) · (1 − w) = 1 − w · m
  lemma AlgebraGeometrickeRady(w: real, s: real, m: real, sDalsi: real, mDalsi: real)
    requires SoucetKratDoplnek(s, w) == 1.0 - m
    requires sDalsi == s + m
    requires mDalsi == w * m
    ensures SoucetKratDoplnek(sDalsi, w) == 1.0 - mDalsi
  {
    reveal SoucetKratDoplnek();
    assert sDalsi * (1.0 - w) == s * (1.0 - w) + m * (1.0 - w);
    assert m * (1.0 - w) == m - w * m;
  }

  // Součet řady vynásobený splátkou:
  //   když  s · (1 − w) = 1 − vn,  pak  (M · s) · (1 − w) = M · (1 − vn)
  lemma AlgebraHodnotyDuchodu(m: real, s: real, w: real, vn: real, pv: real)
    requires SoucetKratDoplnek(s, w) == 1.0 - vn
    requires pv == m * s
    ensures SoucetKratDoplnek(pv, w) == CitatelDuchodu(m, vn)
  {
    reveal SoucetKratDoplnek();
    reveal CitatelDuchodu();
    AlgebraAsociativita(m, s, 1.0 - w);
  }

  // Mocnina součtu exponentů, jeden krok:
  //   když  pred = x · y,  pak  v · pred = (v · x) · y
  lemma AlgebraMocninySouctu(v: real, x: real, y: real, pred: real, akt: real, cele: real)
    requires pred == x * y
    requires akt == v * x
    requires cele == v * pred
    ensures cele == akt * y
  {
    AlgebraAsociativita(v, x, y);
  }

  // Hranice, od které se zaokrouhluje na t haléřů:  t − 1/2.
  // (Zaokrouhlená hodnota je aspoň t právě tehdy, když přesná hodnota
  // je aspoň t − 1/2.)
  function Hranice(t: int): real {
    t as real - 0.5
  }

  // Kroky výpočtu měsíčního důchodu. Implementace volá přesně tyto funkce.

  // Čitatel uzavřeného tvaru součtu řady:   d = M · (1 − v^n)
  // (vn je v^n). Pro přesnou hodnotu důchodu platí PV · (1 − w) = d.
  opaque function CitatelDuchodu(m: real, vn: real): real {
    m * (1.0 - vn)
  }

  // Práh pro měsíční diskontní faktor:   (c − d) / c
  // Přesná hodnota důchodu PV splňuje PV · (1 − w) = d, takže PV >= c
  // právě tehdy, když w >= (c − d) / c  (tvrzení AlgebraPrahu).
  opaque function Prah(c: real, d: real): real
    requires 0.0 < c
  {
    (c - d) / c
  }

  // Rozhodnutí „je přesná hodnota důchodu aspoň c?“ bez odmocniny:
  // w >= r platí právě tehdy, když r <= 0 nebo r^12 <= w^12 = v.
  // Počítá se jen se zlomky (d, v, c jsou zlomky), nic se nezaokrouhluje.
  predicate JeAspon(d: real, v: real, c: real)
    requires 0.0 < c
  {
    var r := Prah(c, d);
    r <= 0.0 || Mocnina(r, 12) <= v
  }

  lemma AlgebraPrahu(pv: real, w: real, c: real, d: real)
    requires 0.0 < c
    requires w < 1.0
    requires SoucetKratDoplnek(pv, w) == d
    ensures pv >= c <==> w >= Prah(c, d)
  {
    assert pv * (1.0 - w) == d by {
      reveal SoucetKratDoplnek();
    }
    var r := Prah(c, d);
    assert r * c == c - d by {
      reveal Prah();
    }
    PoradiPoVynasobeni(pv, c, 1.0 - w);
    assert c * (1.0 - w) == c - w * c;
    PoradiPoVynasobeni(w, r, c);
  }

  // -------------------------------------------------------------------
  // Jednorázové pojistné přes komutační čísla (specifikace 08)
  // -------------------------------------------------------------------

  // Polovina miliontiny. O tolik se nejvýš změní číslo, když se zaokrouhlí
  // na 6 desetinných míst.
  const PulMiliontiny: real := 0.0000005

  // Kroky výpočtu. Implementace volá přesně tyto funkce (l je počet
  // žijících l_k, u úmrtnost q_k, m mocnina diskontu v^k). Jsou zabalené,
  // aby stroj mimo algebraická tvrzení neviděl součiny a podíly.

  // l_{k+1} = l_k · (1 − q_k)
  opaque function DalsiPocetZijicich(l: real, u: real): real {
    l * (1.0 - u)
  }

  // v^(k+1) = v · v^k
  opaque function DalsiMocnina(v: real, m: real): real {
    v * m
  }

  // l_k · v^k   (komutační číslo D_k před zaokrouhlením)
  opaque function SoucinKomutacnihoD(l: real, m: real): real {
    l * m
  }

  // l_k · q_k · v^(k+1)   (komutační číslo C_k před zaokrouhlením)
  opaque function SoucinKomutacnihoC(l: real, u: real, m: real): real {
    l * u * m
  }

  // c / d   (hodnota pojištění: čitatel dělený D_x)
  opaque function Podil(c: real, d: real): real
    requires d != 0.0
  {
    c / d
  }

  // s · a   (pojistné před zaokrouhlením: S · A)
  opaque function Nasobek(s: real, a: real): real {
    s * a
  }

  // Mez odchylky ze specifikace 08 bez haléře navíc:   S · m / 2 000 000
  opaque function MezNasobku(s: real, m: real): real {
    s * m / 2000000.0
  }

  // Podíl vynásobený jmenovatelem je čitatel.
  lemma AlgebraPodilKratJmenovatel(c: real, d: real)
    requires d != 0.0
    ensures Podil(c, d) * d == c
  {
    reveal Podil();
  }

  // Podíl nezáporného čitatele a kladného jmenovatele není záporný.
  lemma AlgebraPodilNeniZaporny(c: real, d: real)
    requires 0.0 <= c
    requires 0.0 < d
    ensures 0.0 <= Podil(c, d)
  {
    reveal Podil();
    PodilJeNezaporny(c, d);
  }

  // Násobek nezáporných čísel není záporný.
  lemma AlgebraNasobekNeniZaporny(s: real, a: real)
    requires 0.0 <= s
    requires 0.0 <= a
    ensures 0.0 <= Nasobek(s, a)
  {
    reveal Nasobek();
    NezapornySoucin(s, a);
  }

  // Násobek nuly je nula.
  lemma AlgebraNasobekNuly(s: real)
    ensures Nasobek(s, 0.0) == 0.0
  {
    reveal Nasobek();
  }

  // Násobek součtu je součet násobků:   s · (a + b) = s · a + s · b
  lemma AlgebraNasobekSouctu(s: real, a: real, b: real, soucet: real)
    requires soucet == a + b
    ensures Nasobek(s, soucet) == Nasobek(s, a) + Nasobek(s, b)
  {
    reveal Nasobek();
  }

  // Nezaokrouhlené D o n let dál:   d_{x+n} = d_x · (v^n · n_p_x)
  // Značení: l = l_x, d = n_p_x, mx = v^x, mn = v^n.
  lemma AlgebraKomutacnihoD(l: real, d: real, mx: real, mn: real,
                            lDalsi: real, mDalsi: real, dx: real, doziti: real, dDalsi: real)
    requires lDalsi == l * d
    requires mDalsi == mx * mn
    requires dx == l * mx
    requires doziti == mn * d
    requires dDalsi == lDalsi * mDalsi
    ensures dDalsi == Nasobek(dx, doziti)
  {
    reveal Nasobek();
  }

  // Nezaokrouhlené C v k-tém roce:   c_{x+k−1} = d_x · (v^k · (k−1)_p_x · q_{x+k−1})
  // Značení: l = l_x, d = (k−1)_p_x, u = q_{x+k−1}, mx = v^x, mn = v^k.
  lemma AlgebraKomutacnihoC(l: real, d: real, u: real, mx: real, mn: real,
                            lPred: real, mDalsi: real, dx: real, plneni: real, c: real)
    requires lPred == l * d
    requires mDalsi == mx * mn
    requires dx == l * mx
    requires plneni == mn * d * u
    requires c == lPred * u * mDalsi
    ensures c == Nasobek(dx, plneni)
  {
    reveal Nasobek();
  }

  // Součin čísla g mezi −f a f a čísla a mezi 0 a 1 zůstane mezi −f a f.
  lemma AlgebraZmenseniOdchylky(g: real, a: real, f: real)
    requires -f <= g <= f
    requires 0.0 <= a <= 1.0
    ensures -f <= g * a <= f
  {
    if g >= 0.0 {
      NezapornySoucin(g, a);
      SoucinNeprevysiCinitel(g, a);
    } else {
      var h := 0.0 - g;
      NezapornySoucin(h, a);
      SoucinNeprevysiCinitel(h, a);
      assert h * a == 0.0 - g * a;
    }
  }

  // Když je t · dz mezi −m a m a dz je aspoň 1, je i t mezi −m a m
  // (dělení číslem aspoň 1 odchylku nezvětší).
  lemma AlgebraDeleniOdchylky(t: real, dz: real, m: real)
    requires 1.0 <= dz
    requires -m <= t * dz <= m
    ensures -m <= t <= m
  {
    if t > m {
      NezapornySoucin(t, dz - 1.0);
      assert t * (dz - 1.0) == t * dz - t;
    }
    if t < 0.0 - m {
      var u := 0.0 - t;
      NezapornySoucin(u, dz - 1.0);
      assert u * (dz - 1.0) == t - t * dz;
    }
  }

  // Odchylka podílu. Značení: cz a dz jsou zaokrouhlený čitatel a jmenovatel,
  // c a d přesný čitatel a jmenovatel, a je přesný podíl (c = d · a)
  // a podil je podíl zaokrouhlených čísel (podil · dz = cz).
  // Když se čitatel liší nejvýš o e, jmenovatel nejvýš o f, přesný podíl a
  // je mezi 0 a 1 a zaokrouhlený jmenovatel je aspoň 1, liší se podíl
  // nejvýš o e + f.
  lemma AlgebraOdchylkyPodilu(cz: real, dz: real, c: real, d: real, a: real, podil: real,
                              e: real, f: real)
    requires 1.0 <= dz
    requires 0.0 <= a <= 1.0
    requires c == Nasobek(d, a)
    requires podil * dz == cz
    requires -e <= cz - c <= e
    requires -f <= dz - d <= f
    ensures -(e + f) <= podil - a <= e + f
  {
    assert c == d * a by {
      reveal Nasobek();
    }
    // g · a leží mezi −f a f, protože a je mezi 0 a 1.
    var g := dz - d;
    AlgebraZmenseniOdchylky(g, a, f);
    assert dz * a == d * a + g * a;
    // t · dz = cz − dz · a = (cz − c) − g · a, to je mezi −(e + f) a e + f.
    var t := podil - a;
    assert t * dz == podil * dz - a * dz;
    assert t * dz == (cz - c) - g * a;
    AlgebraDeleniOdchylky(t, dz, e + f);
  }

  // Odchylka po vynásobení nezápornou částkou s: když se a a b liší nejvýš
  // o m půlmiliontin, liší se s · a a s · b nejvýš o s · m / 2 000 000.
  lemma AlgebraOdchylkyNasobku(s: real, a: real, b: real, m: real)
    requires 0.0 <= s
    requires -(m * PulMiliontiny) <= a - b <= m * PulMiliontiny
    ensures -MezNasobku(s, m) <= Nasobek(s, a) - Nasobek(s, b) <= MezNasobku(s, m)
  {
    reveal Nasobek();
    reveal MezNasobku();
    var e := m * PulMiliontiny;
    NezapornySoucin(s, e - (a - b));
    assert s * (e - (a - b)) == s * e - s * a + s * b;
    NezapornySoucin(s, e + (a - b));
    assert s * (e + (a - b)) == s * e + s * a - s * b;
    assert s * e == s * m / 2000000.0;
  }
}

// Tvrzení o funkcích ze specifikace. Úpravy součinů dodává výslovně
// vždy některé tvrzení z modulu Algebra.
module Lemmata {
  import opened Zaklady
  import opened Algebra
  import JP = JednorazovePojistneSpec
  import RS = RezervaSpec
  import BS = BruttoPojistneAZillmerovanaRezervaSpec
  import RC = RedukcePojistneCastkySpec
  import MD = MesicniJistyDuchodSpec
  import KS = JednorazovePojistneKomutacniSpec

  lemma MocninaJedna(v: real)
    ensures Mocnina(v, 1) == v
  {
    assert Mocnina(v, 0) == 1.0;
  }

  // k_p_x = p_x · (k−1)_p_{x+1}
  lemma DozitiPosun(q: seq<real>, x: nat, k: nat)
    requires 1 <= k
    requires x + k <= |q|
    ensures Doziti(q, x, k) == (1.0 - q[x]) * Doziti(q, x + 1, k - 1)
  {
    if k == 1 {
      assert Doziti(q, x, 0) == 1.0;
      assert Doziti(q, x + 1, 0) == 1.0;
    } else {
      DozitiPosun(q, x, k - 1);
      assert Doziti(q, x + 1, k - 1) == Doziti(q, x + 1, k - 2) * (1.0 - q[x + k - 1]);
      AlgebraDoziti(1.0 - q[x], Doziti(q, x + 1, k - 2), 1.0 - q[x + k - 1],
                    Doziti(q, x, k - 1), Doziti(q, x + 1, k - 1));
    }
  }

  // Plnění při smrti v k-tém roce = v · p_x · (plnění při smrti
  // v (k−1)-ním roce pro osobu o rok starší).
  lemma PlneniPriSmrtiPosun(q: seq<real>, v: real, x: nat, k: nat)
    requires 2 <= k
    requires x + k <= |q|
    ensures JP.PlneniPriSmrti(q, v, x, k)
         == Posun(v, q[x], JP.PlneniPriSmrti(q, v, x + 1, k - 1))
  {
    DozitiPosun(q, x, k - 1);
    assert Mocnina(v, k) == v * Mocnina(v, k - 1);
    AlgebraPlneniPriSmrti(v, Mocnina(v, k - 1), q[x], Doziti(q, x + 1, k - 2), q[x + k - 1],
                          Mocnina(v, k), Doziti(q, x, k - 1),
                          JP.PlneniPriSmrti(q, v, x + 1, k - 1));
  }

  lemma PlneniPriDozitiPosun(q: seq<real>, v: real, x: nat, n: nat)
    requires 1 <= n
    requires x + n <= |q|
    ensures JP.PlneniPriDoziti(q, v, x, n)
         == Posun(v, q[x], JP.PlneniPriDoziti(q, v, x + 1, n - 1))
  {
    DozitiPosun(q, x, n);
    assert Mocnina(v, n) == v * Mocnina(v, n - 1);
    AlgebraPlneniPriDoziti(v, Mocnina(v, n - 1), q[x], Doziti(q, x + 1, n - 1),
                           Mocnina(v, n), Doziti(q, x, n),
                           JP.PlneniPriDoziti(q, v, x + 1, n - 1));
  }

  lemma SoucetPlneniPosun(q: seq<real>, v: real, x: nat, n: nat)
    requires 1 <= n
    requires x + n <= |q|
    ensures JP.SoucetPlneniPriSmrti(q, v, x, n)
         == v * q[x] + Posun(v, q[x], JP.SoucetPlneniPriSmrti(q, v, x + 1, n - 1))
  {
    if n == 1 {
      MocninaJedna(v);
      assert Doziti(q, x, 0) == 1.0;
      assert JP.SoucetPlneniPriSmrti(q, v, x, 0) == 0.0;
      assert JP.SoucetPlneniPriSmrti(q, v, x + 1, 0) == 0.0;
      assert JP.PlneniPriSmrti(q, v, x, 1) == v * 1.0 * q[x];
      PosunNuly(v, q[x]);
    } else {
      SoucetPlneniPosun(q, v, x, n - 1);
      PlneniPriSmrtiPosun(q, v, x, n);
      assert JP.SoucetPlneniPriSmrti(q, v, x, n)
          == JP.SoucetPlneniPriSmrti(q, v, x, n - 1) + JP.PlneniPriSmrti(q, v, x, n);
      assert JP.SoucetPlneniPriSmrti(q, v, x + 1, n - 1)
          == JP.SoucetPlneniPriSmrti(q, v, x + 1, n - 2) + JP.PlneniPriSmrti(q, v, x + 1, n - 1);
      AlgebraSouctu(v, q[x],
                    JP.SoucetPlneniPriSmrti(q, v, x + 1, n - 2),
                    JP.PlneniPriSmrti(q, v, x + 1, n - 1),
                    JP.SoucetPlneniPriSmrti(q, v, x, n - 1),
                    JP.PlneniPriSmrti(q, v, x, n),
                    JP.SoucetPlneniPriSmrti(q, v, x + 1, n - 1));
    }
  }

  // A_{x:n} = v · ( q_x + p_x · A_{x+1:n−1} )
  // Díky tomu lze hodnotu pojištění počítat odzadu, rok po roce.
  lemma HodnotaRekurze(q: seq<real>, v: real, x: nat, n: nat)
    requires 1 <= n
    requires x + n <= |q|
    ensures JP.Hodnota(q, v, x, n)
         == KrokHodnoty(v, q[x], JP.Hodnota(q, v, x + 1, n - 1))
  {
    SoucetPlneniPosun(q, v, x, n);
    PlneniPriDozitiPosun(q, v, x, n);
    AlgebraHodnoty(v, q[x],
                   JP.SoucetPlneniPriSmrti(q, v, x + 1, n - 1),
                   JP.PlneniPriDoziti(q, v, x + 1, n - 1),
                   JP.SoucetPlneniPriSmrti(q, v, x, n),
                   JP.PlneniPriDoziti(q, v, x, n),
                   JP.Hodnota(q, v, x + 1, n - 1));
  }

  lemma HodnotaNaKonci(q: seq<real>, v: real, x: nat)
    requires x <= |q|
    ensures JP.Hodnota(q, v, x, 0) == 1.0
  {
    assert Mocnina(v, 0) == 1.0;
    assert Doziti(q, x, 0) == 1.0;
  }

  // Hodnota pojištění na 1 Kč je vždy mezi 0 a 1:
  // pojistné nikdy nepřesáhne pojistnou částku.
  lemma HodnotaVMezich(q: seq<real>, v: real, x: nat, n: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v <= 1.0
    requires x + n <= |q|
    ensures 0.0 <= JP.Hodnota(q, v, x, n) <= 1.0
    decreases n
  {
    if n == 0 {
      HodnotaNaKonci(q, v, x);
    } else {
      HodnotaVMezich(q, v, x + 1, n - 1);
      HodnotaRekurze(q, v, x, n);
      assert 0.0 <= q[x] <= 1.0;
      KrokHodnotyVMezich(v, q[x], JP.Hodnota(q, v, x + 1, n - 1));
    }
  }

  // ä_{x:n} = 1 + v · p_x · ä_{x+1:n−1}
  lemma DuchodRekurze(q: seq<real>, v: real, x: nat, n: nat)
    requires 1 <= n
    requires x + n <= |q|
    ensures RS.Duchod(q, v, x, n)
         == KrokDuchodu(v, q[x], RS.Duchod(q, v, x + 1, n - 1))
  {
    if n == 1 {
      assert RS.Duchod(q, v, x, 0) == 0.0;
      assert RS.Duchod(q, v, x + 1, 0) == 0.0;
      assert Mocnina(v, 0) == 1.0;
      assert Doziti(q, x, 0) == 1.0;
      assert RS.Duchod(q, v, x, 1) == 1.0;
      KrokDuchoduZNuly(v, q[x]);
    } else {
      DuchodRekurze(q, v, x, n - 1);
      DozitiPosun(q, x, n - 1);
      assert Mocnina(v, n - 1) == v * Mocnina(v, n - 2);
      assert RS.Duchod(q, v, x, n)
          == RS.Duchod(q, v, x, n - 1) + Mocnina(v, n - 1) * Doziti(q, x, n - 1);
      assert RS.Duchod(q, v, x + 1, n - 1)
          == RS.Duchod(q, v, x + 1, n - 2) + Mocnina(v, n - 2) * Doziti(q, x + 1, n - 2);
      AlgebraDuchodu(v, q[x],
                     RS.Duchod(q, v, x + 1, n - 2),
                     Mocnina(v, n - 2),
                     Doziti(q, x + 1, n - 2),
                     RS.Duchod(q, v, x, n - 1),
                     Mocnina(v, n - 1),
                     Doziti(q, x, n - 1),
                     RS.Duchod(q, v, x + 1, n - 1));
    }
  }

  lemma ZaokrouhleniCelehoCisla(c: int)
    ensures ZaokrouhliNaHalere(c as real) == c
  {
  }

  // Zaokrouhlení čísla mezi 0 a c (c celé) zůstane mezi 0 a c.
  lemma ZaokrouhleniVMezich(x: real, c: int)
    requires 0.0 <= x <= c as real
    ensures 0 <= ZaokrouhliNaHalere(x) <= c
  {
  }

  // V_0 = 0: na počátku se budoucí plnění a budoucí pojistné rovnají
  // (princip ekvivalence).
  lemma RezervaNaPocatkuJeNula(q: seq<real>, v: real, x: nat, n: nat, castka: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= n
    requires x + n <= |q|
    ensures RS.RezervaVRoce(q, v, x, n, castka, 0) == 0.0
  {
    RS.DuchodJeAsponJedna(q, v, x, n);
    var a := castka * JP.Hodnota(q, v, x, n);
    var d := RS.Duchod(q, v, x, n);
    assert (a / d) * d == a;
  }

  // V_n = S: na konci smíšeného pojištění je rezerva rovna pojistné částce.
  lemma RezervaNaKonciJeCastka(q: seq<real>, v: real, x: nat, n: nat, castka: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= n
    requires x + n <= |q|
    ensures RS.RezervaVRoce(q, v, x, n, castka, n) == castka
  {
    HodnotaNaKonci(q, v, x + n);
    assert RS.Duchod(q, v, x + n, 0) == 0.0;
  }

  // -------------------------------------------------------------------
  // Brutto pojistné a zillmerovaná rezerva (specifikace 05)
  // -------------------------------------------------------------------

  // Zaokrouhlení nezáporného čísla není záporné.
  lemma ZaokrouhleniNezapornehoCisla(x: real)
    requires 0.0 <= x
    ensures 0 <= ZaokrouhliNaHalere(x)
  {
  }

  // Zaokrouhlení zachovává pořadí.
  lemma ZaokrouhleniJeNeklesajici(a: real, b: real)
    requires a <= b
    ensures ZaokrouhliNaHalere(a) <= ZaokrouhliNaHalere(b)
  {
  }

  // „Zastropit nulou a pak zaokrouhlit“ dá totéž jako „zaokrouhlit
  // a pak zastropit nulou“.
  lemma ZaokrouhleniZastropeneho(w: real)
    ensures ZaokrouhliNaHalere(BS.Max(0.0, w))
         == (if ZaokrouhliNaHalere(w) < 0 then 0 else ZaokrouhliNaHalere(w))
  {
  }

  // Vzorec pro B ve formální specifikaci je přesně krok VzorecBrutto.
  // (Předpoklad 1 <= ä(x, m) plyne z RS.DuchodJeAsponJedna; je tu jen proto,
  // aby šel závěr vůbec zapsat.)
  lemma BruttoJeVzorec(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                       alfa: real, beta: real, gama: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires beta < 1.0
    requires 1.0 <= RS.Duchod(q, v, x, m)
    ensures BS.BruttoPojistne(q, v, x, n, m, castka, alfa, beta, gama)
         == VzorecBrutto(castka, JP.Hodnota(q, v, x, n), alfa, beta, gama,
                         RS.Duchod(q, v, x, n), RS.Duchod(q, v, x, m))
  {
    reveal VzorecBrutto();
  }

  // Netto pojistné pro dobu placení m je přesně krok VzorecNetto.
  lemma NettoJeVzorec(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires 1.0 <= RS.Duchod(q, v, x, m)
    ensures BS.NettoPojistneProDobuPlaceni(q, v, x, n, m, castka)
         == VzorecNetto(castka, JP.Hodnota(q, v, x, n), RS.Duchod(q, v, x, m))
  {
    reveal VzorecNetto();
  }

  // Roční netto pojistné ze specifikace 02 je tentýž krok s m = n.
  lemma RocniPojistneJeVzorec(q: seq<real>, v: real, x: nat, n: nat, castka: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= n
    requires x + n <= |q|
    requires 1.0 <= RS.Duchod(q, v, x, n)
    ensures RS.RocniPojistne(q, v, x, n, castka)
         == VzorecNetto(castka, JP.Hodnota(q, v, x, n), RS.Duchod(q, v, x, n))
  {
    reveal VzorecNetto();
  }

  // Vzorec pro W_t ve formální specifikaci je přesně krok VzorecRezervy.
  lemma RezervaJeVzorec(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                        alfa: real, beta: real, gama: real, t: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires beta < 1.0
    requires t <= n
    ensures BS.RezervaPredZastropenim(q, v, x, n, m, castka, alfa, beta, gama, t)
         == VzorecRezervy(castka, JP.Hodnota(q, v, x + t, n - t), beta, gama,
                          RS.Duchod(q, v, x + t, n - t),
                          BS.BruttoPojistne(q, v, x, n, m, castka, alfa, beta, gama),
                          RS.Duchod(q, v, x + t, BS.ZbyvajiciDobaPlaceni(m, t)))
  {
    reveal VzorecRezervy();
  }

  // Brutto pojistné není nižší než netto pojistné pro tutéž dobu placení
  // a netto pojistné není záporné.
  lemma BruttoNeniNizsiNezNetto(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                                alfa: real, beta: real, gama: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v <= 1.0
    requires 1 <= m <= n
    requires x + n <= |q|
    requires 0.0 <= castka
    requires 0.0 <= alfa
    requires 0.0 <= beta < 1.0
    requires 0.0 <= gama
    ensures 0.0 <= BS.NettoPojistneProDobuPlaceni(q, v, x, n, m, castka)
    ensures BS.NettoPojistneProDobuPlaceni(q, v, x, n, m, castka)
         <= BS.BruttoPojistne(q, v, x, n, m, castka, alfa, beta, gama)
  {
    HodnotaVMezich(q, v, x, n);
    RS.DuchodJeAsponJedna(q, v, x, n);
    RS.DuchodJeAsponJedna(q, v, x, m);
    BruttoJeVzorec(q, v, x, n, m, castka, alfa, beta, gama);
    NettoJeVzorec(q, v, x, n, m, castka);
    AlgebraBruttoNeniNizsiNezNetto(castka, JP.Hodnota(q, v, x, n), alfa, beta, gama,
                                   RS.Duchod(q, v, x, n), RS.Duchod(q, v, x, m));
  }

  // Při nulových nákladech a době placení rovné pojistné době se brutto
  // pojistné rovná ročnímu netto pojistnému ze specifikace 02.
  lemma BruttoBezNakladuJeNetto(q: seq<real>, v: real, x: nat, n: nat, castka: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= n
    requires x + n <= |q|
    ensures BS.BruttoPojistne(q, v, x, n, n, castka, 0.0, 0.0, 0.0)
         == RS.RocniPojistne(q, v, x, n, castka)
  {
    RS.DuchodJeAsponJedna(q, v, x, n);
    BruttoJeVzorec(q, v, x, n, n, castka, 0.0, 0.0, 0.0);
    RocniPojistneJeVzorec(q, v, x, n, castka);
    AlgebraBruttoBezNakladu(castka, JP.Hodnota(q, v, x, n), RS.Duchod(q, v, x, n),
                            RS.Duchod(q, v, x, n));
  }

  // Při nulových nákladech a době placení rovné pojistné době je rezerva
  // před zastropením rovna netto rezervě ze specifikace 02.
  lemma ZillmerBezNakladuJeNettoRezerva(q: seq<real>, v: real, x: nat, n: nat, castka: real, t: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= n
    requires x + n <= |q|
    requires t <= n
    ensures BS.RezervaPredZastropenim(q, v, x, n, n, castka, 0.0, 0.0, 0.0, t)
         == RS.RezervaVRoce(q, v, x, n, castka, t)
  {
    BruttoBezNakladuJeNetto(q, v, x, n, castka);
    RezervaJeVzorec(q, v, x, n, n, castka, 0.0, 0.0, 0.0, t);
    assert BS.ZbyvajiciDobaPlaceni(n, t) == n - t;
    AlgebraRezervyBezNakladu(castka, JP.Hodnota(q, v, x + t, n - t), RS.Duchod(q, v, x + t, n - t),
                             RS.RocniPojistne(q, v, x, n, castka), RS.Duchod(q, v, x + t, n - t));
  }

  // W_0 = −α·S (rezerva před zastropením na počátku jsou neumořené
  // počáteční náklady).
  lemma ZillmerNaPocatku(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                         alfa: real, beta: real, gama: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires beta < 1.0
    ensures BS.RezervaPredZastropenim(q, v, x, n, m, castka, alfa, beta, gama, 0)
         == 0.0 - alfa * castka
  {
    RS.DuchodJeAsponJedna(q, v, x, m);
    BruttoJeVzorec(q, v, x, n, m, castka, alfa, beta, gama);
    RezervaJeVzorec(q, v, x, n, m, castka, alfa, beta, gama, 0);
    assert BS.ZbyvajiciDobaPlaceni(m, 0) == m;
    AlgebraZillmerNaPocatku(castka, JP.Hodnota(q, v, x, n), alfa, beta, gama,
                            RS.Duchod(q, v, x, n), RS.Duchod(q, v, x, m));
  }

  // W_n = S (na konci pojistné doby je rezerva před zastropením rovna
  // pojistné částce).
  lemma ZillmerNaKonci(q: seq<real>, v: real, x: nat, n: nat, m: nat, castka: real,
                       alfa: real, beta: real, gama: real)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires 1 <= m <= n
    requires x + n <= |q|
    requires beta < 1.0
    ensures BS.RezervaPredZastropenim(q, v, x, n, m, castka, alfa, beta, gama, n) == castka
  {
    RezervaJeVzorec(q, v, x, n, m, castka, alfa, beta, gama, n);
    HodnotaNaKonci(q, v, x + n);
    assert BS.ZbyvajiciDobaPlaceni(m, n) == 0;
    assert RS.Duchod(q, v, x + n, 0) == 0.0;
    AlgebraZillmerNaKonci(castka, beta, gama,
                          BS.BruttoPojistne(q, v, x, n, m, castka, alfa, beta, gama));
  }

  // -------------------------------------------------------------------
  // Redukce pojistné částky (specifikace 06)
  // -------------------------------------------------------------------

  // Zaokrouhlení na celé koruny dolů dá násobek 100 haléřů, který není
  // vyšší než původní číslo a je od něj vzdálen méně než o korunu.
  lemma NaCeleKorunyDoluVlastnosti(r: real)
    ensures RC.NaCeleKorunyDolu(r) % 100 == 0
    ensures RC.NaCeleKorunyDolu(r) as real <= r
    ensures r < (RC.NaCeleKorunyDolu(r) + 100) as real
  {
    var k := (r / 100.0).Floor;
    assert k as real <= r / 100.0 < k as real + 1.0;
    assert RC.NaCeleKorunyDolu(r) == k * 100;
  }

  // S minimem (celé koruny) je jedno, jestli se porovnává číslo před
  // zaokrouhlením, nebo zaokrouhlené na celé koruny dolů.
  lemma NaCeleKorunyDoluAMinimum(r: real)
    ensures r < RC.MinimalniCastkaHalere as real
       <==> RC.NaCeleKorunyDolu(r) < RC.MinimalniCastkaHalere
  {
    var k := (r / 100.0).Floor;
    assert k as real <= r / 100.0 < k as real + 1.0;
    assert RC.NaCeleKorunyDolu(r) == k * 100;
    assert RC.MinimalniCastkaHalere == 10000 * 100;
  }

  // Redukovaná částka před zaokrouhlením nepřevýší původní pojistnou
  // částku; je-li pojistná částka kladná, je ostře nižší.
  lemma RedukceNeprevysiCastku(q: seq<real>, v: real, x: nat, n: nat, castka: real, t: nat)
    requires PlatnaTabulka(q)
    requires 0.0 < v <= 1.0
    requires 1 <= n
    requires x + n <= |q|
    requires t < n
    requires 0.0 <= castka
    ensures RC.RedukovanaCastka(q, v, x, n, castka, t) <= castka
    ensures 0.0 < castka ==> RC.RedukovanaCastka(q, v, x, n, castka, t) < castka
  {
    RC.HodnotaJeKladna(q, v, x, n);
    RS.DuchodJeAsponJedna(q, v, x, n);
    RC.HodnotaJeKladna(q, v, x + t, n - t);
    RS.DuchodJeAsponJedna(q, v, x + t, n - t);
    RocniPojistneJeVzorec(q, v, x, n, castka);
    assert RC.RedukovanaCastka(q, v, x, n, castka, t)
        == (castka * JP.Hodnota(q, v, x + t, n - t)
              - RS.RocniPojistne(q, v, x, n, castka) * RS.Duchod(q, v, x + t, n - t))
           / JP.Hodnota(q, v, x + t, n - t);
    AlgebraRedukceNeprevysiCastku(castka, JP.Hodnota(q, v, x, n), RS.Duchod(q, v, x, n),
                                  JP.Hodnota(q, v, x + t, n - t), RS.Duchod(q, v, x + t, n - t));
  }

  // Redukovaná částka zaokrouhlená na celé koruny dolů se z rezervy dá
  // zaplatit, částka o korunu (100 haléřů) vyšší už ne:
  //   c · A(x+t, n−t) <= V_t < (c + 100) · A(x+t, n−t).
  lemma ZaokrouhlenaRedukceARezerva(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat,
                                    castkaHalere: int, rok: nat)
    requires RC.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere, rok)
    ensures RC.RezervaStaciNa(qNa100000, urokBp, vek, doba, castkaHalere, rok,
              RC.NaCeleKorunyDolu(RC.RedukovanaCastkaPresne(qNa100000, urokBp, vek, doba, castkaHalere, rok)))
    ensures !RC.RezervaStaciNa(qNa100000, urokBp, vek, doba, castkaHalere, rok,
              RC.NaCeleKorunyDolu(RC.RedukovanaCastkaPresne(qNa100000, urokBp, vek, doba, castkaHalere, rok)) + 100)
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    RC.HodnotaJeKladna(Tabulka(qNa100000), Diskont(urokBp), vek + rok, doba - rok);
    var a := RC.HodnotaPoRedukci(qNa100000, urokBp, vek, doba, castkaHalere, rok);
    var w := RC.RezervaPresne(qNa100000, urokBp, vek, doba, castkaHalere, rok);
    var r := RC.RedukovanaCastkaPresne(qNa100000, urokBp, vek, doba, castkaHalere, rok);
    assert 0.0 < a;
    assert r == w / a;
    var c := RC.NaCeleKorunyDolu(r);
    NaCeleKorunyDoluVlastnosti(r);
    AlgebraRezervaStaci(c as real, r, w, a);
    AlgebraRezervaNestaci((c + 100) as real, r, w, a);
    assert c as real * a <= w;
    assert w < (c + 100) as real * a;
  }

  // -------------------------------------------------------------------
  // Měsíční jistý důchod (specifikace 07)
  // -------------------------------------------------------------------

  lemma {:induction false} MocninaJednicky(k: nat)
    ensures Mocnina(1.0, k) == 1.0
  {
    if k > 0 {
      MocninaJednicky(k - 1);
    }
  }

  lemma {:induction false} MocninaKladnehoCisla(b: real, k: nat)
    requires 0.0 < b
    ensures 0.0 < Mocnina(b, k)
  {
    if k > 0 {
      MocninaKladnehoCisla(b, k - 1);
      BS.KladnySoucin(b, Mocnina(b, k - 1));
    }
  }

  // Mocnina nezáporného čísla se nezmenší, když se nezmenší základ.
  lemma {:induction false} MocninaRoste(a: real, b: real, k: nat)
    requires 0.0 <= a <= b
    ensures 0.0 <= Mocnina(a, k) <= Mocnina(b, k)
  {
    if k > 0 {
      MocninaRoste(a, b, k - 1);
      assert Mocnina(a, k) == a * Mocnina(a, k - 1);
      assert Mocnina(b, k) == b * Mocnina(b, k - 1);
      NezapornySoucin(a, Mocnina(a, k - 1));
      SoucinRoste(a, b, Mocnina(a, k - 1), Mocnina(b, k - 1));
    }
  }

  // Totéž ostře: větší základ dá větší mocninu (exponent aspoň 1).
  lemma {:induction false} MocninaRosteOstre(a: real, b: real, k: nat)
    requires 0.0 <= a < b
    requires 1 <= k
    ensures Mocnina(a, k) < Mocnina(b, k)
  {
    MocninaRoste(a, b, k - 1);
    MocninaKladnehoCisla(b, k - 1);
    assert Mocnina(a, k) == a * Mocnina(a, k - 1);
    assert Mocnina(b, k) == b * Mocnina(b, k - 1);
    SoucinRosteOstre(a, b, Mocnina(a, k - 1), Mocnina(b, k - 1));
  }

  // v^(a+b) = v^a · v^b
  lemma {:induction false} MocninaSouctu(v: real, a: nat, b: nat)
    ensures Mocnina(v, a + b) == Mocnina(v, a) * Mocnina(v, b)
  {
    if a == 0 {
      assert Mocnina(v, 0) == 1.0;
    } else {
      MocninaSouctu(v, a - 1, b);
      assert Mocnina(v, a + b) == v * Mocnina(v, a - 1 + b);
      assert Mocnina(v, a) == v * Mocnina(v, a - 1);
      AlgebraMocninySouctu(v, Mocnina(v, a - 1), Mocnina(v, b),
                           Mocnina(v, a - 1 + b), Mocnina(v, a), Mocnina(v, a + b));
    }
  }

  // w^(12·n) = (w^12)^n: dvanáct měsíčních kroků je jeden roční.
  lemma {:induction false} MocninaDvanactinasobku(w: real, n: nat)
    ensures Mocnina(w, 12 * n) == Mocnina(Mocnina(w, 12), n)
  {
    if n == 0 {
      assert Mocnina(w, 0) == 1.0;
      assert Mocnina(Mocnina(w, 12), 0) == 1.0;
    } else {
      MocninaDvanactinasobku(w, n - 1);
      assert 12 * n == 12 + 12 * (n - 1);
      MocninaSouctu(w, 12, 12 * (n - 1));
      assert Mocnina(Mocnina(w, 12), n) == Mocnina(w, 12) * Mocnina(Mocnina(w, 12), n - 1);
    }
  }

  // Porovnání s dvanáctou odmocninou bez jejího výpočtu:
  //   w >= r  právě tehdy, když  r <= 0  nebo  r^12 <= v.
  lemma PorovnaniSMesicnimDiskontem(w: real, v: real, r: real)
    requires MD.JeMesicniDiskont(w, v)
    ensures w >= r <==> (r <= 0.0 || Mocnina(r, 12) <= v)
  {
    if r > 0.0 {
      if w >= r {
        MocninaRoste(r, w, 12);
      } else {
        MocninaRosteOstre(w, r, 12);
      }
    }
  }

  // Dvanáctá odmocnina je nejvýš jedna: dvě čísla, která obě splňují
  // definici měsíčního diskontního faktoru, jsou stejná.
  lemma MesicniDiskontJeJediny(w1: real, w2: real, v: real)
    requires MD.JeMesicniDiskont(w1, v)
    requires MD.JeMesicniDiskont(w2, v)
    ensures w1 == w2
  {
    if w1 < w2 {
      MocninaRosteOstre(w1, w2, 12);
    } else if w2 < w1 {
      MocninaRosteOstre(w2, w1, 12);
    }
  }

  // Při kladném úroku (v < 1) je i měsíční faktor menší než 1.
  lemma MesicniDiskontJeMensiNezJedna(w: real, v: real)
    requires MD.JeMesicniDiskont(w, v)
    requires v < 1.0
    ensures w < 1.0
  {
    if w >= 1.0 {
      MocninaJednicky(12);
      MocninaRoste(1.0, w, 12);
    }
  }

  // Měsíční faktor není nikdy větší než 1 (v <= 1).
  lemma MesicniDiskontJeNejvysJedna(w: real, v: real)
    requires MD.JeMesicniDiskont(w, v)
    requires v <= 1.0
    ensures w <= 1.0
  {
    if w > 1.0 {
      MocninaJednicky(12);
      MocninaRosteOstre(1.0, w, 12);
    }
  }

  // Při úroku 0 % (v = 1) je měsíční faktor přesně 1.
  lemma MesicniDiskontBezUroku(w: real)
    requires MD.JeMesicniDiskont(w, 1.0)
    ensures w == 1.0
  {
    MocninaJednicky(12);
    MesicniDiskontJeJediny(w, 1.0, 1.0);
  }

  // 1 + 1 + … + 1 (k členů) = k
  lemma {:induction false} SoucetMocninJednicky(k: nat)
    ensures MD.SoucetMocnin(1.0, k) == k as real
  {
    if k > 0 {
      SoucetMocninJednicky(k - 1);
      MocninaJednicky(k - 1);
    }
  }

  // Pro w mezi 0 a 1 je součet k mocnin mezi 0 a k.
  lemma {:induction false} SoucetMocninVMezich(w: real, k: nat)
    requires 0.0 <= w <= 1.0
    ensures 0.0 <= MD.SoucetMocnin(w, k) <= k as real
  {
    if k > 0 {
      SoucetMocninVMezich(w, k - 1);
      MocninaJednicky(k - 1);
      MocninaRoste(w, 1.0, k - 1);
    }
  }

  // Součet geometrické řady:  (1 + w + … + w^(k−1)) · (1 − w) = 1 − w^k
  lemma {:induction false} GeometrickaRada(w: real, k: nat)
    ensures SoucetKratDoplnek(MD.SoucetMocnin(w, k), w) == 1.0 - Mocnina(w, k)
  {
    if k == 0 {
      AlgebraPrazdneRady(w);
    } else {
      GeometrickaRada(w, k - 1);
      assert MD.SoucetMocnin(w, k) == MD.SoucetMocnin(w, k - 1) + Mocnina(w, k - 1);
      assert Mocnina(w, k) == w * Mocnina(w, k - 1);
      AlgebraGeometrickeRady(w, MD.SoucetMocnin(w, k - 1), Mocnina(w, k - 1),
                             MD.SoucetMocnin(w, k), Mocnina(w, k));
    }
  }

  lemma {:induction false} SoucinCelychCisel(a: nat, b: int)
    ensures (a * b) as real == a as real * b as real
  {
    if a > 0 {
      SoucinCelychCisel(a - 1, b);
      assert a * b == (a - 1) * b + b;
      assert a as real * b as real == (a - 1) as real * b as real + b as real;
    }
  }

  // Přesná (nezaokrouhlená) současná hodnota není záporná a není vyšší
  // než součet všech splátek 12 · n · M.
  lemma HodnotaDuchoduVMezich(splatka: int, doba: nat, v: real, w: real)
    requires 0 <= splatka
    requires MD.JeMesicniDiskont(w, v)
    requires v <= 1.0
    ensures 0.0 <= MD.SoucasnaHodnota(splatka, doba, w) <= (12 * doba * splatka) as real
  {
    MesicniDiskontJeNejvysJedna(w, v);
    SoucetMocninVMezich(w, 12 * doba);
    var s := MD.SoucetMocnin(w, 12 * doba);
    NezapornySoucin(splatka as real, s);
    SoucinRoste(splatka as real, splatka as real, s, (12 * doba) as real);
    SoucinCelychCisel(12 * doba, splatka);
    assert (12 * doba) as real * splatka as real == splatka as real * (12 * doba) as real;
  }

  // Při úroku 0 % je zaokrouhlená současná hodnota přesně 12 · n · M.
  lemma DuchodBezUroku(splatka: int, doba: nat, w: real)
    requires MD.JeMesicniDiskont(w, 1.0)
    ensures MD.SoucasnaHodnota(splatka, doba, w) == (12 * doba * splatka) as real
    ensures MD.Halere(splatka, doba, w) == 12 * doba * splatka
  {
    MesicniDiskontBezUroku(w);
    SoucetMocninJednicky(12 * doba);
    SoucinCelychCisel(12 * doba, splatka);
    assert (12 * doba) as real * splatka as real == splatka as real * (12 * doba) as real;
    ZaokrouhleniCelehoCisla(12 * doba * splatka);
  }

  // Uzavřený tvar bez dělení:  PV · (1 − w) = M · (1 − v^n)
  lemma HodnotaDuchoduKratJednaMinusW(splatka: int, doba: nat, v: real, w: real)
    requires MD.JeMesicniDiskont(w, v)
    ensures SoucetKratDoplnek(MD.SoucasnaHodnota(splatka, doba, w), w)
         == CitatelDuchodu(splatka as real, Mocnina(v, doba))
  {
    var s := MD.SoucetMocnin(w, 12 * doba);
    GeometrickaRada(w, 12 * doba);
    MocninaDvanactinasobku(w, doba);
    assert Mocnina(w, 12) == v;
    assert Mocnina(w, 12 * doba) == Mocnina(v, doba);
    assert SoucetKratDoplnek(s, w) == 1.0 - Mocnina(v, doba);
    AlgebraHodnotyDuchodu(splatka as real, s, w, Mocnina(v, doba),
                          MD.SoucasnaHodnota(splatka, doba, w));
  }

  // Rozhodnutí JeAspon (počítané jen ve zlomcích) říká přesně to, zda je
  // přesná současná hodnota s měsíčním faktorem w aspoň c.
  lemma RozhodnutiOHodnote(splatka: int, doba: nat, v: real, w: real, d: real, c: real)
    requires MD.JeMesicniDiskont(w, v)
    requires v < 1.0
    requires d == CitatelDuchodu(splatka as real, Mocnina(v, doba))
    requires 0.0 < c
    ensures JeAspon(d, v, c) <==> MD.SoucasnaHodnota(splatka, doba, w) >= c
  {
    MesicniDiskontJeMensiNezJedna(w, v);
    HodnotaDuchoduKratJednaMinusW(splatka, doba, v, w);
    AlgebraPrahu(MD.SoucasnaHodnota(splatka, doba, w), w, c, d);
    PorovnaniSMesicnimDiskontem(w, v, Prah(c, d));
  }

  // Výsledek hledání půlením: když přesná hodnota dosáhne hranice pro t
  // haléřů a nedosáhne hranice pro t + 1 haléřů, zaokrouhlí se na t.
  lemma VysledekPuleni(splatka: int, doba: nat, v: real, w: real, d: real, t: int)
    requires 0 <= splatka
    requires MD.JeMesicniDiskont(w, v)
    requires v < 1.0
    requires d == CitatelDuchodu(splatka as real, Mocnina(v, doba))
    requires 0 <= t <= 12 * doba * splatka
    requires t == 0 || JeAspon(d, v, Hranice(t))
    requires t == 12 * doba * splatka || !JeAspon(d, v, Hranice(t + 1))
    ensures MD.Halere(splatka, doba, w) == t
  {
    var pv := MD.SoucasnaHodnota(splatka, doba, w);
    HodnotaDuchoduVMezich(splatka, doba, v, w);
    if t > 0 {
      RozhodnutiOHodnote(splatka, doba, v, w, d, Hranice(t));
    }
    if t < 12 * doba * splatka {
      RozhodnutiOHodnote(splatka, doba, v, w, d, Hranice(t + 1));
    }
    assert t as real - 0.5 <= pv < t as real + 0.5;
  }

  // -------------------------------------------------------------------
  // Jednorázové pojistné přes komutační čísla (specifikace 08)
  // -------------------------------------------------------------------
  //
  // Jádro důkazu, že se výsledek od specifikace 01 liší jen málo:
  //  1. Nezaokrouhlená komutační čísla dávají přesně hodnotu ze
  //     specifikace 01:  c_x + … + c_{x+n−1} + d_{x+n} = d_x · A_{x:n}
  //     (tvrzení PresnaKomutacniCisla).
  //  2. Každé zaokrouhlení na 6 míst změní číslo nejvýš o půl miliontiny
  //     (ZaokrouhleniNaSestMistJeBlizko), čitatel se tedy změní nejvýš
  //     o (n + 1) půlmiliontin a jmenovatel o jednu.
  //  3. Když je zaokrouhlený jmenovatel aspoň 1, změní se podíl nejvýš
  //     o (n + 2) půlmiliontin (KomutacniHodnotaJeBlizko).
  //  4. Vynásobení částkou S a zaokrouhlení na haléře přidá nejvýš haléř
  //     (NasobekJeVPovoleneOdchylce).

  // Nezaokrouhlené komutační číslo:   d_k = l_k · v^k
  // (Formální specifikace ho zaokrouhluje: KS.CisloD je zaokrouhlené d_k.)
  ghost function PresneD(q: seq<real>, v: real, k: nat): real
    requires k <= |q|
  {
    KS.PocetZijicich(q, k) * Mocnina(v, k)
  }

  // Nezaokrouhlené komutační číslo:   c_k = l_k · q_k · v^(k+1)
  ghost function PresneC(q: seq<real>, v: real, k: nat): real
    requires k < |q|
  {
    KS.PocetZijicich(q, k) * q[k] * Mocnina(v, k + 1)
  }

  // Součet nezaokrouhlených čísel:   c_x + c_{x+1} + … + c_{x+n−1}
  ghost function SoucetPresnychC(q: seq<real>, v: real, x: nat, n: nat): real
    requires x + n <= |q|
  {
    if n == 0 then 0.0
    else SoucetPresnychC(q, v, x, n - 1) + PresneC(q, v, x + n - 1)
  }

  // --- Formální specifikace zapsaná kroky výpočtu z modulu Algebra ---

  // Kroky DalsiPocetZijicich a DalsiMocnina dávají l_{k+1} a v^(k+1),
  // kroky SoucinKomutacnihoD a SoucinKomutacnihoC dávají nezaokrouhlená
  // komutační čísla d_k a c_k a komutační čísla z formální specifikace
  // jsou jejich zaokrouhlení.
  lemma KomutacniCislaJsouKroky(q: seq<real>, v: real, k: nat)
    requires k <= |q|
    ensures Mocnina(v, k + 1) == DalsiMocnina(v, Mocnina(v, k))
    ensures SoucinKomutacnihoD(KS.PocetZijicich(q, k), Mocnina(v, k)) == PresneD(q, v, k)
    ensures KS.CisloD(q, v, k) == KS.ZaokrouhliNaSestMist(PresneD(q, v, k))
    ensures k < |q| ==>
              KS.PocetZijicich(q, k + 1) == DalsiPocetZijicich(KS.PocetZijicich(q, k), q[k])
    ensures k < |q| ==>
              SoucinKomutacnihoC(KS.PocetZijicich(q, k), q[k], Mocnina(v, k + 1)) == PresneC(q, v, k)
    ensures k < |q| ==> KS.CisloC(q, v, k) == KS.ZaokrouhliNaSestMist(PresneC(q, v, k))
  {
    reveal DalsiPocetZijicich();
    reveal DalsiMocnina();
    reveal SoucinKomutacnihoD();
    reveal SoucinKomutacnihoC();
  }

  // Hodnota pojištění z formální specifikace je krok Podil.
  lemma KomutacniHodnotaJePodil(q: seq<real>, v: real, x: nat, n: nat)
    requires x + n <= |q|
    requires KS.CisloD(q, v, x) != 0.0
    ensures KS.Hodnota(q, v, x, n)
         == Podil(KS.SoucetC(q, v, x, n) + KS.CisloD(q, v, x + n), KS.CisloD(q, v, x))
  {
    reveal Podil();
  }

  // Výsledek z formální specifikace, když jde dělit, je zaokrouhlený
  // krok Nasobek.
  lemma KomutacniPojistneJeNasobek(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int)
    requires KS.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    requires KS.Delitel(qNa100000, urokBp, vek) != 0.0
    ensures KS.KomutacniPojistne(qNa100000, urokBp, vek, doba, castkaHalere)
         == KS.Pojistne(ZaokrouhliNaHalere(
              Nasobek(castkaHalere as real, KS.Hodnota(Tabulka(qNa100000), Diskont(urokBp), vek, doba))))
  {
    reveal Nasobek();
  }

  // Jednorázové pojistné podle specifikace 01 je zaokrouhlený krok Nasobek.
  lemma JednorazovePojistneJeNasobek(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int)
    requires JP.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    ensures JP.Halere(qNa100000, urokBp, vek, doba, castkaHalere)
         == ZaokrouhliNaHalere(
              Nasobek(castkaHalere as real, JP.Hodnota(Tabulka(qNa100000), Diskont(urokBp), vek, doba)))
  {
    reveal Nasobek();
  }

  // --- Zaokrouhlení na 6 desetinných míst ---

  // Zaokrouhlení na 6 desetinných míst změní číslo nejvýš o půl miliontiny.
  lemma ZaokrouhleniNaSestMistJeBlizko(y: real)
    ensures y - PulMiliontiny < KS.ZaokrouhliNaSestMist(y) <= y + PulMiliontiny
  {
    var z := y * 1000000.0 + 0.5;
    var c := z.Floor;
    assert c as real <= z < c as real + 1.0;
    assert KS.ZaokrouhliNaSestMist(y) == c as real / 1000000.0;
  }

  // Zaokrouhlení nezáporného čísla na 6 desetinných míst není záporné.
  lemma ZaokrouhleniNaSestMistNezaporneho(y: real)
    requires 0.0 <= y
    ensures 0.0 <= KS.ZaokrouhliNaSestMist(y)
  {
    var z := y * 1000000.0 + 0.5;
    var c := z.Floor;
    assert 0 <= c;
    assert KS.ZaokrouhliNaSestMist(y) == c as real / 1000000.0;
  }

  // --- Nic není záporné ---

  // Počet žijících není záporný.
  lemma {:induction false} PocetZijicichJeNezaporny(q: seq<real>, k: nat)
    requires PlatnaTabulka(q)
    requires k <= |q|
    ensures 0.0 <= KS.PocetZijicich(q, k)
  {
    if k > 0 {
      PocetZijicichJeNezaporny(q, k - 1);
      NezapornySoucin(KS.PocetZijicich(q, k - 1), 1.0 - q[k - 1]);
    }
  }

  // Zaokrouhlené D_k není záporné.
  lemma CisloDJeNezaporne(q: seq<real>, v: real, k: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires k <= |q|
    ensures 0.0 <= KS.CisloD(q, v, k)
  {
    PocetZijicichJeNezaporny(q, k);
    MocninaJeNezaporna(v, k);
    NezapornySoucin(KS.PocetZijicich(q, k), Mocnina(v, k));
    ZaokrouhleniNaSestMistNezaporneho(PresneD(q, v, k));
  }

  // Zaokrouhlené C_k není záporné.
  lemma CisloCJeNezaporne(q: seq<real>, v: real, k: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires k < |q|
    ensures 0.0 <= KS.CisloC(q, v, k)
  {
    PocetZijicichJeNezaporny(q, k);
    MocninaJeNezaporna(v, k + 1);
    NezapornySoucin(KS.PocetZijicich(q, k), q[k]);
    NezapornySoucin(KS.PocetZijicich(q, k) * q[k], Mocnina(v, k + 1));
    ZaokrouhleniNaSestMistNezaporneho(PresneC(q, v, k));
  }

  // Součet zaokrouhlených C_k není záporný.
  lemma {:induction false} SoucetCJeNezaporny(q: seq<real>, v: real, x: nat, n: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires x + n <= |q|
    ensures 0.0 <= KS.SoucetC(q, v, x, n)
  {
    if n > 0 {
      SoucetCJeNezaporny(q, v, x, n - 1);
      CisloCJeNezaporne(q, v, x + n - 1);
    }
  }

  // Hodnota pojištění z komutačních čísel není záporná
  // (pokud jde dělit, tedy zaokrouhlené D_x není nula).
  lemma KomutacniHodnotaNeniZaporna(q: seq<real>, v: real, x: nat, n: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v
    requires x + n <= |q|
    requires KS.CisloD(q, v, x) != 0.0
    ensures 0.0 <= KS.Hodnota(q, v, x, n)
  {
    SoucetCJeNezaporny(q, v, x, n);
    CisloDJeNezaporne(q, v, x + n);
    CisloDJeNezaporne(q, v, x);
    KomutacniHodnotaJePodil(q, v, x, n);
    AlgebraPodilNeniZaporny(KS.SoucetC(q, v, x, n) + KS.CisloD(q, v, x + n), KS.CisloD(q, v, x));
  }

  // --- Bez zaokrouhlení vychází přesně specifikace 01 ---

  // l_{x+k} = l_x · k_p_x
  lemma {:induction false} PocetZijicichADoziti(q: seq<real>, x: nat, k: nat)
    requires x + k <= |q|
    ensures KS.PocetZijicich(q, x + k) == KS.PocetZijicich(q, x) * Doziti(q, x, k)
  {
    if k == 0 {
      assert Doziti(q, x, 0) == 1.0;
    } else {
      PocetZijicichADoziti(q, x, k - 1);
      var p := 1.0 - q[x + k - 1];
      assert KS.PocetZijicich(q, x + k) == KS.PocetZijicich(q, x + k - 1) * p;
      assert Doziti(q, x, k) == Doziti(q, x, k - 1) * p;
      AlgebraDoziti(KS.PocetZijicich(q, x), Doziti(q, x, k - 1), p,
                    KS.PocetZijicich(q, x + k - 1), Doziti(q, x, k));
    }
  }

  // d_{x+n} = d_x · (plnění při dožití ze specifikace 01)
  lemma PresneDADoziti(q: seq<real>, v: real, x: nat, n: nat)
    requires x + n <= |q|
    ensures PresneD(q, v, x + n) == Nasobek(PresneD(q, v, x), JP.PlneniPriDoziti(q, v, x, n))
  {
    PocetZijicichADoziti(q, x, n);
    MocninaSouctu(v, x, n);
    AlgebraKomutacnihoD(KS.PocetZijicich(q, x), Doziti(q, x, n), Mocnina(v, x), Mocnina(v, n),
                        KS.PocetZijicich(q, x + n), Mocnina(v, x + n),
                        PresneD(q, v, x), JP.PlneniPriDoziti(q, v, x, n), PresneD(q, v, x + n));
  }

  // c_{x+k−1} = d_x · (plnění při smrti v k-tém roce ze specifikace 01)
  lemma PresneCAPlneniPriSmrti(q: seq<real>, v: real, x: nat, k: nat)
    requires 1 <= k
    requires x + k <= |q|
    ensures PresneC(q, v, x + k - 1) == Nasobek(PresneD(q, v, x), JP.PlneniPriSmrti(q, v, x, k))
  {
    PocetZijicichADoziti(q, x, k - 1);
    MocninaSouctu(v, x, k);
    assert PresneC(q, v, x + k - 1)
        == KS.PocetZijicich(q, x + k - 1) * q[x + k - 1] * Mocnina(v, x + k);
    AlgebraKomutacnihoC(KS.PocetZijicich(q, x), Doziti(q, x, k - 1), q[x + k - 1],
                        Mocnina(v, x), Mocnina(v, k),
                        KS.PocetZijicich(q, x + k - 1), Mocnina(v, x + k),
                        PresneD(q, v, x), JP.PlneniPriSmrti(q, v, x, k), PresneC(q, v, x + k - 1));
  }

  // c_x + … + c_{x+n−1} = d_x · (součet plnění při smrti ze specifikace 01)
  lemma {:induction false} SoucetPresnychCAPlneniPriSmrti(q: seq<real>, v: real, x: nat, n: nat)
    requires x + n <= |q|
    ensures SoucetPresnychC(q, v, x, n)
         == Nasobek(PresneD(q, v, x), JP.SoucetPlneniPriSmrti(q, v, x, n))
  {
    if n == 0 {
      AlgebraNasobekNuly(PresneD(q, v, x));
    } else {
      SoucetPresnychCAPlneniPriSmrti(q, v, x, n - 1);
      PresneCAPlneniPriSmrti(q, v, x, n);
      AlgebraNasobekSouctu(PresneD(q, v, x), JP.SoucetPlneniPriSmrti(q, v, x, n - 1),
                           JP.PlneniPriSmrti(q, v, x, n), JP.SoucetPlneniPriSmrti(q, v, x, n));
    }
  }

  // Bez zaokrouhlení dávají komutační čísla přesně hodnotu ze specifikace 01:
  //   c_x + … + c_{x+n−1} + d_{x+n} = d_x · A_{x:n}
  lemma PresnaKomutacniCisla(q: seq<real>, v: real, x: nat, n: nat)
    requires x + n <= |q|
    ensures SoucetPresnychC(q, v, x, n) + PresneD(q, v, x + n)
         == Nasobek(PresneD(q, v, x), JP.Hodnota(q, v, x, n))
  {
    SoucetPresnychCAPlneniPriSmrti(q, v, x, n);
    PresneDADoziti(q, v, x, n);
    AlgebraNasobekSouctu(PresneD(q, v, x), JP.SoucetPlneniPriSmrti(q, v, x, n),
                         JP.PlneniPriDoziti(q, v, x, n), JP.Hodnota(q, v, x, n));
  }

  // --- Zaokrouhlení změní výsledek jen málo ---

  // Součet n zaokrouhlených čísel C_k se od součtu nezaokrouhlených liší
  // nejvýš o n půlmiliontin.
  lemma {:induction false} SoucetCJeBlizko(q: seq<real>, v: real, x: nat, n: nat)
    requires x + n <= |q|
    ensures -(n as real * PulMiliontiny)
         <= KS.SoucetC(q, v, x, n) - SoucetPresnychC(q, v, x, n)
         <= n as real * PulMiliontiny
  {
    if n > 0 {
      SoucetCJeBlizko(q, v, x, n - 1);
      ZaokrouhleniNaSestMistJeBlizko(PresneC(q, v, x + n - 1));
      assert KS.CisloC(q, v, x + n - 1) == KS.ZaokrouhliNaSestMist(PresneC(q, v, x + n - 1));
    }
  }

  // Když je zaokrouhlené D_x aspoň 1, liší se hodnota pojištění z komutačních
  // čísel od hodnoty ze specifikace 01 nejvýš o (n + 2) půlmiliontin.
  lemma KomutacniHodnotaJeBlizko(q: seq<real>, v: real, x: nat, n: nat)
    requires PlatnaTabulka(q)
    requires 0.0 <= v <= 1.0
    requires x + n <= |q|
    requires 1.0 <= KS.CisloD(q, v, x)
    ensures -((n + 2) as real * PulMiliontiny)
         <= KS.Hodnota(q, v, x, n) - JP.Hodnota(q, v, x, n)
         <= (n + 2) as real * PulMiliontiny
  {
    var citatel := KS.SoucetC(q, v, x, n) + KS.CisloD(q, v, x + n);
    var jmenovatel := KS.CisloD(q, v, x);
    HodnotaVMezich(q, v, x, n);
    // Přesný čitatel je d_x · A.
    PresnaKomutacniCisla(q, v, x, n);
    // Čitatel: n čísel C a jedno D, každé se liší nejvýš o půl miliontiny.
    SoucetCJeBlizko(q, v, x, n);
    ZaokrouhleniNaSestMistJeBlizko(PresneD(q, v, x + n));
    assert KS.CisloD(q, v, x + n) == KS.ZaokrouhliNaSestMist(PresneD(q, v, x + n));
    // Jmenovatel: jedno D.
    ZaokrouhleniNaSestMistJeBlizko(PresneD(q, v, x));
    assert jmenovatel == KS.ZaokrouhliNaSestMist(PresneD(q, v, x));
    // Hodnota z komutačních čísel krát jmenovatel je čitatel.
    KomutacniHodnotaJePodil(q, v, x, n);
    AlgebraPodilKratJmenovatel(citatel, jmenovatel);
    AlgebraOdchylkyPodilu(citatel, jmenovatel,
                          SoucetPresnychC(q, v, x, n) + PresneD(q, v, x + n), PresneD(q, v, x),
                          JP.Hodnota(q, v, x, n), KS.Hodnota(q, v, x, n),
                          (n + 1) as real * PulMiliontiny, PulMiliontiny);
  }

  // Dvě čísla, která se liší nejvýš o e, se po zaokrouhlení na haléře
  // liší nejvýš o e + 1.
  lemma ZaokrouhleniNaHalereJeBlizko(a: real, b: real, e: real)
    requires -e <= a - b <= e
    ensures -(e + 1.0) <= (ZaokrouhliNaHalere(a) - ZaokrouhliNaHalere(b)) as real <= e + 1.0
  {
    var ca := (a + 0.5).Floor;
    var cb := (b + 0.5).Floor;
    assert ca as real <= a + 0.5 < ca as real + 1.0;
    assert cb as real <= b + 0.5 < cb as real + 1.0;
  }

  // Když se hodnoty a a b liší nejvýš o (n + 2) půlmiliontin, liší se
  // pojistné S · a a S · b po zaokrouhlení na haléře nejvýš o mez ze
  // specifikace 08 (KS.PovolenaOdchylka), tedy S · (n + 2) / 2 000 000 + 1.
  lemma NasobekJeVPovoleneOdchylce(castkaHalere: int, doba: nat, a: real, b: real)
    requires 0 <= castkaHalere
    requires -((doba + 2) as real * PulMiliontiny) <= a - b <= (doba + 2) as real * PulMiliontiny
    ensures -KS.PovolenaOdchylka(castkaHalere, doba)
         <= (ZaokrouhliNaHalere(Nasobek(castkaHalere as real, a))
             - ZaokrouhliNaHalere(Nasobek(castkaHalere as real, b))) as real
         <= KS.PovolenaOdchylka(castkaHalere, doba)
  {
    AlgebraOdchylkyNasobku(castkaHalere as real, a, b, (doba + 2) as real);
    assert KS.PovolenaOdchylka(castkaHalere, doba)
        == MezNasobku(castkaHalere as real, (doba + 2) as real) + 1.0 by {
      reveal MezNasobku();
    }
    ZaokrouhleniNaHalereJeBlizko(Nasobek(castkaHalere as real, a), Nasobek(castkaHalere as real, b),
                                 MezNasobku(castkaHalere as real, (doba + 2) as real));
  }

  // --- Co musí vždy platit (specifikace 08) ---

  // Když výsledek není NELZE, pojistné není záporné.
  lemma KomutacniPojistneNeniZaporne(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int)
    requires KS.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    ensures var vysledek := KS.KomutacniPojistne(qNa100000, urokBp, vek, doba, castkaHalere);
            vysledek.Pojistne? ==> 0 <= vysledek.halere
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    if KS.Delitel(qNa100000, urokBp, vek) != 0.0 {
      KomutacniHodnotaNeniZaporna(Tabulka(qNa100000), Diskont(urokBp), vek, doba);
      AlgebraNasobekNeniZaporny(castkaHalere as real,
                                KS.Hodnota(Tabulka(qNa100000), Diskont(urokBp), vek, doba));
      ZaokrouhleniNezapornehoCisla(
        Nasobek(castkaHalere as real, KS.Hodnota(Tabulka(qNa100000), Diskont(urokBp), vek, doba)));
      KomutacniPojistneJeNasobek(qNa100000, urokBp, vek, doba, castkaHalere);
    }
  }

  // Když je zaokrouhlené D_x aspoň 1, liší se výsledek od jednorázového
  // pojistného podle specifikace 01 (obojí zaokrouhlené na haléře) nejvýš
  // o S · (n + 2) / 2 000 000 plus 1 haléř.
  lemma KomutacniPojistneJeBlizko(qNa100000: seq<int>, urokBp: int, vek: nat, doba: nat, castkaHalere: int)
    requires KS.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)
    requires 1.0 <= KS.Delitel(qNa100000, urokBp, vek)
    ensures var vysledek := KS.KomutacniPojistne(qNa100000, urokBp, vek, doba, castkaHalere);
            && vysledek.Pojistne?
            && -KS.PovolenaOdchylka(castkaHalere, doba)
               <= (vysledek.halere - JP.Halere(qNa100000, urokBp, vek, doba, castkaHalere)) as real
               <= KS.PovolenaOdchylka(castkaHalere, doba)
  {
    TabulkaJePlatna(qNa100000);
    DiskontJeMeziNulouAJednou(urokBp);
    // Hodnoty na 1 Kč se liší nejvýš o (n + 2) půlmiliontin …
    KomutacniHodnotaJeBlizko(Tabulka(qNa100000), Diskont(urokBp), vek, doba);
    // … a tedy pojistné nejvýš o S · (n + 2) / 2 000 000 + 1.
    NasobekJeVPovoleneOdchylce(castkaHalere, doba,
                               KS.Hodnota(Tabulka(qNa100000), Diskont(urokBp), vek, doba),
                               JP.Hodnota(Tabulka(qNa100000), Diskont(urokBp), vek, doba));
    KomutacniPojistneJeNasobek(qNa100000, urokBp, vek, doba, castkaHalere);
    JednorazovePojistneJeNasobek(qNa100000, urokBp, vek, doba, castkaHalere);
  }
}
