namespace Trideni;

// Vymyšlený bonus: platí nejvyšší pásmo, na které vklad dosáhne. Aggregate strojový výklad neumí.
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
        var pasmo = Pasma.Where(p => vklad >= p.Od).Aggregate((Pasmo?)null, (a, b) => a is null || b.Od > a.Od ? b : a);
        return pasmo is null ? 0m : Math.Round(vklad * pasmo.Procento / 100m, 2, MidpointRounding.AwayFromZero);
    }
}
