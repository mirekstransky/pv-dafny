# 03 – Odkupné a rozpad pojistného do splátek

Autor: pojistný matematik
Stav: zpracováno

## Odkupné

Odkupné je částka vyplacená při předčasném ukončení pojištění. Vychází
z rezervy snížené o srážku.

### Pravidla

1. `rok` je počet celých let, které uplynuly od počátku pojištění.
2. V prvních dvou letech (`rok` 0 a 1) je odkupné nula.
3. Je-li rezerva nulová nebo záporná, je odkupné nula.
4. Jinak `odkupné = rezerva · (1 − srážka)`.

### Vstupy a jejich rozsahy

| vstup | rozsah |
|---|---|
| rezerva | libovolná částka v Kč |
| rok | 0 nebo více |
| srážka | 0 % až 100 %, s přesností na 0,01 % |

### Zaokrouhlení

Na haléře **dolů**.

### Co musí vždy platit

- Odkupné není záporné.
- Odkupné není vyšší než rezerva (je-li rezerva nezáporná).

### Kontrolní příklady

Výpočet: `Odkupne`

| rezerva Kč | rok | srážka % | očekáváno Kč |
|---|---|---|---|
| 100 000,00 | 0 | 5 | 0,00 |
| 100 000,00 | 1 | 5 | 0,00 |
| 100 000,00 | 2 | 5 | 95 000,00 |
| 123 456,78 | 5 | 3,5 | 119 135,79 |
| 0,00 | 10 | 5 | 0,00 |
| 50 000,00 | 3 | 100 | 0,00 |
| 50 000,00 | 3 | 0 | 50 000,00 |
| 0,01 | 2 | 0,01 | 0,00 |
| 0,01 | 2 | 0 | 0,01 |
| 100 000,00 | 5 | 100,01 | ODMÍTNOUT |

## Rozpad ročního pojistného do splátek

Roční pojistné lze platit v 1, 2, 4 nebo 12 splátkách. Pilot nepočítá
žádnou přirážku za častější placení; jde jen o správné rozdělení haléřů.

### Pravidla

1. Splátek je přesně tolik, kolik bylo zvoleno.
2. Součet splátek se **přesně** rovná ročnímu pojistnému. Žádný haléř se
   neztratí ani nepřibude.
3. Splátky se od sebe liší nejvýše o jeden haléř.
4. Vyšší splátky jdou první.

### Vstupy a jejich rozsahy

| vstup | rozsah |
|---|---|
| roční pojistné | 0 Kč nebo více |
| počet splátek | 1, 2, 4 nebo 12 |

### Kontrolní příklady

Výpočet: `Splatky`

| roční pojistné Kč | počet splátek | očekáváno Kč |
|---|---|---|
| 12 000,00 | 12 | 1 000,00; 1 000,00; 1 000,00; 1 000,00; 1 000,00; 1 000,00; 1 000,00; 1 000,00; 1 000,00; 1 000,00; 1 000,00; 1 000,00 |
| 10 000,00 | 12 | 833,34; 833,34; 833,34; 833,34; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33 |
| 1 000,01 | 2 | 500,01; 500,00 |
| 999,99 | 4 | 250,00; 250,00; 250,00; 249,99 |
| 5 000,00 | 1 | 5 000,00 |
| 0,00 | 4 | 0,00; 0,00; 0,00; 0,00 |
| 12 000,00 | 3 | ODMÍTNOUT |
| -0,01 | 12 | ODMÍTNOUT |

Rozpady, které jsou ŠPATNĚ, i když na první pohled vypadají rozumně
(roční pojistné 10 000,00 Kč ve 12 splátkách):

Protipříklad: `Splatky`

| roční pojistné Kč | počet splátek | nesprávný výsledek Kč | proč |
|---|---|---|---|
| 10 000,00 | 12 | 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33 | součet je 9 999,96, čtyři haléře chybí |
| 10 000,00 | 12 | 833,35; 833,34; 833,34; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33 | první splátka se liší o dva haléře |
| 10 000,00 | 12 | 833,33; 833,34; 833,34; 833,34; 833,34; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33 | vyšší splátky nejdou první |
| 10 000,00 | 12 | 833,34; 833,34; 833,34; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,33; 833,34 | vyšší splátka až na konci |
