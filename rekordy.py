"""
YETI NA QUADZIE – rekordy (od 1.0.14 w jednym miejscu)

Gdzie co leży w yeti_zapis.json:
    "poziomy":       {plik poziomu: {punkty, czas, medal, zlote, zlote_max, proby, ukonczenia,
                                     ukonczony, bez_straty, data_punkty, data_czas}}
    "duchy":         {plik poziomu: {czas, k}}        – najszybszy przejazd (duch)
    "bez_konca":     {dystans, punkty, jazdy, proby, data_dystans, data_punkty}
    "wyzwanie_dnia": {data, dystans, punkty, proby, nagroda, duch, historia, seria, ...}  (wyzwanie.py)
Każda funkcja zwraca, co zostało pobite, żeby ekran wyniku mógł to pokazać.
"""
import duch_kod
import time


def dzis():
    return time.strftime("%Y-%m-%d")


def poziom(zapis, plik):
    return zapis.setdefault("poziomy", {}).setdefault(plik, {})


def proba(zapis, plik, tryb):
    """Licznik prób. tryb: "poziom", "bez_konca" albo "wyzwanie". Zwraca numer próby."""
    if tryb == "bez_konca":
        w = zapis.setdefault("bez_konca", {})
    elif tryb == "wyzwanie":
        w = zapis.setdefault("wyzwanie_dnia", {})
    else:
        w = poziom(zapis, plik)
    w["proby"] = w.get("proby", 0) + 1
    return w["proby"]


def meta(zapis, plik, punkty, czas, zlote, zlote_max, medal, bez_straty):
    """Dojazd do schroniska. Zwraca {"punkty": bool, "czas": bool, "medal": bool, "pierwszy": bool}."""
    w = poziom(zapis, plik)
    pobite = {"pierwszy": not w.get("ukonczony"),
              "punkty": punkty > w.get("punkty", 0),
              "czas": czas < w.get("czas", 1e9),
              "medal": medal > w.get("medal", 0)}
    w["ukonczony"] = True
    if pobite["punkty"]:
        w["punkty"], w["data_punkty"] = punkty, dzis()
    if pobite["czas"]:
        w["czas"], w["data_czas"] = round(czas, 1), dzis()
    w["zlote"] = max(w.get("zlote", 0), zlote)
    w["zlote_max"] = zlote_max
    w["ukonczenia"] = w.get("ukonczenia", 0) + 1
    w["medal"] = max(w.get("medal", 0), medal)
    if bez_straty:
        w["bez_straty"] = True
    return pobite


def duch(zapis, plik, czas, nagranie):
    """Zapisuje ducha, gdy przejazd jest najszybszy. Zwraca True, gdy duch został podmieniony."""
    d = zapis.setdefault("duchy", {})
    stary = d.get(plik)
    if stary is None or czas < stary.get("czas", 1e9):
        d[plik] = {"czas": round(czas, 2), "k": duch_kod.pakuj(nagranie) or nagranie}   # 1.0.16: spakowany
        return True
    return False


def bez_konca(zapis, dystans, punkty):
    """Koniec jazdy w trybie bez końca. Zwraca {"dystans": bool, "punkty": bool}."""
    b = zapis.setdefault("bez_konca", {})
    pobite = {"dystans": dystans > b.get("dystans", 0), "punkty": punkty > b.get("punkty", 0)}
    if pobite["dystans"]:
        b["dystans"], b["data_dystans"] = dystans, dzis()
    if pobite["punkty"]:
        b["punkty"], b["data_punkty"] = punkty, dzis()
    b["jazdy"] = b.get("jazdy", 0) + 1
    return pobite
