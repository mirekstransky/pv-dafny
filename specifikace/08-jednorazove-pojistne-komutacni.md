# 08 – Jednorázové pojistné přes zaokrouhlená komutační čísla

Autor: pojistný matematik
Stav: čeká na zpracování

## Co se počítá

Starší systémy nepočítají jednorázové netto pojistné smíšeného pojištění
přímo ze sumy jako specifikace 01, ale z tabulky komutačních čísel. Ta jsou
v tabulce uložená zaokrouhlená na 6 desetinných míst. Výsledek se proto od
přesného výpočtu může o něco lišit.

Tato metoda počítá přesně tak, jak počítá tabulka komutačních čísel, aby
výsledek seděl na haléř se starším systémem.

Výsledek je částka v Kč, nebo kód `NELZE`, když komutační číslo, kterým se
dělí, vyjde po zaokrouhlení nula.

## Vzorec

Počet žijících (nezaokrouhluje se):

```
l_0 = 100 000
l_{k+1} = l_k · (1 − q_k)
```

Komutační čísla, každé zaokrouhlené na 6 desetinných míst:

```
D_k = zaokrouhleno( l_k · v^k )
C_k = zaokrouhleno( l_k · q_k · v^(k+1) )
```

`D_k` je potřeba pro `k` od 0 do počtu věků v tabulce (pro tabulku 0–100
tedy až `D_101`; `l_101` je 0, protože poslední `q` je 1). `C_k` je potřeba
pro věky v tabulce.

Hodnota pojištění na 1 Kč pojistné částky:

```
A = ( C_x + C_{x+1} + … + C_{x+n−1} + D_{x+n} ) / D_x
```

Sčítají se už zaokrouhlená čísla `C_k`. Součet se znovu nezaokrouhluje.

Jednorázové pojistné:

```
JNP = S · A
```

Když je `D_x` po zaokrouhlení rovno 0, dělit nejde a výsledek je `NELZE`.

## Vstupy a jejich rozsahy

Stejné jako ve specifikaci 01:

| vstup | rozsah |
|---|---|
| věk `x` | 0 nebo více |
| doba `n` | aspoň 1 rok; `x + n` nesmí přesáhnout počet věků v tabulce (pro tabulku 0–100 tedy `x + n ≤ 101`) |
| úroková míra | 0 % nebo více |
| pojistná částka `S` | 0 Kč nebo více |

`NELZE` není odmítnutí vstupu. Je to řádný výsledek pro platný vstup.

## Zaokrouhlení

Tady se na rozdíl od společného pravidla ve specifikaci 00 zaokrouhluje
i uprostřed výpočtu:

- Každé `D_k` a každé `C_k` se zaokrouhlí zvlášť na 6 desetinných míst,
  od poloviny nahoru (0,0000005 se zaokrouhlí na 0,000001).
- `l_k`, `v^k`, součet a podíl `A` se nezaokrouhlují.
- `JNP` se zaokrouhlí matematicky na haléře.

## Co musí vždy platit

- Výsledek je `NELZE` právě tehdy, když je zaokrouhlené `D_x` rovno 0.
- Když výsledek není `NELZE`, pojistné není záporné.
- Když je zaokrouhlené `D_x` aspoň 1, liší se výsledek od jednorázového
  pojistného podle specifikace 01 (pro stejné vstupy, obojí zaokrouhlené
  na haléře) nejvýš o `S · (n + 2) / 2 000 000` plus 1 haléř.

## Kontrolní příklady

Z hlavy: věk 0, doba 1 rok, úrok 2,5 %, částka 100 000 Kč. `q_0 = 0,00054`.

- `D_0 = 100 000` (přesně, nic se nezaokrouhluje),
- `C_0 = 100 000 · 0,00054 / 1,025 = 52,6829268…`, po zaokrouhlení `52,682927`,
- `l_1 = 99 946`, `D_1 = 99 946 / 1,025 = 97 508,2926829…`, po zaokrouhlení `97 508,292683`,
- `A = (52,682927 + 97 508,292683) / 100 000 = 0,9756097561`,
- `JNP = 97 560,98`.

