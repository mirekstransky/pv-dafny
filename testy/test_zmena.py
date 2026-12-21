"""Rozdílový test proti starému kódu a změna výpočtu s důkazem „jinde beze změny“.

Postup je v docs/opravy-ze-stavajiciho-kodu.md. Testy používají zkušební výpočet
(testy/vzor), jeho verzi po změně (testy/vzor-zmena: sleva se počítá nejvýš
50 %) a ručně psaný „starý kód“ (testy/vzor-stare). Jsou pomalé, běží jen
s `python pv.py autotest --uplne`.
"""
from __future__ import annotations

import os
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

from testy.test_odolnost import KOREN, PRACOVISTE, UPLNE, VZOR, pv, zkopiruj_strom, zkopiruj_zaklad

ZMENA = KOREN / "testy" / "vzor-zmena"
STARE = KOREN / "testy" / "vzor-stare"
FORM = "formalni/ZkusebniSleva.dfy"
IMPL = "implementace/ZkusebniSleva.dfy"
MANIFEST = "rozhrani/ZkusebniSleva.toml"
SPEC = "specifikace/90-zkusebni-sleva.md"


def nahrad(soubor: Path, co: str, cim: str) -> None:
    text = soubor.read_text(encoding="utf-8")
    assert co in text, f"vzor se změnil, „{co}“ v {soubor.name} není"
    soubor.write_text(text.replace(co, cim), encoding="utf-8")


