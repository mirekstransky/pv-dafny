// IMPLEMENTACE – současná hodnota jistého důchodu placeného měsíčně
// Specifikace: formalni/MesicniJistyDuchod.dfy
//
// Měsíční diskontní faktor w = v^(1/12) obecně není zlomek, takže se
// nedá přesně spočítat. Implementace ho proto vůbec nepočítá a hledá
// rovnou výsledek v haléřích:
//
//   1. Součet řady má uzavřený tvar  PV · (1 − w) = M · (1 − v^n) = d,
//      kde d už je zlomek.
//   2. Otázka „je PV aspoň c?“ je proto totéž co „je w aspoň (c − d)/c?“
//      a to se pozná umocněním na dvanáctou: stačí porovnat
//      ((c − d)/c)^12 s v. Všechno jsou zlomky, nic se nezaokrouhluje.
//   3. Výsledek je největší t, pro které je PV aspoň t − 1/2. Hledá se
//      půlením intervalu mezi 0 a 12 · n · M.
//
// Stroj ověřuje, že takto nalezené t je pro VŠECHNY platné vstupy přesně
// zaokrouhlená hodnota ze specifikace – ne její přiblížení.

module MesicniJistyDuchod {
  import opened Zaklady
  import opened Algebra
  import opened Lemmata
  import Spec = MesicniJistyDuchodSpec

  lemma NezapornySoucinCelych(a: int, b: int)
    requires 0 <= a
    requires 0 <= b
    ensures 0 <= a * b
  {
  }

  method Vypocti(splatkaHalere: int, doba: int, urokBp: int) returns (halere: int)
    requires Spec.PlatnyVstup(splatkaHalere, doba, urokBp)
    // Výsledek se rovná specifikaci (pro měsíční diskontní faktor w = v^(1/12)):
    ensures Spec.JeVysledek(splatkaHalere, doba, urokBp, halere)
    // Co musí vždy platit:
    // současná hodnota není záporná,
    ensures 0 <= halere
    // není vyšší než součet všech splátek,
    ensures halere <= 12 * doba * splatkaHalere
    // a při úrokové míře 0 % se součtu všech splátek rovná.
    ensures urokBp == 0 ==> halere == 12 * doba * splatkaHalere
  {
    DiskontJeMeziNulouAJednou(urokBp);
    var v := Diskont(urokBp);
    NezapornySoucinCelych(12 * doba, splatkaHalere);
    var soucetSplatek := 12 * doba * splatkaHalere;

    if urokBp == 0 {
      // v = 1, tedy w = 1 a důchod je prostý součet splátek.
      halere := soucetSplatek;
      forall w | Spec.JeMesicniDiskont(w, v)
        ensures halere == Spec.Halere(splatkaHalere, doba, w)
      {
        DuchodBezUroku(splatkaHalere, doba, w);
      }
      return;
    }

    // d = M · (1 − v^n)
    var d := CitatelDuchodu(splatkaHalere as real, Mocnina(v, doba));

    var dolni := 0;
    var horni := soucetSplatek;
    while dolni < horni
      invariant 0 <= dolni <= horni <= soucetSplatek
      invariant dolni == 0 || JeAspon(d, v, Hranice(dolni))
      invariant horni == soucetSplatek || !JeAspon(d, v, Hranice(horni + 1))
      decreases horni - dolni
    {
      var stred := (dolni + horni + 1) / 2;
      if JeAspon(d, v, Hranice(stred)) {
        dolni := stred;
      } else {
        horni := stred - 1;
      }
    }

    halere := dolni;
    forall w | Spec.JeMesicniDiskont(w, v)
      ensures halere == Spec.Halere(splatkaHalere, doba, w)
    {
      VysledekPuleni(splatkaHalere, doba, v, w, d, halere);
    }
  }
}
