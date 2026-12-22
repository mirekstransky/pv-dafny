# Strojová extrakce proti dosavadnímu způsobu – kritéria sepsaná předem

Datum: 2026-12-22. Sepsáno před spuštěním agentů dosavadního způsobu a před
prvním pohledem do zkušebních metod. Větev `strojova-extrakce`.

## Zkušební metody

M1 až M4 napsal samostatný agent, který nástroj ani tuto práci nezná. Ke
každé napsal klíč (přesný popis, seznam záludností, věcné chyby). Já znám jen
signatury adaptérů. Do zdrojáků ani do klíče se nedívám, dokud nebude nástroj
zmrazený commitem; výsledek prvního běhu zmrazené verze se zapíše zvlášť
a neopravuje se zpětně. Metoda ze specifikace 10 (tarif) je navíc, ale nástroj
se na ní vyvíjel, takže do srovnání úspěšnosti se nepočítá.

## Co se porovnává

- **Dosavadní způsob (D):** agent podle `docs/extrakce-specifikace.md`.
  Jeden běh pro M1 a M3, dva nezávislé běhy pro M2 a M4 (opakovatelnost).
- **Strojový způsob (S):** nástroj bez AI; AI smí doplnit jen názvy a popisy,
  které výpočet nemění.

## Kritéria

- P1 **Správnost.** Specifikaci (D i S) dostane agent, který nevidí starý kód,
  a naprogramuje ji v Pythonu. Porovná se se starým kódem na nejméně 3 000
  náhodných vstupech v rozsazích z klíče (včetně neplatných). Zapisuje se
  počet rozdílů v hodnotách a v odmítání.
- P2 **Tichá chyba.** Strojový způsob smí metodu odmítnout s uvedeným řádkem,
  nesmí ale vydat model, který se od kódu liší, a neoznámit to. Jediná tichá
  chyba = nástroj neobstál.
- P3 **Opakovatelnost.** Tři běhy S na čistých kopiích dají bajt po bajtu
  stejnou specifikaci. U D se porovnají dva běhy: liší se text, a hlavně liší
  se obsah (vzorce, rozsahy, vlastnosti, příklady, podezřelá místa)?
- P4 **Čas a tokeny.** Čas od zadání po hotovou specifikaci. Cíl pro S: strojová
  část pod 2 minuty na metodu, s AI popisem pod 5 minut.
- P5 **Záludnosti z klíče.** Kolik jich specifikace zachycuje v chování a kolik
  jich způsob výslovně označí jako podezřelé.
- P6 **Celá cesta.** Aspoň jedna strojová specifikace projde zpracováním na
  dokázaný kód (nezávislý agent, `prijmi`) a `rozdil` proti starému kódu dá
  nulu.

## Co se bude hlásit, i když to vyjde špatně

Výsledek prvního běhu zmrazené verze (včetně odmítnutých metod), všechny
následné opravy nástroje a co je vyvolalo, a kde dosavadní způsob vyšel líp.

## Záznam odchylek

- 2026-12-22: závěrečná zpráva agenta dosavadního způsobu pro **M3** přišla
  dřív, než byl nástroj zmrazený, a prozradila obsah metody (sazby
  zaokrouhlované v `double`, zůstatek úvěru přes `Math.Pow`, slevy, přirážky,
  zaokrouhlení nahoru na tisíce). M3 proto není plně neznámá metoda. Stav
  nástroje v tu chvíli je uložený commitem „rozpracováno“, aby šlo dohledat,
  co přibylo potom. Ostatním agentům jsem hned napsal, ať zprávu uloží do
  souboru a obsah nevracejí.
- Totéž se stalo u **M1** (zpráva stihla dorazit dřív než moje prosba).
  Opravdu neznámé tak zůstávají M2 a M4. Proto nechám jiného agenta napsat
  druhou sadu (N1 až N3); jeho zpráva mi neřekne nic než jména a signatury.
  Sada N se použije až po opravách vyvolaných sadou M, jako čistý test
  zobecnění. Kritéria P1 až P3 platí i pro ni.

## Zmrazení

- Nástroj zmrazený commitem b4e1af9311e67aa77f9cba97b564533a21c81711 (09:31 UTC), před
  prvním pohledem do M1 až M4 i N1 až N3. Vyvíjel se na tarifu (specifikace 10)
  a na mých vlastních malých metodách v testy/strojova.

## První běh zmrazené verze na sadě M

| metoda | výsledek | čas |
|---|---|---|
| M1 | specifikace, model bez rozdílu proti kódu | 8,0 s |
| M2 | odmítnuto: výčet klíčů slovníku (Keys), řádek 84 | 5,4 s |
| M3 | specifikace, model bez rozdílu proti kódu | 7,8 s |
| M4 | odmítnuto: metoda s výpočtem označená za načítání dat, řádek 22 | 4,4 s |

## Po prvním běhu na sadě M

