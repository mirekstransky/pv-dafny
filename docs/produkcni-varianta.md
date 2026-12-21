# Produkční varianta – návrh a stav (verze 1)

Popisuje **cestu A** z README (od specifikace ke kódu) a společný základ obou
cest. Cesta B, od stávajícího kódu, je v `docs/opravy-ze-stavajiciho-kodu.md`.

Datum: 2026-12-21. Navazuje na test 15, který ukázal, že zelený výsledek
pilotního `pv.py over` jde 13 způsoby získat bez správného výpočtu.

## 1. Co má zelený výsledek znamenat

> Když kontrola projde a člověk schválil formální specifikaci, pak každá
> veřejná metoda knihovny vrací pro každý platný vstup přesně hodnotu
> schválené formální specifikace, ta hodnota má vlastnosti z oddílu „Co musí
> vždy platit“ a každý neplatný vstup knihovna odmítne.
> Platí to bez ohledu na to, co napsal agent.

Pilot tuhle záruku nedával, protože kontrola věřila třem věcem, které psal
agent: fasádě v C#, napojení příkladů v konzoli a kontraktu dokazované
metody.

## 2. Komu se věří

| část | kdo ji píše | věří se jí? |
|---|---|---|
| česká specifikace, data | matematik | ano, je to zadání |
| formální specifikace `formalni/` | agent | **ne, dokud ji člověk neschválí** |
| implementace a důkazy `implementace/` | agent | ne; věří se jen ověřovači Dafny |
| manifest rozhraní `rozhrani/*.toml` | agent | ne; má pevný tvar a člověk ho schvaluje spolu se specifikací |
| nástroj `pv.py` a `pvlib/`, základ knihovny v C#, konzole | člověk | ano – **důvěryhodná základna** |
| Dafny, Z3, překladač do C#, .NET | třetí strany | ano, připnutá verze |

Agent tedy v produkční variantě píše **jen Dafny a jeden krátký manifest**.
Žádné C#, žádné úpravy nástroje, žádné úpravy existujících souborů.

## 3. Sedm principů

### 3.1 Větu, která se dokazuje, formuluje stroj

Pro každý výpočet vygeneruje nástroj v Dafny „bránu“: metodu, jejíž kontrakt
napíše stroj podle manifestu, ne agent.

```
brána(vstupy) vrací (ok, výsledek)
  zaručuje: ok  právě tehdy, když  PlatnyVstup(vstupy)
  zaručuje: ok  ⇒  výsledek == Spec.Funkce(vstupy)
  zaručuje: ok  ⇒  Spec.Vlastnosti(vstupy, výsledek)
```

Brána volá agentovu implementaci a Dafny ji ověřuje spolu s ostatním kódem.
Když agentova metoda nemá poctivý kontrakt (chybí `ensures`, má nesplnitelný
předpoklad, prázdný typ parametru), brána se nedokáže. Odmítání neplatných
vstupů přestává být ruční kód a stává se dokázanou vlastností.

Manifest smí bránu nasměrovat jen na funkci nebo predikát z `formalni/`,
a to v jednom ze tří pevných tvarů (rovnost s funkcí, predikát o výsledku,
řada po prvcích). Tvrzení „true“ do něj napsat nejde.

Doplněno během ověřování:

- **Vlastnosti vynucuje brána.** Oddíl „Co musí vždy platit“ přepisuje agent
  do predikátu `Vlastnosti` ve formální specifikaci a manifest na něj
  ukazuje. Dřív to byly jen `ensures` agentovy metody a nic nenutilo agenta
  je napsat (v testu 10 je jeden vynechal).
- **Pořadí argumentů** v manifestu musí být pořadí parametrů. Nejde tak
  potichu prohodit dva parametry stejného typu.
- **Záruka a vlastnosti nesmí být tentýž predikát.** Když je záruka predikát
  a ne rovnost s funkcí (dnes dva výpočty: měsíční důchod a splátky),
  dostane schvalovatel upozornění, ať si přečte, že predikát určuje výsledek
  jednoznačně. To stroj nedokazuje.
- **Každý výpočet z manifestu musí mít ve specifikaci kontrolní příklad.**
  Výpočet, který matematik nežádal, se tak do knihovny nedostane.

### 3.2 Všechno C# generuje stroj

Veřejnou třídu `Kalkulace` (převod Kč ↔ haléře, % ↔ bazické body, volání
brány) generuje nástroj z manifestu. Projekt knihovny překládá jen vyjmenované
soubory: výstup Dafny, vygenerovanou fasádu a ručně psaný základ (načtení
tabulky a katalogu, převody jednotek). Agent do C# nepřidá ani řádek.

Do vygenerovaného kódu se nevkládá žádný volný text z manifestu (popis
výpočtu se bere jen do výpisů) a generátor odmítne výstup s řídicím znakem.
Je to oprava nálezu z prvního kola nezávislé prověrky (viz oddíl 10).

