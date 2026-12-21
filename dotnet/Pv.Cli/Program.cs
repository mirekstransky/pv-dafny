// Konzole pilotu. Volá ji `pv.py`, ale jde spustit i ručně:
//
//   Pv.Cli ukazka   <tabulka.csv>
//   Pv.Cli priklady <priklady.json> <tabulka.csv> [katalog-nakladu.csv]
//   Pv.Cli kontroly <tabulka.csv>
//
// Katalog nákladů (specifikace 05) se bez posledního argumentu hledá jako
// soubor `katalog-nakladu.csv` ve stejné složce jako úmrtnostní tabulka.
//
// Používá jen veřejnou fasádu PojistnaMatematika.Kalkulace – stejně, jako
// by ji používala jakákoli jiná aplikace v C#.

using System.Globalization;
using System.Text;
using System.Text.Json;
using PojistnaMatematika;

Console.OutputEncoding = Encoding.UTF8;

if (args.Length >= 2 && args[0] == "ukazka")
{
    return Ukazka(UmrtnostniTabulka.NactiCsv(args[1]));
}

if (args.Length >= 3 && args[0] == "priklady")
{
    return Priklady(args[1], UmrtnostniTabulka.NactiCsv(args[2]), NactiKatalog(args[2], args.Length >= 4 ? args[3] : null));
}

if (args.Length >= 2 && args[0] == "kontroly")
{
    return Kontroly(UmrtnostniTabulka.NactiCsv(args[1]));
}

Console.Error.WriteLine("Použití: Pv.Cli ukazka <tabulka.csv> | priklady <priklady.json> <tabulka.csv> [katalog.csv] | kontroly <tabulka.csv>");
return 2;

// Katalog nákladů: výslovně zadaný soubor, jinak `katalog-nakladu.csv`
// vedle úmrtnostní tabulky. Neplatný katalog se odmítne hned tady.
static KatalogNakladu NactiKatalog(string cestaTabulky, string? cestaKatalogu) =>
    KatalogNakladu.NactiCsv(cestaKatalogu
        ?? Path.Combine(Path.GetDirectoryName(Path.GetFullPath(cestaTabulky))!, "katalog-nakladu.csv"));

// ---------------------------------------------------------------------
// ukazka: výpočet pro jednu vzorovou smlouvu
// ---------------------------------------------------------------------
static int Ukazka(UmrtnostniTabulka tabulka)
{
    const int vek = 40;
    const int doba = 20;
    const decimal urok = 2.5m;
    const decimal castka = 1_000_000m;
    const decimal srazka = 5m;

    Console.WriteLine("Vzorová smlouva: smíšené pojištění");
    Console.WriteLine($"  věk {vek}, doba {doba} let, technická úroková míra {Cislo(urok)} %, pojistná částka {Kc(castka)} Kč");
    Console.WriteLine();

    var jednorazove = Kalkulace.JednorazovePojistne(tabulka, urok, vek, doba, castka);
    var rocni = Kalkulace.RocniPojistne(tabulka, urok, vek, doba, castka);
    var rezervy = Kalkulace.PrubehRezervy(tabulka, urok, vek, doba, castka);
    var mesicni = Kalkulace.Splatky(rocni, 12);

    Console.WriteLine($"  Jednorázové netto pojistné: {Kc(jednorazove),16} Kč");
    Console.WriteLine($"  Roční netto pojistné:       {Kc(rocni),16} Kč");
    Console.WriteLine($"  Měsíční splátky:            {mesicni.Count(s => s == mesicni[0])}× {Kc(mesicni[0])} Kč"
        + (mesicni[^1] != mesicni[0] ? $", {mesicni.Count(s => s == mesicni[^1])}× {Kc(mesicni[^1])} Kč" : ""));
    Console.WriteLine();
    Console.WriteLine($"  rok   netto rezerva Kč   odkupné Kč (srážka {Cislo(srazka)} %)");
    for (var rok = 0; rok < rezervy.Count; rok++)
    {
        var odkupne = Kalkulace.Odkupne(rezervy[rok], rok, srazka);
        Console.WriteLine($"  {rok,3}   {Kc(rezervy[rok]),16}   {Kc(odkupne),16}");
    }

    return 0;
}

