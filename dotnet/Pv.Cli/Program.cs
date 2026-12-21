// Konzole produkční varianty. Volá ji `pv.py`, ale jde spustit i ručně:
//
//   Pv.Cli priklady <priklady.json> <rozhrani.json> <tabulka.csv> [katalog-nakladu.csv]
//   Pv.Cli prevody  <priklady.json> <rozhrani.json> <tabulka.csv> [katalog-nakladu.csv]
//   Pv.Cli ukazka   <tabulka.csv>
//
// Konzole je OBECNÁ. Pro nový výpočet se nemění: které sloupce tabulky patří
// kterému parametru, se dozví ze souboru rozhrani.json (vzniká z manifestů
// rozhrani/*.toml). Výpočet volá přes veřejnou fasádu PojistnaMatematika.Kalkulace
// a výsledek porovnává sama. Očekávaná hodnota se do výpočtu nikdy nedostane.
//
// Tento soubor patří k důvěryhodné základně: agent ho nemění.

using System.Globalization;
using System.Reflection;
using System.Text;
using System.Text.Json;
using PojistnaMatematika;

Console.OutputEncoding = Encoding.UTF8;

if (args.Length >= 2 && args[0] == "ukazka")
{
    return Ukazka(UmrtnostniTabulka.NactiCsv(args[1]));
}

if (args.Length >= 4 && args[0] is "priklady" or "prevody")
{
    var tabulka = UmrtnostniTabulka.NactiCsv(args[3]);
    var katalog = KatalogNakladu.NactiCsv(args.Length >= 5
        ? args[4]
        : Path.Combine(Path.GetDirectoryName(Path.GetFullPath(args[3]))!, "katalog-nakladu.csv"));
    var beh = new Beh(NactiRozhrani(args[2]), tabulka, katalog);
    return args[0] == "priklady" ? beh.Priklady(args[1]) : beh.Prevody(args[1]);
}

Console.Error.WriteLine("Použití: Pv.Cli priklady|prevody <priklady.json> <rozhrani.json> <tabulka.csv> [katalog.csv]"
    + " | ukazka <tabulka.csv>");
return 2;

static Dictionary<string, PopisVypoctu> NactiRozhrani(string cesta)
{
    using var dokument = JsonDocument.Parse(File.ReadAllText(cesta));
    var vypocty = new Dictionary<string, PopisVypoctu>();
    foreach (var v in dokument.RootElement.EnumerateArray())
    {
        var parametry = v.GetProperty("parametry").EnumerateArray()
            .Select(p => new PopisParametru(
                p.GetProperty("jmeno").GetString()!,
                p.GetProperty("druh").GetString()!,
                p.GetProperty("sloupec").ValueKind == JsonValueKind.Null ? null : p.GetProperty("sloupec").GetString()))
            .ToList();
        var kody = v.GetProperty("kody").EnumerateArray().Select(k => k.GetString()!).ToHashSet();
        var jmeno = v.GetProperty("jmeno").GetString()!;
        vypocty[jmeno] = new PopisVypoctu(jmeno, parametry, kody);
    }

    return vypocty;
}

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
    Console.WriteLine($"  věk {vek}, doba {doba} let, technická úroková míra {Cisla.Cislo(urok)} %, pojistná částka {Cisla.Kc(castka)} Kč");
    Console.WriteLine();

    var jednorazove = Kalkulace.JednorazovePojistne(tabulka, urok, vek, doba, castka);
    var rocni = Kalkulace.RocniPojistne(tabulka, urok, vek, doba, castka);
    var rezervy = Kalkulace.PrubehRezervy(tabulka, urok, vek, doba, castka);
    var mesicni = Kalkulace.Splatky(rocni, 12);

    Console.WriteLine($"  Jednorázové netto pojistné: {Cisla.Kc(jednorazove),16} Kč");
    Console.WriteLine($"  Roční netto pojistné:       {Cisla.Kc(rocni),16} Kč");
    Console.WriteLine($"  Měsíční splátky:            {mesicni.Count(s => s == mesicni[0])}× {Cisla.Kc(mesicni[0])} Kč"
        + (mesicni[^1] != mesicni[0] ? $", {mesicni.Count(s => s == mesicni[^1])}× {Cisla.Kc(mesicni[^1])} Kč" : ""));
    Console.WriteLine();
    Console.WriteLine($"  rok   netto rezerva Kč   odkupné Kč (srážka {Cisla.Cislo(srazka)} %)");
    for (var rok = 0; rok < rezervy.Count; rok++)
    {
        var odkupne = Kalkulace.Odkupne(rezervy[rok], rok, srazka);
        Console.WriteLine($"  {rok,3}   {Cisla.Kc(rezervy[rok]),16}   {Cisla.Kc(odkupne),16}");
    }

    return 0;
}

internal sealed record PopisParametru(string Jmeno, string Druh, string? Sloupec);

