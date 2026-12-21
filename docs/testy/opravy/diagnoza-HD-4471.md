# Diagnóza tiketu HD-4471 (zkrácený záznam zprávy agenta)

Agent dostal tiket, českou a formální specifikaci 10 a pravidla
`docs/oprava-chyby.md`. Starý kód ani poznámky k extrakci neměl. Běh 4 minuty.

## Závěr agenta

Pravidlo, které rozdíl způsobuje, je nalezené a sedí na haléř pro oba roky
z tiketu. Změnu ale agent **nenavrhl ke schválení**, protože odporuje třetí
vlastnosti z oddílu „Co musí vždy platit“, a vrátil otázku pro matematika.

## Diagnóza

Oddíl „Krok 2“: sazba `γ` se v rezervě násobí důchodem na zbývající dobu
placení `z`. Správné hodnoty vyjdou s důchodem na zbývající pojistnou dobu
`n − t`.

| | rok 5 | rok 12 |
|---|---|---|
| `V_t` podle specifikace | 343 538,92 (tiket: systém 343 538,92) | 824 282,94 (tiket: systém 824 282,94) |
| `V_t` podle domněnky | 354 969,10 (tiket: správně 354 969,10) | 835 089,54 (tiket: správně 835 089,54) |

Sedm dalších domněnek agent spočítal a žádná neseděla (například přesné
pojistné místo zaokrouhleného, `γ` bez posunu věku, `γ` z pojistného místo
z částky, zillmerace `α`).

## Kolize, kterou agent našel

Po změně je pro `m ≤ t < n` rezerva `S · (1 − (1 − v − γ) · ä(x+t, n−t))`,
což je víc než `S`, kdykoli `γ > 1 − v`. Vlastnost „pro `t ≥ m` rezerva není
vyšší než pojistná částka“ by neplatila. Protipříklad z tabulky specifikace:
SMISENE-B, věk 40, doba 5, placení 1, úrok 0 %, 100 000 Kč, rok 1 dá
100 797,29.

Otázka pro matematika: je vlastnost jen důsledek chyby (pak se ruší), nebo
skutečný požadavek (pak chybí pravidlo o stropu rezervy)?

## Oblast změny podle agenta

Jen rezerva, jen při `m < n`, `t < n` a `γ ≠ 0`. Pojistné a kontroly vstupů
se nemění.

## Kontrolní příklady

Dva nové řádky z tiketu a 18 stávajících řádků rezervy s novými hodnotami
(dopočet agenta). Všech 18 hodnot se shodlo s nezávislým referenčním
výpočtem „matematika“.

## Rozhodnutí matematika (v pilotu autor testu)

Vlastnost byla důsledkem původního chování a ruší se. Změna zapsána do
specifikace 10, oddíl „Změny“.
