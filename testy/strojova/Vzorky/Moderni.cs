namespace Vzorky;

// Obraty novějšího C#: async, vlastní typ pro peníze, datum, strategie za rozhraním, with, seznam záznamů, tabulka [,].
public readonly record struct Penize(decimal Castka)
{
    public static Penize Nula => new(0m);
    public static Penize operator +(Penize a, Penize b) => new(a.Castka + b.Castka);
    public static Penize operator -(Penize a, Penize b) => new(a.Castka - b.Castka);
    public static Penize operator *(Penize a, decimal k) => new(a.Castka * k);
    public static bool operator <(Penize a, Penize b) => a.Castka < b.Castka;
    public static bool operator >(Penize a, Penize b) => a.Castka > b.Castka;
    public static implicit operator Penize(decimal castka) => new(castka);
    public static explicit operator decimal(Penize p) => p.Castka;
    public Penize Zaokrouhli(int mist) => new(Math.Round(Castka, mist, MidpointRounding.AwayFromZero));
}

public interface ISazebnik
{
    Task<decimal> DejSazbuAsync(string kod, int vek, CancellationToken ct);
}

public sealed class SazebnikZeSouboru(Sazebnik sazebnik) : ISazebnik
{
    public async Task<decimal> DejSazbuAsync(string kod, int vek, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        return await Task.FromResult(sazebnik.Sazba(kod, vek));
    }
}

public sealed class SazebnikNaZkousku : ISazebnik
{
    public Task<decimal> DejSazbuAsync(string kod, int vek, CancellationToken ct) => Task.FromResult(1m);
}

public interface ITarif
{
    decimal Prirazka { get; }
    decimal Koeficient(int vek);
}

public abstract class TarifZaklad : ITarif
{
    public virtual decimal Prirazka => 0m;
    public abstract decimal Koeficient(int vek);
}

public sealed class TarifStandard : TarifZaklad
{
    public override decimal Koeficient(int vek) => vek < 26 ? 1.2m : 1m;
}

public sealed class TarifSenior(int odVeku) : TarifZaklad
{
    public override decimal Prirazka => 25m;
    public override decimal Koeficient(int vek) => vek >= odVeku ? 1.5m + 0.01m * (vek - odVeku) : 1.5m;
}

public sealed record Pohyb(int Mesic, decimal Urok, decimal Zustatek);

public sealed class Moderni(ISazebnik sazebnik)
{
    private static readonly decimal[,] Koeficienty =
    {
        { 1.00m, 1.05m, 1.10m },
        { 1.20m, 1.30m, 1.45m },
    };

    private static readonly List<int> Vyrazene = new() { 66, 67 };
    private static readonly decimal[] Doplatky = { 3m, 5m, 8m };
    private static readonly Dictionary<int, decimal> Slevy = new() { [30] = 1.5m, [40] = 2m };

    private static readonly Dictionary<string, ITarif> Tarify = new()
    {
        ["ST"] = new TarifStandard(),
        ["SE"] = new TarifSenior(60),
    };

    // await, rozhraní, vlastní typ pro peníze
    public async Task<Penize> PojistneAsync(string kod, int vek, Penize castka, CancellationToken ct = default)
    {
        if (castka < 1000m || castka > 1_000_000m) throw new ArgumentException("částka");
        var sazba = await sazebnik.DejSazbuAsync(kod, vek, ct).ConfigureAwait(false);
        var pojistne = castka * (sazba / 1000m) + 12.5m;
        if (pojistne > 900m) pojistne -= 10m;
        return pojistne.Zaokrouhli(1);
    }

    // rozdíl dvou dat, AddDays, den v týdnu
    public decimal Alikvotni(DateTime od, DateOnly konec, decimal rocni)
    {
        var posledni = konec.ToDateTime(TimeOnly.MinValue);
        if (posledni < od) throw new ArgumentException("období");
        if (rocni <= 0m) throw new ArgumentException("částka");
        var splatnost = od.AddDays(14);
        while (splatnost.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday) splatnost = splatnost.AddDays(1);
        var dni = (posledni - od).Days + 1;
        var rok = DateTime.IsLeapYear(od.Year) ? 366 : 365;
        var ven = rocni * dni / rok;
        if (posledni > splatnost) ven += splatnost.Day;
        return Math.Round(ven, 2, MidpointRounding.AwayFromZero);
    }

    // tabulka objektů za rozhraním, tabulka [,], objekt vybraný podmínkou
    public decimal Tarifni(string kod, int vek, int trida, decimal zaklad)
    {
        if (vek is < 18 or > 90) throw new ArgumentException("věk");
        if (Vyrazene.Contains(vek)) throw new ArgumentException("vyřazený věk");
        if (trida < 0 || trida >= Koeficienty.GetLength(1)) throw new ArgumentException("třída");
        if (!Tarify.TryGetValue(kod, out var tarif)) throw new ArgumentException("tarif");
        ITarif druhy = vek > 50 ? new TarifSenior(70) : new TarifStandard();
        var k = Koeficienty[vek > 40 ? 1 : 0, trida];
        return Math.Round(zaklad * k * tarif.Koeficient(vek) + tarif.Prirazka + druhy.Koeficient(vek) + Doplatky[^1] - Slevy.GetValueOrDefault(vek), 2);
    }

    // záznam, který se v každém kroku vymění za jiný, a seznam záznamů
    public List<Pohyb> Sporeni(decimal vklad, int mesicu, decimal urokProcent)
    {
        if (vklad <= 0m || mesicu < 1 || mesicu > 60 || urokProcent < 0m || urokProcent > 20m) throw new ArgumentException("vstup");
        var stav = new Pohyb(0, 0m, vklad);
        var ven = new List<Pohyb> { stav };
        for (var m = 1; m <= mesicu; m++)
        {
            var urok = Math.Round(stav.Zustatek * urokProcent / 1200m, 2);
            stav = m % 12 == 0 ? stav with { Mesic = m, Urok = urok, Zustatek = stav.Zustatek + urok - 15m } : new Pohyb(m, urok, stav.Zustatek + urok);
            ven.Add(stav);
        }

        return ven;
    }
}
