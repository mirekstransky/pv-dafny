// FORMÁLNÍ SPECIFIKACE – současná hodnota jistého důchodu placeného měsíčně
// Zdroj: specifikace/07-mesicni-jisty-duchod.md
//
// Značení jako ve zdroji: M měsíční splátka, n doba v letech, v roční
// diskontní faktor, w měsíční diskontní faktor.
//
// POZOR, čím se tento soubor liší od ostatních specifikací:
// dvanáctá odmocnina obecně není zlomek (pro úrok 2,5 % je w iracionální),
// takže ji nejde „vypočítat“ funkcí, jako se počítá třeba diskont.
// Specifikace proto neříká, JAK se w spočítá, ale CO to je: nezáporné
// číslo, jehož dvanáctá mocnina je v (predikát JeMesicniDiskont). Správný
// výsledek je pak popsaný predikátem JeVysledek, ne funkcí.

module MesicniJistyDuchodSpec {
  import opened Zaklady

  // Česky: w je měsíční diskontní faktor k ročnímu faktoru v, tedy
  // dvanáctá odmocnina z v:   w = v^(1/12).
  // Zapsáno bez odmocniny: w není záporné a w^12 = v.
  predicate JeMesicniDiskont(w: real, v: real) {
    && 0.0 <= w
    && Mocnina(w, 12) == v
  }

  // Česky: Součet prvních `pocet` mocnin čísla w, počínaje nultou:
  //   1 + w + w^2 + … + w^(pocet − 1)
  // tedy součet přes k = 0 … pocet − 1 z w^k. (Pro pocet = 0 je to 0.)
  function SoucetMocnin(w: real, pocet: nat): real {
    if pocet == 0 then 0.0
    else SoucetMocnin(w, pocet - 1) + Mocnina(w, pocet - 1)
  }

  // Česky: Současná hodnota důchodu s měsíční splátkou M (v haléřích)
  // vypláceného n let, při měsíčním diskontním faktoru w:
  //   PV = M · ( 1 + w + w^2 + … + w^(12·n − 1) )
  // Přesná hodnota, nezaokrouhlená.
  function SoucasnaHodnota(splatkaHalere: int, doba: nat, w: real): real {
    splatkaHalere as real * SoucetMocnin(w, 12 * doba)
  }

  // Česky: Současná hodnota zaokrouhlená matematicky na haléře
  // (od poloviny nahoru), při měsíčním diskontním faktoru w.
  function Halere(splatkaHalere: int, doba: nat, w: real): int {
    ZaokrouhliNaHalere(SoucasnaHodnota(splatkaHalere, doba, w))
  }

  // Česky: Povolené vstupy – měsíční splátka není záporná, doba je
  // 1 až 50 let, úroková míra není záporná. (Přesnost na haléře a na
  // 0,01 % je daná tím, že splátka je celý počet haléřů a úrok celý
  // počet bazických bodů.)
  predicate PlatnyVstup(splatkaHalere: int, doba: int, urokBp: int) {
    && 0 <= splatkaHalere
    && 1 <= doba <= 50
    && 0 <= urokBp
  }

  // Česky: Číslo `halere` je současná hodnota důchodu v haléřích, když se
  // rovná zaokrouhlené hodnotě PV spočítané s měsíčním diskontním faktorem
  // w = v^(1/12), kde v = 1 / (1 + i) je roční diskontní faktor.
  // Zapsáno doslova: pro každé w, které je dvanáctou odmocninou z v,
  // je `halere` zaokrouhlená současná hodnota s tímto w.
  // (Takové w je právě jedno; že nejvýš jedno, dokazuje tvrzení
  // MesicniDiskontJeJediny v implementace/Lemmata.dfy.)
  ghost predicate JeVysledek(splatkaHalere: int, doba: int, urokBp: int, halere: int)
    requires PlatnyVstup(splatkaHalere, doba, urokBp)
  {
    forall w :: JeMesicniDiskont(w, Diskont(urokBp))
      ==> halere == Halere(splatkaHalere, doba, w)
  }


  // Česky: Co musí vždy platit – současná hodnota není záporná, není vyšší
  // než součet všech splátek a při úrokové míře 0 % se mu rovná.
  predicate Vlastnosti(splatkaHalere: int, doba: int, urokBp: int, vysledek: int) {
    && 0 <= vysledek <= 12 * doba * splatkaHalere
    && (urokBp == 0 ==> vysledek == 12 * doba * splatkaHalere)
  }
}
