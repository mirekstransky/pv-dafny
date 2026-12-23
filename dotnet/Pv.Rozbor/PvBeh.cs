/// <summary>
/// Měření uvnitř starého kódu. Kopie starého programu, kterou překládá Zkousky.cs, volá tyhle metody:
/// hlásí, kterou větví prošla a jak blízko sobě byla dvě porovnávaná čísla. Podle toho hledání (Hledani.cs)
/// míří na místa, která se ještě nespustila. Umí v ní taky zapnout právě jednu „vadu“ (jiná hranice, jiné číslo…).
/// Dokud žádná vada zapnutá není, počítá kopie přesně totéž co původní program.
/// </summary>
public static class PvBeh
{
    private const int Dost = 1 << 17;           // než se zavolá Priprav, měří se i načítání dat při spuštění
    public static bool[] Zasahy = new bool[Dost];     // větve, které se někdy spustily
    public static int[] VKdy = new int[Dost];   // větev → číslo volání, ve kterém se naposled spustila
    public static bool[] Videno = new bool[3 * Dost];     // porovnání n: [3n] menší, [3n+1] rovno, [3n+2] větší
    public static double[] Nejmin = new double[Dost], Nejvic = new double[Dost], Nejbliz = new double[Dost];     // rozdíl obou stran v tomhle volání
    public static int[] RKdy = new int[Dost];
    public static int[] Dosazena = new int[Dost];     // vada → číslo volání, ve kterém se k ní naposled došlo
    public static int Volani = 1, Vada = -1;
    public static long Kroku, Mez = long.MaxValue;
    public static bool Nove;

    public static void Priprav(int vetvi, int vztahu, int vad)
    {
        (Zasahy, VKdy) = (new bool[vetvi + 2], new int[vetvi + 2]);
        (Videno, Nejmin, Nejvic, Nejbliz, RKdy) = (new bool[3 * vztahu + 3], new double[vztahu + 1], new double[vztahu + 1], new double[vztahu + 1], new int[vztahu + 1]);
        Dosazena = new int[vad + 1];
    }

    public static void Zacni() { Volani++; Kroku = 0; Nove = false; }

    // co se stane v programu se zapnutou vadou, se jako vyzkoušené nepočítá

    // -- větve ----------------------------------------------------------------------------

    public static bool Z(int n)
    {
        if (++Kroku > Mez) throw new InvalidOperationException("PvBeh: moc kroků");
        if (Vada < 0 && !Zasahy[n]) { Zasahy[n] = true; Nove = true; }
        VKdy[n] = Volani;
        return true;
    }

    public static bool Z(int n, bool c) { Z(c ? n : n + 1); return c; }
    public static T R<T>(int n, T x) { Z(n); return x; }

    /// <summary>Část podmínky spojené „a“ / „nebo“; vada: jako by tam nebyla.</summary>
    public static bool O(int n, int vada, bool jakoby, bool c)
    {
        Z(c ? n : n + 1);
        return V(vada) ? jakoby : c;
    }

    private static bool V(int vada)
    {
        if (vada < 0) return false;
        Dosazena[vada] = Volani;
        return Vada == vada;
    }

    // -- porovnání ------------------------------------------------------------------------

    private static int Rozdil(int n, double d, int znak)
    {
        if (Vada < 0 && !Videno[3 * n + 1 + znak]) { Videno[3 * n + 1 + znak] = true; Nove = true; }
        if (RKdy[n] != Volani) { RKdy[n] = Volani; Nejmin[n] = Nejvic[n] = Nejbliz[n] = d; return znak; }
        if (d < Nejmin[n]) Nejmin[n] = d;
        if (d > Nejvic[n]) Nejvic[n] = d;
        if (Math.Abs(d) < Math.Abs(Nejbliz[n])) Nejbliz[n] = d;
        return znak;
    }

    // op: 0 <, 1 <=, 2 >, 3 >=, 4 ==, 5 !=; vada: sousední znaménko (hranice posunutá o rovnost)
    private static bool Vyhodnot(int op, int z) => op switch { 0 => z < 0, 1 => z <= 0, 2 => z > 0, 3 => z >= 0, 4 => z == 0, _ => z != 0 };

    public static bool P(int n, int op, int vada, long a, long b) =>
        Vyhodnot(V(vada) ? op ^ 1 : op, Rozdil(n, (double)a - b, a.CompareTo(b)));

    public static bool P(int n, int op, int vada, decimal a, decimal b)
    {
        double d;
        try { d = (double)(a - b); } catch (OverflowException) { d = (double)a - (double)b; }
        return Vyhodnot(V(vada) ? op ^ 1 : op, Rozdil(n, d, a.CompareTo(b)));
    }

    public static bool P(int n, int op, int vada, double a, double b)
    {
        if (double.IsNaN(a) || double.IsNaN(b)) return op == 5;
        return Vyhodnot(V(vada) ? op ^ 1 : op, Rozdil(n, a - b, a.CompareTo(b)));
    }

    /// <summary>Číslo, podle kterého se větví (switch, is): vzdálenost od hodnot napsaných ve větvích.</summary>
    public static T S<T>(int n, T x, params decimal[] hranice) where T : struct, IConvertible
    {
        decimal h;
        try { h = Convert.ToDecimal(x, System.Globalization.CultureInfo.InvariantCulture); } catch (OverflowException) { return x; }
        for (var i = 0; i < hranice.Length; i++) Rozdil(n + i, (double)(h - hranice[i]), h.CompareTo(hranice[i]));
        return x;
    }

