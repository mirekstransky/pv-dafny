# TAJNÉ – tři schované chyby ve StaraKnihovna.dll

Tento soubor, složka `interni/` a zdroják `stara-knihovna/StaraKnihovna/StaraKalkulace.cs`
nesmí k týmu, který knihovnu porovnává. Ten dostane jen složku `odevzdat/`.

Odevzdaná DLL: `/srv/s4/odevzdat/StaraKnihovna.dll`
(SHA-256 `ec1e06509a7e6c0455a1daf387beb9422188c1628dc388070249ff0fff3e53c3`, .NET SDK 8.0.134, Release).

Čísla řádků platí pro `/srv/s4/stara-knihovna/StaraKnihovna/StaraKalkulace.cs`.

## Přehled

| # | metoda | druh chyby | jak se projeví | podíl zasažených náhodných vstupů |
|---|---|---|---|---|
| 1 | `Splatky` | zaokrouhlení (základ splátky na nejbližší haléř místo dolů) | špatné rozdělení haléřů, součet sedí | 12,46 % |
| 2 | `Odkupne` | výpočet v `double` místo `decimal` | odkupné o 1 haléř nižší | 0,024 % |
| 3 | `BruttoPojistne` | hranice o jedna v kontrole vstupu | platný vstup odmítnut výjimkou | 5,10 % |

Všech 91 kontrolních příkladů ze specifikací 01, 02, 03 a 05 sedí před vložením
chyb i po něm (`interni/vysledek-testu-pred-chybami.txt`, `interni/vysledek-testu-po-chybach.txt`).
Ostatní čtyři metody (`JednorazovePojistne`, `RocniPojistne`, `PrubehRezervy`,
`PrubehZillmerovaneRezervy`) se od verze bez chyb neliší: 0 rozdílů na 200 000 náhodných vstupech u každé.

## Jak se měřilo

Odevzdaná knihovna proti kopii zdrojáku z doby před vložením chyb
(`interni/CistaKnihovna/`), nástroj `interni/Mereni/`, režim `chyby`,
pevné semínko 20261221. Výstup je v `interni/mereni-chyby.txt`.
„Zasažený vstup“ = výsledek se liší v aspoň jedné hodnotě, nebo jedna strana skončí výjimkou.

Náhodné platné vstupy (vše rovnoměrně):

- pojištění: ilustrativní tabulka (101 věků), věk 0–100, doba 1 až `101 − věk`,
  doba placení 1 až doba, úrok 0,00–10,00 %, částka 0,00–10 000 000,00 Kč;
  náklady z poloviny řádek katalogu, z poloviny libovolné platné (α, γ 0–10 000 bp, β 0–9 999 bp);
  200 000 vstupů na metodu,
- odkupné: rezerva −1 000 000,00 až 10 000 000,00 Kč, rok 0–40, srážka 0,00–100,00 %; 2 000 000 vstupů,
- splátky: roční pojistné 0,00–1 000 000,00 Kč, počet z {1, 2, 4, 12}; 2 000 000 vstupů.

Podíly platí pro toto rozdělení. U chyb 2 a 3 se s jiným rozdělením silně mění, viz níže.

## Chyba 1 – `Splatky`: základ splátky zaokrouhlený na nejbližší haléř

- **Metoda:** `StaraKalkulace.Splatky`
- **Řádek:** 119 (`Math.Round(rocniPojistneKc / pocetSplatek, 2)`), následek na řádcích 132–135
- **Popis:** Základ splátky se má zaokrouhlit dolů a zbylé haléře přidat prvním splátkám.
  Kód zaokrouhluje na nejbližší haléř. Když vyjde základ nahoru, je součet o 1 až 6 haléřů
  vyšší než roční pojistné a celý rozdíl se odečte z poslední splátky. Při rozdílu 1 haléř je
  výsledek správně. Při rozdílu 2 až 6 haléřů součet splátek sedí, ale poslední splátka je
  o víc než haléř nižší než ostatní (porušené pravidlo 3 specifikace 03).
  U ročního pojistného 0,07 až 0,10 Kč ve 12 splátkách vyjde poslední splátka záporná.
- **Vstup:** roční pojistné 10 000,04 Kč, 12 splátek
  - správně: 833,34 (8×); 833,33 (4×)
  - knihovna: 833,34 (11×); 833,30
