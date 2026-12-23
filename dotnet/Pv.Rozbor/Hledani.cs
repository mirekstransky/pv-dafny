using System.Globalization;
using System.Reflection;
using System.Text.Json.Nodes;

/// <summary>
/// Hledá vstupy přímo na starém programu, bez jakéhokoli výkladu kódu. Měření v kopii programu (PvBeh) řekne,
/// jak daleko od sebe byly obě strany každého porovnání; hledání mění vstupy tak, aby se potkaly a prohodily.
/// Rozpočty jsou počty volání a kroků, ne čas, takže stejné zadání dá vždycky stejné vstupy.
/// </summary>
internal sealed class Hledani
{
    private sealed record Obor(string Druh, decimal Min, decimal Max, decimal Krok, decimal[] Cisla, string[] Texty);

    private readonly Func<string[], (string Vysledek, bool Platny)> _spust;       // zavolá všechny výstupy; výsledek a jestli vstup prošel
    private readonly Obor[] _obory;
    private readonly int[] _zacatky;                    // obor → pozice prvního údaje (datum má tři)
    private readonly int _udaju;
    private ulong _stav;
    private readonly long _krokuNejvic, _krokuNaVolani;
    private long _kroku, _volani;

    private readonly double[] _nejlepsi;                // cíl → vzdálenost
    private readonly decimal[]?[] _odkud;               // cíl → vstup, který byl nejblíž
    private readonly decimal[]?[] _prvni;               // větev → první vstup, který ji spustil
    private readonly List<string>[] _slova;             // obor textu → číslo hodnoty
    public List<(string[] Vstup, bool Nove, bool Platny)> Nalezene { get; } = [];
    /// <summary>Větev → první vstup, který ji spustil.</summary>
    public Dictionary<int, string[]> Spustil { get; } = [];
    private readonly HashSet<string> _videne = [];

    public Hledani(JsonArray obory, Func<string[], (string, bool)> spust, int seminko, long kroku, long krokuNaVolani)
    {
        _spust = spust;
        _obory = obory.Select(o => new Obor((string)o!["druh"]!, D(o["min"]), D(o["max"]), D(o["krok"]), o["cisla"]!.AsArray().Select(D).ToArray(),
            o["texty"]!.AsArray().Select(x => (string)x!).ToArray())).ToArray();
        _zacatky = new int[_obory.Length];
        foreach (var (o, i) in _obory.Select((o, i) => (o, i))) { _zacatky[i] = _udaju; _udaju += o.Druh == "datum" ? 3 : 1; }
        _slova = _obory.Select(o => o.Texty.ToList()).ToArray();
        _stav = (ulong)seminko * 0x9E3779B97F4A7C15UL + 88172645463325252UL;
        (_krokuNejvic, _krokuNaVolani) = (kroku, krokuNaVolani);
        var cilu = PvBeh.Videno.Length;
        (_nejlepsi, _odkud, _prvni) = (Enumerable.Repeat(double.PositiveInfinity, cilu).ToArray(), new decimal[]?[cilu], new decimal[]?[PvBeh.Zasahy.Length]);
    }

    private static decimal D(JsonNode? n) => decimal.Parse((string)n!, NumberStyles.Float, CultureInfo.InvariantCulture);

    private ulong Dalsi() { _stav ^= _stav << 13; _stav ^= _stav >> 7; _stav ^= _stav << 17; return _stav; }
    private int Nahoda(int n) => n <= 1 ? 0 : (int)(Dalsi() % (ulong)n);
    private decimal Zlomek() => (Dalsi() >> 12) / (decimal)(1UL << 52);
    private bool Konec => _kroku > _krokuNejvic;

    // -- vstup: číslo za každý obor (text = pořadí hodnoty, datum = pořadové číslo dne) --------------

