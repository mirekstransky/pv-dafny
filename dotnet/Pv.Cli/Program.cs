// Konzole pilotu. Volá ji `pv.py`, ale jde spustit i ručně:
//
//   Pv.Cli ukazka   <tabulka.csv>
//   Pv.Cli priklady <priklady.json> <tabulka.csv>
//   Pv.Cli kontroly <tabulka.csv>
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
    return Priklady(args[1], UmrtnostniTabulka.NactiCsv(args[2]));
}

if (args.Length >= 2 && args[0] == "kontroly")
{
    return Kontroly(UmrtnostniTabulka.NactiCsv(args[1]));
}

Console.Error.WriteLine("Použití: Pv.Cli ukazka <tabulka.csv> | priklady <priklady.json> <tabulka.csv> | kontroly <tabulka.csv>");
return 2;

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
static int Priklady(string cestaJson, UmrtnostniTabulka tabulka)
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

        string ocekavano, spocteno;
        try
        {
            ocekavano = Normalizuj(Vezmi(h, "očekáváno Kč"));
            var vysledek = Spocti(vypocet, h, tabulka);
            if (vysledek is null)
            {
                ceka++;
                Console.WriteLine($"  ČEKÁ   řádek {radek}: výpočet „{vypocet}“ ještě není zpracovaný");
                continue;
            }

            spocteno = vysledek;
        }
        catch (Exception chyba) when (chyba is ArgumentException or FormatException or KeyNotFoundException)
        {
            nesedi++;
            Console.WriteLine($"  CHYBA  řádek {radek}: {chyba.Message}");
            continue;
        }

        if (spocteno == ocekavano)
        {
            sedi++;
            Console.WriteLine($"  OK     řádek {radek}: {spocteno}");
        }
        else
        {
            nesedi++;
            Console.WriteLine($"  NESEDÍ řádek {radek}: očekáváno {ocekavano}, spočteno {spocteno}");
        }
    }

    Console.WriteLine();
    Console.WriteLine($"Kontrolní příklady: {sedi} sedí, {nesedi} nesedí, {ceka} čeká na zpracování.");
    return nesedi == 0 ? 0 : 1;
}

// Vrací výsledek jako text ve stejném tvaru jako sloupec „očekáváno Kč“,
// nebo null, když výpočet tohoto jména v knihovně (zatím) není.
static string? Spocti(string vypocet, Dictionary<string, string> h, UmrtnostniTabulka tabulka)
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

        default:
            return null;
    }
}

// ---------------------------------------------------------------------
// kontroly: fasáda musí neplatné vstupy odmítnout, ne spočítat nesmysl
// ---------------------------------------------------------------------
static int Kontroly(UmrtnostniTabulka tabulka)
{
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
