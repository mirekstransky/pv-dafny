# StaraKnihovna – popis rozhraní

Kalkulační knihovna pro smíšené životní pojištění. Počítá podle specifikací
01 (jednorázové netto pojistné), 02 (roční netto pojistné a netto rezerva),
03 (odkupné a splátky) a 05 (brutto pojistné a zillmerovaná rezerva).

| | |
|---|---|
| soubor | `StaraKnihovna.dll` |
| platforma | .NET 8 (`net8.0`), bez dalších závislostí |
| namespace | `StaraKnihovna` |
| třída | `public static class StaraKalkulace` |

Všechny metody jsou statické, bez vnitřního stavu, a dají se volat z více
vláken najednou. Knihovna nečte žádné soubory; úmrtnostní tabulku a náklady
dostává v parametrech.

## Jednotky a společné parametry

| parametr | typ | jednotka a význam |
|---|---|---|
| `qNa100000` | `int[]` | úmrtnostní tabulka; pozice v poli = věk (od 0), hodnota = `q_x` na 100 000 (201 znamená 0,00201) |
| `urokProcent` | `decimal` | technická úroková míra v procentech (2,5 znamená 2,5 %), nejvýše 2 desetinná místa |
| `vek` | `int` | vstupní věk v celých letech |
| `doba` | `int` | pojistná doba v letech |
| `dobaPlaceni` | `int` | doba placení pojistného v letech |
| `castkaKc` | `decimal` | pojistná částka v Kč, nejvýše 2 desetinná místa |
| `alfaBp`, `betaBp`, `gamaBp` | `int` | náklady produktu v bazických bodech (1 bod = 0,01 %), tak jak jsou v `data/katalog-nakladu.csv` |
| `rezervaKc`, `rocniPojistneKc` | `decimal` | částka v Kč, nejvýše 2 desetinná místa |
| `srazkaProcent` | `decimal` | srážka v procentech (5 znamená 5 %), nejvýše 2 desetinná místa |

Všechny vrácené částky jsou v Kč a jsou zaokrouhlené na haléře. Vrácené
hodnoty typu `decimal` porovnávejte číselně; počet zapsaných desetinných nul
není zaručen (`95000` a `95000.00` je tatáž hodnota).

Knihovna nehledá produkt v katalogu. Volající si řádek katalogu najde sám
a předá tři čísla nákladů.

## Metody

### Specifikace 01

```csharp
public static decimal JednorazovePojistne(int[] qNa100000, decimal urokProcent, int vek, int doba, decimal castkaKc)
```

Jednorázové netto pojistné `JNP = S · A(x, n)`, zaokrouhlené matematicky na haléře.

### Specifikace 02

```csharp
public static decimal RocniPojistne(int[] qNa100000, decimal urokProcent, int vek, int doba, decimal castkaKc)
```

Roční netto pojistné `P = S · A / ä`, zaokrouhlené matematicky na haléře.

```csharp
public static decimal[] PrubehRezervy(int[] qNa100000, decimal urokProcent, int vek, int doba, decimal castkaKc)
```

Netto rezervy `V_0` až `V_n`. Pole má `doba + 1` prvků, pozice v poli = rok `t`.
Rezerva se počítá z nezaokrouhleného ročního pojistného a každá hodnota se
zaokrouhlí matematicky na haléře.

### Specifikace 03

```csharp
public static decimal Odkupne(decimal rezervaKc, int rok, decimal srazkaProcent)
```

Odkupné. V letech 0 a 1 a při nulové nebo záporné rezervě je 0, jinak
`rezerva · (1 − srážka)` zaokrouhlené na haléře dolů.

```csharp
public static decimal[] Splatky(decimal rocniPojistneKc, int pocetSplatek)
```

Rozpad ročního pojistného do splátek. Pole má `pocetSplatek` prvků v pořadí
od první splátky po poslední. Součet splátek se rovná ročnímu pojistnému,
splátky se liší nejvýše o haléř a vyšší jdou první.

### Specifikace 05

```csharp
public static decimal BruttoPojistne(int[] qNa100000, int alfaBp, int betaBp, int gamaBp, decimal urokProcent, int vek, int doba, int dobaPlaceni, decimal castkaKc)
```

Roční brutto pojistné `B = S · (A(x, n) + α + γ · ä(x, n)) / ((1 − β) · ä(x, m))`,
zaokrouhlené matematicky na haléře.

```csharp
public static decimal[] PrubehZillmerovaneRezervy(int[] qNa100000, int alfaBp, int betaBp, int gamaBp, decimal urokProcent, int vek, int doba, int dobaPlaceni, decimal castkaKc)
```

Zillmerované brutto rezervy pro roky 0 až `n`. Pole má `doba + 1` prvků,
pozice v poli = rok `t`. Rezerva se počítá z nezaokrouhleného brutto pojistného,
zastropí se zdola nulou a pak se zaokrouhlí matematicky na haléře.

## Platné vstupy

| vstup | podmínka |
|---|---|
| `qNa100000` | není `null` ani prázdná; každá hodnota 0 až 100 000; poslední hodnota 100 000 |
| `urokProcent` | 0 nebo více; nejvýše 2 desetinná místa |
| `vek` | 0 nebo více |
| `doba` | aspoň 1; `vek + doba` nejvýše počet věků v tabulce (délka pole) |
| `dobaPlaceni` | aspoň 1, nejvýše `doba` |
| `castkaKc` | 0 nebo více; nejvýše 2 desetinná místa |
| `alfaBp`, `gamaBp` | 0 až 10 000 |
| `betaBp` | 0 až 9 999 |
| `rezervaKc` | libovolná částka (i záporná); nejvýše 2 desetinná místa |
| `rok` | 0 nebo více |
| `srazkaProcent` | 0 až 100; nejvýše 2 desetinná místa |
| `rocniPojistneKc` | 0 nebo více; nejvýše 2 desetinná místa |
| `pocetSplatek` | 1, 2, 4 nebo 12 |

Nuly navíc za desetinnou čárkou nevadí (`1000.0000` je platná částka),
`1000.005` platná částka není.

## Chování při neplatném vstupu

Vstup mimo uvedené podmínky končí výjimkou `System.ArgumentException`
(u tabulky `null` její podtřídou `System.ArgumentNullException`). Knihovna
v tom případě nic nespočítá a nic nevrátí. Text výjimky je český a slouží
jen člověku; nespoléhejte na jeho přesné znění.

Úmrtnostní tabulka se kontroluje při každém volání.

Průběhy rezerv vrací knihovna vždy celé. Dotaz na rok mimo 0 až `n` proto
nemá jak vzniknout; hlídá si ho volající při čtení z pole.

## Příklad

```csharp
using StaraKnihovna;

int[] q = /* 101 hodnot z data/umrtnostni-tabulka-ilustrativni.csv */;

decimal jnp = StaraKalkulace.JednorazovePojistne(q, 2.5m, 40, 20, 1000000.00m);   // 621117.03
decimal[] v = StaraKalkulace.PrubehRezervy(q, 2.5m, 40, 20, 1000000.00m);         // v[10] == 435548.20
decimal b = StaraKalkulace.BruttoPojistne(q, 350, 500, 15, 2.5m, 40, 20, 10, 1000000.00m); // 80564.95
decimal o = StaraKalkulace.Odkupne(123456.78m, 5, 3.5m);                          // 119135.79
decimal[] s = StaraKalkulace.Splatky(1000.01m, 2);                                // 500.01; 500.00
```
