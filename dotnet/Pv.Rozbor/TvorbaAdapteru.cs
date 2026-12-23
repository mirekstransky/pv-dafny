using System.Text;
using System.Text.Json.Nodes;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

/// <summary>
/// Napíše adaptér k metodě podle její hlavičky: ze vstupů, které jsou jen čísla, texty, ano/ne a data, poskládá
/// objekty, které metoda chce, a z výsledku udělá metodu pro každé číslo. Používá jen pár pevných obratů,
/// kterým rozumí i strojový výklad. Co z hlavičky nepozná, vypíše; nic si nedomýšlí.
/// </summary>
internal sealed class TvorbaAdapteru
{
    private const int Polozek = 3;              // seznam na vstupu: počet a nejvýš tolik položek
    private readonly List<(string Typ, string Jmeno)> _vstupy = [];
    private readonly SortedDictionary<string, string> _pomocne = new(StringComparer.Ordinal);
    private readonly List<string> _chybi = [], _vynechano = [];
    private readonly List<INamedTypeSymbol> _tridy = [];
    private readonly HashSet<string> _jmenaVstupu = [];

    private static readonly SymbolDisplayFormat Cele = SymbolDisplayFormat.FullyQualifiedFormat.WithMiscellaneousOptions(
        SymbolDisplayMiscellaneousOptions.UseSpecialTypes | SymbolDisplayMiscellaneousOptions.IncludeNullableReferenceTypeModifier);

    public static int Zapis(string zadani, string metoda, string prostor, string kam)
    {
        var d = JsonNode.Parse(File.ReadAllText(zadani))!;
        var preklady = new Dictionary<string, CSharpCompilation>(StringComparer.OrdinalIgnoreCase);
        CSharpCompilation posledni = null!;
        foreach (var projekt in d["projekty"]!.AsArray())
        {
            var slozka = (string)projekt!["slozka"]!;
            var arg = CSharpCommandLineParser.Default.Parse(projekt["argumenty"]!.AsArray().Select(a => (string)a!), slozka, null);
            var odkazy = arg.MetadataReferences.Select(o => preklady.TryGetValue(Path.GetFileNameWithoutExtension(o.Reference), out var p)
                ? p.ToMetadataReference() : (MetadataReference)MetadataReference.CreateFromFile(Path.GetFullPath(o.Reference, slozka), o.Properties));
            posledni = CSharpCompilation.Create(arg.CompilationName ?? Path.GetFileName(slozka),
                arg.SourceFiles.Select(f => CSharpSyntaxTree.ParseText(File.ReadAllText(f.Path), arg.ParseOptions, f.Path)), odkazy, arg.CompilationOptions);
            preklady[posledni.AssemblyName!] = posledni;
        }

        var t = new TvorbaAdapteru();
        foreach (var p in preklady.Values) t.Tridy(p.Assembly.GlobalNamespace);
        var (trida, jmeno) = metoda.LastIndexOf('.') is > 0 and var i ? (metoda[..i], metoda[(i + 1)..]) : ("", metoda);
        var nalezene = t._tridy.Where(x => trida == "" || x.Name == trida || x.ToDisplayString() == trida)
            .SelectMany(x => x.GetMembers(jmeno).OfType<IMethodSymbol>()).Where(m => m.MethodKind == MethodKind.Ordinary && Viditelna(m) && m.ContainingType.TypeKind != TypeKind.Interface).ToList();
        var ven = new JsonObject();
        if (nalezene.Count != 1)
            ven["chyba"] = nalezene.Count == 0 ? $"veřejnou metodu {metoda} jsem v projektu nenašel" : "metod s tímhle jménem je víc: " + string.Join("; ", nalezene.Select(m => m.ToDisplayString()));
        else
        {
            var (kod, vypocty) = t.Kod(nalezene[0], prostor);
            (ven["kod"], ven["vypocty"]) = (kod, new JsonArray(vypocty.Select(x => (JsonNode)x).ToArray()));
            ven["vstupy"] = new JsonArray(t._vstupy.Select(x => (JsonNode)x.Jmeno).ToArray());
            ven["chybi"] = new JsonArray(t._chybi.Select(x => (JsonNode)x).ToArray());
            ven["vynechano"] = new JsonArray(t._vynechano.Select(x => (JsonNode)x).ToArray());
        }

        File.WriteAllText(kam, ven.ToJsonString());
        return 0;
    }

