using System.Globalization;

namespace Vzorky;

public enum Zpusob { Rocne = 1, Pololetne = 2, Mesicne = 12 }

public class Zadost
{
    public string Kod { get; set; } = "";
    public int Vek { get; set; }
    public int Doba { get; set; }
    public decimal Castka { get; set; }
    public bool Kurak { get; set; }
    public Zpusob Zpusob { get; set; }
    public decimal? Sleva { get; set; }
}

public class Odpoved
{
    public decimal Castka;
    public List<decimal> Rada = new();
    public bool Ok => Chyba == null;
    public string? Chyba;
}

public class Sazebnik
{
    private readonly Dictionary<string, Dictionary<int, decimal>> _sazby = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<int, double> _vynosy = new();
    public static readonly decimal[] Prirazky = { 0m, 0.05m, 0.12m, 0.30m };
    private static readonly Dictionary<string, decimal> Slevy = new() { ["A"] = 0.10m, ["B"] = 0.05m };

    public Sazebnik(string slozka)
    {
        foreach (var r in File.ReadLines(Path.Combine(slozka, "sazby.csv")).Skip(1))
        {
            var c = r.Split(';');
            if (!_sazby.TryGetValue(c[0], out var d)) _sazby[c[0]] = d = new();
            d[int.Parse(c[1])] = decimal.Parse(c[2].Replace(',', '.'), CultureInfo.InvariantCulture);
        }

        foreach (var r in File.ReadLines(Path.Combine(slozka, "vynosy.csv")).Skip(1))
            _vynosy[int.Parse(r.Split(';')[0])] = double.Parse(r.Split(';')[1], CultureInfo.InvariantCulture);
    }

    public decimal Sazba(string kod, int vek)
    {
        if (!_sazby.TryGetValue(kod, out var d)) throw new KeyNotFoundException(kod);
        return d[Math.Min(vek, 32)];
    }

    public double Vynos(int rok) => _vynosy.TryGetValue(rok, out var v) ? v : throw new ArgumentException("rok " + rok);
    public decimal Sleva(string skupina) => Slevy.TryGetValue(skupina, out var s) ? s : 0m;
}

public class Sluzba(Sazebnik sazebnik)
{
    private const decimal Minimum = 150m;

    // 1: přepínač, výčet, postupné přiřazování, minimum, dvojí zaokrouhlení
    public Odpoved Splatka(Zadost z)
    {
        if (z.Castka < 1200 || z.Castka > 500000) throw new ArgumentOutOfRangeException(nameof(z.Castka));
        decimal koef;
        switch (z.Zpusob)
        {
            case Zpusob.Rocne: koef = 1.00m; break;
            case Zpusob.Pololetne: koef = 1.02m; break;
            case Zpusob.Mesicne: koef = z.Castka > 24000 ? 1.03m : 1.05m; break;
            default: throw new ArgumentException("způsob");
        }

        var splatka = z.Castka * koef / (int)z.Zpusob;
        splatka = Math.Round(splatka);
        if (splatka < Minimum) splatka = Minimum;
        if (z.Kurak && z.Doba >= 10) splatka = Math.Floor(splatka * 1.1m);
        return new Odpoved { Castka = splatka };
    }

    // 2: double, Pow, řada v List, break
    public List<decimal> Zhodnoceni(int pocatek, int let, decimal tum, decimal vklad)
    {
        if (let is < 1 or > 6) throw new ArgumentException("let");
        if (tum < 0) throw new ArgumentException("tum");
        var ven = new List<decimal>();
        double stav = 0;
        for (int i = 0; i < let; i++)
        {
            var vynos = sazebnik.Vynos(pocatek + i) / 100.0;
            double podil = Math.Max(0, vynos * 0.85 - (double)tum / 100);
            stav = (stav + (double)vklad) * (1 + podil);
            if (i > 0 && i % 3 == 0) stav += 10;
            ven.Add(Math.Round((decimal)stav, 2, MidpointRounding.AwayFromZero));
        }

        return ven;
    }

