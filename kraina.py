"""
YETI NA QUADZIE – krainy (wygląd świata i przeciwnicy)

Plik poziomu: "kraina": "egipt". Bez klucza = Tatry (jak dotąd).
Ten sam silnik, inne obrazki i tło:
    owca -> skarabeusz, baran -> wielbłąd, cepr -> mumia, kozica -> skoczek pustynny,
    drzewo -> palma (daje cień, który chłodzi silnik), kłoda -> kamienny blok,
    zaspa -> wydma piasku, nowa nawierzchnia "oaza" (woda: mocno chłodzi silnik, trochę hamuje).
Egipt jest gorący: bez "klimat" w pliku poziomu silnik i tak może się przegrzać.
Każdy obrazek można podmienić plikiem PNG w grafiki/egipt/ (te same nazwy co w ROZMIARY).
"""
import math
import os
import random

import pygame

import grafiki as gr
import swieta
import yeti_na_quadzie as yq
from yeti_na_quadzie import O, RED, YEL, arcp, ell, poly, rrect, thick, txt

KRAINY = ("tatry", "egipt")
PIASEK = (243, 210, 146)
PIASEK_CIEMNY = (222, 178, 112)
PIASEK_JASNY = (252, 232, 180)
KONTUR = (122, 80, 42)
WODA = (60, 172, 222)
KAMIEN = (214, 182, 128)


NAPISY = {"egipt": {"Cepr!": "Mumia!", "Nad ceprem!": "Nad mumią!", "Trafiony cepr!": "Trafiona mumia!",
                    "Kozica!": "Skoczek!", "Trafiona kozica!": "Trafiony skoczek!", "Kłoda!": "Blok!",
                    "Baran za ciężki! Rozpędź się do 60 km/h.": "Wielbłąd za ciężki! Rozpędź się do 60 km/h."}}


def napis(kraina, t):
    return NAPISY.get(kraina, {}).get(t, t)


# ---------------------------------------------------------------- przeciwnicy
def skarabeusz_surface():
    """Skarabeusz (zamiast owcy). (obrazek, punkt na ziemi)"""
    s = pygame.Surface((72, 70), pygame.SRCALPHA)
    ox, oy = 36, 64

    def P(x, y):
        return (ox + x, oy + y)

    for lx, k in ((-12, -6), (0, 0), (12, 6)):                                   # nóżki
        pygame.draw.lines(s, (30, 30, 36), False, [P(lx, -10), P(lx + k - 4, -4), P(lx + k - 6, 0)], 3)
    ell(s, (36, 92, 104), *P(2, -18), 22, 15)                                     # pancerz
    pygame.draw.line(s, (20, 50, 60), P(2, -32), P(2, -5), 2)                     # podział skrzydeł
    ell(s, (120, 210, 200), *P(-6, -24), 6, 3, False)                             # połysk
    ell(s, (255, 205, 60), *P(10, -22), 3, 3, False)
    ell(s, (30, 60, 70), *P(-22, -16), 8, 7)                                      # głowa (w lewo)
    pygame.draw.lines(s, (30, 30, 36), False, [P(-28, -20), P(-34, -28), P(-30, -32)], 3)   # czułki
    ell(s, (255, 255, 255), *P(-25, -18), 2.4, 2.4, False)
    ell(s, (0, 0, 0), *P(-26, -18), 1.2, 1.2, False)
    return s, (ox, oy)


def wielblad_surface():
    """Wielbłąd z siodłem (zamiast barana, ten sam rozmiar 122×119). (obrazek, punkt na ziemi)"""
    w, h = 122, 119
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    ox, oy = w / 2, h - 10
    sier, ciem = (206, 160, 98), (150, 104, 56)

    def P(x, y):
        return (ox + x, oy + y)

    for lx, k in ((-26, -4), (-14, 4), (20, -4), (32, 4)):                        # długie nogi
        thick(s, O, P(lx, -44), P(lx + k, 0), 9)
        thick(s, sier, P(lx, -44), P(lx + k, 0), 5)
    ell(s, sier, *P(4, -54), 40, 20)                                              # tułów
    ell(s, sier, *P(8, -74), 20, 16)                                              # garb
    rrect(s, (200, 50, 60), *P(-8, -80), 34, 20, 5)                               # derka z frędzlami
    for j in range(5):
        pygame.draw.line(s, YEL, P(-6 + j * 7, -60), P(-6 + j * 7, -54), 2)
    thick(s, O, P(-30, -60), P(-44, -88), 16)                                     # szyja
    thick(s, sier, P(-30, -60), P(-44, -88), 11)
    ell(s, sier, *P(-50, -92), 13, 9)                                             # głowa
    ell(s, ciem, *P(-60, -88), 5, 4, False)                                       # pysk
    ell(s, ciem, *P(-44, -102), 4, 5)                                             # ucho
    ell(s, (255, 255, 255), *P(-50, -95), 3, 3, False)
    ell(s, (0, 0, 0), *P(-51, -95), 1.5, 1.5, False)
    pygame.draw.line(s, (60, 40, 30), P(-55, -99), P(-47, -98), 2)                # zaspane powieki
    pygame.draw.lines(s, ciem, False, [P(42, -60), P(50, -48), P(48, -38)], 4)     # ogon
    return s, (ox, oy)


