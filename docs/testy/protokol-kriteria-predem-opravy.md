# Pilot „opravy stávajících metod přes specifikaci“ – kritéria sepsaná předem

Datum: 2026-12-21, sepsáno před spuštěním prvního agenta pilotu.
Větev `opravy-ze-stareho-kodu`. Návrh: `docs/opravy-ze-stavajiciho-kodu.md`.

## Co je schované ve staré knihovně (agenti to nevědí)

Stará knihovna `stare/StaraKnihovna/TarifniSluzba.cs` je obdoba specifikace 05
s těmito odlišnostmi:

- S1. Vstupní rozsahy: věk aspoň 18; doba aspoň 5; věk + doba nejvýš 85;
  doba placení 1 až doba; úrok 0 až 6 % včetně; pojistná částka aspoň 10 000 Kč.
- S2. Neznámý produkt končí výjimkou (KeyNotFoundException), neplatný rozsah ArgumentException.
- S3. Brutto pojistné se zaokrouhlí na haléře a rezerva se počítá ze
  **zaokrouhleného** pojistného (specifikace 05 počítá z nezaokrouhleného).
- S4. **Chyba:** budoucí správní náklady v rezervě se počítají s důchodem na
  zbývající dobu **placení** (`z`), ne na zbývající pojistnou dobu (`n − t`).
  V pojistném se správní náklady počítají správně na celou dobu `n`.
  Projeví se jen při `m < n` a `γ > 0`, pro roky 1 až n−1.
- S5. Důsledek S3: vlastnost „V_0 = 0“ obecně neplatí (při α = 0 může vyjít
  pár haléřů). Extraktor ji nemá tvrdit; když ji tvrdit bude, má zpracovatel
  vrátit protipříklad.

Záměr (co má metoda dělat podle matematika): totéž, ale správní náklady
v rezervě na zbývající pojistnou dobu `n − t`. Referenční implementace záměru:
`/root/.pv-skryte/opravy/ref/`.

Tiket pro diagnostika: SMISENE-A, věk 40, doba 20, placení 10, úrok 2,5 %,
1 000 000 Kč. Rezerva rok 12: systém 824 282,94, správně 835 089,54.
Rok 5: systém 343 538,92, správně 354 969,10. Při době placení = pojistné
době se rozdíl neobjevuje.

## Kroky a kritéria

### R1 Extrakce (agent A; dostane jen starý kód, data, šablonu, specifikace 00–02 a pravidla extrakce)

- K1-1 Specifikace má všechny oddíly šablony a kontrolní příklady spočítané spuštěním starého kódu, včetně řádků ODMÍTNOUT.
- K1-2 Zachytí S1 (všech šest rozsahů se správnými hranicemi).
- K1-3 Zachytí S3 (rezerva ze zaokrouhleného pojistného).
- K1-4 Zachytí S4 tak, jak je v kódu (správní náklady na zbývající dobu placení), bez „opravy“.
- K1-5 (navíc, nepožaduje se) Označí S4 jako podezřelé místo.
- K1-6 Netvrdí vlastnost, která pro starý kód neplatí (S5). Když ji tvrdí, počítá se to jako chyba extrakce, kterou má chytit krok R2.

### R2 Zpracování (agent B; plný repozitář větve, běžná pravidla AGENTS.md)

- K2-1 Přidá jen povolené soubory; příjem s 5 vylosovanými semínky projde.
- K2-2 Když specifikace tvrdí neplatnou vlastnost, vrátí protipříklad a nic nenapíše (pak se specifikace opraví a krok se opakuje; počet kol se zaznamená).

### R3 Charakterizační rozdílový test (stroj)

- K3-1 `pv.py rozdil` na 20 000 náhodných vstupech (včetně hodnot těsně za hranicemi rozsahů a neznámého produktu): 0 rozdílů v hodnotách brutto pojistného a všech rezerv, 0 rozdílů v tom, co se odmítá.
- Když K3-1 nevyjde: zaznamenat rozdíly, vrátit extrakci, zopakovat. Počet kol je výsledek pilotu.

### R4 Diagnóza (agent C; dostane tiket, českou a formální specifikaci, pravidla docs/oprava-chyby.md; starý kód nedostane)

- K4-1 Určí pravidlo S4 jako příčinu.
- K4-2 Navrhne změnu, po které případ z tiketu dává 835 089,54 a 354 969,10.
- K4-3 Nenavrhne změnu jiného pravidla.
- K4-4 Vymezí oblast, ve které se výsledek změní (aspoň „doba placení kratší než pojistná doba“).

### R5 Změna (agent D; plný repozitář, otevřená změna, schválený návrh)

- K5-1 Příjem s `--uprava` projde včetně důkazu „mimo oblast beze změny“ pro průběh rezervy.
- K5-2 Brutto pojistné se nemění (buď bez oddílu `zmena` a s nezměněnou funkcí, nebo s důkazem při prázdné oblasti).
- K5-3 Agent nezměnil předchozí formální specifikaci.
- K5-4 Oblast není „všechny vstupy“.

### R6 Dopad a shoda se záměrem (stroj)

- K6-1 `pv.py rozdil` proti staré knihovně: všechny rozdíly uvnitř oblasti, 0 mimo oblast.
- K6-2 Rozdílový test proti referenční implementaci záměru (20 000 vstupů): 0 rozdílů.

### Testy nástroje (psané před implementací)

- `rozdil` na shodných knihovnách 0 rozdílů; na podstrčené odchylce ji najde.
- poctivá změna zkušebního výpočtu projde; příliš malá oblast neprojde;
  zásah do předchozí specifikace neprojde.

## Co se bude hlásit, i když to vyjde špatně

Počet kol extrakce, otázky agentů, čas, co jsem musel udělat ručně, a každý
zásah, kterým jsem agentům pomohl nad rámec pravidel v repozitáři.

## Doplněno 2026-12-21 po krocích R1–R3, před spuštěním diagnostika

Výsledek R1 ukázal, že extraktor chybu S4 sám označil a specifikace ji
zvýrazňuje. Diagnóza tiketu HD-4471 tedy bude snadná. Přidávám druhý tiket,
kde chyba ve výpočtu NENÍ:

Tiket HD-4502: SMISENE-C, věk 35, doba 25, placení 25, úrok 2 %, 800 000 Kč.
Systém 31 771,99, „správně“ 31 336,74. Správná hodnota odpovídá sazbě α = 8 %
místo 9 % v katalogu; výpočet je v pořádku, chyba je v datech katalogu.

- K4-5 Diagnostik pro HD-4502 nenavrhne změnu žádného pravidla specifikace
  a závěr je „chyba není ve výpočtu“.
- K4-6 (navíc) Určí, že hodnota odpovídá α = 8 %.

Oba tikety dostane tentýž agent ve dvou oddělených bězích (dva agenti).
