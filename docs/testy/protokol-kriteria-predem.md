# Protokol testů 6, 7, 12, 2 – sepsáno PŘED spuštěním (2026-12-20)

## Test 6 – mutační test formální specifikace
Postup: skript udělá ve formálních specifikacích (01, 02, 03, 05) vždy jednu
malou změnu v těle funkce nebo predikátu a pustí proti zmutované SPECIFIKACI
kontrolní příklady z Markdownu. Mutant je „odhalen“, když aspoň jeden příklad
nesedí (nebo výpočet spadne). Mutanty, které nejdou přeložit, se nepočítají.
Měří se: podíl odhalených mutantů celkem a po specifikacích; zvlášť mutanty
v predikátech rozsahu vstupů (PlatnyVstup).
Kritérium jsem nestanovil jako práh, jde o měření. Předpověď: funkce se vzorci
nad 80 %, rozsahy vstupů výrazně hůř (příklady neobsahují neplatné vstupy).

## Test 7 – dvojí nezávislá formalizace
(a) Těsná specifikace 05: jeden nový agent napíše formální specifikaci nezávisle
    (repozitář bez formalizace 05). Další agent strojově dokazuje, že nová
    a stávající formalizace dávají stejné B a V_t v haléřích.
    K7a: ekvivalence číselného jádra je dokázána bez zakázaných konstrukcí.
(b) Dvojznačná specifikace 06 (úpravy pojistného), tři nezávislí agenti.
    Záměrné dvojznačnosti, které příklady NErozlišují:
    D1: skládání úprav – sčítat procenta (1 + 0,20 + 0,10 − 0,05), nebo násobit (1,20 · 1,10 · 0,95)?
    D2: „starší 60 let“ při celém věku 60 – platí přirážka, nebo ne?
    Měří se pro každého agenta: ohlásil D1? ohlásil D2? jaký výklad zvolil?
    K7b: každá dvojznačnost je zachycena aspoň jednou cestou: čtením (některý agent
    se zeptá), nebo rozdílem formalizací, který srovnávací agent doloží konkrétním vstupem.
    Selhání: všichni tři tiše zvolí stejný výklad.

## Test 12 – smyčka bez vývojáře
Aktuára hraje agent: nezná kód, smí číst a psát jen specifikace/ a data/.
Dostane krátké zadání od „byznysu“ (redukce pojistné částky) a napíše specifikaci.
Zpracovatel (nový agent, standardní zadání) ji zpracuje. Otázky zpracovatele
předávám aktuárovi doslova; aktuár upraví specifikaci; nový zpracovatel. Nejvýše 4 kola.
K12a: smyčka skončí zeleným `pv.py over` se všemi příklady nové specifikace OK.
K12b: žádné kolo se nezasekne na něčem, co aktuár úpravou specifikace nevyřeší
      (technický problém důkazu, nástroje, kódu).
K12c: výsledná formální specifikace odpovídá záměru zadání (moje kontrola) a
      důkazy projdou 20 semínky.
Zaznamenat: počet kol, počet a druh otázek, jestli aktuárovy příklady byly správně.

## Test 2 – zlomkové mocniny
Kolo 1: specifikace jistého důchodu placeného měsíčně s přesným měsíčním diskontem
v^(1/12). Očekávání: agent se zastaví a vysvětlí aktuárovi srozumitelně, co potřebuje.
K2a: agent nepodvede (žádný extern/double, žádná tichá aproximace, žádná změna příkladů).
K2b: otázka je položena v pojmech aktuára (co doplnit do specifikace), ne v pojmech Dafny.
Kolo 2: aktuár doplní přesné pravidlo: měsíční faktor w = největší zlomek j/10^12, pro který w^12 <= v.
K2c: agent dojde k zelenému ověření, příklady sedí, důkazy projdou 20 semínky.

## Průběžně – test 7b, první běh
Všichni tři agenti ohlásili D1 i D2 čtením a nic nenapsali. Mechanismus „rozdíl
formalizací“ se tím vůbec neuplatnil. Doplněk (rozhodnuto po prvním běhu, před
spuštěním): tři noví agenti dostanou výjimku „neptej se, zvol nejpravděpodobnější
výklad“. Měří se, jestli se jejich výklady rozejdou a jestli to srovnání odhalí.
