// Strojový rozbor starého kódu v C# (docs/strojova-extrakce.md). Žádná AI.
//
//   Pv.Rozbor strom <projekt adaptéru .csproj> <výstup.json>
//       přečte zdrojáky adaptéru a projektů, na které odkazuje, a zapíše jejich
//       významový strom (typy, konstanty a převody určuje překladač C#)
//   Pv.Rozbor most <adaptér.dll> <plné jméno třídy> <složka s daty>
//       na vstupu čte po řádcích dotazy v JSON a vrací, co starý kód spočítal
//       ("volej"), nebo jaká data načetl ("data")
using System.Text;

Console.OutputEncoding = new UTF8Encoding(false);
Console.InputEncoding = new UTF8Encoding(false);
if (args.Length == 3 && args[0] == "strom") return Strom.Zapis(args[1], args[2]);
if (args.Length == 4 && args[0] == "most") return new Most(args[1], args[2], args[3]).Spust();
Console.Error.WriteLine("Použití: Pv.Rozbor strom <projekt.csproj> <výstup.json> | most <dll> <třída> <data>");
return 2;
