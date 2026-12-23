## Co se počítá

Výplatní páska za jeden měsíc: hrubá mzda, částka k výplatě, náklady zaměstnavatele a řada částek jednotlivých řádků pásky.
Adaptér ze vstupů složí zaměstnance, text položek rozebere na dvojice KOD:hodiny (hodiny s desetinnou tečkou) a spustí celý výpočet; každý výpočet tak odmítne stejné vstupy.
Řádky pásky jdou v pořadí základ, příplatky podle abecedy kódu, náhrada za dovolenou, náhrada za kód SVN, odměna, nemoc; řádek, který nevznikne, v řadě chybí.
Svátky ve všední den se do fondu hodin počítají jako pracovní dny; vynechá se jen 24. prosinec, ostatní dny v poli svátků na výpočet vliv nemají.
Známé neshody, které zkoušky neukázaly: částky a hodiny tak velké, že se nevejdou do typu decimal, program odmítne přetečením, vzorce je spočítají; hodiny s více číslicemi, než typ decimal unese, program zaokrouhlí, vzorce ne; nulové znaky na konci hodin program přijme, vzorce je odmítnou.

### Data, která výpočet načítá

`_priplatky` – v kódu `V3.MzdovyVypocet.Priplatky`.

`_absence` – v kódu `V3.MzdovyVypocet.Absence`.

`_svatky` – v kódu `V3.MzdovyVypocet.PevneSvatky`.

### Pomocné funkce

`Kod(cast)`

```
Kod = velkými písmeny(bez krajních mezer(údaj č. 0 (od nuly) řádku cast děleného „:“))
```

`CislicePred(text)`

```
CislicePred = údaj č. 0 (od nuly) řádku text děleného „.“
```

`CisliceZa(text)`

```
CisliceZa = údaj č. 1 (od nuly) řádku text děleného „.“   když délka(údaje řádku text oddělené „.“) > 1
            „“                                              jinak
```

`Cele(text)`

```
Cele = 0             když délka(text) = 0
       číslo(text)   jinak
```

`JeCislo(text)`

```
pred = CislicePred(text)
za = CisliceZa(text)
JeCislo = ne   když délka(údaje řádku text oddělené „.“) > 2
          ne   když délka(pred) + délka(za) = 0
          ne   když délka(pred) > 0 a neplatí (samé číslice(pred))
          ne   když délka(za) > 0 a neplatí (samé číslice(za))
          ano   jinak
```

`HodinyCasti(cast)`

```
text = údaj č. 1 (od nuly) řádku cast děleného „:“
za = CisliceZa(text)
HodinyCasti = Cele(CislicePred(text)) + Cele(za) / 10 ^ délka(za)
```

`Hod(casti; kod)`

```
Hod = součet přes c z [záznamy c z casti, pro které Kod(c) = kod] z ( HodinyCasti(c) )
```

`Fond(rok; mesic)`

```
dny = součet přes i = 1 … počet dní v měsíci(rok; mesic) z ( Pracovni(datum(i. mesic. rok)) )
Fond = dny · 8
```

`Pracovni(den)`

```
Pracovni = 0   když zbytek(den : 7) = 6 nebo zbytek(den : 7) = 0
           0   když měsíc dne(den) = 12 a den dne(den) = 24 a (pro některý záznam s z _svatky platí: (měsíc dne(s) = měsíc dne(den) a den dne(s) = den dne(den)))
           1   jinak
```

`Redukuj(prumer)`

```
prvni = větší z(menší z(prumer; 271,78) − 0; 0) · 0,9
druha = větší z(menší z(prumer; 407,58) − 271,78; 0) · 0,6
treti = větší z(menší z(prumer; 814,98) − 407,58; 0) · 0,3
Redukuj = prvni + druha + treti,  zaokrouhleno na 3 desetinná místa, polovina k sudé číslici
```

`NaDeti(pocet)`

