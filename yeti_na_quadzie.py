#!/usr/bin/env python3
"""
YETI NA QUADZIE – wersja w Pythonie (Pygame)
Hołd dla starych gier flash, takich jak „Śnieżny Wyścig”.

Instalacja i uruchomienie:
    pip install pygame-ce        (albo: pip install pygame)
    python yeti_na_quadzie.py

Sterowanie:
    → / D      gaz
    ← / A      hamulec i wsteczny
    ↑ / W / Spacja   skok
    P          pauza
    M          wycisz dźwięk
    F          pełny ekran
    Esc        wyjście
"""
import array
import math
import os
import random
import sys

import pygame

import swieta

# ---------------------------------------------------------------- ustawienia
W, H = 960, 540          # rozmiar ekranu gry
FPS = 60
KROK = 1 / 60                      # stały krok fizyki: gra liczy się tak samo przy każdym FPS i odświeżaniu monitora
MAX_KROKOW = 15                    # najwyżej tyle kroków na klatkę (poniżej 4 FPS gra zwalnia zamiast skakać)


class Zegar:
    """Akumulator czasu: ile stałych kroków fizyki wykonać w tej klatce."""
    def __init__(self):
        self.zapas = 0.0

    def kroki(self, ms):
        self.zapas = min(self.zapas + ms / 1000, KROK * MAX_KROKOW)
        n = int(self.zapas / KROK + 1e-6)
        self.zapas -= n * KROK
        return n
# Parametry quada (gra z poziomami podmienia je profilem quada z garażu)
QUAD_BAZA = {"moc": 420, "moc_lod": 260, "hamulec": 750, "hamulec_lod": 180, "wsteczny": 260, "wsteczny_lod": 120,
             "przyczepnosc": 9.0, "przyczepnosc_lod": 9.0, "skok": 640}
COFANIE_MAX = 340         # najszybsze cofanie (34 km/h)
G = 1800                 # grawitacja (piksele / s²)
PUNKTY_ZA_LOT = True     # punkty za czas w powietrzu (poziomy z pliku je wyłączają)
OWCA_PKT, BARAN_PKT, OSCYPEK_PKT = 10, 25, 5      # 1.0.16: punkty podzielone przez 10
SERIA_MAX = 5            # mnożnik serii najwyżej x5
BIG_V = 600              # prędkość potrzebna na dużego pingwina (600 = 60 km/h)
MAXV = 950               # maksymalna prędkość quada

# kolory
O = (27, 42, 58)         # kolor konturów
NAVY = (18, 35, 58)
WHITE = (243, 247, 251)
RED = (232, 53, 43)
DRED = (196, 35, 27)
ORANGE = (255, 159, 28)
YEL = (255, 210, 63)
# Wygląd yetiego i quada (garaż podmienia te kolory)
WYGLAD = {"quad": RED, "quad_ciemny": DRED, "szalik": RED, "futro": WHITE, "futro_cien": (233, 241, 248),
          "twarz": (143, 179, 207), "proporczyk": None, "slad": None, "kask": False, "lancuchy": False}
ICE = (159, 230, 255)
ICE_TXT = (143, 224, 255)
PBLACK = (28, 35, 48)

REKORD_PLIK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "yeti_rekord.txt")


# ---------------------------------------------------------------- pomocnicze
def sm(t):
    """Płynne przejście 0..1 (smoothstep)."""
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def hash1(i):
    """Stała „losowa” liczba 0..1 dla danego i (do drzew i gór)."""
    s = math.sin(i * 127.1) * 43758.5453
    return s - math.floor(s)


def arcp(cx, cy, r, a0, a1, n=12):
    """Punkty na łuku okręgu."""
    return [(cx + math.cos(a0 + (a1 - a0) * i / n) * r,
             cy + math.sin(a0 + (a1 - a0) * i / n) * r) for i in range(n + 1)]


def ell(s, c, cx, cy, rx, ry, ol=True, w=3):
    """Elipsa z konturem – podstawa „flashowego” wyglądu."""
    r = pygame.Rect(int(cx - rx), int(cy - ry), max(1, int(rx * 2)), max(1, int(ry * 2)))
    pygame.draw.ellipse(s, c, r)
    if ol:
        pygame.draw.ellipse(s, O, r, w)


def poly(s, c, pts, ol=True, w=3):
    pygame.draw.polygon(s, c, pts)
    if ol:
        pygame.draw.polygon(s, O, pts, w)


