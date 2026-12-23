# Jazyk vzorců: co čtečka umí přečíst

Vzorce ve specifikaci čte stroj (`pvlib/extrakce/cteni.py`) a počítá podle nich. Rozumí jen větám,
které jsou tady. Počítá přesně (zlomky, žádné zaokrouhlování, které není napsané).

## Oddíly souboru

Soubor `extrakce/NN-nazev-vzorec.md` má jen tyhle nadpisy, v tomhle pořadí. Co výpočet nepotřebuje, vynech.

```
## Co se počítá
### Data, která výpočet načítá
### Pevné tabulky v kódu
### Pomocné funkce
### Postup
### Čísla, která v kódu nejsou
## Vstupy a jejich rozsahy
## Nedosažitelné větve
```

`Co se počítá` jsou dvě až pět vět běžnou řečí. Ostatní oddíly čte stroj.

## Příklad celého souboru

<!-- příklad -->
````
## Co se počítá

Měsíční splátka zboží podle ceny, doby a skupiny zákazníka.

### Data, která výpočet načítá

`_sazby` – v kódu `Prodej.Kalkulace._sazby`.

### Pomocné funkce

`Sleva(cena; skupina)`

```
Sleva = cena · 0,05   když skupina = „VIP“ a cena ≥ 10 000
        500           když skupina = „STALY“
        0             jinak
```

### Postup

```
zaklad = cena − Sleva(cena; skupina)
mesicne = zaklad · _sazby[doba].Prirazka / 100 / 12,  zaokrouhleno na 2 desetinná místa, polovina směrem od nuly
dluh[0] = zaklad
Pro každé m = 1 … doba:
    splatka = menší z(dluh[m − 1]; zaokrouhleno(zaklad / doba; na celé číslo; nahoru))
    dluh[m] = dluh[m − 1] − splatka

Mesicne = mesicne
DluhPoMesicich v roce rok = dluh[rok]
```

## Vstupy a jejich rozsahy

| vstup | značka | rozsah |
|---|---|---|
| cena Kč | `cena` | číslo, s přesností na 0,01; ostře více než 0; nejvýše 500 000 včetně |
| doba | `doba` | celé číslo; viz další podmínky |
| skupina | `skupina` | text; jedna z hodnot `VIP`, `STALY`, `NOVY` (přesná shoda) |

Další podmínky:

- odmítne se, když _sazby nemá klíč doba
- odmítne se, když skupina = „NOVY“ a cena > 100 000
````

## Řádky postupu

Každá značka má v celém postupu (nebo v jednom kroku smyčky) jen jednu hodnotu; když se v kódu proměnná
mění, dej každé hodnotě vlastní jméno. Na pořadí řádků nezáleží. Hodnota se počítá, až když je potřeba.

| co | zápis |
|---|---|
| hodnota | `zaklad = cena · 2` |
| zaokrouhlená hodnota | `zaklad = cena / 3,  zaokrouhleno na 2 desetinná místa, polovina k sudé číslici` |
| větve | každá na svém řádku, před `když` a `jinak` aspoň tři mezery, poslední je `jinak`; viz `Sleva` v příkladu |
| zaokrouhlení výsledku větví | za větvemi řádek odsazený o dvě mezery: `  výsledek větví zaokrouhleno na celé číslo, dolů` |
| součet | `celkem = součet přes i = 1 … doba z ( splatka[i] · 2 )` |
| součet přes záznamy | `celkem = součet přes p z _pasma z ( p.Sazba )` |
| součin | `celkem = součin přes i = 1 … doba z ( 1 + urok[i] )` |
| smyčka | `Pro každé i = 1 … doba:` a pod ní řádky odsazené o čtyři mezery |
| smyčka přes záznamy | `Pro každé p z _pasma:` |
| posloupnost | začátek `stav[0] = vklad` před smyčkou, ve smyčce `stav[i] = stav[i − 1] · 2` |
| smyčka s neznámým koncem | `Postupně pro k = 1, 2, …, dokud na začátku kroku platí stav[k − 1] > 0:`, pod ní odsazené o dvě mezery `  konec_k je první k, pro které už se krok nedělá` a odsazené o čtyři mezery kroky |
| výsledek | `Jmeno = hodnota` (jméno výpočtu ze zadání) |
| výsledek, který je řada | `Jmeno v roce rok = stav[rok]`; `rok` je pořadí v řadě a začíná nulou, když zadání neříká jinak (od jedničky: `Jmeno v roce rok = stav[rok − 1]`). Nebo `Jmeno v roce rok = člen číslo rok (počítáno od 0) řady: rada` |

„Součet přes … z ( … )“, součin a smyčka musí stát na vlastním řádku; ve větvi nebo uprostřed výrazu použij jeho jméno,
nebo tvar s dvojtečkou z oddílu Tabulky: `(součet přes i = 1 … doba: splatka[i])`.

Větev, do které se za provozu nikdy nedojde, do vzorců nepiš (stroj by ji neměl jak ověřit); napiš ji
do posledního oddílu `Nedosažitelné větve` řádkem ``- `Soubor.cs:68`: proč se do ní nedá dojít``. Rozhodne o ní člověk.