def mumia_surface():
    """Mumia z wyciągniętymi rękami, sunie w lewo na yetiego (zamiast cepra). (obrazek, punkt na ziemi)"""
    s = pygame.Surface((90, 112), pygame.SRCALPHA)   # 1.0.16: wyżej miejsce na czapkę
    ox, oy = 45, 104
    banda, cien = (236, 226, 196), (176, 162, 128)

    def P(x, y):
        return (ox + x, oy + y)

    for lx in (-6, 8):                                                            # nogi
        thick(s, O, P(lx, -30), P(lx - 2, 0), 12)
        thick(s, banda, P(lx, -30), P(lx - 2, 0), 8)
    rrect(s, banda, *P(-12, -60), 28, 34, 8)                                      # tułów
    for j in range(5):
        pygame.draw.line(s, cien, P(-10, -56 + j * 7), P(14, -52 + j * 7), 2)
    for ry in (-52, -44):                                                         # ręce do przodu (w lewo)
        thick(s, O, P(-4, ry), P(-36, ry - 4), 11)
        thick(s, banda, P(-4, ry), P(-36, ry - 4), 7)
    pygame.draw.line(s, cien, P(-30, -58), P(-40, -66), 2)                        # luźny bandaż
    ell(s, banda, *P(0, -70), 13, 13)                                             # głowa
    for j in range(3):
        pygame.draw.line(s, cien, P(-11, -76 + j * 6), P(11, -74 + j * 6), 2)
    ell(s, (40, 220, 120), *P(-6, -71), 3, 2.4, False)                            # świecące oczy
    ell(s, (40, 220, 120), *P(3, -71), 3, 2.4, False)
    if swieta.jest():                                                             # święta: mumia też w czapce
        swieta.czapka(s, *P(0, -71), 16, kier=1)
    return s, (ox, oy)


def skoczek_surface():
    """Skoczek pustynny: mały gryzoń z wielkimi tylnymi łapami (zamiast kozicy). (obrazek, punkt na ziemi)"""
    s = pygame.Surface((80, 80), pygame.SRCALPHA)
    ox, oy = 40, 74
    sier, jasny = (214, 168, 106), (250, 236, 206)

    def P(x, y):
        return (ox + x, oy + y)

    pygame.draw.lines(s, sier, False, [P(12, -14), P(26, -10), P(36, -20)], 3)   # długi ogon
    ell(s, (40, 30, 26), *P(37, -22), 4, 4)                                       # pędzelek
    thick(s, O, P(8, -16), P(-2, 0), 9)                                           # wielka tylna łapa
    thick(s, sier, P(8, -16), P(-2, 0), 5)
    pygame.draw.line(s, O, P(-2, 0), P(-12, 0), 4)
    ell(s, sier, *P(4, -22), 13, 11)                                              # tułów
    ell(s, jasny, *P(0, -18), 7, 6, False)                                        # brzuszek
    ell(s, sier, *P(-12, -32), 10, 9)                                             # głowa
    ell(s, sier, *P(-8, -48), 4, 10)                                              # wielkie uszy
    ell(s, sier, *P(-15, -46), 4, 10)
    ell(s, (240, 170, 160), *P(-8, -48), 2, 6, False)
    ell(s, (255, 255, 255), *P(-16, -33), 4, 4, False)                            # wielkie oko
    ell(s, (0, 0, 0), *P(-17, -33), 2.4, 2.4, False)
    ell(s, (60, 30, 30), *P(-22, -29), 1.6, 1.6, False)                           # nosek
    pygame.draw.line(s, O, P(-12, -22), P(-16, -14), 3)                           # przednie łapki
    return s, (ox, oy)