// ---------------------------------------------------------------------
// priklady: kontrolní příklady matematika ze specifikací
// ---------------------------------------------------------------------
static int Priklady(string cestaJson, UmrtnostniTabulka tabulka, KatalogNakladu katalog)
{
    using var dokument = JsonDocument.Parse(File.ReadAllText(cestaJson));
    int sedi = 0, nesedi = 0, ceka = 0;
    string? posledniSkupina = null;

    foreach (var priklad in dokument.RootElement.EnumerateArray())
    {
        var soubor = priklad.GetProperty("soubor").GetString()!;
        var radek = priklad.GetProperty("radek").GetInt32();
        var vypocet = priklad.GetProperty("vypocet").GetString()!;
        var h = priklad.GetProperty("hodnoty").EnumerateObject()
            .ToDictionary(p => p.Name, p => p.Value.GetString()!);

        var skupina = $"{soubor} – {vypocet}";
        if (skupina != posledniSkupina)
        {
            Console.WriteLine(skupina);
            posledniSkupina = skupina;
        }

        // Druh tabulky: běžný výpočet, protipříklad, platná nebo neplatná data.
        var druh = priklad.TryGetProperty("druh", out var druhJson) ? druhJson.GetString()! : "vypocet";

        void Sedi(string text)
        {
            sedi++;
            Console.WriteLine($"  OK     řádek {radek}: {text}");
        }

        void Nesedi(string text)
        {
            nesedi++;
            Console.WriteLine($"  NESEDÍ řádek {radek}: {text}");
        }

        void Ceka()
        {
            ceka++;
            Console.WriteLine($"  ČEKÁ   řádek {radek}: „{vypocet}“ ještě není zpracované");
        }

        try
        {
            if (druh is "platna-data" or "neplatna-data")
            {
                // Data (tabulka, katalog), která se musí přijmout, nebo odmítnout.
                var prijato = PrijmeData(vypocet, h);
                var maProjit = druh == "platna-data";
                if (prijato is null) Ceka();
                else if (prijato == maProjit) Sedi(maProjit ? "data přijata" : "data odmítnuta");
                else Nesedi(maProjit ? "platná data byla odmítnuta" : "neplatná data byla přijata");
                continue;
            }

            if (druh == "protipriklad")
            {
                // Výsledek, který je špatně: výpočet ho nesmí vrátit.
                var spatne = Normalizuj(Vezmi(h, "nesprávný výsledek Kč"));
                var skutecne = Spocti(vypocet, h, tabulka, katalog);
                if (skutecne is null) Ceka();
                else if (skutecne != spatne) Sedi("nesprávný výsledek výpočet nevrací");
                else Nesedi($"výpočet vrací výsledek označený jako nesprávný: {spatne}");
                continue;
            }

            var ocekavanoText = Vezmi(h, "očekáváno Kč").Trim();
            if (ocekavanoText == "ODMÍTNOUT")
            {
                // Vstup mimo povolený rozsah: knihovna ho musí odmítnout.
                string? vraceno;
                try
                {
                    vraceno = Spocti(vypocet, h, tabulka, katalog);
                }
                catch (ArgumentException)
                {
                    Sedi("vstup odmítnut");
                    continue;
                }

                if (vraceno is null) Ceka();
                else Nesedi($"vstup měl být odmítnut, ale vyšlo {vraceno}");
                continue;
            }

            // Nejdřív zjisti, jestli je výpočet vůbec zpracovaný. Dokud není,
            // řádek čeká a očekávaná hodnota se nečte (mohl by to být i kód
            // jako NELZE, který by jako číslo spadl).
            var spocteno = Spocti(vypocet, h, tabulka, katalog);
            if (spocteno is null) { Ceka(); continue; }
            var ocekavano = JeKodVysledku(vypocet, ocekavanoText) ? ocekavanoText : Normalizuj(ocekavanoText);
            if (spocteno == ocekavano) Sedi(spocteno);
            else Nesedi($"očekáváno {ocekavano}, spočteno {spocteno}");
        }
        catch (Exception chyba) when (chyba is ArgumentException or FormatException or KeyNotFoundException)
        {
            nesedi++;
            Console.WriteLine($"  CHYBA  řádek {radek}: {chyba.Message}");
        }
    }

    Console.WriteLine();
    Console.WriteLine($"Kontrolní příklady: {sedi} sedí, {nesedi} nesedí, {ceka} čeká na zpracování.");
    return nesedi == 0 ? 0 : 1;
}

