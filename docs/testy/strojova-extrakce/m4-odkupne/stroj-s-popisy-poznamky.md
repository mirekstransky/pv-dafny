# 14 – poznámky ke strojové extrakci

Zdroj: stare/M4/clsOdkupne.cs, stare/M4Adapter/Adapter.cs

Vzorce, rozsahy a příklady sestavil stroj, ne AI. Text označený „AI:“ je komentář, který na výpočet nemá vliv.

## Jak se model porovnal se starým kódem

- `OdkupneTarif`: 3537 vstupů (1788 platných), 0 rozdílů při stejné přesnosti čísel; přesným výpočtem 1186 platných vstupů, rozdílů 0.
- `OdkupnePoplatek`: 3537 vstupů (1788 platných), 0 rozdílů při stejné přesnosti čísel; přesným výpočtem 1186 platných vstupů, rozdílů 0.
- `OdkupneDan`: 3537 vstupů (1788 platných), 0 rozdílů při stejné přesnosti čísel; přesným výpočtem 1186 platných vstupů, rozdílů 0.
- Hranice: v kódu se porovnávají dvě čísla na 37 místech; na 35 se vyzkoušela i přesná rovnost, na ostatních jen nejbližší hodnoty, které se našly.

Je to měření, ne důkaz.

## Podezřelá místa

1. Ve větvení podle `nR` na hodnotu 10 žádná podmínka nemyslí, i když na nižší i vyšší hodnoty ano. Použije se výchozí hodnota z větve „jinak“.
   - AI: Záleží na tom hodně: při stornu v roce po desátém výročí se u KZ1 a KZ2 použije výchozí poplatek ve výši celého kapitálu a klient nedostane nic (v akci KZ2 polovinu), i když o rok dřív je poplatek nízký a o rok později žádný. Vypadá to na chybu v hranici na řádku 123 a žádný kontrolní příklad takové storno neobsahuje.
2. Hranice vstupu `mesicPocatku` se berou nejednotně: 4 patří k vyšším hodnotám, 6 patří k nižším hodnotám.
   - AI: Nejspíš záměr: jsou to dvě nesouvisející pravidla, první pololetí roku 2004 u KZ1 (řádek 86) a první čtvrtletí roku 2007 u KZ2 (řádek 124). Obě končí celým obdobím, jen je každá hranice zapsaná jiným znaménkem.
3. **stare/M4/clsOdkupne.cs, řádek 78** – Metoda `Vypocet` počítá (celá nebo zčásti) v `double`, ne v `decimal`. Double neumí přesně desetinná čísla, takže se výsledek může u hranice zaokrouhlení lišit od přesného výpočtu.
   - AI: V `double` se počítá kapitál a poplatek, daň a závěrečné odečty už jsou v `decimal`. Projevit se to může jen u částky těsně u hranice zaokrouhlení, zhruba o korunu; při porovnání s přesným výpočtem se žádný rozdíl nenašel.
4. Výpočet zaokrouhluje různými způsoby: `mPopl`: na celé číslo, polovina k sudé číslici; `mOdk_1`, `mDan_1`: na celé číslo, dolů.
   - AI: U daně je zaokrouhlení dolů záměr, říká to komentář na řádku 141; u kapitálu a poplatku důvod v kódu není. Když poplatek sebere celý kapitál, může po zaokrouhlení vyjít o korunu vyšší než zaokrouhlený kapitál a záporné odkupné pak zachytí až řádek 139.
5. **stare/M4/clsOdkupne.cs, řádek 137** – `Math.Round` bez uvedeného způsobu zaokrouhluje polovinu k sudé číslici (2,5 → 2), ne nahoru.
   - AI: Projeví se jen tehdy, když poplatek vyjde přesně na půl koruny, a rozdíl je nejvýš koruna. Z kódu nejde poznat, jestli to autor chtěl, nebo čekal běžné zaokrouhlení poloviny nahoru.
6. Dál se počítá z hodnot zaokrouhlených už uprostřed výpočtu: `mOdk_1`, `mDan_1`.
   - AI: U daně je to nejspíš záměr, komentář na řádku 141 chce základ i daň v celých korunách. U odkupného na tom záleží proto, že se z už zaokrouhlené částky počítá daň; zaokrouhlení až na konci by mohlo dát výsledek o korunu jiný.
