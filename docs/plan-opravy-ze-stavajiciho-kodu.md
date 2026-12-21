# Implementační plán: opravy stávajících metod přes specifikaci

Návrh: `docs/opravy-ze-stavajiciho-kodu.md`. Větev `opravy-ze-stareho-kodu`.

## Pořadí prací

| # | úkol | výstup | hotovo, když |
|---|---|---|---|
| 1 | Kritéria pilotu předem | protokol mimo repozitář | sepsáno před spuštěním prvního agenta |
| 2 | Stará knihovna pro pilot | `stare/StaraKnihovna/` (služba s requestem a response, načítání dat uvnitř), `stare/Spust/` (spuštění z příkazové řádky) | sestaví se, vrací čísla, obsahuje předem zapsanou chybu |
| 3 | Pravidla pro extrakci | `docs/extrakce-specifikace.md` | extraktor podle nich napíše specifikaci bez další nápovědy |
| 4 | Rozdílový test | `pv.py rozdil`, `pvlib/rozdil.py`, příkaz `rozdil` v konzoli, `rozdil/<Jednotka>.toml` | na shodných knihovnách hlásí 0 rozdílů, na podstrčené odchylce ji najde |
| 5 | Mechanismus změny | `pv.py zmena`, oddíl `[vypocet.zmena]`, věta „mimo oblast beze změny“ v bráně, test oblasti ve fasádě, pravidlo příjmu pro `*Pred.dfy`, výpis při schválení | testy: poctivá změna projde; příliš malá oblast neprojde; zásah do předchozí specifikace neprojde |
| 6 | Pravidla pro diagnózu a změnu | `docs/oprava-chyby.md`, doplněk `AGENTS.md` | diagnostik a zpracovatel podle nich pracují bez další nápovědy |
| 7 | Pilot A: převzetí metody | extrakce → zpracování → příjem → charakterizační rozdílový test | 0 rozdílů proti staré knihovně |
| 8 | Pilot B: tiket | diagnóza → návrh → schválení → změna → příjem → dopad | případ z tiketu dává správnou hodnotu; důkaz „mimo oblast beze změny“ prošel; rozdíly proti staré knihovně jen uvnitř oblasti |
| 9 | Zpráva | `docs/testy/opravy-vysledky.md`, oddíl v README | výsledky proti kritériím z kroku 1, včetně toho, co nevyšlo |

## Zásady

- Agenti pilotu jsou oddělení a neznají ani tuto práci, ani specifikaci 05,
  ani chybu ve staré knihovně. Extraktor dostane jen starý kód, data, šablonu
  a pravidla.
- Každý krok, který mění nástroj, má test, který nejdřív selže.
- Nic se neslučuje do `main` bez výslovného pokynu.

## Co plán neřeší

- Skutečný kód z provozu a skutečný tiket.
- Automatické napsání adaptéru ke staré metodě (píše ho člověk, pár řádků).
- Uzavření změny po vydání (odstranění předchozí specifikace); zatím zůstává
  v repozitáři do další změny.
