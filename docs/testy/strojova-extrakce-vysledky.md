# Strojová extrakce: co se zkoušelo a co vyšlo

Datum: 22. 12. 2026. Návrh je v `docs/strojova-extrakce.md`, kritéria sepsaná
předem a záznam odchylek v `protokol-kriteria-predem-strojova-extrakce.md`,
dva celé příklady (starý kód, specifikace od stroje, od AI) ve složce
`strojova-extrakce/`.

## Závěr

Zkoušelo se ve třech kolech, celkem na 39 smyšlených metodách. Každou sadu
napsali agenti, kteří nástroj neznali, a nástroj se před ní zmrazil.

| kolo | neznámých metod | vydáno napoprvé bez AI |
|---|---|---|
| 1. (postupně čtyři verze) | 15 | 5 |
| 2. | 12 | 0 |
| 3. (s pravidlem „každá větev“) | 12 | 1, a navíc 1 čekala na potvrzení jedné větve |

- **Na neznámém kódu stroj sám napoprvé většinou neuspěje.** Po každém kole se
  rozšířil a na téže sadě pak zvládl většinu, jenže na ní se ladil: taková čísla
  o dalším neznámém kódu neříkají nic. V tabulkách jsou proto vždy zvlášť.
- **Odmítnutí je rychlé a konkrétní:** většinou do čtvrt minuty, soubor a řádek.
- **AI jako záloha pomáhá nejvíc.** Ve druhém kole s ní prošlo 8 z 12 metod, tehdy
  ale ještě bez pravidla o větvích.
- **Tiché chyby byly.** V prvním kole se žádná nenašla, později dvě, obě
  opravené (níže). Proto přibyly další pojistky.
- Stroj sám pozná málo **věcných** chyb: 4 z 22. Tady je AI pořád potřeba, ale
  jen jako komentátor: v kroku `--popis` našla všech 6 ze 6 dalších a na
  vzorcích nic změnit nemohla.

### Dvě tiché chyby, které první kolo nenašlo

1. **Desetinná čárka.** Nástroj spouštěl starý kód bez jazykového nastavení.
   Když kód četl „1,25“ z českého souboru, vyšlo 125, model i starý kód se na tom
   shodly a hlásilo se 0 rozdílů. Teď běží s kulturou produkčního serveru
   (`--kultura`, výchozí cs-CZ) a pro kontrolu ještě s jinou.
2. **Text neodpovídal modelu.** Jedna dříve vydaná specifikace (indexace) měla
   správné příklady, ale věta v postupu říkala něco jiného než kód. Našla to
   samostatná čtečka, která hotový český text spočítá znovu. Od té doby se čte
   každý text.

## Třetí kolo: každá větev a 12 nových metod

Dvě sady po šesti metodách: moderní C# (Q) a starší styl (T), 157 a víc řádků
v několika souborech, část s daty z CSV, JSON, XML a textu pevné šířky.
Kritéria byla sepsaná předem.

### Napoprvé, zmrazený nástroj

| výsledek | metody |
|---|---|
| vydáno | T5 |
| kód pochopil, čeká na člověka (jedna větev se nespustila) | T2 |
| pád nástroje | Q2 |
| odmítnuto s uvedením řádku | Q1, Q3, Q4, Q5, Q6, T1, T3, T4, T6 |

Kritérium „aspoň 6 z 12“ **splněno nebylo**, ani „žádný pád“. Dva běhy T5
vyšly bajt po bajtu stejně.

- Sedm z devíti odmítnutí nebylo ve výpočtu, ale v **adaptéru**, tedy v krátkém
  projektu, který starou metodu volá (`Enum.Parse`, `Array.Copy`, `[…]`). Tam do
  té doby nesměla pomoct ani AI. Teď smí přepsat i jeho kopii; porovnává se dál
  s původním přeloženým programem.
- U T5 poznámky přiznávaly, že si nástroj svůj český text neumí přečíst zpátky.
  Takový text se od teď nevydá.

### AI přepíše zaseknuté místo

Tři agenti po třech metodách, zadání přesně to, které dává `rozeber --ai`.
Nástroj zmrazený, jen se dvěma obecnými opravami (pád u Q2, přepis adaptéru).

