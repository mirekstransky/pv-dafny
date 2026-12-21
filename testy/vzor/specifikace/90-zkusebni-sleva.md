# 90 – Zkušební výpočet: cena po slevě

Autor: testy nástroje
Stav: zkušební specifikace pro `python pv.py autotest`, není součást knihovny

## Co se počítá

Cena po slevě. Slouží jen k testům nástroje: je to nejmenší výpočet, na
kterém jde vyzkoušet celý řetězec.

## Vzorec

```
výsledek = cena · (1 − sleva)
```

## Vstupy a jejich rozsahy

| vstup | rozsah |
|---|---|
| cena | 0 Kč nebo více |
| sleva | 0 % až 100 % včetně |

## Zaokrouhlení

Výsledek se zaokrouhlí matematicky na haléře.

## Co musí vždy platit

- Výsledek není záporný.

## Kontrolní příklady

Z hlavy: 1 000 Kč se slevou 10 % je 900 Kč. Cena 0,05 Kč se slevou 50 % je
přesně 0,025 Kč, po zaokrouhlení od poloviny nahoru 0,03 Kč (dolů by bylo 0,02).

Výpočet: `ZkusebniSleva`

| cena Kč | sleva % | očekáváno Kč |
|---|---|---|
| 1 000,00 | 10 | 900,00 |
| 0,05 | 50 | 0,03 |
| 100,00 | 0 | 100,00 |
| 100,00 | 100 | 0,00 |
| 100,00 | 100,01 | ODMÍTNOUT |
| 100,00 | -0,01 | ODMÍTNOUT |
| -0,01 | 10 | ODMÍTNOUT |
