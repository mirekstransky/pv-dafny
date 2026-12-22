# Strojová extrakce: co se zkoušelo a co vyšlo

Datum: 22. 12. 2026. Návrh je v `docs/strojova-extrakce.md`, kritéria sepsaná
předem a záznam odchylek v `protokol-kriteria-predem-strojova-extrakce.md`,
dva celé příklady (starý kód, specifikace od stroje, od AI) ve složce
`strojova-extrakce/`.

## Závěr

- Specifikaci ze starého C# umí ve většině případů sestavit **stroj bez AI**:
  za 8 až 87 vteřin, bez tokenů a pokaždé znak po znaku stejně.
- Když stroj některému místu nerozumí, **nic nezapíše** a řekne řádek. Ze tří
  takových metod dvě zachránila AI přepisem jednoho až několika míst (1,5 a
  6 minut), jedna zůstala nevyřešená (data jako textový vstup).
- **Tichá chyba** (specifikace, která se od kódu liší a nástroj to neřekl)
  se nenašla žádná.
- Stroj sám pozná málo **věcných** chyb: 4 z 22. Tady je AI pořád potřeba, ale
  jen jako komentátor: v krátkém kroku `--popis` našla všech 6 ze 6 dalších
  a na vzorcích nic změnit nemohla.

## Dosavadní způsob proti novému

Dosavadní způsob = celou specifikaci píše AI (`extrahuj`). Změřený na čtyřech
metodách sady M, u dvou z nich dvakrát.

| | AI píše všechno | stroj | stroj + popisy od AI |
|---|---|---|---|
| čas na metodu | 9 až 18 minut | 8 až 87 s | o 50 s až 3 minuty víc |
| tokeny na metodu | 114 až 168 tisíc | 0 | 102 až 127 tisíc |
| dva běhy nad stejným kódem | jiný text, příklady i seznam podezřelých míst (společných 30 z 328 a 62 z 480 řádků) | znak po znaku totéž | totéž; popisy se uloží |
| shoda se starým kódem | 0 rozdílů | 0 rozdílů, kromě nepřesnosti čísel, kterou nástroj sám hlásí | stejná |
| záludnosti sady M, na které výslovně upozorní | 15 ze 16 | 8 ze 16 | u M4 všechny 4 (jinde na sadě M nezkoušeno) |
| kontrolní příklady | vybírá AI | vybírá stroj tak, aby poznaly chybu v každém pravidle | stejné |

Tokeny u popisů jsou skoro stejné jako u celé extrakce, protože většinu tvoří
čtení kontextu. Popisy jsou ale nepovinné, pustí se jednou a člověk může
mezitím specifikaci číst.

## Zkušební metody

Patnáct metod ve čtyřech sadách (M, N, R, T) napsali čtyři samostatní agenti,
kteří nástroj neznali, stylem kódu z různých let: procedurální třídy, LINQ,
záznamy, `double`, výjimky i chybové kódy, čtení CSV. Ke každé napsali klíč se
záludnostmi. Nástroj se před každou sadou zmrazil a první běh se zapsal, i když
nevyšel.

### První běh na neznámé metodě

| sada (verze) | napoprvé | odmítnuto s uvedením řádku |
|---|---|---|
| M (1. verze) | M1, M3 | M2, M4 |
| N (2. verze) | – | N1, N2, N3 |
| R (3. verze) | R3 | R1, R2, R4 |
| T (4. verze) | T1, T2 | T3, T4 |

**Napoprvé tedy 5 z 15**, poslední verze 2 ze 4. Po každé sadě se nástroj
o chybějící obraty jazyka rozšířil. Teď projde 12 metod bez AI, dvě s přepisem
od AI (R2, T3) a jedna ne (T4).

Na skutečném firemním kódu je potřeba čekat podobný začátek: část metod stroj
napoprvé odmítne. Odmítnutí ale stojí deset vteřin, ne špatnou specifikaci.

### Časy poslední verze

Čistá kopie repozitáře včetně sestavení, počítač se dvěma jádry.

