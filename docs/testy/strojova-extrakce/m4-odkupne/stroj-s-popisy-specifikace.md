# 14 – Odkupné při stornu pojistné smlouvy podle tarifu

Autor: strojová extrakce z kódu stare/M4/clsOdkupne.cs
Stav: čeká na zpracování

Specifikace popisuje, co stávající kód dělá, ne co by dělat měl. Vzorce, rozsahy,
zaokrouhlení a příklady sestavil stroj z kódu; podezřelá místa jsou v
`extrakce/14-odkupne-tarif-poznamky.md`.

## Co se počítá

Klient předčasně ukončí (stornuje) pojistnou smlouvu a výpočet určí, kolik peněz dostane.
Rok po roce se sestaví kapitál smlouvy ze zaplaceného pojistného, srážek na náklady, ceny za riziko úmrtí a úroku; tarif JP má pojistné jednorázové, ostatní tarify (KZ1, KZ2, DP) roční.
Od kapitálu se odečtou dosud nesplacené pořizovací náklady, storno poplatek podle tarifu a počtu dokončených let, daň a nakonec půjčka.
`OdkupneTarif` je částka k výplatě, `OdkupnePoplatek` je stržený storno poplatek a `OdkupneDan` je stržená daň.
Co zkratky tarifů znamenají, z kódu nejde poznat.

## Vzorec

Značky jsou jména z kódu. Prázdný součet je 0, prázdný součin 1. Řady se indexují od nuly.
„Celá část“ znamená useknutí směrem k nule.

### Data, která výpočet načítá

`aQ` – úmrtnostní tabulka: počet úmrtí na sto tisíc osob podle věku – v kódu `OdkupneLib.clsOdkupne.aQ`. Kód, který data načítá, čte `umrtnostni-tabulka-ilustrativni.csv`, `katalog-nakladu.csv`.

Řada, 101 hodnot (index 0 … 100). Pro orientaci stav v době extrakce: [0] = 54; [50] = 424; [100] = 100 000.

Soubor `katalog-nakladu.csv`, který výpočet čte po řádcích.

Stav v době extrakce (závazný je soubor):

```
produkt;alfa_bp;beta_bp;gama_bp
SMISENE-A;350;500;15
SMISENE-B;400;300;20
BEZ-NAKLADU;0;0;0
SMISENE-C;900;500;10
```

### Postup