def thick(s, c, p1, p2, w):
    """Gruba linia z zaokrąglonymi końcami."""
    pygame.draw.line(s, c, p1, p2, w)
    pygame.draw.circle(s, c, (int(p1[0]), int(p1[1])), w // 2)
    pygame.draw.circle(s, c, (int(p2[0]), int(p2[1])), w // 2)


def rrect(s, c, x, y, w, h, r, ol=True, olw=3):
    rect = pygame.Rect(int(x), int(y), int(w), int(h))
    pygame.draw.rect(s, c, rect, border_radius=r)
    if ol:
        pygame.draw.rect(s, O, rect, olw, border_radius=r)


def blit_rot(dst, surf, ang, org, pos):
    """Obraca obrazek wokół punktu `org` (w obrazku) i stawia ten punkt w `pos`."""
    w, h = surf.get_size()
    vx, vy = org[0] - w / 2, org[1] - h / 2
    c, s = math.cos(ang), math.sin(ang)
    rx, ry = vx * c - vy * s, vx * s + vy * c
    r = pygame.transform.rotate(surf, -math.degrees(ang))
    dst.blit(r, r.get_rect(center=(int(pos[0] - rx), int(pos[1] - ry))))


FONTS = {}


def font(sz):
    if sz not in FONTS:
        FONTS[sz] = pygame.font.SysFont("impact,arialblack,dejavusans,arial", sz, bold=False)
    return FONTS[sz]


_NAPISY = {}                       # gotowe napisy z konturem: (tekst, rozmiar, kolor) -> obrazek


def napis(s, sz, col):
    """Napis z konturem jako jeden obrazek (z pamięci, żeby nie renderować co klatkę)."""
    k = (s, sz, tuple(col))
    img = _NAPISY.get(k)
    if img is None:
        if len(_NAPISY) > 600:
            _NAPISY.clear()
        f = font(sz)
        przod = f.render(s, True, col)
        ol = f.render(s, True, NAVY)
        d = max(2, sz // 12)
        w, h = przod.get_size()
        img = pygame.Surface((w + 2 * d, h + 2 * d), pygame.SRCALPHA)
        for dx, dy in ((-d, 0), (d, 0), (0, -d), (0, d), (-d, -d), (d, d), (-d, d), (d, -d)):
            img.blit(ol, (d + dx, d + dy))
        img.blit(przod, (d, d))
        _NAPISY[k] = img
    return img


def txt(dst, s, x, y, sz, col=(255, 255, 255), al="c"):
    """Napis z grubym konturem jak w grach flash."""
    img = napis(s, sz, col)
    d = max(2, sz // 12)
    w, h = img.get_width() - 2 * d, img.get_height() - 2 * d
    if al == "c":
        x -= w / 2
    elif al == "r":
        x -= w
    y -= h / 2
    dst.blit(img, (x - d, y - d))


# ---------------------------------------------------------------- dźwięki (generowane, bez plików)
class Sounds:
    def __init__(self):
        self.ok = False
        self.muted = False
        self.s = {}
        try:
            init = pygame.mixer.get_init()
            if not init:
                return
            self.sr, _, self.ch = init
            self.s = {
                "jump": self.make(300, 600, .15, "tri"),
                "land": self.make(120, 0, .10, "tri"),
                "hit": self.make(420, 140, .18, "sq"),
                "bighit": self.make(180, 60, .25, "sq"),
                "ouch": self.make(110, 50, .40, "saw"),
                "fish": self.make(880, 1320, .12, "sq", .25),
                "win": self.make(523, 784, .45, "sq"),
            }
            self.ok = True
        except Exception:
            self.ok = False

    def make(self, f0, f1, dur, wave, vol=.3):
        n = int(self.sr * dur)
        a = array.array("h")
        ph = 0.0
        for i in range(n):
            t = i / n
            f = f0 * (f1 / f0) ** t if f1 else f0
            ph += f / self.sr
            p = ph % 1
            if wave == "sq":
                v = 1 if p < .5 else -1
            elif wave == "tri":
                v = 4 * abs(p - .5) - 1
            else:
                v = 2 * p - 1
            smp = int(v * (1 - t) ** 2 * vol * 32767)
            for _ in range(self.ch):
                a.append(smp)
        return pygame.mixer.Sound(buffer=a.tobytes())

    def play(self, name):
        if self.ok and not self.muted and name in self.s:
            self.s[name].play()


# ---------------------------------------------------------------- obrazki rysowane kodem
BRUD = None                        # 1.0.16: (kolor, ile 0..1, "snieg"/"bloto") – oklejone koła; ustawia poziom na czas rysowania


def _brud_na_kole(s, cx, cy, rk, wh):
    kol, ile, typ = BRUD
    n = 3 + int(9 * ile)
    for k in range(n):                                     # grudy na oponie (kręcą się z kołem)
        an = wh + k * 6.283 / n + (k % 3) * .4
        rr = 3 + (k * 7 % 3) + 2 * ile
        pc = (cx + math.cos(an) * (rk - 2), cy + math.sin(an) * (rk - 2))
        pygame.draw.circle(s, kol, pc, rr)
        if typ == "snieg":                                  # biały na białym: cienki niebieskawy kontur
            pygame.draw.circle(s, (150, 178, 205), pc, rr, 1)
    if typ == "snieg" and ile > .35:                        # czapa śniegu na górze koła
        r_ = int(rk * (.5 + .5 * ile))
        pygame.draw.ellipse(s, kol, (cx - r_, cy - rk - 3, 2 * r_, 9))
    elif typ == "bloto" and ile > .5:                       # zaschnięte błoto w środku
        pygame.draw.circle(s, kol, (cx + 2, cy + 2), 5)


def yeti_surface(wh, t, v, czesc=None):
    """Yeti na quadzie. Punkt (0,0) = ziemia pod środkiem quada.

    czesc="quad" rysuje sam quad, czesc="yeti" samego yetiego (do wywrotki)."""
    s = pygame.Surface((230, 190), pygame.SRCALPHA)
    ox, oy = 110, 150

    def P(x, y):
        return (ox + x, oy + y)

    if czesc == "yeti":
        _yeti_cialo(s, P, t, v)
        return s, (ox, oy)
    model = WYGLAD.get("model", "bura")                    # modele quadów (1.0.15): na razie dodatki do Bury
    rk = {"mamut": 19, "kozica": 14}.get(model, 16)        # promień koła
    for wx in (-30, 32):                                   # koła
        cx, cy = P(wx, -rk)
        ell(s, (42, 47, 54), cx, cy, rk, rk)
        if model == "mamut":                               # grube bieżniki
            for k in range(10):
                an = wh + k * .628
                pygame.draw.circle(s, (30, 33, 38), (cx + math.cos(an) * rk, cy + math.sin(an) * rk), 3)
        ell(s, (230, 190, 70) if model == "faraon" else (201, 211, 220), cx, cy, 7, 7)
        for k in range(3):
            an = wh + k * 2.094
            pygame.draw.line(s, O, (cx, cy), (cx + math.cos(an) * (rk - 3), cy + math.sin(an) * (rk - 3)), 3)
        if WYGLAD["lancuchy"]:                             # łańcuchy na oponie
            for k in range(8):
                an = wh + k * .785
                pygame.draw.line(s, (176, 182, 192), (cx + math.cos(an) * 10, cy + math.sin(an) * 10),
                                 (cx + math.cos(an + .3) * 17, cy + math.sin(an + .3) * 17), 3)
        if BRUD and BRUD[1] > .05:
            _brud_na_kole(s, cx, cy, rk, wh)
    for wx in (-30, 32):                                   # błotniki
        cx, cy = P(wx, -16)
        poly(s, WYGLAD["quad_ciemny"], arcp(cx, cy, 22, math.pi * 1.05, math.pi * 1.95) +
             arcp(cx, cy, 17, math.pi * 1.9, math.pi * 1.1))
    if model == "kozica":                                  # lekka rama z rurek
        poly(s, WYGLAD["quad"], [P(-50, -32), P(-38, -42), P(38, -42), P(52, -32), P(42, -26), P(-42, -26)])
        for a_, b_ in (((-30, -26), (-30, -14)), ((32, -26), (32, -14))):
            pygame.draw.line(s, (240, 140, 40), P(*a_), P(*b_), 4)          # sprężyny
    else:
        poly(s, WYGLAD["quad"], [P(-52, -30), P(-40, -44), P(40, -44), P(55, -31), P(44, -22), P(-44, -22)])
    if model == "halny":                                   # pasy wyścigowe i spoiler
        pygame.draw.line(s, (255, 255, 255), P(-40, -38), P(48, -38), 4)
        pygame.draw.line(s, O, P(-48, -40), P(-56, -58), 3)
        poly(s, WYGLAD["quad_ciemny"], [P(-70, -62), P(-44, -60), P(-46, -54), P(-70, -56)])
    elif model == "mamut":                                 # orurowanie z przodu i blachy
        pygame.draw.lines(s, (150, 156, 166), False, [P(50, -46), P(64, -40), P(62, -20), P(48, -18)], 5)
        rrect(s, (150, 156, 166), *P(-36, -36), 60, 8, 3)
    elif model == "faraon":                                # złoty pas i chłodnica z przodu
        pygame.draw.line(s, (240, 200, 70), P(-46, -32), P(50, -32), 4)
        rrect(s, (60, 64, 72), *P(42, -42), 12, 14, 3)
        for k in range(3):
            pygame.draw.line(s, (170, 176, 186), P(44, -39 + k * 4), P(52, -39 + k * 4), 1)
    ell(s, (255, 224, 102), *P(54, -35), 5, 5)            # lampa
    if WYGLAD["proporczyk"]:                               # proporczyk na tyczce z tyłu
        pygame.draw.line(s, O, P(-46, -42), P(-52, -112), 3)
        fl = math.sin(t * 16) * 3 - min(4, abs(v) / 200)
        poly(s, WYGLAD["proporczyk"], [P(-52, -112), P(-82, -104 + fl), P(-51, -94)])
    rrect(s, (43, 43, 51), *P(-34, -50), 40, 8, 4)        # siedzenie
    pygame.draw.line(s, O, P(30, -44), P(38, -66), 4)     # kierownica
    if czesc != "quad":
        _yeti_cialo(s, P, t, v)
    return s, (ox, oy)


def _yeti_cialo(s, P, t, v):
    fl = math.sin(t * 22) * 4                              # szalik powiewa
    ln = 14 + min(26, abs(v) / 30)
    poly(s, WYGLAD["szalik"], [P(-4, -84), P(-4 - ln, -84 + fl), P(-4 - ln, -76 + fl), P(-4, -76)])
    ell(s, WYGLAD["futro_cien"], *P(10, -36), 15, 7)       # noga
    ell(s, WYGLAD["futro"], *P(-8, -64), 24, 26)           # tułów
    for a, b in (((-30, -70), (-35, -74)), ((-31, -58), (-37, -59)), ((-18, -86), (-21, -92))):
        pygame.draw.line(s, O, P(*a), P(*b), 3)            # kępki futra
    rrect(s, WYGLAD["szalik"], *P(-14, -86), 30, 9, 4)     # szalik
    thick(s, O, P(0, -70), P(37, -64), 15)                 # ręka
    thick(s, WYGLAD["futro"], P(0, -70), P(37, -64), 9)
    ell(s, WYGLAD["futro"], *P(8, -100), 19, 18)           # głowa
    pygame.draw.lines(s, O, False, [P(0, -117), P(4, -126), P(9, -117)], 3)
    pygame.draw.lines(s, O, False, [P(10, -118), P(16, -125), P(18, -115)], 3)
    if WYGLAD["kask"]:                                     # kask
        poly(s, (250, 200, 40), arcp(*P(8, -102), 22, math.pi * 1.0, math.pi * 2.0, 14))
        pygame.draw.line(s, (232, 53, 43), P(8, -123), P(8, -103), 5)
        pygame.draw.line(s, O, P(-15, -102), P(31, -102), 4)
    elif swieta.jest():                                    # święta: czapka Mikołaja (zamiast kasku)
        swieta.czapka(s, *P(8, -101), 19)
    ell(s, WYGLAD["twarz"], *P(15, -97), 12, 11)           # twarz
    ell(s, (255, 255, 255), *P(12, -100), 4, 4.4)
    ell(s, (255, 255, 255), *P(21, -100), 4, 4.4)
    ell(s, (0, 0, 0), *P(13.5, -100), 2, 2, False)
    ell(s, (0, 0, 0), *P(22.5, -100), 2, 2, False)
    pygame.draw.line(s, O, P(8, -107), P(16, -105), 3)     # brwi
    pygame.draw.line(s, O, P(19, -105), P(26, -107), 3)
    poly(s, (255, 255, 255), arcp(*P(17, -93), 6, 0.1, math.pi - 0.1, 8))  # uśmiech


def peng_surface(big):
    """Pingwin. Duży ma żółty kask i czerwony szalik."""
    k = 1.7 if big else 1.0
    w, h = int(64 * k), int(80 * k)
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    ox, oy = w / 2, h - 8 * k

    def P(x, y):
        return (ox + x * k, oy + y * k)

    ell(s, ORANGE, *P(-6, 0), 7 * k, 3 * k)
    ell(s, ORANGE, *P(6, 0), 7 * k, 3 * k)
    ell(s, PBLACK, *P(0, -24), 15 * k, 24 * k)
    ell(s, (255, 255, 255), *P(-3, -21), 10 * k, 18 * k, False)
    ell(s, PBLACK, *P(11, -24), 4 * k, 11 * k)
    ell(s, (255, 255, 255), *P(-5, -36), 3.6 * k, 3.6 * k, False)
    ell(s, (0, 0, 0), *P(-6, -36), 1.8 * k, 1.8 * k, False)
    poly(s, ORANGE, [P(-12, -33), P(-23, -30), P(-12, -27)])
    if big:
        poly(s, YEL, arcp(*P(0, -41), 14 * k, math.pi, 2 * math.pi, 10))
        pygame.draw.line(s, O, P(-10, -40), P(-2, -38), 3)
        rrect(s, RED, *P(-14, -15), 28 * k, 5 * k, 2)
    return s, (ox, oy)


def fish_surface():
    s = pygame.Surface((50, 24), pygame.SRCALPHA)
    poly(s, ORANGE, [(37, 12), (47, 3), (47, 21)])
    ell(s, (255, 184, 77), 25, 12, 14, 8)
    ell(s, O, 19, 10, 2, 2, False)
    return s


def sky_surface():
    s = pygame.Surface((W, H))
    top, mid, bot = (26, 111, 181), (191, 231, 255), (232, 247, 255)
    for y in range(H):
        t = y / H
        if t < .65:
            a, b, u = top, mid, t / .65
        else:
            a, b, u = mid, bot, (t - .65) / .35
        pygame.draw.line(s, tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3)), (0, y), (W, y))
    return s


# ---------------------------------------------------------------- gra
class Game:
    def __init__(self):
        self.snd = Sounds()
        self.sky = sky_surface()
        self.peng_img = {False: peng_surface(False), True: peng_surface(True)}
        self.fish_img = fish_surface()
        self.best = self.load_best()
        self.st = "menu"
        self.lvl, self.score, self.lives = 1, 0, 3
        self.clock = 0.0
        self.flakes = [[random.uniform(0, W), random.uniform(0, H), random.uniform(1, 3.2),
                        random.uniform(30, 80)] for _ in range(70)]
        self.gas = self.brk = False
        self.gen()

    # ---- rekord
    def load_best(self):
        try:
            with open(REKORD_PLIK) as f:
                return int(f.read().strip() or 0)
        except Exception:
            return 0

    def save_best(self):
        if self.score > self.best:
            self.best = self.score
            try:
                with open(REKORD_PLIK, "w") as f:
                    f.write(str(self.best))
            except Exception:
                pass

    # ---- teren
    def ramp_h(self, x):
        for r in self.ramps:
            d = x - r["x"]
            if 0 <= d < r["w"]:
                return -r["h"] * (d / r["w"]) ** 2
        return 0

    def h(self, x):
        """Wysokość śniegu w punkcie x (im większe y, tym niżej na ekranie)."""
        P, L = self.P, self.L
        e = min(sm((x - 200) / 700), sm((L - x) / 700))
        return (390 + e * (P[0] * math.sin(x * .0021 + P[1]) + P[2] * math.sin(x * .0053 + P[3]) +
                           11 * math.sin(x * .012 + P[4])) + self.ramp_h(x))

    def slope(self, x):
        return (self.h_stok(x + 2) - self.h_stok(x - 2)) / 4

    def nad_przepascia(self, x):
        """Poziomy z pliku: czy x jest nad przepaścią (prototyp nie ma przepaści)."""
        return False

    def h_stok(self, x):
        """Wysokość do liczenia nachylenia i krzywizny (poziomy z pliku pomijają tu dno przepaści)."""
        return self.h(x)

    def is_ice(self, x):
        return any(a <= x <= b for a, b in self.ice)

    def gen(self):
        """Losuje nowy poziom."""
        R = random.uniform
        self.L = 9000 + self.lvl * 2500
        self.P = [R(30, 55), R(0, 6), R(18, 30), R(0, 6), R(0, 6)]
        self.ice, self.ramps, self.pens, self.fish = [], [], [], []
        L = self.L
        x = 900
        while x < L - 900:
            if random.random() < .5:
                w = R(300, 700)
                self.ice.append((x, x + w))
                x += w
            x += R(400, 900)
        x = 1500
        while x < L - 1000:
            self.ramps.append({"x": x, "w": R(150, 210), "h": R(45, 72)})
            x += R(1300, 2200)
        x = 800
        pb = min(.45, .12 + self.lvl * .06)
        while x < L - 450:
            if not any(r["x"] - 80 < x < r["x"] + r["w"] + 260 for r in self.ramps):
                self.pens.append({"x": x, "big": random.random() < pb, "st": 0, "ph": R(0, 6),
                                  "fx": 0, "fy": 0, "vx": 0, "vy": 0, "r": 0, "vr": 0})
            x += max(170, R(240, 560) - self.lvl * 12)
        x = 600
        while x < L - 300:
            self.fish.append({"x": x, "o": R(50, 130), "got": False})
            x += R(300, 700)
        self.Y = {"x": 170.0, "y": 0.0, "v": 0.0, "vy": 0.0, "air": False, "ang": 0.0, "wh": 0.0, "airT": 0.0}
        self.Y["y"] = self.h(self.Y["x"])
        self.time = 0.0
        self.combo, self.comboT = 0, 0.0
        self.pops, self.parts = [], []
        self.shake, self.inv, self.jq, self.camYs = 0.0, 0.0, 0.0, 0.0
        self.kills, self.last_bonus = 0, 0

    # ---- efekty
    def pop(self, t, x, y, c=(255, 255, 255)):
        self.pops.append({"t": t, "x": x, "y": y, "c": c, "life": 1.1})

    def burst(self, x, y, n, c, sp):
        for _ in range(n):
            self.parts.append({"x": x, "y": y, "vx": random.uniform(-1, 1) * sp,
                               "vy": random.uniform(-1.2, .2) * sp, "life": random.uniform(.4, .9),
                               "c": c, "r": random.uniform(2, 5)})

    def knock(self, p):
        """Pingwin leci w powietrze!"""
        Y = self.Y
        p["st"], p["fx"], p["fy"] = 1, p["x"], self.h(p["x"])
        p["vx"] = max(220, Y["v"]) * 1.1 + random.uniform(50, 220)
        p["vy"] = -random.uniform(450, 750) - (0 if p["big"] else 150)
        p["vr"] = random.uniform(8, 16) * random.choice((-1, 1))
        self.seria_owiec = (getattr(self, "seria_owiec", 0) if self.combo > 0 else 0) + 1   # same owce pod rząd
        self.combo += 1
        self.comboT = getattr(self, "seria_okno", 1.8)
        self.kills += 1
        pts = (BARAN_PKT if p["big"] else OWCA_PKT) * min(self.combo, SERIA_MAX)
        self.score += pts
        gy = self.h(p["x"])
        self.pop("+%d%s" % (pts, "  x%d" % min(self.combo, SERIA_MAX) if self.combo > 1 else ""), p["x"],
                 gy - (100 if p["big"] else 70), YEL if p["big"] else (255, 255, 255))
        self.burst(p["x"], gy - 30, 18 if p["big"] else 10, PBLACK, 260)
        self.burst(p["x"], gy - 20, 8, (255, 255, 255), 200)
        self.shake = 11 if p["big"] else 4
        self.snd.play("bighit" if p["big"] else "hit")

    # ---- logika jednej klatki
    def strata(self, x, y):
        """Utrata życia (poziomy z pliku dokładają tu kask i umiejętności yetiego)."""
        self.lives -= 1

    def update(self, dt):
        Y, h = self.Y, self.h
        self.time += dt
        self.comboT -= dt
        if self.comboT <= 0:
            self.combo = 0
        self.inv -= dt
        self.jq -= dt
        self.shake = max(0, self.shake - dt * 30)
        gas, brk, on_ice = self.gas, self.brk, self.is_ice(Y["x"])

        q = getattr(self, "quad", None) or QUAD_BAZA
        self.buksuje, self.naped = False, 0.0
        if not Y["air"]:
            s = self.slope(Y["x"])
            ca = 1 / math.sqrt(1 + s * s)
            a = G * s * ca * .55                        # z górki przyspiesza, pod górkę hamuje
            if gas:
                moc = q["moc_lod"] if on_ice else q["moc"]
                chwyt = (q["przyczepnosc_lod"] if on_ice else q["przyczepnosc"]) * G * ca   # więcej koła nie przeniosą
                if not on_ice:                          # na płaskim śnieg trzyma; przyczepność liczy się pod górę
                    chwyt += G * max(0, q.get("chwyt_plasko", 0) - q.get("chwyt_spadek", 3) * max(0, -s) * ca)
                self.naped = min(moc, chwyt) + max(0, moc - chwyt) * q.get("buksowanie", 0)   # buksujące koła też trochę pchają
                self.buksuje = moc > chwyt
                a += self.naped
            if brk:
                if Y["v"] > 0:
                    a -= q["hamulec_lod"] if on_ice else q["hamulec"]
                else:
                    a -= q["wsteczny_lod"] if on_ice else q["wsteczny"]
            a -= Y["v"] * (.12 if on_ice else .6)        # tarcie: na lodzie małe
            Y["v"] = max(-(COFANIE_MAX if brk else 220), min(MAXV, Y["v"] + a * dt))   # szybko tylko na wstecznym
            if not gas and not brk and abs(Y["v"]) < 8:
                Y["v"] = 0
            x0 = Y["x"]
            h0 = h(x0)
            Y["x"] = max(60, Y["x"] + Y["v"] * ca * dt)
            if Y["x"] == 60 and Y["v"] < 0:
                Y["v"] = 0
            h1 = h(Y["x"])
            Y["y"] = h1
            Y["ang"] += (math.atan(s) - Y["ang"]) * min(1, dt * 18)
            hs = self.h_stok
            c = (hs(Y["x"] + 20) - 2 * hs(Y["x"]) + hs(Y["x"] - 20)) / 400   # krzywizna terenu (bez dna przepaści)
            if h1 - h0 > 10 and self.nad_przepascia(Y["x"]):        # ten krok wjechał nad przepaść:
                Y["y"] = h0                                         # lot (i skok) zaczyna się z wysokości krawędzi, nie z dna
            if self.jq > 0:                                         # skok
                Y["air"], Y["vy"], self.jq = True, Y["v"] * s - q["skok"], 0
                self.snd.play("jump")
            elif h1 - h0 > 10 and Y["v"] > 0:                       # koniec skoczni
                Y["air"], Y["vy"] = True, Y["v"] * (h0 - h(x0 - 4)) / 4
            elif Y["v"] ** 2 * c > G:                               # wybicie z górki
                Y["air"], Y["vy"] = True, Y["v"] * s
            if Y["air"]:
                Y["airT"] = 0
            if abs(Y["v"]) > 250 and random.random() < dt * 40:     # spod kół leci śnieg
                self.parts.append({"x": Y["x"] - 40, "y": Y["y"] - 4, "vx": -Y["v"] * .3 + random.uniform(-40, 40),
                                   "vy": -random.uniform(80, 220), "life": .5,
                                   "c": (216, 246, 255) if on_ice else (255, 255, 255), "r": random.uniform(2, 5)})
        else:
            Y["airT"] += dt
            Y["vy"] += G * dt
            Y["x"] += Y["v"] * dt
            Y["y"] += Y["vy"] * dt
            if gas:
                Y["v"] = min(MAXV, Y["v"] + 60 * dt)
            ta = math.atan2(Y["vy"], max(250, abs(Y["v"]))) * .6
            Y["ang"] += (ta - Y["ang"]) * min(1, dt * 4)
            g = h(Y["x"])
            if Y["y"] >= g:                                         # lądowanie
                Y["y"], Y["air"], Y["vy"] = g, False, 0
                self.burst(Y["x"], g, 10, (255, 255, 255), 180)
                self.snd.play("land")
                if Y["airT"] > .5 and PUNKTY_ZA_LOT:
                    b = round(Y["airT"] * 10) * 2
                    self.score += b
                    self.pop("Skok! +%d" % b, Y["x"], g - 130, ICE_TXT)

        if gas and random.random() < dt * 30:                       # dym z rury
            self.parts.append({"x": Y["x"] - 50, "y": Y["y"] - 30, "vx": -60 - random.uniform(0, 40),
                               "vy": -random.uniform(10, 40), "life": .6, "c": (120, 130, 145), "r": random.uniform(4, 8)})
        Y["wh"] += Y["v"] * dt / 16

        for p in self.pens:
            if p["st"] == 0:
                d = p["x"] - Y["x"]
                if -35 < d < 55 and self.inv <= 0:
                    ph = 80 if p["big"] else 48
                    gy = h(p["x"])
                    if gy - Y["y"] < ph * .85:                      # zderzenie
                        if not p["big"] or Y["v"] >= getattr(self, "baran_v", BIG_V):
                            self.knock(p)
                        else:                                       # za wolno na dużego!
                            self.strata(p["x"], gy - 190)
                            self.inv, Y["v"], self.shake, self.combo = 1.6, -160, 14, 0
                            p.update(st=1, fx=p["x"], fy=gy, vx=380, vy=-520, vr=4)
                            self.pop("Za wolno!", p["x"], gy - 130, (255, 107, 94))
                            self.snd.play("ouch")
                            if self.lives <= 0 and self.st == "play":
                                self.st = "over"
                                self.save_best()
                                return
            elif p["st"] == 1:
                p["vy"] += G * dt
                p["fx"] += p["vx"] * dt
                p["fy"] += p["vy"] * dt
                p["r"] += p["vr"] * dt
                if p["fy"] > h(p["fx"]) + 400:
                    p["st"] = 2

        for f in self.fish:
            if not f["got"]:
                fy = h(f["x"]) - f["o"]
                if abs(f["x"] - Y["x"] - 10) < 40 and abs(fy - (Y["y"] - 60)) < 50:
                    f["got"] = True
                    self.score += OSCYPEK_PKT
                    self.pop("+%d" % OSCYPEK_PKT, f["x"], fy - 30, ORANGE)
                    self.snd.play("fish")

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

        if Y["x"] >= self.L - 110:                                   # meta!
            self.last_bonus = max(0, round(self.L / 330 - self.time)) * 2
            self.score += self.last_bonus
            self.st = "done"
            self.save_best()
            self.snd.play("win")

    def tick(self, dt):
        self.clock += dt
        if self.st == "play":
            self.update(dt)
        t_y = min(0, self.Y["y"] - 170)
        self.camYs += (t_y - self.camYs) * min(1, dt * 5)
        drift = (self.Y["v"] if self.st == "play" else 40) * .25 + 20
        for f in self.flakes:
            f[1] += f[3] * dt
            f[0] -= drift * dt * f[2] / 2
            if f[1] > H:
                f[1] = -5
            if f[0] < -5:
                f[0] = W + 5
            if f[0] > W + 5:
                f[0] = -5

    # ---- sterowanie
    def advance(self):
        if self.st in ("menu", "over"):
            self.lvl, self.score, self.lives = 1, 0, 3
            self.gen()
            self.st = "play"
        elif self.st == "done":
            self.lvl += 1
            self.gen()
            self.st = "play"
        elif self.st == "pause":
            self.st = "play"
        self.jq = 0

    # ---- rysowanie
    def draw_back(self, scr, cam):
        scr.blit(self.sky, (0, 0))
        pygame.draw.circle(scr, (231, 236, 228), (780, 95), 70)
        pygame.draw.circle(scr, (255, 248, 214), (780, 95), 44)
        m = cam * .15
        gory = getattr(self, "gory_img", None)
        if gory is not None:                                         # góry z pliku grafiki/gory.png, zapętlone
            gw = gory.get_width()
            b = 360 - self.camYs * .1
            x = -(m % gw)
            while x < W:
                scr.blit(gory, (x, b - gory.get_height()))
                x += gw
        i0 = math.floor(m / 260) - 1
        for i in (range(i0, i0 + 6) if gory is None else ()):        # góry w tle
            x, ph, b = i * 260 - m, 120 + hash1(i) * 110, 360 - self.camYs * .1
            pygame.draw.polygon(scr, (111, 159, 202), [(x - 170, b), (x, b - ph), (x + 170, b)])
            pygame.draw.polygon(scr, (244, 251, 255), [(x - 46, b - ph * .73), (x, b - ph), (x + 46, b - ph * .73),
                                                        (x + 18, b - ph * .8), (x, b - ph * .7), (x - 16, b - ph * .8)])
        k = cam * .4

        def mh(wx):
            return 330 + 28 * math.sin(wx * .006) + 18 * math.sin(wx * .013 + 1) - self.camYs * .3
        pygame.draw.polygon(scr, (169, 211, 238), [(0, H)] + [(x, mh(x + k)) for x in range(0, W + 1, 10)] + [(W, H)])
        t0 = math.floor(k / 90) - 1
        for i in range(t0, t0 + 14):                                 # choinki
            if hash1(i + 7) < .45:
                continue
            wx = i * 90
            x, y, s = wx - k, mh(wx) + 4, 18 + hash1(i) * 22
            for j in range(3):
                pygame.draw.polygon(scr, (47, 107, 115), [(x - s * (.9 - j * .2), y - j * s * .55),
                                                          (x, y - s * (1.2 + j * .5)), (x + s * (.9 - j * .2), y - j * s * .55)])
            pygame.draw.polygon(scr, (244, 251, 255), [(x - s * .35, y - s * 1.7), (x, y - s * 2.2), (x + s * .35, y - s * 1.7)])

    def sp(self, x, y):
        """Świat -> ekran."""
        return (x - self.cam + self.shx, y - self.camYs + self.shy)

    def draw_ground(self, scr):
        h, cam = self.h, self.cam
        a, b = cam - 20, cam + W + 20
        xs = [a + i * 8 for i in range(int((b - a) / 8) + 2)]
        top = [self.sp(x, h(x)) for x in xs]
        # wielokąty przycięte do ekranu: teren daleko pod/nad kadrem (np. dolina pod chmurami)
        # bez przycięcia wypełniał tysiące pikseli w pionie i dławił FPS (dziennik 1.0.15: 15 FPS w Chmurach)
        gora = [(px, min(max(py, -10), H + 10)) for px, py in top]
        pygame.draw.polygon(scr, (250, 253, 255), gora + [(top[-1][0], H + 10), (top[0][0], H + 10)])
        low = [(px, min(max(py + 70, -10), H + 10)) for px, py in top]
        if getattr(self, "snieg_img", None) is not None:             # śnieg z pliku grafiki/snieg.png
            self.draw_tekstura_sniegu(scr, top)
        else:
            pygame.draw.polygon(scr, (210, 228, 242), low + [(low[-1][0], H + 10), (low[0][0], H + 10)])
        for z0, z1 in self.ice:                                      # lód
            if z1 < a or z0 > b:
                continue
            s, e = max(a, z0), min(b, z1)
            zs = [s + i * 8 for i in range(int((e - s) / 8) + 1)] + [e]
            up = [self.sp(x, h(x)) for x in zs]
            dn = [self.sp(x, h(x) + 22) for x in reversed(zs)]
            if len(up) > 1:
                pygame.draw.polygon(scr, ICE, up + dn)
                x = s + 10
                while x < e - 40:
                    pygame.draw.line(scr, (233, 251, 255), self.sp(x, h(x) + 7), self.sp(x + 30, h(x + 30) + 7), 3)
                    x += 70
        pygame.draw.lines(scr, (43, 74, 102), False, top, 4)
        for r in self.ramps:                                         # tyczki na skoczniach
            x = r["x"] + r["w"] - 2
            if a < x < b:
                y = h(x - 3)
                for j in range(5):
                    px, py = self.sp(x - 4, y - 60 + j * 12)
                    pygame.draw.rect(scr, (255, 255, 255) if j % 2 else RED, (px, py, 8, 12))
                px, py = self.sp(x - 4, y - 60)
                pygame.draw.rect(scr, O, (px, py, 8, 60), 2)

    def draw_tekstura_sniegu(self, scr, top):
        """Kafelki śniegu pod linią terenu (przewijają się razem ze światem)."""
        t = self.snieg_img
        tw, th = t.get_size()
        sw, sh = scr.get_size()
        kafle = getattr(self, "_kafle", None)
        if kafle is None or kafle.get_size() != (sw + tw, sh + th):    # raz: płótno wyłożone kafelkami
            kafle = pygame.Surface((sw + tw, sh + th), pygame.SRCALPHA)
            for yy in range(0, sh + th, th):
                for xx in range(0, sw + tw, tw):
                    kafle.blit(t, (xx, yy))
            self._kafle = kafle
            self._snieg_kl = pygame.Surface((sw, sh), pygame.SRCALPHA)
        kl = self._snieg_kl
        ox = int(self.cam - self.shx) % tw
        oy = int(self.camYs - self.shy) % th
        kl.blit(kafle, (0, 0), (ox, oy, sw, sh))
        top = [(px, min(max(py, -10), sh + 10)) for px, py in top]          # przycięte do ekranu (FPS)
        pygame.draw.polygon(kl, (0, 0, 0, 0), top + [(top[-1][0], -10), (top[0][0], -10)])   # nad terenem pusto
        scr.blit(kl, (0, 0))

    def draw_igloo(self, scr, x, end):
        cx, cy = self.sp(x, self.h(x))
        dome = arcp(cx, cy, 92, math.pi, 2 * math.pi, 24)
        poly(scr, (244, 251, 255), dome, w=4)
        for j in range(1, 4):
            yy = -j * 23
            w = math.sqrt(92 * 92 - yy * yy)
            pygame.draw.line(scr, (159, 195, 227), (cx - w + 4, cy + yy), (cx + w - 4, cy + yy), 2)
        dx = -40 if end else 40
        poly(scr, (22, 50, 79), arcp(cx + dx, cy, 30, math.pi, 2 * math.pi, 12), w=4)
        if end:
            pygame.draw.rect(scr, O, (cx - 3, cy - 160, 5, 72))
            poly(scr, RED, [(cx + 2, cy - 160), (cx + 62, cy - 146), (cx + 2, cy - 130)])
            txt(scr, "META", cx + 28, cy - 188, 26, YEL)

    def draw(self, scr):
        Y = self.Y
        self.cam = Y["x"] - 280
        self.shx = random.uniform(-self.shake, self.shake) if self.shake > 0 else 0
        self.shy = random.uniform(-self.shake, self.shake) if self.shake > 0 else 0
        self.draw_back(scr, self.cam)
        self.draw_ground(scr)
        self.draw_igloo(scr, 70, False)
        self.draw_igloo(scr, self.L, True)
        for f in self.fish:
            if not f["got"]:
                px, py = self.sp(f["x"], self.h(f["x"]) - f["o"] + math.sin(self.clock * 4 + f["x"]) * 6)
                if -60 < px < W + 60:
                    scr.blit(self.fish_img, (px - 25, py - 12))
        for p in self.pens:
            if p["st"] == 2:
                continue
            img, org = self.peng_img[p["big"]]
            k = 1.7 if p["big"] else 1.0
            if p["st"] == 1:
                pos = self.sp(p["fx"], p["fy"] - 24 * k)
                blit_rot(scr, img, p["r"], (org[0], org[1] - 24 * k), pos)
            else:
                pos = self.sp(p["x"], self.h(p["x"]))
                if -100 < pos[0] < W + 100:
                    blit_rot(scr, img, math.sin(self.clock * 4 + p["ph"]) * .08, org, pos)
        for q in self.parts:
            r = max(1, int(q["r"] * min(1, q["life"] * 2)))
            pygame.draw.circle(scr, q["c"], [int(v) for v in self.sp(q["x"], q["y"])], r)
        if not (self.inv > 0 and int(self.clock * 14) % 2):
            img, org = yeti_surface(Y["wh"], self.clock, Y["v"])
            blit_rot(scr, img, Y["ang"], org, self.sp(Y["x"], Y["y"]))
        for q in self.pops:
            px, py = self.sp(q["x"], q["y"])
            txt(scr, q["t"], px, py, 24, q["c"])
        for f in self.flakes:
            pygame.draw.circle(scr, (240, 248, 255), (int(f[0]), int(f[1])), max(1, int(f[2])))
        if self.st != "menu":
            self.hud(scr)
        blink = (255, 255, 255) if int(self.clock * 2) % 2 else ORANGE
        if self.st == "menu":
            self.panel(scr, [("YETI NA QUADZIE", -92, 56, (255, 255, 255)),
                             ("Dojedź do igloo i taranuj pingwiny!", -30, 22, ICE_TXT),
                             ("Wielkie pingwiny w kaskach tylko przy 60 km/h", 8, 18, YEL),
                             ("albo przeskocz nad nimi", 34, 18, YEL),
                             ("KLIKNIJ LUB WCIŚNIJ SPACJĘ", 90, 28, blink),
                             ("Rekord: %d" % self.best, 130, 16, (159, 195, 227))])
        elif self.st == "done":
            self.panel(scr, [("IGLOO OSIĄGNIĘTE!", -100, 46, YEL),
                             ("Rozjechane pingwiny: %d" % self.kills, -38, 24, (255, 255, 255)),
                             ("Czas: %.1f s" % self.time, -4, 24, (255, 255, 255)),
                             ("Bonus za czas: +%d" % self.last_bonus, 30, 24, ICE_TXT),
                             ("Punkty: %d" % self.score, 70, 28, (255, 255, 255)),
                             ("SPACJA LUB KLIK: POZIOM %d" % (self.lvl + 1), 118, 22, blink)])
        elif self.st == "over":
            self.panel(scr, [("KONIEC GRY", -90, 56, (255, 107, 94)),
                             ("Punkty: %d" % self.score, -20, 30, (255, 255, 255)),
                             ("Rekord: %d" % self.best, 20, 24, YEL),
                             ("Dotarłeś do poziomu %d" % self.lvl, 54, 20, (159, 195, 227)),
                             ("SPACJA LUB KLIK: JESZCZE RAZ", 110, 24, blink)])
        elif self.st == "pause":
            self.panel(scr, [("PAUZA", -30, 60, (255, 255, 255)),
                             ("P, spacja lub klik: graj dalej", 40, 22, ICE_TXT)])

    def heart(self, scr, x, y, on):
        c = RED if on else (40, 60, 90)
        for col, gr in ((NAVY, 2), (c, 0)):
            pygame.draw.circle(scr, col, (x - 5, y - 3), 6 + gr)
            pygame.draw.circle(scr, col, (x + 5, y - 3), 6 + gr)
            pygame.draw.polygon(scr, col, [(x - 11 - gr, y - 1), (x + 11 + gr, y - 1), (x, y + 10 + gr)])

    def hud(self, scr):
        Y = self.Y
        txt(scr, "PUNKTY %06d" % self.score, 20, 30, 26, (255, 255, 255), "l")
        for i in range(3):
            self.heart(scr, 32 + i * 32, 66, i < self.lives)
        txt(scr, "POZIOM %d" % self.lvl, W - 20, 30, 26, YEL, "r")
        bx = W / 2 - 180                                             # pasek postępu
        pr = max(0, min(1, (Y["x"] - 170) / (self.L - 280)))
        rrect(scr, (40, 62, 92), bx, 20, 360, 14, 7, olw=3)
        rrect(scr, ICE_TXT, bx, 20, max(14, 360 * pr), 14, 7, ol=False)
        ell(scr, WHITE, bx + 360 * pr, 27, 9, 9)
        poly(scr, (255, 255, 255), arcp(bx + 372, 34, 12, math.pi, 2 * math.pi, 10))
        cx, cy, R = W - 96, H - 26, 64                               # prędkościomierz
        kmh = round(abs(Y["v"]) / 10)
        poly(scr, (18, 35, 58), arcp(cx, cy, R, math.pi, 2 * math.pi, 20), w=4)
        pygame.draw.lines(scr, (95, 135, 173), False, arcp(cx, cy, R - 12, math.pi, math.pi * 1.6, 12), 9)
        pygame.draw.lines(scr, RED, False, arcp(cx, cy, R - 12, math.pi * 1.6, math.pi * 1.95, 8), 9)
        an = math.pi + min(1, kmh / 95) * math.pi * .95
        fast = kmh >= 60
        pygame.draw.line(scr, YEL if fast else (255, 255, 255), (cx, cy),
                         (cx + math.cos(an) * (R - 8), cy + math.sin(an) * (R - 8)), 4)
        txt(scr, "%d km/h" % kmh, cx, cy - 20, 18, YEL if fast else (255, 255, 255))
        if fast:
            txt(scr, "ROZPĘD!", cx, cy - R - 14, 20, YEL)
        if self.combo > 1:
            txt(scr, "SERIA x%d" % self.combo, 20, 104, 22, ORANGE, "l")
        if self.is_ice(Y["x"]) and not Y["air"]:
            txt(scr, "LÓD!", W / 2, 62, 20, ICE_TXT)

    def panel(self, scr, lines):
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((8, 22, 43, 140))
        scr.blit(ov, (0, 0))
        r = pygame.Rect(W // 2 - 300, H // 2 - 160, 600, 320)
        pygame.draw.rect(scr, (22, 60, 102), r, border_radius=22)
        pygame.draw.rect(scr, (8, 22, 43), r, 5, border_radius=22)
        pygame.draw.rect(scr, (79, 134, 189), r.inflate(-24, -24), 2, border_radius=16)
        for t, dy, sz, col in lines:
            txt(scr, t, W / 2, H / 2 + dy, sz, col)


# ---------------------------------------------------------------- pętla główna
def main():
    pygame.mixer.pre_init(22050, -16, 1, 512)
    pygame.init()
    scr = pygame.display.set_mode((W, H), pygame.SCALED | pygame.RESIZABLE)
    pygame.display.set_caption("Yeti na Quadzie")
    clock = pygame.time.Clock()
    g = Game()
    focus_lost = getattr(pygame, "WINDOWFOCUSLOST", None)

    while True:
        dt = min(1 / 30, clock.tick(FPS) / 1000)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif focus_lost is not None and e.type == focus_lost and g.st == "play":
                g.st = "pause"
            elif e.type == pygame.MOUSEBUTTONDOWN and g.st != "play":
                g.advance()
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()
                elif e.key == pygame.K_p:
                    if g.st == "play":
                        g.st = "pause"
                    elif g.st == "pause":
                        g.st = "play"
                elif e.key == pygame.K_m:
                    g.snd.muted = not g.snd.muted
                elif e.key == pygame.K_f:
                    pygame.display.toggle_fullscreen()
                elif e.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_UP, pygame.K_w):
                    if g.st != "play":
                        if e.key in (pygame.K_SPACE, pygame.K_RETURN):
                            g.advance()
                    else:
                        g.jq = .15                                    # skok (z małym buforem)
        k = pygame.key.get_pressed()
        g.gas = bool(k[pygame.K_RIGHT] or k[pygame.K_d])
        g.brk = bool(k[pygame.K_LEFT] or k[pygame.K_a])
        g.tick(dt)
        g.draw(scr)
        pygame.display.flip()


if __name__ == "__main__":
    main()
