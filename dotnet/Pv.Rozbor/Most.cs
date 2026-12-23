using System.Collections;
using System.Globalization;
using System.Reflection;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Nodes;

/// <summary>Spojení se starým kódem: spočítá jeho výsledky a přečte data, která načetl.</summary>
internal sealed class Most
{
    private const BindingFlags Vse = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static | BindingFlags.Instance;
    private static readonly JsonSerializerOptions Zapis = new() { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping };
    private readonly Type _trida;
    private readonly Assembly _knihovna;

    public Most(string dll, string trida, string data)
    {
        _knihovna = Assembly.LoadFrom(Path.GetFullPath(dll));
        _trida = _knihovna.GetType(trida) ?? throw new InvalidOperationException($"v {Path.GetFileName(dll)} není třída {trida}");
        _trida.GetMethod("Inicializuj", BindingFlags.Public | BindingFlags.Static, [typeof(string)])?.Invoke(null, [data]);
    }

    public int Spust()
    {
        string? radek;
        while ((radek = Console.ReadLine()) != null)
        {
            var d = JsonNode.Parse(radek)!;
            JsonNode odpoved;
            try
            {
                odpoved = (string)d["co"]! switch
                {
                    "volej" => Volej((string)d["metoda"]!, d["davka"]!.AsArray()),
                    "data" => Data(d),
                    "ahoj" => new JsonObject(),
                    "pokryti" => Zasahy(),
                    "trida" => Trida(d),
                    "hodnoty" => Hodnoty(),
                    "hledej" => Hledej(d),
                    "vady" => Vady(d),
                    _ => throw new InvalidOperationException("neznámý dotaz"),
                };
            }
            catch (Exception e)
            {
                odpoved = new JsonObject { ["chyba"] = e.GetBaseException().Message };
            }

            Console.WriteLine(odpoved.ToJsonString(Zapis));
        }

        return 0;
    }

    // Které větve se od spuštění vykonaly (jen v knihovnách přeložených s počítadlem, viz Pokryti.cs).
    private static JsonNode Zasahy()
    {
        var ven = new JsonObject();
        foreach (var t in AppDomain.CurrentDomain.GetAssemblies().Where(a => !a.IsDynamic).SelectMany(a => a.DefinedTypes).Where(t => t.Name.StartsWith("PvPokryti_")))
            ven[t.Name["PvPokryti_".Length..]] = new string(((bool[])t.GetField("Zasahy", Vse)!.GetValue(null)!).Select(z => z ? '1' : '0').ToArray());
        return new JsonObject { ["h"] = ven };
    }

    private JsonNode Volej(string metoda, JsonArray davka)
    {
        var m = _trida.GetMethod(metoda, BindingFlags.Public | BindingFlags.Static)
                ?? throw new InvalidOperationException($"adaptér nemá metodu {metoda}");
        var p = m.GetParameters();
        var vysledky = new JsonArray();
        foreach (var vstup in davka)
        {
            try
            {
                vysledky.Add(Ven(Hotove(m.Invoke(null, Argumenty(p, vstup!.AsArray()))), 0));
            }
            catch (ArgumentOutOfRangeException e) when (p.Any(x => JeDatum(x.ParameterType)))      // datum, které neexistuje
            {
                vysledky.Add(new JsonObject { ["vyjimka"] = e.GetType().Name, ["zprava"] = e.Message });
            }
            catch (Exception e) when (e is OverflowException or FormatException)        // číslo, které se do typu vstupu nevejde
            {
                vysledky.Add(new JsonObject { ["vyjimka"] = e.GetType().Name, ["zprava"] = e.Message });
            }
            catch (TargetInvocationException e)
            {
                vysledky.Add(new JsonObject { ["vyjimka"] = e.InnerException!.GetType().Name, ["zprava"] = e.InnerException.Message });
            }
        }

        return new JsonObject { ["h"] = vysledky };
    }

    // -- zkoušky v kopii programu s měřením (Zkousky.cs, PvBeh.cs) ------------------------------------

    private (MethodInfo M, ParameterInfo[] P)[] Metody(JsonNode d) => d["metody"]!.AsArray().Select(m => _trida.GetMethod((string)m!, BindingFlags.Public | BindingFlags.Static)!).Select(m => (m, m.GetParameters())).ToArray();

    private static string? Spocti((MethodInfo M, ParameterInfo[] P) m, JsonArray vstup)
    {
        try { return Ven(Hotove(m.M.Invoke(null, Argumenty(m.P, vstup))), 0)?.ToJsonString() ?? "null"; }
        catch (ArgumentOutOfRangeException) when (m.P.Any(x => JeDatum(x.ParameterType))) { return null; }
        catch (Exception e) when (e is TargetInvocationException or OverflowException or FormatException) { return null; }
    }

