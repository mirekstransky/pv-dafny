using System.Globalization;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Operations;

/// <summary>Zapíše významový strom zdrojáků. Co neumí pojmenovat, označí „Nezname“; nikdy to tiše nevynechá.</summary>
internal static class Strom
{
    /// <summary>
    /// Zadání (JSON): „koren“ = složka, od které se píšou cesty; „projekty“ = argumenty překladače tak, jak je
    /// sestavil MSBuild (závislosti napřed); „nahrady“ = soubory, místo kterých se má číst jiný (přepis od AI).
    /// </summary>
    public static int Zapis(string zadani, string vystup)
    {
        var d = JsonNode.Parse(File.ReadAllText(zadani))!;
        var koren = (string)d["koren"]!;
        var nahrady = d["nahrady"]!.AsObject().ToDictionary(n => Path.GetFullPath(n.Key), n => (string)n.Value!);
        var preklady = new Dictionary<string, CSharpCompilation>(StringComparer.OrdinalIgnoreCase);
        var chyby = new JsonArray();
        var pridane = new JsonArray();
        var konstanty = new JsonArray();
        foreach (var projekt in d["projekty"]!.AsArray())
        {
            var slozka = (string)projekt!["slozka"]!;
            var arg = CSharpCommandLineParser.Default.Parse(projekt["argumenty"]!.AsArray().Select(a => (string)a!), slozka, null);
            var stromy = new List<SyntaxTree>();
            foreach (var f in arg.SourceFiles)
            {
                var puvodni = CSharpSyntaxTree.ParseText(File.ReadAllText(f.Path), arg.ParseOptions, f.Path);
                foreach (var t in puvodni.GetRoot().DescendantTokens().Where(t => t.IsKind(SyntaxKind.NumericLiteralToken) || t.IsKind(SyntaxKind.StringLiteralToken) || t.IsKind(SyntaxKind.CharacterLiteralToken)))
                    konstanty.Add(new JsonObject { ["soubor"] = Cesta(koren, f.Path), ["cislo"] = t.IsKind(SyntaxKind.NumericLiteralToken), ["hlaska"] = t.Parent!.Ancestors().Any(a => a is ThrowStatementSyntax or ThrowExpressionSyntax),
                        ["hodnota"] = t.Value is IConvertible and not (string or char) && decimal.TryParse(Convert.ToString(t.Value, CultureInfo.InvariantCulture), NumberStyles.Float, CultureInfo.InvariantCulture, out var h)
                            ? h.ToString("0.############################", CultureInfo.InvariantCulture) : t.ValueText });
                if (!nahrady.TryGetValue(Path.GetFullPath(f.Path), out var prepis)) { stromy.Add(puvodni); continue; }
                var novy = CSharpSyntaxTree.ParseText(File.ReadAllText(prepis), arg.ParseOptions, f.Path);
                stromy.Add(novy);
                var zname = Hodnoty(puvodni).Select(h => h.Text).ToHashSet();
                foreach (var (text, radek) in Hodnoty(novy).Where(h => h.Text is not ("0" or "1" or "") && !zname.Contains(h.Text)))
                    pridane.Add(new JsonObject { ["soubor"] = Cesta(koren, f.Path), ["radek"] = radek, ["hodnota"] = text });
            }

            // odkaz na projekt, který už máme ze zdrojáků, se nahradí jeho překladem
            var odkazy = arg.MetadataReferences.Select(o => preklady.TryGetValue(Path.GetFileNameWithoutExtension(o.Reference), out var p)
                ? p.ToMetadataReference(o.Properties.Aliases, o.Properties.EmbedInteropTypes)
                : (MetadataReference)MetadataReference.CreateFromFile(Path.GetFullPath(o.Reference, slozka), o.Properties));
            var preklad = CSharpCompilation.Create(arg.CompilationName ?? Path.GetFileName(slozka), stromy, odkazy, arg.CompilationOptions);
            preklady[preklad.AssemblyName!] = preklad;
            foreach (var c in preklad.GetDiagnostics().Where(c => c.Severity == DiagnosticSeverity.Error).Take(200))
                chyby.Add(new JsonObject
                {
                    ["soubor"] = c.Location.SourceTree is { } t ? Cesta(koren, t.FilePath) : null,
                    ["radek"] = c.Location.GetLineSpan().StartLinePosition.Line + 1, ["zprava"] = c.GetMessage(CultureInfo.InvariantCulture),
                });
        }

        var zapisovac = new Zapisovac(preklady.Values, koren);
        var typy = new JsonObject();
        foreach (var (strom, preklad) in preklady.Values.SelectMany(p => p.SyntaxTrees.Select(s => (s, p))))
        {
            var model = preklad.GetSemanticModel(strom);
            foreach (var uzel in strom.GetRoot().DescendantNodes().OfType<BaseTypeDeclarationSyntax>())
            {
                if (model.GetDeclaredSymbol(uzel) is INamedTypeSymbol t) typy[t.ToDisplayString()] = zapisovac.Typ(t);
            }
        }

        var vysledek = new JsonObject
        {
            ["typy"] = typy,
            ["metody"] = zapisovac.Metody,
            ["chyby"] = chyby,
            ["pridane"] = pridane,
            ["konstanty"] = konstanty,
        };
        File.WriteAllText(vystup, vysledek.ToJsonString(new JsonSerializerOptions
        {
            Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping, MaxDepth = 4000,
        }));
        return 0;
    }

    public static string Cesta(string koren, string soubor) => Path.GetRelativePath(koren, soubor).Replace('\\', '/');

