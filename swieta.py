"""
YETI NA QUADZIE – święta (1.0.16)

Od 1 grudnia do 6 stycznia gra jest świąteczna: choinka i lampki w menu,
czapki Mikołaja u ceprów, mumii i yetiego (gdy nie ma kasku), napis w menu.
Poza tym okresem wszystko wygląda jak zwykle. Do testów: WYMUS = True / False.
"""
import datetime
import math

import pygame

O = (27, 42, 58)                     # kontur jak w yeti_na_quadzie
CZERWONY, BIALY = (214, 40, 44), (250, 250, 250)
WYMUS = None


def jest(dzis=None):
    if WYMUS is not None:
        return WYMUS
    d = dzis or datetime.date.today()
    return (d.month == 12 and d.day >= 1) or (d.month == 1 and d.day <= 6)


def czapka(s, cx, cy, r, kier=-1):
    """Czapka Mikołaja na głowie o środku (cx, cy) i promieniu r; kier=-1: szpic opada w lewo (do tyłu)."""
    dol = cy - r * .55                                                # opaska nad czołem
    szer = r * 1.05
    szpic = (cx + kier * r * 1.15, dol - r * 1.05)
    pts = [(cx - szer, dol), (cx + szer, dol), (cx + kier * r * .1, dol - r * 1.25), szpic]
    pygame.draw.polygon(s, CZERWONY, pts)
    pygame.draw.polygon(s, O, pts, 2)
    rr = pygame.Rect(0, 0, int(szer * 2.2), max(4, int(r * .42)))
    rr.center = (int(cx), int(dol))
    pygame.draw.rect(s, BIALY, rr, border_radius=rr.h // 2)
    pygame.draw.rect(s, O, rr, 2, border_radius=rr.h // 2)
    pr = max(3, int(r * .3))
    pygame.draw.circle(s, BIALY, (int(szpic[0]), int(szpic[1])), pr)
    pygame.draw.circle(s, O, (int(szpic[0]), int(szpic[1])), pr, 2)


LAMPKI = [(255, 70, 70), (255, 210, 60), (90, 200, 255), (120, 230, 120), (255, 140, 220)]


def choinka(s, x, y, wys, t):
    """Choinka z mrugającymi lampkami, gwiazdą i prezentami; (x, y) = środek pod pniem."""
    pygame.draw.rect(s, (110, 70, 40), (x - wys * .05, y - wys * .1, wys * .1, wys * .1))
    pietra = 4
    for n in range(pietra):                                           # od dołu
        dol = y - wys * .08 - n * wys * .2
        szer = wys * (.36 - n * .072)
        gora = dol - wys * .32
        pts = [(x - szer, dol), (x + szer, dol), (x, gora)]
        pygame.draw.polygon(s, (36, 120, 70) if n % 2 else (30, 104, 60), pts)
        pygame.draw.polygon(s, O, pts, 3)
        pygame.draw.lines(s, (240, 248, 255), False, [(x - szer * .9, dol - 3), (x - szer * .3, dol - 7),
                                                     (x + szer * .3, dol - 4), (x + szer * .9, dol - 6)], 2)
        for k in range(5):                                            # lampki na łańcuchu
            u = (k + .5) / 5
            lx = x - szer * .85 + u * szer * 1.7
            ly = dol - wys * .05 - math.sin(u * math.pi) * wys * .04
            c = LAMPKI[(k + n) % len(LAMPKI)]
            jasno = .5 + .5 * math.sin(t * 4 + k * 1.7 + n)
            c = tuple(int(v * (.45 + .55 * jasno)) for v in c)
            pygame.draw.circle(s, c, (int(lx), int(ly)), 4)
    gy = y - wys * .08 - (pietra - 1) * wys * .2 - wys * .32         # gwiazda na czubku
    r = wys * .06 * (1 + .08 * math.sin(t * 3))
    pts = [(x + math.cos(-math.pi / 2 + i * math.pi / 5) * (r if i % 2 == 0 else r * .45),
            gy + math.sin(-math.pi / 2 + i * math.pi / 5) * (r if i % 2 == 0 else r * .45)) for i in range(10)]
    pygame.draw.polygon(s, (255, 214, 60), pts)
    pygame.draw.polygon(s, O, pts, 2)
    for dx, w, h, c, wst in ((-wys * .24, 30, 24, (220, 60, 70), (255, 220, 80)),   # prezenty pod choinką
                             (wys * .12, 36, 28, (70, 130, 220), (250, 250, 250)),
                             (wys * .28, 24, 20, (250, 200, 40), (214, 40, 44))):
        r_ = pygame.Rect(int(x + dx - w / 2), int(y - h), w, h)
        pygame.draw.rect(s, c, r_)
        pygame.draw.rect(s, wst, (r_.centerx - 3, r_.y, 6, h))
        pygame.draw.rect(s, wst, (r_.x, r_.centery - 3, w, 6))
        pygame.draw.rect(s, O, r_, 2)


def lancuch_lampek(s, x0, x1, y, t, zwis=10):
    """Girlanda lampek od x0 do x1 (np. nad panelem menu)."""
    n = max(2, int((x1 - x0) / 34))
    pkt = [(x0 + (x1 - x0) * i / n, y + math.sin(i / n * math.pi * n / 3) ** 2 * zwis) for i in range(n + 1)]
    pygame.draw.lines(s, (30, 50, 40), False, pkt, 2)
    for i, (px, py) in enumerate(pkt):
        c = LAMPKI[i % len(LAMPKI)]
        jasno = .5 + .5 * math.sin(t * 3 + i * 2.1)
        c = tuple(int(v * (.4 + .6 * jasno)) for v in c)
        pygame.draw.circle(s, (20, 30, 40), (int(px), int(py + 2)), 3)
        pygame.draw.circle(s, c, (int(px), int(py + 7)), 5)
