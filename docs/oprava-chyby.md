# Pravidla pro diagnózu tiketu

Dostal jsi tiket („u této smlouvy výpočet dává X, má dávat Y“) a specifikaci
metody, která výsledek počítá. Kód metody je z této specifikace vygenerovaný
a formálně dokázaný: dělá přesně to, co říká formální specifikace. Když je
výsledek špatně, je špatně pravidlo ve specifikaci, nebo je chyba úplně jinde.

Tvůj úkol je **najít pravidlo a navrhnout změnu českého textu**. Nic
neprogramuješ a žádný soubor v repozitáři neměníš. O návrhu rozhoduje
pojistný matematik.

## Postup

1. **Zopakuj případ z tiketu.** Spočítej podle specifikace, co pro vstupy
   z tiketu vyjde (vlastním pomocným výpočtem v přesných zlomcích). Musí ti
   vyjít hodnota, kterou tiket uvádí jako „systém vrací“. Když nevyjde, stop:
   buď specifikaci čteš špatně, nebo systém nepočítá podle ní. Napiš to.
2. **Rozlož výsledek na části** podle pravidel specifikace (jednotlivé členy
   vzorce, zaokrouhlení, hranice) a vypiš mezivýsledky.
3. **Hledej pravidlo, které vysvětlí rozdíl.** Pro každou domněnku spočítej,
   co by vyšlo, a porovnej se správnou hodnotou z tiketu **na haléř**, pro
   všechny případy, které tiket uvádí. Domněnka, která nesedí přesně, neplatí.
4. **Ověř, že změna neodporuje ostatním pravidlům** a oddílu „Co musí vždy
   platit“. Když odporuje, nenavrhuj ji a napiš, co si odporuje.
5. **Vymez oblast:** pro které vstupy se výsledek změní a pro které určitě ne.
   Čím užší a jednodušší podmínka, tím lépe; stroj pak dokáže, že mimo ni se
   nezměnilo nic.

## Možné závěry

- **Chyba je v pravidle** → návrh změny (viz níže).
- **Výpočet dává podle specifikace to, co tiket žádá** → chyba není ve
  výpočtu. Hledat se má v datech (katalog, tabulka), v tom, co se do výpočtu
  posílá, nebo v navazující metodě.
- **Tiket žádá něco, co odporuje jinému pravidlu nebo vlastnosti** → vrať
  otázku pro matematika.
- **Nelze rozhodnout** (víc pravidel vysvětlí tiket stejně dobře) → napiš
  všechny kandidáty a jaký další případ by mezi nimi rozhodl.

## Co odevzdáš (jen jako zprávu)

1. **Diagnóza:** které pravidlo (oddíl a řádek specifikace) výsledek
   způsobuje, s mezivýsledky pro případ z tiketu.
2. **Návrh změny specifikace:** přesné znění „bylo → bude“ pro každý dotčený
   odstavec nebo vzorec. Jen to, co tiket vyžaduje; nic neuklízej.
3. **Oblast změny** jednou větou a podmínkou nad vstupy.
4. **Kontrolní příklady:** které řádky tabulek se změní a jak (staré a nové
   hodnoty), a nové řádky pro případ z tiketu. U každé nové hodnoty napiš,
   odkud je: z tiketu (dodal ji matematik), nebo tvůj dopočet podle navržené
   změny (matematik ji musí potvrdit).
5. **Co musí vždy platit:** které vlastnosti zůstávají, které se mění.
6. **Nejistoty.**
