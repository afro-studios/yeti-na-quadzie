"""
YETI NA QUADZIE – pad (Xbox, PlayStation, Nintendo Switch Pro, Steam Deck)

Pad działa przez SDL GameController, więc każdy znany pad ma ten sam układ.
Przyciski zamieniane są na zwykłe klawisze, które gra już rozumie:

    w grze:   ZR / RT, drążek lub krzyżak w prawo  gaz
              ZL / LT, drążek lub krzyżak w lewo   hamulec, wsteczny
              A lub B (Xbox: A lub B)               skok
              drążek / krzyżak w dół               salto
              +  (Start)                           pauza
              Y                                    od nowa
              X                                    duch
    w menu:   drążek / krzyżak                     wybór
              A                                    zatwierdź
              B                                    wróć

Na padzie Nintendo SDL bierze napisy z przycisków: A to prawy przycisk, B dolny.
"""
import pygame

try:
    from pygame._sdl2 import controller as _sdl_pad
except Exception:                       # stary pygame bez kontrolerów: gra działa na klawiaturze
    _sdl_pad = None

# ---------------------------------------------------------------- tabela akcji (zmiana klawiszy)
# akcja: (nazwa w ustawieniach, domyślne klawisze, domyślny przycisk pada)
AKCJE = {
    "gaz":     ("GAZ", [pygame.K_RIGHT, pygame.K_d], "ZR"),
    "hamulec": ("HAMULEC / WSTECZNY", [pygame.K_LEFT, pygame.K_a], "ZL"),
    "skok":    ("SKOK", [pygame.K_SPACE, pygame.K_UP, pygame.K_w], "A"),
    "salto":   ("SALTO (W POWIETRZU)", [pygame.K_DOWN, pygame.K_s], "KRZYŻAK DÓŁ"),
    "pauza":   ("PAUZA", [pygame.K_p], "+"),
    "restart": ("SZYBKI RESTART", [pygame.K_r], "Y"),
    "duch":    ("DUCH WŁ./WYŁ.", [pygame.K_g], "X"),
    "super":   ("SUPER UMIEJĘTNOŚĆ", [pygame.K_e, pygame.K_LSHIFT], "R"),
}
KOLEJNOSC = ["gaz", "hamulec", "skok", "salto", "super", "pauza", "restart", "duch"]
MAX_KLAWISZY = 3

PRZYCISKI = {                           # nazwa na ekranie -> przycisk SDL albo oś spustu
    "A": ("b", pygame.CONTROLLER_BUTTON_A), "B": ("b", pygame.CONTROLLER_BUTTON_B),
    "X": ("b", pygame.CONTROLLER_BUTTON_X), "Y": ("b", pygame.CONTROLLER_BUTTON_Y),
    "L": ("b", pygame.CONTROLLER_BUTTON_LEFTSHOULDER), "R": ("b", pygame.CONTROLLER_BUTTON_RIGHTSHOULDER),
    "ZL": ("o", pygame.CONTROLLER_AXIS_TRIGGERLEFT), "ZR": ("o", pygame.CONTROLLER_AXIS_TRIGGERRIGHT),
    "+": ("b", pygame.CONTROLLER_BUTTON_START), "-": ("b", pygame.CONTROLLER_BUTTON_BACK),
    "L3": ("b", pygame.CONTROLLER_BUTTON_LEFTSTICK), "R3": ("b", pygame.CONTROLLER_BUTTON_RIGHTSTICK),
    "KRZYŻAK GÓRA": ("b", pygame.CONTROLLER_BUTTON_DPAD_UP), "KRZYŻAK DÓŁ": ("b", pygame.CONTROLLER_BUTTON_DPAD_DOWN),
    "KRZYŻAK LEWO": ("b", pygame.CONTROLLER_BUTTON_DPAD_LEFT), "KRZYŻAK PRAWO": ("b", pygame.CONTROLLER_BUTTON_DPAD_RIGHT),
}
_NAZWY_KLAWISZY = {pygame.K_RIGHT: "PRAWO", pygame.K_LEFT: "LEWO", pygame.K_UP: "GÓRA", pygame.K_DOWN: "DÓŁ",
                   pygame.K_SPACE: "SPACJA", pygame.K_RETURN: "ENTER", pygame.K_LSHIFT: "L.SHIFT",
                   pygame.K_RSHIFT: "P.SHIFT", pygame.K_LCTRL: "L.CTRL", pygame.K_RCTRL: "P.CTRL",
                   pygame.K_LALT: "L.ALT", pygame.K_RALT: "P.ALT", pygame.K_TAB: "TAB", pygame.K_BACKSPACE: "BACKSPACE"}
ZAKAZANE = {pygame.K_ESCAPE, pygame.K_F3, pygame.K_f, pygame.K_m}      # stałe: menu/pauza, FPS, ekran, dźwięk


def nazwa_klawisza(k):
    return _NAZWY_KLAWISZY.get(k) or pygame.key.name(k).upper() or "?"


