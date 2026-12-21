# 05 – Brutto pojistné a zillmerovaná rezerva při zkrácené době placení

Autor: pojistný matematik
Stav: zpracováno

## Co se počítá

Smíšené pojištění ze specifikace 01 na `n` let, u kterého se pojistné platí
ročně předlhůtně jen prvních `m` let (`m` nejvýše `n`). Do pojistného se
započítávají náklady pojišťovny.

Počítá se:

1. roční brutto pojistné `B`,
2. zillmerovaná brutto rezerva `V_t` na konci každého roku `t = 0 … n`.

## Náklady

| značka | druh nákladů | z čeho se počítá | kdy vzniká |
|---|---|---|---|
| `α` | počáteční | podíl z pojistné částky `S` | jednorázově na počátku pojištění |
| `β` | inkasní | podíl z brutto pojistného `B` | při každé platbě pojistného, tedy `m`-krát |
| `γ` | správní | podíl z pojistné částky `S` | na začátku každého roku po celou pojistnou dobu `n`, tedy i po skončení placení pojistného |

## Katalog nákladů

Parametry nákladů se berou z katalogu `data/katalog-nakladu.csv` podle kódu
produktu. Hodnoty jsou v bazických bodech (1 bod = 0,01 %).

### Pravidla pro katalog

1. Každý kód produktu je v katalogu nejvýše jednou. Kódy se porovnávají
   přesně, znak po znaku (záleží na velikosti písmen).
2. `α` a `γ` jsou mezi 0 % a 100 % včetně.
3. `β` je aspoň 0 % a ostře menší než 100 %.
4. Hodnoty jsou celé bazické body.

Neplatný katalog se musí odmítnout hned při načtení, stejně jako neplatná
úmrtnostní tabulka. S produktem, který v katalogu není, se nesmí počítat.

## Vzorce

Značení: `A(x, n)` je hodnota smíšeného pojištění ze specifikace 01 pro věk `x`
a dobu `n`. `ä(x, k)` je důchod ze specifikace 02 pro věk `x` a `k` let;
pro `k = 0` je `ä(x, 0) = 0`.

Princip ekvivalence (současná hodnota pojistného = současná hodnota plnění
a všech nákladů):

```
B · ä(x, m) = S · A(x, n) + α · S + β · B · ä(x, m) + γ · S · ä(x, n)
```

Z toho roční brutto pojistné:

```
B = S · ( A(x, n) + α + γ · ä(x, n) ) / ( (1 − β) · ä(x, m) )
```

Rezerva před zastropením na konci roku `t`: budoucí plnění a budoucí správní
náklady minus budoucí pojistné snížené o inkasní náklady. Zbývající doba
placení je `z = m − t` pro `t < m`, jinak `z = 0`.

```
W_t = S · A(x+t, n−t) + γ · S · ä(x+t, n−t) − (1 − β) · B · ä(x+t, z)
```

V prvních letech vychází `W_t` záporně (neumořené počáteční náklady).
Zillmerovaná rezerva se proto zdola zastropí nulou:

```
V_t = max(0, W_t)
```

## Vstupy a jejich rozsahy

| vstup | rozsah |
|---|---|
| produkt | kód z katalogu nákladů |
| věk `x` | 0 nebo více |
| doba `n` | aspoň 1 rok; `x + n` nesmí přesáhnout počet věků v tabulce |
| doba placení `m` | aspoň 1 rok, nejvýše `n` |
| úroková míra | 0 % nebo více |
| pojistná částka `S` | 0 Kč nebo více |
| rok `t` | 0 až `n` |

## Zaokrouhlení

- Brutto pojistné se zaokrouhlí matematicky na haléře.
- Rezerva se počítá z **nezaokrouhleného** brutto pojistného.
- Rezerva se nejdřív zastropí nulou a pak zaokrouhlí matematicky na haléře.

## Co musí vždy platit

- Brutto pojistné není nižší než netto pojistné pro tutéž dobu placení,
  tedy než `S · A(x, n) / ä(x, m)` (porovnávají se nezaokrouhlené hodnoty).
- Při nulových nákladech (`α = β = γ = 0`) a `m = n` se brutto pojistné
  rovná ročnímu netto pojistnému ze specifikace 02.
- Rezerva není záporná.
- `V_0 = 0`.
- `V_n = S`.

## Kontrolní příklady

Z hlavy:

- Produkt `BEZ-NAKLADU` s `m = n` musí dát stejné hodnoty jako specifikace 02.
- V roce 0 je `W_0 = −α · S`, tedy záporné nebo nula, a rezerva je 0.
- V roce `n` je rezerva rovna pojistné částce.

Výpočet: `BruttoPojistne`

| produkt | věk | doba | doba placení | úrok % | pojistná částka Kč | očekáváno Kč |
|---|---|---|---|---|---|---|
| BEZ-NAKLADU | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 39 983,84 |
| BEZ-NAKLADU | 99 | 1 | 1 | 2,5 | 100 000,00 | 97 560,98 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 46 038,88 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 80 564,95 |
| SMISENE-B | 30 | 30 | 15 | 2 | 500 000,00 | 25 764,75 |
| SMISENE-B | 55 | 45 | 1 | 1,5 | 250 000,00 | 197 250,46 |
| SMISENE-C | 25 | 40 | 40 | 2 | 800 000,00 | 18 418,98 |