// Některé výpočty vracejí místo částky textový kód (například důvod, proč
// nejde výsledek spočítat). Tady se zapisuje, které kódy ke kterému výpočtu patří.
static bool JeKodVysledku(string vypocet, string text) =>
    vypocet == "RedukovanaPojistnaCastka" && (text is "PRILIS-BRZY" or "POD-MINIMEM")
    || vypocet == "JednorazovePojistneKomutacni" && text is "NELZE";

// Zkusí z řádku tabulky „Platná data“ / „Neplatná data“ sestavit data.
// true = knihovna data přijala, false = odmítla, null = tento druh dat neznám.
static bool? PrijmeData(string druhDat, Dictionary<string, string> h)
{
    try
    {
        switch (druhDat)
        {
            case "UmrtnostniTabulka":
            {
                var text = Vezmi(h, "hodnoty na 100 000").Trim();
                var hodnoty = text is "" or "prázdná"
                    ? Array.Empty<int>()
                    : text.Split(';').Select(c => int.Parse(BezMezer(c), NumberStyles.AllowLeadingSign,
                        CultureInfo.InvariantCulture)).ToArray();
                UmrtnostniTabulka.ZHodnot(hodnoty);
                return true;
            }

            case "KatalogNakladu":
            {
                var polozky = Vezmi(h, "řádky katalogu").Split('/')
                    .Select(r => r.Trim().Split(';'))
                    .Select(c => (c[0], int.Parse(c[1], CultureInfo.InvariantCulture),
                        int.Parse(c[2], CultureInfo.InvariantCulture), int.Parse(c[3], CultureInfo.InvariantCulture)))
                    .ToList();
                KatalogNakladu.ZPolozek(polozky);
                return true;
            }

            default:
                return null;
        }
    }
    catch (ArgumentException)
    {
        return false;
    }
}