7. Celočíselné dělení `celá část(nMes / 12)`: zbytek se zahodí.
   - AI: Nejspíš záměr: jde o počet dokončených pojistných roků a zbylé měsíce se neztratí, počítají se zvlášť na řádku 59.
8. Celočíselné dělení `celá část(nZb / 3)`: zbytek se zahodí.
   - AI: Nejspíš záměr, protože následné násobení čtvrtinou odpovídá celým čtvrtletím, ale komentář na řádku 104 to neříká. Záleží na tom proto, že kapitál uvnitř čtvrtletí neroste a storno o měsíc později ho může zvýšit skokem.

### Další místa, kterých si všimla AI

- AI: Řádek 124: komentář říká jen „akce“, ale půlí se i výchozí poplatek ve výši celého kapitálu. Smlouva KZ2 z akce tak dostane polovinu kapitálu i v prvních letech a v roce po desátém výročí, kdy ostatní smlouvy KZ1 a KZ2 nedostanou nic. Žádný kontrolní příklad vliv akce neukazuje; jediný s počátkem v akci má nulový kapitál.
- AI: Řádek 144: zaplacené pojistné se pro daň odhaduje poměrně podle měsíců, i když podle komentáře na řádku 18 je pojistné roční a kapitál na řádku 105 roste po čtvrtletích. Základ daně se proto může lišit od rozdílu proti skutečně zaplacenému pojistnému. Metodika, na kterou odkazuje řádek 6, v kódu není, takže to musí potvrdit člověk.
- AI: Řádky 2 a 86: hlavička mluví o nové úrokové míře od roku 2004 bez výjimky, kód ale nechává začátku roku 2004 starou míru, a to jen u KZ1. Komentář „dobíhaly staré návrhy“ nevysvětluje, proč se výjimka netýká KZ2 a JP.
- AI: Řádky 65 a 66: KZ2 bere náklady z položky SMISENE-C a DP z položky SMISENE-B, takže pořadí písmen neodpovídá pořadí tarifů. DP navíc podle řádku 96 nemá riziko, a přesto používá náklady položky, jejíž název ukazuje na smíšené pojištění. Stojí za ověření, že přiřazení není prohozené.
- AI: Řádky 62 a 96: u DP se pojistná částka ve výpočtu vůbec nepoužije, přesto ji kontrola vstupů vyžaduje kladnou. Smlouvu DP bez pojistné částky kód odmítne.
- AI: Řádky 142 až 145: v kódu zůstal vypnutý starý výpočet daně, který počítal zaplacené pojistné po celých letech a zaokrouhloval na haléře. Nové pravidlo z června 2014 (řádek 6) platí bez ohledu na datum storna, tedy i pro storna před touto změnou.
- AI: Řádky 147 a 148: půjčka se odečítá až po dani, takže základ daně nesnižuje. Když je půjčka vyšší než odkupné, vyjde nula a nesplacený zbytek dluhu se nikde neukáže. Výsledek se po odečtení půjčky už nezaokrouhluje, proto může mít haléře.
- AI: Řádky 73 až 81: když položka v katalogu nákladů chybí, kód nic nenahlásí a počítá s nulovými náklady, takže odkupné vyjde vyšší. Sloupec `gama_bp` katalog obsahuje, ale výpočet ho nečte.
- AI: Řádek 38: soubor s úmrtností má v názvu „ilustrativni“ a používá se pro všechny tarify i roky počátku. Z kódu nejde poznat, jestli je to tabulka, podle které se má odkupné opravdu počítat.
- AI: Řádek 118: výchozí poplatek je celý kapitál a komentář to neříká. KZ1, KZ2 (mimo akci) ani DP proto v prvních letech nevyplatí nic; může to být záměr, ale z téže výchozí hodnoty vzniká i díra po desátém výročí.
- AI: Řádky 100 a 115: když cena rizika převýší kapitál, kapitál klesne pod nulu a záporný se přenáší a úročí do dalších let. Na nulu se srovná až na konci výpočtu, takže pozdější pojistné nejdřív splácí tento schodek.
- AI: Řádek 111: pojistná doba je pro výpočet pořizovacích nákladů shora omezená, ale komentář na řádku 107 mluví jen o době splácení. Důvod omezení v kódu není.

## Co stroj nehodnotí

- Jestli je výpočet věcně správně. To pozná jen člověk, který ví, co měl kód dělat.
- Komentáře v kódu; jestli komentář říká něco jiného než kód, stroj nepozná.
