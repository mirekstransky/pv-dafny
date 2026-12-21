#nullable enable
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;

namespace PojistnaMatematika;

/// <summary>
/// Úmrtnostní tabulka načtená z dat. Vznikne jen tehdy, když projde
/// ověřeným validátorem (Dafny: OvereniTabulky.JePlatna), takže každá
/// existující instance splňuje předpoklady dokázaných výpočtů.
/// </summary>
public sealed class UmrtnostniTabulka
{
    internal Dafny.ISequence<BigInteger> Hodnoty { get; }

    /// <summary>Počet věků v tabulce (věky 0 … PocetVeku − 1).</summary>
    public int PocetVeku { get; }

    public int MaximalniVek => PocetVeku - 1;

    private UmrtnostniTabulka(Dafny.ISequence<BigInteger> hodnoty, int pocetVeku)
    {
        Hodnoty = hodnoty;
        PocetVeku = pocetVeku;
    }

    /// <summary>Tabulka z hodnot „na 100 000“; pozice v seznamu je věk.</summary>
    public static UmrtnostniTabulka ZHodnot(IEnumerable<int> qNa100000)
    {
        ArgumentNullException.ThrowIfNull(qNa100000);
        var pole = qNa100000.Select(q => new BigInteger(q)).ToArray();
        var posloupnost = Dafny.Sequence<BigInteger>.FromArray(pole);

        // Dokázaný validátor: true právě tehdy, když tabulka splňuje pravidla
        // ze specifikace 00.
        if (!global::OvereniTabulky.__default.JePlatna(posloupnost))
        {
            throw new ArgumentException(
                "Úmrtnostní tabulka není platná: musí být neprázdná, každá hodnota " +
                "mezi 0 a 100 000 a poslední věk musí mít hodnotu 100 000.");
        }

        return new UmrtnostniTabulka(posloupnost, pole.Length);
    }

    /// <summary>
    /// Načte CSV s hlavičkou <c>vek;q_na_100000</c>. Věky musí jít od 0 po
    /// jedné bez mezer (to je pravidlo 1 ze specifikace 00; hlídá ho tento
    /// neověřený kód, protože v Dafny je tabulka posloupnost a věk je pozice).
    /// </summary>
    public static UmrtnostniTabulka NactiCsv(string cesta)
    {
        var radky = File.ReadAllLines(cesta)
            .Select(r => r.Trim())
            .Where(r => r.Length > 0)
            .ToList();

        if (radky.Count == 0 || radky[0] != "vek;q_na_100000")
        {
            throw new ArgumentException($"Soubor {cesta}: chybí hlavička „vek;q_na_100000“.");
        }

        var hodnoty = new List<int>();
        for (var i = 1; i < radky.Count; i++)
        {
            var casti = radky[i].Split(';');
            if (casti.Length != 2
                || !int.TryParse(casti[0], NumberStyles.None, CultureInfo.InvariantCulture, out var vek)
                || !int.TryParse(casti[1], NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out var q))
            {
                throw new ArgumentException($"Soubor {cesta}, řádek {i + 1}: čekám „věk;hodnota“ (celá čísla).");
            }

            if (vek != i - 1)
            {
                throw new ArgumentException(
                    $"Soubor {cesta}, řádek {i + 1}: věky musí jít od 0 po jedné, čekám {i - 1}, je {vek}.");
            }

            hodnoty.Add(q);
        }

        return ZHodnot(hodnoty);
    }
}
