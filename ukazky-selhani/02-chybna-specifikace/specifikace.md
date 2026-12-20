# Ukázka selhání 2 – výřez ze specifikace odkupného

Toto je část specifikace `specifikace/03-odkupne-a-splatky.md`, jak ji napsal
matematik. Je správně.

## Pravidla

1. `rok` je počet celých let, které uplynuly od počátku pojištění.
2. V prvních dvou letech (`rok` 0 a 1) je odkupné nula.
3. Je-li rezerva nulová nebo záporná, je odkupné nula.
4. Jinak `odkupné = rezerva · (1 − srážka)`, na haléře dolů.

## Kontrolní příklady

| rezerva Kč | rok | srážka % | očekáváno Kč |
|---|---|---|---|
| 100 000,00 | 0 | 5 | 0,00 |
| 100 000,00 | 1 | 5 | 0,00 |
| 100 000,00 | 2 | 5 | 95 000,00 |
| 123 456,78 | 5 | 3,5 | 119 135,79 |

## Co se pokazilo

Při přepisu do formální specifikace (`Odkupne.dfy`) vzniklo `rok <= 2`
místo `rok < 2`. Implementace je proti této chybné formální specifikaci
správně dokázaná, takže důkaz projde. Chybu odhalí až třetí kontrolní příklad.