internal sealed record PopisVypoctu(string Jmeno, List<PopisParametru> Parametry, HashSet<string> Kody);

internal sealed class Beh(Dictionary<string, PopisVypoctu> vypocty, UmrtnostniTabulka tabulka, KatalogNakladu katalog)
{
    // -----------------------------------------------------------------
    // priklady: kontrolní příklady matematika ze specifikací
    // -----------------------------------------------------------------
    public int Priklady(string cestaJson)
    {
        using var dokument = JsonDocument.Parse(File.ReadAllText(cestaJson));
        int sedi = 0, nesedi = 0, ceka = 0;
        string? posledniSkupina = null;

        foreach (var priklad in dokument.RootElement.EnumerateArray())
        {
            var soubor = priklad.GetProperty("soubor").GetString()!;
            var radek = priklad.GetProperty("radek").GetInt32();
            var vypocet = priklad.GetProperty("vypocet").GetString()!;
            var druh = priklad.GetProperty("druh").GetString()!;
            var h = priklad.GetProperty("hodnoty").EnumerateObject()
                .ToDictionary(p => p.Name, p => p.Value.GetString()!);

            var skupina = $"{soubor} – {vypocet}";
            if (skupina != posledniSkupina)
            {
                Console.WriteLine(skupina);
                posledniSkupina = skupina;
            }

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

                // Dokud výpočet není v rozhraní, řádek čeká a nic dalšího se nečte.
                if (!vypocty.TryGetValue(vypocet, out var popis))
                {
                    Ceka();
                    continue;
                }

                if (druh == "protipriklad")
                {
                    // Výsledek, který je špatně: výpočet ho nesmí vrátit.
                    var spatne = Ocekavano(popis, Cisla.Vezmi(h, "nesprávný výsledek Kč"));
                    var skutecne = Spocti(popis, h);
                    if (skutecne != spatne) Sedi("nesprávný výsledek výpočet nevrací");
                    else Nesedi($"výpočet vrací výsledek označený jako nesprávný: {spatne}");
                    continue;
                }

                var ocekavanoText = Cisla.Vezmi(h, "očekáváno Kč").Trim();
                if (ocekavanoText == "ODMÍTNOUT")
                {
                    // Vstup mimo povolený rozsah: knihovna ho musí odmítnout.
                    string vraceno;
                    try
                    {
                        vraceno = Spocti(popis, h);
                    }
                    catch (ArgumentException)
                    {
                        Sedi("vstup odmítnut");
                        continue;
                    }

                    Nesedi($"vstup měl být odmítnut, ale vyšlo {vraceno}");
                    continue;
                }

                var spocteno = Spocti(popis, h);
                var ocekavano = Ocekavano(popis, ocekavanoText);
                if (spocteno == ocekavano) Sedi(spocteno);
                else Nesedi($"očekáváno {ocekavano}, spočteno {spocteno}");
            }
            catch (Exception chyba) when (chyba is ArgumentException or FormatException or KeyNotFoundException
                                              or OverflowException)
            {
                nesedi++;
                Console.WriteLine($"  CHYBA  řádek {radek}: {chyba.Message}");
            }
        }

