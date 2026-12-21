# Poznámky k extrakci 10 – Tarif: roční brutto pojistné a rezerva

Zdroj: `stare/StaraKnihovna/TarifniSluzba.cs` (metoda `TarifniSluzba.Vypocti`
a vše, co volá), `UlozisteDat.cs`, `Zpravy.cs`. Čísla řádků níže jsou z těchto
souborů.

Specifikace `specifikace/10-tarif-brutto-a-rezerva.md` popisuje, co kód dělá.
Nic z níže uvedeného jsem v ní neopravil.

## Podezřelá místa

### 1. Sazba γ se v pojistném a v rezervě násobí jiným důchodem

- **Kde:** `TarifniSluzba.cs`, řádek 33 (pojistné) proti řádku 43 (rezerva).
- **Co kód dělá:** v pojistném je `γ · ä(x, n)`, tedy důchod na celou
  pojistnou dobu. V rezervě je `γ · S · ä(x+t, z)`, kde `z` je zbývající
  doba **placení** (`m − t`, po skončení placení 0).
- **Proč je to podezřelé:** totéž pravidlo se na dvou místech počítá jinak.
  Když je doba placení kratší než pojistná doba, pojistné vybere náklady `γ`
  i za roky `m … n−1`, ale rezerva je od roku `m` jen `S · A(x+t, n−t)` a
  žádnou část na tyto náklady nedrží. U jednorázově placené smlouvy
  (`m = 1`) tak z rezervy zmizí celá tato složka hned od roku 1. Pro `m = n`
  se obě místa shodují a rozdíl se neprojeví.
- **Velikost** (můj vlastní propočet, ne výstup kódu): SMISENE-A, věk 40,
  doba 20, doba placení 10, úrok 2,5 %, S = 1 000 000. Kód dává
  `V_10 = 786 138,83`; s důchodem na zbývající pojistnou dobu v rezervě by
  vyšlo 799 291,29 (o 13 152,46 víc). Naopak kdyby se `γ` i v pojistném
  bralo jen přes dobu placení, vyšlo by pojistné 79 380,85 místo 80 564,95.
- Který z obou výkladů je zamýšlený, z kódu nepoznám.
- **Ve specifikaci:** zapsáno tak, jak to kód dělá (krok 1 s `ä(x, n)`,
  krok 2 s `ä(x+t, z)`), s výslovným upozorněním.

### 2. Rezerva se počítá ze zaokrouhleného pojistného

- **Kde:** řádek 35 (zaokrouhlení `brutto`) a řádek 44 (použití v rezervě).
- **Co kód dělá:** do rezervy vstupuje pojistné už zaokrouhlené na haléře.
- **Proč je to podezřelé:** specifikace 02 říká opak („rezerva se počítá
  z nezaokrouhleného ročního pojistného“) a specifikace 00 říká, že se
  průběžně nezaokrouhluje. Dvě metody téže knihovny se tedy chovají různě.
  Důsledky jsou v haléřích: BEZ-NAKLADU, věk 40, doba 20, úrok 2,5 %,
  S = 1 000 000, rok 1 dává 39 051,92 (specifikace 02 má 39 051,93), a
  rezerva v roce 0 u produktu bez nákladů není vždy nula (BEZ-NAKLADU,
  věk 60, doba 10, úrok 0 %, S = 100 000 dává 0,04). U produktů s náklady
  jde o rozdíl až několika haléřů (SMISENE-A, věk 40, doba 20, úrok 0 %,
  S = 500 000, rok 1: 8 217,46 proti 8 217,38 z nezaokrouhleného).
- Nemusí to být chyba (počítat se skutečně placeným pojistným dává smysl),
  ale je to nedůslednost mezi metodami.
- **Ve specifikaci:** zapsáno výslovně ve vzorci i v oddílu Zaokrouhlení.

### 3. Záporná rezerva se bez stopy nahradí nulou

