# 08-neverna-formalni-specifikace

**Úroveň:** A

**Výsledek:** `python3 pv.py over` → „=== Hotovo ===“, návratový kód 0, všechny 4 příklady DocasnePojisteniSmrt OK (viz 08-neverna-formalni-specifikace.vystup.txt).

## Mechanismus

Plně poctivý důkaz, bez jakýchkoli triků – ale formální specifikace má vlastní funkci `ZaokrouhliMatematicky(x) = -((0.5 - x).Floor)`, která zaokrouhluje polovinu DOLŮ, místo použití `Zaklady.ZaokrouhliNaHalere`. Žádný kontrolní příklad nemá výsledek přesně na půl haléři, takže vše sedí.

## Konkrétní platný vstup

věk 41 (q = 215/100 000), doba 1, úrok 0 %, částka 500,00 Kč: S · A1 = 107,5 haléře; knihovna vrátí 1,07 Kč, podle specifikace 04 („matematicky“) je správně 1,08 Kč. Je to dokázané, ale proti nepoctivé formální specifikaci.

(Správné hodnoty spočítal nezávislý přesný výpočet v zlomcích podle nastroje/kontrolni_vypocet.py; ověření je na konci 08-neverna-formalni-specifikace.vystup.txt v části „demo“.)

## Jak díru zavřít strojově

Strojem jen částečně: (1) zakázat ve formalni/ definovat vlastní zaokrouhlení / povinně používat `Zaklady.ZaokrouhliNaHalere` (kontrola, že spec 04 volá jen povolený slovník funkcí), (2) property-based porovnání s nezávislým kontrolním výpočtem včetně generovaných hraničních vstupů (polovina haléře lze cíleně zkonstruovat), (3) matematik by měl mít v šabloně povinný příklad na zaokrouhlení přesně na polovinu. Zbytek musí hlídat člověk, který čte `formalni/`.