class Uklad:
    """Przypisania akcji do klawiszy i pada, zapisywane w ustawieniach (zapis["ustawienia"])."""
    def __init__(self, ust):
        self.ust = ust
        kl = ust.setdefault("klawisze", {})
        pd = ust.setdefault("pad", {})
        for a, (_, klawisze, przycisk) in AKCJE.items():
            if not isinstance(kl.get(a), list):
                kl[a] = list(klawisze)
            if pd.get(a) not in PRZYCISKI:
                pd[a] = przycisk

    def klawisze(self, a):
        return self.ust["klawisze"][a]

    def pad(self, a):
        return self.ust["pad"][a]

    def akcja_klawisza(self, k):
        for a in KOLEJNOSC:
            if k in self.ust["klawisze"][a]:
                return a
        return None

    def akcja_przycisku(self, nazwa):
        for a in KOLEJNOSC:
            if self.ust["pad"][a] == nazwa:
                return a
        return None

    def wcisniety(self, a, klawiatura):
        for k in self.ust["klawisze"][a]:
            try:
                if klawiatura[k]:
                    return True
            except IndexError:
                pass
        return False

    def ustaw_klawisz(self, a, nr, k):
        """nr-ty klawisz akcji. 1.0.16: klawisz zajęty przez inną akcję zamienia się z nią miejscami
        (dostaje stary klawisz z tego miejsca), więc żadna akcja nie zostaje bez klawisza.
        Zwraca None, gdy wszystko poszło bez zamiany, ("zamiana", akcja) albo ("odmowa", akcja)."""
        lista = self.ust["klawisze"][a]
        stary = lista[nr] if nr < len(lista) else None
        if stary == k:
            return None                                                 # ten sam klawisz: bez zmian
        if k in lista:                                                  # klawisz tej samej akcji z innego miejsca: zamiana
            j = lista.index(k)
            if stary is not None:
                lista[j], lista[nr] = stary, k
            return None
        wynik = None
        for b in KOLEJNOSC:
            inna = self.ust["klawisze"][b]
            if b != a and k in inna:
                if stary is not None and stary not in inna:
                    inna[inna.index(k)] = stary                         # zamiana z akcją, która go miała
                    wynik = ("zamiana", b)
                elif len(inna) > 1:
                    inna.remove(k)
                else:
                    return ("odmowa", b)                                # tamta akcja zostałaby bez klawisza
        if stary is not None:
            lista[nr] = k
        else:
            lista.append(k)
        return wynik

    def usun_klawisz(self, a, nr):
        lista = self.ust["klawisze"][a]
        if nr < len(lista) and len(lista) > 1:                         # jeden klawisz musi zostać
            lista.pop(nr)

    def ustaw_pad(self, a, nazwa):
        stary = self.ust["pad"][a]
        for b in KOLEJNOSC:                                            # zamiana z akcją, która go miała
            if self.ust["pad"][b] == nazwa:
                self.ust["pad"][b] = stary
        self.ust["pad"][a] = nazwa

    def domyslne(self):
        self.ust["klawisze"] = {a: list(v[1]) for a, v in AKCJE.items()}
        self.ust["pad"] = {a: v[2] for a, v in AKCJE.items()}


PROG = .5                               # wychylenie drążka liczone jako „wciśnięte”
PROG_SPUST = .25                        # spust (ZL/ZR) liczony jako wciśnięty


class _Klawisz:
    """Udaje zdarzenie KEYDOWN dla Demo.key()."""
    def __init__(self, key):
        self.key, self.mod, self.unicode = key, 0, ""


TRZYMANE = ("gaz", "hamulec", "salto")      # te akcje gra czyta co klatkę (stan), reszta to wciśnięcia