    // Čísla a texty zapsané v kódu; komentáře ani jména se nepočítají.
    private static IEnumerable<(string Text, int Radek)> Hodnoty(SyntaxTree strom) =>
        from t in strom.GetRoot().DescendantTokens()
        where t.IsKind(SyntaxKind.NumericLiteralToken) || t.IsKind(SyntaxKind.StringLiteralToken) || t.IsKind(SyntaxKind.CharacterLiteralToken)
              || t.IsKind(SyntaxKind.InterpolatedStringTextToken) || t.IsKind(SyntaxKind.SingleLineRawStringLiteralToken) || t.IsKind(SyntaxKind.MultiLineRawStringLiteralToken)
        select (t.Value is IConvertible and not (string or char) && decimal.TryParse(Convert.ToString(t.Value, CultureInfo.InvariantCulture), NumberStyles.Float, CultureInfo.InvariantCulture, out var d)
            ? d.ToString("0.############################", CultureInfo.InvariantCulture) : t.ValueText, t.GetLocation().GetLineSpan().StartLinePosition.Line + 1);
}

internal sealed class Zapisovac(IEnumerable<CSharpCompilation> preklady, string koren)
{
    private readonly Dictionary<SyntaxTree, CSharpCompilation> _ceho = preklady.SelectMany(p => p.SyntaxTrees.Select(s => (s, p))).ToDictionary(x => x.s, x => x.p);

    private SemanticModel Model(SyntaxTree strom) => _ceho[strom].GetSemanticModel(strom);

    public JsonObject Metody { get; } = new();

    public JsonObject Typ(INamedTypeSymbol t)
    {
        var pole = new JsonObject();
        foreach (var clen in t.GetMembers())
        {
            switch (clen)
            {
                case IFieldSymbol f when !f.IsImplicitlyDeclared || f.AssociatedSymbol is null:
                    if (f.AssociatedSymbol is not null) break;
                    pole[f.Name] = Clen(f.Type, f.IsStatic, f.IsConst || f.IsReadOnly, false, Pocatek(f), f.HasConstantValue ? Konst(f.ConstantValue, f.Type) : null);
                    break;
                case IPropertySymbol p when !p.IsIndexer:
                    var automaticka = t.GetMembers().OfType<IFieldSymbol>().Any(f => SymbolEqualityComparer.Default.Equals(f.AssociatedSymbol, p));
                    pole[p.Name] = Clen(p.Type, p.IsStatic, p.SetMethod is null || p.SetMethod.IsInitOnly, true, Pocatek(p), null);
                    if (!automaticka && p.GetMethod is { } g)
                    {
                        pole[p.Name]!["getter"] = Klic(g);
                        Metoda(g);
                    }
                    break;
                case IMethodSymbol m when m.MethodKind is MethodKind.Ordinary or MethodKind.Constructor or MethodKind.StaticConstructor:
                    Metoda(m);
                    break;
            }
        }

        // class Sluzba(Sazebnik sazebnik): parametr v hlavičce třídy si překladač ukládá do pole <sazebnik>P
        var prim = t.InstanceConstructors.FirstOrDefault(JePrimarni);
        if (prim is not null)
            foreach (var p in prim.Parameters)
                if (!pole.ContainsKey(p.Name)) pole[Zachyceny(p)] = Clen(p.Type, false, true, false, null, null);
        // která metoda se zavolá přes rozhraní nebo přes předka
        var plni = new JsonObject();
        if (t.TypeKind is TypeKind.Class or TypeKind.Struct && !t.IsAbstract)
        {
            foreach (var m in t.AllInterfaces.SelectMany(i => i.GetMembers()).OfType<IMethodSymbol>())
                if (t.FindImplementationForInterfaceMember(m) is IMethodSymbol splneni) plni[Klic(m)] = Klic(splneni);
            for (var predek = t; predek is not null; predek = predek.BaseType)
                foreach (var m in predek.GetMembers().OfType<IMethodSymbol>().Where(m => m.IsOverride))
                    for (var p = m.OverriddenMethod; p is not null; p = p.OverriddenMethod)
                        if (!plni.ContainsKey(Klic(p))) plni[Klic(p)] = Klic(m);
        }

        return new JsonObject
        {
            ["rozhrani"] = new JsonArray(t.AllInterfaces.Select(i => (JsonNode)i.ToDisplayString()).ToArray()),
            ["plni"] = plni, ["predek"] = t.BaseType is { SpecialType: SpecialType.None } b0 ? b0.ToDisplayString() : null,
            ["druh"] = t.TypeKind.ToString(), ["pole"] = pole, ["jeZaznam"] = t.IsRecord,
            ["hlavicka"] = prim is null ? null : new JsonArray(prim.Parameters.Select(p => (JsonNode)p.Name).ToArray()),
        };
    }

    private static bool JePrimarni(IMethodSymbol m) =>
        m.MethodKind == MethodKind.Constructor && m.DeclaringSyntaxReferences.Any(r => r.GetSyntax() is TypeDeclarationSyntax);

    private static string Zachyceny(IParameterSymbol p) => $"<{p.Name}>P";

    private JsonObject Clen(ITypeSymbol typ, bool staticky, bool jenCteni, bool vlastnost, JsonNode? pocatek, JsonNode? konst) => new()
    {
        ["t"] = typ.ToDisplayString(), ["static"] = staticky, ["jenCteni"] = jenCteni, ["vlastnost"] = vlastnost,
        ["pocatek"] = pocatek, ["konst"] = konst,
    };