    private string[] Text(decimal[] x)
    {
        var ven = new string[_udaju];
        for (var i = 0; i < _obory.Length; i++)
        {
            var (o, k) = (_obory[i], _zacatky[i]);
            if (o.Druh == "text") ven[k] = _slova[i].Count == 0 ? "" : _slova[i][(int)x[i]];
            else if (o.Druh == "bool") ven[k] = x[i] == 0 ? "false" : "true";
            else if (o.Druh == "datum")
            {
                var d = DateOnly.FromDayNumber((int)x[i]);
                (ven[k], ven[k + 1], ven[k + 2]) = (Cele(d.Year), Cele(d.Month), Cele(d.Day));
            }
            else ven[k] = x[i].ToString("0.############", CultureInfo.InvariantCulture);
        }

        return ven;
    }

    private static string Cele(int x) => x.ToString(CultureInfo.InvariantCulture);

    /// <summary>Zadaný vstup (texty) na čísla; null, když do oborů nepatří (třeba neexistující datum).</summary>
    public decimal[]? ZTextu(string[] t)
    {
        var x = new decimal[_obory.Length];
        for (var i = 0; i < _obory.Length; i++)
        {
            var (o, k) = (_obory[i], _zacatky[i]);
            if (o.Druh == "text")
            {
                if (!_slova[i].Contains(t[k])) _slova[i].Add(t[k]);
                x[i] = _slova[i].IndexOf(t[k]);
            }
            else if (o.Druh == "bool") x[i] = t[k] == "true" ? 1 : 0;
            else if (o.Druh == "datum")
            {
                try { x[i] = new DateOnly(int.Parse(t[k]), int.Parse(t[k + 1]), int.Parse(t[k + 2])).DayNumber; }
                catch (ArgumentOutOfRangeException) { return null; }
            }
            else if (!decimal.TryParse(t[k], NumberStyles.Float, CultureInfo.InvariantCulture, out x[i])) return null;
        }

        return x;
    }

    private decimal Vloz(int i, decimal h)
    {
        var o = _obory[i];
        if (o.Druh == "text") return Math.Clamp(Math.Round(h), 0, Math.Max(0, _slova[i].Count - 1));
        if (o.Druh == "bool") return h == 0 ? 0 : 1;
        h = Math.Clamp(h, o.Min - 3 * o.Krok, o.Max + 3 * o.Krok);
        h = Math.Round(h / o.Krok) * o.Krok;
        if (o.Druh == "datum") h = Math.Clamp(h, 0, DateOnly.MaxValue.DayNumber);
        return h;
    }

    private decimal Losuj(int i, decimal[] x)
    {
        var o = _obory[i];
        switch (o.Druh)
        {
            case "bool": return Nahoda(2);
            case "text":
                var slov = _slova[i];
                if (slov.Count == 0) return 0;
                var ktere = Nahoda(3) == 0 ? (int)x[i] : Nahoda(slov.Count);
                return Nahoda(2) == 0 && slov.Count < 20_000 && Bezpecne(slov[ktere]) is { } uprava ? Slovo(i, uprava) : ktere;
            case "datum":
                // druhé datum bývá jen kousek od prvního
                var drive = Enumerable.Range(0, i).Where(j => _obory[j].Druh == "datum").ToArray();
                if (drive.Length > 0 && Nahoda(4) > 0)
                {
                    var dosah = new[] { 10, 60, 400, 4000, 15000 }[Nahoda(5)];
                    return Vloz(i, x[drive[Nahoda(drive.Length)]] + Nahoda(dosah) - (Nahoda(5) == 0 ? dosah / 2 : 0));
                }

                if (o.Cisla.Length > 0 && Nahoda(5) == 0) return Vloz(i, o.Cisla[Nahoda(o.Cisla.Length)] + (Nahoda(2) == 0 ? Nahoda(3) - 1 : Nahoda(400) - 200));
                break;
            default:
                var c = Nahoda(10);
                if (o.Cisla.Length > 0 && c < 3) return Vloz(i, o.Cisla[Nahoda(o.Cisla.Length)] + (Nahoda(3) - 1) * o.Krok);
                if (c < 6 && o.Max - o.Min > 1000)               // malá čísla by se jinak u širokého oboru skoro nelosovala
                {
                    var rad = (decimal)Math.Pow(10, (double)Zlomek() * Math.Log10((double)(o.Max - o.Min)));
                    var h = o.Min + rad;
                    return Vloz(i, Nahoda(2) == 0 && h > 1 ? Math.Round(h) : h);
                }

                break;
        }

        return Vloz(i, o.Min + Zlomek() * (o.Max - o.Min));
    }

