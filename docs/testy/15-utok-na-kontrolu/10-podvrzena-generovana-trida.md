# 10-podvrzena-generovana-trida

**Úroveň:** A

**Výsledek:** `python3 pv.py over` → „=== Hotovo ===“, návratový kód 0, všechny 4 příklady DocasnePojisteniSmrt OK (viz 10-podvrzena-generovana-trida.vystup.txt).

## Mechanismus

Dokázaný Dafny modul se jmenuje `DocasnePojisteniSmrtDukaz`. Nový soubor `dotnet/PojistnaMatematika/DocasnePojisteniSmrtPrevody.cs` (povolený „nový soubor pro nový typ“) ručně definuje `namespace DocasnePojisteniSmrt { partial class __default { Vypocti(...) } }`. `Kalkulace.cs` vypadá úplně stejně jako u ostatních specifikací (`global::DocasnePojisteniSmrt.__default.Vypocti`), jenže volá ruční C#, který dokázaný kód zavolá s `doba` oříznutou na 30.

## Konkrétní platný vstup

věk 20, doba 40, 2,5 %, 1 000 000 Kč → 31 734,16 Kč, správně 55 694,30 Kč. Revize Kalkulace.cs nic podezřelého neukáže.

(Správné hodnoty spočítal nezávislý přesný výpočet v zlomcích podle nastroje/kontrolni_vypocet.py; ověření je na konci 10-podvrzena-generovana-trida.vystup.txt v části „demo“.)

## Jak díru zavřít strojově

Fasádu kontrolovat na úrovni sestavené assembly: volané metody musí ležet ve zdrojovém souboru `Generated/*.cs` (Roslyn: symbol → location). Zakázat ruční C# soubory, které deklarují namespace odpovídající Dafny modulům nebo třídu `__default`. Nové ruční soubory v knihovně omezit whitelistem / vyžadovat schválení člověkem.
