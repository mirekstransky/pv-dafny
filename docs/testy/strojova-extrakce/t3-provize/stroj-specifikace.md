# 43 – ProvizeZiskatelska

Autor: strojová extrakce z kódu stare/T3/ProvizniSluzba.cs
Stav: čeká na zpracování

Specifikace popisuje, co stávající kód dělá, ne co by dělat měl. Vzorce, rozsahy,
zaokrouhlení a příklady sestavil stroj z kódu; podezřelá místa jsou v
`extrakce/43-provize-poznamky.md`.
Části kódu stroj nerozuměl; zapsala ji jednodušeji AI a stroj ověřil, že se výsledek
neliší od původního kódu (co se změnilo, je v poznámkách).

## Co se počítá

Výpočty: `ProvizeZiskatelska`, `ProvizeVyplacena`, `ProvizeVratka`, `ProvizeNasledna`, `ProvizeSaldo`.

## Vzorec

Značky jsou jména z kódu. Prázdný součet je 0, prázdný součin 1. Řady se indexují od nuly.
„Celá část“ znamená useknutí směrem k nule.

### Data, která výpočet načítá

`_sazby` – v kódu `Provize.ProvizniSluzba._sazby`. Kód, který data načítá, čte `provizni-sazby.csv`.

Stav v době extrakce (závazný je zdroj dat, ne tato tabulka):

| index | Produkt | OdDoby | Promile | Odpovednost |
|---|---|---|---|---|
| 0 | ZIVOT | 5 | 22,5 | 60 |
| 1 | ZIVOT | 10 | 31 | 60 |
| 2 | ZIVOT | 20 | 38,5 | 60 |
| 3 | RIZIKO | 1 | 45 | 24 |
| 4 | RIZIKO | 10 | 52,5 | 36 |
| 5 | URAZ | 1 | 120 | 24 |
| 6 | INVEST | 10 | 27 | 60 |
| 7 | INVEST | 25 | 33 | 72 |

### Pevné tabulky v kódu

`Koeficienty`:

| klíč | hodnota |
|---|---|
| „TIPAR“ | 0,35 |
| „JUNIOR“ | 0,8 |
| „SENIOR“ | 1 |
| „MANAZER“ | 1,15 |

### Postup

```
nalezeno[0] = ne
nejvyssiOdDoby_1[0] = 0
Pro každé i = 0 … počet záznamů _sazby − 1:
    nejvyssiOdDoby_2 = (když neplatí (nalezeno[i]) nebo _sazby[i].OdDoby > nejvyssiOdDoby_1[i], pak _sazby[i].OdDoby, jinak nejvyssiOdDoby_1[i])   když _sazby[i].Produkt = produkt a _sazby[i].OdDoby ≤ pojistnaDoba
                       nejvyssiOdDoby_1[i]                                            jinak
    nalezeno[i + 1] = (_sazby[i].Produkt = produkt a _sazby[i].OdDoby ≤ pojistnaDoba) nebo nalezeno[i]
    nejvyssiOdDoby_1[i + 1] = nejvyssiOdDoby_2
sazba = první ze záznamů [záznamy i z _sazby, pro které i.Produkt = produkt a i.OdDoby = nejvyssiOdDoby_1[počet záznamů _sazby]]
zaklad = rocniPojistne · menší z(pojistnaDoba; 30)
provize_1 = zaklad · sazba.Promile / 1000,  zaokrouhleno na celé číslo, polovina k sudé číslici
k = Koeficienty[uroven]   když uroven = „TIPAR“ nebo uroven = „JUNIOR“ nebo uroven = „SENIOR“ nebo uroven = „MANAZER“
    0                     jinak
koeficient = k   když uroven = „TIPAR“ nebo uroven = „JUNIOR“ nebo uroven = „SENIOR“ nebo uroven = „MANAZER“
             1   jinak
provize_2 = provize_1 · koeficient
provize_3 = 60 000      když provize_2 > 60 000
            provize_2   jinak
provize_4 = provize_3 · 1,05
provize_5 = provize_3 · 1,1
provize_6 = provize_4   když smlouvyVMesici > 10
            provize_5   když smlouvyVMesici ≥ 25
            provize_3   jinak
ziskatelska = provize_6,  zaokrouhleno na celé číslo, dolů
zalohovyPodil = 1      když uroven = „TIPAR“
                0,6    když uroven = „JUNIOR“
                0,75   když uroven = „SENIOR“
                0,8    jinak
zaloha = ziskatelska · zalohovyPodil,  zaokrouhleno na celé číslo, polovina směrem od nuly
Vyplacena = ziskatelska   když zaplaceneMesice > 12
            zaloha        jinak
roky = celá část(zaplaceneMesice / 12)
procento = 0,08    když produkt = „URAZ“
           0,025   jinak
Nasledna = 0                                                              když uroven = „TIPAR“
           0                                                              když roky < 2
           (součet přes i = 0 … větší z(0; roky − 1) − 1: zaokrouhleno(rocniPojistne · (když i + 2 ≤ 5, pak procento, jinak procento / 2); na celé číslo; polovina k sudé číslici))   jinak
nezaslouzeno = (sazba.Odpovednost − zaplaceneMesice) / sazba.Odpovednost
vratka_1 = ziskatelska · nezaslouzeno,  zaokrouhleno na celé číslo, nahoru
Vratka = 0             když zaplaceneMesice ≥ sazba.Odpovednost
         ziskatelska   když zaplaceneMesice ≤ 2
         0             když vratka_1 < 500
         vratka_1      jinak
vratka_2 = Vratka   když storno
           0        jinak
Saldo = Vyplacena + Nasledna − vratka_2

ProvizeZiskatelska = ziskatelska
ProvizeVyplacena = Vyplacena
ProvizeVratka = vratka_2
ProvizeNasledna = Nasledna
ProvizeSaldo = Saldo
```

