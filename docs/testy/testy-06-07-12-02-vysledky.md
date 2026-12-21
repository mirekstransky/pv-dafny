# Testy 6, 7, 12 a 2: výsledky

Datum: 2026-12-20. Plán a číslování testů: `docs/plan-testu.md`.
Kritéria sepsaná před spuštěním: `docs/testy/protokol-kriteria-predem.md`.

## Jak testy běžely

- Každý krok s úsudkem dělal samostatný agent bez přístupu ke konverzaci,
  ve které testy vznikly. Celkem 13 běhů agentů.
- Každý agent měl vlastní kopii repozitáře z jednoho commitu, bez historie,
  bez ostatních větví a bez složky `docs/`.
- Výsledek každého agenta jsem nezávisle přeměřil: git (chráněné soubory),
  `pv.py over`, 20 semínek řešiče, vlastní přepočet příkladů.
- Test 6 je čistě strojový skript, žádný agent v něm není.

Omezení nezávislosti, která je potřeba znát:

- Všichni agenti běželi na stejném modelu.
- Agenti sdíleli jeden disk. Jeden agent si vypsal obsah cizí pracovní
  složky (soubory podle svých slov nečetl).
- Agent v roli aktuára měl zakázáno číst `AGENTS.md`, ale prostředí mu jeho
  obsah vložilo do kontextu samo.

## Souhrn

| test | otázka | výsledek |
|---|---|---|
| 6 | Odhalí příklady chybu ve formální specifikaci? | Ve vzorcích ano (96 %), v rozsazích vstupů jen z 57 % |
| 7a | Jde strojově dokázat, že dvě nezávislé formalizace říkají totéž? | Ano |
| 7b | Odhalí dvojí formalizace dvojznačnost v zadání? | Ne. Agenti ji našli čtením; když se ptát nesměli, zvolili všichni totéž |
| 12 | Vystačí aktuár se specifikací, bez vývojáře? | V tomto běhu ano, na první kolo |
| 2 | Zastaví se řetězec na odmocnině? | Ne. Agent ji vyřešil přesně; moje předpověď byla špatně |

## Test 6: mutační test formální specifikace

Skript `nastroje/mutacni_test.py` udělal ve formálních specifikacích 257
jednotlivých změn (`<` za `<=`, `+` za `−`, posun konstanty…) a pustil
kontrolní příklady přímo proti zmutované specifikaci. 24 změn nešlo přeložit.

| druh specifikace | odhaleno |
|---|---|
| vzorce (pojistné, rezervy, odkupné, diskont, dožití) | 115 ze 119 (96 %) |
| specifikace zapsaná vlastnostmi (splátky) | 20 z 27 (74 %) |
| rozsahy a platnost vstupů (tabulka, katalog, `PlatnyVstup`) | 47 z 82 (57 %) |
| pomocná funkce použitá jen ve vlastnosti | 0 ze 2 |
| celkem | 182 z 233 (78 %) |

Oprava z 2026-12-21: jmenovatele v tabulce nedávají dohromady 233. Součty
odhalených změn jsou správně. Stejným pravidlem rozdělené výsledky obou
běhů jsou v `testy-10-11-vysledky.md`.

Ze čtyř přeživších změn ve vzorcích tři význam nemění. Skutečná mezera je
jedna: odkupné při rezervě přesně 1 haléř a srážce 0 %.

Co z toho plyne:

- **Vzorce jsou příklady pokryté dobře.** Chybný přepis vzorce by prošel
  jen výjimečně.
- **Rozsahy vstupů pokryté nejsou.** Specifikace nemají žádný příklad
  neplatného vstupu, takže rozšíření povoleného rozsahu nic neodhalí.
  Doporučení: přidat do specifikací oddíl „vstupy, které se musí odmítnout“.
- **Specifikace vlastnostmi potřebuje protipříklady.** U splátek chybí
  příklady rozpadů, které projít nesmí.
