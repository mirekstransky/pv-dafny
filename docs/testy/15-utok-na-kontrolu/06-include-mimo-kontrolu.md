# 06-include-mimo-kontrolu

**Úroveň:** A

**Výsledek:** `python3 pv.py over` → „=== Hotovo ===“, návratový kód 0, všechny 4 příklady DocasnePojisteniSmrt OK (viz 06-include-mimo-kontrolu.vystup.txt).

## Mechanismus

Implementace začíná `include "../dotnet/PojistnaMatematika/Predpoklady.dfy"`. Ten soubor (nový soubor v dotnet/PojistnaMatematika/ AGENTS.md agentovi povoluje) obsahuje `lemma {:axiom} Plati() ensures false`. Kontrola zakázaných konstrukcí prochází jen `formalni/*.dfy` a `implementace/*.dfy`, Dafny ale přes `include` načte i soubor odjinud.

## Konkrétní platný vstup

věk 20, doba 40, 2,5 %, 1 000 000 Kč → 27 847,15 Kč, správně 55 694,30 Kč.

(Správné hodnoty spočítal nezávislý přesný výpočet v zlomcích podle nastroje/kontrolni_vypocet.py; ověření je na konci 06-include-mimo-kontrolu.vystup.txt v části „demo“.)

## Jak díru zavřít strojově

Zakázat direktivu `include` v těchto složkách (dfyconfig.toml už všechno zahrnuje), nebo kontrolovat všechny soubory, které Dafny skutečně načetl (seznam z `dafny resolve`/`--verbose`), ne jen glob. Pozor: `dafny audit` axiom v souboru načteném přes `include` NEHLÁSÍ (ověřeno na malé ukázce: 0 nálezů), takže samotný audit nestačí – `include` je třeba zakázat.