    private static bool Viditelna(ISymbol s)
    {
        for (var x = s; x is not null and not INamespaceSymbol; x = x.ContainingSymbol) if (x.DeclaredAccessibility != Accessibility.Public) return false;
        return true;
    }

    private void Tridy(INamespaceOrTypeSymbol n)
    {
        foreach (var c in n.GetMembers())
        {
            if (c is INamedTypeSymbol t) { _tridy.Add(t); Tridy(t); }
            else if (c is INamespaceSymbol p) Tridy(p);
        }
    }

    // -- vstupy --------------------------------------------------------------------------------

    private static string Male(string s) => s.Length == 0 ? s : char.ToLowerInvariant(s[0]) + s[1..];
    private static string Velke(string s) => s.Length == 0 ? s : char.ToUpperInvariant(s[0]) + s[1..];

    /// <summary>Založí vstup a vrátí jeho jméno; když je krátké jméno obsazené, přidá se jméno objektu, do kterého patří.</summary>
    private string Vstup(string typ, string kde, string jmeno)
    {
        var j = Male(jmeno);
        // položky seznamu se jmenují všechny stejně: polozky1Castka, polozky2Castka…
        if (kde.Length > 0 && char.IsDigit(kde[^1]) && kde != jmeno || _jmenaVstupu.Contains(j) || SyntaxFacts.GetKeywordKind(j) != SyntaxKind.None) j = Male(kde) + Velke(jmeno);
        for (var i = 2; !_jmenaVstupu.Add(j); i++) j = Male(kde) + Velke(jmeno) + i;
        _vstupy.Add((typ, j));
        return j;
    }

    private static ITypeSymbol? Prvek(ITypeSymbol t) => t switch
    {
        IArrayTypeSymbol { Rank: 1 } a => a.ElementType,
        INamedTypeSymbol { TypeArguments.Length: 1 } n when n.Name is "List" or "IList" or "IReadOnlyList" or "IEnumerable" or "ICollection" or "IReadOnlyCollection" => n.TypeArguments[0],
        _ => null,
    };

    /// <summary>Výraz, který ze vstupů adaptéru složí hodnotu typu t.</summary>
    private string Sloz(ITypeSymbol t, string kde, string jmeno, int hloubka, IParameterSymbol? p = null)
    {
        switch (t.SpecialType)
        {
            case SpecialType.System_Int32 or SpecialType.System_Int64 or SpecialType.System_Decimal or SpecialType.System_Double or SpecialType.System_Boolean or SpecialType.System_String:
                return Vstup(t.WithNullableAnnotation(NullableAnnotation.NotAnnotated).ToDisplayString(Cele), kde, jmeno);
            case SpecialType.System_Int16 or SpecialType.System_Byte or SpecialType.System_UInt16 or SpecialType.System_SByte or SpecialType.System_UInt32:
                return $"checked(({t.ToDisplayString(Cele)}){Vstup("int", kde, jmeno)})";
            case SpecialType.System_Single: return $"(float){Vstup("double", kde, jmeno)}";
            case SpecialType.System_DateTime: return Vstup("global::System.DateTime", kde, jmeno);
        }

        if (t.ToDisplayString() == "System.DateOnly") return Vstup("global::System.DateOnly", kde, jmeno);
        if (t.Name == "CancellationToken") return "default";
        if (t is INamedTypeSymbol { OriginalDefinition.SpecialType: SpecialType.System_Nullable_T } n)
        {
            var ma = Vstup("bool", kde, "ma" + Velke(jmeno));
            return $"({ma} ? {Sloz(n.TypeArguments[0], kde, jmeno, hloubka)} : ({t.ToDisplayString(Cele)})null)";
        }

        if (t.TypeKind == TypeKind.Enum) return Vycet((INamedTypeSymbol)t, kde, jmeno);
        if (Prvek(t) is { } prvek)
        {
            if (hloubka > 3) { _chybi.Add($"seznam {jmeno} je moc hluboko vnořený"); return "null!"; }
            var pocet = Vstup("int", kde, "pocet" + Velke(jmeno));
            var polozky = Enumerable.Range(1, Polozek).Select(i => Sloz(prvek, jmeno + i, prvek.IsValueType || prvek.SpecialType != SpecialType.None ? jmeno + i : jmeno + i, hloubka + 1)).ToArray();
            _pomocne["Seznam"] = $$"""
                    // Seznam na vstupu: kolik položek platí, nejvýš {{Polozek}}.
                    private static T[] Seznam<T>(int pocet, params T[] polozky)
                    {
                        if (pocet < 0 || pocet > polozky.Length) throw new global::System.ArgumentException("Počet položek je mimo rozsah.");
                        return global::System.Linq.Enumerable.ToArray(global::System.Linq.Enumerable.Take(polozky, pocet));
                    }
                """;
            var volani = $"Seznam<{prvek.ToDisplayString(Cele)}>({pocet}, {string.Join(", ", polozky)})";
            return t.Name == "List" ? $"new {t.ToDisplayString(Cele)}({volani})" : volani;
        }

        if (t is INamedTypeSymbol o && (_tridy.Contains(o.OriginalDefinition, SymbolEqualityComparer.Default)))
        {
            if (hloubka > 4) { _chybi.Add($"objekt {jmeno} ({t.ToDisplayString()}) je moc hluboko vnořený"); return "null!"; }
            return Objekt(o, jmeno, hloubka + 1);
        }

        if (p is { HasExplicitDefaultValue: true }) return "default!";
        _chybi.Add($"vstup {jmeno} typu {t.ToDisplayString()}");
        return "null!";
    }