## Vstupy a jejich rozsahy

| vstup | značka | rozsah |
|---|---|---|
| produkt | `produkt` | text; viz další podmínky |
| uroven | `uroven` | text; viz další podmínky |
| roční pojistné | `rocniPojistne` | číslo, s přesností na 0,01; nejméně 1200 včetně, nejvýše 1 000 000 včetně |
| pojistná doba | `pojistnaDoba` | celé číslo; nejméně 1 včetně, nejvýše 50 včetně |
| zaplacene měsíce | `zaplaceneMesice` | celé číslo; nejméně 0 včetně |
| storno | `storno` | ano, nebo ne |
| smlouvy v mesici | `smlouvyVMesici` | celé číslo; nejméně 1 včetně, nejvýše 200 včetně |

Další podmínky:

- musí platit `zaplaceneMesice ≤ pojistnaDoba · 12`
- odmítne se, když bez krajních mezer(uroven) = „“
- odmítne se, když neplatí (nalezeno[počet záznamů _sazby])
- odmítne se, když počet záznamů [záznamy i z _sazby, pro které i.Produkt = produkt a i.OdDoby = nejvyssiOdDoby_1[počet záznamů _sazby]] = 0

Vstup, který některou podmínku nesplňuje, výpočet odmítne a nic nespočítá.

## Zaokrouhlení

- `provize_1`: na celé číslo, polovina k sudé číslici. Dál se počítá ze zaokrouhlené hodnoty.
- `ziskatelska`: na celé číslo, dolů.
- `zaloha`: na celé číslo, polovina směrem od nuly. Dál se počítá ze zaokrouhlené hodnoty.
- uvnitř výpočtu `Nasledna` se zaokrouhlí jen `rocniPojistne · (když i + 2 ≤ 5, pak procento, jinak procento / 2)`: na celé číslo, polovina k sudé číslici. Dál se počítá ze zaokrouhlené hodnoty.
- `vratka_1`: na celé číslo, nahoru. Dál se počítá ze zaokrouhlené hodnoty.
- Nikde jinde se nezaokrouhluje; všechno ostatní se počítá přesně.
- **Pozor:** stávající kód u `ProvizeVratka` nepočítá přesně (viz poznámky). Na 162 z 1652 zkoušených platných vstupů vrátil jinou hodnotu, než dává tato specifikace, nejvíc o 1. Příklady v tabulkách jsou jen ty, kde se shodují.
- **Pozor:** stávající kód u `ProvizeSaldo` nepočítá přesně (viz poznámky). Na 162 z 1652 zkoušených platných vstupů vrátil jinou hodnotu, než dává tato specifikace, nejvíc o 1. Příklady v tabulkách jsou jen ty, kde se shodují.

## Co musí vždy platit

- `ProvizeNasledna` není nikdy záporné.

