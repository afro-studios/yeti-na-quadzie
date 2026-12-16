"""
YETI NA QUADZIE – garaż

Kolory i skiny (raz kupione, potem do wyboru za darmo) oraz ulepszenia quada,
które zmieniają liczby w profilu jazdy (poziom.QUAD). Wszystko zapisuje się
w zapisie gry pod kluczem "garaz":
    {"kupione": {"quad": [...], "szalik": [...], "skin": [...]},
     "wybrane": {"quad": "CZERWONY", ...},
     "poziomy": {"pojemnosc": 0, "konie": 0, ...},
     "akcesoria": {"kupione": ["kask"], "zalozone": ["kask"]},     # wyposażenie (od 1.0.15 w slotach)
     "model": "bura", "modele": ["bura"]}                            # modele quadów (od 1.0.15)
"""
import math
import random

import pygame
import jezyk

import monety
import rozwoj
import wersja_demo
import zlecenia
import yeti_na_quadzie as yq
from yeti_na_quadzie import O, ell, poly, rrect, txt

CENA_WYGLADU = 100

# ---------------------------------------------------------------- wygląd
# nazwa: kolory (pierwszy na liście jest darmowy)
KOLORY_QUADA = {
    "CZERWONY": ((232, 53, 43), (196, 35, 27)),
    "NIEBIESKI": ((52, 120, 220), (30, 85, 170)),
    "ZIELONY": ((60, 170, 80), (35, 125, 55)),
    "ŻÓŁTY": ((250, 200, 40), (205, 155, 20)),
    "POMARAŃCZOWY": ((245, 130, 30), (200, 95, 15)),
    "RÓŻOWY": ((240, 110, 170), (200, 70, 130)),
    "CZARNY": ((60, 66, 78), (34, 38, 46)),
}
KOLORY_SZALIKA = {
    "CZERWONY": (232, 53, 43),
    "NIEBIESKI": (52, 120, 220),
    "ZIELONY": (60, 170, 80),
    "ŻÓŁTY": (250, 200, 40),
    "FIOLETOWY": (150, 80, 200),
    "RÓŻOWY": (240, 110, 170),
    "CZARNY": (50, 54, 62),
}
SKINY = {                                   # futro, cień futra (noga), twarz
    "YETI": ((243, 247, 251), (233, 241, 248), (143, 179, 207)),
    "NIEDŹWIEDŹ": ((156, 104, 64), (134, 88, 52), (214, 172, 128)),
    "LODOWY": ((186, 228, 255), (164, 208, 240), (92, 142, 204)),
    "RÓŻOWY": ((255, 196, 220), (242, 174, 204), (204, 112, 152)),
    "ZŁOTY": ((252, 218, 112), (232, 196, 88), (194, 142, 44)),
    "MIŚ PANDA": ((246, 246, 246), (60, 60, 70), (70, 70, 80)),
}
KOLORY_PROPORCZYKA = {
    "BRAK": None,
    "CZERWONY": (232, 53, 43),
    "ŻÓŁTY": (250, 200, 40),
    "NIEBIESKI": (52, 120, 220),
    "ZIELONY": (60, 170, 80),
    "BIAŁY": (250, 250, 250),
    "PIRACKI": (40, 40, 46),
}
SLADY = {                                   # cząstki za tylnym kołem
    "BRAK": None,
    "ISKRY": (255, 170, 60),
    "LODOWY": (150, 220, 255),
    "ZŁOTY": (252, 218, 112),
    "RÓŻOWY": (255, 140, 200),
    "TĘCZA": "tecza",
}
WYGLAD = {"quad": KOLORY_QUADA, "szalik": KOLORY_SZALIKA, "skin": SKINY,
          "proporczyk": KOLORY_PROPORCZYKA, "slad": SLADY}


def probka(v, t=0.0):
    """Kolor kółka-próbki w panelu (None = brak)."""
    if v is None:
        return None
    if v == "tecza":
        c = pygame.Color(0)
        c.hsva = ((t * 120) % 360, 70, 100, 100)
        return (c.r, c.g, c.b)
    return v[0] if isinstance(v[0], tuple) else v

# ---------------------------------------------------------------- ulepszenia
CENY = [150, 300, 500, 800, 1200]           # kolejne poziomy ulepszenia
ULEPSZENIA = {
    "pojemnosc": {"nazwa": "POJEMNOŚĆ SILNIKA", "etykiety": ["250 cm³", "350 cm³", "450 cm³", "600 cm³", "750 cm³", "1000 cm³"],
                  "opis": "większa prędkość maksymalna"},
    "konie": {"nazwa": "KONIE MECHANICZNE", "etykiety": ["20 KM", "25 KM", "30 KM", "36 KM", "43 KM", "50 KM"],
              "opis": "mocniej przyspiesza (i łatwiej o wheelie)"},
    "opony": {"nazwa": "OPONY", "etykiety": ["ZWYKŁE", "ZIMOWE", "TERENOWE", "Z KOLCAMI", "WYCZYNOWE", "MISTRZOWSKIE"],
              "opis": "chwyt pod górę i na lodzie, dłużej trzyma rozpęd"},
    "zawieszenie": {"nazwa": "ZAWIESZENIE", "etykiety": ["SZTYWNE", "MIĘKKIE", "GAZOWE", "REGULOWANE", "SPORTOWE", "RAJDOWE"],
                    "opis": "krzywe lądowanie mniej podbija i mniej hamuje"},
    "hamulce": {"nazwa": "HAMULCE", "etykiety": ["BĘBNOWE", "TARCZOWE", "WENTYLOWANE", "DWUTARCZOWE", "CERAMICZNE", "WYŚCIGOWE"],
                "opis": "krócej hamuje, ale mocniej podrywa tył"},
    "magnes": {"nazwa": "MAGNES NA OSCYPKI", "etykiety": ["BRAK", "MAŁY", "ŚREDNI", "DUŻY", "MOCNY", "NEODYMOWY"],
               "opis": "przyciąga oscypki z daleka"},
}
AKCESORIA = {                               # wyposażenie: kupione raz, zakładasz tyle, ile model ma slotów
    "lancuchy": {"nazwa": "ŁAŃCUCHY NA KOŁA", "cena": 400,
                 "opis": "chwyt i hamowanie na lodzie, ale trochę wolniej"},
    "kask": {"nazwa": "KASK", "cena": 500,
             "opis": "chroni raz na przejazd: wypadek nie zabiera życia"},
    "chlodnica": {"nazwa": "CHŁODNICA", "cena": 350,
                  "opis": "silnik wytrzymuje o 35% dłużej, zanim się przegrzeje (Egipt)"},
    "amortyzatory": {"nazwa": "AMORTYZATORY", "cena": 450,
                     "opis": "twarde lądowania mniej hamują i mniej podbijają"},
    "sprezyny": {"nazwa": "SPRĘŻYNY", "cena": 500,
                 "opis": "skok o 10% wyższy"},
    "skrzynka": {"nazwa": "SKRZYNKA NA OSCYPKI", "cena": 600,
                 "opis": "+25% monet za zwykłe oscypki"},
}
KOLEJNOSC_AKCESORIOW = ["kask", "lancuchy", "chlodnica", "amortyzatory", "sprezyny", "skrzynka"]

# ---------------------------------------------------------------- modele quadów (1.0.15)
# zmiany: mnożniki parametrów profilu quada (poziom.QUAD i rozwój yetiego), "+klucz": dodaj.
# staty: (prędkość, przyspieszenie, stabilność, odporność) 1..5 – tylko do pokazania w garażu.
# Na razie wszystkie rysują się tym samym quadem z innymi dodatkami; grafik później narysuje osobne.
MODELE = {
    "bura": {"nazwa": "BURA 125", "opis": "quad bacy: niczym się nie wyróżnia i niczym nie zawodzi",
             "cena": 0, "sloty": 2, "staty": (3, 3, 3, 3), "zmiany": {}},
    "halny": {"nazwa": "HALNY 450", "opis": "sportowy: szybki i narowisty, łatwo o wheelie i glebę",
              "cena": 1500, "sloty": 2, "staty": (5, 4, 1, 2),
              "zmiany": {"predkosc_max": 1.15, "moc": 1.15, "moc_lod": 1.1, "stabilnosc": .7, "wheelie_gaz": 1.25,
                         "zawieszenie": 1.3, "hamulec": 1.1}},
    "mamut": {"nazwa": "MAMUT 800", "opis": "ciężki: wolno się rozpędza, ale +1 życie, barany od 10 km/h mniej",
              "cena": 2000, "sloty": 3, "staty": (2, 2, 5, 5),
              "zmiany": {"moc": .85, "moc_lod": .85, "predkosc_max": .95, "stabilnosc": 1.4, "skok": .92,
                         "salto_obrot": .85, "+zycia": 1, "+baran_v": -100, "przyczepnosc": 1.1}},
    "kozica": {"nazwa": "KOZICA 250", "opis": "lekki akrobata: wyższy skok, szybsze salta, 1 slot",
               "cena": 1200, "sloty": 1, "staty": (2, 4, 2, 2),
               "zmiany": {"predkosc_max": .9, "skok": 1.12, "salto_obrot": 1.25, "+salto_tol": .1, "przyczepnosc": 1.08}},
    "faraon": {"nazwa": "FARAON X", "opis": "na upał: silnik prawie się nie grzeje, ale na lodzie się ślizga",
               "cena": 1800, "sloty": 2, "staty": (3, 3, 3, 3),
               "zmiany": {"chlodnica": 1.8, "przyczepnosc_lod": .8, "moc_lod": .85, "hamulec_lod": .8,
                          "zaspa_mnoznik": .85}},
}
KOLEJNOSC_MODELI = ["bura", "halny", "mamut", "kozica", "faraon"]
NAZWY_STATOW = ("PRĘDKOŚĆ", "PRZYSPIESZENIE", "STABILNOŚĆ", "ODPORNOŚĆ")