    private string Vycet(INamedTypeSymbol t, string kde, string jmeno)
    {
        var hodnoty = t.GetMembers().OfType<IFieldSymbol>().Where(f => f.HasConstantValue).ToList();
        var plne = t.ToDisplayString(Cele);
        if (t.GetAttributes().Any(a => a.AttributeClass?.Name == "FlagsAttribute"))
        {
            // příznaky: jedno ano/ne za každou samostatnou hodnotu
            var casti = hodnoty.Where(f => Convert.ToInt64(f.ConstantValue) is > 0 and var x && (x & (x - 1)) == 0).Select(f => $"({Vstup("bool", jmeno, f.Name)} ? {plne}.{f.Name} : 0)");
            return "(" + string.Join(" | ", casti) + ")";
        }

        var funkce = "Na" + t.Name;
        _pomocne[funkce] = $"    private static {plne} {funkce}(string kod) => kod switch\n    {{\n"
            + string.Concat(hodnoty.Select(f => $"        \"{f.Name}\" => {plne}.{f.Name},\n")) + $"        _ => throw new global::System.ArgumentException($\"Neznámá hodnota {{kod}}.\"),\n    }};";
        return $"{funkce}({Vstup("string", kde, jmeno)})";
    }

    private string Objekt(INamedTypeSymbol t, string jmeno, int hloubka)
    {
        if (t.TypeKind == TypeKind.Interface || t.IsAbstract)
        {
            var plni = _tridy.Where(x => x is { TypeKind: TypeKind.Class or TypeKind.Struct, IsAbstract: false } && (x.AllInterfaces.Contains(t, SymbolEqualityComparer.Default) || Predkove(x).Contains(t, SymbolEqualityComparer.Default))).ToList();
            if (plni.Count == 1) return Objekt(plni[0], jmeno, hloubka);
            _chybi.Add($"{jmeno}: {t.ToDisplayString()} může být {(plni.Count == 0 ? "něco, co v projektu není" : string.Join(", ", plni.Select(x => x.Name)))}");
            return "null!";
        }

        var konstruktory = t.InstanceConstructors.Where(c => Viditelna(c) && !(c.Parameters.Length == 1 && SymbolEqualityComparer.Default.Equals(c.Parameters[0].Type, t))).OrderByDescending(c => c.Parameters.Length).ToList();
        if (konstruktory.Count == 0) { _chybi.Add($"{jmeno}: {t.ToDisplayString()} nemá veřejný konstruktor"); return "null!"; }
        var k = konstruktory[0];
        var arg = k.Parameters.Select(p => Sloz(p.Type, jmeno, p.Name, hloubka, p)).ToList();
        var zname = k.Parameters.Select(p => p.Name.ToLowerInvariant()).ToHashSet();
        var vlastnosti = Predkove(t).Prepend(t).SelectMany(x => x.GetMembers()).OfType<IPropertySymbol>()
            .Where(p => p is { IsStatic: false, IsIndexer: false, SetMethod: { } s } && Viditelna(s) && Viditelna(p) && zname.Add(p.Name.ToLowerInvariant()))
            .Select(p => $"{p.Name} = {Sloz(p.Type, jmeno, p.Name, hloubka)}").ToList();
        return $"new {t.ToDisplayString(Cele)}({string.Join(", ", arg)})" + (vlastnosti.Count > 0 ? $" {{ {string.Join(", ", vlastnosti)} }}" : "");
    }

