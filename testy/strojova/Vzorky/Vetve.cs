namespace Vzorky;

// Větve, do kterých se náhodou netrefí: význam hodnoty závisí na druhu změny, kontrola chybějícího objektu, nedosažitelná větev a „kontrolní číslo“.
public sealed class Vetve
{
    public sealed record Zmena(string Druh, decimal Hodnota);

    public decimal Pojistne(Zmena? zmena, int vek, int doba, decimal castka)
    {
        if (zmena == null) throw new ArgumentNullException(nameof(zmena));
        if (vek < 18 || doba < 1 || vek + doba > 75 || castka < 10_000m) throw new ArgumentException("vstup");
        switch (zmena.Druh)
        {
            case "CASTKA":
                if (zmena.Hodnota < 10_000m) throw new ArgumentException("pod minimem");
                castka = zmena.Hodnota;
                break;
            case "DOBA":
                var nova = (int)zmena.Hodnota;
                if (nova < 1 || nova == doba) throw new ArgumentException("doba");
                if (vek + nova > 75) throw new ArgumentException("věk na konci");
                doba = nova;
                break;
            default:
                throw new ArgumentException("druh");
        }
        var sazba = vek + doba > 75 ? 9m : doba >= 30 ? 2.5m : 3m;      // první možnost už nastat nemůže
        return Math.Round(castka * sazba / 1000m, 0, MidpointRounding.AwayFromZero);
    }

    // Kontrolní číslo je schválně zašmodrchané: vhodný vstup nenajde náhoda, cílené hledání ani řešič.
    public decimal Sleva(int cisloKlienta, decimal pojistne)
    {
        if (cisloKlienta < 1 || pojistne <= 0m) throw new ArgumentException("vstup");
        long kontrola = cisloKlienta;
        for (var i = 0; i < 6; i++) kontrola = (kontrola * kontrola + 7) % 1000003;
        var procento = 5m;
        if (kontrola == 796836) procento = 50m;
        return Math.Round(pojistne * procento / 100m, 2);
    }
}
