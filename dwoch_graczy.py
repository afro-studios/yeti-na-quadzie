"""
YETI NA QUADZIE – dwóch graczy na podzielonym ekranie (1.0.16)

Dwa niezależne przejazdy tej samej trasy: gracz 1 na górze, gracz 2 na dole.
Każdy jedzie swoim yetim (drugi ma niebieski quad), nie zderzają się ze sobą.
Wygrywa ten, kto pierwszy zatrzyma się przy schronisku. Tryb nie zapisuje
rekordów, duchów ani dziennika – to zabawa na jednej klawiaturze (albo z padem).

Przed jazdą GARAŻ DWÓCH GRACZY: każdy wybiera nazwę, model quada, kolory, skin
i części – spośród tego, co jest kupione w garażu. Wybór obowiązuje tylko w tym
trybie (garaż w zapisie się nie zmienia); gra pamięta go do wyjścia z gry.

Sterowanie:
  gracz 1: A/D hamulec/gaz, W albo spacja skok, S salto, E super umiejętność
  gracz 2: strzałki (↑ skok, ↓ salto), prawy Ctrl albo Enter z klawiatury numerycznej: super
  pady: pierwszy pad steruje graczem 2, drugi graczem 1 (gałka/krzyżak, A skok, X super)
"""
import copy
import math

import pygame

import garaz
import poziom as pz
import yeti_na_quadzie as yq
from yeti_na_quadzie import O, YEL, txt

ODLICZANIE = 3.0
KOLORY = [(232, 64, 56), (58, 132, 236)]
NAZWY = ["GRACZ 1", "GRACZ 2"]
WYGLAD_P2 = {"quad": (58, 132, 236), "quad_ciemny": (30, 78, 160), "szalik": (58, 132, 236)}
KLAWISZE = [
    {"gaz": (pygame.K_d,), "hamulec": (pygame.K_a,), "salto": (pygame.K_s,),
     "skok": (pygame.K_w, pygame.K_SPACE), "super": (pygame.K_e,)},
    {"gaz": (pygame.K_RIGHT,), "hamulec": (pygame.K_LEFT,), "salto": (pygame.K_DOWN,),
     "skok": (pygame.K_UP,), "super": (pygame.K_RCTRL, pygame.K_KP_ENTER)},
]
PROG = .5
KLAWISZE_GARAZU = [
    {"gora": (pygame.K_w,), "dol": (pygame.K_s,), "lewo": (pygame.K_a,), "prawo": (pygame.K_d,),
     "akcja": (pygame.K_e, pygame.K_SPACE)},
    {"gora": (pygame.K_UP,), "dol": (pygame.K_DOWN,), "lewo": (pygame.K_LEFT,), "prawo": (pygame.K_RIGHT,),
     "akcja": (pygame.K_RCTRL, pygame.K_KP_ENTER, pygame.K_RETURN)},
]
WYGLAD_WIERSZE = [("quad", "KOLOR QUADA"), ("szalik", "SZALIK"), ("skin", "SKIN"),
                  ("proporczyk", "PROPORCZYK"), ("slad", "ŚLAD")]
NAZWY_PADA = ["BACA", "JUHAS", "GAZDA", "CEPR", "MUFLON", "KOZICA", "HALNY", "OSCYPEK"]
NAZWA_MAX = 12


def gracze_domyslni(zapis):
    """Gracz 1 = to, co jest w garażu; gracz 2 to samo, ale z niebieskim quadem i szalikiem."""
    g = garaz.stan(zapis)
    p1 = {"nazwa": NAZWY[0], "model": g["model"], "czesci": list(g["akcesoria"]["zalozone"])}
    p1.update({k: g["wybrane"][k] for k, _ in WYGLAD_WIERSZE})
    p2 = dict(p1, nazwa=NAZWY[1], czesci=list(p1["czesci"]), quad="NIEBIESKI")
    if "NIEBIESKI" in g["kupione"]["szalik"]:
        p2["szalik"] = "NIEBIESKI"
    return [p1, p2]


def opcje(zapis, co):
    """Co gracz może wybrać w danym wierszu: tylko rzeczy kupione w garażu
    (niebieski quad zawsze, żeby gracze różnili się od razu)."""
    g = garaz.stan(zapis)
    if co == "model":
        return [m for m in garaz.KOLEJNOSC_MODELI if m in g["modele"]]
    lista = [k for k in garaz.WYGLAD[co] if k in g["kupione"][co]]
    if co == "quad" and "NIEBIESKI" not in lista:
        lista.append("NIEBIESKI")
    return lista


