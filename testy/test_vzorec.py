"""Obrácený stupeň: vzorce napíše AI česky, stroj je ověří proti původnímu programu (docs/strojova-extrakce.md).
Agent je falešný (falesny_agent.py); .NET je potřeba, Dafny ne."""
from __future__ import annotations

import re
import unittest

from pvlib.extrakce import cteni
from testy.test_agenti import PrikazyCestyB
from testy.test_odolnost import KOREN

VZOR = KOREN / "testy" / "vzor-bonus-vzorec.md"


class Jazyk(unittest.TestCase):
    """Co slibuje docs/jazyk-specifikace.md, čtečka opravdu přečte."""
    navod = (KOREN / "docs/jazyk-specifikace.md").read_text(encoding="utf-8")

    def test_priklad(self):
        priklad = re.search(r"<!-- příklad -->\n````\n(.*?)\n````", self.navod, re.S)[1]
        text = cteni.Text(priklad, {"_sazby": lambda: {12: {"Prirazka": 10}, 24: {"Prirazka": 14}}})
        self.assertEqual(text.neprectene, [])
        self.assertEqual(text.spocti("Mesicne", {"cena": 12000, "doba": 12, "skupina": "VIP"}), 95)
        self.assertEqual(text.spocti("DluhPoMesicich", {"cena": 12000, "doba": 12, "skupina": "STALY"})[:3], [11500, 10541, 9582])

    def test_vyrazy_v_tabulkach(self):
        pocet = 0
        for oddil in ("## Výrazy", "## Tabulky, řady a záznamy", "## Texty a data"):
            for r in cteni._oddil(self.navod, oddil).splitlines():
                if not r.startswith("|") or r.startswith("|---"): continue
                for v in re.findall(r"`([^`]+)`", r.split("|", 2)[2]):
                    with self.subTest(v): cteni._vyraz(v)
                    pocet += 1
        self.assertGreater(pocet, 80)


class Presnost(unittest.TestCase):
    """Rozdíl smí vysvětlit jen hodnota na hraně."""

    def spocti(self, vzorec, a, otocit=()):
        text = cteni.Text(f"### Postup\n\n```\nX = {vzorec}\n```\n")
        text.sledovat = s = cteni.Sledovani(cteni.Decimal("1e-18"), otocit)
        return text.spocti("X", {"a": a}), len(s.hrany)

    def test_otoceni(self):
        D = cteni.Decimal
        pul = "zaokrouhleno(a; na celé číslo; polovina směrem od nuly)"
        self.assertEqual(self.spocti(pul, D("2.5")), (3, 1))
        self.assertEqual(self.spocti(pul, D("2.5"), (0,))[0], 2)
        self.assertEqual(self.spocti(pul, D("2.49")), (2, 0))                       # na hraně není, otočit nejde
        self.assertEqual(self.spocti(pul, D("2.4999999999999999999999"), (0,))[0], 3)
        self.assertEqual(self.spocti("zaokrouhleno(a; na celé číslo; dolů)", D("2.9999999999999999999999"), (0,))[0], 3)
        self.assertEqual(self.spocti("celá část(a)", D("2.9999999999999999999999"), (0,))[0], 3)


class TextyJakoDotnet(unittest.TestCase):
    """Velká písmena a mezery jako v .NET, ne jako v Pythonu."""

    def test_texty(self):
        fce = cteni.Pocitac.fce
        self.assertEqual([fce("velka", [t]) for t in ("fix", "ﬁx", "ß", "žluť", "ı")], ["FIX", "ﬁX", "ß", "ŽLUŤ", "ı"])
        self.assertEqual(fce("orez", ["\x1f a \u00a0"]), "\x1f a")
        self.assertEqual([fce("jeCeleCislo", [t]) for t in (" 12 ", "\u00a012", "+5", "4000000000")], [True, False, True, False])


