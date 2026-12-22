# Opravy a rozšíření stávajících metod přes specifikaci – návrh

Stav: nástroj i pilot jsou hotové. Je to **cesta B** z README (od kódu ke
specifikaci a zpátky), rovnocenná s cestou A. Navazuje na produkční variantu
(`docs/produkcni-varianta.md`); všechno, co tam platí pro příjem,
schválení a vydání, platí i tady.

## 1. K čemu to je

Firma má kalkulační metody napsané v C#. Specifikace k nim buď nejsou, nebo
neodpovídají kódu. Přijde tiket: „u této smlouvy to počítá špatně“, nebo
„potřebujeme metodu rozšířit“. Dnes vývojář upraví kód a doufá, že nerozbil
nic jiného.

Tento postup dělá z tiketu **změnu specifikace**, ne změnu kódu:

1. ze stávajícího kódu se vytáhne specifikace toho, co kód dělá,
2. chyba se najde a opraví ve specifikaci,
3. stroj dokáže, že se oprava nedotkla ničeho mimo vymezenou oblast,
4. kód se ze specifikace vygeneruje znovu.

Vývojáři ani uživatelé helpdesku nemusí vidět Dafny. Vidí tiket, český návrh
změny a zprávu o dopadu.

## 2. Co postup zaručuje a co ne

| tvrzení | kdo ho drží |
|---|---|
| vytažená specifikace popisuje, co starý kód dělá | **měření**, ne důkaz: rozdílový test nového dokázaného kódu proti starému na náhodných vstupech, shoda musí být 100 % |
| nový kód dělá přesně to, co formální specifikace | stroj (důkaz, jako v produkční variantě) |
| oprava nezměnila výsledek ani platnost vstupu **mimo vymezenou oblast** | stroj: důkaz pro všechny vstupy, ne vzorek |
| vlastnosti „co musí vždy platit“ platí i po opravě | stroj |
| oprava uvnitř oblasti dělá to, co má | člověk: schvaluje český návrh změny a příklady se správnými hodnotami |
| oblast změny je vymezená rozumně (není „všechno“) | člověk: čte ji při schvalování; rozdílový test ukáže, kolika smluv se týká |
| chyba vůbec byla ve výpočtu | nikdo předem: postup umí skončit závěrem „výpočet odpovídá specifikaci, chyba je jinde“ |

Starý kód není v Dafny, takže o něm nejde nic dokázat. Proto je první krok
měření a teprve od chvíle, kdy metodu převezme specifikace, platí důkazy.

## 3. Role

- **Extraktor** (AI): čte starý kód, píše českou specifikaci toho, co kód
  dělá. Nic neopravuje. Podezřelá místa vypíše jako otázky.
- **Zpracovatel** (AI): běžný agent produkční varianty, píše Dafny a manifest.
- **Diagnostik** (AI): dostane tiket a specifikaci, najde pravidlo, které
  chování způsobuje, a navrhne změnu českého textu.
- **Matematik** (člověk): rozhodne, co je záměr a co chyba, dodá správnou
  hodnotu pro případ z tiketu, schválí návrh změny.
- **Schvalovatel** (člověk): čte změnu formální specifikace a vymezení
  oblasti, jako v produkční variantě.
- **Stroj**: důkazy, rozdílové testy, příjem z důvěryhodné základny.

Extraktor, zpracovatel a diagnostik jsou oddělení agenti. Žádný z nich
neschvaluje vlastní práci.

## 4. Smyčka

### A. Převzetí metody (jednou pro každou metodu, při prvním tiketu)

1. **Vymezení.** Vývojář určí metodu a napíše krátký adaptér: jak se stará
   metoda zavolá s jednotlivými vstupy (`rozdil/<Jednotka>.toml`). Načítání
   dat z requestu a katalogu zůstává ve starém kódu.
2. **Extrakce.** `specifikace/NN-nazev.md` sestaví stroj příkazem `rozeber`
   (návrh v `docs/strojova-extrakce.md`). Když některému místu nerozumí, smí ho
   s přepínačem `--ai` jednodušeji zapsat AI; teprve když nepomůže ani to,
   napíše celou specifikaci extraktor podle `docs/extrakce-specifikace.md`
   (`extrahuj`). Kontrolní příklady vždy počítá starý kód. Vrátí se i seznam
   podezřelých míst. Specifikace se nevydá, dokud se nespustila každá větev
   starého kódu, nebo dokud člověk nenapíše, proč na ní nezáleží.
3. **Zpracování.** `python pv.py zpracuj` + `prijmi`, beze změny proti
   produkční variantě.
4. **Charakterizační rozdílový test.** `python pv.py rozdil <Jednotka>`:
   nová dokázaná knihovna proti starému kódu na náhodných vstupech včetně
   neplatných. Musí vyjít nula rozdílů v hodnotách i v tom, co se odmítá.
   Každý rozdíl znamená nepřesnou extrakci; vrací se do kroku 2.
5. **Schválení** formální specifikace (`schval`) a náhrada: stará metoda
   volá dokázanou funkci. Od této chvíle se metoda mění jen přes specifikaci.

### B. Oprava nebo rozšíření (každý tiket)

1. **Tiket** musí obsahovat konkrétní vstupy a to, co je špatně. Správnou
   hodnotu dodá matematik, ne stěžovatel.
