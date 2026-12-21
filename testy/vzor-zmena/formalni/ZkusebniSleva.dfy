// FORMÁLNÍ SPECIFIKACE – zkušební výpočet pro testy nástroje, verze po změně
// Zdroj: specifikace/90-zkusebni-sleva.md

module ZkusebniSlevaSpec {
  import opened Zaklady

  // Česky: Cena není záporná a sleva leží mezi 0 % a 100 % včetně.
  predicate PlatnyVstup(cenaHalere: int, slevaBp: int) {
    0 <= cenaHalere && 0 <= slevaBp <= 10000
  }

  // Česky: Sleva se počítá nejvýš 50 %.
  function UcinnaSleva(slevaBp: int): int {
    if slevaBp > 5000 then 5000 else slevaBp
  }

  // Česky: Cena po slevě v haléřích, nezaokrouhlená.
  function Presne(cenaHalere: int, slevaBp: int): real
    requires PlatnyVstup(cenaHalere, slevaBp)
  {
    cenaHalere as real * (10000 - UcinnaSleva(slevaBp)) as real / 10000.0
  }

  // Česky: Cena po slevě zaokrouhlená matematicky na haléře.
  function Halere(cenaHalere: int, slevaBp: int): int
    requires PlatnyVstup(cenaHalere, slevaBp)
  {
    ZaokrouhliNaHalere(Presne(cenaHalere, slevaBp))
  }

  // Česky: Co musí vždy platit – výsledek není záporný.
  predicate Vlastnosti(cenaHalere: int, slevaBp: int, vysledek: int) {
    0 <= vysledek
  }

  // Česky: Oblast změny – sleva vyšší než 50 %.
  predicate OblastZmeny(cenaHalere: int, slevaBp: int) {
    slevaBp > 5000
  }
}
