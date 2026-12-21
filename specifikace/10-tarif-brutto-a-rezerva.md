# 10 – Tarif kapitálového životního pojištění: roční brutto pojistné a rezerva

Autor: extrakce z kódu stare/StaraKnihovna/TarifniSluzba.cs
Stav: zpracováno; změna HD-4471

Specifikace vznikla popisem toho, co původní kód dělal, a od té doby se mění
už jen ona (oddíl „Změny“ na konci). Místa, která při extrakci vypadala jako
chyba nebo nedůslednost, jsou v `extrakce/10-tarif-brutto-a-rezerva-poznamky.md`.

## Co se počítá

Smíšené pojištění ze specifikace 01 (věk `x`, pojistná doba `n`, pojistná
částka `S`) s náklady produktu. Pojistné se platí ročně, vždy na začátku
roku, nejdéle `m` let (`m` je doba placení a není delší než pojistná doba).

Výsledkem je:

1. roční brutto pojistné `B`,
2. rezerva `V_t` ke konci každého roku `t = 0 … n`.

Náklady produktu jsou tři sazby `α`, `β`, `γ` z katalogu nákladů. Produkt se
zadává kódem.

## Vzorec

Značení ze specifikace 00. Navíc:

| značka | význam |
|---|---|
| `m` | doba placení pojistného v letech |
| `α`, `β`, `γ` | sazby nákladů produktu z katalogu (viz „Katalog nákladů“ níže) |
| `A(y, d)` | hodnota smíšeného pojištění na 1 Kč podle specifikace 01 pro věk `y` a dobu `d` |
| `ä(y, d)` | důchod podle specifikace 02 pro věk `y`, placený nejdéle `d` let |

Obě hodnoty se tu používají i pro dobu 0, kterou specifikace 01 a 02
nepřipouštějí. Platí pro ni totéž, co dá vzorec s prázdným součtem:

```
A(y, 0) = 1
ä(y, 0) = 0
```

### Krok 1 – roční brutto pojistné

```
B_přesné = S · ( A(x, n) + α + γ · ä(x, n) )  /  ( (1 − β) · ä(x, m) )

B = B_přesné zaokrouhlené na haléře
```

V čitateli je důchod na celou pojistnou dobu `n`, ve jmenovateli důchod na
dobu placení `m`.

### Krok 2 – rezerva ke konci roku `t`, pro každé `t = 0 … n`

Zbývající počet plateb pojistného:

```
z = m − t    pro t < m
z = 0        pro t ≥ m
```

Rezerva před oříznutím a zaokrouhlením:

```
R_t = S · A(x+t, n−t)  +  γ · S · ä(x+t, n−t)  −  (1 − β) · B · ä(x+t, z)
```

Výsledná rezerva:

```
V_t = R_t zaokrouhlené na haléře,   když R_t ≥ 0
V_t = 0,                            když R_t < 0
```

Co je na kroku 2 potřeba číst pozorně:

- `B` je tu roční brutto pojistné **už zaokrouhlené** na haléře z kroku 1,
  ne `B_přesné`.
- Sazba `γ` se v rezervě násobí důchodem na zbývající **pojistnou** dobu
  `n − t`, stejně jako v pojistném (krok 1) důchodem na celou pojistnou dobu
  `n`. Důchodem na zbývající dobu placení `z` se násobí jen člen s pojistným
  `B`. (Změna HD-4471, viz oddíl „Změny“.)
- Sazba `α` ve vzorci rezervy není.
- Pro `t ≥ m` je `z = 0`, člen s pojistným je nulový a zbývá
  `R_t = S · A(x+t, n−t) + γ · S · ä(x+t, n−t)`.
- Záporná rezerva se nahradí nulou.

### Katalog nákladů

Sazby se berou ze souboru `data/katalog-nakladu.csv`. Každý řádek má kód
produktu a tři celá čísla v bazických bodech (1 bazický bod = 0,01 %):

