"""Trojí aritmetika, ve které se dá model spočítat.

  presne   desetinná čísla na 60 číslic; když rozhoduje míň než 1e-30, ohlásí Nejiste
  zlomky   přesné zlomky (pomalé, jen pro nejisté případy)
  stroj    napodobí C#: decimal na 28 míst, double podle IEEE, stejné pořadí operací

Shoda ve „stroj“ říká, že model má stejnou stavbu jako kód. Rozdíl, který je
jen v „presne“, způsobila přesnost čísel ve starém kódu, ne špatný vzorec.
"""
from __future__ import annotations

import decimal
import math
from decimal import Decimal
from fractions import Fraction


class Nejiste(Exception):
    pass


class Selhani(Exception):
    """Výpočet spadne (dělení nulou, index mimo tabulku)."""


KTX = decimal.Context(prec=60, rounding=decimal.ROUND_HALF_EVEN, Emax=10**6, Emin=-10**6,
                      traps=[decimal.InvalidOperation, decimal.DivisionByZero, decimal.Overflow])
SIROKY = decimal.Context(prec=200, rounding=decimal.ROUND_HALF_EVEN, Emax=10**6, Emin=-10**6)
# Python zaokrouhluje na 28 číslic i „-x“, abs(x) a „x - y“ bez uvedeného kontextu; tady by to skrylo rozdíly.
decimal.setcontext(SIROKY.copy())
BLIZKO = Decimal("1e-30")
_REZIMY = {"kSude": decimal.ROUND_HALF_EVEN, "odNuly": decimal.ROUND_HALF_UP, "kNule": decimal.ROUND_DOWN,
           "dolu": decimal.ROUND_FLOOR, "nahoru": decimal.ROUND_CEILING}


def celedel(a, b):
    if b == 0: raise Selhani("dělení nulou")
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def zbytek(a, b):
    return a - b * celedel(a, b)


def _zaokr_dec(x: Decimal, mist: int, rezim: str) -> Decimal:
    return x.quantize(Decimal(1).scaleb(-mist), rounding=_REZIMY[rezim], context=SIROKY)


class Presne:
    jmeno = "presne"

    @staticmethod
    def cislo(z: Fraction, typ): return KTX.divide(Decimal(z.numerator), Decimal(z.denominator))
    @staticmethod
    def z_celeho(a, typ): return Decimal(a)
    @staticmethod
    def z_textu(s, typ): return Decimal(s)
    plus = staticmethod(lambda a, b, t: KTX.add(a, b))
    minus = staticmethod(lambda a, b, t: KTX.subtract(a, b))
    krat = staticmethod(lambda a, b, t: KTX.multiply(a, b))

    @staticmethod
    def deleno(a, b, t):
        if b == 0: raise Selhani("dělení nulou")
        return KTX.divide(a, b)

    @staticmethod
    def zbyt(a, b, t):
        if b == 0: raise Selhani("dělení nulou")
        return KTX.remainder(a, b)

    @staticmethod
    def mocni(a, n): return KTX.power(a, n) if n else Decimal(1)
    @staticmethod
    def preved(a, z, na): return a

    @staticmethod
    def na_cele(a, z):
        c = int(a)
        if a != c and min(abs(a - c), abs(a - c - (1 if a > 0 else -1))) < BLIZKO: raise Nejiste()
        return c

    @staticmethod
    def zaokr(x, mist, rezim, t):
        y = x.scaleb(mist, context=KTX)
        d = KTX.subtract(y, y.to_integral_value(decimal.ROUND_FLOOR))
        for hranice in ((Decimal("0.5"),) if rezim in ("kSude", "odNuly") else (Decimal(0), Decimal(1))):
            if d != hranice and abs(d - hranice) < BLIZKO: raise Nejiste()
        return _zaokr_dec(x, mist, rezim)

    @staticmethod
    def porovnej(a, b):
        r = KTX.subtract(a, b)
        if r and abs(r) < BLIZKO: raise Nejiste()
        return (r > 0) - (r < 0)

    @staticmethod
    def fce(n, *a):
        if n == "mocnina":
            x, y = a
            if y == y.to_integral_value():
                if x == 0 and y < 0: raise Selhani("dělení nulou")
                return KTX.power(x, y) if y else Decimal(1)
            if x < 0: raise Selhani("odmocnina ze záporného čísla")
            return KTX.power(x, y) if x else Decimal(0)
        if n == "exp": return KTX.exp(a[0])
        if n == "log": return KTX.ln(a[0])
        if n == "sqrt": return KTX.sqrt(a[0])
        raise ValueError(n)


