# 02 – Běžné netto pojistné a netto rezerva smíšeného pojištění

Autor: pojistný matematik
Stav: zpracováno

## Co se počítá

Pro smíšené pojištění ze specifikace 01 placené běžně (ročně, předlhůtně,
po celou pojistnou dobu):

1. roční netto pojistné `P`,
2. netto rezervu `V_t` na konci každého roku `t = 0 … n`.

## Vzorce

Důchod 1 Kč placený na začátku každého roku, dokud pojištěný žije,
nejdéle `n` let:

```
ä = součet přes k = 0 … n−1 z  v^k · k_p_x
```

Roční netto pojistné (princip ekvivalence – současná hodnota pojistného
se rovná současné hodnotě plnění):

```
P = S · A / ä
```

kde `A` je hodnota pojištění ze specifikace 01 pro věk `x` a dobu `n`.

Netto rezerva na konci roku `t`, prospektivně (budoucí plnění minus budoucí
pojistné, obojí pro osobu ve věku `x + t` a zbývající dobu `n − t`):

```
V_t = S · A(x+t, n−t)  −  P · ä(x+t, n−t)
```

## Vstupy a jejich rozsahy

Stejné jako ve specifikaci 01. Navíc rok `t` je celé číslo od 0 do `n`.

## Zaokrouhlení

- Roční pojistné se zaokrouhlí matematicky na haléře.
- Rezerva se zaokrouhlí matematicky na haléře.
- Pozor: rezerva se počítá z **nezaokrouhleného** ročního pojistného.

## Co musí vždy platit

- `V_0 = 0` (na počátku se plnění a pojistné rovnají).
- `V_n = S` (na konci pojistné doby je rezerva rovna pojistné částce).

## Kontrolní příklady

Z hlavy: pro dobu 1 rok je `ä = 1`, takže `P = S · A = S · v`.

Výpočet: `RocniPojistne`

| věk | doba | úrok % | pojistná částka Kč | očekáváno Kč |
|---|---|---|---|---|
| 99 | 1 | 2,5 | 100 000,00 | 97 560,98 |
| 60 | 10 | 0 | 100 000,00 | 10 576,26 |
| 40 | 20 | 2,5 | 1 000 000,00 | 39 983,84 |
| 30 | 30 | 2 | 500 000,00 | 12 706,00 |
| 55 | 45 | 1,5 | 250 000,00 | 7 936,11 |

Výpočet: `Rezerva`

| věk | doba | úrok % | pojistná částka Kč | rok | očekáváno Kč |
|---|---|---|---|---|---|
| 40 | 20 | 2,5 | 1 000 000,00 | 0 | 0,00 |
| 40 | 20 | 2,5 | 1 000 000,00 | 1 | 39 051,93 |
| 40 | 20 | 2,5 | 1 000 000,00 | 5 | 204 768,42 |
| 40 | 20 | 2,5 | 1 000 000,00 | 10 | 435 548,20 |
| 40 | 20 | 2,5 | 1 000 000,00 | 19 | 935 625,92 |
| 40 | 20 | 2,5 | 1 000 000,00 | 20 | 1 000 000,00 |
| 30 | 30 | 2 | 500 000,00 | 0 | 0,00 |
| 30 | 30 | 2 | 500 000,00 | 15 | 212 955,92 |
| 30 | 30 | 2 | 500 000,00 | 30 | 500 000,00 |
| 99 | 1 | 2,5 | 100 000,00 | 0 | 0,00 |
| 99 | 1 | 2,5 | 100 000,00 | 1 | 100 000,00 |