```
α = alfa_bp / 10 000
β = beta_bp / 10 000
γ = gama_bp / 10 000
```

Pro orientaci stav souboru v době extrakce (závazný je soubor):

| produkt | α | β | γ |
|---|---|---|---|
| SMISENE-A | 3,5 % | 5 % | 0,15 % |
| SMISENE-B | 4 % | 3 % | 0,2 % |
| BEZ-NAKLADU | 0 % | 0 % | 0 % |
| SMISENE-C | 9 % | 5 % | 0,1 % |

Kód produktu se hledá přesně tak, jak je zadán: rozlišují se velká a malá
písmena a nic se neořezává (`smisene-a` není `SMISENE-A`). Kdyby byl stejný
kód v katalogu víckrát, platí poslední řádek.

Hodnoty sazeb kód nijak nekontroluje (nežádá, aby byly nezáporné ani menší
než 100 %). Jediná hodnota, se kterou výpočet neskončí výsledkem, je
`β = 100 %` přesně: jmenovatel v kroku 1 je nula a výpočet skončí chybou.

### Úmrtnostní tabulka

Podle specifikace 00, soubor `data/umrtnostni-tabulka-ilustrativni.csv`.
Výpočet z ní čte jen věky `x` až `x + n − 1`, tedy nejvýše věk 84.

Specifikace předpokládá tabulku platnou podle specifikace 00. Stávající kód
tuto platnost sám nekontroluje (viz poznámky k extrakci).

## Vstupy a jejich rozsahy

| vstup | rozsah |
|---|---|
| produkt | kód, který je v katalogu nákladů (přesná shoda) |
| věk `x` | celé číslo, nejméně 18 včetně |
| doba `n` | celé číslo, nejméně 5 let včetně; `x + n` nejvýše 85 včetně |
| doba placení `m` | celé číslo od 1 včetně do `n` včetně |
| úroková míra | od 0 % včetně do 6 % včetně, s přesností na 0,01 % |
| pojistná částka `S` | nejméně 10 000,00 Kč včetně, s přesností na haléře; horní mez není |
| rok `t` (jen u rezervy) | celé číslo od 0 včetně do `n` včetně |

Jiná omezení kód nemá. Z uvedených plyne, že věk je nejvýše 80 a doba
nejvýše 67 let; samostatně se to nekontroluje.

Vstup mimo rozsah výpočet odmítne celý: nevrátí pojistné ani žádnou rezervu.

## Zaokrouhlení

- Roční brutto pojistné se zaokrouhlí na haléře, od poloviny směrem od nuly.
- Rezerva se nejdřív ořízne (záporná na nulu) a pak zaokrouhlí na haléře,
  od poloviny směrem od nuly.
- Pro nezáporné hodnoty je to totéž co „matematické zaokrouhlení“ ze
  specifikace 00. Rezerva po oříznutí záporná není. Brutto pojistné je
  s katalogem ze souboru vždy kladné; záporné by mohlo vyjít jen se sazbami,
  jaké v souboru nejsou (záporné, nebo `β` nad 100 %), a pak by se například
  −0,005 zaokrouhlilo na −0,01.
- Pozor, na rozdíl od specifikace 02: rezerva se počítá ze **zaokrouhleného**
  ročního pojistného `B`.
- Nic jiného se nezaokrouhluje. `A`, `ä`, `B_přesné` i `R_t` se počítají
  přesně.

## Co musí vždy platit

- Rezerva není v žádném roce záporná.
- `V_n = S` (ke konci pojistné doby je rezerva rovna pojistné částce).

## Kontrolní příklady

Očekávané hodnoty jsou z běhu původního kódu. Řádky rezervy, kterých se týká
změna HD-4471 (doba placení kratší než pojistná doba), přepočítal a potvrdil
pojistný matematik.

Z hlavy jdou spočítat tyto:

- **BEZ-NAKLADU, věk 30, doba 10, doba placení 1, úrok 0 %, S = 100 000.**
  Při nulovém úroku je plnění jisté a nediskontuje se, takže `A = 1`.
  Náklady jsou nulové a `ä(30, 1) = 1`, takže `B = S = 100 000,00`.
  Rok 0: `z = 1`, `R_0 = 100 000 · 1 − 100 000 · 1 = 0`.
  Roky 1 až 10: `z = 0`, `R_t = S · A = 100 000`.
- **SMISENE-B, věk 40, doba 5, doba placení 1, úrok 0 %, S = 100 000,**
  s `B = 108 242,98` z tabulky (pojistné tu vychází vyšší než pojistná
  částka). Rok 0: `z = 1`, `A = 1`, `ä(40, 1) = 1`, takže
  `ä(40, 5) = 4,980005…`, takže
  `R_0 = 100 000 + 0,002 · 100 000 · 4,980005 − 0,97 · 108 242,98 = −3 999,998965…`,
  což je záporné, tedy `V_0 = 0,00`. Roky 1 až 5: `z = 0`, zbývá
  `R_t = 100 000 + 200 · ä(40+t, 5−t)`, tedy 100 797,29; 100 598,58;
  100 399,50; 100 200,00 a 100 000,00.
- **SMISENE-A, věk 40, doba 20, doba placení 20, úrok 0 %, S = 500 000,
  rok 19,** s `B = 28 900,90` z tabulky. Zbývá jeden rok a jedna platba:
  `A(59, 1) = 1`, `z = 1`, `ä(59, 1) = 1`, takže
  `R_19 = 500 000 + 0,0015 · 500 000 − 0,95 · 28 900,90 = 500 750 − 27 455,855 = 473 294,145`.
  To je přesně polovina haléře; zaokrouhlí se směrem od nuly na
  `473 294,15`. (Zaokrouhlení poloviny k sudé číslici by dalo 473 294,14.)

Postup s mezivýsledky pro SMISENE-A, věk 40, doba 20, doba placení 20,
úrok 2,5 %, S = 1 000 000 (mezivýsledky jsou zaokrouhlené jen pro čtení):

```
A(40, 20) = 0,621117031          (odpovídá příkladu 621 117,03 ve specifikaci 01)
ä(40, 20) = 15,534201735
čitatel    = 0,621117031 + 0,035 + 0,0015 · 15,534201735 = 0,679418333
jmenovatel = 0,95 · 15,534201735                          = 14,757491648
B_přesné   = 1 000 000 · 0,679418333 / 14,757491648       = 46 038,876…
B          = 46 038,88
```

Co příklady v tabulkách hlídají:

- Řádky BEZ-NAKLADU s dobou placení 1 dávají jednorázové netto pojistné ze
  specifikace 01 (621 117,03) a s dobou placení rovnou době roční netto
  pojistné ze specifikace 02 (39 983,84; 10 576,26).
- Zaokrouhlení pojistného: u řádku SMISENE-A, věk 18, doba 5 vychází přesně
  243 723,894 999 8… (dolů na ,89); u řádku BEZ-NAKLADU, věk 35, úrok 6 %
  vychází 72 583,405 000 3… (nahoru na ,41).
- Zaokrouhlení rezervy: SMISENE-A, věk 50, rok 14 vychází přesně
  175 344,865 000 04… (nahoru na ,87); SMISENE-B, věk 30, doba 20, rok 6
  vychází 228 739,024 999 95… (dolů na ,02); SMISENE-A při úroku 0 %, rok 19
  je přesná polovina (viz výše).
- Rezerva ze zaokrouhleného pojistného: BEZ-NAKLADU, věk 40, doba 20, rok 1
  je 39 051,92 (z nezaokrouhleného pojistného by vyšlo 39 051,93 jako ve
  specifikaci 02). BEZ-NAKLADU, věk 60, doba 10, úrok 0 %, rok 0 je 0,04,
  protože pojistné 10 576,264… se zaokrouhlilo dolů (z nezaokrouhleného by
  vyšlo 0,00).