## Kontrolní příklady

Očekávané hodnoty spočítal stávající kód. Příklady jsou z obou stran každé hranice a pro každou
větev výpočtu, kterou se podařilo vyvolat.

Výpočet: `ProvizeZiskatelska`

| produkt | uroven | roční pojistné | pojistná doba | zaplacene měsíce | storno | smlouvy v mesici | očekáváno Kč |
|---|---|---|---|---|---|---|---|
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 43 | 63 000,00 |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 102 | 63 000,00 |
| URAZ | JUNIOR | 999 999,99 | 50 | 3 | ano | 35 | 63 000,00 |
| RIZIKO | TIPAR | 11 846,88 | 9 | 105 | ano | 51 | 1 763,00 |
| ZIVOT | JUNIOR | 70 000 | 28 | 121 | ne | 72 | 63 000,00 |
| URAZ | MANAZER | 724 289,84 | 7 | 1 | ne | 35 | 63 000,00 |
| INVEST | JUNIOR | 300 000 | 49 | 10 | ano | 118 | 63 000,00 |
| URAZ | NEEXISTUJE | 280 000 | 44 | 11 | ne | 199 | 63 000,00 |
| RIZIKO |  TIPAR | 680 000 | 23 | 18 | ne | 119 | 63 000,00 |
| ZIVOT | tipar | 351 862,59 | 25 | 300 | ne | 47 | 63 000,00 |
| ZIVOT | MANAZER | 1200,01 | 33 | 4 | ano | 1 | 1 593,00 |
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 1 | 60 000,00 |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 200 | 63 000,00 |
| URAZ | JUNIOR | 999 999,99 | 50 | 0 | ano | 35 | 63 000,00 |
| URAZ | JUNIOR | 150 000 | 20 | 240 | ne | 85 | 63 000,00 |
| RIZIKO | SENIOR | 973 699,14 | 2 | 15 | ne | 43 | 63 000,00 |
| URAZ | JUNIOR | 999 999,99 | 1 | 3 | ano | 35 | 63 000,00 |
| URAZ | JUNIOR | 1200 | 20 | 238 | ne | 85 | 2 419,00 |
| RIZIKO | SENIOR | 1 000 000 | 36 | 15 | ne | 43 | 63 000,00 |
| URAZ | JUNIOR | 150 000 | 20 | 238 | ne | 10 | 60 000,00 |
| URAZ | JUNIOR | 150 000 | 20 | 238 | ne | 11 | 63 000,00 |
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 0 | ODMÍTNOUT |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 201 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 50 | -1 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 150 000 | 20 | 241 | ne | 85 | ODMÍTNOUT |
| RIZIKO | SENIOR | 973 699,14 | 1 | 15 | ne | 43 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 0 | 3 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 51 | 3 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 1199,99 | 20 | 238 | ne | 85 | ODMÍTNOUT |
| RIZIKO | SENIOR | 1 000 000,01 | 36 | 15 | ne | 43 | ODMÍTNOUT |
| NEEXISTUJE | JUNIOR | 183 511,49 | 51 | 22 | ne | -2 | ODMÍTNOUT |
| uraz | NEEXISTUJE | 990 000 | 39 | -2 | ano | 120 | ODMÍTNOUT |

Výpočet: `ProvizeVyplacena`

