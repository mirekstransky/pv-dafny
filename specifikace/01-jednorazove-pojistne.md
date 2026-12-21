# 01 – Jednorázové netto pojistné smíšeného pojištění

Autor: pojistný matematik
Stav: zpracováno

## Co se počítá

Smíšené pojištění na `n` let vyplatí pojistnou částku `S`

- na konci roku, ve kterém pojištěný zemřel, pokud zemře během pojistné doby,
- nebo na konci pojistné doby, pokud se jí dožije.

Jednorázové netto pojistné je současná hodnota tohoto plnění.

## Vzorec

Hodnota pojištění na 1 Kč pojistné částky:

```
A = součet přes k = 1 … n z  v^k · (k−1)_p_x · q_{x+k−1}     (plnění při smrti v k-tém roce)
    + v^n · n_p_x                                            (plnění při dožití)
```

Jednorázové netto pojistné:

```
JNP = S · A
```

## Vstupy a jejich rozsahy

| vstup | rozsah |
|---|---|
| věk `x` | 0 nebo více |
| doba `n` | aspoň 1 rok; `x + n` nesmí přesáhnout počet věků v tabulce (pro tabulku 0–100 tedy `x + n ≤ 101`) |
| úroková míra | 0 % nebo více |
| pojistná částka `S` | 0 Kč nebo více |

## Zaokrouhlení

Výsledek se zaokrouhlí matematicky na haléře.

## Co musí vždy platit

- Pojistné není záporné.
- Pojistné není vyšší než pojistná částka.

## Kontrolní příklady

První dva příklady jdou spočítat z hlavy:

- Věk 99, doba 1 rok: plnění je jisté a vyplatí se za rok, takže
  `JNP = S · v = 100 000 / 1,025 = 97 560,98`.
- Úrok 0 %: plnění je jisté (smrt, nebo dožití) a nediskontuje se,
  takže `JNP = S`.

Výpočet: `JednorazovePojistne`

| věk | doba | úrok % | pojistná částka Kč | očekáváno Kč |
|---|---|---|---|---|
| 99 | 1 | 2,5 | 100 000,00 | 97 560,98 |
| 60 | 10 | 0 | 100 000,00 | 100 000,00 |
| 40 | 20 | 2,5 | 1 000 000,00 | 621 117,03 |
| 30 | 30 | 2 | 500 000,00 | 282 231,10 |
| 55 | 45 | 1,5 | 250 000,00 | 170 585,52 |
| 100 | 1 | 2,5 | 100 000,00 | 97 560,98 |
| 40 | 20 | 2,5 | 0,00 | 0,00 |
| 40 | 0 | 2,5 | 100 000,00 | ODMÍTNOUT |
| 90 | 20 | 2,5 | 100 000,00 | ODMÍTNOUT |
| 100 | 2 | 2,5 | 100 000,00 | ODMÍTNOUT |
| 40 | 20 | -0,01 | 100 000,00 | ODMÍTNOUT |
| 40 | 20 | 2,5 | -0,01 | ODMÍTNOUT |

Řádky s `ODMÍTNOUT` jsou vstupy mimo povolený rozsah. Výpočet je nesmí
spočítat, musí je odmítnout. Řádek s věkem 100 a dobou 1 je naopak poslední
vstup, který se do tabulky ještě vejde.
