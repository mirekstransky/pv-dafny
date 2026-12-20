# 06 – Redukce pojistné částky (převod do splaceného stavu)

Autor: pojistný matematik
Stav: **čeká na zpracování**

## Co se počítá

Smíšené pojištění ze specifikace 01 placené běžně podle specifikace 02
(ročně, předlhůtně, po celou pojistnou dobu). Klient přestane platit
pojistné. Pojištění nezaniká: pokračuje do konce původní pojistné doby `n`
jako pojištění bez dalšího placení, ale s nižší pojistnou částkou.

Počítá se redukovaná pojistná částka `S_red`, nebo se určí, že redukci
provést nelze.

Redukce se počítá k výročí pojištění, tedy ke konci roku `t`:

- `t` je počet celých let, které uplynuly od počátku pojištění (stejně jako
  `rok` ve specifikaci 03),
- pojistné za roky 1 až `t` bylo zaplaceno, pojistné splatné na začátku
  roku `t + 1` a všechna další už zaplacena nebudou,
- po redukci je pojištěnému `x + t` let a do konce pojištění zbývá `n − t` let.

Úmrtnostní tabulka a technická úroková míra jsou po redukci stejné jako
u původního pojištění.

Tato metoda nepočítá žádné náklady, poplatek za redukci, dlužné pojistné
ani podíly na zisku. Nepočítá ani rezervu po redukci.

## Vzorec

Značení: `A(x, n)` je hodnota smíšeného pojištění ze specifikace 01 pro věk `x`
a dobu `n`. `V_t` je netto rezerva ze specifikace 02 na konci roku `t` pro
původní pojištění (věk `x`, doba `n`, pojistná částka `S`).

Redukovaná částka před zaokrouhlením je taková pojistná částka, pro kterou se
jednorázové netto pojistné na zbývající dobu přesně rovná rezervě:

```
R · A(x+t, n−t) = V_t
```

Z toho:

```
R = V_t / A(x+t, n−t)
```

Jmenovatel je vždy kladný, protože plnění je jisté (smrt, nebo dožití)
a diskontní faktor je kladný.

## Pravidla

Pravidla se vyhodnocují v tomto pořadí:

1. Je-li `t` menší než 2, redukci provést nelze. Výsledek je `PRILIS-BRZY`,
   ať by částka vyšla jakákoli.
2. Jinak se spočítá `R`. Je-li `R` menší než 10 000 Kč, redukci provést
   nelze. Výsledek je `POD-MINIMEM`.
3. Jinak se redukce provede a `S_red` je `R` zaokrouhlené podle oddílu
   Zaokrouhlení.

Vyjde-li `R` přesně 10 000 Kč, redukce se provede.

## Výsledek

Výsledek je právě jedna z těchto tří možností:

| výsledek | význam |
|---|---|
| částka `S_red` v Kč | redukce se provede, nová pojistná částka je `S_red` |
| `PRILIS-BRZY` | redukci provést nelze, pojištění trvá méně než dva roky |
| `POD-MINIMEM` | redukci provést nelze, redukovaná částka by byla nižší než 10 000 Kč |

V tabulce kontrolních příkladů je ve sloupci „očekáváno Kč“ buď částka,
nebo jeden z těchto dvou kódů.

## Vstupy a jejich rozsahy

| vstup | rozsah |
|---|---|
| věk `x` | 0 nebo více |
| doba `n` | aspoň 1 rok; `x + n` nesmí přesáhnout počet věků v tabulce |
| úroková míra | 0 % nebo více |
| pojistná částka `S` | 0 Kč nebo více |
| rok `t` | 0 až `n − 1` |

Věk, doba, úroková míra a pojistná částka jsou údaje původního pojištění,
stejné jako ve specifikacích 01 a 02.

Rok `t = n` není platný vstup. Na konci pojistné doby se vyplácí plnění při
dožití, žádná zbývající doba není a není co redukovat. Takový vstup se musí
odmítnout stejně jako věk mimo tabulku. Neplatný vstup není totéž co výsledek
`PRILIS-BRZY` nebo `POD-MINIMEM`: ty jsou řádnou odpovědí na platný vstup.

Roky 0 a 1 platným vstupem jsou, výsledek je pro ně `PRILIS-BRZY`.

## Zaokrouhlení

- Redukovaná částka se zaokrouhlí na celé koruny **dolů**. Nejde tedy
  o matematické zaokrouhlení. Důvod: po zaokrouhlení nahoru by rezerva na
  novou částku nestačila.
- Pozor: `R` se počítá z **nezaokrouhlené** rezervy `V_t`, a ta
  z **nezaokrouhleného** ročního pojistného `P`. Hodnoty zaokrouhlené na
  haléře podle specifikace 02 se do tohoto výpočtu nedosazují.
- S minimem 10 000 Kč se porovnává `R` před zaokrouhlením.
- Výsledná částka je v celých korunách (v tabulce příkladů končí vždy na
  `,00`). V této podobě se předává dál jako nová pojistná částka pojištění.

## Co musí vždy platit

- Je-li `t` menší než 2, je výsledek vždy `PRILIS-BRZY`.
- Je-li redukce provedena, je `S_red` v celých korunách a je aspoň 10 000 Kč.
- Je-li redukce provedena, je `S_red` nižší než původní pojistná částka `S`.
- Je-li redukce provedena, rezerva na novou částku stačí:
  `S_red · A(x+t, n−t)` není vyšší než `V_t` (porovnávají se nezaokrouhlené
  hodnoty).
