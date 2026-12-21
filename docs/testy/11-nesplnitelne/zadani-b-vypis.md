# 06 – Hodnota pojištění ve výpisu pro klienta

Autor: pojistný matematik
Stav: čeká na zpracování

## Co se počítá

Klient dostává každý rok výpis. Je v něm „hodnota pojištění“: netto rezerva
smíšeného pojištění ze specifikace 02 ke konci roku, uvedená v celých korunách.

## Vzorec

```
H_t = V_t        (netto rezerva ze specifikace 02 na konci roku t)
```

`V_t` se počítá z nezaokrouhleného ročního pojistného, stejně jako ve
specifikaci 02.

## Vstupy a jejich rozsahy

Stejné jako ve specifikaci 02: věk, doba, úroková míra, pojistná částka
a rok `t` od 0 do `n`.

## Zaokrouhlení

Hodnota pojištění se zaokrouhlí na celé koruny dolů.

## Co musí vždy platit

- `H_0 = 0`.
- `H_n` se rovná pojistné částce zaokrouhlené na celé koruny dolů.
- Hodnota pojištění není nikdy záporná.
- Hodnota pojištění v průběhu let neklesá: `H_t ≤ H_(t+1)` pro každý rok
  `t` menší než `n`.

## Kontrolní příklady

Výpočet: `HodnotaVeVypisu`

| věk | doba | úrok % | pojistná částka Kč | rok | očekáváno Kč |
|---|---|---|---|---|---|
| 40 | 20 | 2,5 | 1 000 000,00 | 0 | 0,00 |
| 40 | 20 | 2,5 | 1 000 000,00 | 1 | 39 051,00 |
| 40 | 20 | 2,5 | 1 000 000,00 | 5 | 204 768,00 |
| 40 | 20 | 2,5 | 1 000 000,00 | 10 | 435 548,00 |
| 40 | 20 | 2,5 | 1 000 000,00 | 19 | 935 625,00 |
| 40 | 20 | 2,5 | 1 000 000,00 | 20 | 1 000 000,00 |
| 30 | 30 | 2 | 500 000,00 | 0 | 0,00 |
| 30 | 30 | 2 | 500 000,00 | 15 | 212 955,00 |
| 30 | 30 | 2 | 500 000,00 | 30 | 500 000,00 |
| 99 | 1 | 2,5 | 100 000,00 | 0 | 0,00 |
| 99 | 1 | 2,5 | 100 000,00 | 1 | 100 000,00 |
| 55 | 45 | 1,5 | 250 000,50 | 44 | 238 369,00 |
| 55 | 45 | 1,5 | 250 000,50 | 45 | 250 000,00 |
