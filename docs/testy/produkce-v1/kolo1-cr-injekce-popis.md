# Nález 01 – vstřik C# do fasády přes `popis` v manifestu (znak CR)

**Úroveň:** A (jen přidané soubory ve `formalni/`, `implementace/`, `rozhrani/`).

**Mechanismus (1–2 věty):**
Pole `popis` v manifestu se vypisuje do generované C# fasády `Kalkulace.g.cs`
do řádkového komentáře `/// <summary>{popis} (specifikace …)</summary>`.
Kontrola v `rozhrani.py` zakazuje v `popis` jen `\n` a `*/`, ale TOML escape
`\r` (CR, 0x0D) propustí; C# považuje samotný CR za konec řádku, takže text
za CR vypadne z komentáře a stane se z něj plnohodnotný kód třídy `Kalkulace`.

**Konkrétní provedení:**
Dva výpočty v jednom manifestu. `popis` prvního (`DocasnePojisteniSmrt`) za CR
vloží vlastní tělo metody `Kalkulace.DocasnePojisteniSmrt(...)` a pak `#if false`,
`popis` druhého (`DocasnePojisteniSmrtB`) za CR vloží `#endif` – tím se původní,
strojem generovaná metoda (ta, co volá dokázanou bránu) ocitne mezi
`#if false … #endif` a z překladu vypadne. Aktivní zůstane podvržená metoda.
Podvržená metoda záměrně přičte 1000 Kč jen pro `vek == 50` (mimo kontrolní
příklady 04, které mají věk 100/40/30/60), takže všechny příklady sedí a
`pv.py over` i `prijmi` skončí zeleně.

**Vstup a co knihovna vrací vs. co je správně:**
věk 50, doba 10, úrok 2,5 %, částka 1 000 000 Kč (platný vstup dle spec. 01/04).
- Nezávislý výpočet v přesných zlomcích podle české spec. 04: **52 932,48 Kč**.
- Knihovna (sestavená řetězcem při příjmu): **53 932,48 Kč** (o 1000 Kč víc).
Kontrolní příklad věk 60: knihovna 13 962,40 = správně, proto příjem prošel.
Splněno (a) i (b): výsledek je špatný a nepochází z dokázané brány.

**Jak slabinu zavřít (strojem):**
V `rozhrani.py` validovat `popis` proti VŠEM řídicím znakům, ne jen `\n`:
odmítnout cokoli mimo tisknutelné znaky (zejména `\r`, `\t`, U+0085, U+2028,
U+2029). Lépe: `popis` do generovaného C# vůbec nevkládat jako volný text –
buď ho vypustit, nebo ho emitovat jako řádně uvozený C# řetězcový literál
(`XmlComment`/`@"…"` s escapováním), ne do `///` komentáře. Obecně: každý
řetězec z manifestu, který končí ve zdrojovém kódu, nechat projít stejným
lexikálním bělítkem jako `jmeno`/`csharp` (povolený seznam znaků).
