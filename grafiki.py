"""
YETI NA QUADZIE – grafiki z plików PNG

Gra szuka obrazków w folderze grafiki/ obok gry. Każdy brakujący obrazek
dalej rysuje kod, więc grafiki można dorzucać po jednej.

Pliki (PNG z przezroczystym tłem; mogą być większe, gra je zmniejszy):
    yeti.png            yeti na quadzie BEZ kół, płótno w proporcji 230×190,
                        ziemia pod środkiem quada w punkcie 110,150 (na płótnie 230×190)
    quad.png            (od 1.0.16, nieobowiązkowy) sam quad bez kół na tym samym płótnie; wtedy
                        yeti.png to sam yeti, a przy wywrotce yeti odlatuje osobno
    kolo.png            koło quada, kwadrat (np. 64×64); gra je obraca
    owca.png            owca patrząca w lewo          (w grze 72×70)
    baran.png           baran z rogami, patrzy w lewo (w grze 122×119)
    cepr.png            cepr na sankach, jedzie w lewo (w grze 90×90)
    kozica.png          kozica, patrzy w lewo         (w grze 80×80)
    oscypek.png         oscypek                       (w grze 50×24)
    zloty_oscypek.png   złoty oscypek                 (w grze 50×24)
    swierk.png          świerk                        (w grze 70×110)
    schronisko.png      schronisko                    (w grze 220×150)
    niebo.png           tło nieba                     (960×540)
    gory.png            góry w tle, zapętlane w poziomie (plik 3120×500, w grze 1560×250);
                        lewa i prawa krawędź muszą do siebie pasować, dół = linia gór
    snieg.png           kafelek śniegu na terenie, musi się kafelkować (plik 256×256, w grze 160×160)
Dla wszystkich poza yeti „ziemia” to środek dolnej krawędzi obrazka.
"""
import math
import os
import sys

import pygame

if getattr(sys, "frozen", False):
    KATALOG = os.path.dirname(os.path.abspath(sys.executable))
else:
    KATALOG = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(KATALOG, "grafiki")

# nazwa: (szerokość, wysokość) w grze
ROZMIARY = {
    "owca": (72, 70), "baran": (122, 119), "cepr": (90, 90), "kozica": (80, 80),
    "oscypek": (50, 24), "zloty_oscypek": (50, 24), "swierk": (70, 110), "schronisko": (220, 150),
    "niebo": (960, 540), "yeti": (230, 190), "quad": (230, 190), "kolo": (32, 32),
    "gory": (1560, 250), "snieg": (160, 160),
}
_cache = {}


def wczytaj(nazwa):
    """Obrazek przeskalowany do rozmiaru z gry albo None, gdy pliku nie ma."""
    if nazwa in _cache:
        return _cache[nazwa]
    img = None
    sciezka = os.path.join(FOLDER, nazwa + ".png")
    if os.path.exists(sciezka):
        try:
            img = pygame.image.load(sciezka)
            if pygame.display.get_surface() is not None:
                img = img.convert_alpha()
            w, h = ROZMIARY[nazwa]
            if nazwa not in ("yeti", "quad", "niebo", "kolo", "snieg"):            # zachowaj proporcje, dopasuj wysokość
                w = max(1, round(img.get_width() * h / img.get_height()))
            img = pygame.transform.smoothscale(img, (w, h))
        except Exception as e:
            print("Nie mogę wczytać %s: %s" % (sciezka, e))
            img = None
    _cache[nazwa] = img
    return img


def sprite(nazwa):
    """(obrazek, punkt ziemi) dla obiektów stojących, albo None."""
    img = wczytaj(nazwa)
    if img is None:
        return None
    return img, (img.get_width() / 2, img.get_height())


def podmien_yeti(yq):
    """Jeśli jest yeti.png, zastępuje rysowanego kodem yetiego na quadzie.

    1.0.16: quad.png (sam quad bez kół) + yeti.png (sam yeti) na tym samym płótnie 230×190
    pozwalają na wywrotkę, w której yeti odlatuje od quada. Bez quad.png yeti.png to yeti razem
    z quadem (jak dotąd), a przy wywrotce odlatuje yeti rysowany kodem."""
    cialo = wczytaj("yeti")
    if cialo is None:
        return
    quad = wczytaj("quad")
    kolo = wczytaj("kolo")
    stary = yq.yeti_surface

    def kola(s, wh, t, v):
        if kolo is None:                                   # koła rysowane kodem: z oryginalnego yetiego
            org_img, _ = stary(wh, t, v, "quad")
            for wx in (-30, 32):
                r = pygame.Rect(110 + wx - 20, 150 - 40, 40, 40)
                s.blit(org_img, r, r)
        else:
            for wx in (-30, 32):
                k = pygame.transform.rotate(kolo, -math.degrees(wh))
                s.blit(k, k.get_rect(center=(110 + wx, 150 - 16)))

    def yeti_surface(wh, t, v, czesc=None):
        if czesc == "yeti":                                # wywrotka: sam yeti
            if quad is None:
                return stary(wh, t, v, "yeti")
            return cialo, (110, 150)
        s = pygame.Surface((230, 190), pygame.SRCALPHA)
        kola(s, wh, t, v)
        if quad is not None:
            s.blit(quad, (0, 0))
            if czesc != "quad":
                s.blit(cialo, (0, 0))
        elif czesc != "quad":
            s.blit(cialo, (0, 0))
        else:                                              # sam quad bez quad.png: rysowany kodem
            return stary(wh, t, v, "quad")
        return s, (110, 150)

    yq.yeti_surface = yeti_surface


def lista():
    """Które grafiki są w folderze (do komunikatu w konsoli)."""
    return [n for n in ROZMIARY if wczytaj(n) is not None]


# ---------------------------------------------------------------- czcionka gry
CZCIONKA = "TitanOne-Regular.ttf"   # licencja SIL OFL (czcionki/OFL_TitanOne.txt), można dołączać do gry
SKALA_CZCIONKI = .9                 # Titan One jest szersza od Impacta: rozmiary z kodu × 0,9


def sciezka_czcionki():
    """czcionki/ obok gry albo wewnątrz .exe (PyInstaller --add-data)."""
    for baza in (KATALOG, getattr(sys, "_MEIPASS", None)):
        if baza:
            p = os.path.join(baza, "czcionki", CZCIONKA)
            if os.path.exists(p):
                return p
    return None


def ustaw_czcionke():
    """Podmienia czcionkę systemową (Impact/Arial) na Titan One we wszystkich napisach gry i edytora."""
    import yeti_na_quadzie as yq
    p = sciezka_czcionki()
    if p is None or getattr(yq.font, "titan", False):
        return

    def font(sz):
        if sz not in yq.FONTS:
            try:
                yq.FONTS[sz] = pygame.font.Font(p, max(6, round(sz * SKALA_CZCIONKI)))
            except Exception:
                yq.FONTS[sz] = pygame.font.SysFont("impact,arialblack,dejavusans,arial", sz)
        return yq.FONTS[sz]
    font.titan = True
    yq.FONTS.clear()
    yq.font = font


ustaw_czcionke()
