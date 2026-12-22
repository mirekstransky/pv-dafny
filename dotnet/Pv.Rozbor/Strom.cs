using System.Globalization;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Xml.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Operations;

/// <summary>Zapíše významový strom zdrojáků. Co neumí pojmenovat, označí „Nezname“; nikdy to tiše nevynechá.</summary>
internal static class Strom
{
    private const string Dovozy = "global using System; global using System.IO; global using System.Linq; "
        + "global using System.Collections.Generic; global using System.Net.Http; "
        + "global using System.Threading; global using System.Threading.Tasks;";

    public static int Zapis(string projekt, string vystup)
    {
        var projekty = new List<string>();
        Projekty(Path.GetFullPath(projekt), projekty);
        var stromy = new List<SyntaxTree>();
        var volby = new CSharpParseOptions(LanguageVersion.Latest);
        foreach (var p in projekty)
        {
            var slozka = Path.GetDirectoryName(p)!;
            foreach (var s in Directory.GetFiles(slozka, "*.cs", SearchOption.AllDirectories)
                         .Where(s => !Path.GetRelativePath(slozka, s).Split('/', '\\').Any(d => d is "bin" or "obj"))
                         .OrderBy(s => s, StringComparer.Ordinal))
                stromy.Add(CSharpSyntaxTree.ParseText(File.ReadAllText(s), volby, s));
        }

        stromy.Add(CSharpSyntaxTree.ParseText(Dovozy, volby, "dovozy.cs"));
        var knihovny = ((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")!).Split(Path.PathSeparator)
            .Where(d => Path.GetFileName(d).StartsWith("System.", StringComparison.Ordinal)
                        || Path.GetFileName(d) is "mscorlib.dll" or "netstandard.dll" or "Microsoft.CSharp.dll")
            .Where(d => Path.GetFileName(d) is var j && !j.StartsWith("Microsoft.CodeAnalysis", StringComparison.Ordinal))
            .Select(d => MetadataReference.CreateFromFile(d));
        var preklad = CSharpCompilation.Create("rozbor", stromy, knihovny,
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary, nullableContextOptions: NullableContextOptions.Enable,
                allowUnsafe: true));
        var chyby = preklad.GetDiagnostics().Where(d => d.Severity == DiagnosticSeverity.Error).ToList();
        if (chyby.Count > 0)
        {
            Console.Error.WriteLine("Zdrojáky starého kódu nejdou přeložit:");
            foreach (var c in chyby.Take(10)) Console.Error.WriteLine("  " + c);
            return 1;
        }

        var koren = Path.GetFullPath(Path.Combine(Path.GetDirectoryName(Path.GetFullPath(projekt))!, ".."));
        var zapisovac = new Zapisovac(preklad, koren);
        var typy = new JsonObject();
        foreach (var strom in stromy)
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
            ["zdroje"] = new JsonArray(stromy.Where(s => s.FilePath != "dovozy.cs")
                .Select(s => (JsonNode)Path.GetRelativePath(koren, s.FilePath).Replace('\\', '/')).ToArray()),
        };
        File.WriteAllText(vystup, vysledek.ToJsonString(new JsonSerializerOptions
        {
            Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping, MaxDepth = 4000,
        }));
        return 0;
    }

    private static void Projekty(string projekt, List<string> seznam)
    {
        if (seznam.Contains(projekt)) return;
        seznam.Add(projekt);
        foreach (var o in XDocument.Load(projekt).Descendants("ProjectReference"))
            Projekty(Path.GetFullPath(Path.Combine(Path.GetDirectoryName(projekt)!, ((string)o.Attribute("Include")!).Replace('\\', '/'))), seznam);
    }
}

