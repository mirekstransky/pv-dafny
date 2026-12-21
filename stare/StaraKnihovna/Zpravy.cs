namespace StaraKnihovna;

/// <summary>Žádost o výpočet tarifu (přichází z provozního systému).</summary>
public sealed class ZadostOVypocet
{
    public string KodProduktu { get; set; } = "";
    public int VstupniVek { get; set; }
    public int PojistnaDoba { get; set; }
    public int DobaPlaceni { get; set; }
    /// <summary>Technická úroková míra v procentech, např. 2,5.</summary>
    public decimal TechnickaUrokovaMira { get; set; }
    public decimal PojistnaCastka { get; set; }
}

public sealed class VysledekVypoctu
{
    public decimal RocniBruttoPojistne { get; set; }
    /// <summary>Rezerva ke konci roku 0 až PojistnaDoba.</summary>
    public decimal[] Rezervy { get; set; } = Array.Empty<decimal>();
}