// Vrací výsledek jako text ve stejném tvaru jako sloupec „očekáváno Kč“,
// nebo null, když výpočet tohoto jména v knihovně (zatím) není.
static string? Spocti(string vypocet, Dictionary<string, string> h, UmrtnostniTabulka tabulka, KatalogNakladu katalog)
{
    switch (vypocet)
    {
        case "JednorazovePojistne":
            return Kc(Kalkulace.JednorazovePojistne(
                tabulka, Des(h, "úrok %"), Cele(h, "věk"), Cele(h, "doba"), Des(h, "pojistná částka Kč")));

        case "RocniPojistne":
            return Kc(Kalkulace.RocniPojistne(
                tabulka, Des(h, "úrok %"), Cele(h, "věk"), Cele(h, "doba"), Des(h, "pojistná částka Kč")));

        case "Rezerva":
        {
            var rezervy = Kalkulace.PrubehRezervy(
                tabulka, Des(h, "úrok %"), Cele(h, "věk"), Cele(h, "doba"), Des(h, "pojistná částka Kč"));
            var rok = Cele(h, "rok");
            if (rok < 0 || rok >= rezervy.Count)
            {
                throw new ArgumentException($"Rok {rok} je mimo pojistnou dobu.");
            }

            return Kc(rezervy[rok]);
        }

        case "Odkupne":
            return Kc(Kalkulace.Odkupne(Des(h, "rezerva Kč"), Cele(h, "rok"), Des(h, "srážka %")));

        case "Splatky":
            return string.Join("; ",
                Kalkulace.Splatky(Des(h, "roční pojistné Kč"), Cele(h, "počet splátek")).Select(Kc));

        case "BruttoPojistne":
            return Kc(Kalkulace.BruttoPojistne(
                tabulka, katalog, Vezmi(h, "produkt"), Des(h, "úrok %"), Cele(h, "věk"), Cele(h, "doba"),
                Cele(h, "doba placení"), Des(h, "pojistná částka Kč")));

        case "ZillmerovaRezerva":
            return Kc(Kalkulace.ZillmerovaRezerva(
                tabulka, katalog, Vezmi(h, "produkt"), Des(h, "úrok %"), Cele(h, "věk"), Cele(h, "doba"),
                Cele(h, "doba placení"), Des(h, "pojistná částka Kč"), Cele(h, "rok")));

        case "RedukovanaPojistnaCastka":
        {
            var redukce = Kalkulace.RedukovanaPojistnaCastka(
                tabulka, Des(h, "úrok %"), Cele(h, "věk"), Cele(h, "doba"), Des(h, "pojistná částka Kč"),
                Cele(h, "rok"));
            return redukce.Stav switch
            {
                StavRedukce.PrilisBrzy => "PRILIS-BRZY",
                StavRedukce.PodMinimem => "POD-MINIMEM",
                _ => Kc(redukce.CastkaKc!.Value),
            };
        }

        case "MesicniDuchod":
            return Kc(Kalkulace.MesicniDuchod(Des(h, "měsíční splátka Kč"), Cele(h, "doba"), Des(h, "úrok %")));

        case "JednorazovePojistneKomutacni":
        {
            var pojistne = Kalkulace.JednorazovePojistneKomutacni(
                tabulka, Des(h, "úrok %"), Cele(h, "věk"), Cele(h, "doba"), Des(h, "pojistná částka Kč"));
            return pojistne is null ? "NELZE" : Kc(pojistne.Value);
        }

        default:
            return null;
    }
}