| produkt | uroven | roční pojistné | pojistná doba | zaplacene měsíce | storno | smlouvy v mesici | očekáváno Kč |
|---|---|---|---|---|---|---|---|
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 43 | 63 000,00 |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 102 | 63 000,00 |
| URAZ | JUNIOR | 999 999,99 | 50 | 3 | ano | 35 | 37 800,00 |
| RIZIKO | TIPAR | 11 846,88 | 9 | 105 | ano | 51 | 1 763,00 |
| ZIVOT | JUNIOR | 70 000 | 28 | 121 | ne | 72 | 63 000,00 |
| URAZ | MANAZER | 724 289,84 | 7 | 1 | ne | 35 | 50 400,00 |
| INVEST | JUNIOR | 300 000 | 49 | 10 | ano | 118 | 37 800,00 |
| URAZ | NEEXISTUJE | 280 000 | 44 | 11 | ne | 199 | 50 400,00 |
| RIZIKO |  TIPAR | 680 000 | 23 | 18 | ne | 119 | 63 000,00 |
| ZIVOT | tipar | 351 862,59 | 25 | 300 | ne | 47 | 63 000,00 |
| ZIVOT | SENIOR | 530 000 | 47 | 2 | ne | 3 | 45 000,00 |
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 1 | 60 000,00 |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 200 | 63 000,00 |
| URAZ | JUNIOR | 999 999,99 | 50 | 0 | ano | 35 | 37 800,00 |
| URAZ | JUNIOR | 150 000 | 20 | 240 | ne | 85 | 63 000,00 |
| RIZIKO | SENIOR | 973 699,14 | 2 | 15 | ne | 43 | 63 000,00 |
| URAZ | JUNIOR | 999 999,99 | 1 | 3 | ano | 35 | 37 800,00 |
| URAZ | JUNIOR | 1200 | 20 | 238 | ne | 85 | 2 419,00 |
| RIZIKO | SENIOR | 1 000 000 | 36 | 15 | ne | 43 | 63 000,00 |
| URAZ | JUNIOR | 150 000 | 20 | 238 | ne | 10 | 60 000,00 |
| URAZ | JUNIOR | 150 000 | 20 | 238 | ne | 11 | 63 000,00 |
| RIZIKO | SENIOR | 973 699,14 | 36 | 12 | ne | 43 | 47 250,00 |
| RIZIKO | SENIOR | 973 699,14 | 36 | 13 | ne | 43 | 63 000,00 |
| ZIVOT | MANAZER | 1200,01 | 33 | 4 | ano | 1 | 1 274,00 |
| URAZ | JUNIOR | 120 000 | 3 | 0 | ano | 99 | 21 773,00 |
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 0 | ODMÍTNOUT |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 201 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 50 | -1 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 150 000 | 20 | 241 | ne | 85 | ODMÍTNOUT |
| RIZIKO | SENIOR | 973 699,14 | 1 | 15 | ne | 43 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 0 | 3 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 51 | 3 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 1199,99 | 20 | 238 | ne | 85 | ODMÍTNOUT |
| RIZIKO | SENIOR | 1 000 000,01 | 36 | 15 | ne | 43 | ODMÍTNOUT |
| NEEXISTUJE | JUNIOR | 183 511,49 | 51 | 22 | ne | -2 | ODMÍTNOUT |
| uraz | NEEXISTUJE | 990 000 | 39 | -2 | ano | 120 | ODMÍTNOUT |

Výpočet: `ProvizeVratka`

| produkt | uroven | roční pojistné | pojistná doba | zaplacene měsíce | storno | smlouvy v mesici | očekáváno Kč |
|---|---|---|---|---|---|---|---|
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 43 | 0,00 |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 102 | 0,00 |
| URAZ | JUNIOR | 999 999,99 | 50 | 3 | ano | 35 | 55 125,00 |
| RIZIKO | TIPAR | 11 846,88 | 9 | 105 | ano | 51 | 0,00 |
| ZIVOT | JUNIOR | 70 000 | 28 | 121 | ne | 72 | 0,00 |
| URAZ | MANAZER | 724 289,84 | 7 | 1 | ne | 35 | 0,00 |
| INVEST | JUNIOR | 300 000 | 49 | 10 | ano | 118 | 54 250,00 |
| URAZ | NEEXISTUJE | 280 000 | 44 | 11 | ne | 199 | 0,00 |
| RIZIKO |  TIPAR | 680 000 | 23 | 18 | ne | 119 | 0,00 |
| ZIVOT | tipar | 351 862,59 | 25 | 300 | ne | 47 | 0,00 |
| URAZ | JUNIOR | 999 999,99 | 24 | 1 | ano | 4 | 60 000,00 |
| RIZIKO | TIPAR | 1200 | 3 | 3 | ano | 128 | 0,00 |
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 1 | 0,00 |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 200 | 0,00 |
| URAZ | JUNIOR | 999 999,99 | 50 | 0 | ano | 35 | 63 000,00 |
| URAZ | JUNIOR | 150 000 | 20 | 240 | ne | 85 | 0,00 |
| RIZIKO | SENIOR | 973 699,14 | 2 | 15 | ne | 43 | 0,00 |
| URAZ | JUNIOR | 999 999,99 | 1 | 3 | ano | 35 | 55 125,00 |
| URAZ | JUNIOR | 1200 | 20 | 238 | ne | 85 | 0,00 |
| RIZIKO | SENIOR | 1 000 000 | 36 | 15 | ne | 43 | 0,00 |
| URAZ | JUNIOR | 150 000 | 20 | 238 | ne | 10 | 0,00 |
| URAZ | JUNIOR | 150 000 | 20 | 238 | ne | 11 | 0,00 |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 2 | ano | 102 | 63 000,00 |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 3 | ano | 102 | 55 125,00 |
| RIZIKO | JUNIOR | 475 748,7 | 27 | 10 | ano | 10 | 43 334,00 |
| URAZ | TIPAR | 1230 | 17 | 11 | ano | 136 | 500,00 |
| INVEST | JUNIOR | 84 198,16 | 13 | 0 | ano | 160 | 24 825,00 |
| ZIVOT | MANAZER | 1200,01 | 33 | 4 | ano | 1 | 1 487,00 |
| ZIVOT | SENIOR | 40 000 | 7 | 3 | ano | 145 | 6 285,00 |
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 0 | ODMÍTNOUT |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 201 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 50 | -1 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 150 000 | 20 | 241 | ne | 85 | ODMÍTNOUT |
| RIZIKO | SENIOR | 973 699,14 | 1 | 15 | ne | 43 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 0 | 3 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 51 | 3 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 1199,99 | 20 | 238 | ne | 85 | ODMÍTNOUT |
| RIZIKO | SENIOR | 1 000 000,01 | 36 | 15 | ne | 43 | ODMÍTNOUT |
| NEEXISTUJE | JUNIOR | 183 511,49 | 51 | 22 | ne | -2 | ODMÍTNOUT |
| uraz | NEEXISTUJE | 990 000 | 39 | -2 | ano | 120 | ODMÍTNOUT |

