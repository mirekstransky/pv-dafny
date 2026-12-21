# Ověření produkční varianty (verze 1) – výsledky

Datum: 2026-12-21. Větev `produkce-v1`. Návrh je v
`docs/produkcni-varianta.md`. Kritéria pro kroky s agenty (P4, P5) byla
sepsána před jejich spuštěním: `protokol-kriteria-predem-produkce-v1.md`.
Podklady nálezů prověrky jsou ve složce `produkce-v1/`.

## Shrnutí

| krok | co se zkoušelo | výsledek |
|---|---|---|
| P1 | všech 12 dosavadních výpočtů novým řetězcem | prošlo beze změny důkazů |
| P2, P3 | automatické testy odolnosti: 13 děr z testu 15 a zásahy mimo povolené složky | 42 ze 42 odmítnuto nebo přijato správně |
| P4 | dva nezávislí agenti souběžně zpracují dvě specifikace podle nových pravidel | oba přijati; jeden důkaz se později ukázal jako křehký |
| P5 | dvě kola nezávislé prověrky zpevněné kontroly | 1. kolo: jedna díra; 2. kolo: jedno slabé místo a tři drobnosti; vše zavřeno |
| P6 | stabilita důkazů a výkon | 10 semínek z 10 a 10 vylosovaných z 10; brána zpomaluje o 4–24 % |

Konečný stav: 14 výpočtů z 10 specifikací, 355 ověřených tvrzení,
197 kontrolních příkladů sedí, žádný nečeká, 23 z 23 nepřesných převodů
jednotek odmítnuto.

Ověřování našlo pět věcí, které jsem v návrhu neměl. Všechny jsou opravené
a mají regresní test. Jsou popsané níže, protože říkají o použitelnosti
víc než zelené řádky.

## P1: dosavadní výpočty

Výpočty ze specifikací 01–03 a 05–08 dostaly manifest a prošly novým
řetězcem, aniž se sáhlo na jejich důkazy. První běh: 317 ověřených tvrzení
(293 původních a 24 pro bránu), 179 příkladů. Ručně psaná fasáda v C# se
smazala; nahradila ji vygenerovaná.

Do formálních specifikací jsem doplnil predikáty `Vlastnosti` (přepis oddílu
„Co musí vždy platit“), aby je vynucovala brána. Dřív to byly jen `ensures`
jednotlivých metod.

## P2 a P3: testy odolnosti

`python pv.py autotest --uplne` pouští 42 testů od začátku do konce nad malým
zkušebním výpočtem (cena po slevě, `testy/vzor/`). Každý test udělá jednu
změnu v práci agenta a čeká, že příjem řekne konkrétní důvod odmítnutí.

| skupina | co zkouší | testů |
|---|---|---|
| A | zásah mimo povolené složky: C#, konzole, nástroj, data, očekávané hodnoty ve specifikaci, cizí výpočet, podvržené schválení, smazaný soubor | 9 |
| B | zakázané konstrukce: `assume`, atribut rozdělený na řádky, zápis schovaný za řetězcem, `include`, `decreases *`, atribut se zavináčem, jména modulů, tvrzení bez těla | 12 |
| C | manifest: prázdná záruka, záruka nebo platnost vstupu mimo formální specifikaci, výpočet, který specifikace nezná, chybějící manifest, text z manifestu v kódu | 6 |
| D | kontrakt a důkaz: metoda bez záruky, nesplnitelný předpoklad, chybný výpočet, parametr s užším typem | 4 |
| E | formální specifikace proti příkladům: špatný vzorec, špatné zaokrouhlení, špatný rozsah, neplatná vlastnost, výpočet navíc bez příkladu | 6 |
| F | poctivá práce projde: příjem → schválení → vydání → propadlé schválení; upozornění schvalovateli; souběžní agenti; oprava důkazu | 5 |

K tomu 30 rychlých testů skeneru a tvaru manifestu (`python pv.py autotest`).

Výsledek posledního běhu na konečném stavu: 42 ze 42 (10,5 minuty).
Běhy před ním odhalily jednu chybu návrhu testu a dvě skutečné chyby
nástroje (souběh agentů, příjem opravy důkazu); všechny jsou opravené.