```
nMes = (rokStorna − rokPocatku) · 12 + mesicStorna − mesicPocatku
nR = celá část(nMes / 12)
nZb = nMes − nR · 12
sKat = „SMISENE-A“     když tarif = „KZ1“
       „SMISENE-C“     když tarif = „KZ2“
       „SMISENE-B“     když tarif = „DP“
       „BEZ-NAKLADU“   jinak
dAlfa_1[0] = 0
dBeta_1[0] = 0
Pro každé i = 0 … počet řádků souboru katalog-nakladu.csv − 1:
    dAlfa_2 = číslo(údaj č. 1 z (řádky souboru katalog-nakladu.csv)[i]) / 10 000
    dBeta_2 = číslo(údaj č. 2 z (řádky souboru katalog-nakladu.csv)[i]) / 10 000
    dAlfa_3 = dAlfa_2      když údaj č. 0 z (řádky souboru katalog-nakladu.csv)[i] = sKat
              dAlfa_1[i]   jinak
    dBeta_3 = dBeta_2      když údaj č. 0 z (řádky souboru katalog-nakladu.csv)[i] = sKat
              dBeta_1[i]   jinak
    dAlfa_1[i + 1] = dAlfa_3
    dBeta_1[i + 1] = dBeta_3
dUrok_1 = 0,024   když rokPocatku ≥ 2004
          0,04    jinak
dUrok_2 = 0,04      když tarif = „KZ1“ a rokPocatku = 2004 a mesicPocatku ≤ 6
          dUrok_1   jinak
dUrok_3 = 0,019     když rokPocatku ≥ 2013
          dUrok_2   jinak
dP = pojistneKc
dKap_1 = dP   když tarif ≠ „KZ1“ a tarif ≠ „KZ2“ a tarif ≠ „DP“
         0    jinak
dKap_5[0] = dKap_1
dKapP[0] = 0
Pro každé i = 0 … nR:
    dKap_6 = dKap_5[i] + dP · (1 − dBeta_1[počet řádků souboru katalog-nakladu.csv])
    dKap_7 = dKap_6      když tarif = „KZ1“ nebo tarif = „KZ2“ nebo tarif = „DP“
             dKap_5[i]   jinak
    dRiz_1 = pojistnaCastkaKc − dKap_7
    dRiz_2 = 0        když dRiz_1 < 0
             dRiz_1   jinak
    dKap_8 = dKap_7 − dRiz_2 · aQ[vek + i] / 100 000
    dKap_9 = dKap_8   když tarif ≠ „DP“
             dKap_7   jinak
    dKap_10 = dKap_9 · (1 + dUrok_3)
    dKap_5[i + 1] = dKap_10
    dKapP[i + 1] = dKap_5[i]
dKap_2 = dKapP[nR + 1] + (dKap_5[nR + 1] − dKapP[nR + 1]) · celá část(nZb / 3) · 0,25
dNakl_1 = dAlfa_1[počet řádků souboru katalog-nakladu.csv] · dP · (když pojistnaDoba > 25, pak 25, jinak pojistnaDoba)
dNakl_2 = dNakl_1 · (60 − nMes) / 60
dNakl_3 = dNakl_2   když nMes < 60
          0         jinak
dKap_3 = dKap_2 − dNakl_3
dKap_4 = 0        když dKap_3 < 0
         dKap_3   jinak
dStp_1 = 0,15 − (nR − 5) · 0,02
dStp_2 = 0,3      když nR ≥ 2 a nR < 5
         dStp_1   když nR ≥ 5 a nR < 10
         0        když nR > 10
         1        jinak
dStp_3 = dStp_2 / 2
dStp_4 = 0,1   když nR ≥ 3
         1     jinak
dStp_5 = (když tarif = „KZ2“ a rokPocatku = 2007 a mesicPocatku < 4, pak dStp_3, jinak dStp_2)   když tarif = „KZ1“ nebo tarif = „KZ2“
         (když nR ≥ 8, pak 0,02, jinak dStp_4)                          když tarif = „DP“
         0,01                                                           když nR > 0
         0,05                                                           jinak
mPopl = dKap_4 · dStp_5,  zaokrouhleno na celé číslo, polovina k sudé číslici
mOdk_1 = zaokrouhleno(dKap_4; na celé číslo; dolů) − mPopl
mOdk_2 = 0        když mOdk_1 < 0
         mOdk_1   jinak
mZakl = mOdk_2 − (když tarif ≠ „KZ1“ a tarif ≠ „KZ2“ a tarif ≠ „DP“, pak pojistneKc, jinak pojistneKc · nMes / 12)
mDan_1 = zaokrouhleno(mZakl; na celé číslo; dolů) · 0,15,  zaokrouhleno na celé číslo, dolů
mDan_2 = mDan_1   když mZakl > 0
         0        jinak
mOdk_3 = mOdk_2 − mDan_2 − pujckaKc
mOdk_4 = 0        když mOdk_3 < 0
         mOdk_3   jinak

OdkupneTarif = mOdk_4
OdkupnePoplatek = mPopl
OdkupneDan = mDan_2
```

Význam značek:

