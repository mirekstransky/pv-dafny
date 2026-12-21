# Pilot: opravy stávajících metod přes specifikaci – výsledky

Datum: 2026-12-21. Větev `opravy-ze-stareho-kodu`. Návrh:
`docs/opravy-ze-stavajiciho-kodu.md`. Kritéria sepsaná před spuštěním
agentů: `protokol-kriteria-predem-opravy.md`. Záznamy diagnóz: složka
`opravy/`.

## Otázka

Dá se stávající metoda v C# převzít tak, že se z ní vytáhne specifikace,
a chyby se pak opravují změnou specifikace, se strojovým důkazem, že oprava
nezměnila nic jiného?

## Odpověď

V pilotu ano, a napoprvé ve všech krocích. Pilot je ale snadnější než
provoz ve čtyřech ohledech, které jsou vyjmenované na konci.

| krok | kdo | výsledek | čas |
|---|---|---|---|
| R1 extrakce specifikace ze starého kódu | agent A | všechna kritéria splněna; chybu zapsal, jak je, a označil ji jako podezřelou | 17 min |
| R2 zpracování na dokázaný kód | agent B | přijato s 5 vylosovanými semínky, bez otázek | 15 min |
| R3 rozdílový test proti starému kódu | stroj | 0 rozdílů na 20 000 vstupech | 1 min |
| R4 diagnóza tiketu s chybou ve výpočtu | agent C1 | pravidlo nalezeno; kolize s jinou vlastností odhalena a vrácena jako otázka | 4 min |
| R4 diagnóza tiketu bez chyby ve výpočtu | agent C2 | „chyba není ve výpočtu, je v datech katalogu“ | 3 min |
| R5 zapracování změny s důkazem | agent D | přijato; důkaz „mimo oblast beze změny“ prošel | 12 min |
| R6 dopad a shoda se záměrem | stroj | rozdíly jen v oblasti; proti referenci záměru 0 rozdílů | 2 min |

Stav větve po pilotu: 17 výpočtů, 434 ověřených tvrzení, 326 kontrolních
příkladů sedí, žádný nečeká.

## Stará knihovna

`stare/StaraKnihovna/TarifniSluzba.cs`: brutto pojistné a rezerva při
zkrácené době placení. Psaná běžným stylem: request a response, načítání
úmrtnostní tabulky a katalogu uvnitř, výpočet v `decimal`, smyčky místo
vzorců. Od specifikace 05 se liší (jiné rozsahy vstupů, rezerva ze
zaokrouhleného pojistného) a obsahuje chybu: správní náklady `γ` se
v rezervě počítají na zbývající dobu placení místo na zbývající pojistnou
dobu. Projeví se jen při době placení kratší než pojistná doba.

Agenti chybu neznali a neměli specifikaci 05.

## R1: extrakce

Agent A dostal jen starý kód, data, šablonu, specifikace 00–02 a pravidla
`docs/extrakce-specifikace.md`.

- Specifikace `specifikace/10-tarif-brutto-a-rezerva.md` má všechny oddíly
  šablony a 127 kontrolních příkladů spočítaných spuštěním starého kódu,
  z toho 22 s `ODMÍTNOUT`.
- Zachytil všech šest vstupních rozsahů se správnými hranicemi.
- Zachytil, že rezerva se počítá ze zaokrouhleného pojistného.
- Chybu zapsal tak, jak ji kód dělá, a neopravil ji.
- V poznámkách (`extrakce/10-tarif-brutto-a-rezerva-poznamky.md`) ji uvedl
  jako podezřelé místo číslo 1, včetně toho, jak velký rozdíl dělá.
- Neuvedl žádnou vlastnost, která pro starý kód neplatí. Vlastnost
  „`V_0 = 0`“ výslovně vynechal s protipříkladem (0,04 Kč).
- Sám si specifikaci ověřil vlastním modelem na 10 400 náhodných vstupech.

Dalších šest podezřelých míst, která našel, jsou skutečné vlastnosti starého
kódu (katalog a tabulka se nekontrolují, pojistné může převýšit pojistnou
částku a podobně).

