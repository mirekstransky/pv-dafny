using System;
using System.Collections.Generic;
using System.IO;

namespace Nastaveni
{
    public class Sazby
    {
        private readonly Dictionary<int, decimal> _sazby = new Dictionary<int, decimal>();

        // Chyba, kterou stroj musí ohlásit: „1,25“ se čte podle jazykového nastavení počítače.
        public Sazby(string slozka)
        {
            foreach (var radek in File.ReadAllLines(Path.Combine(slozka, "sazby-cz.csv")))
            {
                var c = radek.Split(';');
                if (c[0] != "vek") _sazby[int.Parse(c[0])] = decimal.Parse(c[1]);
            }
        }

        public decimal Pojistne(int vek, decimal castka)
        {
            if (!_sazby.ContainsKey(vek)) throw new ArgumentException("věk");
            if (castka < 1000m || castka > 1000000m) throw new ArgumentException("částka");
            return Math.Round(castka * _sazby[vek] / 1000m, 2, MidpointRounding.AwayFromZero);
        }
    }

    public static class Vypocty
    {
        // Který poplatek platí, rozhodne symbol v nastavení projektu.
        public static decimal Poplatek(decimal vklad)
        {
            if (vklad <= 0m) throw new ArgumentException("vklad");
#if TARIF_2024
            return Math.Max(50m, vklad * 0.015m);
#else
            return vklad * 0.02m;
#endif
        }

        // Projekt přetečení hlídá, takže velký vstup skončí výjimkou.
        public static decimal Body(int smluv, int bodu)
        {
            if (smluv < 1 || bodu < 1) throw new ArgumentException("počet");
            return smluv * bodu;
        }
    }
}
