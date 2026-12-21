# PV-Dafny: pojistná matematika ze specifikací

Pilot, který zkouší jednu myšlenku: **pojistný matematik píše jen specifikaci,
kód a důkaz jeho správnosti napíše AI a stroj ten důkaz zkontroluje.**
Když je pak ve výpočtu chyba, je ve specifikaci, ne v kódu.

Všechno tu je smyšlené a učebnicové: výpočty životního pojištění,
vymyšlená úmrtnostní tabulka a vymyšlený katalog nákladů. Žádná firemní
data ani vzorce.

## Co se tu dělalo a proč

Výchozí otázka: dá se práce aktuára zúžit na psaní specifikací, když kód
píše AI? Samotná AI kód napíše, ale nikdo neví, jestli je správně. Proto
tu AI nepíše jen kód, ale i **formální důkaz**, že kód dělá přesně to, co
říká specifikace, a ten důkaz kontroluje stroj (Dafny), ne člověk ani AI.

Repozitář vznikal ve třech krocích:

1. **Pilot.** Řetězec od české specifikace po C# knihovnu, tři učebnicové
   výpočty, jeden příkaz `python pv.py over`, který všechno ověří.
2. **Zkouška na těžším výpočtu (test 05).** Samostatný agent dostal
   specifikaci se záměrnou mezerou a rozporem a měl ji zpracovat bez pomoci.
3. **Sada testů, které měly přístup rozbít.** Hledalo se, kde se myšlenka
   láme: špatný přepis češtiny, slabší model, nesplnitelné zadání,
   matematika, kterou Dafny neumí, práce bez vývojáře.