def oscypek_egipt():
    return None                                                                  # oscypki zostają oscypkami


# ---------------------------------------------------------------- tło
def niebo_surface(W, H):
    s = pygame.Surface((W, H))
    top, mid, bot = (40, 120, 200), (150, 205, 235), (255, 226, 160)
    for y in range(H):
        t = y / H
        a, b, u = (top, mid, t / .5) if t < .5 else (mid, bot, (t - .5) / .5)
        pygame.draw.line(s, tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3)), (0, y), (W, y))
    return s


def _hash(i):
    return yq.hash1(i)


def draw_back(g, scr, cam):
    """Słońce, piramidy daleko, wydmy z palmami bliżej."""
    W, H = scr.get_size()
    scr.blit(g.sky, (0, 0))
    pygame.draw.circle(scr, (255, 240, 190), (760, 92), 84)
    pygame.draw.circle(scr, (255, 252, 226), (760, 92), 58)
    m = cam * .12
    b = 372 - g.camYs * .1
    i0 = math.floor(m / 420) - 1
    for i in range(i0, i0 + 5):                                                   # piramidy
        if _hash(i + 3) < .35:
            continue
        x, ph = i * 420 - m + _hash(i) * 120, 110 + _hash(i + 11) * 120
        pygame.draw.polygon(scr, (230, 190, 130), [(x - ph * 1.1, b), (x, b - ph), (x + ph * 1.1, b)])
        pygame.draw.polygon(scr, (200, 156, 98), [(x, b - ph), (x + ph * 1.1, b), (x + ph * .25, b)])
        for j in range(1, 5):                                                     # stopnie
            yy = b - ph * j / 5
            dx = ph * 1.1 * (1 - j / 5)
            pygame.draw.line(scr, (214, 172, 112), (x - dx, yy), (x + dx, yy), 1)
    k = cam * .4

    def mh(wx):
        return 340 + 26 * math.sin(wx * .004) + 16 * math.sin(wx * .011 + 1) - g.camYs * .3
    pygame.draw.polygon(scr, (240, 204, 140), [(0, H)] + [(x, mh(x + k)) for x in range(0, W + 1, 10)] + [(W, H)])
    t0 = math.floor(k / 120) - 1
    for i in range(t0, t0 + 11):                                                  # palmy w tle
        if _hash(i + 7) < .6:
            continue
        wx = i * 120
        x, y, s = wx - k, mh(wx) + 4, .45 + _hash(i) * .25
        rysuj_palme(scr, x, y, s, (150, 120, 80), (110, 160, 90))


def rysuj_palme(scr, x, y, s=1.0, pien=(140, 96, 54), liscie=(60, 150, 70), kontur=None):
    """Palma: pień z wygiętych segmentów i pióropusz liści."""
    pts = [(x + math.sin(j / 6 * 1.4) * 16 * s, y - j * 22 * s) for j in range(7)]
    for j in range(6):
        if kontur:
            pygame.draw.line(scr, kontur, pts[j], pts[j + 1], int(14 * s) + 3)
        pygame.draw.line(scr, pien, pts[j], pts[j + 1], int(12 * s))
        pygame.draw.circle(scr, (110, 72, 40) if kontur else pien, (int(pts[j][0]), int(pts[j][1])), max(1, int(6 * s)))
    tx, ty = pts[-1]
    for a in (-2.7, -2.2, -1.6, -1.0, -.45, .1):
        p = [(tx, ty)]
        for k in range(1, 6):
            r = k * 15 * s
            p.append((tx + math.cos(a) * r, ty + math.sin(a) * r * .6 + k * k * 1.6 * s))
        if kontur:
            pygame.draw.lines(scr, kontur, False, p, int(9 * s) + 3)
        pygame.draw.lines(scr, liscie, False, p, int(9 * s))
    if kontur:
        for dx in (-5, 5):
            pygame.draw.circle(scr, (110, 70, 40), (int(tx + dx * s), int(ty + 6 * s)), max(2, int(5 * s)))