- Je-li redukce provedena, zaokrouhlení nevzalo klientovi celou korunu:
  `(S_red + 1 Kč) · A(x+t, n−t)` je vyšší než `V_t`.
- Výsledek `POD-MINIMEM` nastane právě tehdy, když `t` je aspoň 2 a `R` je
  menší než 10 000 Kč. Vyšlo by to stejně, kdyby se s minimem porovnávala
  částka zaokrouhlená na koruny dolů.

## Kontrolní příklady

Z hlavy nebo ze zveřejněných hodnot ve specifikacích 01 a 02:

- Zbývá jeden rok (`t = n − 1`): `A(x+t, 1) = v` a `V_t = S · v − P`, takže
  `R = S − P · (1 + i)`. Pro věk 40, dobu 20, úrok 2,5 % a částku
  1 000 000 Kč je `P = 39 983,84` (specifikace 02), tedy
  `R = 1 000 000 − 39 983,84 · 1,025 = 959 016,56` a po zaokrouhlení dolů
  `959 016`. Matematické zaokrouhlení by dalo 959 017, to je špatně.
- Úrok 0 %: plnění je jisté a nediskontuje se, `A = 1`, takže redukovaná
  částka před zaokrouhlením se rovná rezervě.
- Věk 30, doba 30, úrok 2,5 %, rok 10: po redukci je pojištěnému 40 let
  a zbývá 20 let, takže jmenovatel je `A(40, 20) = 0,62111703` z třetího
  příkladu specifikace 01.
- V roce 1 by pro částku 1 000 000 Kč vyšlo `R = 61 410,79`, tedy nad
  minimem. Výsledek je přesto `PRILIS-BRZY`.
- Dvojice příkladů lišící se o jeden haléř pojistné částky (82 379,83
  a 82 379,82; 142 743,46 a 142 743,45) leží těsně nad a těsně pod
  minimem: `R` je 10 000,001 a 9 999,99995, respektive 10 000,0002
  a 9 999,9995.

Příklady, které odhalí nesprávné dosazení zaokrouhlených hodnot:

- Věk 60, doba 10, úrok 0 %, rok 2 a věk 25, doba 40, úrok 2 %, rok 3:
  se zaokrouhleným ročním pojistným by vyšlo o korunu víc (19 412 a 10 410).
- Věk 40, doba 20, částka 900 000 Kč, rok 15 (`R = 709 074,9987`):
  s rezervou zaokrouhlenou na haléře by vyšlo 709 075.
- Věk 30, doba 30, úrok 2 %, částka 100 000 Kč, rok 16 (`R = 60 029,0017`):
  s rezervou zaokrouhlenou na haléře by vyšlo 60 028.

Výpočet: `RedukovanaPojistnaCastka`

| věk | doba | úrok % | pojistná částka Kč | rok | očekáváno Kč |
|---|---|---|---|---|---|
| 40 | 20 | 2,5 | 1 000 000,00 | 0 | PRILIS-BRZY |
| 40 | 20 | 2,5 | 1 000 000,00 | 1 | PRILIS-BRZY |
| 40 | 20 | 2,5 | 1 000 000,00 | 2 | 121 388,00 |
| 40 | 20 | 2,5 | 1 000 000,00 | 5 | 293 070,00 |
| 40 | 20 | 2,5 | 1 000 000,00 | 10 | 554 034,00 |
| 40 | 20 | 2,5 | 1 000 000,00 | 19 | 959 016,00 |
| 30 | 30 | 2,5 | 500 000,00 | 10 | 206 156,00 |
| 30 | 30 | 2 | 500 000,00 | 15 | 283 955,00 |
| 30 | 30 | 2 | 500 000,00 | 29 | 487 039,00 |
| 60 | 10 | 0 | 100 000,00 | 2 | 19 411,00 |
| 60 | 10 | 0 | 100 000,00 | 5 | 48 838,00 |
| 55 | 45 | 1,5 | 250 000,00 | 2 | 18 608,00 |
| 55 | 45 | 1,5 | 250 000,00 | 44 | 241 944,00 |
| 98 | 3 | 2,5 | 100 000,00 | 2 | 54 807,00 |
| 0 | 101 | 3 | 2 000 000,00 | 50 | 1 647 102,00 |
| 0 | 101 | 3 | 2 000 000,00 | 100 | 1 992 119,00 |
| 40 | 3 | 2,5 | 50 000,00 | 2 | 33 707,00 |
| 40 | 2 | 2,5 | 50 000,00 | 1 | PRILIS-BRZY |
| 40 | 1 | 2,5 | 50 000,00 | 0 | PRILIS-BRZY |
| 40 | 20 | 2,5 | 100 000,00 | 1 | PRILIS-BRZY |
| 25 | 40 | 2 | 100 000,00 | 2 | POD-MINIMEM |
| 25 | 40 | 2 | 100 000,00 | 3 | 10 409,00 |
| 40 | 20 | 2,5 | 82 379,83 | 2 | 10 000,00 |
| 40 | 20 | 2,5 | 82 379,82 | 2 | POD-MINIMEM |
| 25 | 40 | 2 | 142 743,46 | 2 | 10 000,00 |
| 25 | 40 | 2 | 142 743,45 | 2 | POD-MINIMEM |
| 40 | 20 | 2,5 | 0,00 | 5 | POD-MINIMEM |
| 40 | 20 | 2,5 | 900 000,00 | 15 | 709 074,00 |
| 30 | 30 | 2 | 100 000,00 | 16 | 60 029,00 |