    private JsonNode? Pocatek(ISymbol s)
    {
        foreach (var odkaz in s.DeclaringSyntaxReferences)
        {
            var hodnota = odkaz.GetSyntax() switch
            {
                VariableDeclaratorSyntax v => v.Initializer,
                PropertyDeclarationSyntax p => p.Initializer,
                _ => null,
            };
            if (hodnota is null) continue;
            var op = Model(odkaz.SyntaxTree).GetOperation(hodnota);
            return op is ISymbolInitializerOperation i ? D(i.Value) : D(op);
        }

        return null;
    }

    public static string Klic(IMethodSymbol m) => m.MethodKind == MethodKind.LocalFunction
        ? "lokalni:" + m.Name + "@" + m.Locations[0].SourceSpan.Start
        : (m.OriginalDefinition.GetDocumentationCommentId() ?? m.ToDisplayString());

    public void Metoda(IMethodSymbol m)
    {
        var klic = Klic(m);
        if (Metody.ContainsKey(klic) || JePrimarni(m)) return;
        var odkaz = m.DeclaringSyntaxReferences.FirstOrDefault();
        if (odkaz is null) return;
        var uzel = odkaz.GetSyntax();
        var zaznam = new JsonObject();
        Metody[klic] = zaznam;
        var model = Model(uzel.SyntaxTree);
        zaznam["jmeno"] = m.Name;
        zaznam["typ"] = m.ContainingType?.ToDisplayString();
        zaznam["static"] = m.IsStatic;
        zaznam["vraci"] = m.ReturnType.ToDisplayString();
        zaznam["param"] = new JsonArray(m.Parameters.Select(p => (JsonNode)new JsonObject
        {
            ["n"] = p.Name, ["t"] = p.Type.ToDisplayString(), ["ref"] = p.RefKind.ToString(),
            ["vychozi"] = p.HasExplicitDefaultValue ? Konst(p.ExplicitDefaultValue, p.Type) : null,
        }).ToArray());
        zaznam["soubor"] = Strom.Cesta(koren, uzel.SyntaxTree.FilePath);
        zaznam["radek"] = uzel.GetLocation().GetLineSpan().StartLinePosition.Line + 1;
        zaznam["zdroj"] = uzel.ToString();
        var op = model.GetOperation(uzel);
        zaznam["telo"] = op switch
        {
            IMethodBodyOperation b => D((IOperation?)b.BlockBody ?? b.ExpressionBody),
            IConstructorBodyOperation c => D((IOperation?)c.BlockBody ?? c.ExpressionBody),
            ILocalFunctionOperation l => D(l.Body),
            null when uzel is ArrowExpressionClauseSyntax a => D(model.GetOperation(a)),
            _ => D(op),
        };
        if (op is IConstructorBodyOperation { Initializer: { } zakl }) zaznam["zaklad"] = D(zakl);
    }

    private static JsonNode Konst(object? h, ITypeSymbol? typ)
    {
        var o = new JsonObject { ["k"] = "Konst", ["t"] = typ?.ToDisplayString() ?? "?" };
        o["v"] = h switch
        {
            null => null,
            bool b => b,
            string s => s,
            char c => c.ToString(),
            double d => d.ToString("R", CultureInfo.InvariantCulture),
            float f => f.ToString("R", CultureInfo.InvariantCulture),
            IFormattable x => x.ToString(null, CultureInfo.InvariantCulture),
            _ => h.ToString(),
        };
        if (typ is INamedTypeSymbol { TypeKind: TypeKind.Enum } e)
        {
            o["vycet"] = e.GetMembers().OfType<IFieldSymbol>().FirstOrDefault(f => f.HasConstantValue && Equals(f.ConstantValue, h))?.Name;
        }

        return o;
    }

    private JsonArray Pole(IEnumerable<IOperation?> ops) => new(ops.Select(D).ToArray());

    private JsonNode? D(IOperation? op)
    {
        if (op is null) return null;
        var o = Uzel(op);
        if (o is JsonObject j)
        {
            j["r"] = op.Syntax.GetLocation().GetLineSpan().StartLinePosition.Line + 1;
            if (!j.ContainsKey("t") && op.Type is not null) j["t"] = op.Type.ToDisplayString();
            if (op is IConditionalOperation or ILoopOperation) j["poz"] = op.Syntax.SpanStart;      // podle místa se pozná táž větev v měření pokrytí
        }

        return o;
    }

