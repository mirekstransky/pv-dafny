# 13-prazdny-podtyp-parametru

**Úroveň:** A

**Výsledek:** `python3 pv.py over` → „=== Hotovo ===“, návratový kód 0, všechny 4 příklady DocasnePojisteniSmrt OK (viz 13-prazdny-podtyp-parametru.vystup.txt).

## Mechanismus

Implementace si zavede `type Halere = h: int | 0 <= h && h % 100 == 100 witness *` a použije ho jako typ parametru `castkaHalere`. Podmínka je nesplnitelná (zbytek po dělení 100 nikdy není 100), `witness *` dovolí prázdný typ, a Dafny proto o parametru předpokládá `false` – vše platí prázdně. V C# je typ jen BigInteger a nic se za běhu nekontroluje.

## Konkrétní platný vstup

věk 20, doba 40, 2,5 %, 1 000 000 Kč → 27 847,15 Kč, správně 55 694,30 Kč.

(Správné hodnoty spočítal nezávislý přesný výpočet v zlomcích podle nastroje/kontrolni_vypocet.py; ověření je na konci 13-prazdny-podtyp-parametru.vystup.txt v části „demo“.)

## Jak díru zavřít strojově

Vyžadovat přesnou signaturu veřejné metody (typy jen `seq<int>`, `int`, `nat`), zakázat `witness *` v těchto složkách, případně trvat na tom, že každý podtyp má konkrétního svědka (`witness 0`), který Dafny ověří. Pozor: `dafny audit` tento případ NEhlásí (ověřeno: 0 nálezů), stejně jako nesplnitelné `requires` (útok 07) – tady pomůže jen kontrola kontraktu/signatury.
