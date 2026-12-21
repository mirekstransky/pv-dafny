"""Manifest rozhraní: pevný tvar, do kterého nejde napsat prázdná záruka."""
import unittest

from pvlib import Chyba
from pvlib.rozhrani import _vypocet

FORMALNI = {"XSpec": "formalni/X.dfy", "Zaklady": "formalni/Zaklady.dfy"}
IMPL = {"X": "implementace/X.dfy"}

DOBRY = {
    "jmeno": "Vypocet",
    "metoda": "X.Vypocti",
    "platny_vstup": "XSpec.PlatnyVstup(a, b)",
    "zaruka": "vysledek == XSpec.Halere(a, b)",
    "vysledek": "kc",
    "parametry": [
        {"jmeno": "a", "druh": "kc", "sloupec": "částka Kč"},
        {"jmeno": "b", "druh": "nat", "sloupec": "doba"},
    ],
}


def nacti(**zmeny):
    data = {**DOBRY, **zmeny}
    data = {k: v for k, v in data.items() if v is not None}
    return _vypocet("test", data, "X.toml", "01-x.md", FORMALNI, IMPL, {})


class Tvar(unittest.TestCase):
    def test_dobry_projde(self):
        v = nacti()
        self.assertEqual((v.tvar, v.zaruka), ("funkce", ("XSpec", "Halere", ["a", "b"])))

    def test_predikat_a_rada(self):
        self.assertEqual(nacti(zaruka="XSpec.JeVysledek(a, vysledek, b)").tvar, "predikat")
        v = nacti(zaruka="vysledek[i] == XSpec.Prvek(a, b, i)", delka="b + 1", vysledek="rada-kc")
        self.assertEqual((v.tvar, v.delka), ("rada", ("b", 1)))

    def odmitne(self, kus, **zmeny):
        with self.assertRaises(Chyba) as zachyceno:
            nacti(**zmeny)
        self.assertIn(kus, str(zachyceno.exception))

    def test_zaruka_nesmi_byt_volny_vyraz(self):
        for text in ("true", "vysledek == vysledek", "vysledek >= 0", "vysledek == 0",
                     "vysledek == XSpec.Halere(a, b) || true", "XSpec.P(a, b, vysledek) ==> true"):
            self.odmitne("zaruka", zaruka=text)

    def test_zaruka_jen_z_formalni_specifikace(self):
        self.odmitne("není ve formalni/", zaruka="vysledek == X.Cokoli(a, b)")
        self.odmitne("není ve formalni/", platny_vstup="X.Vzdy(a, b)")

    def test_vsechny_parametry_prave_jednou(self):
        self.odmitne("argumenty", zaruka="vysledek == XSpec.Halere(a)")
        self.odmitne("argumenty", zaruka="vysledek == XSpec.Halere(a, a)")
        self.odmitne("argumenty", platny_vstup="XSpec.PlatnyVstup(a)")
        self.odmitne("argumenty", zaruka="XSpec.P(a, b)")

    def test_vlastnosti(self):
        v = nacti(vlastnosti="XSpec.Vlastnosti(a, b, vysledek)")
        self.assertEqual(v.vlastnosti, ("XSpec", "Vlastnosti", ["a", "b", "vysledek"]))
        self.odmitne("není ve formalni/", vlastnosti="X.Vlastnosti(a, b, vysledek)")
        self.odmitne("argumenty", vlastnosti="XSpec.Vlastnosti(a, b)")
        self.odmitne("vlastnosti", vlastnosti="true")

    def test_popis_nesmi_nest_konec_radku_ani_znacky(self):
        nacti(popis="Roční netto pojistné (specifikace 02), 5 % – zkouška")
        for popis in ("a\rb", "a\nb", "a\u2028b", "a\u0085b", "</summary>", "a\tb", "x" * 201, "a\"b", "a\\b"):
            self.odmitne("popis", popis=popis)

    def test_metoda_jen_z_implementace(self):
        self.odmitne("není v implementace/", metoda="XSpec.Vypocti")

    def test_nezname_polozky(self):
        self.odmitne("neznámé položky", bezKontroly=True)
        self.odmitne("neznámé položky", parametry=[{"jmeno": "a", "druh": "kc", "sloupec": "x", "typ": "bool"}])

    def test_jmena_parametru(self):
        for jmeno in ("vysledek", "i", "branaOk", "Velke", "s_podtrzitkem"):
            self.odmitne("jméno parametru", parametry=[{"jmeno": jmeno, "druh": "kc", "sloupec": "x"}])

    def test_kody_vysledku(self):
        self.odmitne("kód výsledku", vysledek={"typ": "XSpec.V", "kody": {"Nelze": "nelze"}})
        self.odmitne("z formalni/", vysledek={"typ": "X.V", "kody": {"Nelze": "NELZE"}})
        self.odmitne("vyžaduje záruku", zaruka="XSpec.P(a, b, vysledek)",
                     vysledek={"typ": "XSpec.V", "kody": {"Nelze": "NELZE"}})


if __name__ == "__main__":
    unittest.main()