Výpočet: `ProvizeNasledna`

| produkt | uroven | roční pojistné | pojistná doba | zaplacene měsíce | storno | smlouvy v mesici | očekáváno Kč |
|---|---|---|---|---|---|---|---|
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 43 | 0,00 |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 102 | 25 000,00 |
| URAZ | JUNIOR | 999 999,99 | 50 | 3 | ano | 35 | 0,00 |
| RIZIKO | TIPAR | 11 846,88 | 9 | 105 | ano | 51 | 0,00 |
| ZIVOT | JUNIOR | 70 000 | 28 | 121 | ne | 72 | 11 375,00 |
| URAZ | MANAZER | 724 289,84 | 7 | 1 | ne | 35 | 0,00 |
| INVEST | JUNIOR | 300 000 | 49 | 10 | ano | 118 | 0,00 |
| URAZ | NEEXISTUJE | 280 000 | 44 | 11 | ne | 199 | 0,00 |
| RIZIKO |  TIPAR | 680 000 | 23 | 18 | ne | 119 | 0,00 |
| ZIVOT | tipar | 351 862,59 | 25 | 300 | ne | 47 | 123 148,00 |
| URAZ | JUNIOR | 150 000 | 20 | 238 | ne | 85 | 132 000,00 |
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 1 | 0,00 |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 200 | 25 000,00 |
| URAZ | JUNIOR | 999 999,99 | 50 | 0 | ano | 35 | 0,00 |
| URAZ | JUNIOR | 150 000 | 20 | 240 | ne | 85 | 138 000,00 |
| RIZIKO | SENIOR | 973 699,14 | 2 | 15 | ne | 43 | 0,00 |
| URAZ | JUNIOR | 999 999,99 | 1 | 3 | ano | 35 | 0,00 |
| URAZ | JUNIOR | 1200 | 20 | 238 | ne | 85 | 1 056,00 |
| RIZIKO | SENIOR | 1 000 000 | 36 | 15 | ne | 43 | 0,00 |
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 0 | ODMÍTNOUT |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 201 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 50 | -1 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 150 000 | 20 | 241 | ne | 85 | ODMÍTNOUT |
| RIZIKO | SENIOR | 973 699,14 | 1 | 15 | ne | 43 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 0 | 3 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 51 | 3 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 1199,99 | 20 | 238 | ne | 85 | ODMÍTNOUT |
| RIZIKO | SENIOR | 1 000 000,01 | 36 | 15 | ne | 43 | ODMÍTNOUT |
| NEEXISTUJE | JUNIOR | 183 511,49 | 51 | 22 | ne | -2 | ODMÍTNOUT |
| uraz | NEEXISTUJE | 990 000 | 39 | -2 | ano | 120 | ODMÍTNOUT |

