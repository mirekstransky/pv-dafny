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
            catch (TargetInvocationException e)
            {
                vysledky.Add(new JsonObject { ["vyjimka"] = e.InnerException!.GetType().Name, ["zprava"] = e.InnerException.Message });
            }
        }

        return new JsonObject { ["h"] = vysledky };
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
        var knihovny = AppDomain.CurrentDomain.GetAssemblies().Prepend(_knihovna).Concat(_knihovna.GetReferencedAssemblies().Select(Assembly.Load)).Distinct().ToArray();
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