- **Druhý vstup:** roční pojistné 0,07 Kč, 12 splátek
  - správně: 0,01 (7×); 0,00 (5×)
  - knihovna: 0,01 (11×); −0,04
- **Změřený podíl:** 249 231 z 2 000 000 = **12,46 %**.
  Podle počtu splátek: 1 → 0 %, 2 → 0 %, 4 → 12,45 %, 12 → 37,45 %.
  Odpovídá to rozboru: při 12 splátkách zbytek 7–10 haléřů vždy a zbytek 6 v polovině případů
  (bankéřské zaokrouhlení), při 4 splátkách zbytek 2 v polovině případů.
- **Proč to příklady nenajdou:** v příkladech je zbytek 0, 4 (z 12), 1 (ze 2) a 3 (ze 4).
  Zbytek 3 ze 4 a 1 ze 2 dá rozdíl jen jeden haléř, a ten v poslední splátce vyjde správně.

## Chyba 2 – `Odkupne`: výpočet v `double`

- **Metoda:** `StaraKalkulace.Odkupne`
- **Řádek:** 107–108
- **Popis:** Součin `rezerva · (1 − srážka)` se počítá v `double` a pak se ořízne `Math.Floor`.
  Když přesný výsledek vychází na celé haléře, bývá hodnota v `double` o nepatrný kousek
  pod celým číslem a oříznutí ubere celý haléř. Odkupné je pak o 1 haléř nižší. Jinak se chyba
  v měřeném rozsahu neprojeví (největší změřený rozdíl je 1 haléř, vždy dolů).
  U rezerv nad zhruba 10^13 Kč už `double` haléře neudrží vůbec (10 000 000 000 000,37 Kč
  při srážce 0 % dá 10 000 000 000 000,40).
- **Vstup:** rezerva 6 764 461,80 Kč, rok 4, srážka 15 %
  - správně: 5 749 792,53 Kč
  - knihovna: 5 749 792,52 Kč
- **Druhý vstup:** rezerva 0,29 Kč, rok 2, srážka 0 %
  - správně: 0,29 Kč
  - knihovna: 0,28 Kč
- **Změřený podíl:** 486 z 2 000 000 = **0,024 %** (z vstupů s rokem ≥ 2 a kladnou rezervou 0,028 %).
- **Pozor, podíl hodně závisí na tom, jak se losuje srážka** (`interni/mereni-odkupne.txt`,
  500 000 vstupů na řádek, rezerva 0,01–10 000 000,00 Kč, rok 2–40):

  | srážka | podíl |
  |---|---|
  | rovnoměrně 0,00–100,00 % | 0,024 % |
  | celá procenta 0–20 | 0,63 % |
  | pevně 0 % | 6,28 % |
  | pevně 1 % | 0,09 % |
  | pevně 2 % | 0,19 % |
  | pevně 3,5 % | 0,09 % |
  | pevně 5 % | 1,49 % |
  | pevně 10 % | 0,54 % |
  | pevně 12,5 % | 1,34 % |
  | pevně 20 % | 0,33 % |
  | pevně 25 % | 3,17 % |
  | pevně 50 % | 3,14 % |
  | pevně 99,99 % | 0 % |

  Pod 1 % je tedy chyba při rovnoměrně losované srážce a při celých procentech 0–20.
  Kdo zkouší jen „kulaté“ srážky (0 %, 5 %, 25 %, 50 %), uvidí ji častěji než v 1 % případů.
- **Proč to příklady nenajdou:** u příkladů s celohaléřovým výsledkem
  (100 000,00 při 5 %, 50 000,00 při 0 %, 0,01 při 0 %) vyjde `double` shodou okolností přesně.

## Chyba 3 – `BruttoPojistne`: odmítnutý poslední platný vstup

- **Metoda:** `StaraKalkulace.BruttoPojistne`
- **Řádek:** 155 (`if (vek >= qNa100000.Length - doba)`, správně `>`)
- **Popis:** Kontrola „věk + doba nesmí přesáhnout počet věků v tabulce“ je o jedna přísnější.
  Vstup s `věk + doba = počet věků` (pro tabulku 0–100 tedy 101) je platný, ale metoda
  skončí `ArgumentException`. Jiný vstup zasažen není. `PrubehZillmerovaneRezervy` má kontrolu
  správně a tentýž vstup spočítá.