    private string? Bezpecne(string t)
    {
        try { return Uprav(t); } catch (OverflowException) { return null; }        // číslo přes rozsah typu decimal
    }

    private int Slovo(int i, string t)
    {
        var k = _slova[i].IndexOf(t);
        if (k >= 0) return k;
        _slova[i].Add(t);
        return _slova[i].Count - 1;
    }

    private static readonly System.Text.RegularExpressions.Regex Cislice = new(@"[0-9]+(?:[.,][0-9]+)?");
    private static readonly char[] Oddelovace = [';', ',', '|', '\n'];

    /// <summary>Text složený z částí („SVN:8;DOV:16“): změní v něm jedno číslo, nebo část vynechá či zopakuje.</summary>
    private string? Uprav(string t)
    {
        var cisla = Cislice.Matches(t);
        if (cisla.Count > 0 && Nahoda(4) > 0)
        {
            var c = cisla[Nahoda(cisla.Count)];
            var puvodni = c.Value;
            var mist = puvodni.IndexOfAny(['.', ',']) is >= 0 and var p ? puvodni.Length - p - 1 : 0;
            if (!decimal.TryParse(puvodni.Replace(',', '.'), NumberStyles.Float, CultureInfo.InvariantCulture, out var h) || mist > 6) return null;
            var krok = (decimal)Math.Pow(10, -mist);
            h = Nahoda(4) switch { 0 => h + krok, 1 => h - krok, 2 => h * (Nahoda(300) / 100m), _ => h + (Nahoda(41) - 20) * krok * (decimal)Math.Pow(10, Nahoda(3)) };
            var nove = Math.Round(Math.Max(0, h), mist).ToString("F" + mist, CultureInfo.InvariantCulture);
            if (puvodni.Contains(',')) nove = nove.Replace('.', ',');
            return t[..c.Index] + nove.PadLeft(puvodni.StartsWith('0') ? puvodni.Length : 0, '0') + t[(c.Index + c.Length)..];
        }

        var oddelovac = Oddelovace.FirstOrDefault(t.Contains);
        if (oddelovac == default || t.Length > 400) return null;
        var casti = t.Split(oddelovac).ToList();
        var k = Nahoda(casti.Count);
        if (Nahoda(2) == 0) casti.RemoveAt(k); else casti.Insert(k, casti[Nahoda(casti.Count)]);
        return string.Join(oddelovac, casti);
    }

    private bool Zkus(decimal[] x)
    {
        PvBeh.Zacni();
        PvBeh.Mez = _krokuNaVolani;
        var t = Text(x);
        (_vysledek, var platny) = _spust(t);
        _volani++;
        _kroku += PvBeh.Kroku + 20;
        if ((PvBeh.Nove || _vzdy || _volani <= _losovanych) && PvBeh.Kroku <= _krokuNaVolani) { if (_videne.Add(string.Join("\u0001", t))) Nalezene.Add((t, PvBeh.Nove || _vzdy, platny)); }
        if (PvBeh.Nove)
            for (var b = 0; b < _prvni.Length; b++)
                if (_prvni[b] is null && PvBeh.VKdy[b] == PvBeh.Volani) (_prvni[b], Spustil[b]) = ((decimal[])x.Clone(), t);
        for (var n = 0; n < PvBeh.RKdy.Length; n++)
        {
            if (PvBeh.RKdy[n] != PvBeh.Volani) continue;
            for (var s = -1; s <= 1; s++)
            {
                var v = Vzdalenost(n, s);
                if (v < _nejlepsi[3 * n + 1 + s]) { _nejlepsi[3 * n + 1 + s] = v; _odkud[3 * n + 1 + s] = (decimal[])x.Clone(); }
            }
        }

        return platny;
    }