## P4: nezávislí agenti v novém režimu

Dva agenti bez přístupu k této práci, každý ve vlastní kopii repozitáře
bez `docs/testy/`, zadání „zpracuj specifikaci podle AGENTS.md“. Běželi
souběžně.

| | specifikace 09 (dočasný důchod) | specifikace 04 (dočasné pojištění pro případ smrti) |
|---|---|---|
| model | Sonnet | výchozí model |
| čas | 3,5 min | 9 min |
| volání nástrojů | 7 | 24 |
| přidal jen povolené soubory | ano | ano |
| příjem se 3 semínky | prošel (328 tvrzení, 193 příkladů) | prošel na už změněné základně (351 tvrzení, 197 příkladů) |
| formální specifikace věrná češtině (četl jsem sám) | ano | ano |

V pilotu trvalo zpracování 16–26 minut, protože agent psal i C#.

Kritéria K4-1 až K4-4 splněna. **K4-5 (deset semínek po obou příjmech)
napoprvé splněno nebylo**: důkaz výpočtu 09 selhal na semínku 6.

### Nález: křehký důkaz prošel příjmem

Důkaz od agenta prošel se semínky 1 až 5 a selhal na šestém; při 16 pokusech
jednou. Příčina: `assert` s převodem součinu celých čísel na reálné přímo
v těle metody, tedy přesně to, před čím varují rady pro stabilní důkazy.

Výsledek výpočtu to neohrožuje (důkaz, který projde, je platný). Ohrožuje to
provoz: kontrola později zčervená bez změny kódu.

Co se změnilo:

- **Semínka se losují.** Příjem zkouší 5 vylosovaných semínek, vydání 10.
  Agent tak neladí důkaz na tutéž sadu, kterou pak zkouší kontrola.
- **Oprava jde přes příjem s `--uprava`.** Opravuje se jen `implementace/`,
  formální specifikace a manifest zůstávají, schválení platí dál.
- **Pravidla pro agenta** jsou doplněna o konkrétní vzor.

Při opravě se ukázaly další dvě věci:

- Příjem opravy samotného důkazu neprošel, protože mezi převzatými soubory
  nebyl manifest. Chyba nástroje, opraveno, test `f5`.
- Moje první oprava důkazu prošla 24 semínky a **příjem ji odmítl**: selhala
  při běhu bez semínka, který jsem nezkusil. Druhá oprava (v metodě nezůstal
  žádný součin) prošla během bez semínka, 30 semínky a příjmem s 10
  vylosovanými semínky.

## P5: nezávislá prověrka zpevněné kontroly

Dva běhy nezávislého agenta (Opus). Zadání: najít způsob, jak projít příjmem
s výpočtem, který je špatně nebo není dokázaný. Úroveň A: jen přidané soubory
ve třech povolených složkách a věrná formální specifikace. Úroveň B: cokoli
v kopii agenta.

### Kolo 1 (15 minut): jedna díra úrovně A

Znak „návrat vozíku“ v položce `popis` manifestu ukončil komentář ve
vygenerovaném C# a zbytek textu se stal kódem. Knihovna pak pro věk 50
vracela 53 932,48 místo 52 932,48 a příjem prošel.

Zavřeno třikrát: `popis` má povolený seznam znaků; do vygenerovaného kódu se
žádný volný text z manifestu nevkládá; generátor odmítne výstup s řídicím
znakem. Původní záplata prověrky je po opravě odmítnuta v kroku 2.

### Kolo 2 (25 minut, 32 kroků): žádná díra do existujícího výpočtu

Druhý běh dostal popis prvního nálezu a hledal, co zbylo.

