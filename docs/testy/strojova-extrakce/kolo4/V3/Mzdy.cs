using System.Globalization;

namespace V3;

public record Zamestnanec(decimal ZakladniMzda, decimal Uvazek, int PocetDeti, bool Prohlaseni, bool Student, decimal PrumernyVydelek);

public record Polozka(string Kod, decimal Hodiny);

public record MzdovyVstup(Zamestnanec Zamestnanec, int Rok, int Mesic, IReadOnlyList<Polozka> Polozky, decimal Odmena, decimal Srazka);

public record RadekPasky(string Skupina, string Kod, decimal Castka);

public record VyplatniPaska(
    IReadOnlyList<RadekPasky> Radky,
    decimal HrubaMzda,
    decimal Pojistne,
    decimal Dan,
    decimal DanovyBonus,
    decimal Nahrady,
    decimal CistaMzda,
    decimal KVyplate,
    decimal NakladyZamestnavatele);

public static class PolozkyParser
{
    /// <summary>Formát „KOD:hodiny,KOD:hodiny“, hodiny s desetinnou tečkou. Prázdný text = nic.</summary>
    public static IReadOnlyList<Polozka> Rozeber(string text) =>
        text.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .Select(cast => cast.Split(':'))
            .Select(p => p.Length == 2
                ? new Polozka(p[0].Trim().ToUpperInvariant(), decimal.Parse(p[1], NumberStyles.AllowDecimalPoint, CultureInfo.InvariantCulture))
                : throw new FormatException("Položka musí mít tvar KOD:hodiny."))
            .ToList();
}

public static class MzdovyVypocet
{
    private const decimal MinimalniMzda = 20_800m;
    private const decimal SlevaPoplatnik = 2_570m;
    private const decimal SlevaStudent = 335m;
    private const decimal HraniceVyssiSazby = 139_671m;

    private static readonly Dictionary<string, decimal> Priplatky = new()
    {
        ["PRE"] = 0.25m, // přesčas
        ["NOC"] = 0.10m,
        ["VIK"] = 0.10m,
        ["SVA"] = 1.00m, // svátek
    };

    private static readonly string[] Absence = { "DOV", "NEM", "NEP", "OCR", "SVN" };

    private static readonly DateOnly[] PevneSvatky =
        new[] { (1, 1), (5, 1), (5, 8), (7, 5), (7, 6), (9, 28), (10, 28), (11, 17), (12, 24), (12, 25), (12, 26) }
            .Select(d => new DateOnly(2000, d.Item1, d.Item2)).ToArray();

    public static VyplatniPaska Spocitej(MzdovyVstup vstup)
    {
        var (zam, rok, mesic, polozky, odmena, srazka) = vstup;
        Over(vstup);

        var fond = FondHodin(rok, mesic) * zam.Uvazek;
        var hodiny = polozky
            .GroupBy(p => p.Kod)
            .ToDictionary(g => g.Key, g => g.Sum(p => p.Hodiny));

        decimal Hod(string kod) => hodiny.GetValueOrDefault(kod);

        var absence = Absence.Sum(Hod);
        if (absence > fond)
            throw new InvalidOperationException($"Absence {absence} h překračuje fond {fond} h.");
        if (Hod("PRE") > 0 && Hod("NEP") > 0)
            throw new InvalidOperationException("Přesčas nelze kombinovat s neplaceným volnem.");

        var odpracovano = fond - absence;
        var smluvni = zam.ZakladniMzda * zam.Uvazek;
        var zaHodinu = Math.Round(smluvni / fond, 2, MidpointRounding.AwayFromZero);
        var prumer = zam.PrumernyVydelek > 0 ? zam.PrumernyVydelek : zaHodinu;

        // základní mzda krácená podle odpracovaných hodin, plný měsíc bez přepočtu
        var zaklad = absence == 0 ? smluvni : Math.Round(smluvni * odpracovano / fond, 0, MidpointRounding.AwayFromZero);

        var radky = new List<RadekPasky> { new("ZAKLAD", "ZAK", zaklad) };

        radky.AddRange(
            from h in hodiny
            where Priplatky.ContainsKey(h.Key) && h.Value > 0
            orderby h.Key
            let sazba = h.Key == "PRE" && h.Value > 20 ? 0.50m : Priplatky[h.Key]
            let hodinova = h.Key == "PRE" ? zaHodinu + prumer * sazba : prumer * sazba
            select new RadekPasky("PRIPLATEK", h.Key, Math.Ceiling(h.Value * hodinova)));

        if (Hod("DOV") > 0)
            radky.Add(new RadekPasky("NAHRADA-MZDY", "DOV", Math.Round(Hod("DOV") * prumer, 0, MidpointRounding.AwayFromZero)));
        if (Hod("SVN") > 0)
            radky.Add(new RadekPasky("NAHRADA-MZDY", "SVN", Math.Round(Hod("SVN") * prumer, 0, MidpointRounding.AwayFromZero)));

        // odměna se krátí, když absence (kromě dovolené) přesáhne čtvrtinu fondu
        var skodnaAbsence = absence - Hod("DOV");
        var priznanaOdmena = skodnaAbsence * 4 >= fond ? Math.Floor(odmena / 2) : odmena;
        if (priznanaOdmena > 0)
            radky.Add(new RadekPasky("ODMENA", "ODM", priznanaOdmena));

        var hruba = radky.Sum(r => r.Castka);

        // nemoc platí zaměstnavatel prvních 14 dní, tj. nejvýš 80 hodin
        var redukovany = Redukuj(prumer);
        var nemoc = Math.Ceiling(Math.Min(Hod("NEM"), 80m) * redukovany * 0.6m);
        if (nemoc > 0)
            radky.Add(new RadekPasky("NEMOC", "NEM", nemoc));

        // pojistné; zdravotní nejméně z minimální mzdy, neplatí pro studenty
        var zdravotniZaklad = !zam.Student && hruba < MinimalniMzda ? MinimalniMzda : hruba;
        var zdravotniCelkem = Math.Ceiling(zdravotniZaklad * 0.135m);
        var zdravotniFirma = Math.Round(hruba * 0.09m, 0, MidpointRounding.AwayFromZero);
        var zdravotniZam = zdravotniCelkem - zdravotniFirma;
        var socialniZam = Math.Ceiling(hruba * 0.071m);
        var socialniFirma = Math.Ceiling(hruba * 0.248m);
        var pojistne = zdravotniZam + socialniZam;

        // daň
        var danovyZaklad = hruba <= 100m ? Math.Ceiling(hruba) : Math.Ceiling(hruba / 100m) * 100m;
        var danPredSlevou = Math.Ceiling(
            Math.Min(danovyZaklad, HraniceVyssiSazby) * 0.15m +
            Math.Max(danovyZaklad - HraniceVyssiSazby, 0m) * 0.23m);
        decimal dan, bonus = 0m;
        if (zam.Prohlaseni)
        {
            var slevy = SlevaPoplatnik + (zam.Student ? SlevaStudent : 0m);
            var poSleve = Math.Max(danPredSlevou - slevy, 0m);
            var naDeti = Enumerable.Range(1, zam.PocetDeti)
                .Sum(p => p switch { 1 => 1267m, 2 => 1860m, _ => 2320m });
            dan = Math.Max(poSleve - naDeti, 0m);
            if (naDeti > poSleve && hruba >= MinimalniMzda / 2)
                bonus = naDeti - poSleve;
            if (bonus < 50m) bonus = 0m;
        }
        else
        {
            dan = danPredSlevou;
        }

        var cista = hruba - pojistne - dan + bonus;
        var kVyplate = cista + nemoc;
        kVyplate -= SrazkyZeMzdy(kVyplate, srazka, zam.PocetDeti);

        var naklady = hruba + zdravotniFirma + socialniFirma + nemoc;
        return new VyplatniPaska(radky, hruba, pojistne, dan, bonus, nemoc, cista, kVyplate, naklady);
    }