    // 3: while, hledání, out
    public decimal DobaSplaceni(decimal dluh, decimal splatka, decimal urok)
    {
        if (dluh <= 0 || splatka <= 0 || urok < 0 || urok > 20) throw new ArgumentException();
        if (dluh > 100 * splatka) throw new ArgumentException("malá splátka");
        int mesicu = 0;
        decimal zbyva = dluh;
        while (zbyva > 0)
        {
            Uroc(zbyva, urok, out var u);
            zbyva = zbyva + u - splatka;
            mesicu++;
            if (mesicu >= 240) break;
        }

        return mesicu;
    }

    private static void Uroc(decimal zbyva, decimal urok, out decimal u) => u = Math.Round(zbyva * urok / 1200m, 2);

    // 4: slovník se složeným klíčem ze zdroje dat, tabulka v kódu, dřívější návrat
    public decimal Prirazka(string kod, int vek, int skupina, decimal castka)
    {
        if (string.IsNullOrWhiteSpace(kod)) throw new ArgumentException("kód");
        if (vek < 30) return 0m;
        if (castka < 0) throw new ArgumentException("částka");
        var sazba = sazebnik.Sazba(kod.Trim(), vek);
        var zaklad = castka / 1000m * sazba;
        var prirazka = Sazebnik.Prirazky[skupina];
        if (kod.ToUpper() == "PLUS" && skupina == 3) prirazka /= 2;
        var vysledek = zaklad * (1 + prirazka) * (1 - sazebnik.Sleva(kod.Substring(0, 1)));
        return Math.Ceiling(vysledek * 10) / 10;
    }

    // 5: LINQ, lokální funkce, celočíselné dělení, foreach
    public decimal Souhrn(int a, int b, decimal c)
    {
        if (a < 0 || a > 30) throw new ArgumentException();
        decimal Dil(int k) => c / (k + 1);
        var soucet = Enumerable.Range(1, a).Select(k => Dil(k) * (k % 2 == 0 ? 1 : -1)).Sum();
        var strop = new[] { 10m, 20m, 30m }.Max();
        foreach (var x in new[] { 1, 2, 3 }) soucet += x * (b / 4);
        return Math.Round(Math.Min(Math.Abs(soucet), strop), 2, MidpointRounding.AwayFromZero);
    }

    // 6: klesající smyčka, do-while, dělení nulou
    public decimal Zpetne(int n, int d)
    {
        if (n > 40) throw new ArgumentException();
        decimal h = 1;
        for (var i = n; i > 0; i--) h = h * 0.98m + 1m / i;
        var k = 0;
        do { h += 0.5m; k += 2; } while (k < n);
        return Math.Round(h / (d - 3), 4);
    }

    // 7: řada s návazností na předchozí prvek, minimum v posledním roce
    public decimal[] Uver(decimal castka, int doba)
    {
        if (doba < 2 || doba > 30) throw new ArgumentException();
        if (castka < 10000m || castka % 1000 != 0) throw new ArgumentException();
        var r = new decimal[doba];
        r[0] = castka;
        for (var rok = 1; rok < doba; rok++)
        {
            r[rok] = Math.Round(r[rok - 1] - castka / doba, 0, MidpointRounding.AwayFromZero);
            if (rok == doba - 1) r[rok] = 0;
        }

        return r;
    }

    // 8: první rok, kdy se něco stane; návrat zevnitř smyčky
    public decimal PrvniRok(decimal castka, decimal mez)
    {
        if (castka <= 0) throw new ArgumentException();
        for (var i = 0; i < 25; i++)
        {
            castka *= 1.03m;
            if (castka > mez) return i;
        }

        return -1;
    }

    private decimal _pamet;

    // 9: stav mezi voláními – výklad to musí odmítnout
    public decimal SeStavem(decimal x)
    {
        _pamet += x;
        return _pamet;
    }
}