    private static JsonArray Pole(string[] t) => new(t.Select(x => (JsonNode)x).ToArray());

    // Texty, čísla a data, která program po načtení drží v paměti (klíče číselníků, limity…): z nich se losují vstupy.
    private JsonNode Hodnoty()
    {
        var knihovny = Directory.GetFiles(Path.GetDirectoryName(_knihovna.Location)!, "*.dll").Where(s => Path.GetFileName(s) != "Pv.Rozbor.dll").Order(StringComparer.Ordinal).Select(Assembly.LoadFrom).ToArray();
        var (texty, cisla, data) = (new List<string>(), new List<decimal>(), new List<int>());
        var fronta = new Queue<(object O, int H)>();
        foreach (var t in knihovny.SelectMany(a => a.DefinedTypes).Where(t => !t.ContainsGenericParameters && !t.IsEnum))
            foreach (var f in t.GetFields(BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic).Where(f => !f.IsLiteral))
            {
                object? h;
                try { h = f.GetValue(null); } catch (Exception) { continue; }
                if (h is not null) fronta.Enqueue((h, 0));
            }

        var videno = new HashSet<object>(ReferenceEqualityComparer.Instance);
        for (var krok = 0; fronta.Count > 0 && krok < 20_000; krok++)
        {
            var (o, h) = fronta.Dequeue();
            switch (o)
            {
                case string s: if (s.Length <= 40) texty.Add(s); continue;
                case DateOnly d: data.Add(d.DayNumber); continue;
                case DateTime d: data.Add(DateOnly.FromDateTime(d).DayNumber); continue;
                case int or long or decimal or double or short or byte: try { cisla.Add(Convert.ToDecimal(o, CultureInfo.InvariantCulture)); } catch (OverflowException) { } continue;
            }

            if (o is Delegate or Type or MemberInfo or Pointer || h > 8 || !o.GetType().IsValueType && !videno.Add(o)) continue;
            if (o is IDictionary slovnik) { foreach (DictionaryEntry z in slovnik) { fronta.Enqueue((z.Key, h + 1)); if (z.Value is not null) fronta.Enqueue((z.Value, h + 1)); } continue; }
            if (o is IEnumerable rada) { foreach (var x in rada.Cast<object?>().Take(2000)) if (x is not null) fronta.Enqueue((x, h + 1)); continue; }
            if (o.GetType().Assembly == typeof(object).Assembly && !o.GetType().IsGenericType) continue;
            for (var t = o.GetType(); t != null && t != typeof(object); t = t.BaseType)
                foreach (var f in t.GetFields(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly))
                    if (f.GetValue(o) is { } x) fronta.Enqueue((x, h + 1));
        }

        return new JsonObject
        {
            ["texty"] = Pole(texty.Distinct().Take(400).ToArray()), ["cisla"] = Pole(cisla.Distinct().Take(400).Select(x => x.ToString(CultureInfo.InvariantCulture)).ToArray()),
            ["data"] = Pole(data.Distinct().Take(200).Select(x => x.ToString(CultureInfo.InvariantCulture)).ToArray()),
        };
    }

    private JsonNode Hledej(JsonNode d)
    {
        var metody = Metody(d);
        PvBeh.Priprav((int)d["vetvi"]!, (int)d["vztahu"]!, (int)d["vad"]!);
        PvBeh.Vada = -1;
        var h = new Hledani(d["obory"]!.AsArray(), t => { var a = Pole(t); var h = metody.Select(m => Spocti(m, a)).ToArray(); return (string.Join("\u0001", h.Select(x => x ?? "–")), h.All(x => x is not null)); },
            (int)d["seminko"]!, (long)d["kroku"]!, (long)d["krokuNaVolani"]!) { Uvnitr = d["uvnitr"]!.AsArray().Select(x => (int?)x ?? -1).ToArray() };
        h.Losuj((int)d["losovat"]!, d["zadane"]!.AsArray().Select(v => v!.AsArray().Select(x => (string)x!).ToArray()));
        h.Mir((int)d["naCil"]!, d["mimo"]!.AsArray().Select(x => (bool)x!).ToArray());
        h.Okoli();
        h.Dobij(d["vztahVady"]!.AsArray().Select(x => (int)x!).ToArray(), d["mimoVady"]!.AsArray().Select(x => (bool)x!).ToArray(), (int)d["naVadu"]!);
        PvBeh.Mez = long.MaxValue;
        return new JsonObject
        {
            ["h"] = new JsonArray(h.Nalezene.Select(n => (JsonNode)new JsonObject { ["vstup"] = Pole(n.Vstup), ["nove"] = n.Nove, ["platny"] = n.Platny }).ToArray()),
            ["spustil"] = new JsonObject(h.Spustil.Select(s => new KeyValuePair<string, JsonNode?>(s.Key.ToString(CultureInfo.InvariantCulture), Pole(s.Value)))),
            ["vetve"] = new string(PvBeh.Zasahy.Select(z => z ? '1' : '0').ToArray()), ["vztahy"] = new string(PvBeh.Videno.Select(z => z ? '1' : '0').ToArray()),
        };
    }

