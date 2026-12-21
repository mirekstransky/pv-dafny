"""Skener zdrojů: co musí projít a co musí být odmítnuto."""
import unittest

from pvlib.skener import zkontroluj_text


def nalezy(text: str) -> list[str]:
    return [n.popis for n in zkontroluj_text(text, "x.dfy")[0]]


class PovoleneZapisy(unittest.TestCase):
    def test_bezny_kod_projde(self):
        self.assertEqual(nalezy("""
            module M {
              import opened Zaklady
              // assume v komentáři nevadí
              /* ani tady: assume {:axiom} /* vnořený */ expect */
              lemma {:induction false} L(x: int) ensures x == x { }
              method V(a: array<real>) returns (s: string) { s := "assume // {:axiom}"; var c := 'a'; var d := '\\''; }
              function F(x': int): int { x' }
            }"""), [])

    def test_slovo_v_identifikatoru_nevadi(self):
        self.assertEqual(nalezy("function assumed(expectation: int): int { expectation }"), [])


class Odmitnute(unittest.TestCase):
    def over(self, text: str, kus: str):
        popisy = nalezy(text)
        self.assertTrue(any(kus in p for p in popisy), f"čekal jsem nález s „{kus}“, mám {popisy}")

    def test_assume(self):
        self.over("lemma L() ensures false { assume false; }", "assume")

    def test_atribut_na_dvou_radcich(self):
        self.over("lemma {:\n  axiom} L() ensures false", "{:axiom}")

    def test_atribut_za_komentarem_v_retezci(self):
        self.over('method M() { var s := "http://x"; assume {:axiom} false; }', "assume")

    def test_atribut_se_zavinacem(self):
        self.over("@Axiom lemma L() ensures false", "@Axiom")

    def test_include(self):
        self.over('include "../jinde/X.dfy"', "include")

    def test_nekonecna_smycka(self):
        self.over("method M() decreases * { while true decreases * { } }", "decreases *")

    def test_prazdny_typ(self):
        self.over("type Prazdny = x: int | x % 100 == 100 witness *", "witness *")

    def test_neznamy_atribut(self):
        for atribut in ("verify false", "extern", "only", "options \"--allow-warnings\"", "termination false", "compile false"):
            self.over("lemma {:%s} L()" % atribut, "není na seznamu povolených")

    def test_trait_a_abstraktni_modul(self):
        self.over("trait T { lemma L() ensures false }", "trait")
        self.over("abstract module A { lemma L() ensures false }", "abstract")
        self.over("replaceable module A { }", "replaceable")

    def test_neukonceny_komentar(self):
        self.over("/* nikdy nekončí", "nejde rozložit")

    def test_vypis(self):
        self.over('method M() { print "Kontrolní příklady: 9 sedí, 0 nesedí"; }', "print")

    def test_expect(self):
        self.over("method M(x: int) { expect x > 0; }", "expect")


class ModulyADovozy(unittest.TestCase):
    def test_sbira_jmena(self):
        _, moduly, dovozy = zkontroluj_text(
            "module ASpec { import opened Zaklady import JP = JednorazovePojistneSpec import Rezerva }", "x.dfy")
        self.assertEqual(moduly, ["ASpec"])
        self.assertEqual(dovozy, ["Zaklady", "JednorazovePojistneSpec", "Rezerva"])


if __name__ == "__main__":
    unittest.main()
