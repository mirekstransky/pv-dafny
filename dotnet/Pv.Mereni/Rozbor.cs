using System.Text.RegularExpressions;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

/// <summary>
/// Najde v metodě zápisy, na kterých strojová extrakce může skončit. Kód jen čte; nepřekládá ho ani nespouští.
/// Které zápisy stroj umí, rozhoduje pvlib/extrakce/mereni.py; jména začínající „info:“ jsou jen pro přehled.
/// </summary>
internal sealed class Analyzer
{
    private readonly CSharpCompilation comp;
    private readonly Dictionary<ISymbol, HashSet<ISymbol>> impl = new(SymbolEqualityComparer.Default);

    public Analyzer(CSharpCompilation c, List<SyntaxTree> trees)
    {
        comp = c;
        foreach (var t in trees)
        {
            var m = c.GetSemanticModel(t);
            foreach (var td in t.GetRoot().DescendantNodes().OfType<TypeDeclarationSyntax>())
            {
                if (m.GetDeclaredSymbol(td) is not INamedTypeSymbol s || s.TypeKind == TypeKind.Interface || s.IsAbstract) continue;
                foreach (var im in s.AllInterfaces.SelectMany(i => i.GetMembers()))
                    if (s.FindImplementationForInterfaceMember(im) is { } x) Add(im.OriginalDefinition, x.OriginalDefinition);
                for (var p = s; p is not null; p = p.BaseType)
                    foreach (var mm in p.GetMembers().Where(z => z.IsOverride))
                        for (var o = Over(mm); o is not null; o = Over(o)) Add(o.OriginalDefinition, mm.OriginalDefinition);
            }
        }
    }
    private static ISymbol? Over(ISymbol s) => s switch { IMethodSymbol m => m.OverriddenMethod, IPropertySymbol p => p.OverriddenProperty, _ => null };
    private void Add(ISymbol k, ISymbol v) { if (!impl.TryGetValue(k, out var h)) impl[k] = h = new(SymbolEqualityComparer.Default); h.Add(v); }

    public static SyntaxNode? Body(SyntaxNode n) => n switch
    {
        BaseMethodDeclarationSyntax m => (SyntaxNode?)m.Body ?? m.ExpressionBody?.Expression,
        LocalFunctionStatementSyntax l => (SyntaxNode?)l.Body ?? l.ExpressionBody?.Expression,
        _ => null,
    };

    public bool ResultType(ITypeSymbol t)
    {
        if (t is INamedTypeSymbol n && n.Name is "Task" or "ValueTask" or "Nullable" && n.TypeArguments.Length == 1) t = n.TypeArguments[0];
        if (t.SpecialType is SpecialType.System_Decimal or SpecialType.System_Double or SpecialType.System_Single) return true;
        if (t.SpecialType != SpecialType.None) return false;
        if (t is IArrayTypeSymbol) return true;
        if (t.TypeKind is TypeKind.Enum or TypeKind.Delegate or TypeKind.TypeParameter) return false;
        return t.Name is not ("Task" or "ValueTask" or "Void" or "DateTime" or "DateOnly" or "Guid" or "TimeSpan");
    }

    private static bool Num(ITypeSymbol? t)
    {
        if (t is INamedTypeSymbol { Name: "Nullable" } n) t = n.TypeArguments[0];
        return t is not null && t.SpecialType is >= SpecialType.System_SByte and <= SpecialType.System_Double;
    }

    public int Arith(SyntaxNode body, SemanticModel m)
    {
        int c = 0;
        foreach (var x in body.DescendantNodesAndSelf())
        {
            if (x is BinaryExpressionSyntax b && (b.Kind() is SyntaxKind.AddExpression or SyntaxKind.SubtractExpression or SyntaxKind.MultiplyExpression or SyntaxKind.DivideExpression or SyntaxKind.ModuloExpression) && Num(m.GetTypeInfo(b).Type)) c++;
            else if (x is AssignmentExpressionSyntax a && (a.Kind() is SyntaxKind.AddAssignmentExpression or SyntaxKind.SubtractAssignmentExpression or SyntaxKind.MultiplyAssignmentExpression or SyntaxKind.DivideAssignmentExpression or SyntaxKind.ModuloAssignmentExpression) && Num(m.GetTypeInfo(a.Left).Type)) c++;
            else if (x is InvocationExpressionSyntax { Expression: MemberAccessExpressionSyntax { Expression: var r } } && r.ToString() is "Math" or "System.Math" or "MathF") c++;
        }
        return c;
    }

