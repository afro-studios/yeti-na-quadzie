"""
YETI NA QUADZIE – ekran w pełnej rozdzielczości

Gra dalej rysuje świat na płótnie 960×540 (wszystkie współrzędne zostają jak były),
ale napisy nie są już rozciągane razem z płótnem. Każde wywołanie txt() na płótnie
jest zapamiętywane, a po przeskalowaniu płótna do okna napis rysuje się jeszcze raz
w prawdziwej rozdzielczości ekranu – ostry na 1080p, 1440p i 4K.

Gdy coś przykrywa napisy (panel, przyciemnienie, dymek osiągnięcia), trzeba zawołać
zaslon(): przykryte napisy lądują wtedy zwykłym sposobem na płótnie, pod przykryciem.
"""
import sys

import pygame

import jezyk
import pasek_tytulu
import yeti_na_quadzie as yq

W, H = yq.W, yq.H
_txt = yq.txt                      # oryginalne rysowanie napisu (na płótno 960×540)
CANVAS = None
okno = None
teksty = []                        # (s, x, y, sz, col, al) czekające na ostre narysowanie
pelny = False
ostre = True                       # False: napis rysuje się od razu na płótnie (np. tabliczki w świecie)
_rozmiar_okna = None


def _prostokat(s, x, y, sz, al):
    w, h = yq.font(sz).size(s)
    if al == "c":
        x -= w / 2
    elif al == "r":
        x -= w
    d = max(2, sz // 12)
    return pygame.Rect(x - d, y - h / 2 - d, w + 2 * d, h + 2 * d)


def txt(dst, s, x, y, sz, col=(255, 255, 255), al="c"):
    s = jezyk.t(s)
    if ostre and dst is CANVAS and CANVAS is not None:
        teksty.append((s, x, y, sz, col, al))
    else:
        _txt(dst, s, x, y, sz, col, al)


def zaslon(rect=None):
    """Napisy pod przykryciem (cały ekran albo rect) rysuje od razu na płótnie."""
    global teksty
    zostaja = []
    for t in teksty:
        if rect is None or _prostokat(t[0], t[1], t[2], t[3], t[5]).colliderect(rect):
            _txt(CANVAS, *t)
        else:
            zostaja.append(t)
    teksty = zostaja


def _okno_domyslne():
    """Największe okno 16:9 mieszczące się w 90% pulpitu."""
    try:
        dw, dh = pygame.display.get_desktop_sizes()[0]
    except Exception:
        dw, dh = 1920, 1080
    k = min(dw * .9 / W, dh * .9 / H)
    return max(W, int(W * k)), max(H, int(H * k))


def otworz(caption, pelny_ekran=False):
    """Tworzy okno i płótno, podmienia txt() we wszystkich modułach gry."""
    global CANVAS, okno, pelny, _rozmiar_okna
    _rozmiar_okna = _okno_domyslne()
    pelny = pelny_ekran
    _ustaw_tryb()
    pygame.display.set_caption(caption)
    CANVAS = pygame.Surface((W, H))
    for m in list(sys.modules.values()):
        if getattr(m, "txt", None) is _txt:
            m.txt = txt
    return CANVAS


def _ustaw_tryb():
    global okno
    if pelny:
        okno = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    else:
        okno = pygame.display.set_mode(_rozmiar_okna, pygame.RESIZABLE)
    pasek_tytulu.dopasuj()


def przelacz_pelny():
    global pelny
    pelny = not pelny
    _ustaw_tryb()
    return pelny


def zmiana_rozmiaru(w, h):
    global _rozmiar_okna
    if not pelny:
        _rozmiar_okna = (max(W // 2, w), max(H // 2, h))


OSTRY = True                       # 1.0.16: przy niecałkowitym powiększeniu piksele zamiast rozmycia (USTAWIENIA > OBRAZ)


def pokaz():
    """Płótno -> okno (z czarnymi pasami przy innych proporcjach), potem ostre napisy."""
    global teksty, ostre
    ostre = True
    ow, oh = okno.get_size()
    k = min(ow / W, oh / H)
    sw, sh = int(W * k), int(H * k)
    ox, oy = (ow - sw) // 2, (oh - sh) // 2
    if (sw, sh) == (W, H):
        img = CANVAS
    elif abs(k - round(k)) < 1e-6:
        img = pygame.transform.scale(CANVAS, (sw, sh))           # 2×, 3×: ostre piksele
    elif OSTRY:
        img = pygame.transform.scale(CANVAS, (sw, sh))           # np. ×2,67 na 1440p: ostro, bez rozmycia
    else:
        img = pygame.transform.smoothscale(CANVAS, (sw, sh))
    if (ox, oy) != (0, 0):
        okno.fill((0, 0, 0))
    okno.blit(img, (ox, oy))
    for s, x, y, sz, col, al in teksty:
        _txt(okno, s, ox + x * k, oy + y * k, max(6, round(sz * k)), col, al)
    teksty = []
    pygame.display.flip()
