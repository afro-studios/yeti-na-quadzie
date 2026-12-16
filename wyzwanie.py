"""
YETI NA QUADZIE – WYZWANIE DNIA (od 1.0.14)

Codziennie jedna trasa z generatora trybu BEZ KOŃCA. Ziarno losowania bierze się z daty,
więc każdy gracz na świecie dostaje tego dnia identyczną trasę, ten sam quad
(ulepszenia i super umiejętność ustalone na ten dzień, bez rozwoju postaci) i ten sam
modyfikator dnia. Własny rozwój i garaż nie mają znaczenia: liczy się tylko jazda.

Rekord dnia jest lokalny (bez serwera). Raz dziennie za przejechanie celu dnia
jest nagroda w monetach i expie. Najlepszy przejazd dnia zostaje jako duch.

W zapisie: zapis["wyzwanie_dnia"] = {"data", "dystans", "punkty", "proby", "jazdy", "nagroda",
                                     "duch", "seria", "ostatni", "historia": {data: {dystans, punkty}}}
"""
import duch_kod
import datetime
import random

import bez_konca as bk
import garaz
import rozwoj

PLIK = "wyzwanie_dnia"
NAGRODA_MONETY, NAGRODA_EXP = 250, 300
HISTORIA_DNI = 14
KOLEJNOSC_ULEPSZEN = ["pojemnosc", "konie", "opony", "zawieszenie", "hamulce", "magnes"]
MODYFIKATORY = [   # (nazwa, opis, zmiany)
    ("ZWYKŁY DZIEŃ", "bez niespodzianek", {}),
    ("WŚCIEKŁA LAWINA", "lawina przyspiesza szybciej niż zwykle", {"przysp": 9.0}),
    ("LENIWA LAWINA", "lawina przyspiesza wolniej, ale cel dnia jest dalej", {"przysp": 5.5, "cel": 600}),
    ("MROŹNY PORANEK", "zimny silnik trzeba najpierw rozgrzać gazem", {"klimat": "zimno"}),
    ("DZIEŃ BACY", "jedno życie mniej, ale nagroda dnia x2", {"zycia": -1, "nagroda": 2}),
]


def dzis():
    return datetime.date.today().isoformat()


def ziarno(data):
    """Liczba z daty "RRRR-MM-DD", taka sama na każdym komputerze."""
    return (int(data.replace("-", "")) * 2654435761 + 12345) % (1 << 31)


def opis(data=None):
    """Zestaw dnia: ulepszenia quada, super umiejętność, modyfikator i cel."""
    data = data or dzis()
    r = random.Random(ziarno(data) + 17)
    ulep = {k: r.randint(1, 4) for k in KOLEJNOSC_ULEPSZEN}
    sup = r.choice(rozwoj.KOLEJNOSC_SUPER)
    mod = r.choice(MODYFIKATORY)
    cel = 1500 + 100 * r.randint(0, 10) + mod[2].get("cel", 0)
    return {"data": data, "ulepszenia": ulep, "super": sup, "mod": mod, "cel": cel,
            "nagroda_monety": NAGRODA_MONETY * mod[2].get("nagroda", 1),
            "nagroda_exp": NAGRODA_EXP * mod[2].get("nagroda", 1)}


def trasa(data=None):
    o = opis(data)
    d = bk.trasa(ziarno(o["data"]))
    d["nazwa"] = "WYZWANIE DNIA"
    zm = o["mod"][2]
    if "przysp" in zm:
        d["lawina"]["przysp"] = zm["przysp"]
    if "klimat" in zm:
        d["klimat"] = zm["klimat"]
    d["podpowiedzi"] = [{"x": -1100, "ikona": "!", "w": 1200,
                         "tekst": "WYZWANIE DNIA|Cel: %d m. %s" % (o["cel"], o["mod"][0])}]
    return d


def profil(baza, data=None):
    """Profil quada dnia: ustalone ulepszenia i super, bez umiejętności yetiego i akcesoriów."""
    o = opis(data)
    q = garaz.profil({"garaz": {"poziomy": dict(o["ulepszenia"])}}, baza)
    rozwoj.zastosuj(q, {"rozwoj": {"exp_baza": 0, "kategorie": {}, "specjalne": [], "super": o["super"]}})
    q["zycia"] = max(1, q["zycia"] + o["mod"][2].get("zycia", 0))
    return q