- Oříznutí: BEZ-NAKLADU, věk 40, doba 20, rok 0 má `R_0 = −0,005 86…`,
  výsledek je 0,00 (bez oříznutí by zaokrouhlení dalo −0,01). SMISENE-C,
  věk 50, má rok 1 ještě nulový (`R_1 = −8 016,33…`) a rok 2 už kladný.
- Doba placení kratší než pojistná doba: roky `m − 1`, `m` a `m + 1`
  (SMISENE-A s dobou placení 10: roky 9, 10, 11).

Výpočet: `TarifBruttoPojistne`

| produkt | věk | doba | doba placení | úrok % | pojistná částka Kč | očekáváno Kč |
|---|---|---|---|---|---|---|
| BEZ-NAKLADU | 30 | 10 | 1 | 0 | 100 000,00 | 100 000,00 |
| BEZ-NAKLADU | 40 | 20 | 1 | 2,5 | 1 000 000,00 | 621 117,03 |
| BEZ-NAKLADU | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 39 983,84 |
| BEZ-NAKLADU | 60 | 10 | 10 | 0 | 100 000,00 | 10 576,26 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 46 038,88 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 80 564,95 |
| SMISENE-A | 40 | 20 | 1 | 2,5 | 1 000 000,00 | 715 177,19 |
| SMISENE-A | 40 | 20 | 20 | 0 | 500 000,00 | 28 900,90 |
| SMISENE-B | 30 | 30 | 10 | 2 | 500 000,00 | 36 710,76 |
| SMISENE-B | 40 | 5 | 1 | 0 | 100 000,00 | 108 242,98 |
| SMISENE-C | 50 | 15 | 15 | 3 | 250 000,00 | 16 872,93 |
| SMISENE-C | 30 | 30 | 30 | 2 | 500 000,00 | 16 033,57 |
| SMISENE-B | 35 | 25 | 12 | 1,75 | 123 456,78 | 8 679,10 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 250 000 000,00 | 11 509 719,09 |
| SMISENE-A | 18 | 5 | 1 | 2,5 | 250 000,00 | 243 723,89 |
| BEZ-NAKLADU | 35 | 20 | 5 | 6 | 1 000 000,00 | 72 583,41 |
| SMISENE-A | 18 | 20 | 20 | 2,5 | 1 000 000,00 | 44 606,86 |
| SMISENE-A | 17 | 20 | 20 | 2,5 | 1 000 000,00 | ODMÍTNOUT |
| SMISENE-A | 40 | 5 | 5 | 2,5 | 1 000 000,00 | 205 655,73 |
| SMISENE-A | 40 | 4 | 4 | 2,5 | 1 000 000,00 | ODMÍTNOUT |
| SMISENE-A | 65 | 20 | 20 | 2,5 | 1 000 000,00 | 60 894,11 |
| SMISENE-A | 66 | 20 | 20 | 2,5 | 1 000 000,00 | ODMÍTNOUT |
| SMISENE-A | 65 | 21 | 20 | 2,5 | 1 000 000,00 | ODMÍTNOUT |
| SMISENE-A | 18 | 67 | 67 | 2,5 | 1 000 000,00 | 11 414,59 |
| SMISENE-A | 18 | 68 | 67 | 2,5 | 1 000 000,00 | ODMÍTNOUT |
| SMISENE-A | 80 | 5 | 5 | 2,5 | 1 000 000,00 | 234 469,40 |
| SMISENE-A | 81 | 5 | 5 | 2,5 | 1 000 000,00 | ODMÍTNOUT |
| SMISENE-A | 40 | 20 | 0 | 2,5 | 1 000 000,00 | ODMÍTNOUT |
| SMISENE-A | 40 | 20 | 21 | 2,5 | 1 000 000,00 | ODMÍTNOUT |
| SMISENE-A | 40 | 20 | 20 | 0 | 1 000 000,00 | 57 801,81 |
| SMISENE-A | 40 | 20 | 20 | -0,01 | 1 000 000,00 | ODMÍTNOUT |
| SMISENE-A | 40 | 20 | 20 | 0,01 | 1 000 000,00 | 57 749,20 |
| SMISENE-A | 40 | 20 | 20 | 6 | 1 000 000,00 | 33 773,39 |
| SMISENE-A | 40 | 20 | 20 | 6,01 | 1 000 000,00 | ODMÍTNOUT |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 10 000,00 | 460,39 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 9 999,99 | ODMÍTNOUT |
| NEZNAMY | 40 | 20 | 20 | 2,5 | 1 000 000,00 | ODMÍTNOUT |
| smisene-a | 40 | 20 | 20 | 2,5 | 1 000 000,00 | ODMÍTNOUT |

