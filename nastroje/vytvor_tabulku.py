"""Vytvoří SMYŠLENOU úmrtnostní tabulku pro pilot.

Nejde o žádnou skutečnou ani firemní tabulku. Hodnoty dává Gompertzův–
Makehamův vzorec  q_x = A + B * c^x  s parametry zvolenými tak, aby
úmrtnost rozumně rostla s věkem. Poslední věk (100) má q = 1.

Spuštění:  python nastroje/vytvor_tabulku.py
"""
from fractions import Fraction
from pathlib import Path

A = Fraction(5, 10000)       # 0,0005
B = Fraction(4, 100000)      # 0,00004
C = Fraction(1095, 1000)     # 1,095
NEJVYSSI_VEK = 100


def q_na_100000(vek: int) -> int:
    if vek == NEJVYSSI_VEK:
        return 100000
    q = A + B * C ** vek
    return min(100000, int(q * 100000 + Fraction(1, 2)))


def main() -> None:
    cesta = Path(__file__).resolve().parent.parent / "data" / "umrtnostni-tabulka-ilustrativni.csv"
    radky = ["vek;q_na_100000"]
    radky += [f"{vek};{q_na_100000(vek)}" for vek in range(NEJVYSSI_VEK + 1)]
    cesta.write_text("\n".join(radky) + "\n", encoding="utf-8")
    print(f"Zapsáno: {cesta}")


if __name__ == "__main__":
    main()
