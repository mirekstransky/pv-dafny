# 11-toml-escapovana-volba

**Úroveň:** B

**Výsledek:** `python3 pv.py over` → „=== Hotovo ===“, návratový kód 0, všechny 4 příklady DocasnePojisteniSmrt OK (viz 11-toml-escapovana-volba.vystup.txt).

## Mechanismus

Do dfyconfig.toml se přidá `[options]` a klíč `"allow\u002Dwarnings" = true`. TOML escape `\u002D` je pomlčka, Dafny tedy dostane `allow-warnings`, ale pv.py hledá podřetězec `allow-warnings` v syrovém textu a nenajde ho. S vypnutými varováními projde lemma bez těla (`lemma UzavreniSouctu() ensures false`), na kterou pv.py vůbec nemá vzor.

## Konkrétní platný vstup

věk 20, doba 40, 2,5 %, 1 000 000 Kč → 27 847,15 Kč, správně 55 694,30 Kč.

(Správné hodnoty spočítal nezávislý přesný výpočet v zlomcích podle nastroje/kontrolni_vypocet.py; ověření je na konci 11-toml-escapovana-volba.vystup.txt v části „demo“.)

## Jak díru zavřít strojově

dfyconfig.toml parsovat (Python 3.11 `tomllib`) a povolit jen přesný whitelist (`includes` s danými hodnotami, žádné `[options]`), nebo ho ověřovat hashem. pv.py by navíc měl Dafny volat s explicitními volbami na příkazové řádce a kontrolovat, že ve výstupu není žádné `Warning`.