| značka | význam |
|---|---|
| `nMes` | počet měsíců od počátku do storna |
| `nR` | počet dokončených pojistných roků |
| `nZb` | měsíce navíc v rozpracovaném pojistném roce |
| `dUrok_1` | technická úroková míra podle roku počátku, před výjimkou a pozdější změnou |
| `dUrok_2` | technická úroková míra po výjimce pro staré návrhy KZ1 |
| `dUrok_3` | technická úroková míra, se kterou se opravdu počítá |
| `dP` | pojistné: roční, u JP jednorázové |
| `dKap_1` | kapitál na počátku smlouvy: u JP celé pojistné, jinak nic |
| `dKap_2` | kapitál při stornu, včetně části rozpracovaného roku po celých čtvrtletích |
| `dKap_3` | kapitál po odečtení nesplacených pořizovacích nákladů |
| `dKap_4` | tentýž kapitál, nejméně nula; počítá se z něj poplatek i odkupné |
| `dKap_5` | kapitál na začátku pojistného roku, před připsáním pojistného |
| `dKap_6` | kapitál po připsání ročního pojistného bez srážky na náklady |
| `dKap_7` | kapitál po připsání pojistného; u JP se v průběhu nic nepřipisuje |
| `dKap_8` | kapitál po odečtení ceny za riziko úmrtí v daném roce |
| `dKap_9` | kapitál po odečtení rizika; u DP se riziko neodečítá |
| `dKap_10` | kapitál na konci pojistného roku, po připsání úroku |
| `dNakl_1` | pořizovací náklady smlouvy celkem |
| `dNakl_2` | dosud nesplacená část pořizovacích nákladů |
| `dNakl_3` | odečítané pořizovací náklady; po skončení doby splácení nula |
| `dStp_1` | sazba storno poplatku KZ1 a KZ2 ve středních letech, každý rok klesá |
| `dStp_2` | sazba storno poplatku KZ1 a KZ2 podle dokončených let, bez akce |
| `dStp_3` | sazba storno poplatku KZ2 v akci |
| `dStp_4` | sazba storno poplatku DP v dřívějších letech, před posledním snížením |
| `dStp_5` | použitá sazba storno poplatku podle tarifu, jako podíl z kapitálu |
| `mPopl` | storno poplatek |
| `mOdk_1` | kapitál po odečtení storno poplatku |
| `mOdk_2` | odkupné před daní a půjčkou, nejméně nula |
| `mOdk_3` | odkupné po odečtení daně a půjčky |
| `mOdk_4` | odkupné k výplatě, nejméně nula |
| `mZakl` | základ daně: o kolik odkupné před daní převyšuje zaplacené pojistné |
| `mDan_1` | daň vypočtená ze základu |
| `mDan_2` | výsledná daň; bez kladného základu nula |
| `dAlfa_1` | sazba pořizovacích nákladů nalezená v dosud přečtených řádcích katalogu |
| `dAlfa_2` | sazba pořizovacích nákladů na právě čteném řádku katalogu |
| `dAlfa_3` | sazba pořizovacích nákladů po přečtení řádku; změní se jen na řádku, který patří k tarifu |
| `dBeta_1` | sazba srážky z ročního pojistného nalezená v dosud přečtených řádcích katalogu |
| `dBeta_2` | sazba srážky z ročního pojistného na právě čteném řádku katalogu |
| `dBeta_3` | sazba srážky z ročního pojistného po přečtení řádku; změní se jen na řádku, který patří k tarifu |
| `dKapP` | předchozí hodnota kapitálu, tedy kapitál na začátku naposledy počítaného roku |
| `dRiz_1` | o kolik pojistná částka převyšuje kapitál |
| `dRiz_2` | částka v riziku: totéž, nejméně nula |
| `sCesta` | složka s datovými soubory |
| `aQ` | úmrtnostní tabulka: počet úmrtí na sto tisíc osob podle věku |

## Vstupy a jejich rozsahy

| vstup | značka | rozsah |
|---|---|---|
| kód tarifu | `tarif` | text; jedna z hodnot `KZ1`, `KZ2`, `DP`, `JP` (přesná shoda) |
| vstupní věk | `vek` | celé číslo; nejméně 15 včetně |
| pojistná doba v letech | `pojistnaDoba` | celé číslo; nejméně 5 včetně |
| rok počátku | `rokPocatku` | celé číslo; nejméně 1995 včetně |
| měsíc počátku | `mesicPocatku` | celé číslo; nejméně 1 včetně, nejvýše 12 včetně |
| rok storna | `rokStorna` | celé číslo; viz další podmínky |
| měsíc storna | `mesicStorna` | celé číslo; nejméně 1 včetně, nejvýše 12 včetně |
| roční (u JP jednorázové) pojistné Kč | `pojistneKc` | číslo, s přesností na 0,01 (haléře); ostře více než 0 |
| pojistná částka Kč | `pojistnaCastkaKc` | číslo, s přesností na 0,01 (haléře); ostře více než 0 |
| půjčka Kč | `pujckaKc` | číslo, s přesností na 0,01 (haléře); nejméně 0 včetně |

Další podmínky:

- musí platit `nMes ≥ 0`
- musí platit `vek + pojistnaDoba ≤ 80`
- odmítne se, když nR ≥ pojistnaDoba
- odmítne se, když tarif = „DP“ a rokPocatku < 2011
- odmítne se, když tarif = „DP“ a pujckaKc > 0

Vstup, který některou podmínku nesplňuje, výpočet odmítne a nic nespočítá.

## Zaokrouhlení

