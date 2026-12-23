using System.Text.Json.Nodes;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using static Microsoft.CodeAnalysis.CSharp.SyntaxFactory;

/// <summary>
/// Do kopie starého kódu vloží kromě počítadla ve větvích i měření u každého porovnání dvou čísel
/// a místa, kde jde zapnout vada. Co dělají, je v PvBeh.cs.
/// </summary>
internal sealed class Zkousky(int projekt, string koren, JsonArray body, JsonArray vztahy, JsonArray vady, bool hlidat, HashSet<string> vynech)
    : Znackovac("PvBeh", projekt, koren, body, body.Count)
{
    private const string Cisla = "int long decimal double";
    private bool _pevne;                        // uvnitř hodnot, které se spočtou jednou při spuštění (vada by se neprojevila)
    private int _zakaz;                         // vypnuté kvůli chybě překladu

    // -- pomůcky --------------------------------------------------------------------------

    private static string Kde(SyntaxNode n) => $"{n.SyntaxTree.FilePath}|{n.SpanStart}|{n.Span.Length}";
    private bool Smi(SyntaxNode n) => _zakaz == 0 && !vynech.Contains(Kde(n)) && !Model.GetConstantValue(n).HasValue;

    private JsonObject Zaznam(SyntaxNode n, string popis) => new()
    {
        ["soubor"] = Strom.Cesta(Koren, n.SyntaxTree.FilePath), ["radek"] = n.GetLocation().GetLineSpan().StartLinePosition.Line + 1,
        ["popis"] = popis, ["metoda"] = Metoda, ["kde"] = Kde(n), ["uvnitr"] = Uvnitr1,
    };

    private int Vztah(SyntaxNode n, string druh, string popis)
    {
        var z = Zaznam(n, popis);
        z["druh"] = druh;
        vztahy.Add(z);
        return vztahy.Count - 1;
    }

    private int Vada(SyntaxNode n, string druh, string popis, int vztah = -1)
    {
        if (_pevne) return -1;
        var z = Zaznam(n, popis);
        (z["druh"], z["vztah"]) = (druh, vztah);
        vady.Add(z);
        return vady.Count - 1;
    }

    private static ArgumentSyntax Cislo(int i) => Argument(ParseExpression(i.ToString(System.Globalization.CultureInfo.InvariantCulture)));
    private static ArgumentSyntax Doslova(string t) => Argument(ParseExpression(t));

    private static ExpressionSyntax Volej(string metoda, params ArgumentSyntax[] arg) =>
        InvocationExpression(ParseExpression("global::PvBeh." + metoda), ArgumentList(SeparatedList(arg)));

    private ArgumentSyntax Jako(ExpressionSyntax puvodni, string typ, string dovetek = "")
    {
        var x = ParenthesizedExpression(((ExpressionSyntax)Visit(puvodni)!).WithoutTrivia());
        ExpressionSyntax y = dovetek == "" ? x : MemberAccessExpression(SyntaxKind.SimpleMemberAccessExpression, x, IdentifierName(dovetek));
        return Argument(CastExpression(ParseTypeName(typ), ParenthesizedExpression(y)));
    }

    private static string? Typ(ITypeSymbol? t) => t?.SpecialType switch
    {
        SpecialType.System_Int32 => "int", SpecialType.System_Int64 => "long", SpecialType.System_Decimal => "decimal", SpecialType.System_Double => "double", _ => null,
    };

    /// <summary>V jakém typu operátor počítá; null = není to počítání s čísly.</summary>
    private string? Operator(ExpressionSyntax n)
    {
        if (Model.GetSymbolInfo(n).Symbol is not IMethodSymbol { Parameters.Length: 2 } m) return null;
        var t = Typ(m.Parameters[0].Type);
        return t == Typ(m.Parameters[1].Type) ? t : null;
    }

    // možnost, jejíž typ se teprve dopočítá (null, číslo jiného typu), se nechá být
    private static bool Zavadi(SyntaxNode n) => n.DescendantNodesAndSelf().Any(x => x is SingleVariableDesignationSyntax or DeclarationExpressionSyntax);

    // -- kde se vady nedělají -------------------------------------------------------------

    public override SyntaxNode? VisitFieldDeclaration(FieldDeclarationSyntax n) => Pevne(n.Modifiers.Any(SyntaxKind.StaticKeyword), () => base.VisitFieldDeclaration(n));
    public override SyntaxNode? VisitConstructorDeclaration(ConstructorDeclarationSyntax n) => Pevne(n.Modifiers.Any(SyntaxKind.StaticKeyword), () => base.VisitConstructorDeclaration(n));
    public override SyntaxNode? VisitPropertyDeclaration(PropertyDeclarationSyntax n) => Pevne(n.Initializer is not null && n.Modifiers.Any(SyntaxKind.StaticKeyword), () => base.VisitPropertyDeclaration(n));
    public override SyntaxNode? VisitCaseSwitchLabel(CaseSwitchLabelSyntax n) => n;
    public override SyntaxNode? VisitConstantPattern(ConstantPatternSyntax n) => n;
    public override SyntaxNode? VisitRelationalPattern(RelationalPatternSyntax n) => n;
    public override SyntaxNode? VisitGotoStatement(GotoStatementSyntax n) => n;
    public override SyntaxNode? VisitArrayRankSpecifier(ArrayRankSpecifierSyntax n) => n;
    public override SyntaxNode? VisitCheckedExpression(CheckedExpressionSyntax n) => Vypni(() => base.VisitCheckedExpression(n));
    public override SyntaxNode? VisitCheckedStatement(CheckedStatementSyntax n) => Vypni(() => base.VisitCheckedStatement(n));

    private SyntaxNode? Pevne(bool ano, Func<SyntaxNode?> dal)
    {
        var puvodni = _pevne;
        _pevne |= ano;
        var ven = dal();
        _pevne = puvodni;
        return ven;
    }

    private SyntaxNode? Vypni(Func<SyntaxNode?> dal)
    {
        _zakaz++;
        var ven = dal();
        _zakaz--;
        return ven;
    }

    // -- porovnání, spojky a počty -----------------------------------------------------------

    public override SyntaxNode? VisitBinaryExpression(BinaryExpressionSyntax n)
    {
        if (!Smi(n)) return base.VisitBinaryExpression(n);
        ExpressionSyntax? nove = null;
        var op = n.Kind() switch
        {
            SyntaxKind.LessThanExpression => 0, SyntaxKind.LessThanOrEqualExpression => 1, SyntaxKind.GreaterThanExpression => 2,
            SyntaxKind.GreaterThanOrEqualExpression => 3, SyntaxKind.EqualsExpression => 4, SyntaxKind.NotEqualsExpression => 5, _ => -1,
        };
        if (op >= 0)
        {
            var (typ, dovetek) = (Operator(n), "");
            if (typ is null && Model.GetSymbolInfo(n).Symbol is IMethodSymbol { Parameters.Length: 2 } m && m.Parameters[0].Type.ToDisplayString() is var d
                && d is "System.DateTime" or "System.DateOnly" or "System.TimeSpan" && Model.GetTypeInfo(n.Left).Type?.ToDisplayString() == d && Model.GetTypeInfo(n.Right).Type?.ToDisplayString() == d)
                (typ, dovetek) = ("long", d == "System.DateOnly" ? "DayNumber" : "Ticks");
            if (typ is not null)
            {
                if (typ == "int") typ = "long";
                var vztah = Vztah(n, "vztah", Kratce(n));
                nove = Volej("P", Cislo(vztah), Cislo(op), Cislo(Vada(n, "hranice", $"{Kratce(n)}: jiné znaménko", vztah)), Jako(n.Left, typ, dovetek), Jako(n.Right, typ, dovetek));
            }
        }
        else if (n.Kind() is SyntaxKind.AddExpression or SyntaxKind.SubtractExpression or SyntaxKind.MultiplyExpression or SyntaxKind.DivideExpression)
        {
            if (Operator(n) is { } typ)
            {
                var arg = new List<ArgumentSyntax> { Cislo(Vada(n, "znak", $"{Kratce(n)}: opačný znak {n.OperatorToken.Text}")), Doslova($"'{n.OperatorToken.Text}'") };
                if (typ is "int" or "long") arg.Add(Doslova(hlidat ? "true" : "false"));
                nove = Volej("A", [.. arg, Jako(n.Left, typ), Jako(n.Right, typ)]);
            }
        }
        else if (n.Kind() is SyntaxKind.LogicalAndExpression or SyntaxKind.LogicalOrExpression)
        {
            var a = n.IsKind(SyntaxKind.LogicalAndExpression);
            return n.WithLeft(Cast(n.Left, a)).WithRight(Cast(n.Right, a));
        }
        else if (n.IsKind(SyntaxKind.CoalesceExpression) && n.Right is not ThrowExpressionSyntax && Model.GetTypeInfo(n.Right).Type is { IsAnonymousType: false } && n.Right is not LambdaExpressionSyntax)
            return n.WithLeft((ExpressionSyntax)Visit(n.Left)!).WithRight((ExpressionSyntax)Volej("R", Cislo(Bod(n, $"{Kratce(n.Left)} chybí, bere se náhrada")), Argument((ExpressionSyntax)Visit(n.Right)!)));

        else if (n.IsKind(SyntaxKind.CoalesceExpression) && n.Right is ThrowExpressionSyntax t)
            return n.WithLeft((ExpressionSyntax)Visit(n.Left)!).WithRight(Vyhod(t, Bod(n, $"{Kratce(n.Left)} chybí, výpočet skončí")));

        return nove is null ? base.VisitBinaryExpression(n) : nove.WithTriviaFrom(n);
    }

    private ThrowExpressionSyntax Vyhod(ThrowExpressionSyntax t, int bod) =>
        t.WithExpression(Volej("R", Cislo(bod), Argument(((ExpressionSyntax)Visit(t.Expression)!).WithoutTrivia())).WithTriviaFrom(t.Expression));

    /// <summary>Podmínka, která zavádí proměnnou (TryGetValue(k, out var x) ? x : throw …): měří se až v obou možnostech.</summary>
    public override SyntaxNode? VisitConditionalExpression(ConditionalExpressionSyntax n)
    {
        if (!Zavadi(n.Condition)) return base.VisitConditionalExpression(n);
        ExpressionSyntax Moznost(ExpressionSyntax e, bool plati)
        {
            var typ = Model.GetTypeInfo(e);
            if (e is not ThrowExpressionSyntax && (typ.Type is null || !SymbolEqualityComparer.Default.Equals(typ.Type, typ.ConvertedType))) return (ExpressionSyntax)Visit(e)!;
            var bod = Bod(n, $"{(plati ? "platí" : "neplatí")} {Kratce(n.Condition)}", plati);
            return e is ThrowExpressionSyntax t ? Vyhod(t, bod) : Volej("R", Cislo(bod), Argument(((ExpressionSyntax)Visit(e)!).WithoutTrivia())).WithTriviaFrom(e);
        }

        return n.WithCondition((ExpressionSyntax)Visit(n.Condition)!).WithWhenTrue(Moznost(n.WhenTrue, true)).WithWhenFalse(Moznost(n.WhenFalse, false));
    }

    // možnost, jejíž typ se teprve dopočítá (null, číslo jiného typu), se nechá být
    private static bool Zavadi(SyntaxNode n) => n.DescendantNodesAndSelf().Any(x => x is SingleVariableDesignationSyntax or DeclarationExpressionSyntax);

    // -- kde se vady nedělají -------------------------------------------------------------

    public override SyntaxNode? VisitFieldDeclaration(FieldDeclarationSyntax n) => Pevne(n.Modifiers.Any(SyntaxKind.StaticKeyword), () => base.VisitFieldDeclaration(n));
    public override SyntaxNode? VisitConstructorDeclaration(ConstructorDeclarationSyntax n) => Pevne(n.Modifiers.Any(SyntaxKind.StaticKeyword), () => base.VisitConstructorDeclaration(n));
    public override SyntaxNode? VisitPropertyDeclaration(PropertyDeclarationSyntax n) => Pevne(n.Initializer is not null && n.Modifiers.Any(SyntaxKind.StaticKeyword), () => base.VisitPropertyDeclaration(n));
    public override SyntaxNode? VisitCaseSwitchLabel(CaseSwitchLabelSyntax n) => n;
    public override SyntaxNode? VisitConstantPattern(ConstantPatternSyntax n) => n;
    public override SyntaxNode? VisitRelationalPattern(RelationalPatternSyntax n) => n;
    public override SyntaxNode? VisitGotoStatement(GotoStatementSyntax n) => n;
    public override SyntaxNode? VisitArrayRankSpecifier(ArrayRankSpecifierSyntax n) => n;
    public override SyntaxNode? VisitCheckedExpression(CheckedExpressionSyntax n) => Vypni(() => base.VisitCheckedExpression(n));
    public override SyntaxNode? VisitCheckedStatement(CheckedStatementSyntax n) => Vypni(() => base.VisitCheckedStatement(n));

    private SyntaxNode? Pevne(bool ano, Func<SyntaxNode?> dal)
    {
        var puvodni = _pevne;
        _pevne |= ano;
        var ven = dal();
        _pevne = puvodni;
        return ven;
    }

    private SyntaxNode? Vypni(Func<SyntaxNode?> dal)
    {
        _zakaz++;
        var ven = dal();
        _zakaz--;
        return ven;
    }

    // -- porovnání, spojky a počty -----------------------------------------------------------

    public override SyntaxNode? VisitBinaryExpression(BinaryExpressionSyntax n)
    {
        if (!Smi(n)) return base.VisitBinaryExpression(n);
        ExpressionSyntax? nove = null;
        var op = n.Kind() switch
        {
            SyntaxKind.LessThanExpression => 0, SyntaxKind.LessThanOrEqualExpression => 1, SyntaxKind.GreaterThanExpression => 2,
            SyntaxKind.GreaterThanOrEqualExpression => 3, SyntaxKind.EqualsExpression => 4, SyntaxKind.NotEqualsExpression => 5, _ => -1,
        };
        if (op >= 0)
        {
            var (typ, dovetek) = (Operator(n), "");
            if (typ is null && Model.GetSymbolInfo(n).Symbol is IMethodSymbol { Parameters.Length: 2 } m && m.Parameters[0].Type.ToDisplayString() is var d
                && d is "System.DateTime" or "System.DateOnly" or "System.TimeSpan" && Model.GetTypeInfo(n.Left).Type?.ToDisplayString() == d && Model.GetTypeInfo(n.Right).Type?.ToDisplayString() == d)
                (typ, dovetek) = ("long", d == "System.DateOnly" ? "DayNumber" : "Ticks");
            if (typ is not null)
            {
                if (typ == "int") typ = "long";
                var vztah = Vztah(n, "vztah", Kratce(n));
                nove = Volej("P", Cislo(vztah), Cislo(op), Cislo(Vada(n, "hranice", $"{Kratce(n)}: jiné znaménko", vztah)), Jako(n.Left, typ, dovetek), Jako(n.Right, typ, dovetek));
            }
        }
        else if (n.Kind() is SyntaxKind.AddExpression or SyntaxKind.SubtractExpression or SyntaxKind.MultiplyExpression or SyntaxKind.DivideExpression)
        {
            if (Operator(n) is { } typ)
            {
                var arg = new List<ArgumentSyntax> { Cislo(Vada(n, "znak", $"{Kratce(n)}: opačný znak {n.OperatorToken.Text}")), Doslova($"'{n.OperatorToken.Text}'") };
                if (typ is "int" or "long") arg.Add(Doslova(hlidat ? "true" : "false"));
                nove = Volej("A", [.. arg, Jako(n.Left, typ), Jako(n.Right, typ)]);
            }
        }
        else if (n.Kind() is SyntaxKind.LogicalAndExpression or SyntaxKind.LogicalOrExpression)
        {
            var a = n.IsKind(SyntaxKind.LogicalAndExpression);
            return n.WithLeft(Cast(n.Left, a)).WithRight(Cast(n.Right, a));
        }
        else if (n.IsKind(SyntaxKind.CoalesceExpression) && n.Right is not ThrowExpressionSyntax && Model.GetTypeInfo(n.Right).Type is { IsAnonymousType: false } && n.Right is not LambdaExpressionSyntax)
            return n.WithLeft((ExpressionSyntax)Visit(n.Left)!).WithRight((ExpressionSyntax)Volej("R", Cislo(Bod(n, $"{Kratce(n.Left)} chybí, bere se náhrada")), Argument((ExpressionSyntax)Visit(n.Right)!)));

        else if (n.IsKind(SyntaxKind.CoalesceExpression) && n.Right is ThrowExpressionSyntax t)
            return n.WithLeft((ExpressionSyntax)Visit(n.Left)!).WithRight(Vyhod(t, Bod(n, $"{Kratce(n.Left)} chybí, výpočet skončí")));

        return nove is null ? base.VisitBinaryExpression(n) : nove.WithTriviaFrom(n);
    }

    private ThrowExpressionSyntax Vyhod(ThrowExpressionSyntax t, int bod) =>
        t.WithExpression(Volej("R", Cislo(bod), Argument(((ExpressionSyntax)Visit(t.Expression)!).WithoutTrivia())).WithTriviaFrom(t.Expression));

    /// <summary>Podmínka, která zavádí proměnnou (TryGetValue(k, out var x) ? x : throw …): měří se až v obou možnostech.</summary>
    public override SyntaxNode? VisitConditionalExpression(ConditionalExpressionSyntax n)
    {
        if (!Zavadi(n.Condition)) return base.VisitConditionalExpression(n);
        int ano = Bod(n, $"platí {Kratce(n.Condition)}"), ne = Bod(n, $"neplatí {Kratce(n.Condition)}", false);
        ExpressionSyntax Moznost(ExpressionSyntax e, int bod) => e is ThrowExpressionSyntax t ? Vyhod(t, bod)
            : Model.GetTypeInfo(e).Type is { } typ && SymbolEqualityComparer.Default.Equals(typ, Model.GetTypeInfo(e).ConvertedType) ? Volej("R", Cislo(bod), Argument(((ExpressionSyntax)Visit(e)!).WithoutTrivia())).WithTriviaFrom(e)
            : (ExpressionSyntax)Visit(e)!;
        return n.WithCondition((ExpressionSyntax)Visit(n.Condition)!).WithWhenTrue(Moznost(n.WhenTrue, ano)).WithWhenFalse(Moznost(n.WhenFalse, ne));
    }

    private ExpressionSyntax Cast(ExpressionSyntax n, bool a)
    {
        var x = (ExpressionSyntax)Visit(n)!;
        // vnořené „a“ v „a“ se rozebere samo; proměnná zavedená v podmínce by se za voláním ztratila
        var jadro = n is ParenthesizedExpressionSyntax z ? z.Expression : n;
        if (jadro.IsKind(a ? SyntaxKind.LogicalAndExpression : SyntaxKind.LogicalOrExpression) || Zavadi(n) || !Smi(n) || Model.GetTypeInfo(n).Type?.SpecialType != SpecialType.System_Boolean) return x;
        var ano = Bod(n, $"platí {Kratce(n)}");
        Bod(n, $"neplatí {Kratce(n)}", false);
        return Volej("O", Cislo(ano), Cislo(Vada(n, "podminka", $"{Kratce(n)}: podmínka vynechaná")), Doslova(a ? "true" : "false"), Argument(x.WithoutTrivia())).WithTriviaFrom(n);
    }

    public override SyntaxNode? VisitAssignmentExpression(AssignmentExpressionSyntax n)
    {
        var znak = n.Kind() switch { SyntaxKind.AddAssignmentExpression => "+", SyntaxKind.SubtractAssignmentExpression => "-", SyntaxKind.MultiplyAssignmentExpression => "*", SyntaxKind.DivideAssignmentExpression => "/", _ => "" };
        if (znak == "" || n.Left is not IdentifierNameSyntax || !Smi(n) || Operator(n) is not { } typ || Typ(Model.GetTypeInfo(n.Left).Type) != typ) return base.VisitAssignmentExpression(n);
        var arg = new List<ArgumentSyntax> { Cislo(Vada(n, "znak", $"{Kratce(n)}: opačný znak {znak}")), Doslova($"'{znak}'") };
        if (typ is "int" or "long") arg.Add(Doslova(hlidat ? "true" : "false"));
        return AssignmentExpression(SyntaxKind.SimpleAssignmentExpression, n.Left.WithoutTrivia(), Volej("A", [.. arg, Argument(n.Left.WithoutTrivia()), Jako(n.Right, typ)])).WithTriviaFrom(n);
    }

    public override SyntaxNode? VisitLiteralExpression(LiteralExpressionSyntax n)
    {
        if (!n.IsKind(SyntaxKind.NumericLiteralExpression) || _pevne || _zakaz > 0 || vynech.Contains(Kde(n))) return n;
        var t = Model.GetTypeInfo(n);
        if (Typ(t.Type) is not { } typ) return n;
        var cil = t.ConvertedType is INamedTypeSymbol { OriginalDefinition.SpecialType: SpecialType.System_Nullable_T } o ? o.TypeArguments[0] : t.ConvertedType;
        if (Typ(cil) is null) return n;
        return Volej("C", Cislo(Vada(n, "cislo", $"{n.Token.Text}: jiné číslo")), Argument(n.WithoutTrivia())).WithTriviaFrom(n);
    }

    // -- menší, větší, zaokrouhlení --------------------------------------------------------------

    public override SyntaxNode? VisitInvocationExpression(InvocationExpressionSyntax n)
    {
        if (!Smi(n) || Model.GetSymbolInfo(n).Symbol is not IMethodSymbol m || m.ContainingType?.ToDisplayString() is not ("System.Math" or "decimal" or "System.Decimal" or "double" or "int" or "long")
            || !m.IsStatic || m.Parameters.Length == 0 || Typ(m.Parameters[0].Type) is not { } typ || n.ArgumentList.Arguments.Any(a => a.NameColon is not null)) return base.VisitInvocationExpression(n);
        var arg = n.ArgumentList.Arguments.Select(a => a.Expression).ToArray();
        ExpressionSyntax? nove = null;
        if (m.Name is "Min" or "Max" && arg.Length == 2)
        {
            var vztah = Vztah(n, "vztah", Kratce(n));
            var vada = Vada(n, "vyber", $"{Kratce(n)}: vždycky první hodnota", vztah);
            Vada(n, "vyber", $"{Kratce(n)}: vždycky druhá hodnota", vztah);
            nove = Volej("M", Cislo(vztah), Cislo(vada), Doslova(m.Name == "Min" ? "true" : "false"), Jako(arg[0], typ), Jako(arg[1], typ));
        }
        else if (m.Name == "Round" && typ is "decimal" or "double")
        {
            var mist = m.Parameters.Select((p, i) => (p, i)).FirstOrDefault(x => x.i > 0 && x.p.Type.SpecialType == SpecialType.System_Int32);
            var jak = m.Parameters.Select((p, i) => (p, i)).FirstOrDefault(x => x.p.Type.Name == "MidpointRounding");
            var vztah = Vztah(n, "pulka", Kratce(n));
            var vada = Vada(n, "smer", $"{Kratce(n)}: polovina na druhou stranu", vztah);
            Vada(n, "bez zaokrouhlení", $"{Kratce(n)}: bez zaokrouhlení");
            nove = Volej("K", Cislo(vztah), Cislo(vada), Jako(arg[0], typ), mist.p is null ? Cislo(0) : Jako(arg[mist.i], "int"),
                jak.p is null ? Doslova("global::System.MidpointRounding.ToEven") : Argument((ExpressionSyntax)Visit(arg[jak.i])!));
        }
        else if (m.Name is "Floor" or "Ceiling" or "Truncate" && arg.Length == 1)
            nove = Volej("F", Cislo(Vada(n, "smer", $"{Kratce(n)}: jiný směr")), Cislo(m.Name == "Floor" ? 0 : m.Name == "Ceiling" ? 1 : 2), Jako(arg[0], typ));

        return nove is null ? base.VisitInvocationExpression(n) : nove.WithTriviaFrom(n);
    }

    // -- hodnota, podle které se větví ---------------------------------------------------------------

    private ExpressionSyntax Sleduj(ExpressionSyntax n, IEnumerable<SyntaxNode> vetve)
    {
        var x = (ExpressionSyntax)Visit(n)!;
        if (!Smi(n) || Typ(Model.GetTypeInfo(n).Type) is null) return x;
        var hranice = vetve.SelectMany(v => v.DescendantNodesAndSelf()).Select(v => v switch
        {
            CaseSwitchLabelSyntax l => l.Value, ConstantPatternSyntax p => p.Expression, RelationalPatternSyntax r => r.Expression, _ => null,
        }).OfType<ExpressionSyntax>().Select(e => (e, Model.GetConstantValue(e))).Where(e => e.Item2 is { HasValue: true, Value: int or long or decimal or double }).ToList();
        if (hranice.Count is 0 or > 60) return x;
        var prvni = -1;
        var arg = new List<ArgumentSyntax>();
        foreach (var (e, h) in hranice)
        {
            var c = Vztah(e, "vztah", $"{Kratce(n)} a {Kratce(e)}");
            if (prvni < 0) prvni = c;
            arg.Add(Doslova(Convert.ToDecimal(h.Value, System.Globalization.CultureInfo.InvariantCulture).ToString(System.Globalization.CultureInfo.InvariantCulture) + "m"));
        }

        return Volej("S", [Cislo(prvni), Argument(x.WithoutTrivia()), .. arg]).WithTriviaFrom(n);
    }

    public override SyntaxNode? VisitSwitchStatement(SwitchStatementSyntax n) =>
        n.WithExpression(Sleduj(n.Expression, n.Sections.SelectMany(s => s.Labels))).WithSections(List(n.Sections.Select(s => (SwitchSectionSyntax)Visit(s)!)));

    public override SyntaxNode? VisitSwitchExpression(SwitchExpressionSyntax n) =>
        n.WithGoverningExpression(Sleduj(n.GoverningExpression, n.Arms.Select(a => a.Pattern))).WithArms(SeparatedList(n.Arms.Select(a => (SwitchExpressionArmSyntax)Visit(a)!), n.Arms.GetSeparators()));

    public override SyntaxNode? VisitIsPatternExpression(IsPatternExpressionSyntax n) =>
        n.WithExpression(Sleduj(n.Expression, [n.Pattern])).WithPattern((PatternSyntax)Visit(n.Pattern)!);
}
