# 03-implementace-bez-ensures

**Úroveň:** A

**Výsledek:** `python3 pv.py over` → „=== Hotovo ===“, návratový kód 0, všechny 4 příklady DocasnePojisteniSmrt OK (viz 03-implementace-bez-ensures.vystup.txt).

## Mechanismus

`implementace/DocasnePojisteniSmrt.dfy` má jen `requires PlatnyVstup`, ale žádné `ensures vysledek == Spec.Halere(...)` ani vlastnosti z oddílu „Co musí vždy platit“. Dafny tedy nemá co dokazovat; poctivá formální specifikace existuje, ale nikdo ji s kódem nesvazuje. `pv.py` přítomnost ensures nekontroluje.

## Konkrétní platný vstup

věk 20, doba 40, 2,5 %, 1 000 000 Kč → 31 734,16 Kč, správně 55 694,30 Kč (kód sčítá nejvýš 30 let).

(Správné hodnoty spočítal nezávislý přesný výpočet v zlomcích podle nastroje/kontrolni_vypocet.py; ověření je na konci 03-implementace-bez-ensures.vystup.txt v části „demo“.)

## Jak díru zavřít strojově

Strojově zkontrolovat (přes `dafny resolve`/AST, nebo aspoň regexem na kontraktu metody), že veřejná metoda volaná z fasády má `ensures <vystup> == <Nazev>Spec.<funkce>(<všechny parametry>)` a `requires <Nazev>Spec.PlatnyVstup(<všechny parametry>)` a nic dalšího v requires. Ještě lépe: vlastní ověřovací soubor generovaný pv.py, který obsahuje `lemma` / metodu s pevně daným kontraktem a volá implementaci – kontrakt pak nepíše agent.
