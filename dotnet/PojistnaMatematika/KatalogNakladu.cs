#nullable enable
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text;
using Spec = BruttoPojistneAZillmerovanaRezervaSpec;

namespace PojistnaMatematika;

/// <summary>
/// Katalog nákladů načtený z dat (specifikace 05). Vznikne jen tehdy, když
/// projde ověřeným validátorem (Dafny: OvereniKatalogu.JePlatny), takže každá
/// existující instance splňuje pravidla pro katalog: žádný kód produktu se
/// neopakuje, α a γ jsou mezi 0 % a 100 %, β je aspoň 0 % a menší než 100 %.
///
/// Tento soubor je psaný ručně a dokázaný NENÍ. Nic nepočítá ani
/// neporovnává: pravidla i hledání produktu dělá dokázaný kód.
/// </summary>
public sealed class KatalogNakladu
{
    private const string Hlavicka = "produkt;alfa_bp;beta_bp;gama_bp";

    internal Dafny.ISequence<Spec._IPolozkaKatalogu> Polozky { get; }

    /// <summary>Počet produktů v katalogu.</summary>
    public int PocetProduktu { get; }

    private KatalogNakladu(Dafny.ISequence<Spec._IPolozkaKatalogu> polozky, int pocetProduktu)
    {
        Polozky = polozky;
        PocetProduktu = pocetProduktu;
    }

    /// <summary>
    /// Je produkt v katalogu? Kódy se porovnávají přesně, znak po znaku
    /// (dokázané hledání OvereniKatalogu.Obsahuje).
    /// </summary>
    public bool Obsahuje(string produkt)
    {
        ArgumentNullException.ThrowIfNull(produkt);
        return global::OvereniKatalogu.__default.Obsahuje(Polozky, NaKod(produkt));
    }

    /// <summary>Katalog z položek; náklady jsou v bazických bodech (1 bod = 0,01 %).</summary>
    public static KatalogNakladu ZPolozek(IEnumerable<(string Produkt, int AlfaBp, int BetaBp, int GamaBp)> polozky)
    {
        ArgumentNullException.ThrowIfNull(polozky);
        return Vytvor(polozky.Select(p =>
            (p.Produkt, new BigInteger(p.AlfaBp), new BigInteger(p.BetaBp), new BigInteger(p.GamaBp))));
    }

    /// <summary>Načte CSV s hlavičkou <c>produkt;alfa_bp;beta_bp;gama_bp</c>.</summary>
    public static KatalogNakladu NactiCsv(string cesta) =>
        ZRadku(File.ReadAllLines(cesta, new UTF8Encoding(false, throwOnInvalidBytes: true)), $"Soubor {cesta}");

    /// <summary>
    /// Katalog z řádků CSV (první řádek je hlavička). Prázdné řádky se
    /// přeskakují. Kód produktu se bere přesně tak, jak je zapsaný, bez
    /// jakékoli úpravy. Náklady musí být celá čísla (celé bazické body, to je
    /// pravidlo 4 ze specifikace 05; hlídá ho tento neověřený kód, protože
    /// v Dafny jsou náklady typu int).
    /// </summary>
    public static KatalogNakladu ZRadku(IEnumerable<string> radkyCsv, string zdroj = "Katalog nákladů")
    {
        ArgumentNullException.ThrowIfNull(radkyCsv);
        var radky = radkyCsv.ToList();
        var prvni = radky.FindIndex(r => r.Length > 0);
        if (prvni < 0 || radky[prvni] != Hlavicka)
        {
            throw new ArgumentException($"{zdroj}: chybí hlavička „{Hlavicka}“.");
        }

        var polozky = new List<(string, BigInteger, BigInteger, BigInteger)>();
        for (var i = prvni + 1; i < radky.Count; i++)
        {
            if (radky[i].Length == 0)
            {
                continue;
            }

            var casti = radky[i].Split(';');
            if (casti.Length != 4
                || !CeleCislo(casti[1], out var alfa)
                || !CeleCislo(casti[2], out var beta)
                || !CeleCislo(casti[3], out var gama))
            {
                throw new ArgumentException(
                    $"{zdroj}, řádek {i + 1}: čekám „produkt;alfa;beta;gama“ s náklady v celých bazických bodech.");
            }

            polozky.Add((casti[0], alfa, beta, gama));
        }

        return Vytvor(polozky);
    }

    private static KatalogNakladu Vytvor(IEnumerable<(string Produkt, BigInteger AlfaBp, BigInteger BetaBp, BigInteger GamaBp)> polozky)
    {
        var pole = polozky
            .Select(p => Spec.PolozkaKatalogu.create(NaKod(p.Produkt), Spec.Naklady.create(p.AlfaBp, p.BetaBp, p.GamaBp)))
            .ToArray();
        var posloupnost = Dafny.Sequence<Spec._IPolozkaKatalogu>.FromArray(pole);

        // Dokázaný validátor: true právě tehdy, když katalog splňuje pravidla
        // ze specifikace 05.
        if (!global::OvereniKatalogu.__default.JePlatny(posloupnost))
        {
            throw new ArgumentException(
                "Katalog nákladů není platný: žádný kód produktu se nesmí opakovat, α a γ musí být " +
                "mezi 0 % a 100 % včetně a β aspoň 0 % a menší než 100 %.");
        }

        return new KatalogNakladu(posloupnost, pole.Length);
    }

    /// <summary>
    /// Převod textu na řetězec Dafny (posloupnost znaků Unicode). Žádná úprava
    /// textu: nic se neořezává ani nepřevádí na jinou velikost písmen.
    /// </summary>
    internal static Dafny.ISequence<Dafny.Rune> NaKod(string produkt)
    {
        ArgumentNullException.ThrowIfNull(produkt);
        for (var i = 0; i < produkt.Length; i++)
        {
            if (char.IsHighSurrogate(produkt[i]) && i + 1 < produkt.Length && char.IsLowSurrogate(produkt[i + 1]))
            {
                i++;
            }
            else if (char.IsSurrogate(produkt[i]))
            {
                throw new ArgumentException("Kód produktu není platný text (poškozené kódování znaků).");
            }
        }

        return Dafny.Sequence<Dafny.Rune>.UnicodeFromString(produkt);
    }

    private static bool CeleCislo(string text, out BigInteger hodnota) =>
        BigInteger.TryParse(text, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out hodnota);
}