U běžných vstupů (velké `D_x`) vychází totéž co ve specifikaci 01. Rozdíl
se projeví u vysokých věků a vysokých úrokových měr, kde je `D_x` malé:

- Věk 95, doba 5, úrok 8 %: `D_95 = 5,360098`. Vychází 793 274,49;
  přesný výpočet podle specifikace 01 dává 793 274,36.
- Věk 84, doba 4, úrok 15 %, částka 2 500 000 Kč: `D_84 = 0,317333`.
  Vychází 1 546 443,33. Kdyby se zaokrouhlil až součet `C_k`, vyšlo by
  1 546 427,57; kdyby se `C_k` nezaokrouhlovala vůbec, 1 546 430,82;
  při zaokrouhlení dolů 1 546 416,69. To vše je špatně.
- Věk 99, doba 1, úrok 25 %: `D_99 = 0,000001`, `C_99` i `D_100` se
  zaokrouhlí na 0, takže vychází 0,00. Je to správný výsledek této metody,
  i když přesný výpočet dává 80 000,00.
- Věk 100, doba 1, úrok 25 %: `D_100` se zaokrouhlí na 0, výsledek je `NELZE`.

Výpočet: `JednorazovePojistneKomutacni`

| věk | doba | úrok % | pojistná částka Kč | očekáváno Kč |
|---|---|---|---|---|
| 0 | 1 | 2,5 | 100 000,00 | 97 560,98 |
| 40 | 20 | 2,5 | 1 000 000,00 | 621 117,03 |
| 30 | 30 | 2 | 500 000,00 | 282 231,10 |
| 60 | 10 | 0 | 100 000,00 | 100 000,00 |
| 0 | 101 | 2,5 | 1 000 000,00 | 161 279,71 |
| 100 | 1 | 2,5 | 100 000,00 | 97 560,98 |
| 40 | 20 | 2,5 | 0,00 | 0,00 |
| 95 | 5 | 8 | 1 000 000,00 | 793 274,49 |
| 65 | 11 | 15 | 10 000 000,00 | 2 673 690,97 |
| 76 | 17 | 15 | 1 000 000,00 | 297 735,94 |
| 84 | 4 | 15 | 2 500 000,00 | 1 546 443,33 |
| 92 | 9 | 15 | 1 000 000,00 | 584 742,27 |
| 70 | 10 | 25 | 100 000,00 | 17 434,21 |
| 99 | 1 | 25 | 100 000,00 | 0,00 |
| 60 | 10 | 50 | 100 000,00 | 0,00 |
| 100 | 1 | 25 | 100 000,00 | NELZE |
| 99 | 1 | 50 | 100 000,00 | NELZE |
| 40 | 0 | 2,5 | 100 000,00 | ODMÍTNOUT |
| 90 | 20 | 2,5 | 100 000,00 | ODMÍTNOUT |
| 100 | 2 | 2,5 | 100 000,00 | ODMÍTNOUT |
| 40 | 20 | -0,01 | 100 000,00 | ODMÍTNOUT |
| 40 | 20 | 2,5 | -0,01 | ODMÍTNOUT |

Protipříklad: `JednorazovePojistneKomutacni`

| věk | doba | úrok % | pojistná částka Kč | nesprávný výsledek Kč | proč |
|---|---|---|---|---|---|
| 95 | 5 | 8 | 1 000 000,00 | 793 274,36 | přesný výpočet bez mezizaokrouhlení |
| 84 | 4 | 15 | 2 500 000,00 | 1 546 427,57 | zaokrouhlen až součet `C_k` |
| 84 | 4 | 15 | 2 500 000,00 | 1 546 430,82 | `C_k` nezaokrouhlena |
| 84 | 4 | 15 | 2 500 000,00 | 1 546 416,69 | zaokrouhlení dolů |
| 99 | 1 | 25 | 100 000,00 | 80 000,00 | přesný výpočet bez mezizaokrouhlení |
