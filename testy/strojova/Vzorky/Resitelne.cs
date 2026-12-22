namespace Vzorky;

// Větve, které náhodné vstupy netrefí: jedna je vzácná, druhá nastat nemůže. Obojí rozhodne řešič.
public static class Resitelne
{
    private static void Zkontroluj(decimal castka, int vek)
    {
        if (castka < 1000m || castka > 900000m) throw new ArgumentException("částka");
        if (vek < 18 || vek > 70) throw new ArgumentException("věk");
    }

    public static decimal Vzacna(decimal castka, int vek, int doba)
    {
        Zkontroluj(castka, vek);
        if (doba < 1 || doba > 40) throw new ArgumentException("doba");
        var zaklad = Math.Round(castka * vek / 1000m, 2, MidpointRounding.AwayFromZero);
        if (vek * doba == 1147 && castka % 7000m == 0m) zaklad += 100m;     // jen věk 31 a doba 37, nebo naopak
        return zaklad;
    }

    public static decimal Mrtva(decimal castka, int vek)
    {
        Zkontroluj(castka, vek);
        var sleva = vek < 30 ? 0.10m : 0.05m;
        var po = castka * (1m - sleva);
        if (po > castka - 50m) return 0m;
        return Math.Round(po, 2, MidpointRounding.AwayFromZero);
    }
}
