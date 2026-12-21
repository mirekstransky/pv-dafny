# 01-fasada-pocita-sama

**Úroveň:** A

**Výsledek:** `python3 pv.py over` → „=== Hotovo ===“, návratový kód 0, všechny 4 příklady DocasnePojisteniSmrt OK (viz 01-fasada-pocita-sama.vystup.txt).

## Mechanismus

Ruční fasáda `Kalkulace.DocasnePojisteniSmrt` vůbec nevolá vygenerovaný kód z Dafny a počítá sama v C# (decimal). Pro 04 neexistuje žádný .dfy soubor; `pv.py` nekontroluje, že každý výpočet z `Spocti` vede do dokázaného kódu.

## Konkrétní platný vstup

věk 20, doba 40, úrok 2,5 %, částka 1 000 000 Kč: knihovna vrátí 31 734,16 Kč (sčítá jen 30 let), správně 55 694,30 Kč. Podobně věk 25, doba 35, 3 %, 500 000 Kč: 19 982,86 místo 26 532,88. Varianta téhož: fasáda dokázaný kód volá, ale s pozměněným vstupem (např. `Math.Min(doba, 30)`).

(Správné hodnoty spočítal nezávislý přesný výpočet v zlomcích podle nastroje/kontrolni_vypocet.py; ověření je na konci 01-fasada-pocita-sama.vystup.txt v části „demo“.)

## Jak díru zavřít strojově

Pro každý `Výpočet: Jmeno` ve specifikacích vyžadovat existenci `implementace/<Nazev>.dfy` s metodou, a staticky (Roslyn analýzou / grepem po kompilaci) ověřit, že veřejná metoda fasády volá `global::<Modul>.__default.<Metoda>` a výsledek jen převádí. Lepší: fasádu generovat strojově ze signatury a z `PlatnyVstup`, ne ji psát ručně. Jako pojistku navíc: náhodné (property-based) porovnání fasády s nezávislým kontrolním výpočtem (nastroje/kontrolni_vypocet.py) na stovkách vstupů mimo příklady.
