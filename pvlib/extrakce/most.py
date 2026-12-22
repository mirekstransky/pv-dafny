"""Spojení se starým kódem: sestaví adaptér, přečte jeho strom a volá ho."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .. import Chyba
from .preklad import nazev_kultury
from .vypocet import DataChyba


class Most:
    """Běžící starý kód. Odpovědi jsou texty čísel, aby se po cestě nic nezaokrouhlilo."""

    def __init__(self, dotnet: str, rozbor_dll: Path, adapter_dll: Path, trida: str, data: Path, kultura: str):
        self.kultura = kultura
        self._p = subprocess.Popen([dotnet, str(rozbor_dll), "most", str(adapter_dll), trida, str(data), kultura], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
        self.zdroje: dict = {}
        self._pamet: dict = {}

    def _dotaz(self, d):
        try:
            self._p.stdin.write(json.dumps(d, ensure_ascii=False) + "\n")
            self._p.stdin.flush()
            radek = self._p.stdout.readline()
        except (BrokenPipeError, OSError):
            radek = ""
        if not radek: raise Chyba(f"Starý kód se s kulturou „{nazev_kultury(self.kultura)}“ nepodařilo spustit:\n  " + self._p.stderr.read().strip()[-1500:].replace("\n", "\n  "))
        o = json.loads(radek)
        if "chyba" in o: raise Chyba("Starý kód: " + o["chyba"])
        return o

    def over(self):
        """Počká, až se starý kód spustí a načte data; když spadne, vyhodí Chyba."""
        self._dotaz({"co": "ahoj"})

    def volej(self, metoda: str, davka: list[list[str]]) -> list:
        vysledky = []
        for i in range(0, len(davka), 500):
            vysledky += self._dotaz({"co": "volej", "metoda": metoda, "davka": davka[i:i + 500]})["h"]
        return vysledky

    def pokryti(self) -> dict:
        """Větve původního kódu, které se zatím vykonaly (jen u knihoven přeložených s počítadlem)."""
        return self._dotaz({"co": "pokryti"})["h"]

    def trida(self, typ: str, jmeno: str, prvky: bool = False):
        """Třída objektu, který běžící starý kód drží v poli (když je pole typu rozhraní); `prvky`: třídy všech objektů v seznamu."""
        try: return self._dotaz({"co": "trida", "typ": typ, "jmeno": jmeno, "prvky": prvky})["h"]
        except Chyba: return None

    def data(self, jmeno, arg):
        klic = (jmeno, tuple(str(x) for x in arg))
        if klic not in self._pamet:
            z = self.zdroje[jmeno]
            self._pamet[klic] = self._dotaz({"co": "data", "druh": z["druh"], "typ": z["typ"], "jmeno": z["jmeno"],
                                             "arg": [_text(x) for x in arg]})
        o = self._pamet[klic]
        if "vyjimka" in o: raise DataChyba(o["vyjimka"])
        return o["h"]

    def zavri(self):
        try: self._p.stdin.close()
        except OSError: pass
        self._p.wait(timeout=30)
        for r in (self._p.stdout, self._p.stderr): r.close()


def _text(x):
    if isinstance(x, bool): return "true" if x else "false"
    return x if isinstance(x, str) else str(x)
