namespace StaraSleva;

// „Starý kód“ pro testy rozdílového testu: cena po slevě, psaná ručně.
public static class Adapter
{
    public static decimal CenaPoSleve(decimal cenaKc, decimal slevaProcent)
    {
        if (cenaKc < 0m) throw new ArgumentException("Záporná cena.");
        if (slevaProcent < 0m || slevaProcent > 100m) throw new ArgumentException("Sleva mimo rozsah.");
        return Math.Round(cenaKc * (1m - slevaProcent / 100m), 2, MidpointRounding.AwayFromZero);
    }
}
