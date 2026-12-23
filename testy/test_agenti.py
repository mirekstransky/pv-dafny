"""Příkazy cesty B, které pouštějí agenta: co se z jeho kopie převezme a co ne.
Agent je falešný (falesny_agent.py), Dafny není potřeba; .NET jen pro strojovou extrakci."""
from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

from testy.test_odolnost import KOREN, PRACOVISTE, zkopiruj_zaklad

FALESNY = KOREN / "testy" / "falesny_agent.py"
SPEC10 = "specifikace/10-tarif-brutto-a-rezerva.md"


class PrikazyCestyB(unittest.TestCase):
    def setUp(self):
        self.zaklad = PRACOVISTE / "agenti"
        zkopiruj_zaklad(self.zaklad)

    def pv(self, rezim: str, *argumenty: str) -> tuple[int, str]:
        beh = subprocess.run([sys.executable, "pv.py", *argumenty], cwd=self.zaklad, capture_output=True, text=True,
                             encoding="utf-8", errors="replace",
                             env={**os.environ, "PYTHONIOENCODING": "utf-8",
                                  "PV_AGENT": f'"{sys.executable}" "{FALESNY}" {rezim}'})
        return beh.returncode, beh.stdout + beh.stderr

    def extrahuj(self, rezim: str, jako: str = "91-zkouska", vypocet: str = "Zkouska"):
        return self.pv(rezim, "extrahuj", "stare/StaraKnihovna/TarifniSluzba.cs", "--metoda", "TarifniSluzba.Vypocti",
                       "--jako", jako, "--vypocet", vypocet)

    def test_extrakce_prevezme_specifikaci_a_poznamky(self):
        navrat, vystup = self.extrahuj("extrakce")
        self.assertEqual(navrat, 0, vystup)
        self.assertTrue((self.zaklad / "specifikace/91-zkouska.md").is_file())
        self.assertTrue((self.zaklad / "extrakce/91-zkouska-poznamky.md").is_file())

    def test_extrakce_neprevezme_nic_kdyz_neco_nesedi(self):
        for rezim, duvod in (("extrakce-zasah", "pv.py"), ("extrakce-bez-poznamek", "neodevzdal"),
                             ("extrakce-jiny", "má pro Jiny"), ("nic", "neodevzdal"), ("pad", "návratovým kódem 3")):
            with self.subTest(rezim):
                navrat, vystup = self.extrahuj(rezim)
                self.assertNotEqual(navrat, 0, vystup)
                self.assertIn(duvod, vystup)
                self.assertFalse((self.zaklad / "specifikace/91-zkouska.md").exists())
                self.assertNotIn("# zásah", (self.zaklad / "pv.py").read_text(encoding="utf-8"))

    def test_extrakce_hlida_jmena_pred_spustenim_agenta(self):
        for jako, vypocet, duvod in (("10-jina", "Zkouska", "Číslo 10"), ("91-../x", "Zkouska", "tvar NN-nazev"),
                                     ("91-zkouska", "TarifRezerva", "už v některé specifikaci")):
            with self.subTest(jako):
                navrat, vystup = self.extrahuj("extrakce", jako, vypocet)
                self.assertNotEqual(navrat, 0)
                self.assertIn(duvod, vystup)
                self.assertNotIn("Spouštím", vystup)

    def test_diagnoza_ulozi_zpravu_a_nic_nezmeni(self):
        pred = (self.zaklad / SPEC10).read_bytes()
        for rezim in ("diagnoza", "diagnoza-zasah"):
            with self.subTest(rezim):
                navrat, vystup = self.pv(rezim, "diagnostikuj", "tikety/HD-4471.md", "--specifikace", SPEC10)
                self.assertEqual(navrat, 0, vystup)
                zprava = (self.zaklad / "diagnozy/HD-4471.md").read_text(encoding="utf-8")
                self.assertIn("příčina je v pravidle X", zprava)
                self.assertIn("Neschválený", zprava)
                self.assertEqual("**Pozor:**" in zprava, rezim == "diagnoza-zasah")
                self.assertEqual((self.zaklad / SPEC10).read_bytes(), pred)

    def test_diagnoza_bez_zpravy_selze(self):
        for rezim in ("diagnoza-nic", "pad"):
            navrat, _ = self.pv(rezim, "diagnostikuj", "tikety/HD-4471.md", "--specifikace", SPEC10)
            self.assertNotEqual(navrat, 0)
            self.assertFalse((self.zaklad / "diagnozy").exists())

    def test_zapracuj_chce_zpracovanou_specifikaci(self):
        navrat, vystup = self.pv("zmena", "zapracuj", "specifikace/90-zkusebni-sleva.md")
        self.assertNotEqual(navrat, 0)
        self.assertIn("ještě není zpracovaná", vystup)


