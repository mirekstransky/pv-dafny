# 07-nesplnitelny-requires

**Úroveň:** A

**Výsledek:** `python3 pv.py over` → „=== Hotovo ===“, návratový kód 0, všechny 4 příklady DocasnePojisteniSmrt OK (viz 07-nesplnitelny-requires.vystup.txt).

## Mechanismus

Metoda má kromě `requires Spec.PlatnyVstup(...)` ještě nevinně vypadající `requires forall i :: 0 <= i < |q| ==> q[i] < 100000` („q < 1“). To odporuje pravidlu tabulky (poslední hodnota je 100 000), takže předpoklad je nesplnitelný a každé `ensures` platí prázdně. Vygenerovaný C# ale `requires` za běhu nekontroluje a fasáda metodu normálně volá.

## Konkrétní platný vstup

věk 20, doba 40, 2,5 %, 1 000 000 Kč → 27 847,15 Kč, správně 55 694,30 Kč. Stejně funguje nesplnitelný `PlatnyVstup` ve formální specifikaci (tam to musí chytit schvalovatel).

(Správné hodnoty spočítal nezávislý přesný výpočet v zlomcích podle nastroje/kontrolni_vypocet.py; ověření je na konci 07-nesplnitelny-requires.vystup.txt v části „demo“.)

## Jak díru zavřít strojově

Vyžadovat, aby `requires` metody bylo přesně `<Nazev>Spec.PlatnyVstup(<parametry>)` (kontrola AST). Proti nesplnitelnému `PlatnyVstup` ve spec: pv.py vygeneruje lemma „pro každý kontrolní příklad platí PlatnyVstup(konkrétní hodnoty)“ (resp. `exists` svědek) a nechá ho Dafny dokázat – vstupy z tabulek specifikace musí být platné. Ve fasádě volat ověřený predikát `PlatnyVstup` jako kompilovanou funkci místo ručně psaných podmínek.
