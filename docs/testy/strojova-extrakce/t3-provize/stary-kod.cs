using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;

namespace Provize
{
    public class ProvizeRequest
    {
        public string Produkt { get; set; } = "";
        public string Uroven { get; set; } = "";
        public decimal RocniPojistne { get; set; }
        public int PojistnaDoba { get; set; }
        public int ZaplaceneMesice { get; set; }
        public bool Storno { get; set; }
        public int SmlouvyVMesici { get; set; }
    }

    public class ProvizeResponse
    {
        public decimal Ziskatelska { get; set; }
        public decimal Vyplacena { get; set; }
        public decimal Vratka { get; set; }
        public decimal Nasledna { get; set; }
        public decimal Saldo { get; set; }
    }

    public class SazbaProvize
    {
        public string Produkt { get; set; } = "";
        public int OdDoby { get; set; }
        public decimal Promile { get; set; }
        public int Odpovednost { get; set; }
    }

    public class ProvizniSluzba
    {
        private readonly List<SazbaProvize> _sazby;

        private static readonly Dictionary<string, decimal> Koeficienty = new()
        {
            ["TIPAR"] = 0.35m,
            ["JUNIOR"] = 0.8m,
            ["SENIOR"] = 1.0m,
            ["MANAZER"] = 1.15m,
        };

        public ProvizniSluzba(string slozka)
        {
            _sazby = File.ReadLines(Path.Combine(slozka, "provizni-sazby.csv"))
                .Skip(1)
                .Where(r => !string.IsNullOrWhiteSpace(r))
                .Select(r => r.Split(';'))
                .Select(p => new SazbaProvize
                {
                    Produkt = p[0],
                    OdDoby = int.Parse(p[1], CultureInfo.InvariantCulture),
                    Promile = decimal.Parse(p[2], CultureInfo.InvariantCulture),
                    Odpovednost = int.Parse(p[3], CultureInfo.InvariantCulture),
                })
                .ToList();
        }

        public ProvizeResponse Spocitej(ProvizeRequest request)
        {
            Zkontroluj(request);

            var sazba = _sazby
                .Where(s => s.Produkt == request.Produkt && s.OdDoby <= request.PojistnaDoba)
                .OrderByDescending(s => s.OdDoby)
                .FirstOrDefault()
                ?? throw new InvalidOperationException("Pro produkt a dobu neexistuje provizní sazba.");

            var ziskatelska = Ziskatelska(request, sazba);
            var vyplacena = Vyplacena(request, ziskatelska);
            var nasledna = Nasledna(request);
            var vratka = request.Storno ? Vratka(request, sazba, ziskatelska) : 0m;

            return new ProvizeResponse
            {
                Ziskatelska = ziskatelska,
                Vyplacena = vyplacena,
                Vratka = vratka,
                Nasledna = nasledna,
                Saldo = vyplacena + nasledna - vratka,
            };
        }

        private static void Zkontroluj(ProvizeRequest r)
        {
            var chyby = new List<string>();
            if (string.IsNullOrWhiteSpace(r.Uroven)) chyby.Add("úroveň");
            if (r.RocniPojistne < 1200m || r.RocniPojistne > 1_000_000m) chyby.Add("pojistné");
            if (r.PojistnaDoba < 1 || r.PojistnaDoba > 50) chyby.Add("doba");
            if (r.ZaplaceneMesice < 0 || r.ZaplaceneMesice > r.PojistnaDoba * 12) chyby.Add("měsíce");
            if (r.SmlouvyVMesici < 1 || r.SmlouvyVMesici > 200) chyby.Add("počet smluv");

            if (chyby.Any())
                throw new ArgumentException("Neplatné vstupy: " + string.Join(", ", chyby));
        }

        private static decimal Ziskatelska(ProvizeRequest r, SazbaProvize sazba)
        {
            // provizní základ: pojistné za celou dobu, nejvýše však za 25 let
            var zaklad = r.RocniPojistne * Math.Min(r.PojistnaDoba, 30);
            var provize = Math.Round(zaklad * sazba.Promile / 1000m, 0);

            var koeficient = Koeficienty.TryGetValue(r.Uroven, out var k) ? k : 1.0m;
            provize *= koeficient;

            // strop na smlouvu
            if (provize > 60000m)
                provize = 60000m;

            // produkční bonus od 10 smluv v měsíci
            if (r.SmlouvyVMesici > 10)
                provize *= 1.05m;
            else if (r.SmlouvyVMesici >= 25)
                provize *= 1.10m;

            return Math.Floor(provize);
        }

        private static decimal Vyplacena(ProvizeRequest r, decimal ziskatelska)
        {
            var zalohovyPodil = r.Uroven switch
            {
                "TIPAR" => 1m,
                "JUNIOR" => 0.6m,
                "SENIOR" => 0.75m,
                _ => 0.8m,
            };

            var zaloha = Math.Round(ziskatelska * zalohovyPodil, 0, MidpointRounding.AwayFromZero);

            // doplatek po zaplacení prvního roku
            return r.ZaplaceneMesice > 12 ? ziskatelska : zaloha;
        }

        private static decimal Nasledna(ProvizeRequest r)
        {
            if (r.Uroven == "TIPAR")
                return 0m;

            var roky = r.ZaplaceneMesice / 12;
            if (roky < 2)
                return 0m;

            var procento = r.Produkt == "URAZ" ? 0.08m : 0.025m;
            return Enumerable.Range(2, roky - 1)
                .Select(rok => Math.Round(r.RocniPojistne * (rok <= 5 ? procento : procento / 2), 0))
                .Sum();
        }

        private static decimal Vratka(ProvizeRequest r, SazbaProvize sazba, decimal ziskatelska)
        {
            if (r.ZaplaceneMesice >= sazba.Odpovednost)
                return 0m;

            if (r.ZaplaceneMesice <= 2)
                return ziskatelska;

            var nezaslouzeno = (decimal)(sazba.Odpovednost - r.ZaplaceneMesice) / sazba.Odpovednost;
            var vratka = Math.Ceiling(ziskatelska * nezaslouzeno);

            // drobné vratky se nevymáhají
            return vratka < 500m ? 0m : vratka;
        }
    }
}