# ---------------------------------------------------------------- teren
def draw_ground(g, scr):
    """Piasek zamiast śniegu, oazy zamiast lodu."""
    W, H = scr.get_size()
    h, cam = g.h, g.cam
    a, b = cam - 20, cam + W + 20
    xs = [a + i * 8 for i in range(int((b - a) / 8) + 2)]
    top = [g.sp(x, h(x)) for x in xs]
    gora = [(px, min(max(py, -10), H + 10)) for px, py in top]                  # przycięte do ekranu (FPS)
    pygame.draw.polygon(scr, PIASEK, gora + [(top[-1][0], H + 10), (top[0][0], H + 10)])
    low = [(px, min(max(py + 60, -10), H + 10)) for px, py in top]
    pygame.draw.polygon(scr, PIASEK_CIEMNY, low + [(low[-1][0], H + 10), (low[0][0], H + 10)])
    for i in range(0, len(xs) - 1, 3):                                            # zmarszczki piasku
        wx = xs[i] - (xs[i] % 24)
        if _hash(int(wx / 24)) < .5:
            continue
        px, py = g.sp(wx, h(wx) + 18 + _hash(int(wx / 24) + 5) * 30)
        pygame.draw.arc(scr, PIASEK_CIEMNY, (px - 10, py - 4, 20, 8), 0.2, math.pi - .2, 2)
    for z0, z1 in getattr(g, "oazy", []):                                         # woda w oazie
        if z1 < a or z0 > b:
            continue
        s, e = max(a, z0), min(b, z1)
        zs = [s + i * 8 for i in range(int((e - s) / 8) + 1)] + [e]
        up = [g.sp(x, h(x) + 2) for x in zs]
        dn = [g.sp(x, h(x) + 24) for x in reversed(zs)]
        if len(up) > 1:
            pygame.draw.polygon(scr, WODA, up + dn)
            x = s + 12 + (g.clock * 30) % 40
            while x < e - 30:
                pygame.draw.line(scr, (190, 236, 255), g.sp(x, h(x) + 8), g.sp(x + 22, h(x + 22) + 8), 3)
                x += 60
    for z0, z1 in g.ice:                                                          # lód (gdyby był) jak woda
        if z1 < a or z0 > b:
            continue
        s, e = max(a, z0), min(b, z1)
        zs = [s + i * 8 for i in range(int((e - s) / 8) + 1)] + [e]
        up = [g.sp(x, h(x)) for x in zs]
        dn = [g.sp(x, h(x) + 22) for x in reversed(zs)]
        if len(up) > 1:
            pygame.draw.polygon(scr, (120, 200, 230), up + dn)
    pygame.draw.lines(scr, KONTUR, False, top, 4)
    for r in g.ramps:                                                             # tyczki na skoczniach
        x = r["x"] + r["w"] - 2
        if a < x < b:
            y = h(x - 3)
            for j in range(5):
                px, py = g.sp(x - 4, y - 60 + j * 12)
                pygame.draw.rect(scr, (255, 255, 255) if j % 2 else (40, 90, 200), (px, py, 8, 12))
            px, py = g.sp(x - 4, y - 60)
            pygame.draw.rect(scr, O, (px, py, 8, 60), 2)


def draw_palmy(g, scr):
    W = scr.get_width()
    for x in g.trees:
        px, py = g.sp(x, g.T.surface(x))
        if -120 < px < W + 120:
            pygame.draw.ellipse(scr, (214, 170, 104), (px - 70, py - 6, 140, 14))   # cień palmy na piasku
            rysuj_palme(scr, px, py + 4, 1.0, kontur=O)


