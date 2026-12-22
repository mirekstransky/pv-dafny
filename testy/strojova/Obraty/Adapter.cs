using System.Globalization;

namespace Obraty;

public enum Frekvence { Rocne = 1, Pololetne = 2, Mesicne = 12 }

public sealed record Pasmo(decimal Od, decimal Do, decimal Sazba);

public sealed record Osoba(string Skupina, decimal Castka, int Vek);

public readonly record struct Penize(decimal Castka)
{
    public static Penize operator +(Penize a, Penize b) => new(a.Castka + b.Castka);
    public Penize NaKoruny() => new(Math.Floor(Castka));
}

public sealed record Rok(int Poradi, DateOnly Vyroci, Penize Stav);

public interface IKoeficient { decimal Urci(int vek); }
public sealed class KoeficientVeku : IKoeficient { public decimal Urci(int vek) => vek < 26 ? 1.3m : 1m; }
public sealed class KoeficientSenior : IKoeficient { public decimal Urci(int vek) => vek > 70 ? 1.2m : 1m; }

public sealed class Tarif
{
    private readonly IReadOnlyList<IKoeficient> _koeficienty = new IKoeficient[] { new KoeficientVeku(), new KoeficientSenior() };
    public decimal Spocti(int vek, decimal zaklad) => _koeficienty.Aggregate(zaklad, (h, k) => h * k.Urci(vek));
}

/// <summary>Zápisy, na kterých stroj skončil při slepých zkouškách. Každá metoda je jeden.</summary>
public static class Adapter
{
    private static readonly List<Pasmo> Pasma = new() { new(0, 1000, 5m), new(1000, 5000, 4m), new(5000, 1_000_000, 3m) };
    private static readonly Tarif Pravidla = new();

    private static List<Osoba> Osoby(decimal a, decimal b, decimal c, int vek) => new() { new("A", a, vek), new("B", b, vek + 1), new("A", c, vek + 2) };

    // čísla, která mohou chybět
    public static decimal Chybejici(int vek, decimal castka) { decimal? sazba = vek > 60 ? null : vek > 30 ? 2m : 1m; decimal? k = sazba * castka + 1m; return k ?? -1m; }
    public static decimal Limit(int vek, decimal castka) { int? limit = vek > 60 ? null : 30; if (vek < limit) return castka; if (limit == null) return 1m; return limit >= 30 && vek != limit ? 2m : 3m; }

    // LINQ nad objekty
    public static decimal Nejstarsi(decimal x, decimal y, decimal z, int vek) => Osoby(x, y, z, vek).OrderByDescending(o => o.Castka).First().Castka;
    public static decimal PodleCastky(decimal x, decimal y, decimal z, int vek) => Osoby(x, y, z, vek).Where(o => o.Vek > 20).OrderBy(o => o.Castka).Select(o => o.Castka * o.Vek).FirstOrDefault();
    public static decimal NejvyssiVek(decimal x, decimal y, decimal z, int vek) => Osoby(x, y, z, vek).MaxBy(o => o.Castka)!.Vek;
    public static decimal NejvicZDospelych(decimal x, decimal y, decimal z, int vek) => Osoby(x, y, z, vek).Where(o => o.Vek > 20).Max(o => o.Castka);
    public static decimal PraveJeden(decimal castka) => Pasma.SingleOrDefault(p => castka >= p.Od && castka < p.Do) is { } p ? p.Sazba * castka : throw new ArgumentException("mimo pásma");
    public static decimal Zhodnoceni(int doba, decimal castka) => Enumerable.Range(1, doba).Aggregate(castka, (s, r) => Math.Round(s * 1.02m, 2));

    // seznamy plněné ve smyčce
    private static IEnumerable<Rok> Prubeh(decimal castka, int doba, DateOnly pocatek)
    {
        var stav = new Penize(0m);
        for (var rok = 1; rok <= doba; rok++)
        {
            stav = (stav + new Penize(castka * 1.01m)).NaKoruny();
            yield return new Rok(rok, pocatek.AddYears(rok), stav);
        }
    }

    public static decimal StavKeDni(decimal castka, int doba, DateOnly pocatek, DateOnly den)
    {
        if (doba is < 1 or > 40 || castka <= 0) throw new ArgumentOutOfRangeException(nameof(doba));
        var uplynule = Prubeh(castka, doba, pocatek).ToList().TakeWhile(r => r.Vyroci <= den).ToList();
        return uplynule.LastOrDefault()?.Stav.Castka ?? 0m;
    }

    public static decimal Dvojice(decimal castka, int doba)
    {
        var platby = new List<(int Rok, decimal Kc)>();
        for (var i = 1; i <= doba && i < 60; i++) platby.Add((i, Math.Round(castka / i, 2)));
        decimal soucet = 0;
        foreach (var p in platby) soucet += p.Rok * p.Kc;
        return soucet;
    }

    public static decimal[] Doplnene(decimal castka, int doba)
    {
        if (doba is < 1 or > 30) throw new ArgumentOutOfRangeException(nameof(doba));
        var rada = new List<decimal>();
        for (var i = 0; i < doba && castka > 100; i++) { rada.Add(castka); castka = Math.Floor(castka / 2); }
        while (rada.Count < doba) rada.Add(0);
        return rada.ToArray();
    }

    public static decimal[] BezPocatku(decimal castka, int doba)
    {
        var stavy = new decimal[doba + 1];
        for (var i = 1; i <= doba; i++) stavy[i] = stavy[i - 1] + castka;
        var ven = new decimal[doba];
        Array.Copy(stavy, 1, ven, 0, doba);
        return ven;
    }

    // texty a výčty
    public static decimal SlozenyKlic(string kod, int varianta, decimal castka) => $"{kod}-{varianta}" switch { "A-1" => castka, "B-2" => castka * 2, _ => throw new ArgumentException("neznámá kombinace") };
    public static decimal Splatka(string frekvence, decimal castka) => Math.Round(castka / (int)Enum.Parse<Frekvence>(frekvence, ignoreCase: true), 2);
    public static decimal CisloZTextu(string kod, decimal castka) { if (!int.TryParse(kod, out var n)) throw new ArgumentException(nameof(kod)); return n > 10 ? castka * n : castka; }
    public static decimal Cifry(string kod, decimal castka) { decimal h = 0; foreach (var z in kod) if (z is >= '0' and <= '9') h += z - '0'; return h * castka; }

    // pravidla za společným rozhraním
    public static decimal PodlePravidel(int vek, decimal zaklad) => Pravidla.Spocti(vek, zaklad);

    // záporný počet kroků: mocnina se nesmí v textu počítat se záporným mocnitelem
    public static decimal Mocnina(decimal castka, int doba) { var q = 1m; for (var i = 0; i < doba; i++) q *= 1.01m; return Math.Round(castka * q, 2); }

    // tomuhle stroj nerozumí a musí to říct
    public static decimal Fronta(decimal castka) { var f = new Queue<decimal>(); f.Enqueue(castka); return f.Dequeue(); }
    public static decimal JineJmeno(int vek, decimal castka) { ref var c = ref castka; c += vek; return castka; }
    public static decimal PocitaDal(int delitel, decimal castka) { decimal h; try { h = castka / delitel; } catch (DivideByZeroException) { h = -1m; } return h; }
}