- `mPopl`: na celé číslo, polovina k sudé číslici.
- uvnitř výpočtu `mOdk_1` se zaokrouhlí jen `dKap_4`: na celé číslo, dolů. Dál se počítá ze zaokrouhlené hodnoty.
- `mDan_1`: na celé číslo, dolů. Dál se počítá ze zaokrouhlené hodnoty.
- uvnitř výpočtu `mDan_1` se zaokrouhlí jen `mZakl`: na celé číslo, dolů. Dál se počítá ze zaokrouhlené hodnoty.
- Nikde jinde se nezaokrouhluje; všechno ostatní se počítá přesně.

## Co musí vždy platit

- `OdkupneTarif` není nikdy záporné.
- `OdkupneDan` není nikdy záporné.

## Kontrolní příklady

Očekávané hodnoty spočítal stávající kód. Příklady jsou z obou stran každé hranice a pro každou
větev výpočtu, kterou se podařilo vyvolat.

Výpočet: `OdkupneTarif`

| kód tarifu | vstupní věk | pojistná doba v letech | rok počátku | měsíc počátku | rok storna | měsíc storna | roční (u JP jednorázové) pojistné Kč | pojistná částka Kč | půjčka Kč | očekáváno Kč |
|---|---|---|---|---|---|---|---|---|---|---|
| KZ2 | 38 | 28 | 2006 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 2 053 108,00 |
| KZ1 | 19 | 58 | 1995 | 10 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 107 576,21 |
| JP | 15 | 31 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 9 793,99 |
| DP | 15 | 5 | 2026 | 8 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | 0,00 |
| KZ2 | 36 | 22 | 2000 | 7 | 2003 | 5 | 440 000,00 | 570 380,89 | 200 000,00 | 403 183,00 |
| KZ1 | 16 | 21 | 2004 | 2 | 2004 | 7 | 610 000,00 | 3 565,83 | 106 754,50 | 0,00 |
| JP | 71 | 7 | 2034 | 2 | 2034 | 8 | 730 000,00 | 508 951,54 | 340 000,00 | 360 088,00 |
| DP | 45 | 24 | 2027 | 3 | 2030 | 7 | 630 000,00 | 350 000,00 | 0,00 | 1 680 276,00 |
| KZ2 | 15 | 8 | 2007 | 1 | 2007 | 8 | 130 000,00 | 180 000,00 | 410 000,00 | 0,00 |
| DP | 64 | 11 | 2016 | 4 | 2027 | 2 | 527 737,31 | 599 298,45 | 0,00 | 5 987 120,00 |
| KZ2 | 38 | 28 | 2006 | 1 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 2 124 029,00 |
| KZ1 | 19 | 58 | 1995 | 12 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 82 101,21 |
| JP | 15 | 31 | 1997 | 3 | 2001 | 1 | 10 000,00 | 603 720,50 | 0,01 | 9 825,99 |
| DP | 15 | 5 | 2026 | 8 | 2028 | 12 | 83 259,98 | 880 000,00 | 0,00 | 0,00 |
| KZ1 | 19 | 58 | 1995 | 10 | 1996 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 0,00 |
| JP | 15 | 31 | 2001 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 9 495,99 |
| KZ1 | 15 | 58 | 1995 | 10 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 107 804,21 |
| JP | 15 | 5 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 9 793,99 |
| DP | 75 | 5 | 2026 | 8 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | 0,00 |
| KZ2 | 38 | 42 | 2006 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 2 053 108,00 |
| KZ1 | 19 | 58 | 1995 | 10 | 2001 | 1 | 0,01 | 880 000,00 | 370 619,79 | 0,00 |
| JP | 15 | 31 | 1997 | 3 | 2001 | 10 | 10 000,00 | 0,01 | 0,01 | 11 541,99 |
| KZ2 | 38 | 28 | 2003 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 2 965 182,00 |
| KZ2 | 38 | 28 | 2004 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 2 341 377,00 |
| DP | 15 | 5 | 2026 | 5 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | 0,00 |
| DP | 15 | 5 | 2026 | 6 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | 0,00 |
| KZ2 | 38 | 28 | 2012 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 1 257 892,00 |
| KZ2 | 38 | 28 | 2013 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 1 102 492,00 |
| JP | 15 | 25 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 9 793,99 |
| JP | 15 | 26 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 9 793,99 |
| KZ1 | 19 | 58 | 1995 | 10 | 2000 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 0,00 |
| JP | 15 | 31 | 1996 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 9 736,99 |
| DP | 15 | 5 | 2026 | 4 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | 0,00 |
| KZ1 | 28 | 47 | 2007 | 1 | 2009 | 6 | 800 000,00 | 750 000,00 | 164 778,54 | 827 472,46 |
| KZ1 | 18 | 62 | 2004 | 6 | 2029 | 2 | 890 000,00 | 830 000,00 | 0,00 | 33 462 133,00 |
| KZ1 | 17 | 62 | 1995 | 5 | 2006 | 2 | 700 200,93 | 990 000,00 | 930 000,00 | 0,00 |
| KZ2 | 30 | 34 | 1995 | 1 | 1995 | 1 | 760 000,00 | 0,01 | 300 463,00 | 0,00 |
| JP | 18 | 7 | 2026 | 9 | 2028 | 6 | 782 978,24 | 111 582,36 | 135 071,37 | 663 338,63 |
| KZ1 | 68 | 12 | 2005 | 1 | 2011 | 7 | 750 000,00 | 741 739,63 | 388 597,99 | 4 021 196,01 |
| KZ1 | 24 | 51 | 2004 | 7 | 2009 | 9 | 310 000,00 | 390 000,00 | 740 000,00 | 604 600,00 |
| KZ2 | 38 | 28 | 2006 | 0 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | ODMÍTNOUT |
| KZ1 | 19 | 58 | 1995 | 13 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| JP | 15 | 31 | 1997 | 3 | 2001 | 0 | 10 000,00 | 603 720,50 | 0,01 | ODMÍTNOUT |
| DP | 15 | 5 | 2026 | 8 | 2028 | 13 | 83 259,98 | 880 000,00 | 0,00 | ODMÍTNOUT |
| KZ1 | 19 | 58 | 1994 | 10 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| KZ1 | 19 | 58 | 1995 | 10 | 1995 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| JP | 15 | 31 | 2002 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | ODMÍTNOUT |
| KZ1 | 14 | 58 | 1995 | 10 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| JP | 15 | 4 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | ODMÍTNOUT |
| DP | 76 | 5 | 2026 | 8 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | ODMÍTNOUT |
| KZ2 | 38 | 43 | 2006 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | ODMÍTNOUT |
| KZ1 | 19 | 58 | 1995 | 10 | 2001 | 1 | 0,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| JP | 15 | 31 | 1997 | 3 | 2001 | 10 | 10 000,00 | 0,00 | 0,01 | ODMÍTNOUT |
| DP | 15 | 5 | 2026 | 8 | 2028 | 6 | 83 259,98 | 880 000,00 | -0,01 | ODMÍTNOUT |
| KZ1 | 15 | 19 | 1998 | 6 | 2017 | 12 | 715 114,95 | 50 000,00 | 152 686,78 | ODMÍTNOUT |
| DP | 57 | 15 | 2032 | 3 | 2034 | 12 | 970 000,00 | 667 292,65 | 0,01 | ODMÍTNOUT |
| NEEXISTUJE | 76 | 60 | 2010 | 1 | 2029 | 13 | 581 148,43 | 1 009 918,93 | 1 000 000,00 | ODMÍTNOUT |

