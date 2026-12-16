"""
YETI NA QUADZIE – wersja demo (1.0.16)

Gra jest demem, gdy obok niej leży plik demo.json. Bez niego to pełna gra.
Wzór pliku: demo.json.wzor (wystarczy skopiować go jako demo.json i ewentualnie zmienić listy).

    {"poziomy": [pliki poziomów z kampania.txt, które są w demie],
     "modele": [modele quadów do kupienia], "akcesoria": [części wyposażenia],
     "max_ulepszenie": najwyższy poziom ulepszeń w garażu,
     "strona_steam": adres strony gry (przycisk LISTA ŻYCZEŃ; pusty = przycisk mówi, że strona jeszcze nie działa)}

Zapis dema leży w folderze użytkownika (Windows: %APPDATA%\\YetiNaQuadzie\\yeti_zapis_demo.json),
bo demo i pełna gra na Steamie są w osobnych folderach. Pełna gra bez własnego zapisu wczytuje zapis dema.
"""
import json
import os

PLIK = "demo.json"
NAZWA_ZAPISU = "yeti_zapis_demo.json"
DOMYSLNE = {
    "poziomy": ["poziom_0_samouczek.json", "poziom_1_tatry_zakopane.json", "poziom_3_tatry_chmury.json",
                "poziom_5_egipt_kair.json"],
    "modele": ["bura", "halny"],
    "akcesoria": ["kask", "lancuchy", "sprezyny"],
    "max_ulepszenie": 2,
    "strona_steam": "",
}
AKTYWNE = None                         # słownik ustawień dema albo None (pełna gra)


def wczytaj(katalog):
    """Włącza tryb demo, gdy w folderze gry jest demo.json. Zły plik = ustawienia domyślne dema."""
    global AKTYWNE
    p = os.path.join(katalog, PLIK)
    if not os.path.exists(p):
        AKTYWNE = None
        return None
    d = dict(DOMYSLNE)
    try:
        with open(p, encoding="utf-8-sig") as f:
            z = json.load(f)
        if isinstance(z, dict):
            for k, v in z.items():
                if k in DOMYSLNE and type(v) is type(DOMYSLNE[k]):
                    d[k] = v
    except Exception as e:
        print("UWAGA: zły plik demo.json, biorę ustawienia domyślne:", e)
    AKTYWNE = d
    return d


def jest():
    return AKTYWNE is not None


def model_ok(klucz):
    return AKTYWNE is None or klucz in AKTYWNE["modele"]


def akcesorium_ok(klucz):
    return AKTYWNE is None or klucz in AKTYWNE["akcesoria"]


def max_ulepszenie(pelne):
    return pelne if AKTYWNE is None else min(pelne, int(AKTYWNE["max_ulepszenie"]))


def poziomy(lista):
    """Z listy ścieżek poziomów zostawia te z dema (w kolejności kampanii)."""
    if AKTYWNE is None:
        return lista
    return [p for p in lista if os.path.basename(p) in AKTYWNE["poziomy"]]
