#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;

namespace PojistnaMatematika;

/// <summary>
/// Tenká fasáda nad dokázaným kódem z Dafny.
///
/// Co dělá:  převádí běžné typy (decimal Kč, procenta, int) na typy Dafny
///           (haléře a bazické body jako celá čísla) a zpět
///           a ZA BĚHU kontroluje předpoklady dokázaných metod.
/// Co nedělá: nic nepočítá. Veškerá matematika je ve vygenerovaném kódu.
///
/// Tento soubor je psaný ručně a dokázaný NENÍ. Proto je záměrně krátký.
/// </summary>
public static class Kalkulace
{
    /// <summary>Jednorázové netto pojistné smíšeného pojištění (specifikace 01).</summary>
    public static decimal JednorazovePojistne(
        UmrtnostniTabulka tabulka, decimal urokProcent, int vek, int doba, decimal castkaKc)
    {
        var (urokBp, castka) = ZkontrolujSmlouvu(tabulka, urokProcent, vek, doba, castkaKc);
        var halere = global::JednorazovePojistne.__default.Vypocti(tabulka.Hodnoty, urokBp, vek, doba, castka);
        return NaKc(halere);
    }

    /// <summary>Roční netto pojistné smíšeného pojištění (specifikace 02).</summary>
    public static decimal RocniPojistne(
        UmrtnostniTabulka tabulka, decimal urokProcent, int vek, int doba, decimal castkaKc)
    {
        var (urokBp, castka) = ZkontrolujSmlouvu(tabulka, urokProcent, vek, doba, castkaKc);
        var halere = global::Rezerva.__default.RocniPojistne(tabulka.Hodnoty, urokBp, vek, doba, castka);
        return NaKc(halere);
    }

    /// <summary>
    /// Netto rezerva na konci každého roku 0 … doba (specifikace 02).
    /// Výsledek má <c>doba + 1</c> prvků; index je rok.
    /// </summary>
    public static IReadOnlyList<decimal> PrubehRezervy(
        UmrtnostniTabulka tabulka, decimal urokProcent, int vek, int doba, decimal castkaKc)
    {
        var (urokBp, castka) = ZkontrolujSmlouvu(tabulka, urokProcent, vek, doba, castkaKc);
        var halere = global::Rezerva.__default.Prubeh(tabulka.Hodnoty, urokBp, vek, doba, castka);
        return halere.CloneAsArray().Select(NaKc).ToList();
    }

    /// <summary>Odkupné (specifikace 03).</summary>
    public static decimal Odkupne(decimal rezervaKc, int rok, decimal srazkaProcent)
    {
        if (rok < 0)
        {
            throw new ArgumentException("Rok nesmí být záporný.", nameof(rok));
        }

        var srazkaBp = NaBazickeBody(srazkaProcent, nameof(srazkaProcent));
        if (srazkaBp > 10000)
        {
            throw new ArgumentException("Srážka musí být mezi 0 % a 100 %.", nameof(srazkaProcent));
        }

        var halere = global::OdkupneASplatky.__default.Odkupne(NaHalere(rezervaKc, nameof(rezervaKc)), rok, srazkaBp);
        return NaKc(halere);
    }

    /// <summary>Rozpad ročního pojistného do splátek (specifikace 03).</summary>
    public static IReadOnlyList<decimal> Splatky(decimal rocniPojistneKc, int pocetSplatek)
    {
        if (pocetSplatek is not (1 or 2 or 4 or 12))
        {
            throw new ArgumentException("Počet splátek musí být 1, 2, 4 nebo 12.", nameof(pocetSplatek));
        }

        var rocni = NaHalere(rocniPojistneKc, nameof(rocniPojistneKc));
        if (rocni < 0)
        {
            throw new ArgumentException("Roční pojistné nesmí být záporné.", nameof(rocniPojistneKc));
        }

        var halere = global::OdkupneASplatky.__default.Splatky(rocni, pocetSplatek);
        return halere.CloneAsArray().Select(NaKc).ToList();
    }

    // ------------------------------------------------------------------
    // Kontroly předpokladů a převody jednotek
    // ------------------------------------------------------------------

    /// <summary>
    /// Kontroluje totéž, co v Dafny říká predikát
    /// JednorazovePojistneSpec.PlatnyVstup. Platnost tabulky zaručuje typ
    /// <see cref="UmrtnostniTabulka"/>.
    /// </summary>
    private static (BigInteger UrokBp, BigInteger CastkaHalere) ZkontrolujSmlouvu(
        UmrtnostniTabulka tabulka, decimal urokProcent, int vek, int doba, decimal castkaKc)
    {
        ArgumentNullException.ThrowIfNull(tabulka);

        if (vek < 0)
        {
            throw new ArgumentException("Věk nesmí být záporný.", nameof(vek));
        }

        if (doba < 1)
        {
            throw new ArgumentException("Pojistná doba musí být aspoň 1 rok.", nameof(doba));
        }

        if ((long)vek + doba > tabulka.PocetVeku)
        {
            throw new ArgumentException(
                $"Věk + doba ({vek} + {doba}) přesahuje úmrtnostní tabulku (nejvýše {tabulka.PocetVeku}).");
        }

        var castka = NaHalere(castkaKc, nameof(castkaKc));
        if (castka < 0)
        {
            throw new ArgumentException("Pojistná částka nesmí být záporná.", nameof(castkaKc));
        }

        return (NaBazickeBody(urokProcent, nameof(urokProcent)), castka);
    }

    private static BigInteger NaHalere(decimal kc, string nazev)
    {
        var halere = kc * 100m;
        if (halere != decimal.Truncate(halere))
        {
            throw new ArgumentException($"Částka {kc} má víc než dvě desetinná místa.", nazev);
        }

        return new BigInteger(halere);
    }

    private static BigInteger NaBazickeBody(decimal procenta, string nazev)
    {
        var body = procenta * 100m;
        if (body != decimal.Truncate(body))
        {
            throw new ArgumentException($"Hodnota {procenta} % má víc než dvě desetinná místa.", nazev);
        }

        if (body < 0)
        {
            throw new ArgumentException("Procenta nesmí být záporná.", nazev);
        }

        return new BigInteger(body);
    }

    private static decimal NaKc(BigInteger halere) => (decimal)halere / 100m;
}
