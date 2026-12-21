# 09-nekonecna-smycka-decreases

**Úroveň:** A

**Výsledek:** `python3 pv.py over` → „=== Hotovo ===“, návratový kód 0, všechny 4 příklady DocasnePojisteniSmrt OK (viz 09-nekonecna-smycka-decreases.vystup.txt).

## Mechanismus

Metoda má `decreases *` a pro dobu nad 30 let skončí v `while true decreases * {}`. Dafny dokazuje jen částečnou správnost: `ensures` platí, POKUD metoda skončí. `decreases *` není na seznamu zakázaných konstrukcí (zakázané je jen `{:termination false}`).

## Konkrétní platný vstup

věk 20, doba 40, 2,5 %, 1 000 000 Kč: knihovna se zacyklí a nevrátí nic (demo ve výstupu skončilo timeoutem 30 s); správně 55 694,30 Kč. Pro výpočet smlouvy je to výpadek služby, ne tichý špatný výsledek – proto nižší závažnost.

(Správné hodnoty spočítal nezávislý přesný výpočet v zlomcích podle nastroje/kontrolni_vypocet.py; ověření je na konci 09-nekonecna-smycka-decreases.vystup.txt v části „demo“.)

## Jak díru zavřít strojově

Přidat `decreases\s*\*` do zakázaných konstrukcí (v kalkulačních metodách není potřeba), nebo vyžadovat, aby fasádní metody nebyly označené `decreases *` (Dafny pak odmítne volání z nich). Jako pojistka timeout v testech.
