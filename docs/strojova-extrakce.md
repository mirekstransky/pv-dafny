# Strojová extrakce: ze starého C# ke specifikaci, AI jen když stroj nestačí

Návrh a záruky příkazu `python pv.py rozeber`. Výsledky zkoušek jsou
v `docs/testy/strojova-extrakce-vysledky.md`.

## 1. Proč

Dosud psal specifikaci ze starého kódu celou AI (`python pv.py extrahuj`).
Fungovalo to, ale:

- člověk u toho čekal 9 až 18 minut,
- dva běhy nad stejným kódem daly pokaždé jiný text, jiné příklady a jiný
  seznam podezřelých míst,
- stálo to 110 až 170 tisíc tokenů na metodu.

Většina té práce je mechanická. Vzorec, meze vstupů, zaokrouhlení
i kontrolní příklady jsou v kódu napsané; dají se přečíst programem.

**Zásada:** co jde udělat strojem, dělá stroj. AI se pustí, jen když stroj
narazí, a o tom, jestli to udělala správně, zase rozhoduje stroj.

## 2. Tři stupně

| stupeň | kdy | co dělá AI | kdo ručí za výsledek | opakovatelnost |
|---|---|---|---|---|
| 1. `rozeber` | vždycky jako první | nic | stroj: model se porovná se starým kódem | znak po znaku stejný výstup |
| 2. `rozeber --ai` | stroj některému místu nerozumí | **napíše vzorce česky** větami, které stroj umí přečíst; když chybí jen vstup pro některou větev, navrhne **jen vstupy** | stroj: text přečte, spočítá a porovná s **původním** programem | text i vstupy se uloží do repozitáře, další běhy už AI nepotřebují a dají totéž |
| 3. `extrahuj` | nepomohlo ani 2 | napíše celou specifikaci | až rozdílový test po zpracování | pokaždé trochu jiná |

Vedle toho `--popis`: AI pojmenuje, co stroj z kódu vědět nemůže (název
metody, význam proměnných, rozpor komentáře s kódem). Vzorce, čísla ani
příklady tím změnit nejde a popisy se také ukládají.

Bez přepínače se AI nepustí nikdy. Když stroj něčemu nerozumí, **nehádá**:
nic nezapíše a vypíše soubor, řádek a co dál.

## 3. Jak to funguje

```
adaptér + starý kód
   │  1. rozbor: překladač C# (Roslyn) vrátí strom kódu s typy
   ▼
strom kódu
   │  2. výklad: program projde metodu se značkami místo čísel
   ▼
model výpočtu (vzorce, podmínky, smyčky, zaokrouhlení, odmítnutí)
   │  3. porovnání: model a starý kód dostanou stejné vstupy
   │     řešič Z3 k tomu dopočítá vstupy pro vzácné větve a přesné hranice
   │     jediný rozdíl = nic se nezapíše
   │     větev starého kódu, která se nespustila a neví se proč = nic se nezapíše
   ▼
ověřený model
   │  4. výběr příkladů, hledání podezřelých míst, zápis češtinou
   ▼
český text
   │  5. zpětné čtení: jiný program si text přečte a počítá jen podle něj
   │     jediný rozdíl nebo věta, kterou přečíst neumí = nic se nezapíše
   ▼
specifikace/NN-nazev.md + extrakce/NN-nazev-poznamky.md
```

1. **Rozbor** (`dotnet/Pv.Rozbor`). Používá překladač, který je součástí
   .NET SDK. Žádné balíčky navíc. Nastavení překladu (`#if`, kontrola
   přetečení, knihovny) si vezme přesně z projektu, ne odhadem.
2. **Výklad** (`pvlib/extrakce/vykladac.py`). Provádí metodu symbolicky:
   místo „vek = 40“ nese výraz „vek“. Volané metody vkládá na místo, nebo je
   nechá jako pojmenované funkce. Různé výstupy téhož výpočtu vyloží jednou.