class Pady:
    """Zdarzenia pada zamienia na: klawisze menu (int) albo akcje gry (str) albo ("przycisk", nazwa)."""
    def __init__(self, uklad=None):
        self.uklad = uklad
        self.pady = {}                  # instance_id -> Controller
        self.os_stan = {}               # (instance_id, oś) -> -1 / 0 / 1
        self.przechwyt = False          # ustawienia czekają na przycisk do przypisania
        if _sdl_pad is None:
            return
        try:
            _sdl_pad.init()
            for i in range(_sdl_pad.get_count()):
                self._dodaj(i)
        except Exception:
            pass

    def _dodaj(self, i):
        try:
            if _sdl_pad.is_controller(i):
                c = _sdl_pad.Controller(i)
                self.pady[c.as_joystick().get_instance_id()] = c
        except Exception:
            pass

    @property
    def jest(self):
        return bool(self.pady)

    @staticmethod
    def _wcisniete(c, nazwa):
        rodzaj, kod = PRZYCISKI[nazwa]
        if rodzaj == "b":
            return bool(c.get_button(kod))
        return c.get_axis(kod) / 32767 > PROG_SPUST

    # ---- trzymane (gaz, hamulec, salto): przypisany przycisk + drążek zawsze
    def stan(self):
        gaz = hamulec = dol = False
        for c in list(self.pady.values()):
            try:
                if not c.attached():
                    continue
                lx = c.get_axis(pygame.CONTROLLER_AXIS_LEFTX) / 32767
                ly = c.get_axis(pygame.CONTROLLER_AXIS_LEFTY) / 32767
                u = self.uklad
                gaz |= lx > PROG or (u is not None and self._wcisniete(c, u.pad("gaz")))
                hamulec |= lx < -PROG or (u is not None and self._wcisniete(c, u.pad("hamulec")))
                dol |= ly > PROG or (u is not None and self._wcisniete(c, u.pad("salto")))
            except Exception:
                continue
        return gaz, hamulec, dol

    @staticmethod
    def _nazwa_przycisku(b):
        for n, (rodzaj, kod) in PRZYCISKI.items():
            if rodzaj == "b" and kod == b:
                return n
        return None

    # ---- zdarzenia
    def zdarzenie(self, e, demo):
        if _sdl_pad is None:
            return []
        if e.type == pygame.CONTROLLERDEVICEADDED:
            self._dodaj(e.device_index)
            return []
        if e.type == pygame.CONTROLLERDEVICEREMOVED:
            self.pady.pop(getattr(e, "instance_id", None), None)
            if demo.st == "gra" and demo.game and demo.game.st == "play":
                return ["pauza"]                                       # odłączony pad: pauza
            return []
        if e.type == pygame.CONTROLLERBUTTONDOWN:
            nazwa = self._nazwa_przycisku(e.button)
            if self.przechwyt and nazwa:
                return [("przycisk", nazwa)]
            return self._przycisk(e.button, nazwa, demo)
        if e.type == pygame.CONTROLLERAXISMOTION:
            v = e.value / 32767
            klucz = (e.instance_id, e.axis)
            if e.axis in (pygame.CONTROLLER_AXIS_TRIGGERLEFT, pygame.CONTROLLER_AXIS_TRIGGERRIGHT):
                kier = 1 if v > PROG_SPUST else 0
                if kier == self.os_stan.get(klucz, 0):
                    return []
                self.os_stan[klucz] = kier
                if not kier:
                    return []
                nazwa = "ZL" if e.axis == pygame.CONTROLLER_AXIS_TRIGGERLEFT else "ZR"
                if self.przechwyt:
                    return [("przycisk", nazwa)]
                if self._w_jezdzie(demo) and self.uklad is not None:
                    a = self.uklad.akcja_przycisku(nazwa)
                    return [a] if a and a not in TRZYMANE else []
                return []
            if e.axis not in (pygame.CONTROLLER_AXIS_LEFTX, pygame.CONTROLLER_AXIS_LEFTY):
                return []
            kier = 1 if v > PROG else (-1 if v < -PROG else 0)
            if kier == self.os_stan.get(klucz, 0):
                return []
            self.os_stan[klucz] = kier
            if kier == 0 or self._w_jezdzie(demo) or self.przechwyt:   # w jeździe drążek czytamy w stan()
                return []
            if e.axis == pygame.CONTROLLER_AXIS_LEFTY:
                return [pygame.K_DOWN if kier > 0 else pygame.K_UP]
            return [pygame.K_RIGHT if kier > 0 else pygame.K_LEFT]
        return []

    @staticmethod
    def _w_jezdzie(demo):
        return demo.st == "gra" and demo.game is not None and demo.game.st in ("play", "start")

    def _przycisk(self, b, nazwa, demo):
        P = pygame
        gra = demo.st == "gra" and demo.game is not None
        st = demo.game.st if gra else None
        if self._w_jezdzie(demo):                                      # w trakcie jazdy: tabela akcji
            a = self.uklad.akcja_przycisku(nazwa) if (self.uklad is not None and nazwa) else None
            if a and a not in TRZYMANE:
                return [a]
            return []
        if b == P.CONTROLLER_BUTTON_START:
            return [P.K_p] if gra and st == "pause" else [P.K_RETURN]
        if b == P.CONTROLLER_BUTTON_DPAD_UP:
            return [P.K_UP]
        if b == P.CONTROLLER_BUTTON_DPAD_DOWN:
            return [P.K_DOWN]
        if b == P.CONTROLLER_BUTTON_DPAD_LEFT:
            return [P.K_LEFT]
        if b == P.CONTROLLER_BUTTON_DPAD_RIGHT:
            return [P.K_RIGHT]
        if b == P.CONTROLLER_BUTTON_A:                                 # menu, pauza, koniec jazdy
            return [P.K_RETURN] if gra and st == "done" else [P.K_SPACE]
        if b == P.CONTROLLER_BUTTON_B:
            return [] if demo.st == "menu" else [P.K_ESCAPE]           # B w menu głównym nie wyłącza gry
        if b == P.CONTROLLER_BUTTON_Y and gra and st in ("done", "over", "pause"):
            return ["restart"]
        if b == P.CONTROLLER_BUTTON_X and gra:
            return ["duch"]
        return []

    @staticmethod
    def klawisz(k):
        return _Klawisz(k)