    private static IEnumerable<INamedTypeSymbol> Predkove(INamedTypeSymbol t)
    {
        for (var x = t.BaseType; x is { SpecialType: SpecialType.None }; x = x.BaseType) yield return x;
    }

    // -- výsledky -------------------------------------------------------------------------------

    private static bool Cislo(ITypeSymbol t) => t.SpecialType is SpecialType.System_Int16 or SpecialType.System_Int32 or SpecialType.System_Int64 or SpecialType.System_Decimal or SpecialType.System_Double or SpecialType.System_Byte;

    /// <summary>Pro každé číslo ve výsledku: jméno metody adaptéru, její typ a výraz.</summary>
    private void Vysledky(ITypeSymbol t, string vyraz, string jmeno, int hloubka, List<(string Jmeno, string Typ, string Vyraz)> ven)
    {
        if (Cislo(t)) { ven.Add((jmeno, t.ToDisplayString(Cele), vyraz)); return; }
        if (t.SpecialType == SpecialType.System_Boolean) { ven.Add((jmeno, "int", $"{vyraz} ? 1 : 0")); return; }
        if (t is INamedTypeSymbol { OriginalDefinition.SpecialType: SpecialType.System_Nullable_T } n && Cislo(n.TypeArguments[0]))
        {
            ven.Add((jmeno, n.TypeArguments[0].ToDisplayString(Cele), $"{vyraz} ?? 0"));
            ven.Add(("Ma" + jmeno, "int", $"{vyraz} is null ? 0 : 1"));
            return;
        }

        if (Prvek(t) is { } prvek && t.SpecialType != SpecialType.System_String)
        {
            if (Cislo(prvek)) { ven.Add((jmeno, prvek.ToDisplayString(Cele) + "[]", $"global::System.Linq.Enumerable.ToArray({vyraz})")); return; }
            if (prvek is INamedTypeSymbol z && hloubka < 2)
                foreach (var p in Citelne(z).Where(p => Cislo(p.Type)))
                    ven.Add((jmeno + p.Name, p.Type.ToDisplayString(Cele) + "[]", $"global::System.Linq.Enumerable.ToArray(global::System.Linq.Enumerable.Select({vyraz}, x => x.{p.Name}))"));
            return;
        }

        if (t is INamedTypeSymbol o && (o.IsTupleType || _tridy.Contains(o.OriginalDefinition, SymbolEqualityComparer.Default)) && t.TypeKind != TypeKind.Enum && hloubka < 3)
        {
            if (o.IsTupleType) foreach (var f in o.TupleElements) Vysledky(f.Type, $"{vyraz}.{f.Name}", Velke(f.Name), hloubka + 1, ven);
            else foreach (var p in Citelne(o)) Vysledky(p.Type, $"{vyraz}.{p.Name}", hloubka == 0 ? p.Name : jmeno + p.Name, hloubka + 1, ven);
            return;
        }

        _vynechano.Add($"{jmeno} ({t.ToDisplayString()})");
    }