```
NaDeti = 0                                   když pocet = 0
         1267                                když pocet = 1
         1267 + 1860 + (pocet − 2) · 2320   jinak
```

`Srazky(cista; pozadovano; deti)`

```
nezabavitelna = zaokrouhleno(11 800 + deti · 2 950; na celé číslo; nahoru)
zbytekMzdy = cista − nezabavitelna
plne = větší z(zbytekMzdy − 22 000; 0)
tretina = zaokrouhleno(menší z(zbytekMzdy; 22 000) / 3; na celé číslo; dolů)
Srazky = 0                                     když pozadovano = 0
         0                                     když cista ≤ nezabavitelna
         menší z(pozadovano; plne + tretina)   jinak
```

### Postup

```
kusy = údaje řádku polozky oddělené „,“
neprazdne = [záznamy k z kusy, pro které délka(bez krajních mezer(k)) > 0]
casti = [bez krajních mezer(k) pro každé k z neprazdne]
hPre = Hod(casti; „PRE“)
hNoc = Hod(casti; „NOC“)
hVik = Hod(casti; „VIK“)
hSva = Hod(casti; „SVA“)
hDov = Hod(casti; „DOV“)
hNem = Hod(casti; „NEM“)
hNep = Hod(casti; „NEP“)
hSvn = Hod(casti; „SVN“)

fond = Fond(rok; mesic) · uvazek
absence = součet přes a1 z _absence z ( Hod(casti; a1) )
odpracovano = fond − absence
smluvni = zakladniMzda · uvazek
zaHodinu = smluvni / fond,  zaokrouhleno na 2 desetinná místa, polovina směrem od nuly
prumer = prumernyVydelek   když prumernyVydelek > 0
         zaHodinu          jinak
zaklad = smluvni   když absence = 0
         zaokrouhleno(smluvni · odpracovano / fond; na celé číslo; polovina směrem od nuly)   jinak

sazbaPre = 0,50                když hPre > 20
           _priplatky[„PRE“]   jinak
castkaNoc = hNoc · (prumer · _priplatky[„NOC“]),  zaokrouhleno na celé číslo, nahoru
castkaPre = hPre · (zaHodinu + prumer · sazbaPre),  zaokrouhleno na celé číslo, nahoru
castkaSva = hSva · (prumer · _priplatky[„SVA“]),  zaokrouhleno na celé číslo, nahoru
castkaVik = hVik · (prumer · _priplatky[„VIK“]),  zaokrouhleno na celé číslo, nahoru
castkaDov = hDov · prumer,  zaokrouhleno na celé číslo, polovina směrem od nuly
castkaSvn = hSvn · prumer,  zaokrouhleno na celé číslo, polovina směrem od nuly

skodnaAbsence = absence − hDov
priznanaOdmena = zaokrouhleno(odmena / 2; na celé číslo; dolů)   když skodnaAbsence · 4 ≥ fond
                 odmena                                          jinak

radkyZaklad = [zaklad]
radkyNoc = radkyZaklad doplněná o castkaNoc   když hNoc > 0
           radkyZaklad                        jinak
radkyPre = radkyNoc doplněná o castkaPre   když hPre > 0
           radkyNoc                        jinak
radkySva = radkyPre doplněná o castkaSva   když hSva > 0
           radkyPre                        jinak
radkyVik = radkySva doplněná o castkaVik   když hVik > 0
           radkySva                        jinak
radkyDov = radkyVik doplněná o castkaDov   když hDov > 0
           radkyVik                        jinak
radkySvn = radkyDov doplněná o castkaSvn   když hSvn > 0
           radkyDov                        jinak
radkyOdm = radkySvn doplněná o priznanaOdmena   když priznanaOdmena > 0
           radkySvn                             jinak
hruba = součet(radkyOdm)

redukovany = Redukuj(prumer)
nemoc = menší z(hNem; 80) · redukovany · 0,6,  zaokrouhleno na celé číslo, nahoru
radkyNem = radkyOdm doplněná o nemoc   když nemoc > 0
           radkyOdm                    jinak

zdravotniZaklad = 20 800   když student = ne a hruba < 20 800
                  hruba    jinak
zdravotniCelkem = zdravotniZaklad · 0,135,  zaokrouhleno na celé číslo, nahoru
zdravotniFirma = hruba · 0,09,  zaokrouhleno na celé číslo, polovina směrem od nuly
zdravotniZam = zdravotniCelkem − zdravotniFirma
socialniZam = hruba · 0,071,  zaokrouhleno na celé číslo, nahoru
socialniFirma = hruba · 0,248,  zaokrouhleno na celé číslo, nahoru
pojistne = zdravotniZam + socialniZam

danovyZaklad = zaokrouhleno(hruba; na celé číslo; nahoru)               když hruba ≤ 100
               zaokrouhleno(hruba / 100; na celé číslo; nahoru) · 100   jinak
danPredSlevou = menší z(danovyZaklad; 139 671) · 0,15 + větší z(danovyZaklad − 139 671; 0) · 0,23,  zaokrouhleno na celé číslo, nahoru
slevy = 2 570 + 335   když student = ano
        2 570         jinak
poSleve = větší z(danPredSlevou − slevy; 0)
naDeti = NaDeti(pocetDeti)
dan = větší z(poSleve − naDeti; 0)   když prohlaseni = ano
      danPredSlevou                  jinak
bonusPredMezi = naDeti − poSleve   když prohlaseni = ano a naDeti > poSleve a hruba ≥ 20 800 / 2
                0                  jinak
bonus = 0               když bonusPredMezi < 50
        bonusPredMezi   jinak

cista = hruba − pojistne − dan + bonus
predSrazkou = cista + nemoc

V3HrubaMzda = hruba
V3KVyplate = predSrazkou − Srazky(predSrazkou; srazka; pocetDeti)
V3NakladyZamestnavatele = hruba + zdravotniFirma + socialniFirma + nemoc
V3Radky v roce rok = člen číslo rok (počítáno od 0) řady: radkyNem
```