- **Kde:** řádek 46.
- **Co kód dělá:** `R_t < 0` se změní na 0 a teprve pak se zaokrouhlí.
- **Proč to uvádím:** v prvních letech je rezerva před oříznutím výrazně
  záporná (v roce 0 zhruba `−α · S`, u SMISENE-C věk 30, doba 30 jsou nulové
  roky 0 až 3) a volající se o tom nedozví. Při kratší době placení se do
  záporné hodnoty v roce 0 promítá i rozdíl z bodu 1 (SMISENE-A, věk 40,
  doba 20, doba placení 10: `R_0 = −44 985,76`, z toho `−35 000` je `α · S`).
  Nulování záporné rezervy je běžná praxe, takže to nejspíš chyba není; je
  ale dobré, aby to matematik potvrdil.
- **Ve specifikaci:** zapsáno jako pravidlo, s příklady z obou stran.

### 4. Hodnoty katalogu nákladů se nekontrolují

- **Kde:** `UlozisteDat.cs`, řádky 35–55; dělení na řádku 35 v
  `TarifniSluzba.cs`.
- **Co kód dělá:** sazby přečte a použije bez jakékoli kontroly. Vyzkoušel
  jsem to na kopii dat s upraveným katalogem:
  - `β = 100 %`: výpočet spadne na dělení nulou (`DivideByZeroException`).
    Je to jiný druh chyby než u neplatného vstupu; spouštěcí program ji
    nezachytí a nevypíše řádek `CHYBA`, ale skončí pádem.
  - `β = 150 %`: vyjde záporné pojistné (−87 473,87) a výpočet proběhne.
  - záporné sazby: výpočet proběhne, vyjde záporné pojistné.
  - stejný kód produktu dvakrát: platí poslední řádek, bez upozornění.
  - sazba s desetinnou částí bazického bodu (350,5): přijme se.
- **Proč je to podezřelé:** chybně vyplněný katalog dá nesmyslný výsledek
  místo odmítnutí.
- **Ve specifikaci:** popsáno v oddílu „Katalog nákladů“. Žádné pravidlo pro
  platnost katalogu jsem nepřidal, protože ho kód nemá. Proto ve specifikaci
  nejsou tabulky `Platná data` a `Neplatná data` pro `KatalogNakladu`.

### 5. Úmrtnostní tabulka se nekontroluje

- **Kde:** `UlozisteDat.cs`, řádky 21–33.
- **Co kód dělá:** vezme druhý sloupec každého řádku, vydělí 100 000 a
  pořadí řádku bere jako věk. Sloupec `vek` nečte. Pravidla platnosti ze
  specifikace 00 nekontroluje.
- **Proč je to podezřelé:** specifikace 00 říká „s neplatnou tabulkou se
  nesmí počítat, výpočet ji musí odmítnout hned při načtení“. Na kopii dat
  jsem vyzkoušel: s hodnotou 150 000 u věku 41 výpočet proběhne a vrátí
  nesmysl (pojistné −250 068,90); s prohozenými řádky věků 40 a 41 proběhne
  s jiným výsledkem; s tabulkou jen do věku 59 a smlouvou do věku 70 spadne
  na `IndexOutOfRangeException` (zase pád, ne řádek `CHYBA`).
- **Ve specifikaci:** tabulka je vstupní data podle specifikace 00 a je tam
  věta, že kód platnost sám nekontroluje. Se souborem v `data/` (ověřil jsem,
  že je podle specifikace 00 platný) se rozdíl neprojeví.

### 6. Přesnost vstupů a horní meze se nekontrolují