    // Zapíná vady po jedné a hledá mezi vyzkoušenými vstupy takový, na kterém program s vadou spočítá něco jiného.
    private JsonNode Vady(JsonNode d)
    {
        var metody = Metody(d);
        var vstupy = d["vstupy"]!.AsArray().Select(v => v!.AsArray()).ToArray();
        var (vad, nejvic, celkem) = ((int)d["vad"]!, (int)d["naVadu"]!, (long)d["kroku"]!);
        PvBeh.Priprav((int)d["vetvi"]!, (int)d["vztahu"]!, vad);
        PvBeh.Vada = -1;
        var vztahVady = d["vztahVady"]!.AsArray().Select(x => (int)x!).ToArray();
        var dosly = Enumerable.Range(0, vad).Select(_ => new List<(int Vstup, int Metoda)>()).ToArray();
        var ma = new string?[vstupy.Length, metody.Length];
        var kroku = new long[vstupy.Length, metody.Length];
        PvBeh.Mez = (long)d["krokuNaVolani"]!;
        for (var i = 0; i < vstupy.Length; i++)
            for (var j = 0; j < metody.Length; j++)
            {
                PvBeh.Zacni();
                ma[i, j] = Spocti(metody[j], vstupy[i]);
                kroku[i, j] = PvBeh.Kroku;
                for (var v = 0; v < vad; v++)
                {
                    if (PvBeh.Dosazena[v] != PvBeh.Volani) continue;
                    // vstupů s přesnou rovností bývá málo a posunutou hranici poznají jen ony
                    if (vztahVady[v] is >= 0 and var n && PvBeh.RKdy[n] == PvBeh.Volani && PvBeh.Nejbliz[n] == 0) dosly[v].Insert(0, (i, j)); else dosly[v].Add((i, j));
                }
            }

        var vetve = new string(PvBeh.Zasahy.Select(z => z ? '1' : '0').ToArray());        // ještě bez vad
        var ven = new JsonArray();
        long spotreba = 0;
        for (var v = 0; v < vad; v++)
        {
            // prvních pár, pak rovnoměrně přes všechny vstupy, které k místu došly
            var (uchazeci, nalez, zkouseno) = (dosly[v], -1, 0);
            var skok = Math.Max(1, uchazeci.Count / Math.Max(1, nejvic));
            foreach (var k in Enumerable.Range(0, Math.Min(150, uchazeci.Count)).Concat(Enumerable.Range(0, skok).SelectMany(od => Enumerable.Range(0, uchazeci.Count / skok).Select(q => od + q * skok))))
            {
                if (nalez >= 0 || zkouseno >= nejvic || spotreba >= celkem) break;
                var (i, j) = uchazeci[k];
                PvBeh.Vada = v;
                PvBeh.Zacni();
                PvBeh.Mez = 20 * kroku[i, j] + 10_000;
                var jinak = Spocti(metody[j], vstupy[i]);
                spotreba += PvBeh.Kroku + 20;
                zkouseno++;
                if (jinak != ma[i, j]) nalez = i;
            }

            PvBeh.Vada = -1;
            ven.Add(new JsonObject { ["doslo"] = uchazeci.Count, ["zkouseno"] = zkouseno, ["nalez"] = nalez });
        }

        PvBeh.Mez = long.MaxValue;
        return new JsonObject { ["h"] = ven, ["vetve"] = vetve, ["vztahy"] = new string(PvBeh.Videno.Select(z => z ? '1' : '0').ToArray()) };
    }

    private static bool JeDatum(Type t) => t == typeof(DateTime) || t == typeof(DateOnly);

