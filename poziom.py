"""
YETI NA QUADZIE – poziomy z pliku (format 1)

Ten moduł wczytuje ręcznie ułożony poziom (JSON z edytora) i uruchamia go
na silniku z yeti_na_quadzie.py. Plik gry nie jest zmieniany: PoziomGra
dziedziczy po Game i podmienia tylko teren, obiekty i kilka zasad.

Format pliku (wersja 1):
{
  "format": 1,
  "nazwa": "Krupówki o świcie",
  "limit_czasu": 60,                      # sekundy „do zamknięcia”, 0 = bez limitu
  "start": 170, "meta": 7000,             # pozycje x
  "teren": [[x, y], ...],                 # punkty terenu (y rośnie w dół)
  "nawierzchnie": [{"typ": "lod" | "zaspa" | "oaza" | "piaski" | "grobowiec", "x0": .., "x1": ..}],
  (grobowiec, od 1.0.16: wnętrze grobowca z sufitem GROBOWIEC_WYS nad terenem; skok nie przebije sufitu)
  "skocznie": [{"x": .., "w": .., "h": ..}],
  "przepasci": [{"x": .., "w": ..}],
  "obiekty": [{"typ": "owca" | "baran" | "oscypek" | "zloty" | "kloda"
                     | "checkpoint" | "drzewo" | "cepr" | "kozica", "x": .., "o": ..}]
}
"o" to wysokość nad ziemią (oscypki). Kłoda ma dodatkowo "w" (szerokość).
Opcjonalnie "platformy": [{"x0", "y0", "x1", "y1", "winda": {"dy": 200, "okres": 4}?}]:
deski nad terenem, na które wjeżdża się z góry (od dołu przejeżdża się przez nie).
"winda" porusza platformę w górę o dy i z powrotem w rytmie okres sekund.
Opcjonalnie obiekt "sekret" (1.0.16): ukryte wejście do tajnego poziomu, np.
  {"typ": "sekret", "x": .., "o": 376, "poziom": "sekret_jaskinia_muflona.json", "nazwa": "JASKINIA MUFLONA"}
  (plik leży w poziomy/sekrety/). "meta_muflon": true – zamiast schroniska na mecie muflon w fotelu.
Opcjonalnie "oaza_hamowanie": jak mocno woda oazy hamuje na tym poziomie (domyślnie 0.5).
Opcjonalnie "medale": {"zloto": s, "srebro": s, "braz": s}: czasy na medale
(bez nich liczone z limitu czasu: 45%, 65% i 85%).
"""
import bisect
import json
import math
import random
import sys

import pygame

import grafiki as gr
import kraina as kr
import swieta
import yeti_na_quadzie as yq
from yeti_na_quadzie import H, O, RED, YEL, ICE_TXT, ORANGE, W, arcp, ell, poly, rrect, thick, txt

FORMAT = 1
TYPY_OBIEKTOW = ("owca", "baran", "oscypek", "zloty", "kloda", "checkpoint", "drzewo", "cepr", "kozica", "sekret")
SEKRET_ZASIEG_X, SEKRET_ZASIEG_Y = 55, 80   # 1.0.16: ukryte wejście łapie się, gdy quad przejedzie tuż obok
PIERD_CO = 2.4                      # muflon w fotelu (meta tajnego poziomu): co tyle sekund pierdzi
PIERD_ZASIEG = 1100                 # ...gdy yeti jest bliżej niż tyle px
GLEBOKOSC_PRZEPASCI = 2000          # o tyle niżej jest „dno” przepaści
# 1.0.16: wycofana reguła „spadek o ponad 2500 px = przepaść” – zabijała przy zwykłych długich zjazdach i skokach.
# Pod chmurami Tatr III pilnuje tego tylko klucz "dno" w pliku poziomu.
                                    # (pod platformami Tatr III teren jest ~70 000 px niżej; najdłuższy zwykły lot spada ~1200 px)
ZOOM = 1.3                          # oddalenie kamery: świat widać 1,3 raza szerzej niż ekran 960×540
KAMERA_X = 280 * ZOOM               # tyle pikseli świata widać za yetim (na postoju)
KAMERA_PRZOD = 170                  # w pędzie kamera przesuwa się do przodu najwyżej o tyle…
KAMERA_PRZOD_K = .2                 # …po trochu z prędkością (pełne przesunięcie przy 85 km/h)
KAMERA_Y = 390 * ZOOM               # na tej wysokości ekranu stoi yeti po wczytaniu
KAMERA_GORA, KAMERA_DOL = 190 * ZOOM, 360 * ZOOM   # kamera rusza, gdy yeti wyjedzie poza ten pas ekranu
KAMERA_MAX_GORA, KAMERA_MAX_DOL = 160 * ZOOM, 430 * ZOOM   # poza ten pas yeti nie wyjedzie nigdy
SALTO_OBROT = 12.0                  # rad/s obrotu w powietrzu (pełne salto ~0,52 s, mieści się w zwykłym skoku z płaskiego)
SALTO_LADOWANIE = 1.25              # maks. różnica kąta przy lądowaniu (rad, ~70°), inaczej gleba
SALTO_DOKRECANIE = 9.0              # po puszczeniu ↓ quad sam dokręca do poziomu tak szybko (1/s)
SALTO_PROG = .6                     # dokręca do pełnego salta od 60% obrotu, wcześniej wraca
SKOK_MIN_V = 380                    # skok z miejsca / przy małej prędkości dostaje tyle rozpędu do przodu (38 km/h)
# ---------------------------------------------------------------- temperatura silnika (krainy)
# Plik poziomu: "klimat": "zimno" (silnik musi się rozgrzać) albo "goraco" (może się przegrzać).
# Bez klucza silnik działa jak dotąd. Garaż: "podgrzewacz" (>1 = szybsza rozgrzewka), "chlodnica" (>1 = wolniej się grzeje).
ZIMNY_MOC = .7                      # zimny silnik ma tyle mocy...
ROZGRZEWKA_S = 3.5                  # ...i rozgrzewa się na gazie w tyle sekund
STYGNIECIE_ZIMNO = .03              # na mrozie bez gazu stygnie o tyle na sekundę
JASKINIA_STYGNIECIE = 3.0           # 1.0.16: w jaskini (zimny klimat) bez gazu stygnie tyle razy szybciej...
JASKINIA_ROZGRZEWKA = .5            # ...a na gazie rozgrzewa się o połowę wolniej
GORACO_START = .35                  # w gorącej krainie silnik startuje ciepły
GRZANIE = .10                       # pełny gaz grzeje o tyle na sekundę (od startu do przegrzania ok. 6–7 s)
CHLODZENIE = .28                    # bez gazu stygnie o tyle na sekundę...
CHLODZENIE_LOT = .12                # ...w locie dodatkowo o tyle...
CHLODZENIE_LOD = .5                 # ...a na lodzie / w kałuży o tyle
GRZANIE_EGIPT = .14                 # w Egipcie upał: pełny gaz grzeje szybciej (przegrzanie po ok. 4–5 s gazu)
GORACO_START_EGIPT = .45
CHLODZENIE_CIEN = .19               # w cieniu palmy stygnie o tyle na sekundę (z gazem prawie stoi w miejscu)
CIEN_ZASIEG = 110                   # tyle px od pnia sięga cień
CHLODZENIE_OAZA = 1.0               # w wodzie oazy stygnie o tyle na sekundę...
OAZA_HAMOWANIE = .5                 # ...ale woda trochę hamuje (część prędkości na sekundę)
OAZA_PODRYW = 3.2                   # wjazd do wody podrywa przednie koło (prędkość obrotu, rad/s przy 90 km/h)
OAZA_UNOSZENIE = .9                 # w wodzie gaz łatwiej trzyma przód w górze
PIASKI_V = 300                      # ruchome piaski: poniżej tej prędkości mocno trzymają...
PIASKI_HAMOWANIE_WOLNO = 1.1        # ...hamują o tyle prędkości na sekundę
PIASKI_HAMOWANIE = .3               # ...a w pędzie tylko trochę
PIASKI_STOJ_V = 110                 # wolniej niż to = quad się zapada
GROBOWIEC_WYS = 330                 # grobowiec (1.0.16): sufit tyle px nad terenem
GROBOWIEC_GLOWA = 150               # yeti z quadem mają tyle wysokości: wyżej nie podskoczą (głowa w sufit)
GROBOWIEC_STROP = 46                # grubość kamiennego stropu; po jego wierzchu da się jechać (dach grobowca)
PIASKI_CZAS = 1.8                   # po tylu sekundach zapadania piaski wciągają quada (strata życia, powrót do punktu)
PIASKI_GLEBOKOSC = 46               # o tyle px quad zapada się na końcu
PIASKI_WHEELIE = .35                # w piaskach gaz podnosi przód tylko w tej części
ZGASL_HAMOWANIE = 1.4               # zgaszony silnik hamuje quada (część prędkości na sekundę)
ZGASNIECIE_V = .5                   # w chwili przegrzania quad traci tyle prędkości (szarpnięcie)
ZGASL_S = 3.0                       # przegrzany silnik gaśnie na tyle sekund
PO_ZGASNIECIU = .65                 # i wraca z taką temperaturą
# ---------------------------------------------------------------- punkty (1.0.08)
yq.PUNKTY_ZA_LOT = False            # koniec z punktami za sam czas w powietrzu (kicanie)
SALTO_TABELA = {1: 50, 2: 150, 3: 300, 4: 500}       # dalej +250 za każde kolejne (1.0.16: punkty /10)
AKROBATA = 1.5                      # zdolność Dieta: salta x1,5
SKOCZNIA_PKT, SKOCZNIA_DALEKO_PKT, SKOCZNIA_DALEKO_S = 20, 40, 1.5
CZYSTE_LADOWANIE_PKT, CZYSTE_LADOWANIE_KAT = 10, .15
KOLA_PKT_S, KOLA_PKT_MAX = 10, 100
CEPR_PKT, KOZICA_PKT = 30, 30
META_PKT = 100
ZLOTY_PKT = 50
MEDAL_PKT = {1: 50, 2: 100, 3: 200}
ZLOTO_SEK_PKT, ZLOTO_SEK_MAX = 5, 150
BEZ_STRATY_PKT, KOMPLET_OSCYPKOW_PKT = 100, 50
# ---------------------------------------------------------------- super umiejętności
SILA_GOR_S = 20.0                   # tyle sekund ładuje się pasek siły gór
WYRZUTNIA_STRZALY, WYRZUTNIA_V = 3, 1000
TARCZA_RAZY, TARCZA_S = 2, 2.5
NITRO_RAZY, NITRO_S, NITRO_MOC, NITRO_V = 2, 2.0, 1.7, 350
LEWITACJA_RAZY, LEWITACJA_S = 1, 1.5
OSWIECENIE_RAZY, OSWIECENIE_S, OSWIECENIE_TEMPO = 2, 3.0, .5
ZEN_TEMPO = .7
SCIAGA_V = 450.0                    # zdolność Ściąga: po stracie życia rusza z 45 km/h
SUPER_RAZY = {"wyrzutnia": WYRZUTNIA_STRZALY, "tarcza": TARCZA_RAZY, "nitro": NITRO_RAZY,
              "lewitacja": LEWITACJA_RAZY, "oswiecenie": OSWIECENIE_RAZY}
TEMPO_GRY = .85                     # cała gra (fizyka, wrogowie, windy, zegar) chodzi w 85% tempa: trasy bez zmian, jazda spokojniejsza
SKOK_PIONOWY = True                 # sama spacja: skok w górę (zachowuje obecny rozpęd); gaz + spacja: skok w dal
SKOK_MIN_V_STOK = .1                # na podjeździe stromszym niż ok. 6°...
SKOK_MIN_V_POD_GORE = 330           # ...skok daje mniej rozpędu (da się wskoczyć na próg, ale kicanie nie zastąpi jazdy)
ODRYW_RZUT = True                   # przy skoku prędkość wzdłuż stoku dzieli się na poziomą i pionową (skocznie bez zmian)
SKOK_STOK = .3                      # jaka część „wybicia ze stoku” dochodzi do skoku (silnik: 100%)
SKOCZNIA_UNIES = .6                 # skocznia wyrzuca co najmniej na 60% swojej wysokości nad szczyt
GARB_RZUT = False                   # wybicie z garbu: rozkład prędkości wzdłuż stoku (fizycznie; zmienia przejazdy poziomów)
GARB_VY_MAX = -1100                 # wybicie z garbu bez skoku: najwyżej tyle w górę (silnik dawał nawet -2900)
SKOK_SERIA_STOK_MAX = .75           # ...ale tylko na stoku, na który da się wjechać (do ok. 37°); progi bez zmian
SKOK_SERIA_V = 170                  # tyle rozpędu dostaje skok z serii pod górę (zamiast SKOK_MIN_V_POD_GORE)
SKOK_SERIA_OKNO = .6                # pod górę skok krócej niż tyle s po lądowaniu nie dodaje rozpędu
SKOK_SPOZNIONY_S = .12              # tyle s po wybiciu ze skoczni spacja jeszcze liczy się jak skok na skoczni
SKOK_NA_SKOCZNI_VY = 180            # skok na skoczni dokłada tyle do wybicia skoczni
SKOK_VY_MAX = -1100                 # najmocniejszy skok ze stoku/skoczni (wys. ~340 px); same skocznie bez skoku bez zmian
ZWOLNIENIE_CZAS = .45               # ile sekund trwa zwolnienie po udanym salcie…
ZWOLNIENIE_TEMPO = .35              # …i jak bardzo zwalnia (0,35 = prawie 3 razy wolniej)
SMUGI_OD = 1100                     # od tej prędkości (110 km/h) po ekranie lecą smugi wiatru
KLODA_ODBICIE_V = 380               # po uderzeniu w kłodę yeti odbija się do tyłu z tą prędkością…
PODPOWIEDZ_ZASIEG = 900             # samouczek: tyle pikseli za tabliczką widać jej podpowiedź
KLODA_PODSKOK_VY = -380             # lądowanie z góry na kłodzie: nie rani, tylko podbija nad nią
KLODA_ODBICIE_VY = -320             # …i lekko w górę, żeby mieć rozbieg do skoku
SALTO_PUNKTY = 750                  # za każde pełne salto
SALTO_MIN_DX = 150                  # 1.0.16: salto liczy się tylko po skoku dalej niż tyle px w przód...
                                    # ...i z lądowaniem dalej niż poprzednie zaliczone salto (bez farmienia w miejscu)
CEPR_ZASIEG = 1100                  # cepr rusza, gdy yeti jest tak blisko
CEPR_PREDKOSC = 230                 # jak szybko cepr zjeżdża na sankach (w lewo)
KOZICA_SKOK, KOZICA_OKRES = 250, 2.8   # wysokość i rytm skoków kozicy
KOZICA_W_LOCIE = .7                 # jaką część rytmu kozica jest w powietrzu
_YETI_PODMIENIONY = False           # yeti.png podmienia rysunek tylko raz
PLATFORMA_TOL = 26                  # o tyle yeti może „wskoczyć” na platformę z dołu (próg wjazdu)
PLATFORMA_ZAPAS = 18                # platforma trzyma tyle px dalej, niż ją widać (z obu stron): mniej frustrujących skoków

# Koła: przód i tył mogą się oderwać. Kąt dodatni = przód w dół (jak w salcie), ujemny = przód w górze.
KOLA = True                         # False wyłącza całą mechanikę
KOLA_PUNKTY_OD = 1.0                # od tylu sekund jazdy na jednym kole są punkty
GLEBA_CZAS = 1.4                    # tyle trwa wywrotka: yeti leci z quada, potem start od nowa
GLEBA_COFA = 260                    # o tyle px cofa po wywrotce
DUCH_FPS = 30                       # tyle razy na sekundę zapisujemy pozycję do ducha


