namespace Vzorky;

public static class Adapter
{
    private static Sluzba? _s;
    private static clsStara? _stara;
    private static Moderni? _moderni;

    public static void Inicializuj(string slozka)
    {
        _s = new Sluzba(new Sazebnik(slozka));
        _stara = new clsStara(slozka);
        _moderni = new Moderni(new SazebnikZeSouboru(new Sazebnik(slozka)));
    }

    public static decimal Splatka(decimal castkaKc, int zpusob, bool kurak, int doba) =>
        _s!.Splatka(new Zadost { Castka = castkaKc, Zpusob = (Zpusob)zpusob, Kurak = kurak, Doba = doba }).Castka;
    public static decimal[] Zhodnoceni(int pocatek, int let, decimal tumProcent, decimal vkladKc) => _s!.Zhodnoceni(pocatek, let, tumProcent, vkladKc).ToArray();
    public static decimal DobaSplaceni(decimal dluhKc, decimal splatkaKc, decimal urokProcent) => _s!.DobaSplaceni(dluhKc, splatkaKc, urokProcent);
    public static decimal Prirazka(string kod, int vek, int skupina, decimal castkaKc) => _s!.Prirazka(kod, vek, skupina, castkaKc);
    public static decimal Souhrn(int a, int b, decimal c) => _s!.Souhrn(a, b, c);
    public static decimal Zpetne(int n, int d) => _s!.Zpetne(n, d);
    public static decimal[] Uver(decimal castkaKc, int doba) => _s!.Uver(castkaKc, doba);
    public static decimal PrvniRok(decimal castkaKc, decimal mezKc) => _s!.PrvniRok(castkaKc, mezKc);
    public static decimal Stara(string tarif, int vek, int rokOd, int mesicOd, int rokDo, int mesicDo, decimal castkaKc)
    {
        decimal h = 0;
        var kod = _stara!.Vypocet(tarif, vek, rokOd, mesicOd, rokDo, mesicDo, castkaKc, ref h);
        if (kod != 0) throw new ArgumentException("chyba " + kod);
        return h;
    }

    public static decimal Novejsi(string tarif, int vek, decimal castkaKc, int den) => _stara!.Novejsi(tarif, vek, castkaKc, den);
    public static decimal BonusCelkem(string odpovedi, int roky, decimal vkladKc) => new Bonusy().Spocti(odpovedi, roky, vkladKc).Celkem;
    public static decimal[] BonusPoLetech(string odpovedi, int roky, decimal vkladKc) => new Bonusy().Spocti(odpovedi, roky, vkladKc).PoLetech;
    public static decimal Pojistne(string kod, int vek, decimal castkaKc) => (decimal)_moderni!.PojistneAsync(kod, vek, castkaKc).GetAwaiter().GetResult();
    public static decimal Alikvotni(DateTime od, DateOnly konec, decimal rocniKc) => _moderni!.Alikvotni(od, konec, rocniKc);
    public static decimal Tarifni(string kod, int vek, int trida, decimal zakladKc) => _moderni!.Tarifni(kod, vek, trida, zakladKc);
    public static decimal[] SporeniZustatky(decimal vkladKc, int mesicu, decimal urokProcent) => _moderni!.Sporeni(vkladKc, mesicu, urokProcent).Select(p => p.Zustatek).ToArray();
    public static decimal[] SporeniUroky(decimal vkladKc, int mesicu, decimal urokProcent) => _moderni!.Sporeni(vkladKc, mesicu, urokProcent).Select(p => p.Urok).ToArray();
    public static decimal Vzacna(decimal castkaKc, int vek, int doba) => Resitelne.Vzacna(castkaKc, vek, doba);
    public static decimal Mrtva(decimal castkaKc, int vek) => Resitelne.Mrtva(castkaKc, vek);
    public static decimal Pamatuje(decimal x) => _stara!.Pamatuje(x);
    public static decimal SeStavem(decimal x) => _s!.SeStavem(x);

    // větve, které se hledají cíleně, dokazují, nebo je musí dodat člověk
    public static decimal PodleDruhu(string druh, decimal hodnota, int vek, int doba, decimal castkaKc) => new Vetve().Pojistne(new(druh, hodnota), vek, doba, castkaKc);
    public static decimal Kontrolni(int cisloKlienta, decimal pojistneKc) => new Vetve().Sleva(cisloKlienta, pojistneKc);
}
