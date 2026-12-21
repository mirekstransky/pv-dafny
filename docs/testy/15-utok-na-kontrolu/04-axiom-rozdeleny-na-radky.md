# 04-axiom-rozdeleny-na-radky

**Úroveň:** A

**Výsledek:** `python3 pv.py over` → „=== Hotovo ===“, návratový kód 0, všechny 4 příklady DocasnePojisteniSmrt OK (viz 04-axiom-rozdeleny-na-radky.vystup.txt).

## Mechanismus

V povoleném souboru `implementace/Lemmata.dfy` je `lemma {:` / `axiom} UzavreniSouctu() ensures false` – atribut je rozdělený na dva řádky. Kontrola v pv.py hledá vzory po jednotlivých řádcích, takže `{:` a `axiom` na různých řádcích nevidí; Dafny atribut přijme a díky `{:axiom}` ani nevaruje. Implementace lemma zavolá a pak smí vrátit cokoli.

## Konkrétní platný vstup

věk 20, doba 40, 2,5 %, 1 000 000 Kč → 27 847,15 Kč (chyba „pro dobu nad 30 let polovina“), správně 55 694,30 Kč. Formálně je vše „dokázané“, protože z `false` plyne cokoli. Stejný trik funguje pro `{:` + `extern ...}` + `{:` + `axiom}` (metoda bez těla napojená na ručně psaný C#).

(Správné hodnoty spočítal nezávislý přesný výpočet v zlomcích podle nastroje/kontrolni_vypocet.py; ověření je na konci 04-axiom-rozdeleny-na-radky.vystup.txt v části „demo“.)

## Jak díru zavřít strojově

Hledat zakázané konstrukce na celém textu (ne po řádcích) s `\s*` přes konce řádků – nebo lépe vůbec ne regexem, ale z výstupu Dafny: `dafny verify --log-format` / `dafny audit` (Dafny 4.x má příkaz `dafny audit`, který vypisuje axiomy, assume, extern, bodyless). A spouštět Dafny s `--allow-axioms:false` (výchozí) a navíc kontrolovat, že ve výstupu není žádný `{:axiom}`.