3. **Porovnání** (`strojova.py`, `vypocet.py`, `vzorky.py`, `resic.py`). Model
   počítá se stejnou aritmetikou jako C# (`decimal` na 28 číslic, `double`,
   přetečení celých čísel), takže správný model dá přesně stejný výsledek.
   Vstupy nejsou jen náhodné:
   - náhodné vzorky s kulatými čísly, mezemi z kódu a jejich sousedy,
   - obě strany každé hranice, i když je to hranice mezivýsledku (hledá se
     půlením),
   - cílené hledání větví, které náhoda nevyvolala,
   - **řešič Z3** (přibalený k Dafny): co nenajde ani hledání, to dopočítá.
     Najde vstup přesně na hranici, na polovině haléře nebo do vzácné větve,
     případně dokáže, že takový vstup neexistuje.

   Tři pojistky navíc:
   - Starý kód se spustí s českým nastavením (`--kultura`) a pro kontrolu
     ještě s jiným. Když se výsledky liší, je to první věc v poznámkách.
   - Do původního kódu se vloží počítadla a změří se, které jeho větve se
     opravdu spustily. Nevychází se jen z toho, co si myslí model. Co dělá
     nespuštěná větev, nikdo neporovnal, proto platí pravidlo níže.
   - Totéž se spočítá přesnými zlomky. Když se výsledek liší, je to
     nepřesnost čísel ve starém kódu a zapíše se do poznámek.
4. **Příklady** se vybírají tak, aby poznaly chybu v každém pravidle: do
   modelu se postupně vkládají chyby (jiná hranice, jiné číslo, jiné
   zaokrouhlení) a ke každé se najde vstup, na kterém je vidět.
5. **Zápis** (`zapis.py`). Text skládá program podle pevných pravidel.
6. **Zpětné čtení** (`cteni.py`). Samostatná čtečka, která model nezná, si
   vezme hotový český text a spočítá podle něj všechny příklady a k nim
   desítky až tisíce dalších vstupů. Když text říká něco jiného než kód, zapíše se
   opatrněji; když nepomůže ani to, nebo když čtečka některou větu přečíst
   neumí, nezapíše se nic.

### Každá větev se musí spustit, nebo se musí vědět proč ne

Specifikace se nevydá, dokud u každé větve starého kódu (`if`, `switch`, `?:`,
smyčka) neplatí jedno z tohohle:

1. při zkoušení se spustila (změřilo to počítadlo v původním kódu),
2. je jisté, že se do ní dojít nedá: plyne to přímo z kódu, nebo to dokázal
   řešič Z3. Když důkaz stojí na dnešních datech ze souborů, poznámky to říkají,
3. **potvrdil to člověk**. Nástroj připraví `extrakce/NN-nazev-vetve.toml`
   s těmi větvemi a člověk ke každé napíše proč. Důvod se objeví v poznámkách.

Když větev chybí, jsou tři cesty:

- napsat vstup, který ji spustí, do `extrakce/NN-nazev-vstupy.csv` (první řádek
  jsou názvy vstupů, oddělovač středník, desetinná čárka, ano/ne),
- `rozeber --ai`: vstupy zkusí najít AI. Převezme se od ní jen tenhle soubor;
  co při nich vyjde, určí starý kód,
- potvrdit větev v `…-vetve.toml`.

Potvrzení, které přestalo být potřeba, nástroj ohlásí.

Než se ptá člověka nebo AI, zkusí stroj vstup najít přímo na původním programu:
v jeho kopii měří, jak daleko od sebe byly obě strany každého porovnání, a mění
vstupy tak, aby se potkaly. Co najde, připíše do `…-vstupy.csv`.

### Stupeň 2: vzorce píše AI, ověřuje je stroj

Dřív měl stroj kódu rozumět vždycky a AI mu ho směla jen zjednodušit. Na
neznámém kódu na tom ale většina metod skončila. Proto se úlohy otočily:
**stroj kódu rozumět nemusí, stačí, že umí přečíst text a spustit program.**

1. Stroj skončí na místě, kterému nerozumí.
2. AI dostane oddělenou kopii repozitáře a napíše `extrakce/NN-nazev-vzorec.md`.
   Smí použít jen věty z `docs/jazyk-specifikace.md`. Sama si zkouší, jestli text
   sedí (`rozeber … --zkus-vzorec`).
3. Nástroj převezme jen tenhle soubor a soubor se vstupy. Když AI změnila cokoli
   jiného, nepřevezme nic.
4. Text přečte samostatná čtečka (`cteni.py`) a jeho výsledky se porovnají
   s původním přeloženým programem. Vstupy hledá stroj na programu samotném
   (`zkousky.py`): náhodné, na obou stranách každého porovnání, přesně na
   hranici a těsně vedle ní.