    private static double Vzdalenost(int n, int s) => s == 0 ? Math.Abs(PvBeh.Nejbliz[n]) : s < 0 ? Math.Max(0, PvBeh.Nejmin[n] + 1e-9) : Math.Max(0, 1e-9 - PvBeh.Nejvic[n]);
    private double Ted(int n, int s) => PvBeh.RKdy[n] == PvBeh.Volani ? Vzdalenost(n, s) : double.PositiveInfinity;

    private long _losovanych;
    private string _vysledek = "";
    private bool _vzdy;                                 // vstup se zapíše, i když neukázal nic nového

    public void Losuj(int kolik, IEnumerable<string[]> zadane)
    {
        _losovanych = long.MaxValue;
        var platne = new List<decimal[]>();
        foreach (var t in zadane) if (ZTextu(t) is { } x && Zkus(x)) platne.Add(x);
        for (var k = 0; k < kolik && !Konec; k++)
        {
            decimal[] x;
            // když náhodné vstupy skoro neprocházejí, mění se u těch, které prošly, jen jeden dva údaje
            if (platne.Count > 0 && Nahoda(100) < (platne.Count * 3 < k ? 80 : 25))
            {
                x = (decimal[])platne[Nahoda(platne.Count)].Clone();
                for (var j = 0; j <= Nahoda(3); j++) { var i = Nahoda(_obory.Length); x[i] = Losuj(i, x); }
            }
            else
            {
                x = new decimal[_obory.Length];
                for (var i = 0; i < x.Length; i++) x[i] = Losuj(i, x);
            }

            if (Zkus(x)) platne.Add(x);
        }

        _losovanych = 0;
    }

    /// <summary>Cíleně: obě strany každého porovnání a přesná rovnost; pak větve, které na číslech nezávisí.</summary>
    public void Mir(int naCil, bool[] mimo)
    {
        for (var kolo = 0; kolo < 3 && !Konec; kolo++)
        {
            var pred = PvBeh.Zasahy.Count(z => z) + PvBeh.Videno.Count(z => z);
            for (var c = 0; c < PvBeh.Videno.Length - 3 && !Konec; c++)
                if (!PvBeh.Videno[c] && !mimo[c / 3] && _odkud[c] is { } x) Priblizuj(c / 3, c % 3 - 1, (decimal[])x.Clone(), naCil);
            for (var b = 0; b < _prvni.Length && !Konec; b++)
                if (!PvBeh.Zasahy[b] && b < Uvnitr.Length) Obmenuj(b);
            if (PvBeh.Zasahy.Count(z => z) + PvBeh.Videno.Count(z => z) == pred) break;
        }
    }

    /// <summary>Kolem každé rovnosti ještě vstupy o krok vedle: na nich se pozná hranice posunutá jen o kousek.</summary>
    public void Okoli()
    {
        _vzdy = true;
        for (var n = 0; 3 * n < PvBeh.Videno.Length - 3; n++)
        {
            if (!PvBeh.Videno[3 * n + 1] || _odkud[3 * n + 1] is not { } zaklad) continue;
            Zkus(zaklad);
            for (var i = 0; i < _obory.Length && !Konec; i++)
            {
                if (_obory[i].Druh is "bool" or "text") continue;
                foreach (var smer in new[] { 1, -1 })
                {
                    var x = (decimal[])zaklad.Clone();
                    x[i] = Vloz(i, x[i] + smer * _obory[i].Krok);
                    if (x[i] != zaklad[i]) Zkus(x);
                }
            }
        }

        _vzdy = false;
    }

    public int[] Uvnitr { get; set; } = [];             // větev → větev, ve které leží (-1 = žádná)