Řádky s `ODMÍTNOUT` porušují vždy právě jedno pravidlo: věk 17; doba 4;
`x + n = 86` (čtyřmi způsoby: 66 + 20, 65 + 21, 18 + 68 a 81 + 5); doba
placení 0 a doba placení o rok delší než pojistná doba; úrok −0,01 % a
6,01 %; pojistná částka 9 999,99 Kč; produkt, který v katalogu není, a
produkt zapsaný malými písmeny. Ke každému je v tabulce i poslední povolená
hodnota téhož vstupu (věk 18; doba 5; `x + n = 85`; doba placení 1 a doba
placení rovná pojistné době; úrok 0 % a 6 %; pojistná částka 10 000,00 Kč).

Výpočet: `TarifRezerva`

| produkt | věk | doba | doba placení | úrok % | pojistná částka Kč | rok | očekáváno Kč |
|---|---|---|---|---|---|---|---|
| BEZ-NAKLADU | 30 | 10 | 1 | 0 | 100 000,00 | 0 | 0,00 |
| BEZ-NAKLADU | 30 | 10 | 1 | 0 | 100 000,00 | 1 | 100 000,00 |
| BEZ-NAKLADU | 30 | 10 | 1 | 0 | 100 000,00 | 5 | 100 000,00 |
| BEZ-NAKLADU | 30 | 10 | 1 | 0 | 100 000,00 | 10 | 100 000,00 |
| BEZ-NAKLADU | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 0 | 0,00 |
| BEZ-NAKLADU | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 1 | 39 051,92 |
| BEZ-NAKLADU | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 10 | 435 548,19 |
| BEZ-NAKLADU | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 19 | 935 625,92 |
| BEZ-NAKLADU | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 20 | 1 000 000,00 |
| BEZ-NAKLADU | 60 | 10 | 10 | 0 | 100 000,00 | 0 | 0,04 |
| BEZ-NAKLADU | 60 | 10 | 10 | 0 | 100 000,00 | 1 | 9 694,01 |
| BEZ-NAKLADU | 60 | 10 | 10 | 0 | 100 000,00 | 9 | 89 423,74 |
| BEZ-NAKLADU | 60 | 10 | 10 | 0 | 100 000,00 | 10 | 100 000,00 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 0 | 0,00 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 1 | 5 418,70 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 2 | 46 797,64 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 5 | 176 935,27 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 10 | 415 792,35 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 19 | 933 372,82 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 20 | 1 000 000,00 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 0 | 0,00 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 1 | 39 106,22 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 8 | 614 320,67 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 9 | 705 525,31 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 10 | 799 291,29 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 11 | 816 959,98 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 19 | 977 109,76 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 20 | 1 000 000,00 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 12 | 835 089,54 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 5 | 354 969,10 |
| SMISENE-A | 40 | 20 | 1 | 2,5 | 1 000 000,00 | 0 | 0,00 |
| SMISENE-A | 40 | 20 | 1 | 2,5 | 1 000 000,00 | 1 | 658 304,48 |
| SMISENE-A | 40 | 20 | 1 | 2,5 | 1 000 000,00 | 2 | 672 520,52 |
| SMISENE-A | 40 | 20 | 1 | 2,5 | 1 000 000,00 | 20 | 1 000 000,00 |
| SMISENE-A | 40 | 20 | 20 | 0 | 500 000,00 | 0 | 0,00 |
| SMISENE-A | 40 | 20 | 20 | 0 | 500 000,00 | 1 | 8 217,46 |
| SMISENE-A | 40 | 20 | 20 | 0 | 500 000,00 | 18 | 446 808,08 |
| SMISENE-A | 40 | 20 | 20 | 0 | 500 000,00 | 19 | 473 294,15 |
| SMISENE-A | 40 | 20 | 20 | 0 | 500 000,00 | 20 | 500 000,00 |
| SMISENE-B | 30 | 30 | 10 | 2 | 500 000,00 | 0 | 0,00 |
| SMISENE-B | 30 | 30 | 10 | 2 | 500 000,00 | 1 | 14 362,54 |
| SMISENE-B | 30 | 30 | 10 | 2 | 500 000,00 | 9 | 315 991,23 |
| SMISENE-B | 30 | 30 | 10 | 2 | 500 000,00 | 10 | 357 344,49 |
| SMISENE-B | 30 | 30 | 10 | 2 | 500 000,00 | 11 | 363 196,40 |
| SMISENE-B | 30 | 30 | 10 | 2 | 500 000,00 | 29 | 491 196,08 |
| SMISENE-B | 30 | 30 | 10 | 2 | 500 000,00 | 30 | 500 000,00 |
| SMISENE-B | 40 | 5 | 1 | 0 | 100 000,00 | 0 | 0,00 |
| SMISENE-B | 40 | 5 | 1 | 0 | 100 000,00 | 1 | 100 797,29 |
| SMISENE-B | 40 | 5 | 1 | 0 | 100 000,00 | 5 | 100 000,00 |
| SMISENE-C | 50 | 15 | 15 | 3 | 250 000,00 | 0 | 0,00 |
| SMISENE-C | 50 | 15 | 15 | 3 | 250 000,00 | 1 | 0,00 |
| SMISENE-C | 50 | 15 | 15 | 3 | 250 000,00 | 2 | 6 879,92 |
| SMISENE-C | 50 | 15 | 15 | 3 | 250 000,00 | 14 | 226 939,16 |
| SMISENE-C | 50 | 15 | 15 | 3 | 250 000,00 | 15 | 250 000,00 |
| SMISENE-C | 30 | 30 | 30 | 2 | 500 000,00 | 3 | 0,00 |
| SMISENE-C | 30 | 30 | 30 | 2 | 500 000,00 | 4 | 10 699,95 |
| SMISENE-B | 35 | 25 | 12 | 1,75 | 123 456,78 | 0 | 0,00 |
| SMISENE-B | 35 | 25 | 12 | 1,75 | 123 456,78 | 1 | 3 114,45 |
| SMISENE-B | 35 | 25 | 12 | 1,75 | 123 456,78 | 11 | 92 139,46 |
| SMISENE-B | 35 | 25 | 12 | 1,75 | 123 456,78 | 12 | 102 000,20 |
| SMISENE-B | 35 | 25 | 12 | 1,75 | 123 456,78 | 13 | 103 467,01 |
| SMISENE-B | 35 | 25 | 12 | 1,75 | 123 456,78 | 25 | 123 456,78 |
| SMISENE-A | 50 | 30 | 30 | 3 | 500 000,00 | 14 | 175 344,87 |
| SMISENE-B | 30 | 20 | 20 | 2 | 1 000 000,00 | 6 | 228 739,02 |
| SMISENE-A | 18 | 67 | 67 | 2,5 | 1 000 000,00 | 0 | 0,00 |
| SMISENE-A | 18 | 67 | 67 | 2,5 | 1 000 000,00 | 4 | 0,00 |
| SMISENE-A | 18 | 67 | 67 | 2,5 | 1 000 000,00 | 5 | 6 787,71 |
| SMISENE-A | 18 | 67 | 67 | 2,5 | 1 000 000,00 | 66 | 966 265,90 |
| SMISENE-A | 18 | 67 | 67 | 2,5 | 1 000 000,00 | 67 | 1 000 000,00 |
| SMISENE-A | 80 | 5 | 5 | 2,5 | 1 000 000,00 | 0 | 0,00 |
| SMISENE-A | 80 | 5 | 5 | 2,5 | 1 000 000,00 | 1 | 141 622,65 |
| SMISENE-A | 80 | 5 | 5 | 2,5 | 1 000 000,00 | 4 | 754 363,83 |
| SMISENE-A | 80 | 5 | 5 | 2,5 | 1 000 000,00 | 5 | 1 000 000,00 |
| SMISENE-A | 40 | 5 | 5 | 2,5 | 1 000 000,00 | 0 | 0,00 |
| SMISENE-A | 40 | 5 | 5 | 2,5 | 1 000 000,00 | 1 | 161 158,69 |
| SMISENE-A | 40 | 5 | 5 | 2,5 | 1 000 000,00 | 5 | 1 000 000,00 |
| SMISENE-A | 40 | 20 | 20 | 6 | 1 000 000,00 | 1 | 0,00 |
| SMISENE-A | 40 | 20 | 20 | 6 | 1 000 000,00 | 2 | 23 213,77 |
| SMISENE-A | 40 | 20 | 20 | 6 | 1 000 000,00 | 20 | 1 000 000,00 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 10 000,00 | 0 | 0,00 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 10 000,00 | 1 | 54,17 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 10 000,00 | 20 | 10 000,00 |
| SMISENE-A | 17 | 20 | 20 | 2,5 | 1 000 000,00 | 0 | ODMÍTNOUT |
| SMISENE-A | 40 | 4 | 4 | 2,5 | 1 000 000,00 | 0 | ODMÍTNOUT |
| SMISENE-A | 66 | 20 | 20 | 2,5 | 1 000 000,00 | 0 | ODMÍTNOUT |
| SMISENE-A | 40 | 20 | 0 | 2,5 | 1 000 000,00 | 0 | ODMÍTNOUT |
| SMISENE-A | 40 | 20 | 21 | 2,5 | 1 000 000,00 | 0 | ODMÍTNOUT |
| SMISENE-A | 40 | 20 | 20 | -0,01 | 1 000 000,00 | 0 | ODMÍTNOUT |
| SMISENE-A | 40 | 20 | 20 | 6,01 | 1 000 000,00 | 0 | ODMÍTNOUT |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 9 999,99 | 0 | ODMÍTNOUT |
| NEZNAMY | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 0 | ODMÍTNOUT |

Řádky s `ODMÍTNOUT` jsou tytéž neplatné vstupy jako u pojistného; kontroly
vstupů jsou pro oba výpočty společné.

## Změny

- **HD-4471** (2026-12-21): správní náklady `γ` se v rezervě počítají
  s důchodem na zbývající pojistnou dobu `n − t` místo na zbývající dobu
  placení `z`. Výsledek se mění jen u rezervy, jen při době placení kratší
  než pojistná doba (`m < n`), sazbě `γ` různé od nuly a v letech před
  koncem pojištění (`t < n`). Roční brutto pojistné a rozsahy vstupů se
  nemění. Vlastnost „pro `t ≥ m` rezerva není vyšší než pojistná částka“
  byla důsledkem původního chování a ruší se (při úroku blízkém nule může
  rezerva pojistnou částku převýšit o budoucí správní náklady).