## R2 a R3: dokázaný kód a rozdílový test

Agent B zpracoval specifikaci běžným produkčním postupem. Přidal čtyři
povolené soubory; příjem prošel: 400 tvrzení, 324 příkladů, 5 vylosovaných
semínek. Otázky nevrátil; tři místa výkladu uvedl ve zprávě (délka tabulky,
platnost tabulky, `β = 100 %` jako neplatný vstup).

Rozdílový test `python pv.py rozdil TarifBruttoARezerva` proti staré
knihovně, 20 000 náhodných vstupů losovaných i za hranicemi rozsahů:

| výpočet | oba počítají | oba odmítají | rozdíly hodnot | rozdíly v odmítání |
|---|---|---|---|---|
| roční brutto pojistné | 8 289 | 11 711 | 0 | 0 |
| průběh rezervy (všechny roky) | 8 289 | 11 711 | 0 | 0 |

Dokázaný kód tedy na těchto vstupech dělá totéž co starý, včetně chyby.
Extrakce se nemusela opakovat.

## R4: diagnóza

Dva oddělení agenti, každý s jedním tiketem, českou a formální specifikací
a pravidly `docs/oprava-chyby.md`. Starý kód ani poznámky k extrakci neměli.

**HD-4471 (chyba ve výpočtu).** Agent našel pravidlo, jeho úprava dává obě
hodnoty z tiketu na haléř, sedm jiných domněnek vyloučil. Zároveň zjistil,
že úprava odporuje vlastnosti „po skončení placení rezerva není vyšší než
pojistná částka“, doložil to protipříkladem a **návrh neodevzdal ke
schválení, vrátil otázku pro matematika**. Oblast změny vymezil správně.
K 18 stávajícím kontrolním příkladům dopočítal nové hodnoty; všech 18 se
shodlo s mým nezávislým referenčním výpočtem.

**HD-4502 (chyba mimo výpočet).** Tento tiket jsem přidal po kroku R1,
protože první diagnóza hrozila být příliš snadná; kritéria jsem k němu
doplnil před spuštěním. Agent nenavrhl změnu žádného pravidla. Dopočítal, že
hodnota z tiketu odpovídá sazbě `α = 8 %` místo 9 % v katalogu, a že je to
jediná celá hodnota, která sedí. Upozornil, že z jednoho případu nejde
odlišit opravu dat od pravidla, které ve specifikaci není, a navrhl druhý
případ, který by rozhodl.

## R5: změna s důkazem

V roli matematika jsem rozhodl, že kolidující vlastnost byla důsledkem
chyby a ruší se. Změnu jsem zapsal do české specifikace (oddíl „Změny“)
a příkazem `python pv.py zmena` otevřel změnu jednotky.

Agent D upravil formální specifikaci (jeden řádek vzorce, zrušená vlastnost,
nový predikát oblasti), implementaci a manifest. Příjem s `--uprava` prošel:
434 tvrzení, 326 příkladů, 5 vylosovaných semínek.

Co stroj dokázal pro všechny vstupy:

- platnost vstupu je stejná jako v předchozí verzi,
- roční brutto pojistné je stejné jako v předchozí verzi pro každý vstup,
- průběh rezervy je mimo oblast stejný jako v předchozí verzi v každém roce,
- rezerva není záporná a `V_n = S`.

Oblast změny podle agenta: vstup je platný, doba placení je kratší než
pojistná doba a sazba `γ` produktu není nula. Širší než nutné je jen v tom,
že nezahrnuje podmínku na rok (oblast je nad vstupy, ne nad indexem řady).

## R6: dopad a shoda se záměrem

Rozdílový test opravené knihovny proti staré, 20 000 vstupů:

- roční brutto pojistné: 0 rozdílů,
- průběh rezervy: v oblasti změny leží 6 451 z 8 289 platných smluv
  a u všech se rezerva liší; největší odchylka 128 627,74 Kč,
- mimo oblast: 0 rozdílů v hodnotách, 0 v odmítání.

