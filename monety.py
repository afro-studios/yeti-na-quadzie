"""
YETI NA QUADZIE – monety (pod garaż)

Ile monet za co. Portfel leży w zapisie gry pod kluczem "monety".
"""
import math

import pygame

MONETY_OSCYPEK = 5                     # każdy oscypek zebrany na trasie (za każdym przejazdem)
MONETY_MEDAL = {1: 50, 2: 100, 3: 150}  # brąz, srebro, złoto
MEDAL_TYLKO_RAZ = True                 # True: za medal płacimy raz na poziomie (złoto od razu = 50+100+150)
MONETY_ZLOTY_OSCYPEK = 100             # złoty oscypek zebrany pierwszy raz
MONETY_OSIAGNIECIE = 10                # do odebrania w zakładce z osiągnięciami

ZLOTO = (255, 205, 60)
CIEMNE = (176, 120, 20)


def stan(zapis):
    return zapis.get("monety", 0)


def dodaj(zapis, ile):
    zapis["monety"] = max(0, zapis.get("monety", 0) + ile)
    return zapis["monety"]


def za_medal(stary, nowy):
    """Monety za medal: nowy = 0..3. Przy MEDAL_TYLKO_RAZ tylko za medale lepsze niż dotąd."""
    if MEDAL_TYLKO_RAZ:
        return sum(MONETY_MEDAL[m] for m in range(stary + 1, nowy + 1))
    return MONETY_MEDAL.get(nowy, 0)


def rysuj(scr, x, y, r, t=0.0):
    """Moneta: złote kółko z wybitym „Y”, lekko się obraca, gdy podasz czas t."""
    sx = max(.25, abs(math.cos(t * 3))) if t else 1.0
    w = max(2, int(r * 2 * sx))
    rect = pygame.Rect(0, 0, w, int(r * 2))
    rect.center = (int(x), int(y))
    pygame.draw.ellipse(scr, CIEMNE, rect.inflate(4, 4))
    pygame.draw.ellipse(scr, ZLOTO, rect)
    if sx > .6:
        k = r * .45 * sx
        pygame.draw.lines(scr, CIEMNE, False, [(x - k, y - k), (x, y), (x + k, y - k)], max(2, int(r / 4)))
        pygame.draw.line(scr, CIEMNE, (x, y), (x, y + k * 1.2), max(2, int(r / 4)))