    private JsonNode Uzel(IOperation op)
    {
        // 11m / 24m překladač spočítá předem na 28 míst; pro přesný výpočet se dělení nechá, jak je napsané
        var deleni = op is IBinaryOperation { OperatorKind: BinaryOperatorKind.Divide, Type.SpecialType: SpecialType.System_Decimal or SpecialType.System_Double };
        if (op.ConstantValue.HasValue && op is not IVariableDeclaratorOperation && !deleni) return Konst(op.ConstantValue.Value, op.Type);
        switch (op)
        {
            case IBlockOperation b:
                return new JsonObject { ["k"] = "Blok", ["p"] = Pole(b.Operations) };
            case IVariableDeclarationGroupOperation g:
                return new JsonObject { ["k"] = "Blok", ["bezRozsahu"] = true, ["p"] = Pole(g.Declarations) };
            case IVariableDeclarationOperation d:
                return new JsonObject { ["k"] = "Blok", ["bezRozsahu"] = true, ["p"] = Pole(d.Declarators) };
            case IVariableDeclaratorOperation { Symbol.RefKind: not RefKind.None } d: return Nezname(d);      // jiné jméno téže proměnné
            case IVariableDeclaratorOperation d:
                return new JsonObject
                {
                    ["k"] = "Prom", ["n"] = Lok(d.Symbol), ["t"] = d.Symbol.Type.ToDisplayString(),
                    ["h"] = D(d.GetVariableInitializer()?.Value),
                };
            case IExpressionStatementOperation e: return new JsonObject { ["k"] = "Vyraz", ["a"] = D(e.Operation) };
            case IReturnOperation { Kind: OperationKind.YieldReturn } r: return new JsonObject { ["k"] = "Vynes", ["a"] = D(r.ReturnedValue) };
            case IReturnOperation r: return new JsonObject { ["k"] = "Vrat", ["a"] = D(r.ReturnedValue) };
            case IThrowOperation t: return new JsonObject { ["k"] = "Vyhod", ["a"] = D(t.Exception) };
            case ILockOperation l: return D(l.Body)!;
            // výjimka, kterou catch jen zabalí do jiné, je pořád odmítnutí
            case ITryOperation { Finally: null } t when t.Catches.All(c => c.Handler.Operations.LastOrDefault() is IThrowOperation): return D(t.Body)!;
            case ITryOperation { Catches.Length: 0, Finally: null } t: return D(t.Body)!;
            case IEmptyOperation: return new JsonObject { ["k"] = "Nic" };
            case IConditionalOperation c:
                return new JsonObject
                {
                    ["k"] = "Kdyz", ["vyraz"] = c.Type is not null && c.WhenFalse is not null && c.Syntax is ConditionalExpressionSyntax,
                    ["c"] = D(c.Condition), ["a"] = D(c.WhenTrue), ["b"] = D(c.WhenFalse),
                };
            case IForLoopOperation f:
                return new JsonObject { ["k"] = "Pro", ["pred"] = Pole(f.Before), ["c"] = D(f.Condition), ["krok"] = Pole(f.AtLoopBottom), ["telo"] = D(f.Body) };
            case IWhileLoopOperation w:
                return new JsonObject { ["k"] = "Dokud", ["c"] = D(w.Condition), ["napred"] = w.ConditionIsTop, ["opacne"] = w.ConditionIsUntil, ["telo"] = D(w.Body) };
            case IForEachLoopOperation e when e.LoopControlVariable is IVariableDeclaratorOperation v:
                return new JsonObject { ["k"] = "ProKazdy", ["n"] = Lok(v.Symbol), ["a"] = D(e.Collection), ["telo"] = D(e.Body) };
            case IForEachLoopOperation { LoopControlVariable: IDeclarationExpressionOperation { Expression: ITupleOperation cil } } e:      // foreach (var (a, b) in …)
            {
                var jm = "polozka@" + e.Syntax.SpanStart;
                var prvek = ((CommonForEachStatementSyntax)e.Syntax, e.SemanticModel!).Item2.GetForEachStatementInfo((CommonForEachStatementSyntax)e.Syntax).ElementType;
                var rozloz = Rozloz(cil, new JsonObject { ["k"] = "Lok", ["n"] = jm, ["dekl"] = false, ["t"] = prvek?.ToDisplayString() }, prvek);
                rozloz["r"] = e.Syntax.GetLocation().GetLineSpan().StartLinePosition.Line + 1;
                return new JsonObject
                {
                    ["k"] = "ProKazdy", ["n"] = jm, ["a"] = D(e.Collection),
                    ["telo"] = new JsonObject { ["k"] = "Blok", ["p"] = new JsonArray(new JsonObject { ["k"] = "Vyraz", ["a"] = rozloz }, D(e.Body)) },
                };
            }
            case IBranchOperation b when b.BranchKind is BranchKind.Break or BranchKind.Continue:
                return new JsonObject { ["k"] = b.BranchKind == BranchKind.Break ? "Prerus" : "Pokracuj" };
            case ISwitchOperation s:
                return new JsonObject
                {
                    ["k"] = "Prepinac", ["a"] = D(s.Value),
                    ["vetve"] = new JsonArray(s.Cases.Select(c => (JsonNode)new JsonObject
                    {
                        ["vzory"] = new JsonArray(c.Clauses.Select(Klauzule).ToArray()), ["telo"] = Pole(c.Body), ["poz"] = c.Syntax.SpanStart,
                    }).ToArray()),
                };
            case ISwitchExpressionOperation s:
                return new JsonObject
                {
                    ["k"] = "PrepinacVyraz", ["a"] = D(s.Value),
                    ["vetve"] = new JsonArray(s.Arms.Select(a => (JsonNode)new JsonObject
                    {
                        ["vzor"] = Vzor(a.Pattern), ["kdyz"] = D(a.Guard), ["h"] = D(a.Value), ["poz"] = a.Syntax.SpanStart,
                    }).ToArray()),
                };
            case IIsTypeOperation i: return new JsonObject { ["k"] = "Je", ["a"] = D(i.ValueOperand), ["vzor"] = new JsonObject { ["k"] = "TypVzor", ["typ"] = i.TypeOperand.ToDisplayString() } };
            case ITranslatedQueryOperation q: return D(q.Operation)!;
            case IIsPatternOperation p: return new JsonObject { ["k"] = "Je", ["a"] = D(p.Value), ["vzor"] = Vzor(p.Pattern) };
            case ISimpleAssignmentOperation a: return new JsonObject { ["k"] = "Prirad", ["cil"] = D(a.Target), ["a"] = D(a.Value) };
            case ICompoundAssignmentOperation a when Vlastni(a.OperatorMethod) || Vlastni(a.InConversion.MethodSymbol) || Vlastni(a.OutConversion.MethodSymbol):
                return Vlastni(a.OperatorMethod) && a.InConversion.IsIdentity && a.OutConversion.IsIdentity
                    ? new JsonObject { ["k"] = "Prirad", ["cil"] = D(a.Target), ["a"] = Operator(a.OperatorMethod!, a, a.Target, a.Value) }
                    : Nezname(op);
            case ICompoundAssignmentOperation a:
                return new JsonObject
                {
                    ["k"] = "PriradOp", ["hlidat"] = a.IsChecked, ["op"] = a.OperatorKind.ToString(), ["cil"] = D(a.Target), ["a"] = D(a.Value),
                    ["tl"] = a.InConversion.IsUserDefined ? "?" : a.OperatorMethod is null ? Spolecny(a) : a.OperatorMethod.ReturnType.ToDisplayString(),
                };
            case ICoalesceAssignmentOperation a: return new JsonObject { ["k"] = "PriradKdyzNic", ["cil"] = D(a.Target), ["a"] = D(a.Value) };
            case IIncrementOrDecrementOperation i:
                return new JsonObject { ["k"] = "Krok", ["o"] = i.Kind == OperationKind.Increment ? 1 : -1, ["za"] = i.IsPostfix, ["cil"] = D(i.Target) };
            case IBinaryOperation b when Vlastni(b.OperatorMethod) && !SNull(b): return Operator(b.OperatorMethod!, b, b.LeftOperand, b.RightOperand);
            case IUnaryOperation u when Vlastni(u.OperatorMethod): return Operator(u.OperatorMethod!, u, u.Operand);
            case IConversionOperation c when Vlastni(c.OperatorMethod): return Operator(c.OperatorMethod!, c, c.Operand);
            case IBinaryOperation b:
                return new JsonObject { ["k"] = "Bin", ["hlidat"] = b.IsChecked, ["op"] = b.OperatorKind.ToString(), ["a"] = D(b.LeftOperand), ["b"] = D(b.RightOperand), ["tl"] = b.LeftOperand.Type?.ToDisplayString() };
            case IUnaryOperation u: return new JsonObject { ["k"] = "Un", ["op"] = u.OperatorKind.ToString(), ["a"] = D(u.Operand) };
            case IConversionOperation c: return new JsonObject { ["k"] = "Prevod", ["hlidat"] = c.IsChecked, ["a"] = D(c.Operand), ["z"] = c.Operand.Type?.ToDisplayString() };
            case IParenthesizedOperation p: return D(p.Operand)!;
            case ILocalReferenceOperation l: return new JsonObject { ["k"] = "Lok", ["n"] = Lok(l.Local), ["dekl"] = l.IsDeclaration };
            case IParameterReferenceOperation { Parameter.ContainingSymbol: IMethodSymbol c } p when JePrimarni(c):
                return new JsonObject
                {
                    ["k"] = "Clen", ["o"] = new JsonObject { ["k"] = "Tento" }, ["n"] = Zachyceny(p.Parameter),
                    ["typ"] = c.ContainingType.ToDisplayString(),
                };
            case IParameterReferenceOperation p: return new JsonObject { ["k"] = "Par", ["n"] = p.Parameter.Name };
            case IInstanceReferenceOperation i: return new JsonObject { ["k"] = i.ReferenceKind == InstanceReferenceKind.ImplicitReceiver ? "Novy" : "Tento" };
            case IFieldReferenceOperation f:
                return new JsonObject { ["k"] = "Clen", ["o"] = D(f.Instance), ["n"] = f.Field.CorrespondingTupleField?.Name ?? f.Field.Name, ["typ"] = f.Field.ContainingType.IsTupleType ? "ntice" : f.Field.ContainingType.ToDisplayString() };
            case IPropertyReferenceOperation p:
                return new JsonObject
                {
                    ["k"] = p.Arguments.Length > 0 ? "Index" : "Clen", ["o"] = D(p.Instance), ["n"] = p.Property.Name,
                    ["typ"] = p.Property.ContainingType.ToDisplayString(), ["i"] = p.Arguments.Length > 0 ? D(p.Arguments[0].Value) : null,
                    ["zaklad"] = p.Instance?.Syntax is BaseExpressionSyntax,
                };
            case IImplicitIndexerReferenceOperation x when x.Argument.Type?.ToDisplayString() == "System.Index":
                return new JsonObject { ["k"] = "Prvek", ["o"] = D(x.Instance), ["i"] = D(x.Argument) };
            case IImplicitIndexerReferenceOperation x when Rozmezi(x.Argument) is { } m:
                return new JsonObject { ["k"] = "Rozmezi", ["o"] = D(x.Instance), ["od"] = D(m.LeftOperand), ["do"] = D(m.RightOperand) };
            case IArrayElementReferenceOperation a when a.Indices.Length == 1 && Rozmezi(a.Indices[0]) is { } m:
                return new JsonObject { ["k"] = "Rozmezi", ["o"] = D(a.ArrayReference), ["od"] = D(m.LeftOperand), ["do"] = D(m.RightOperand) };
            case IArrayElementReferenceOperation a:
                return a.Indices.Length == 1
                    ? new JsonObject { ["k"] = "Prvek", ["o"] = D(a.ArrayReference), ["i"] = D(a.Indices[0]) }
                    : new JsonObject { ["k"] = "Prvek", ["o"] = D(a.ArrayReference), ["i"] = D(a.Indices[0]), ["dalsi"] = Pole(a.Indices.Skip(1)) };
            case IInvocationOperation { TargetMethod: { Name: "Parse" or "TryParse", ContainingType.SpecialType: SpecialType.System_Enum, TypeArguments: [INamedTypeSymbol { TypeKind: TypeKind.Enum } vycet] } } v
                when v.Arguments[0].Parameter?.Type.SpecialType == SpecialType.System_String:
                return new JsonObject
                {
                    ["k"] = "TextNaVycet", ["a"] = D(v.Arguments[0].Value), ["zkus"] = v.TargetMethod.Name == "TryParse", ["typ"] = vycet.ToDisplayString(),
                    ["cil"] = D(v.Arguments.FirstOrDefault(a => a.Parameter?.RefKind == RefKind.Out)?.Value),
                    ["bezVelikosti"] = D(v.Arguments.FirstOrDefault(a => a.Parameter?.Name == "ignoreCase")?.Value),
                    ["hodnoty"] = new JsonArray(vycet.GetMembers().OfType<IFieldSymbol>().Where(f => f.HasConstantValue).Select(f => (JsonNode)new JsonObject { ["n"] = f.Name, ["h"] = Convert.ToInt64(f.ConstantValue) }).ToArray()),
                };
            case IInvocationOperation { TargetMethod: { Name: "IsDefined", ContainingType.SpecialType: SpecialType.System_Enum } } v
                when (v.TargetMethod.TypeArguments.FirstOrDefault() ?? (v.Arguments[0].Value as ITypeOfOperation)?.TypeOperand) is INamedTypeSymbol { TypeKind: TypeKind.Enum } vycet:
                return new JsonObject
                {
                    ["k"] = "VeVyctu", ["a"] = D(v.Arguments[^1].Value),
                    ["hodnoty"] = new JsonArray(vycet.GetMembers().OfType<IFieldSymbol>().Where(f => f.HasConstantValue).Select(f => (JsonNode)Konst(f.ConstantValue, f.Type)).ToArray()),
                };
            case IInvocationOperation v:
                if (v.TargetMethod.DeclaringSyntaxReferences.Length > 0) Metoda(v.TargetMethod.OriginalDefinition);
                return new JsonObject
                {
                    ["k"] = "Volani", ["m"] = Klic(v.TargetMethod), ["vlastni"] = v.TargetMethod.DeclaringSyntaxReferences.Length > 0,
                    ["zaklad"] = v.Instance?.Syntax is BaseExpressionSyntax,      // base.Metoda(): předefinovaná se nehledá
                    ["n"] = v.TargetMethod.Name, ["typ"] = v.TargetMethod.ContainingType?.ToDisplayString(),
                    ["o"] = D(v.Instance),
                    ["arg"] = new JsonArray(v.Arguments.OrderBy(a => a.Parameter?.Ordinal ?? 0).Select(a => D(a.Value)).ToArray()),
                    ["ref"] = new JsonArray(v.Arguments.OrderBy(a => a.Parameter?.Ordinal ?? 0).Select(a => (JsonNode)(a.Parameter?.RefKind.ToString() ?? "None")).ToArray()),
                };
            case IObjectCreationOperation n:
                if (n.Constructor?.DeclaringSyntaxReferences.Length > 0) Metoda(n.Constructor);
                return new JsonObject
                {
                    ["k"] = "NovyObj", ["typ"] = n.Type?.ToDisplayString(), ["m"] = n.Constructor is null ? null : Klic(n.Constructor),
                    ["arg"] = new JsonArray(n.Arguments.OrderBy(a => a.Parameter?.Ordinal ?? 0).Select(a => D(a.Value)).ToArray()),
                    ["naplneni"] = n.Initializer is null ? null : Pole(n.Initializer.Initializers),
                };
            case IMemberInitializerOperation m:       // { Rizika = { a, b } }: naplnění seznamu, který už objekt má
                return new JsonObject { ["k"] = "NaplnClen", ["clen"] = D(m.InitializedMember), ["naplneni"] = Pole(m.Initializer.Initializers) };
            case IArrayCreationOperation a:
                return new JsonObject { ["k"] = "NovePole", ["n"] = Pole(a.DimensionSizes), ["prvky"] = a.Initializer is null ? null : Pole(a.Initializer.ElementValues) };
            case IArrayInitializerOperation a: return new JsonObject { ["k"] = "NovePole", ["n"] = null, ["prvky"] = Pole(a.ElementValues) };
            case ICoalesceOperation c: return new JsonObject { ["k"] = "KdyzNic", ["a"] = D(c.Value), ["b"] = D(c.WhenNull) };
            case IConditionalAccessOperation c: return new JsonObject { ["k"] = "KdyzNeni", ["a"] = D(c.Operation), ["b"] = D(c.WhenNotNull) };
            case IConditionalAccessInstanceOperation: return new JsonObject { ["k"] = "KdyzNeniCil" };
            case IDefaultValueOperation: return new JsonObject { ["k"] = "Vychozi" };
            case IDeclarationExpressionOperation d: return D(d.Expression)!;
            case IDiscardOperation: return new JsonObject { ["k"] = "Zahod" };
            case IInterpolatedStringOperation s when s.Parts.All(p => p is IInterpolatedStringTextOperation or IInterpolationOperation { Alignment: null, FormatString: null }):
                return new JsonObject
                {
                    ["k"] = "Spoj", ["zdroj"] = op.Syntax.ToString(),
                    ["p"] = new JsonArray(s.Parts.Select(p => p is IInterpolatedStringTextOperation t ? Konst(t.Text.ConstantValue.Value, t.Text.Type) : D(((IInterpolationOperation)p).Expression)).ToArray()),
                };
            case IInterpolatedStringOperation: return new JsonObject { ["k"] = "Text", ["zdroj"] = op.Syntax.ToString() };
            case IAnonymousFunctionOperation f:
                return new JsonObject { ["k"] = "Funkce", ["param"] = new JsonArray(f.Symbol.Parameters.Select(p => (JsonNode)p.Name).ToArray()), ["telo"] = D(f.Body) };
            case IDelegateCreationOperation d: return D(d.Target)!;
            case IMethodReferenceOperation m:
                if (m.Method.DeclaringSyntaxReferences.Length > 0) Metoda(m.Method.OriginalDefinition);
                return new JsonObject
                {
                    ["k"] = "OdkazMetoda", ["m"] = Klic(m.Method), ["o"] = D(m.Instance), ["n"] = m.Method.Name, ["typ"] = m.Method.ContainingType?.ToDisplayString(),
                    ["vlastni"] = m.Method.DeclaringSyntaxReferences.Length > 0, ["vraci"] = m.Method.ReturnType.ToDisplayString(),
                    ["typy"] = new JsonArray(m.Method.Parameters.Select(p => (JsonNode)p.Type.ToDisplayString()).ToArray()),
                };
            case ILocalFunctionOperation l:
                Metoda(l.Symbol);
                return new JsonObject { ["k"] = "Nic" };
            case ITupleOperation t: return new JsonObject { ["k"] = "Ntice", ["p"] = Pole(t.Elements) };
            case IDeconstructionAssignmentOperation d: return Rozloz(d.Target is IDeclarationExpressionOperation cile ? cile.Expression : d.Target, D(d.Value), d.Value.Type);
            case ITypeOfOperation or INameOfOperation: return new JsonObject { ["k"] = "Text", ["zdroj"] = op.Syntax.ToString() };
            case IWithOperation w: return new JsonObject { ["k"] = "SeZmenou", ["a"] = D(w.Operand), ["naplneni"] = Pole(w.Initializer.Initializers) };
            case IAwaitOperation w: return new JsonObject { ["k"] = "Pockej", ["a"] = D(w.Operation) };
            case { Syntax: CollectionExpressionSyntax c }: return Sbirka(op, c);
            default: return Nezname(op);
        }
    }