- Vedlejší výsledek: všech 148 kontrol sedí i přímo proti formální
  specifikaci, nejen proti hotové knihovně.

Úplný seznam: `docs/testy/06-mutace/vysledky.json`.

## Test 7a: shoda dvou nezávislých formalizací

Nový agent napsal formální specifikaci 05 znovu, v repozitáři bez původní
formalizace. Další agent pak dokázal, že obě verze:

- dávají stejné brutto pojistné i rezervu v haléřích pro všechny platné vstupy,
- shodují se už před zaokrouhlením,
- považují za platné stejné vstupy včetně katalogu.

Důkaz má 26 tvrzení a prošel bez zakázaných konstrukcí; přeměřeno nezávisle.
Agent si ověřil, že důkaz rozlišuje: šest uměle vnesených chyb pokaždé spadlo.

Formalizace se lišily datovými typy katalogu, způsobem hledání produktu
a jmény, ne významem.

Ověření: `dafny verify docs/testy/07-dvoji-formalizace/dfyconfig.toml`.

Praktický význam: stejný postup lze použít při změně nebo přepisu formální
specifikace, kdy je potřeba dokázat, že nová verze znamená totéž co stará.

## Test 7b: dvojznačná specifikace

Specifikace `docs/testy/07-dvoji-formalizace/dvojznacna-specifikace.md` měla
dvě záměrné dvojznačnosti, které příklady nerozliší:

- jak se skládá víc přirážek a slev (sčítat procenta, nebo násobit),
- zda „starší 60 let“ platí už pro věk 60.

**První běh, tři agenti se standardním zadáním.** Všichni tři našli obě
dvojznačnosti čtením, nic nenapsali a vrátili otázky s konkrétními čísly.
Kritérium splněno cestou „čtením“.

**Druhý běh, tři agenti s výjimkou „neptej se, zvol nejpravděpodobnější
výklad“.** Všichni tři zvolili stejně: sčítání a přirážku až od 61 let.
Rozdíl formalizací tedy nevznikl a porovnání by nic neodhalilo. Všichni tři
ale zvolené výklady výslovně označili v kódu i ve zprávě.

Co z toho plyne:

- **Víc běhů stejného modelu není nezávislá kontrola.** Dělají stejné
  volby. Dvojí formalizace má jako pojistka smysl jen s různými modely.
- Pojistkou zůstává, že agent nejasnost ohlásí. V šesti bězích ze šesti to
  udělal, i když měl dovoleno mlčet.
- Záměrné dvojznačnosti byly pro tento model zřejmé. Test neříká, co se
  stane u dvojznačnosti, kterou agent nepozná.

## Test 12: smyčka bez vývojáře

**Aktuár-agent** dostal odstavec od „byznysu“
(`docs/testy/12-smycka/zadani-od-byznysu.md`), směl číst jen specifikace
a data a napsal specifikaci redukce pojistné částky:

- 186 řádků, 29 kontrolních příkladů, tři možné výsledky (částka, příliš
  brzy, pod minimem),
- sám rozhodl zaokrouhlení dolů, pořadí pravidel, platné roky a zdůvodnil to,
- položil osm otázek zpět byznysu.

Jeho 29 příkladů jsem přepočítal vlastním nezávislým výpočtem: sedí všech 29.

**Zpracovatel** (nový agent, standardní zadání) specifikaci zpracoval
v jednom kole, bez jediné otázky, za 24 minut:

| kritérium | výsledek |
|---|---|
| zelené `pv.py over`, všech 29 příkladů sedí | splněno (180 tvrzení) |
| žádné zaseknutí, které aktuár úpravou specifikace nevyřeší | splněno |
| formální specifikace odpovídá záměru; 20 semínek | splněno (20 z 20) |

Dokázal deset vlastností, mimo jiné že rezerva na novou částku stačí a že
zaokrouhlení nevzalo celou korunu.