    private static bool IsSource(ISymbol s) => s.OriginalDefinition.DeclaringSyntaxReferences.Length > 0;
    private static ISymbol? Sym(SemanticModel m, SyntaxNode n) { var i = m.GetSymbolInfo(n); return i.Symbol ?? i.CandidateSymbols.FirstOrDefault(); }

    public IEnumerable<IMethodSymbol> Callees(SyntaxNode node, SemanticModel m)
    {
        var body = Body(node)!;
        foreach (var x in body.DescendantNodesAndSelf())
        {
            ISymbol? s = x switch
            {
                InvocationExpressionSyntax or BaseObjectCreationExpressionSyntax => Sym(m, x),
                IdentifierNameSyntax or MemberAccessExpressionSyntax => Sym(m, x) as IPropertySymbol,
                _ => null,
            };
            if (s is IPropertySymbol p) s = p.GetMethod;
            if (s is not IMethodSymbol ms) continue;
            ms = (ms.ReducedFrom ?? ms).OriginalDefinition;
            if (impl.TryGetValue(ms, out var h)) { if (h.Count == 1 && h.First() is IMethodSymbol one) ms = one; else continue; }
            if (IsSource(ms) && !ms.IsImplicitlyDeclared) yield return ms;
        }
    }

    private static readonly HashSet<string> Linq = new() { "Range", "Empty", "ToArray", "ToList", "Count", "Contains", "Where", "Select", "Sum", "Max", "Min", "Any", "All", "First", "FirstOrDefault", "Single", "SingleOrDefault", "Last", "LastOrDefault", "Skip", "Take", "TakeWhile", "ElementAt", "ElementAtOrDefault", "MaxBy", "MinBy", "Average" };
    private static readonly HashSet<string> MathOk = new() { "Round", "Floor", "Ceiling", "Truncate", "Min", "Max", "Abs", "Sign", "Pow", "Exp", "Log", "Sqrt", "Clamp" };

