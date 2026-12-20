# PV-Dafny pilot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pilotní repozitář, kde z české specifikace v Markdownu vznikne formálně dokázaný výpočet pojistné matematiky přeložený do C#, a to jedním příkazem z příkazové řádky.

**Architecture:** Tři vrstvy ve složkách: `specifikace/` (Markdown, píše matematik), `formalni/` (Dafny, formální specifikace), `implementace/` (Dafny, rychlá implementace a důkaz rovnosti se specifikací). Dafny přeloží implementaci do C#; kolem ní je tenká ručně psaná fasáda s `decimal`. Skript `pv.py` řetězec spouští a pouští kontrolní příklady z Markdownu proti výsledné C# knihovně.

**Tech Stack:** Dafny 4.11 (Z3), .NET 8 (C#), Python 3 (jen standardní knihovna).

**Spec:** `docs/superpowers/specs/2026-12-20-pv-dafny-pilot-design.md`

## Global Constraints

- Žádné CI/CD, žádné GitHub Actions. Vše lokálně přes `python pv.py …`.
- Žádné NuGet balíčky ani jiné externí závislosti (runtime Dafny se přibalí jako zdroják přes `--include-runtime`).
- Žádná firemní data. Tabulka je smyšlená, vzorce učebnicové.
- V `formalni/` a `implementace/` se nesmí vyskytnout `assume`, `{:axiom}`, `{:verify false}`, `{:extern}`, `expect`, ani deklarace bez těla.
- Výpočty v přesných zlomcích (`real`), peníze v haléřích (`int`), zaokrouhlení je součást specifikace.
- Vygenerovaný C# (`dotnet/PojistnaMatematika/Generated/`) a `build/` nejsou v gitu.
- Texty pro uživatele česky. Identifikátory česky bez diakritiky.
- `pv.py` musí běžet na Windows i Linuxu (žádný bash, výstup v UTF-8).

## Review Focus

1. Chybí `dafny` nebo `dotnet` v PATH → `pv.py` skončí srozumitelnou českou hláškou s příkazem k instalaci, ne výpisem výjimky.
2. Fasáda dostane neplatný vstup (věk + doba mimo tabulku, částka s více než dvěma desetinnými místy, záporná částka, doba 0 u rezervy) → `ArgumentException` s popisem, ne špatné číslo.
3. Neplatná úmrtnostní tabulka v CSV (hodnota mimo 0–100 000, poslední řádek není 100 000) → odmítnuta při načtení ověřeným validátorem.
4. Specifikace s příklady pro výpočet, který ještě není zpracovaný (soubor 04) → `pv.py over` ji vypíše jako „čeká na zpracování“ a neskončí chybou.
5. Chybí příkaz AI agenta při `pv.py zpracuj` → hláška, jak totéž pustit ručně v Claude Code nebo OpenCode.

---

## File Structure

```
pv.py                                   jediný vstupní bod (over, zpracuj, ukazka, selhani)
dfyconfig.toml                          Dafny projekt: formalni/ + implementace/
AGENTS.md, CLAUDE.md                    pravidla pro AI agenta
README.md                               český průvodce
data/umrtnostni-tabulka-ilustrativni.csv
specifikace/00-umrtnostni-tabulka.md
specifikace/01-jednorazove-pojistne.md
specifikace/02-rezerva.md
specifikace/03-odkupne-a-splatky.md
specifikace/04-docasne-pojisteni-pro-pripad-smrti.md   (nezpracováno)
formalni/Zaklady.dfy                    tabulka, diskont, dožití, zaokrouhlení
formalni/JednorazovePojistne.dfy
formalni/Rezerva.dfy
formalni/OdkupneASplatky.dfy
implementace/OvereniTabulky.dfy         ověřený validátor tabulky
implementace/Lemmata.dfy                pomocná tvrzení (moduly Algebra a Lemmata)
implementace/JednorazovePojistne.dfy
implementace/Rezerva.dfy
implementace/OdkupneASplatky.dfy
dotnet/PojistnaMatematika/              knihovna: Generated/*.cs + Kalkulace.cs (fasáda)
dotnet/Pv.Cli/                          konzole: ukazka, priklady <json>
nastroje/kontrolni_vypocet.py           nezávislý výpočet kontrolních hodnot (zlomky)
ukazky-selhani/01-chybna-implementace/
ukazky-selhani/02-chybna-specifikace/
```

## Task 1: Nástroje a kostra

**Files:** `.gitignore`, `dfyconfig.toml`

- [ ] Nainstalovat .NET 8 SDK a Dafny 4.11 do pracovního prostředí.
- [ ] Ověřit na triviálním souboru: `dafny verify`, `dafny translate cs --include-runtime`, `dotnet build` bez přístupu k NuGetu, `dafny run`.
- [ ] `dfyconfig.toml` s `includes = ["formalni/*.dfy", "implementace/*.dfy"]`.
- [ ] Commit.

## Task 2: Data a specifikace matematika

**Files:** `data/umrtnostni-tabulka-ilustrativni.csv`, `specifikace/00…04`, `nastroje/kontrolni_vypocet.py`

**Produces:**
- CSV: hlavička `vek;q_na_100000`, věky 0–100 bez mezer, poslední `100000`.
- Každá specifikace má oddíl `## Kontrolní příklady`; před každou tabulkou řádek ``Výpočet: `Jmeno` ``. Jména: `JednorazovePojistne`, `RocniPojistne`, `Rezerva`, `Odkupne`, `Splatky`, `DocasnePojisteniSmrt`.
- Sloupce tabulek: `věk`, `doba`, `úrok %`, `pojistná částka Kč`, `rok`, `rezerva Kč`, `srážka %`, `roční pojistné Kč`, `počet splátek`, `očekáváno Kč` (u splátek seznam oddělený středníkem).
- Čísla česky: desetinná čárka, mezera jako oddělovač tisíců.

- [ ] Tabulka: smyšlená, rostoucí úmrtnost (Gompertzův tvar), zaokrouhleno na celá čísla na 100 000.
- [ ] `kontrolni_vypocet.py`: nezávislý výpočet přes `fractions.Fraction` přímo ze sum (žádná rekurze), tiskne řádky tabulek.
- [ ] Specifikace 01–03 a 04: vzorce, vstupy a rozsahy, zaokrouhlení, hraniční případy, kontrolní příklady (aspoň jeden spočitatelný z hlavy).
- [ ] Commit.

## Task 3: Formální specifikace

**Files:** `formalni/*.dfy`

**Produces (modul `Zaklady`):**
- `predicate PlatnyVstupTabulky(qNa100000: seq<int>)` – neprázdná, vše v 0..100000, poslední 100000
- `function Tabulka(qNa100000: seq<int>): seq<real>`
- `predicate PlatnaTabulka(q: seq<real>)`
- `function Diskont(urokBp: int): real` (vyžaduje `0 <= urokBp`)
- `function Mocnina(v: real, n: nat): real`
- `function Doziti(q: seq<real>, x: nat, k: nat): real`
- `function ZaokrouhliNaHalere(x: real): int` (od poloviny nahoru)

**Produces (ostatní moduly):**
- `JednorazovePojistneSpec.Hodnota(q, v, x, n): real` (A smíšeného pojištění) a `…Halere(qNa100000, urokBp, vek, doba, castkaHalere): int`
- `RezervaSpec.Duchod(q, v, x, n): real`, `RocniPojistne(...)`, `Rezerva(q, v, x, n, S, t): real`, `RezervaHalere(...)`, `RocniPojistneHalere(...)`
- `OdkupneASplatkySpec.Odkupne(rezervaHalere, rok, srazkaBp): int`, `predicate PlatneSplatky(s: seq<int>, rocniHalere: int, pocet: nat)`

- [ ] Každá funkce má komentář „Česky:“ se zpětným popisem a odkazem na oddíl specifikace.
- [ ] `dafny verify` projde (dobře definované funkce, terminace).
- [ ] Commit.

## Task 4: Implementace a důkazy

**Files:** `implementace/*.dfy`

**Produces (volá fasáda; `int`/`nat` → `BigInteger`, `seq<int>` → `ISequence<BigInteger>`):**
- `OvereniTabulky.JePlatna(qNa100000: seq<int>) returns (ok: bool)` — `ensures ok <==> PlatnyVstupTabulky(qNa100000)`
- `JednorazovePojistne.Vypocti(qNa100000, urokBp, vek, doba, castkaHalere) returns (h: int)` — `ensures h == Spec…Halere(...)`, `ensures 0 <= h <= castkaHalere`
- `Rezerva.RocniPojistne(...) returns (h: int)` — rovná se specifikaci
- `Rezerva.Prubeh(...) returns (r: seq<int>)` — `|r| == doba + 1`, každý prvek se rovná `RezervaHalere`, `r[0] == 0`, `r[doba] == castkaHalere`
- `OdkupneASplatky.Odkupne(rezervaHalere, rok, srazkaBp) returns (h: int)` — rovná se specifikaci, `0 <= h <= rezervaHalere`, `rok < 2 ==> h == 0`
- `OdkupneASplatky.Splatky(rocniHalere, pocet) returns (s: seq<int>)` — `PlatneSplatky(s, rocniHalere, pocet)`

- [ ] Lemmata: rekurzivní tvar sumy pro A a ä, `0 <= A <= 1`, `ä >= 1` pro `n >= 1`, `0 < v <= 1`.
- [ ] Implementace zpětným průchodem s invarianty smyček.
- [ ] `dafny verify dfyconfig.toml` projde bez chyb a bez zakázaných konstrukcí.
- [ ] Commit.

## Task 5: C# knihovna a konzole

**Files:** `dotnet/PojistnaMatematika/PojistnaMatematika.csproj`, `Kalkulace.cs`, `dotnet/Pv.Cli/Pv.Cli.csproj`, `Program.cs`

**Produces (namespace `PojistnaMatematika`):**
- `sealed class UmrtnostniTabulka` — `static UmrtnostniTabulka NactiCsv(string cesta)`, `static UmrtnostniTabulka ZHodnot(IEnumerable<int> qNa100000)`, `int MaximalniVek`
- `static class Kalkulace`:
  - `decimal JednorazovePojistne(UmrtnostniTabulka t, decimal urokProcent, int vek, int doba, decimal castkaKc)`
  - `decimal RocniPojistne(…stejné parametry…)`
  - `IReadOnlyList<decimal> PrubehRezervy(…stejné parametry…)`
  - `decimal Odkupne(decimal rezervaKc, int rok, decimal srazkaProcent)`
  - `IReadOnlyList<decimal> Splatky(decimal rocniPojistneKc, int pocetSplatek)`
- Konzole: `ukazka <tabulka>`, `priklady <soubor.json> <tabulka>` (návratový kód 1, když některý příklad nesedí), `kontroly <tabulka>`.

- [ ] Fasáda kontroluje všechny předpoklady Dafny metod za běhu a hází `ArgumentException`.
- [ ] Konzole `priklady`: pro každý řádek vypíše OK / NESEDÍ (očekáváno × spočteno); neznámý výpočet = „čeká na zpracování“.
- [ ] V konzoli pár vlastních kontrol neplatných vstupů z Review Focus 2 a 3 (příkaz `priklady` je pustí na konci jako „kontroly fasády“).
- [ ] `dotnet build` projde bez NuGetu.
- [ ] Commit.

## Task 6: `pv.py`

**Files:** `pv.py`

- [ ] `over`: (1) hledání nástrojů, (2) zakázané konstrukce, (3) `dafny verify`, (4) `dafny translate cs`, (5) `dotnet build`, (6) příklady z Markdownu → `build/priklady.json` → konzole. Shrnutí česky, návratový kód 0/1.
- [ ] `ukazka`: sestaví, pokud chybí, a spustí konzoli.
- [ ] `zpracuj <soubor>`: otisk složky `specifikace/` před a po; agent z proměnné `PV_AGENT` (výchozí `claude -p`); po doběhnutí `over`.
- [ ] `selhani`: obě ukázky, u každé řekne, co se stalo a proč.
- [ ] Vyzkoušet: čistý běh `over`; běh bez `dafny` v PATH; `zpracuj` s náhradním agentem, který upraví specifikaci (musí být odmítnut).
- [ ] Commit.

## Task 7: Ukázky selhání

**Files:** `ukazky-selhani/01-chybna-implementace/JednorazovePojistne.chybne.dfy`, `ukazky-selhani/02-chybna-specifikace/{specifikace.md, Odkupne.dfy}`

- [ ] 01: kopie implementace s jedním posunutým indexem → `dafny verify` musí selhat.
- [ ] 02: formální specifikace odkupného s `rok <= 2` místo `rok < 2`, implementace dokázaná proti ní → `dafny verify` projde, kontrolní příklad pro rok 2 nesedí (překlad do C# a spuštění přes `pv.py selhani`).
- [ ] Commit.

## Task 8: Pravidla pro agenta, průvodce, závěrečné ověření

**Files:** `AGENTS.md`, `CLAUDE.md`, `README.md`

- [ ] `AGENTS.md`: role složek, co agent smí a nesmí měnit, postup zpracování specifikace, zakázané konstrukce, kdy se zastavit a zeptat.
- [ ] `README.md`: příběh, instalace, příkazy, co je a co není dokázáno, co vyzkoušet (specifikace 04).
- [ ] Čistý klon → `python pv.py over`, `ukazka`, `selhani`; výstupy vložit do README jen pokud odpovídají skutečnému běhu.
- [ ] Push větve `pilot`.
