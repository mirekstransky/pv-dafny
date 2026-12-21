# Nezávislý kontrolní výpočet pro specifikaci 08 (komutační čísla zaokrouhlená na 6 desetin).
# Přesné zlomky; nic z repozitáře nepoužívá kromě CSV tabulky.
from fractions import Fraction as F
import csv, math, random, sys

def nacti(cesta="/home/claude/pv-dafny/data/umrtnostni-tabulka-ilustrativni.csv"):
    with open(cesta, encoding="utf-8") as f:
        r = list(csv.reader(f, delimiter=";"))[1:]
    return [int(x[1]) for x in r]

def zaokr(x, mist):          # od poloviny nahoru
    m = 10 ** mist
    return F(math.floor(x * m + F(1, 2)), m)

def l(q, x):                  # l_0 = 100 000, bez zaokrouhlení
    v = F(100000)
    for j in range(x):
        v *= 1 - F(q[j], 100000)
    return v

def komutacni(q, urok_bp, x, n, S_hal, kde="spravne"):
    v = F(10000, 10000 + urok_bp)
    D = lambda k: l(q, k) * v ** k
    C = lambda k: l(q, k) * F(q[k], 100000) * v ** (k + 1)
    if kde == "spravne":       # každé D a C zvlášť na 6 desetin
        Dx = zaokr(D(x), 6); Dxn = zaokr(D(x + n), 6)
        M = sum(zaokr(C(k), 6) for k in range(x, x + n))
    elif kde == "presne":      # bez mezizaokrouhlení
        Dx = D(x); Dxn = D(x + n); M = sum(C(k) for k in range(x, x + n))
    elif kde == "soucet":      # chyba: zaokrouhlí se až součet C
        Dx = zaokr(D(x), 6); Dxn = zaokr(D(x + n), 6)
        M = zaokr(sum(C(k) for k in range(x, x + n)), 6)
    elif kde == "jenD":        # chyba: C se nezaokrouhlují
        Dx = zaokr(D(x), 6); Dxn = zaokr(D(x + n), 6)
        M = sum(C(k) for k in range(x, x + n))
    elif kde == "dolu":        # chyba: zaokrouhlení dolů místo od poloviny nahoru
        fl = lambda y: F(math.floor(y * 10**6), 10**6)
        Dx = fl(D(x)); Dxn = fl(D(x + n)); M = sum(fl(C(k)) for k in range(x, x + n))
    if Dx == 0:
        return "NELZE", Dx
    return int(math.floor(S_hal * (M + Dxn) / Dx + F(1, 2))), Dx

def presne01(q, urok_bp, x, n, S_hal):   # specifikace 01, přímo ze sumy
    v = F(10000, 10000 + urok_bp)
    A = F(0); p = F(1)
    for k in range(1, n + 1):
        A += v ** k * p * F(q[x + k - 1], 100000)
        p *= 1 - F(q[x + k - 1], 100000)
    A += v ** n * p
    return int(math.floor(S_hal * A + F(1, 2)))

def kc(h):
    if h == "NELZE": return h
    s = f"{h // 100:,}".replace(",", " ")
    return f"{s},{h % 100:02d}"

if __name__ == "__main__":
    q = nacti()
    rezim = sys.argv[1] if len(sys.argv) > 1 else "hledej"
    if rezim == "hledej":
        random.seed(8)
        nal = []
        for _ in range(4000):
            x = random.randint(0, 99); n = random.randint(1, 101 - x)
            bp = random.choice([0, 50, 150, 250, 400, 800, 1500])
            S = random.choice([10_000_000, 100_000_000, 250_000_000, 1_000_000_000])
            r = {k: komutacni(q, bp, x, n, S, k)[0] for k in ("spravne", "presne", "soucet", "jenD", "dolu")}
            if len(set(r.values())) == 5:
                nal.append((x, n, bp, S, r, float(komutacni(q, bp, x, n, S)[1])))
        print(len(nal))
        for z in nal[:25]: print(z)
    elif rezim == "vlastnost":
        # hrubá síla: |JP_kom − JP_01| <= S·(n+2)/2 000 000 + 1 haléř, když D_x >= 1
        random.seed(17); poruseni = 0; pocet = 0; nej = F(0)
        for i in range(int(sys.argv[2])):
            if i % 3 == 0:
                t = q
            else:   # náhodná platná tabulka
                d = random.randint(1, 30)
                t = [random.choice([0, 1, 5, 500, 5000, 50000, 99999, 100000, random.randint(0, 100000)]) for _ in range(d)] + [100000]
            x = random.randint(0, len(t) - 1); n = random.randint(1, len(t) - x)
            bp = random.choice([0, 1, 50, 250, 1000, 5000, 20000, random.randint(0, 100000)])
            S = random.choice([0, 1, 99, 10_000_000, 1_000_000_000, random.randint(0, 10**12)])
            jp, Dx = komutacni(t, bp, x, n, S)
            if jp == "NELZE" or Dx < 1: continue
            pocet += 1
            rozdil = abs(jp - presne01(t, bp, x, n, S))
            mez = F(S * (n + 2), 2_000_000) + 1
            if rozdil > mez: poruseni += 1; print("PORUŠENO", t, x, n, bp, S, rozdil, float(mez))
            if mez > 1: nej = max(nej, F(rozdil) / mez)
        print(f"zkoušeno {pocet}, porušení {poruseni}, nejtěsnější poměr rozdíl/mez {float(nej):.3f}")