class PrubehZkousek(unittest.TestCase):
    def test_strop_a_misto_chyby(self):
        text = cteni.Text("### Postup\n\n```\nS = součet přes i = 1 … a z ( i )\nX = S\n```\n")
        text.strop = 1000
        self.assertEqual(text.spocti("X", {"a": 10}), 55)
        with self.assertRaises(cteni.Dlouhe): text.spocti("X", {"a": 100_000})
        self.assertIn("(zastavila se u „b", cteni.Text("### Postup\n\n```\nX = 1 + kdyby b\n```\n").neprectene[0])


class VzorecOdAI(unittest.TestCase):
    setUp, pv = PrikazyCestyB.setUp, PrikazyCestyB.pv

    def rozeber(self, rezim: str, *navic: str):
        return self.pv(f'{rezim} "{VZOR}"', "rozeber", "testy/strojova/TrideniAdapter", "--jako", "92-bonus", "--vypocet", "Bonus12=Bonus", *navic)

    def test_cely_postup(self):
        spec, pozn, vzorec = (self.zaklad / p for p in ("specifikace/92-bonus.md", "extrakce/92-bonus-poznamky.md", "extrakce/92-bonus-vzorec.md"))
        for rezim, duvod in (("vzorec-hranice", "text dává jiný výsledek než program"), ("vzorec-cislo", "číslo 50 v původním kódu není"),
                             ("vzorec-navic", "větev z 3 se nikdy nepoužila"), ("vzorec-vypocet", "v kódu není"),
                             ("vzorec-neumi", "že to neumí: rekurzi"), ("vzorec-zasah", "změnila i: testy/strojova/Trideni/Bonus.cs")):
            with self.subTest(rezim):
                navrat, vystup = self.rozeber(rezim, "--ai")
                self.assertNotEqual(navrat, 0, vystup)
                self.assertIn(duvod, vystup)
                self.assertFalse(spec.exists() or vzorec.exists())
        with self.subTest("po opravě projde"):
            navrat, vystup = self.rozeber("vzorec-opravi", "--ai")
            self.assertEqual(navrat, 0, vystup)
            self.assertIn("1. oprava", vystup)
            self.assertIn("vzorce zapsala AI", spec.read_text(encoding="utf-8"))
            self.assertRegex(spec.read_text(encoding="utf-8"), r"\| (10|50|100) 000(,00)? \|")  # příklad přesně na hranici pásma
            self.assertRegex(pozn.read_text(encoding="utf-8"), r"spustilo se (\d+) z \1 větví")
        with self.subTest("další běhy už AI nepotřebují a dají totéž"):
            navrat, vystup = self.rozeber("pad", "--kontrola")
            self.assertEqual(navrat, 0, vystup)
            navrat, vystup = self.rozeber("pad", "--zkus-vzorec")
            self.assertEqual(navrat, 0, vystup)
        with self.subTest("změna kódu se pozná"):
            kod = self.zaklad / "testy/strojova/Trideni/Bonus.cs"
            kod.write_text(kod.read_text(encoding="utf-8").replace("vklad < 500m", "vklad < 600m"), encoding="utf-8")
            navrat, vystup = self.rozeber("pad", "--kontrola")
            self.assertNotEqual(navrat, 0)
            self.assertIn("nesedí s programem", vystup)


class TvorbaAdapteru(unittest.TestCase):
    setUp, pv = PrikazyCestyB.setUp, PrikazyCestyB.pv

    def test_z_hlavicky(self):
        navrat, vystup = self.pv("pad", "adapter", "testy/strojova/Trideni", "--metoda", "Bonus.Vypocti", "--jako", "BonusAdapter")
        self.assertEqual(navrat, 0, vystup)
        self.assertIn("--vypocet Vypocti=Vypocti", vystup)
        self.assertIn("decimal Vypocti(decimal vklad)", (self.zaklad / "testy/strojova/BonusAdapter/Adapter.cs").read_text(encoding="utf-8"))
        navrat, vystup = self.pv("pad", "adapter", "testy/strojova/Trideni", "--metoda", "Bonus.Neni", "--jako", "Jiny")
        self.assertNotEqual(navrat, 0)
        self.assertIn("nenašel", vystup)


if __name__ == "__main__": unittest.main()