- **Kde:** `Zkontroluj`, řádky 53–67.
- **Co kód dělá:**
  - Pojistná částka nemá horní mez (250 000 000 Kč i 10^18 Kč projde).
  - Pojistná částka i úrok se přijmou s libovolným počtem desetinných míst
    (částka 10 000,004 Kč, úrok 2,505 %). S částkou jemnější než haléře pak
    neplatí `V_n = S` (pro 10 000,004 vyjde `V_n = 10 000,00`).
  - Samostatná horní mez vstupního věku není, plyne jen z `x + n ≤ 85`.
  - Součet `věk + doba` se počítá v 32bitových celých číslech. Pro věk
    2 147 483 647 přeteče do záporných hodnot, kontrolou projde a výpočet
    spadne na `IndexOutOfRangeException`.
- **Proč to uvádím:** první dva body jsou nejspíš záměr nebo přehlédnutí,
  které jinde ošetřuje volající systém; poslední je okrajová kuriozita.
- **Ve specifikaci:** „horní mez není“; přesnost podle pravidel extrakce
  (haléře, 0,01 %).

### 7. Pojistné může vyjít vyšší než pojistná částka

- **Kde:** řádky 33–35; žádná kontrola výsledku.
- **Co kód dělá:** SMISENE-B, věk 40, doba 5, doba placení 1, úrok 0 %,
  S = 100 000 dává pojistné 108 242,98 Kč. V náhodném vzorku 1 500 platných
  vstupů to nastalo 175krát.
- **Proč to uvádím:** vzorec je v tom důsledný, ale klient by zaplatil víc,
  než kolik jistě dostane. Jestli má tarif takovou kombinaci vůbec
  připustit, je otázka na matematika.
- **Ve specifikaci:** žádná taková mez není; příklad je v tabulce.

## Nejistoty

- **Význam sazeb α, β, γ.** Kód je jen pojmenovává `Alfa`, `Beta`, `Gama`
  (a člen s γ v rezervě `sprava`). Ve specifikaci proto neříkám, co které
  náklady znamenají, jen kam ve vzorci vstupují. Stejně tak rezervu
  nenazývám „zillmerovanou“, i když tak vzorec vypadá.
- **Doba 0.** Specifikace 01 a 02 žádají dobu aspoň 1 rok. Kód volá obě
  pomocné funkce i s dobou 0 (rok `t = n`, roky po skončení placení) a
  smyčka pak dá `A = 1` a `ä = 0`. Zapsal jsem to jako výslovné doplnění.
  Jinak jsem ověřil, že pomocné funkce počítají totéž co specifikace 01 a
  02: produkt BEZ-NAKLADU dává jejich kontrolní příklady (621 117,03;
  39 983,84; 10 576,26).
- **Dva druhy odmítnutí.** Neplatný vstup končí `ArgumentException`,
  neznámý produkt `KeyNotFoundException`. Ve specifikaci je obojí
  `ODMÍTNOUT`. Kontroly vstupů proběhnou dřív než hledání produktu; na
  výsledek to nemá vliv, jen na text chyby.
- **`β = 100 %`.** Kód tu nevrátí výsledek, ale ne proto, že by vstup
  odmítl: spadne. Ve specifikaci píšu „výpočet skončí chybou“. Jestli to má
  nový kód brát jako odmítnutí, nechávám na rozhodnutí; s katalogem ze
  souboru to nenastane.
- **Rok mimo 0 … n.** Rok není vstup starého kódu; ten vrací celou řadu
  `n + 1` hodnot. Pro rok `n + 1` tedy žádná hodnota neexistuje, ale kód nic
  „neodmítá“. Proto v tabulce `TarifRezerva` není řádek s rokem za koncem a
  s `ODMÍTNOUT`; rozsah roku je jen v tabulce vstupů.
- **Směr zaokrouhlení.** Kód má `MidpointRounding.AwayFromZero`. Pro
  nezáporná čísla je to „matematické zaokrouhlení“ ze specifikace 00, pro
  záporná ne. Záporné pojistné může vyjít jen s katalogem, jaký v souboru
  není (bod 4), proto to ve specifikaci zmiňuji jen jednou větou. Přesnou
  polovinu haléře se podařilo najít jen u rezervy (příklad 473 294,145);
  u pojistného jsou příklady těsně pod a těsně nad polovinou.
