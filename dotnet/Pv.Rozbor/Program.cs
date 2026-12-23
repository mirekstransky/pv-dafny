// Strojový rozbor starého kódu v C# (docs/strojova-extrakce.md). Žádná AI.
//
//   Pv.Rozbor strom <zadání.json> <výstup.json>
//       přečte zdrojáky adaptéru a projektů, na které odkazuje, se stejnými volbami
//       překladače jako při sestavení, a zapíše jejich významový strom
//   Pv.Rozbor pokryti <zadání.json> <složka se sestaveným adaptérem> <kam> <mapa.json>
//       přeloží starý kód znovu s počítadlem v každé větvi
//   Pv.Rozbor zkousky <zadání.json> <složka se sestaveným adaptérem> <kam> <mapa.json>
//       totéž a navíc měření u každého porovnání a místa pro vady (PvBeh.cs, Hledani.cs)
//   Pv.Rozbor adapter <zadání.json> <Třída.Metoda> <jméno adaptéru> <výstup.json>
//       napíše adaptér k metodě podle její hlavičky
//   Pv.Rozbor most <adaptér.dll> <plné jméno třídy> <složka s daty> <kultura>
//       spustí starý kód s danou kulturou (desetinná čárka, řazení textů); na vstupu čte po řádcích dotazy v JSON a vrací, co starý kód spočítal
//       ("volej"), nebo jaká data načetl ("data")
using System.Globalization;
using System.Text;

Console.OutputEncoding = new UTF8Encoding(false);
Console.InputEncoding = new UTF8Encoding(false);
if (args.Length == 5 && args[0] == "pokryti") return Pokryti.Zapis(args[1], args[2], args[3], args[4]);
if (args.Length == 5 && args[0] == "zkousky") return Pokryti.Zapis(args[1], args[2], args[3], args[4], zkousky: true);
if (args.Length == 5 && args[0] == "adapter") return TvorbaAdapteru.Zapis(args[1], args[2], args[3], args[4]);
if (args.Length == 3 && args[0] == "strom") return Strom.Zapis(args[1], args[2]);
if (args.Length == 5 && args[0] == "most")
{
    var kultura = CultureInfo.GetCultureInfo(args[4], predefinedOnly: args[4] != "");
    CultureInfo.CurrentCulture = CultureInfo.CurrentUICulture = CultureInfo.DefaultThreadCurrentCulture = CultureInfo.DefaultThreadCurrentUICulture = kultura;
    try { return new Most(args[1], args[2], args[3]).Spust(); }
    catch (Exception e) { Console.Error.WriteLine($"{e.GetBaseException().GetType().Name}: {e.GetBaseException().Message}"); return 1; }
}

Console.Error.WriteLine("Použití: Pv.Rozbor strom <zadání.json> <výstup.json> | pokryti <zadání.json> <knihovny> <kam> <mapa.json> | most <dll> <třída> <data> <kultura>");
return 2;
