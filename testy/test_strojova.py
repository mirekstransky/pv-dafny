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
from pvlib.extrakce import doplneni, mereni, preklad, prepis, prikaz, resic, strojova, vykladac, zapis               # noqa: E402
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


class Obraty(unittest.TestCase):
    """Zápisy, na kterých stroj skončil při slepých zkouškách (testy/strojova/Obraty)."""
    SLOZKA = KOREN / "testy" / "strojova" / "Obraty"

    @classmethod
    def setUpClass(cls):
        preklad.sestav(KOREN, najdi("dotnet"), cls.SLOZKA)

    def rozeber(self, metoda):
        return strojova.rozeber(KOREN, najdi("dotnet"), self.SLOZKA, "Obraty.Adapter", DATA, "92-obraty", ["X" + metoda.split("@")[0] + "=" + metoda], hotove=True)

    def test_zapis_projde_a_text_se_precte(self):
        """`rozeber` porovná model se starým kódem; navíc se musí spustit každá větev a přečíst český text."""
        for m in ("Chybejici", "Limit", "Nejstarsi", "PodleCastky", "NejvyssiVek", "NejvicZDospelych", "PraveJeden", "Zhodnoceni", "StavKeDni", "Dvojice", "Doplnene@1",
                  "BezPocatku@1", "SlozenyKlic", "Splatka", "CisloZTextu", "Cifry", "PodlePravidel", "Mocnina"):
            with self.subTest(m):
                r = self.rozeber(m)
                self.assertEqual([b["popis"] for b in r.nespustene if not b.get("duvod")], [])
                self.assertEqual([c for c in r.cteni.values() if not isinstance(c, tuple)], [])

    def test_vycet_prijima_i_cislo(self):
        self.assertIn("přijme kromě názvů", next(n["text"] for n in self.rozeber("Splatka").nalezy if n["druh"] == "vycet-cislo"))

    def test_cemu_nerozumi_to_rekne(self):
        for m in ("Fronta", "JineJmeno", "PocitaDal"):
            with self.subTest(m), self.assertRaisesRegex(strojova.Nerozumi, r"Adapter\.cs, řádek \d+"): self.rozeber(m)


class NeprectenyText(unittest.TestCase):
    """Text, který si nástroj neumí přečíst zpátky, se nevydá: nikdo neví, jestli říká totéž co kód."""
    def test_nevyda_se(self):
        skutecne = strojova.rozeber

        def nejde_precist(*a, **k):
            v = skutecne(*a, **{**k, "hotove": True})
            v.cteni = {jm: "nečitelná věta: „zkouška“" for jm in v.cteni}
            return v
        cil = KOREN / "specifikace" / "93-neprecteny.md"
        with mock.patch.object(strojova, "rozeber", nejde_precist), self.assertRaisesRegex(Chyba, "Neověřený text nevydávám"):
            prikaz.prikaz_rozeber(KOREN, str(NASTAVENI), "93-neprecteny", ["XPoplatek=Poplatek"], str(DATA.relative_to(KOREN)), None, False, False)
        self.assertFalse(cil.exists())


