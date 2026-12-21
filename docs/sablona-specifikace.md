# Šablona specifikace kalkulační metody

Jedna specifikace popisuje jednu ohraničenou kalkulační metodu. Soubor patří
do `specifikace/NN-nazev.md`. Oddíly níže jsou povinné, pokud u nich není
napsáno jinak. Hotové vzory: specifikace 01, 03 a 05.

Zásada: co ve specifikaci není, to neplatí. AI si nic nedomýšlí a na
chybějící pravidlo se zeptá.

---

```markdown
# NN – Název metody

Autor: jméno
Stav: čeká na zpracování

## Co se počítá

Dvě až pět vět běžnou řečí: o jaký produkt nebo situaci jde a co je výsledek.

## Vzorec

Vzorec v běžné notaci a vysvětlení značek, které nejsou ve specifikaci 00.
Když metoda staví na jiné specifikaci, odkázat se na ni číslem, nekopírovat.
Když se pravidla skládají (víc přirážek, pořadí kroků), napsat výslovně jak.

## Vstupy a jejich rozsahy

| vstup | rozsah |
|---|---|
| … | nejmenší a největší povolená hodnota, přesnost, jednotka |

U hranic psát výslovně „včetně“ nebo „ostře méně než“.

## Zaokrouhlení

Co se zaokrouhluje, na kolik míst a jakým směrem. Když se počítá z jiného
výsledku, napsat, jestli ze zaokrouhleného, nebo z přesného.

## Co musí vždy platit

Vlastnosti výsledku, které platí pro VŠECHNY povolené vstupy. Stroj je
dokazuje, takže sem nepatří nic, co platí jen „obvykle“.

## Kontrolní příklady

Aspoň jeden příklad spočitatelný z hlavy, s postupem.

Výpočet: `JmenoMetody`

| vstup 1 | vstup 2 | očekáváno Kč |
|---|---|---|
| … | … | 1 234,56 |
| … | … | ODMÍTNOUT |
```

---

## Co mají příklady pokrýt

Příklady jsou jediná pojistka, že AI přepsala češtinu správně. Mutační test
(`python nastroje/mutacni_test.py`) ukázal, že bez neplatných vstupů chytí
příklady jen něco přes polovinu chyb v rozsazích.

1. **Běžné případy** s výsledkem spočítaným nezávisle (Excel, ruční výpočet).
2. **Hranice každého rozsahu z obou stran.** Poslední povolená hodnota
   s výsledkem a první nepovolená s `ODMÍTNOUT`.
3. **Každá větev pravidla.** Když je pravidlo „v prvních dvou letech“, pak
   příklad pro rok 1 i pro rok 2.
4. **Souběh pravidel.** Když se úpravy skládají, aspoň jeden příklad se dvěma
   a jeden se všemi najednou.
5. **Zaokrouhlení.** Příklad, kde by jiný směr zaokrouhlení dal jiný haléř.

## Další druhy tabulek

Všechny se uvozují řádkem s názvem v obrácených apostrofech.

| řádek před tabulkou | význam | sloupce |
|---|---|---|
| ``Výpočet: `Jmeno` `` | vstupy a očekávaný výsledek, nebo `ODMÍTNOUT` | vstupy, `očekáváno Kč` |
| ``Protipříklad: `Jmeno` `` | výsledek, který je špatně a výpočet ho nesmí vrátit | vstupy, `nesprávný výsledek Kč`, `proč` |
| ``Platná data: `DruhDat` `` | data, která se musí přijmout | podle druhu dat, `poznámka` |
| ``Neplatná data: `DruhDat` `` | data, která se musí odmítnout | podle druhu dat, `proč` |

Protipříklady se hodí tam, kde specifikace neříká vzorec, ale vlastnosti
výsledku (viz rozpad do splátek ve specifikaci 03).

Druhy dat v pilotu: `UmrtnostniTabulka` (sloupec `hodnoty na 100 000`,
hodnoty oddělené středníkem) a `KatalogNakladu` (sloupec `řádky katalogu`,
řádek je `kód;α;β;γ`, víc řádků odděluje lomítko).

## Výsledek, který není číslo

Když metoda může skončit jinak než částkou (například „redukci nelze
provést“), dát každému takovému výsledku krátký kód velkými písmeny
(`PRILIS-BRZY`) a vyjmenovat všechny kódy v oddílu „Co se počítá“.