Smyčku s neznámým koncem vždycky ukonči podmínkou `dokud`; hodnota po skončení je `stav[konec_k − 1]`.
Ve smyčce jde použít hodnoty zvenku; zvenku jde na hodnoty ze smyčky jen přes index (`stav[doba]`).

## Výrazy

| co | zápis |
|---|---|
| počty | `a + b`, `a − b`, `a · b`, `a / b`, `a ^ n`, závorky |
| čísla | `1 250,50`, `0,05`, `1/12` |
| texty, ano/ne, chybějící hodnota | `„VIP“`, `ano`, `ne`, `nic` |
| porovnání | `a < b`, `a ≤ b`, `a > b`, `a ≥ b`, `a = b`, `a ≠ b` |
| spojky | `a > 1 a b > 2`, `a > 1 nebo b > 2`; obojí v jedné větě musí mít závorky: `(a > 1 a b > 2) nebo c = 3` |
| zápor | `neplatí (a > 1 a b > 2)`, `ne prepinac` |
| volba uvnitř výrazu | `(když a > 1, pak b, jinak c) + 5` |
| menší, větší ze dvou | `menší z(a; b)`, `větší z(a; b)` |
| absolutní hodnota, znaménko | `absolutní hodnota(a)`, `znaménko(a)` |
| zaokrouhlení uvnitř výrazu | `zaokrouhleno(a / 3; na 2 desetinná místa; polovina směrem od nuly)` |
| useknutí k nule | `celá část(a / 12)` |
| zbytek po dělení | `zbytek(a : 12)` (znaménko jako operátor % v C#) |
| odmocnina, exponenciála, logaritmus | `odmocnina(a)`, `exp(a)`, `ln(a)` |

Zaokrouhlit jde `na celé číslo`, `na 1 desetinné místo`, `na 2 desetinná místa`, `na 5 desetinných míst`; směr je
`polovina k sudé číslici` (v C# `Math.Round` bez dalšího údaje), `polovina směrem od nuly`
(`MidpointRounding.AwayFromZero`), `useknutím k nule`, `dolů`, nebo `nahoru`. Na desítky: `zaokrouhleno(a / 10; na celé číslo; dolů) · 10`.

## Tabulky, řady a záznamy

| co | zápis |
|---|---|
| hodnota podle klíče, údaj záznamu | `_sazby[doba]`, `_sazby[doba].Prirazka` |
| prvek řady (od nuly) | `_pasma[0]` |
| je klíč v tabulce | `_sazby obsahuje klíč doba`, `_sazby nemá klíč doba` |
| počet | `počet záznamů _pasma`, `délka(rada)` |
| vybrané záznamy | `[záznamy p z _pasma, pro které p.Od ≤ cena]` |
| seřazené záznamy | `[záznamy p z _pasma, seřazené podle p.Od sestupně]`, `[záznamy p z _pasma, seřazené podle p.Od vzestupně, pak podle p.Do vzestupně]` |
| první, poslední | `první ze záznamů [záznamy p z _pasma, pro které p.Od ≤ cena]`, `poslední ze záznamů [záznamy p z _pasma, pro které p.Od ≤ cena]`, `(první ze záznamů [záznamy p z _pasma, pro které p.Od ≤ cena]).Sazba`, `poslední z _pasma` |
| existuje takový záznam | `pro některý záznam p z _pasma platí: p.Od > cena` |
| existuje takové číslo | `pro některé i = 1 … doba platí: stav[i] < 0` |
| součet, největší, nejmenší přes | `součet přes p z _pasma: p.Sazba`, `největší hodnota přes i = 1 … doba: stav[i]`, `nejmenší hodnota přes p z _pasma: p.Od` |
| součet, největší, nejmenší z řady | `součet(rada)`, `největší hodnota(rada)`, `nejmenší hodnota(rada)` |
| řada | `[1; 2; 3]`, `[]`, `[i · 2 pro každé i = 1 … 5]`, `řada délky 5 ze samých 0` |
| řada po úpravě | `rada doplněná o 5`, `[rada bez prvních 2]`, `[rada jen prvních 2]` |
| součet po skupinách | `[(součet přes q z [záznamy q z _pasma, pro které q.Kod = k]: q.Castka) pro každé k z kody]` |
| klíče a hodnoty tabulky | `první z klíčů _sazby`, `[záznamy h z hodnot _sazby, pro které h.Prirazka > 5]` |
| první, poslední záznam tabulky | `klíč(první záznam _sazby)`, `hodnota(poslední záznam _sazby).Prirazka` |
| záznam z tabulky, přes kterou se jde | `[záznamy z z _sazby, pro které klíč(z) > 5]`, `hodnota(z).Prirazka` |

## Texty a data

| co | zápis |
|---|---|
| úpravy textu | `velkými písmeny(kod)`, `malými písmeny(kod)`, `bez krajních mezer(kod)` |
| délka, část textu od pozice (od nuly) | `délka(kod)`, `část textu(kod; 2)`, `část textu(kod; 0; 3)` |
| obsah textu | `začíná na(kod; „A“)`, `končí na(kod; „A“)`, `obsahuje(kod; „A“)`, `samé číslice(kod)` |
| nahrazení, doplnění zleva | `kod s náhradou „-“ za „“`, `kod doplněný zleva znakem „0“ na délku 11` |
| místo v textu (od nuly, -1 = není), kód znaku | `pozice v textu(kod; „A“)`, `kód znaku(kod)`, `znaky textu kod` |
| je to celé číslo (jako `int.TryParse`) | `zapsané celé číslo(kod)` |
| text na číslo, spojení | `číslo(část textu(kod; 0; 3))`, `za sebou(kod; „-“; doba)` |
| rozdělení textu | `údaj č. 0 (od nuly) řádku kod děleného „;“`, `údaje řádku kod oddělené „;“` |
| datum ze vstupů | `datum(narozeniDen. narozeniMesic. narozeniRok)`; je to pořadové číslo dne |
| pevné datum | `datum(1. 7. 2021)` |
| rozdíl dat ve dnech, posun o dny | `datum(kDen. kMesic. kRok) − datum(odDen. odMesic. odRok)`, `den + 30` |
| části data | `rok dne(den)`, `měsíc dne(den)`, `den dne(den)`, `počet dní v měsíci(rok; mesic)` |
| den v týdnu (0 = neděle) | `zbytek(den : 7)` |

Datum na vstupu jsou tři čísla: `narozeniRok`, `narozeniMesic`, `narozeniDen`. Datum v datech programu je pořadové
číslo dne. Posun o měsíce (`AddMonths`) se zapisuje přes počet měsíců `m = rok · 12 + mesic − 1 + posun`: rok je
`celá část(m / 12)`, měsíc `zbytek(m : 12) + 1`, den `menší z(den; počet dní v měsíci(rok; mesic))`.

## Pomocné funkce

Nadpis funkce je `` `Jmeno(a; b)` ``, pod ním prázdný řádek a blok postupu, ve kterém je řádek `Jmeno = …`. Funkce vidí jen
své údaje, data programu a jiné funkce. Smí volat sama sebe, když se jednou zastaví.

## Data programu

Každý zdroj má řádek `` `značka` – v kódu `Prostor.Trida.pole`. `` Odkaž na pole, ve kterém program data drží,
i když jsou napsaná přímo v kódu; tabulku neopisuj. Metoda, která data čte ze souboru, má v závorce údaje:
`` `NactiSazbu(kod)` – v kódu `Prostor.Trida.NactiSazbu`. `` Záznamy mají údaje pojmenované jako veřejné vlastnosti v C#, pojmenované ntice jako jejich údaje. Hodnota výčtu (`enum`) je číslo.
Zkušební příkaz vypíše, jak každý zdroj dat vypadá.
Metodu, která něco počítá, takhle použít nejde; rozepiš ji.

Do oddílu `Pevné tabulky v kódu` patří jen hodnoty, které v žádném poli nejsou (třeba větve `switch`):

```
`Koeficient`:

| klíč | hodnota |
|---|---|
| „A“ | 1,5 |
| „B“ | 2 |
```

## Vstupy a jejich rozsahy

Tabulka má řádek pro každý vstup metody adaptéru (značka je jméno parametru). Ve sloupci rozsah jsou části oddělené středníkem:
`celé číslo`, `číslo, s přesností na 0,01`, `text`, `ano, nebo ne`, `nejméně 18 včetně`, `nejvýše 65 včetně`, `ostře více než 0`,
`ostře méně než 100`, `ne 5`, `viz další podmínky`, `nesmí být prázdný text`,
`` jedna z hodnot `A`, `B` (přesná shoda) ``, nebo místo přesné shody `(na velikosti písmen nezáleží)` či
`(na velikosti písmen nezáleží, krajní mezery se ignorují)`.

Když některou podmínku odmítá jen jeden z výpočtů, rozděl oddíl nadpisy ``Pro `Mesicne`, `DluhPoMesicich`:`` na vlastním řádku;
za každým je celá tabulka vstupů a podmínky pro uvedené výpočty.

Další podmínky jsou odrážky `- odmítne se, když …` nebo `` - musí platit `…` ``. Smí použít i značky z postupu. Hodnota, kterou nic
nepotřebuje, se nepočítá, takže ani neodmítne vstup; takovou kontrolu napiš jako podmínku. Patří sem všechno,
na čem program skončí výjimkou. Dělení nulou, chybějící klíč, index mimo řadu a datum, které neexistuje, odmítne čtečka sama.

## Čísla, která v kódu nejsou

Každé číslo (kromě 0 a 1) i každý text v uvozovkách musí být v původním kódu. Když to nejde, přiznej ho řádkem
``- `7`: dny v týdnu`` nebo `- „+“: znaménko, které přijme int.Parse`. Dostane se do poznámek a zkontroluje ho člověk.
