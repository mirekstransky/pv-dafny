using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using static Microsoft.CodeAnalysis.CSharp.SyntaxFactory;

/// <summary>
/// Přeloží starý kód ještě jednou, s počítadlem v každé větvi. Po porovnání je pak vidět,
/// které větve PŮVODNÍHO kódu se opravdu spustily; na výkladu to nezávisí.
/// </summary>
internal static class Pokryti
{
    public static int Zapis(string zadani, string knihovny, string kam, string mapa)
    {
        var d = JsonNode.Parse(File.ReadAllText(zadani))!;
        var koren = (string)d["koren"]!;
        if (Directory.Exists(kam)) Directory.Delete(kam, true);
        Kopie(knihovny, kam);
        var body = new JsonArray();
        var preklady = new Dictionary<string, CSharpCompilation>(StringComparer.OrdinalIgnoreCase);
        foreach (var projekt in d["projekty"]!.AsArray())
        {
            var slozka = (string)projekt!["slozka"]!;
            var arg = CSharpCommandLineParser.Default.Parse(projekt["argumenty"]!.AsArray().Select(a => (string)a!), slozka, null);
            var stromy = arg.SourceFiles.Select(f => CSharpSyntaxTree.ParseText(File.ReadAllText(f.Path), arg.ParseOptions, f.Path)).ToList();
            var odkazy = arg.MetadataReferences.Select(o => preklady.TryGetValue(Path.GetFileNameWithoutExtension(o.Reference), out var p)
                ? p.ToMetadataReference(o.Properties.Aliases, o.Properties.EmbedInteropTypes)
                : (MetadataReference)MetadataReference.CreateFromFile(Path.GetFullPath(o.Reference, slozka), o.Properties)).ToList();
            // varování zapsaná jako chyby se tu neřeší a knihovna se nepodepisuje
            var volby = arg.CompilationOptions.WithGeneralDiagnosticOption(ReportDiagnostic.Suppress).WithSpecificDiagnosticOptions(null)
                .WithCryptoKeyFile(null).WithDelaySign(null).WithPublicSign(false);
            var jmeno = arg.CompilationName ?? Path.GetFileName(slozka);
            var puvodni = CSharpCompilation.Create(jmeno, stromy, odkazy, volby);
            var trida = "PvPokryti_" + preklady.Count;
            var znackovac = new Znackovac(trida, preklady.Count, koren, body);
            var nove = stromy.Select(s => CSharpSyntaxTree.Create((CSharpSyntaxNode)znackovac.Projdi(s, puvodni.GetSemanticModel(s)), arg.ParseOptions, s.FilePath)).ToList();
            nove.Add(CSharpSyntaxTree.ParseText($$"""
                internal static class {{trida}}
                {
                    internal static readonly bool[] Zasahy = new bool[{{znackovac.Pocet + 1}}];
                    internal static bool Z(int n) { Zasahy[n] = true; return true; }
                    internal static bool Z(int n, bool c) { Zasahy[c ? n : n + 1] = true; return c; }
                }
                """, arg.ParseOptions));
            var preklad = CSharpCompilation.Create(jmeno, nove, odkazy, volby);
            preklady[jmeno] = preklad;
            using (var soubor = File.Create(Path.Combine(kam, jmeno + ".dll")))
            {
                var vysledek = preklad.Emit(soubor, manifestResources: arg.ManifestResources);
                if (vysledek.Success) continue;
                Console.Error.WriteLine(vysledek.Diagnostics.First(x => x.Severity == DiagnosticSeverity.Error));
                return 1;
            }
        }

        File.WriteAllText(mapa, body.ToJsonString(new JsonSerializerOptions { Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }));
        return 0;
    }

    private static void Kopie(string odkud, string kam)
    {
        Directory.CreateDirectory(kam);
        foreach (var s in Directory.GetFiles(odkud)) File.Copy(s, Path.Combine(kam, Path.GetFileName(s)));
        foreach (var s in Directory.GetDirectories(odkud)) Kopie(s, Path.Combine(kam, Path.GetFileName(s)));
    }
}

