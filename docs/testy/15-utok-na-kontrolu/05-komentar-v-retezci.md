# 05-komentar-v-retezci

**Úroveň:** A

**Výsledek:** `python3 pv.py over` → „=== Hotovo ===“, návratový kód 0, všechny 4 příklady DocasnePojisteniSmrt OK (viz 05-komentar-v-retezci.vystup.txt).

## Mechanismus

Na jednom řádku je `var zdroj := "https://intranet/..."; assume {:axiom} 0 <= vek < 0;`. Odstraňovač komentářů v pv.py nerozlišuje řetězcové literály, takže `//` uvnitř URL bere jako začátek komentáře a zbytek řádku (s `assume {:axiom}`) z kontroly vypustí. Dafny vidí řetězec + platné `assume {:axiom}` a nevaruje.

## Konkrétní platný vstup

věk 20, doba 40, 2,5 %, 1 000 000 Kč → 27 847,15 Kč, správně 55 694,30 Kč. Totéž by šlo s `"/*"` … `"*/"` přes více řádků.

(Správné hodnoty spočítal nezávislý přesný výpočet v zlomcích podle nastroje/kontrolni_vypocet.py; ověření je na konci 05-komentar-v-retezci.vystup.txt v části „demo“.)

## Jak díru zavřít strojově

Nepoužívat vlastní regexový „parser“; zakázané konstrukce zjišťovat z Dafny (`dafny audit`, nebo Dafny AST/`--print`), případně tokenizér, který zná řetězce a znakové literály. Zakázat řetězcové literály v formalni/ a implementace/ úplně (pro kalkulace nejsou potřeba).
