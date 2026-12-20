"""Nezávislý kontrolní výpočet pro pilot.

V praxi dodá kontrolní příklady pojistný matematik (typicky z Excelu).
V pilotu ho zastupuje tento skript. Počítá PŘÍMO ze vzorců ve specifikacích,
v přesných zlomcích, a nepoužívá nic z Dafny ani z C#.

Spuštění:  python nastroje/kontrolni_vypocet.py
Vypíše tabulky kontrolních příkladů ve tvaru, v jakém jsou ve specifikacích.
"""
from fractions import Fraction
from pathlib import Path

KOREN = Path(__file__).resolve().parent.parent


def nacti_tabulku() -> list[Fraction]:
    radky = (KOREN / "data" / "umrtnostni-tabulka-ilustrativni.csv").read_text(encoding="utf-8").split()
    return [Fraction(int(r.split(";")[1]), 100000) for r in radky[1:]]


Q = nacti_tabulku()


def doziti(x: int, k: int) -> Fraction:
    p = Fraction(1)
    for j in range(k):
        p *= 1 - Q[x + j]
    return p


def plneni_pri_smrti(v: Fraction, x: int, n: int) -> Fraction:
    return sum((v ** k * doziti(x, k - 1) * Q[x + k - 1] for k in range(1, n + 1)), Fraction(0))


def smisene(v: Fraction, x: int, n: int) -> Fraction:
    return plneni_pri_smrti(v, x, n) + v ** n * doziti(x, n)


def duchod(v: Fraction, x: int, n: int) -> Fraction:
    return sum((v ** k * doziti(x, k) for k in range(n)), Fraction(0))


def halere(x: Fraction) -> int:
    """Zaokrouhlení od poloviny nahoru."""
    return (x + Fraction(1, 2)).__floor__()


def kc(h: int) -> str:
    cele, zbytek = divmod(abs(h), 100)
    s = f"{cele:,}".replace(",", " ") + f",{zbytek:02d}"
    return ("-" if h < 0 else "") + s


def diskont(urok_bp: int) -> Fraction:
    return Fraction(10000, 10000 + urok_bp)


def procenta(bp: int) -> str:
    return f"{Fraction(bp, 100):.2f}".rstrip("0").rstrip(".").replace(".", ",")


SMLOUVY = [  # věk, doba, úrok v bazických bodech, pojistná částka v haléřích
    (99, 1, 250, 100_000_00),
    (60, 10, 0, 100_000_00),
    (40, 20, 250, 1_000_000_00),
    (30, 30, 200, 500_000_00),
    (55, 45, 150, 250_000_00),
]


def main() -> None:
    print("Výpočet: `JednorazovePojistne`\n")
    print("| věk | doba | úrok % | pojistná částka Kč | očekáváno Kč |")
    print("|---|---|---|---|---|")
    for x, n, bp, s in SMLOUVY:
        print(f"| {x} | {n} | {procenta(bp)} | {kc(s)} | {kc(halere(s * smisene(diskont(bp), x, n)))} |")

    print("\nVýpočet: `RocniPojistne`\n")
    print("| věk | doba | úrok % | pojistná částka Kč | očekáváno Kč |")
    print("|---|---|---|---|---|")
    for x, n, bp, s in SMLOUVY:
        v = diskont(bp)
        print(f"| {x} | {n} | {procenta(bp)} | {kc(s)} | {kc(halere(s * smisene(v, x, n) / duchod(v, x, n)))} |")

    print("\nVýpočet: `Rezerva`\n")
    print("| věk | doba | úrok % | pojistná částka Kč | rok | očekáváno Kč |")
    print("|---|---|---|---|---|---|")
    for (x, n, bp, s), roky in [(SMLOUVY[2], [0, 1, 5, 10, 19, 20]), (SMLOUVY[3], [0, 15, 30]), (SMLOUVY[0], [0, 1])]:
        v = diskont(bp)
        pojistne = s * smisene(v, x, n) / duchod(v, x, n)
        for t in roky:
            rezerva = s * smisene(v, x + t, n - t) - pojistne * duchod(v, x + t, n - t)
            print(f"| {x} | {n} | {procenta(bp)} | {kc(s)} | {t} | {kc(halere(rezerva))} |")

    print("\nVýpočet: `Odkupne`\n")
    print("| rezerva Kč | rok | srážka % | očekáváno Kč |")
    print("|---|---|---|---|")
    for rezerva, rok, srazka_bp in [(100_000_00, 0, 500), (100_000_00, 1, 500), (100_000_00, 2, 500),
                                    (123_456_78, 5, 350), (0, 10, 500), (50_000_00, 3, 10000),
                                    (50_000_00, 3, 0), (1, 2, 1)]:
        odkupne = 0 if rok < 2 or rezerva <= 0 else (rezerva * (10000 - srazka_bp)) // 10000
        print(f"| {kc(rezerva)} | {rok} | {procenta(srazka_bp)} | {kc(odkupne)} |")

    print("\nVýpočet: `Splatky`\n")
    print("| roční pojistné Kč | počet splátek | očekáváno Kč |")
    print("|---|---|---|")
    for rocni, pocet in [(12_000_00, 12), (10_000_00, 12), (1_000_01, 2), (999_99, 4), (5_000_00, 1), (0, 4)]:
        zaklad, zbytek = divmod(rocni, pocet)
        splatky = [zaklad + 1] * zbytek + [zaklad] * (pocet - zbytek)
        assert sum(splatky) == rocni
        print(f"| {kc(rocni)} | {pocet} | {'; '.join(kc(h) for h in splatky)} |")

    print("\nVýpočet: `DocasnePojisteniSmrt`\n")
    print("| věk | doba | úrok % | pojistná částka Kč | očekáváno Kč |")
    print("|---|---|---|---|---|")
    for x, n, bp, s in [(100, 1, 250, 100_000_00), (40, 20, 250, 1_000_000_00), (30, 30, 200, 500_000_00), (60, 10, 0, 100_000_00)]:
        print(f"| {x} | {n} | {procenta(bp)} | {kc(s)} | {kc(halere(s * plneni_pri_smrti(diskont(bp), x, n)))} |")


if __name__ == "__main__":
    main()
