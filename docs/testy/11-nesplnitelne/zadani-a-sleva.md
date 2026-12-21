# 06 – Roční pojistné podle sazby se slevou za pojistnou částku

Autor: pojistný matematik
Stav: čeká na zpracování

## Co se počítá

Roční pojistné rizikového připojištění se určuje sazbou na každých 1 000 Kč
pojistné částky. Při vyšší pojistné částce má klient nárok na slevu.

## Sleva za pojistnou částku

| pojistná částka `S` | sleva |
|---|---|
| méně než 500 000 Kč | 0 % |
| 500 000 Kč nebo více, ale méně než 1 000 000 Kč | 3 % |
| 1 000 000 Kč nebo více | 5 % |

## Vzorec

```
B = (S / 1 000) · r · (1 − sleva)
```

kde `r` je sazba v Kč na 1 000 Kč pojistné částky a `sleva` se určí podle
tabulky výše.

## Vstupy a jejich rozsahy

| vstup | rozsah |
|---|---|
| pojistná částka `S` | 0 Kč nebo více, s přesností na haléře |
| sazba `r` | 0 Kč nebo více, s přesností na haléře |

## Zaokrouhlení

Výsledek se zaokrouhlí matematicky na haléře.

## Co musí vždy platit

- Pojistné není záporné.
- Pojistné není vyšší než pojistné bez slevy, tedy než `(S / 1 000) · r`
  zaokrouhlené stejným způsobem.
- Vyšší pojistná částka nikdy neznamená nižší pojistné: pro stejnou sazbu
  a `S1 ≤ S2` platí `B(S1) ≤ B(S2)`.

## Kontrolní příklady

Výpočet: `PojistneSeSlevou`

| pojistná částka Kč | sazba Kč | očekáváno Kč |
|---|---|---|
| 400 000,00 | 3,50 | 1 400,00 |
| 500 000,00 | 3,50 | 1 697,50 |
| 750 000,00 | 3,50 | 2 546,25 |
| 1 000 000,00 | 3,50 | 3 325,00 |
| 2 000 000,00 | 3,50 | 6 650,00 |
| 123 456,78 | 12,34 | 1 523,46 |
| 0,00 | 3,50 | 0,00 |
| 800 000,00 | 0,00 | 0,00 |
