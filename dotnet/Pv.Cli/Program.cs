// Konzole produkční varianty. Volá ji `pv.py`, ale jde spustit i ručně:
//
//   Pv.Cli priklady <priklady.json> <rozhrani.json> <tabulka.csv> [katalog-nakladu.csv]
//   Pv.Cli prevody  <priklady.json> <rozhrani.json> <tabulka.csv> [katalog-nakladu.csv]
//   Pv.Cli ukazka   <tabulka.csv>
//   Pv.Cli rozdil   <nastaveni.json> <rozhrani.json> <tabulka.csv> <zprava.json> [katalog-nakladu.csv]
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
CultureInfo.CurrentCulture = CultureInfo.DefaultThreadCurrentCulture = CultureInfo.InvariantCulture;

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

if (args.Length >= 5 && args[0] == "rozdil")
{
    var tabulka = UmrtnostniTabulka.NactiCsv(args[3]);
    var katalog = KatalogNakladu.NactiCsv(args.Length >= 6
        ? args[5]
        : Path.Combine(Path.GetDirectoryName(Path.GetFullPath(args[3]))!, "katalog-nakladu.csv"));
    try
    {
        return new Rozdil(NactiRozhrani(args[2]), tabulka, katalog).Spust(args[1], args[4]);
    }
    catch (Exception chyba) when (chyba is KeyNotFoundException or FormatException or FileNotFoundException
                                      or InvalidOperationException)
    {
        Console.Error.WriteLine(chyba.Message);
        return 2;
    }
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
        var oblast = v.TryGetProperty("oblast", out var o) && o.ValueKind == JsonValueKind.True;
        vypocty[jmeno] = new PopisVypoctu(jmeno, parametry, kody, oblast);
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

internal sealed record PopisVypoctu(string Jmeno, List<PopisParametru> Parametry, HashSet<string> Kody,
    bool Oblast = false);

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
// rozdil: dokázaná knihovna proti starému kódu na náhodných vstupech
// ---------------------------------------------------------------------
internal sealed class Rozdil(Dictionary<string, PopisVypoctu> vypocty, UmrtnostniTabulka tabulka, KatalogNakladu katalog)
{
    private const int Ukazek = 5;

    // Datum dostává adaptér ze tří čísel (rok, měsíc, den); null = takové datum neexistuje, vstup se odmítá.
    private static object[]? ArgumentyStare(ParameterInfo[] parametry, List<object> hodnoty)
    {
        var ven = new List<object>();
        var i = 0;
        foreach (var t in parametry.Select(p => p.ParameterType))
        {
            if (t == typeof(DateTime) || t == typeof(DateOnly))
            {
                var (rok, mesic, den) = (Convert.ToInt32(hodnoty[i]), Convert.ToInt32(hodnoty[i + 1]), Convert.ToInt32(hodnoty[i + 2]));
                i += 3;
                if (rok is < 1 or > 9999 || mesic is < 1 or > 12 || den < 1 || den > DateTime.DaysInMonth(rok, mesic)) return null;
                ven.Add(t == typeof(DateTime) ? new DateTime(rok, mesic, den) : new DateOnly(rok, mesic, den));
            }
            else if (t.IsEnum) ven.Add(Enum.ToObject(t, Convert.ToInt32(hodnoty[i++], CultureInfo.InvariantCulture)));
            else ven.Add(Convert.ChangeType(hodnoty[i++], t, CultureInfo.InvariantCulture));
        }

        return ven.ToArray();
    }

    // Starý kód běží s kulturou produkčního serveru: na ní závisí, jestli je „1,25“ jedna celá dvacet pět, nebo sto dvacet pět.
    private static T VKulture<T>(CultureInfo kultura, Func<T> co)
    {
        var puvodni = CultureInfo.CurrentCulture;
        CultureInfo.CurrentCulture = CultureInfo.DefaultThreadCurrentCulture = kultura;
        try { return co(); }
        finally { CultureInfo.CurrentCulture = CultureInfo.DefaultThreadCurrentCulture = puvodni; }
    }

    public int Spust(string cestaNastaveni, string cestaZpravy)
    {
        using var dokument = JsonDocument.Parse(File.ReadAllText(cestaNastaveni));
        var n = dokument.RootElement;
        var typ = Assembly.LoadFrom(n.GetProperty("knihovna").GetString()!).GetType(n.GetProperty("trida").GetString()!)
            ?? throw new KeyNotFoundException($"ve staré knihovně není třída {n.GetProperty("trida").GetString()}");
        var kultura = CultureInfo.GetCultureInfo(n.GetProperty("kultura").GetString()!);
        VKulture(kultura, () => typ.GetMethod("Inicializuj", BindingFlags.Public | BindingFlags.Static, [typeof(string)])
            ?.Invoke(null, [n.GetProperty("data").GetString()!]));
        var pocet = n.GetProperty("pocet").GetInt32();
        var seminko = n.GetProperty("seminko").GetInt32();
        var vstupy = n.GetProperty("vstupy").EnumerateArray().ToList();

        var zprava = new List<object>();
        var spatne = false;
        foreach (var v in n.GetProperty("vypocty").EnumerateArray())
        {
            var jmeno = v.GetProperty("jmeno").GetString()!;
            if (!vypocty.TryGetValue(jmeno, out var popis))
            {
                throw new KeyNotFoundException($"výpočet {jmeno} není v rozhraní knihovny");
            }

            var nova = typeof(Kalkulace).GetMethod(jmeno, BindingFlags.Public | BindingFlags.Static)
                ?? throw new KeyNotFoundException($"knihovna nemá veřejnou metodu Kalkulace.{jmeno}");
            var oblast = popis.Oblast
                ? typeof(Kalkulace).GetMethod(jmeno + "VOblastiZmeny", BindingFlags.Public | BindingFlags.Static)
                    ?? throw new KeyNotFoundException($"knihovna nemá metodu Kalkulace.{jmeno}VOblastiZmeny")
                : null;
            var stara = typ.GetMethod(v.GetProperty("metoda").GetString()!, BindingFlags.Public | BindingFlags.Static)
                ?? throw new KeyNotFoundException($"adaptér nemá statickou metodu {v.GetProperty("metoda").GetString()}");
            var poradi = v.GetProperty("argumenty").EnumerateArray().Select(a => a.GetString()!).ToList();

            var nahoda = new Random(seminko);
            int obaHodnota = 0, obaOdmitnuto = 0, vOblasti = 0;
            int hodnotyUvnitr = 0, hodnotyMimo = 0, platnostUvnitr = 0, platnostMimo = 0;
            decimal nejvetsi = 0m;
            var ukazkyMimo = new List<string>();
            var ukazkyUvnitr = new List<string>();

            for (var k = 0; k < pocet; k++)
            {
                var hodnoty = Losuj(vstupy, nahoda);
                var argumentyNove = popis.Parametry.Select(p => p.Druh switch
                {
                    "tabulka" => (object)tabulka,
                    "katalog" => katalog,
                    _ => Preved(hodnoty[p.Jmeno], p.Druh),
                }).ToArray();
                var a = Zavolej(nova, argumentyNove, jenArgument: true);
                var parametryStare = stara.GetParameters();
                var argumentyStare = ArgumentyStare(parametryStare, poradi.Select(jm => hodnoty[jm]).ToList());
                var b = argumentyStare is null ? null : VKulture(kultura, () => Zavolej(stara, argumentyStare, jenArgument: false));
                var uvnitr = oblast != null && (bool)oblast.Invoke(null, argumentyNove)!;
                if (uvnitr) vOblasti++;

                string? rozdil = null;
                var platnost = false;
                if (a == null && b == null) obaOdmitnuto++;
                else if (a == null || b == null)
                {
                    platnost = true;
                    rozdil = a == null ? "nová knihovna vstup odmítá, starý kód počítá" : "starý kód vstup odmítá, nová knihovna počítá";
                }
                else
                {
                    obaHodnota++;
                    if (a.Length != b.Length) rozdil = $"jiný počet hodnot: nová {a.Length}, stará {b.Length}";
                    else
                    {
                        var odchylka = a.Zip(b, (x, y) => Math.Abs(x - y)).DefaultIfEmpty(0m).Max();
                        if (odchylka != 0m)
                        {
                            nejvetsi = Math.Max(nejvetsi, odchylka);
                            var i = Array.FindIndex(a.Zip(b, (x, y) => x != y).ToArray(), r => r);
                            rozdil = $"hodnota č. {i}: nová {Cisla.Kc(a[i])}, stará {Cisla.Kc(b[i])} (největší odchylka {Cisla.Kc(odchylka)})";
                        }
                    }
                }

                if (rozdil == null) continue;
                if (platnost) { if (uvnitr) platnostUvnitr++; else platnostMimo++; }
                else if (uvnitr) hodnotyUvnitr++;
                else hodnotyMimo++;
                var kam = uvnitr ? ukazkyUvnitr : ukazkyMimo;
                if (kam.Count < Ukazek)
                {
                    kam.Add(string.Join(", ", hodnoty.Select(h => $"{h.Key}={Convert.ToString(h.Value, CultureInfo.InvariantCulture)}")) + " → " + rozdil);
                }
            }

            var mimo = hodnotyMimo + platnostMimo;
            var uvnitrCelkem = hodnotyUvnitr + platnostUvnitr;
            spatne |= mimo > 0;
            Console.WriteLine($"{jmeno}: {pocet} náhodných vstupů, oba počítají {obaHodnota}, oba odmítají {obaOdmitnuto}");
            if (oblast == null)
            {
                Console.WriteLine($"  rozdíly v hodnotách: {hodnotyMimo}, rozdíly v odmítání: {platnostMimo}"
                    + (nejvetsi != 0m ? $", největší odchylka {Cisla.Kc(nejvetsi)} Kč" : ""));
            }
            else
            {
                Console.WriteLine($"  v oblasti změny leží {vOblasti} vstupů; výsledek se v ní liší u {uvnitrCelkem}"
                    + (nejvetsi != 0m ? $", největší odchylka {Cisla.Kc(nejvetsi)} Kč" : ""));
                Console.WriteLine($"  mimo oblast změny: rozdíly v hodnotách {hodnotyMimo}, rozdíly v odmítání {platnostMimo}");
                foreach (var u in ukazkyUvnitr) Console.WriteLine("    v oblasti:  " + u);
            }

            foreach (var u in ukazkyMimo) Console.WriteLine("    ROZDÍL:     " + u);
            zprava.Add(new
            {
                vypocet = jmeno, pocet, obaPocitaji = obaHodnota, obaOdmitaji = obaOdmitnuto, maOblast = oblast != null,
                vOblasti, rozdilyVOblasti = uvnitrCelkem, rozdilyHodnotMimo = hodnotyMimo, rozdilyOdmitaniMimo = platnostMimo,
                nejvetsiOdchylkaKc = nejvetsi, ukazkyMimo, ukazkyUvnitr,
            });
        }

        File.WriteAllText(cestaZpravy, JsonSerializer.Serialize(zprava, new JsonSerializerOptions
        {
            WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
        }));
        Console.WriteLine();
        Console.WriteLine(spatne
            ? "Rozdílový test: NALEZENY ROZDÍLY, které tam být nemají."
            : "Rozdílový test: bez nečekaných rozdílů.");
        return spatne ? 1 : 0;
    }

    // Vylosuje hodnotu pro každý vstup; meze rozsahu se smí odkazovat na dřív vylosovaný vstup.
    private static Dictionary<string, object> Losuj(List<JsonElement> vstupy, Random nahoda)
    {
        var hodnoty = new Dictionary<string, object>();
        foreach (var vstup in vstupy)
        {
            var jmeno = vstup.GetProperty("jmeno").GetString()!;
            if (vstup.TryGetProperty("hodnoty", out var seznam))
            {
                hodnoty[jmeno] = seznam[nahoda.Next(seznam.GetArrayLength())].GetString()!;
                continue;
            }

            decimal Mez(JsonElement m) => m.TryGetProperty("cislo", out var c)
                ? decimal.Parse(c.GetString()!, NumberStyles.Float, CultureInfo.InvariantCulture)
                : Convert.ToDecimal(hodnoty[m.GetProperty("vstup").GetString()!], CultureInfo.InvariantCulture)
                  + m.GetProperty("posun").GetInt32();

            var od = Mez(vstup.GetProperty("od"));
            var po = Math.Max(od, Mez(vstup.GetProperty("do")));
            var krok = decimal.Parse(vstup.GetProperty("krok").GetString()!, NumberStyles.Float, CultureInfo.InvariantCulture);
            var kroku = (long)Math.Floor((po - od) / krok);
            hodnoty[jmeno] = od + krok * nahoda.NextInt64(0, kroku + 1);
        }

        return hodnoty;
    }

    private static object Preved(object hodnota, string druh) => druh switch
    {
        "text" => Convert.ToString(hodnota, CultureInfo.InvariantCulture)!,
        "kc" or "procenta" => Convert.ToDecimal(hodnota, CultureInfo.InvariantCulture),
        "nat" or "cele" => Convert.ToInt32(hodnota, CultureInfo.InvariantCulture),
        _ => throw new KeyNotFoundException($"neznámý druh parametru „{druh}“"),
    };

    // Vrátí hodnoty v Kč, nebo null, když volaný vstup odmítl. Nová knihovna odmítá
    // jen výjimkou ArgumentException; u starého kódu se za odmítnutí bere každá výjimka.
    private static decimal[]? Zavolej(MethodInfo metoda, object[] argumenty, bool jenArgument)
    {
        object? vysledek;
        try
        {
            vysledek = metoda.Invoke(null, argumenty);
        }
        catch (TargetInvocationException obal) when (!jenArgument || obal.InnerException is ArgumentException)
        {
            return null;
        }

        return vysledek switch
        {
            decimal castka => [castka],
            IEnumerable<decimal> rada => rada.ToArray(),
            _ => throw new InvalidOperationException($"metoda {metoda.Name} vrací typ, který neumím porovnat"),
        };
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
