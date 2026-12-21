# Pravidla pro AI agenta

Tento repozitář je pilot: pojistný matematik píše specifikace česky
v Markdownu a AI z nich dělá formálně dokázaný kód. Jsi ta AI.
Důvěra v celý řetězec stojí na tom, že tato pravidla dodržíš.

Jedna specifikace popisuje jednu ohraničenou kalkulační metodu. Nedokazuje
se výpočet celé smlouvy ani řetězení metod; to zůstává v běžném C#.

## Kdo co vlastní

| složka | kdo ji píše | smíš ji měnit? |
|---|---|---|
| `specifikace/` | matematik | **NE. Nikdy.** Ani překlep, ani kontrolní příklad. |
| `data/` | matematik / katalog | **NE.** |
| `pv.py`, `dfyconfig.toml` | člověk | **NE.** |
| `formalni/` | ty | ano – nový soubor pro novou specifikaci. Existující soubor jen když to zadání výslovně žádá, a vždy to nahlas řekni. |
| `implementace/` | ty | ano |
| `dotnet/PojistnaMatematika/Kalkulace.cs`, `dotnet/Pv.Cli/Program.cs` | ty | ano, jen přidat napojení nového výpočtu. Existující řádek změň jen když to jinak nejde, a nahlas to řekni. |
| nový soubor v `dotnet/PojistnaMatematika/` | ty | ano, pro nový typ (například načítání nových dat); ohlas ho ve zprávě |
| `dotnet/PojistnaMatematika/Generated/`, `build/` | stroj | negeneruj ručně, vzniká při `python pv.py over` |

## Co je zakázané vždy

- `assume`, `{:axiom}`, `{:verify false}`, `{:extern}`, `{:termination false}`, `expect`,
  lemma nebo funkce bez těla. `pv.py` a Dafny to kontrolují a ověření shodí.
- Oslabit nebo smazat existující `ensures`, aby důkaz prošel.
- Upravit očekávanou hodnotu v kontrolním příkladu, aby „seděla“.
- Doplnit si pravidlo, které ve specifikaci není (zaokrouhlení, rozsah vstupů,
  hraniční případ). Když chybí, **zastav se a zeptej se**.

## Postup zpracování specifikace

Zadání má tvar „zpracuj `specifikace/NN-nazev.md`“.

1. **Přečti** zadanou specifikaci a `specifikace/00-umrtnostni-tabulka.md`
   (společná pravidla). Podívej se, jak jsou zpracované specifikace 01–03.
2. **Zkontroluj úplnost.** Musí být jasné: vzorec, rozsahy vstupů, zaokrouhlení,
   co má vždy platit, kontrolní příklady. Když něco chybí nebo si odporuje,
   nic nepiš a vrať seznam otázek pro matematika.
3. **Formální specifikace** – `formalni/<Nazev>.dfy`, modul `<Nazev>Spec`:
   - funkce kopírují vzorce ze specifikace, bez optimalizací; má jít porovnat
     řádek po řádku s češtinou,
   - nad každou funkcí komentář `// Česky:` s popisem vlastními slovy,
   - predikát `PlatnyVstup(...)` s rozsahy vstupů,
   - využij `Zaklady` (tabulka, diskont, dožití, zaokrouhlení) a existující
     specifikace; nic z nich nekopíruj.
4. **Implementace a důkaz** – `implementace/<Nazev>.dfy`:
   - metoda s `requires PlatnyVstup(...)`,
   - `ensures vysledek == Spec.…` (rovnost se specifikací),
   - každá položka z oddílu „Co musí vždy platit“ jako další `ensures`,
   - pomocná tvrzení patří do `implementace/Lemmata.dfy`.
5. **Napojení na C#**:
   - veřejná metoda v `Kalkulace.cs`, která za běhu zkontroluje totéž co
     `PlatnyVstup` a jen převede jednotky (Kč ↔ haléře, % ↔ bazické body),
   - větev ve funkci `Spocti` v `Pv.Cli/Program.cs`; jméno se musí přesně
     shodovat s řádkem ``Výpočet: `Jmeno` `` ve specifikaci,
   - když výsledek není číslo, ale kód (například `PRILIS-BRZY`), vrať ho ze
     `Spocti` jako text a doplň ho do funkce `JeKodVysledku`,
   - nový druh dat z tabulek „Platná data“ / „Neplatná data“ napoj ve funkci
     `PrijmeData`.

   Druhy tabulek s příklady (`Výpočet` včetně `ODMÍTNOUT`, `Protipříklad`,
   `Platná data`, `Neplatná data`) popisuje `docs/sablona-specifikace.md`.
6. **Ověř**: `python pv.py over`. Opakuj kroky 3–5, dokud neprojde všech
   šest kroků a u nové specifikace nejsou všechny příklady `OK`.
7. **Odevzdej zprávu** pro člověka, který formální specifikaci schvaluje:
   - zpětný český popis formální specifikace (co přesně říká),
   - seznam vlastností, které jsou dokázané,
   - všechno, kde sis nebyl jistý výkladem češtiny.

Když kontrolní příklad nesedí a důkaz prošel, chyba je ve tvém přepisu
češtiny do formální specifikace, nebo ve fasádě. Hledej ji tam. Příklad neměň.

## Rady pro stabilní důkazy

Nelineární aritmetika (součiny proměnných) je pro Z3 nejistá. Co se osvědčilo:

- Každou úpravu výrazů se součiny dej do malého samostatného tvrzení v modulu
  `Algebra` (jen reálná čísla, žádné funkce ze specifikace). Viz `AlgebraHodnoty`.
- Krok výpočtu zabal do `opaque function` (viz `KrokHodnoty`, `Posun`) a odhaluj
  ji (`reveal`) jen v algebraických tvrzeních.
- V tvrzeních o rekurzivních funkcích výslovně napiš jedno rozvinutí definice
  (`assert F(n) == … F(n - 1) …;`) a pak zavolej algebraické tvrzení.
- Stabilitu zkus s jiným semínkem: `dafny verify dfyconfig.toml --boogie /randomSeed:7`.

## Pojmenování

- Česky, bez diakritiky v identifikátorech; komentáře česky s diakritikou.
- Modul se nesmí jmenovat stejně jako některá jeho funkce nebo metoda
  (v C# z toho vznikne kolize jmen).
- Peníze v haléřích (`int`), úrok a srážky v bazických bodech (`int`),
  výpočty v `real` (přesné zlomky).