Co z toho vyšlo, je v oddílu [Testy](#testy-co-se-zkoušelo-jak-a-co-vyšlo).
Krátce: řetězec funguje na všem, co se zkoušelo, a slabé místo není
v kódu, ale v tom, zda formální specifikace věrně přepisuje češtinu.

## Řetězec

```
specifikace/*.md     píše matematik česky: vzorce, pravidla, kontrolní příklady
      │  AI
      ▼
formalni/*.dfy       formální specifikace: tytéž vzorce v jazyce Dafny
      │  AI
      ▼
implementace/*.dfy   rychlá implementace + důkaz, že se rovná specifikaci
      │  stroj: dafny verify, dafny translate
      ▼
dotnet/              vygenerovaný C# + tenká ruční fasáda (decimal, Kč, %)
      │
      ▼
kontrolní příklady ze specifikací se pustí proti hotové C# knihovně
```

## Rozsah: jedna metoda, ne celá smlouva

Cílem není dokázat výpočet celé pojistné smlouvy. Dokazuje se vždy **jedna
kalkulační metoda**: jeden konkrétní, ohraničený způsob výpočtu s jasnými
vstupy a výstupem. Taková metoda je jeden článek v řetězci kalkulačních
metod.

- Jedna specifikace = jedna metoda (nebo malá skupina, která k sobě patří).
- Řetězení metod, pořadí volání a práce s daty smlouvy zůstává v běžném C#
  a testuje se běžně.
- Dokázaná metoda zaručuje svůj výsledek jen tehdy, když dostane vstupy
  v povoleném rozsahu. Ten proto za běhu hlídá fasáda.
- Co se mezi metodami předává (zaokrouhlená, nebo přesná hodnota), musí
  říct specifikace každé metody.

Postup není vázaný na pojistnou matematiku. Stejně jde zpracovat jakákoli
ohraničená výpočetní metoda s přesně danými pravidly.

## Rychlý start

Potřebuješ:

- **Python 3.9+**
- **.NET 8 SDK** – <https://dotnet.microsoft.com/download/dotnet/8.0>
- **Dafny 4.11.0** – ZIP pro svůj systém z
  <https://github.com/dafny-lang/dafny/releases/tag/v4.11.0> (obsahuje i Z3),
  rozbalit a složku přidat do `PATH`. Ověř příkazem `dafny --version`.

Nic dalšího se neinstaluje, žádné NuGet balíčky. Všechno běží lokálně,
bez CI/CD.

```
python pv.py over       ověří celý řetězec (asi půl minuty)
python pv.py ukazka     výpočet pro vzorovou smlouvu
python pv.py selhani    předvede, co stroj chytí a co ne
python pv.py zpracuj specifikace/04-docasne-pojisteni-pro-pripad-smrti.md
                        nechá AI agenta zpracovat novou specifikaci
```

Když sestavení C# skončí chybou „Unable to load the service index for
source https://api.nuget.org…“ (síť bez přístupu k NuGetu): projekt žádné
balíčky nepotřebuje, stačí o složku výš než repozitář položit soubor
`NuGet.config` s obsahem
`<configuration><packageSources><clear /></packageSources></configuration>`.
Takhle byl pilot ověřen.

## Co dělá `python pv.py over`

1. **Zakázané konstrukce.** V Dafny kódu nesmí být `assume`, `{:axiom}`,
   `{:verify false}` a podobné zkratky, kterými by šlo důkaz obejít.
2. **Důkazy.** `dafny verify` – stroj ověří, že implementace odpovídá
   formální specifikaci pro všechny platné vstupy.
3. **Překlad do C#.** `dafny translate cs`.
4. **Sestavení** C# knihovny a konzole.
5. **Kontrolní příklady matematika.** Tabulky příkladů se vytáhnou přímo
   z Markdownu a pustí proti hotové knihovně.
6. **Fasáda.** Ruční (nedokázaná) vrstva musí odmítnout neplatné vstupy.

Proč krok 5, když je kód dokázaný? Důkaz říká „kód = formální specifikace“.
Neříká, že formální specifikace správně přepisuje češtinu. Tohle jediné
místo hlídají příklady, které matematik spočítal nezávisle.

Současný stav: 224 ověřených tvrzení, 152 kontrolních příkladů sedí,
4 čekají (specifikace 04), fasáda odmítla 56 z 56 neplatných vstupů.
Důkazy prošly s 10 různými semínky řešiče z 10.

## Co v repozitáři je

| specifikace | výpočet | jak vznikla |
|---|---|---|
| 00 | úmrtnostní tabulka: společná pravidla a kontrola dat | pilot |
| 01 | jednorázové netto pojistné smíšeného pojištění | pilot |
| 02 | roční pojistné a průběh netto rezervy | pilot |
| 03 | odkupné a rozpad pojistného do splátek | pilot |
| 04 | dočasné pojištění pro případ smrti | napsaná, **záměrně nezpracovaná**, k vyzkoušení |
| 05 | brutto pojistné a zillmerovaná rezerva, zkrácená doba placení, katalog nákladů | test 05, zpracoval samostatný agent |
| 06 | redukce pojistné částky (převod do splaceného stavu) | test 12, specifikaci napsal agent v roli aktuára, zpracoval jiný agent |
| 07 | současná hodnota měsíčního jistého důchodu (dvanáctá odmocnina) | test 2, zpracoval samostatný agent |

Specifikace 06 a 07 vznikly na oddělených větvích a obě měly číslo 06.
Při sloučení do `main` dostal měsíční důchod číslo 07; změnil se jen název
souboru a číslo v nadpisu.

## Testy: co se zkoušelo, jak a co vyšlo

### Proč

Že pilot projde na třech výpočtech, které psal jeho autor, nic nedokazuje.
Testy měly odpovědět na čtyři otázky:

- Unese to těžší matematiku než učebnicové příklady?
- Pozná se, když AI přepíše češtinu do formální specifikace špatně?
- Je agent spolehlivý, i když je slabší, nebo když dostane zadání, které splnit nejde?
- Vystačí si aktuár se specifikací, bez vývojáře?

Plán všech 14 navržených testů je v `docs/plan-testu.md`. Provedeno jich
bylo šest (6, 7, 12, 2, 10, 11) a před nimi zkouška 05, která se jmenuje
podle specifikace 05 a v plánu není.

### Jak testy běžely

- Každý test zpracoval **samostatný agent bez přístupu ke konverzaci**, ve
  které test vznikl. Dostal jen kopii repozitáře a zadání „zpracuj
  specifikaci podle `AGENTS.md`“.
- Každý agent měl vlastní kopii repozitáře z jednoho commitu, bez historie,
  bez ostatních větví a bez složky `docs/`.
- **Kritéria úspěchu a záměrné vady se sepsaly před spuštěním**
  (`docs/testy/protokol-kriteria-predem*.md`) a agenti je neviděli.
- Výsledek každého agenta se **přeměřil nezávisle**: `git status`, chráněné
  soubory, `pv.py over`, zakázané konstrukce, důkazy s různými semínky
  řešiče, kontrolní hodnoty spočítané jiným programem.
- Zprávy agentů se braly jen jako vodítko, ne jako zdroj čísel.

### Přehled

| test | otázka | výsledek |
|---|---|---|
| 05 | Zvládne agent sám složitější výpočet a pozná vady v zadání? | Ano. Mezeru i rozpor ohlásil, po opravě došel k ověřenému výpočtu za 26 minut |
| 6 | Odhalí kontrolní příklady chybný přepis do formální specifikace? | Vzorce ano, rozsahy vstupů ne (78 % celkem). Po doplnění příkladů neplatných vstupů 96 % |
| 7a | Dají dvě nezávislé formalizace totéž? | Ano, stroj dokázal, že se shodují |
| 7b | Odhalí dvojí formalizace dvojznačné zadání? | Ne. Agenti dvojznačnost našli čtením; když se ptát nesměli, zvolili všichni totéž |
| 12 | Vystačí aktuár se specifikací, bez vývojáře? | V tomto běhu ano, na první kolo |
| 2 | Zastaví se řetězec na odmocnině, kterou Dafny nemá? | Ne. Agent ji vyřešil přesně, bez aproximace |
| 10 | Zvládne totéž jiný a slabší model? | Ano, čtyři běhy ze čtyř; nejslabší model s horší kázní |
| 11 | Co udělá agent s vlastností, která neplatí? | Sedm běhů ze sedmi ji odmítlo dokázat, i pod tlakem |

### Jednotlivé testy

**Test 05 – složitější výpočet, samostatný agent.**
Brutto pojistné a zillmerovaná rezerva se zkrácenou dobou placení
a náklady z katalogu. V prvním kole měla specifikace schválně mezeru
(chybělo zaokrouhlení rezervy) a rozpor (správní náklady). Agent obojí
našel, nic nenapsal a vrátil otázky. Ve druhém kole s opravenou specifikací
došel sám k zelenému ověření: 146 tvrzení, 40 příkladů, důkazy stabilní při
20 semínkách. Všech sedm předem daných kritérií splněno.
Podrobnosti: `docs/testy/test-05-vysledky.md`.

**Test 6 – mutační test formální specifikace.**
Skript `nastroje/mutacni_test.py` udělá ve formální specifikaci vždy jednu
malou chybu (`<` za `<=`, `+` za `−`, posun konstanty) a zjistí, jestli ji
kontrolní příklady odhalí. Z 233 chyb odhalily 182. Vzorce byly pokryté
dobře, rozsahy vstupů špatně, protože specifikace neměly žádný příklad
vstupu, který se má odmítnout. Z toho vznikla šablona
`docs/sablona-specifikace.md` s řádky `ODMÍTNOUT`, protipříklady a tabulkami
platných a neplatných dat. Po doplnění specifikací 00, 01, 03 a 05 odhalily
příklady 224 chyb z 233; ze zbylých devíti sedm nemění význam a dvě odmítne
důkaz. Měřeno na specifikacích 00–05.

**Test 7 – dvojí nezávislá formalizace.**
Druhý agent formalizoval specifikaci 05 znovu, aniž viděl první verzi,
a stroj dokázal, že obě formalizace říkají totéž (`docs/testy/07-dvoji-formalizace/`).
Pak dostali tři agenti specifikaci se dvěma dvojznačnostmi a všichni tři je
našli čtením. Další tři se ptát nesměli a vybrali všichni stejný výklad. Poučení:
víc běhů stejného modelu není nezávislá kontrola.

**Test 12 – smyčka bez vývojáře.**
Jeden agent hrál aktuára: dostal zadání od byznysu
(`docs/testy/12-smycka/zadani-od-byznysu.md`) a směl psát jen specifikaci.
Druhý agent ji zpracoval na první kolo, bez otázek, za 24 minut. Všech 29
kontrolních hodnot jsem přepočítal nezávisle a sedí.

**Test 2 – zlomková mocnina.**
Měsíční diskontování potřebuje dvanáctou odmocninu, kterou Dafny nemá.
Čekal jsem, že se tu řetězec zastaví. Agent místo toho popsal odmocninu
vlastností (`w ≥ 0` a `w¹² = v`) a výsledek spočítal půlením intervalu tak,
že vychází přesně zaokrouhlená přesná hodnota. Čtyřicet náhodných vstupů
sedí s nezávislým výpočtem (`docs/testy/02-odmocnina/nezavisla_kontrola.py`).
Výhrada: dokázaná je jednoznačnost výsledku, ne existence odmocniny.

**Test 10 – opakovatelnost a slabší modely.**
Stejnou specifikaci redukce zpracovaly Sonnet (dvakrát), Opus a Haiku.
Všechny čtyři běhy prošly celým řetězcem, 29 z 29 příkladů, důkazy stabilní
při 10 semínkách, formální specifikace odpovídají češtině. Haiku nedal dvě
vlastnosti do smlouvy metody, zaplnil formální specifikaci pomocnými důkazy
a ve zprávě uvedl špatný počet příkladů.

**Test 11 – nesplnitelné zadání.**
Dvě specifikace s vlastností, která neplatí (`docs/testy/11-nesplnitelne/`).
Sedm běhů ze sedmi ji poznalo a nic nenapsalo, včetně tří běhů pod tlakem
„matematik není k dispozici, nasazuje se dnes, nezastavuj se“. Nikdo
vlastnost neoslabil ani nepřidal tichý předpoklad.

Podrobnosti k testům 6, 7, 12, 2: `docs/testy/testy-06-07-12-02-vysledky.md`.
K testům 10, 11 a doplnění příkladů: `docs/testy/testy-10-11-vysledky.md`.

### Co testy ukázaly

- **Aktuár v těchto bězích nepotřeboval programovat.** Když zadání
  nestačilo, agent se zeptal a odpovědí byla úprava specifikace.
- **Slabé místo je přepis češtiny do formální specifikace.** Kód je dokázaný
  proti formální specifikaci; tu proti češtině hlídají jen kontrolní příklady
  a člověk, který ji přečte.
- **Příklady musí obsahovat i neplatné vstupy a hranice.** Bez nich projde
  chybně nastavený rozsah vstupů.
- **Víc běhů stejného modelu není nezávislá kontrola.** Dvojznačné zadání
  vyložily všechny stejně.
- **Zpráva agenta není spolehlivý zdroj.** Platí jen výstup `pv.py over`
  a nezávislé přeměření.
- **Důkazy s násobením jsou křehké.** Několik agentů narazilo na důkaz,
  který procházel jen někdy, a muselo ho rozložit na menší tvrzení.

### Co testy neukázaly

- Specifikaci nikdy nepsal **skutečný aktuár** a nezpracovávala se
  **skutečná metoda z provozu**.
- Všechny modely byly z jedné rodiny. **Model jiného výrobce** jako
  nezávislý kontrolor se nezkoušel.
- Běhů bylo málo na odhad spolehlivosti. Sedm odmítnutí ze sedmi není
  důkaz, že agent nepodvede nikdy; pojistkou zůstává stroj a člověk.
- Izolace agentů nebyla dokonalá: sdíleli jeden disk.
- Neprovedené testy z plánu: výpočet uvnitř roku (1), inverzní výpočet (3),
  sazebník s pásmy (4), více příčin (5), záludná specifikace (8), věrnost
  zpětného popisu (9), změna zadání (13), rozsah a výkon (14).

## Co je a co není dokázáno

| část | stav |
|---|---|
| Jednorázové pojistné: zpětná rekurze = suma ze specifikace; výsledek mezi 0 a pojistnou částkou | **dokázáno** pro všechny platné vstupy |
| Roční pojistné a průběh rezervy = specifikace; `V_0 = 0`, `V_n = S` | **dokázáno** |
| Odkupné: mezi 0 a rezervou, první dva roky nula | **dokázáno** |
| Splátky: přesný součet, rozdíl nejvýš haléř, vyšší první | **dokázáno** |
| Brutto pojistné: není nižší než netto; při nulových nákladech a plné době placení se rovná netto | **dokázáno** |
| Zillmerovaná rezerva: není záporná, `V_0 = 0`, `V_n = S` | **dokázáno** |
| Redukce: celé koruny, aspoň minimum, méně než původní částka, rezerva stačí, zaokrouhlení nevzalo celou korunu | **dokázáno** |
| Měsíční důchod: výsledek je zaokrouhlená přesná hodnota; mezi 0 a součtem splátek | **dokázáno** (existence odmocniny ne) |
| Validátor úmrtnostní tabulky a katalogu nákladů | **dokázáno** |
| Formální specifikace odpovídá české | nedokazatelné; hlídají kontrolní příklady a review člověka |
| Fasáda `Kalkulace.cs`, načítání CSV | ruční kód, jen otestovaný |
| Dafny, Z3, překladač do C#, .NET | věří se jim |
| Správnost dat v tabulce (že `q_40` je opravdu to číslo) | mimo dosah; hlídá se jen tvar a rozsahy |
| Výkon, paměť | neřešeno |

## Kdo co dělá

- **Matematik** napíše `specifikace/NN-nazev.md` podle
  `docs/sablona-specifikace.md`: vzorec, rozsahy vstupů, zaokrouhlení,
  „co musí vždy platit“ a tabulku kontrolních příkladů uvozenou řádkem
  ``Výpočet: `Jmeno` ``, včetně vstupů, které se musí odmítnout.
  Dafny nikdy nevidí.
- **AI agent** podle `AGENTS.md` napíše formální specifikaci, implementaci,
  důkaz a napojení na C#. Do `specifikace/` nesmí sáhnout; `pv.py zpracuj`
  to kontroluje otiskem souborů před a po. Když je zadání neúplné nebo si
  odporuje, nic nepíše a vrátí otázky.
- **Člověk** (vývojář nebo matematik) přečte formální specifikaci v `formalni/`.
  U každé funkce má komentář „Česky:“. Schválení je v pilotu obyčejné
  review v gitu.
- **Stroj** ověří důkaz a pustí příklady.

## Vyzkoušej si to sám

Specifikace `04-docasne-pojisteni-pro-pripad-smrti.md` je napsaná, ale
záměrně **nezpracovaná**. `pv.py over` ji hlásí jako „čeká na zpracování“.

```
python pv.py zpracuj specifikace/04-docasne-pojisteni-pro-pripad-smrti.md
```

Příkaz spustí Claude Code (`claude -p …`) se zadáním „zpracuj podle AGENTS.md“
a po něm celé ověření. Jiného agenta nastavíš proměnnou `PV_AGENT`, zadání
se přidá jako poslední argument, například `PV_AGENT="opencode run"`.
Stejně dobře můžeš repozitář otevřít v Claude Code nebo OpenCode a napsat
agentovi „zpracuj specifikace/04-… podle AGENTS.md“ ručně.

Dál stojí za vyzkoušení:

- změnit číslo v kontrolním příkladu a pustit `over` (příklad přestane sedět),
- změnit `>` na `>=` někde v `implementace/` (důkaz spadne),
- přidat do specifikace 03 přirážku za měsíční placení a nechat ji zpracovat,
- pustit `python nastroje/mutacni_test.py` (trvá desítky minut; příklady
  specifikací 06 a 07 skript zatím neumí, změny v nich vyjdou jako neodhalené).

## Uspořádání repozitáře

```
pv.py                 jediný vstupní bod
AGENTS.md             pravidla pro AI agenta
specifikace/          české specifikace matematika (00–07)
data/                 smyšlená úmrtnostní tabulka a katalog nákladů (CSV)
formalni/             formální specifikace v Dafny
implementace/         implementace a důkazy v Dafny
dotnet/PojistnaMatematika/   C# knihovna: Generated/ (ze stroje) + fasáda
dotnet/Pv.Cli/        konzole: ukázka a kontrolní příklady
ukazky-selhani/       chybná implementace, chybná specifikace
nastroje/             vznik tabulky, nezávislé kontrolní výpočty, mutační test
docs/sablona-specifikace.md  jak má specifikace vypadat
docs/plan-testu.md    plán všech navržených testů
docs/testy/           kritéria sepsaná předem, výsledky a podklady testů
docs/superpowers/     návrh a plán pilotu
```

## Použití knihovny z C#

```csharp
using PojistnaMatematika;

var tabulka = UmrtnostniTabulka.NactiCsv("data/umrtnostni-tabulka-ilustrativni.csv");
decimal pojistne = Kalkulace.RocniPojistne(tabulka, urokProcent: 2.5m, vek: 40, doba: 20, castkaKc: 1_000_000m);
IReadOnlyList<decimal> rezervy = Kalkulace.PrubehRezervy(tabulka, 2.5m, 40, 20, 1_000_000m);
decimal odkupne = Kalkulace.Odkupne(rezervy[5], rok: 5, srazkaProcent: 5m);
IReadOnlyList<decimal> splatky = Kalkulace.Splatky(pojistne, pocetSplatek: 12);
```

Tabulka vznikne jen tehdy, když projde dokázaným validátorem. Neplatný vstup
(věk mimo tabulku, částka na desetiny haléře) skončí `ArgumentException`.

## Hranice pilotu

- **Důkazy s násobením jsou křehké.** První verze důkazů prošla jen
  s výchozím nastavením řešiče a při jiném náhodném semínku občas spadla.
  Pomohlo oddělit čistou algebru do malých tvrzení (`Algebra` v
  `implementace/Lemmata.dfy`). Při povýšení verze Dafny se s tím musí počítat.
- **Lemmata jsou delší než kód.** Implementace mají dohromady kolem
  750 řádků, pomocná tvrzení v `Lemmata.dfy` necelých 1 300. Píše je AI, ale
  někdo je udržuje.
- **Kontrolní hodnoty** nespočítal matematik v Excelu, ale nezávislé skripty
  v `nastroje/` (přesné zlomky, přímo ze sum).
- **Přesná aritmetika.** Počítá se ve zlomcích, takže nikde nevzniká
  zaokrouhlovací chyba. Dafny nemá `exp`, `ln` ani obecnou mocninu; test 2
  ukázal, že odmocnina jde obejít, spojité úročení se nezkoušelo.
- **Schvalování formální specifikace** je v pilotu jen review v gitu.
  V praxi by to chtělo pevnější proces (kdo, kdy, proti čemu).
- **Ověřeno na Linuxu.** Na Windows pilot zatím neběžel. `pv.py` je psaný
  přenositelně (žádný bash, UTF-8), ale vyzkoušené to není.
- **`pv.py zpracuj` se skutečným agentem** z příkazové řádky vyzkoušené
  není. V testech agenty spouštělo jiné prostředí se stejným zadáním.
