# PV-Dafny: pojistná matematika ze specifikací

Pilot, který zkouší jednu myšlenku: **pojistný matematik píše jen specifikaci,
kód a důkaz jeho správnosti napíše AI a stroj ten důkaz zkontroluje.**
Když je pak ve výpočtu chyba, je ve specifikaci, ne v kódu.

Všechno tu je smyšlené a učebnicové: tři výpočty životního pojištění
a vymyšlená úmrtnostní tabulka. Žádná firemní data ani vzorce.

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

## Rychlý start

Potřebuješ:

- **Python 3.9+**
- **.NET 8 SDK** – <https://dotnet.microsoft.com/download/dotnet/8.0>
- **Dafny 4.11.0** – ZIP pro svůj systém z
  <https://github.com/dafny-lang/dafny/releases/tag/v4.11.0> (obsahuje i Z3),
  rozbalit a složku přidat do `PATH`. Ověř příkazem `dafny --version`.

Nic dalšího se neinstaluje, žádné NuGet balíčky. Všechno běží lokálně.

```
python pv.py over       ověří celý řetězec (asi 15 vteřin)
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

## Co je a co není dokázáno

| část | stav |
|---|---|
| Jednorázové pojistné: zpětná rekurze = suma ze specifikace | **dokázáno** pro všechny platné vstupy |
| Jednorázové pojistné je mezi 0 a pojistnou částkou | **dokázáno** |
| Průběh rezervy: jeden průchod = prospektivní definice | **dokázáno** |
| `V_0 = 0`, `V_n = S` | **dokázáno** |
| Roční pojistné = specifikace | **dokázáno** |
| Odkupné: mezi 0 a rezervou, první dva roky nula | **dokázáno** |
| Splátky: přesný součet, rozdíl nejvýš haléř, vyšší první | **dokázáno** |
| Validátor úmrtnostní tabulky | **dokázáno** |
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
  to kontroluje otiskem souborů před a po.
- **Člověk** (vývojář nebo matematik) přečte formální specifikaci v `formalni/`.
  Je krátká a u každé funkce má komentář „Česky:“. Schválení je v pilotu
  obyčejné review v gitu.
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
- přidat do specifikace 03 přirážku za měsíční placení a nechat ji zpracovat.

## Uspořádání repozitáře

```
pv.py                 jediný vstupní bod
AGENTS.md             pravidla pro AI agenta
specifikace/          české specifikace matematika (00–04)
data/                 smyšlená úmrtnostní tabulka (CSV)
formalni/             formální specifikace v Dafny
implementace/         implementace a důkazy v Dafny
dotnet/PojistnaMatematika/   C# knihovna: Generated/ (ze stroje) + fasáda
dotnet/Pv.Cli/        konzole: ukázka a kontrolní příklady
ukazky-selhani/       chybná implementace, chybná specifikace
nastroje/             vznik tabulky, nezávislý kontrolní výpočet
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

## Co pilot ukázal a kde má hranice

- **Jde to.** Tři výpočty, 79 ověřených tvrzení, 35 kontrolních příkladů,
  celé ověření v řádu vteřin.
- **Důkazy s násobením jsou křehké.** První verze důkazů prošla jen
  s výchozím nastavením řešiče a při jiném náhodném semínku občas spadla.
  Pomohlo oddělit čistou algebru do malých tvrzení (`Algebra` v
  `implementace/Lemmata.dfy`). Současná verze prošla 60 semínky z 60.
  Při povýšení verze Dafny se s tím ale musí počítat.
- **Lemmata jsou delší než kód.** Tři implementace mají dohromady kolem
  250 řádků, pomocná tvrzení přes 300. Píše je AI, ale někdo je udržuje.
- **Kontrolní hodnoty** v pilotu nespočítal matematik v Excelu, ale skript
  `nastroje/kontrolni_vypocet.py` (přesné zlomky, přímo ze sum). Dva příklady
  u každého pojistného jdou ověřit z hlavy a jsou tak popsané ve specifikaci.
- **Přesná aritmetika.** Počítá se ve zlomcích, takže nikde nevzniká
  zaokrouhlovací chyba. Dafny ale nemá `exp`, `ln` ani obecnou mocninu;
  spojité úročení by potřebovalo jiný přístup.
- **Schvalování formální specifikace** je v pilotu jen review v gitu.
  V praxi by to chtělo pevnější proces (kdo, kdy, proti čemu).
- **Ověřeno na Linuxu.** Na Windows pilot zatím neběžel. `pv.py` je psaný
  přenositelně (žádný bash, UTF-8), ale vyzkoušené to není.
- **`pv.py zpracuj` se skutečným agentem** odsud nešlo pustit. Vyzkoušené je
  jen s náhradním příkazem: spuštění, kontrola otisku specifikací
  a následné ověření.