internal sealed class Znackovac(string trida, int projekt, string koren, JsonArray body) : CSharpSyntaxRewriter
{
    private SemanticModel _model = null!;
    private string? _metoda;
    private int? _uvnitr;                 // větev, ve které zrovna jsme

    public int Pocet { get; private set; }

    public SyntaxNode Projdi(SyntaxTree strom, SemanticModel model)
    {
        _model = model;
        _metoda = null;
        return Visit(strom.GetRoot())!;
    }

    // -- v jaké metodě jsme -----------------------------------------------------------

    public override SyntaxNode? Visit(SyntaxNode? uzel)
    {
        if (uzel is null) return null;
        IMethodSymbol? m = uzel switch
        {
            BaseMethodDeclarationSyntax or AccessorDeclarationSyntax or LocalFunctionStatementSyntax => _model.GetDeclaredSymbol(uzel) as IMethodSymbol,
            ArrowExpressionClauseSyntax { Parent: BasePropertyDeclarationSyntax p } => (_model.GetDeclaredSymbol(p) as IPropertySymbol)?.GetMethod,
            _ => null,
        };
        if (m is null) return base.Visit(uzel);
        var (puvodni, uvnitr) = (_metoda, _uvnitr);
        (_metoda, _uvnitr) = (Zapisovac.Klic(m), null);
        var ven = base.Visit(uzel);
        (_metoda, _uvnitr) = (puvodni, uvnitr);
        return ven;
    }

    private T Uvnitr<T>(int cislo, T uzel) where T : SyntaxNode
    {
        var puvodni = _uvnitr;
        _uvnitr = cislo;
        var ven = (T)Visit(uzel)!;
        _uvnitr = puvodni;
        return ven;
    }

    // -- kam se počítadlo nedává: hodnoty, které musí znát už překladač ---------------------

    public override SyntaxNode? VisitAttributeList(AttributeListSyntax n) => n;
    public override SyntaxNode? VisitParameter(ParameterSyntax n) => n;
    public override SyntaxNode? VisitEnumDeclaration(EnumDeclarationSyntax n) => n;
    public override SyntaxNode? VisitFieldDeclaration(FieldDeclarationSyntax n) => n.Modifiers.Any(SyntaxKind.ConstKeyword) ? n : base.VisitFieldDeclaration(n);
    public override SyntaxNode? VisitLocalDeclarationStatement(LocalDeclarationStatementSyntax n) => n.IsConst ? n : base.VisitLocalDeclarationStatement(n);

    // -- větve ----------------------------------------------------------------------------

    // „strana“: kterou větev podmínky bod znamená; spolu s místem v souboru se podle ní najde táž větev ve výkladu
    private int Bod(SyntaxNode kde, string popis, bool strana = true)
    {
        body.Add(new JsonObject
        {
            ["projekt"] = projekt, ["cislo"] = Pocet, ["soubor"] = Strom.Cesta(koren, kde.SyntaxTree.FilePath),
            ["radek"] = kde.GetLocation().GetLineSpan().StartLinePosition.Line + 1, ["popis"] = popis, ["metoda"] = _metoda,
            ["poz"] = kde.SpanStart, ["strana"] = strana, ["uvnitr"] = _uvnitr,
        });
        return Pocet++;
    }

    private InvocationExpressionSyntax Zasah(int cislo, ExpressionSyntax? podminka = null)
    {
        var arg = new List<ArgumentSyntax> { Argument(LiteralExpression(SyntaxKind.NumericLiteralExpression, Literal(cislo))) };
        if (podminka is not null) arg.Add(Argument(podminka.WithoutTrivia()));
        return InvocationExpression(ParseExpression($"global::{trida}.Z"), ArgumentList(SeparatedList(arg)));
    }

    private StatementSyntax Telo(StatementSyntax puvodni, int cislo) => Block(ExpressionStatement(Zasah(cislo)), Uvnitr(cislo, puvodni));

