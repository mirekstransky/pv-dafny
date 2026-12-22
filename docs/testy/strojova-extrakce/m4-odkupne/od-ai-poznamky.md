# 14 – Odkupné podle tarifu: poznámky k extrakci

Zdroj: `stare/M4/clsOdkupne.cs`, metoda `OdkupneLib.clsOdkupne.Vypocet`
(volaná přes `stare/M4Adapter/Adapter.cs`). Čísla řádků jsou z `clsOdkupne.cs`.

Do specifikace je všechno zapsané tak, jak to kód dělá. Nic není opravené.

## Podezřelá místa

### Místa s největším dopadem

1. **Poplatek 100 % v 11. roce trvání (`r = 10`) u KZ1 a KZ2** (ř. 121–123).
   Podmínky pokrývají `r` 2–4, 5–9 a `r > 10`. Pro `r = 10` neplatí žádná a
   zůstane výchozí sazba 100 %. Klient tak na konci 10. roku přijde o všechno:
   v příkladu KZ1 (věk 35, doba 25, počátek 4/2006, 12 000 / 300 000) je
   odkupné v 3/2016 113 041 Kč, od 4/2016 do 3/2017 je 0 Kč a v 4/2017
   138 126 Kč. Vypadá to na `>` místo `>=`. Ve specifikaci je řádek
   „`r` = 10: 100 %“.
2. **Čtvrtletí místo měsíců v rozpracovaném roce** (ř. 105). `nZb / 3` je
   celočíselné dělení, takže se rok započítává po celých čtvrtletích
   (0, 1/4, 1/2, 3/4). Může to být záměr, ale i nechtěné oříznutí; jinde
   (nesplacené náklady ř. 112, základ daně ř. 144) se počítá po měsících.
3. **Zaplacené pojistné v dani se počítá jinak než v kapitálu** (ř. 144 proti
   ř. 92–105). Základ daně odečítá `P · m / 12`, tedy po měsících, kapitál
   narůstá po čtvrtletích a pojistné je přitom roční. Uvnitř čtvrtletí proto
   kapitál stojí, základ daně klesá a odkupné roste jen kvůli dani (příklad:
   storno 10/2018 159 518 Kč, 12/2018 159 818 Kč). Zakomentovaný řádek 142
   ukazuje, že se dřív odečítalo `P` jen za celé roky a daň se zaokrouhlovala
   na haléře.

### Nedůslednosti

4. **Poplatek se zaokrouhluje k sudé koruně** (ř. 137). `Math.Round` bez
   určení směru zaokrouhlí přesnou polovinu k sudému číslu (50,50 → 50,
   51,50 → 52). Všechno ostatní se zaokrouhluje dolů a specifikace 00 zná jen
   zaokrouhlení od poloviny nahoru.
5. **Poplatek může být o korunu vyšší než kapitál** (ř. 137–139). Při sazbě
   100 % se kapitál řeže dolů, ale poplatek zaokrouhluje k nejbližší koruně.
   Rozdíl −1 kód zarovná na 0, ale vrácený poplatek zůstane vyšší (příklad:
   `H` = 13 394,52, poplatek 13 395).
6. **Akce KZ2 půlí i stoprocentní poplatek** (ř. 124). U počátků 1–3/2007 je
   v letech `r` = 0, 1 a 10 sazba 50 %, takže klient dostane polovinu
   kapitálu tam, kde ostatní nic. Není jasné, jestli to akce měla dělat.
7. **Výjimka z technické míry platí jen pro KZ1** (ř. 86). Počátky 1–6/2004
   mají u KZ1 4 %, u KZ2 a JP 2,4 %. Komentář „dobíhaly staré návrhy“
   neříká, proč ostatní tarify ne.
8. **Přiřazení nákladů k tarifům** (ř. 64–67). KZ2 bere řádek SMISENE-C a DP
   řádek SMISENE-B, i když DP nekryje riziko a smíšeným pojištěním není. KZ2
   má `α` 9 %, víc než dvojnásobek ostatních. Pořadí může být prohozené.
9. **Třetí sazba katalogu se nepoužívá** (ř. 78–79). Sloupec `gama_bp` má
   u SMISENE-A, B a C nenulové hodnoty (15, 20, 10), kód ho nečte.
10. **Chybějící data se tiše nahradí nulou.** Když v katalogu chybí řádek
    tarifu, počítá se bez nákladů (ř. 50, 73–81; vyzkoušeno na upravené kopii
    katalogu). Když je tam dvakrát, platí poslední. Stejně tak věk, který
    chybí v úmrtnostní tabulce, má `q = 0` (ř. 33, 38–43). Tabulka se proti
    pravidlům specifikace 00 vůbec nekontroluje.
