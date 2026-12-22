namespace Trideni;

// Vymyšlený bonus: platí nejvyšší pásmo, na které vklad dosáhne. Metodu, která volá sama sebe, strojový výklad neumí.
public sealed class Bonus
{
    private sealed record Pasmo(decimal Od, decimal Procento);

    private static readonly List<Pasmo> Pasma = new()
    {
        new(10_000m, 0.5m),
        new(100_000m, 1.25m),
        new(50_000m, 1m),
    };

    public decimal Vypocti(decimal vklad)
    {
        if (vklad < 500m || vklad > 1_000_000m) throw new ArgumentOutOfRangeException(nameof(vklad));
        var pasmo = Najdi(vklad, 0, null);
        return pasmo is null ? 0m : Math.Round(vklad * pasmo.Procento / 100m, 2, MidpointRounding.AwayFromZero);
    }

    private static Pasmo? Najdi(decimal vklad, int i, Pasmo? zatim)
    {
        if (i == Pasma.Count) return zatim;
        if (vklad >= Pasma[i].Od && (zatim is null || Pasma[i].Od > zatim.Od)) zatim = Pasma[i];
        return Najdi(vklad, i + 1, zatim);
    }
}