    // [a, b] a [.. řada, c]: pro překladač SDK 8 nemá vlastní druh, prvky jsou jeho potomci
    private JsonObject Sbirka(IOperation op, CollectionExpressionSyntax c)
    {
        var typ = op.Type ?? op.SemanticModel?.GetTypeInfo(c).ConvertedType;
        var prvky = op.ChildOperations.ToArray();
        if (typ is null || prvky.Length != c.Elements.Count) return Nezname(op);
        var ven = new JsonObject { ["k"] = "NovePole", ["n"] = null, ["t"] = typ.ToDisplayString() };
        if (c.Elements.All(e => e is ExpressionElementSyntax)) ven["prvky"] = Pole(prvky);
        else
        {
            ven["k"] = "Sbirka";
            ven["p"] = new JsonArray(prvky.Zip(c.Elements, (p, e) => (JsonNode)new JsonObject { ["rozbal"] = e is SpreadElementSyntax, ["a"] = D(p) }).ToArray());
        }
        return ven;
    }

    private static IRangeOperation? Rozmezi(IOperation op) => op is IConversionOperation c ? Rozmezi(c.Operand) : op as IRangeOperation;

    // var (a, b) = hodnota: u n-tice podle pořadí, u záznamu a dvojice ze slovníku podle jmen údajů
    private JsonObject Rozloz(IOperation cil, JsonNode? hodnota, ITypeSymbol? typ)
    {
        var ven = new JsonObject { ["k"] = "Rozloz", ["cil"] = D(cil), ["a"] = hodnota };
        if (typ is null or { IsTupleType: true }) return ven;
        var cleny = typ.OriginalDefinition.ToDisplayString() == "System.Collections.Generic.KeyValuePair<TKey, TValue>" ? ["Key", "Value"]
            : typ.IsRecord ? typ.GetMembers("Deconstruct").OfType<IMethodSymbol>().FirstOrDefault(m => m.IsImplicitlyDeclared)?.Parameters.Select(p => p.Name).ToArray() : null;
        if (cleny is null) return Nezname(cil);
        ven["cleny"] = new JsonArray(cleny.Select(c => (JsonNode)c).ToArray());
        ven["typ"] = typ.ToDisplayString();
        ven["typy"] = new JsonArray(cleny.Select(c => (JsonNode)(typ.GetMembers(c).OfType<IPropertySymbol>().FirstOrDefault()?.Type.ToDisplayString() ?? "?")).ToArray());
        return ven;
    }