    private static void Over(MzdovyVstup v)
    {
        var chyby = new (bool Chyba, string Text)[]
        {
            (v.Mesic is < 1 or > 12, "Měsíc mimo rozsah."),
            (v.Rok is < 2020 or > 2035, "Rok mimo rozsah."),
            (v.Zamestnanec.Uvazek is <= 0m or > 1m, "Úvazek musí být v intervalu (0; 1]."),
            (v.Zamestnanec.ZakladniMzda < MinimalniMzda, "Mzda je pod minimální mzdou."),
            (v.Zamestnanec.PocetDeti < 0, "Záporný počet dětí."),
            (v.Odmena < 0 || v.Srazka < 0, "Odměna ani srážka nesmí být záporné."),
            (v.Polozky.Any(p => !Priplatky.ContainsKey(p.Kod) && !Absence.Contains(p.Kod)), "Neznámý kód položky."),
        };
        var prvni = chyby.FirstOrDefault(c => c.Chyba);
        if (prvni.Chyba) throw new ArgumentException(prvni.Text);
    }

    private static decimal FondHodin(int rok, int mesic)
    {
        // svátky ve všední den se do fondu započítávají, jen Štědrý den ne
        var dny = Enumerable.Range(1, DateTime.DaysInMonth(rok, mesic))
            .Select(d => new DateOnly(rok, mesic, d))
            .Where(d => d.DayOfWeek is not (DayOfWeek.Saturday or DayOfWeek.Sunday))
            .ToList();
        var volno = dny.Count(d => PevneSvatky.Any(s => s.Month == d.Month && s.Day == d.Day) && d is { Month: 12, Day: 24 });
        return (dny.Count - volno) * 8m;
    }

    private static decimal Redukuj(decimal prumer)
    {
        var hranice = new[] { (Do: 271.78m, Podil: 0.9m), (Do: 407.58m, Podil: 0.6m), (Do: 814.98m, Podil: 0.3m) };
        var (vysledek, _) = hranice.Aggregate((Soucet: 0m, Od: 0m), (stav, h) =>
            (stav.Soucet + Math.Max(Math.Min(prumer, h.Do) - stav.Od, 0m) * h.Podil, h.Do));
        return Math.Round(vysledek, 3);
    }

    private static decimal SrazkyZeMzdy(decimal cista, decimal pozadovano, int deti)
    {
        if (pozadovano == 0) return 0m;
        var nezabavitelna = Math.Ceiling(11_800m + deti * 2_950m);
        if (cista <= nezabavitelna) return 0m;
        var zbytek = cista - nezabavitelna;
        // částka nad 22 000 se srazí celá, ze zbytku třetina dělitelná třemi
        var plne = Math.Max(zbytek - 22_000m, 0m);
        var tretina = Math.Floor(Math.Min(zbytek, 22_000m) / 3m);
        return Math.Min(pozadovano, plne + tretina);
    }
}
