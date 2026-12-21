#nullable enable
using System;
using System.Numerics;

namespace PojistnaMatematika;

/// <summary>
/// Převody jednotek mezi veřejným rozhraním (Kč, procenta) a dokázaným kódem
/// (haléře a bazické body jako celá čísla).
///
/// Ručně psaný základ knihovny, nedokázaný. Proto jen převádí a odmítá
/// hodnoty, které převést přesně nejde. Jestli je hodnota platným vstupem
/// výpočtu, rozhoduje až dokázaná brána.
/// </summary>
public static class Prevody
{
    /// <summary>Kč na haléře. Víc než dvě desetinná místa se odmítnou.</summary>
    public static BigInteger Halere(decimal kc, string nazev)
    {
        var halere = PresnyNasobek(kc, nazev, "částka", "dvě desetinná místa");
        return new BigInteger(halere);
    }

    /// <summary>Procenta na bazické body. Víc než dvě desetinná místa se odmítnou.</summary>
    public static BigInteger BazickeBody(decimal procenta, string nazev)
    {
        var body = PresnyNasobek(procenta, nazev, "hodnota v procentech", "dvě desetinná místa");
        return new BigInteger(body);
    }

    /// <summary>Text (například kód produktu) na posloupnost znaků Dafny.</summary>
    public static Dafny.ISequence<Dafny.Rune> Text(string text, string nazev)
    {
        ArgumentNullException.ThrowIfNull(text, nazev);
        for (var i = 0; i < text.Length; i++)
        {
            if (char.IsHighSurrogate(text[i]) && i + 1 < text.Length && char.IsLowSurrogate(text[i + 1]))
            {
                i++;
            }
            else if (char.IsSurrogate(text[i]))
            {
                throw new ArgumentException("Text není platný (poškozené kódování znaků).", nazev);
            }
        }

        return Dafny.Sequence<Dafny.Rune>.UnicodeFromString(text);
    }

    /// <summary>Haléře na Kč.</summary>
    public static decimal Kc(BigInteger halere) => (decimal)halere / 100m;

    private static decimal PresnyNasobek(decimal hodnota, string nazev, string co, string presnost)
    {
        decimal nasobek;
        try
        {
            nasobek = hodnota * 100m;
        }
        catch (OverflowException)
        {
            throw new ArgumentException($"Hodnota {hodnota} je mimo rozsah.", nazev);
        }

        if (nasobek != decimal.Truncate(nasobek))
        {
            throw new ArgumentException($"{co} {hodnota} má víc než {presnost}.", nazev);
        }

        return nasobek;
    }
}
