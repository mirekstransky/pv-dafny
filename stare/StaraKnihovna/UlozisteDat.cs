using System.Globalization;

namespace StaraKnihovna;

public sealed class SazbyProduktu
{
    public decimal Alfa { get; init; }
    public decimal Beta { get; init; }
    public decimal Gama { get; init; }
}

/// <summary>Produktový katalog a úmrtnostní tabulky. Čte se jednou a drží v paměti.</summary>
public sealed class UlozisteDat
{
    private readonly string _slozka;
    private decimal[]? _umrtnost;
    private Dictionary<string, SazbyProduktu>? _sazby;

    public UlozisteDat(string slozka) => _slozka = slozka;

    public decimal[] Umrtnost()
    {
        if (_umrtnost != null) return _umrtnost;
        var radky = File.ReadAllLines(Path.Combine(_slozka, "umrtnostni-tabulka-ilustrativni.csv"));
        var q = new List<decimal>();
        foreach (var radek in radky.Skip(1))
        {
            if (string.IsNullOrWhiteSpace(radek)) continue;
            var casti = radek.Split(';');
            q.Add(decimal.Parse(casti[1], CultureInfo.InvariantCulture) / 100000m);
        }
        return _umrtnost = q.ToArray();
    }

    public SazbyProduktu Sazby(string kodProduktu)
    {
        if (_sazby == null)
        {
            _sazby = new Dictionary<string, SazbyProduktu>(StringComparer.Ordinal);
            foreach (var radek in File.ReadAllLines(Path.Combine(_slozka, "katalog-nakladu.csv")).Skip(1))
            {
                if (string.IsNullOrWhiteSpace(radek)) continue;
                var c = radek.Split(';');
                _sazby[c[0]] = new SazbyProduktu
                {
                    Alfa = decimal.Parse(c[1], CultureInfo.InvariantCulture) / 10000m,
                    Beta = decimal.Parse(c[2], CultureInfo.InvariantCulture) / 10000m,
                    Gama = decimal.Parse(c[3], CultureInfo.InvariantCulture) / 10000m,
                };
            }
        }
        if (!_sazby.TryGetValue(kodProduktu, out var s))
            throw new KeyNotFoundException("Produkt " + kodProduktu + " není v katalogu.");
        return s;
    }
}
