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
| 2. `rozeber --ai` | stroj některému místu nerozumí | zapíše jednodušeji **jen to místo** | stroj: porovnává se s **původním** kódem | přepis se uloží do repozitáře, další běhy už AI nepotřebují a dají totéž |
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
   │     jediný rozdíl = nic se nezapíše
   ▼
ověřený model
   │  4. výběr příkladů, hledání podezřelých míst, zápis češtinou
   ▼
specifikace/NN-nazev.md + extrakce/NN-nazev-poznamky.md
```

1. **Rozbor** (`dotnet/Pv.Rozbor`). Používá překladač, který je součástí
   .NET SDK. Žádné balíčky navíc.
2. **Výklad** (`pvlib/extrakce/vykladac.py`). Provádí metodu symbolicky:
   místo „vek = 40“ nese výraz „vek“. Volané metody vkládá na místo, nebo je
   nechá jako pojmenované funkce. Různé výstupy téhož výpočtu vyloží jednou.
3. **Porovnání** (`strojova.py`, `vypocet.py`, `vzorky.py`). Model počítá se
   stejnou aritmetikou jako C# (`decimal` na 28 číslic, `double`), takže
   správný model dá přesně stejný výsledek. Vstupy nejsou jen náhodné:
   - náhodné vzorky s kulatými čísly, mezemi z kódu a jejich sousedy,
   - obě strany každé hranice, i když je to hranice mezivýsledku (hledá se
     půlením),
   - cílené hledání větví, které náhoda nevyvolala.

   Potom se totéž spočítá přesnými zlomky. Když se výsledek liší, je to
   nepřesnost čísel ve starém kódu a zapíše se do poznámek.
4. **Příklady** se vybírají tak, aby poznaly chybu v každém pravidle: do
   modelu se postupně vkládají chyby (jiná hranice, jiné číslo, jiné
   zaokrouhlení) a ke každé se najde vstup, na kterém je vidět.
5. **Zápis** (`zapis.py`). Text skládá program podle pevných pravidel.

### Stupeň 2: přepis jednoho místa

1. Stroj skončí na řádku, kterému nerozumí, třeba `OrderByDescending`.
2. AI dostane oddělenou kopii repozitáře a v ní kopii starého kódu ve složce
   `extrakce/NN-nazev-prepis/`. Smí měnit jen ji. Místo zapíše jednodušeji,
   třeba smyčkou, a sama si zkouší, jestli už stroj rozumí
   (`rozeber … --zkus`).
3. Nástroj převezme jen změněné soubory starého kódu. Když AI změnila cokoli
   jiného, třeba adaptér, nepřevezme nic.
4. Stroj začne od začátku: model sestaví z přepisu, ale porovná ho
   s **původním** přeloženým programem. Přepis, který něco změnil, neprojde.
5. Do poznámek se vypíše, co se přepsalo, jako rozdíl řádek po řádku.

AI tedy nic netvrdí a nic neschvaluje. Její chyba skončí stejně jako chyba
výkladu: rozdíl proti starému kódu a nic se nezapíše.

## 4. Proč to vyjde pokaždé stejně

- Žádná náhoda zvenku: vlastní generátor vzorků s pevným začátkem.
- Rozsah zkoušení se řídí počtem kroků výpočtu, ne časem, takže nezáleží na
  rychlosti počítače.
- Nic nezávisí na pořadí v paměti, jazyku systému ani časovém pásmu.
- Co napsala AI (přepis, popisy), je uložené v repozitáři a při dalším běhu
  se jen čte.

`rozeber … --kontrola` kdykoli ověří, že uložená specifikace pořád přesně
odpovídá kódu. Hodí se, když někdo sáhne do starého kódu.

## 5. Co je zaručené a co ne

Zaručené:

- Specifikaci nenapíše, dokud se model na všech zkoušených vstupech neshodne
  se starým kódem, v hodnotách i v tom, co se odmítá.
- Metodu, která si mezi voláními něco pamatuje, odmítne.
- Poznámky říkají, co se vyzkoušet nepodařilo: větve, které nic nevyvolalo,
  hranice bez přesné rovnosti a zaokrouhlení, u kterých nenastala polovina.

Není zaručené:

- **Shoda je změřená, ne dokázaná.** Zkouší se stovky až tisíce vstupů.
  Vzácnou odchylku může minout; proto po zpracování následuje
  `python pv.py rozdil` na 20 000 vstupech.
- **Převod modelu na češtinu nikdo nedokazuje.** Chybu by zachytily kontrolní
  příklady při zpracování a rozdílový test.
- **Stroj neví, co je věcně správně.** Pozná díru ve větvení, záporný
  výsledek, různá zaokrouhlení nebo tiché nahrazení chybějících dat. Nepozná,
  že komentář říká něco jiného než kód nebo že se na něco zapomnělo. Na to je
  `--popis` a hlavně matematik.

## 6. Čemu stroj rozumí

Rozumí: čísla, texty, výčty; `if`, `switch`, `?:`; `for`, `while`, `foreach`
s `break` a `continue`; vlastní metody, třídy, záznamy, konstruktory, předci,
rozhraní s jedinou třídou; pole, seznamy, slovníky, n-tice; běžný LINQ
(`Where`, `Select`, `Sum`, `Min`, `Max`, `Any`, `All`, `First`, `Skip`,
`Take`, `TakeWhile`); `Math.*`; datum z roku, měsíce a dne; soubor čtený uvnitř
výpočtu; seznam chyb, který se plní a na konci vyhodí výjimku; chybové kódy.

Nerozumí (a řekne to): třídění, rekurze, regulární výrazy, **datum jako text
nebo jako vstup** (`DateTime.TryParseExact`), `AddMonths` ve smyčce, seznam
objektů sestavovaný ve smyčce, `with` u záznamů ve smyčce, databáze a síť.
Většinu z toho umí vyřešit stupeň 2; datum jako vstup zatím ne.

## 7. Použití

```
python pv.py rozeber stare/TarifAdapter --jako 11-nazev \
    --vypocet StareBrutto=BruttoPojistne --vypocet StaraRezerva=Rezervy
```

- `stare/TarifAdapter` je krátký projekt, který zavolá starou metodu
  s jednotlivými vstupy a nic nepočítá. Stejný adaptér pak použije `rozdil`.
- `--vypocet JmenoVeSpecifikaci=MetodaAdapteru`; řada po letech, která začíná
  rokem 1, končí `@1`.
- `--ai` dovolí stupeň 2, `--popis` doplnění názvů, `--zkus` jen vyzkouší
  a nic nezapíše, `--kontrola` porovná uloženou specifikaci s kódem.

Dál je postup stejný jako po extrakci od AI: přečíst poznámky, `zpracuj`,
`rozdil`, `schval`.