| výsledek | metody |
|---|---|
| prošlo | Q1, Q4; Q2 už bez AI |
| kód pochopil, chybí jedna nebo dvě větve | Q5, Q6, T1, T4 |
| neprošlo | Q3 (pád na `int.MaxValue`), T3 (`Hashtable`), T6 (paměť a čas) |

Dohromady s T5 a T2 tedy stroj s pomocí AI pochopil 9 z 12 metod a vydal 4.
Stálo to 177 až 301 tisíc tokenů na tři metody a 18 až 56 minut.

### Po opravách (ladilo se na těchto metodách, není to úspěšnost)

| výsledek | metody |
|---|---|
| vydáno bez AI | Q1, Q2, Q3, Q4, T4, T5 |
| vydáno s AI | T1 (dva vstupy), Q5 (přepis) |
| kód pochopil, čeká na člověka | T2, Q6 (s přepisem od AI) |
| odmítnuto | T3, T6 |

Kontrola vydaných textů: vstupy se losovaly z rozsahů, které k metodě napsal
její autor, a výsledek podle českého textu se porovnal se starým kódem.

| metoda | výpočtů | vstupů na výpočet | rozdílů |
|---|---|---|---|
| Q2, Q3, Q5 | 12 | 5 000 | 0 |
| Q1 | 4 | 5 000 | 41 u dvou z nich, všechny z nepřesnosti `decimal` |
| T4 | 4 | 1 000 | 0 |
| T5, Q4 | 8 | 600 | 0 |
| T1 | 4 | 600 | 3 u jednoho z nich, z nepřesnosti `decimal` |

U Q1 starý kód v 41 případech zaokrouhlí přesnou polovinu haléře špatně,
protože měsíční sazba v `decimal` nemá nekonečně míst. Text říká přesný vzorec
a na nepřesnost upozorňuje. **U T1 je to stejný druh rozdílu, ale poznámky ho
nehlásí:** nástroj na něj při svém zkoušení nenarazil. Podle kritérií měl být
ohlášený, takže u T1 splněné nejsou. Ukáže ho až `python pv.py rozdil`.

Předem dané kritérium bylo 5 000 vstupů; u T1, T4, T5 a Q4 je jich míň, protože
čtečka je u dlouhých cyklů pomalá.

### Větve, které se nespustily

Pravidlo zpětně zastavilo i jednu metodu z prvního kola (34-zmena), která
dřív prošla. Větev, ke které stroj vstup nenašel, bývá pojistka, do které se
dojít nedá (T2, Q6), nebo opravdu vzácný případ: u T1 agent našel oba chybějící
vstupy, jeden z nich se splátkou, která nepokryje ani úrok.

### Vyzkoušeno a opuštěno: spouštět kód místo čtení

Prototyp, který starý kód spouští a zapisuje, co počítá, měl předávat vzorce
dnešnímu nástroji jako jednoduché C#. Předem platilo: když neprojde ani P4, ani
S4, spojení se opustí. U obou vzorce na všech zkoušených vstupech seděly, ale
specifikace nevznikla ani z jedné: u S4 text říkal něco jiného než kód, u P4 si
ho čtečka nepřečetla. Běh trval 8 až 14 minut a text byl plný vnitřních čísel
smyček. P5 předat nešlo vůbec. Dnešní nástroj mezitím obě metody zvládl přímo.

## Druhé kolo: 12 metod P a S

Napoprvé bez AI **0 z 12**, vždy odmítnutí, nic špatného se nezapsalo. S přepisem
od AI na témže nástroji prošlo 8 z 12. U pěti z těch osmi se ale některé větve
původního kódu nikdy nespustily a nástroj to jen poznamenal; proto vzniklo
pravidlo o větvích. Po opravách vydá bez AI 10 z 12 (S6 odmítne, S3 čeká na
potvrzení jedné větve); na těchto metodách se ladilo.

## První kolo: 15 metod M, N, R, T

Všechno odtud dolů popisuje první kolo a tehdejší verzi nástroje.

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
   smluv berou často. (Od druhého kola nástroj datum umí.)
2. Třídění, rekurze a objekty sestavované ve smyčce jen přes přepis od AI.
3. Metody s dlouhými cykly se zkoušejí na menším počtu vstupů (T1: asi 1 200).