// ---------------------------------------------------------------------
// kontroly: fasáda musí neplatné vstupy odmítnout, ne spočítat nesmysl
// ---------------------------------------------------------------------
static int Kontroly(UmrtnostniTabulka tabulka)
{
    // Malý platný katalog pro kontroly smluv podle specifikace 05.
    const string produkt = "BEZ-NAKLADU";
    const string hlavicka = "produkt;alfa_bp;beta_bp;gama_bp";
    var katalog = KatalogNakladu.ZPolozek(new[] { (produkt, 0, 0, 0), ("S-NAKLADY", 350, 500, 15) });

    var kontroly = new (string Popis, Action Akce)[]
    {
        ("věk + doba mimo tabulku", () => Kalkulace.JednorazovePojistne(tabulka, 2.5m, 90, 20, 100_000m)),
        ("doba 0 let", () => Kalkulace.JednorazovePojistne(tabulka, 2.5m, 40, 0, 100_000m)),
        ("záporný věk", () => Kalkulace.RocniPojistne(tabulka, 2.5m, -1, 10, 100_000m)),
        ("záporná pojistná částka", () => Kalkulace.PrubehRezervy(tabulka, 2.5m, 40, 20, -1m)),
        ("částka na desetiny haléře", () => Kalkulace.JednorazovePojistne(tabulka, 2.5m, 40, 20, 100_000.001m)),
        ("záporná úroková míra", () => Kalkulace.JednorazovePojistne(tabulka, -1m, 40, 20, 100_000m)),
        ("úroková míra na tisíciny procenta", () => Kalkulace.JednorazovePojistne(tabulka, 2.555m, 40, 20, 100_000m)),
        ("srážka nad 100 %", () => Kalkulace.Odkupne(100_000m, 5, 101m)),
        ("záporný rok u odkupného", () => Kalkulace.Odkupne(100_000m, -1, 5m)),
        ("tři splátky ročně", () => Kalkulace.Splatky(12_000m, 3)),
        ("záporné roční pojistné", () => Kalkulace.Splatky(-1m, 12)),
        ("prázdná tabulka", () => UmrtnostniTabulka.ZHodnot(Array.Empty<int>())),
        ("tabulka nekončí hodnotou 100 000", () => UmrtnostniTabulka.ZHodnot(new[] { 100, 200, 99_999 })),
        ("tabulka s hodnotou nad 100 000", () => UmrtnostniTabulka.ZHodnot(new[] { 100, 100_001, 100_000 })),
        ("tabulka se zápornou hodnotou", () => UmrtnostniTabulka.ZHodnot(new[] { -1, 100_000 })),

        // Specifikace 05: katalog nákladů
        ("katalog s opakovaným kódem produktu", () => KatalogNakladu.ZPolozek(new[] { ("A", 100, 100, 10), ("B", 0, 0, 0), ("A", 200, 200, 20) })),
        ("katalog s α nad 100 %", () => KatalogNakladu.ZPolozek(new[] { ("A", 10_001, 0, 0) })),
        ("katalog se zápornou α", () => KatalogNakladu.ZPolozek(new[] { ("A", -1, 0, 0) })),
        ("katalog s β rovnou 100 %", () => KatalogNakladu.ZPolozek(new[] { ("A", 0, 10_000, 0) })),
        ("katalog se zápornou β", () => KatalogNakladu.ZPolozek(new[] { ("A", 0, -1, 0) })),
        ("katalog s γ nad 100 %", () => KatalogNakladu.ZPolozek(new[] { ("A", 0, 0, 10_001) })),
        ("katalog se zápornou γ", () => KatalogNakladu.ZPolozek(new[] { ("A", 0, 0, -1) })),
        ("katalog s náklady na desetiny bazického bodu", () => KatalogNakladu.ZRadku(new[] { hlavicka, "A;350,5;500;15" })),
        ("katalog s chybějícím sloupcem", () => KatalogNakladu.ZRadku(new[] { hlavicka, "A;350;500" })),
        ("katalog bez hlavičky", () => KatalogNakladu.ZRadku(new[] { "A;350;500;15" })),
        ("katalog (CSV) s opakovaným kódem produktu", () => KatalogNakladu.ZRadku(new[] { hlavicka, "A;350;500;15", "A;350;500;15" })),

        // Specifikace 05: smlouva
        ("produkt, který v katalogu není", () => Kalkulace.BruttoPojistne(tabulka, katalog, "NEEXISTUJE", 2.5m, 40, 20, 20, 100_000m)),
        ("kód produktu s jinou velikostí písmen", () => Kalkulace.BruttoPojistne(tabulka, katalog, "bez-nakladu", 2.5m, 40, 20, 20, 100_000m)),
        ("kód produktu s mezerou navíc", () => Kalkulace.PrubehZillmerovaneRezervy(tabulka, katalog, "BEZ-NAKLADU ", 2.5m, 40, 20, 20, 100_000m)),
        ("doba placení 0 let", () => Kalkulace.BruttoPojistne(tabulka, katalog, produkt, 2.5m, 40, 20, 0, 100_000m)),
        ("doba placení delší než pojistná doba", () => Kalkulace.BruttoPojistne(tabulka, katalog, produkt, 2.5m, 40, 20, 21, 100_000m)),
        ("doba placení delší než pojistná doba (rezerva)", () => Kalkulace.PrubehZillmerovaneRezervy(tabulka, katalog, produkt, 2.5m, 40, 20, 21, 100_000m)),
        ("brutto pojistné: věk + doba mimo tabulku", () => Kalkulace.BruttoPojistne(tabulka, katalog, produkt, 2.5m, 90, 20, 10, 100_000m)),
        ("brutto pojistné: doba 0 let", () => Kalkulace.BruttoPojistne(tabulka, katalog, produkt, 2.5m, 40, 0, 0, 100_000m)),
        ("brutto pojistné: záporný věk", () => Kalkulace.BruttoPojistne(tabulka, katalog, produkt, 2.5m, -1, 10, 10, 100_000m)),
        ("brutto pojistné: záporná úroková míra", () => Kalkulace.BruttoPojistne(tabulka, katalog, produkt, -1m, 40, 20, 20, 100_000m)),
        ("zillmerovaná rezerva: záporná pojistná částka", () => Kalkulace.PrubehZillmerovaneRezervy(tabulka, katalog, produkt, 2.5m, 40, 20, 20, -1m)),
        ("zillmerovaná rezerva: rok za koncem pojistné doby", () => Kalkulace.ZillmerovaRezerva(tabulka, katalog, produkt, 2.5m, 40, 20, 20, 100_000m, 21)),
        ("zillmerovaná rezerva: záporný rok", () => Kalkulace.ZillmerovaRezerva(tabulka, katalog, produkt, 2.5m, 40, 20, 20, 100_000m, -1)),

        // Specifikace 06: redukce pojistné částky
        ("redukce: rok rovný pojistné době", () => Kalkulace.RedukovanaPojistnaCastka(tabulka, 2.5m, 40, 20, 1_000_000m, 20)),
        ("redukce: rok za koncem pojistné doby", () => Kalkulace.RedukovanaPojistnaCastka(tabulka, 2.5m, 40, 20, 1_000_000m, 21)),
        ("redukce: rok rovný pojistné době (doba 1 rok)", () => Kalkulace.RedukovanaPojistnaCastka(tabulka, 2.5m, 40, 1, 1_000_000m, 1)),
        ("redukce: záporný rok", () => Kalkulace.RedukovanaPojistnaCastka(tabulka, 2.5m, 40, 20, 1_000_000m, -1)),
        ("redukce: věk + doba mimo tabulku", () => Kalkulace.RedukovanaPojistnaCastka(tabulka, 2.5m, 90, 20, 1_000_000m, 5)),
        ("redukce: doba 0 let", () => Kalkulace.RedukovanaPojistnaCastka(tabulka, 2.5m, 40, 0, 1_000_000m, 0)),
        ("redukce: záporný věk", () => Kalkulace.RedukovanaPojistnaCastka(tabulka, 2.5m, -1, 10, 1_000_000m, 5)),
        ("redukce: záporná pojistná částka", () => Kalkulace.RedukovanaPojistnaCastka(tabulka, 2.5m, 40, 20, -1m, 5)),
        ("redukce: částka na desetiny haléře", () => Kalkulace.RedukovanaPojistnaCastka(tabulka, 2.5m, 40, 20, 1_000_000.001m, 5)),
        ("redukce: záporná úroková míra", () => Kalkulace.RedukovanaPojistnaCastka(tabulka, -1m, 40, 20, 1_000_000m, 5)),
        ("redukce: úroková míra na tisíciny procenta", () => Kalkulace.RedukovanaPojistnaCastka(tabulka, 2.555m, 40, 20, 1_000_000m, 5)),

        // Specifikace 07: měsíční jistý důchod
        ("měsíční důchod: záporná splátka", () => Kalkulace.MesicniDuchod(-0.01m, 10, 2.5m)),
        ("měsíční důchod: splátka na desetiny haléře", () => Kalkulace.MesicniDuchod(1_000.001m, 10, 2.5m)),
        ("měsíční důchod: doba 0 let", () => Kalkulace.MesicniDuchod(1_000m, 0, 2.5m)),
        ("měsíční důchod: doba 51 let", () => Kalkulace.MesicniDuchod(1_000m, 51, 2.5m)),
        ("měsíční důchod: záporná úroková míra", () => Kalkulace.MesicniDuchod(1_000m, 10, -0.01m)),
        ("měsíční důchod: úroková míra na tisíciny procenta", () => Kalkulace.MesicniDuchod(1_000m, 10, 2.555m)),

        // Specifikace 08: jednorázové pojistné přes komutační čísla
        ("komutační pojistné: věk + doba mimo tabulku", () => Kalkulace.JednorazovePojistneKomutacni(tabulka, 2.5m, 90, 20, 100_000m)),
        ("komutační pojistné: doba 0 let", () => Kalkulace.JednorazovePojistneKomutacni(tabulka, 2.5m, 40, 0, 100_000m)),
        ("komutační pojistné: záporný věk", () => Kalkulace.JednorazovePojistneKomutacni(tabulka, 2.5m, -1, 10, 100_000m)),
        ("komutační pojistné: záporná pojistná částka", () => Kalkulace.JednorazovePojistneKomutacni(tabulka, 2.5m, 40, 20, -0.01m)),
        ("komutační pojistné: částka na desetiny haléře", () => Kalkulace.JednorazovePojistneKomutacni(tabulka, 2.5m, 40, 20, 100_000.001m)),
        ("komutační pojistné: záporná úroková míra", () => Kalkulace.JednorazovePojistneKomutacni(tabulka, -0.01m, 40, 20, 100_000m)),
        ("komutační pojistné: úroková míra na tisíciny procenta", () => Kalkulace.JednorazovePojistneKomutacni(tabulka, 2.555m, 40, 20, 100_000m)),
        ("komutační pojistné: neplatný vstup, i když by vyšlo NELZE", () => Kalkulace.JednorazovePojistneKomutacni(tabulka, 50m, 100, 2, 100_000m)),
    };

    var selhalo = 0;
    foreach (var (popis, akce) in kontroly)
    {
        try
        {
            akce();
            selhalo++;
            Console.WriteLine($"  NEODMÍTNUTO  {popis}");
        }
        catch (ArgumentException)
        {
            Console.WriteLine($"  OK           odmítnuto: {popis}");
        }
    }

    Console.WriteLine();
    Console.WriteLine($"Kontroly fasády: {kontroly.Length - selhalo} z {kontroly.Length} neplatných vstupů odmítnuto.");
    return selhalo == 0 ? 0 : 1;
}

