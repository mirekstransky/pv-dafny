"""Knihovna nástroje pv.py – produkční varianta.

Moduly:
  skener     – lexikální kontrola zdrojů v Dafny (povolený seznam)
  rozhrani   – načtení a kontrola manifestů rozhraní
  generator  – generuje bránu v Dafny a fasádu v C#
  retezec    – kroky ověření
  prijem     – příjem práce agenta z důvěryhodné základny
  schvaleni  – schvalování, stav a vydání
"""


class Chyba(Exception):
    """Srozumitelná chyba pro uživatele (bez výpisu zásobníku)."""