# ---------------------------------------------------------------- plik poziomu
def mmss(t, dziesiate=False):
    """Czas jak na zegarze gry: 2:24 albo 2:24.5 (1.0.16: progi medali też w minutach)."""
    t = max(0.0, float(t))
    if dziesiate:
        return "%d:%04.1f" % (t // 60, t % 60)
    t = int(math.ceil(t - 1e-9))
    return "%d:%02d" % (t // 60, t % 60)


def nowy_poziom():
    """Pusty poziom: łagodne pagórki, start i meta."""
    pts = [[x, round(390 + 40 * math.sin(x * .003))] for x in range(0, 6001, 300)]
    return {"format": FORMAT, "nazwa": "Nowy poziom", "limit_czasu": 60, "start": 170, "meta": 5800,
            "teren": pts, "nawierzchnie": [], "skocznie": [], "przepasci": [], "obiekty": [], "platformy": []}


def popraw(d):
    """Uzupełnia brakujące pola i porządkuje dane (np. sortuje punkty terenu)."""
    base = nowy_poziom()
    for k, v in base.items():
        d.setdefault(k, v)
    if d["format"] > FORMAT:
        raise ValueError("Plik ma format %s, a ten edytor zna tylko format %d." % (d["format"], FORMAT))
    d["teren"] = sorted([list(p) for p in d["teren"]])
    if len(d["teren"]) < 2:
        d["teren"] = base["teren"]
    for o in d["obiekty"]:
        o.setdefault("o", 0)
        if o["typ"] == "kloda":
            o.setdefault("w", 60)
    return d


MEDALE = ("braz", "srebro", "zloto")
NAZWY_MEDALI = {"braz": "BRĄZ", "srebro": "SREBRO", "zloto": "ZŁOTO"}
KOLORY_MEDALI = {"braz": (205, 127, 50), "srebro": (205, 215, 225), "zloto": (255, 205, 60)}


def medale(d):
    """Czasy na medale w sekundach. Bez ustawień w pliku: części limitu czasu."""
    m = d.get("medale") or {}
    lim = d.get("limit_czasu") or 60
    domyslne = {"zloto": round(lim * .45), "srebro": round(lim * .65), "braz": round(lim * .85)}
    return {k: m.get(k, domyslne[k]) for k in MEDALE}


def medal_za(d, czas):
    """0 = brak, 1 = brąz, 2 = srebro, 3 = złoto."""
    m = medale(d)
    for i, k in reversed(list(enumerate(MEDALE))):
        if czas <= m[k]:
            return i + 1
    return 0


def rysuj_medal(scr, cx, cy, r, poziom_medalu):
    """Okrągły medal ze wstążką; poziom 0 = szare puste kółko."""
    if poziom_medalu <= 0:
        pygame.draw.circle(scr, (60, 80, 105), (int(cx), int(cy)), int(r), 2)
        return
    kol = KOLORY_MEDALI[MEDALE[poziom_medalu - 1]]
    poly(scr, RED, [(cx - r * .7, cy - r * 2.1), (cx - r * .1, cy - r * 2.1), (cx + r * .15, cy - r * .6),
                    (cx - r * .45, cy - r * .6)], w=2)
    poly(scr, (40, 90, 200), [(cx + r * .1, cy - r * 2.1), (cx + r * .7, cy - r * 2.1), (cx + r * .45, cy - r * .6),
                              (cx - r * .15, cy - r * .6)], w=2)
    ell(scr, kol, cx, cy, r, r)
    ell(scr, tuple(min(255, c + 40) for c in kol), cx - r * .2, cy - r * .2, r * .45, r * .45, False)


def wczytaj(sciezka):
    with open(sciezka, encoding="utf-8") as f:
        return popraw(json.load(f))


def zapisz(d, sciezka):
    d["format"] = FORMAT
    d["teren"] = sorted(d["teren"])
    with open(sciezka, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


PREDKOSC_MAX = 2000                 # 200 km/h (w grze 950 = 95 km/h); tyle da się osiągnąć z górki

# ---------------------------------------------------------------- profil quada (pod garaż)
# Cała jazda quada w jednym miejscu. Ulepszenia z garażu zmieniają tylko te liczby, np.:
#   opony: przyczepnosc ↑   łańcuchy: przyczepnosc_lod ↑, hamulec_lod ↑   silnik: moc ↑ (wheelie też rośnie)
#   balast/dłuższa rama: srodek_tyl ↓, stabilnosc ↑   hamulce: hamulec ↑ (ale i stoppie ↑)   zawieszenie: zawieszenie ↓
QUAD = {
    # silnik, hamulce, opony
    "moc": 350, "moc_lod": 280,            # przyspieszenie z gazem (px/s²) na śniegu i na lodzie (było 420/330)
    "predkosc_max": 950,                   # powyżej (95 km/h) silnik już nie przyspiesza, resztę daje zjazd (było 1200)
    "hamulec": 750, "hamulec_lod": 180,    # hamowanie w przód
    "wsteczny": 420, "wsteczny_lod": 160,  # cofanie
    "opor_snieg": .15, "opor_lod": .05,    # opór toczenia: mniejszy = dłużej trzyma rozpęd
    "przyczepnosc": .23,                   # tarcie opon o śnieg pod górę: za mała = koła buksują (od ~20°)
    "przyczepnosc_lod": .14,               # to samo na lodzie
    "chwyt_plasko": .45,                   # na płaskim śnieg trzyma dodatkowo tyle (koła nie buksują)...
    "chwyt_spadek": 3.0,                   # ...ten zapas znika do ok. 9° pod górę; dalej liczy się tylko przyczepność
    "buksowanie": .3,                      # jaka część mocy ponad przyczepność i tak pcha (koła buksują, ale jedziesz)
    "skok": 640,                           # siła skoku
    # balans: koła odrywają się od ziemi (kąt dodatni = przód w dół, ujemny = przód w górze)
    "stabilnosc": 8.0,                     # jak mocno quad wraca na oba koła
    "srodek_tyl": .35,                     # środek ciężkości nad tylną osią (rad); mniej = łatwiej o wywrotkę do tyłu
    "srodek_przod": .45,                   # to samo dla przewrotu przez kierownicę
    "wheelie_gaz": 12.0,                   # jak mocno gaz podnosi przód (rośnie też z mocą silnika)
    "wheelie_od_v": 150,                   # na prawie stojącym quadzie gaz nie podnosi przodu...
    "wheelie_do_v": 800,                   # ...ani powyżej tej prędkości (px/s)
    "wheelie_plasko": .85,                 # na płaskim gaz podnosi przód słabiej...
    "wheelie_pod_gore": .9,                # ...a pod górę mocniej (na 1 rad nachylenia)
    "stoppie": 8.0,                        # jak mocno hamulec w pędzie podnosi tył
    "wplyw_stoku": .6,                     # pod górę łatwiej o wywrotkę do tyłu (0 = stok nie ma wpływu)
    "wplyw_stoku_hamowanie": .9,           # z górki hamulec łatwiej podnosi tył
    "pochyl": 8.0,                         # puszczony gaz: yeti pochyla się i sprowadza przód w dół (ratunek)
    "tlumienie": 3.0,
    "wywrotka_tyl": 1.3,                   # rad (~75°): przód tak wysoko = gleba na plecy
    "wywrotka_przod": 1.0,                 # rad (~57°): tył tak wysoko = gleba przez kierownicę
    "zawieszenie": .5,                     # jaka część krzywego lądowania podbija quad na jedno koło
}
META_ZASIEG = 120                   # tyle px od schroniska liczy się jako „na miejscu”
LADOWANIE_RZUT = True               # lądowanie zachowuje tylko prędkość wzdłuż stoku (bez efektu trampoliny)
LADOWANIE_STRATA = .8              # jaka część uderzenia w stok pod górę zjada prędkość
LADOWANIE_ZYSK = .25                # ile przyspieszenia daje lądowanie na stok w dół...
LADOWANIE_ZYSK_MAX = 150            # ...ale najwyżej tyle px/s (15 km/h)
SCIANA_ZA_META = 900                # zapora „szlak zamknięty” tyle px za schroniskiem
SCIANA_ODBICIE = .25                # z jaką częścią prędkości zapora odbija quada
META_PREDKOSC = 250                 # żeby skończyć, trzeba zwolnić poniżej 25 km/h
LEWA_KRAWEDZ = 100                  # lewy koniec terenu w trakcie jazdy (silnik blokuje x < 60)
ZAPAS_W_LEWO = 1500                 # tyle płaskiego terenu jest jeszcze na lewo od początku poziomu


def przesun(d, dx):
    """Kopia poziomu przesunięta w poziomie o dx."""
    d = json.loads(json.dumps(d))
    d["start"] += dx
    d["meta"] += dx
    for p in d["teren"]:
        p[0] += dx
    for n in d["nawierzchnie"]:
        n["x0"] += dx
        n["x1"] += dx
    for r in d["skocznie"] + d["przepasci"] + d["obiekty"]:
        r["x"] += dx
    for p in d.get("platformy", []):
        p["x0"] += dx
        p["x1"] += dx
    for p in d.get("podpowiedzi", []):
        p["x"] += dx
    return d


# ---------------------------------------------------------------- teren
class Teren:
    """Wysokość terenu: gładka krzywa przez punkty + skocznie + przepaści."""

    def __init__(self, d):
        pts = sorted(d["teren"])
        self.xs = [p[0] for p in pts]
        self.ys = [p[1] for p in pts]
        self.ramps = d["skocznie"]
        self.gaps = d["przepasci"]
        self.ms = self.slopes()

    def slopes(self):
        """Nachylenia w punktach (metoda Fritscha-Carlsona): krzywa nie „przestrzeliwuje”,
        więc płaski odcinek zostaje płaski, a między punktami nie powstają dodatkowe dołki."""
        xs, ys, n = self.xs, self.ys, len(self.xs)
        h = [max(1e-6, xs[i + 1] - xs[i]) for i in range(n - 1)]
        dl = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
        m = [0.0] * n
        m[0], m[-1] = dl[0], dl[-1]
        for i in range(1, n - 1):
            if dl[i - 1] * dl[i] <= 0:
                m[i] = 0.0
            else:
                w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
                m[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
        return m

    def base(self, x):
        xs, ys, ms = self.xs, self.ys, self.ms
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = bisect.bisect_right(xs, x) - 1
        hh = xs[i + 1] - xs[i]
        t = (x - xs[i]) / hh
        t2, t3 = t * t, t * t * t
        return ((2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * hh * ms[i] +
                (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * hh * ms[i + 1])

    def ramp(self, x):
        for r in self.ramps:
            d = x - r["x"]
            if 0 <= d < r["w"]:
                return -r["h"] * (d / r["w"]) ** 2
        return 0

    def in_gap(self, x):
        return any(g["x"] <= x <= g["x"] + g["w"] for g in self.gaps)

    def surface(self, x):
        """Wysokość powierzchni bez przepaści (do rysowania i obiektów)."""
        return self.base(x) + self.ramp(x)

    def h(self, x):
        return self.surface(x) + (GLEBOKOSC_PRZEPASCI if self.in_gap(x) else 0)


# ---------------------------------------------------------------- obrazki
def owca_surface(baran):
    """Owca bacy (baran jest większy i ma rogi). Zwraca (obrazek, punkt na ziemi)."""
    k = 1.7 if baran else 1.0
    w, h = int(72 * k), int(70 * k)
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    ox, oy = w / 2, h - 6 * k

    def P(x, y):
        return (ox + x * k, oy + y * k)

    for lx in (-12, -4, 8, 15):                                    # nogi
        pygame.draw.line(s, (52, 52, 62), P(lx, -14), P(lx, 0), max(3, int(4 * k)))
    for cx, cy, r in ((-14, -26, 10), (-4, -32, 11), (8, -31, 11), (17, -25, 10),
                      (2, -21, 12), (-10, -18, 9), (14, -17, 9)):  # runo
        ell(s, (246, 244, 236), *P(cx, cy), r * k, r * k)
    ell(s, (246, 244, 236), *P(2, -26), 18 * k, 10 * k, False)
    ell(s, (70, 66, 74), *P(-24, -32), 8 * k, 10 * k)               # głowa (patrzy w lewo)
    ell(s, (70, 66, 74), *P(-18, -39), 5 * k, 3 * k)                # ucho
    ell(s, (255, 255, 255), *P(-26, -35), 2.6 * k, 2.6 * k, False)
    ell(s, (0, 0, 0), *P(-27, -35), 1.3 * k, 1.3 * k, False)
    if baran:                                                       # zakręcone rogi
        pygame.draw.lines(s, (196, 160, 98), False, arcp(*P(-20, -36), 7 * k, -2.6, 2.2, 12), int(4 * k))
        pygame.draw.lines(s, O, False, arcp(*P(-20, -36), 9 * k, -2.6, 2.2, 12), 2)
    return s, (ox, oy)


def oscypek_surface(zloty=False):
    """Oscypek 50×24 (jak ryba w grze). Złoty to znajdźka."""
    s = pygame.Surface((50, 24), pygame.SRCALPHA)
    body = YEL if zloty else (222, 168, 92)
    pts = [(4, 12), (12, 5), (38, 5), (46, 12), (38, 19), (12, 19)]
    poly(s, body, pts)
    for x in (16, 23, 30, 37):                                      # wzór z foremki
        pygame.draw.line(s, (170, 112, 52) if not zloty else ORANGE, (x - 2, 7), (x + 2, 17), 2)
    if zloty:
        for a in range(4):
            an = a * math.pi / 2 + .4
            pygame.draw.line(s, (255, 255, 255), (25, 12), (25 + math.cos(an) * 9, 12 + math.sin(an) * 6), 1)
    return s


def cepr_surface():
    """Cepr na sankach, zjeżdża w lewo prosto na yetiego. (obrazek, punkt na ziemi)"""
    s = pygame.Surface((90, 112), pygame.SRCALPHA)   # 1.0.16: wyżej miejsce na czapkę
    ox, oy = 45, 104

    def P(x, y):
        return (ox + x, oy + y)

    pygame.draw.lines(s, O, False, [P(-34, -12), P(-38, -4), P(-30, 0), P(30, 0)], 3)   # płozy
    rrect(s, (176, 112, 60), *P(-32, -16), 62, 8, 3)                              # deska sanek
    rrect(s, (40, 70, 140), *P(-22, -30), 40, 16, 6)                              # nogi w dżinsach
    ell(s, (225, 60, 70), *P(6, -42), 15, 17)                                     # kurtka
    thick(s, O, P(0, -48), P(-16, -66), 9)                                        # ręce w górze
    thick(s, (225, 60, 70), P(0, -48), P(-16, -66), 5)
    thick(s, O, P(10, -48), P(20, -68), 9)
    thick(s, (225, 60, 70), P(10, -48), P(20, -68), 5)
    ell(s, (250, 214, 180), *P(2, -64), 11, 11)                                   # głowa
    if swieta.jest():                                                             # święta: czapka Mikołaja
        swieta.czapka(s, *P(2, -63), 17, kier=1)
    else:
        yq.poly(s, (60, 110, 200), [P(-10, -66), P(-8, -76), P(2, -80), P(12, -76), P(14, -66)])  # czapka
        ell(s, (255, 255, 255), *P(2, -82), 5, 5)                                 # pompon
    ell(s, (255, 255, 255), *P(-4, -64), 3, 3.4, False)                           # przerażone oczy
    ell(s, (255, 255, 255), *P(4, -64), 3, 3.4, False)
    ell(s, (0, 0, 0), *P(-5, -64), 1.4, 1.4, False)
    ell(s, (0, 0, 0), *P(3, -64), 1.4, 1.4, False)
    ell(s, (90, 30, 30), *P(-1, -57), 3, 3.5, False)                              # „aaa!”
    return s, (ox, oy)


def kozica_surface():
    """Kozica tatrzańska, skacze w miejscu przez trasę. (obrazek, punkt na ziemi)"""
    s = pygame.Surface((80, 80), pygame.SRCALPHA)
    ox, oy = 40, 74
    brz, ciem = (122, 82, 52), (60, 40, 30)

    def P(x, y):
        return (ox + x, oy + y)

    for lx, k in ((-14, -3), (-6, 3), (10, -3), (17, 3)):                         # nogi
        pygame.draw.line(s, ciem, P(lx, -18), P(lx + k, 0), 4)
    ell(s, brz, *P(2, -28), 22, 13)                                               # tułów
    pygame.draw.line(s, ciem, P(-14, -38), P(18, -38), 3)                         # ciemny pas grzbietu
    thick(s, O, P(-14, -32), P(-22, -46), 12)                                     # szyja
    thick(s, brz, P(-14, -32), P(-22, -46), 8)
    ell(s, (236, 226, 200), *P(-26, -50), 9, 8)                                   # jasny pysk
    pygame.draw.line(s, ciem, P(-30, -56), P(-24, -46), 3)                        # ciemny pas na pysku
    ell(s, (0, 0, 0), *P(-27, -53), 1.6, 1.6, False)
    pygame.draw.lines(s, (20, 20, 24), False, [P(-24, -57), P(-23, -68), P(-18, -70), P(-17, -65)], 3)  # różki
    pygame.draw.lines(s, (20, 20, 24), False, [P(-20, -56), P(-18, -66), P(-13, -68), P(-12, -63)], 3)
    ell(s, ciem, *P(24, -32), 4, 4)                                               # ogonek
    return s, (ox, oy)


# ---------------------------------------------------------------- gra na poziomie z pliku
class PoziomGra(yq.Game):
    """Silnik z yeti_na_quadzie.py, ale teren i obiekty pochodzą z pliku."""

    def __init__(self, dane, start_x=None, quad=None):
        # Silnik gry nie pozwala zjechać na lewo od x=60, więc na czas jazdy przesuwamy
        # cały poziom w prawo, tak żeby jego lewy koniec wypadł za tą granicą.
        # Dzięki temu można jechać na lewo od startu. Plik i edytor zachowują twoje współrzędne.
        lewy = min(dane["teren"][0][0], dane["start"]) - ZAPAS_W_LEWO
        self.dx = LEWA_KRAWEDZ - lewy
        dane = przesun(dane, self.dx)
        self.dane = dane
        self.start_x = None if start_x is None else max(LEWA_KRAWEDZ + 20, start_x + self.dx)
        yq.MAXV = PREDKOSC_MAX          # silnik gry czyta limit prędkości z tej zmiennej
        self.quad = dict(QUAD if quad is None else quad)   # profil quada (garaż podaje własny)
        self.kask = int(self.quad.get("kask", 0))          # kask z garażu: jedna gleba bez straty życia
        super().__init__()
        q = self.quad
        self.lives = self.zycia_start = int(q.get("zycia", 3))
        self.max_zycia = self.zycia_start                              # 1.0.16: apteczka leczy do tylu serc
        self.apteczka_postep = 0.0                                     # ułamek serca z apteczki (dar w BEZ KOŃCA)
        self.skoki_w_locie = int(q.get("podwojny_skok", 0))           # dar PODWÓJNY SKOK
        self.baran_v = q.get("baran_v", yq.BIG_V)
        self.seria_okno = q.get("seria_okno", 2.0)
        self.spadochron = int(q.get("spadochron", 0))
        self.drugi_oddech = int(q.get("drugi_oddech", 0))
        self.super = q.get("super")
        self.super_razy = SUPER_RAZY.get(self.super, 0)
        self.sila = 0.0
        self.tarcza_t = self.nitro_t = self.lewitacja_t = self.oswiecenie_t = 0.0
        self.pociski = []
        self.lot_skocznia = False
        self.podsumowanie = []
        self.kraina = dane.get("kraina", "tatry")
        self.lawina = dict(dane["lawina"], x=dane["start"] + dane["lawina"]["start"], v=dane["lawina"]["v0"]) \
            if dane.get("lawina") else None                             # tryb bez końca: goniąca lawina
        self.dystans = 0                                                # metry od startu (tryb bez końca)
        self.klimat = dane.get("klimat") or ("goraco" if self.kraina == "egipt" else None if dane.get("lawina") else "zimno")
        if self.klimat not in ("zimno", "goraco"):                     # "brak" w pliku: bez temperatury silnika
            self.klimat = None                                         # 1.0.16: Tatry domyślnie z zimnym silnikiem
        self.oazy = []
        self.oaza_hamowanie = float(dane.get("oaza_hamowanie", OAZA_HAMOWANIE))   # poziom może mieć płytszą wodę (np. bród na Nilu)
        self.dno = float(dane["dno"]) if dane.get("dno") is not None else None   # 1.0.16: niżej = upadek (Tatry III)
        self.chlodzi = None             # "CIEŃ" / "OAZA", gdy coś chłodzi silnik (do HUD-u)
        self.temp = (GORACO_START_EGIPT if self.kraina == "egipt" else GORACO_START) if self.klimat == "goraco" else 0.0
        self.zgasl = 0.0
        self.peng_img = {False: owca_surface(False), True: owca_surface(True)}
        self.cepr_img = cepr_surface()
        self.kozica_img = kozica_surface()
        self.dol = False                # strzałka w dół: salto w przód
        self.fish_img = oscypek_surface()
        self.gold_img = oscypek_surface(True)
        self.wczytaj_grafiki()
        kr.ustaw(self)                  # Egipt i inne krainy: obrazki, niebo, oazy
        self.st = "play"
        self.podpowiedz = "SPACJA: JESZCZE RAZ   G: TEN CZAS NA ZŁOTO   TAB: EDYTOR"
        self.duch = None                # [[x, y, kąt], ...] co 1/30 s, x jak w pliku poziomu
        self.pokaz_ducha = True

    def wczytaj_grafiki(self):
        """Obrazki z folderu grafiki/ zastępują te rysowane kodem (jeśli są)."""
        global _YETI_PODMIENIONY
        if not _YETI_PODMIENIONY:
            gr.podmien_yeti(yq)
            _YETI_PODMIENIONY = True
        self.peng_img = {False: gr.sprite("owca") or self.peng_img[False],
                         True: gr.sprite("baran") or self.peng_img[True]}
        self.cepr_img = gr.sprite("cepr") or self.cepr_img
        self.kozica_img = gr.sprite("kozica") or self.kozica_img
        self.fish_img = gr.wczytaj("oscypek") or self.fish_img
        self.gold_img = gr.wczytaj("zloty_oscypek") or self.gold_img
        self.sky = gr.wczytaj("niebo") or self.sky
        self.gory_img = gr.wczytaj("gory")              # bez pliku: góry rysowane kodem
        self.snieg_img = gr.wczytaj("snieg")            # bez pliku: śnieg jednolity
        self.swierk_img = gr.wczytaj("swierk")
        self.schronisko_img = gr.wczytaj("schronisko")

    # ---- wczytanie poziomu zamiast losowania
    def gen(self):
        d = self.dane
        self.T = Teren(d)
        self.meta = d["meta"]
        self.L = 10 ** 9                 # meta silnika daleko: o końcu decyduje zatrzymanie przy schronisku
        self.limit = d.get("limit_czasu", 0)
        self.ice = [(n["x0"], n["x1"]) for n in d["nawierzchnie"] if n["typ"] == "lod"]
        self.zaspy = [(n["x0"], n["x1"]) for n in d["nawierzchnie"] if n["typ"] == "zaspa"]
        self.piaski = [(n["x0"], n["x1"]) for n in d["nawierzchnie"] if n["typ"] == "piaski"]
        self.grobowce = [(n["x0"], n["x1"]) for n in d["nawierzchnie"] if n["typ"] == "grobowiec"]
        self.zapadanie = 0.0                                            # ile sekund quad stoi w ruchomych piaskach
        self.ramps = d["skocznie"]
        ob = d["obiekty"]
        self.pens = [{"x": o["x"], "big": o["typ"] == "baran", "st": 0, "ph": yq.hash1(o["x"]) * 6,
                      "fx": 0, "fy": 0, "vx": 0, "vy": 0, "r": 0, "vr": 0}
                     for o in ob if o["typ"] in ("owca", "baran")]
        self.fish = [{"x": o["x"], "o": o["o"] or 70, "got": False} for o in ob if o["typ"] == "oscypek"]
        self.gold = [{"x": o["x"], "o": o["o"] or 70, "got": False} for o in ob if o["typ"] == "zloty"]
        for f in self.fish:                                            # nad przepaścią: wysokość liczona od krawędzi,
            if self.T.in_gap(f["x"]):                                  # a silnik liczy od dna – wyrównujemy
                f["o"] += GLEBOKOSC_PRZEPASCI
        self.logs = [{"x": o["x"], "w": o.get("w", 60)} for o in ob if o["typ"] == "kloda"]
        self.cps = sorted(o["x"] for o in ob if o["typ"] == "checkpoint")
        self.trees = [o["x"] for o in ob if o["typ"] == "drzewo"]
        self.sekrety = [dict(o) for o in ob if o["typ"] == "sekret" and o.get("poziom")]   # 1.0.16: ukryte wejścia
        self.sekret = None
        self.muflon = bool(d.get("meta_muflon"))
        self.pierd_t, self.pierdy = 1.0, []                            # muflon: licznik i chmurki
        if self.muflon and self.snd.ok and "pierd" not in self.snd.s:
            try:
                self.snd.s["pierd"] = self.snd.make(95, 38, .7, "saw", .45)
            except Exception:
                pass
        self.plat = d.get("platformy", [])
        self.wybuch = None
        self.tylko_teren = False
        self.x_obiektow = {p["x"] for p in self.pens} | {f["x"] for f in self.fish}
        self.ceprzy = [{"x": float(o["x"]), "y": 0.0, "st": 0, "nad": False, "vx": 0.0, "vy": 0.0, "r": 0.0}
                       for o in ob if o["typ"] == "cepr"]
        self.kozice = [{"x": o["x"], "ph": yq.hash1(o["x"]) * KOZICA_OKRES, "nad": False}
                       for o in ob if o["typ"] == "kozica"]
        self.salto = {"obrot": 0.0, "ang": 0.0, "kreci": False}
        self.kola = {"p": 0.0, "w": 0.0, "t": 0.0, "baza": 0.0}   # przechył na jednym kole
        self.gleba = None
        self.salta = 0                  # pełne salta w tej jeździe (do osiągnięć)
        self.max_salto = 0              # najwięcej salt w jednym skoku
        self.gleby = 0                  # krzywe lądowania po salcie
        self.max_lot = 0.0              # najdłuższy lot w sekundach
        self.max_v = 0.0                # najwyższa prędkość
        self.max_seria = 0              # najdłuższa seria owiec
        self.max_kola = 0.0             # najdłuższa jazda na jednym kole (s)
        self.trafienia = 0              # ceprzy i kozice trafieni oscypkiem z wyrzutni
        self.super_uzyte = 0            # ile razy użyto super umiejętności
        self.ratunki = 0                # kask, drugi oddech lub siła gór uratowały życie
        self.dalekie_skoki = 0          # dalekie skoki ze skoczni
        self.za_meta = False            # czy yeti przeleciał za schronisko
        sx = self.start_x if self.start_x is not None else d["start"]
        self.cp = sx
        self.min_x = sx                 # najdalej na lewo
        self.nagranie = []              # przejazd do ducha: [x, y, kąt] co 1/30 s
        self.Y = {"x": float(sx), "y": 0.0, "v": 0.0, "vy": 0.0, "air": False, "ang": 0.0, "wh": 0.0, "airT": 0.0}
        self.Y["y"] = self.y_startu(sx)
        self.time = 0.0
        self.combo, self.comboT = 0, 0.0
        self.pops, self.parts = [], []
        self.shake, self.inv, self.jq = 0.0, 0.0, 0.0
        self.zwolnienie = 0.0
        self.camYs = self.Y["y"] - KAMERA_Y
        self.kills, self.last_bonus = 0, 0
        self.reason = ""

    def h(self, x):
        """Ziemia pod yetim: teren albo najwyższa platforma, która nie jest nad nim."""
        g = self.T.h(x)
        if (not self.plat and not getattr(self, "grobowce", ())) or x in self.x_obiektow or self.tylko_teren:   # owce i oscypki stoją na terenie
            return g
        Y = getattr(self, "Y", None)
        if Y is None:
            return g
        ref = min(Y["y"], getattr(self, "y_prev", Y["y"])) - PLATFORMA_TOL
        if getattr(self, "grobowce", ()) and self.w_grobowcu(x):                       # 1.0.16: dach grobowca działa jak platforma
            y = self.dach_grobowca(x)
            if ref <= y < g:
                g = y
        for p in self.plat:
            if p["x0"] - PLATFORMA_ZAPAS <= x <= p["x1"] + PLATFORMA_ZAPAS:
                y = self.plat_y(p, min(p["x1"], max(p["x0"], x)))
                if ref <= y < g:
                    g = y
        return g

    def slope(self, x):
        """Nachylenie pod yetim: na platformie jej własne, inaczej terenu (bez skoków na krawędziach)."""
        if self.plat:
            y = self.h(x)
            for p in self.plat:
                if (p["x0"] - PLATFORMA_ZAPAS <= x <= p["x1"] + PLATFORMA_ZAPAS
                        and abs(self.plat_y(p, min(p["x1"], max(p["x0"], x))) - y) < .5):
                    return (p["y1"] - p["y0"]) / max(1, p["x1"] - p["x0"])
            return (self.h_stok(x + 2) - self.h_stok(x - 2)) / 4
        return super().slope(x)

    def nad_przepascia(self, x):
        return self.T.in_gap(x) and self.h(x) > self.T.surface(x) + 1       # platforma nad przepaścią to nie przepaść

    def h_stok(self, x):
        """1.0.16: nachylenie i krzywizna przy krawędzi przepaści liczone z powierzchni, nie z dna
        (próbka 2 px w przepaści dawała nachylenie ~500: skok 1–5 px przed krawędzią był za słaby,
        a lądowanie na samym brzegu wyrzucało quada w dół)."""
        g = self.h(x)
        if self.T.in_gap(x):
            return min(g, self.T.surface(x))
        return g

    def draw_ground(self, scr):
        self.tylko_teren = True                        # śnieg rysujemy pod terenem, nie pod platformami
        if self.kraina == "egipt":
            kr.draw_ground(self, scr)
        else:
            super().draw_ground(scr)
        self.tylko_teren = False
        self.draw_piaski(scr)

    def is_ice(self, x):
        """Lód z nawierzchni, a w Tatrach także oblodzony dach jaskini (1.0.16)."""
        if super().is_ice(x):
            return True
        return self.kraina != "egipt" and self.na_dachu(x)

    def na_dachu(self, x):
        """Yeti jedzie (albo ląduje) po wierzchu grobowca / jaskini."""
        if not getattr(self, "grobowce", ()) or not self.w_grobowcu(x):
            return False
        Y = getattr(self, "Y", None)
        return Y is not None and abs(Y["y"] - self.dach_grobowca(x)) < 6

    def w_grobowcu(self, x):
        return any(a <= x <= b for a, b in getattr(self, "grobowce", ()))

    def dach_grobowca(self, x):
        """Wierzch kamiennego stropu: tu jeździ się „po górze” grobowca."""
        return self.T.surface(x) - GROBOWIEC_WYS - GROBOWIEC_STROP

    def sufit_grobowca(self, Y):
        """Skok w grobowcu kończy się na suficie: yeti odbija się w dół (1.0.16).
        Nie dotyczy jazdy i lotu nad dachem: tam strop jest podłogą (h)."""
        if not Y["air"] or not self.w_grobowcu(Y["x"]):
            return
        if min(Y["y"], getattr(self, "y_prev", Y["y"])) <= self.dach_grobowca(Y["x"]):
            return                                                    # nad dachem, nie w środku
        granica = self.T.surface(Y["x"]) - GROBOWIEC_WYS + GROBOWIEC_GLOWA
        if Y["y"] < granica:
            Y["y"] = granica
            if Y["vy"] < 0:
                Y["vy"] = -Y["vy"] * .2
                self.shake = max(getattr(self, "shake", 0), 4)
                for _ in range(6):                                        # pył z sufitu
                    self.parts.append({"x": Y["x"] + random.uniform(-40, 40), "y": granica - GROBOWIEC_GLOWA,
                                       "vx": random.uniform(-40, 40), "vy": random.uniform(40, 140), "life": .6,
                                       "c": (196, 160, 110), "r": random.uniform(2, 4)})

    def draw_grobowce(self, scr):
        if self.kraina != "egipt":
            return self.draw_jaskinie(scr)
        return self.draw_grobowce_egipt(scr)

    def draw_jaskinie(self, scr):
        """Tatry (1.0.16): ta sama nawierzchnia co grobowiec, ale jako jaskinia w skale.
        Ciemne wnętrze z soplami pod stropem, skalny strop i lód na wierzchu (po dachu jeździ się jak po lodzie)."""
        W = scr.get_width()
        a, b = self.cam - 60, self.cam + W + 60
        for z0, z1 in getattr(self, "grobowce", ()):
            if z1 < a or z0 > b:
                continue
            s_, e = max(a, z0), min(b, z1)
            xs = [s_ + i * 10 for i in range(int((e - s_) / 10) + 1)] + [e]
            if len(xs) < 2:
                continue
            pod = [self.sp(x, self.T.surface(x) + 4) for x in xs]
            sufit = [self.sp(x, self.T.surface(x) - GROBOWIEC_WYS) for x in xs]
            pygame.draw.polygon(scr, (38, 46, 62), sufit + pod[::-1])             # wnętrze jaskini
            x = z0 + 60
            while x < z1 - 30:                                                  # kamienie i połysk lodu na ścianie
                if a < x < b:
                    r = yq.hash1(x)
                    px, py = self.sp(x, self.T.surface(x) - GROBOWIEC_WYS * (.35 + .4 * r))
                    if r < .5:
                        pygame.draw.ellipse(scr, (52, 62, 80), (px - 22, py - 10, 44, 20))
                    else:
                        pygame.draw.line(scr, (96, 140, 176), (px - 8, py - 8), (px + 8, py + 8), 2)
                x += 130
            strop = [self.sp(x, self.T.surface(x) - GROBOWIEC_WYS - GROBOWIEC_STROP) for x in xs]
            pygame.draw.polygon(scr, (112, 122, 140), strop + sufit[::-1])         # skalny strop
            x = z0 + 40
            while x < z1 - 20:                                                  # sople pod stropem
                if a < x < b:
                    r = yq.hash1(x + 7)
                    px, py = self.sp(x, self.T.surface(x) - GROBOWIEC_WYS)
                    dl = 18 + 34 * r
                    pygame.draw.polygon(scr, (200, 234, 252), [(px - 7, py - 1), (px + 7, py - 1), (px, py + dl)])
                    pygame.draw.line(scr, (255, 255, 255), (px - 3, py + 2), (px - 1, py + dl * .6), 2)
                x += 70 + 40 * yq.hash1(x)
            lod = [self.sp(x, self.T.surface(x) - GROBOWIEC_WYS - GROBOWIEC_STROP + 9) for x in xs]
            pygame.draw.polygon(scr, (190, 230, 250), strop + lod[::-1])             # oblodzony wierzch
            pygame.draw.lines(scr, (255, 255, 255), False, [(px_, py_ + 3) for px_, py_ in strop], 2)
            pygame.draw.lines(scr, (27, 42, 58), False, strop, 3)
            pygame.draw.lines(scr, (27, 42, 58), False, sufit, 3)
            for xk in (z0, z1):                                                 # skalne wejścia
                if a < xk < b:
                    px, py = self.sp(xk, self.T.surface(xk))
                    _, pt = self.sp(xk, self.T.surface(xk) - GROBOWIEC_WYS - GROBOWIEC_STROP)
                    kam = [(px - 26, py), (px - 22, pt + (py - pt) * .55), (px - 30, pt + (py - pt) * .2),
                           (px - 10, pt), (px + 14, pt + 4), (px + 26, pt + (py - pt) * .4), (px + 20, py)]
                    pygame.draw.polygon(scr, (128, 136, 150), kam)
                    pygame.draw.polygon(scr, (27, 42, 58), kam, 3)
                    pygame.draw.polygon(scr, (190, 230, 250), [(px - 10, pt), (px + 14, pt + 4), (px + 8, pt + 12), (px - 8, pt + 9)])

    def draw_grobowce_egipt(self, scr):
        """Wnętrze grobowca: ciemna komora z hieroglifami, kamienny strop i kolumny przy wejściach.
        Rysowane przed terenem, więc ziemia zakrywa dół, a yeti i obiekty są na wierzchu."""
        W = scr.get_width()
        a, b = self.cam - 60, self.cam + W + 60
        for z0, z1 in getattr(self, "grobowce", ()):
            if z1 < a or z0 > b:
                continue
            s_, e = max(a, z0), min(b, z1)
            xs = [s_ + i * 10 for i in range(int((e - s_) / 10) + 1)] + [e]
            pod = [self.sp(x, self.T.surface(x) + 4) for x in xs]
            sufit = [self.sp(x, self.T.surface(x) - GROBOWIEC_WYS) for x in xs]
            if len(xs) < 2:
                continue
            pygame.draw.polygon(scr, (58, 40, 30), sufit + pod[::-1])             # komora
            x = z0 + 70
            while x < z1 - 40:                                                  # hieroglify na ścianie
                if a < x < b:
                    r = yq.hash1(x)
                    px, py = self.sp(x, self.T.surface(x) - GROBOWIEC_WYS * (.45 + .25 * r))
                    kol = (118, 88, 56)
                    k = int(r * 4)
                    if k == 0:                                                  # oko
                        pygame.draw.ellipse(scr, kol, (px - 14, py - 6, 28, 12), 3)
                        pygame.draw.circle(scr, kol, (int(px), int(py)), 4)
                    elif k == 1:                                                # ptak
                        pygame.draw.lines(scr, kol, False, [(px - 12, py + 8), (px, py - 6), (px + 12, py + 8)], 3)
                    elif k == 2:                                                # skarabeusz
                        pygame.draw.ellipse(scr, kol, (px - 8, py - 10, 16, 20), 3)
                        pygame.draw.line(scr, kol, (px - 14, py), (px + 14, py), 3)
                    else:                                                       # ankh
                        pygame.draw.ellipse(scr, kol, (px - 6, py - 16, 12, 12), 3)
                        pygame.draw.line(scr, kol, (px, py - 4), (px, py + 14), 3)
                        pygame.draw.line(scr, kol, (px - 9, py + 1), (px + 9, py + 1), 3)
                x += 160
            strop = [self.sp(x, self.T.surface(x) - GROBOWIEC_WYS - GROBOWIEC_STROP) for x in xs]
            pygame.draw.polygon(scr, (196, 150, 92), strop + sufit[::-1])          # kamienny strop
            pygame.draw.lines(scr, (27, 42, 58), False, strop, 3)
            pygame.draw.lines(scr, (27, 42, 58), False, sufit, 3)
            for xk in (z0, z1):                                                 # kolumny przy wejściach
                if a < xk < b:
                    px, py = self.sp(xk, self.T.surface(xk))
                    _, pt = self.sp(xk, self.T.surface(xk) - GROBOWIEC_WYS - GROBOWIEC_STROP)
                    r_ = pygame.Rect(int(px - 18), int(pt), 36, int(py - pt))
                    pygame.draw.rect(scr, (214, 170, 104), r_)
                    pygame.draw.rect(scr, (27, 42, 58), r_, 3)
                    for k in range(1, 4):
                        yk = pt + (py - pt) * k / 4
                        pygame.draw.line(scr, (176, 132, 78), (r_.x + 4, yk), (r_.right - 4, yk), 2)

    def draw_piaski(self, scr):
        """Ruchome piaski: ciemniejszy, mokry piasek z wirami, które kręcą się w miejscu."""
        W = scr.get_width()
        a, b = self.cam - 20, self.cam + W + 20
        for z0, z1 in getattr(self, "piaski", ()):
            if z1 < a or z0 > b:
                continue
            s_, e = max(a, z0), min(b, z1)
            xs = [s_ + i * 8 for i in range(int((e - s_) / 8) + 1)] + [e]
            up = [self.sp(x, self.h(x) - 1) for x in xs]
            dn = [self.sp(x, self.h(x) + 26) for x in reversed(xs)]
            if len(up) > 1:
                pygame.draw.polygon(scr, (176, 128, 74), up + dn)
                pygame.draw.lines(scr, (120, 80, 42), False, up, 3)
            x = z0 + 40
            while x < z1 - 30:                                         # wiry
                if a < x < b:
                    px, py = self.sp(x, self.h(x) + 12)
                    f = self.clock * 3 + x * .01
                    for r_ in (14, 8):
                        pygame.draw.arc(scr, (132, 90, 50), (px - r_, py - r_ * .45, 2 * r_, r_ * .9), f, f + 4.2, 2)
                x += 90

    def draw_back(self, scr, cam):
        if self.kraina == "egipt":
            return kr.draw_back(self, scr, cam)
        return super().draw_back(scr, cam)

    def odbij(self, x_ob, odl, kolor):
        """Po zderzeniu yeti odbija się od przeszkody do tyłu i lekko w górę: ma rozbieg do skoku."""
        Y = self.Y
        strona = -1 if Y["x"] <= x_ob else 1
        Y["x"] = x_ob + strona * odl
        y = self.h(Y["x"])
        Y.update(y=min(Y["y"], y), v=strona * KLODA_ODBICIE_V, air=True, vy=KLODA_ODBICIE_VY, airT=0.0)
        self.salto.update(kreci=False, obrot=0.0, n=0)
        self.burst(x_ob, self.T.h(x_ob) - 20, 10, kolor, 220)

    def plat_y(self, p, x):
        t = (x - p["x0"]) / max(1, p["x1"] - p["x0"])
        y = p["y0"] + (p["y1"] - p["y0"]) * t
        w = p.get("winda")
        if w:
            y -= w.get("dy", 200) * (.5 - .5 * math.cos(2 * math.pi * self.clock / max(.5, w.get("okres", 4))))
        return y

    def na_platformie(self):
        Y = self.Y
        return not Y["air"] and Y["y"] < self.T.h(Y["x"]) - 20

    def tick(self, dt):
        """Kamera jedzie za yetim w górę i w dół (w grze tylko w górę).

        Patrzy też trochę do przodu, w miejsce, do którego yeti dojedzie za pół sekundy,
        a przy dużej prędkości nigdy nie pozwala mu wyjechać poza pas ekranu."""
        cam0 = self.camYs
        if self.st == "play":
            if self.oswiecenie_t > 0:                                  # super: spowolnienie czasu
                self.oswiecenie_t -= dt
                dt *= OSWIECENIE_TEMPO
            elif self.quad.get("zen") and self.Y["air"] and self.salto.get("kreci"):
                dt *= ZEN_TEMPO
        super().tick(dt)
        if self.muflon:
            self.update_muflon(dt)
        if self.st == "over" and getattr(self, "wybuch", None):
            self.update_wybuch(dt)
        Y, T = self.Y, self.T
        cel = min(KAMERA_PRZOD, max(0.0, Y["v"]) * KAMERA_PRZOD_K)
        self.cam_przod = getattr(self, "cam_przod", 0.0)
        self.cam_przod += (cel - self.cam_przod) * min(1, dt * 1.5)
        yy = min(Y["y"], T.surface(Y["x"])) if T.in_gap(Y["x"]) else Y["y"]   # gdzie jest yeti (nad przepaścią: na platformie/w locie; w dół za nim tylko do krawędzi)
        ahead = Y["x"] + max(-200, min(450, Y["v"] * .5))
        focus = (yy + T.surface(ahead)) / 2 if not Y["air"] else yy + Y["vy"] * .15
        if (self.plat or getattr(self, "grobowce", ())) and (Y["air"] or self.na_platformie()):             # na platformach patrz na yetiego
            focus = yy + (Y["vy"] * .15 if Y["air"] else 0)
        sy = focus - cam0
        if sy < KAMERA_GORA:
            target = focus - KAMERA_GORA
        elif sy > KAMERA_DOL:
            target = focus - KAMERA_DOL
        else:
            target = cam0
        cam = cam0 + (target - cam0) * min(1, dt * 8)
        cam = max(yy - KAMERA_MAX_DOL, min(yy - KAMERA_MAX_GORA, cam))  # twarda granica
        self.camYs = cam

    def in_zaspa(self, x):
        return any(a <= x <= b for a, b in self.zaspy)

    def w_piaskach(self, x):
        return any(a <= x <= b for a, b in getattr(self, "piaski", ()))

    # ---- dodatkowe zasady: zaspy, kłody, przepaści, złote oscypki, punkty kontrolne, czas
    def uratuj_kask(self, x, y):
        """Kask zużywa się przy pierwszym wypadku i ratuje życie."""
        if self.kask <= 0:
            return False
        self.kask -= 1
        self.pop("Kask uratował życie!", x, y, ICE_TXT)
        return True

    def magnes(self, dt):
        """Magnes z garażu przyciąga oscypki do yetiego."""
        m = self.quad.get("magnes", 0)
        if not m or self.st != "play":
            return
        Y = self.Y
        tx, ty = Y["x"] + 10, Y["y"] - 60
        k = min(1.0, dt * 7)
        for f in self.fish:
            if f["got"]:
                continue
            fy = self.h(f["x"]) - f["o"]
            if math.hypot(f["x"] - tx, fy - ty) < m:
                f["x"] += (tx - f["x"]) * k
                f["o"] = self.h(f["x"]) - (fy + (ty - fy) * k)

    def pop(self, t, x, y, c=(255, 255, 255)):
        super().pop(kr.napis(getattr(self, "kraina", "tatry"), t), x, y, c)

    def apteczka_cp(self, c):
        """Dar APTECZKA BACY: na punkcie kontrolnym ułamek serca; pełne serce wraca, gdy ułamki się zbiorą."""
        a = self.quad.get("apteczka", 0)
        if not a or self.lives >= self.max_zycia:
            return
        self.apteczka_postep += a
        if self.apteczka_postep >= 1 - 1e-6:
            self.apteczka_postep -= 1
            self.lives += 1
            self.pop("+1 SERCE!", c, self.T.surface(c) - 190, (255, 107, 94))
            if self.lives >= self.max_zycia:
                self.apteczka_postep = 0.0
        else:
            self.pop("Apteczka +%d%% serca" % round(a * 100), c, self.T.surface(c) - 190, (255, 160, 150))

    def hurt(self, tekst, x):
        tekst = kr.napis(self.kraina, tekst)
        Y = self.Y
        v0 = Y["v"]
        self.strata(x, self.T.surface(x) - 190)
        self.inv, Y["v"], self.shake = 1.6, -160, 14
        if self.quad.get("zderzak") and v0 > 0:                       # dar ZDERZAK: zostaje część rozpędu
            Y["v"] = v0 * self.quad["zderzak"]
        if not self.quad.get("spokoj"):
            self.combo = 0
        self.pop(tekst, x, self.T.surface(x) - 130, (255, 107, 94))
        self.snd.play("ouch")
        if self.lives <= 0:
            self.koniec("Koniec żyć!")

    def fall(self, powod="Spadłeś w przepaść!", krzyk="Ratunku!"):
        Y = self.Y
        self.upadki = getattr(self, "upadki", 0) + 1
        self.combo = 0
        if self.spadochron > 0:                                        # zdolność Dieta: pierwszy upadek bez straty
            self.spadochron -= 1
            self.pop("Spadochron!", self.cp, self.h(self.cp) - 170, ICE_TXT)
        else:
            self.strata(self.cp, self.h(self.cp) - 170)
        self.snd.play("ouch")
        if self.lives <= 0:
            self.koniec(powod)
            return
        Y.update(x=float(self.cp), y=self.y_startu(self.cp), v=SCIAGA_V if self.quad.get("sciaga") else 0.0,
                 vy=0.0, air=False, ang=0.0)
        self.kola.update(p=0.0, w=0.0, t=0.0, baza=0.0)
        self.salto_x_max = min(getattr(self, "salto_x_max", -1e9), self.cp)   # po powrocie do punktu salta znów się liczą
        self.inv, self.camYs = 1.6, Y["y"] - KAMERA_Y
        if self.klimat == "goraco":                                    # po upadku silnik zaczyna od nowa
            self.temp = min(self.temp, GORACO_START_EGIPT if self.kraina == "egipt" else GORACO_START)
            self.zgasl = 0.0
        self.pop(krzyk, self.cp, Y["y"] - 130, (255, 107, 94))

    def na_skoczni(self, x):
        return any(r["x"] - 10 <= x <= r["x"] + r["w"] + 10 for r in self.ramps)

    def koniec(self, powod):
        self.reason = powod
        self.st = "over"
        self.save_best()
        self.start_wybuch(powod)

    WYBUCH_PANEL = 1.6                  # tyle sekund wybuch jest widać, zanim wyskoczy panel końca

    def start_wybuch(self, powod):
        """1.0.16: utrata ostatniego życia na trasie: quad wybucha, a yeti wylatuje w powietrze.
        Nie przy upadku w przepaść, ruchomych piaskach i lawinie (tam yetiego i tak nie widać)."""
        Y = self.Y
        p = powod.lower()
        if self.lives > 0 or "przepa" in p or "piask" in p or "lawina" in p or "zamknięte" in p:
            return
        if self.T.in_gap(Y["x"]) or Y["y"] > self.T.surface(Y["x"]) + 60:
            return
        v = max(-300.0, min(900.0, Y["v"]))
        a = Y["ang"]
        G = self.gleba                                               # w trakcie wywrotki: z miejsca, gdzie leżą
        qx, qy = (G["quad"]["x"], G["quad"]["y"]) if G else (Y["x"], Y["y"] - 20)
        self.gleba = None
        self.wybuch = {"t": 0.0,
                       "quad": {"x": qx, "y": qy, "vx": v * .3, "vy": -520.0, "r": a, "w": random.choice((-5.0, 5.0))},
                       "yeti": {"x": qx + 10, "y": qy - 60, "vx": v * .35 + 160, "vy": -1080.0, "r": a, "w": 11.0}}
        self.shake = 24
        for kol, n, sp in (((255, 236, 140), 30, 520), ((255, 150, 40), 45, 430), ((232, 53, 43), 30, 340)):
            self.burst(qx, qy - 30, n, kol, sp)
        for _ in range(14):                                          # części quada
            self.parts.append({"x": qx + random.uniform(-30, 30), "y": qy - 30, "vx": random.uniform(-500, 500),
                               "vy": -random.uniform(400, 900), "life": random.uniform(.9, 1.6),
                               "c": random.choice([yq.WYGLAD["quad"], yq.WYGLAD["quad_ciemny"], (42, 47, 54)]),
                               "r": random.uniform(4, 8)})
        self.pop("BUM!", qx, qy - 140, (255, 170, 40))
        self.snd.play("bighit")

    def wybuch_trwa(self):
        w = getattr(self, "wybuch", None)
        return bool(w) and w["t"] < self.WYBUCH_PANEL

    def update_wybuch(self, dt):
        w = self.wybuch
        w["t"] += dt
        for k, o in (("quad", w["quad"]), ("yeti", w["yeti"])):
            o["vy"] += yq.G * dt
            o["x"] += o["vx"] * dt
            o["y"] += o["vy"] * dt
            o["r"] += o["w"] * dt
            ziemia = self.T.surface(o["x"]) - (20 if k == "quad" else 50)
            if o["y"] > ziemia and o["vy"] > 0 and not self.T.in_gap(o["x"]):
                o["y"], o["vy"], o["vx"], o["w"] = ziemia, -o["vy"] * .3, o["vx"] * .6, o["w"] * .5
                if abs(o["vy"]) < 60:
                    o["vy"], o["w"] = 0.0, 0.0
        q = w["quad"]
        if random.random() < dt * (40 if w["t"] < 1 else 14):          # dym i płomienie z wraku
            ogien = random.random() < .45
            self.parts.append({"x": q["x"] + random.uniform(-25, 25), "y": q["y"] - 30,
                               "vx": random.uniform(-30, 30), "vy": -random.uniform(250, 420) if ogien else -random.uniform(180, 300),
                               "life": .5 if ogien else 1.1, "c": random.choice([(255, 150, 40), (255, 210, 80)]) if ogien
                               else random.choice([(70, 72, 78), (100, 102, 110)]), "r": random.uniform(5, 10),
                               "dym": not ogien})
        for o in self.parts:                                           # w stanie „koniec” silnik gry stoi, więc tu
            o["life"] -= dt
            if o.get("dym"):                                           # dym unosi się i zwalnia
                o["vy"] *= 1 - min(1, dt * 2.5)
                o["vy"] -= 30 * dt
                o["r"] = min(18, o["r"] + dt * 10)
            else:
                o["vy"] += 600 * dt
            o["x"] += o["vx"] * dt
            o["y"] += o["vy"] * dt
        self.parts = [o for o in self.parts if o["life"] > 0]
        for o in self.pops:
            o["life"] -= dt
            o["y"] -= 50 * dt
        self.pops = [o for o in self.pops if o["life"] > 0]
        self.shake = max(0, getattr(self, "shake", 0) - dt * 30)

    def draw_wybuch(self, scr):
        w = self.wybuch
        try:
            gora, org = yq.yeti_surface(self.Y["wh"], self.clock, 0, "yeti")
            dol, _ = yq.yeti_surface(self.Y["wh"], self.clock, 0, "quad")
        except TypeError:
            dol, org = yq.yeti_surface(self.Y["wh"], self.clock, 0)
            gora = None
        dol = dol.copy()
        c = max(70, int(255 - 300 * min(1.0, w["t"])))                 # quad czernieje od ognia
        dol.fill((c, c, c, 255), special_flags=pygame.BLEND_RGBA_MULT)
        q, y = w["quad"], w["yeti"]
        yq.blit_rot(scr, dol, q["r"], (org[0], org[1] - 20), self.sp(q["x"], q["y"]))
        if w["t"] < .25:                                               # błysk
            px, py = self.sp(q["x"], q["y"] - 30)
            pygame.draw.circle(scr, (255, 240, 170), (int(px), int(py)), int(60 + 400 * w["t"]))
        if gora is not None:
            yq.blit_rot(scr, gora, y["r"], (org[0], org[1] - 70), self.sp(y["x"], y["y"]))

    def update(self, dt):
        """Jazda z temperaturą silnika: przed krokiem ustawia moc / gaśnie, po kroku przywraca profil."""
        if self.st != "play":
            return self.update_jazda(dt)
        if self.lawina:
            self.update_lawina(dt)
            if self.st != "play":
                return
        q, gaz, Y = self.quad, self.gas, self.Y
        moc0 = q["moc"], q["moc_lod"], q["predkosc_max"]
        if getattr(self, "klimat", None):
            self.silnik(dt)
            if self.klimat == "zimno":
                k = ZIMNY_MOC + (1 - ZIMNY_MOC) * min(1.0, self.temp)
                q["moc"], q["moc_lod"] = moc0[0] * k, moc0[1] * k
            if self.zgasl > 0:
                self.gas = False
        if self.nitro_t > 0:                                           # super: nitro
            self.nitro_t -= dt
            q["moc"], q["moc_lod"] = q["moc"] * NITRO_MOC, q["moc_lod"] * NITRO_MOC
            q["predkosc_max"] += NITRO_V
            self.gas = True
            if random.random() < dt * 50:
                self.parts.append({"x": Y["x"] - 55, "y": Y["y"] - 28, "vx": -300 - random.uniform(0, 150),
                                   "vy": -random.uniform(0, 60), "life": .35,
                                   "c": random.choice([(255, 170, 40), (255, 230, 90), (90, 170, 255)]), "r": random.uniform(4, 8)})
        y0 = Y["y"]
        try:
            self.update_jazda(dt)
        finally:
            q["moc"], q["moc_lod"], q["predkosc_max"] = moc0
            self.gas = gaz
        self.sufit_grobowca(Y)                                         # 1.0.16: grobowiec ma sufit
        if self.lewitacja_t > 0:                                       # super: zawis w powietrzu
            self.lewitacja_t -= dt
            if Y["air"]:
                Y["y"], Y["vy"] = min(Y["y"], y0), 0.0
                if random.random() < dt * 20:
                    self.parts.append({"x": Y["x"] + random.uniform(-30, 30), "y": Y["y"] + 5, "vx": 0, "vy": 80,
                                       "life": .5, "c": (200, 160, 255), "r": random.uniform(3, 5)})
        if self.tarcza_t > 0:
            self.tarcza_t -= dt
        if self.super == "sila_gor" and self.sila < 1:
            self.sila = min(1.0, self.sila + dt / SILA_GOR_S)
            if self.sila >= 1:
                self.pop("SIŁA GÓR GOTOWA!", Y["x"], Y["y"] - 170, YEL)
        if self.pociski:
            self.update_pociski(dt)
        if self.zwolniony():                                           # echo yetiego w zwolnionym czasie
            self.echo_t = getattr(self, "echo_t", 0) - dt
            if self.echo_t <= 0:
                self.echo_t = .04
                self.echo = (getattr(self, "echo", []) + [(Y["x"], Y["y"], Y["ang"], Y["wh"], Y["v"])])[-5:]
        elif getattr(self, "echo", None):
            self.echo = self.echo[1:]
        if getattr(self, "fale", None):
            for f in self.fale:
                f[2] += dt * 1.6
            self.fale = [f for f in self.fale if f[2] < .5]

    # ---- super umiejętności
    def ladowanie_punkty(self):
        Y = self.Y
        if self.lot_skocznia:
            daleko = Y["airT"] > SKOCZNIA_DALEKO_S
            self.dalekie_skoki += daleko
            self.trik(SKOCZNIA_DALEKO_PKT if daleko else SKOCZNIA_PKT, "Daleki skok!" if daleko else "Skocznia!",
                      Y["x"], Y["y"] - 130)
            self.lot_skocznia = False
        if Y["airT"] > .6 and not self.salto.get("kreci"):
            kat = (Y["ang"] - math.atan(self.slope(Y["x"])) + math.pi) % (2 * math.pi) - math.pi
            if abs(kat) < CZYSTE_LADOWANIE_KAT:
                self.score += CZYSTE_LADOWANIE_PKT
                self.pop("Czyste lądowanie +%d" % CZYSTE_LADOWANIE_PKT, Y["x"], Y["y"] - 100, (255, 255, 255))

    def uzyj_super(self):
        """Klawisz SUPER. Zwraca True, gdy coś się stało."""
        Y, s = self.Y, self.super
        if self.st != "play" or s in (None, "sila_gor") or self.super_razy <= 0:
            return False
        if s == "lewitacja" and not Y["air"]:
            return False
        if s == "nitro" and self.nitro_t > 0:                          # 1.0.16: drugie wciśnięcie w trakcie nie zjada ładunku
            return False
        if s == "nitro" and getattr(self, "zgasl", 0) > 0:             # 1.0.16: zgaszonego silnika nitro nie rozpędza
            self.pop("Silnik zgasł: nitro poczeka", Y["x"], Y["y"] - 160, ORANGE)
            return False
        self.super_razy -= 1
        self.super_uzyte += 1
        if s == "wyrzutnia":
            self.pociski.append({"x": Y["x"] + 40, "y": Y["y"] - 70, "vx": max(0.0, Y["v"]) + WYRZUTNIA_V,
                                 "vy": -260.0, "t": 1.4})
            self.pop("Oscypek leci!", Y["x"], Y["y"] - 160, ORANGE)
        elif s == "tarcza":
            self.inv = self.tarcza_t = TARCZA_S
            self.pop("SKÓRA MAMUTA!", Y["x"], Y["y"] - 160, ICE_TXT)
        elif s == "nitro":
            self.nitro_t = NITRO_S
            self.pop("NITRO!", Y["x"], Y["y"] - 160, ORANGE)
        elif s == "lewitacja":
            self.lewitacja_t = LEWITACJA_S
            self.pop("LEWITACJA!", Y["x"], Y["y"] - 160, (200, 160, 255))
        elif s == "oswiecenie":
            self.oswiecenie_t = OSWIECENIE_S
            self.pop("OŚWIECENIE!", Y["x"], Y["y"] - 160, YEL)
        self.snd.play("jump")
        return True

    def update_pociski(self, dt):
        for o in self.pociski:
            o["t"] -= dt
            o["vy"] += 600 * dt
            o["x"] += o["vx"] * dt
            o["y"] += o["vy"] * dt
            if o["y"] > self.T.surface(o["x"]):
                o["t"] = 0
            for c in self.ceprzy:
                if c["st"] in (0, 1) and abs(c["x"] - o["x"]) < 45 and abs(self.T.surface(c["x"]) - 40 - o["y"]) < 70:
                    c.update(st=2, vx=420, vy=-620, r=0.0)
                    self.trik(CEPR_PKT, "Trafiony cepr!", c["x"], o["y"] - 60)
                    self.trafienia += 1
                    o["t"] = 0
            for k in list(self.kozice):
                ky = self.T.surface(k["x"]) - self.kozica_h(k) - 30
                if abs(k["x"] - o["x"]) < 40 and abs(ky - o["y"]) < 60:
                    self.kozice.remove(k)
                    self.burst(k["x"], ky, 14, (190, 150, 110), 260)
                    self.trik(KOZICA_PKT, "Trafiona kozica!", k["x"], ky - 60)
                    self.trafienia += 1
                    o["t"] = 0
            for pp in self.pens:
                if pp["st"] == 0 and abs(pp["x"] - o["x"]) < 40 and abs(self.h(pp["x"]) - 30 - o["y"]) < 60:
                    self.knock(pp)
                    o["t"] = 0
            if o["t"] <= 0:
                self.burst(o["x"], o["y"], 8, ORANGE, 160)
        self.pociski = [o for o in self.pociski if o["t"] > 0]

    def trik(self, pts, tekst, x, y, kolor=None):
        """Trik w serii: każdy kolejny w oknie serii mnoży punkty (do x5)."""
        self.combo += 1
        self.seria_owiec = 0                                           # trik przerywa serię samych owiec
        self.comboT = self.seria_okno
        mn = min(self.combo, yq.SERIA_MAX)
        self.score += pts * mn
        self.pop("%s +%d%s" % (tekst, pts * mn, "  x%d" % mn if mn > 1 else ""), x, y, kolor or ICE_TXT)
        return pts * mn

    def strata(self, x, y):
        """Utrata życia: najpierw osłony (siła gór, kask), na końcu drugi oddech."""
        if self.super == "sila_gor" and self.sila >= 1:
            self.sila = 0.0
            self.pop("SIŁA GÓR!", x, y, YEL)
            self.fale = getattr(self, "fale", []) + [[self.Y["x"], self.Y["y"] - 40, 0.0]]
            self.burst(self.Y["x"], self.Y["y"] - 40, 30, YEL, 420)
            self.shake = max(self.shake, 10)
            self.ratunki += 1
            return
        if self.uratuj_kask(x, y):
            self.ratunki += 1
            return
        self.lives -= 1
        if self.lives <= 0 and self.drugi_oddech > 0:
            self.drugi_oddech -= 1
            self.lives = 1
            self.ratunki += 1
            self.pop("DRUGI ODDECH!", x, y - 40, YEL)

    def silnik(self, dt):
        Y, q = self.Y, self.quad
        gaz = self.gas and self.zgasl <= 0
        if self.klimat == "zimno":
            mroz = self.w_srodku_grobowca(Y["x"])                      # 1.0.16: w lodowej jaskini silnik szybciej stygnie
            self.chlodzi = "MRÓZ" if mroz else None
            if gaz and not Y["air"]:
                self.temp = min(1.0, self.temp + dt * q.get("podgrzewacz", 1.0) / ROZGRZEWKA_S * (JASKINIA_ROZGRZEWKA if mroz else 1))
            elif not gaz:
                self.temp = max(0.0, self.temp - dt * STYGNIECIE_ZIMNO * (JASKINIA_STYGNIECIE if mroz else 1))
            return
        if self.zgasl > 0:                                             # zgaszony: dymi, stygnie i hamuje
            self.zgasl -= dt
            if not Y["air"]:
                Y["v"] -= Y["v"] * min(1, ZGASL_HAMOWANIE * dt)
            if random.random() < dt * 25:
                self.parts.append({"x": Y["x"] + random.uniform(-10, 20), "y": Y["y"] - 40, "vx": random.uniform(-30, 30),
                                   "vy": -random.uniform(60, 140), "life": .9, "c": (90, 90, 96), "r": random.uniform(5, 9)})
            return
        dlugi_lot = Y["air"] and Y.get("airT", 0) > .5                  # podskoki na garbach nie chłodzą
        if gaz and not dlugi_lot:
            obciazenie = 1.0 if Y["air"] else max(.25, min(1.6, 1 - 2.5 * self.slope(Y["x"])))   # z górki lżej, pod górę ciężej
            self.temp += dt * obciazenie * (GRZANIE_EGIPT if self.kraina == "egipt" else GRZANIE) / q.get("chlodnica", 1.0)
        else:
            self.temp -= dt * (CHLODZENIE if not gaz else 0) + dt * (CHLODZENIE_LOT if dlugi_lot else 0)
        if not Y["air"] and self.is_ice(Y["x"]):
            self.temp -= dt * CHLODZENIE_LOD
        self.chlodzi = None
        if not Y["air"] and self.w_oazie(Y["x"]):
            self.temp -= dt * CHLODZENIE_OAZA
            self.chlodzi = "OAZA"
        elif self.w_cieniu(Y["x"]):
            self.temp -= dt * CHLODZENIE_CIEN
            self.chlodzi = "CIEŃ"
        self.temp = max(0.0, self.temp)
        if self.temp >= 1.0:
            self.temp, self.zgasl = PO_ZGASNIECIU, ZGASL_S
            self.przegrzania = getattr(self, "przegrzania", 0) + 1                   # do zleceń bacy
            self.shake = max(self.shake, 14)
            if not Y["air"]:
                Y["v"] *= ZGASNIECIE_V                                 # szarpnięcie: silnik staje
                self.kola.update(p=min(self.kola["p"], 0.0) + .18, w=0.0)   # quad kiwa się na przód
            self.burst(Y["x"], Y["y"] - 30, 30, (80, 80, 86), 260)
            self.burst(Y["x"] + 20, Y["y"] - 40, 12, (255, 150, 40), 220)
            self.pop("PRZEGRZANIE!", Y["x"], Y["y"] - 150, RED)
            try:
                self.snd.play("bighit")
            except Exception:
                pass

    # ---- tryb bez końca: lawina
    def update_lawina(self, dt):
        L, Y = self.lawina, self.Y
        L["v"] = min(L["vmax"], L["v0"] + L["przysp"] * self.time)
        L["x"] += L["v"] * dt
        self.dystans = max(self.dystans, int((Y["x"] - self.dane["start"]) / 10))
        if random.random() < dt * 30:                                  # śnieżny pył przed czołem lawiny
            gy = self.T.surface(L["x"])
            self.parts.append({"x": L["x"] + random.uniform(0, 60), "y": gy - random.uniform(0, 400),
                               "vx": L["v"] * random.uniform(.6, 1.1), "vy": random.uniform(-60, 60), "life": .8,
                               "c": (240, 248, 255), "r": random.uniform(4, 10)})
        if L["x"] >= Y["x"] - 30:
            self.shake = 18
            self.burst(Y["x"], Y["y"] - 40, 40, (255, 255, 255), 420)
            self.koniec("Lawina cię dogoniła!")

    def lawina_odl(self):
        """Ile metrów lawina ma do yetiego."""
        return max(0, int((self.Y["x"] - self.lawina["x"]) / 10))

    def draw_lawina(self, scr):
        L = self.lawina
        fx, _ = self.sp(L["x"], 0)
        if fx < -150:
            return
        gy = self.T.surface(L["x"])
        _, py = self.sp(L["x"], gy)
        front = []
        for j in range(15):                                            # czoło lawiny: falujące kłęby
            yy = py + 60 - j * 50
            front.append((fx + 50 * math.sin(self.clock * 5 + j * 1.3) - j * 6, yy))
        poly(scr, (236, 244, 252), [(-40, py + 400)] + front + [(-40, front[-1][1])], w=4)
        for j in range(15):
            x, y = front[j]
            r = 34 + 12 * math.sin(self.clock * 7 + j * 2.1)
            pygame.draw.circle(scr, (250, 253, 255), (int(x), int(y)), int(r))
            pygame.draw.circle(scr, (170, 200, 230), (int(x), int(y)), int(r), 3)
        for j in range(6):                                             # kamienie i drzewa porwane przez lawinę
            x = fx - 80 - j * 90
            y = py - 120 - (j * 97 + self.clock * 300) % 380
            yq.blit_rot(scr, self.fish_img, self.clock * (3 + j), (25, 12), (x, y)) if j % 3 == 0 else \
                pygame.draw.circle(scr, (120, 125, 135), (int(x), int(y)), 9 + j)

    def hud_lawina(self, scr):
        odl = self.lawina_odl()
        txt(scr, "%d m" % self.dystans, W / 2, 30, 30, (255, 255, 255))
        rek = getattr(self, "rekord_dystans", 0)
        if rek:
            txt(scr, ("NOWY REKORD!" if self.dystans > rek else "REKORD %d m" % rek), W - 16, 52, 15,
                YEL if self.dystans > rek else (200, 225, 255), "r")
        kol = RED if odl < 40 and int(self.clock * 6) % 2 else ORANGE if odl < 100 else (200, 225, 255)
        txt(scr, "LAWINA: %d m" % odl, W - 16, 76, 18, kol, "r")
        if odl < 150 and self.st == "play":                            # śnieżna poświata z lewej: lawina blisko
            sila = 1 - odl / 150
            pas = pygame.Surface((160, H), pygame.SRCALPHA)
            for x in range(0, 160, 8):
                pygame.draw.rect(pas, (240, 248, 255, int(200 * sila * (1 - x / 160))), (x, 0, 8, H))
            scr.blit(pas, (0, 0))
        if odl < 40 and self.st == "play" and int(self.clock * 4) % 2:
            txt(scr, "LAWINA TUŻ ZA TOBĄ!", W / 2, 136, 26, RED)

    def w_cieniu(self, x):
        return self.kraina == "egipt" and (any(abs(t - x) < CIEN_ZASIEG for t in self.trees)
                                           or self.w_srodku_grobowca(x))         # 1.0.16: w grobowcu chłodno (na dachu nie)

    def y_startu(self, x):
        """Start i punkt kontrolny w jaskini/grobowcu: na podłodze w środku, a nie na dachu (1.0.16)."""
        if getattr(self, "grobowce", ()) and self.w_grobowcu(x):
            return self.T.h(x)
        return self.h(x)

    def w_srodku_grobowca(self, x):
        if not self.w_grobowcu(x):
            return False
        Y = getattr(self, "Y", None)
        return Y is None or Y["y"] > self.dach_grobowca(x) + 2

    def w_oazie(self, x):
        return any(a <= x <= b for a, b in self.oazy)

    BRUD_KOLORY = {"snieg": (246, 250, 255), "bloto": (112, 78, 46), "piasek": (226, 194, 128)}

    def update_brud(self, dt):
        """1.0.16: po zaspie koła oblepia śnieg, po ruchomych piaskach błoto. Schodzi powoli, w wodzie szybko."""
        Y = self.Y
        b = self.__dict__.setdefault("brud", {"typ": "snieg", "ile": 0.0})
        x = Y["x"]
        typ = None
        if not Y["air"] and abs(Y["v"]) > 40:
            if self.in_zaspa(x):
                typ = "piasek" if self.kraina == "egipt" else "snieg"     # w Egipcie zaspa to wydma
            elif any(a <= x <= c for a, c in getattr(self, "piaski", ())):
                typ = "bloto"
        if typ:
            if typ != b["typ"] and b["ile"] > .1:              # inny brud: najpierw stary schodzi
                b["ile"] -= dt * 1.5
            else:
                b["typ"], b["ile"] = typ, min(1.0, b["ile"] + dt * .9)
        elif not Y["air"] and self.w_oazie(x):
            b["ile"] = max(0.0, b["ile"] - dt * 1.2)           # woda zmywa
        else:
            b["ile"] = max(0.0, b["ile"] - dt * (.1 + .0004 * abs(Y["v"])))
        if b["ile"] > .2 and not Y["air"] and abs(Y["v"]) > 250 and random.random() < dt * 12 * b["ile"]:
            a = Y["ang"]                                       # grudy odpadają z kół
            wx = random.choice((-30, 32))
            self.parts.append({"x": x + wx * math.cos(a), "y": Y["y"] - 16 + wx * math.sin(a),
                               "vx": -Y["v"] * .25 + random.uniform(-60, 60), "vy": -random.uniform(150, 380),
                               "life": .7, "c": self.BRUD_KOLORY[b["typ"]], "r": random.uniform(3, 6)})

    def update_jazda(self, dt):
        if self.gleba:
            self.gleba_update(dt)
            return
        Y = self.Y
        on_ground = not Y["air"]
        x0 = Y["x"]
        lot = Y["air"]
        self.y_prev = Y["y"]
        skok = on_ground and self.jq > 0
        self.magnes(dt)
        vy_przed = Y["vy"] + yq.G * dt                                   # prędkość pionowa w chwili dotknięcia
        super().update(dt)
        self.update_brud(dt)
        if on_ground and Y["air"]:                                     # wybicie: ze skoczni?
            self.lot_skocznia = self.na_skoczni(x0)
        if lot and not Y["air"]:
            self.ladowanie_t = self.clock                              # do serii skoków pod górę
        if lot and not Y["air"] and self.st == "play":                 # punkty za lądowanie
            self.ladowanie_punkty()
        if lot and not Y["air"] and LADOWANIE_RZUT and not self.na_skoczni(Y["x"]):   # na skoczni bez rzutu (krawędź psuła nachylenie)                    # lądowanie: rzut prędkości na stok
            st = self.slope(Y["x"])
            v_stok = (Y["v"] + vy_przed * st) / math.sqrt(1 + st * st)
            if v_stok < Y["v"]:
                v_stok = Y["v"] + (v_stok - Y["v"]) * self.quad.get("ladowanie_strata", LADOWANIE_STRATA)
                Y["v"] = max(0.0, v_stok) if Y["v"] >= 0 else v_stok   # pod górę: uderzenie zjada prędkość
            else:
                zysk = min(LADOWANIE_ZYSK_MAX, (v_stok - Y["v"]) * LADOWANIE_ZYSK)   # z górki: mały, ograniczony zysk
                if Y["v"] < self.quad["predkosc_max"]:                    # nie rozpędza ponad limit silnika
                    Y["v"] = min(self.quad["predkosc_max"], Y["v"] + zysk)
        if skok and Y["air"] and ODRYW_RZUT and not self.na_skoczni(x0):   # skok ze stoku (nie ze skoczni, 1.0.15)
            s0 = self.slope(x0)                                        # rozkładamy na poziomą i pionową (bez dodawania energii)
            ca0 = 1 / math.sqrt(1 + s0 * s0)
            Y["vy"] -= Y["v"] * s0 * (1 - ca0)
            Y["v"] *= ca0
        if on_ground and Y["v"] <= 0 and not skok:                     # tyłem w skocznię: pionowa ściana, nie katapulta
            for r in self.ramps:
                kon = r["x"] + r["w"]
                if Y["x"] < kon <= x0 + 1:
                    Y.update(x=kon + 2.0, y=self.h(kon + 2), v=0.0, vy=0.0, air=False)
                    self.shake = max(self.shake, 4)
                    break
        if on_ground and Y["air"] and self.na_skoczni(x0) and Y["y"] > self.T.surface(x0):
            Y["y"] = self.T.surface(x0)                                # wybicie (też skokiem) z krawędzi skoczni, nie spod niej
        if on_ground and Y["air"] and not skok and Y["v"] > 0 and self.na_skoczni(x0):
            # wybicie ze skoczni: zawsze w górę, nawet przy małej prędkości (skocznia o wysokości h
            # wyrzuca co najmniej na ok. SKOCZNIA_UNIES * h nad swój szczyt)
            r = next(r for r in self.ramps if r["x"] - 10 <= x0 <= r["x"] + r["w"] + 10)
            if r["x"] <= Y["x"] < r["x"] + r["w"] - 2:
                # 1.0.15: wygięcie skoczni potrafiło oderwać quada kilka px przed krawędzią; opadał z powrotem
                # na skocznię i spacja wciśnięta w tej chwili dawała słabszy skok. Na skoczni koła trzymają się
                # najazdu aż do samej krawędzi.
                Y.update(air=False, vy=0.0, y=self.T.surface(Y["x"]))
                Y.pop("airT", None)
                r = None
        if on_ground and Y["air"] and not skok and Y["v"] > 0 and self.na_skoczni(x0):
            r = next(r for r in self.ramps if r["x"] - 10 <= x0 <= r["x"] + r["w"] + 10)
            Y["vy"] = min(Y["vy"], -math.sqrt(2 * yq.G * r["h"] * SKOCZNIA_UNIES))
            if x0 >= r["x"] + r["w"] * .9:                             # z samej krawędzi: zawsze pod kątem skoczni
                Y["vy"] = min(Y["vy"], -Y["v"] * 2 * r["h"] / r["w"] * min(1.0, (x0 - r["x"]) / r["w"]))
            Y["y"] = min(Y["y"], self.T.surface(x0))                      # startuje z krawędzi, nie spod niej
        if on_ground and Y["air"] and not skok and Y["vy"] < GARB_VY_MAX and not self.na_skoczni(x0):
            # wybicie z garbu bez skoku: silnik daje vy = v·nachylenie, co na stromym podjeździe
            # wystrzeliwało yetiego w niebo. Rozkładamy prędkość wzdłuż stoku jak przy skoku.
            if GARB_RZUT:
                s0 = self.slope(x0)
                ca0 = 1 / math.sqrt(1 + s0 * s0)
                Y["vy"] *= ca0
                Y["v"] *= ca0
            Y["vy"] = max(GARB_VY_MAX, Y["vy"])
        if skok and Y["air"] and self.jq == 0:
            stok = Y["vy"] + self.quad["skok"]                                       # silnik dodaje do skoku v·nachylenie
            if stok < 0:                                               # pod górę / na skoczni: tylko połowa, z limitem
                Y["vy"] = max(SKOK_VY_MAX, -self.quad["skok"] + stok * SKOK_STOK)
            pod_gore = self.slope(x0) <= -SKOK_MIN_V_STOK
            seria = (pod_gore and self.slope(x0) > -SKOK_SERIA_STOK_MAX   # strome progi: skoki dalej pomagają
                     and self.clock - getattr(self, "ladowanie_t", -9.0) < SKOK_SERIA_OKNO)
            if (self.gas or not SKOK_PIONOWY) and not self.brk and Y["v"] > -60:
                # skok w dal tylko z gazem; pod górę słabszy. 1.0.15: pod górę kolejny skok zaraz po lądowaniu
                # dostaje mało rozpędu (spamowana spacja wciągała quada na stok kilka razy szybciej niż silnik;
                # teraz da się tak tylko powoli wdrapać, gdy koła buksują)
                Y["v"] = max(Y["v"], SKOK_SERIA_V if seria else SKOK_MIN_V_POD_GORE if pod_gore else SKOK_MIN_V)
            if self.na_skoczni(x0) and Y["v"] > 0:                      # skok na skoczni: nigdy słabiej niż sama skocznia
                r = next(r for r in self.ramps if r["x"] - 10 <= x0 <= r["x"] + r["w"] + 10)
                vy_skoczni = min(-Y["v"] * 2 * r["h"] / r["w"], -math.sqrt(2 * yq.G * r["h"] * SKOCZNIA_UNIES))
                Y["vy"] = min(Y["vy"], vy_skoczni - SKOK_NA_SKOCZNI_VY)
        if not Y["air"]:
            self.skok_spozniony = False
            self.skoki_w_locie = int(self.quad.get("podwojny_skok", 0))
        elif (self.jq > 0 and not skok and self.skoki_w_locie > 0 and self.st == "play" and Y.get("airT", 0) > .12
              and Y["y"] < self.h(Y["x"]) - 60):
            # dar PODWÓJNY SKOK (1.0.16): skok w powietrzu, trochę słabszy niż z ziemi
            self.skoki_w_locie -= 1
            Y["vy"] = min(Y["vy"], -self.quad["skok"] * .85)
            self.jq = 0.0
            self.burst(Y["x"], Y["y"] - 10, 14, (200, 230, 255), 220)
            self.snd.play("jump")
        elif (self.jq > 0 and not skok and getattr(self, "lot_skocznia", False) and Y.get("airT", 0) < SKOK_SPOZNIONY_S
              and not getattr(self, "skok_spozniony", False) and Y["vy"] < 0 and self.ramps):
            # 1.0.15: spacja wciśnięta w klatce, w której quad zjechał z krawędzi skoczni, przepadała
            # (za późno o 1 klatkę). Chwilę po wybiciu ze skoczni skok jeszcze się liczy, jak na skoczni.
            r = min(self.ramps, key=lambda r: abs(r["x"] + r["w"] - x0))
            vy_skoczni = min(-max(0.0, Y["v"]) * 2 * r["h"] / r["w"], -math.sqrt(2 * yq.G * r["h"] * SKOCZNIA_UNIES))
            Y["vy"] = min(Y["vy"], vy_skoczni - SKOK_NA_SKOCZNI_VY)
            self.jq, self.skok_spozniony = 0.0, True
            self.snd.play("jump")
        if getattr(self, "buksuje", False) and not Y["air"] and self.st == "play":   # koła buksują: śnieg spod tylnego koła
            Y["wh"] += 12 * dt
            if random.random() < dt * 30:
                c = (216, 246, 255) if self.is_ice(Y["x"]) else (255, 255, 255)
                self.parts.append({"x": Y["x"] - 34, "y": Y["y"] - 4, "vx": -random.uniform(120, 260), "vy": -random.uniform(60, 200),
                                   "life": .45, "c": c, "r": random.uniform(2, 5)})
        slad = yq.WYGLAD.get("slad")
        if slad and not Y["air"] and Y["v"] > 150 and self.st == "play" and random.random() < dt * 60:   # ślad z garażu
            if slad == "tecza":
                c = pygame.Color(0)
                c.hsva = ((self.clock * 300) % 360, 65, 100, 100)
                slad = (c.r, c.g, c.b)
            self.parts.append({"x": Y["x"] - 30, "y": Y["y"] - 8, "vx": -Y["v"] * .12 + random.uniform(-20, 20),
                               "vy": -random.uniform(20, 90), "life": .7, "c": slad, "r": random.uniform(4, 6)})
        if (self.plat or getattr(self, "grobowce", ())) and on_ground and Y["y"] - self.y_prev > 40:      # zjazd z końca platformy: spada, nie teleportuje
            Y.update(y=self.y_prev, air=True, vy=min(Y["vy"], 0.0) if Y["air"] else 0.0, airT=0.0)
        sc = self.sciana_x()                                           # zapora za schroniskiem
        if Y["x"] > sc:
            Y["x"] = sc
            if Y["v"] > 0:
                if Y["v"] > 200:
                    self.shake = max(self.shake, min(12, Y["v"] / 80))
                    self.burst(sc, Y["y"] - 30, 12, (255, 255, 255), 220)
                    self.snd.play("land")
                    self.pop("Szlak zamknięty!", sc - 60, Y["y"] - 240, ORANGE)
                Y["v"] = -Y["v"] * SCIANA_ODBICIE
        if Y["air"]:                                                   # statystyki do osiągnięć
            self.max_lot = max(self.max_lot, Y.get("airT", 0))
        self.max_v = max(self.max_v, Y["v"])
        self.max_seria = max(self.max_seria, getattr(self, "seria_owiec", 0) if self.combo > 0 else 0)   # 1.0.16: tylko owce
        self.min_x = min(self.min_x, Y["x"])
        if Y["x"] - self.meta > META_ZASIEG:
            self.za_meta = True
        while len(self.nagranie) <= self.time * DUCH_FPS:              # nagrywanie przejazdu
            self.nagranie.append([round(Y["x"] - self.dx), round(Y["y"]), round(Y["ang"], 2)])
        if self.st == "play":
            self.update_salto(dt, lot)
        if KOLA and self.st == "play":
            self.update_kola(dt, lot)
        if lot and not Y["air"] and self.st == "play":                # lądowanie: kurz i wstrząs zależne od lotu
            t = Y.get("airT", 0)
            if t > .3:
                self.burst(Y["x"] - 20, Y["y"], int(8 + 18 * min(1, t)), (255, 255, 255), 160 + 160 * min(1, t))
                self.burst(Y["x"] + 30, Y["y"], int(4 + 8 * min(1, t)), (216, 238, 255), 120 + 120 * min(1, t))
                self.shake = max(self.shake, min(9, 3 + 5 * t))
        if self.st == "play" and on_ground and not self.in_zaspa(x0):
            # Rozpęd: silnik gry hamuje quada mocnym oporem (0.6 na śniegu, 0.12 na lodzie).
            # Oddajemy część tego oporu, więc po zjeździe yeti długo trzyma prędkość.
            k_gry = .12 if self.is_ice(x0) else .6
            k_nowy = self.quad["opor_lod"] if self.is_ice(x0) else self.quad["opor_snieg"]
            Y["v"] = max(-(yq.COFANIE_MAX if self.brk else 220), min(yq.MAXV, Y["v"] + Y["v"] * (k_gry - k_nowy) * dt))
            if self.gas and Y["v"] > self.quad["predkosc_max"]:                        # silnik ma swój limit
                Y["v"] -= max(260 if self.is_ice(x0) else 420, getattr(self, "naped", 0) + 120) * dt
        if self.st == "over" and not self.reason:
            self.reason = kr.napis(self.kraina, "Baran za ciężki! Rozpędź się do 60 km/h.")
        if self.st != "play":
            return
        if not Y["air"] and Y["v"] < 0 and self.inv > 0 and not self.brk:   # po odbiciu szybko staje
            Y["v"] -= Y["v"] * min(1, 4 * dt)
        if not Y["air"] and self.in_zaspa(Y["x"]):                      # zaspa hamuje
            Y["v"] -= Y["v"] * min(1, 2.4 * self.quad.get("zaspa_mnoznik", 1.0) * dt)
            if abs(Y["v"]) > 120 and random.random() < dt * 40:
                self.burst(Y["x"] - 30, Y["y"] - 6, 2, (255, 255, 255), 160)
        if not Y["air"] and self.w_piaskach(Y["x"]):                    # ruchome piaski: trzymają, gdy jedziesz wolno
            k = PIASKI_HAMOWANIE_WOLNO if abs(Y["v"]) < PIASKI_V else PIASKI_HAMOWANIE
            Y["v"] -= Y["v"] * min(1, k * dt)
            if abs(Y["v"]) < PIASKI_STOJ_V:
                if self.zapadanie == 0:
                    self.pop("Zapadasz się!", Y["x"], Y["y"] - 150, (255, 180, 90))
                self.zapadanie += dt
                if random.random() < dt * 30:
                    self.burst(Y["x"] + random.uniform(-40, 40), Y["y"] - 4, 2, (196, 150, 90), 120)
                if self.zapadanie >= PIASKI_CZAS:
                    self.zapadanie = 0.0
                    for a_, b_ in self.piaski:                         # punkt kontrolny w piaskach: wraca przed nie
                        if a_ <= self.cp <= b_:
                            self.cp = a_ - 200
                    self.fall("Wciągnęły cię ruchome piaski!", "Ruchome piaski!")   # 1.0.16: własna przyczyna, nie przepaść
                    if self.st != "play":
                        return
            else:
                self.zapadanie = max(0.0, self.zapadanie - 2 * dt)
            if abs(Y["v"]) > 150 and random.random() < dt * 30:
                self.burst(Y["x"] - 30, Y["y"] - 6, 2, (196, 150, 90), 160)
        elif self.zapadanie > 0:
            self.zapadanie = max(0.0, self.zapadanie - 3 * dt)
        if not Y["air"] and self.w_oazie(Y["x"]):                       # woda w oazie hamuje i chlapie
            Y["v"] -= Y["v"] * min(1, self.oaza_hamowanie * dt)
            if abs(Y["v"]) > 100 and random.random() < dt * 40:
                self.burst(Y["x"] - 30, Y["y"] - 6, 2, (170, 225, 255), 200)
        for k in self.logs:                                            # kłody
            zasieg = k["w"] / 2 + 30
            if self.inv <= 0 and abs(k["x"] - Y["x"]) < zasieg and Y["y"] > self.T.h(k["x"]) - 26:
                if abs(k["x"] - x0) < zasieg:                          # spadł na kłodę z góry: przeskakuje ją
                    Y.update(air=True, vy=min(Y["vy"], KLODA_PODSKOK_VY), y=min(Y["y"], self.T.h(k["x"]) - 27), airT=0.0)
                    self.burst(k["x"], self.T.h(k["x"]) - 20, 6, (214, 170, 116), 160)
                    continue
                self.hurt("Kłoda!", k["x"])                            # wjechał z boku
                if self.st != "play":
                    return
                self.odbij(k["x"], k["w"] / 2 + 34, (214, 170, 116))
        if self.T.in_gap(Y["x"]) and Y["y"] > self.T.surface(Y["x"]) + 250:   # przepaść
            self.fall()
            if self.st != "play":
                return
        if self.dno is not None and Y["y"] > self.dno:                 # zjechał / spadł pod chmury
            self.szczyt_lotu = None
            self.fall()
            if self.st != "play":
                return
        for f in self.gold:                                            # złote oscypki
            if not f["got"]:
                fy = self.T.surface(f["x"]) - f["o"]
                if abs(f["x"] - Y["x"] - 10) < 40 and abs(fy - (Y["y"] - 60)) < 50:
                    f["got"] = True
                    self.score += ZLOTY_PKT
                    self.pop("ZŁOTY OSCYPEK!", f["x"], fy - 30, YEL)
                    self.snd.play("win")
        for s_ in self.sekrety:                                        # 1.0.16: ukryte wejście do tajnego poziomu
            sy = self.T.surface(s_["x"]) - s_.get("o", 0)
            if abs(s_["x"] - Y["x"]) < SEKRET_ZASIEG_X and abs(sy - Y["y"]) < SEKRET_ZASIEG_Y:
                self.sekret, self.st = s_, "sekret"
                self.snd.play("win")
                return
        self.update_ceprzy(dt)
        if self.st != "play":
            return
        self.update_kozice()
        if self.st != "play":
            return
        for c in self.cps:                                             # punkty kontrolne
            if self.cp < c <= Y["x"] and not self.T.in_gap(c):
                self.cp = c
                self.pop("Punkt kontrolny", c, self.T.surface(c) - 150, ICE_TXT)
                self.apteczka_cp(c)
        d = Y["x"] - self.meta                                         # meta: stań przy schronisku
        if not Y["air"] and abs(d) < META_ZASIEG and abs(Y["v"]) < META_PREDKOSC:
            self.finish()
            return
        if self.limit and self.time >= self.limit:                     # do zamknięcia
            self.koniec("Zamknięte! Kuchnia już nie wydaje.")

    # ---- koła: jazda na jednym kole i wywrotki
    def update_kola(self, dt, lot):
        Y, K, q = self.Y, self.kola, self.quad
        if Y["air"]:
            self.kola_koniec()
            K.update(p=0.0, w=0.0)
            return
        a_s = math.atan(self.slope(Y["x"]))
        if lot:                                                        # lądowanie: krzywo = podskok na jednym kole
            K["baza"] = a_s
            d = (Y["ang"] - a_s + math.pi) % (2 * math.pi) - math.pi
            K["p"], K["w"] = max(-.6, min(.6, d * q["zawieszenie"])), 0.0
        K["baza"] += (a_s - K["baza"]) * min(1, dt * 18)               # wygładzone nachylenie podłoża
        woda = self.w_oazie(Y["x"])
        if woda and not getattr(self, "_w_wodzie", False) and Y["v"] > 250:   # wjazd do oazy: przód w górę, chlust
            K["p"] = min(K["p"], -.03)
            K["w"] = min(K["w"], -OAZA_PODRYW * min(1.0, Y["v"] / 900))
            self.burst(Y["x"] + 30, Y["y"] - 10, 18, (170, 225, 255), 380)
        self._w_wodzie = woda
        p, w = K["p"], K["w"]
        v = Y["v"]
        gaz = (q["wheelie_gaz"] * (max(0.0, self.naped) / 420) ** .6 * min(1.0, max(0.0, v) / q["wheelie_od_v"]) * max(0.0, 1 - v / q["wheelie_do_v"])
               * (q["wheelie_plasko"] + q["wheelie_pod_gore"] * max(0.0, -a_s))) if self.gas else 0.0
        if woda and self.gas:
            gaz += OAZA_UNOSZENIE
        if self.w_piaskach(Y["x"]):                                    # w piaskach przód się zakopuje: trudniej o wheelie
            gaz *= PIASKI_WHEELIE
        ham = q["stoppie"] * min(1.0, v / 250) * (.6 if self.is_ice(Y["x"]) else 1.0) if self.brk and v > 60 else 0.0
        przod = q["stabilnosc"] * math.cos(max(0.0, -p + q["srodek_tyl"] - a_s * q["wplyw_stoku"]))      # ciągnie przód w dół
        tyl = q["stabilnosc"] * math.cos(max(0.0, p + q["srodek_przod"] + a_s * q["wplyw_stoku_hamowanie"]))   # ciągnie tył w dół
        if p < 0 or (p == 0 and gaz > przod):                         # przód w górze
            m = przod - gaz + (0.0 if self.gas else q["pochyl"])       # bez gazu yeti pochyla się do przodu
            strona = -1
        elif p > 0 or (p == 0 and ham > tyl):                         # tył w górze
            m = ham - tyl
            strona = 1
        else:
            m, strona = 0.0, 0
        if strona:
            w += m * dt
            w -= w * min(1, q["tlumienie"] * dt)
            p += w * dt
            if p * strona <= 0:                                        # koło wróciło na ziemię
                if abs(w) > 2.5:
                    self.burst(Y["x"] + (32 if strona < 0 else -30), Y["y"], 6, (255, 255, 255), 140)
                    self.shake = max(self.shake, min(5, abs(w)))
                p = w = 0.0
        K["p"], K["w"] = p, w
        if self.inv <= 0 and (-p > q["wywrotka_tyl"] or p > q["wywrotka_przod"]):
            K.update(t=0.0)
            Y["ang"] = K["baza"] + K["p"]
            self.gleba_start()
            return
        if self.inv > 0:                                               # po wywrotce nie wywraca drugi raz
            K["p"] = max(-q["wywrotka_tyl"] + .05, min(q["wywrotka_przod"] - .05, K["p"]))
        if abs(K["p"]) > .25:
            K["t"] += dt
        elif abs(K["p"]) < .08:
            self.kola_koniec()
        Y["ang"] = K["baza"] + K["p"]

    # ---- gleba: yeti spada z quada, oba koziołkują, po chwili start kawałek wcześniej
    def gleba_start(self):
        Y = self.Y
        self.gleby += 1
        self.strata(Y["x"], Y["y"] - 190)
        if not self.quad.get("spokoj"):
            self.combo = 0
        self.salto.update(kreci=False, obrot=0.0, n=0)
        self.kola.update(p=0.0, w=0.0, t=0.0)
        v = max(-300.0, min(800.0, Y["v"]))
        a = Y["ang"]
        self.gleba = {"t": GLEBA_CZAS, "x0": Y["x"], "y0": Y["y"],
                      "yeti": {"x": Y["x"] + 10 * math.cos(a), "y": Y["y"] - 70, "vx": v * .7 + 120, "vy": -620.0,
                               "r": a, "w": 9.0 if v >= 0 else -9.0},
                      "quad": {"x": Y["x"], "y": Y["y"] - 20, "vx": v * .45, "vy": -320.0,
                               "r": a, "w": -6.0 if v >= 0 else 6.0}}
        self.shake = 16
        self.pop("Gleba!", Y["x"], Y["y"] - 130, (255, 107, 94))
        self.snd.play("ouch")
        self.burst(Y["x"], Y["y"] - 10, 28, (255, 255, 255), 340)
        self.burst(Y["x"], Y["y"] - 30, 10, (216, 238, 255), 220)

    def gleba_update(self, dt):
        Y, G = self.Y, self.gleba
        self.time += dt
        self.shake = max(0, self.shake - dt * 30)
        G["t"] -= dt
        for c, odb in ((G["yeti"], .35), (G["quad"], .25)):          # dwa ciała: lecą, odbijają się, suną po śniegu
            c["vy"] += yq.G * dt
            c["x"] += c["vx"] * dt
            c["y"] += c["vy"] * dt
            c["r"] += c["w"] * dt
            g = self.T.h(c["x"]) if self.T.in_gap(c["x"]) else self.h(c["x"])
            if c["y"] > g - 12 and not self.T.in_gap(c["x"]):
                if c["vy"] > 200:
                    self.burst(c["x"], g, 8, (255, 255, 255), 160)
                c["y"], c["vy"] = g - 12, -c["vy"] * odb
                c["vx"] *= .6
                c["w"] *= .6
        Y["x"] = (G["yeti"]["x"] + G["quad"]["x"]) / 2                 # kamera patrzy na wywrotkę
        Y["y"] = min(G["yeti"]["y"], G["quad"]["y"]) + 12
        Y["v"] = 0.0
        for q in self.parts:
            q["life"] -= dt
            q["vy"] += 600 * dt
            q["x"] += q["vx"] * dt
            q["y"] += q["vy"] * dt
        self.parts = [q for q in self.parts if q["life"] > 0]
        for q in self.pops:
            q["life"] -= dt
            q["y"] -= 50 * dt
        self.pops = [q for q in self.pops if q["life"] > 0]
        if G["t"] > 0:
            return
        self.gleba = None
        if self.lives <= 0:
            Y.update(x=G["x0"], y=G["y0"])
            self.koniec("Koniec żyć!")
            return
        for cofa in (GLEBA_COFA, GLEBA_COFA * .6, GLEBA_COFA * .3, 0):  # cofa, ale nie w przepaść ani z platformy
            x = max(self.cp, G["x0"] - cofa) if G["x0"] - cofa < self.cp else G["x0"] - cofa
            if self.T.in_gap(x):
                continue
            Y.update(x=x, y=G["y0"])
            self.y_prev = G["y0"]
            y = self.h(x)
            if abs(y - G["y0"]) < 220:
                break
        else:
            x = float(self.cp)
            Y.update(x=x, y=G["y0"])
            y = self.h(x)
        Y.update(x=x, y=y, v=0.0, vy=0.0, air=False, ang=math.atan(self.slope(x)))
        self.kola.update(p=0.0, w=0.0, t=0.0, baza=Y["ang"])
        self.inv = 1.2
        if self.quad.get("sciaga"):                                    # zdolność Edukacja: start z rozpędem
            Y["v"] = SCIAGA_V

    def kola_koniec(self):
        K = self.kola
        self.max_kola = max(self.max_kola, K["t"])
        if K["t"] >= KOLA_PUNKTY_OD and self.st == "play":
            pts = min(KOLA_PKT_MAX, int(K["t"] * KOLA_PKT_S))
            self.trik(pts, "Na jednym kole", self.Y["x"], self.Y["y"] - 160)
        K["t"] = 0.0

    def draw_gleba(self, scr):
        """Wywrotka: obrazek yetiego cięty na dwie części, quad i yeti koziołkują osobno."""
        try:                                                           # osobno yeti i osobno quad
            gora, org = yq.yeti_surface(self.Y["wh"], self.clock, 0, "yeti")
            dol, _ = yq.yeti_surface(self.Y["wh"], self.clock, 0, "quad")
        except TypeError:                                              # yeti z pliku PNG: cięcie obrazka w poprzek
            img, org = yq.yeti_surface(self.Y["wh"], self.clock, 0)
            w, h = img.get_size()
            cut = int(org[1] - 30)
            gora = pygame.Surface((w, h), pygame.SRCALPHA)
            gora.blit(img, (0, 0), (0, 0, w, cut))
            dol = pygame.Surface((w, h), pygame.SRCALPHA)
            dol.blit(img, (0, cut), (0, cut, w, h - cut))
        G = self.gleba
        q, y = G["quad"], G["yeti"]
        yq.blit_rot(scr, dol, q["r"], (org[0], org[1] - 20), self.sp(q["x"], q["y"]))
        yq.blit_rot(scr, gora, y["r"], (org[0], org[1] - 70), self.sp(y["x"], y["y"]))

    def pozycja_yeti(self):
        """Punkt rysowania yetiego: na jednym kole obraca się wokół koła, które zostało na ziemi."""
        Y, K = self.Y, self.kola
        x, y = Y["x"], Y["y"]
        p = K["p"] if KOLA and not Y["air"] else 0.0
        if p:
            b = K["baza"]
            r = -30 if p < 0 else 32                                   # tylne albo przednie koło
            x, y = x + r * math.cos(b) - r * math.cos(b + p), y + r * math.sin(b) - r * math.sin(b + p)
        return x, y + PIASKI_GLEBOKOSC * min(1.0, getattr(self, "zapadanie", 0.0) / PIASKI_CZAS)

    # ---- salta: w powietrzu ↓ kręci salto w przód
    def update_salto(self, dt, lot):
        Y, S = self.Y, self.salto
        if not lot and Y["air"]:                                       # wybicie
            # klawisz trzymany już na ziemi (np. hamowanie) nie kręci: trzeba go wcisnąć w locie
            S.update(obrot=0.0, ang=Y["ang"], kreci=False, blokada=self.dol, x0=Y["x"])
        if Y["air"]:
            if S.get("blokada") and not self.dol:
                S["blokada"] = False
            w = SALTO_OBROT * self.quad.get("salto_obrot", 1.0) if self.dol and not S.get("blokada") else 0
            if w:
                S["kreci"], S["cel_n"] = True, None
                S["ang"] += w * dt
                S["obrot"] += w * dt
            elif S["kreci"]:                                           # puszczone: dokręca albo wraca do poziomu
                if S.get("cel_n") is None:                             # kierunek wybierany raz, przy puszczeniu
                    pelne = S["obrot"] / (2 * math.pi)
                    S["cel_n"] = math.floor(pelne) + (1 if pelne % 1 >= SALTO_PROG else 0)
                cel = math.atan2(Y["vy"], max(250, abs(Y["v"]))) * .6   # naturalne pochylenie w locie
                baza = S["ang"] - S["obrot"]                           # kąt w chwili wybicia
                d = S["cel_n"] * 2 * math.pi + cel - baza - S["obrot"]
                krok = d * min(1, dt * SALTO_DOKRECANIE)
                limit = SALTO_OBROT * 1.3 * dt                         # płynnie: nie szybciej niż samo kręcenie
                krok = max(-limit, min(limit, krok))
                S["ang"] += krok
                S["obrot"] += krok
            if S["kreci"]:
                Y["ang"] = S["ang"]
            n = int((abs(S["obrot"]) + .5) / (2 * math.pi))
            if n > S.get("n", 0):
                S["n"] = n
                self.pop("SALTO!" if n == 1 else "SALTO x%d!" % n, Y["x"], Y["y"] - 150, YEL)
            return
        if lot and S["kreci"]:                                         # lądowanie po kręceniu
            Y["ang"] = (Y["ang"] + math.pi) % (2 * math.pi) - math.pi  # bez cofania o cały obrót po lądowaniu
            n = round(abs(S["obrot"]) / (2 * math.pi))                 # niedokręcone o kilka stopni też się liczy
            kat = (S["ang"] - math.atan(self.slope(Y["x"])) + math.pi) % (2 * math.pi) - math.pi
            S.update(kreci=False, obrot=0.0, n=0)
            if abs(kat) > SALTO_LADOWANIE + self.quad.get("salto_tol", 0.0):
                self.gleba_start()
            elif n and (Y["x"] - S.get("x0", Y["x"]) < SALTO_MIN_DX or Y["x"] <= getattr(self, "salto_x_max", -1e9)):
                self.pop("Salto w miejscu: bez punktów", Y["x"], Y["y"] - 170, (200, 225, 255))
            elif n:
                self.salto_x_max = Y["x"]
                pts = SALTO_TABELA.get(n, 500 + 250 * (n - 4))
                if self.quad.get("akrobata"):
                    pts = int(pts * AKROBATA)
                self.max_salto = max(self.max_salto, n)
                self.salta += n
                if n >= 2:
                    self.salta_wielokrotne = getattr(self, "salta_wielokrotne", 0) + 1   # do zleceń bacy
                self.trik(pts, "Salto" if n == 1 else "Salto x%d" % n, Y["x"], Y["y"] - 170, YEL)
                self.snd.play("win")
                self.burst(Y["x"], Y["y"] - 40, 18 + 10 * n, YEL, 320)       # złote iskry
                self.burst(Y["x"], Y["y"] - 40, 10, (255, 255, 255), 260)
                self.shake = max(self.shake, 6)
                self.zwolnienie = ZWOLNIENIE_CZAS                     # krótkie zwolnienie czasu (gra liczy je w Demo)

    # ---- cepr na sankach: zjeżdża w lewo, trzeba go przeskoczyć
    def update_ceprzy(self, dt):
        Y = self.Y
        for c in self.ceprzy:
            if c["st"] == 0 and 0 < c["x"] - Y["x"] < CEPR_ZASIEG:
                c["st"] = 1
            if c["st"] == 1:
                c["x"] -= CEPR_PREDKOSC * dt
                if self.T.in_gap(c["x"]):                              # wjechał w przepaść
                    c.update(st=2, vx=-CEPR_PREDKOSC, vy=0.0, y=self.T.surface(c["x"]), r=0.0, przepasc=True)
                    continue
                c["y"] = self.T.surface(c["x"])
                if self.inv <= 0 and abs(c["x"] - Y["x"]) < 46 and Y["y"] > c["y"] - 60:
                    c.update(st=2, vx=-260, vy=-620, r=0.0)
                    self.hurt("Cepr!", c["x"])
                    if self.st != "play":
                        return
                    self.odbij(c["x"], 60, (230, 90, 80))
                elif not c["nad"] and Y["air"] and abs(c["x"] - Y["x"]) < 30:
                    c["nad"] = True
                    self.trik(CEPR_PKT, "Nad ceprem!", c["x"], c["y"] - 140)
            elif c["st"] == 2:                                         # leci albo spada
                c["vy"] += yq.G * dt
                c["x"] += c["vx"] * dt
                c["y"] += c["vy"] * dt
                c["r"] += 6 * dt
                if c["y"] > self.T.surface(c["x"]) + 1500:
                    c["st"] = 3

    # ---- kozica: skacze w miejscu, trzeba trafić w rytm
    def kozica_h(self, k):
        p = ((self.clock + k["ph"]) % KOZICA_OKRES) / (KOZICA_OKRES * KOZICA_W_LOCIE)
        return 4 * KOZICA_SKOK * p * (1 - p) if p < 1 else 0.0

    def update_kozice(self):
        Y = self.Y
        for k in self.kozice:
            if abs(k["x"] - Y["x"]) > 44:
                continue
            dol = self.T.surface(k["x"]) - self.kozica_h(k)            # kopyta kozicy
            gora = dol - 60
            if self.inv <= 0 and Y["y"] > gora and Y["y"] - 110 < dol:
                self.hurt("Kozica!", k["x"])
                self.kozice.remove(k)                                  # kozica, która zabrała życie, ucieka z trasy
                self.burst(k["x"], dol - 30, 14, (190, 150, 110), 260)
                if self.st == "play":
                    self.odbij(k["x"], 64, (190, 150, 110))
                return
            if not k["nad"] and abs(k["x"] - Y["x"]) < 20:
                k["nad"] = True
                self.trik(KOZICA_PKT, "Na styk!", k["x"], self.T.surface(k["x"]) - 220)

    def finish(self):
        m = medale(self.dane)
        medal = medal_za(self.dane, self.time)
        P = [("Meta", META_PKT)]
        if medal:
            P.append((NAZWY_MEDALI[MEDALE[medal - 1]].capitalize(), MEDAL_PKT[medal]))
        szybciej = int(m["zloto"] - self.time)
        if szybciej > 0:
            P.append(("Szybciej niż złoto o %d s" % szybciej, min(ZLOTO_SEK_MAX, szybciej * ZLOTO_SEK_PKT)))
        if self.lives >= self.zycia_start:
            P.append(("Bez straty życia", BEZ_STRATY_PKT))
        if self.fish and all(f["got"] for f in self.fish):
            P.append(("Wszystkie oscypki", KOMPLET_OSCYPKOW_PKT))
        self.podsumowanie = P
        self.last_bonus = sum(p for _, p in P)
        self.score += self.last_bonus
        self.st = "done"
        self.save_best()
        self.snd.play("win")

    # ---- rysowanie
    def draw_igloo(self, scr, x, end):
        """Silnik woła to dla startu i mety. Rysujemy tu też obiekty z pliku."""
        if not end:
            self.draw_extra(scr)
            cx, cy = self.sp(self.dane["start"], self.T.surface(self.dane["start"]))
            if self.kraina == "egipt":
                return kr.draw_start(self, scr, cx, cy)
            pygame.draw.rect(scr, (120, 80, 50), (cx - 3, cy - 70, 6, 70))
            rrect(scr, (236, 214, 170), cx - 40, cy - 96, 80, 30, 6)
            txt(scr, "START", cx, cy - 81, 18, (255, 255, 255))
            return
        self.draw_sciana(scr)
        x = self.meta
        cx, cy = self.sp(x, self.T.surface(x))                         # schronisko na mecie
        if self.kraina == "egipt":
            return kr.draw_meta(self, scr, cx, cy)
        if self.muflon:
            return self.draw_muflon(scr, cx, cy)
        if self.schronisko_img is not None:
            img = self.schronisko_img
            scr.blit(img, (cx - img.get_width() / 2, cy - img.get_height() + 6))
            pygame.draw.rect(scr, O, (cx + 96, cy - 200, 5, 200))
            poly(scr, RED, [(cx + 101, cy - 200), (cx + 161, cy - 186), (cx + 101, cy - 172)])
            txt(scr, "META", cx + 128, cy - 220, 26, YEL)
            return
        poly(scr, (150, 96, 56), [(cx - 90, cy + 4), (cx - 90, cy - 80), (cx + 90, cy - 80), (cx + 90, cy + 4)])
        for j in range(1, 5):
            pygame.draw.line(scr, (118, 72, 40), (cx - 88, cy - j * 17), (cx + 88, cy - j * 17), 2)
        poly(scr, (70, 50, 44), [(cx - 110, cy - 78), (cx, cy - 150), (cx + 110, cy - 78)])
        poly(scr, (250, 253, 255), [(cx - 104, cy - 82), (cx, cy - 148), (cx + 104, cy - 82), (cx, cy - 120)], w=2)
        rrect(scr, (255, 214, 110), cx + 30, cy - 62, 34, 28, 4)       # okno ze światłem
        rrect(scr, (60, 38, 26), cx - 40, cy - 58, 32, 62, 4)          # drzwi
        rrect(scr, (236, 214, 170), cx - 70, cy - 112, 140, 24, 6)
        txt(scr, "SCHRONISKO", cx, cy - 100, 16, (255, 255, 255))
        pygame.draw.rect(scr, O, (cx + 96, cy - 200, 5, 200))
        poly(scr, RED, [(cx + 101, cy - 200), (cx + 161, cy - 186), (cx + 101, cy - 172)])
        txt(scr, "META", cx + 128, cy - 220, 26, YEL)

    # ---- muflon w fotelu (meta tajnego poziomu „Jaskinia muflona”)
    def update_muflon(self, dt):
        blisko = abs(self.Y["x"] - self.meta) < PIERD_ZASIEG
        self.pierd_t -= dt
        if blisko and self.pierd_t <= 0 and self.st in ("play", "done"):
            mocny = self.st == "done" and not getattr(self, "pierd_meta", False)
            self.pierd_meta = self.pierd_meta if hasattr(self, "pierd_meta") else False
            if self.st == "done":
                self.pierd_meta = True
            self.pierd_t = PIERD_CO * random.uniform(.7, 1.3)
            x0, y0 = self.meta - 50, self.T.surface(self.meta) - 70   # spod ogona, w tył fotela
            for k in range(14 if mocny else 7):
                self.pierdy.append([x0 + random.uniform(-10, 30), y0 + random.uniform(-10, 10),
                                    -random.uniform(30, 170) * (1.6 if mocny else 1), random.uniform(-90, -20),
                                    random.uniform(10, 18), 0.0])
            self.pop(random.choice(("PRRRT!", "PFFFT!", "BRRRAP!", "PYK!")) if not mocny else "PRRRRRRRT!",
                     x0 - 20, y0 - 80, (150, 200, 80))
            self.snd.play("pierd")
            self.shake = max(self.shake, 4 if mocny else 1.5)
        for c in self.pierdy:
            c[0] += c[2] * dt
            c[1] += c[3] * dt
            c[2] *= 1 - min(1, dt * 1.2)
            c[4] += dt * 26
            c[5] += dt
        self.pierdy = [c for c in self.pierdy if c[5] < 2.2]

    def draw_muflon(self, scr, cx, cy):
        """Salon muflona: kominek, dywan, fotel i muflon, który pierdzi w fotel."""
        t = self.clock
        # dywan i kominek
        ell(scr, (150, 44, 52), cx - 20, cy + 2, 190, 14)
        ell(scr, (196, 150, 70), cx - 20, cy + 2, 150, 9, False)
        kx = cx - 230
        rrect(scr, (120, 112, 110), kx - 70, cy - 150, 140, 150, 6)
        rrect(scr, (90, 84, 82), kx - 84, cy - 166, 168, 22, 5)
        rrect(scr, (30, 22, 20), kx - 42, cy - 92, 84, 92, 18)
        for k in range(3):                                             # ogień
            fx = kx - 22 + k * 22
            hgt = 34 + 10 * math.sin(t * 9 + k * 2)
            poly(scr, (255, 140, 40), [(fx - 12, cy - 4), (fx, cy - 4 - hgt), (fx + 12, cy - 4)], ol=False)
            poly(scr, (255, 222, 90), [(fx - 6, cy - 4), (fx, cy - 4 - hgt * .55), (fx + 6, cy - 4)], ol=False)
        rrect(scr, (236, 214, 170), cx - 80, cy - 290, 160, 30, 6)    # tabliczka
        txt(scr, "U MUFLONA", cx, cy - 275, 18, (120, 70, 40))
        # fotel
        rrect(scr, (140, 30, 40), cx - 70, cy - 190, 140, 150, 30)    # oparcie
        rrect(scr, (170, 44, 54), cx - 92, cy - 96, 46, 70, 14)       # podłokietniki
        rrect(scr, (170, 44, 54), cx + 46, cy - 96, 46, 70, 14)
        rrect(scr, (156, 36, 46), cx - 62, cy - 70, 124, 44, 12)      # siedzisko
        for lx in (cx - 78, cx + 70):
            pygame.draw.rect(scr, (80, 50, 30), (lx, cy - 28, 8, 28))
        # muflon: rudobrązowy, z jasną łatą na boku, białym pyskiem i zawiniętymi rogami
        RUDY, CIEMNY, LATA, BIEL = (156, 88, 50), (88, 54, 38), (232, 214, 184), (246, 242, 234)
        oddech = math.sin(t * 2) * 2
        rrect(scr, (120, 80, 50), cx + 70, cy - 40, 70, 40, 10)        # pufa pod kopyta
        for nx, ny in ((-10, 0), (14, 4)):                             # nogi wyciągnięte na pufę
            thick(scr, O, (cx + nx, cy - 62), (cx + 100 + nx * .3, cy - 52 + ny), 15)
            thick(scr, RUDY, (cx + nx, cy - 62), (cx + 100 + nx * .3, cy - 52 + ny), 10)
            thick(scr, BIEL, (cx + 84 + nx * .3, cy - 54 + ny), (cx + 100 + nx * .3, cy - 52 + ny), 10)
            ell(scr, (40, 32, 28), cx + 108 + nx * .3, cy - 52 + ny, 9, 8)          # kopyto
        ell(scr, RUDY, cx - 4, cy - 92 - oddech, 50, 38)               # tułów
        ell(scr, LATA, cx - 18, cy - 98 - oddech, 22, 14, False)       # jasna łata na boku (jak u muflona)
        ell(scr, BIEL, cx + 6, cy - 66 - oddech, 34, 12, False)        # biały brzuch
        poly(scr, CIEMNY, [(cx + 14, cy - 128 - oddech), (cx + 44, cy - 118 - oddech), (cx + 40, cy - 84 - oddech),
                           (cx + 18, cy - 92 - oddech)])                # ciemna grzywa na piersi
        thick(scr, O, (cx + 30, cy - 96), (cx + 74, cy - 104), 14)    # przednia noga z kubkiem
        thick(scr, RUDY, (cx + 30, cy - 96), (cx + 74, cy - 104), 9)
        rrect(scr, (240, 240, 235), cx + 70, cy - 124, 18, 22, 4)
        for k in range(2):                                             # para z herbaty
            pygame.draw.arc(scr, (230, 236, 245), (cx + 72 + k * 6, cy - 150 - 6 * math.sin(t * 3 + k), 8, 18), 0, math.pi, 2)
        hx, hy = cx + 26, cy - 152 - oddech                           # głowa z profilu, pyskiem w prawo
        thick(scr, O, (cx + 14, cy - 112 - oddech), (hx - 2, hy + 8), 30)   # szyja
        thick(scr, CIEMNY, (cx + 14, cy - 112 - oddech), (hx - 2, hy + 8), 24)
        poly(scr, RUDY, [(hx - 18, hy - 16), (hx + 10, hy - 20), (hx + 46, hy + 4), (hx + 50, hy + 16),
                         (hx + 34, hy + 22), (hx - 6, hy + 18), (hx - 22, hy + 4)])
        ell(scr, BIEL, hx + 40, hy + 13, 13, 9)                        # biały pysk
        pygame.draw.circle(scr, O, (int(hx + 49), int(hy + 9)), 3)    # nozdrze
        pygame.draw.arc(scr, O, (hx + 30, hy + 12, 16, 10), math.pi * 1.15, math.pi * 1.85, 2)   # zadowolony uśmiech
        ell(scr, BIEL, hx + 12, hy - 6, 7, 6, False)                   # oko: przymknięte, błogie
        pygame.draw.circle(scr, O, (int(hx + 14), int(hy - 5)), 3)
        if (t % 4) < 3.6:
            pygame.draw.line(scr, O, (hx + 4, hy - 9), (hx + 20, hy - 7), 3)
        poly(scr, RUDY, [(hx - 12, hy - 4), (hx - 30, hy - 14), (hx - 16, hy - 18)])   # ucho
        # róg: gruby, karbowany, zawija się od czubka głowy w tył, w dół i do przodu pod ucho
        c0x, c0y = hx - 16, hy - 4
        pkt = []
        n = 26
        for k in range(n + 1):
            u = k / n
            th = math.radians(-70 - 300 * u)
            r = 26 - 13 * u
            pkt.append((c0x + r * math.cos(th), c0y + r * math.sin(th), 11 - 6 * u))
        for x_, y_, w_ in pkt:
            pygame.draw.circle(scr, O, (int(x_), int(y_)), int(w_ + 2))
        for x_, y_, w_ in pkt:
            pygame.draw.circle(scr, (214, 192, 150), (int(x_), int(y_)), int(w_))
        for k in range(2, n, 3):                                       # karby
            x_, y_, w_ = pkt[k]
            th = math.radians(-70 - 300 * k / n)
            dx, dy = math.cos(th), math.sin(th)
            pygame.draw.line(scr, (150, 126, 90), (x_ - dx * w_ * .8, y_ - dy * w_ * .8), (x_ + dx * w_ * .8, y_ + dy * w_ * .8), 2)
        # chmurki
        for c in self.pierdy:
            a = max(0, 1 - c[5] / 2.2)
            px, py = self.sp(c[0], c[1])
            r_ = int(c[4])
            s_ = pygame.Surface((2 * r_ + 2, 2 * r_ + 2), pygame.SRCALPHA)
            pygame.draw.circle(s_, (150, 196, 70, int(170 * a)), (r_ + 1, r_ + 1), r_)
            pygame.draw.circle(s_, (190, 225, 110, int(120 * a)), (r_ - r_ // 3, r_ - r_ // 3), max(1, r_ // 2))
            scr.blit(s_, (px - r_, py - r_))

    def draw_sekrety(self, scr):
        """Ukryte wejścia: ciemna szczelina w skale albo w lodzie, czasem coś w niej błyśnie."""
        for s_ in self.sekrety:
            px, py = self.sp(s_["x"], self.T.surface(s_["x"]) - s_.get("o", 0))
            if not -80 < px < W + 80:
                continue
            pts = [(px - 30, py + 2), (px - 22, py - 30), (px - 8, py - 44), (px + 6, py - 52), (px + 18, py - 38),
                   (px + 28, py - 20), (px + 32, py + 2)]
            pygame.draw.polygon(scr, (22, 26, 36), pts)
            pygame.draw.polygon(scr, (90, 104, 128), pts, 3)
            for k in range(3):                                         # pęknięcia wokół
                pygame.draw.line(scr, (90, 104, 128), (px - 22 + k * 22, py - 30 - k * 8),
                                 (px - 36 + k * 30, py - 50 - k * 10), 2)
            if (self.clock + s_["x"] * .001) % 3 < .35:                # błysk w środku
                pygame.draw.circle(scr, (255, 236, 140), (int(px + 2), int(py - 22)), 4)
                pygame.draw.line(scr, (255, 236, 140), (px - 6, py - 22), (px + 10, py - 22), 2)
                pygame.draw.line(scr, (255, 236, 140), (px + 2, py - 30), (px + 2, py - 14), 2)

    def podpowiedz_teraz(self):
        """Podpowiedź (samouczek), w której zasięgu jest teraz yeti."""
        x = self.Y["x"]
        for p in reversed(self.dane.get("podpowiedzi", [])):
            if p["x"] <= x <= p["x"] + p.get("w", PODPOWIEDZ_ZASIEG):
                return p
        return None

    def draw_tablice(self, scr):
        """Drewniane tabliczki z podpowiedziami w świecie (samouczek)."""
        for p in self.dane.get("podpowiedzi", []):
            cx, cy = self.sp(p["x"], self.T.surface(p["x"]))
            if -100 < cx < W + 100:
                pygame.draw.rect(scr, (120, 80, 50), (cx - 3, cy - 62, 6, 62))
                rrect(scr, (60, 40, 30), cx - 30, cy - 92, 60, 36, 6)
                rrect(scr, (22, 52, 92), cx - 27, cy - 89, 54, 30, 5)
                txt(scr, p.get("ikona", "?"), cx, cy - 74, 18, YEL)

    def draw_podpowiedz(self, scr):
        p = self.podpowiedz_teraz()
        if not p or self.st != "play":
            return
        linie = p["tekst"].split("|")
        h = 22 + 26 * len(linie)
        y0 = 112
        rrect(scr, (10, 20, 40), W / 2 - 284, y0 - 3, 568, h + 6, 12)
        rrect(scr, (22, 52, 92), W / 2 - 281, y0, 562, h, 10)
        for i, l in enumerate(linie):
            txt(scr, l, W / 2, y0 + 23 + i * 26, 20 if i == 0 else 16, YEL if i == 0 else (255, 255, 255))

    def sciana_x(self):
        """Gdzie stoi zapora: SCIANA_ZA_META za schroniskiem, ale przed pierwszą przepaścią."""
        if getattr(self, "_sciana", None) is None:
            x = self.meta + META_ZASIEG + 120
            while x < self.meta + SCIANA_ZA_META and not self.T.in_gap(x + 60):
                x += 10
            self._sciana = x
        return self._sciana

    def draw_sciana(self, scr):
        """Zapora za schroniskiem: dalej nie ma trasy."""
        x = self.sciana_x()
        cx, cy = self.sp(x, self.T.surface(x))
        cx += 56                                                        # quad staje przed zaporą
        if cx < -200 or cx > W + 200:
            return
        for dx in (-6, 60):                                            # słupki
            pygame.draw.rect(scr, (96, 62, 38), (cx + dx, cy - 120, 10, 124))
        for j, y in enumerate((cy - 104, cy - 66, cy - 28)):           # deski w pasy
            pygame.draw.rect(scr, (60, 40, 30), (cx - 26, y - 2, 120, 26))
            for k in range(5):
                c = RED if (k + j) % 2 == 0 else (250, 250, 250)
                pygame.draw.rect(scr, c, (cx - 24 + k * 23, y, 23, 22))
        rrect(scr, (236, 214, 170), cx - 70, cy - 176, 200, 46, 8)     # tabliczka
        txt(scr, "SZLAK", cx + 30, cy - 162, 18, RED)
        txt(scr, "ZAMKNIĘTY", cx + 30, cy - 143, 18, RED)
        ell(scr, (250, 253, 255), cx - 16, cy + 2, 46, 18)            # zaspa pod zaporą

    def draw_duch(self, scr):
        """Półprzezroczysty yeti z najlepszego przejazdu."""
        k = self.duch
        if not (k and self.pokaz_ducha):
            return
        f = self.time * DUCH_FPS
        i = min(int(f), len(k) - 1)
        a, b = k[i], k[min(i + 1, len(k) - 1)]
        t = f - int(f) if i < len(k) - 1 else 0
        x = a[0] + (b[0] - a[0]) * t + self.dx
        y = a[1] + (b[1] - a[1]) * t
        img, org = yq.yeti_surface(self.clock * 20, self.clock, 400)
        img.set_alpha(95 if i < len(k) - 1 else 50)
        yq.blit_rot(scr, img, a[2], org, self.sp(x, y))
        px, py = self.sp(x, y)
        txt(scr, "DUCH", px, py - 150, 13, (210, 230, 250))

    def draw_platformy(self, scr):
        for p in self.plat:
            a = self.sp(p["x0"], self.plat_y(p, p["x0"]))
            b = self.sp(p["x1"], self.plat_y(p, p["x1"]))
            if b[0] < -50 or a[0] > W + 50:
                continue
            if p.get("winda"):                                         # liny windy
                for x in (p["x0"] + 12, p["x1"] - 12):
                    px, py = self.sp(x, self.plat_y(p, x))
                    pygame.draw.line(scr, (60, 60, 70), (px, py), (px, -10), 2)
            else:                                                      # podpory
                for x in (p["x0"] + 16, p["x1"] - 16):
                    px, py = self.sp(x, self.plat_y(p, x))
                    _, gy = self.sp(x, self.T.surface(x))
                    if gy > py:
                        pygame.draw.line(scr, (96, 62, 36), (px, py), (px, gy), 6)
            n = (0, 14)
            poly(scr, (176, 112, 60), [a, b, (b[0] + n[0], b[1] + n[1]), (a[0] + n[0], a[1] + n[1])], w=3)
            pygame.draw.line(scr, (236, 214, 170), (a[0] + 2, a[1] + 3), (b[0] - 2, b[1] + 3), 2)
            dl = math.hypot(b[0] - a[0], b[1] - a[1])
            for k in range(1, int(dl // 40) + 1):                      # deski
                t = k * 40 / max(1, dl)
                if t < 1:
                    x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                    pygame.draw.line(scr, (120, 76, 40), (x, y + 2), (x, y + 13), 2)

    def draw_extra(self, scr):
        self.draw_platformy(scr)
        self.draw_sekrety(scr)
        self.draw_tablice(scr)
        egipt = self.kraina == "egipt"
        if egipt:
            kr.draw_palmy(self, scr)
        for x in ([] if egipt else self.trees):                        # świerki
            px, py = self.sp(x, self.T.surface(x))
            if -80 < px < W + 80 and self.swierk_img is not None:
                scr.blit(self.swierk_img, (px - self.swierk_img.get_width() / 2, py - self.swierk_img.get_height() + 4))
            elif -80 < px < W + 80:
                for j in range(3):
                    s = 34 - j * 7
                    poly(scr, (47, 107, 115), [(px - s, py - j * 30), (px, py - 50 - j * 30), (px + s, py - j * 30)], w=2)
                pygame.draw.rect(scr, (110, 72, 44), (px - 5, py - 4, 10, 8))
        if egipt:
            kr.draw_bloki(self, scr)
        for k in ([] if egipt else self.logs):                         # kłody
            px, py = self.sp(k["x"], self.T.surface(k["x"]))
            if -100 < px < W + 100:
                rrect(scr, (128, 82, 46), px - k["w"] / 2, py - 24, k["w"], 22, 10)
                ell(scr, (214, 170, 116), px + k["w"] / 2 - 8, py - 13, 8, 10)
        for c in self.cps:                                             # flagi punktów kontrolnych
            px, py = self.sp(c, self.T.surface(c))
            if -60 < px < W + 60:
                pygame.draw.rect(scr, O, (px - 2, py - 90, 4, 90))
                col = (90, 200, 120) if c <= self.cp else (200, 210, 225)
                poly(scr, col, [(px + 2, py - 90), (px + 42, py - 78), (px + 2, py - 66)])
        for f in self.gold:                                            # złote oscypki
            if not f["got"]:
                px, py = self.sp(f["x"], self.T.surface(f["x"]) - f["o"] + math.sin(self.clock * 3 + f["x"]) * 8)
                if -60 < px < W + 60:
                    pygame.draw.circle(scr, (255, 240, 170), (int(px), int(py)), 22, 2)
                    scr.blit(self.gold_img, (px - 25, py - 12))
        zs = [z for z in self.zaspy if z[1] > self.cam - 20 and z[0] < self.cam + W + 20]
        if egipt:
            kr.draw_wydmy(self, scr, zs)
            zs = []
        for z0, z1 in zs:                                              # zaspy: puszyste garby
            x = z0
            while x < z1:
                px, py = self.sp(x, self.T.surface(x))
                pygame.draw.circle(scr, (255, 255, 255), (int(px), int(py) + 2), 16)
                pygame.draw.circle(scr, (205, 222, 240), (int(px), int(py) + 2), 16, 2)
                x += 26
        img, org = self.cepr_img                                       # ceprzy
        for c in self.ceprzy:
            if c["st"] == 3:
                continue
            y = c["y"] if c["st"] else self.T.surface(c["x"])
            px, py = self.sp(c["x"], y)
            if -100 < px < W + 100:
                ang = c["r"] if c["st"] == 2 else math.atan(self.slope(c["x"]))
                yq.blit_rot(scr, img, ang, org, (px, py))
        self.draw_duch(scr)
        img, org = self.kozica_img                                     # kozice
        for k in self.kozice:
            g = self.T.surface(k["x"])
            px, py = self.sp(k["x"], g - self.kozica_h(k))
            if -100 < px < W + 100:
                if self.kozica_h(k) > 4:                               # cień
                    sx, sy = self.sp(k["x"], g)
                    pygame.draw.ellipse(scr, (205, 222, 240), (sx - 22, sy - 4, 44, 8))
                yq.blit_rot(scr, img, 0, org, (px, py))

    def panel(self, scr, lines):
        if "ekran" in sys.modules:                                   # napisy pod panelem zostają pod nim
            sys.modules["ekran"].zaslon()
        super().panel(scr, lines)

    def draw_swiat(self, scr):
        """Świat gry (bez nieba, śniegu i HUD-u) – to samo co w yeti_na_quadzie, bez zmian."""
        Y = self.Y
        self.draw_grobowce(scr)                                         # 1.0.16: wnętrza grobowców za terenem
        self.draw_ground(scr)
        self.draw_igloo(scr, 70, False)
        self.draw_igloo(scr, self.L, True)
        for f in self.fish:
            if not f["got"]:
                px, py = self.sp(f["x"], self.h(f["x"]) - f["o"] + math.sin(self.clock * 4 + f["x"]) * 6)
                if -60 < px < yq.W + 60:
                    scr.blit(self.fish_img, (px - 25, py - 12))
        for p in self.pens:
            if p["st"] == 2:
                continue
            img, org = self.peng_img[p["big"]]
            k = 1.7 if p["big"] else 1.0
            if p["st"] == 1:
                yq.blit_rot(scr, img, p["r"], (org[0], org[1] - 24 * k), self.sp(p["fx"], p["fy"] - 24 * k))
            else:
                pos = self.sp(p["x"], self.h(p["x"]))
                if -100 < pos[0] < yq.W + 100:
                    yq.blit_rot(scr, img, math.sin(self.clock * 4 + p["ph"]) * .08, org, pos)
        for q in self.parts:
            r = max(1, int(q["r"] * min(1, q["life"] * 2)))
            pygame.draw.circle(scr, q["c"], [int(v) for v in self.sp(q["x"], q["y"])], r)
        if getattr(self, "wybuch", None):
            self.draw_wybuch(scr)
        elif self.gleba:
            self.draw_gleba(scr)
        else:
            self.draw_efekty_pod(scr)
            if not (self.inv > 0 and int(self.clock * 14) % 2) or getattr(self, "tarcza_t", 0) > 0:
                b = getattr(self, "brud", None)
                yq.BRUD = (self.BRUD_KOLORY[b["typ"]], b["ile"], b["typ"]) if b and b["ile"] > .05 else None
                img, org = yq.yeti_surface(Y["wh"], self.clock, Y["v"])
                yq.BRUD = None
                yq.blit_rot(scr, img, Y["ang"], org, self.sp(*self.pozycja_yeti()))
            self.draw_efekty_nad(scr)
        for o in getattr(self, "pociski", []):                       # wyrzucone oscypki ze smugą
            for k in range(1, 5):
                px, py = self.sp(o["x"] - o["vx"] * .012 * k, o["y"] - o["vy"] * .012 * k)
                pygame.draw.circle(scr, (255, 200, 90), (int(px), int(py)), 9 - k * 2)
            px, py = self.sp(o["x"], o["y"])
            yq.blit_rot(scr, self.fish_img, self.clock * 12, (25, 12), (px, py))
        if self.lawina:
            self.draw_lawina(scr)
        for q in self.pops:
            px, py = self.sp(q["x"], q["y"])
            txt(scr, q["t"], px, py, round(24 * ZOOM), q["c"])

    # ---- efekty super umiejętności
    def zwolniony(self):
        return self.st == "play" and (getattr(self, "oswiecenie_t", 0) > 0 or getattr(self, "zwolnienie", 0) > 0
                                      or (self.quad.get("zen") and self.Y["air"] and self.salto.get("kreci")))

    def draw_efekty_pod(self, scr):
        """Za yetim: echo w zwolnionym czasie, płomień nitro, aura lewitacji i siły gór."""
        Y, t = self.Y, self.clock
        for i, (ex, ey, ea, ew, ev) in enumerate(getattr(self, "echo", [])):   # echo (zwolniony czas)
            img, org = yq.yeti_surface(ew, t, ev)
            img = img.copy()
            img.set_alpha(40 + 25 * i)
            img.fill((120, 170, 255, 0), special_flags=pygame.BLEND_RGBA_ADD)
            yq.blit_rot(scr, img, ea, org, self.sp(ex, ey))
        if getattr(self, "nitro_t", 0) > 0:                            # płomień z rury
            a = Y["ang"]
            bx, by = Y["x"] - 52 * math.cos(a) + 30 * math.sin(a), Y["y"] - 52 * math.sin(a) - 30 * math.cos(a)
            for dl, sz, kol in ((150, 26, (255, 120, 30)), (110, 17, (255, 210, 60)), (60, 9, (255, 255, 220))):
                dl *= .8 + .35 * random.random()
                tip = (bx - dl * math.cos(a), by - dl * math.sin(a))
                p1 = (bx - sz * math.sin(a), by + sz * math.cos(a))
                p2 = (bx + sz * math.sin(a), by - sz * math.cos(a))
                pygame.draw.polygon(scr, kol, [self.sp(*p1), self.sp(*tip), self.sp(*p2)])
        if getattr(self, "lewitacja_t", 0) > 0:                        # aura lewitacji
            px, py = self.sp(Y["x"], Y["y"] - 45)
            for k in range(3):
                r = int(60 + 14 * k + 6 * math.sin(t * 8 + k))
                pygame.draw.circle(scr, (190, 140, 255), (int(px), int(py)), r, 3)
            pygame.draw.polygon(scr, (215, 190, 255), [(px - 40, py + 60), (px + 40, py + 60), (px + 70, py + 260), (px - 70, py + 260)], 2)
        if getattr(self, "super", None) == "sila_gor" and self.sila >= 1:   # złota aura: siła gór gotowa
            px, py = self.sp(Y["x"], Y["y"] - 45)
            r = int(66 + 6 * math.sin(t * 6))
            aura = pygame.Surface((r * 2 + 8, r * 2 + 8), pygame.SRCALPHA)
            pygame.draw.circle(aura, (255, 205, 60, 70), (r + 4, r + 4), r)
            pygame.draw.circle(aura, (255, 225, 120, 200), (r + 4, r + 4), r, 4)
            scr.blit(aura, (px - r - 4, py - r - 4))

    def draw_efekty_nad(self, scr):
        Y, t = self.Y, self.clock
        if getattr(self, "tarcza_t", 0) > 0:                           # skóra mamuta: bańka
            px, py = self.sp(Y["x"], Y["y"] - 45)
            r = int(78 + 4 * math.sin(t * 10))
            b = pygame.Surface((r * 2 + 8, r * 2 + 8), pygame.SRCALPHA)
            mig = 1 if self.tarcza_t > .6 or int(t * 12) % 2 else 0
            pygame.draw.circle(b, (150, 220, 255, 60 * mig), (r + 4, r + 4), r)
            pygame.draw.circle(b, (200, 240, 255, 230 * mig), (r + 4, r + 4), r, 5)
            for k in range(6):
                a = t * 2 + k * math.pi / 3
                pygame.draw.circle(b, (255, 255, 255, 200 * mig), (int(r + 4 + math.cos(a) * r * .8), int(r + 4 + math.sin(a) * r * .8)), 4)
            scr.blit(b, (px - r - 4, py - r - 4))
        for f in getattr(self, "fale", []):                            # fala uderzeniowa (siła gór)
            px, py = self.sp(f[0], f[1])
            r = int(40 + 500 * f[2])
            pygame.draw.circle(scr, (255, 215, 90), (int(px), int(py)), r, max(2, int(14 * (1 - f[2] * 2))))

    def draw_winieta(self, scr, kolor):
        """Kolorowa ramka po brzegach ekranu (nitro: pomarańcz, czas zwolniony: błękit)."""
        cache = self.__dict__.setdefault("_winiety", {})
        if kolor not in cache:
            v = pygame.Surface((W, H), pygame.SRCALPHA)
            for i in range(40):
                a = int(kolor[3] * (1 - i / 40) ** 2)
                pygame.draw.rect(v, (kolor[0], kolor[1], kolor[2], a), (i * 4, i * 3, W - i * 8, H - i * 6), 4)
            cache[kolor] = v
        scr.blit(cache[kolor], (0, 0))

    def draw_kadr(self, scr):
        """Niebo i góry jak dotąd, świat rysowany szerzej (ZOOM) i zmniejszany do ekranu, na wierzchu HUD."""
        global W, H
        Y = self.Y
        self.cam = Y["x"] - KAMERA_X + getattr(self, "cam_przod", 0.0)   # w pędzie kamera pokazuje więcej trasy z przodu
        self.shx = random.uniform(-self.shake, self.shake) if self.shake > 0 else 0
        self.shy = random.uniform(-self.shake, self.shake) if self.shake > 0 else 0
        self.draw_back(scr, self.cam)
        bw, bh = round(yq.W * ZOOM), round(yq.H * ZOOM)
        if getattr(self, "_kadr", None) is None or self._kadr.get_size() != (bw, bh):
            self._kadr = pygame.Surface((bw, bh), pygame.SRCALPHA)
        self._kadr.fill((0, 0, 0, 0))
        stare = yq.W, yq.H
        yq.W, yq.H = W, H = bw, bh                                    # ekran świata jest teraz większy
        try:
            self.draw_swiat(self._kadr)
        finally:
            yq.W, yq.H = W, H = stare
        scr.blit(pygame.transform.smoothscale(self._kadr, (W, H)) if ZOOM != 1 else self._kadr, (0, 0))
        if self.kraina == "egipt":
            kr.draw_drobinki(self, scr)
        else:
            for f in self.flakes:
                pygame.draw.circle(scr, (240, 248, 255), (int(f[0]), int(f[1])), max(1, int(f[2])))
        self.draw_smugi(scr)
        if self.st == "play":
            if getattr(self, "nitro_t", 0) > 0:
                self.draw_winieta(scr, (255, 130, 30, 170))
            if self.zwolniony():
                if getattr(self, "_szary", None) is None or self._szary.get_size() != (W, H):
                    self._szary = pygame.Surface((W, H), pygame.SRCALPHA)
                    self._szary.fill((40, 70, 140, 55))
                scr.blit(self._szary, (0, 0))
                self.draw_winieta(scr, (60, 110, 220, 200))
            if getattr(self, "lewitacja_t", 0) > 0:
                self.draw_winieta(scr, (170, 110, 255, 150))
            if getattr(self, "tarcza_t", 0) > 0:
                self.draw_winieta(scr, (140, 210, 255, 120))
        self.hud(scr)

    def draw_smugi(self, scr):
        """Smugi wiatru przy dużej prędkości: im szybciej, tym więcej i dłuższe."""
        v = abs(self.Y["v"])
        nitro = getattr(self, "nitro_t", 0) > 0
        if (v < SMUGI_OD and not nitro) or self.st != "play":
            return
        moc = 1.0 if nitro else min(1.0, (v - SMUGI_OD) / 700)
        for i in range(int(6 + 18 * moc)):
            r = (i * 7919) % 1000 / 1000
            y = 40 + ((i * 3571) % 1000 / 1000) * (H - 80)
            dl = 50 + 140 * moc * (.5 + r)
            x = W - ((self.clock * v * (1.3 + r) + r * 5000) % (W + dl))
            c = int(200 + 40 * r)
            pygame.draw.line(scr, (c, min(255, c + 12), 255), (x, y), (x + dl, y), 2 + (i % 3 == 0))

    def draw(self, scr):
        ekr = sys.modules.get("ekran")
        if ekr:                                                       # napisy w świecie (tabliczki) rysuj zwykle
            ekr.ostre = False
        st = self.st
        self.draw_kadr(scr)
        if st == "over" and self.wybuch_trwa():                       # najpierw wybuch, potem panel
            st = "wybuch"
        blink = (255, 255, 255) if int(self.clock * 2) % 2 else ORANGE
        if st == "done":
            got = sum(f["got"] for f in self.gold)
            linie = [("ZDĄŻYŁ!", -120, 46, YEL),
                     ("Czas: %.1f s   Złote oscypki: %d/%d" % (self.time, got, len(self.gold)), -74, 20, (255, 255, 255)),
                     ("Za trasę: %d" % (self.score - self.last_bonus), -46, 18, (200, 225, 255))]
            for i, (co, ile) in enumerate(self.podsumowanie[:5]):
                linie.append(("%s: +%d" % (co, ile), -22 + i * 22, 18, (200, 225, 255)))
            linie += [("Punkty: %d" % self.score, 96, 28, (255, 255, 255)), (self.podpowiedz, 132, 20, blink)]
            self.panel(scr, linie)
        elif st == "over" and self.lawina:                               # tryb bez końca: dystans i rekord
            linie = [("LAWINA!" if "Lawina" in self.reason else "KONIEC JAZDY", -120, 52, (255, 107, 94)),
                     (self.reason, -66, 22, ICE_TXT),
                     ("Dystans: %d m" % self.dystans, -26, 34, (255, 255, 255)),
                     ("Punkty: %d" % self.score, 14, 24, (255, 255, 255))]
            for i, (t, kol) in enumerate(getattr(self, "wynik_linie", [])):
                linie.append((t, 46 + i * 26, 20, kol))
            linie.append((getattr(self, "podpowiedz_over", self.podpowiedz), 128, 20, blink))
            self.panel(scr, linie)
        elif st == "over":
            self.panel(scr, [("KONIEC JAZDY", -90, 52, (255, 107, 94)),
                             (self.reason, -24, 24, ICE_TXT),
                             ("Punkty: %d" % self.score, 20, 28, (255, 255, 255)),
                             (getattr(self, "podpowiedz_over", self.podpowiedz), 110, 20, blink)])

    NAZWY_SUPER = {"wyrzutnia": "WYRZUTNIA", "tarcza": "SKÓRA MAMUTA", "nitro": "NITRO",
                   "lewitacja": "LEWITACJA", "oswiecenie": "OŚWIECENIE"}

    def draw_super(self, scr, x, y):
        """Super umiejętność w HUD-zie: pasek siły gór albo liczba użyć."""
        s = getattr(self, "super", None)
        if not s:
            return
        if s == "sila_gor":
            txt(scr, "SIŁA GÓR", x, y, 15, YEL if self.sila >= 1 else (255, 255, 255), "l")
            rrect(scr, (18, 35, 58), x + 90, y - 7, 100, 14, 6, olw=2)
            if self.sila > 0:
                rrect(scr, YEL if self.sila >= 1 else ORANGE, x + 92, y - 5, 96 * self.sila, 10, 4, ol=False)
            return
        trwa = {"nitro": (self.nitro_t, NITRO_S), "tarcza": (self.tarcza_t, TARCZA_S),
                "lewitacja": (self.lewitacja_t, LEWITACJA_S), "oswiecenie": (self.oswiecenie_t, OSWIECENIE_S)}.get(s)
        if trwa and trwa[0] > 0:
            rrect(scr, (18, 35, 58), x, y + 12, 160, 10, 5, olw=2)
            rrect(scr, YEL, x + 2, y + 14, 156 * trwa[0] / trwa[1], 6, 3, ol=False)
        kol = YEL if self.super_razy > 0 else (150, 160, 175)
        txt(scr, "%s x%d  [%s]" % (self.NAZWY_SUPER[s], self.super_razy, getattr(self, "klawisz_super", "E")),
            x, y, 15, kol, "l")

    def draw_temperatura(self, scr, x, dol):
        """Termometr silnika obok prędkościomierza (niebieski = zimny, zielony = w sam raz, czerwony = gorący)."""
        t, hgt = max(0.0, min(1.0, self.temp)), 62
        if self.klimat == "zimno":
            kol = (110, 190, 255) if t < 1 else (110, 220, 120)
        else:
            kol = (110, 220, 120) if t < .6 else ORANGE if t < .85 else RED
        if self.zgasl > 0:
            kol = (120, 120, 128)
        rrect(scr, (18, 35, 58), x - 9, dol - hgt - 4, 18, hgt + 4, 6, olw=3)
        if t > 0:
            rrect(scr, kol, x - 6, dol - 2 - (hgt - 4) * t, 12, (hgt - 4) * t, 4, ol=False)
        ell(scr, kol, x, dol + 2, 11, 11)
        if self.klimat == "goraco":                                    # kreska ostrzegawcza
            pygame.draw.line(scr, RED, (x - 12, dol - 2 - (hgt - 4) * .85), (x + 12, dol - 2 - (hgt - 4) * .85), 2)
        txt(scr, "SILNIK", x, dol - hgt - 18, 13, (255, 255, 255))
        if self.chlodzi and self.klimat in ("goraco", "zimno") and self.zgasl <= 0:
            txt(scr, self.chlodzi, x, dol - hgt - 34, 13, (150, 220, 255))
        mig = int(self.clock * 4) % 2 == 0
        if self.zgasl > 0:
            txt(scr, "SILNIK ZGASŁ!", W / 2, 160, 24, RED)
        elif self.klimat == "zimno" and t < 1 and self.time < 30:
            txt(scr, "ZIMNY SILNIK: ROZGRZEJ GO GAZEM", W / 2, 160, 18, (150, 210, 255))
        elif self.klimat == "goraco" and t > .8 and mig:
            txt(scr, "PRZEGRZANIE! PUŚĆ GAZ", W / 2, 160, 22, ORANGE)

    def serce_czesc(self, scr, x, y, ile):
        """Puste serce z czerwonym dołem: ile = zebrana część (apteczka)."""
        self.heart(scr, x, y, False)
        pelne = pygame.Surface((40, 40), pygame.SRCALPHA)
        self.heart(pelne, 20, 20, True)
        h = int(30 * min(1.0, ile))
        scr.blit(pelne, (x - 20, y - 20 + 30 - h + 5), pygame.Rect(0, 30 - h + 5, 40, h + 5))

    def draw_oslony(self, scr, x, y):
        """1.0.16: niezużyte kaski, spadochrony i drugi oddech jako ikonki obok serc."""
        for co, ile in (("kask", self.kask), ("spadochron", self.spadochron), ("oddech", self.drugi_oddech)):
            if ile <= 0:
                continue
            if co == "kask":                                            # kask: kopuła z daszkiem
                pygame.draw.circle(scr, O, (x + 12, y + 3), 13, draw_top_left=True, draw_top_right=True)
                pygame.draw.circle(scr, (232, 53, 43), (x + 12, y + 3), 11, draw_top_left=True, draw_top_right=True)
                pygame.draw.line(scr, O, (x - 2, y + 4), (x + 28, y + 4), 5)
                pygame.draw.line(scr, (255, 255, 255), (x + 6, y - 4), (x + 10, y - 7), 2)
            elif co == "spadochron":                                    # czasza, linki, paczka
                pygame.draw.circle(scr, O, (x + 12, y - 1), 13, draw_top_left=True, draw_top_right=True)
                pygame.draw.circle(scr, (90, 170, 255), (x + 12, y - 1), 11, draw_top_left=True, draw_top_right=True)
                pygame.draw.line(scr, (255, 255, 255), (x + 12, y - 12), (x + 12, y - 1), 2)
                for lx in (x + 1, x + 12, x + 23):
                    pygame.draw.line(scr, O, (lx, y - 1), (x + 12, y + 10), 2)
                pygame.draw.rect(scr, (176, 112, 60), (x + 8, y + 9, 8, 6))
            else:                                                       # drugi oddech: złote serce z plusem
                self.heart(scr, x + 12, y, True)
                pygame.draw.circle(scr, YEL, (x + 12, y + 1), 4)
            kol = (255, 255, 255)
            txt(scr, "x%d" % ile, x + 30, y + 2, 15, kol, "l")
            x += 62

    def hud(self, scr):
        if "ekran" in sys.modules:                                    # od HUD-u w górę napisy ostre
            sys.modules["ekran"].ostre = True
        """HUD gry, ale pasek postępu liczony od startu poziomu do mety."""
        Y = self.Y
        txt(scr, "PUNKTY %06d" % self.score, 20, 30, 26, (255, 255, 255), "l")
        n = max(3, getattr(self, "zycia_start", 3), self.lives, getattr(self, "max_zycia", 0))
        if n > 7:                                                       # dużo serc (dary): jedno serce z liczbą
            self.heart(scr, 32, 66, self.lives > 0)
            txt(scr, "x%d/%d" % (self.lives, n), 50, 68, 18, (255, 255, 255), "l")
            if getattr(self, "apteczka_postep", 0) > 0 and self.lives < n:
                self.serce_czesc(scr, 132, 66, self.apteczka_postep)
            self.draw_oslony(scr, 156, 66)
        else:
            for i in range(n):
                self.heart(scr, 32 + i * 32, 66, i < self.lives)
            if getattr(self, "apteczka_postep", 0) > 0 and self.lives < n:   # apteczka: część następnego serca
                self.serce_czesc(scr, 32 + self.lives * 32, 66, self.apteczka_postep)
            self.draw_oslony(scr, 20 + n * 32 + 6, 66)
        txt(scr, self.dane.get("nazwa", "")[:26].upper(), W - 16, 28, 15, YEL, "r")
        if self.lawina:
            self.hud_lawina(scr)
        else:
            bx = W / 2 - 215
            s0, s1 = self.dane["start"], self.meta
            pr = max(0, min(1, (Y["x"] - s0) / max(1, s1 - s0)))
            za = max(0, min(1, (Y["x"] - s1) / max(1, self.sciana_x() - s1)))          # ile za schroniskiem (0..1 do zapory)
            rrect(scr, (92, 56, 40), bx + 322, 22, 72, 10, 5, olw=2)       # odcinek za schroniskiem
            if za > 0:
                rrect(scr, ORANGE, bx + 322, 22, 8 + 64 * za, 10, 5, ol=False)
            for k in range(3):                                             # zapora na końcu paska
                pygame.draw.rect(scr, RED if k % 2 == 0 else (250, 250, 250), (bx + 394 + k * 4, 16, 4, 22))
            rrect(scr, (40, 62, 92), bx, 20, 330, 14, 7, olw=3)
            rrect(scr, ICE_TXT, bx, 20, max(14, 330 * pr), 14, 7, ol=False)
            rrect(scr, (150, 96, 56), bx + 321, 15, 18, 14, 3)             # schronisko
            poly(scr, (70, 50, 44), [(bx + 317, 16), (bx + 330, 7), (bx + 343, 16)])
            ell(scr, ORANGE if za > 0 else yq.WHITE, bx + 330 * pr + 64 * za, 27, 9, 9)
        cx, cy, R = W - 96, H - 26, 64                                  # prędkościomierz
        kmh = round(abs(Y["v"]) / 10)
        poly(scr, (18, 35, 58), arcp(cx, cy, R, math.pi, 2 * math.pi, 20), w=4)
        skala = PREDKOSC_MAX / 10                                       # 200 km/h na końcu tarczy
        f = lambda v: math.pi + min(1, v / skala) * math.pi * .95
        pygame.draw.lines(scr, (95, 135, 173), False, arcp(cx, cy, R - 12, f(0), f(60), 8), 9)
        pygame.draw.lines(scr, ORANGE, False, arcp(cx, cy, R - 12, f(60), f(150), 10), 9)
        pygame.draw.lines(scr, RED, False, arcp(cx, cy, R - 12, f(150), f(skala), 6), 9)
        for v in range(0, int(skala) + 1, 50):                          # kreski co 50 km/h
            a = f(v)
            pygame.draw.line(scr, (255, 255, 255), (cx + math.cos(a) * (R - 4), cy + math.sin(a) * (R - 4)),
                             (cx + math.cos(a) * (R - 18), cy + math.sin(a) * (R - 18)), 2)
        an = f(kmh)
        fast = kmh >= 60
        pygame.draw.line(scr, YEL if fast else (255, 255, 255), (cx, cy),
                         (cx + math.cos(an) * (R - 8), cy + math.sin(an) * (R - 8)), 4)
        txt(scr, "%d km/h" % kmh, cx, cy - 20, 18, YEL if fast else (255, 255, 255))
        if fast:
            txt(scr, "ROZPĘD!", cx, cy - R - 14, 20, YEL)
        if self.combo > 1:
            txt(scr, "SERIA x%d" % self.combo, 20, 104, 22, ORANGE, "l")
        if getattr(self, "klimat", None):
            self.draw_temperatura(scr, cx - R - 26, cy)
        if not Y["air"]:
            if self.is_ice(Y["x"]):
                txt(scr, "LÓD!", W / 2, 62, 20, ICE_TXT)
            elif self.in_zaspa(Y["x"]):
                txt(scr, "ZASPA!", W / 2, 62, 20, (255, 255, 255))
        t = self.time                                                   # zegar od startu poziomu
        txt(scr, "%d:%02d.%d" % (t // 60, t % 60, int(t * 10) % 10), W / 2, 92, 26, (255, 255, 255))
        m = medale(self.dane)                                           # najlepszy medal, który jeszcze się da
        for k in (() if self.lawina else reversed(MEDALE)):
            if self.time <= m[k]:
                txt(scr, "%s DO %s" % (NAZWY_MEDALI[k], mmss(m[k])), W - 16, 52, 15, KOLORY_MEDALI[k], "r")
                break
        if self.limit:                                                  # do zamknięcia: pod czasem na medal
            left = max(0, self.limit - self.time)
            col = (255, 107, 94) if left < 10 else (255, 255, 255)
            txt(scr, "DO ZAMKNIĘCIA %d:%02d" % (left // 60, left % 60), W - 16, 74, 15, col, "r")
        if self.gold:
            got = sum(f["got"] for f in self.gold)
            txt(scr, "ZŁOTE %d/%d" % (got, len(self.gold)), 20, 136, 20, YEL, "l")
        self.draw_super(scr, 20, 166)
        self.draw_podpowiedz(scr)
        d = Y["x"] - self.meta
        if self.st == "play":
            if d > META_ZASIEG:
                txt(scr, "ZAWRÓĆ DO MUFLONA!" if self.muflon else "ZAWRÓĆ DO SCHRONISKA!", W / 2, 130, 24, ORANGE)
            elif d > -700 and abs(Y["v"]) >= META_PREDKOSC:
                txt(scr, "HAMUJ PRZY MUFLONIE!" if self.muflon else "HAMUJ PRZY SCHRONISKU!", W / 2, 130, 24, ORANGE)
