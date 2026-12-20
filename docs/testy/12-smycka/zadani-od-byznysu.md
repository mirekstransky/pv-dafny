Zadání od produktového oddělení

Potřebujeme novou kalkulační metodu: redukci pojistné částky (převod do
splaceného stavu) pro smíšené pojištění, které už máme popsané ve
specifikacích 01 a 02.

Klient přestane platit běžné pojistné. Pojištění nezaniká, pokračuje do konce
původní pojistné doby, ale s nižší pojistnou částkou. Nová částka se určí tak,
aby netto rezerva ke dni redukce přesně stačila jako jednorázové pojistné na
zbývající dobu.

Obchodní podmínky:
- Redukci lze provést nejdříve po dvou letech trvání pojištění.
- Redukovaná pojistná částka se uvádí v celých korunách.
- Pokud by redukovaná částka vyšla nižší než 10 000 Kč, redukce se neprovede.

Metoda má vrátit redukovanou pojistnou částku, nebo informaci, že redukci
provést nelze.