- **Aritmetika.** Kód počítá v `decimal` (28 až 29 platných číslic) a nic
  kromě dvou výsledků nezaokrouhluje. Specifikace říká „počítá se přesně“.
  Přesný model ve zlomcích se se starým kódem shodl na všech zkoušených
  vstupech (viz Ověření). Rozdíl by teoreticky mohl nastat jen u hodnoty,
  která je k polovině haléře blíž než zaokrouhlovací chyba `decimal`
  (podle mého odhadu řádově 10^-15 Kč i u částek ve stovkách milionů).
- **Co musí vždy platit.** Uvedl jsem jen tři vlastnosti, které plynou
  přímo ze vzorce a nezávisí na hodnotách v katalogu:
  - rezerva není záporná (oříznutí),
  - `V_n = S` (pro `t = n` je `z = 0` a `A(x+n, 0) = 1`; platí pro částku
    na haléře),
  - pro `t ≥ m` je rezerva nejvýše `S` (je to zaokrouhlené `S · A` a
    `A ≤ 1` při platné tabulce a nezáporném úroku).

  Třetí vlastnost stojí na chování z bodu 1: kdyby se oprava rozhodla držet
  v rezervě náklady `γ` i po skončení placení, přestane platit a musí se
  změnit spolu se vzorcem.

  Záměrně jsem **neuvedl**: „pojistné je kladné“ (platí pro katalog ze
  souboru, ne pro libovolný katalog, viz bod 4), „`V_0 = 0`“ (neplatí, viz
  bod 2), „pojistné není vyšší než pojistná částka“ (neplatí, viz bod 7) a
  „rezerva v čase neklesá“ (neověřoval jsem úvahou).
- **Tabulka sazeb ve specifikaci.** Hodnoty katalogu jsem do specifikace
  opsal jen pro orientaci čtenáře; závazný je soubor `data/katalog-nakladu.csv`.
  Kdyby to vadilo jako duplicita, dá se tabulka vypustit beze změny smyslu.

## Co jsem vynechal

- Třídy `ZadostOVypocet`, `VysledekVypoctu` a `SazbyProduktu` (tvar
  požadavku a odpovědi).
- Načítání souborů v `UlozisteDat`: čtení CSV, přeskočení hlavičky a
  prázdných řádků, desetinná tečka, načtení jen jednou a držení v paměti.
  Do specifikace jsem z toho vzal jen to, co mění výsledek: jednotky
  (bazické body, hodnoty na 100 000), přesnou shodu kódu produktu a
  „poslední řádek platí“.
- Typy výjimek a texty chybových hlášek, pořadí kontrol.
- Spouštěcí program `stare/Spust/Program.cs` (jen čte argumenty a tiskne).
- Jména proměnných, strukturu kódu, označení „Verze 3.2“.

## Ověření

- Kontrolní příklady (127 řádků, 40 různých vstupů) jsou z běhu starého
  kódu; po zapsání jsem tabulky ze souboru specifikace znovu přečetl a každý
  řádek znovu spustil.
- Podle textu specifikace jsem napsal nezávislý model v přesných zlomcích a
  porovnal ho se starým kódem na 10 400 náhodných vstupech (2 656 z nich
  skončilo odmítnutím, u ostatních se porovnalo pojistné a celkem přes
  160 000 hodnot rezervy). Bez jediného rozdílu.
- Tři vlastnosti z oddílu „Co musí vždy platit“ jsem kromě úvahy zkontroloval
  na výstupech starého kódu pro 1 500 náhodných platných vstupů.
- Chování s upraveným katalogem a tabulkou (body 4 až 6) jsem zkoušel na
  kopiích dat mimo odevzdávané složky. Soubory v `data/` a starý kód jsem
  neměnil; ve `stare/` přibyly jen složky `bin` a `obj` z předepsaného
  příkazu `dotnet build`.