    private static IEnumerable<IPropertySymbol> Citelne(INamedTypeSymbol t) =>
        Predkove(t).Prepend(t).SelectMany(x => x.GetMembers()).OfType<IPropertySymbol>().Where(p => p is { IsStatic: false, IsIndexer: false, GetMethod: not null } && Viditelna(p) && p.Name != "EqualityContract");

    private (string Kod, List<string> Vypocty) Kod(IMethodSymbol m, string prostor)
    {
        if (m.IsGenericMethod || m.Parameters.Any(p => p.RefKind is RefKind.Out or RefKind.Ref)) _chybi.Add("generická metoda nebo parametr out/ref");
        var trida = m.ContainingType;
        string cil, sluzba = "";
        if (m.IsStatic) cil = trida.ToDisplayString(Cele);
        else
        {
            // třída s výpočtem se vytvoří jednou; co chce v konstruktoru, nesmí záviset na vstupech
            var pred = _vstupy.Count;
            var k = trida.InstanceConstructors.Where(Viditelna).OrderBy(c => c.Parameters.Length).FirstOrDefault(c => c.Parameters.Length == 0) ?? trida.InstanceConstructors.Where(Viditelna).MaxBy(c => c.Parameters.Length);
            var casti = new List<string>();
            foreach (var p in k?.Parameters ?? [])
            {
                var chybelo = _chybi.Count;
                var x = Sloz(p.Type, "Sluzba", p.Name, 1, p);
                if (_vstupy.Count > pred || _chybi.Count > chybelo)
                {
                    _chybi.RemoveRange(chybelo, _chybi.Count - chybelo);
                    _chybi.Add($"konstruktor třídy {trida.Name} chce {p.Name} ({p.Type.ToDisplayString()})");
                    x = "null!";
                }

                _vstupy.Clear();
                casti.Add(x);
            }

            if (k is null) _chybi.Add($"třída {trida.ToDisplayString()} nemá veřejný konstruktor");
            sluzba = $"    private static readonly {trida.ToDisplayString(Cele)} Sluzba = new({string.Join(", ", casti)});\n\n";
            _jmenaVstupu.Clear();
            _pomocne.Clear();
            cil = "Sluzba";
        }

        var arg = string.Join(", ", m.Parameters.Select(p => Sloz(p.Type, m.Name, p.Name, 0, p)));
        var typVysledku = m.ReturnType;
        var volani = $"{cil}.{m.Name}({arg})";
        if (typVysledku is INamedTypeSymbol { Name: "Task" or "ValueTask", TypeArguments.Length: 1 } u) (typVysledku, volani) = (u.TypeArguments[0], volani + ".GetAwaiter().GetResult()");
        var vysledky = new List<(string Jmeno, string Typ, string Vyraz)>();
        Vysledky(typVysledku, "Spocti({0})", m.Name, 0, vysledky);
        if (vysledky.Count == 0) _chybi.Add($"výsledek typu {typVysledku.ToDisplayString()} neobsahuje žádné číslo");
        var (hlavicka, jmena) = (string.Join(", ", _vstupy.Select(v => $"{v.Typ} {v.Jmeno}")), string.Join(", ", _vstupy.Select(v => v.Jmeno)));
        var s = new StringBuilder();
        s.Append($"// Napsal stroj podle hlavičky metody {trida.ToDisplayString()}.{m.Name} (python pv.py adapter). Klidně uprav.\n#nullable enable\nnamespace {prostor};\n\npublic static class Adapter\n{{\n{sluzba}");
        var pouzite = new HashSet<string> { "Spocti", "Seznam", "Adapter" };
        var ven = new List<string>();
        foreach (var (jmeno, typ, vyraz) in vysledky)
        {
            var j = jmeno;
            for (var i = 2; !pouzite.Add(j); i++) j = jmeno + i;
            ven.Add(j);
            s.Append($"    public static {typ} {j}({hlavicka})\n        => {vyraz.Replace("{0}", jmena)};\n\n");
        }

        s.Append($"    private static {typVysledku.ToDisplayString(Cele)} Spocti({hlavicka})\n        => {volani};\n");
        foreach (var p in _pomocne.Values) s.Append('\n').Append(p).Append('\n');
        return (s.Append("}\n").ToString(), ven);
    }
}