    public List<(string f, int line, string detail)> Features(IMethodSymbol sym, SyntaxNode node, SemanticModel m)
    {
        var res = new List<(string, int, string)>();
        var body = Body(node)!;
        void F(string f, SyntaxNode at, string? d = null)
        {
            var s = d ?? at.ToString();
            s = Regex.Replace(s, @"\s+", " ");
            res.Add((f, at.GetLocation().GetLineSpan().StartLinePosition.Line + 1, s.Length > 90 ? s[..90] : s));
        }
        foreach (var p in sym.Parameters)
        {
            var t = p.Type.ToDisplayString().TrimEnd('?');
            if (t is "System.DateTime" or "System.DateOnly" or "System.DateTimeOffset") F("date_input", node, p.ToDisplayString());
            if (p.Type.TypeKind == TypeKind.Delegate || Regex.IsMatch(t, @"^(System\.)?(Func|Action)<")) F("delegate", node, "delegate parameter " + p.Name);
            if (p.RefKind is RefKind.Out or RefKind.Ref) F("info:out_ref_param", node, p.Name);
        }
        if (sym.IsAsync) F("async", node, "async method");
        if (sym.IsGenericMethod || sym.ContainingType?.IsGenericType == true) F("info:generic", node, sym.Name);
        if (sym.ReturnType.IsTupleType) F("info:tuple_return", node, sym.Name);

        // text inside throw / nameof / interpolation is never evaluated by the tool
        bool Skip(SyntaxNode n) => n is ThrowStatementSyntax or ThrowExpressionSyntax or InterpolatedStringExpressionSyntax or AttributeListSyntax
            || n is InvocationExpressionSyntax { Expression: IdentifierNameSyntax { Identifier.Text: "nameof" } } || (n is LocalFunctionStatementSyntax && n != node);
        foreach (var x in body.DescendantNodesAndSelf(n => !Skip(n)))
        {
            switch (x)
            {
                case TryStatementSyntax: F("try_catch", x, "try/catch/finally"); break;
                case ThrowStatementSyntax or ThrowExpressionSyntax: F("info:throw", x); break;
                case InterpolatedStringExpressionSyntax: F("info:interpolation", x); break;
                case UsingStatementSyntax: F("using_dispose", x, "using statement"); break;
                case LocalDeclarationStatementSyntax ld when ld.UsingKeyword.Text == "using": F("using_dispose", x); break;
                case YieldStatementSyntax: F("yield", x); break;
                case GotoStatementSyntax: F("goto", x); break;
                case AwaitExpressionSyntax: F("async", x); break;
                case UnsafeStatementSyntax or FixedStatementSyntax or StackAllocArrayCreationExpressionSyntax or PointerTypeSyntax: F("unsafe_span", x); break;
                case CheckedStatementSyntax or CheckedExpressionSyntax: F("info:checked", x); break;
                case WithExpressionSyntax: F("with_expr", x); break;
                case AnonymousObjectCreationExpressionSyntax: F("anonymous_type", x); break;
                case CollectionExpressionSyntax or RangeExpressionSyntax: F("index_range_collexpr", x); break;
                case PrefixUnaryExpressionSyntax u when u.IsKind(SyntaxKind.IndexExpression): F("index_range_collexpr", x); break;
                case PrefixUnaryExpressionSyntax u when u.IsKind(SyntaxKind.BitwiseNotExpression): F("bit_ops", x); break;
                case BinaryExpressionSyntax b when (b.Kind() is SyntaxKind.LeftShiftExpression or SyntaxKind.RightShiftExpression or SyntaxKind.ExclusiveOrExpression)
                        || (b.Kind() is SyntaxKind.BitwiseAndExpression or SyntaxKind.BitwiseOrExpression && Num(m.GetTypeInfo(b).Type)): F("bit_ops", x); break;
                case BinaryExpressionSyntax b when m.GetSymbolInfo(b).Symbol is IMethodSymbol { MethodKind: MethodKind.UserDefinedOperator } op
                        && !b.Left.IsKind(SyntaxKind.NullLiteralExpression) && !b.Right.IsKind(SyntaxKind.NullLiteralExpression)
                        && op.ContainingType.SpecialType == SpecialType.None && op.ContainingType.Name is not ("DateTime" or "DateOnly" or "TimeSpan" or "DateTimeOffset" or "Type"): F("operator_overload", x); break;
                case BinaryExpressionSyntax b when b.IsKind(SyntaxKind.IsExpression) || b.IsKind(SyntaxKind.AsExpression): F("type_test_cast", x); break;
                case DeclarationPatternSyntax or TypePatternSyntax: F("type_test_cast", x); break;
                case ListPatternSyntax: F("index_range_collexpr", x); break;
                case QueryExpressionSyntax q:
                    if (q.Body.Clauses.Any(c => c is OrderByClauseSyntax)) F("sorting_text", x, "query orderby");
                    if (q.Body.SelectOrGroup is GroupClauseSyntax) F("linq_groupby", x, "query group by");
                    if (q.Body.Clauses.Any(c => c is JoinClauseSyntax or LetClauseSyntax or FromClauseSyntax) || q.Body.Continuation is not null) F("linq_other", x, "query join/let/multiple from");
                    break;
                case ArrayTypeSyntax at when at.RankSpecifiers.Any(r => r.Rank > 1): F("array_2d", x); break;
                case ElementAccessExpressionSyntax ea:
                {
                    var rt = m.GetTypeInfo(ea.Expression).Type;
                    if (rt is IArrayTypeSymbol { Rank: > 1 } || ea.ArgumentList.Arguments.Count > 1) F("array_2d", x);
                    else if (rt?.SpecialType == SpecialType.System_String) F("info:string_index", x);
                    else if (Sym(m, ea) is IPropertySymbol { IsIndexer: true } ix && IsSource(ix)) F("custom_indexer", x);
                    else if (rt?.Name.EndsWith("Dictionary") == true && ea.Parent is AssignmentExpressionSyntax asg && asg.Left == ea) F("dict_fill", x);
                    break;
                }
                case AssignmentExpressionSyntax asg:
                {
                    if (asg.Kind() is SyntaxKind.AddAssignmentExpression && m.GetTypeInfo(asg.Left).Type?.SpecialType == SpecialType.System_String) F("string_ops", x);
                    if (asg.Parent is InitializerExpressionSyntax) break;
                    var target = asg.Left is ElementAccessExpressionSyntax e2 ? e2.Expression : asg.Left;
                    if (Sym(m, target) is IFieldSymbol or IPropertySymbol && Sym(m, target) is { } ts)
                    {
                        if (ts.IsStatic) F("static_state_write", x);
                        else if (target is IdentifierNameSyntax || target is MemberAccessExpressionSyntax { Expression: ThisExpressionSyntax }) F("info:instance_field_write", x);
                    }
                    if (asg.IsKind(SyntaxKind.CoalesceAssignmentExpression)) F("coalesce_assign", x);
                    break;
                }
                case BaseObjectCreationExpressionSyntax oc:
                {
                    var t = m.GetTypeInfo(oc).Type;
                    if (t is null || t.TypeKind == TypeKind.Error) { F("external_dependency", x); break; }
                    if (IsSource(t)) { break; }
                    var n = t.Name;
                    var full = t.ToDisplayString();
                    if (t.TypeKind == TypeKind.TypeParameter || n.EndsWith("Exception")) break;
                    if (n == "List") { if (oc.ArgumentList?.Arguments.Any(a => !Num(m.GetTypeInfo(a.Expression).Type)) == true) F("collection_ops", x, "new List(existing)"); }
                    else if (n is "Dictionary" or "SortedDictionary" or "SortedList") { if (oc.Initializer is not null || n != "Dictionary") F("dict_fill", x); }
                    else if (n is "DateTime" or "DateOnly") { if (oc.ArgumentList?.Arguments.Count != 3) F("date_api", x); }
                    else if (n == "TimeSpan") F("date_api", x);
                    else if (n is "StringBuilder") F("string_ops", x, "new StringBuilder");
                    else if (n is "HashSet" or "Queue" or "Stack" or "LinkedList" or "SortedSet" or "ConcurrentDictionary" or "ConcurrentBag" or "ReadOnlyCollection") F("collection_ops", x);
                    else if (t.TypeKind == TypeKind.Delegate) F("delegate", x);
                    else if (n is "Nullable" or "KeyValuePair" or "Tuple" or "ValueTuple") F("other_library_call", x);
                    else F(Io(full) ? "io_db" : "other_library_call", x);
                    break;
                }
                case InvocationExpressionSyntax inv: Invocation(inv, m, F); break;
                case MemberAccessExpressionSyntax ma when !(ma.Parent is InvocationExpressionSyntax p && p.Expression == ma): Member(ma, m, F); break;
                case IdentifierNameSyntax idn when idn.Parent is not (MemberAccessExpressionSyntax or QualifiedNameSyntax) && Sym(m, idn) is IPropertySymbol ps && IsSource(ps):
                    Dispatch(ps, idn, F); break;
            }
        }
        var self = sym.OriginalDefinition;
        if (body.DescendantNodesAndSelf().OfType<InvocationExpressionSyntax>().FirstOrDefault(i => SymbolEqualityComparer.Default.Equals(m.GetSymbolInfo(i).Symbol?.OriginalDefinition, self)) is { } rec) F("recursion", rec);
        if (body.DescendantNodes().Any(n => n is WithExpressionSyntax or BaseObjectCreationExpressionSyntax && n.Ancestors().TakeWhile(q => q != body).Any(q => q is ForStatementSyntax or ForEachStatementSyntax or WhileStatementSyntax or DoStatementSyntax) && m.GetTypeInfo(n).Type is { } tt && IsSource(tt)))
            F("info:object_built_in_loop", node, "object created in loop");
        if (body.DescendantNodes().OfType<InvocationExpressionSyntax>().Any(i => i.Expression is MemberAccessExpressionSyntax { Name.Identifier.Text: "AddMonths" or "AddYears" } && i.Ancestors().TakeWhile(q => q != body).Any(q => q is ForStatementSyntax or ForEachStatementSyntax or WhileStatementSyntax or DoStatementSyntax)))
            F("info:addmonths_in_loop", node, "AddMonths/AddYears in loop");
        return res;
    }