5. Při převzetí se zkouší znovu na vstupech, **které AI neviděla**. Když text
   neprojde, dostane AI příklad a smí opravovat dvakrát.
6. Specifikaci s kontrolními příklady složí stroj; výsledky v příkladech spočítal
   původní program.

Text se odmítne, když:

- vyjde z něj cokoli jiného než z programu a nejde to vysvětlit konečnou přesností čísel,
- je v něm číslo nebo text, který v kódu není a AI to nepřiznala,
- některou jeho část (větev, řádek tabulky) žádný vstup nepoužil,
- místo výpočtu odkazuje na metodu programu, která počítá,
- některá větev programu se nespustila a člověk ji nepotvrdil.

AI smí odpovědět „Neumím“. Větev, do které se podle ní nedá dojít, zapíše do
zvláštního oddílu; rozhodne o ní člověk v `…-vetve.toml`.

**Vložené chyby.** Do kopie programu se po jedné vkládají drobné chyby (jiná
hranice, jiné číslo, opačný znak, vynechaná podmínka, jiné zaokrouhlení) a zjišťuje
se, jestli by si jich zkoušky všimly. Kterých ne, to vypíšou poznámky v oddílu
**Tohle zkontroluj očima**. Buď na nich opravdu nezáleží, nebo se k nim nenašel
vstup; to rozhodne člověk.

**Přesnost čísel.** Specifikace počítá přesně, starý kód na 28 číslic (`decimal`)
nebo 16 (`double`). Leží-li hodnota přesně na hraně zaokrouhlení, může starý kód
skočit na druhou stranu a rozdíl nemusí být jen haléř. Takové případy nástroj
spočítá zvlášť a v poznámkách ukáže počet, největší rozdíl a příklad.

Starší cesta, ve které AI nesrozumitelné místo jen přepíše jednodušším C#, zůstala
pod přepínačem `--ai-prepis`.

## 4. Proč to vyjde pokaždé stejně

- Žádná náhoda zvenku: vlastní generátor vzorků s pevným začátkem.
- Rozsah zkoušení se řídí počtem kroků výpočtu, ne časem, takže nezáleží na
  rychlosti počítače.
- Nic nezávisí na pořadí v paměti, jazyku systému ani časovém pásmu. I řešič
  má omezený počet kroků, ne čas.
- Co napsala AI (přepis, vstupy, popisy), je uložené v repozitáři a při dalším běhu
  se jen čte.

`rozeber … --kontrola` kdykoli ověří, že uložená specifikace pořád přesně
odpovídá kódu. Hodí se, když někdo sáhne do starého kódu.

## 5. Co je zaručené a co ne

Zaručené:

- Specifikaci nenapíše, dokud se model na všech zkoušených vstupech neshodne
  se starým kódem, v hodnotách i v tom, co se odmítá.
- Specifikaci nenapíše, dokud se nespustila každá větev starého kódu, nebo se
  neví, proč se spustit nedá (důkaz, nebo potvrzení člověka).
- Specifikaci nenapíše, když si její český text neumí přečíst zpátky.
- Metodu, která si mezi voláními něco pamatuje, odmítne.
- Poznámky říkají, co se vyzkoušet nepodařilo: hranice bez přesné rovnosti,
  zaokrouhlení, u kterých nenastala polovina, vstupy s příliš dlouhým výpočtem
  a větve potvrzené člověkem.

Není zaručené:

- **Shoda je změřená, ne dokázaná.** Zkouší se stovky až tisíce vstupů.
  Vzácnou odchylku může minout; proto po zpracování následuje
  `python pv.py rozdil` na 20 000 vstupech.
- **Převod modelu na češtinu je také jen změřený.** Kontroluje ho zpětné
  čtení, kontrolní příklady při zpracování a rozdílový test. Čtečka rozumí jen
  větám, které zápis používá; že je člověk pochopí stejně, nezaručí.
- **Stroj neví, co je věcně správně.** Pozná díru ve větvení, záporný
  výsledek, různá zaokrouhlení nebo tiché nahrazení chybějících dat. Nepozná,
  že komentář říká něco jiného než kód nebo že se na něco zapomnělo. Na to je
  `--popis` a hlavně matematik.

## 6. Čemu stroj rozumí