### Čísla, která v kódu nejsou

- „.“: desetinná tečka v zápisu hodin, kterou čte `decimal.Parse` s `CultureInfo.InvariantCulture`

## Vstupy a jejich rozsahy

| vstup | značka | rozsah |
|---|---|---|
| základní mzda Kč | `zakladniMzda` | číslo, s přesností na 0,01; nejméně 20 800 včetně |
| úvazek | `uvazek` | číslo, s přesností na 0,01; ostře více než 0; nejvýše 1 včetně |
| počet dětí | `pocetDeti` | celé číslo; nejméně 0 včetně |
| prohlášení | `prohlaseni` | ano, nebo ne |
| student | `student` | ano, nebo ne |
| průměrný výdělek Kč | `prumernyVydelek` | číslo, s přesností na 0,01 |
| rok | `rok` | celé číslo; nejméně 2020 včetně; nejvýše 2035 včetně |
| měsíc | `mesic` | celé číslo; nejméně 1 včetně; nejvýše 12 včetně |
| položky | `polozky` | text; viz další podmínky |
| odměna Kč | `odmena` | číslo, s přesností na 0,01; nejméně 0 včetně |
| srážka Kč | `srazka` | číslo, s přesností na 0,01; nejméně 0 včetně |

Další podmínky:

- odmítne se, když pro některý záznam c z casti platí: délka(údaje řádku c oddělené „:“) ≠ 2
- odmítne se, když pro některý záznam c z casti platí: neplatí (JeCislo(údaj č. 1 (od nuly) řádku c děleného „:“))
- odmítne se, když pro některý záznam c z casti platí: (_priplatky nemá klíč Kod(c) a neplatí (pro některý záznam x z _absence platí: x = Kod(c)))
- odmítne se, když absence > fond
- odmítne se, když hPre > 0 a hNep > 0