Výpočet: `ZillmerovaRezerva`

| produkt | věk | doba | doba placení | úrok % | pojistná částka Kč | rok | očekáváno Kč |
|---|---|---|---|---|---|---|---|
| BEZ-NAKLADU | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 0 | 0,00 |
| BEZ-NAKLADU | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 1 | 39 051,93 |
| BEZ-NAKLADU | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 10 | 435 548,20 |
| BEZ-NAKLADU | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 20 | 1 000 000,00 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 0 | 0,00 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 1 | 5 418,75 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 2 | 46 797,69 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 5 | 176 935,31 |
| SMISENE-A | 40 | 20 | 20 | 2,5 | 1 000 000,00 | 20 | 1 000 000,00 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 0 | 0,00 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 1 | 39 106,22 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 2 | 115 093,95 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 9 | 705 525,31 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 10 | 799 291,29 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 11 | 816 959,98 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 15 | 892 468,33 |
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 20 | 1 000 000,00 |
| SMISENE-B | 30 | 30 | 15 | 2 | 500 000,00 | 0 | 0,00 |
| SMISENE-B | 30 | 30 | 15 | 2 | 500 000,00 | 1 | 3 520,55 |
| SMISENE-B | 30 | 30 | 15 | 2 | 500 000,00 | 15 | 387 733,35 |
| SMISENE-B | 30 | 30 | 15 | 2 | 500 000,00 | 16 | 394 163,20 |
| SMISENE-B | 30 | 30 | 15 | 2 | 500 000,00 | 30 | 500 000,00 |
| SMISENE-B | 55 | 45 | 1 | 1,5 | 250 000,00 | 0 | 0,00 |
| SMISENE-B | 55 | 45 | 1 | 1,5 | 250 000,00 | 1 | 183 118,07 |
| SMISENE-B | 55 | 45 | 1 | 1,5 | 250 000,00 | 45 | 250 000,00 |
| SMISENE-C | 25 | 40 | 40 | 2 | 800 000,00 | 0 | 0,00 |
| SMISENE-C | 25 | 40 | 40 | 2 | 800 000,00 | 1 | 0,00 |
| SMISENE-C | 25 | 40 | 40 | 2 | 800 000,00 | 2 | 0,00 |
| SMISENE-C | 25 | 40 | 40 | 2 | 800 000,00 | 3 | 0,00 |
| SMISENE-C | 25 | 40 | 40 | 2 | 800 000,00 | 4 | 0,00 |
| SMISENE-C | 25 | 40 | 40 | 2 | 800 000,00 | 5 | 4 989,64 |
| SMISENE-C | 25 | 40 | 40 | 2 | 800 000,00 | 6 | 21 257,02 |
| SMISENE-C | 25 | 40 | 40 | 2 | 800 000,00 | 40 | 800 000,00 |

Vstupy, které se musí odmítnout:

Výpočet: `BruttoPojistne`

| produkt | věk | doba | doba placení | úrok % | pojistná částka Kč | očekáváno Kč |
|---|---|---|---|---|---|---|
| NEEXISTUJE | 40 | 20 | 20 | 2,5 | 1 000 000,00 | ODMÍTNOUT |
| SMISENE-A | 40 | 20 | 0 | 2,5 | 1 000 000,00 | ODMÍTNOUT |
| SMISENE-A | 40 | 20 | 21 | 2,5 | 1 000 000,00 | ODMÍTNOUT |
| SMISENE-A | 90 | 20 | 10 | 2,5 | 1 000 000,00 | ODMÍTNOUT |

Výpočet: `ZillmerovaRezerva`

| produkt | věk | doba | doba placení | úrok % | pojistná částka Kč | rok | očekáváno Kč |
|---|---|---|---|---|---|---|---|
| SMISENE-A | 40 | 20 | 10 | 2,5 | 1 000 000,00 | 21 | ODMÍTNOUT |

Katalogy, které jsou platné a neplatné. Řádek katalogu je
`kód;α;β;γ` v bazických bodech, víc řádků odděluje lomítko.

Platná data: `KatalogNakladu`

| řádky katalogu | poznámka |
|---|---|
| X;10000;0;10000 | α i γ smí být přesně 100 % |
| X;0;9999;0 | β smí být těsně pod 100 % |
| A;1;2;3 / B;1;2;3 | dva produkty se stejnými náklady |

Neplatná data: `KatalogNakladu`

| řádky katalogu | proč |
|---|---|
| A;350;500;15 / A;400;300;20 | kód produktu je v katalogu dvakrát |
| B;1;2;3 / A;350;500;15 / A;400;300;20 | duplicita až na dalších řádcích |
| X;10001;0;0 | α nad 100 % |
| X;0;10000;0 | β rovno 100 % |
| X;0;0;10001 | γ nad 100 % |
| X;-1;0;0 | záporné α |
| X;0;-1;0 | záporné β |
| X;0;0;-1 | záporné γ |
| X;10001;0;0 / B;1;2;3 | neplatný je hned první řádek |
| B;1;2;3 / X;0;10000;0 | neplatný je až druhý řádek |
