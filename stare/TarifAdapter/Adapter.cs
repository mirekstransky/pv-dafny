using StaraKnihovna;

namespace TarifAdapter;

// Adaptér pro rozdílový test (python pv.py rozdil): zavolá starou tarifní
// službu s jednotlivými vstupy. Nic nepočítá; píše ho člověk.
public static class Adapter
{
    private static TarifniSluzba? _sluzba;

    public static void Inicializuj(string slozkaDat) => _sluzba = new TarifniSluzba(new UlozisteDat(slozkaDat));

    public static decimal BruttoPojistne(string produkt, int vek, int doba, int dobaPlaceni, decimal urokProcent, decimal castkaKc) =>
        Vypocti(produkt, vek, doba, dobaPlaceni, urokProcent, castkaKc).RocniBruttoPojistne;

    public static decimal[] Rezervy(string produkt, int vek, int doba, int dobaPlaceni, decimal urokProcent, decimal castkaKc) =>
        Vypocti(produkt, vek, doba, dobaPlaceni, urokProcent, castkaKc).Rezervy;

    private static VysledekVypoctu Vypocti(string produkt, int vek, int doba, int dobaPlaceni, decimal urokProcent, decimal castkaKc) =>
        (_sluzba ?? throw new InvalidOperationException("Adaptér není inicializovaný.")).Vypocti(new ZadostOVypocet
        {
            KodProduktu = produkt,
            VstupniVek = vek,
            PojistnaDoba = doba,
            DobaPlaceni = dobaPlaceni,
            TechnickaUrokovaMira = urokProcent,
            PojistnaCastka = castkaKc,
        });
}