class MistaVPrepisu(unittest.TestCase):
    """Větev, na kterou přepis od AI nesáhl, se pozná i v původním souboru."""
    def test_posun(self):
        rel = "testy/strojova/Trideni/Bonus.cs"
        stary = (KOREN / rel).read_bytes().decode("utf-8-sig")
        radky = stary.replace("\r\n", "\n").split("\n")
        novy = "\n".join(["// nový řádek", *radky[:-3], "// jiný konec"])
        preved = prepis.puvodni_mista(KOREN, rel, novy)
        kus = radky[4]
        self.assertEqual(preved(novy.index(kus) + 2), stary.index(kus) + 2)
        self.assertIsNone(preved(0))
        self.assertIsNone(preved(len(novy) - 1))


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
        with mock.patch.object(strojova, "_resicem", lambda *a: set()), mock.patch.object(strojova.dosah, "spust_vsechny", lambda *a: {}):
            self.assertIn("nevyzkousene", {n["druh"] for n in rozeber("VVzacna=Vzacna").nalezy})
        r = rozeber("VMrtva=Mrtva")
        self.assertIn("řešič Z3 dokázal", next(n["text"] for n in r.nalezy if n["druh"] == "mrtva-vetev"))
        self.assertIn("platí po > castka - 50m", r.poznamky())                 # řekne to i měření v původním kódu

    def test_kazda_vetev_se_spusti_nebo_je_dukaz(self):
        """Význam hodnoty závisí na druhu změny: platné vstupy se hledají pro každý druh. Kam se dojít nedá, k tomu je důvod."""
        r = rozeber("VDruh=PodleDruhu")
        duvody = {b["popis"]: b["duvod"] for b in r.nespustene}
        self.assertEqual(set(duvody), {"platí zmena == null", "platí vek + doba > 75"})
        self.assertIn("plyne to přímo z kódu", duvody["platí zmena == null"])
        self.assertIn("dokázal to řešič Z3", duvody["platí vek + doba > 75"])
        self.assertIn("do ní dojít nedá", r.poznamky())
        self.assertGreater(sum(x[0] == "DOBA" and h is not None for x, _, h in r.vypocty[0].priklady), 1)

    def test_vetev_ktera_se_nenasla(self):
        """Co stroj nenajde ani nevyvrátí, zůstane bez důvodu; pomůže vstup od člověka."""
        r = rozeber("VKontrolni=Kontrolni")
        chybi, _ = doplneni.potvrd(r.nespustene, {})
        self.assertEqual([b["popis"] for b in chybi], ["platí kontrola == 796836"])
        klic = (chybi[0]["soubor"], chybi[0]["radek"], chybi[0]["popis"])
        self.assertEqual(doplneni.potvrd(r.nespustene, {klic: "sleva 50 % se už nenabízí"})[0], [])
        self.assertIn("potvrdil člověk:** sleva 50 % se už nenabízí", r.poznamky())
        self.assertEqual(doplneni.potvrd(r.nespustene, {klic: "x", ("a.cs", 1, "b"): "y"})[1], [("a.cs", 1, "b")])      # zbytečné potvrzení se ohlásí
        with mock.patch.object(strojova, "KRATKY", 3000):
            r = strojova.rozeber(KOREN, najdi("dotnet"), VZORKY, "Vzorky.Adapter", DATA, "90-vzorek", ["VKontrolni=Kontrolni"], hotove=True,
                                 vlastni=("x.csv", ["pojistneKc", "cisloKlienta"], [(2, ["1 000,50", "31337"])]))
        self.assertEqual(r.nespustene, [])
        self.assertIn("z toho 1 zadaných ručně", r.poznamky())
        self.assertIn((["31337", "1000.50"], None, 500.25), [(x, rok, h and float(h)) for x, rok, h in r.vypocty[0].priklady])

    def test_vyklad_se_hlida_proti_pocitadlu(self):
        """Kdyby výklad tvrdil, že se do větve dojít nedá, a starý kód ji spustil, nic se nevydá."""
        puvodni = strojova._vyloz

        def zkaz(*a, **k):
            ven = puvodni(*a, **k)
            for v in ven[0][0]: v.body = {m: [] if m[2] is True else c for m, c in v.body.items()}
            return ven
        with mock.patch.object(strojova, "_vyloz", zkaz), self.assertRaisesRegex(Chyba, "podle výkladu se do větve dojít nedá"): rozeber("VDruh=PodleDruhu")

    def test_vlastni_vstupy(self):
        typy = [("a", "int"), ("b", "decimal"), ("c", "bool"), ("d", "string")]
        self.assertEqual(doplneni.na_vstupy(("x", ["d", "c", "b", "a"], [(2, ["M x", "ano", "1 234,5", "-7"])]), typy), [["-7", "1234.50", "true", "M x"]])
        for sloupce, radek, duvod in ((["a", "b", "c"], [], "první řádek má být"), (["a", "b", "c", "d"], ["1", "2", "ano"], "čekám 4 hodnot"), (["a", "b", "c", "d"], ["1,5", "2", "ano", ""], "celé číslo"),
                                      (["a", "b", "c", "d"], ["1", "2,555", "ano", ""], "dvěma desetinnými"), (["a", "b", "c", "d"], ["1", "2", "možná", ""], "ano, nebo ne")):
            with self.subTest(duvod), self.assertRaisesRegex(Chyba, duvod): doplneni.na_vstupy(("x", sloupce, [(2, radek)]), typy)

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