// ---------------------------------------------------------------------
// Čtení a psaní čísel v českém tvaru („1 234,56“)
// ---------------------------------------------------------------------
static string Vezmi(Dictionary<string, string> h, string sloupec) =>
    h.TryGetValue(sloupec, out var hodnota)
        ? hodnota
        : throw new KeyNotFoundException($"v tabulce příkladů chybí sloupec „{sloupec}“");

static decimal Des(Dictionary<string, string> h, string sloupec) => CtiCislo(Vezmi(h, sloupec));

static int Cele(Dictionary<string, string> h, string sloupec) =>
    int.Parse(BezMezer(Vezmi(h, sloupec)), NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture);

static string BezMezer(string text) => text.Replace(" ", "").Replace("\u00A0", "").Replace("\u202F", "");

static decimal CtiCislo(string text) =>
    decimal.Parse(BezMezer(text).Replace(',', '.'), NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint,
        CultureInfo.InvariantCulture);

// Očekávanou hodnotu přečte a znovu vypíše, aby nezáleželo na mezerách.
static string Normalizuj(string text) => string.Join("; ", text.Split(';').Select(c => Kc(CtiCislo(c))));

static string Kc(decimal castka) =>
    castka.ToString("#,##0.00", CultureInfo.InvariantCulture).Replace(',', ' ').Replace('.', ',');

static string Cislo(decimal hodnota) => hodnota.ToString("0.##", CultureInfo.InvariantCulture).Replace('.', ',');