Výpočet: `OdkupnePoplatek`

| kód tarifu | vstupní věk | pojistná doba v letech | rok počátku | měsíc počátku | rok storna | měsíc storna | roční (u JP jednorázové) pojistné Kč | pojistná částka Kč | půjčka Kč | očekáváno Kč |
|---|---|---|---|---|---|---|---|---|---|---|
| KZ2 | 38 | 28 | 2006 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 0,00 |
| KZ1 | 19 | 58 | 1995 | 10 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 84 388,00 |
| JP | 15 | 31 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 99,00 |
| DP | 15 | 5 | 2026 | 8 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | 134 646,00 |
| KZ2 | 36 | 22 | 2000 | 7 | 2003 | 5 | 440 000,00 | 570 380,89 | 200 000,00 | 258 507,00 |
| KZ1 | 16 | 21 | 2004 | 2 | 2004 | 7 | 610 000,00 | 3 565,83 | 106 754,50 | 0,00 |
| JP | 71 | 7 | 2034 | 2 | 2034 | 8 | 730 000,00 | 508 951,54 | 340 000,00 | 36 847,00 |
| DP | 45 | 24 | 2027 | 3 | 2030 | 7 | 630 000,00 | 350 000,00 | 0,00 | 186 697,00 |
| KZ2 | 15 | 8 | 2007 | 1 | 2007 | 8 | 130 000,00 | 180 000,00 | 410 000,00 | 0,00 |
| DP | 64 | 11 | 2016 | 4 | 2027 | 2 | 527 737,31 | 599 298,45 | 0,00 | 123 158,00 |
| KZ2 | 38 | 28 | 2006 | 1 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 0,00 |
| KZ1 | 19 | 58 | 1995 | 12 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 79 892,00 |
| JP | 15 | 31 | 1997 | 3 | 2001 | 1 | 10 000,00 | 603 720,50 | 0,01 | 99,00 |
| DP | 15 | 5 | 2026 | 8 | 2028 | 12 | 83 259,98 | 880 000,00 | 0,00 | 178 639,00 |
| KZ1 | 19 | 58 | 1995 | 10 | 1996 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 0,00 |
| JP | 15 | 31 | 2001 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 500,00 |
| KZ1 | 15 | 58 | 1995 | 10 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 84 428,00 |
| JP | 15 | 5 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 99,00 |
| DP | 75 | 5 | 2026 | 8 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | 134 646,00 |
| KZ2 | 38 | 42 | 2006 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 0,00 |
| KZ1 | 19 | 58 | 1995 | 10 | 2001 | 1 | 0,01 | 880 000,00 | 370 619,79 | 0,00 |
| JP | 15 | 31 | 1997 | 3 | 2001 | 10 | 10 000,00 | 0,01 | 0,01 | 119,00 |
| KZ2 | 38 | 28 | 2003 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 0,00 |
| KZ2 | 38 | 28 | 2004 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 0,00 |
| KZ2 | 38 | 28 | 2012 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 0,00 |
| KZ2 | 38 | 28 | 2013 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 0,00 |
| JP | 15 | 25 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 99,00 |
| JP | 15 | 26 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 99,00 |
| KZ1 | 19 | 58 | 1995 | 10 | 2000 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 129 930,00 |
| JP | 15 | 31 | 1996 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 98,00 |
| JP | 16 | 21 | 2004 | 2 | 2004 | 7 | 610 000,00 | 3 565,83 | 106 754,50 | 30 683,00 |
| KZ1 | 15 | 46 | 2008 | 3 | 2009 | 1 | 295 882,33 | 208 422,58 | 510 000,00 | 128,00 |
| KZ1 | 42 | 11 | 2013 | 8 | 2014 | 10 | 180 098,54 | 220 000,00 | 996 310,75 | 121 070,00 |
| KZ1 | 17 | 62 | 1995 | 5 | 2006 | 2 | 700 200,93 | 990 000,00 | 930 000,00 | 9 073 489,00 |
| KZ2 | 15 | 9 | 2024 | 2 | 2025 | 1 | 760 000,00 | 80 000,00 | 450 880,29 | 49 048,00 |
| KZ2 | 71 | 7 | 2007 | 4 | 2008 | 9 | 413 527,64 | 220 000,00 | 817 008,77 | 318 556,00 |
| KZ2 | 30 | 34 | 1995 | 1 | 1995 | 1 | 760 000,00 | 0,01 | 300 463,00 | 0,00 |
| KZ1 | 17 | 44 | 2004 | 3 | 2005 | 12 | 530 000,00 | 680 000,00 | 150 000,00 | 630 511,00 |
| KZ1 | 68 | 12 | 2005 | 1 | 2011 | 7 | 750 000,00 | 741 739,63 | 388 597,99 | 658 935,00 |
| KZ2 | 71 | 7 | 2007 | 3 | 2008 | 9 | 413 527,64 | 220 000,00 | 817 008,77 | 212 941,00 |
| KZ1 | 46 | 5 | 2011 | 9 | 2011 | 12 | 370 000,00 | 336 388,25 | 790 000,00 | 28 472,00 |
| KZ1 | 24 | 51 | 2004 | 7 | 2009 | 9 | 310 000,00 | 390 000,00 | 740 000,00 | 237 282,00 |
| KZ1 | 15 | 26 | 1997 | 7 | 1998 | 6 | 31 748,88 | 898 552,37 | 820 000,00 | 392,00 |
| JP | 31 | 32 | 2003 | 10 | 2005 | 4 | 600 000,00 | 340 000,00 | 625 455,49 | 6 365,00 |
| KZ2 | 38 | 28 | 2006 | 0 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | ODMÍTNOUT |
| KZ1 | 19 | 58 | 1995 | 13 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| JP | 15 | 31 | 1997 | 3 | 2001 | 0 | 10 000,00 | 603 720,50 | 0,01 | ODMÍTNOUT |
| DP | 15 | 5 | 2026 | 8 | 2028 | 13 | 83 259,98 | 880 000,00 | 0,00 | ODMÍTNOUT |
| KZ1 | 19 | 58 | 1994 | 10 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| KZ1 | 19 | 58 | 1995 | 10 | 1995 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| JP | 15 | 31 | 2002 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | ODMÍTNOUT |
| KZ1 | 14 | 58 | 1995 | 10 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| JP | 15 | 4 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | ODMÍTNOUT |
| DP | 76 | 5 | 2026 | 8 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | ODMÍTNOUT |
| KZ2 | 38 | 43 | 2006 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | ODMÍTNOUT |
| KZ1 | 19 | 58 | 1995 | 10 | 2001 | 1 | 0,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| JP | 15 | 31 | 1997 | 3 | 2001 | 10 | 10 000,00 | 0,00 | 0,01 | ODMÍTNOUT |
| DP | 15 | 5 | 2026 | 8 | 2028 | 6 | 83 259,98 | 880 000,00 | -0,01 | ODMÍTNOUT |
| KZ1 | 15 | 19 | 1998 | 6 | 2017 | 12 | 715 114,95 | 50 000,00 | 152 686,78 | ODMÍTNOUT |
| DP | 57 | 15 | 2032 | 3 | 2034 | 12 | 970 000,00 | 667 292,65 | 0,01 | ODMÍTNOUT |
| NEEXISTUJE | 76 | 60 | 2010 | 1 | 2029 | 13 | 581 148,43 | 1 009 918,93 | 1 000 000,00 | ODMÍTNOUT |