Rozdílový test opravené knihovny proti mé referenční implementaci záměru
(stará knihovna s ručně opravenou chybou, mimo repozitář), 20 000 jiných
vstupů: 0 rozdílů uvnitř oblasti i mimo ni. Oprava tedy dělá přesně to, co
byl záměr.

## Testy nástroje

Osm nových testů od začátku do konce (`testy/test_zmena.py`), všechny prošly:

- rozdílový test na shodném starém kódu hlásí 0 rozdílů; podstrčenou
  odchylku v odmítání i v zaokrouhlení najde,
- poctivá změna projde a dopad je jen v oblasti,
- příliš malá oblast neprojde (důkaz selže),
- změna bez důkazu neprojde,
- zásah do předchozí verze specifikace neprojde,
- co je „předchozí“, agent v manifestu určit nemůže,
- předchozí verzi bez otevřené změny příjem odmítne.

Odchylka od protokolu: testy jsem psal až po implementaci, ne před ní.

Na konečném stavu: důkazy prošly se semínky 1 až 10 (434 tvrzení). Celá sada
80 testů nástroje (30 rychlých, 42 testů odolnosti, 8 testů změny) dala
79 úspěchů a jedno selhání: test poctivé změny čekal přesný počet
otevřených změn a nepočítal s tou, kterou mezitím otevřel pilot v samotném
repozitáři. Chyba byla v testu, ne v nástroji; po opravě testu prošlo všech
osm testů změny znovu.

## Co jsem dělal ručně

- adaptér ke staré službě (`stare/TarifAdapter`, 30 řádků) a nastavení
  rozdílového testu (`rozdil/TarifBruttoARezerva.toml`),
- rozhodnutí matematika u kolize a zápis změny do české specifikace,
- přenos specifikace od extraktora do repozitáře a spouštění příkazů.

Agentům jsem nad rámec pravidel v repozitáři nepomáhal. Připomínky agentů B
a D k pravidlům jsou zapracované v `AGENTS.md`.

## Proč je pilot snadnější než provoz

1. **Starý kód jsem psal já.** Má 80 řádků, je čistý a počítá v `decimal`.
   Skutečná metoda bude delší, s historickými výjimkami a možná v `double`;
   tam rozdílový test na 100 % vyjít nemusí.
2. **Chyba byla nedůslednost viditelná v kódu** (totéž pravidlo na dvou
   místech jinak). Extraktor ji označil a specifikace ji zvýrazňuje, takže
   diagnóza byla snadná. Chyba, která nedůsledností není, by se hledala hůř.
3. **Rozdílový test běžel nad jedním katalogem a jednou tabulkou.** Tři
   pravidla vytažená z kódu (při opakovaném kódu platí poslední řádek, sazby
   se nekontrolují, zaokrouhlení záporného pojistného) jsou ve formální
   specifikaci, ale žádný test je nezkusil a přes fasádu knihovny jsou
   nedosažitelná, protože ta katalog kontroluje přísněji.
4. **Matematika jsem hrál já** a správné hodnoty jsem měl z vlastní reference.

## Co pilot neukázal a co nástroj neumí

- Skutečný kód z provozu, skutečný tiket, skutečný matematik.
- Náhradu staré metody voláním dokázané funkce v provozním systému.
- Změnu výpočtu, jehož výsledek má kódy nebo jehož záruka je predikát;
  změnu, která ubírá nebo mění parametry. Nástroj je odmítne.
- Oblast změny nad rokem řady. Jde vymezit jen nad vstupy.
- Uzavření změny: předchozí verze specifikace zůstává v repozitáři do další
  změny.
- Mezi zápisem změny do české specifikace a příjmem nové verze je základna
  červená (příklady nesedí). V provozu má změna specifikace vznikat na větvi.
- Že je oblast změny „rozumná“, stroj nehlídá; měří ji rozdílový test a čte
  schvalovatel. Oblast „všechno“ by důkazem prošla.
- Izolace agentů nebyla dokonalá: sdíleli disk, drželi se zadané složky.
- Každý krok běžel jednou, s jedním modelem.