def model(zapis):
    return MODELE[stan(zapis)["model"]]


def sloty(zapis):
    return model(zapis)["sloty"]


def zastosuj_model(q, zapis=None, klucz=None):
    """Zmiany modelu quada. Woła się PO rozwoj.zastosuj (model zmienia też życia, salta i barany)."""
    m = MODELE[klucz or stan(zapis)["model"]]
    for k, v in m["zmiany"].items():
        if k.startswith("+"):
            q[k[1:]] = q.get(k[1:], 0) + v
        elif k in q:
            q[k] = round(q[k] * v, 3) if isinstance(q[k], float) else int(round(q[k] * v))
        else:
            q[k] = v
    q["model"] = klucz or stan(zapis)["model"]
    return q
MAX_POZIOM = len(CENY)


def efekt(q, klucz, poz):
    """Zmiany profilu quada za poziom ulepszenia."""
    if klucz == "pojemnosc":
        q["predkosc_max"] += 100 * poz                     # +10 km/h na poziom
    elif klucz == "konie":
        q["moc"] += 60 * poz                               # ok. -15% czasu rozpędzania na poziom
        q["moc_lod"] += 40 * poz
    elif klucz == "opony":
        q["przyczepnosc"] = round(q["przyczepnosc"] + .055 * poz, 3)       # pod górę
        q["przyczepnosc_lod"] = round(q["przyczepnosc_lod"] + .025 * poz, 3)
        q["opor_snieg"] = round(q["opor_snieg"] - .01 * poz, 3)            # dłużej trzyma rozpęd
    elif klucz == "zawieszenie":
        q["zawieszenie"] = round(q["zawieszenie"] * (1 - .15 * poz), 3)
        q["ladowanie_strata"] = round(.8 * (1 - .08 * poz), 3)    # poziom.LADOWANIE_STRATA = .8
    elif klucz == "hamulce":
        q["hamulec"] += 150 * poz
        q["hamulec_lod"] += 40 * poz
        q["stoppie"] = round(q["stoppie"] + .4 * poz, 2)
    elif klucz == "magnes":
        q["magnes"] = 80 + 40 * poz if poz else 0                 # promień przyciągania w px


def efekt_akcesorium(q, klucz):
    if klucz == "lancuchy":
        q["przyczepnosc"] = round(q["przyczepnosc"] + .03, 3)
        q["przyczepnosc_lod"] = round(q["przyczepnosc_lod"] + .12, 3)
        q["hamulec_lod"] += 250
        q["predkosc_max"] -= 60
    elif klucz == "kask":
        q["kask"] = 1
    elif klucz == "chlodnica":
        q["chlodnica"] = q.get("chlodnica", 1.0) * 1.35
    elif klucz == "amortyzatory":
        q["ladowanie_strata"] = round(q.get("ladowanie_strata", .8) * .75, 3)
        q["zawieszenie"] = round(q["zawieszenie"] * .7, 3)
    elif klucz == "sprezyny":
        q["skok"] = int(q["skok"] * 1.1)
    elif klucz == "skrzynka":
        q["monety_oscypki"] = 1.25


def opis_efektu(klucz, q):
    if klucz == "pojemnosc":
        return "%d km/h" % (q["predkosc_max"] / 10)
    if klucz == "konie":
        return "moc %d" % q["moc"]
    if klucz == "zawieszenie":
        return "odbicie %.2f" % q["zawieszenie"]
    if klucz == "hamulce":
        return "hamulec %d" % q["hamulec"]
    if klucz == "magnes":
        return "zasięg %d" % q.get("magnes", 0)
    return "chwyt %.2f" % q["przyczepnosc"]


# ---------------------------------------------------------------- stan w zapisie

def _liczba(v, d=0):
    """Liczba całkowita z zapisu; tekst, None albo śmieci dają wartość domyślną (1.0.16)."""
    try:
        return int(float(v))
    except (TypeError, ValueError, OverflowError):
        return d


def _sl(d, k):
    if not isinstance(d.get(k), dict):
        d[k] = {}
    return d[k]


def _li(d, k):
    v = d.get(k)
    return list(v) if isinstance(v, list) else []


def stan(zapis):
    """Garaż w zapisie. 1.0.16: każde pole sprawdzane co do typu (zły wpis nie blokuje startu gry)."""
    g = _sl(zapis, "garaz")
    kup = _sl(g, "kupione")
    wyb = _sl(g, "wybrane")
    for co, lista in WYGLAD.items():
        pierwszy = next(iter(lista))
        kup[co] = [k for k in _li(kup, co) if isinstance(k, str) and k in lista] or [pierwszy]
        if not isinstance(wyb.get(co), str) or wyb.get(co) not in lista:
            wyb[co] = pierwszy
    poz = _sl(g, "poziomy")
    for k in ULEPSZENIA:
        poz[k] = max(0, min(MAX_POZIOM, _liczba(poz.get(k, 0))))
    ak = _sl(g, "akcesoria")
    ak["kupione"] = [k for k in _li(ak, "kupione") if isinstance(k, str) and k in AKCESORIA]
    ak["zalozone"] = [k for k in _li(ak, "zalozone") if isinstance(k, str) and k in ak["kupione"]]
    g["modele"] = [m for m in _li(g, "modele") if isinstance(m, str) and m in MODELE] or ["bura"]
    if "bura" not in g["modele"]:
        g["modele"].insert(0, "bura")
    if not isinstance(g.get("model"), str) or g.get("model") not in g["modele"]:
        g["model"] = "bura"
    ak["zalozone"] = ak["zalozone"][:MODELE[g["model"]]["sloty"]]          # tyle, ile slotów
    zest = _sl(g, "zestawy")                                               # każdy model pamięta swoje wyposażenie
    for m in list(zest):
        zest[m] = [k for k in zest[m] if isinstance(k, str) and k in ak["kupione"]] if isinstance(zest[m], list) else []
    zest[g["model"]] = ak["zalozone"]
    return g


def zmien_model(zapis, klucz):
    """Przesiadka: wyposażenie obecnego modelu zostaje przy nim, nowy dostaje swój zestaw
    (a gdy jeszcze go nie ma: to, co było założone, przycięte do jego slotów)."""
    g = stan(zapis)
    ak = g["akcesoria"]
    g["zestawy"][g["model"]] = list(ak["zalozone"])
    g["model"] = klucz
    zestaw = g["zestawy"].get(klucz, ak["zalozone"])                 # pierwszy raz: bierze to, co miał poprzedni
    ak["zalozone"] = [k for k in zestaw if k in ak["kupione"]][:MODELE[klucz]["sloty"]]
    g["zestawy"][klucz] = ak["zalozone"]


def profil(zapis, baza, plus=None, akcesoria=None):
    """Profil quada z ulepszeniami i akcesoriami z garażu. plus={"klucz": 1} = podgląd następnego poziomu,
    akcesoria = lista zamiast założonych (porównanie w garażu)."""
    q = dict(baza)
    g = stan(zapis)
    for k, poz in g["poziomy"].items():
        efekt(q, k, poz + (plus or {}).get(k, 0))
    for k in (g["akcesoria"]["zalozone"] if akcesoria is None else akcesoria):
        efekt_akcesorium(q, k)
    return q


def opis_akcesorium(klucz, q):
    """(co, ile): liczba, którą zmienia dana część (porównanie w garażu: bez niej i z nią)."""
    if klucz == "lancuchy":
        return "lód / prędkość", "%.2f / %d km/h" % (q["przyczepnosc_lod"], q["predkosc_max"] / 10)
    if klucz == "kask":
        return "gleby bez straty życia", "%d" % q.get("kask", 0)
    if klucz == "chlodnica":
        return "chłodzenie silnika", "x%.2f" % q.get("chlodnica", 1.0)
    if klucz == "amortyzatory":
        return "odbicie po lądowaniu", "%.2f" % q["zawieszenie"]
    if klucz == "sprezyny":
        return "siła skoku", "%d" % q["skok"]
    return "monety za oscypek", "x%.2f" % q.get("monety_oscypki", 1)