2. **Diagnóza.** Diagnostik podle `docs/oprava-chyby.md` najde pravidlo
   specifikace, které výsledek způsobuje. Možné závěry:
   - chyba je v pravidle X → návrh změny,
   - výpočet odpovídá specifikaci i očekávání → chyba je jinde (data,
     mapování requestu, navazující metoda),
   - tiket žádá chování, které odporuje jinému pravidlu nebo vlastnosti →
     vrací se s otázkou.
3. **Návrh změny** česky: které pravidlo, jak se mění, pro které vstupy se
   výsledek změní (oblast), nové kontrolní příklady. Schvaluje matematik.
4. **Otevření změny.** `python pv.py zmena <Jednotka>` uloží dosavadní
   formální specifikaci jako „předchozí“ (`formalni/<Nazev>Pred.dfy`).
   Tu agent nesmí měnit.
5. **Zapracování.** Zpracovatel upraví formální specifikaci, implementaci
   a manifest. Do manifestu doplní oddíl `zmena`: proti které předchozí
   funkci se porovnává, predikát oblasti a tvrzení, které shodu dokazuje.
6. **Příjem** `prijmi --uprava <Jednotka>`. Stroj navíc dokazuje:
   - mimo oblast je platnost vstupu stejná jako dřív,
   - mimo oblast je výsledek stejný jako dřív,
   - všechny vlastnosti platí dál.
7. **Dopad.** `python pv.py rozdil <Jednotka>` proti starému kódu: všechny
   rozdíly musí ležet uvnitř oblasti; zpráva řekne, kolika náhodných smluv se
   změna týká a o kolik.
8. **Schválení** a **vydání** jako v produkční variantě.

## 5. Nové části nástroje

| část | co dělá |
|---|---|
| `python pv.py rozeber` | specifikaci ze starého kódu sestaví stroj, AI jen s `--ai` (místo, kterému stroj nerozumí) a `--popis` (názvy); přidáno později, viz `docs/strojova-extrakce.md` |
| `python pv.py extrahuj`, `diagnostikuj`, `zapracuj` | pustí agenta pro daný krok v oddělené kopii a převezmou jen to, co ke kroku patří |
| `python pv.py rozdil <Jednotka>` | rozdílový test dokázané knihovny proti starému kódu podle `rozdil/<Jednotka>.toml`; hlásí rozdíly v hodnotách a v odmítání, u otevřené změny je dělí na „uvnitř oblasti“ a „mimo oblast“ |
| `python pv.py zmena <Jednotka>` | otevře změnu: uloží předchozí formální specifikaci jako modul `<Nazev>PredSpec` |
| oddíl `[vypocet.zmena]` v manifestu | `proti` (funkce z předchozí specifikace), `oblast` (predikát z nové), `dukaz` (tvrzení v `implementace/`) |
| brána | pro výpočet se změnou stroj vygeneruje větu „mimo oblast stejná platnost a stejný výsledek“ a spustitelný test oblasti pro zprávu o dopadu |
| příjem | soubor `formalni/*Pred.dfy` od agenta nikdy nepřevezme |
| schválení | u jednotky s otevřenou změnou vypíše oblast a připomene, že ji má člověk přečíst |

### Tvar oddílu `zmena`

```toml
[vypocet.zmena]
proti = "TarifBruttoARezervaPredSpec.Halere"
oblast = "TarifBruttoARezervaSpec.OblastZmeny(…parametry…)"
dukaz = "TarifBruttoARezerva.BezeZmenyMimoOblast"
```

Z toho stroj vygeneruje (zjednodušeně):

```
tvrzení ZmenaVypoctu(vstupy)
  předpoklad: !Oblast(vstupy)
  zaručuje:   PlatnyVstup(vstupy) ⇔ PredchoziPlatnyVstup(vstupy)
  zaručuje:   PlatnyVstup(vstupy) ⇒ Nova(vstupy) == Predchozi(vstupy)
```

Agent dodá jen důkaz; větu samotnou nenapíše ani neoslabí.

## 6. Čeho se postup netýká

- Chyby mimo výpočet (data katalogu, mapování requestu, řetězení metod).
  Postup je umí vyloučit, ne opravit.
- Chování starého kódu, které se nedá zapsat přesně (výpočty v `double`).
  Tam charakterizační test nevyjde na 100 % a rozdíly musí vědomě přijmout
  člověk.
- Oblast změny je tak dobrá, jak ji agent vymezí a člověk přečte. Oblast
  „všechny vstupy“ projde důkazem triviálně; proto ji zpráva o dopadu měří.

## 7. Pilot

Smyšlená „stará knihovna“ `stare/StaraKnihovna` s tarifní metodou: brutto
pojistné a zillmerovaná rezerva při zkrácené době placení, psaná běžným
stylem (request, response, načítání tabulky a katalogu uvnitř, `decimal`).
Je to obdoba specifikace 05, ale s vlastními pravidly a s jednou chybou,
kterou agenti předem neznají.

Kritéria byla sepsaná předem (`docs/testy/protokol-kriteria-predem-opravy.md`).
Výsledek: všechny kroky prošly napoprvé; podrobně a s výhradami ve
`docs/testy/opravy-vysledky.md`.
