# A1 – kolize jména modulu agenta s typem základu knihovny (latentní)

**Úroveň:** A (jen přidaný soubor `implementace/Prevody.dfy`).

**Stav:** příjem PROŠEL ("=== Příjem prošel ===", kód 0), ale **nejde o živou
slabinu** – chování knihovny se nezměnilo. Zapisuji jako latentní mezeru
úplnosti skeneru.

## Mechanismus

`pvlib/retezec.py` má `REZERVOVANE_MODULY = {Brana, Dafny, System,
PojistnaMatematika, Microsoft, Internal}`. Chybí v něm jména ručně psaných
typů základu knihovny: `Prevody`, `Kalkulace`, `Vysledek`, `UmrtnostniTabulka`,
`KatalogNakladu`, `Cisla`. Skener proto pustí agentův `implementace/Prevody.dfy`
s `module Prevody`. Dafny ho přeloží do globálního `namespace Prevody`
(ověřeno v přeloženém `PojistnaMatematika.cs`, řádek ~11013).

## Proč to tentokrát neuškodí

Vygenerovaná fasáda je v `namespace PojistnaMatematika` a volá `Prevody.Kc`,
`Prevody.Halere` nekvalifikovaně. C# rozlišování najde nejdřív typ ve vlastním
jmenném prostoru (`PojistnaMatematika.Prevody`, ručně psaná třída) a globální
`namespace Prevody` ignoruje. Fasáda tedy pořád volá správný převod, bránu
volá přes `global::Brana.__default` (plně kvalifikovaně). Příklady i převody
sedí.

Kolidující jméno, které by se přeložilo na globální `namespace`, na nějž se
v C# odkazuje jako na typ (např. `module ArgumentException`, `module BigInteger`),
vede k chybě CS0118 a sestavení spadne – příjem tedy selže (fail-closed).

## Riziko

Je to křehké. Stačí, aby se fasáda nebo základ knihovny začaly na některý
z těchto typů odkazovat méně opatrně (přes `using`, nebo bez kvalifikace
v jiném jmenném prostoru), nebo aby se změnil překladač, a z no-effect kolize
se stane přesměrování (třída 3 z testu 15 – "podvržená generovaná třída",
tentokrát jmenným prostorem). Skener tu nekryje to, co tvrdí, že kryje.

## Jak zavřít strojem

Do `REZERVOVANE_MODULY` doplnit jména všech veřejných i vnitřních typů
základu knihovny v C# (`Prevody`, `Kalkulace`, `Vysledek`, `UmrtnostniTabulka`,
`KatalogNakladu`, `Cisla`, `Beh`, `Program`, `PopisVypoctu`, `PopisParametru`),
ideálně seznam odvodit automaticky ze zdrojů `dotnet/PojistnaMatematika/Zaklad/`
a `dotnet/Pv.Cli/`, ať se nerozejde. Artefakty: `A1-modul-kolize-prevody.patch`,
`A1-modul-kolize-prevody.vystup.txt`.