def wolne_sloty(zapis):
    g = stan(zapis)
    return max(0, MODELE[g["model"]]["sloty"] - len(g["akcesoria"]["zalozone"]))


def warto_zalozyc(zapis):
    """Wolny slot i jest co do niego włożyć (kupiona, zdjęta część albo stać nas na nową)."""
    if not wolne_sloty(zapis):
        return False
    ak = stan(zapis)["akcesoria"]
    return any(k not in ak["zalozone"] and (k in ak["kupione"] or (wersja_demo.akcesorium_ok(k) and
                                                                 monety.stan(zapis) >= cena(zapis, AKCESORIA[k]["cena"])))
               for k in AKCESORIA)


def zastosuj_wyglad(zapis, podglad=None):
    """Ustawia kolory w rysunku yetiego. podglad = {"quad": nazwa, ...} nadpisuje wybrane (przymiarka)."""
    wyb = dict(stan(zapis)["wybrane"])
    wyb.update(podglad or {})
    yq.WYGLAD["quad"], yq.WYGLAD["quad_ciemny"] = KOLORY_QUADA[wyb["quad"]]
    yq.WYGLAD["szalik"] = KOLORY_SZALIKA[wyb["szalik"]]
    yq.WYGLAD["futro"], yq.WYGLAD["futro_cien"], yq.WYGLAD["twarz"] = SKINY[wyb["skin"]]
    yq.WYGLAD["proporczyk"] = KOLORY_PROPORCZYKA[wyb["proporczyk"]]
    yq.WYGLAD["slad"] = SLADY[wyb["slad"]]
    zal = stan(zapis)["akcesoria"]["zalozone"]
    yq.WYGLAD["kask"] = "kask" in zal
    yq.WYGLAD["lancuchy"] = "lancuchy" in zal
    yq.WYGLAD["model"] = (podglad or {}).get("model") or stan(zapis)["model"]


# ---------------------------------------------------------------- ekran garażu
ZAKLADKI = ["WYGLĄD", "QUAD", "YETI", "ZLECENIA"]
WIERSZE_ZAKLADEK = [
    [("wyglad", "quad", "KOLOR QUADA"), ("wyglad", "szalik", "KOLOR SZALIKA"), ("wyglad", "skin", "SKIN YETIEGO"),
     ("wyglad", "proporczyk", "PROPORCZYK"), ("wyglad", "slad", "ŚLAD ZA KOŁAMI")],
    [("model", k, None) for k in KOLEJNOSC_MODELI]
    + [("akcesorium", k, None) for k in KOLEJNOSC_AKCESORIOW]          # 1.0.16: wyposażenie zaraz pod modelami
    + [("ulepszenie", "pojemnosc", None), ("ulepszenie", "konie", None), ("ulepszenie", "opony", None),
       ("ulepszenie", "zawieszenie", None), ("ulepszenie", "hamulce", None), ("ulepszenie", "magnes", None)],
    [("kategoria", k, None) for k in rozwoj.KOLEJNOSC_KATEGORII]
    + [("specjalna", k, None) for k in rozwoj.KOLEJNOSC_SPECJALNYCH]
    + [("super", k, None) for k in rozwoj.KOLEJNOSC_SUPER]
    + [("reset", None, "RESET PUNKTÓW (ZA DARMO)")],
    [("zlecenie", i, None) for i in range(zlecenia.ILE)],
]


def cena(zapis, c):
    """Cena po rabacie (zdolność Negocjator)."""
    return int(round(c * rozwoj.rabat(zapis)))
LISTA_GORA, LISTA_DOL = 78, 52              # obszar listy w panelu (od góry i od dołu panelu)


