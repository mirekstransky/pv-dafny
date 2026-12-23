# 93 – poznámky k extrakci, kterou napsala AI

Zdroj: stare/V3/Mzdy.cs, stare/V3Adapter/Adapter.cs

Kódu stroj nerozuměl, proto vzorce, rozsahy a popisy napsala AI. Stroj je přečetl a spočítané
hodnoty porovnal s původním programem. Je to měření, ne důkaz.

## Jak se text ověřil

- `V3HrubaMzda`: 2967 vstupů (932 platných), které AI při psaní mohla vidět, a 3320 nových při převzetí; všude vyšlo totéž co v programu.
- `V3KVyplate`: 2967 vstupů (932 platných), které AI při psaní mohla vidět, a 3320 nových při převzetí; všude vyšlo totéž co v programu.
- `V3NakladyZamestnavatele`: 2967 vstupů (932 platných), které AI při psaní mohla vidět, a 3320 nových při převzetí; všude vyšlo totéž co v programu.
- `V3Radky`: 2967 vstupů (932 platných), které AI při psaní mohla vidět, a 3320 nových při převzetí; všude vyšlo totéž co v programu.
- Z toho 34 vstupů zadala AI nebo člověk (`extrakce/93-v3-vstupy.csv`).
- Původní kód: spustilo se 81 z 81 větví.
- Do programu se postupně vložilo 207 drobných chyb (jiná hranice, jiné číslo, opačný znak, vynechaná podmínka, jiné zaokrouhlení); zkoušky si všimly 177.

## Tohle zkontroluj očima

Tady by si zkoušky chyby v textu nevšimly. Porovnej tahle místa s kódem.

- stare/V3/Mzdy.cs, řádek 72: 0: jiné číslo – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 72: 0: jiné číslo – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 77: Math.Round(smluvni / fond, 2, MidpointRounding.AwayFromZero): bez zaokrouhlení – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 77: 2: jiné číslo – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 89: h.Key == "PRE": podmínka vynechaná – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 89: h.Value > 20: jiné znaménko – obě strany se nikdy přesně nerovnaly
- stare/V3/Mzdy.cs, řádek 94: Math.Round(Hod("DOV") * prumer, 0, MidpointRounding.AwayFromZero): polovina na druhou stranu – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 95: 0: jiné číslo – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 96: Math.Round(Hod("SVN") * prumer, 0, MidpointRounding.AwayFromZero): polovina na druhou stranu – hodnota přesně v půli nikdy nevyšla
- stare/V3/Mzdy.cs, řádek 100: 4: jiné číslo – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 109: 0: jiné číslo – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 113: hruba < MinimalniMzda: jiné znaménko – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 122: hruba <= 100m: jiné znaménko – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 122: 100m: jiné číslo – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 122: Math.Ceiling(hruba): jiný směr – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 134: naDeti > poSleve: jiné znaménko – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 134: naDeti > poSleve: podmínka vynechaná – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 134: 2: jiné číslo – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 136: bonus < 50m: jiné znaménko – obě strany se nikdy přesně nerovnaly
- stare/V3/Mzdy.cs, řádek 136: 50m: jiné číslo – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 174: s.Month == d.Month: podmínka vynechaná – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 174: s.Day == d.Day: jiné znaménko – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 174: s.Day == d.Day: podmínka vynechaná – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 174: PevneSvatky.Any(s => s.Month == d.Month && s.Day == d.Day): podmínka vynechaná – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 183: Math.Round(vysledek, 3): polovina na druhou stranu – hodnota přesně v půli nikdy nevyšla
- stare/V3/Mzdy.cs, řádek 183: Math.Round(vysledek, 3): bez zaokrouhlení – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 183: 3: jiné číslo – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 188: 0: jiné číslo – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 189: Math.Ceiling(11_800m + deti * 2_950m): jiný směr – na žádném zkoušeném vstupu se výsledek nezměnil
- stare/V3/Mzdy.cs, řádek 190: cista <= nezabavitelna: jiné znaménko – na žádném zkoušeném vstupu se výsledek nezměnil

## Čísla, která v kódu nejsou

Přiznala je AI; ověř, že jsou správně.

- „.“: desetinná tečka v zápisu hodin, kterou čte `decimal.Parse` s `CultureInfo.InvariantCulture`

## Co stroj nehodnotí

- Jestli je výpočet věcně správně. To pozná jen člověk, který ví, co měl kód dělat.