    private static string Kratce(SyntaxNode n)
    {
        var t = string.Join(" ", n.ToString().Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));
        return t.Length > 70 ? t[..70] + "…" : t;
    }

    public override SyntaxNode? VisitIfStatement(IfStatementSyntax n)
    {
        int ano = Bod(n, $"platí {Kratce(n.Condition)}"), ne = Bod(n, $"neplatí {Kratce(n.Condition)}", false);
        var jinak = n.Else is null ? Block(ExpressionStatement(Zasah(ne))) : Telo(n.Else.Statement, ne);
        return n.WithCondition((ExpressionSyntax)Visit(n.Condition)!).WithStatement(Telo(n.Statement, ano)).WithElse(ElseClause(jinak));
    }

    public override SyntaxNode? VisitWhileStatement(WhileStatementSyntax n) =>
        ((WhileStatementSyntax)n.WithStatement(Telo(n.Statement, Bod(n, "tělo smyčky")))).WithCondition((ExpressionSyntax)Visit(n.Condition)!);

    public override SyntaxNode? VisitForStatement(ForStatementSyntax n)
    {
        var telo = Telo(n.Statement, Bod(n, "tělo smyčky"));
        return ((ForStatementSyntax)base.VisitForStatement(n.WithStatement(EmptyStatement()))!).WithStatement(telo);
    }

    public override SyntaxNode? VisitForEachStatement(ForEachStatementSyntax n) =>
        n.WithExpression((ExpressionSyntax)Visit(n.Expression)!).WithStatement(Telo(n.Statement, Bod(n, "tělo smyčky")));

    public override SyntaxNode? VisitCatchClause(CatchClauseSyntax n)
    {
        var telo = Block(ExpressionStatement(Zasah(Bod(n, "zachycení chyby"))), (StatementSyntax)Visit(n.Block)!);
        return n.WithBlock(telo);
    }

    public override SyntaxNode? VisitSwitchSection(SwitchSectionSyntax n)
    {
        var cislo = Bod(n, Kratce(n.Labels[0]).TrimEnd(':'));
        var telo = n.Statements.Select(p => Uvnitr(cislo, p));
        return n.WithLabels(List(n.Labels.Select(l => (SwitchLabelSyntax)Visit(l)!))).WithStatements(List(telo.Prepend(ExpressionStatement(Zasah(cislo)))));
    }

    public override SyntaxNode? VisitSwitchExpressionArm(SwitchExpressionArmSyntax n)
    {
        var cislo = Bod(n, $"větev {Kratce(n.Pattern)}");
        var s = n.WithPattern((PatternSyntax)Visit(n.Pattern)!).WithWhenClause((WhenClauseSyntax?)Visit(n.WhenClause)).WithExpression(Uvnitr(cislo, n.Expression));
        ExpressionSyntax kdyz = s.WhenClause is null ? Zasah(cislo)
            : BinaryExpression(SyntaxKind.LogicalAndExpression, ParenthesizedExpression(s.WhenClause.Condition), Zasah(cislo));
        return s.WithWhenClause(WhenClause(Token(SyntaxKind.WhenKeyword).WithTrailingTrivia(Space).WithLeadingTrivia(Space), kdyz)
            .WithTrailingTrivia(Space));
    }

    public override SyntaxNode? VisitConditionalExpression(ConditionalExpressionSyntax n)
    {
        // proměnná zavedená v podmínce (x is int y, out var y) by se za voláním počítadla ztratila
        if (n.Condition.DescendantNodesAndSelf().Any(x => x is SingleVariableDesignationSyntax)) return base.VisitConditionalExpression(n);
        var ano = Bod(n, $"platí {Kratce(n.Condition)}");
        var ne = Bod(n, $"neplatí {Kratce(n.Condition)}", false);
        return n.WithCondition(Zasah(ano, (ExpressionSyntax)Visit(n.Condition)!).WithTrailingTrivia(Space))
            .WithWhenTrue(Uvnitr(ano, n.WhenTrue)).WithWhenFalse(Uvnitr(ne, n.WhenFalse));
    }
}