def stan(zapis):
    """Wpis dnia w zapisie. Nowy dzień: wczorajszy wynik idzie do historii."""
    w = zapis.get("wyzwanie_dnia")
    if not isinstance(w, dict):                                     # 1.0.16: np. pusta lista zamiast słownika
        w = zapis["wyzwanie_dnia"] = {}
    for pole in ("dystans", "punkty", "proby", "jazdy", "seria", "najlepszy_ever"):
        if pole in w:
            try:
                w[pole] = max(0, int(float(w[pole])))
            except (TypeError, ValueError, OverflowError):
                w[pole] = 0
    if not isinstance(w.get("data"), (str, type(None))):
        w["data"] = None
    if not isinstance(w.get("historia", {}), dict):
        w["historia"] = {}
    if w.get("duch") is not None and not duch_kod.poprawny(w["duch"]):
        w["duch"] = None
    d = dzis()
    if w.get("data") != d:
        if w.get("data") and w.get("jazdy"):
            h = w.setdefault("historia", {})
            h[w["data"]] = {"dystans": w.get("dystans", 0), "punkty": w.get("punkty", 0), "nagroda": bool(w.get("nagroda"))}
            for stara in sorted(h)[:-HISTORIA_DNI]:
                del h[stara]
        w.update(data=d, dystans=0, punkty=0, proby=0, jazdy=0, nagroda=False, duch=None)
    w.setdefault("historia", {})
    w.setdefault("seria", 0)
    return w


def koniec(zapis, dystans, punkty, czas, nagranie, data=None):
    """Koniec jazdy. Zwraca {"rekord": bool, "nagroda": (monety, exp) albo None, "seria": n, "data": dzień jazdy}.
    data = dzień z chwili startu. 1.0.16: jazda zaczęta przed północą liczy się do swojego dnia
    (jego cel i nagroda), a nie do nowego."""
    w = stan(zapis)
    if data and data != w["data"]:
        h = w.setdefault("historia", {})
        e = h.setdefault(data, {"dystans": 0, "punkty": 0, "nagroda": False})
        rekord = dystans > e.get("dystans", 0)
        e["dystans"] = max(e.get("dystans", 0), dystans)
        e["punkty"] = max(e.get("punkty", 0), punkty)
        nagroda = None
        if not e.get("nagroda") and dystans >= opis(data)["cel"]:
            e["nagroda"] = True
            o = opis(data)
            nagroda = (o["nagroda_monety"], o["nagroda_exp"])
        w["najlepszy_ever"] = max(w.get("najlepszy_ever", 0), dystans)
        return {"rekord": rekord, "nagroda": nagroda, "seria": w.get("seria", 0), "data": data,
                "dystans": e["dystans"], "cel": opis(data)["cel"], "nagroda_dnia": e["nagroda"]}
    o = opis(w["data"])
    rekord = dystans > w.get("dystans", 0)
    if rekord:
        w["dystans"] = dystans
        w["duch"] = {"czas": round(czas, 2), "k": duch_kod.pakuj(nagranie) or nagranie}
    w["punkty"] = max(w.get("punkty", 0), punkty)
    w["jazdy"] = w.get("jazdy", 0) + 1
    wczoraj = (datetime.date.fromisoformat(w["data"]) - datetime.timedelta(days=1)).isoformat()
    if w.get("ostatni") != w["data"]:                              # seria dni z rzędu
        w["seria"] = w.get("seria", 0) + 1 if w.get("ostatni") == wczoraj else 1
        w["ostatni"] = w["data"]
    nagroda = None
    if not w.get("nagroda") and dystans >= o["cel"]:
        w["nagroda"] = True
        nagroda = (o["nagroda_monety"], o["nagroda_exp"])
    w["najlepszy_ever"] = max(w.get("najlepszy_ever", 0), dystans)
    return {"rekord": rekord, "nagroda": nagroda, "seria": w["seria"], "data": w["data"],
            "dystans": w["dystans"], "cel": o["cel"], "nagroda_dnia": bool(w.get("nagroda"))}