    // -- počty; vada: opačný znak, jiné číslo ---------------------------------------------

    public static decimal A(int v, char op, decimal a, decimal b)
    {
        if (V(v)) op = op switch { '+' => '-', '-' => '+', '*' => '/', _ => '*' };
        return op switch { '+' => a + b, '-' => a - b, '*' => a * b, _ => a / b };
    }

    public static double A(int v, char op, double a, double b)
    {
        if (V(v)) op = op switch { '+' => '-', '-' => '+', '*' => '/', _ => '*' };
        return op switch { '+' => a + b, '-' => a - b, '*' => a * b, _ => a / b };
    }

    public static int A(int v, char op, bool hlidat, int a, int b)
    {
        if (V(v)) op = op switch { '+' => '-', '-' => '+', '*' => '/', _ => '*' };
        if (hlidat) checked { return op switch { '+' => a + b, '-' => a - b, '*' => a * b, _ => a / b }; }
        unchecked { return op switch { '+' => a + b, '-' => a - b, '*' => a * b, _ => a / b }; }
    }

    public static long A(int v, char op, bool hlidat, long a, long b)
    {
        if (V(v)) op = op switch { '+' => '-', '-' => '+', '*' => '/', _ => '*' };
        if (hlidat) checked { return op switch { '+' => a + b, '-' => a - b, '*' => a * b, _ => a / b }; }
        unchecked { return op switch { '+' => a + b, '-' => a - b, '*' => a * b, _ => a / b }; }
    }

    public static int C(int v, int x) => V(v) ? x + 1 : x;
    public static long C(int v, long x) => V(v) ? x + 1 : x;
    public static decimal C(int v, decimal x) => V(v) ? x == 0 ? 1 : x * 1.01m : x;
    public static double C(int v, double x) => V(v) ? x == 0 ? 1 : x * 1.01 : x;

    // -- menší / větší ze dvou; vada: vždycky první, vždycky druhé ------------------------

    public static int M(int n, int v, bool min, int a, int b) => (int)M(n, v, min, (long)a, (long)b);

    public static long M(int n, int v, bool min, long a, long b)
    {
        Rozdil(n, (double)a - b, a.CompareTo(b));
        return V(v) ? a : V(v + 1) ? b : min ? Math.Min(a, b) : Math.Max(a, b);
    }

    public static decimal M(int n, int v, bool min, decimal a, decimal b)
    {
        double d;
        try { d = (double)(a - b); } catch (OverflowException) { d = (double)a - (double)b; }
        Rozdil(n, d, a.CompareTo(b));
        return V(v) ? a : V(v + 1) ? b : min ? Math.Min(a, b) : Math.Max(a, b);
    }

    public static double M(int n, int v, bool min, double a, double b)
    {
        if (!double.IsNaN(a) && !double.IsNaN(b)) Rozdil(n, a - b, a.CompareTo(b));
        return V(v) ? a : V(v + 1) ? b : min ? Math.Min(a, b) : Math.Max(a, b);
    }

    // -- zaokrouhlení; vady: jiný směr poloviny, žádné zaokrouhlení -----------------------

    public static decimal K(int n, int v, decimal x, int mist, MidpointRounding jak)
    {
        if (jak is MidpointRounding.ToEven or MidpointRounding.AwayFromZero)
        {
            try
            {
                decimal na = 1;
                for (var i = 0; i < mist; i++) na *= 10;
                var y = Math.Abs(x) * na;
                var d = y - Math.Floor(y) - 0.5m;
                Rozdil(n, (double)d, d.CompareTo(0m));
            }
            catch (OverflowException) { }
            if (V(v)) return Math.Round(x, mist, jak == MidpointRounding.ToEven ? MidpointRounding.AwayFromZero : MidpointRounding.ToEven);
        }

        return V(v + 1) ? x : Math.Round(x, mist, jak);
    }

    public static double K(int n, int v, double x, int mist, MidpointRounding jak)
    {
        if (jak is MidpointRounding.ToEven or MidpointRounding.AwayFromZero)
        {
            var y = Math.Abs(x) * Math.Pow(10, mist);
            var d = y - Math.Floor(y) - 0.5;
            if (!double.IsNaN(d)) Rozdil(n, d, d.CompareTo(0));
            if (V(v)) return Math.Round(x, mist, jak == MidpointRounding.ToEven ? MidpointRounding.AwayFromZero : MidpointRounding.ToEven);
        }

        return V(v + 1) ? x : Math.Round(x, mist, jak);
    }

    /// <summary>Dolů (0), nahoru (1), useknutí (2); vada: jiný z nich.</summary>
    public static decimal F(int v, int jak, decimal x) => (V(v) ? jak == 1 ? 0 : 1 : jak) switch { 0 => Math.Floor(x), 1 => Math.Ceiling(x), _ => Math.Truncate(x) };
    public static double F(int v, int jak, double x) => (V(v) ? jak == 1 ? 0 : 1 : jak) switch { 0 => Math.Floor(x), 1 => Math.Ceiling(x), _ => Math.Truncate(x) };
}