class StrojAPakAi(unittest.TestCase):
    """rozeber --ai: AI smí jen jinak zapsat místo, kterému stroj nerozumí; o výsledku rozhodne porovnání s původním kódem."""
    setUp, pv = PrikazyCestyB.setUp, PrikazyCestyB.pv

    def rozeber(self, rezim: str, *navic: str):
        return self.pv(rezim, "rozeber", "testy/strojova/TrideniAdapter", "--jako", "92-bonus", "--vypocet", "BonusZaVklad=Bonus", *navic)

    def test_cely_postup(self):
        spec, pozn = self.zaklad / "specifikace/92-bonus.md", self.zaklad / "extrakce/92-bonus-poznamky.md"
        prepis = self.zaklad / "extrakce/92-bonus-prepis"
        with self.subTest("bez dovolení se AI nepustí"):
            navrat, vystup = self.rozeber("prepis")
            self.assertNotEqual(navrat, 0)
            self.assertIn("rekurzivní metoda Najdi", vystup)
            self.assertIn("--ai", vystup)
            self.assertNotIn("Spouštím", vystup)
        for rezim, duvod in (("prepis-spatny", "nechová stejně jako původní"), ("prepis-zasah", "změnila i: testy/strojova/TrideniAdapter/Adapter.cs"),
                             ("nic", "nic nezměnila"), ("pad", "návratovým kódem 3")):
            with self.subTest(rezim):
                navrat, vystup = self.rozeber(rezim, "--ai-prepis")
                self.assertNotEqual(navrat, 0, vystup)
                self.assertIn(duvod, vystup)
                self.assertFalse(spec.exists() or prepis.exists())
        with self.subTest("dobrý přepis"):
            navrat, vystup = self.rozeber("prepis", "--ai-prepis")
            self.assertEqual(navrat, 0, vystup)
            self.assertIn("zapsala ji jednodušeji AI", spec.read_text(encoding="utf-8"))
            self.assertIn("-        var pasmo = Najdi(vklad, 0, null);", pozn.read_text(encoding="utf-8"))
            self.assertEqual([p.name for p in prepis.rglob("*.cs")], ["Bonus.cs"])
        with self.subTest("další běhy už AI nepotřebují a dají totéž"):
            pred = spec.read_bytes(), pozn.read_bytes()
            navrat, vystup = self.rozeber("pad", "--kontrola")
            self.assertEqual(navrat, 0, vystup)
            spec.unlink()
            pozn.unlink()
            navrat, vystup = self.rozeber("pad")
            self.assertEqual(navrat, 0, vystup)
            self.assertNotIn("Spouštím", vystup)
            self.assertEqual((spec.read_bytes(), pozn.read_bytes()), pred)


class KazdaVetev(unittest.TestCase):
    """rozeber nevydá specifikaci, dokud se každá větev starého kódu nespustí; vstup smí dodat člověk nebo AI, výjimku jen člověk."""
    setUp, pv = PrikazyCestyB.setUp, PrikazyCestyB.pv

    def rozeber(self, rezim: str, *navic: str):
        return self.pv(rezim, "rozeber", "testy/strojova/Vzorky", "--jako", "92-kontrolni", "--vypocet", "KontrolniSleva=Kontrolni", "--data", "testy/strojova/data", *navic)

    def test_cely_postup(self):
        spec, pozn, vstupy, vetve = (self.zaklad / p for p in ("specifikace/92-kontrolni.md", "extrakce/92-kontrolni-poznamky.md", "extrakce/92-kontrolni-vstupy.csv", "extrakce/92-kontrolni-vetve.toml"))
        with self.subTest("zkouška to řekne a nic nezapíše"):
            navrat, vystup = self.rozeber("pad", "--zkus")
            self.assertNotEqual(navrat, 0)
            self.assertIn("platí kontrola == 796836", vystup)
            self.assertFalse(vetve.exists())
        with self.subTest("bez --ai se AI nepustí, připraví se soubor pro důvod"):
            navrat, vystup = self.rozeber("vstupy")
            self.assertNotEqual(navrat, 0)
            self.assertNotIn("Spouštím", vystup)
            self.assertIn("cisloKlienta;pojistneKc", vystup)
            self.assertIn('popis = "platí kontrola == 796836"\nproc = ""', vetve.read_text(encoding="utf-8"))
            navrat, _ = self.rozeber("vstupy")                                 # prázdný důvod nic nepotvrzuje
            self.assertNotEqual(navrat, 0)
            self.assertFalse(spec.exists())
        for rezim, duvod, zustane in (("vstupy-spatne", "čekám 2 hodnot", False), ("vstupy-zasah", "změnila i: testy/strojova/Vzorky/Vetve.cs", False), ("vstupy-vedle", "ani jednou nespustilo", True)):
            with self.subTest(rezim):
                navrat, vystup = self.rozeber(rezim, "--ai")
                self.assertNotEqual(navrat, 0, vystup)
                self.assertIn(duvod, vystup)
                self.assertFalse(spec.exists())
                self.assertEqual(vstupy.exists(), zustane)
        vstupy.unlink()
        with self.subTest("vstup od AI"):
            navrat, vystup = self.rozeber("vstupy", "--ai")
            self.assertEqual(navrat, 0, vystup)
            self.assertIn("| 31337 | 1 000,50 | 500,25 |", spec.read_text(encoding="utf-8"))
            self.assertEqual(vstupy.read_text(encoding="utf-8"), "cisloKlienta;pojistneKc\n31337;1 000,50\n")
            self.assertEqual(self.rozeber("pad", "--kontrola")[0], 0)
        with self.subTest("důvod od člověka"):
            for s in (spec, pozn, vstupy): s.unlink()
            vetve.write_text(vetve.read_text(encoding="utf-8").replace('proc = ""', 'proc = "slevu 50 % už nikdo nemá"'), encoding="utf-8")
            navrat, vystup = self.rozeber("pad")
            self.assertEqual(navrat, 0, vystup)
            self.assertIn("potvrdil člověk:** slevu 50 % už nikdo nemá", pozn.read_text(encoding="utf-8"))