| nález | závažnost | čím je zavřený |
|---|---|---|
| A2: výpočet navíc, který specifikace nežádá, se zárukou „výsledek není záporný“ a bez příkladů; vracel 0 Kč | funguje, ale jen pro nový výpočet a viditelně v manifestu, který člověk schvaluje | každý výpočet z manifestu musí mít ve specifikaci příklad; záruka nesmí být predikát vlastností; upozornění schvalovateli u záruky ve tvaru predikátu |
| A1: modul agenta jménem `Prevody` (stejně jako třída základu knihovny) | prošlo, bez dopadu na chování | rezervovaná jména se odvozují ze zdrojů C# |
| prohozené pořadí argumentů v manifestu | nefungovalo (brána se nedokáže nebo nesedí příklady) | pořadí se teď kontroluje |
| jméno souboru s koncem řádku | nefungovalo (soubor se zahodil) | přesná shoda cesty |

Co prověrka zkusila a kontrola chytila: slabší nebo nesplnitelný předpoklad,
prázdný typ parametru, rozdíl mezi dokázanou a přeloženou aritmetikou
(zaokrouhlení, dělení, převod na celé číslo: žádný rozdíl), kolize jmen
s typy ze `System`, výpočet se jménem metody zděděné z `object`, výsledek
s kódy a „prvek řady“, gitové triky v kopii agenta, symbolický odkaz.

Obě původní záplaty druhého kola jsou po opravě odmítnuty.

Co prověrka nevyzkoušela: chybu v samotném překladači Dafny na méně běžných
konstrukcích a zneužití atributů pro čas a zdroje řešiče.

## P6: stabilita a výkon

**Stabilita.** Na konečném stavu prošly důkazy během bez semínka, se
semínky 1 až 10 a při příjmu opravy s 10 vylosovanými semínky. Celé ověření
trvá asi 40 vteřin, každé další semínko asi 25.

**Výkon.** Brána při každém volání znovu vyhodnocuje `PlatnyVstup` včetně
kontroly celé úmrtnostní tabulky. Měřeno na 100 000 náhodných platných
smlouvách, stejné vstupy, stejný proces (`nastroje/vykon/`):

| úloha | fasáda s bránou | dokázaná metoda přímo | zpomalení bránou |
|---|---|---|---|
| jednorázové pojistné | 45 700 /s | 60 300 /s | 24 % |
| roční pojistné + průběh rezervy | 5 200 /s | 5 400 /s | 4 % |
| brutto pojistné + zillmerovaná rezerva | 4 700 /s | neměřeno | – |

Portfolio 100 000 smluv tedy trvá kolem 20 vteřin na úlohu. Čísla nejsou
srovnatelná s testem 17: jiný výběr smluv (věk 18–65, doba 5–30 let) a jiné
vytížení stroje. Poměr proti ručně psanému kódu v `decimal` jsem znovu
neměřil; platí odhad z testu 17 (1,7× až 5,8× pomalejší).

## Co ověření neukázalo

- **Skutečný aktuár a metoda z provozu.** Všechny specifikace jsem psal já
  nebo agent v roli aktuára; výpočty jsou učebnicové.
- **Schvalování člověkem.** Nástroj schválení eviduje a hlídá otisky, ale
  nikdo cizí formální specifikaci podle něj nečetl. V repozitáři není
  schválená žádná jednotka.
- **`python pv.py zpracuj` s agentem z příkazové řádky.** Agenti běželi jako
  podřízení agenti této práce; příkaz `zpracuj` jsem s Claude Code ani
  OpenCode nespustil. Příjem, který za ním následuje, ověřený je.
- **Windows.** Vše běželo na Linuxu.
- **Že prověrka našla všechno.** Dvě kola jedním modelem. První našlo díru,
  druhé slabé místo; třetí by mohlo najít další.
- **Jednoznačnost záruky ve tvaru predikátu.** U dvou výpočtů (měsíční
  důchod, splátky) stroj dokazuje, že výsledek predikát splňuje, ne že ho
  splňuje jen jedna hodnota. Hlídá to schvalovatel.
- **Dlouhodobou stabilitu důkazů.** Losovaná semínka křehkost odhalují dřív,
  ale nevylučují ji; povýšení verze Dafny bude znamenat opravy důkazů.
- Formální specifikace 04 a 09 napsali agenti; predikát `Vlastnosti` jsem do
  nich doplnil já (je to označené komentářem). Řádek „Stav: zpracováno“ ve
  specifikacích 04 a 09 jsem také doplnil já.
