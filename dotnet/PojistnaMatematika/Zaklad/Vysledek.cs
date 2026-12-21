#nullable enable
using System;

namespace PojistnaMatematika;

/// <summary>
/// Výsledek výpočtu, který může skončit částkou, nebo kódem (například
/// <c>NELZE</c>, <c>PRILIS-BRZY</c>). Právě jedno z obojího je vyplněné.
/// Kód není odmítnutí vstupu: je to řádný výsledek pro platný vstup.
/// </summary>
public readonly record struct Vysledek
{
    /// <summary>Částka v Kč, pokud výpočet skončil částkou.</summary>
    public decimal? Castka { get; }

    /// <summary>Kód výsledku, pokud výpočet částkou neskončil.</summary>
    public string? Kod { get; }

    private Vysledek(decimal? castka, string? kod)
    {
        Castka = castka;
        Kod = kod;
    }

    public bool JeCastka => Castka.HasValue;

    public static Vysledek SCastkou(decimal castka) => new(castka, null);

    public static Vysledek SKodem(string kod) => new(null, kod ?? throw new ArgumentNullException(nameof(kod)));

    public override string ToString() => Kod ?? Castka!.Value.ToString("0.00");
}
