# 06 – Současná hodnota jistého důchodu placeného měsíčně

Autor: pojistný matematik
Stav: zpracováno

## Co se počítá

Jistý důchod (vyplácí se bez ohledu na to, zda pojištěný žije) se vyplácí
měsíčně, vždy na začátku měsíce, po dobu `n` let. Počítá se jeho současná
hodnota k počátku výplaty.

## Vzorec

Roční diskontní faktor je `v = 1 / (1 + i)`, kde `i` je technická úroková míra.

Měsíční diskontní faktor `w` je dvanáctá odmocnina z ročního faktoru:

```
w = v^(1/12)
```

Současná hodnota důchodu s měsíční splátkou `M`:

```
PV = M · ( 1 + w + w^2 + … + w^(12·n − 1) )
```

tedy součet přes `k = 0 … 12·n − 1` z `M · w^k`.

## Vstupy a jejich rozsahy

| vstup | rozsah |
|---|---|
| měsíční splátka `M` | 0 Kč nebo více |
| doba `n` | 1 až 50 let |
| úroková míra | 0 % nebo více |

## Zaokrouhlení

Výsledek se zaokrouhlí matematicky na haléře.

## Co musí vždy platit

- Současná hodnota není záporná.
- Současná hodnota není vyšší než součet všech splátek, tedy `12 · n · M`.
- Při úrokové míře 0 % se současná hodnota rovná součtu všech splátek.

## Kontrolní příklady

Z hlavy: při úroku 0 % je `w = 1`, takže `PV = 12 · n · M`.

Výpočet: `MesicniDuchod`

| měsíční splátka Kč | doba | úrok % | očekáváno Kč |
|---|---|---|---|
| 1 000,00 | 10 | 0 | 120 000,00 |
| 1 000,00 | 1 | 2,5 | 11 865,26 |
| 2 500,00 | 20 | 2,5 | 473 984,07 |
| 1 234,56 | 30 | 1,75 | 346 739,25 |
| 500,00 | 50 | 4 | 131 669,06 |
| 0,00 | 5 | 3 | 0,00 |
