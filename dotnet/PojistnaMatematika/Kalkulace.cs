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

    /// <summary>
    /// Roční brutto pojistné smíšeného pojištění placeného prvních
    /// <paramref name="dobaPlaceni"/> let (specifikace 05).
    /// </summary>
    public static decimal BruttoPojistne(
        UmrtnostniTabulka tabulka, KatalogNakladu katalog, string produkt,
        decimal urokProcent, int vek, int doba, int dobaPlaceni, decimal castkaKc)
    {
        var (kod, urokBp, castka) = ZkontrolujSmlouvuSNaklady(
            tabulka, katalog, produkt, urokProcent, vek, doba, dobaPlaceni, castkaKc);
        var halere = global::BruttoPojistneAZillmerovanaRezerva.__default.BruttoPojistne(
            tabulka.Hodnoty, katalog.Polozky, kod, urokBp, vek, doba, dobaPlaceni, castka);
        return NaKc(halere);
    }

    /// <summary>
    /// Zillmerovaná brutto rezerva na konci každého roku 0 … doba (specifikace 05).
    /// Výsledek má <c>doba + 1</c> prvků; index je rok.
    /// </summary>
    public static IReadOnlyList<decimal> PrubehZillmerovaneRezervy(
        UmrtnostniTabulka tabulka, KatalogNakladu katalog, string produkt,
        decimal urokProcent, int vek, int doba, int dobaPlaceni, decimal castkaKc)
    {
        var (kod, urokBp, castka) = ZkontrolujSmlouvuSNaklady(
            tabulka, katalog, produkt, urokProcent, vek, doba, dobaPlaceni, castkaKc);
        var halere = global::BruttoPojistneAZillmerovanaRezerva.__default.PrubehRezervy(
            tabulka.Hodnoty, katalog.Polozky, kod, urokBp, vek, doba, dobaPlaceni, castka);
        return halere.CloneAsArray().Select(NaKc).ToList();
    }

    /// <summary>Zillmerovaná brutto rezerva na konci roku <paramref name="rok"/> (specifikace 05).</summary>
    public static decimal ZillmerovaRezerva(
        UmrtnostniTabulka tabulka, KatalogNakladu katalog, string produkt,
        decimal urokProcent, int vek, int doba, int dobaPlaceni, decimal castkaKc, int rok)
    {
        var (kod, urokBp, castka) = ZkontrolujSmlouvuSNaklady(
            tabulka, katalog, produkt, urokProcent, vek, doba, dobaPlaceni, castkaKc);
        if (rok < 0 || rok > doba)
        {
            throw new ArgumentException($"Rok {rok} je mimo pojistnou dobu (0 až {doba}).", nameof(rok));
        }

        var halere = global::BruttoPojistneAZillmerovanaRezerva.__default.PrubehRezervy(
            tabulka.Hodnoty, katalog.Polozky, kod, urokBp, vek, doba, dobaPlaceni, castka);
        return NaKc(halere.Select(rok));
    }

    /// <summary>
    /// Redukce pojistné částky (převod do splaceného stavu) ke konci roku
    /// <paramref name="rok"/> (specifikace 06). Vstupy jsou údaje původního
    /// pojištění; rok je 0 až <c>doba − 1</c>.
    /// </summary>
    public static VysledekRedukce RedukovanaPojistnaCastka(
        UmrtnostniTabulka tabulka, decimal urokProcent, int vek, int doba, decimal castkaKc, int rok)
    {
        // Totéž, co v Dafny říká RedukcePojistneCastkySpec.PlatnyVstup:
        // smlouva jako ve specifikaci 01 a rok 0 až doba − 1.
        var (urokBp, castka) = ZkontrolujSmlouvu(tabulka, urokProcent, vek, doba, castkaKc);
        if (rok < 0 || rok >= doba)
        {
            throw new ArgumentException(
                $"Rok {rok} není pro redukci platný (0 až {doba - 1}).", nameof(rok));
        }

        var vysledek = global::RedukcePojistneCastky.__default.Vypocti(
            tabulka.Hodnoty, urokBp, vek, doba, castka, rok);
        if (vysledek.is_PrilisBrzy)
        {
            return new VysledekRedukce(StavRedukce.PrilisBrzy, null);
        }

        if (vysledek.is_PodMinimem)
        {
            return new VysledekRedukce(StavRedukce.PodMinimem, null);
        }

        return new VysledekRedukce(StavRedukce.Provedena, NaKc(vysledek.dtor_castkaHalere));
    }

    /// <summary>
    /// Současná hodnota jistého důchodu placeného měsíčně předem po dobu
    /// <paramref name="doba"/> let (specifikace 07).
    /// Kontroluje totéž, co v Dafny říká predikát
    /// MesicniJistyDuchodSpec.PlatnyVstup: splátka není záporná, doba je
    /// 1 až 50 let, úroková míra není záporná.
    /// </summary>
    public static decimal MesicniDuchod(decimal mesicniSplatkaKc, int doba, decimal urokProcent)
    {
        var splatka = NaHalere(mesicniSplatkaKc, nameof(mesicniSplatkaKc));
        if (splatka < 0)
        {
            throw new ArgumentException("Měsíční splátka nesmí být záporná.", nameof(mesicniSplatkaKc));
        }

        if (doba < 1 || doba > 50)
        {
            throw new ArgumentException("Doba musí být 1 až 50 let.", nameof(doba));
        }

        var urokBp = NaBazickeBody(urokProcent, nameof(urokProcent));
        var halere = global::MesicniJistyDuchod.__default.Vypocti(splatka, doba, urokBp);
        return NaKc(halere);
    }

    /// <summary>
    /// Jednorázové pojistné smíšeného pojištění počítané přes komutační čísla
    /// zaokrouhlená na 6 desetinných míst (specifikace 08).
    /// Vrací částku v Kč, nebo <c>null</c>, když je výsledek <c>NELZE</c>
    /// (komutační číslo D_x vyšlo po zaokrouhlení nula). <c>NELZE</c> není
    /// odmítnutí vstupu, je to řádný výsledek pro platný vstup.
    /// Kontroluje totéž, co v Dafny říká predikát
    /// JednorazovePojistneKomutacniSpec.PlatnyVstup, tedy totéž co specifikace 01.
    /// </summary>
    public static decimal? JednorazovePojistneKomutacni(
        UmrtnostniTabulka tabulka, decimal urokProcent, int vek, int doba, decimal castkaKc)
    {
        var (urokBp, castka) = ZkontrolujSmlouvu(tabulka, urokProcent, vek, doba, castkaKc);
        var vysledek = global::JednorazovePojistneKomutacni.__default.Vypocti(
            tabulka.Hodnoty, urokBp, vek, doba, castka);
        return vysledek.is_Nelze ? null : NaKc(vysledek.dtor_halere);
    }

    // ------------------------------------------------------------------
    // Kontroly předpokladů a převody jednotek
    // ------------------------------------------------------------------

    /// <summary>
    /// Kontroluje totéž, co v Dafny říká predikát
    /// BruttoPojistneAZillmerovanaRezervaSpec.PlatnyVstup: smlouva jako ve
    /// specifikaci 01, produkt je v katalogu a doba placení je aspoň 1 rok
    /// a nejvýše pojistná doba. Platnost katalogu zaručuje typ
    /// <see cref="KatalogNakladu"/>; hledání produktu dělá dokázaný kód.
    /// </summary>
    private static (Dafny.ISequence<Dafny.Rune> Kod, BigInteger UrokBp, BigInteger CastkaHalere) ZkontrolujSmlouvuSNaklady(
        UmrtnostniTabulka tabulka, KatalogNakladu katalog, string produkt,
        decimal urokProcent, int vek, int doba, int dobaPlaceni, decimal castkaKc)
    {
        var (urokBp, castka) = ZkontrolujSmlouvu(tabulka, urokProcent, vek, doba, castkaKc);
        ArgumentNullException.ThrowIfNull(katalog);
        ArgumentNullException.ThrowIfNull(produkt);

        if (!katalog.Obsahuje(produkt))
        {
            throw new ArgumentException($"Produkt „{produkt}“ není v katalogu nákladů.", nameof(produkt));
        }

        if (dobaPlaceni < 1)
        {
            throw new ArgumentException("Doba placení musí být aspoň 1 rok.", nameof(dobaPlaceni));
        }

        if (dobaPlaceni > doba)
        {
            throw new ArgumentException(
                $"Doba placení ({dobaPlaceni}) nesmí být delší než pojistná doba ({doba}).", nameof(dobaPlaceni));
        }

        return (KatalogNakladu.NaKod(produkt), urokBp, castka);
    }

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

/// <summary>Jak dopadla redukce pojistné částky (specifikace 06).</summary>
public enum StavRedukce
{
    /// <summary>Redukce se provede, nová pojistná částka je v <see cref="VysledekRedukce.CastkaKc"/>.</summary>
    Provedena,

    /// <summary>Redukci provést nelze, pojištění trvá méně než dva roky (kód PRILIS-BRZY).</summary>
    PrilisBrzy,

    /// <summary>Redukci provést nelze, redukovaná částka by byla nižší než 10 000 Kč (kód POD-MINIMEM).</summary>
    PodMinimem,
}

/// <summary>
/// Výsledek redukce pojistné částky (specifikace 06): právě jedna ze tří
/// možností. <see cref="CastkaKc"/> je vyplněná jen při stavu
/// <see cref="StavRedukce.Provedena"/> a je v celých korunách.
/// </summary>
public readonly record struct VysledekRedukce(StavRedukce Stav, decimal? CastkaKc);