    /// <summary>Mění x, dokud není rozdíl obou stran porovnání n takový, jaký se chce (s: menší, rovno, větší).</summary>
    private bool Priblizuj(int n, int s, decimal[] x, int rozpocet)
    {
        var konec = _volani + rozpocet;
        Zkus(x);
        var ted = Ted(n, s);
        for (var pohyb = true; pohyb && ted > 0 && _volani < konec && !Konec;)
        {
            pohyb = false;
            for (var i = 0; i < _obory.Length && ted > 0 && _volani < konec && !Konec; i++)
            {
                var o = _obory[i];
                if (o.Druh is "bool" or "text")
                {
                    var hodnot = o.Druh == "bool" ? 2 : Math.Min(250, _slova[i].Count);
                    for (var h = 0; h < hodnot && ted > 0; h++) pohyb |= Posun(n, s, x, i, h, ref ted);
                    continue;
                }

                // sečna: ze dvou bodů se odhadne, kde se obě strany potkají
                for (var k = 0; k < 12 && ted > 0 && _volani < konec; k++)
                {
                    Zkus(x);
                    if (PvBeh.RKdy[n] != PvBeh.Volani) break;
                    var d0 = PvBeh.Nejbliz[n];
                    var zlepseno = false;
                    foreach (var delka in new[] { Math.Max(o.Krok, Math.Round(Math.Abs(x[i]) / 50 / o.Krok) * o.Krok), o.Krok })
                    {
                        var y = (decimal[])x.Clone();
                        y[i] = Vloz(i, x[i] + delka);
                        if (y[i] == x[i]) y[i] = Vloz(i, x[i] - delka);
                        if (y[i] == x[i]) continue;
                        Zkus(y);
                        if (PvBeh.RKdy[n] != PvBeh.Volani) continue;
                        var sklon = (PvBeh.Nejbliz[n] - d0) / (double)(y[i] - x[i]);
                        if (sklon == 0 || double.IsNaN(sklon)) continue;
                        var posun = -d0 / sklon;
                        if (double.IsNaN(posun) || Math.Abs(posun) > 1e15) continue;
                        var kam = x[i] + (decimal)posun;
                        foreach (var j in new[] { 0, -1, 1 }) zlepseno |= Posun(n, s, x, i, kam + j * o.Krok, ref ted);
                        // jedno datum samo často předběhne druhé a k porovnání se už nedojde: posunou se všechna stejně
                        if (!zlepseno && o.Druh == "datum") foreach (var j in new[] { 0, -1, 1 }) zlepseno |= PosunData(n, s, x, (decimal)posun + j, ref ted);
                        if (zlepseno) break;
                    }

                    pohyb |= zlepseno;
                    if (!zlepseno) break;
                }

                // a zkusmo oběma směry, čím dál většími skoky
                foreach (var smer in new[] { 1, -1 })
                    for (var krok = o.Krok; krok <= (o.Max - o.Min) / 2 + o.Krok && ted > 0 && _volani < konec; krok *= 3)
                        if (Posun(n, s, x, i, x[i] + smer * krok, ref ted)) pohyb = true;
                foreach (var h in o.Cisla.Take(60))
                    if (ted > 0 && _volani < konec) pohyb |= Posun(n, s, x, i, h, ref ted);
            }
        }

        return ted <= 0;
    }

    private bool PosunData(int n, int s, decimal[] x, decimal o, ref double ted)
    {
        var y = (decimal[])x.Clone();
        for (var i = 0; i < y.Length; i++) if (_obory[i].Druh == "datum") y[i] = Vloz(i, y[i] + o);
        Zkus(y);
        var v = Ted(n, s);
        if (v >= ted) return false;
        ted = v;
        y.CopyTo(x, 0);
        return true;
    }

    private bool Posun(int n, int s, decimal[] x, int i, decimal h, ref double ted)
    {
        var puvodni = x[i];
        x[i] = Vloz(i, h);
        if (x[i] == puvodni) return false;
        Zkus(x);
        var v = Ted(n, s);
        if (v < ted) { ted = v; return true; }
        x[i] = puvodni;
        return false;
    }

