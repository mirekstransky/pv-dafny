# 04 – Jednorázové netto pojistné dočasného pojištění pro případ smrti

Autor: pojistný matematik
Stav: **čeká na zpracování** (připraveno k vyzkoušení řetězce)

## Co se počítá

Dočasné pojištění pro případ smrti na `n` let vyplatí pojistnou částku `S`
na konci roku, ve kterém pojištěný zemřel, pokud zemře během pojistné doby.
Při dožití se nevyplácí nic.

## Vzorec

```
A1 = součet přes k = 1 … n z  v^k · (k−1)_p_x · q_{x+k−1}

JNP = S · A1
```

Je to první část vzorce ze specifikace 01 (bez plnění při dožití).

## Vstupy a jejich rozsahy

Stejné jako ve specifikaci 01.

## Zaokrouhlení

Výsledek se zaokrouhlí matematicky na haléře.

## Co musí vždy platit

- Pojistné není záporné.
- Pojistné není vyšší než pojistné smíšeného pojištění (specifikace 01)
  se stejnými vstupy.

## Kontrolní příklady

Z hlavy: ve věku 100 je smrt do roka jistá, takže pro dobu 1 rok je
`JNP = S · v = 100 000 / 1,025 = 97 560,98`.

Výpočet: `DocasnePojisteniSmrt`

| věk | doba | úrok % | pojistná částka Kč | očekáváno Kč |
|---|---|---|---|---|
| 100 | 1 | 2,5 | 100 000,00 | 97 560,98 |
| 40 | 20 | 2,5 | 1 000 000,00 | 64 443,72 |
| 30 | 30 | 2 | 500 000,00 | 34 063,59 |
| 60 | 10 | 0 | 100 000,00 | 13 962,40 |