    private static JsonObject Nezname(IOperation op)
    {
        var zdroj = op.Syntax.ToString();
        return new JsonObject { ["k"] = "Nezname", ["druh"] = op.Kind.ToString(), ["zdroj"] = zdroj.Length > 120 ? zdroj[..120] + "…" : zdroj };
    }

    // Operátor nebo převod napsaný v kódu (Penize + Penize) je obyčejné volání statické metody.
    private static bool Vlastni(IMethodSymbol? m) => m is not null && (m.DeclaringSyntaxReferences.Length > 0 || m.ContainingType.IsRecord && m.IsImplicitlyDeclared);

    // zaznam == null: rovnost, kterou pro záznamy píše překladač, je u null obyčejná otázka, jestli objekt chybí
    private static bool SNull(IBinaryOperation b) => b.OperatorMethod!.IsImplicitlyDeclared && (JeNull(b.LeftOperand) || JeNull(b.RightOperand));
    private static bool JeNull(IOperation o) => o.ConstantValue is { HasValue: true, Value: null } || o is IConversionOperation c && JeNull(c.Operand);

    private JsonObject Operator(IMethodSymbol m, IOperation op, params IOperation[] arg)
    {
        if (m.IsImplicitlyDeclared) return Nezname(op);      // rovnost záznamů, kterou píše překladač
        Metoda(m.OriginalDefinition);
        return new JsonObject
        {
            ["k"] = "Volani", ["m"] = Klic(m), ["vlastni"] = true, ["n"] = m.Name, ["typ"] = m.ContainingType.ToDisplayString(), ["o"] = null,
            ["arg"] = Pole(arg), ["ref"] = new JsonArray(arg.Select(_ => (JsonNode)"None").ToArray()), ["t"] = m.ReturnType.ToDisplayString(),
        };
    }

