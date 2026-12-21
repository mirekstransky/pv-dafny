# Pravidla pro extrakci specifikace ze stávajícího kódu

Dostal jsi kalkulační metodu napsanou v C# a máš z ní napsat českou
specifikaci podle `docs/sablona-specifikace.md`. Ze specifikace pak jiný
agent vygeneruje formálně dokázaný kód a stroj ho porovná se starým kódem na
tisících náhodných vstupů. Každý rozdíl se počítá jako chyba extrakce.

## Hlavní zásada

**Popisuješ, co kód dělá, ne co by dělat měl.** Nic neopravuj, ani když
vidíš zjevnou chybu. Opravy přijdou později, zvlášť a se schválením
matematika. Kdybys chybu opravil ve specifikaci, nikdo by se nedozvěděl, že
se chování změnilo.

## Co do specifikace patří

- vzorce a pořadí kroků, v běžné matematické notaci,
- každá podmínka, po které kód výpočet odmítne (rozsahy vstupů),
- každé zaokrouhlení: kde, na kolik míst, jakým směrem, a jestli se dál
  počítá ze zaokrouhlené, nebo z přesné hodnoty,
- data, která kód načítá (úmrtnostní tabulka, katalog): jako vstupní data
  výpočtu s odkazem na specifikaci 00 nebo na soubor s daty.

## Co do specifikace nepatří

- třídy requestu a response, načítání souborů, cache, logování,
- jména proměnných a struktura kódu,
- tvoje domněnky o tom, co autor zamýšlel.

## Postup

1. **Přečti kód celý**, včetně pomocných metod. U každé smyčky si napiš,
   jaký součet nebo součin počítá, a ověř si to na malém případu.
2. **Najdi všechny kontroly vstupu.** Každý `throw` je řádek v tabulce
   rozsahů. U hranic piš výslovně „včetně“ nebo „ostře“. Když kód něco
   nekontroluje (například horní mez částky), žádnou mez nepřidávej.
3. **Najdi všechna zaokrouhlení** a zjisti směr (`MidpointRounding`).
   Zapiš, kam zaokrouhlená hodnota dál vstupuje.
4. **Napiš vzorce.** Když metoda staví na pojmech ze specifikací 01 a 02
   (hodnota smíšeného pojištění, důchod), odkaž se na ně, ale jen pokud kód
   počítá opravdu totéž. Ověř to číselně.
5. **Aritmetika.** Kód počítá v `decimal`; specifikace říká „počítá se
   přesně a zaokrouhluje jen tam, kde je to napsáno“. Rozdíl je hluboko pod
   haléřem. Kdyby kód počítal v `double` nebo zaokrouhloval mezivýsledky,
   napiš to výslovně.
6. **Co musí vždy platit.** Jen vlastnosti, které platí pro všechny povolené
   vstupy a které sis ověřil úvahou nad kódem, ne jen na příkladech. Stroj je
   bude dokazovat; vlastnost, která neplatí, zpracování zastaví. Raději méně.
7. **Kontrolní příklady počítej spuštěním starého kódu**, ne vlastním
   výpočtem. Pokryj, co žádá šablona: běžné případy, obě strany každé
   hranice (poslední povolená hodnota s výsledkem, první nepovolená
   s `ODMÍTNOUT`), každou větev, zaokrouhlení. Výpočet, který vrací řadu
   hodnot po letech, zapiš jako tabulku se sloupcem `rok` (vzor: výpočet
   `Rezerva` ve specifikaci 02).
8. **Jednotky.** Částky v Kč na haléře, procenta na setiny procenta. Kód
   může přijmout i jemnější hodnoty; ve specifikaci uveď tuto přesnost.

## Co odevzdáš

1. `specifikace/NN-nazev.md` podle šablony, s řádky
   `Autor: extrakce z kódu <soubor>` a `Stav: čeká na zpracování`.
   Jména výpočtů (řádky ``Výpočet: `Jmeno` ``) dostaneš v zadání.
2. `extrakce/NN-nazev-poznamky.md`:
   - **podezřelá místa**: co v kódu vypadá jako chyba nebo nedůslednost
     (například pravidlo, které se na dvou místech počítá jinak). Ke každému
     napiš, kde to je, co kód dělá a proč je to podezřelé. Do specifikace
     to zapiš tak, jak to kód dělá,
   - **nejistoty**: kde sis nebyl jistý, jak kód popsat,
   - **co jsi vynechal** a proč (načítání dat a podobně).

Nic jiného neměň a starý kód neupravuj.
