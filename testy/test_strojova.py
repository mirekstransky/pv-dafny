"""Strojová extrakce (pvlib/extrakce): na sadě malých metod v testy/strojova.

Každá metoda zkouší jiný obrat jazyka C#. `rozeber` sám porovnává model se
starým kódem a při jediném rozdílu skončí chybou, takže „prošlo“ znamená nula
rozdílů. Metody, které si pamatují stav, se musí odmítnout.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

KOREN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOREN))

from pvlib import Chyba                                             # noqa: E402
from pvlib.extrakce import mereni, preklad, prikaz, resic, strojova, vykladac, zapis               # noqa: E402
from pvlib.retezec import najdi                                     # noqa: E402

VZORKY = KOREN / "testy" / "strojova" / "Vzorky"
NASTAVENI = KOREN / "testy" / "strojova" / "NastaveniAdapter"
DATA = KOREN / "testy" / "strojova" / "data"


def rozeber(*vypocty, jmeno="90-vzorek"):
    return strojova.rozeber(KOREN, najdi("dotnet"), VZORKY, "Vzorky.Adapter", DATA, jmeno, list(vypocty), hotove=True)


class NastaveniProjektu(unittest.TestCase):
    """Výsledek závisí i na tom, co v kódu není: na nastavení projektu a na jazyku počítače."""
    @classmethod
    def setUpClass(cls):
        preklad.sestav(KOREN, najdi("dotnet"), NASTAVENI)

    def rozeber(self, vypocet, **navic):
        return strojova.rozeber(KOREN, najdi("dotnet"), NASTAVENI, "NastaveniAdapter.Adapter", DATA, "91-nastaveni", [vypocet], hotove=True, **navic)

    def test_cislo_s_desetinnou_carkou(self):
        """Dřív tichá chyba: „1,25“ se bez určené kultury četlo jako 125 a porovnání hlásilo nula rozdílů."""
        r = self.rozeber("XPojistne=Pojistne")
        self.assertIn("| 30 | 1,25 |", r.specifikace())
        self.assertEqual(r.nalezy[0]["druh"], "kultura")
        self.assertIn("s kulturou neutrální", r.nalezy[0]["text"])
        self.assertIn("| 30 | 125 |", self.rozeber("XPojistne=Pojistne", kultura="").specifikace())

    def test_podmineny_preklad(self):
        self.assertIn("větší z(50; vkladKc · 0,015)", self.rozeber("XPoplatek=Poplatek").specifikace())

    def test_preteceni(self):
        """Celé číslo, které se nevejde do svého typu, se spočítá jako ve starém kódu a ohlásí se."""
        for v in ("XHalere=Halere", "XUzke=Uzke"):
            r = self.rozeber(v)
            self.assertIn("přeteče", next(n["text"] for n in r.nalezy if n["druh"] == "preteceni"))
            self.assertGreater(len(r.vypocty[0].rozdily_presnosti), 100)


class Mereni(unittest.TestCase):
    """Příkaz `zmer`: cizí kód jen přečte a souhrn neprozradí jména ani kód."""
    def test_souhrn_ma_jen_pocty(self):
        pred = {c: c.stat().st_mtime_ns for c in VZORKY.rglob("*") if c.is_file()}
        self.assertEqual(mereni.prikaz_zmer(KOREN, [str(VZORKY.parent)]), 0)
        self.assertEqual(pred, {c: c.stat().st_mtime_ns for c in VZORKY.rglob("*") if c.is_file()})
        metody = mereni._tabulka(KOREN / "build" / "mereni" / "methods.csv")
        souhrn = (KOREN / "build" / "mereni" / "souhrn.md").read_text(encoding="utf-8")
        self.assertGreater(len(metody), 5)
        self.assertIn("| počítají v decimal |", souhrn)
        for m in metody: self.assertNotIn(m["name"], souhrn)

    def test_slozka_ktera_neni(self):
        with self.assertRaises(Chyba): mereni.prikaz_zmer(KOREN, ["/tahle/slozka/neni"])


class StrojovaExtrakce(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        preklad.sestav(KOREN, najdi("dotnet"), VZORKY)

    def test_model_souhlasi_se_starym_kodem(self):
        for v in ("Splatka", "Zhodnoceni@1", "DobaSplaceni", "Prirazka", "Souhrn", "Zpetne", "Uver@1", "PrvniRok", "Stara", "Novejsi", "BonusCelkem"):
            with self.subTest(v):
                r = rozeber(f"V{v.split('@')[0]}={v}")
                x = r.vypocty[0]
                self.assertGreater(x.platnych, 100)
                self.assertGreater(len(x.priklady), 5)

    def test_novejsi_csharp(self):
        """async, operátory vlastního typu, třída za rozhraním, datum, with, seznam záznamů, tabulka [,]."""
        for v in ("MPojistne=Pojistne", "MAlikvotni=Alikvotni", "MTarifni=Tarifni"):
            with self.subTest(v):
                r = rozeber(v)
                self.assertGreater(r.vypocty[0].platnych, 100)
                self.assertEqual(r.pokryti[1], [])
        t = rozeber("MAlikvotni=Alikvotni").specifikace()
        self.assertIn("| od rok | `odRok` |", t)
        self.assertIn("odDen > počet dní v měsíci(odRok; odMesic)", t)
        r = rozeber("MZustatky=SporeniZustatky", "MUroky=SporeniUroky")
        self.assertIs(r.vypocty[0].stroj, r.vypocty[1].stroj)

    def test_resic(self):
        """Vzácnou větev řešič najde (jinak by se nevyzkoušela), o mrtvé dokáže, že mrtvá je."""
        r = rozeber("VVzacna=Vzacna")
        self.assertFalse(r.vypocty[0].nepokryte)
        self.assertTrue(any(p[0][1:] in (["31", "37"], ["37", "31"]) for p in r.vypocty[0].priklady))
        with mock.patch.object(strojova, "_resicem", lambda *a: set()):
            self.assertIn("nevyzkousene", {n["druh"] for n in rozeber("VVzacna=Vzacna").nalezy})
        r = rozeber("VMrtva=Mrtva")
        self.assertIn("řešič Z3 dokázal", next(n["text"] for n in r.nalezy if n["druh"] == "mrtva-vetev"))
        self.assertIn("platí po > castka - 50m", r.poznamky())                 # řekne to i měření v původním kódu

    def test_resic_pocita_jako_model(self):
        """Hodnota, kterou má pro vzor zadání řešiče, se musí rovnat přesnému výpočtu."""
        porovnano = []

        def over(res, stroj, potrebne, zaznamy, celkem, zkus):
            for z in [z for z in zaznamy if z["h"] is not None][:20]:
                b = res.beh(z["vstup"])
                self.assertIsNotNone(b)
                ma = [[y.h if isinstance(y, resic.T) else y for y in (h if isinstance(h, list) else [h])] for h in b.vysledky]
                self.assertEqual(ma, res.zlomky.spocti_vse(z["vstup"])[1])
                porovnano.append(z)
            return set()
        with mock.patch.object(strojova, "_resicem", over):
            for v in ("VSplatka=Splatka", "VUver=Uver@1", "VStara=Stara", "MTarifni=Tarifni", "MAlikvotni=Alikvotni"): rozeber(v)
        self.assertEqual(len(porovnano), 100)

    def test_text_se_cte_zpatky(self):
        """Každá věta se musí dát přečíst; když zápis řekne něco jiného než kód, nic se nevydá."""
        for v in ("VDoba=DobaSplaceni", "VPrirazka=Prirazka", "VZpetne=Zpetne", "VPrvniRok=PrvniRok", "VSouhrn=Souhrn"):
            with self.subTest(v): self.assertIsInstance(next(iter(rozeber(v).cteni.values())), tuple)
        with mock.patch.dict(zapis.VZTAH, {">": "≥"}), self.assertRaisesRegex(Chyba, "text specifikace říká něco jiného"): rozeber("VSplatka=Splatka")
        with mock.patch.dict(zapis.REZIM, {"kSude": "polovina směrem od nuly"}), self.assertRaisesRegex(Chyba, "text specifikace říká něco jiného"): rozeber("VSplatka=Splatka")

    def test_prepis_nesmi_pridat_cislo(self):
        original = (KOREN / "testy/strojova/Trideni/Bonus.cs").read_text(encoding="utf-8")
        radek = next(r for r in original.splitlines() if "var pasmo" in r)
        for nahrada, duvod in (("        var pasmo = vklad >= 77m ? Pasma[0] : null;", "77 "), ("        var pasmo = Nic(vklad);", "nejde přeložit")):
            with self.subTest(duvod), self.assertRaisesRegex(Chyba, duvod):
                strojova.rozeber(KOREN, najdi("dotnet"), KOREN / "testy/strojova/TrideniAdapter", "TrideniAdapter.Adapter", DATA, "92-bonus", ["VBonus=Bonus"],
                                 prepisy={"testy/strojova/Trideni/Bonus.cs": original.replace(radek, nahrada)})

    def test_pamet_mezi_volanimi_se_odmitne(self):
        for v in ("SeStavem", "Pamatuje"):
            with self.subTest(v), self.assertRaisesRegex(Chyba, "z předchozího volání"):
                rozeber(f"V{v}={v}")

    def test_ruzne_vystupy_jednoho_vypoctu(self):
        """Společný výpočet se vyloží jednou a ve specifikaci je jeden postup; seznam chyb se přečte jako obyčejné podmínky."""
        r = rozeber("VCelkem=BonusCelkem", "VPoLetech=BonusPoLetech@1")
        self.assertIs(r.vypocty[0].stroj, r.vypocty[1].stroj)
        t = r.specifikace()
        self.assertNotIn("— VCelkem —", t)
        self.assertIn("nejméně 1 včetně, nejvýše 20 včetně", t)
        self.assertIn("nejméně 100 včetně", t)
        self.assertNotIn("nevyzkousene", {n["druh"] for n in r.nalezy})         # i rok s odpovědí „N“ se vyvolal

    def test_dvakrat_totez(self):
        a, b = rozeber("VStara=Stara"), rozeber("VStara=Stara")
        self.assertEqual(a.specifikace(), b.specifikace())
        self.assertEqual(a.poznamky(), b.poznamky())

    def test_chybny_vyklad_se_nezapise(self):
        """Kdyby výklad kód pochopil špatně, porovnání se starým kódem to musí zastavit."""
        with mock.patch.dict(vykladac.VZTAHY, {"GreaterThan": ">="}), self.assertRaisesRegex(Chyba, "dává jiný výsledek"):
            rozeber("VSplatka=Splatka")
        with mock.patch.dict(vykladac.OPERATORY, {"Remainder": "/"}), self.assertRaisesRegex(Chyba, "dává jiný výsledek"):
            rozeber("VZhodnoceni=Zhodnoceni@1")

    def test_obsah_specifikace(self):
        r = rozeber("VSplatka=Splatka")
        t = r.specifikace()
        self.assertIn("nejméně 1200 včetně, nejvýše 500 000 včetně", t)
        self.assertIn("na celé číslo, polovina k sudé číslici", t)
        self.assertIn("| 1 199,99 |", t)
        self.assertIn("ODMÍTNOUT", t)
        druhy = {n["druh"] for n in r.nalezy}
        self.assertLessEqual({"bankerske", "ruzna-zaokrouhleni", "bez-kontroly"}, druhy)
        self.assertIn("double", {n["druh"] for n in rozeber("VZhodnoceni=Zhodnoceni@1").nalezy})
        self.assertIn("pad", {n["druh"] for n in rozeber("VZpetne=Zpetne").nalezy})

    def test_popisy_nemohou_zmenit_vypocet(self):
        r = rozeber("VSplatka=Splatka")
        dobry = 'nazev = "Splátka"\n[vstupy]\nzpusob = "počet splátek"\n[znacky]\nsplatka_1 = "splátka před zaokrouhlením"\n'
        d = prikaz.over_popis(dobry, r, "x")
        t = r.specifikace(d)
        self.assertIn("# 90 – Splátka", t)
        self.assertIn("| počet splátek |", t)
        zaklad = r.specifikace()
        vyrez = lambda s: s[s.index("### Postup"):s.index("Význam značek:") if "Význam značek:" in s else s.index("## Vstupy")]
        self.assertEqual(vyrez(zaklad).strip(), vyrez(t).strip())
        for spatny in ('vzorec = "x"', '[znacky]\nneznama = "x"', 'co_se_pocita = "Výpočet: `X`"', 'nazev = "a | b"',
                       'co_se_pocita = """\n## Vzorec\n"""', '[vstupy]\ncastkaKc = "částka"', "nazev = 5"):
            with self.subTest(spatny), self.assertRaises(Chyba):
                prikaz.over_popis(spatny, r, "x")
        prikaz.over_popis(prikaz.sablona_popisu(r), r, "šablona")


if __name__ == "__main__":
    unittest.main()