    private static bool Io(string full) => Regex.IsMatch(full, @"^System\.(IO|Net|Data|Diagnostics\.Process|Environment|Console|Configuration)\b");
    private static readonly Regex DataAccess = new(@"(Repository|DbContext|DataContext|DbSet|HttpClient|IDbConnection|UnitOfWork|\bDao\b|Dao$|Manager\.Get|SaveChanges)");

    private void Dispatch(ISymbol s, SyntaxNode at, Action<string, SyntaxNode, string?> F)
    {
        s = s.OriginalDefinition;
        if (!(s.ContainingType?.TypeKind == TypeKind.Interface || s.IsVirtual || s.IsAbstract || s.IsOverride)) return;
        F("info:virtual_or_interface", at, null);
        var n = impl.TryGetValue(s, out var h) ? h.Count : 0;
        if (s.ContainingType!.TypeKind == TypeKind.Interface || s.IsAbstract) { if (n >= 2) F("polymorphism", at, null); else if (n == 0) F("external_dependency", at, "interface/abstract member with no implementation in repo"); }
        else if (s.IsVirtual && n >= 1 && h!.Any(z => !SymbolEqualityComparer.Default.Equals(z, s))) F("polymorphism", at, null);
    }

    private void Invocation(InvocationExpressionSyntax inv, SemanticModel m, Action<string, SyntaxNode, string?> F)
    {
        if (inv.Expression is IdentifierNameSyntax { Identifier.Text: "nameof" }) return;
        var info = m.GetSymbolInfo(inv);
        var ms = (info.Symbol ?? info.CandidateSymbols.FirstOrDefault()) as IMethodSymbol;
        var text = inv.Expression.ToString();
        var recv = (inv.Expression as MemberAccessExpressionSyntax)?.Expression;
        var recvType = recv is null ? null : m.GetTypeInfo(recv).Type;
        var nm = (inv.Expression as MemberAccessExpressionSyntax)?.Name.Identifier.Text ?? ms?.Name ?? text;
        if (Regex.IsMatch(recv?.ToString() ?? "", @"(?i)(^|\.)_?(log|logger|trace|debug)$") || recv?.ToString() is "Debug" or "Trace" or "Logger") { F("logging", inv, null); return; }
        if (DataAccess.IsMatch((recvType?.Name ?? "") + " " + text) || (nm.EndsWith("Async") && (ms is null || !IsSource(ms)))) { F("io_db", inv, null); return; }
        if (ms is null) { F("external_dependency", inv, null); return; }
        if (ms.MethodKind == MethodKind.DelegateInvoke) { F("delegate", inv, null); return; }
        ms = ms.ReducedFrom ?? ms;
        if (IsSource(ms)) { Dispatch(ms, inv, F); return; }
        var type = ms.ContainingType?.ToDisplayString() ?? "?";
        var tn = ms.ContainingType?.Name ?? "?";
        var argc = inv.ArgumentList.Arguments.Count;
        if (ms.ContainingType?.TypeKind == TypeKind.Error) { F("external_dependency", inv, null); return; }
        if (type == "System.Linq.Enumerable" || type == "System.Linq.Queryable" || type == "System.Linq.ParallelEnumerable")
        {
            F("info:linq:" + ms.Name, inv, ms.Name);
            if (ms.Name is "OrderBy" or "OrderByDescending" or "ThenBy" or "ThenByDescending" && !(ms.TypeArguments.Length == 2 && ms.TypeArguments[1].SpecialType == SpecialType.System_String)) F("sorting", inv, null);
            else if (ms.Name is "OrderBy" or "OrderByDescending" or "ThenBy" or "ThenByDescending" or "Order" or "OrderDescending") F("sorting_text", inv, null);
            else if (ms.Name is "GroupBy" or "ToLookup") F("linq_groupby", inv, null);
            else if (ms.Name == "Aggregate") F("linq_aggregate", inv, null);
            else if (!Linq.Contains(ms.Name)) F("linq_other", inv, null);
            else if (inv.ArgumentList.Arguments.Any(a => a.Expression is ParenthesizedLambdaExpressionSyntax { ParameterList.Parameters.Count: 2 })) F("linq_other", inv, "indexed lambda");
            return;
        }
        if (tn is "Math" or "MathF" || ms.ContainingType?.SpecialType is SpecialType.System_Decimal or SpecialType.System_Double or SpecialType.System_Single or SpecialType.System_Int32 or SpecialType.System_Int64)
        {
            F("info:math:" + tn + "." + ms.Name, inv, tn + "." + ms.Name);
            if (tn == "Math" || tn == "MathF") { if (!MathOk.Contains(ms.Name) || (ms.Name == "Log" && argc > 1)) F("math_numeric_func", inv, null); }
            else if (MathOk.Contains(ms.Name) && ms.ContainingType!.SpecialType is SpecialType.System_Decimal or SpecialType.System_Double) { }
            else if (ms.ContainingType!.SpecialType == SpecialType.System_Decimal && ms.Name is "Add" or "Subtract" or "Multiply" or "Divide" or "Negate" or "ToInt32" or "ToDouble") { }
            else if (ms.Name is "Parse" or "TryParse" or "ToString") F("string_ops", inv, null);
            else F("math_numeric_func", inv, null);
            return;
        }
        if (tn == "Convert") { if (ms.Name is not ("ToDecimal" or "ToDouble" or "ToInt32") || argc != 1) F(ms.Name is "ToString" ? "string_ops" : "math_numeric_func", inv, null); return; }
        if (tn is "DateTime" or "DateOnly" or "TimeSpan" or "DateTimeOffset" or "Calendar" or "GregorianCalendar")
        {
            if (!(tn is "DateTime" or "DateOnly" && ms.Name is "DaysInMonth" or "IsLeapYear" or "AddMonths" or "AddYears" or "AddDays" or "CompareTo" or "Subtract" or "Compare" or "Equals" or "FromDateTime" or "ToDateTime")) F("date_api", inv, null);
            return;
        }
        if (ms.ContainingType?.SpecialType == SpecialType.System_String || tn == "StringBuilder")
        {
            if (!(tn != "StringBuilder" && ms.Name is "IsNullOrEmpty" or "IsNullOrWhiteSpace" or "Equals" or "ToUpper" or "ToUpperInvariant" or "ToLower" or "ToLowerInvariant" or "Trim" or "StartsWith" or "EndsWith" or "Contains" or "Split" or "Substring" or "ToString")) F("string_ops", inv, null);
            return;
        }
        if (nm == "ToString") { F("string_ops", inv, null); return; }
        if (type.StartsWith("System.Collections") || tn is "Array")
        {
            var dict = tn.Contains("Dictionary");
            if (dict) { if (ms.Name is "Add" or "TryAdd" or "Remove" or "Clear") F("dict_fill", inv, null); else if (ms.Name is not ("ContainsKey" or "TryGetValue")) F("collection_ops", inv, null); }
            else if (ms.Name is "Sort") F("sorting_text", inv, null);
            else if (!(ms.Name is "Add" or "ToArray" || (tn == "Array" && ms.Name == "Empty"))) F("collection_ops", inv, null);
            return;
        }
        if (tn is "ArgumentNullException" or "ArgumentException" or "ArgumentOutOfRangeException" && ms.Name.StartsWith("ThrowIf")) return;
        if (tn == "Path" && ms.Name == "Combine") return;
        if (Io(type)) { F("io_db", inv, null); return; }
        F("other_library_call", inv, type + "." + ms.Name);
    }