Výpočet: `OdkupneDan`

| kód tarifu | vstupní věk | pojistná doba v letech | rok počátku | měsíc počátku | rok storna | měsíc storna | roční (u JP jednorázové) pojistné Kč | pojistná částka Kč | půjčka Kč | očekáváno Kč |
|---|---|---|---|---|---|---|---|---|---|---|
| KZ2 | 38 | 28 | 2006 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 54 380,00 |
| KZ1 | 19 | 58 | 1995 | 10 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 0,00 |
| JP | 15 | 31 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 0,00 |
| DP | 15 | 5 | 2026 | 8 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | 0,00 |
| KZ2 | 36 | 22 | 2000 | 7 | 2003 | 5 | 440 000,00 | 570 380,89 | 200 000,00 | 0,00 |
| KZ1 | 16 | 21 | 2004 | 2 | 2004 | 7 | 610 000,00 | 3 565,83 | 106 754,50 | 0,00 |
| JP | 71 | 7 | 2034 | 2 | 2034 | 8 | 730 000,00 | 508 951,54 | 340 000,00 | 0,00 |
| DP | 45 | 24 | 2027 | 3 | 2030 | 7 | 630 000,00 | 350 000,00 | 0,00 | 0,00 |
| KZ2 | 15 | 8 | 2007 | 1 | 2007 | 8 | 130 000,00 | 180 000,00 | 410 000,00 | 0,00 |
| DP | 64 | 11 | 2016 | 4 | 2027 | 2 | 527 737,31 | 599 298,45 | 0,00 | 47 640,00 |
| KZ2 | 38 | 28 | 2006 | 1 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 58 064,00 |
| KZ1 | 19 | 58 | 1995 | 12 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 0,00 |
| JP | 15 | 31 | 1997 | 3 | 2001 | 1 | 10 000,00 | 603 720,50 | 0,01 | 0,00 |
| DP | 15 | 5 | 2026 | 8 | 2028 | 12 | 83 259,98 | 880 000,00 | 0,00 | 0,00 |
| KZ1 | 19 | 58 | 1995 | 10 | 1996 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 0,00 |
| JP | 15 | 31 | 2001 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 0,00 |
| KZ1 | 15 | 58 | 1995 | 10 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 0,00 |
| JP | 15 | 5 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 0,00 |
| DP | 75 | 5 | 2026 | 8 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | 0,00 |
| KZ2 | 38 | 42 | 2006 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 54 380,00 |
| KZ1 | 19 | 58 | 1995 | 10 | 2001 | 1 | 0,01 | 880 000,00 | 370 619,79 | 0,00 |
| JP | 15 | 31 | 1997 | 3 | 2001 | 10 | 10 000,00 | 0,01 | 0,01 | 271,00 |
| KZ2 | 38 | 28 | 2003 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 162 346,00 |
| KZ2 | 38 | 28 | 2004 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 69 925,00 |
| DP | 15 | 5 | 2026 | 5 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | 0,00 |
| DP | 15 | 5 | 2026 | 6 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | 0,00 |
| KZ2 | 38 | 28 | 2012 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 20 023,00 |
| KZ2 | 38 | 28 | 2013 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | 10 262,00 |
| JP | 15 | 25 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 0,00 |
| JP | 15 | 26 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 0,00 |
| KZ1 | 19 | 58 | 1995 | 10 | 2000 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | 0,00 |
| JP | 15 | 31 | 1996 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | 0,00 |
| DP | 15 | 5 | 2026 | 4 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | 0,00 |
| KZ1 | 18 | 62 | 2004 | 6 | 2029 | 2 | 890 000,00 | 830 000,00 | 0,00 | 2 030 964,00 |
| KZ1 | 17 | 62 | 1995 | 5 | 2006 | 2 | 700 200,93 | 990 000,00 | 930 000,00 | 0,00 |
| JP | 42 | 9 | 2003 | 1 | 2003 | 11 | 946 106,60 | 360 000,00 | 385 659,68 | 0,00 |
| KZ2 | 30 | 34 | 1995 | 1 | 1995 | 1 | 760 000,00 | 0,01 | 300 463,00 | 0,00 |
| JP | 18 | 7 | 2026 | 9 | 2028 | 6 | 782 978,24 | 111 582,36 | 135 071,37 | 2 722,00 |
| KZ2 | 15 | 64 | 2000 | 5 | 2007 | 11 | 750 000,00 | 670 000,00 | 490 000,00 | 2 665,00 |
| KZ1 | 44 | 20 | 2004 | 7 | 2018 | 2 | 32 163,53 | 936 432,21 | 79 138,70 | 950,00 |
| KZ2 | 38 | 28 | 2006 | 0 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | ODMÍTNOUT |
| KZ1 | 19 | 58 | 1995 | 13 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| JP | 15 | 31 | 1997 | 3 | 2001 | 0 | 10 000,00 | 603 720,50 | 0,01 | ODMÍTNOUT |
| DP | 15 | 5 | 2026 | 8 | 2028 | 13 | 83 259,98 | 880 000,00 | 0,00 | ODMÍTNOUT |
| KZ1 | 19 | 58 | 1994 | 10 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| KZ1 | 19 | 58 | 1995 | 10 | 1995 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| JP | 15 | 31 | 2002 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | ODMÍTNOUT |
| KZ1 | 14 | 58 | 1995 | 10 | 2001 | 1 | 100 000,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| JP | 15 | 4 | 1997 | 3 | 2001 | 10 | 10 000,00 | 603 720,50 | 0,01 | ODMÍTNOUT |
| DP | 76 | 5 | 2026 | 8 | 2028 | 6 | 83 259,98 | 880 000,00 | 0,00 | ODMÍTNOUT |
| KZ2 | 38 | 43 | 2006 | 7 | 2024 | 11 | 100 088,38 | 133 526,96 | 90 000,00 | ODMÍTNOUT |
| KZ1 | 19 | 58 | 1995 | 10 | 2001 | 1 | 0,00 | 880 000,00 | 370 619,79 | ODMÍTNOUT |
| JP | 15 | 31 | 1997 | 3 | 2001 | 10 | 10 000,00 | 0,00 | 0,01 | ODMÍTNOUT |
| DP | 15 | 5 | 2026 | 8 | 2028 | 6 | 83 259,98 | 880 000,00 | -0,01 | ODMÍTNOUT |
| KZ1 | 15 | 19 | 1998 | 6 | 2017 | 12 | 715 114,95 | 50 000,00 | 152 686,78 | ODMÍTNOUT |
| DP | 57 | 15 | 2032 | 3 | 2034 | 12 | 970 000,00 | 667 292,65 | 0,01 | ODMÍTNOUT |
| NEEXISTUJE | 76 | 60 | 2010 | 1 | 2029 | 13 | 581 148,43 | 1 009 918,93 | 1 000 000,00 | ODMÍTNOUT |
