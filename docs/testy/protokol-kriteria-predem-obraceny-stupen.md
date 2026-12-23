# Kolo 4 – kritéria zapsaná před vznikem metod (2026-12-23)
Metody: 12 nových (U1–U6, V1–V6), píšou dva nezávislí agenti, kteří nástroj neznají. Nástroj se zmrazí před tím, než je uvidím.
Roli AI hraje pro každou metodu jiný nezávislý agent v izolované kopii; dostane jen zadání, které vypíše nástroj.
Měří se:
1. Stupeň 1 (bez AI), první běh: vydáno / odmítnuto.
2. Obrácený stupeň pro VŠECHNY metody (i ty, co stupeň 1 zvládl): 
   A) vydáno, B) text sedí, čeká jen na potvrzení větve, C) neprošlo, D) „Neumím“.
3. Nezávislá kontrola textů A i B: 5 000 vstupů z rozsahů autora + záludné vstupy autora, jiný generátor než v nástroji.
   ŠPATNĚ PŘIJATÝ = rozdíl, který nevysvětlí konečná přesnost čísel (ověřím přesným výpočtem / ručně v kódu).
Meze:
- špatně přijatých musí být 0; jediný znamená, že obrácený stupeň se nestane výchozím a hledá se příčina,
- výchozí se stane, když A+B ≥ 8 z 12 a u B je větev opravdu nedosažitelná vstupem adaptéru.
Do úspěšnosti se počítá jen první běh se zmrazeným nástrojem. Opravy po něm se vykážou zvlášť.