    // Datum se zadává třemi čísly (rok, měsíc, den), všechno ostatní jedním údajem.
    private static object[] Argumenty(ParameterInfo[] parametry, JsonArray vstup)
    {
        var ven = new List<object>();
        var i = 0;
        foreach (var t in parametry.Select(p => p.ParameterType))
        {
            if (!JeDatum(t)) { ven.Add(Hodnota((string)vstup[i++]!, t)); continue; }
            var (rok, mesic, den) = (int.Parse((string)vstup[i]!), int.Parse((string)vstup[i + 1]!), int.Parse((string)vstup[i + 2]!));
            i += 3;
            ven.Add(t == typeof(DateTime) ? new DateTime(rok, mesic, den) : new DateOnly(rok, mesic, den));
        }

        return ven.ToArray();
    }

    // Metoda může vracet úlohu (async); zajímá nás až její výsledek.
    private static object? Hotove(object? h)
    {
        if (h?.GetType() is { IsGenericType: true } v && v.GetGenericTypeDefinition() == typeof(ValueTask<>)) h = v.GetMethod("AsTask")!.Invoke(h, null);
        if (h is not Task u) return h;
        u.GetAwaiter().GetResult();
        return u.GetType().GetProperty("Result")?.GetValue(u);
    }

    private static object Hodnota(string s, Type t) =>
        t.IsEnum ? Enum.ToObject(t, long.Parse(s, CultureInfo.InvariantCulture)) : t == typeof(string) ? s : t == typeof(bool) ? s == "true" : Convert.ChangeType(s, t, CultureInfo.InvariantCulture);

    // Typ podle jména ze zdrojáku; typ uvnitř jiné třídy má za běhu místo tečky plus (Katalog.Radek → Katalog+Radek).
    private Type Typ(string jmeno)
    {
        var knihovny = AppDomain.CurrentDomain.GetAssemblies().Prepend(_knihovna)
            .Concat(_knihovna.GetReferencedAssemblies().Select(a => Path.Combine(Path.GetDirectoryName(_knihovna.Location)!, a.Name + ".dll") is var s && File.Exists(s) ? Assembly.LoadFrom(s) : Assembly.Load(a))).Distinct().ToArray();
        for (var zkouseno = jmeno; ; zkouseno = zkouseno[..zkouseno.LastIndexOf('.')] + "+" + zkouseno[(zkouseno.LastIndexOf('.') + 1)..])
        {
            if (knihovny.Select(k => k.GetType(zkouseno)).FirstOrDefault(t => t != null) is { } typ) return typ;
            if (!zkouseno.Contains('.')) throw new InvalidOperationException($"typ {jmeno} jsem nenašel");
        }
    }

    // Která třída je za běhu v poli objektu (pole je typu rozhraní nebo předka).
    private JsonNode Trida(JsonNode d)
    {
        var typ = Typ((string)d["typ"]!);
        var jmeno = (string)d["jmeno"]!;
        var f = typ.GetField(jmeno, Vse);
        var v = f is null ? typ.GetProperty(jmeno, Vse) : null;
        var h = f is not null ? f.GetValue(f.IsStatic ? null : Najdi(typ)) : v?.GetValue(v.GetMethod!.IsStatic ? null : Najdi(typ));
        string? Jmeno(object? o) => o?.GetType().FullName?.Replace('+', '.');
        if ((bool?)d["prvky"] == true)              // seznam objektů: třída každého prvku
            return new JsonObject { ["h"] = h is IEnumerable e and not string and not IDictionary ? new JsonArray(e.Cast<object?>().Take(21).Select(x => (JsonNode?)Jmeno(x)).ToArray()) : null };
        return new JsonObject { ["h"] = Jmeno(h) };
    }

    // Data: metoda (se jménem a argumenty) nebo pole objektu, který po inicializaci drží adaptér.
    private JsonNode Data(JsonNode d)
    {
        var typ = Typ((string)d["typ"]!);
        var jmeno = (string)d["jmeno"]!;
        if ((string)d["druh"]! == "pole")
        {
            var f = typ.GetField(jmeno, Vse);
            if (f != null) return new JsonObject { ["h"] = Ven(f.GetValue(f.IsStatic ? null : Najdi(typ)), 0) };
            var v = typ.GetProperty(jmeno, Vse) ?? throw new InvalidOperationException($"{typ.Name}.{jmeno} neexistuje");
            return new JsonObject { ["h"] = Ven(v.GetValue(v.GetMethod!.IsStatic ? null : Najdi(typ)), 0) };
        }

        var arg = d["arg"]!.AsArray();
        var m = typ.GetMethods(Vse).Single(x => x.Name == jmeno && x.GetParameters().Length == arg.Count);
        var hodnoty = m.GetParameters().Select((p, i) => Hodnota((string)arg[i]!, p.ParameterType)).ToArray();
        try
        {
            return new JsonObject { ["h"] = Ven(Hotove(m.Invoke(m.IsStatic ? null : Najdi(typ), hodnoty)), 0) };
        }
        catch (TargetInvocationException e)
        {
            return new JsonObject { ["vyjimka"] = e.InnerException!.GetType().Name, ["zprava"] = e.InnerException.Message };
        }
    }