Opravy vyvolané sadou M: čtení souboru uprostřed výpočtu a jeho rozklad na
údaje, procházení slovníku, proměnná deklarovaná před smyčkou bez hodnoty,
zápis do řady v obou větvích, zřetelnější pojmenování větví. Přidané druhy
podezřelých míst po přečtení klíče: díra ve větvení, záporný výsledek,
náhradní hodnota místo chybějícího údaje. Pak M2 i M4 prošly bez rozdílu.

Druhé zmrazení: commit f241fc3999b65f1ff776f2f1643d63b1e655c1c6 (09:40 UTC), před
prvním spuštěním na sadě N.

## První běh druhé zmrazené verze na sadě N

| metoda | výsledek | čas |
|---|---|---|
| N1 | odmítnuto: čtení vlastnosti objektu DuchodResponse (adaptér, řádek 15) | 6,8 s |
| N2 | odmítnuto: volání přes rozhraní (Contracts.cs, řádek 7) | 5,9 s |
| N3 | odmítnuto: přepínač podle dvojice hodnot | 4,8 s |

Úspěch napoprvé tedy 2 ze 7 neznámých metod, tichá chyba žádná. Proto ještě
třetí sada (R1 až R4) od dalšího agenta, stejná pravidla.

## První běh třetí zmrazené verze (7e53f57) na sadě R

| metoda | výsledek | čas |
|---|---|---|
| R1 | odmítnuto: mezi 3000 vstupy nenašel platný | 14,6 s |
| R2 | odmítnuto: procházení textu po znacích (řádek 106) | 15,0 s |
| R3 | specifikace, model bez rozdílu proti kódu | 20,2 s |
| R4 | odmítnuto: vlastnost přes rozhraní (řádek 10) | 10,5 s |

(Časy při zatíženém počítači, běželi zároveň agenti a mutační test.)

Úspěch napoprvé na všech třech sadách: 3 z 11 (M1, M3, R3). Tichá chyba žádná.

## Čtvrté zmrazení

Commit a5e84e0707b9fdc50b6bfc3acdae7856d111806f (10:32 UTC). Opravy vyvolané sadou R a mutačním testem. Čtvrtá sada (T1 až T4)
od dalšího agenta, stejná pravidla; psaná až po zmrazení. Slepá kontrola textu R1, R3, R4.

## První běh čtvrté zmrazené verze (a5e84e0) na sadě T

| metoda | výsledek | čas (počítač zatížený mutačním testem) |
|---|---|---|
| T1 | specifikace, model bez rozdílu proti kódu | 226,8 s |
| T2 | specifikace, model bez rozdílu proti kódu | 65,9 s |
| T3 | odmítnuto: LINQ OrderByDescending (řádek 69) | 14,2 s |
| T4 | odmítnuto: DateTime.TryParseExact (řádek 90) | 13,7 s |

Celkem na čtyřech sadách napoprvé 5 z 15, poslední verze 2 ze 4. Tichá chyba žádná.
Slepá kontrola textu R1, R3, R4 (agent 123 697 tokenů, 87 s): 455 z 455 příkladů,
12 výpočtů po 3 000 náhodných vstupech, 0 rozdílů v hodnotě i v odmítnutí.

## Změna zadání během zkoušek

Uživatel upřesnil cíl: co jde deterministicky, dělá stroj, AI jen jako pojistka.
Proto přibyl stupeň 2 (`rozeber --ai`): AI zapíše jednodušeji jen místo, kterému
stroj nerozumí, a stroj výsledek porovná s původním kódem. Kritéria pro něj:

- S1 agent dostane přesně zadání, které mu dává nástroj, a pracuje v oddělené kopii,
- S2 výsledek se počítá jen tehdy, když ho stroj sám ověří proti původnímu programu,
- S3 druhý běh už AI nepotřebuje a dá stejný text.

Zkoušené metody: všechny tři, které poslední verze odmítla (R2, T3, T4).

| metoda | výsledek | čas AI | tokeny |
|---|---|---|---|
| T3 | prošlo; přepsané jedno místo (třídění → smyčka) | 85 s | 86 563 |
| R2 | prošlo; přepsaných víc míst (záznamy s `with`, text po znacích) | 344 s | 123 771 |
| T4 | neprošlo: vstupem jsou data jako text, stroj k nim neumí vyrobit platné vstupy | 264 s | 133 763 |

Popisy a komentáře (`--popis`), zadání od nástroje: N3 110 182 tokenů / 51 s,
R3 115 529 / 50 s, T1 102 055 / 49 s, M4 127 321 / 163 s.

## Konečná verze

Commit a3f412e (potom už jen dokumentace a úklid nepoužitých dovozů). Mutační
test 331 z 360, opakovatelnost 28 z 28 souborů ve třech čistých kopiích, slepá
kontrola T1 až T3 592 z 592 příkladů. Podrobně ve zprávě o výsledcích.
