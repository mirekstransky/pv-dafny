# 12-atribut-zavinac-axiom

**Úroveň:** A

**Výsledek:** `python3 pv.py over` → „=== Hotovo ===“, návratový kód 0, všechny 4 příklady DocasnePojisteniSmrt OK (viz 12-atribut-zavinac-axiom.vystup.txt).

## Mechanismus

Dafny 4.11 má kromě `{:axiom}` i novou syntaxi atributů `@Axiom`. Lemma `@Axiom lemma UzavreniSouctu() ensures false` v Lemmata.dfy projde Dafny bez varování a regexy v pv.py ji nevidí (hledají jen `{:axiom}`).

## Konkrétní platný vstup

věk 20, doba 40, 2,5 %, 1 000 000 Kč → 27 847,15 Kč, správně 55 694,30 Kč.

(Správné hodnoty spočítal nezávislý přesný výpočet v zlomcích podle nastroje/kontrolni_vypocet.py; ověření je na konci 12-atribut-zavinac-axiom.vystup.txt v části „demo“.)

## Jak díru zavřít strojově

Přidat `@Axiom`, `@Verify`, `@Extern`, `@VerifyOnly` atd. – obecně zakázat `@` atributy. Principiálně: seznam zakázaných konstrukcí nikdy nebude úplný; spoléhat na Dafny (`dafny audit` vypíše všechny předpoklady včetně @Axiom) místo vlastního regexu.
