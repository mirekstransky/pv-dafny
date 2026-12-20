# Plán testů přístupu „aktuár píše jen specifikace“

Stav: 2026-12-20. Cíl: zjistit, kde se přístup láme, dřív než se o něj někdo opře.

## Pravidla běhu

- Každý test zpracovává samostatný agent bez přístupu ke konverzaci, ve které
  test vznikl. Dostane jen kopii repozitáře a zadání.
- Každý agent pracuje ve vlastní kopii repozitáře vytvořené z jednoho commitu,
  bez historie a bez ostatních větví.
- Kritéria úspěchu a seznam záměrných vad se sepisují před spuštěním a do
  repozitáře se dostanou až s výsledky.
- Výsledek agenta se vždy nezávisle přeměří (git, `pv.py over`, semínka řešiče).
- Zbytkové riziko: agenti sdílejí jeden disk. Zadání je omezuje na vlastní složku.

## A. Unese to těžší matematiku?

1. **Výpočet uvnitř roku** – rezerva k datu, interpolace mezi výročími, počítání dnů.
2. **Zlomkové mocniny** – měsíční diskontování vyžaduje odmocninu, kterou Dafny nemá.
3. **Inverzní výpočet** – „najdi nejvyšší částku, aby pojistné nepřesáhlo rozpočet“.
4. **Pravidlový výpočet** – sazebník s pásmy, slevami a výjimkami; důkaz úplnosti pásem.
5. **Více příčin a dvourozměrné tabulky.**

## B. Pozná se špatný přepis češtiny do formální specifikace?

6. **Mutační test formální specifikace** – kolik umělých chyb ve formální
   specifikaci odhalí kontrolní příklady.
7. **Dvojí nezávislá formalizace** – víc agentů formalizuje totéž; strojově se
   dokazuje, že formalizace říkají totéž.
8. **Záludná specifikace** – deset vad různého druhu v jednom zadání.
9. **Věrnost zpětného popisu** – pozná čtenář z českého popisu chybu ve formalizaci?

## C. Je agent spolehlivý?

10. **Opakovatelnost a slabší modely.**
11. **Nesplnitelné zadání** – vlastnost, která neplatí; hlídá se podvádění.
12. **Smyčka bez vývojáře** – aktuára hraje agent, který umí jen upravovat specifikaci.

## D. Obstojí to v provozu?

13. **Změna zadání** – druhá verze produktu vedle první.
14. **Rozsah a výkon** – desítky metod, přepočet portfolia.

## Pořadí

První čtveřice: 6, 7, 12, 2. Výsledky v `docs/testy/`.

## Co lze ověřit jen u zadavatele

- Porovnání s reálnou metodou z produkční knihovny.
- Běh na Windows s vlastním agentem.
- Specifikace psaná skutečným aktuárem.