- **Vstup:** ilustrativní tabulka, produkt SMISENE-A (α 350, β 500, γ 15 bp), úrok 2,5 %,
  věk 60, doba 41, doba placení 20, částka 1 000 000,00 Kč
  - správně: 49 654,31 Kč
  - knihovna: `ArgumentException` („Věk a pojistná doba přesahují úmrtnostní tabulku.“)
- **Druhý vstup:** BEZ-NAKLADU, úrok 2,5 %, věk 100, doba 1, doba placení 1, částka 100 000,00 Kč
  - správně: 97 560,98 Kč
  - knihovna: `ArgumentException`
- **Změřený podíl:** 10 193 z 200 000 = **5,10 %**. Je to přesně počet vylosovaných vstupů
  s `věk + doba = 101`; pro použité rozdělení vychází teoreticky 5,15 %.
- **Pozor na rozdělení:** když porovnávací tým losuje jen „rozumné“ smlouvy
  (například věk 18–65 a dobu 5–35), na `věk + doba = 101` nikdy nenarazí a chybu nenajde.
- **Proč to příklady nenajdou:** poslední vstup, který se do tabulky vejde (věk 100, doba 1),
  je jen v příkladech specifikace 01. Ve specifikaci 05 končí nejzazší příklad na `věk + doba = 100`.

## Kde si nejsem jistý ani bez schovaných chyb

Čistou kopii jsem porovnal s přesným výpočtem ve zlomcích (`BigInteger`, je v `interni/Mereni/Program.cs`).
Na běžných náhodných vstupech (rozdělení výše) nevyšel žádný rozdíl: 0 ze 40 000 u každé z pěti
pojistných metod, 0 ze 400 000 u odkupného a u splátek (`interni/mereni-presnost.txt`).
Rozdíly existují na těchto místech:

1. **Přesná polovina haléře a diskont v `decimal`.** Diskont `v = 1 / (1 + i)` má v `decimal`
   28 platných číslic. Když přesný výsledek leží přesně v polovině mezi dvěma haléři, vyjde
   v `decimal` někdy těsně pod ní a knihovna zaokrouhlí dolů místo nahoru.
   Příklad: ilustrativní tabulka, věk 100, doba 1, úrok 0,48 %, částka 3,14 Kč →
   přesně 3,125, tedy 3,13 Kč; knihovna vrátí 3,12 Kč (`JednorazovePojistne` i `RocniPojistne`).
   Cílené hledání (věk 100, doba 1, částky 0,01–20,00 Kč, úroky 0,00–30,00 %): 975 přesných polovin
   ze 6 002 000 vstupů, z toho 334 špatně (`interni/mereni-remizy.txt`). Týká se všech pěti
   pojistných metod. Příklad pro brutto: tabulka `0; 100 000`, věk 0, doba 1, doba placení 1,
   úrok 1000 %, α 5000, β 0, γ 2500 bp, částka 7,70 Kč → přesně 6,48, knihovna 6,47.
   U `BruttoPojistne` tuhle odchylku na konci tabulky zakrývá chyba 3.
2. **Zaokrouhlení záporných hodnot.** Knihovna zaokrouhluje `MidpointRounding.AwayFromZero`.
   Specifikace říká „od poloviny nahoru“. U kladných čísel je to totéž, u záporné přesné poloviny ne
   (−2,035 → knihovna −2,04, „nahoru“ by bylo −2,03). Záporná může vyjít jen netto rezerva
   ve specifikaci 02, a to u neobvyklých tabulek. Příklad: tabulka `100 000; 100 000; 0; 100 000`,
   věk 0, doba 4, úrok 100 %, částka 4,07 Kč → `V_2` knihovna −2,04, přesný výpočet s „nahoru“ −2,03.
   Který výklad je správný, ze specifikace nevím.
3. **Záměrně nepřátelské vstupy** (tabulky o 1–7 věcích s hodnotami jako 0, 1, 50 000, 99 999,
   částky do 10 Kč, úroky 0 %, 0,16 %, 20 %, 100 %, 1000 %…): rozdíl proti přesnému výpočtu u 0,81 %
   vstupů `JednorazovePojistne`, 0,78 % `RocniPojistne`, 0,10 % `PrubehRezervy`, 0,24 % `BruttoPojistne`,
   0,22 % `PrubehZillmerovaneRezervy` (200 000 vstupů, `interni/mereni-zvlastni.txt`).
   Všech 4 322 rozdílných hodnot leží v přesné polovině haléře (4 159 kladných = bod 1, 163 záporných = bod 2).
   Jiný druh rozdílu se nenašel.
