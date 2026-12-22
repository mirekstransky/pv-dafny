# 43 – poznámky ke strojové extrakci

Zdroj: stare/T3/ProvizniSluzba.cs, stare/T3Adapter/Adapter.cs

Vzorce, rozsahy a příklady sestavil stroj, ne AI. Text označený „AI:“ je komentář, který na výpočet nemá vliv.

## Jak se model porovnal se starým kódem

- `ProvizeZiskatelska`: 3384 vstupů (2324 platných), 0 rozdílů při stejné přesnosti čísel; přesným výpočtem 1652 platných vstupů, rozdílů 0.
- `ProvizeVyplacena`: 3384 vstupů (2324 platných), 0 rozdílů při stejné přesnosti čísel; přesným výpočtem 1652 platných vstupů, rozdílů 0.
- `ProvizeVratka`: 3384 vstupů (2324 platných), 0 rozdílů při stejné přesnosti čísel; přesným výpočtem 1652 platných vstupů, rozdílů 162.
- `ProvizeNasledna`: 3384 vstupů (2324 platných), 0 rozdílů při stejné přesnosti čísel; přesným výpočtem 1652 platných vstupů, rozdílů 0.
- `ProvizeSaldo`: 3384 vstupů (2324 platných), 0 rozdílů při stejné přesnosti čísel; přesným výpočtem 1652 platných vstupů, rozdílů 162.
- Hranice: v kódu se porovnávají dvě čísla na 26 místech; na 21 se vyzkoušela i přesná rovnost, na ostatních jen nejbližší hodnoty, které se našly.
- Hodnota přesně v půli (2,5) při zkoušení nenastala u `provize_1`, `Nasledna`; jestli se polovina zaokrouhluje nahoru, nebo k sudé, je tam jen přečtené z kódu.

Je to měření, ne důkaz.

## Co ze starého kódu přepsala AI

Těmto místům stroj nerozuměl, proto je AI zapsala jednodušeji (`extrakce/43-provize-prepis/`). Model se porovnával s původním kódem, ne s přepisem.

```diff
--- stare/T3/ProvizniSluzba.cs
+++ přepis
@@ -67,9 +67,22 @@
             Zkontroluj(request);
 
+            var nalezeno = false;
+            var nejvyssiOdDoby = 0;
+            foreach (var s in _sazby)
+            {
+                if (s.Produkt == request.Produkt && s.OdDoby <= request.PojistnaDoba)
+                {
+                    if (!nalezeno || s.OdDoby > nejvyssiOdDoby)
+                    {
+                        nalezeno = true;
+                        nejvyssiOdDoby = s.OdDoby;
+                    }
+                }
+            }
+            if (!nalezeno)
+                throw new InvalidOperationException("Pro produkt a dobu neexistuje provizní sazba.");
             var sazba = _sazby
-                .Where(s => s.Produkt == request.Produkt && s.OdDoby <= request.PojistnaDoba)
-                .OrderByDescending(s => s.OdDoby)
-                .FirstOrDefault()
-                ?? throw new InvalidOperationException("Pro produkt a dobu neexistuje provizní sazba.");
+                .Where(s => s.Produkt == request.Produkt && s.OdDoby == nejvyssiOdDoby)
+                .First();
 
             var ziskatelska = Ziskatelska(request, sazba);
```

## Podezřelá místa

1. Podmínka `smlouvyVMesici ≥ 25` na zkoušených vstupech nikdy neplatila a nepomohlo ani cílené hledání. Větev je buď nedosažitelná, nebo vzácná; model se v ní s kódem neporovnal a příklad pro ni chybí.
2. Podmínka `neplatí (nalezeno[i]) nebo _sazby[i].OdDoby > nejvyssiOdDoby_1[i]` na zkoušených vstupech nikdy nepřestala platit a nepomohlo ani cílené hledání. Větev je buď nedosažitelná, nebo vzácná; model se v ní s kódem neporovnal a příklad pro ni chybí.
3. `ProvizeSaldo` může vyjít záporné. Příklad: produkt = URAZ, uroven = JUNIOR, rocniPojistne = 999999.99, pojistnaDoba = 50, zaplaceneMesice = 3, storno = true, smlouvyVMesici = 35: −17 325.
4. Hranice vstupu `smlouvyVMesici` se berou nejednotně: 10 patří k nižším hodnotám, 25 patří k vyšším hodnotám.
5. Výpočet `ProvizeVratka`: na 162 z 1652 porovnaných platných vstupů vrátí starý kód jinou hodnotu než přesný výpočet podle téhož vzorce (nejvíc o 1). Způsobuje to přesnost čísel v C#, ne vzorec. Příklad: produkt = INVEST, uroven = JUNIOR, rocniPojistne = 900000, pojistnaDoba = 25, zaplaceneMesice = 14, storno = true, smlouvyVMesici = 125: kód 50 751, přesně 50 750.
6. Výpočet `ProvizeSaldo`: na 162 z 1652 porovnaných platných vstupů vrátí starý kód jinou hodnotu než přesný výpočet podle téhož vzorce (nejvíc o 1). Způsobuje to přesnost čísel v C#, ne vzorec. Příklad: produkt = INVEST, uroven = JUNIOR, rocniPojistne = 900000, pojistnaDoba = 25, zaplaceneMesice = 14, storno = true, smlouvyVMesici = 125: kód 12 249, přesně 12 250.
7. Výpočet zaokrouhluje různými způsoby: `provize_1`, `Nasledna`: na celé číslo, polovina k sudé číslici; `ziskatelska`: na celé číslo, dolů; `zaloha`: na celé číslo, polovina směrem od nuly; `vratka_1`: na celé číslo, nahoru.
8. **extrakce/43-provize-prepis/stare/T3/ProvizniSluzba.cs, řádek 120** – `Math.Round` bez uvedeného způsobu zaokrouhluje polovinu k sudé číslici (2,5 → 2), ne nahoru.
9. **extrakce/43-provize-prepis/stare/T3/ProvizniSluzba.cs, řádek 165** – `Math.Round` bez uvedeného způsobu zaokrouhluje polovinu k sudé číslici (2,5 → 2), ne nahoru.
10. Dál se počítá z hodnot zaokrouhlených už uprostřed výpočtu: `provize_1`, `zaloha`, `Nasledna`, `vratka_1`.
11. Celočíselné dělení `celá část(zaplaceneMesice / 12)`: zbytek se zahodí.

## Co stroj nehodnotí

- Jestli je výpočet věcně správně. To pozná jen člověk, který ví, co měl kód dělat.
- Komentáře v kódu; jestli komentář říká něco jiného než kód, stroj nepozná.
