# Návrh pilotu: pojistná matematika ze specifikací (Dafny)

Datum: 2026-12-20

## Záměr a proč

Ukázat na malém, ale úplném příkladu, jak by mohl v budoucnu vypadat vývoj
výpočtů pojistné matematiky:

- pojistný matematik píše **jen specifikaci** (česky, v Markdownu),
- AI z ní udělá formální specifikaci, implementaci a důkaz,
- stroj (Dafny) důkaz ověří,
- výsledkem je C# knihovna.

Chyba pak může být jen ve specifikaci, ne v kódu. Pilot má tohle tvrzení
předvést a zároveň poctivě ukázat, kde má hranice.

## Cíle

- Tři učebnicové výpočty, od specifikace po spustitelný C#.
- Jeden jednoduchý příkaz, který celý řetězec spustí.
- Ukázka, že chybnou implementaci stroj odmítne.
- Ukázka, že chybu ve specifikaci důkaz nechytí, ale chytí ji kontrolní
  příklady matematika.
- Pravidla pro AI agenta, aby šel stejný postup pouštět lokálně.

## Co pilot není

- Žádné CI/CD, žádné GitHub Actions. Všechno běží lokálně z příkazové řádky.
- Žádná firemní data ani vzorce. Úmrtnostní tabulka je smyšlená.
- Žádné webové rozhraní, databáze ani produktový katalog (jen CSV soubor).
- Žádný výkonnostní benchmark.

## Co by z pilotu udělalo selhání

- Důkaz, který projde jen díky `assume`, `{:axiom}` nebo `{:verify false}`.
- AI, která potichu upraví specifikaci matematika, aby jí důkaz vyšel.
- Průvodce, který tvrdí víc, než je dokázáno.

## Přístupy

1. **Matematik píše česky v Markdownu, AI překládá do Dafny (zvoleno).**
   Matematik Dafny nikdy nevidí. Překlad z češtiny do formální specifikace
   hlídají jeho vlastní kontrolní příklady. Zvolil uživatel.
2. Matematik píše referenční funkce přímo v Dafny. Odpadá překlad, ale
   matematik se musí naučit syntaxi. Odporuje záměru „jen matematika“.
3. Formální model jen jako vzor, produkční C# psaný ručně a testovaný proti
   modelu. Kód by pak nebyl dokázaný, jen otestovaný.

## Řetězec

```
specifikace/*.md   (píše matematik: vzorce, pravidla, kontrolní příklady)
      │  AI
      ▼
formalni/*.dfy     (formální specifikace: čitelný přepis vzorců)
      │  AI
      ▼
implementace/*.dfy (rychlá implementace + důkaz, že se rovná specifikaci)
      │  dafny verify  →  dafny translate cs
      ▼
dotnet/            (vygenerovaný C# + tenká fasáda s decimal + ukázka)
```

Kontrolní příklady z Markdownu se pouštějí proti výsledné C# knihovně.
Protože je dokázáno, že implementace se rovná formální specifikaci, ověřují
tím zároveň správnost překladu z češtiny do formální specifikace.

## Výpočty

Vstupy: úmrtnostní tabulka `q_x` (na 100 000), technická úroková míra
(v bazických bodech), věk, doba, pojistná částka (v haléřích).

1. **Jednorázové netto pojistné smíšeného pojištění.**
   Specifikace: suma přes roky. Implementace: zpětná rekurze v jednom průchodu.
   Dokázané vlastnosti navíc: pojistné leží mezi 0 a pojistnou částkou.
2. **Netto rezerva (průběh za všechny roky).**
   Specifikace: prospektivní definice `V_t = S·A − P·ä`. Implementace: jeden
   zpětný průchod. Dokázané vlastnosti navíc: `V_0 = 0`, `V_n = S`.
3. **Odkupné a rozpad pojistného do splátek.**
   Pravidla a zaokrouhlení na haléře. Dokázáno: odkupné je mezi 0 a rezervou;
   součet splátek se přesně rovná ročnímu pojistnému a splátky se liší
   nejvýš o haléř.

K tomu ověřený validátor úmrtnostní tabulky (vstupní data).

Čtvrtá specifikace (dočasné pojištění pro případ smrti) zůstane
**nezpracovaná**, aby si uživatel mohl řetězec vyzkoušet sám.

## Jak se to používá

Jediný skript `pv.py` (Python, bez závislostí, běží i na Windows):

- `python pv.py over` – ověří důkazy, zkontroluje zakázané konstrukce,
  přeloží do C#, sestaví a pustí kontrolní příklady ze specifikací.
- `python pv.py zpracuj specifikace/<soubor>.md` – spustí AI agenta
  (Claude Code nebo OpenCode) s pravidly z `AGENTS.md` a po něm `over`.
  Pohlídá, že agent nezměnil nic ve složce `specifikace/`.
- `python pv.py ukazka` – vypíše výpočet pro vzorovou smlouvu.
- `python pv.py selhani` – předvede obě ukázky selhání.

## Rozhodnutí (moje volby)

- Dafny 4.11, .NET 8.
- Výpočty v přesných zlomcích (`real` v Dafny), žádné `double`.
  Zaokrouhlení na haléře je součást specifikace.
- Vygenerovaný C# se neukládá do gitu, vzniká při `pv.py over`.
- Testy v C# bez externích balíčků (žádný NuGet): kontrolní příklady pouští
  malá konzolová aplikace.
- Kontrolní hodnoty v pilotu spočítal nezávislý skript v Pythonu se zlomky;
  zastupuje Excel matematika. Dva příklady jsou spočitatelné z hlavy.
- Schválení formální specifikace člověkem je v pilotu obyčejné review
  v gitu, bez zamykání a hashů.

## Co zůstává na staviteli

- Přesná podoba důkazů a pomocných lemmat.
- Formát tabulek s příklady v Markdownu a jejich čtení.
- Podoba fasády a konzolové aplikace.