def popraw(zapis, c):
    """Wybór po zmianie zapisu/modelu: tylko kupione rzeczy, części bez powtórek i nie więcej niż slotów."""
    for co in ["model"] + [k for k, _ in WYGLAD_WIERSZE]:
        op = opcje(zapis, co)
        if c.get(co) not in op:
            c[co] = op[0]
    kupione = garaz.stan(zapis)["akcesoria"]["kupione"]
    cz = []
    for k in c.get("czesci", []):
        if k in kupione and k not in cz:
            cz.append(k)
    c["czesci"] = cz[:garaz.MODELE[c["model"]]["sloty"]]


def wyglad_gracza(c):
    """Kolory rysunku yetiego dla jednego gracza (jak garaz.zastosuj_wyglad, ale bez zapisu)."""
    w = dict(yq.WYGLAD)
    w["quad"], w["quad_ciemny"] = garaz.KOLORY_QUADA[c["quad"]]
    w["szalik"] = garaz.KOLORY_SZALIKA[c["szalik"]]
    w["futro"], w["futro_cien"], w["twarz"] = garaz.SKINY[c["skin"]]
    w["proporczyk"] = garaz.KOLORY_PROPORCZYKA[c["proporczyk"]]
    w["slad"] = garaz.SLADY[c["slad"]]
    w["kask"] = "kask" in c["czesci"]
    w["lancuchy"] = "lancuchy" in c["czesci"]
    w["model"] = c["model"]
    return w