    private void Member(MemberAccessExpressionSyntax ma, SemanticModel m, Action<string, SyntaxNode, string?> F)
    {
        var s = Sym(m, ma);
        var recvType = m.GetTypeInfo(ma.Expression).Type;
        if (s is null)
        {
            if (m.GetSymbolInfo(ma.Expression).Symbol is not INamespaceSymbol) F("external_dependency", ma, null);
            return;
        }
        if (s is INamespaceSymbol or ITypeSymbol or IMethodSymbol) return;
        if (IsSource(s)) { if (s is IPropertySymbol) Dispatch(s, ma, F); return; }
        if (s is IFieldSymbol { HasConstantValue: true }) return;
        var tn = s.ContainingType?.Name ?? "?";
        if (recvType is { IsTupleType: true } || s.ContainingType?.IsTupleType == true) return;
        if (tn is "DateTime" or "DateOnly" or "TimeSpan" or "DateTimeOffset")
        {
            if (!(tn is "DateTime" or "DateOnly" && s.Name is "Year" or "Month" or "Day" or "Date" or "DayOfYear" or "DayOfWeek" or "DayNumber" && !s.IsStatic || tn == "TimeSpan" && s.Name is "Days" or "TotalDays")) F("date_api", ma, null);
            return;
        }
        if (s.Name is "Length" or "Count" or "Value" or "HasValue" or "Key" or "Keys" or "Values") return;
        if (s is IFieldSymbol or IPropertySymbol && s.IsStatic && ((tn is "Decimal" && s.Name is "Zero" or "One") || (tn == "String" && s.Name == "Empty"))) return;
        if (s.ContainingType?.TypeKind == TypeKind.Error) { F("external_dependency", ma, null); return; }
        F(Io(s.ContainingType?.ToDisplayString() ?? "") ? "io_db" : "other_library_call", ma, (s.ContainingType?.ToDisplayString() ?? "") + "." + s.Name);
    }
}