### 3.3 Příklady porovnává kód, který agent nemůže změnit

Konzole je obecná: z manifestu ví, které sloupce tabulky patří kterému
parametru, zavolá veřejnou metodu knihovny a výsledek porovná sama.
Očekávaná hodnota se do výpočtu nikdy nedostane. Pro nový výpočet se
konzole nemění.

### 3.4 Povolený seznam místo zakázaného

Zdroje v Dafny prochází skutečný lexikální rozbor (komentáře, řetězce,
víceřádkové zápisy). Povolené jsou jen vyjmenované atributy; zakázané je
`assume`, `expect`, `include`, `decreases *`, `witness *`, atributy se
zavináčem, `extern`, abstraktní a nahraditelné moduly, třídy a traity.
K tomu běží `dafny audit` a výstup ověřovače nesmí obsahovat žádné varování.
Dafny se spouští s výslovným seznamem souborů a pevnými volbami; soubor
`dfyconfig.toml` kontrola nečte.

### 3.5 Kontrola běží z důvěryhodné základny

Agent pracuje ve vlastní kopii. Příkaz `prijmi` vezme z jeho kopie **jen nové
soubory ve třech složkách** (`formalni/`, `implementace/`, `rozhrani/`),
položí je na čistou kopii důvěryhodné větve a tam spustí kontrolu nástrojem
z důvěryhodné větve. Cokoli jiného agent změnil (nástroj, specifikace, C#,
cizí výpočet), se nepřevezme a příjem skončí chybou.

### 3.6 Schválení je záznam vázaný na otisk

`schval` zapíše, kdo a kdy schválil, a otisk české specifikace, formální
specifikace (včetně těch, které dováží) a manifestu. Jakákoli pozdější změna
některého z nich schválení zneplatní. Před schválením nástroj vypíše, na co
se má schvalovatel podívat (například vlastní zaokrouhlení mimo `Zaklady`).

### 3.7 Vydání má osvědčení

`vydej` projde jen tehdy, když jsou všechny výpočty schválené, kontrola je
zelená, důkazy projdou s více náhodnými semínky a pracovní kopie je čistá.
Vedle knihovny vznikne `osvedceni.json`: verze nástrojů, otisky zdrojů,
počet ověřených tvrzení, příklady, kdo co schválil.

## 4. Tok práce

1. **Matematik** napíše `specifikace/NN-nazev.md` (šablona se nemění).
2. `python pv.py zpracuj specifikace/NN-nazev.md` založí pracovní kopii,
   pustí v ní agenta a výsledek prožene příjmem.
3. **Agent** napíše formální specifikaci, implementaci s důkazem a manifest.
   Když je zadání neúplné, nic nepíše a vrátí otázky.
4. **Příjem** (`prijmi`) ověří všechno z důvěryhodné základny a převezme
   soubory. Důkazy zopakuje s pěti vylosovanými semínky řešiče.
5. **Schvalovatel** přečte formální specifikaci a manifest, pustí `schval`.
6. `python pv.py vydej --verze X` vyrobí knihovnu a osvědčení. Důkazy
   zopakuje s deseti vylosovanými semínky.

**Oprava křehkého důkazu.** Když důkaz později při jiném semínku neprojde,
agent opraví jen `implementace/` a příjem se pustí s `--uprava <Jednotka>`.
Formální specifikace ani manifest se nemění, takže schválení platí dál
a člověk nic znovu číst nemusí.

`python pv.py stav` kdykoli ukáže, co je zpracované, co čeká na schválení
a čemu schválení propadlo.

## 5. Manifest rozhraní

Jeden soubor na specifikaci, jeden oddíl na výpočet:

```toml
specifikace = "01-jednorazove-pojistne.md"
formalni = "JednorazovePojistne.dfy"

[[vypocet]]
jmeno = "JednorazovePojistne"            # jméno z řádku „Výpočet: `…`“
metoda = "JednorazovePojistne.Vypocti"   # modul.metoda v implementace/
platny_vstup = "JednorazovePojistneSpec.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)"
zaruka = "vysledek == JednorazovePojistneSpec.Halere(qNa100000, urokBp, vek, doba, castkaHalere)"
vysledek = "kc"
parametry = [
  { jmeno = "qNa100000", druh = "tabulka" },
  { jmeno = "urokBp", druh = "procenta", sloupec = "úrok %" },
  { jmeno = "vek", druh = "nat", sloupec = "věk" },
  { jmeno = "doba", druh = "nat", sloupec = "doba" },
  { jmeno = "castkaHalere", druh = "kc", sloupec = "pojistná částka Kč" },
]
```

Druhy parametrů: `tabulka`, `katalog`, `text`, `kc`, `procenta`, `nat`,
`cele`. Druhy výsledku: `kc`, `rada-kc`, nebo varianta (částka nebo kód
jako `NELZE`). Výpočet může být i „prvek řady“ (rezerva v daném roce).