class Split:
    def __init__(self, demo, dane):
        self.demo, self.dane = demo, dane
        self.buf = None
        self.pad_skok = {}
        if not getattr(demo, "split_gracze", None):                   # wybór pamiętany do wyjścia z gry
            demo.split_gracze = gracze_domyslni(demo.zapis)
        self.gracze = demo.split_gracze
        for c in self.gracze:
            popraw(demo.zapis, c)
        self.gry = []
        self.wyjscie = False                                          # B na padzie w garażu: powrót do menu
        self.garaz()

    # ---- garaż dwóch graczy (przed jazdą)
    def garaz(self):
        self.faza = "garaz"
        self.wiersz = [0, 0]
        self.gotowy = [False, False]
        self.edycja = None                                            # który gracz wpisuje nazwę
        self.t = 0.0
        self.pad_menu = {}

    def wiersze(self, i):
        c = self.gracze[i]
        w = [("nazwa", "NAZWA"), ("model", "QUAD")] + WYGLAD_WIERSZE
        w += [(("czesc", n), "CZĘŚĆ %d" % (n + 1)) for n in range(garaz.MODELE[c["model"]]["sloty"])]
        return w + [("gotowy", "GOTOWY")]

    def wartosc(self, i, co):
        c = self.gracze[i]
        if co == "nazwa":
            return c["nazwa"] + ("_" if self.edycja == i and int(self.t * 3) % 2 == 0 else "")
        if co == "model":
            return garaz.MODELE[c["model"]]["nazwa"]
        if isinstance(co, tuple):
            n = co[1]
            return garaz.AKCESORIA[c["czesci"][n]]["nazwa"] if n < len(c["czesci"]) else "BRAK"
        if co == "gotowy":
            return "TAK!" if self.gotowy[i] else "nie"
        return c[co]

    def zmien(self, i, kier):
        c = self.gracze[i]
        co = self.wiersze(i)[self.wiersz[i]][0]
        if co in ("nazwa", "gotowy"):
            return
        if isinstance(co, tuple):                                     # slot części: BRAK + kupione nieużyte gdzie indziej
            n = co[1]
            kupione = [k for k in garaz.KOLEJNOSC_AKCESORIOW if k in garaz.stan(self.demo.zapis)["akcesoria"]["kupione"]]
            obecna = c["czesci"][n] if n < len(c["czesci"]) else None
            inne = [k for j, k in enumerate(c["czesci"]) if j != n]
            op = [None] + [k for k in kupione if k not in inne]
            nowa = op[(op.index(obecna) + kier) % len(op)]
            cz = [k for j, k in enumerate(c["czesci"]) if j != n]
            if nowa:
                cz.insert(min(n, len(cz)), nowa)
            c["czesci"] = cz
        else:
            op = opcje(self.demo.zapis, co)
            c[co] = op[(op.index(c[co]) + kier) % len(op)]
            if co == "model":                                         # inny model: inna liczba slotów
                popraw(self.demo.zapis, c)
                self.wiersz[i] = min(self.wiersz[i], len(self.wiersze(i)) - 1)
        self.gotowy[i] = False

    def akcja(self, i, z_pada=False):
        co = self.wiersze(i)[self.wiersz[i]][0]
        if co == "nazwa":
            c = self.gracze[i]
            if z_pada:                                                # pad nie ma klawiatury: kolejne gotowe nazwy
                n = NAZWY_PADA.index(c["nazwa"]) + 1 if c["nazwa"] in NAZWY_PADA else 0
                c["nazwa"] = NAZWY_PADA[n % len(NAZWY_PADA)]
            else:
                self.edycja = i
            self.gotowy[i] = False
            return
        if co == "gotowy" or z_pada:
            self.gotowy[i] = not self.gotowy[i]
        else:                                                         # akcja na zwykłym wierszu = od razu do GOTOWY
            self.wiersz[i] = len(self.wiersze(i)) - 1
            self.gotowy[i] = True
        if all(self.gotowy):
            self.start()

    def pisze(self):
        """Czy ktoś wpisuje nazwę (wtedy klawisze idą do nazwy, a nie do skrótów gry)."""
        return self.faza == "garaz" and self.edycja is not None

    def tekst(self, e):
        c = self.gracze[self.edycja]
        if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE, pygame.K_TAB):
            c["nazwa"] = c["nazwa"].strip() or NAZWY[self.edycja]
            self.edycja = None
        elif e.key == pygame.K_BACKSPACE:
            c["nazwa"] = c["nazwa"][:-1]
        elif e.unicode and e.unicode.isprintable() and len(c["nazwa"]) < NAZWA_MAX:
            c["nazwa"] = (c["nazwa"] + e.unicode).upper()

    def key_garaz(self, k):
        if k == pygame.K_ESCAPE:
            return "menu"
        for i in range(2):
            kl = KLAWISZE_GARAZU[i]
            n = len(self.wiersze(i))
            if k in kl["gora"]:
                self.wiersz[i] = (self.wiersz[i] - 1) % n
            elif k in kl["dol"]:
                self.wiersz[i] = (self.wiersz[i] + 1) % n
            elif k in kl["lewo"]:
                self.zmien(i, -1)
            elif k in kl["prawo"]:
                self.zmien(i, 1)
            elif k in kl["akcja"]:
                self.akcja(i)
                return None
        return None

    def pady_garaz(self):
        """Pady w garażu: krzyżak/gałka = wiersze i wartości, A = wybierz/gotowy, B = wyjście."""
        lista = [c for c in getattr(self.demo.pady, "pady", {}).values()]
        for n, c in enumerate(lista[:2]):
            i = 1 if n == 0 else 0
            try:
                if not c.attached():
                    continue
                lx = c.get_axis(pygame.CONTROLLER_AXIS_LEFTX) / 32767
                ly = c.get_axis(pygame.CONTROLLER_AXIS_LEFTY) / 32767
                stan = {"gora": ly < -PROG or c.get_button(pygame.CONTROLLER_BUTTON_DPAD_UP),
                        "dol": ly > PROG or c.get_button(pygame.CONTROLLER_BUTTON_DPAD_DOWN),
                        "lewo": lx < -PROG or c.get_button(pygame.CONTROLLER_BUTTON_DPAD_LEFT),
                        "prawo": lx > PROG or c.get_button(pygame.CONTROLLER_BUTTON_DPAD_RIGHT),
                        "akcja": c.get_button(pygame.CONTROLLER_BUTTON_A),
                        "wyjdz": c.get_button(pygame.CONTROLLER_BUTTON_B)}
            except Exception:
                continue
            for co, teraz in stan.items():
                teraz = bool(teraz)
                nowe = teraz and not self.pad_menu.get((n, co))
                self.pad_menu[(n, co)] = teraz
                if not nowe or self.faza != "garaz":
                    continue
                if co == "wyjdz":
                    return "menu"
                if co == "akcja":
                    self.akcja(i, z_pada=True)
                elif co in ("lewo", "prawo"):
                    self.zmien(i, -1 if co == "lewo" else 1)
                else:
                    self.wiersz[i] = (self.wiersz[i] + (1 if co == "dol" else -1)) % len(self.wiersze(i))
        return None

    def profil_gracza(self, c):
        """Profil jazdy z wyborem gracza: kopia garażu w kopii zapisu, prawdziwy zapis bez zmian."""
        z = dict(self.demo.zapis)
        z["garaz"] = copy.deepcopy(self.demo.zapis.get("garaz", {}))
        g = garaz.stan(z)
        g["model"] = c["model"]
        g["akcesoria"]["zalozone"] = list(c["czesci"])
        g["zestawy"][c["model"]] = list(c["czesci"])
        prawdziwy = self.demo.zapis
        self.demo.zapis = z
        try:
            return self.demo.profil_quada()
        finally:
            self.demo.zapis = prawdziwy

    # ---- start i restart
    def start(self):
        self.faza, self.edycja = "jazda", None
        self.wyglady = [wyglad_gracza(c) for c in self.gracze]
        self.gry = []
        for i in range(2):
            g = pz.PoziomGra(self.dane, quad=dict(self.profil_gracza(self.gracze[i])))
            g.hud = lambda scr: None                                  # HUD rysujemy sami, mniejszy
            g.duch, g.pokaz_ducha = None, False
            g.sekrety = []                                            # sekrety odkrywa się w zwykłej jeździe
            g.snd.muted = self.demo.cisza or i == 1                   # dźwięki tylko z jednego przejazdu
            g.podpowiedz = g.podpowiedz_over = ""
            g.st = "start"
            self.gry.append(g)
        self.odl, self.kolejnosc, self.koniec_t = ODLICZANIE, [], 0.0

    # ---- pady: pierwszy pad = gracz 2, drugi = gracz 1
    def pady(self):
        stan = [{"gaz": False, "hamulec": False, "salto": False, "skok": False, "super": False} for _ in range(2)]
        lista = [c for c in getattr(self.demo.pady, "pady", {}).values()]
        for n, c in enumerate(lista[:2]):
            gracz = 1 if n == 0 else 0
            try:
                if not c.attached():
                    continue
                lx = c.get_axis(pygame.CONTROLLER_AXIS_LEFTX) / 32767
                ly = c.get_axis(pygame.CONTROLLER_AXIS_LEFTY) / 32767
                s = stan[gracz]
                s["gaz"] = lx > PROG or c.get_button(pygame.CONTROLLER_BUTTON_DPAD_RIGHT)
                s["hamulec"] = lx < -PROG or c.get_button(pygame.CONTROLLER_BUTTON_DPAD_LEFT)
                s["salto"] = ly > PROG or c.get_button(pygame.CONTROLLER_BUTTON_DPAD_DOWN)
                for co, przycisk in (("skok", pygame.CONTROLLER_BUTTON_A), ("super", pygame.CONTROLLER_BUTTON_X)):
                    teraz = bool(c.get_button(przycisk))
                    s[co] = teraz and not self.pad_skok.get((n, co))    # tylko przy wciśnięciu
                    self.pad_skok[(n, co)] = teraz
            except Exception:
                pass
        return stan

    def tick(self, dt):
        if self.faza == "garaz":
            self.t += dt
            if self.pady_garaz() == "menu":
                self.wyjscie = True
            return
        k = pygame.key.get_pressed()
        pady = self.pady()
        if self.odl > 0:
            self.odl -= dt
            if self.odl <= 0:
                for g in self.gry:
                    g.st = "play"
        for i, g in enumerate(self.gry):
            kl, p = KLAWISZE[i], pady[i]
            g.gas = any(k[x] for x in kl["gaz"]) or p["gaz"]
            g.brk = any(k[x] for x in kl["hamulec"]) or p["hamulec"]
            g.dol = any(k[x] for x in kl["salto"]) or p["salto"]
            if g.st == "play" and p["skok"]:
                g.jq = .15
            if g.st == "play" and p["super"]:
                g.uzyj_super()
            d = dt * pz.TEMPO_GRY
            if g.zwolnienie > 0:
                g.zwolnienie -= dt
                d = dt * pz.ZWOLNIENIE_TEMPO
            przed = g.st
            self.rysuj_jako(i, g.tick, d)
            if przed == "play" and g.st == "done":
                self.kolejnosc.append(i)
        if all(g.st in ("done", "over") and not g.wybuch_trwa() for g in self.gry):
            self.koniec_t += dt

    def rysuj_jako(self, i, f, *a):
        """Każdy gracz ma swój wygląd z garażu dwóch graczy: na czas jego klatki podmieniamy kolory."""
        stary = dict(yq.WYGLAD)
        yq.WYGLAD.update(self.wyglady[i] if getattr(self, "wyglady", None) else (WYGLAD_P2 if i else {}))
        try:
            return f(*a)
        finally:
            yq.WYGLAD.clear()
            yq.WYGLAD.update(stary)

    def key(self, k):
        if self.faza == "garaz":
            return self.key_garaz(k)
        if k == pygame.K_ESCAPE:
            return "menu"
        if self.koniec_t > .6 and k in (pygame.K_RETURN, pygame.K_SPACE):
            self.start()
            return None
        if self.koniec_t > .6 and k == pygame.K_TAB:                  # po wyścigu: z powrotem do garażu
            self.garaz()
            return None
        for i, g in enumerate(self.gry):
            if g.st != "play":
                continue
            if k in KLAWISZE[i]["skok"]:
                g.jq = .15
            elif k in KLAWISZE[i]["super"]:
                g.uzyj_super()
        return None

    # ---- rysowanie
    def draw(self, scr):
        W, H = scr.get_size()
        if self.faza == "garaz":
            return self.draw_garaz(scr, W, H)
        if self.buf is None or self.buf.get_size() != (W, H):
            self.buf = pygame.Surface((W, H))
        h2 = H // 2
        for i, g in enumerate(self.gry):
            self.rysuj_jako(i, g.draw_kadr, self.buf)
            ys = (g.Y["y"] - g.camYs) / pz.ZOOM                       # gdzie na pełnym kadrze jest yeti
            gora = int(max(0, min(H - h2, ys - h2 * .62)))
            scr.blit(self.buf, (0, i * h2), (0, gora, W, h2))
            self.draw_hud(scr, i, g, i * h2, W, h2)
        pygame.draw.rect(scr, O, (0, h2 - 3, W, 6))
        if self.odl > 0:
            n = min(3, int(self.odl / (ODLICZANIE / 3)) + 1)
            for i in range(2):
                txt(scr, str(n), W / 2, i * h2 + h2 / 2, 70, YEL)
        if self.koniec_t > .3:
            self.draw_wynik(scr, W, H)

    def draw_hud(self, scr, i, g, y0, W, h2):
        kol = KOLORY[i]
        pygame.draw.rect(scr, kol, (0, y0, 8, h2))
        txt(scr, self.gracze[i]["nazwa"], 22, y0 + 18, 20, kol, "l")
        for n in range(max(g.lives, 0)):                              # serca
            x = 170 + n * 22
            pygame.draw.circle(scr, (255, 90, 90), (x - 4, y0 + 16), 6)
            pygame.draw.circle(scr, (255, 90, 90), (x + 4, y0 + 16), 6)
            pygame.draw.polygon(scr, (255, 90, 90), [(x - 10, y0 + 18), (x + 10, y0 + 18), (x, y0 + 28)])
        txt(scr, pz.mmss(g.time, True) if hasattr(pz, "mmss") else "%.1f" % g.time, W / 2, y0 + 18, 22, (255, 255, 255))
        start, meta = self.dane["start"], self.dane["meta"]           # pasek postępu
        dl = max(1, meta - start)
        bx, by, bw = W - 250, y0 + 14, 220
        pygame.draw.rect(scr, (30, 40, 60), (bx, by, bw, 8), border_radius=4)
        for j, gg in enumerate(self.gry):
            u = max(0, min(1, (gg.Y["x"] - gg.dx - start) / dl)) if hasattr(gg, "dx") else 0
            pygame.draw.circle(scr, KOLORY[j], (int(bx + u * bw), by + 4), 6 if j == i else 4)
        txt(scr, "%d km/h" % max(0, round(g.Y["v"] / 10)), W - 40, y0 + h2 - 22, 18, (255, 255, 255), "r")
        if g.st == "done":
            miejsce = self.kolejnosc.index(i) + 1 if i in self.kolejnosc else 0
            txt(scr, "META! %s" % ("1. MIEJSCE" if miejsce == 1 else "2. MIEJSCE"), W / 2, y0 + h2 / 2 - 20, 40, YEL)
        elif g.st == "over" and not g.wybuch_trwa():
            txt(scr, "KONIEC JAZDY", W / 2, y0 + h2 / 2 - 20, 40, (255, 107, 94))
            txt(scr, g.reason or "", W / 2, y0 + h2 / 2 + 16, 18, (200, 225, 255))

    def draw_wynik(self, scr, W, H):
        r = pygame.Rect(W / 2 - 230, H / 2 - 80, 460, 160)
        pygame.draw.rect(scr, (18, 30, 56), r, border_radius=14)
        pygame.draw.rect(scr, YEL, r, 3, border_radius=14)
        if self.kolejnosc:
            w = self.kolejnosc[0]
            txt(scr, "WYGRYWA %s!" % self.gracze[w]["nazwa"], W / 2, H / 2 - 44, 36, KOLORY[w])
            czasy = "   ".join("%s: %s" % (self.gracze[i]["nazwa"], ("%.1f s" % self.gry[i].time) if self.gry[i].st == "done" else "—")
                               for i in range(2))
            txt(scr, czasy, W / 2, H / 2 + 2, 18, (255, 255, 255))
        else:
            txt(scr, "NIKT NIE DOJECHAŁ!", W / 2, H / 2 - 44, 34, (255, 107, 94))
            txt(scr, "Baca zamknął schronisko.", W / 2, H / 2 + 2, 18, (255, 255, 255))
        txt(scr, "ENTER: JESZCZE RAZ   TAB: GARAŻ   ESC: MENU", W / 2, H / 2 + 46, 18, YEL)

    # ---- rysowanie garażu dwóch graczy
    def draw_garaz(self, scr, W, H):
        scr.fill((22, 30, 52))
        for x in range(0, W, 48):                                     # deski ściany garażu
            pygame.draw.rect(scr, (28, 38, 64) if x // 48 % 2 else (24, 34, 58), (x, 0, 48, H))
        txt(scr, "DWÓCH GRACZY: GARAŻ", W / 2, 24, 28, YEL)
        txt(scr, self.dane.get("nazwa", ""), W / 2, 50, 15, (200, 225, 255))
        pw = W // 2
        for i in range(2):
            self.draw_panel(scr, i, i * pw, pw, H)
        pygame.draw.rect(scr, O, (pw - 2, 64, 4, H - 100))
        txt(scr, "GRACZ 1: W/S  A/D  E wybierz      GRACZ 2: STRZAŁKI  ENTER wybierz      ESC: MENU",
            W / 2, H - 18, 13, (200, 225, 255))

    def draw_panel(self, scr, i, x0, pw, H):
        c, kol = self.gracze[i], KOLORY[i]
        stary = dict(yq.WYGLAD)                                       # podgląd yetiego w kolorach gracza
        yq.WYGLAD.update(wyglad_gracza(c))
        try:
            img, org = yq.yeti_surface(0, self.t, 0)
        finally:
            yq.WYGLAD.clear()
            yq.WYGLAD.update(stary)
        bob = math.sin(self.t * 2.2 + i) * 2
        cx = x0 + pw / 2
        pygame.draw.ellipse(scr, (14, 20, 36), (cx - 80, 176, 160, 18))
        scr.blit(img, (int(cx - org[0]), int(184 - org[1] + bob)))
        txt(scr, "GRACZ %d" % (i + 1), x0 + 16, 78, 16, kol, "l")
        m = garaz.MODELE[c["model"]]
        for n, (nazwa, v) in enumerate(zip(garaz.NAZWY_STATOW, m["staty"])):   # staty modelu
            y = 100 + n * 15
            txt(scr, nazwa[:6], x0 + pw - 120, y, 11, (200, 225, 255), "r")
            for k in range(5):
                pygame.draw.rect(scr, kol if k < v else (40, 52, 80), (x0 + pw - 112 + k * 16, y - 5, 13, 9))
        y = 214
        for n, (co, etykieta) in enumerate(self.wiersze(i)):
            akt = n == self.wiersz[i]
            if akt:
                pygame.draw.rect(scr, (44, 62, 104), (x0 + 14, y - 11, pw - 28, 22), border_radius=6)
                pygame.draw.rect(scr, kol, (x0 + 14, y - 11, pw - 28, 22), 2, border_radius=6)
            txt(scr, etykieta, x0 + 26, y, 15, YEL if akt else (200, 225, 255), "l")
            wart = self.wartosc(i, co)
            if co == "gotowy":
                kolw = (120, 230, 120) if self.gotowy[i] else (255, 255, 255)
            else:
                kolw = (255, 255, 255)
            pokaz = ("< %s >" % wart) if akt and co not in ("nazwa", "gotowy") else wart
            txt(scr, pokaz, x0 + pw - 26, y, 15, kolw, "r")
            y += 23
        if self.gotowy[i]:
            txt(scr, "GOTOWY!", cx, y + 14, 26, (120, 230, 120))
        elif self.edycja == i:
            txt(scr, "wpisz nazwę, ENTER = koniec", cx, y + 14, 14, YEL)
