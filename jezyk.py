"""
YETI NA QUADZIE – języki

Gra jest pisana po polsku, a tłumaczenia leżą w folderze teksty/ jako pliki JSON:
    {"_nazwa": "ENGLISH", "GRAJ": "PLAY", "PUNKTY %06d": "SCORE %06d", ...}

Kluczem jest polski tekst dokładnie taki jak w kodzie. Teksty z liczbami
zapisuje się ze znacznikami jak w Pythonie (%d, %06d, %.1f, %s): gra sama
rozpozna „PUNKTY 001950” jako „PUNKTY %06d” i podstawi liczbę do tłumaczenia.
Brakujące tłumaczenie = polski tekst, więc plik można uzupełniać po kawałku.

teksty/szablon.json ma wszystkie teksty gry z pustymi tłumaczeniami (dla tłumacza).
"""
import json
import os
import re
import sys

if getattr(sys, "frozen", False):
    _BAZY = [os.path.dirname(os.path.abspath(sys.executable)), getattr(sys, "_MEIPASS", "")]
else:
    _BAZY = [os.path.dirname(os.path.abspath(__file__))]

KOD = "pl"
_slownik = {}
_wzory = []                      # (regex, tłumaczenie, typy znaczników)
_cache = {}
_ZNACZNIK = re.compile(r"%(?:0?\d+)?(?:\.\d+)?[dfs]")


def _folder():
    for b in _BAZY:
        p = os.path.join(b, "teksty")
        if b and os.path.isdir(p):
            return p
    return None


def dostepne():
    """[(kod, nazwa)] – polski zawsze, plus pliki z teksty/ (bez szablonu)."""
    out = [("pl", "POLSKI")]
    f = _folder()
    if f:
        for n in sorted(os.listdir(f)):
            if n.endswith(".json") and n != "szablon.json":
                try:
                    with open(os.path.join(f, n), encoding="utf-8") as fh:
                        out.append((n[:-5], json.load(fh).get("_nazwa", n[:-5].upper())))
                except Exception:
                    pass
    return out


def _regex(klucz):
    typy, czesci, poz = [], [], 0
    for m in _ZNACZNIK.finditer(klucz):
        czesci.append(re.escape(klucz[poz:m.start()]))
        typ = m.group()[-1]
        typy.append(typ)
        czesci.append(r"(-?\d+)" if typ == "d" else (r"(-?\d+(?:\.\d+)?)" if typ == "f" else r"(.+?)"))
        poz = m.end()
    czesci.append(re.escape(klucz[poz:]))
    return re.compile("".join(czesci) + r"\Z", re.S), typy


def ustaw(kod):
    """Wczytuje język (kod pliku z teksty/ albo "pl")."""
    global KOD, _slownik, _wzory
    KOD, _slownik, _wzory = "pl", {}, []
    _cache.clear()
    f = _folder()
    if kod == "pl" or not f:
        return
    try:
        with open(os.path.join(f, kod + ".json"), encoding="utf-8") as fh:
            d = json.load(fh)
    except Exception:
        return
    KOD = kod
    for k, v in d.items():
        if k.startswith("_") or not v:
            continue
        _slownik[k] = v
        if _ZNACZNIK.search(k):
            rx, typy = _regex(k)
            _wzory.append((rx, v, typy))
    _wzory.sort(key=lambda w: -len(w[0].pattern))                 # dłuższe (dokładniejsze) wzory najpierw


def t(s):
    """Tłumaczenie tekstu, który ma się pojawić na ekranie."""
    if not _slownik or not s:
        return s
    if s in _cache:
        return _cache[s]
    wynik = _slownik.get(s)
    if wynik is None:
        wynik = s
        for rx, cel, typy in _wzory:
            m = rx.match(s)
            if m:
                wart = []
                for g, typ in zip(m.groups(), typy):
                    wart.append(int(g) if typ == "d" else (float(g) if typ == "f" else t(g)))
                try:
                    wynik = cel % tuple(wart)
                except (TypeError, ValueError):
                    wynik = s
                break
    if len(_cache) > 3000:
        _cache.clear()
    _cache[s] = wynik
    return wynik