def draw_bloki(g, scr):
    W = scr.get_width()
    for k in g.logs:
        px, py = g.sp(k["x"], g.T.surface(k["x"]))
        if -100 < px < W + 100:
            rrect(scr, KAMIEN, px - k["w"] / 2, py - 30, k["w"], 30, 4)
            pygame.draw.line(scr, (170, 130, 80), (px - k["w"] / 2 + 6, py - 15), (px + k["w"] / 2 - 6, py - 15), 2)
            for j in range(max(1, int(k["w"] // 24))):                            # hieroglify (proste znaki)
                cx = px - k["w"] / 2 + 12 + j * 18
                pygame.draw.circle(scr, (150, 96, 50), (int(cx), int(py - 23)), 3, 1)
                pygame.draw.line(scr, (150, 96, 50), (cx - 3, py - 8), (cx + 3, py - 4), 2)


def draw_wydmy(g, scr, zaspy):
    for z0, z1 in zaspy:
        x = z0
        while x < z1:
            px, py = g.sp(x, g.T.surface(x))
            pygame.draw.circle(scr, PIASEK_JASNY, (int(px), int(py) + 4), 18)
            pygame.draw.circle(scr, PIASEK_CIEMNY, (int(px), int(py) + 4), 18, 2)
            x += 28


def draw_start(g, scr, cx, cy):
    """Namiot beduiński zamiast tabliczki START."""
    poly(scr, (200, 60, 60), [(cx - 70, cy + 2), (cx - 50, cy - 70), (cx + 50, cy - 70), (cx + 70, cy + 2)])
    for j in range(1, 4):
        pygame.draw.line(scr, (240, 200, 90), (cx - 60 + j * 4, cy - 70 + j * 18), (cx + 60 - j * 4, cy - 70 + j * 18), 3)
    poly(scr, (60, 30, 30), [(cx - 14, cy + 2), (cx, cy - 40), (cx + 14, cy + 2)])
    rrect(scr, (236, 214, 170), cx - 40, cy - 110, 80, 30, 6)
    txt(scr, "START", cx, cy - 95, 18, (255, 255, 255))


def draw_meta(g, scr, cx, cy):
    """Mała piramida z flagą zamiast schroniska."""
    poly(scr, (232, 192, 128), [(cx - 130, cy + 4), (cx, cy - 150), (cx + 130, cy + 4)])
    poly(scr, (204, 160, 100), [(cx, cy - 150), (cx + 130, cy + 4), (cx + 30, cy + 4)], ol=False)
    for j in range(1, 6):
        yy = cy - 150 * j / 6
        dx = 130 * (1 - j / 6)
        pygame.draw.line(scr, (190, 146, 90), (cx - dx, yy + 4), (cx + dx, yy + 4), 2)
    rrect(scr, (60, 38, 26), cx - 18, cy - 44, 36, 48, 6)                         # wejście
    rrect(scr, (236, 214, 170), cx - 78, cy - 186, 156, 24, 6)
    txt(scr, "KAWIARNIA FARAONA", cx, cy - 174, 14, (255, 255, 255))
    pygame.draw.rect(scr, O, (cx + 96, cy - 200, 5, 200))
    poly(scr, RED, [(cx + 101, cy - 200), (cx + 161, cy - 186), (cx + 101, cy - 172)])
    txt(scr, "META", cx + 128, cy - 220, 26, YEL)


# ---------------------------------------------------------------- ustawienie gry
def _plik(nazwa):
    """PNG z grafiki/egipt/, jeśli ktoś narysował własny."""
    p = os.path.join(gr.FOLDER, "egipt", nazwa + ".png")
    if not os.path.exists(p):
        return None
    try:
        img = pygame.image.load(p)
        if pygame.display.get_surface() is not None:
            img = img.convert_alpha()
        w, h = gr.ROZMIARY.get({"skarabeusz": "owca", "wielblad": "baran", "mumia": "cepr",
                                "skoczek": "kozica"}.get(nazwa, nazwa), (80, 80))
        img = pygame.transform.smoothscale(img, (max(1, round(img.get_width() * h / img.get_height())), h))
        return img, (img.get_width() / 2, img.get_height())
    except Exception:
        return None


def ustaw(g):
    """Wołane z PoziomGra.__init__ dla krainy innej niż Tatry."""
    if g.kraina != "egipt":
        return
    W, H = g.sky.get_size()
    g.sky = niebo_surface(W, H)
    g.peng_img = {False: _plik("skarabeusz") or skarabeusz_surface(), True: _plik("wielblad") or wielblad_surface()}
    g.cepr_img = _plik("mumia") or mumia_surface()
    g.kozica_img = _plik("skoczek") or skoczek_surface()
    for f in g.flakes:                                                            # drobinki piasku zamiast płatków
        f[2] = random.uniform(.8, 1.8)
        f[3] = random.uniform(4, 14)
    g.oazy = [(n["x0"], n["x1"]) for n in g.dane.get("nawierzchnie", []) if n["typ"] == "oaza"]


def draw_drobinki(g, scr):
    for f in g.flakes:
        pygame.draw.circle(scr, (236, 196, 130), (int(f[0]), int(f[1])), max(1, int(f[2])))