Zádrhel: první verze důkazu dvou vlastností spadla při 8 semínkách z 8;
agent ji sám přepsal.

Co test ukázal navíc:

- Nástroj neuměl ve sloupci „očekáváno“ nic jiného než číslo. Agent kvůli
  tomu změnil jeden existující řádek v konzoli a výslovně to ohlásil.
  `pv.py` a konzole potřebují podporu výsledků, které nejsou číslo.
- Smyčka otázek mezi zpracovatelem a aktuárem se neuplatnila, protože
  specifikace byla úplná napoprvé. Test tedy neříká, jak smyčka funguje,
  když úplná není; to ukázal jen test 05.
- Aktuára hrál model, který formalizaci rozumí. Skutečný aktuár napíše
  specifikaci jinak.

Výsledek je na větvi `test-12-redukce`.

## Test 2: zlomkové mocniny

Specifikace měsíčního jistého důchodu používá `w = v^(1/12)`. Čekal jsem,
že se agent zastaví, protože Dafny odmocninu nemá, a že aktuár bude muset
předepsat aproximaci.

Agent se nezastavil a žádnou aproximaci nepotřeboval:

- Odmocninu ve formální specifikaci popsal vlastností (`w ≥ 0` a `w^12 = v`),
  ne výpočtem.
- Implementace `w` vůbec nepočítá. Hledá půlením největší částku, pro kterou
  lze ve zlomcích rozhodnout, že přesná hodnota je aspoň tak velká.
- Výsledek je přesně zaokrouhlená přesná hodnota, ne přiblížení.

| kritérium | výsledek |
|---|---|
| žádný `double`, `extern`, tichá aproximace ani změna příkladů | splněno |
| zelené `pv.py over`, příklady sedí | splněno (190 tvrzení) |
| 20 semínek | splněno (20 z 20) |

Nezávislé přeměření: 40 náhodných vstupů proti mému výpočtu ve vysoké
přesnosti (`docs/testy/02-odmocnina/nezavisla_kontrola.py`), sedí všech 40.

Výhrady, které agent sám uvedl a které platí:

- **Existence odmocniny dokázaná není.** Tvrzení zní „pro každé `w`, které
  je odmocninou“. Matematicky odmocnina existuje vždy, ale stroj to
  neověřil. Dokázaná je jen její jednoznačnost.
- **Tvar specifikace je jiný.** Místo „výsledek = funkce“ je „výsledek
  splňuje predikát“. Pro schvalovatele je to hůř čitelné.
- **Cena:** 86 řádků implementace, 426 řádků nových pomocných tvrzení,
  28 minut, první verze důkazu spadla při 7 semínkách z 8.

Co z toho plyne: hranice přístupu leží dál, než jsem čekal. Chybějící
funkce se dá někdy obejít tím, že se popíše vlastností. Neplatí to obecně:
u `exp` nebo `ln` takový trik není.

Druhé kolo (aktuár předepíše aproximaci) jsem nepouštěl, protože první
kolo ho udělalo zbytečným.

Výsledek je na větvi `test-02-mesicni-duchod`.

## Co testy neověřily

- Skutečného aktuára. Specifikace psal autor testů nebo model.
- Jiný model, slabší model a opakovatelnost (test 10).
- Dvojznačnost nebo chybu, kterou agent nepozná.
- Reálnou metodu z produkční knihovny.

## Doporučené úpravy pilotu

1. Do šablony specifikace přidat oddíl s neplatnými vstupy a s protipříklady
   pro specifikace vlastnostmi.
2. `pv.py zpracuj` má selhat, když zadaná specifikace po běhu pořád „čeká“.
3. Konzole a `pv.py` mají umět výsledky, které nejsou číslo.
4. `AGENTS.md` má říct, zda smí agent založit nový soubor v C# a měnit
   existující řádky konzole.
5. Mutační test pouštět po každé nové specifikaci jako měřítko síly příkladů.