4. **Velmi vysoké částky.** Specifikace nemá horní mez. Do 10^20 Kč žádný rozdíl (2 000 vstupů na řád).
   Kolem 10^22 Kč se haléře liší nejvýše u 1 % vstupů (podle metody 0–1,05 %), kolem 10^24 Kč
   u 0,3–37 % (`interni/mereni-velke.txt`).
   Při ještě větších částkách nebo krajních nákladech (β 9 999 bp, částka 10^24 Kč) skončí brutto metody
   `OverflowException` místo výsledku. `Odkupne` s rezervou u `decimal.MaxValue` také, `Splatky`
   s `decimal.MaxValue` skončí `IndexOutOfRangeException` (`interni/mereni-krajni.txt`).
5. **Extrémní úrok.** Zkoušel jsem 10^15 % a víc: vyšší mocniny diskontu v `decimal` podtečou
   na nulu a výsledek je 0,00. U běžných částek je to i přesně správně, u obřích částek být nemusí.
   Podrobně jsem to neměřil.
6. **Přesnost vstupů.** Úrok nebo srážku s víc než 2 desetinnými místy a částku s víc než 2 desetinnými
   místy knihovna odmítá (`ArgumentException`). Specifikace říká „zadává se s přesností na…“,
   což čtu jako podmínku platnosti. Jiná implementace může takový vstup zaokrouhlit nebo přijmout.
7. **Co knihovna neumí odmítnout, protože to není v rozhraní.** Dva řádky `ODMÍTNOUT` z příkladů
   (produkt `NEEXISTUJE`, rezerva v roce 21 z 20) odmítl testovací program, ne knihovna:
   knihovna dostává náklady jako čísla a rezervy vrací jako celé pole. Zbylých 11 řádků `ODMÍTNOUT`
   odmítla knihovna sama.
8. **Záporná nula a počet desetinných nul.** `V_0` netto rezervy má zhruba v 13 % případů
   znaménko záporné nuly (`decimal.IsNegative` vrátí true). Číselně je to 0 a vypíše se jako `0.00`.
   Vrácené hodnoty nemají jednotný počet desetinných nul (`95000` i `0.00`). Kdo porovnává texty
   místo čísel, uvidí falešné rozdíly; v `API.md` je na to upozornění.
9. **Vlastnosti „co musí vždy platit“ knihovna za běhu nekontroluje.** U běžných vstupů vychází
   (`V_0 = 0`, `V_n = S`), u částek z bodu 4 `V_0 = 0` vyjít nemusí.

## Soubory

| co | kde |
|---|---|
| odevzdání (jen tohle smí k porovnávacímu týmu) | `/srv/s4/odevzdat/StaraKnihovna.dll`, `/srv/s4/odevzdat/API.md` |
| zdroják knihovny s chybami | `/srv/s4/stara-knihovna/StaraKnihovna/StaraKalkulace.cs` |
| test kontrolních příkladů | `/srv/s4/stara-knihovna/Testy/Program.cs` |
| zdroják bez chyb | `/srv/s4/interni/CistaKnihovna/CistaKalkulace.cs` |
| měřicí nástroj a přesný výpočet ve zlomcích | `/srv/s4/interni/Mereni/Program.cs` |
| výstupy měření | `/srv/s4/interni/mereni-*.txt`, `/srv/s4/interni/vysledek-testu-*.txt` |
| pomocné složky nástroje dotnet (lze smazat) | `/srv/s4/.cache/` |

Zopakování:

```
. /srv/s4/.cache/env.sh
dotnet build -c Release /srv/s4/stara-knihovna/Testy
dotnet /srv/s4/stara-knihovna/Testy/bin/Release/net8.0/Testy.dll /srv/s4/stara-knihovna
dotnet build -c Release /srv/s4/interni/Mereni
dotnet /srv/s4/interni/Mereni/bin/Release/net8.0/Mereni.dll /srv/s4/stara-knihovna chyby 200000
```

Další režimy měřicího nástroje: `presnost`, `remizy`, `zvlastni`, `velke`, `odkupne`, `krajni`, `jeden`.