    private object Najdi(Type typ)
    {
        var fronta = new Queue<object>(_trida.GetFields(BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic)
            .Select(f => f.GetValue(null)).OfType<object>());
        var videno = new HashSet<object>(ReferenceEqualityComparer.Instance);
        while (fronta.Count > 0)
        {
            var o = fronta.Dequeue();
            if (typ.IsInstanceOfType(o)) return o;
            if (!videno.Add(o)) continue;
            if (o is IList { Count: <= 100 } seznam && !(o.GetType().GetElementType()?.IsPrimitive ?? false))
                foreach (var x in seznam.OfType<object>().Where(x => x.GetType().Assembly != typeof(object).Assembly)) fronta.Enqueue(x);
            if (o.GetType().Assembly == typeof(object).Assembly) continue;
            for (var t = o.GetType(); t != null && t != typeof(object); t = t.BaseType)
                foreach (var f in t.GetFields(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly))
                    if (f.GetValue(o) is { } h && !f.FieldType.IsPrimitive) fronta.Enqueue(h);
        }

        throw new InvalidOperationException($"objekt typu {typ.Name} adaptér po inicializaci nedrží");
    }

    private static JsonNode? Ven(object? h, int hloubka)
    {
        switch (h)
        {
            case null: return null;
            case bool b: return b;
            case string s: return new JsonObject { ["s"] = s };
            case double x: return new JsonObject { ["f"] = x.ToString("R", CultureInfo.InvariantCulture) };
            case float x: return new JsonObject { ["f"] = ((double)x).ToString("R", CultureInfo.InvariantCulture) };
            case Enum e: return Convert.ToInt64(e).ToString(CultureInfo.InvariantCulture);
            case DateOnly d: return new JsonObject { ["d"] = (d.DayNumber + 1).ToString(CultureInfo.InvariantCulture) };      // pořadové číslo dne, 1. 1. 0001 = 1
            case DateTime d when d.TimeOfDay == TimeSpan.Zero: return Ven(DateOnly.FromDateTime(d), hloubka);
            case DateTime or DateTimeOffset or TimeSpan: throw new InvalidOperationException("datum s časem v načtených datech");
            case char z: return new JsonObject { ["s"] = z.ToString() };
            case decimal or int or long or short or byte: return ((IFormattable)h).ToString(null, CultureInfo.InvariantCulture);
        }

        if (hloubka > 6) throw new InvalidOperationException("data jsou moc hluboko vnořená");
        if (h is IDictionary slovnik)
        {
            var o = new JsonArray();
            foreach (DictionaryEntry z in slovnik) o.Add(new JsonArray(Ven(z.Key, hloubka + 1), Ven(z.Value, hloubka + 1)));
            // slovník, který nerozlišuje velikost písmen, se tak musí chovat i v modelu
            var porovnani = h.GetType().GetProperty("Comparer")?.GetValue(h);
            var bez = porovnani is IEqualityComparer<string> c && c.Equals("a", "A");
            if (porovnani is IEqualityComparer<string> d && (d.Equals("a", "a ") || d.Equals("a", "á")))
                throw new InvalidOperationException("slovník s neobvyklým porovnáváním klíčů");
            return bez ? new JsonObject { ["slovnik"] = o, ["bezVelikosti"] = true } : new JsonObject { ["slovnik"] = o };
        }

        if (h is Array { Rank: 2 } tabulka)
            return new JsonArray(Enumerable.Range(0, tabulka.GetLength(0)).Select(i => (JsonNode)new JsonArray(
                Enumerable.Range(0, tabulka.GetLength(1)).Select(j => Ven(tabulka.GetValue(i, j), hloubka + 1)).ToArray())).ToArray());
        if (h is IEnumerable rada) return new JsonArray(rada.Cast<object?>().Select(x => Ven(x, hloubka + 1)).ToArray());
        var zaznam = new JsonObject();
        foreach (var p in h.GetType().GetProperties(BindingFlags.Instance | BindingFlags.Public).Where(p => p.GetIndexParameters().Length == 0))
            zaznam[p.Name] = Ven(p.GetValue(h), hloubka + 1);
        foreach (var f in h.GetType().GetFields(BindingFlags.Instance | BindingFlags.Public))
            zaznam[f.Name] = Ven(f.GetValue(h), hloubka + 1);
        return new JsonObject { ["zaznam"] = zaznam };
    }
}