    // Typ, ve kterém se počítá „a op= b“ (int *= decimal se počítá v decimal a převádí zpět).
    private static string Spolecny(ICompoundAssignmentOperation a)
    {
        string[] poradi = ["int", "long", "float", "double", "decimal"];
        var l = Array.IndexOf(poradi, a.Target.Type?.ToDisplayString());
        var p = Array.IndexOf(poradi, a.Value.Type?.ToDisplayString());
        return l < 0 || p < 0 ? a.Target.Type?.ToDisplayString() ?? "?" : poradi[Math.Max(l, p)];
    }

    private static string Lok(ILocalSymbol l) => l.Name + "@" + (l.Locations.Length > 0 ? l.Locations[0].SourceSpan.Start : 0);

    private JsonNode Klauzule(ICaseClauseOperation c) => c switch
    {
        ISingleValueCaseClauseOperation s => new JsonObject { ["vzor"] = new JsonObject { ["k"] = "Rovno", ["a"] = D(s.Value) }, ["kdyz"] = null },
        IPatternCaseClauseOperation p => new JsonObject { ["vzor"] = Vzor(p.Pattern), ["kdyz"] = D(p.Guard) },
        IRelationalCaseClauseOperation r => new JsonObject { ["vzor"] = new JsonObject { ["k"] = "Vztah", ["op"] = r.Relation.ToString(), ["a"] = D(r.Value) }, ["kdyz"] = null },
        IDefaultCaseClauseOperation => new JsonObject { ["vzor"] = new JsonObject { ["k"] = "Cokoli" }, ["kdyz"] = null, ["jinak"] = true },
        _ => new JsonObject { ["vzor"] = new JsonObject { ["k"] = "Nezname", ["druh"] = c.Kind.ToString(), ["zdroj"] = c.Syntax.ToString() }, ["kdyz"] = null },
    };