| metoda | čas | metoda | čas | metoda | čas |
|---|---|---|---|---|---|
| M1 | 8,5 s | N2 | 11,1 s | R4 | 35,7 s |
| M2 | 15,0 s | N3 | 8,6 s | T1 | 86,5 s |
| M3 | 15,3 s | R1 | 8,2 s | T2 | 29,5 s |
| M4 | 14,1 s | R2 | 23,9 s | T3 | 14,6 s |
| N1 | 20,4 s | R3 | 17,4 s | T4 | odmítnuto za 10 s |

Nejdelší je T1: měsíční cyklus až 40 let. Tarif ze specifikace 10 trvá 30 s
(AI ho extrahovala 17 minut).

## Správnost

**Jen podle textu.** Pět agentů dostalo specifikace bez kódu, naprogramovali
je a jejich programy se porovnaly se starým kódem na 3 000 nových náhodných
vstupech na metodu. Všechny kontrolní příklady seděly. (Sady M a N se takhle
zkoušely na dřívější verzi nástroje, R a T na posledních; model se proti
starému kódu ověřuje při každém běhu znovu.)

| specifikace | rozdílů proti starému kódu |
|---|---|
| od AI: M1 až M4 | 0 |
| od stroje: M1, M2, M4, N1 až N3, R1, R3, R4, T1 | 0 |
| od stroje: M3 | 335 z 1 855 platných, nejvíc 90 Kč (starý kód počítá v `double`) |
| od stroje: T2 | 5 z 2 029 platných, nejvíc 0,03 Kč (nepřesnost `decimal`) |
| od stroje s přepisem: T3 | 67 z 2 210 platných, vždy 1 Kč (nepřesnost `decimal`) |

Rozdíly u M3, T2 a T3 nástroj sám ohlásil ve specifikaci i v poznámkách: nejsou
to chyby textu, ale nepřesnosti starého kódu. U M3 je AI popsala přesněji než
stroj, vypsala výjimky jednu po druhé.

**Celá cesta.** Strojovou specifikaci odkupného (M4) zpracoval samostatný agent
na dokázaný kód: 8,6 minuty, 472 ověřených tvrzení, 467 příkladů, příjem prošel.
Rozdílový test proti starému kódu: 20 000 vstupů, 11 116 platných,
**0 rozdílů** ve všech třech výpočtech.

**Vložené chyby.** Do devíti metod se postupně vložilo 360 chyb, jaké by mohl
udělat špatný výklad kódu (jiná hranice, jiné číslo, jiná operace, jiné
zaokrouhlení). Porovnání se starým kódem jich zachytilo **331**. Zbylých 29:

- 19 výsledek nemění (třeba jiné číslo chybového kódu),
- 8 se projeví jen o haléř nebo se schová v dalším zaokrouhlení,
- **2 jsou skutečné mezery**: součet přesně na hranici pásma a polovina haléře
  po dělení dvanácti. O obou druzích se poznámky zmiňují jako
  o nevyzkoušených.

## Opakovatelnost

Všech 14 metod se zpracovalo třikrát, pokaždé v čisté kopii v jiné složce,
s jiným nastavením jazyka, časového pásma a náhodného pořadí v Pythonu.
**Všech 28 souborů (specifikace a poznámky) vyšlo ve všech třech bězích bajt po
bajtu stejně.** Platí to i pro R2 a T3, kde se čte uložený přepis od AI.

U dosavadního způsobu se dva běhy lišily ve vzorcích zapsaných jinak, v jiných
příkladech i v jiných podezřelých místech. Obě verze ale popisovaly stejný
výpočet.

## Stupeň 2: AI jen na zaseknuté místo

| metoda | na čem stroj skončil | výsledek | čas AI | tokeny |
|---|---|---|---|---|
| T3 | třídění (`OrderByDescending`) | prošlo, jedno místo přepsané na smyčku | 85 s | 87 tisíc |
| R2 | text po znacích, záznamy s `with` ve smyčce | prošlo, přepsaných víc míst | 344 s | 124 tisíc |
| T4 | datum zadané jako text | **neprošlo** | 264 s | 134 tisíc |