internal sealed class Zapisovac(CSharpCompilation preklad, string koren)
{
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
            var op = preklad.GetSemanticModel(odkaz.SyntaxTree).GetOperation(hodnota);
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
        var model = preklad.GetSemanticModel(uzel.SyntaxTree);
        zaznam["jmeno"] = m.Name;
        zaznam["typ"] = m.ContainingType?.ToDisplayString();
        zaznam["static"] = m.IsStatic;
        zaznam["vraci"] = m.ReturnType.ToDisplayString();
        zaznam["param"] = new JsonArray(m.Parameters.Select(p => (JsonNode)new JsonObject
        {
            ["n"] = p.Name, ["t"] = p.Type.ToDisplayString(), ["ref"] = p.RefKind.ToString(),
            ["vychozi"] = p.HasExplicitDefaultValue ? Konst(p.ExplicitDefaultValue, p.Type) : null,
        }).ToArray());
        zaznam["soubor"] = Path.GetRelativePath(koren, uzel.SyntaxTree.FilePath).Replace('\\', '/');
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
            case IVariableDeclaratorOperation d:
                return new JsonObject
                {
                    ["k"] = "Prom", ["n"] = Lok(d.Symbol), ["t"] = d.Symbol.Type.ToDisplayString(),
                    ["h"] = D(d.GetVariableInitializer()?.Value),
                };
            case IExpressionStatementOperation e: return new JsonObject { ["k"] = "Vyraz", ["a"] = D(e.Operation) };
            case IReturnOperation r: return new JsonObject { ["k"] = "Vrat", ["a"] = D(r.ReturnedValue) };
            case IThrowOperation t: return new JsonObject { ["k"] = "Vyhod", ["a"] = D(t.Exception) };
            case ILockOperation l: return D(l.Body)!;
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
            case IBranchOperation b when b.BranchKind is BranchKind.Break or BranchKind.Continue:
                return new JsonObject { ["k"] = b.BranchKind == BranchKind.Break ? "Prerus" : "Pokracuj" };
            case ISwitchOperation s:
                return new JsonObject
                {
                    ["k"] = "Prepinac", ["a"] = D(s.Value),
                    ["vetve"] = new JsonArray(s.Cases.Select(c => (JsonNode)new JsonObject
                    {
                        ["vzory"] = new JsonArray(c.Clauses.Select(Klauzule).ToArray()), ["telo"] = Pole(c.Body),
                    }).ToArray()),
                };
            case ISwitchExpressionOperation s:
                return new JsonObject
                {
                    ["k"] = "PrepinacVyraz", ["a"] = D(s.Value),
                    ["vetve"] = new JsonArray(s.Arms.Select(a => (JsonNode)new JsonObject
                    {
                        ["vzor"] = Vzor(a.Pattern), ["kdyz"] = D(a.Guard), ["h"] = D(a.Value),
                    }).ToArray()),
                };
            case IIsPatternOperation p: return new JsonObject { ["k"] = "Je", ["a"] = D(p.Value), ["vzor"] = Vzor(p.Pattern) };
            case ISimpleAssignmentOperation a: return new JsonObject { ["k"] = "Prirad", ["cil"] = D(a.Target), ["a"] = D(a.Value) };
            case ICompoundAssignmentOperation a:
                return new JsonObject
                {
                    ["k"] = "PriradOp", ["op"] = a.OperatorKind.ToString(), ["cil"] = D(a.Target), ["a"] = D(a.Value),
                    ["tl"] = a.InConversion.IsUserDefined ? "?" : a.OperatorMethod is null ? Spolecny(a) : a.OperatorMethod.ReturnType.ToDisplayString(),
                };
            case ICoalesceAssignmentOperation a: return new JsonObject { ["k"] = "PriradKdyzNic", ["cil"] = D(a.Target), ["a"] = D(a.Value) };
            case IIncrementOrDecrementOperation i:
                return new JsonObject { ["k"] = "Krok", ["o"] = i.Kind == OperationKind.Increment ? 1 : -1, ["za"] = i.IsPostfix, ["cil"] = D(i.Target) };
            case IBinaryOperation b:
                return new JsonObject { ["k"] = "Bin", ["op"] = b.OperatorKind.ToString(), ["a"] = D(b.LeftOperand), ["b"] = D(b.RightOperand), ["tl"] = b.LeftOperand.Type?.ToDisplayString() };
            case IUnaryOperation u: return new JsonObject { ["k"] = "Un", ["op"] = u.OperatorKind.ToString(), ["a"] = D(u.Operand) };
            case IConversionOperation c: return new JsonObject { ["k"] = "Prevod", ["a"] = D(c.Operand), ["z"] = c.Operand.Type?.ToDisplayString() };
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
                };
            case IArrayElementReferenceOperation a:
                return a.Indices.Length == 1
                    ? new JsonObject { ["k"] = "Prvek", ["o"] = D(a.ArrayReference), ["i"] = D(a.Indices[0]) }
                    : new JsonObject { ["k"] = "Prvek", ["o"] = D(a.ArrayReference), ["i"] = D(a.Indices[0]), ["dalsi"] = Pole(a.Indices.Skip(1)) };
            case IInvocationOperation v:
                if (v.TargetMethod.DeclaringSyntaxReferences.Length > 0) Metoda(v.TargetMethod.OriginalDefinition);
                return new JsonObject
                {
                    ["k"] = "Volani", ["m"] = Klic(v.TargetMethod), ["vlastni"] = v.TargetMethod.DeclaringSyntaxReferences.Length > 0,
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
            case IArrayCreationOperation a:
                return new JsonObject { ["k"] = "NovePole", ["n"] = Pole(a.DimensionSizes), ["prvky"] = a.Initializer is null ? null : Pole(a.Initializer.ElementValues) };
            case IArrayInitializerOperation a: return new JsonObject { ["k"] = "NovePole", ["n"] = null, ["prvky"] = Pole(a.ElementValues) };
            case ICoalesceOperation c: return new JsonObject { ["k"] = "KdyzNic", ["a"] = D(c.Value), ["b"] = D(c.WhenNull) };
            case IConditionalAccessOperation c: return new JsonObject { ["k"] = "KdyzNeni", ["a"] = D(c.Operation), ["b"] = D(c.WhenNotNull) };
            case IConditionalAccessInstanceOperation: return new JsonObject { ["k"] = "KdyzNeniCil" };
            case IDefaultValueOperation: return new JsonObject { ["k"] = "Vychozi" };
            case IDeclarationExpressionOperation d: return D(d.Expression)!;
            case IDiscardOperation: return new JsonObject { ["k"] = "Zahod" };
            case IInterpolatedStringOperation: return new JsonObject { ["k"] = "Text", ["zdroj"] = op.Syntax.ToString() };
            case IAnonymousFunctionOperation f:
                return new JsonObject { ["k"] = "Funkce", ["param"] = new JsonArray(f.Symbol.Parameters.Select(p => (JsonNode)p.Name).ToArray()), ["telo"] = D(f.Body) };
            case IDelegateCreationOperation d: return D(d.Target)!;
            case IMethodReferenceOperation m:
                if (m.Method.DeclaringSyntaxReferences.Length > 0) Metoda(m.Method.OriginalDefinition);
                return new JsonObject { ["k"] = "OdkazMetoda", ["m"] = Klic(m.Method), ["o"] = D(m.Instance) };
            case ILocalFunctionOperation l:
                Metoda(l.Symbol);
                return new JsonObject { ["k"] = "Nic" };
            case ITupleOperation t: return new JsonObject { ["k"] = "Ntice", ["p"] = Pole(t.Elements) };
            case IDeconstructionAssignmentOperation d: return new JsonObject { ["k"] = "Rozloz", ["cil"] = D(d.Target), ["a"] = D(d.Value) };
            case ITypeOfOperation or INameOfOperation: return new JsonObject { ["k"] = "Text", ["zdroj"] = op.Syntax.ToString() };
            default:
                var zdroj = op.Syntax.ToString();
                return new JsonObject { ["k"] = "Nezname", ["druh"] = op.Kind.ToString(), ["zdroj"] = zdroj.Length > 120 ? zdroj[..120] + "…" : zdroj };
        }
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
        IRecursivePatternOperation { DeclaredSymbol: null } r when r.DeconstructionSubpatterns.Length == 0
                                                                   && r.PropertySubpatterns.All(p => p.Member is IMemberReferenceOperation) =>
            new JsonObject
            {
                ["k"] = "ClenVzor",
                ["p"] = new JsonArray(r.PropertySubpatterns.Select(p => (JsonNode)new JsonObject
                {
                    ["n"] = ((IMemberReferenceOperation)p.Member).Member.Name, ["typ"] = ((IMemberReferenceOperation)p.Member).Member.ContainingType.ToDisplayString(),
                    ["t"] = p.Member.Type?.ToDisplayString(), ["vzor"] = Vzor(p.Pattern),
                }).ToArray()),
            },
        IDeclarationPatternOperation { DeclaredSymbol: ILocalSymbol l, MatchesNull: true } => new JsonObject { ["k"] = "Pojmenuj", ["n"] = Lok(l) },
        _ => new JsonObject { ["k"] = "Nezname", ["druh"] = p.Kind.ToString(), ["zdroj"] = p.Syntax.ToString() },
    };
}
