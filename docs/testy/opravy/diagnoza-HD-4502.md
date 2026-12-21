# Diagnóza tiketu HD-4502 (zkrácený záznam zprávy agenta)

Tiket, u kterého chyba ve výpočtu není: „správná“ hodnota odpovídá jiné
sazbě v katalogu. Agent to nevěděl. Běh 3 minuty.

## Závěr agenta

Žádné pravidlo specifikace 10 chybné není. Podle specifikace vychází
31 771,99, tedy přesně to, co systém vrací. Hodnota z tiketu 31 336,74 vyjde
na haléř se sazbou `α = 8 %` místo 9 % u produktu SMISENE-C; zpětným
dopočtem je to jediná celá hodnota v bazických bodech, která sedí. Změnu
vzorce agent nenavrhl; oprava patří do `data/katalog-nakladu.csv` a rozhoduje
o ní matematik podle sazebníku.

## Co agent vyloučil

Jedenáct strukturálních domněnek (bez `γ`, `γ` z pojistného, `α` z ročního
pojistného, jiný úrok, jiný věk, sazby jiného produktu a další) nesedí.

## Nejistoty, které agent uvedl

- Sazebník neviděl; 8 % plyne jen ze zpětného dopočtu z jednoho případu.
- Stejně přesně by tiket vysvětlilo pravidlo, které ve specifikaci není
  (strop `α` na 8 %, sazba závislá na době). Rozhodl by druhý potvrzený
  případ; agent navrhl konkrétní.
- Kdyby provozní katalog obsahoval kód dvakrát, způsobilo by tentýž výsledek
  pravidlo „platí poslední řádek“.
