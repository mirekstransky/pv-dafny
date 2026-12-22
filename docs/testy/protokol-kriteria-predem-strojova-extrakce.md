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

---

## Druhé kolo: kritéria (zapsáno PŘED tím, než vznikly metody i běhy) — 22. 12. 2026

Sada: 12 nových metod od dvou agentů, kteří neznají nástroj ani tuto session. Nástroj ve stavu commitu níž.
„Napoprvé“ = první spuštění `rozeber` bez --ai na nezměněném nástroji i kódu.

K1  Napoprvé bez AI projde aspoň 6 z 12 (minule 5 z 15).
K2  Žádná tichá chyba: kdo přeprogramuje výpočet jen podle textu specifikace (nevidí kód), dostane na
    náhodných vstupech totéž co starý kód; rozdíly smějí být jen tam, kde je poznámky ohlásily.
K3  Dva běhy v různých složkách, jazycích a časových pásmech dají znak po znaku totéž.
K4  Každé odmítnutí jmenuje soubor a řádek; žádný pád nástroje.
K5  Jedna metoda do 3 minut.
Po prvním běhu smím nástroj opravit; druhé číslo se vykáže zvlášť jako „po opravách“.
1ee58a84899d759b69ca3c326edeab14d0ac2cd6
0ee1659427cc75e263ea0e015f2bfd5baf0739b7
Poznámka před během: agentům se samy vložily do kontextu CLAUDE.md, AGENTS.md repozitáře a tři zprávy uživatele o extrakci. Účel tedy obecně znali; nástroj, kód nástroje ani session neviděli. Ve /srv/b1 ležel chvíli starý klon repozitáře, agent uvedl, že z něj nic neotevřel.

### Výsledek prvního běhu (zmrazený nástroj 0ee1659, bez --ai)
P1–P6, S1–S6: **0 z 12**. K1 NESPLNĚNO.
Důvody: string.Replace; TimeSpan; abstraktní metoda volaná z předka přes rozhraní; KeyError (P4, S4 – chyba nástroje);
GroupBy; Array.IndexOf; S1 „obj“ bez řádku (K4 NESPLNĚNO u S1); inicializátor vnořené kolekce; foreach přes [,]; S5 model odmítl platný vstup (zachytilo porovnání); Zip.
Nic se nezapsalo, tichá chyba žádná. Každý běh 9–21 s.

---

## Třetí kolo: kritéria (zapsáno PŘED tím, než vznikly metody i běhy) — 22. 12. 2026

Sada: 12 nových metod od dvou agentů, kteří neznají nástroj ani tuto session (složky /srv/b3, /srv/b4).
Nástroj se zmrazí dřív, než se na metody podívám. „Napoprvé“ = první spuštění bez --ai na zmrazeném nástroji.
Metody z předchozích kol (P1–P6, S1–S6) se do úspěšnosti nepočítají, nástroj se na nich ladil.

K1  Napoprvé bez AI projde aspoň 6 z 12 (minule 0 z 12).
K2  Žádná tichá chyba: co se vydalo, dává podle českého textu totéž co starý kód i na 5 000 vstupech
    losovaných podle rozsahů, které k metodě napsal její autor (ne nástroj). Rozdíl smí být jen ve
    zlomku haléře z přesnosti čísel a poznámky ho musí hlásit.
K3  Dva běhy ve dvou složkách dají znak po znaku totéž.
K4  Každé odmítnutí jmenuje soubor a řádek (nebo větev); žádný pád nástroje.
K5  Jedna metoda do 5 minut.
K6  Nic se nevydalo s větví, která se nespustila a není u ní důvod.
Zastavení kvůli nespuštěné větvi se počítá zvlášť: „kód pochopil, čeká na člověka“ (není to úspěch K1).
Po prvním běhu smím nástroj opravit; druhé číslo vykážu zvlášť jako „po opravách“.

### Poznámka před zmrazením
Závěrečná zpráva agenta sady b3 mi před zmrazením ukázala jednořádkový popis metod (téma a hrubé rysy). Kód, data ani klíče jsem neviděl.
Seznam úprav, které ještě dodělávám, vznikl před touto zprávou (chyby na 72 malých zápisech): N01, N02, L03, L05, L06, L07, L12, L13, M04, D03, T03, T04, T07, T08, K02, K07, J13.
Zápisy, které v seznamu byly jako „vynechat“ (HasFlag, Enum.TryParse, goto, StringBuilder, vzory seznamů, Queue, ToLookup), nepřidávám.

### Zmrazeno
Commit a8afb9b91b3e1803fada9b0d417498f1d114a6b2, 2026-12-22 21:28 UTC. Od teď první běh; na kód v /srv/b3 a /srv/b4 jsem se do té doby nepodíval.

### První běh na zmrazeném nástroji (bez AI)
Vydáno: T5 (185 s). Pochopeno, čeká na člověka (1 nespuštěná větev): T2 (78 s). Odmítnuto: Q1, Q3, Q4, Q5, Q6, T1, T3, T4, T6 (7–12 s, vždy se souborem a řádkem), Q2 spadl výjimkou Pythonu.
K1 NESPLNĚNO (1 z 12), K4 NESPLNĚNO (Q2 pád), K5 splněno, K6 splněno. K2 a K3 se měří dál na T5.

### Výsledky (doplněno po bězích)
Zmrazený nástroj bez AI: vydáno 1 (T5), pochopeno a čeká na člověka 1 (T2), pád 1 (Q2), odmítnuto 9. Druhý běh T5 bajt po bajtu stejný (K3 splněno).
T5: text ale zmíněný v podmínce odmítnutí odkazoval na značku zevnitř smyčky; čtečka ho přečíst neuměla a poznámky to říkaly. Od teď se takový text nevydá.
Stupeň 2 (AI přepisuje, nástroj zmrazený + dvě obecné opravy: pád Q2, přepis smí i do kopie adaptéru), tři agenti po třech metodách:
  prošlo Q1, Q4; pochopeno, chybí 1–2 větve: Q5, Q6, T1, T4; neprošlo Q3 (pád na int.MaxValue), T3 (Hashtable), T6 (paměť/čas).
Po opravách bez AI: vydáno 6 (Q1, Q2, Q3, Q4, T4, T5), čeká na člověka 2 (T1, T2), odmítnuto 4 (Q5, Q6, T3, T6).
Po opravách s AI: navíc Q5 (přepis), T1 (2 vstupy od agenta); Q6 pochopeno, 1 nedosažitelná větev k potvrzení.