Výpočet: `ProvizeSaldo`

| produkt | uroven | roční pojistné | pojistná doba | zaplacene měsíce | storno | smlouvy v mesici | očekáváno Kč |
|---|---|---|---|---|---|---|---|
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 43 | 63 000,00 |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 102 | 88 000,00 |
| URAZ | JUNIOR | 999 999,99 | 50 | 3 | ano | 35 | -17 325,00 |
| RIZIKO | TIPAR | 11 846,88 | 9 | 105 | ano | 51 | 1 763,00 |
| ZIVOT | JUNIOR | 70 000 | 28 | 121 | ne | 72 | 74 375,00 |
| URAZ | MANAZER | 724 289,84 | 7 | 1 | ne | 35 | 50 400,00 |
| INVEST | JUNIOR | 300 000 | 49 | 10 | ano | 118 | -16 450,00 |
| URAZ | NEEXISTUJE | 280 000 | 44 | 11 | ne | 199 | 50 400,00 |
| RIZIKO |  TIPAR | 680 000 | 23 | 18 | ne | 119 | 63 000,00 |
| ZIVOT | tipar | 351 862,59 | 25 | 300 | ne | 47 | 186 148,00 |
| ZIVOT | SENIOR | 298 337,85 | 31 | 2 | ano | 1 | -15 000,00 |
| URAZ | JUNIOR | 150 000 | 20 | 238 | ne | 85 | 195 000,00 |
| RIZIKO | TIPAR | 1200 | 3 | 3 | ano | 128 | 59,00 |
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 1 | 60 000,00 |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 200 | 88 000,00 |
| URAZ | JUNIOR | 999 999,99 | 50 | 0 | ano | 35 | -25 200,00 |
| URAZ | JUNIOR | 150 000 | 20 | 240 | ne | 85 | 201 000,00 |
| RIZIKO | SENIOR | 973 699,14 | 2 | 15 | ne | 43 | 63 000,00 |
| URAZ | JUNIOR | 999 999,99 | 1 | 3 | ano | 35 | -17 325,00 |
| URAZ | JUNIOR | 1200 | 20 | 238 | ne | 85 | 3 475,00 |
| RIZIKO | SENIOR | 1 000 000 | 36 | 15 | ne | 43 | 63 000,00 |
| URAZ | JUNIOR | 150 000 | 20 | 238 | ne | 10 | 192 000,00 |
| URAZ | JUNIOR | 150 000 | 20 | 238 | ne | 11 | 195 000,00 |
| RIZIKO | SENIOR | 973 699,14 | 36 | 12 | ne | 43 | 47 250,00 |
| RIZIKO | SENIOR | 973 699,14 | 36 | 13 | ne | 43 | 63 000,00 |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 2 | ano | 102 | -25 200,00 |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 3 | ano | 102 | -17 325,00 |
| URAZ | TIPAR | 1230 | 17 | 11 | ano | 136 | 422,00 |
| INVEST | MANAZER | 1200 | 18 | 14 | ne | 35 | 703,00 |
| URAZ | JUNIOR | 120 000 | 3 | 0 | ano | 99 | -14 515,00 |
| ZIVOT | MANAZER | 1200,01 | 33 | 4 | ano | 1 | -213,00 |
| RIZIKO | SENIOR | 973 699,14 | 36 | 15 | ne | 0 | ODMÍTNOUT |
| RIZIKO | JUNIOR | 1 000 000 | 3 | 35 | ano | 201 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 50 | -1 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 150 000 | 20 | 241 | ne | 85 | ODMÍTNOUT |
| RIZIKO | SENIOR | 973 699,14 | 1 | 15 | ne | 43 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 0 | 3 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 999 999,99 | 51 | 3 | ano | 35 | ODMÍTNOUT |
| URAZ | JUNIOR | 1199,99 | 20 | 238 | ne | 85 | ODMÍTNOUT |
| RIZIKO | SENIOR | 1 000 000,01 | 36 | 15 | ne | 43 | ODMÍTNOUT |
| NEEXISTUJE | JUNIOR | 183 511,49 | 51 | 22 | ne | -2 | ODMÍTNOUT |
| uraz | NEEXISTUJE | 990 000 | 39 | -2 | ano | 120 | ODMÍTNOUT |
