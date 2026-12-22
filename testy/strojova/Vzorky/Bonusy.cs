namespace Vzorky;

// Různé výstupy jednoho výpočtu, seznam chyb, hledání s proměnnou, která začíná na null, text čtený po znacích.
public sealed class Bonusy
{
    public sealed record Vysledek(decimal Celkem, decimal[] PoLetech);

    private sealed record Pasmo(int OdRoku, decimal Procento);

    private static readonly List<Pasmo> Pasma = new() { new(5, 1.5m), new(1, 0.5m), new(10, 2m) };

    public Vysledek Spocti(string odpovedi, int roky, decimal vklad)
    {
        var chyby = new List<string>();
        if (roky is < 1 or > 20) chyby.Add("roky");
        if (vklad < 100m) chyby.Add("vklad");
        if (odpovedi.Length > roky) chyby.Add("odpovědi");
        if (chyby.Count > 0) throw new ArgumentException(string.Join(", ", chyby));

        var poLetech = new decimal[roky];
        var celkem = 0m;
        for (var rok = 1; rok <= roky; rok++)
        {
            Pasmo? pasmo = null;
            foreach (var p in Pasma)
                if (rok >= p.OdRoku && (pasmo is null || p.OdRoku > pasmo.OdRoku)) pasmo = p;
            var odmitl = rok <= odpovedi.Length && odpovedi.Substring(rok - 1, 1) == "N";
            poLetech[rok - 1] = odmitl ? 0m : Math.Round(vklad * pasmo!.Procento / 100m, 2, MidpointRounding.AwayFromZero);
            celkem += poLetech[rok - 1];
        }
        return new Vysledek(celkem, poLetech);
    }
}
