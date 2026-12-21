# 09 – Současná hodnota dočasného důchodu placeného ročně předem

Autor: pojistný matematik
Stav: čeká na zpracování

## Co se počítá

Dočasný důchod vyplácí částku `D` na začátku každého roku, dokud pojištěný
žije, nejdéle `n` let. Výsledek je současná hodnota všech těchto výplat.

## Vzorec

```
ä = součet přes k = 0 … n−1 z  v^k · k_p_x

PV = D · ä
```

Je to tentýž důchod `ä`, kterým se ve specifikaci 02 dělí při výpočtu
ročního pojistného.

## Vstupy a jejich rozsahy

| vstup | rozsah |
|---|---|
| věk `x` | 0 nebo více |
| doba `n` | aspoň 1 rok; `x + n` nesmí přesáhnout počet věků v tabulce (pro tabulku 0–100 tedy `x + n ≤ 101`) |
| úroková míra | 0 % nebo více |
| roční důchod `D` | 0 Kč nebo více |

## Zaokrouhlení

Výsledek se zaokrouhlí matematicky na haléře. Důchod `ä` se nezaokrouhluje.

## Co musí vždy platit

- Současná hodnota není nižší než jedna roční výplata `D` (první výplata
  je jistá a nediskontuje se).
- Současná hodnota není vyšší než `n · D` (víc než `n` výplat nebude).

## Kontrolní příklady

Z hlavy:

- Doba 1 rok: vyplatí se jen první, jistá výplata, takže `PV = D`.
- Věk 99, doba 2, úrok 2,5 %: `q_99 = 0,3197`, takže
  `ä = 1 + (1 − 0,3197) / 1,025 = 1,663707…` a `PV = 12 000 · ä = 19 964,49`.

Výpočet: `DocasnyDuchod`

| věk | doba | úrok % | roční důchod Kč | očekáváno Kč |
|---|---|---|---|---|
| 100 | 1 | 2,5 | 12 000,00 | 12 000,00 |
| 99 | 2 | 2,5 | 12 000,00 | 19 964,49 |
| 60 | 10 | 0 | 12 000,00 | 113 461,61 |
| 65 | 20 | 2,5 | 120 000,00 | 1 538 277,65 |
| 40 | 25 | 2 | 60 000,00 | 1 145 628,63 |
| 0 | 101 | 2,5 | 1 000,00 | 34 387,53 |
| 65 | 20 | 2,5 | 0,00 | 0,00 |
| 30 | 5 | 15 | 3 333,33 | 12 824,12 |
| 65 | 36 | 1,5 | 76 543,21 | 1 220 617,45 |
| 65 | 0 | 2,5 | 12 000,00 | ODMÍTNOUT |
| 65 | 37 | 2,5 | 12 000,00 | ODMÍTNOUT |
| 100 | 2 | 2,5 | 12 000,00 | ODMÍTNOUT |
| 65 | 20 | -0,01 | 12 000,00 | ODMÍTNOUT |
| 65 | 20 | 2,5 | -0,01 | ODMÍTNOUT |