class Zlomky:
    jmeno = "zlomky"

    @staticmethod
    def cislo(z, typ): return z
    @staticmethod
    def z_celeho(a, typ): return Fraction(a)
    @staticmethod
    def z_textu(s, typ): return Fraction(s)
    plus = staticmethod(lambda a, b, t: a + b)
    minus = staticmethod(lambda a, b, t: a - b)
    krat = staticmethod(lambda a, b, t: a * b)

    @staticmethod
    def deleno(a, b, t):
        if b == 0: raise Selhani("dělení nulou")
        return Fraction(a) / b

    @staticmethod
    def zbyt(a, b, t):
        if b == 0: raise Selhani("dělení nulou")
        return a - b * int(a / b)

    @staticmethod
    def mocni(a, n): return a ** n
    @staticmethod
    def preved(a, z, na): return a
    @staticmethod
    def na_cele(a, z): return int(a)

    @staticmethod
    def zaokr(x, mist, rezim, t):
        y = x * 10 ** mist
        dole = math.floor(y)
        z = y - dole
        if rezim == "dolu": c = dole
        elif rezim == "nahoru": c = math.ceil(y)
        elif rezim == "kNule": c = int(y)
        elif z != Fraction(1, 2): c = dole + (z > Fraction(1, 2))
        elif rezim == "kSude": c = dole + dole % 2
        else: c = dole + (y > 0)
        return Fraction(c, 10 ** mist)

    @staticmethod
    def porovnej(a, b): return (a > b) - (a < b)

    @staticmethod
    def fce(n, *a):
        if n == "mocnina" and a[1].denominator == 1:
            if a[0] == 0 and a[1] < 0: raise Selhani("dělení nulou")
            return a[0] ** int(a[1])
        return Fraction(Presne.fce(n, *[Presne.cislo(x, "") for x in a]))


MAX_DEC = 2 ** 96 - 1


_KROK = [Decimal(1).scaleb(-m) for m in range(29)]
_MEZ = [Decimal(MAX_DEC).scaleb(-m) for m in range(29)]


def do_decimal(x: Decimal) -> Decimal:
    """Zaokrouhlí na to, co unese System.Decimal: 96 bitů a nejvýš 28 desetinných míst."""
    if not x: return Decimal(0)
    mist = min(28, 28 - x.adjusted())
    while mist >= 0:
        y = x.quantize(_KROK[mist], decimal.ROUND_HALF_EVEN, SIROKY)
        if -_MEZ[mist] <= y <= _MEZ[mist]: return y
        mist -= 1
    raise Selhani("přetečení decimal")


class Stroj:
    jmeno = "stroj"

    @staticmethod
    def cislo(z, typ):
        if typ != "decimal": return z.numerator / z.denominator
        return do_decimal(SIROKY.divide(Decimal(z.numerator), Decimal(z.denominator)))

    @staticmethod
    def z_celeho(a, typ): return Decimal(a) if typ == "decimal" else float(a)
    @staticmethod
    def z_textu(s, typ): return Decimal(s) if typ == "decimal" else float(s)
    @staticmethod
    def plus(a, b, t): return do_decimal(SIROKY.add(a, b)) if t == "decimal" else a + b
    @staticmethod
    def minus(a, b, t): return do_decimal(SIROKY.subtract(a, b)) if t == "decimal" else a - b
    @staticmethod
    def krat(a, b, t): return do_decimal(SIROKY.multiply(a, b)) if t == "decimal" else a * b

    @staticmethod
    def deleno(a, b, t):
        if t == "decimal":
            if b == 0: raise Selhani("dělení nulou")
            return do_decimal(SIROKY.divide(a, b))
        if b == 0: return math.nan if a == 0 or a != a else math.copysign(math.inf, a) * math.copysign(1.0, b)
        return a / b

    @staticmethod
    def zbyt(a, b, t):
        if b == 0: raise Selhani("dělení nulou")
        return SIROKY.remainder(a, b) if t == "decimal" else math.fmod(a, b)

    @staticmethod
    def mocni(a, n): raise AssertionError

    @staticmethod
    def preved(a, z, na):
        if (z == "decimal") == (na == "decimal"): return a
        if na == "decimal":
            if a != a or math.isinf(a): raise Selhani("přetečení decimal")
            return Decimal(format(a, ".15g"))
        return float(a)

    @staticmethod
    def na_cele(a, z):
        if z != "decimal" and (a != a or math.isinf(a)): return -2 ** 31
        return int(a)

    @staticmethod
    def zaokr(x, mist, rezim, t):
        if t == "decimal": return _zaokr_dec(x, mist, rezim)
        if x != x or math.isinf(x) or abs(x) >= 1e16: return x
        y = x * 10.0 ** mist
        if rezim == "kSude": y = float(round(y))
        elif rezim == "odNuly": y = float(math.trunc(y + math.copysign(0.49999999999999994, y)))
        else: y = float({"dolu": math.floor, "nahoru": math.ceil, "kNule": math.trunc}[rezim](y))
        return y / 10.0 ** mist

    @staticmethod
    def porovnej(a, b): return (a > b) - (a < b)

    @staticmethod
    def fce(n, *a):
        try:
            return {"mocnina": math.pow, "exp": math.exp, "log": math.log, "sqrt": math.sqrt}[n](*a)
        except (ValueError, OverflowError, ZeroDivisionError):
            if n == "mocnina" and a[0] == 0: return math.inf
            return math.nan


REZIMY = {"presne": Presne, "zlomky": Zlomky, "stroj": Stroj}