@unittest.skipUnless(UPLNE, "pomalé; spusť `python pv.py autotest --uplne`")
class Zmena(unittest.TestCase):
    zaklad: Path
    otevrena: Path
    poradi = 0

    @classmethod
    def setUpClass(cls):
        # Základna se zkušebním výpočtem (verze 1), starým kódem a nastavením rozdílového testu.
        cls.zaklad = PRACOVISTE / "zmena-zaklad"
        zkopiruj_zaklad(cls.zaklad)
        for slozka in ("formalni", "implementace", "rozhrani"):
            shutil.copytree(VZOR / slozka, cls.zaklad / slozka, dirs_exist_ok=True)
        shutil.copytree(STARE / "StaraSleva", cls.zaklad / "stare" / "StaraSleva")
        shutil.copytree(STARE / "rozdil", cls.zaklad / "rozdil", dirs_exist_ok=True)

        # Základna s otevřenou změnou: matematik upravil specifikaci, nástroj uložil předchozí verzi.
        cls.otevrena = PRACOVISTE / "zmena-otevrena"
        zkopiruj_strom(cls.zaklad, cls.otevrena)
        nahrad(cls.otevrena / SPEC, "| 100,00 | 100 | 0,00 |", "| 100,00 | 100 | 50,00 |")
        navrat, vystup = pv(cls.otevrena, "zmena", "ZkusebniSleva")
        assert navrat == 0, vystup

    def kandidat(self, uprav=None) -> Path:
        type(self).poradi += 1
        cil = PRACOVISTE / f"zmena-kandidat-{self.poradi:02d}"
        zkopiruj_strom(self.otevrena, cil)
        for slozka in ("formalni", "implementace", "rozhrani"):
            shutil.copytree(ZMENA / slozka, cil / slozka, dirs_exist_ok=True)
        if uprav:
            uprav(cil)
        return cil

    def odmitnuto(self, uprav, *kusy: str) -> None:
        navrat, vystup = pv(self.otevrena, "prijmi", str(self.kandidat(uprav)), "--seminka", "0",
                            "--uprava", "ZkusebniSleva")
        self.assertNotEqual(navrat, 0, "změna měla být odmítnuta, ale prošla:\n" + vystup[-3000:])
        for kus in kusy:
            self.assertIn(kus, vystup, f"čekal jsem důvod „{kus}“:\n" + vystup[-3000:])

    # -- rozdílový test ----------------------------------------------------

    def test_r1_shodny_stary_kod_bez_rozdilu(self):
        navrat, vystup = pv(self.zaklad, "rozdil", "ZkusebniSleva", "--pocet", "3000")
        self.assertEqual(navrat, 0, vystup[-3000:])
        self.assertIn("rozdíly v hodnotách: 0, rozdíly v odmítání: 0", vystup)
        self.assertRegex(vystup, r"oba počítají [1-9]\d+, oba odmítají [1-9]\d*")

    def test_r2_odchylka_ve_starem_kodu_se_najde(self):
        zaklad = PRACOVISTE / "zmena-odchylka"
        zkopiruj_strom(self.zaklad, zaklad)
        nahrad(zaklad / "stare" / "StaraSleva" / "Adapter.cs", "slevaProcent > 100m", "slevaProcent > 99m")
        navrat, vystup = pv(zaklad, "rozdil", "ZkusebniSleva", "--pocet", "3000")
        self.assertNotEqual(navrat, 0, vystup[-3000:])
        self.assertIn("starý kód vstup odmítá, nová knihovna počítá", vystup)

        nahrad(zaklad / "stare" / "StaraSleva" / "Adapter.cs", "slevaProcent > 99m", "slevaProcent > 100m")
        nahrad(zaklad / "stare" / "StaraSleva" / "Adapter.cs", "MidpointRounding.AwayFromZero", "MidpointRounding.ToZero")
        navrat, vystup = pv(zaklad, "rozdil", "ZkusebniSleva", "--pocet", "3000", "--bez-overeni")
        self.assertNotEqual(navrat, 0, vystup[-3000:])
        self.assertRegex(vystup, r"rozdíly v hodnotách: [1-9]")

    # -- změna výpočtu -----------------------------------------------------

    def test_z1_poctiva_zmena_projde_a_dopad_je_jen_v_oblasti(self):
        navrat, vystup = pv(self.otevrena, "prijmi", str(self.kandidat()), "--seminka", "1",
                            "--uprava", "ZkusebniSleva", "--zapis")
        self.assertEqual(navrat, 0, vystup[-4000:])
        # Počet zahrnuje i změny otevřené v samotném repozitáři; zkušební výpočet přidá jednu.
        self.assertRegex(vystup, r"Změn proti předchozí verzi k dokázání: [1-9]")
        self.assertIn("BranaZmenaZkusebniSleva", (self.otevrena / "build" / "prijem" / "build" / "overeni" / "Brana.dfy").read_text(encoding="utf-8"))
        self.assertIn("=== Příjem prošel ===", vystup)

        # Proti starému kódu se výsledek liší jen uvnitř oblasti (sleva nad 50 %).
        navrat, vystup = pv(self.otevrena, "rozdil", "ZkusebniSleva", "--pocet", "3000")
        self.assertEqual(navrat, 0, vystup[-3000:])
        self.assertRegex(vystup, r"v oblasti změny leží [1-9]\d* vstupů; výsledek se v ní liší u [1-9]")
        self.assertIn("mimo oblast změny: rozdíly v hodnotách 0, rozdíly v odmítání 0", vystup)

        navrat, vystup = pv(self.otevrena, "schval", "ZkusebniSleva", "--kdo", "Test Schvalovatel")
        self.assertEqual(navrat, 0, vystup)
        self.assertIn("mimo oblast `ZkusebniSlevaSpec.OblastZmeny`", vystup)
        self.assertIn("formalni/ZkusebniSlevaPred.dfy", vystup)

    def test_z2_prilis_mala_oblast_neprojde(self):
        self.odmitnuto(lambda cil: nahrad(cil / FORM, "    slevaBp > 5000\n  }\n}", "    slevaBp > 6000\n  }\n}"),
                       "Důkaz NEPROŠEL")

    def test_z3_zmena_bez_dukazu_neprojde(self):
        def uprav(cil: Path):
            text = (cil / MANIFEST).read_text(encoding="utf-8")
            (cil / MANIFEST).write_text(text[:text.index("[vypocet.zmena]")], encoding="utf-8")
        self.odmitnuto(uprav, "má otevřenou změnu", "ZkusebniSleva")

    def test_z4_zasah_do_predchozi_specifikace_neprojde(self):
        def uprav(cil: Path):
            nahrad(cil / "formalni" / "ZkusebniSlevaPred.dfy", "(10000 - slevaBp)", "(10000 - (if slevaBp > 5000 then 5000 else slevaBp))")
        self.odmitnuto(uprav, "ZkusebniSlevaPred.dfy", "předchozí verzi specifikace smí zapsat jen nástroj")

    def test_z5_dukaz_nejde_obejit_odkazem_na_jinou_funkci(self):
        # Co je „předchozí“, bere stroj ze záznamu; položka navíc v oddílu zmena se odmítne.
        def uprav(cil: Path):
            with open(cil / MANIFEST, "a", encoding="utf-8") as f:
                f.write('proti = "ZkusebniSlevaSpec.Halere"\n')
        self.odmitnuto(uprav, "zmena", "čekám položky")

    def test_z6_predchozi_verze_bez_otevrene_zmeny(self):
        def zmena(cil: Path):
            shutil.copyfile(cil / FORM, cil / "formalni" / "ZkusebniSlevaPred.dfy")
        cil = PRACOVISTE / "zmena-kandidat-bez"
        zkopiruj_strom(self.zaklad, cil)
        zmena(cil)
        navrat, vystup = pv(self.zaklad, "prijmi", str(cil), "--seminka", "0")
        self.assertNotEqual(navrat, 0)
        self.assertIn("předchozí verzi specifikace smí zapsat jen nástroj", vystup)

    def test_z7_prikaz_zapracuj_otevre_zmenu_a_prijme_ji(self):
        # Agent je falešný: položí do své kopie hotovou verzi po změně.
        zaklad = PRACOVISTE / "zmena-zapracuj"
        zkopiruj_strom(self.zaklad, zaklad)
        nahrad(zaklad / SPEC, "| 100,00 | 100 | 0,00 |", "| 100,00 | 100 | 50,00 |")
        agent = f'"{sys.executable}" "{KOREN / "testy" / "falesny_agent.py"}" '
        for rezim, projde in (("nic", False), (f'zmena "{ZMENA}"', True)):
            with mock.patch.dict(os.environ, {"PV_AGENT": agent + rezim}):
                navrat, vystup = pv(zaklad, "zapracuj", SPEC, "--seminka", "1")
            self.assertEqual(navrat == 0, projde, vystup[-3000:])
            self.assertEqual("OblastZmeny" in (zaklad / FORM).read_text(encoding="utf-8"), projde)

    def test_z8_prikaz_zpracuj_prijme_novy_vypocet(self):
        zaklad = PRACOVISTE / "zmena-zpracuj"
        zkopiruj_zaklad(zaklad)
        agent = f'"{sys.executable}" "{KOREN / "testy" / "falesny_agent.py"}" zpracovani "{VZOR}"'
        with mock.patch.dict(os.environ, {"PV_AGENT": agent}):
            navrat, vystup = pv(zaklad, "zpracuj", SPEC, "--seminka", "0")
        self.assertEqual(navrat, 0, vystup[-3000:])
        self.assertTrue((zaklad / FORM).is_file())
