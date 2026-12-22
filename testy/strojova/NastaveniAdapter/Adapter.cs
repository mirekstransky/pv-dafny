using Nastaveni;

namespace NastaveniAdapter;

public static class Adapter
{
    private static Sazby? _sazby;

    public static void Inicializuj(string slozka) => _sazby = new Sazby(slozka);
    public static decimal Pojistne(int vek, decimal castkaKc) => _sazby!.Pojistne(vek, castkaKc);
    public static decimal Poplatek(decimal vkladKc) => Vypocty.Poplatek(vkladKc);
    public static decimal Body(int smluv, int bodu) => Vypocty.Body(smluv, bodu);

    // Tady (na rozdíl od knihovny) přetečení nikdo nehlídá.
    public static decimal Halere(decimal cenaKc, int kusu)
    {
        if (cenaKc < 0m || cenaKc > 100000m || kusu < 1 || kusu > 1000) throw new ArgumentException("cena");
        var halere = (int)(cenaKc * 100m) * kusu;
        return halere / 100m;
    }

    public static decimal Uzke(int x)
    {
        if (x < 0 || x > 5000) throw new ArgumentException("x");
        var kod = (byte)x;
        return kod;
    }
}
