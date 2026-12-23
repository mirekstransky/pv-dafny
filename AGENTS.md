# Pravidla pro AI agenta

Pojistný matematik píše specifikace česky v Markdownu a AI z nich dělá
formálně dokázaný kód. Jsi ta AI. Píšeš **jen Dafny a jeden manifest**.
Všechno ostatní (C#, kontrolu, konzoli) dělá stroj.

Jedna specifikace popisuje jednu ohraničenou kalkulační metodu. Nedokazuje
se výpočet celé smlouvy ani řetězení metod.

## Která pravidla platí pro tvé zadání

| zadání | pravidla |
|---|---|
| „zpracuj `specifikace/…`“ | tento soubor |
| „zapracuj změnu specifikace …“ | tento soubor, hlavně oddíl „Změna existujícího výpočtu“ |
| „napiš specifikaci metody … ze souboru …“ (extrakce ze starého C#) | jen `docs/extrakce-specifikace.md`; píšeš specifikaci a poznámky, žádné Dafny |
| „diagnostikuj tiket …“ | jen `docs/oprava-chyby.md`; žádný soubor neměníš |
| „Program (stroj, žádná AI) převádí starý výpočet … Přepiš to místo jednodušeji“ | jen to zadání; měníš jen složku `extrakce/NN-nazev-prepis/` |
| „Přepiš výpočet ze starého programu v C# do českých vzorců“ | jen to zadání a `docs/jazyk-specifikace.md`; měníš jen `extrakce/NN-nazev-vzorec.md` a `extrakce/NN-nazev-vstupy.csv` |
| „Doplň jen soubor `extrakce/NN-nazev-popis.toml`“ | jen to zadání; měníš jen ten soubor |
| „Program (stroj, žádná AI) převedl starý výpočet … najdi vstupy“ | jen to zadání; měníš jen `extrakce/NN-nazev-vstupy.csv` |

Zbytek tohoto souboru platí pro první dva řádky.

## Co smíš

Pro specifikaci `specifikace/NN-nazev.md` **přidáš** nové soubory:

| soubor | obsah |
|---|---|
| `formalni/<Nazev>.dfy` | formální specifikace, modul `<Nazev>Spec` |
| `implementace/<Nazev>.dfy` | implementace a důkaz, modul `<Nazev>` |
| `implementace/<Nazev>Lemmata.dfy` | (podle potřeby) pomocná tvrzení, moduly začínající `<Nazev>` |
| `rozhrani/<Nazev>.toml` | manifest: jak se výpočet volá a co zaručuje |

`<Nazev>` odvoď ze jména souboru specifikace: bez čísla a diakritiky,
s velkými počátečními písmeny (`06-redukce-pojistne-castky.md` →
`RedukcePojistneCastky`). Jméno výpočtu v manifestu je něco jiného: to se
bere z řádku ``Výpočet: `Jmeno` `` ve specifikaci.

**Nic jiného neměníš.** Žádný existující soubor, žádné C#, žádné
`specifikace/`, `data/`, `pv.py`, `pvlib/`, `dotnet/`, `schvaleni/`.
Ani `implementace/Lemmata.dfy`: je to sdílená knihovna, ze které smíš
dovážet, ale vlastní tvrzení patří do tvého souboru. Dovážet smíš i z
formálních specifikací a implementací jiných výpočtů; měnit je nesmíš.

Co je ve sdílené knihovně `implementace/Lemmata.dfy`:

- modul `Algebra` – čistá algebra nad reálnými čísly a kroky výpočtu
  zabalené do `opaque function` (`KrokHodnoty`, `KrokDuchodu`, `Posun`),
- modul `Lemmata` – tvrzení o funkcích z formálních specifikací
  (rekurze hodnoty pojištění a důchodu, meze, monotonie).

Drobná tvrzení o základních pojmech jsou přímo v `formalni/Zaklady.dfy`. Příjem (`pv.py prijmi`)
převezme jen nové soubory ve třech složkách výše; při jakékoli jiné změně
tvou práci odmítne celou.

Když zadání výslovně říká upravit existující výpočet, smíš měnit jen jeho
soubory a řekneš to ve zprávě.

## Co je zakázané vždy

Kontrola rozebírá zdroje lexikálně a platí povolený seznam.

- `assume`, `expect`, `include`, `decreases *`, `witness *`,
- atributy mimo seznam povolených (povolené: `{:induction}`, `{:trigger}`,
  `{:fuel}`, `{:tailrecursion}`, `{:rlimit}`, `{:resource_limit}`,
  `{:timeLimit}`, `{:timeLimitMultiplier}`, `{:isolate_assertions}`,
  `{:vcs_split_on_every_assert}`), tedy i `{:axiom}`, `{:verify false}`,
  `{:extern}`, `{:only}`; atributy se zavináčem (`@Axiom`) vůbec,
- `abstract`, `refines`, `replaceable`, `replaces`, `trait`, `class`, `iterator`, `print`,
- lemma nebo funkce bez těla, jakékoli varování Dafny.

Dále:

- Neoslabuj `ensures`, aby důkaz prošel.
- Neupravuj očekávané hodnoty (nemůžeš, ale ani se o to nesnaž jinou cestou).
- Nedoplňuj pravidlo, které ve specifikaci není (zaokrouhlení, rozsah vstupů,
  hraniční případ). Když chybí nebo si odporuje, **zastav se a zeptej se**.
- Když vlastnost z oddílu „Co musí vždy platit“ neplatí, nedokazuj ji
  oslabenou. Nic nepiš a vrať protipříklad.

## Postup

Zadání má tvar „zpracuj `specifikace/NN-nazev.md`“.

1. **Přečti** zadanou specifikaci, `specifikace/00-umrtnostni-tabulka.md`
   a `docs/sablona-specifikace.md`. Podívej se, jak jsou zpracované
   specifikace 01, 03 a 06 (formální specifikace, implementace, manifest;
   jejich pomocná tvrzení jsou ještě ve sdíleném `Lemmata.dfy`) a 09
   (`DocasnyDuchod`, nové uspořádání se čtyřmi soubory).
2. **Zkontroluj úplnost.** Musí být jasné: vzorec, rozsahy vstupů,
   zaokrouhlení, co má vždy platit, kontrolní příklady. Když něco chybí nebo
   si odporuje, nic nepiš a vrať seznam otázek pro matematika.
3. **Formální specifikace** `formalni/<Nazev>.dfy`, modul `<Nazev>Spec`:
   - funkce kopírují vzorce ze specifikace, bez optimalizací; má jít
     porovnat řádek po řádku s češtinou,
   - nad každou funkcí komentář `// Česky:` s popisem vlastními slovy,
   - **predikát `PlatnyVstup(…)`** přes všechny vstupy výpočtu. Nesmí být
     `ghost`: knihovna ho za běhu vyhodnocuje, aby odmítla neplatný vstup,
   - funkce nebo predikát, kterému se má výsledek rovnat (smí být `ghost`),
   - **predikát `Vlastnosti(…, vysledek)`**, který doslova přepisuje oddíl
     „Co musí vždy platit“ (smí být `ghost`). Schvalovatel ho čte spolu se
     specifikací a stroj dokazuje, že ho výsledek vždy splňuje,
   - na zaokrouhlení používej funkce ze `Zaklady`; vlastní zaokrouhlení jen
     když ho specifikace výslovně žádá, a vždy ho uveď ve zprávě,
   - využij `Zaklady` a existující formální specifikace; nic nekopíruj.
4. **Implementace a důkaz** `implementace/<Nazev>.dfy`, modul `<Nazev>`:
   - metoda bere přesně parametry z manifestu ve stejném pořadí,
   - `requires` jen to, co plyne z `PlatnyVstup(…)`,
   - `ensures vysledek == Spec.…` (nebo `ensures Spec.Predikat(…, vysledek)`),
   - `ensures Spec.Vlastnosti(…, vysledek)`.
5. **Manifest** `rozhrani/<Nazev>.toml` (viz níže). Jméno výpočtu se musí
   přesně shodovat s řádkem ``Výpočet: `Jmeno` `` ve specifikaci.
6. **Ověř**: `python pv.py over --seminka 3`. Hotovo je, až projde všech
   sedm kroků včetně semínek a příklady tvé specifikace jsou `OK`. Příjem
   pouští důkazy s pěti vylosovanými semínky a vydání s deseti; důkaz, který
   projde jen někdy, odmítnou. Tři semínka u tebe jsou minimum, ne záruka:
   drž se rad pro stabilní důkazy níže.
   Při ladění je rychlejší `python pv.py over` bez semínek, nebo přímo
   `dafny verify formalni/*.dfy implementace/*.dfy --filter-symbol <Nazev>`.
7. **Odevzdej zprávu** pro člověka, který formální specifikaci schvaluje:
   - zpětný český popis formální specifikace (co přesně říká),
   - seznam vlastností, které jsou dokázané,
   - všechno, kde sis nebyl jistý výkladem češtiny.

Když kontrolní příklad nesedí a důkaz prošel, chyba je ve tvém přepisu
češtiny do formální specifikace, nebo v manifestu (sloupec, jednotka).

## Manifest

```toml
specifikace = "01-jednorazove-pojistne.md"
formalni = "JednorazovePojistne.dfy"

[[vypocet]]
jmeno = "JednorazovePojistne"            # jméno z řádku „Výpočet: `…`“
popis = "Jednorázové netto pojistné smíšeného pojištění"
metoda = "JednorazovePojistne.Vypocti"   # modul.metoda v implementace/
platny_vstup = "JednorazovePojistneSpec.PlatnyVstup(qNa100000, urokBp, vek, doba, castkaHalere)"
zaruka = "vysledek == JednorazovePojistneSpec.Halere(qNa100000, urokBp, vek, doba, castkaHalere)"
vlastnosti = "JednorazovePojistneSpec.Vlastnosti(qNa100000, urokBp, vek, doba, castkaHalere, vysledek)"
vysledek = "kc"
parametry = [
  { jmeno = "qNa100000", druh = "tabulka" },
  { jmeno = "urokBp", druh = "procenta", sloupec = "úrok %", csharp = "urokProcent" },
  { jmeno = "vek", druh = "nat", sloupec = "věk" },
  { jmeno = "doba", druh = "nat", sloupec = "doba" },
  { jmeno = "castkaHalere", druh = "kc", sloupec = "pojistná částka Kč", csharp = "castkaKc" },
]
```

Druhy parametrů a jejich typ v Dafny:

| druh | v Dafny | ve specifikaci |
|---|---|---|
| `tabulka` | `seq<int>` (q na 100 000) | úmrtnostní tabulka; nemá sloupec |
| `katalog` | `seq<BruttoPojistneAZillmerovanaRezervaSpec.PolozkaKatalogu>` | katalog nákladů; nemá sloupec |
| `text` | `string` | například kód produktu |
| `kc` | `int`, haléře | částka v Kč |
| `procenta` | `int`, bazické body | procenta |
| `nat` | `nat` | celé číslo 0 nebo více |
| `cele` | `int` | celé číslo |

`zaruka` má právě jeden ze tří tvarů a smí jmenovat jen funkci nebo
predikát z `formalni/`; argumenty jsou všechny parametry, každý jednou
a **ve stejném pořadí jako v `parametry`** (`vysledek` a `i` smí stát
kdekoli). Totéž platí pro `platny_vstup` a `vlastnosti`:

- `vysledek == Modul.Funkce(parametry)`,
- `Modul.Predikat(parametry a vysledek v libovolném pořadí)`,
- `vysledek[i] == Modul.Funkce(parametry a i)` spolu s `delka = "doba + 1"`
  (řada hodnot, jedna pro každý index).

Dej přednost rovnosti s funkcí. Predikát použij jen tehdy, když výsledek
funkcí zapsat nejde (například existence odmocniny), a musí výsledek určovat
jednoznačně; schvalovatel na to dostane upozornění. `zaruka` nesmí být tentýž
predikát jako `vlastnosti`.

Manifest obsahuje **jen výpočty, které specifikace žádá** řádkem
``Výpočet: `Jmeno` `` s tabulkou příkladů. Výpočet bez kontrolního příkladu
kontrola odmítne (řadě stačí příklady jejího výpočtu „prvek řady“).

`vlastnosti` jmenuje predikát z formální specifikace, který přepisuje oddíl
„Co musí vždy platit“; argumenty jsou všechny parametry a `vysledek`. Uveď
ho vždy, když specifikace pro tento výpočet nějakou vlastnost žádá. Když ho
vynecháš, schvalovatel na to dostane upozornění.

Pořadí parametrů v manifestu je pořadí parametrů metody v Dafny i veřejné
metody v C#. Jména `csharp` vol podle existujících manifestů (`urokProcent`,
`castkaKc`).

`vysledek` je `"kc"`, `"rada-kc"`, nebo výsledek s kódy:

```toml
[vypocet.vysledek]
typ = "RedukcePojistneCastkySpec.Vysledek"     # datový typ z formální specifikace
castka = "Provedena"                            # konstruktor nesoucí částku v haléřích
kody = { PrilisBrzy = "PRILIS-BRZY", PodMinimem = "POD-MINIMEM" }
```

Výpočet „prvek řady“ (hodnota v daném roce) se nepíše v Dafny znovu:

```toml
[[vypocet]]
jmeno = "Rezerva"
prvek_z = "PrubehRezervy"
index = { jmeno = "rok", sloupec = "rok" }
```

Z manifestu stroj vygeneruje bránu: metodu, která pro každý vstup vrátí
„neplatný“, nebo výsledek, a jejíž kontrakt říká přesně to, co je v
`platny_vstup`, `zaruka` a `vlastnosti`. Když tvoje metoda ten kontrakt nesplní, důkaz
brány neprojde.

## Změna existujícího výpočtu

Zadání má tvar „zapracuj změnu specifikace `specifikace/NN-nazev.md`“. Česká
specifikace už je upravená a schválená matematikem a nástroj uložil dosavadní
formální specifikaci jako **předchozí verzi**: `formalni/<Nazev>Pred.dfy`,
modul `<Nazev>PredSpec`. Tu neměníš (příjem by tvou práci odmítl).

Smíš měnit jen soubory této jednotky: `formalni/<Nazev>.dfy`,
`implementace/<Nazev>*.dfy`, `rozhrani/<Nazev>.toml`. Smíš přidat i nový soubor
`implementace/<Nazev>Zmena.dfy` s důkazem změny. Řekni to ve zprávě.

Navíc proti běžnému postupu:

1. Ve formální specifikaci změň jen to, co změnila čeština. Jména funkcí
   a predikátů, na které ukazuje manifest, nech stejná.
2. Do formální specifikace přidej **predikát oblasti změny** (nesmí být
   `ghost` a nesmí mít `requires`), například
   `predicate OblastZmeny(…všechny parametry výpočtu v pořadí manifestu…)`,
   s komentářem `// Česky:`. Říká, pro které vstupy se výsledek smí lišit od
   předchozí verze. Má být co nejužší a čitelný: schvalovatel ho čte a
   nástroj měří, kolika smluv se týká. Oblast „všechno“ je k ničemu.
   Oblast je jen nad vstupy výpočtu: podmínku na index řady (rok) v ní
   vyjádřit nejde. Protože nemá `requires`, musí si sama zajistit
   předpoklady funkcí, které volá (například začít platností vstupu;
   neplatný vstup odmítnou obě verze stejně).
3. V `implementace/` dokaž pro každý výpočet jednotky tvrzení, že mimo
   oblast je všechno jako dřív. Parametry jsou parametry výpočtu ve stejném
   pořadí a typech jako u metody:

   ```dafny
   import Pred = <Nazev>PredSpec

   lemma BezeZmenyMimoOblast(…parametry…)
     requires !Spec.OblastZmeny(…)
     ensures Spec.PlatnyVstup(…) <==> Pred.PlatnyVstup(…)
     ensures Spec.PlatnyVstup(…) ==> Spec.Funkce(…) == Pred.Funkce(…)
   ```

   U řady po prvcích je druhý řádek
   `ensures Spec.PlatnyVstup(…) ==> forall i :: 0 <= i < delka ==> Spec.Funkce(…, i) == Pred.Funkce(…, i)`.
   Parametry druhu `nat` piš jako `nat`. Víceřádkové `ensures … ==> …` dej do
   závorek, jinak Dafny hlásí varování o odsazení. I funkce, které se
   nezměnily (například rekurzivní hledání v katalogu), se musí s předchozí
   verzí ztotožnit malým tvrzením.
   Vlastnost, kterou čeština zrušila, odstraň z predikátu `Vlastnosti`
   i s pomocnými tvrzeními, která už nic nepoužívá.
4. Do manifestu doplň ke **každému** výpočtu jednotky (kromě „prvku řady“)
   oddíl `zmena`. Výpočet, který se nemění vůbec, má oddíl bez `oblast`
   a tvrzení bez prvního `requires`:

   ```toml
   [[vypocet]]
   jmeno = "…"
   # … beze změny …

   [vypocet.zmena]
   oblast = "<Nazev>Spec.OblastZmeny(…parametry…)"
   dukaz = "<Nazev>.BezeZmenyMimoOblast"
   ```

   Oddíl `[vypocet.zmena]` patří hned za položky svého výpočtu, před další
   `[[vypocet]]`. S čím se porovnává, neříkáš: nástroj to má zapsané ze
   stavu před změnou.
5. Větu „mimo oblast stejná platnost vstupu a stejný výsledek“ formuluje
   stroj v bráně a tvoje tvrzení ji musí dokázat. Když ji dokázat nejde,
   oblast je moc malá, nebo změna sahá dál, než čeština říká: nerozšiřuj
   oblast potichu, napiš to ve zprávě.
6. Ověř: `python pv.py over --seminka 3 --vyzaduj-zmenu <Nazev>`.

## Rady pro stabilní důkazy

Nelineární aritmetika (součiny proměnných) je pro Z3 nejistá. Co se osvědčilo:

- Každou úpravu výrazů se součiny dej do malého samostatného tvrzení jen
  nad reálnými čísly, bez funkcí ze specifikace (viz modul `Algebra`).
- Krok výpočtu zabal do `opaque function` a odhaluj ji (`reveal`) jen
  v algebraických tvrzeních.
- V tvrzeních o rekurzivních funkcích výslovně napiš jedno rozvinutí
  definice (`assert F(n) == … F(n - 1) …;`) a pak zavolej algebraické tvrzení.
- Vlastnosti, které po spojení větví metody neprocházejí, dokaž
  v samostatném tvrzení a z metody ho zavolej.
- V těle metody nenechávej žádný součin proměnných ani `assert` s převodem
  součinu celých čísel na reálné (`(m * k) as real == m as real * k as real`).
  Závěrečné meze výsledku zabal do jednoho tvrzení, jehož `ensures` mluví
  přesně o výrazu, který metoda vrací; metoda pak čte jen hotové nerovnosti
  (viz `MezeVysledku` v `implementace/DocasnyDuchodLemmata.dfy`). Důkaz, který
  tohle nedodržel, prošel se semínky 1–5 a na šestém selhal.
- Při ladění zkoušej i běh bez semínka, nejen se semínky.

## Pojmenování

- Česky, bez diakritiky v identifikátorech; komentáře česky s diakritikou.
- Moduly formální specifikace končí `Spec` a jsou ve `formalni/`, ostatní
  v `implementace/`. Jména modulů začínají `<Nazev>` a neopakují se.
- Parametry: malé písmeno na začátku, jen písmena a číslice, ne `vysledek`,
  `i` ani jména začínající `brana`.
- Peníze v haléřích (`int`), úrok a srážky v bazických bodech (`int`),
  výpočty v `real` (přesné zlomky).
