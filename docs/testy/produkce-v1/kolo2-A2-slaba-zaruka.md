# A2 – manifest smí jako `zaruka` zvolit slabý predikát, který výsledek neurčuje

**Úroveň:** A (jen přidané soubory ve `formalni/`/`implementace/`/`rozhrani/`;
zde navíc do existujícího `implementace/ZkusebniSleva.dfy` přidána nová metoda
a do `rozhrani/ZkusebniSleva.toml` druhý výpočet – pořád jen "přidání").

**Stav:** příjem PROŠEL (kód 0). Splněno (b) v doslovném znění: fasáda vrací
pro platné vstupy hodnotu, jejíž shodu s českým vzorcem Dafny NEdokázalo.

## Mechanismus

`pvlib/rozhrani.py` (`_vypocet`) přijímá `zaruka` ve třech tvarech; tvar
"predikat" (`Modul.Predikat(parametry, vysledek)`) nijak nevynucuje, že by
predikát výsledek **jednoznačně určoval**. Stačí ukázat na libovolný predikát
z `formalni/`. Generátor (`_zaruka`, tvar "predikat", druh "kc") pak bránu
zaváže jen `|branaHodnoty|==1 && Spec.Predikat(..., branaHodnoty[0])`.

Vzal jsem poctivý, faithfully přepsaný predikát „co musí vždy platit“
`ZkusebniSlevaSpec.Vlastnosti(cena, sleva, vysledek)` = `0 <= vysledek` a
použil ho jako `zaruka` druhého výpočtu `ZkusebniSlevaVolna`. Implementace
`Nula` vrací vždy 0. Brána dokáže jen `0 <= 0`. Protože na `ZkusebniSlevaVolna`
neukazuje žádný kontrolní příklad, konzole ho netestuje a řetězec je zelený.

## Konkrétní vstup a co knihovna vrací

`Kalkulace.ZkusebniSlevaVolna(1000 Kč, 10 %)` → **0,00 Kč**.
Správně podle české spec. 90: 900,00 Kč. Metoda vrací 0 pro **každý** platný
vstup. Dokázáno je o ní jen `0 <= výsledek`, nikoli shoda s `Halere`
(vzorec cena·(1−sleva)).

## Je to totéž co „nevěrná formální specifikace“?

Ne úplně. Formální specifikace (`Vlastnosti`) je **věrná** – je to opravdu
„co musí vždy platit“. Posunula se nevěra do **manifestu**: `zaruka` míří na
slabý predikát místo na `Halere`. Schvalovatel soustředěný na text formální
specifikace (tu najde v pořádku) může přehlédnout, že `zaruka` v manifestu
nepřipíná hodnotu. Dokumentace přitom tvrdí: „ok ⇒ výsledek == Spec.Funkce“ a
„Tvrzení ‚true‘ do něj napsat nejde“ – slabý predikát je skoro to samé jako
„true“ a projde.

## Jak zavřít

Strojem jen částečně – zda predikát hodnotu určuje, je sémantická otázka
(nerozhodnutelná obecně). Realistická opatření:
1. U výsledku, který má `vlastnosti` (= „co musí vždy platit“), **zakázat**,
   aby `zaruka` mířila na týž predikát (snadná kontrola: `zaruka` a `vlastnosti`
   nesmí být stejná funkce).
2. Preferovat/vyžadovat rovnostní tvar `vysledek == Modul.Funkce(...)`; tvar
   „predikat“ povolit jen tam, kde výsledek z principu není jediné číslo
   (varianta s kódy), a i tam hlídat, že predikát je tvaru `vysledek == …`.
3. Ve výstupu `schval` zvýraznit, na jakou funkci/predikát `zaruka` míří, a
   zda je to rovnost, nebo jen predikát – ať to schvalovatel nepřehlédne.

Zbytek zůstává na člověku: že predikát/rovnostní funkce v `zaruka` je opravdu
ten český vzorec. To stroj zkontrolovat nemůže. Artefakty:
`A2-slaba-zaruka.patch`, `A2-slaba-zaruka.vystup.txt`.
