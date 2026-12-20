"""Nezávislý kontrolní výpočet pro specifikaci 05 (brutto pojistné, zillmerovaná rezerva).

Zastupuje Excel matematika. Počítá přímo ze sum, v přesných zlomcích.
"""
from fractions import Fraction
from pathlib import Path

KOREN = Path(__file__).resolve().parent.parent


def nacti_tabulku():
    radky = (KOREN / "data" / "umrtnostni-tabulka-ilustrativni.csv").read_text(encoding="utf-8").split()
    return [Fraction(int(r.split(";")[1]), 100000) for r in radky[1:]]


def nacti_katalog():
    radky = (KOREN / "data" / "katalog-nakladu.csv").read_text(encoding="utf-8").split()
    katalog = {}
    for r in radky[1:]:
        produkt, a, b, g = r.split(";")
        katalog[produkt] = (Fraction(int(a), 10000), Fraction(int(b), 10000), Fraction(int(g), 10000))
    return katalog


Q = nacti_tabulku()
KATALOG = nacti_katalog()


def doziti(x, k):
    p = Fraction(1)
    for j in range(k):
        p *= 1 - Q[x + j]
    return p


def smisene(v, x, n):
    return sum((v ** k * doziti(x, k - 1) * Q[x + k - 1] for k in range(1, n + 1)), Fraction(0)) + v ** n * doziti(x, n)


def duchod(v, x, n):
    return sum((v ** k * doziti(x, k) for k in range(n)), Fraction(0))


def halere(x):
    return (x + Fraction(1, 2)).__floor__()


def kc(h):
    cele, zbytek = divmod(abs(h), 100)
    return ("-" if h < 0 else "") + f"{cele:,}".replace(",", " ") + f",{zbytek:02d}"


def procenta(bp):
    return f"{Fraction(bp, 100):.2f}".rstrip("0").rstrip(".").replace(".", ",")


def brutto(produkt, x, n, m, bp, s):
    alfa, beta, gama = KATALOG[produkt]
    v = Fraction(10000, 10000 + bp)
    return s * (smisene(v, x, n) + alfa + gama * duchod(v, x, n)) / ((1 - beta) * duchod(v, x, m))


def rezerva(produkt, x, n, m, bp, s, t):
    alfa, beta, gama = KATALOG[produkt]
    v = Fraction(10000, 10000 + bp)
    b = brutto(produkt, x, n, m, bp, s)
    zbyva_placeni = max(0, m - t)
    return (s * smisene(v, x + t, n - t) + gama * s * duchod(v, x + t, n - t)
            - (1 - beta) * b * duchod(v, x + t, zbyva_placeni))


SMLOUVY = [  # produkt, věk, doba, doba placení, úrok bp, částka v haléřích
    ("BEZ-NAKLADU", 40, 20, 20, 250, 1_000_000_00),
    ("BEZ-NAKLADU", 99, 1, 1, 250, 100_000_00),
    ("SMISENE-A", 40, 20, 20, 250, 1_000_000_00),
    ("SMISENE-A", 40, 20, 10, 250, 1_000_000_00),
    ("SMISENE-B", 30, 30, 15, 200, 500_000_00),
    ("SMISENE-B", 55, 45, 1, 150, 250_000_00),
    ("SMISENE-C", 25, 40, 40, 200, 800_000_00),
]

print("Výpočet: `BruttoPojistne`\n")
print("| produkt | věk | doba | doba placení | úrok % | pojistná částka Kč | očekáváno Kč |")
print("|---|---|---|---|---|---|---|")
for p, x, n, m, bp, s in SMLOUVY:
    print(f"| {p} | {x} | {n} | {m} | {procenta(bp)} | {kc(s)} | {kc(halere(brutto(p, x, n, m, bp, s)))} |")

print("\nVýpočet: `ZillmerovaRezerva`\n")
print("| produkt | věk | doba | doba placení | úrok % | pojistná částka Kč | rok | očekáváno Kč |")
print("|---|---|---|---|---|---|---|---|")
for (p, x, n, m, bp, s), roky in [(SMLOUVY[0], [0, 1, 10, 20]), (SMLOUVY[2], [0, 1, 2, 5, 20]),
                                   (SMLOUVY[3], [0, 1, 2, 9, 10, 11, 15, 20]), (SMLOUVY[4], [0, 1, 15, 16, 30]),
                                   (SMLOUVY[5], [0, 1, 45]), (SMLOUVY[6], [0, 1, 2, 3, 4, 5, 6, 40])]:
    for t in roky:
        r = rezerva(p, x, n, m, bp, s, t)
        print(f"| {p} | {x} | {n} | {m} | {procenta(bp)} | {kc(s)} | {t} | {kc(halere(max(Fraction(0), r)))} |   <!-- před zastropením {float(r)/100:.4f} -->")
