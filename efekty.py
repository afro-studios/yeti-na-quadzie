"""
YETI NA QUADZIE – dźwięk silnika zależny od prędkości

Cztery zapętlone warkoty (od jałowego do wysokich obrotów) grają naraz na
zarezerwowanych kanałach, a gra płynnie przenika między nimi według prędkości.
Gaz podgłaśnia silnik, w powietrzu obroty skaczą w górę.
"""
import array
import math
import random

import pygame

TONY = (55, 80, 115, 160)          # Hz: jałowy, niski, średni, wysoki
PREDKOSCI = (0, 400, 900, 1500)    # przy jakiej prędkości (px/s) dany ton gra najgłośniej
GLOSNOSC = .32                     # głośność silnika względem innych efektów


def _petla(sr, f, ile_okresow):
    """Jeden zapętlany warkot: piła + kwadrat z lekkim „pyrkaniem”."""
    n = int(round(sr * ile_okresow / f))
    a = array.array("h")
    rnd = random.Random(int(f))
    for i in range(n):
        p = (i * f / sr) % 1
        v = .55 * (2 * p - 1) + .3 * (1 if p < .3 else -1)
        v *= .8 + .2 * math.sin(2 * math.pi * i * 4 / n)          # pyrkanie (4 razy na pętlę)
        v += rnd.uniform(-.08, .08)
        a.append(int(max(-1, min(1, v)) * .5 * 32767))
    return a


class Silnik:
    def __init__(self):
        self.ok = False
        self.kanaly, self.glos = [], [0.0] * len(TONY)
        try:
            init = pygame.mixer.get_init()
            if not init:
                return
            sr, _, ch = init
            pygame.mixer.set_num_channels(max(16, pygame.mixer.get_num_channels()))
            pygame.mixer.set_reserved(len(TONY))
            for i, f in enumerate(TONY):
                a = _petla(sr, f, max(8, round(f * .4)))
                if ch == 2:
                    b = array.array("h")
                    for s in a:
                        b.extend((s, s))
                    a = b
                k = pygame.mixer.Channel(i)
                k.set_volume(0)
                k.play(pygame.mixer.Sound(buffer=a.tobytes()), loops=-1)
                self.kanaly.append(k)
            self.ok = True
        except Exception:
            self.ok = False

    def update(self, g, dt, efekty, cisza):
        """g: gra albo None (cisza), efekty: 0–10 z ustawień."""
        if not self.ok:
            return
        cel = [0.0] * len(TONY)
        if g is not None and g.st == "play" and not cisza and efekty > 0:
            Y = g.Y
            v = abs(Y["v"]) + (350 if Y["air"] and g.gas else 0)       # w powietrzu silnik wyje
            for i in range(len(TONY)):                                 # przenikanie między tonami
                a = PREDKOSCI[i - 1] if i else -1
                b = PREDKOSCI[i + 1] if i + 1 < len(TONY) else 99999
                c = PREDKOSCI[i]
                if a < v <= c:
                    cel[i] = (v - a) / max(1, c - a) if i else 1.0
                elif c < v < b:
                    cel[i] = 1 - (v - c) / max(1, b - c)
            moc = (1.0 if g.gas else .55) * GLOSNOSC * efekty / 10
            cel = [x * moc for x in cel]
        k = min(1, dt * 10)
        for i, kan in enumerate(self.kanaly):
            self.glos[i] += (cel[i] - self.glos[i]) * k
            kan.set_volume(max(0.0, self.glos[i]))
