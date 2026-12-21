using System.Globalization;
using StaraKnihovna;

// Spuštění staré tarifní služby z příkazové řádky.
//   dotnet run --project stare/Spust -- <složka s daty> <produkt> <věk> <doba> <doba placení> <úrok %> <pojistná částka>
// Čísla s desetinnou tečkou. Vypíše brutto pojistné a rezervu pro každý rok.
if (args.Length != 7)
{
    Console.Error.WriteLine("Použití: <složka s daty> <produkt> <věk> <doba> <doba placení> <úrok %> <pojistná částka>");
    return 2;
}
var ci = CultureInfo.InvariantCulture;
var sluzba = new TarifniSluzba(new UlozisteDat(args[0]));
try
{
    var vysledek = sluzba.Vypocti(new ZadostOVypocet
    {
        KodProduktu = args[1],
        VstupniVek = int.Parse(args[2], ci),
        PojistnaDoba = int.Parse(args[3], ci),
        DobaPlaceni = int.Parse(args[4], ci),
        TechnickaUrokovaMira = decimal.Parse(args[5], ci),
        PojistnaCastka = decimal.Parse(args[6], ci),
    });
    Console.WriteLine("brutto " + vysledek.RocniBruttoPojistne.ToString("0.00", ci));
    for (int t = 0; t < vysledek.Rezervy.Length; t++)
        Console.WriteLine("rezerva " + t + " " + vysledek.Rezervy[t].ToString("0.00", ci));
    return 0;
}
catch (Exception e) when (e is ArgumentException or KeyNotFoundException)
{
    Console.WriteLine("CHYBA " + e.GetType().Name + ": " + e.Message);
    return 1;
}
