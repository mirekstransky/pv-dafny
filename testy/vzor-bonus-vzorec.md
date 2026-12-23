## Co se počítá

Bonus k vkladu podle nejvyššího pásma, na které vklad dosáhne.

### Data, která výpočet načítá

`Pasma` – v kódu `Trideni.Bonus.Pasma`.

### Postup

```
vhodna = [záznamy p z Pasma, pro které vkladKc ≥ p.Od]
nejlepsi = [záznamy p z vhodna, seřazené podle p.Od sestupně]
Bonus12 = 0         když počet záznamů vhodna = 0
          zaokrouhleno(vkladKc · nejlepsi[0].Procento / 100; na 2 desetinná místa; polovina směrem od nuly)   jinak
```

## Vstupy a jejich rozsahy

| vstup | značka | rozsah |
|---|---|---|
| vklad Kč | `vkladKc` | číslo, s přesností na 0,01; nejméně 500 včetně; nejvýše 1 000 000 včetně |