class Garaz:
    def __init__(self, demo):
        self.demo = demo
        self.sel = 0
        self.zak = 0
        self.podglad = dict(stan(demo.zapis)["wybrane"])      # przymierzane kolory
        self.t = 0.0
        self.iskry = []
        self.info, self.info_t = "", 0.0
        self.platki = [[random.uniform(0, 1), random.uniform(0, 1), random.uniform(.3, 1)] for _ in range(26)]
        g = stan(demo.zapis)
        self.podpowiedz = not g.get("podpowiedz_sloty")         # 1.0.16: pierwsza wizyta pokazuje wyposażenie
        if self.podpowiedz:                                    # flaga zapisuje się, gdy podpowiedź się pokaże
            self.zak = 1
            self.sel = next(i for i, w in enumerate(self.wiersze) if w[0] == "akcesorium")

    @property
    def zapis(self):
        return self.demo.zapis

    def otworz_zakladke(self, nazwa):
        """Otwiera zakładkę z kursorem na górze (1.0.16: kursor z podpowiedzi wypadał poza krótszą listę)."""
        self.zak, self.sel = ZAKLADKI.index(nazwa), 0

    @property
    def wiersze(self):
        return [("zakladka", None, None)] + WIERSZE_ZAKLADEK[self.zak] + [("wroc", None, "WRÓĆ")]

    def komunikat(self, tekst):
        self.info, self.info_t = tekst, 2.2

    def tick(self, dt):
        self.t += dt
        self.info_t -= dt
        for p in self.iskry:
            p["life"] -= dt
            p["vy"] += 500 * dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
        self.iskry = [p for p in self.iskry if p["life"] > 0]

    def wybuch(self, x, y, kolor, n=26):
        for _ in range(n):
            a = random.uniform(0, 2 * math.pi)
            v = random.uniform(80, 320)
            self.iskry.append({"x": x, "y": y, "vx": math.cos(a) * v, "vy": math.sin(a) * v - 120,
                               "life": random.uniform(.5, 1.0), "c": kolor, "r": random.uniform(2, 4)})

    def wyjdz(self):
        zastosuj_wyglad(self.zapis)                           # niekupione przymiarki wracają
        self.demo.zapisz()

    def key(self, k):
        """Zwraca "wyjdz", gdy gracz wraca do menu."""
        if self.podpowiedz and self.zak == 1:                  # pierwszy klawisz chowa podpowiedź (i działa normalnie)
            self.podpowiedz = False
        g = stan(self.zapis)
        self.sel %= len(self.wiersze)
        rodzaj, klucz, _ = self.wiersze[self.sel]
        zmiana = {pygame.K_LEFT: -1, pygame.K_a: -1, pygame.K_RIGHT: 1, pygame.K_d: 1}.get(k, 0)
        ok = k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER)
        if k == pygame.K_TAB or (rodzaj == "zakladka" and zmiana):
            self.zak = (self.zak + (zmiana or 1)) % len(ZAKLADKI)
            self.sel, self.pierwszy = 0, 0
            zastosuj_wyglad(self.zapis, self.podglad)
        elif k in (pygame.K_UP, pygame.K_w):
            self.sel = (self.sel - 1) % len(self.wiersze)
        elif k in (pygame.K_DOWN, pygame.K_s):
            self.sel = (self.sel + 1) % len(self.wiersze)
        elif k == pygame.K_ESCAPE or (rodzaj == "wroc" and ok):
            self.wyjdz()
            return "wyjdz"
        elif rodzaj == "wyglad" and zmiana:
            nazwy = list(WYGLAD[klucz])
            self.podglad[klucz] = nazwy[(nazwy.index(self.podglad[klucz]) + zmiana) % len(nazwy)]
            zastosuj_wyglad(self.zapis, self.podglad)
        elif rodzaj == "wyglad" and ok:
            nazwa = self.podglad[klucz]
            if nazwa in g["kupione"][klucz]:
                g["wybrane"][klucz] = nazwa
                self.komunikat("ZAŁOŻONE!")
                self.wybuch(250, 300, (255, 255, 255), 14)
            elif monety.stan(self.zapis) >= cena(self.zapis, CENA_WYGLADU):
                monety.dodaj(self.zapis, -cena(self.zapis, CENA_WYGLADU))
                g["kupione"][klucz].append(nazwa)
                g["wybrane"][klucz] = nazwa
                self.komunikat("KUPIONE!")
                self.wybuch(250, 300, monety.ZLOTO)
                self.demo.dzwiek("win")
            else:
                self.komunikat("ZA MAŁO MONET")
                self.demo.dzwiek("ouch")
            self.demo.zapisz()
        elif rodzaj == "akcesorium" and ok:
            a, ak = AKCESORIA[klucz], g["akcesoria"]
            wolne = sloty(self.zapis) - len(ak["zalozone"])
            if klucz in ak["kupione"]:
                if klucz in ak["zalozone"]:
                    ak["zalozone"].remove(klucz)
                    self.komunikat("ZDJĘTE")
                elif wolne <= 0:
                    self.komunikat("BRAK WOLNYCH SLOTÓW")
                    self.demo.dzwiek("ouch")
                else:
                    ak["zalozone"].append(klucz)
                    self.komunikat("ZAŁOŻONE!")
                    self.wybuch(250, 300, (255, 255, 255), 14)
            elif not wersja_demo.akcesorium_ok(klucz):
                self.komunikat("TYLKO W PEŁNEJ GRZE")
                self.demo.dzwiek("ouch")
            elif monety.stan(self.zapis) >= cena(self.zapis, a["cena"]):
                monety.dodaj(self.zapis, -cena(self.zapis, a["cena"]))
                ak["kupione"].append(klucz)
                if wolne > 0:
                    ak["zalozone"].append(klucz)
                self.komunikat("KUPIONE!" if wolne > 0 else "KUPIONE! ZDEJMIJ COŚ, BY ZAŁOŻYĆ")
                self.wybuch(250, 300, monety.ZLOTO, 34)
                self.demo.dzwiek("win")
            else:
                self.komunikat("ZA MAŁO MONET")
                self.demo.dzwiek("ouch")
            zastosuj_wyglad(self.zapis, self.podglad)
            self.demo.zapisz()
        elif rodzaj == "model" and zmiana:
            pass
        elif rodzaj == "model" and ok:
            m = MODELE[klucz]
            if klucz in g["modele"]:
                zmien_model(self.zapis, klucz)
                self.komunikat("WYJEŻDŻASZ: %s" % m["nazwa"])
                self.wybuch(250, 330, (255, 255, 255), 14)
            elif not wersja_demo.model_ok(klucz):
                self.komunikat("TYLKO W PEŁNEJ GRZE")
                self.demo.dzwiek("ouch")
            elif monety.stan(self.zapis) >= cena(self.zapis, m["cena"]):
                monety.dodaj(self.zapis, -cena(self.zapis, m["cena"]))
                g["modele"].append(klucz)
                g["zestawy"].setdefault(klucz, list(g["akcesoria"]["zalozone"]))   # nowy quad: obecne wyposażenie
                zmien_model(self.zapis, klucz)
                self.komunikat("NOWY QUAD!")
                self.wybuch(250, 330, monety.ZLOTO, 40)
                self.demo.dzwiek("win")
            else:
                self.komunikat("ZA MAŁO MONET")
                self.demo.dzwiek("ouch")
            zastosuj_wyglad(self.zapis, self.podglad)
            self.demo.zapisz()
        elif rodzaj == "ulepszenie" and ok:
            poz = g["poziomy"][klucz]
            if poz >= MAX_POZIOM:
                self.komunikat("MAKSYMALNY POZIOM")
            elif poz >= wersja_demo.max_ulepszenie(MAX_POZIOM):
                self.komunikat("TYLKO W PEŁNEJ GRZE")
                self.demo.dzwiek("ouch")
            elif monety.stan(self.zapis) >= cena(self.zapis, CENY[poz]):
                monety.dodaj(self.zapis, -cena(self.zapis, CENY[poz]))
                g["poziomy"][klucz] = poz + 1
                self.komunikat("ULEPSZONE!")
                self.wybuch(250, 330, (255, 170, 60), 34)
                self.demo.dzwiek("win")
            else:
                self.komunikat("ZA MAŁO MONET")
                self.demo.dzwiek("ouch")
            self.demo.zapisz()
        elif rodzaj == "zlecenie" and ok:
            nag = zlecenia.odbierz(self.zapis, klucz)
            if nag:
                monety.dodaj(self.zapis, nag[0])
                exp = rozwoj.dodaj_exp(self.zapis, nag[1])
                self.komunikat("+%d MONET  +%d EXP" % (nag[0], exp))
                self.wybuch(250, 300, monety.ZLOTO, 34)
                self.demo.dzwiek("win")
                self.demo.zapisz()
                self.demo.osi.sprawdz("zlecenie", self.demo)
            else:
                self.komunikat("JESZCZE NIE WYKONANE")
                self.demo.dzwiek("ouch")
        elif rodzaj == "zlecenie" and k in (pygame.K_DELETE, pygame.K_BACKSPACE):
            if zlecenia.wymien(self.zapis, klucz):
                self.komunikat("NOWE ZLECENIE!")
                self.demo.dzwiek("hit")
                self.demo.zapisz()
            else:
                gotowe = zlecenia.gotowe(zlecenia.stan(self.zapis)["aktywne"][klucz])
                self.komunikat("JUŻ WYKONANE, ODBIERZ!" if gotowe else "JUŻ WYMIENIONE, WRÓĆ JUTRO")
                self.demo.dzwiek("ouch")
        elif rodzaj in ("kategoria", "specjalna", "super", "reset") and ok:
            if rodzaj == "kategoria":
                msg = rozwoj.kup_stopien(self.zapis, klucz)
            elif rodzaj == "specjalna":
                msg = rozwoj.kup_specjalna(self.zapis, klucz)
            elif rodzaj == "super":
                msg = rozwoj.kup_super(self.zapis, klucz)
            else:
                rozwoj.reset(self.zapis)
                msg = "PUNKTY ODDANE"
            self.komunikat(msg)
            if msg.startswith(("ULEPSZONE", "ODBLOKOWANE", "SUPER")):
                self.wybuch(250, 330, (170, 220, 255), 34)
                self.demo.dzwiek("win")
            elif rodzaj != "reset":
                self.demo.dzwiek("ouch")
            self.demo.zapisz()
        return None

    # ---- rysowanie
    def draw(self, scr):
        W, H = yq.W, yq.H
        self.sel %= len(self.wiersze)                          # kursor zawsze na istniejącym wierszu
        rodzaj, klucz, _ = self.wiersze[self.sel]                # podgląd modelu pod kursorem
        yq.WYGLAD["model"] = klucz if rodzaj == "model" else stan(self.zapis)["model"]
        self.draw_scena(scr, W, H)
        self.draw_panel(scr, W, H)
        if self.podpowiedz and self.zak == 1:                  # menu mogło otworzyć inną zakładkę (np. zlecenia)
            stan(self.zapis)["podpowiedz_sloty"] = True
            self.draw_podpowiedz(scr)

    def draw_podpowiedz(self, scr):
        """Pierwsza wizyta: ramka nad sceną, co to są sloty i jak założyć część."""
        rrect(scr, (18, 35, 58), 40, 70, 460, 150, 14, olw=3)
        txt(scr, "NOWOŚĆ: WYPOSAŻENIE!", 270, 98, 26, yq.YEL)
        txt(scr, "Miejsca na części (sloty): %d, wolne: %d." % (sloty(self.zapis), wolne_sloty(self.zapis)), 270, 134, 16,
            (255, 255, 255))
        txt(scr, "Kask chroni raz na przejazd, łańcuchy trzymają na lodzie.", 270, 158, 16, (255, 255, 255))
        txt(scr, "Wybierz część po prawej i wciśnij Enter, żeby kupić albo założyć.", 270, 182, 14, (200, 230, 255))
        txt(scr, "Dowolny klawisz: dalej", 270, 206, 13, (255, 255, 255) if int(self.t * 2) % 2 else yq.ORANGE)

    def draw_scena(self, scr, W, H):
        if self.zak == 0:
            self.draw_garderoba(scr, W, H)
        elif self.zak == 3:
            self.draw_tablica(scr, W, H)
        elif self.zak == 2:
            self.draw_jama(scr, W, H)
        else:
            self.draw_garaz(scr, W, H)
        self.draw_yeti(scr, 410)

    def draw_yeti(self, scr, floor):
        t = self.t
        img, org = yq.yeti_surface(0, t, 0)                     # yeti na quadzie, większy
        k = 1.7
        img = pygame.transform.smoothscale(img, (int(img.get_width() * k), int(img.get_height() * k)))
        bob = math.sin(t * 2.2) * 2
        scr.blit(img, (int(260 - org[0] * k), int(floor + 6 - org[1] * k + bob)))
        for p in self.iskry:
            pygame.draw.circle(scr, p["c"], (int(p["x"]), int(p["y"])), int(p["r"]))

    def szyld(self, scr, napis, kol=(60, 40, 26)):
        rrect(scr, kol, 150, 18, 260, 40, 8)
        txt(scr, napis, 280, 38, 24, yq.YEL)

    def draw_garderoba(self, scr, W, H):
        """Garderoba: tapeta w paski, lustro, wieszak z szalikami, puszki farby, proporczyki."""
        t = self.t
        for x in range(0, W, 40):
            pygame.draw.rect(scr, (92, 58, 96) if x // 40 % 2 else (110, 72, 112), (x, 0, 40, H))
        for x in range(0, W, 40):
            pygame.draw.line(scr, (140, 100, 140), (x + 20, 0), (x + 20, H), 1)
        lustro = pygame.Rect(36, 74, 130, 200)
        pygame.draw.ellipse(scr, (196, 150, 60), lustro.inflate(22, 22))
        pygame.draw.ellipse(scr, (170, 210, 235), lustro)
        pygame.draw.line(scr, (235, 245, 255), (70, 110), (100, 90), 6)
        pygame.draw.line(scr, (235, 245, 255), (66, 140), (124, 100), 4)
        pygame.draw.line(scr, (60, 40, 26), (220, 96), (500, 96), 6)            # drążek z wieszakami
        kolory = list(KOLORY_SZALIKA.values())
        for i, c in enumerate(kolory):
            x = 236 + i * 38
            kol = math.sin(t * 2 + i) * 3
            pygame.draw.line(scr, (150, 150, 160), (x, 96), (x, 106), 2)
            pygame.draw.polygon(scr, c, [(x - 12, 106), (x + 12, 106), (x + 8 + kol, 190), (x - 8 + kol, 190)])
            pygame.draw.polygon(scr, O, [(x - 12, 106), (x + 12, 106), (x + 8 + kol, 190), (x - 8 + kol, 190)], 2)
        for i, c in enumerate(list(KOLORY_PROPORCZYKA.values())[1:6]):          # proporczyki na ścianie
            if c is None:
                continue
            x = 200 + i * 62
            pygame.draw.line(scr, (200, 200, 210), (x, 220), (x, 290), 3)
            pygame.draw.polygon(scr, c if isinstance(c, tuple) else (255, 205, 60), [(x, 222), (x + 40, 236), (x, 250)])
        self.szyld(scr, "GARDEROBA", (90, 40, 80))
        floor = 410
        pygame.draw.rect(scr, (150, 100, 70), (0, floor, W, H - floor))
        for x in range(0, W, 60):
            pygame.draw.line(scr, (120, 78, 54), (x, floor), (x - 30, H), 3)
        pygame.draw.line(scr, (90, 58, 40), (0, floor), (W, floor), 4)
        pygame.draw.ellipse(scr, (200, 70, 90), (140, floor + 20, 260, 50))      # dywanik
        for i, c in enumerate(list(KOLORY_QUADA.values())[:4]):                 # puszki farby
            x = 26 + i * 42 if i < 2 else 430 + (i - 2) * 46
            rrect(scr, (190, 195, 205), x, floor - 40, 34, 40, 4)
            pygame.draw.rect(scr, c[0], (x + 2, floor - 40, 30, 12))
            pygame.draw.ellipse(scr, c[0], (x + 2, floor - 46, 30, 12))

    def draw_jama(self, scr, W, H):
        """Jama yetiego, czyli mieszkanko: skała, kominek, futra, sztanga, waga, książki, mata."""
        t = self.t
        scr.fill((58, 52, 60))
        for i in range(40):                                                     # kamienie w ścianie
            x, y = (i * 137) % W, (i * 89) % 380
            pygame.draw.ellipse(scr, (72, 66, 76) if i % 2 else (66, 60, 70), (x, y, 90 + i % 3 * 30, 50 + i % 4 * 10))
        wyjscie = pygame.Rect(30, 60, 150, 190)                                 # wyjście z jamy na zimową noc
        pygame.draw.ellipse(scr, (24, 34, 66), wyjscie.inflate(0, 60).move(0, 30))
        pygame.draw.rect(scr, (24, 34, 66), (wyjscie.x, wyjscie.centery, wyjscie.w, wyjscie.h // 2 + 30))
        for i in range(12):
            px = wyjscie.x + 10 + (i * 37 + t * 8 * (1 + i % 3)) % (wyjscie.w - 20)
            py = wyjscie.y + 20 + (i * 53 + t * 30 * (1 + i % 2)) % (wyjscie.h + 10)
            pygame.draw.circle(scr, (255, 255, 255), (int(px), int(py)), 2)
        pygame.draw.circle(scr, (250, 246, 210), (wyjscie.x + 110, wyjscie.y + 10), 14)
        pygame.draw.ellipse(scr, (40, 36, 44), wyjscie.inflate(16, 76).move(0, 30), 10)
        kom = pygame.Rect(392, 250, 120, 160)                                   # kominek z ogniem
        rrect(scr, (110, 100, 104), kom.x, kom.y, kom.w, kom.h, 8)
        pygame.draw.rect(scr, (30, 22, 24), (kom.x + 22, kom.y + 50, kom.w - 44, kom.h - 50))
        for k in range(5):
            fx = kom.x + 34 + k * 13
            h = 30 + 18 * math.sin(t * 9 + k * 1.7) + 10 * k % 20
            pygame.draw.polygon(scr, (255, 140, 40), [(fx - 9, kom.bottom - 6), (fx + 9, kom.bottom - 6), (fx, kom.bottom - 6 - h)])
            pygame.draw.polygon(scr, (255, 220, 90), [(fx - 4, kom.bottom - 6), (fx + 4, kom.bottom - 6), (fx, kom.bottom - 6 - h * .55)])
        swiatlo = pygame.Surface((W, H), pygame.SRCALPHA)
        pygame.draw.circle(swiatlo, (255, 150, 60, 28 + int(6 * math.sin(t * 7))), kom.center, 230)
        scr.blit(swiatlo, (0, 0))
        polka = pygame.Rect(220, 110, 160, 10)                                  # półka z książkami (Edukacja)
        pygame.draw.rect(scr, (120, 80, 50), polka)
        for i, c in enumerate([(200, 60, 60), (60, 120, 200), (230, 190, 60), (80, 160, 90), (150, 90, 180), (220, 120, 50)]):
            pygame.draw.rect(scr, c, (polka.x + 8 + i * 24, polka.y - 46 + (i % 2) * 8, 18, 46 - (i % 2) * 8))
        txt(scr, "EDUKACJA", polka.centerx, polka.y + 22, 12, (200, 190, 210))
        floor = 410
        pygame.draw.rect(scr, (84, 70, 62), (0, floor, W, H - floor))
        pygame.draw.line(scr, (50, 42, 38), (0, floor), (W, floor), 4)
        pygame.draw.ellipse(scr, (236, 232, 222), (120, floor + 14, 300, 56))   # futro na podłodze
        pygame.draw.ellipse(scr, (210, 204, 192), (150, floor + 24, 240, 36), 3)
        pygame.draw.line(scr, (90, 96, 108), (30, floor - 30), (150, floor - 30), 6)   # sztanga (Siłownia)
        for x in (38, 54, 126, 142):
            pygame.draw.rect(scr, (40, 44, 50), (x - 6, floor - 56, 12, 52), border_radius=3)
        txt(scr, "SIŁOWNIA", 90, floor - 70, 12, (200, 190, 210))
        rrect(scr, (230, 230, 236), 440, floor + 40, 70, 18, 5)                # waga (Dieta)
        pygame.draw.circle(scr, (220, 80, 80), (475, floor + 49), 5)
        txt(scr, "DIETA", 475, floor + 80, 12, (200, 190, 210))
        pygame.draw.ellipse(scr, (120, 70, 150), (96, floor + 40, 120, 30))      # mata i świeca (Medytacja)
        pygame.draw.rect(scr, (240, 232, 210), (148, floor + 26, 10, 22))
        pygame.draw.polygon(scr, (255, 200, 80), [(148, floor + 26), (158, floor + 26), (153, floor + 12 - 3 * math.sin(t * 11))])
        txt(scr, "MEDYTACJA", 156, floor + 88, 12, (200, 190, 210))
        self.szyld(scr, "JAMA YETI", (80, 64, 58))

    def draw_tablica(self, scr, W, H):
        """Chata bacy: ściana z bali, tablica ogłoszeń z przypiętymi zleceniami, ciupaga i kapelusz."""
        t = self.t
        scr.fill((120, 82, 50))
        for i, y in enumerate(range(0, 410, 34)):                               # bale
            pygame.draw.rect(scr, (138, 94, 58) if i % 2 else (128, 88, 54), (0, y, W, 32), border_radius=14)
            pygame.draw.line(scr, (92, 62, 38), (0, y + 32), (W, y + 32), 3)
            for x in range(40 + (i % 3) * 70, W, 230):                          # sęki
                pygame.draw.ellipse(scr, (104, 70, 44), (x, y + 10, 16, 10), 2)
        tab = pygame.Rect(28, 70, 486, 140)
        rrect(scr, (92, 58, 34), tab.x - 8, tab.y - 8, tab.w + 16, tab.h + 16, 8)       # rama
        rrect(scr, (196, 150, 100), tab.x, tab.y, tab.w, tab.h, 4)                     # korek
        for i in range(60):
            pygame.draw.circle(scr, (176, 132, 86), (tab.x + (i * 97) % tab.w, tab.y + (i * 53) % tab.h), 2)
        akt = zlecenia.stan(self.zapis)["aktywne"]
        for i, a in enumerate(akt):
            kx, ky, kw, kh = tab.x + 10 + i * 158, tab.y + 8, 150, 124
            gotowe = zlecenia.gotowe(a)
            kartka = pygame.Surface((kw, kh), pygame.SRCALPHA)                  # papier lekko krzywo
            pygame.draw.rect(kartka, (250, 244, 222), (0, 0, kw, kh), border_radius=3)
            pygame.draw.rect(kartka, (210, 196, 160), (0, 0, kw, kh), 2, border_radius=3)
            obr = pygame.transform.rotate(kartka, (i - 1) * 1.5)
            scr.blit(obr, obr.get_rect(center=(kx + kw // 2, ky + kh // 2)))
            cx = kx + kw // 2
            rozm = 14
            while rozm > 9 and yq.font(rozm).size(zlecenia.nazwa(a))[0] > kw - 14:
                rozm -= 1
            txt(scr, zlecenia.nazwa(a), cx, ky + 20, rozm, (150, 50, 36))
            slowa, wiersz, wiersze = zlecenia.opis(a).split(" "), "", []
            for sl in slowa:                                                    # opis w dwóch linijkach
                if wiersz and yq.font(13).size(wiersz + " " + sl)[0] > kw - 16:
                    wiersze.append(wiersz)
                    wiersz = sl
                else:
                    wiersz = (wiersz + " " + sl).strip()
            wiersze.append(wiersz)
            for j, w_ in enumerate(wiersze[:3]):
                txt(scr, w_, cx, ky + 42 + j * 16, 13, (255, 255, 255))
            pygame.draw.rect(scr, (210, 196, 160), (kx + 16, ky + 92, kw - 32, 8), border_radius=4)
            pygame.draw.rect(scr, (90, 170, 90) if gotowe else (230, 150, 40),
                             (kx + 16, ky + 92, (kw - 32) * a["postep"] // max(1, a["cel"]), 8), border_radius=4)
            txt(scr, "%d / %d" % (a["postep"], a["cel"]), cx, ky + 110, 13, yq.YEL)
            if gotowe:                                                          # pieczątka bacy
                piecz = pygame.Surface((100, 36), pygame.SRCALPHA)
                pygame.draw.rect(piecz, (210, 40, 40, 210), (0, 0, 100, 36), 3, border_radius=6)
                yq.txt(piecz, "GOTOWE!", 50, 18, 17, (210, 40, 40))
                piecz = pygame.transform.rotate(piecz, 12)
                scr.blit(piecz, piecz.get_rect(center=(cx, ky + 70)))
            pygame.draw.circle(scr, (220, 50, 40), (cx, ky + 4), 6)                       # pinezka
            pygame.draw.circle(scr, (255, 150, 140), (cx - 2, ky + 2), 2)
        floor = 410
        pygame.draw.rect(scr, (104, 74, 50), (0, floor, W, H - floor))                 # podłoga z desek
        for x in range(0, W, 70):
            pygame.draw.line(scr, (84, 58, 38), (x, floor), (x, H), 2)
        pygame.draw.line(scr, (70, 48, 30), (0, floor), (W, floor), 4)
        pygame.draw.line(scr, (110, 70, 40), (470, floor - 6), (520, floor - 150), 7)  # ciupaga przy ścianie
        poly(scr, (150, 156, 166), [(512, floor - 150), (540, floor - 160), (536, floor - 140), (518, floor - 136)])
        ell(scr, (40, 34, 30), 70, floor - 4, 46, 9)                                    # kapelusz bacy na stołku
        rrect(scr, (40, 34, 30), 46, floor - 34, 48, 30, 10)
        pygame.draw.line(scr, (230, 220, 200), (48, floor - 12), (92, floor - 12), 3)
        self.szyld(scr, "ZLECENIA BACY", (92, 58, 34))

    def draw_garaz(self, scr, W, H):
        t = self.t
        scr.fill((88, 60, 42))
        for y in range(0, H, 26):                              # deski na ścianie
            pygame.draw.line(scr, (70, 47, 32), (0, y), (W, y), 3)
            for x in range((y // 26 % 2) * 90, W, 180):
                pygame.draw.line(scr, (70, 47, 32), (x, y), (x, y + 26), 2)
        okno = pygame.Rect(40, 70, 190, 130)                    # okno z zimą
        pygame.draw.rect(scr, (120, 180, 230), okno)
        poly(scr, (230, 240, 250), [(40, 200), (90, 140), (130, 175), (175, 120), (230, 190), (230, 200)], False)
        for p in self.platki:
            px = okno.x + (p[0] * okno.w + t * 12 * p[2]) % okno.w
            py = okno.y + (p[1] * okno.h + t * 40 * p[2]) % okno.h
            pygame.draw.circle(scr, (255, 255, 255), (int(px), int(py)), 2)
        pygame.draw.rect(scr, (60, 40, 26), okno, 8)
        pygame.draw.line(scr, (60, 40, 26), (okno.centerx, okno.y), (okno.centerx, okno.bottom), 6)
        pygame.draw.line(scr, (60, 40, 26), (okno.x, okno.centery), (okno.right, okno.centery), 6)
        tab = pygame.Rect(280, 88, 230, 116)                    # tablica z narzędziami
        rrect(scr, (196, 160, 110), tab.x, tab.y, tab.w, tab.h, 6)
        for x in range(tab.x + 12, tab.right - 6, 16):
            for y in range(tab.y + 12, tab.bottom - 6, 16):
                pygame.draw.circle(scr, (150, 118, 78), (x, y), 2)
        pygame.draw.line(scr, (120, 130, 140), (310, 110), (310, 180), 7)          # klucz
        pygame.draw.circle(scr, (120, 130, 140), (310, 108), 10, 5)
        pygame.draw.line(scr, (90, 60, 40), (355, 112), (355, 182), 7)            # młotek
        rrect(scr, (120, 130, 140), 338, 104, 34, 14, 3)
        pygame.draw.line(scr, (232, 53, 43), (400, 120), (400, 180), 9)           # śrubokręt
        pygame.draw.line(scr, (120, 130, 140), (400, 104), (400, 122), 4)
        for i in range(3):                                      # wiszące koło zapasowe i łańcuchy
            pygame.draw.circle(scr, (40, 44, 50), (465, 150), 30 - i * 9, 6 if i < 2 else 0)
        rrect(scr, (60, 40, 26), 150, 18, 260, 40, 8)           # szyld
        txt(scr, "GARAŻ BACY", 280, 38, 24, yq.YEL)
        floor = 410                                             # posadzka
        pygame.draw.rect(scr, (118, 124, 134), (0, floor, W, H - floor))
        pygame.draw.line(scr, (70, 74, 84), (0, floor), (W, floor), 4)
        pygame.draw.ellipse(scr, (96, 100, 110), (180, floor + 34, 180, 26))        # plama oleju
        beczka = pygame.Rect(30, floor - 96, 64, 96)            # beczka
        rrect(scr, (52, 110, 190), beczka.x, beczka.y, beczka.w, beczka.h, 8)
        for y in (beczka.y + 26, beczka.y + 66):
            pygame.draw.line(scr, (30, 70, 130), (beczka.x + 3, y), (beczka.right - 3, y), 4)
        for i in range(3):                                      # opony w stosie
            ell(scr, (40, 44, 50), 505, floor - 18 - i * 30, 44, 16)
            ell(scr, (70, 74, 84), 505, floor - 18 - i * 30, 22, 7)
        kat = math.sin(t * 1.3) * .06                           # lampa na kablu, lekko się buja
        lx, ly = 280 + math.sin(kat) * 120, 60 + math.cos(kat) * 120 - 120 + 120
        pygame.draw.line(scr, (30, 30, 34), (280, 0), (lx, ly), 3)
        swiatlo = pygame.Surface((W, H), pygame.SRCALPHA)
        pygame.draw.polygon(swiatlo, (255, 236, 160, 46), [(lx - 16, ly + 10), (lx + 16, ly + 10), (lx + 190, floor + 30),
                                                           (lx - 190, floor + 30)])
        scr.blit(swiatlo, (0, 0))
        poly(scr, (60, 66, 78), [(lx - 26, ly + 14), (lx - 10, ly - 4), (lx + 10, ly - 4), (lx + 26, ly + 14)])
        ell(scr, (255, 236, 160), lx, ly + 16, 9, 6, False)

    def draw_rozwoj(self, scr, r, y, rodzaj, klucz, kol, sel):
        rz = rozwoj.stan(self.zapis)
        ZIEL, SZARY, NIEB = (120, 230, 140), (130, 145, 165), (159, 195, 227)
        if rodzaj == "kategoria":
            kat = rozwoj.KATEGORIE[klucz]
            st = rz["kategorie"][klucz]
            txt(scr, "UMIEJĘTNOŚĆ", r.x + 26, y + 6, 15, NIEB, "l")
            txt(scr, kat["nazwa"], r.x + 26, y + 30, 20, kol, "l")
            for j in range(rozwoj.MAX_STOPIEN):
                pygame.draw.rect(scr, (170, 220, 255) if j < st else (8, 22, 43),
                                 (r.x + 160 + j * 22, y + 24, 18, 12), border_radius=3)
            if st < rozwoj.MAX_STOPIEN:
                txt(scr, "%d PKT" % rozwoj.KOSZT_STOPNIA, r.right - 28, y + 24, 16, yq.YEL, "r")
                if sel:
                    txt(scr, "dalej: " + kat["stopnie"][st], r.right - 28, y + 6, 12, (200, 230, 255), "r")
            else:
                txt(scr, "MAX", r.right - 28, y + 24, 16, ZIEL, "r")
        elif rodzaj == "specjalna":
            k, prog, nazwa, _ = rozwoj.SPECJALNE[klucz]
            txt(scr, "ZDOLNOŚĆ · %s" % rozwoj.KATEGORIE[k]["nazwa"], r.x + 26, y + 6, 15, NIEB, "l")
            ma = klucz in rz["specjalne"]
            otw = rozwoj.mozna_specjalna(self.zapis, klucz)
            txt(scr, nazwa, r.x + 26, y + 30, 20, kol if (ma or otw) else SZARY, "l")
            if ma:
                txt(scr, "MASZ", r.right - 28, y + 24, 14, ZIEL, "r")
            elif otw:
                txt(scr, "%d PKT" % rozwoj.KOSZT_SPECJALNEJ, r.right - 28, y + 24, 16, yq.YEL, "r")
            else:
                txt(scr, "STOPIEŃ %d" % prog, r.right - 28, y + 24, 14, SZARY, "r")
        else:
            (a, b), nazwa, _ = rozwoj.SUPER[klucz]
            txt(scr, "SUPER · %s + %s" % (rozwoj.KATEGORIE[a]["nazwa"], rozwoj.KATEGORIE[b]["nazwa"]),
                r.x + 26, y + 6, 13, (255, 205, 60), "l")
            ma = rz["super"] == klucz
            otw = rozwoj.mozna_super(self.zapis, klucz)
            txt(scr, nazwa, r.x + 26, y + 30, 20, kol if (ma or otw) else SZARY, "l")
            if ma:
                txt(scr, "WYBRANA", r.right - 28, y + 24, 14, ZIEL, "r")
            elif otw:
                txt(scr, "%d PKT" % rozwoj.KOSZT_SUPER, r.right - 28, y + 24, 16, yq.YEL, "r")
            else:
                txt(scr, "ZAMKNIĘTA", r.right - 28, y + 24, 14, SZARY, "r")

    def wysokosc(self, i):
        return (34 if self.wiersze[i][0] in ("wroc", "reset") else 76 if self.wiersze[i][0] == "zlecenie"
                else 72 if self.wiersze[i][0] == "model" else 54)

    def draw_zlecenie(self, scr, r, y, i, kol, sel):
        a = zlecenia.stan(self.zapis)["aktywne"][i]
        gotowe = zlecenia.gotowe(a)
        txt(scr, "ZLECENIE BACY", r.x + 26, y + 6, 13, (159, 195, 227), "l")
        txt(scr, zlecenia.nazwa(a), r.x + 26, y + 26, 18, kol, "l")
        txt(scr, zlecenia.opis(a), r.x + 26, y + 47, 13, (220, 235, 250), "l")
        pygame.draw.rect(scr, (8, 22, 43), (r.x + 26, y + 60, 200, 8), border_radius=4)
        pygame.draw.rect(scr, (120, 230, 140) if gotowe else yq.YEL,
                         (r.x + 26, y + 60, 200 * a["postep"] // max(1, a["cel"]), 8), border_radius=4)
        txt(scr, "%d / %d" % (a["postep"], a["cel"]), r.x + 236, y + 64, 12, (200, 230, 255), "l")
        if gotowe:
            puls = int(20 * math.sin(self.t * 5))
            pygame.draw.rect(scr, (226, 140 + puls, 30), (r.right - 128, y + 2, 104, 24), border_radius=8)
            txt(scr, "ODBIERZ!", r.right - 76, y + 14, 15, (255, 255, 255))
        else:
            monety.rysuj(scr, r.right - 92, y + 16, 8)
            txt(scr, "%d" % a["monety"], r.right - 28, y + 16, 16, yq.YEL, "r")
        txt(scr, "+%d EXP" % a["exp"], r.right - 28, y + 33, 13, (150, 235, 255), "r")

    def widoczne(self, r):
        """Zakres wierszy, które mieszczą się w panelu; przewija tak, żeby wybrany był widoczny."""
        miejsce = r.h - LISTA_GORA - LISTA_DOL
        p = min(getattr(self, "pierwszy", 0), self.sel)
        while True:
            y, k = 0, p
            while k < len(self.wiersze) and y + self.wysokosc(k) <= miejsce:
                y += self.wysokosc(k) + 4
                k += 1
            if self.sel < k:
                break
            p += 1
        self.pierwszy = p
        return p, k

    def draw_panel(self, scr, W, H):
        g = stan(self.zapis)
        r = pygame.Rect(W - 420, 22, 400, H - 44)
        s = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(s, (22, 60, 102, 235), s.get_rect(), border_radius=18)
        scr.blit(s, r)
        if "ekran" in __import__("sys").modules:
            __import__("sys").modules["ekran"].zaslon(r)
        pygame.draw.rect(scr, (8, 22, 43), r, 4, border_radius=18)
        txt(scr, ("GARDEROBA", "GARAŻ", "JAMA YETI", "ZLECENIA")[self.zak], r.x + 24, r.y + 30, 30, (255, 255, 255), "l")
        self.demo.draw_portfel(scr, r.right - 22, r.y + 30)
        od, do = self.widoczne(r)
        if od > 0:                                             # strzałki przewijania
            poly(scr, (159, 195, 227), [(r.centerx - 10, r.y + 68), (r.centerx + 10, r.y + 68), (r.centerx, r.y + 58)])
        if do < len(self.wiersze):
            yb = r.bottom - LISTA_DOL + 4
            poly(scr, (159, 195, 227), [(r.centerx - 10, yb), (r.centerx + 10, yb), (r.centerx, yb + 10)])
        y = r.y + LISTA_GORA
        for i in range(od, do):
            rodzaj, klucz, nazwa = self.wiersze[i]
            sel = i == self.sel
            h = self.wysokosc(i)
            if sel:
                pygame.draw.rect(scr, (79, 134, 189), (r.x + 12, y - 6, r.w - 24, h), border_radius=10)
            kol = yq.YEL if sel else (255, 255, 255)
            if rodzaj == "zakladka":
                x = r.x + 26
                w_ = (r.w - 52 - 6 * (len(ZAKLADKI) - 1)) / len(ZAKLADKI)
                for j, nz in enumerate(ZAKLADKI):
                    akt = j == self.zak
                    pygame.draw.rect(scr, (255, 205, 60) if akt else (8, 22, 43), (x, y + 2, w_, 24), border_radius=8)
                    txt(scr, nz, x + w_ / 2, y + 14, 12, (8, 22, 43) if akt else (159, 195, 227))
                    if nz == "QUAD" and warto_zalozyc(self.zapis):                         # 1.0.16: wolny slot czeka
                        pygame.draw.circle(scr, (230, 70, 60), (int(x + w_ - 4), int(y + 2)), 8)
                        txt(scr, str(wolne_sloty(self.zapis)), x + w_ - 4, y + 2, 11, (255, 255, 255))
                    if nz == "ZLECENIA" and zlecenia.do_odebrania(self.zapis):          # czeka nagroda
                        pygame.draw.circle(scr, (230, 70, 60), (int(x + w_ - 4), int(y + 2)), 8)
                        txt(scr, str(zlecenia.do_odebrania(self.zapis)), x + w_ - 4, y + 2, 11, (255, 255, 255))
                    x += w_ + 6
                if self.zak == 2:
                    n, e_in, e_na = rozwoj.poziom_z_expa(rozwoj.exp(self.zapis))
                    wolne = max(0, rozwoj.wolne_punkty(self.zapis))
                    txt(scr, "POZIOM %d   EXP %d/%d   PUNKTY: %d" % (n, e_in, e_na, wolne) if e_na else
                        "POZIOM %d (MAX)   PUNKTY: %d" % (n, wolne), r.x + 26, y + 40, 14,
                        yq.YEL if wolne > 0 else (200, 230, 255), "l")
                elif self.zak == 3:
                    z = zlecenia.stan(self.zapis)
                    txt(scr, "WYKONANE: %d   DARMOWA WYMIANA: %d" % (z["wykonane"], z.get("wymiana", 0)),
                        r.x + 26, y + 40, 14, (200, 230, 255), "l")
                elif self.zak == 1 and not sel:                  # 1.0.16: co jest w slotach
                    ak = g["akcesoria"]["zalozone"]
                    nazwy = ", ".join(jezyk.t(AKCESORIA[k]["nazwa"]) for k in ak) or jezyk.t("nic")
                    wolne = wolne_sloty(self.zapis)
                    napis = jezyk.t("SLOTY %d/%d: %s") % (len(ak), sloty(self.zapis), nazwy)
                    if wolne:
                        napis += "   " + jezyk.t("WOLNE: %d") % wolne
                    while len(napis) > 12 and yq.font(13).size(napis)[0] > r.w - 52:
                        napis = napis[:-2]
                    txt(scr, napis, r.x + 26, y + 40, 13, yq.YEL if warto_zalozyc(self.zapis) else (200, 230, 255), "l")
                elif sel:
                    txt(scr, "< lewo / prawo: zakładka >", r.x + 26, y + 40, 13, (200, 230, 255), "l")
            elif rodzaj in ("kategoria", "specjalna", "super"):
                self.draw_rozwoj(scr, r, y, rodzaj, klucz, kol, sel)
            elif rodzaj == "zlecenie":
                self.draw_zlecenie(scr, r, y, klucz, kol, sel)
            elif rodzaj == "reset":
                txt(scr, ("> %s <" % nazwa) if sel else nazwa, r.centerx, y + 10, 16, kol)
            elif rodzaj == "wyglad":
                n = self.podglad[klucz]
                txt(scr, nazwa, r.x + 26, y + 6, 15, (159, 195, 227), "l")
                txt(scr, ("< %s >" % n) if sel else n, r.x + 26, y + 30, 20, kol, "l")
                c = probka(WYGLAD[klucz][n], self.t)
                if c is not None:
                    pygame.draw.circle(scr, O, (r.right - 150, y + 24), 12)
                    pygame.draw.circle(scr, c, (r.right - 150, y + 24), 9)
                if n in g["kupione"][klucz]:
                    stan_t = "ZAŁOŻONE" if g["wybrane"][klucz] == n else "MASZ"
                    txt(scr, stan_t, r.right - 28, y + 24, 14, (120, 230, 140), "r")
                else:
                    monety.rysuj(scr, r.right - 92, y + 24, 8)
                    txt(scr, "%d" % cena(self.zapis, CENA_WYGLADU), r.right - 28, y + 24, 16, yq.YEL, "r")
            elif rodzaj == "ulepszenie":
                u = ULEPSZENIA[klucz]
                poz = g["poziomy"][klucz]
                txt(scr, u["nazwa"], r.x + 26, y + 6, 15, (159, 195, 227), "l")
                txt(scr, u["etykiety"][poz], r.x + 26, y + 30, 20, kol, "l")
                for j in range(MAX_POZIOM):                     # paski poziomu
                    pygame.draw.rect(scr, (255, 170, 60) if j < poz else (8, 22, 43),
                                     (r.x + 160 + j * 22, y + 24, 18, 12), border_radius=3)
                if wersja_demo.max_ulepszenie(MAX_POZIOM) <= poz < MAX_POZIOM:
                    txt(scr, "PEŁNA GRA", r.right - 28, y + 24, 13, (200, 210, 220), "r")
                elif poz < MAX_POZIOM:
                    monety.rysuj(scr, r.right - 92, y + 24, 8)
                    txt(scr, "%d" % cena(self.zapis, CENY[poz]), r.right - 28, y + 24, 16, yq.YEL, "r")
                else:
                    txt(scr, "MAX", r.right - 28, y + 24, 16, (120, 230, 140), "r")
                if sel:                                         # co daje następny poziom
                    q0 = profil(self.zapis, self.demo.quad_bazowy())
                    if poz < MAX_POZIOM:
                        q1 = profil(self.zapis, self.demo.quad_bazowy(), {klucz: 1})
                        teraz = "%s  >  %s" % (opis_efektu(klucz, q0), opis_efektu(klucz, q1))
                    else:
                        teraz = opis_efektu(klucz, q0)
                    txt(scr, teraz, r.right - 28, y + 6, 12, (200, 230, 255), "r")
            elif rodzaj == "model":
                m = MODELE[klucz]
                txt(scr, "MODEL QUADA · %d %s" % (m["sloty"], "SLOT" if m["sloty"] == 1 else "SLOTY"),
                    r.x + 26, y + 6, 15, (159, 195, 227), "l")
                txt(scr, m["nazwa"], r.x + 26, y + 28, 20, kol, "l")
                if g["model"] == klucz:
                    txt(scr, "JEDZIESZ", r.right - 28, y + 24, 14, (120, 230, 140), "r")
                elif klucz in g["modele"]:
                    txt(scr, "MASZ", r.right - 28, y + 24, 14, (200, 210, 220), "r")
                elif not wersja_demo.model_ok(klucz):
                    txt(scr, "PEŁNA GRA", r.right - 28, y + 24, 13, (200, 210, 220), "r")
                else:
                    monety.rysuj(scr, r.right - 92, y + 24, 8)
                    txt(scr, "%d" % cena(self.zapis, m["cena"]), r.right - 28, y + 24, 16, yq.YEL, "r")
                for j, (nz, st) in enumerate(zip(NAZWY_STATOW, m["staty"])):     # paski statystyk
                    bx = r.x + 26 + j * 88
                    txt(scr, nz[:4] + ".", bx, y + 52, 10, (159, 195, 227), "l")
                    for b in range(5):
                        pygame.draw.rect(scr, (120, 230, 140) if b < st else (8, 22, 43),
                                         (bx + 36 + b * 9, y + 48, 7, 9), border_radius=2)
            elif rodzaj == "akcesorium":
                a, ak = AKCESORIA[klucz], g["akcesoria"]
                if sel:                                         # 1.0.16: co zmienia: bez części i z nią
                    bez = [k for k in ak["zalozone"] if k != klucz]
                    co, v0 = opis_akcesorium(klucz, profil(self.zapis, self.demo.quad_bazowy(), akcesoria=bez))
                    _, v1 = opis_akcesorium(klucz, profil(self.zapis, self.demo.quad_bazowy(), akcesoria=bez + [klucz]))
                    txt(scr, "%s:  %s  >  %s" % (jezyk.t(co), v0, v1), r.x + 26, y + 6, 12, (200, 230, 255), "l")
                else:
                    txt(scr, "WYPOSAŻENIE · SLOTY %d/%d" % (len(ak["zalozone"]), sloty(self.zapis)),
                        r.x + 26, y + 6, 15, (159, 195, 227), "l")
                txt(scr, a["nazwa"], r.x + 26, y + 30, 20, kol, "l")
                if klucz in ak["zalozone"]:
                    txt(scr, "ZAŁOŻONE", r.right - 28, y + 24, 14, (120, 230, 140), "r")
                elif klucz in ak["kupione"]:
                    txt(scr, "ZDJĘTE", r.right - 28, y + 24, 14, (200, 210, 220), "r")
                elif not wersja_demo.akcesorium_ok(klucz):
                    txt(scr, "PEŁNA GRA", r.right - 28, y + 24, 13, (200, 210, 220), "r")
                else:
                    monety.rysuj(scr, r.right - 92, y + 24, 8)
                    txt(scr, "%d" % cena(self.zapis, a["cena"]), r.right - 28, y + 24, 16, yq.YEL, "r")
            else:
                txt(scr, ("> %s <" % nazwa) if sel else nazwa, r.centerx, y + 10, 20, kol)
            y += h + 4
        rodzaj, klucz, _ = self.wiersze[self.sel]
        if rodzaj == "ulepszenie":
            pod = ULEPSZENIA[klucz]["opis"]
        elif rodzaj == "akcesorium":
            pod = AKCESORIA[klucz]["opis"]
        elif rodzaj == "model":
            pod = MODELE[klucz]["opis"]
        elif rodzaj == "wyglad":
            pod = "lewo/prawo: przymierz   Enter: kup albo załóż"
        elif rodzaj == "kategoria":
            pod = rozwoj.KATEGORIE[klucz]["opis"]
        elif rodzaj == "specjalna":
            pod = rozwoj.SPECJALNE[klucz][3]
        elif rodzaj == "super":
            pod = rozwoj.SUPER[klucz][2]
        elif rodzaj == "zakladka":
            pod = "Tab albo lewo/prawo: zmień zakładkę"
        elif rodzaj == "reset":
            pod = "oddaje wszystkie punkty rozwoju, monety z Edukacji zostają"
        elif rodzaj == "zlecenie":
            pod = "Enter: odbierz nagrodę   Delete: wymień (raz dziennie)"
        else:
            pod = "Esc: wróć"
        rozm = 13                                                      # długi opis zmniejsza się, żeby nie wyjść za panel
        while rozm > 9 and yq.font(rozm).size(jezyk.t(pod))[0] > r.w - 24:
            rozm -= 1
        txt(scr, pod, r.centerx, r.bottom - 22, rozm, (159, 195, 227))
        if self.info_t > 0:
            zle = self.info.startswith(("ZA MAŁO", "NAJPIERW", "WYMAKSUJ", "MOŻESZ", "MAKSYMALNY", "JUŻ", "JESZCZE", "BRAK"))
            txt(scr, self.info, 270, 250 - (2.2 - self.info_t) * 20, 34 if len(self.info) < 16 else 24,
                (255, 107, 94) if zle else yq.YEL)