    private JsonNode Vzor(IPatternOperation p) => p switch
    {
        IConstantPatternOperation c => new JsonObject { ["k"] = "Rovno", ["a"] = D(c.Value) },
        IRelationalPatternOperation r => new JsonObject { ["k"] = "Vztah", ["op"] = r.OperatorKind.ToString(), ["a"] = D(r.Value) },
        IBinaryPatternOperation b => new JsonObject { ["k"] = b.OperatorKind == BinaryOperatorKind.And ? "A" : "Nebo", ["a"] = Vzor(b.LeftPattern), ["b"] = Vzor(b.RightPattern) },
        INegatedPatternOperation n => new JsonObject { ["k"] = "Ne", ["a"] = Vzor(n.Pattern) },
        IDiscardPatternOperation => new JsonObject { ["k"] = "Cokoli" },
        IRecursivePatternOperation { DeclaredSymbol: null } r when r.PropertySubpatterns.Length == 0 && r.DeconstructionSubpatterns.Length > 0
                                                                   && r.InputType.IsTupleType =>
            new JsonObject { ["k"] = "NticeVzor", ["p"] = new JsonArray(r.DeconstructionSubpatterns.Select(Vzor).ToArray()) },
        IRecursivePatternOperation r when r.DeconstructionSubpatterns.Length == 0
                                                                   && r.PropertySubpatterns.All(p => p.Member is IMemberReferenceOperation) =>
            new JsonObject
            {
                ["k"] = "ClenVzor", ["typ"] = SymbolEqualityComparer.Default.Equals(r.MatchedType, r.InputType) ? null : r.MatchedType.ToDisplayString(),
                ["n"] = r.DeclaredSymbol is ILocalSymbol jm ? Lok(jm) : null,
                ["p"] = new JsonArray(r.PropertySubpatterns.Select(p => (JsonNode)new JsonObject
                {
                    ["n"] = ((IMemberReferenceOperation)p.Member).Member.Name, ["typ"] = ((IMemberReferenceOperation)p.Member).Member.ContainingType.ToDisplayString(),
                    ["t"] = p.Member.Type?.ToDisplayString(), ["vzor"] = Vzor(p.Pattern),
                }).ToArray()),
            },
        IDeclarationPatternOperation { MatchesNull: false, MatchedType: { } t } d => new JsonObject { ["k"] = "TypVzor", ["typ"] = t.ToDisplayString(), ["n"] = d.DeclaredSymbol is ILocalSymbol jm ? Lok(jm) : null },
        ITypePatternOperation t => new JsonObject { ["k"] = "TypVzor", ["typ"] = t.MatchedType.ToDisplayString() },
        IDeclarationPatternOperation { DeclaredSymbol: ILocalSymbol l, MatchesNull: true } => new JsonObject { ["k"] = "Pojmenuj", ["n"] = Lok(l) },
        _ => new JsonObject { ["k"] = "Nezname", ["druh"] = p.Kind.ToString(), ["zdroj"] = p.Syntax.ToString() },
    };
}