    /// <summary>
    /// Vady, kterých by si nalezené vstupy nevšimly: hledá pro ně další vstupy. U posunuté hranice se drží
    /// přesná rovnost a mění se ostatní údaje, dokud se nepozná, na kterou stranu rovnost patří.
    /// </summary>
    public void Dobij(int[] vztahVady, bool[] mimo, int pokusu)
    {
        var konec = _kroku + _krokuNejvic / 4;
        var zkouseno = new int[vztahVady.Length];
        var dosly = vztahVady.Select(_ => new List<decimal[]>()).ToArray();
        var hotova = new bool[vztahVady.Length];
        foreach (var (vstup, _, _) in Nalezene.ToArray())
        {
            if (ZTextu(vstup) is not { } x) continue;
            Zkus(x);
            var ma = _vysledek;
            var tady = Enumerable.Range(0, hotova.Length).Where(v => !hotova[v] && !mimo[v] && PvBeh.Dosazena[v] == PvBeh.Volani).ToArray();
            foreach (var v in tady)
            {
                // nejdřív vstupy s přesnou rovností, těch je málo a jsou nejcennější
                var rovno = vztahVady[v] >= 0 && PvBeh.RKdy[vztahVady[v]] == PvBeh.Volani && PvBeh.Nejbliz[vztahVady[v]] == 0;
                if (rovno) dosly[v].Insert(0, x); else if (dosly[v].Count < 60) dosly[v].Add(x);
            }

            foreach (var v in tady)
            {
                // stačí pár desítek vstupů; zbytek rozpočtu patří cílenému hledání
                var rovno = vztahVady[v] >= 0 && dosly[v][0] == x;
                if (_kroku < konec && zkouseno[v] < (rovno ? 120 : 60)) { zkouseno[v]++; hotova[v] = Jinak(v, x, ma); }
            }
        }

        konec = _kroku + _krokuNejvic / 2;
        for (var v = 0; v < hotova.Length; v++)
        {
            if (hotova[v] || mimo[v] || dosly[v].Count == 0) continue;
            for (var k = 0; k < pokusu && _kroku < konec; k++)
            {
                var x = (decimal[])dosly[v][Nahoda(Math.Min(dosly[v].Count, k < pokusu / 2 ? 5 : 60))].Clone();
                for (var j = 0; j <= Nahoda(3); j++)
                {
                    var i = Nahoda(_obory.Length);
                    x[i] = _obory[i].Druh is "cislo" or "datum" && Nahoda(3) == 0 ? Vloz(i, x[i] + (Nahoda(21) - 10) * _obory[i].Krok * (decimal)Math.Pow(10, Nahoda(5))) : Losuj(i, x);
                }

                if (vztahVady[v] >= 0 && k % 2 == 0 && !Priblizuj(vztahVady[v], 0, x, 250)) continue;
                Zkus(x);
                if (PvBeh.Dosazena[v] != PvBeh.Volani || !Jinak(v, x, _vysledek)) continue;
                var t = Text(x);
                if (_videne.Add(string.Join("\u0001", t))) Nalezene.Add((t, true, true));
                break;
            }
        }
    }

    private bool Jinak(int v, decimal[] x, string ma)
    {
        PvBeh.Vada = v;
        PvBeh.Zacni();
        PvBeh.Mez = _krokuNaVolani;
        var jinak = _spust(Text(x)).Vysledek != ma;
        PvBeh.Vada = -1;
        _kroku += PvBeh.Kroku + 20;
        return jinak;
    }

    private void Obmenuj(int b)
    {
        // vyjde se ze vstupu, který došel nejblíž: do větve, ve které tahle leží
        var rodic = Uvnitr[b];
        if ((rodic >= 0 ? _prvni[rodic] : _prvni.FirstOrDefault(p => p is not null)) is not { } zaklad) return;
        for (var i = 0; i < _obory.Length; i++)
        {
            var hodnoty = _obory[i].Druh switch
            {
                "bool" => [0, 1], "text" => Enumerable.Range(0, Math.Min(80, _slova[i].Count)).Select(j => (decimal)j), _ => _obory[i].Cisla.Take(80),
            };
            foreach (var h in hodnoty)
            {
                if (PvBeh.Zasahy[b] || Konec) return;
                var x = (decimal[])zaklad.Clone();
                x[i] = Vloz(i, h);
                Zkus(x);
            }
        }

        for (var k = 0; k < 200 && !PvBeh.Zasahy[b] && !Konec; k++)
        {
            var x = (decimal[])zaklad.Clone();
            for (var j = 0; j < 2; j++) { var i = Nahoda(_obory.Length); x[i] = Losuj(i, x); }
            Zkus(x);
        }
    }
}
