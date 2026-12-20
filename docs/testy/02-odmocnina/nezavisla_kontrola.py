from decimal import Decimal, getcontext, ROUND_FLOOR
from fractions import Fraction
getcontext().prec = 80

def kc(h):
    cele, zb = divmod(h, 100)
    return f"{cele:,}".replace(",", " ") + f",{zb:02d}"

def presne(m_hal, n, bp):
    v = Decimal(10000) / Decimal(10000 + bp)
    w = v ** (Decimal(1) / Decimal(12))
    s = sum((w ** k for k in range(12 * n)), Decimal(0))
    x = Decimal(m_hal) * s
    return int((x + Decimal("0.5")).to_integral_value(rounding=ROUND_FLOOR)), x

def koren12_dolu(v: Fraction) -> Fraction:
    lo, hi = 0, 10 ** 12
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if Fraction(mid, 10 ** 12) ** 12 <= v:
            lo = mid
        else:
            hi = mid - 1
    return Fraction(lo, 10 ** 12)

def aprox(m_hal, n, bp):
    v = Fraction(10000, 10000 + bp)
    w = koren12_dolu(v)
    s = sum((w ** k for k in range(12 * n)), Fraction(0))
    x = m_hal * s
    return (x + Fraction(1, 2)).__floor__(), w

PRIPADY = [(1000_00, 10, 0), (1000_00, 1, 250), (2500_00, 20, 250), (1234_56, 30, 175), (500_00, 50, 400), (0, 5, 300)]
for m, n, bp in PRIPADY:
    p, x = presne(m, n, bp)
    a, w = aprox(m, n, bp)
    print(f"M={kc(m)} n={n} bp={bp}: přesně {kc(p)} (před zaokr. {x/100:.6f}) | aproximace {kc(a)} | w={float(w):.12f} | rozdíl {a-p} hal.")