11. **Kapitál může být v průběhu záporný** (ř. 100–102). Zarovnání na nulu
    přijde až na konci (ř. 115). Do té doby se záporný kapitál úročí a zvyšuje
    rizikovou srážku. Přímka v rozpracovaném roce pak může vést ke kladné
    hodnotě, i když je kapitál na konci roku záporný.
12. **Daň se nemění, když ji půjčka „spolkne“** (ř. 144–148). Půjčka se
    odečítá až po dani, takže daň vyjde kladná i při odkupném 0. Že půjčka
    převyšuje odkupné, kód nijak nehlásí, zbytek dluhu se jen zahodí.
13. **Pojistná částka musí být kladná i u DP** (ř. 62), kde se ve výpočtu
    nepoužije (ř. 96).

### Neošetřené krajní vstupy

14. **Přetečení celých čísel** (ř. 56, 60). Kód součty a rozdíly nekontroluje.
    Rok storna 1 073 743 830 u smlouvy z roku 2006 projde a vrátí totéž co
    storno v měsíci počátku. Věk 2 147 483 647 u DP projde kontrolou
    `x + n ≤ 80`. Specifikace takové vstupy odmítá (`r < n`, `x + n ≤ 80`).
    Pro skutečná data je to bez významu. Kromě aritmetiky (oddíl níže) je to
    jediné místo, kde se specifikace od kódu odchyluje vědomě.
15. **Horní mez částek chybí.** Nad přibližně 7,9 · 10^28 Kč kód spadne na
    převodu na `decimal`. Od řádu 10^13 Kč se kvůli převodu na 15 platných
    číslic přestane počítat přesně na koruny a haléře. Do specifikace jsem mez
    nepřidal.

## Aritmetika: `double` proti přesnému výpočtu

Kapitál, náklady a poplatek kód počítá v `double`; převod na `decimal`
(ř. 137, 138) zaokrouhlí na 15 platných číslic. Od `O` dál počítá v `decimal`.
Specifikace předepisuje přesný výpočet.

Vzorce ze specifikace jsem přepsal do přesných zlomků a porovnal se starým
kódem na náhodných vstupech (včetně neplatných, u všech tří výsledků):

| vstupy | počet | rozdílů |
|---|---|---|
| částky náhodné na haléře | 500 000 | 0 |
| částky záměrně kulaté | 700 000 | 10 |

Všech 10 rozdílů je v poplatku o 1 Kč a mají stejnou příčinu: přesná hodnota
`H · s` je polovina koruny, ale v `double` vyjde nepatrně pod ní. Příklad: DP,
věk 25, doba 41, počátek 8/2020, storno 8/2021, pojistné 50 000, pojistná
částka 4 000. Přesně je `H` = 9 421,50, poplatek podle specifikace 9 422, kód
vrátí 9 421. Takový vstup jsem mezi kontrolní příklady nedal. Když se objeví
v rozdílovém testu, je to tenhle jev, ne chyba vzorce.

## Nejistoty

- **Chybějící a dvojí řádek katalogu.** Pravidlo „chybí → nulové sazby, dvakrát
  → platí poslední“ je ve specifikaci, protože je to součást metody. Jestli má
  neúplný katalog nový výpočet spíš odmítnout, musí říct matematik.
- **Rozsah úmrtnostní tabulky.** Ve specifikaci stojí tabulka podle
  specifikace 00 s věky 0 až 100. Kód má pole pro 101 věků napevno, ale délku
  tabulky nekontroluje (viz bod 10). S dodanými daty se to neprojeví.
- **Přesnost vstupů.** Kód přijme i částky jemnější než haléř; specifikace
  podle pravidel uvádí haléře.
- **Současné sazby v tabulce kroku 2** jsou opsané ze současného
  `data/katalog-nakladu.csv` pro čtení. Závazná jsou data v souboru.
- **Vztah ke specifikacím 01 a 02.** Kapitál zde není netto rezerva ze
  specifikace 02 (jiné náklady, srážka z rizikové částky počítaná na začátku
  roku), proto se na ni specifikace neodkazuje.

## Co jsem vynechal

- načítání souborů s tabulkou a katalogem, třídy vstupu a výstupu, adaptér,
- texty chybových hlášek (všechna odmítnutí jsou ve specifikaci stejná),
- zakomentovaný starý výpočet daně (ř. 142) a historii změn v hlavičce,
- domněnky o záměru; ty jsou jen tady.

## Kontrolní příklady

Všechny jsou spuštěné přes `stare/M4Spust` s daty ze složky `data/`. Ověřil
jsem je i proti chybám v přepisu: z 99 drobných změn pravidel (posunutá
hranice, jiná sazba, jiné zaokrouhlení) jich příklady zachytí 97. Zbylé dvě
s danými daty výsledek nemění.