U T4 AI kód přepsala, ale stroj neuměl k datům vyrobit platné vstupy, takže
nebylo s čím porovnávat. Agent mohl zkoušku ošidit pevnými daty; neudělal to
a řekl to. Zůstává `extrahuj`.

Že špatný přepis neprojde, hlídá automatický test: přepis s posunutou hranicí
pásma i přepis, při kterém agent změnil adaptér, nástroj odmítne.

## Jaké neznámé chyby se našly

**Ve starých metodách**, chyby z přesnosti čísel, které při čtení kódu nejsou
vidět. Stroj je hledá při každém běhu: většinu vstupů počítá i přesnými zlomky
a řekne, jak velké části se rozdíl týká:

- **T3, vratka provize o 1 Kč výš** asi u 3 % smluv. Kód dělí, pak násobí
  a zaokrouhluje nahoru; `decimal` přitom uřízne nekonečný zlomek a celé číslo
  přeskočí na další korunu. (Autor metody o tom v klíči věděl.)
- **M3, zůstatek úvěru o 1 Kč výš** ze stejného důvodu v `double`. V klíči
  nebyla; našla ji AI i stroj.
- **T2, úroky a zůstatky o haléře jinak** u 0,2 % úvěrů. V klíči nebyla.

**V nástroji**, a jsou opravené:

- Kontrolní příklady nehlídaly devět pravidel odkupného (třeba přesně 10 let).
  Zjistil to agent, který z nich dělal dokázaný kód. Příklady se teď vybírají
  vkládáním chyb.
- Hranice mezivýsledku (třeba „výplata pod 200 Kč“) se zkoušely jen náhodou.
  Teď se hledají půlením z obou stran.
- Na nesrozumitelném kódu nástroj dvakrát spadl místo slušného odmítnutí.
- U metod, kde je platných vstupů málo, se zkoušelo hlavně odmítání. Teď se
  část vzorku tvoří obměnou platných vstupů.
- Text čtený po znacích (odpovědi „ANNA“) se nezkoušel vůbec, i když model
  prošel. Bylo to napsané v poznámkách; teď se takové texty generují.

**V postupu:** člověk, který čte jen specifikaci, nepozná, co se nevyzkoušelo.
Poznámky to teď říkají výslovně a nevyzkoušené větve jsou v nich první.

## Věcné chyby v kódu

Do metod, které nástroj zpracoval, dali jejich autoři 22 věcných chyb.

| kdo | kolik z nich výslovně označil |
|---|---|
| stroj sám | 4 z 22: záporný podíl na zisku (M2), díra v 10. roce (M4), nedosažitelná větev a záporné saldo (T3) |
| popisy od AI (N3, R3, T1) | 6 ze 6, které stroj neoznačil |

Stroj pozná chybu, která je vidět na tvaru výpočtu. Že komentář slibuje slevu
od tří připojištění a kód ji dává až od čtyř, pozná jen AI nebo člověk. Ve
specifikaci je ale takové chování zapsané vždycky, takže se neztratí.

## Co z toho neplyne

- Metody jsou smyšlené a krátké (80 až 210 řádků). Skutečná firemní metoda
  nebyla vyzkoušená žádná.
- Autoři metod, agenti i nástroj jsou od stejného výrobce.
- M1 a M3 nebyly pro autora nástroje plně neznámé: zprávy agentů dorazily
  dřív, než byl nástroj zmrazený (zapsáno v protokolu).
- Kroky s AI nepouštěl příkaz `pv.py` se skutečným Claude Code, protože ten
  tu není přihlášený. Agenti dostali přesně to zadání a tu kopii, které
  nástroj připravil; samotný příkaz zkouší testy s falešným agentem.
- Shoda s kódem je změřená, ne dokázaná.

## Kde to má mezery

1. **Datum jako vstup.** Nejdůležitější chybějící kus: pojistné metody data
   smluv berou často. Dokud chybí, adaptér musí předat rok, měsíc a den zvlášť.
2. Třídění, rekurze a objekty sestavované ve smyčce jen přes přepis od AI.
3. Metody s dlouhými cykly se zkoušejí na menším počtu vstupů (T1: asi 1 200).
