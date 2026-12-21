namespace StaraKnihovna;

/// <summary>
/// Výpočet tarifu kapitálového životního pojištění: roční brutto pojistné
/// a průběh rezervy. Verze 3.2.
/// </summary>
public sealed class TarifniSluzba
{
    private const int MinVek = 18;
    private const int MaxVystupniVek = 85;
    private const int MinDoba = 5;
    private const decimal MinPC = 10000m;
    private const decimal MaxTum = 6m;

    private readonly UlozisteDat _data;

    public TarifniSluzba(UlozisteDat data) => _data = data;

    public VysledekVypoctu Vypocti(ZadostOVypocet zadost)
    {
        Zkontroluj(zadost);

        var sazby = _data.Sazby(zadost.KodProduktu);
        var q = _data.Umrtnost();

        int x = zadost.VstupniVek;
        int n = zadost.PojistnaDoba;
        int m = zadost.DobaPlaceni;
        decimal pc = zadost.PojistnaCastka;
        decimal v = 1m / (1m + zadost.TechnickaUrokovaMira / 100m);

        // brutto pojistné
        decimal citatel = Smisene(q, v, x, n) + sazby.Alfa + sazby.Gama * Duchod(q, v, x, n);
        decimal jmenovatel = (1m - sazby.Beta) * Duchod(q, v, x, m);
        decimal brutto = Math.Round(pc * citatel / jmenovatel, 2, MidpointRounding.AwayFromZero);

        // rezervy
        var rezervy = new decimal[n + 1];
        for (int t = 0; t <= n; t++)
        {
            int zbyvaPlatit = t < m ? m - t : 0;
            decimal plneni = pc * Smisene(q, v, x + t, n - t);
            decimal sprava = sazby.Gama * pc * Duchod(q, v, x + t, zbyvaPlatit);
            decimal prijem = (1m - sazby.Beta) * brutto * Duchod(q, v, x + t, zbyvaPlatit);
            decimal r = plneni + sprava - prijem;
            if (r < 0m) r = 0m;
            rezervy[t] = Math.Round(r, 2, MidpointRounding.AwayFromZero);
        }

        return new VysledekVypoctu { RocniBruttoPojistne = brutto, Rezervy = rezervy };
    }

    private static void Zkontroluj(ZadostOVypocet z)
    {
        if (z.VstupniVek < MinVek)
            throw new ArgumentException("Vstupní věk je nižší než " + MinVek + ".");
        if (z.PojistnaDoba < MinDoba)
            throw new ArgumentException("Pojistná doba je kratší než " + MinDoba + " let.");
        if (z.VstupniVek + z.PojistnaDoba > MaxVystupniVek)
            throw new ArgumentException("Výstupní věk je vyšší než " + MaxVystupniVek + ".");
        if (z.DobaPlaceni < 1 || z.DobaPlaceni > z.PojistnaDoba)
            throw new ArgumentException("Doba placení musí být 1 až pojistná doba.");
        if (z.TechnickaUrokovaMira < 0m || z.TechnickaUrokovaMira > MaxTum)
            throw new ArgumentException("Technická úroková míra mimo rozsah.");
        if (z.PojistnaCastka < MinPC)
            throw new ArgumentException("Pojistná částka je nižší než minimum.");
    }

    // současná hodnota smíšeného pojištění na jednotkovou částku
    private static decimal Smisene(decimal[] q, decimal v, int vek, int doba)
    {
        decimal suma = 0m, prezije = 1m, disk = 1m;
        for (int k = 0; k < doba; k++)
        {
            disk *= v;
            suma += disk * prezije * q[vek + k];
            prezije *= 1m - q[vek + k];
        }
        return suma + disk * prezije;
    }

    // současná hodnota předlhůtního důchodu 1 ročně
    private static decimal Duchod(decimal[] q, decimal v, int vek, int let)
    {
        decimal suma = 0m, prezije = 1m, disk = 1m;
        for (int j = 0; j < let; j++)
        {
            suma += disk * prezije;
            disk *= v;
            prezije *= 1m - q[vek + j];
        }
        return suma;
    }
}
