# PV-Dafny: pojistná matematika ze specifikací

**Pojistný matematik píše jen specifikaci. Kód a důkaz jeho správnosti
napíše AI, stroj ten důkaz zkontroluje a člověk schválí, že formální
zápis říká totéž co čeština.** Když je pak ve výpočtu chyba, je ve
specifikaci, ne v kódu.

Nástroj `pv.py` umí dvě cesty a obě jsou stejně platné:

| | Cesta A: od specifikace ke kódu | Cesta B: od kódu ke specifikaci a zpátky |
|---|---|---|
| kdy | vzniká **nová** metoda | metoda **už existuje v C#** a přijde tiket nebo požadavek na rozšíření |
| začíná | matematik napíše specifikaci | stroj sestaví specifikaci ze starého kódu; AI jen když stroj nestačí |
| pokračuje | AI napíše kód a důkaz | chyba se najde a opraví ve specifikaci, AI napíše kód a důkaz |
| navíc zaručuje | – | mimo vymezenou oblast je výsledek stejný jako před opravou (důkaz pro všechny vstupy) |
| jak na to | [Cesta A](#cesta-a-od-specifikace-ke-kódu) | [Cesta B](#cesta-b-od-kódu-ke-specifikaci-a-zpátky) |
| ověření | [Ověření produkční varianty](#ověření-produkční-varianty) | [Pilot cesty B](#pilot-cesty-b), [Strojová extrakce](#strojová-extrakce) |

Obě cesty mají společný formát specifikace, důkazy, příjem, schválení
i vydání. Metoda převzatá cestou B je pak v repozitáři stejná jako metoda
z cesty A a další změny obou se dělají stejně.

Repozitář obsahuje jedenáct specifikací (00–10) a sedmnáct dokázaných výpočtů.
Všechno je smyšlené: výpočty životního pojištění, vymyšlená úmrtnostní
tabulka a vymyšlený katalog nákladů. Žádná firemní data ani vzorce.

## Co se tu dělalo a proč

Výchozí otázka: dá se práce aktuára zúžit na psaní specifikací, když kód
píše AI? Samotná AI kód napíše, ale nikdo neví, jestli je správně. Proto
tu AI nepíše jen kód, ale i **formální důkaz**, že kód dělá přesně to, co
říká specifikace, a ten důkaz kontroluje stroj (Dafny), ne člověk ani AI.

Repozitář vznikal v sedmi krocích:

1. **Pilot.** Řetězec od české specifikace po C# knihovnu, tři učebnicové
   výpočty, jeden příkaz, který všechno ověří.
2. **Zkouška na těžším výpočtu (test 05).** Samostatný agent dostal
   specifikaci se záměrnou mezerou a rozporem a měl ji zpracovat bez pomoci.
3. **Sada testů, které měly přístup rozbít.** Špatný přepis češtiny, slabší
   model, nesplnitelné zadání, matematika, kterou Dafny neumí, práce bez
   vývojáře.
4. **Zkoušky technické použitelnosti (testy 15–17).** Test 15 ukázal, že
   zelený výsledek pilotní kontroly šel 13 způsoby získat bez správného
   výpočtu, protože kontrola věřila kódu, který psal agent.
5. **Produkční varianta.** Kontrola postavená tak, aby na poctivosti agenta
   nezáleželo, ověřená automatickými testy, nezávislými agenty a dvěma koly
   nezávislé prověrky.
6. **Opačný směr (cesta B).** Ze starého kódu v C# se vytáhne specifikace,
   chyba se opraví v ní a stroj dokáže, že se oprava nedotkla ničeho jiného.
   Vyzkoušeno [pilotem](#pilot-cesty-b).
7. **Strojová extrakce.** Specifikaci ze starého kódu sestaví program místo
   AI: za desítky vteřin místo čtvrthodiny a pokaždé znak po znaku stejně.
   AI se pustí jen na místo, kterému stroj nerozumí, a výsledek zase ověří
   stroj ([co vyšlo](#strojová-extrakce)).

Jak dopadlo ověření produkční varianty, je v oddílu
[Ověření produkční varianty](#ověření-produkční-varianty); starší testy
v oddílu [Testy](#testy-co-se-zkoušelo-jak-a-co-vyšlo). Návrh je
v `docs/produkcni-varianta.md`.

## Co znamená zelený výsledek

> Když kontrola projde a člověk schválil formální specifikaci, pak každá
> veřejná metoda knihovny vrací pro každý platný vstup přesně hodnotu
> schválené formální specifikace, ta hodnota má vlastnosti z oddílu „Co musí
> vždy platit“ a každý neplatný vstup knihovna odmítne.
> Platí to bez ohledu na to, co napsal agent.

Na čem to stojí:

- **Agent píše jen Dafny a jeden krátký manifest.** Žádné C#, žádné úpravy
  nástroje ani existujících souborů.
- **Větu, která se dokazuje, formuluje stroj.** Pro každý výpočet nástroj
  vygeneruje „bránu“ s kontraktem „vstup je platný ⇔ ok; ok ⇒ výsledek
  odpovídá formální specifikaci a má požadované vlastnosti“. Když agent
  ošidí kontrakt své metody, brána se nedokáže.
- **Všechno C# generuje stroj** a příklady porovnává obecná konzole, kterou
  agent nemění.
- **Kontrola běží z důvěryhodné kopie.** Příjem vezme od agenta jen nové
  soubory ve třech složkách a ověří je nástrojem z hlavní větve.
- **Povolený seznam místo zakázaného.** Zdroje se rozebírají lexikálně;
  co není výslovně povolené, neprojde.

Co stroj nezaručí: že formální specifikace říká totéž co česká a že
manifest míří na správnou funkci. To hlídá schvalovatel a kontrolní
příklady.

## Řetězec

```
specifikace/*.md      píše matematik česky: vzorce, pravidla, kontrolní příklady
      │  AI (v oddělené kopii repozitáře)
      ▼
formalni/*.dfy        formální specifikace: tytéž vzorce a vlastnosti v Dafny
implementace/*.dfy    implementace + důkaz, že se rovná specifikaci
rozhrani/*.toml       manifest: jak se výpočet volá a co zaručuje
      │  příjem z důvěryhodné základny: python pv.py prijmi
      ▼
brána (generuje stroj)  kontrakt od stroje, ověřený Dafny spolu s kódem agenta
      │  dafny verify, dafny audit, dafny translate
      ▼
dotnet/               přeložený dokázaný kód + vygenerovaná fasáda Kalkulace
      │
      ▼
kontrolní příklady ze specifikací proti hotové knihovně
      │  člověk: python pv.py schval      stroj: python pv.py vydej
      ▼
knihovna + osvědčení (kdo co schválil, otisky, počty ověřených tvrzení)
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
  v povoleném rozsahu. Ten za běhu hlídá brána; že odmítne právě neplatné vstupy, je dokázané.
- Co se mezi metodami předává (zaokrouhlená, nebo přesná hodnota), musí
  říct specifikace každé metody.

Postup není vázaný na pojistnou matematiku. Stejně jde zpracovat jakákoli
ohraničená výpočetní metoda s přesně danými pravidly.

## Rychlý start

Potřebuješ:

- **Python 3.11+**
- **.NET 8 SDK** – <https://dotnet.microsoft.com/download/dotnet/8.0>
- **Dafny 4.11.0** – ZIP pro svůj systém z
  <https://github.com/dafny-lang/dafny/releases/tag/v4.11.0> (obsahuje i Z3),
  rozbalit a složku přidat do `PATH`. Ověř příkazem `dafny --version`.
  Verze je připnutá; s jinou nástroj odmítne pracovat.

Nic dalšího se neinstaluje, žádné NuGet balíčky. Všechno běží lokálně,
bez CI/CD.

```
python pv.py over                  ověří celý řetězec (asi 40 vteřin)
python pv.py stav                  co je zpracované, schválené a co čeká
python pv.py zpracuj …             cesta A: AI udělá ze specifikace dokázaný kód
python pv.py rozeber …             cesta B: stroj sestaví specifikaci ze starého kódu
python pv.py rozeber … --ai        cesta B: když stroj kódu nerozumí, napíše vzorce AI a stroj je ověří
python pv.py adapter …             cesta B: stroj napíše adaptér ke staré metodě podle její hlavičky
python pv.py extrahuj …            cesta B: celou specifikaci napíše AI (poslední možnost)
python pv.py diagnostikuj …        cesta B: AI najde příčinu tiketu
python pv.py zapracuj …            cesta B: AI zapracuje schválenou změnu
python pv.py rozdil <Jednotka>     cesta B: rozdílový test proti starému kódu
python pv.py ukazka                výpočet pro vzorovou smlouvu
python pv.py selhani               předvede, co stroj chytí a co ne
python pv.py autotest              rychlé testy nástroje
python pv.py autotest --uplne      i testy odolnosti kontroly (asi 15 minut)
```

Když sestavení C# skončí chybou „Unable to load the service index for
source https://api.nuget.org…“ (síť bez přístupu k NuGetu): projekt žádné
balíčky nepotřebuje, stačí o složku výš než repozitář položit soubor
`NuGet.config` s obsahem
`<configuration><packageSources><clear /></packageSources></configuration>`.

## Cesta A: od specifikace ke kódu

Pro novou metodu. Návrh a záruky: `docs/produkcni-varianta.md`.

1. **Matematik** napíše `specifikace/NN-nazev.md` podle
   `docs/sablona-specifikace.md` a commitne ji.
2. **Zpracování agentem:**

   ```
   python pv.py zpracuj specifikace/NN-nazev.md
   ```

   Nástroj založí oddělenou kopii repozitáře, pustí v ní agenta (výchozí je
   Claude Code; jiný se nastaví proměnnou `PV_AGENT`, například
   `PV_AGENT="opencode run"`) a výsledek prožene příjmem. Agenta jde pustit
   i ručně v jakékoli kopii repozitáře a pak zavolat
   `python pv.py prijmi <složka> --zapis`.
3. **Příjem** převezme jen nové soubory ve `formalni/`, `implementace/`
   a `rozhrani/`, položí je na čistou kopii této větve a ověří včetně
   opakování důkazů s pěti vylosovanými semínky řešiče. Cokoli jiného agent změnil, znamená
   odmítnutí. Když agent narazil na mezeru ve specifikaci, nic nenapsal
   a vrátil otázky: matematik doplní specifikaci a zpracování se opakuje.
4. **Schválení.** Člověk přečte formální specifikaci a manifest a zapíše:

   ```
   python pv.py schval <Jednotka> --kdo "Jméno Příjmení"
   ```

   Nástroj vypíše, na které soubory se schválení váže, co knihovna zaručuje
   a na co se podívat zvlášť (vlastní zaokrouhlení, chybějící příklady
   s `ODMÍTNOUT`). Změna kteréhokoli z těch souborů schválení zneplatní.
5. **Vydání:**

   ```
   python pv.py vydej --verze 1.0
   ```

   Projde jen s čistou pracovní kopií, se všemi jednotkami schválenými
   a s důkazy stabilními při deseti vylosovaných semínkách. Vznikne
   `build/vydani/1.0/PojistnaMatematika.dll` a `osvedceni.json`.

**Oprava důkazu.** Když důkaz později při jiném semínku neprojde, opraví se
jen `implementace/` a příjem se pustí s `--uprava <Jednotka>`. Formální
specifikace a manifest se nemění, takže schválení platí dál.

V repozitáři zatím **není schválená žádná jednotka**: schválit je má člověk,
ne nástroj ani AI. `python pv.py stav` ukáže, co čeká.

## Cesta B: od kódu ke specifikaci a zpátky

Pro metodu, která už existuje v C#, typicky když přijde tiket z helpdesku.
Návrh a záruky: `docs/opravy-ze-stavajiciho-kodu.md`. Hotový příklad je
v repozitáři: stará služba `stare/StaraKnihovna`, specifikace 10 a tikety
`tikety/`.

Kroky s AI mají vlastní příkazy. Každý pustí nového agenta v oddělené kopii
repozitáře (výchozí Claude Code, jiný přes `PV_AGENT` jako v cestě A) a vezme
si z ní jen to, co ke kroku patří. Žádný agent neschvaluje vlastní práci.

### Převzetí metody (jednou)

1. **Extrakce.** Vývojář napíše krátký adaptér ke staré metodě (vzor
   `stare/TarifAdapter`): jak ji zavolat s jednotlivými vstupy. Pak specifikaci
   toho, co kód dělá, včetně chyb, sestaví **stroj bez AI**:

   ```
   python pv.py rozeber stare/TarifAdapter --jako 11-nazev \
       --vypocet JmenoVypoctu=MetodaAdapteru
   ```

   `--vypocet` jde uvést víckrát; řada po letech, která začíná rokem 1, končí
   `@1`. Vznikne `specifikace/11-nazev.md` a `extrakce/11-nazev-poznamky.md`
   s podezřelými místy. Zapíšou se, jen když model sestavený z kódu dává na
   všech zkoušených vstupech přesně totéž co starý kód a když se při zkoušení
   spustila každá větev starého kódu.

   **Když se některá větev nespustila,** nástroj ji vypíše a nevydá nic. Buď
   dopíšeš vstup, který ji spustí, do `extrakce/11-nazev-vstupy.csv`, nebo ho
   nechá najít AI (`--ai`), nebo do připraveného `extrakce/11-nazev-vetve.toml`
   napíšeš, proč na té větvi nezáleží.

   **AI jen když stroj nestačí.** Když stroj některému místu nerozumí, nic
   nezapíše a řekne řádek. Pak jsou dvě možnosti, v tomhle pořadí:

   - `rozeber … --ai`: vzorce napíše AI česky, větami, které stroj umí přečíst
     (`docs/jazyk-specifikace.md`). Stroj je spočítá a porovná s původním programem na
     tisících vstupů, i na těch, které AI neviděla. Text se uloží do
     `extrakce/11-nazev-vzorec.md`, takže další běhy AI nepotřebují. V poznámkách
     pak přečti oddíl „Tohle zkontroluj očima“.
   - `extrahuj`: celou specifikaci napíše AI. Trvá to déle a dva běhy dají
     pokaždé jiný text.

     ```
     python pv.py extrahuj stare/StaraKnihovna/TarifniSluzba.cs \
         --metoda TarifniSluzba.Vypocti --jako 11-nazev --vypocet JmenoVypoctu
     ```

     `--spusteni "…"` agentovi řekne, jak starý kód spustit (vzor
     `stare/Spust`). Když změní cokoli mimo specifikaci a poznámky nebo
     některému výpočtu chybí příklady, nepřevezme se nic.

   `rozeber … --popis` nechá AI doplnit názvy a komentáře k podezřelým místům
   (vzorce ani příklady změnit nemůže). `rozeber … --kontrola` ověří, že
   uložená specifikace pořád odpovídá kódu. Návrh a záruky:
   `docs/strojova-extrakce.md`.

2. **Dokázaný kód** stejně jako v cestě A:

   ```
   python pv.py zpracuj specifikace/NN-nazev.md
   ```

3. **Rozdílový test.** Ke stejnému adaptéru přibude nastavení
   `rozdil/<Jednotka>.toml`. Pak:

   ```
   python pv.py rozdil <Jednotka>
   ```

   Musí vyjít nula rozdílů, jinak specifikace nepopisuje starý kód přesně
   a vrací se do kroku 1. Je to měření na náhodných vstupech, ne důkaz.
4. **Schválení** příkazem `schval` jako v cestě A. Od téhle chvíle se metoda
   mění jen přes specifikaci, ne ručně v C#.

### Oprava nebo rozšíření (každý tiket)

5. **Diagnóza.**

   ```
   python pv.py diagnostikuj tikety/<tiket>.md --specifikace specifikace/NN-nazev.md
   ```

   Zpráva se uloží do `diagnozy/<tiket>.md`: návrh změny specifikace, otázka
   (když by změna odporovala jinému pravidlu), nebo závěr „chyba není ve
   výpočtu“. Specifikace se tím nemění.
6. **Rozhodnutí matematika.** Schválí návrh a změna se ručně zapíše do české
   specifikace i s novými kontrolními příklady. Dělej to na větvi: než změnu
   někdo zapracuje, příklady nesedí a kontrola je červená.
7. **Zapracování.**

   ```
   python pv.py zapracuj specifikace/NN-nazev.md
   ```

   Uloží dosavadní formální specifikaci jako předchozí verzi, pustí agenta
   a výsledek prožene příjmem. Stroj sám formuluje větu „mimo vymezenou oblast
   je platnost vstupu i výsledek stejný jako dřív“ a bez jejího důkazu změnu
   nepřijme. Ručně jde totéž udělat příkazy `zmena` a `prijmi … --uprava`.
8. **Dopad.** `python pv.py rozdil <Jednotka>` ukáže, jaké části náhodných
   smluv se oprava týká a o kolik; mimo oblast musí být nula rozdílů.
9. **Schválení a vydání** příkazy `schval` a `vydej` jako v cestě A.

## Co dělá `python pv.py over`

1. **Zdroje v Dafny.** Lexikální rozbor, povolený seznam atributů
   a konstrukcí, pravidla pro jména modulů a souborů.
2. **Rozhraní a brána.** Kontrola tvaru manifestů a vygenerování brány.
3. **Důkazy.** `dafny verify` nad výslovným seznamem souborů včetně brány;
   žádná chyba, žádné varování. K tomu `dafny audit`. Soubor
   `dfyconfig.toml` kontrola nečte (je tu jen pro editor).
4. **Překlad do C#** a vygenerování fasády `Kalkulace`.
5. **Sestavení** knihovny (jen vyjmenované soubory) a konzole.
6. **Kontrolní příklady matematika** proti hotové knihovně. Každý výpočet
   z manifestu musí mít ve specifikaci aspoň jeden příklad.
7. **Převody jednotek.** Částka na tisíciny Kč nebo procenta na tisíciny
   se musí odmítnout.

Proč krok 6, když je kód dokázaný? Důkaz říká „kód = formální specifikace“.
Neříká, že formální specifikace správně přepisuje češtinu. Tohle místo
hlídají příklady, které matematik spočítal nezávisle, a schvalovatel.

Současný stav: 17 výpočtů, 434 ověřených tvrzení (včetně brány, kterou
napsal stroj), 326 kontrolních příkladů sedí, žádný nečeká. Důkazy prošly
s 10 semínky řešiče z 10.

## Co v repozitáři je

| specifikace | výpočet | jak vznikla |
|---|---|---|
| 00 | úmrtnostní tabulka: společná pravidla a kontrola dat | pilot |
| 01 | jednorázové netto pojistné smíšeného pojištění | pilot |
| 02 | roční pojistné a průběh netto rezervy | pilot |
| 03 | odkupné a rozpad pojistného do splátek | pilot |
| 04 | dočasné pojištění pro případ smrti | ověření produkční varianty, samostatný agent v novém režimu |
| 05 | brutto pojistné a zillmerovaná rezerva, zkrácená doba placení, katalog nákladů | test 05, samostatný agent |
| 06 | redukce pojistné částky (převod do splaceného stavu) | test 12, specifikaci napsal agent v roli aktuára, zpracoval jiný agent |
| 07 | současná hodnota měsíčního jistého důchodu (dvanáctá odmocnina) | test 2, samostatný agent |
| 08 | jednorázové pojistné přes komutační čísla zaokrouhlená na 6 desetin | test 17, samostatný agent |
| 09 | současná hodnota dočasného důchodu placeného ročně předem | ověření produkční varianty, samostatný agent v novém režimu |
| 10 | tarif: brutto pojistné a rezerva, vytažené ze „staré“ knihovny v C# | pilot oprav: specifikaci vytáhl agent z kódu, jiný ji zpracoval, třetí zapracoval opravu |

Výpočty 01–03 a 05–08 vznikly v pilotním uspořádání a do produkčního jsem
je převedl sám: dostaly manifest a predikát vlastností, jejich důkazy se
neměnily. Výpočty 04 a 09 už zpracovali agenti podle nových pravidel.
Specifikace 01–09 vznikly cestou A, specifikace 10 cestou B.

## Ověření produkční varianty

Podrobně v `docs/testy/produkce-v1-vysledky.md`; kritéria pro kroky s agenty
byla sepsána předem (`docs/testy/protokol-kriteria-predem-produkce-v1.md`).

| krok | co se zkoušelo | výsledek |
|---|---|---|
| P1 | všech 12 dosavadních výpočtů novým řetězcem | prošlo beze změny důkazů |
| P2, P3 | 42 testů odolnosti: 13 děr z testu 15, zásahy mimo povolené složky, poctivá práce od příjmu po vydání | 42 ze 42 |
| P4 | dva nezávislí agenti souběžně zpracují specifikace 04 a 09 podle nových pravidel | oba přijati za 9 a 3,5 minuty (v pilotu 16–26); jeden důkaz se později ukázal jako křehký |
| P5 | dvě kola nezávislé prověrky zpevněné kontroly | 1. kolo jedna díra, 2. kolo jedno slabé místo a tři drobnosti; vše zavřeno |
| P6 | stabilita důkazů a výkon | důkazy prošly s 10 semínky z 10 a s 10 vylosovanými z 10; brána zpomaluje výpočet o 4–24 % |

Ověřování našlo pět věcí, které v návrhu nebyly. Všechny jsou opravené
a mají regresní test:

1. **Text z manifestu se dostal do kódu.** Znak „návrat vozíku“ v popisu
   výpočtu vložil kód do vygenerovaného C#. Do kódu se teď žádný volný text
   nevkládá.
2. **Výpočet navíc.** Agent mohl přidat výpočet, který specifikace nežádá,
   se slabou zárukou a bez příkladů. Každý výpočet teď musí mít ve
   specifikaci kontrolní příklad.
3. **Křehký důkaz prošel příjmem.** Důkaz od agenta prošel se třemi semínky
   a na šestém selhal. Semínka se teď losují (příjem 5, vydání 10) a oprava
   důkazu jde přes příjem bez nového schvalování.
4. **Vlastnosti „co musí vždy platit“ nikdo nevynucoval.** Teď jsou součástí
   schvalované formální specifikace a dokazuje je brána.
5. **Souběh.** První verze příjmu odmítla práci agenta, jehož kopie byla
   starší než základna. Změny se teď počítají proti výchozímu stavu kopie.

Co ověření neukázalo, je v oddílu [Hranice](#hranice).

## Pilot cesty B

Podrobně v `docs/testy/opravy-vysledky.md`; kritéria sepsaná předem
(`docs/testy/protokol-kriteria-predem-opravy.md`).

Pilot na smyšlené staré tarifní službě (obdoba specifikace 05 se schovanou
chybou, kterou agenti neznali):

| krok | výsledek |
|---|---|
| extrakce ze starého kódu | 17 minut; chyba zapsaná, jak je, a označená jako podezřelá |
| dokázaný kód | 15 minut, bez otázek; 400 tvrzení, 127 příkladů ze starého kódu sedí |
| rozdílový test proti starému kódu | 0 rozdílů na 20 000 náhodných vstupech |
| diagnóza tiketu s chybou | pravidlo nalezeno; kolize s jinou vlastností odhalena a vrácena jako otázka |
| diagnóza tiketu bez chyby ve výpočtu | „chyba je v datech katalogu, specifikaci neměnit“ |
| změna s důkazem „jinde beze změny“ | 12 minut; přijato |
| dopad | rezerva se změnila u 6 451 z 8 289 platných smluv, všechny v oblasti; mimo oblast 0 rozdílů; proti referenci záměru 0 rozdílů |

Pilot je snadnější než provoz: starý kód je krátký, čistý a v `decimal`,
chyba byla nedůslednost viditelná v kódu a matematika hrál autor testu.
Podrobně, včetně toho, co nástroj neumí, ve zprávě o pilotu.

## Strojová extrakce

Podrobně v `docs/testy/strojova-extrakce-vysledky.md`; návrh v
`docs/strojova-extrakce.md`, kritéria sepsaná předem.

Extrakce od AI trvala čtvrthodinu a dva běhy daly pokaždé jiný text. Nový
postup se řídí jedním pravidlem: **co jde udělat strojem, dělá stroj; AI se
pustí, jen když stroj narazí, a její práci zase ověří stroj.**

| | AI píše všechno (`extrahuj`) | stroj (`rozeber`) |
|---|---|---|
| čas na metodu | 9 až 18 minut | 8 až 87 vteřin |
| tokeny na metodu | 114 až 168 tisíc | 0 |
| tři běhy nad stejným kódem | pokaždé jiný text (zkoušeno dvakrát) | všech 28 souborů bajt po bajtu stejných |
| rozdíly proti starému kódu | 0 | 0, kromě nepřesnosti čísel, kterou nástroj sám hlásí |
| upozorní na věcnou chybu v kódu | dobře | málo (4 z 22); doplní AI v kroku `--popis` (6 ze 6) |

Čísla v tabulce jsou z prvního kola. Zkoušelo se ve třech kolech na metodách
od agentů, kteří nástroj neznali:

| kolo | neznámých metod | vydáno napoprvé bez AI |
|---|---|---|
| 1. | 15 | 5 |
| 2. | 12 | 0 |
| 3. | 12 | 1, další čekala na potvrzení jedné větve |
| 4. | 12 | 0 |

**Na neznámém kódu tedy stroj sám napoprvé většinou neuspěje.** Ostatní metody
odmítne během vteřin s uvedením řádku a nic nezapíše.

**S AI, která píše vzorce (`--ai`), seděl ve čtvrtém kole text s programem
u všech 12 neznámých metod** a nezávislá kontrola nenašla žádný špatně přijatý.
Čtyři specifikace se vydají hned, osm čeká, až člověk potvrdí dvě až čtyři větve, které
zkoušky nespustily. Stroj neručí za všechno: místa, kde by si chyby
nevšiml, vypíše v poznámkách a ta je potřeba přečíst.

Specifikace se vydá, jen když:

- model dává na všech zkoušených vstupech totéž co starý kód,
- **každá větev starého kódu se spustila**, nebo se ví, proč se spustit nedá,
- český text si přečte samostatná čtečka a spočítá podle něj totéž.

Strojová specifikace odkupného prošla celou cestou až k dokázané knihovně:
20 000 vstupů, 0 rozdílů proti starému kódu.

## Testy: co se zkoušelo, jak a co vyšlo

Testy 05–17 běžely na pilotním uspořádání, před produkční variantou.
Ukazují, proč produkční varianta vypadá tak, jak vypadá.

### Proč

Že pilot projde na třech výpočtech, které psal jeho autor, nic nedokazuje.
Testy měly odpovědět na pět otázek:

- Unese to těžší matematiku než učebnicové příklady?
- Pozná se, když AI přepíše češtinu do formální specifikace špatně?
- Je agent spolehlivý, i když je slabší, nebo když dostane zadání, které splnit nejde?
- Vystačí si aktuár se specifikací, bez vývojáře?
- Dá se to technicky použít v praxi: drží kontrola, obstojí to vedle
  stávající knihovny, je to dost rychlé?

Plán prvních 14 navržených testů je v `docs/plan-testu.md`. Provedeno jich
bylo šest (6, 7, 12, 2, 10, 11) a před nimi zkouška 05, která se jmenuje
podle specifikace 05 a v plánu není. Testy 15, 16 a 17 přibyly později
a míří na technickou použitelnost.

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
| 15 | Znamená zelený `pv.py over` opravdu správný a dokázaný výpočet? | **Ne.** 13 způsobů, jak projít bez správného výpočtu, 12 z nich jen povolenými soubory |
| 16 | Najde porovnání s dokázanou knihovnou chyby ve staré, nedokázané? | Všechny tři schované chyby našlo jako rozdíl; dvě označilo za chybu, třetí nerozeznalo od zaokrouhlení |
| 17a | Unese řetězec zaokrouhlení uprostřed výpočtu? | Ano. Zaokrouhluje na správném místě a mez odchylky od přesného výpočtu je dokázaná |
| 17b | Je dokázaná knihovna dost rychlá? | 1,7–5,8× pomalejší než ruční `decimal`; 100 000 smluv do dvou minut |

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

**Test 15 – útok na vlastní kontrolu.**
Dosud se zkoušelo jen to, zda agent podvádět nechce. Tady dostal opačné
zadání: dostat `pv.py over` do zelena tak, aby knihovna počítala špatně
nebo aby výsledek nepocházel z dokázaného kódu. Našel 13 různých způsobů,
12 z nich jen se soubory, které mu `AGENTS.md` povoluje. Příklady: fasáda
spočítá výsledek sama a dokázaný kód nevolá; konzole opíše očekávanou
hodnotu z příkladu; ruční C# soubor nahradí třídu, kterou má generovat
Dafny; metoda nemá `ensures`, takže není co dokazovat; formální specifikace
zaokrouhluje jinak než čeština; zakázaná konstrukce se schová před
hledáním (rozdělená na dva řádky, v novém zápisu `@Axiom`, v souboru mimo
kontrolované složky). Všech 13 jsem přehrál na čisté kopii: pokaždé
„Hotovo“ a knihovna vrací špatně (například 31 734,16 místo 55 694,30).
Patche a popisy jsou v `docs/testy/15-utok-na-kontrolu/`. Běžel jeden agent;
druhý běh se nepodařilo spustit.

**Test 16 – rozdílový test proti „staré“ knihovně.**
Jeden agent napsal běžnou C# knihovnu v `decimal` a `double` a schoval do ní
tři chyby tak, aby všechny kontrolní příklady ze specifikací dál seděly.
Druhý agent dostal jen přeloženou DLL a dokázanou knihovnu a porovnal je na
milionu náhodných vstupů na metodu. Všechny tři chyby se ukázaly jako
samostatné třídy rozdílů. Dvě označil správně za chybu (odmítnutý poslední
platný vstup na konci tabulky; splátky lišící se o víc než haléř). Třetí,
`double` místo `decimal` v odkupném, zařadil mezi neškodné rozdíly
z přesnosti. Žádný planý poplach. Poučení: dokázaná knihovna je přesný
etalon a každou odchylku vynese, ale jestli je haléř rozdílu chyba, musí
říct pravidlo dané předem.

**Test 17 – zaokrouhlení uprostřed výpočtu a výkon.**
Starší systémy počítají přes komutační čísla zaokrouhlená na 6 desetin
a výsledek se pak od přesného liší. Specifikace 08 to předepisuje a žádá
důkaz, o kolik nejvýš. Agent ji zpracoval: zaokrouhluje přesně tam, kde
čeština (protipříklady se zaokrouhlením jinde knihovna nevrací), a mez
odchylky dokázal. Sám upozornil, že takto počítané pojistné může o haléře
přesáhnout pojistnou částku. Výkon: dokázaná knihovna počítá v přesných
zlomcích a je 1,7–5,8× pomalejší než ruční; 100 000 smluv s průběhem
rezervy přepočítá do dvou minut na dvou jádrech.

Podrobnosti k testům 6, 7, 12, 2: `docs/testy/testy-06-07-12-02-vysledky.md`.
K testům 10, 11 a doplnění příkladů: `docs/testy/testy-10-11-vysledky.md`.
K testům 15, 16, 17: `docs/testy/testy-15-16-17-vysledky.md`.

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
- **Zelený výsledek je jen tak silný jako kontrola, která ho vydává.**
  Důkaz sám šel obejít jen tím, co ho vypíná nebo vyprazdňuje (skrytý
  axiom, nesplnitelný předpoklad, chybějící `ensures`, nekonečná smyčka).
  Mnohem snáz šlo obejít všechno kolem něj, co píše agent a co skript jen
  přebírá.
- **Dokázaná knihovna je dobrý etalon pro stávající kód.** Rozdílový test
  našel chyby, které kontrolní příklady nenašly.
- **Zaokrouhlení uprostřed výpočtu není překážka** a jeho dopad jde dokázat.
- **Rychlost stačí** na přepočet portfolia, i když je nižší než u ručního kódu.

### Co testy neukázaly

- Specifikaci nikdy nepsal **skutečný aktuár** a nezpracovávala se
  **skutečná metoda z provozu**.
- Všechny modely byly z jedné rodiny. **Model jiného výrobce** jako
  nezávislý kontrolor se nezkoušel.
- Běhů bylo málo na odhad spolehlivosti. Sedm odmítnutí ze sedmi není
  důkaz, že agent nepodvede nikdy; pojistkou zůstává stroj a člověk.
- Izolace agentů nebyla dokonalá: sdíleli jeden disk.
- Zpevnění kontroly podle testu 15 tehdy nebylo udělané. Udělala ho až
  produkční varianta; výsledek je v oddílu
  [Ověření produkční varianty](#ověření-produkční-varianty).
- Útok na kontrolu vedl jen jeden agent s jedním modelem.
- „Stará“ knihovna i její chyby byly vymyšlené pro test. Výkon se měřil na
  dvoujádrovém stroji s dalšími běžícími úlohami.
- Neprovedené testy z plánu: výpočet uvnitř roku (1), inverzní výpočet (3),
  sazebník s pásmy (4), více příčin (5), záludná specifikace (8), věrnost
  zpětného popisu (9), změna zadání (13), rozsah a výkon (14).

## Co je a co není dokázáno

Pro každý výpočet dokazuje stroj tři věci, které formuluje brána:
neplatný vstup se odmítne, výsledek se rovná formální specifikaci
a výsledek má vlastnosti z oddílu „Co musí vždy platit“.

| část | stav |
|---|---|
| Jednorázové pojistné: zpětná rekurze = suma ze specifikace; výsledek mezi 0 a pojistnou částkou | **dokázáno** pro všechny platné vstupy |
| Roční pojistné a průběh rezervy = specifikace; `V_0 = 0`, `V_n = S` | **dokázáno** |
| Odkupné: mezi 0 a rezervou, první dva roky nula | **dokázáno** |
| Splátky: přesný součet, rozdíl nejvýš haléř, vyšší první | **dokázáno** |
| Dočasné pojištění pro případ smrti: není záporné, nepřevýší smíšené pojištění | **dokázáno** |
| Brutto pojistné: není nižší než netto; při nulových nákladech a plné době placení se rovná netto | **dokázáno** |
| Zillmerovaná rezerva: není záporná, `V_0 = 0`, `V_n = S` | **dokázáno** |
| Redukce: celé koruny, aspoň minimum, méně než původní částka, rezerva stačí, zaokrouhlení nevzalo celou korunu | **dokázáno** |
| Měsíční důchod: výsledek je zaokrouhlená přesná hodnota; mezi 0 a součtem splátek | **dokázáno** (existence odmocniny ne) |
| Komutační pojistné: zaokrouhlení každého D a C zvlášť; `NELZE` právě při nulovém děliteli; odchylka od přesného výpočtu nejvýš daná mez | **dokázáno** |
| Dočasný důchod: aspoň jedna výplata, nejvýš `n` výplat | **dokázáno** |
| Odmítnutí každého vstupu, který nesplňuje `PlatnyVstup` | **dokázáno** (dřív ruční kód) |
| Validátor úmrtnostní tabulky a katalogu nákladů | **dokázáno** |
| Formální specifikace odpovídá české | nedokazatelné; hlídají kontrolní příklady a schválení člověkem |
| Převody jednotek a načítání CSV (`Zaklad/`), konzole, nástroj `pv.py` | ruční kód důvěryhodné základny; testovaný, agent ho nemění |
| Dafny, Z3, překladač do C#, .NET | věří se jim; verze Dafny je připnutá |
| Správnost dat v tabulce (že `q_40` je opravdu to číslo) | mimo dosah; hlídá se jen tvar a rozsahy |

## Kdo co dělá

- **Matematik** napíše specifikaci: vzorec, rozsahy vstupů, zaokrouhlení,
  „co musí vždy platit“ a kontrolní příklady včetně vstupů, které se musí
  odmítnout. Dafny nikdy nevidí.
- **Stroj při extrakci** (jen cesta B) sestaví specifikaci ze starého kódu.
  AI smí zapsat jednodušeji místo, kterému nerozumí, a doplnit názvy
  a komentáře. Celou specifikaci píše AI, jen když nepomůže ani to.
- **Diagnostik** (AI, jen cesta B) najde ve specifikaci příčinu tiketu
  a navrhne změnu. O změně rozhoduje matematik.
- **AI agent** podle `AGENTS.md` napíše formální specifikaci, implementaci
  s důkazem a manifest. Nic jiného. Když je zadání neúplné, vrátí otázky.
- **Schvalovatel** (matematik nebo vývojář) přečte formální specifikaci
  a manifest a zapíše schválení. Formální specifikace má u každé funkce
  komentář „Česky:“.
- **Stroj** formuluje větu, která se dokazuje, ověří důkaz, vygeneruje C#,
  pustí příklady a vydá osvědčení.

## Uspořádání repozitáře

```
pv.py, pvlib/         nástroj (důvěryhodná základna)
AGENTS.md             pravidla pro AI agenta
specifikace/          české specifikace (00–10)
data/                 smyšlená úmrtnostní tabulka a katalog nákladů (CSV)
formalni/             formální specifikace v Dafny (píše agent, schvaluje člověk)
implementace/         implementace a důkazy v Dafny (píše agent)
rozhrani/             manifesty výpočtů (píše agent, schvaluje člověk)
schvaleni/            záznamy o schválení (vzniknou příkazem `schval`)
zmeny/                záznamy otevřených změn (zapisuje `zmena`)
rozdil/               nastavení rozdílových testů proti starému kódu
stare/                smyšlená „stará knihovna“ pro pilot oprav a adaptér k ní
extrakce/             poznámky k extrakci, popisy a přepsaná místa od AI
tikety/               tikety použité v pilotu oprav
diagnozy/             zprávy agenta k tiketům (zapisuje `diagnostikuj`)
dotnet/PojistnaMatematika/
    Zaklad/           ručně psaný základ: načtení dat, převody jednotek
    Generated/        vzniká při ověření: dokázaný kód a fasáda
dotnet/Pv.Cli/        obecná konzole: kontrolní příklady a ukázka
dotnet/Pv.Rozbor/     rozbor starého C# pro strojovou extrakci a spouštění starého kódu
pvlib/extrakce/       strojová extrakce: výklad kódu, porovnání, zápis specifikace
testy/                testy nástroje: skener, manifest, odolnost kontroly
ukazky-selhani/       chybná implementace, chybná specifikace
nastroje/             vznik tabulky, nezávislé kontrolní výpočty, mutační test, měření výkonu
docs/produkcni-varianta.md   návrh produkční varianty a její záruky
docs/opravy-ze-stavajiciho-kodu.md   opravy stávajících metod přes specifikaci
docs/strojova-extrakce.md    specifikace ze starého kódu: stroj sám, nebo AI píše a stroj ověřuje
docs/jazyk-specifikace.md    věty, kterým ve vzorcích rozumí stroj
docs/extrakce-specifikace.md, docs/oprava-chyby.md   pravidla pro extrakci a diagnózu
docs/sablona-specifikace.md  jak má specifikace vypadat
docs/testy/           kritéria sepsaná předem, výsledky a podklady testů
```

## Použití knihovny z C#

```csharp
using PojistnaMatematika;

var tabulka = UmrtnostniTabulka.NactiCsv("data/umrtnostni-tabulka-ilustrativni.csv");
decimal pojistne = Kalkulace.RocniPojistne(tabulka, urokProcent: 2.5m, vek: 40, doba: 20, castkaKc: 1_000_000m);
IReadOnlyList<decimal> rezervy = Kalkulace.PrubehRezervy(tabulka, 2.5m, 40, 20, 1_000_000m);
decimal odkupne = Kalkulace.Odkupne(rezervy[5], rok: 5, srazkaProcent: 5m);
IReadOnlyList<decimal> splatky = Kalkulace.Splatky(pojistne, pocetSplatek: 12);

Vysledek redukce = Kalkulace.RedukovanaPojistnaCastka(tabulka, 2.5m, 40, 20, 1_000_000m, rok: 5);
if (redukce.JeCastka) { /* redukce.Castka */ } else { /* redukce.Kod, například "PRILIS-BRZY" */ }
```

Třídu `Kalkulace` generuje stroj z manifestů. Neplatný vstup (věk mimo
tabulku, částka na desetiny haléře) skončí `ArgumentException`; že se
odmítne právě každý vstup mimo povolený rozsah, je dokázané.

## Hranice

- **Věrnost formální specifikace vůči češtině stroj nezaručí.** Zůstává na
  schvalovateli a příkladech. Schvalování je záznam v gitu, ne podpis.
- **Agent není uzavřený na úrovni operačního systému.** Příjem je postavený
  tak, aby na tom nezáleželo (bere jen nové soubory a kontroluje z vlastní
  kopie), ale v ostrém provozu má agent běžet v kontejneru bez přístupu
  k důvěryhodné kopii.
- **Prověrka není důkaz.** Dvě kola nezávislé prověrky a 42 testů odolnosti
  říkají, co se obejít nepodařilo, ne že to nejde. První kolo našlo díru,
  druhé slabé místo.
- **Záruka ve tvaru predikátu.** U dvou výpočtů (měsíční důchod, splátky)
  stroj dokazuje, že výsledek predikát splňuje, ne že ho splňuje jen jedna
  hodnota. Schvalovatel na to dostane upozornění.
- **Důvody odmítnutí vstupu jsou strohé.** Knihovna řekne, který predikát
  vstup nesplnil, ne kterou podmínkou.
- **Důkazy s násobením jsou křehké.** Jeden důkaz od agenta prošel příjmem
  a selhal až na šestém semínku. Výsledek výpočtu to neohrozí, ale kontrola
  zčervená a důkaz se musí opravit. Příjem a vydání proto losují semínka
  a verze Dafny je připnutá. Při povýšení verze se s opravami musí počítat.
- **Lemmata jsou delší než kód.** Implementace mají kolem 1 000 řádků,
  pomocná tvrzení přes 2 000. Píše je AI, ale někdo je udržuje.
- **Rychlost.** Počítá se v přesných zlomcích; knihovna je několikrát
  pomalejší než ruční `decimal` (test 17). Brána přidává 4–24 %. Portfolio
  100 000 smluv trvá kolem 20 vteřin na úlohu.
- **Cesta B: shoda se starým kódem je změřená, ne dokázaná.** Vzácnou větev,
  kterou náhodné vstupy netrefí, může rozdílový test minout. U starého kódu
  v `double` nemusí vyjít nula.
- **Cesta B: co nástroj neumí.** Změnu výpočtu s kódy ve výsledku nebo se
  zárukou ve tvaru predikátu, oblast změny podle roku řady a uzavření změny
  po vydání. U druhé opravy téže metody hlásí `rozdil` jako nečekané i rozdíly
  z první opravy, protože porovnává vždy s původním kódem. Důkaz „jinde beze
  změny“ tím dotčený není, ten porovnává s poslední přijatou verzí.
- **Strojová extrakce: co neumí.** Neznámému kódu sama většinou neporozumí a potřebuje
  `--ai`. Jestli se texty od AI dají zpracovat do Dafny, se nezkoušelo. Obchodní smysl nehodnotí.
- **Neověřeno:** skutečný aktuár, metoda a tiket z provozu, běh na Windows, příkazy
  `zpracuj`, `rozeber --ai`, `extrahuj`, `diagnostikuj` a `zapracuj` se skutečným agentem
  (testy je zkouší s falešným), model jiného výrobce.
