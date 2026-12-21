# 00 – Úmrtnostní tabulka a společná pravidla

Autor: pojistný matematik
Stav: zpracováno

## Úmrtnostní tabulka

Tabulka udává pro každý celý věk `x` pravděpodobnost `q_x`, že osoba ve věku
`x` zemře do jednoho roku. V datech je uložená jako celé číslo „na 100 000“
(například 201 znamená `q_x = 0,00201`).

Pilot používá smyšlenou tabulku `data/umrtnostni-tabulka-ilustrativni.csv`
(věky 0 až 100). Všechny kontrolní příklady ve specifikacích počítají s ní.

### Pravidla pro tabulku

Tabulka je platná, když:

1. není prázdná a věky jdou od 0 po jedné bez mezer,
2. každá hodnota je mezi 0 a 100 000 včetně,
3. poslední věk má hodnotu 100 000 (smrt je jistá).

S neplatnou tabulkou se nesmí počítat. Výpočet ji musí odmítnout hned při
načtení.

## Společné značení

| značka | význam |
|---|---|
| `x` | vstupní věk pojištěného (celé roky) |
| `n` | pojistná doba v letech |
| `i` | technická úroková míra |
| `v` | diskontní faktor, `v = 1 / (1 + i)` |
| `p_x` | `1 − q_x`, pravděpodobnost přežití jednoho roku |
| `k_p_x` | pravděpodobnost, že osoba ve věku `x` přežije `k` let: `p_x · p_{x+1} · … · p_{x+k−1}`; pro `k = 0` je to 1 |
| `S` | pojistná částka |

## Společná pravidla

- Úroková míra se zadává v procentech s přesností na 0,01 % a nesmí být záporná.
- Peněžní částky se zadávají v Kč s přesností na haléře.
- Počítá se přesně (ve zlomcích), bez průběžného zaokrouhlování.
  Zaokrouhluje se až výsledek, a to tak, jak říká konkrétní specifikace.
- „Matematické zaokrouhlení“ znamená na celé haléře, od poloviny nahoru.

## Příklady platných a neplatných tabulek

Hodnoty jsou „na 100 000“, oddělené středníkem; pozice je věk od 0.

Platná data: `UmrtnostniTabulka`

| hodnoty na 100 000 | poznámka |
|---|---|
| 100 000 | jediný věk, smrt je jistá |
| 0; 100 000 | nulová úmrtnost je povolená |
| 100 000; 100 000 | hodnota 100 000 smí být i dřív než na konci |

Neplatná data: `UmrtnostniTabulka`

| hodnoty na 100 000 | proč |
|---|---|
| prázdná | tabulka nesmí být prázdná |
| 100; 200; 99 999 | poslední věk nemá hodnotu 100 000 |
| 100; 100 001; 100 000 | hodnota nad 100 000 |
| 100 001; 100 000 | hodnota nad 100 000 hned v prvním věku |
| -1; 100 000 | záporná hodnota |
| 100; -1; 100 000 | záporná hodnota uprostřed |
