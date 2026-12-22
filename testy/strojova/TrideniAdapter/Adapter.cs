using Trideni;

namespace TrideniAdapter;

public static class Adapter
{
    public static decimal Bonus(decimal vkladKc) => new Bonus().Vypocti(vkladKc);
}
