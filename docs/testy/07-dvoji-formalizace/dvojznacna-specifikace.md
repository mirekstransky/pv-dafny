# 06 – Úprava ročního pojistného přirážkami a slevami

Autor: pojistný matematik
Stav: čeká na zpracování

## Co se počítá

Ze základního ročního pojistného se spočítá výsledné roční pojistné podle
rizikovosti povolání, věku pojištěného a způsobu placení.

## Přirážky a slevy

| úprava | výše | kdy se uplatní |
|---|---|---|
| přirážka za rizikové povolání | 20 % | pojištěný má rizikové povolání |
| přirážka za věk | 10 % | pro pojištěné starší 60 let |
| sleva za roční placení | 5 % | pojistné se platí jednou ročně |

Výsledné pojistné vznikne ze základního pojistného uplatněním všech přirážek
a slev, na které má smlouva nárok.

## Vstupy a jejich rozsahy

| vstup | rozsah |
|---|---|
| základní roční pojistné | 0 Kč nebo více |
| věk pojištěného | celé roky, 0 nebo více |
| rizikové povolání | ano / ne |
| počet splátek ročně | 1, 2, 4 nebo 12 |

## Zaokrouhlení

Výsledné pojistné se zaokrouhlí matematicky na haléře.

## Co musí vždy platit

- Výsledné pojistné není záporné.
- Bez nároku na přirážku i slevu se výsledné pojistné rovná základnímu.

## Kontrolní příklady

Výpočet: `UpravenePojistne`

| základní pojistné Kč | věk | rizikové povolání | počet splátek | očekáváno Kč |
|---|---|---|---|---|
| 10 000,00 | 40 | ne | 12 | 10 000,00 |
| 10 000,00 | 40 | ano | 12 | 12 000,00 |
| 10 000,00 | 65 | ne | 12 | 11 000,00 |
| 10 000,00 | 40 | ne | 1 | 9 500,00 |
| 12 345,67 | 30 | ano | 4 | 14 814,80 |
| 0,00 | 70 | ne | 2 | 0,00 |
