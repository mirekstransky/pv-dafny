using System.Globalization;

namespace Vzorky;

public class RadekSazby
{
    public string Tarif = "";
    public int VekOd, VekDo;
    public decimal Sazba;
}

public record Rozdeleni(decimal Zaklad, decimal Zbytek);

// Styl „třída s pracovními proměnnými“: výsledky i mezivýsledky v polích, chyba číslem.
public class clsStara
{
    private readonly object _zamek = new();
    private readonly List<RadekSazby> m_colSazby = new();
    private decimal m_dPoplatek;
    private decimal m_dZaklad;
    private int m_iMesicu;
    public string sChyba = "";
    private static readonly int[] aHranice = { 12, 36, 60 };

    public clsStara(string slozka)
    {
        foreach (var r in File.ReadAllLines(Path.Combine(slozka, "sazby.csv")).Skip(1))
        {
            var c = r.Split(';');
            m_colSazby.Add(new RadekSazby { Tarif = c[0], VekOd = int.Parse(c[1]), VekDo = int.Parse(c[1]), Sazba = decimal.Parse(c[2].Replace(',', '.'), CultureInfo.InvariantCulture) });
        }
    }

    public int Vypocet(string tarif, int vek, int rokOd, int mesicOd, int rokDo, int mesicDo, decimal castka, ref decimal vysledek)
    {
        sChyba = "";
        m_dPoplatek = 0;
        if (vek < 30 || vek > 32) { sChyba = "věk"; return 1; }
        var od = new DateTime(rokOd, mesicOd, 1);
        var doKdy = new DateTime(rokDo, mesicDo, 1);
        if (doKdy <= od) return 2;
        m_iMesicu = (doKdy.Year - od.Year) * 12 + doKdy.Month - od.Month;
        lock (_zamek)
        {
            m_dZaklad = 0;
            for (int i = 0; i < m_colSazby.Count; i++)
            {
                if (m_colSazby[i].Tarif == tarif && m_colSazby[i].VekOd <= vek && vek <= m_colSazby[i].VekDo)
                {
                    m_dZaklad = m_colSazby[i].Sazba * castka / 1000;
                    break;
                }
            }
        }

        if (m_dZaklad == 0) return 3;
        SpoctiPoplatek();
        vysledek = Decimal.Round(m_dZaklad * m_iMesicu / 12 - m_dPoplatek, 2, MidpointRounding.AwayFromZero);
        return 0;
    }

    private void SpoctiPoplatek()
    {
        int stupen = 0;
        while (stupen < aHranice.Length && m_iMesicu >= aHranice[stupen]) stupen++;
        switch (stupen)
        {
            case 0: m_dPoplatek = 500; break;
            case 1:
            case 2: m_dPoplatek = Convert.ToInt32(m_dZaklad * 0.05m); break;
        }
    }

    // novější přírůstek: LINQ, n-tice, záznamy, přepínač přes dvojici podmínek
    public decimal Novejsi(string tarif, int vek, decimal castka, int den)
    {
        var radek = m_colSazby.FirstOrDefault(r => r.Tarif == tarif && r.VekOd == vek) ?? throw new ArgumentException("sazba");
        var (nizsi, vyssi) = Meze(castka);
        var d = Rozdel(castka, nizsi);
        var koef = den switch { <= 0 or > 31 => throw new ArgumentException("den"), < 15 => 1m, 15 => 0.75m, _ => 0.5m };
        var pocet = m_colSazby.Where(r => r.Tarif == tarif).Count();
        var nejvic = m_colSazby.Where(r => r.Tarif == tarif).Max(r => r.Sazba);
        return Math.Round((d.Zaklad * radek.Sazba + d.Zbytek * nejvic) * koef / pocet + (vyssi > 200000 ? 1 : 0), 2);
    }

    private static (decimal nizsi, decimal vyssi) Meze(decimal c) => c < 100000 ? (0m, 100000m) : (100000m, Math.Max(c, 150000m));
    private static Rozdeleni Rozdel(decimal c, decimal mez) => new(mez, c - mez);

    private decimal m_dMinule = 5;

    // čte hodnotu z minulého volání – výklad to musí odmítnout
    public decimal Pamatuje(decimal x)
    {
        var h = m_dMinule + x;
        m_dMinule = x;
        return h;
    }
}