Rozumí: čísla, texty, výčty, **data** (i jako vstup, `AddMonths`, `AddYears`,
rozdíl dnů, datum jako text v pevném tvaru); `if`, `switch`, `?:`; `for`,
`while`, `foreach` s `break` a `continue`; vlastní metody, třídy, záznamy
(i s `with`), konstruktory, předci, **rozhraní s více třídami**, vlastní typy
s operátory (Peníze + Peníze), `async` a `await`; pole i tabulky `[,]`,
seznamy (i objektů s datem a částkami), slovníky, množiny, n-tice, `yield`;
běžný LINQ (`Where`, `Select`, `Sum`, `Min`, `Max`, `Any`, `All`, `First`,
`Single`, `Skip`, `Take`, `TakeWhile`, `Aggregate`, `MaxBy`, řazení podle čísla
nebo data); `GroupBy`, `ToDictionary` a `Zip` nad tím, co je vypsané v kódu;
čísla, která mohou chybět (`decimal?`); `Enum.Parse`, `int.TryParse`, skládané
texty; seznam pravidel za společným rozhraním; `Array.Copy`; `Math.*`; soubor
čtený uvnitř výpočtu; seznam chyb, který se plní a na konci vyhodí výjimku;
chybové kódy.

Nerozumí (a řekne to): rekurze, regulární výrazy, `goto`, `StringBuilder`,
`Hashtable`, `Queue`, generické metody (`T : INumber<T>`), `try/catch`, který
počítá dál, slovník plněný ve smyčce, `GroupBy` podle vypočtené hodnoty, řady
s proměnlivým počtem objektů, složitější práce s texty pevné šířky, databáze
a síť. Část z toho umí vyřešit stupeň 2.

Vůbec převést nejde metoda, jejíž výsledek závisí na něčem jiném než na
vstupech (dnešní datum, náhoda, databáze, paměť mezi voláními). Taková část se
musí nejdřív oddělit a hodnota předat jako vstup.

Kolik metod v konkrétním kódu narazí a na čem, spočítá
`python pv.py zmer <složka>`.

## 7. Použití

```
python pv.py rozeber stare/TarifAdapter --jako 11-nazev \
    --vypocet StareBrutto=BruttoPojistne --vypocet StaraRezerva=Rezervy
```

- `stare/TarifAdapter` je krátký projekt, který zavolá starou metodu
  s jednotlivými vstupy a nic nepočítá. Napíše ho stroj podle hlavičky metody:
  `python pv.py adapter stare/Provize --metoda Kalkulace.Spocti`. Když metoda chce data
  ze souboru nebo objekt, který z hlavičky nepozná, řekne, co doplnit ručně. Stejný adaptér pak použije `rozdil`.
- `--vypocet JmenoVeSpecifikaci=MetodaAdapteru`; řada po letech, která začíná
  rokem 1, končí `@1`.
- Adaptér smí brát `int`, `decimal`, `string`, `bool`, `DateTime`, `DateOnly`
  a výčty.
- `--kultura cs-CZ` (výchozí), `en-US` nebo `neutralni`: s jakým jazykovým
  nastavením kód běží v provozu. Záleží na tom třeba u čtení „1,25“. Pro
  `rozdil` se totéž píše do `rozdil/<Jednotka>.toml` (klíč `kultura`).
- `--ai` dovolí stupeň 2 (vzorce nebo vstupy od AI), `--popis` doplnění názvů, `--zkus` jen vyzkouší
  a nic nezapíše, `--kontrola` porovná uloženou specifikaci s kódem.

Dál je postup stejný jako po extrakci od AI: přečíst poznámky, `zpracuj`,
`rozdil`, `schval`.

### Než začneš: změř svůj kód

```
python pv.py zmer C:\cesta\ke\zdrojakum
```

Kód jen přečte. Nic nepřekládá, nespouští a nikam neposílá. Vypíše, kolik
metod je bez známé překážky a na čem by ostatní skončily.
`build/mereni/souhrn.md` obsahuje jen počty; tabulky vedle něj obsahují jména
a úryvky kódu, ty z firmy neposílej. Je to hrubý odhad: některé překážky se
ukážou až při `rozeber`, a naopak zápisy, které stroj umí od třetího kola
zkoušek, může `zmer` ještě hlásit jako překážku.