        Console.WriteLine();
        Console.WriteLine($"Kontrolní příklady: {sedi} sedí, {nesedi} nesedí, {ceka} čeká na zpracování.");
        return nesedi == 0 ? 0 : 1;
    }

    // -----------------------------------------------------------------
    // prevody: částka na tisíciny Kč a procenta na tisíciny se musí odmítnout
    // -----------------------------------------------------------------
    public int Prevody(string cestaJson)
    {
        using var dokument = JsonDocument.Parse(File.ReadAllText(cestaJson));
        int kontrol = 0, selhalo = 0;
        var hotove = new HashSet<string>();

        foreach (var priklad in dokument.RootElement.EnumerateArray())
        {
            var vypocet = priklad.GetProperty("vypocet").GetString()!;
            if (priklad.GetProperty("druh").GetString() != "vypocet" || hotove.Contains(vypocet)
                || !vypocty.TryGetValue(vypocet, out var popis))
            {
                continue;
            }

            var h = priklad.GetProperty("hodnoty").EnumerateObject()
                .ToDictionary(p => p.Name, p => p.Value.GetString()!);
            if (Cisla.Vezmi(h, "očekáváno Kč").Trim() == "ODMÍTNOUT")
            {
                continue;
            }

            hotove.Add(vypocet);
            foreach (var parametr in popis.Parametry.Where(p => p.Druh is "kc" or "procenta"))
            {
                var zmenene = new Dictionary<string, string>(h)
                {
                    [parametr.Sloupec!] = (Cisla.CtiCislo(h[parametr.Sloupec!]) + 0.001m)
                        .ToString(CultureInfo.InvariantCulture).Replace('.', ','),
                };
                kontrol++;
                var co = $"{vypocet}: „{parametr.Sloupec}“ na tisíciny";
                try
                {
                    var vraceno = Spocti(popis, zmenene);
                    selhalo++;
                    Console.WriteLine($"  NEODMÍTNUTO  {co} (vyšlo {vraceno})");
                }
                catch (ArgumentException)
                {
                    Console.WriteLine($"  OK           odmítnuto: {co}");
                }
            }
        }

        Console.WriteLine();
        Console.WriteLine($"Převody jednotek: {kontrol - selhalo} z {kontrol} nepřesných vstupů odmítnuto.");
        return selhalo == 0 ? 0 : 1;
    }

    // Zavolá veřejnou metodu knihovny a vrátí výsledek jako text ve stejném
    // tvaru jako sloupec „očekáváno Kč“.
    private string Spocti(PopisVypoctu popis, Dictionary<string, string> h)
    {
        var metoda = typeof(Kalkulace).GetMethod(popis.Jmeno, BindingFlags.Public | BindingFlags.Static)
            ?? throw new KeyNotFoundException($"knihovna nemá veřejnou metodu Kalkulace.{popis.Jmeno}");
        var argumenty = popis.Parametry.Select(p => p.Druh switch
        {
            "tabulka" => (object)tabulka,
            "katalog" => katalog,
            "text" => Cisla.Vezmi(h, p.Sloupec!),
            "kc" or "procenta" => Cisla.CtiCislo(Cisla.Vezmi(h, p.Sloupec!)),
            "nat" or "cele" => Cisla.Cele(Cisla.Vezmi(h, p.Sloupec!)),
            _ => throw new KeyNotFoundException($"neznámý druh parametru „{p.Druh}“"),
        }).ToArray();

        object? vysledek;
        try
        {
            vysledek = metoda.Invoke(null, argumenty);
        }
        catch (TargetInvocationException obal) when (obal.InnerException is ArgumentException vnitrni)
        {
            throw new ArgumentException(vnitrni.Message);
        }

        return vysledek switch
        {
            decimal castka => Cisla.Kc(castka),
            IReadOnlyList<decimal> rada => string.Join("; ", rada.Select(Cisla.Kc)),
            Vysledek v => v.Kod ?? Cisla.Kc(v.Castka!.Value),
            _ => throw new KeyNotFoundException($"metoda Kalkulace.{popis.Jmeno} vrací nečekaný typ"),
        };
    }

    // Očekávanou hodnotu přečte a znovu vypíše, aby nezáleželo na mezerách.
    // Kód výsledku (například NELZE) nechá, jak je.
    private static string Ocekavano(PopisVypoctu popis, string text) =>
        popis.Kody.Contains(text.Trim()) ? text.Trim() : Cisla.Normalizuj(text);

    // Zkusí z řádku tabulky „Platná data“ / „Neplatná data“ sestavit data.
    // true = knihovna data přijala, false = odmítla, null = tento druh dat neznám.
    private static bool? PrijmeData(string druhDat, Dictionary<string, string> h)
    {
        try
        {
            switch (druhDat)
            {
                case "UmrtnostniTabulka":
                {
                    var text = Cisla.Vezmi(h, "hodnoty na 100 000").Trim();
                    var hodnoty = text is "" or "prázdná"
                        ? Array.Empty<int>()
                        : text.Split(';').Select(Cisla.Cele).ToArray();
                    UmrtnostniTabulka.ZHodnot(hodnoty);
                    return true;
                }

                case "KatalogNakladu":
                {
                    var polozky = Cisla.Vezmi(h, "řádky katalogu").Split('/')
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
}

// ---------------------------------------------------------------------
// Čtení a psaní čísel v českém tvaru („1 234,56“)
// ---------------------------------------------------------------------
internal static class Cisla
{
    public static string Vezmi(Dictionary<string, string> h, string sloupec) =>
        h.TryGetValue(sloupec, out var hodnota)
            ? hodnota
            : throw new KeyNotFoundException($"v tabulce příkladů chybí sloupec „{sloupec}“");

    public static int Cele(string text) =>
        int.Parse(BezMezer(text), NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture);

    public static string BezMezer(string text) => text.Replace(" ", "").Replace("\u00A0", "").Replace("\u202F", "");

    public static decimal CtiCislo(string text) =>
        decimal.Parse(BezMezer(text).Replace(',', '.'), NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint,
            CultureInfo.InvariantCulture);

    public static string Normalizuj(string text) => string.Join("; ", text.Split(';').Select(c => Kc(CtiCislo(c))));

    public static string Kc(decimal castka) =>
        castka.ToString("#,##0.00", CultureInfo.InvariantCulture).Replace(',', ' ').Replace('.', ',');

    public static string Cislo(decimal hodnota) => hodnota.ToString("0.##", CultureInfo.InvariantCulture).Replace('.', ',');
}
