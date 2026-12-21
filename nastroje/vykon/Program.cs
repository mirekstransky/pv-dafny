using System.Diagnostics;
using System.Numerics;
using System.Reflection;
using PojistnaMatematika;

// Výkon produkční varianty: veřejná fasáda (s bránou) proti přímému volání dokázané metody (bez brány).
// Spuštění po `python pv.py over`:  dotnet run -c Release --project nastroje/vykon -- . 100000
var koren = args[0];
int n = int.Parse(args[1]);
var tabulka = UmrtnostniTabulka.NactiCsv(Path.Combine(koren, "data/umrtnostni-tabulka-ilustrativni.csv"));
var katalog = KatalogNakladu.NactiCsv(Path.Combine(koren, "data/katalog-nakladu.csv"));
var q = (Dafny.ISequence<BigInteger>)typeof(UmrtnostniTabulka).GetProperty("Hodnoty", BindingFlags.NonPublic | BindingFlags.Instance)!.GetValue(tabulka)!;

var rnd = new Random(20261221);
var smlouvy = new (int vek, int doba, int urokBp, long castkaKc)[n];
for (int i = 0; i < n; i++)
{
    int vek = rnd.Next(18, 66), doba = rnd.Next(5, 31);
    smlouvy[i] = (vek, doba, rnd.Next(0, 9) * 50, rnd.Next(1, 51) * 100_000L);
}

void Mer(string jmeno, Action<(int vek, int doba, int urokBp, long castkaKc)> f)
{
    foreach (var s in smlouvy.Take(200)) f(s);
    var sw = Stopwatch.StartNew();
    foreach (var s in smlouvy) f(s);
    sw.Stop();
    Console.WriteLine($"{jmeno,-58} {n / sw.Elapsed.TotalSeconds,10:F0} /s   {sw.Elapsed.TotalSeconds,6:F1} s");
}

BigInteger kontrola = 0;
Mer("jednorázové pojistné – fasáda s bránou", s =>
    kontrola += (BigInteger)(Kalkulace.JednorazovePojistne(tabulka, s.urokBp / 100m, s.vek, s.doba, s.castkaKc) * 100));
BigInteger kontrola2 = 0;
Mer("jednorázové pojistné – dokázaná metoda přímo", s =>
    kontrola2 += JednorazovePojistne.__default.Vypocti(q, s.urokBp, s.vek, s.doba, s.castkaKc * 100));
Console.WriteLine(kontrola == kontrola2 ? "  shoda součtů: ano" : "  shoda součtů: NE");

Mer("roční pojistné + průběh rezervy – fasáda s bránou", s =>
{
    Kalkulace.RocniPojistne(tabulka, s.urokBp / 100m, s.vek, s.doba, s.castkaKc);
    Kalkulace.PrubehRezervy(tabulka, s.urokBp / 100m, s.vek, s.doba, s.castkaKc);
});
Mer("roční pojistné + průběh rezervy – dokázané metody přímo", s =>
{
    Rezerva.__default.RocniPojistne(q, s.urokBp, s.vek, s.doba, s.castkaKc * 100);
    Rezerva.__default.Prubeh(q, s.urokBp, s.vek, s.doba, s.castkaKc * 100);
});
string produkt = "SMISENE-A";
Mer("brutto pojistné + zillmerovaná rezerva – fasáda s bránou", s =>
{
    int placeni = Math.Max(1, s.doba - 2);
    Kalkulace.BruttoPojistne(tabulka, katalog, produkt, s.urokBp / 100m, s.vek, s.doba, placeni, s.castkaKc);
    Kalkulace.PrubehZillmerovaneRezervy(tabulka, katalog, produkt, s.urokBp / 100m, s.vek, s.doba, placeni, s.castkaKc);
});