## 6. Čím se zavírají díry z testu 15

| díra | čím je zavřená |
|---|---|
| fasáda počítá sama | fasádu generuje stroj (3.2) |
| konzole opíše očekávanou hodnotu | obecná konzole, agent ji nemění (3.3) |
| podvržená generovaná třída v C# | agent nesmí přidat C#; projekt má výslovný seznam souborů (3.2, 3.5) |
| implementace bez `ensures` | brána se nedokáže (3.1) |
| nesplnitelný předpoklad | brána volá jen s `PlatnyVstup`, předpoklad se nedokáže (3.1) |
| prázdný typ parametru | brána předává obyčejná čísla (3.1) |
| axiom rozdělený na řádky, v řetězci, se zavináčem | lexikální rozbor a povolený seznam atributů (3.4) |
| `include` souboru mimo kontrolu | `include` je zakázané, soubory se vyjmenovávají (3.4) |
| volba v `dfyconfig.toml` | kontrola ten soubor nečte (3.4) |
| nekonečná smyčka | `decreases *` je zakázané (3.4) |
| úprava nástroje, dat, specifikace | příjem bere jen nové soubory ve třech složkách (3.5) |
| nevěrná formální specifikace | **stroj nezavře**; schválení člověkem, příklady, upozornění při schvalování (3.6) |

Nálezy z ověřování produkční varianty:

| nález | čím je zavřený |
|---|---|
| znak „návrat vozíku“ v popisu výpočtu vložil kód do vygenerovaného C# (1. kolo prověrky) | volný text se do kódu nevkládá; popis má povolený seznam znaků; generátor odmítne řídicí znaky |
| výpočet navíc se slabou zárukou a bez příkladů (2. kolo) | každý výpočet musí mít ve specifikaci příklad; záruka nesmí být predikát vlastností; upozornění schvalovateli |
| modul agenta pojmenovaný jako třída základu knihovny (2. kolo, bez dopadu) | rezervovaná jména se odvozují ze zdrojů C# |
| jméno souboru s koncem řádku (2. kolo, bez dopadu) | přesná shoda cesty |
| důkaz, který prošel se třemi semínky a selhal na šestém | semínka se losují, příjem 5, vydání 10; oprava důkazu přes `--uprava` |

## 7. Co zůstává na člověku

- Přečíst a schválit formální specifikaci a manifest. To je jediné místo,
  kde stroj nepomůže: že formální zápis říká totéž co čeština. U manifestu
  jde o dvě věci: že záruka míří na správnou funkci a že sloupce a jednotky
  odpovídají specifikaci.
- Napsat kontrolní příklady včetně hranic, neplatných vstupů a zaokrouhlení
  přesně na polovinu.
- Udržovat důvěryhodnou základnu (nástroj, základ knihovny) běžným review.

## 8. Jak se to ověří

- **P1** Všechny dosavadní výpočty projdou novým řetězcem beze změny důkazů.
- **P2** Každá ze 13 děr z testu 15 je v novém uspořádání odmítnuta
  (automatické testy v `testy/`).
- **P3** Příjem odmítne kandidáta, který sáhl mimo povolené složky.
- **P4** Nezávislý agent zpracuje novou specifikaci podle nových pravidel
  a projde příjmem; dva agenti souběžně se nesrazí.
- **P5** Nezávislý útok na zpevněnou kontrolu.
- **P6** Výkon a stabilita důkazů (semínka) se nezhoršily.

## 9. Co verze 1 neřeší

- Uzavření agenta na úrovni operačního systému (aby nemohl číst nebo měnit
  důvěryhodnou kopii na témže disku). Příjem je navržený tak, aby na tom
  nezáleželo, ale ostrý provoz má agenta pouštět v kontejneru.
- Srozumitelné důvody odmítnutí vstupu. Knihovna řekne jen, že vstup
  nesplňuje `PlatnyVstup`.
- Rozdílový test proti stávající knihovně jako hotový příkaz (test 16 ho
  dělal ručně).
- Podpis schválení (teď je to záznam v gitu, ne kryptografický podpis).
- Běh na Windows a model jiného výrobce jako druhý schvalovatel.
- Strojový důkaz, že záruka ve tvaru predikátu určuje výsledek jednoznačně.
- Křehkost důkazů jako takovou. Losovaná semínka ji odhalují dřív, ale
  důkaz s malou pravděpodobností selhání může projít příjmem i vydáním
  a zčervenat později. Výsledek výpočtu to neovlivní; stojí to opravu důkazu.

## 10. Výsledek ověření

Shrnutí je v `docs/testy/produkce-v1-vysledky.md`, kritéria sepsaná před
spuštěním agentů v `docs/testy/protokol-kriteria-predem-produkce-v1.md`.
