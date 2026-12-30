#!/usr/bin/env python3
"""
YETI NA QUADZIE – edytor poziomów (wersja 1)

Pliki yeti_edytor.py i poziom.py muszą leżeć obok yeti_na_quadzie.py.

Uruchomienie:
    python yeti_edytor.py                          nowy poziom (nazwę nadasz przy pierwszym zapisie)
    python yeti_edytor.py poziomy/poziom_01.json   edycja istniejącego poziomu

Mysz:
    lewy przycisk       wstaw element wybranego narzędzia / przeciągnij istniejący
    prawy przycisk      usuń element pod kursorem
    kółko               przybliż / oddal
    środkowy przycisk   przesuń widok (albo strzałki / WASD)

Klawisze:
    1–9, 0, C, B, N, V, X, K  wybór narzędzia (lista na pasku u góry)
    [  ]                niższa / wyższa skocznia pod kursorem (z Shiftem: węższa / szersza)
    +  -                limit czasu „do zamknięcia” (co 5 s)
    T                   przejedź od miejsca pod kursorem
    Enter               przejedź od startu
    Tab / Esc           (w trakcie jazdy) powrót do edytora
    Ctrl+S              zapisz (przy pierwszym zapisie pyta o nazwę)
    Ctrl+Shift+S        zapisz jako (nowa nazwa)
    Ctrl+O              otwórz poziom z folderu poziomy/
    Ctrl+N              nowy poziom
    Ctrl+Z / Ctrl+Y     cofnij / ponów
    Shift + przeciągnij zaznacz fragment trasy (Del usuwa, Esc odznacza)
    przeciągnij (oscypek, owca, baran, świerk)  pędzel: rząd obiektów wzdłuż ruchu myszy
    O                   oscypki wzdłuż śladu ostatniej jazdy testowej (w zaznaczeniu albo na całym śladzie)
    U                   usuń oscypki z zaznaczenia (bez zaznaczenia: wszystkie na ekranie)
    ,  .                odstęp oscypków (pędzel i ślad)
    Ctrl+C / Ctrl+X     kopiuj / wytnij zaznaczony fragment
    Ctrl+V              wklej fragment pod kursorem (reszta trasy odsuwa się w prawo)
    F1 lub H            pomoc        Esc               wyjście
"""
import copy
import glob
import math
import os
import sys
import unicodedata

import pygame

import pasek_tytulu
import poziom as pz
import yeti_na_quadzie as yq
from yeti_na_quadzie import YEL, ICE, ICE_TXT, RED, O, txt

GW, GH = yq.W, yq.H          # rozdzielczość gry (jazda testowa)
W, H = 1600, 900             # okno edytora, ustawiane w main() według ekranu
U = 1.0                      # skala napisów i pasków edytora


def u(n):
    """Rozmiar w pikselach przeskalowany do wielkości okna."""
    return max(1, int(round(n * U)))


def ustaw_okno(w, h):
    global W, H, U
    W, H = w, h
    U = max(1.0, h / 600)

if getattr(sys, "frozen", False):          # uruchomione jako .exe: pliki leżą obok exe
    KATALOG = os.path.dirname(os.path.abspath(sys.executable))
else:
    KATALOG = os.path.dirname(os.path.abspath(__file__))
POZIOMY = os.path.join(KATALOG, "poziomy")
DOMYSLNY = os.path.join(POZIOMY, "nowy_poziom.json")


def nazwa_pliku(nazwa):
    """„Krupówki o świcie” -> „krupowki_o_swicie”."""
    t = nazwa.strip().lower().replace("ł", "l")
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    t = "".join(c if c.isalnum() else "_" for c in t)
    while "__" in t:
        t = t.replace("__", "_")
    return t.strip("_")

# (narzędzie, nazwa na pasku, klawisz)
NARZEDZIA = [
    ("teren", "Teren", pygame.K_1),
    ("lod", "Lód", pygame.K_2),
    ("zaspa", "Zaspa", pygame.K_3),
    ("oaza", "Oaza", pygame.K_q),
    ("piaski", "Piaski", pygame.K_r),
    ("grobowiec", "Jaskinia", pygame.K_l),
    ("skocznia", "Skocznia", pygame.K_4),
    ("przepasc", "Przepaść", pygame.K_5),
    ("kloda", "Kłoda", pygame.K_6),
    ("owca", "Owca", pygame.K_7),
    ("baran", "Baran", pygame.K_8),
    ("oscypek", "Oscypek", pygame.K_9),
    ("zloty", "Złoty", pygame.K_0),
    ("checkpoint", "Punkt", pygame.K_c),
    ("start", "Start", pygame.K_b),
    ("meta", "Meta", pygame.K_n),
    ("drzewo", "Świerk", pygame.K_v),
    ("cepr", "Cepr", pygame.K_x),
    ("kozica", "Kozica", pygame.K_k),
    ("platforma", "Platforma", pygame.K_p),
    ("winda", "Winda", pygame.K_j),
]
KLAWISZ = {"teren": "1", "lod": "2", "zaspa": "3", "oaza": "Q", "piaski": "R", "grobowiec": "L", "skocznia": "4", "przepasc": "5", "kloda": "6",
           "owca": "7", "baran": "8", "oscypek": "9", "zloty": "0", "checkpoint": "C",
           "start": "B", "meta": "N", "drzewo": "V", "cepr": "X", "kozica": "K", "platforma": "P",
           "winda": "J"}
ZAKRESY = ("lod", "zaspa", "oaza", "piaski", "grobowiec", "przepasc")             # narzędzia malowane przeciągnięciem
WISZACE = ("oscypek", "zloty")                      # obiekty zawieszone nad ziemią
PEDZEL = {"oscypek": None, "owca": 110, "baran": 160, "drzewo": 140}   # None = odstęp oscypków (, .)
ODSTEP_OSCYPKOW = 70
OSCYPEK_NAD_SLADEM = 60                                # środek yetiego nad śladem kół (tam gra zbiera)
NAZWY_EGIPT = {"grobowiec": "Grobowiec", "zaspa": "Wydma", "kloda": "Blok", "owca": "Skarabeusz", "baran": "Wielbłąd",   # pasek w Egipcie
               "drzewo": "Palma", "cepr": "Mumia", "kozica": "Skoczek"}
KOLOR = {"owca": (246, 244, 236), "baran": (196, 160, 98), "oscypek": (222, 168, 92), "zloty": YEL,
         "kloda": (128, 82, 46), "checkpoint": (90, 200, 120), "drzewo": (47, 107, 115)}

POMOC = [
    "LPM: wstaw / przeciągnij    PPM: usuń    kółko: zoom    środkowy lub strzałki: przesuń",
    "1 teren  2 lód  3 zaspa  4 skocznia  5 przepaść  6 kłoda  7 owca  8 baran",
    "9 oscypek  0 złoty oscypek  C punkt kontrolny  B start  N meta  V świerk",
    "Q oaza (Egipt: woda chłodzi silnik)    R ruchome piaski (stój dłużej = wciąga)    L jaskinia/grobowiec (sufit)    F7 kraina: Tatry / Egipt",
    "X cepr    K kozica    P platforma (przeciągnij od końca do końca, środek przesuwa całą)    J winda ([ ] wysokość, Shift = ×5)",
    "[ ] wysokość skoczni (Shift: szerokość)    + - limit czasu",
    "T: jedź od kursora    Enter: jedź od startu    Tab: wróć do edytora",
    "Po dojechaniu do schroniska w jeździe testowej: G ustawia twój czas jako złoty medal",
    "Ctrl+N nowy poziom    Ctrl+S zapisz    Ctrl+Shift+S zapisz jako    Ctrl+O otwórz",
    "Shift + przeciągnij: zaznacz fragment    Ctrl+C / Ctrl+X kopiuj / wytnij    Ctrl+V wklej pod kursorem",
    "PĘDZEL: oscypek, owca, baran, świerk – przeciągnij myszą, a obiekty stawiają się rzędem    , .  odstęp oscypków",
    "O: oscypki wzdłuż śladu ostatniej jazdy testowej (w zaznaczeniu albo na całym)    U: usuń oscypki z zaznaczenia",
    "Ctrl+Z cofnij    Ctrl+Y ponów    Esc wyjście",
]


class Edytor:
    def __init__(self, sciezka):
        self.sciezka = sciezka                        # None = nowy poziom bez nazwy
        if sciezka and os.path.exists(sciezka):
            self.d = pz.wczytaj(sciezka)
            self.info = "Wczytano " + os.path.basename(sciezka)
        else:
            self.d = pz.nowy_poziom()
            self.info = "Nowy poziom: Ctrl+S nada mu nazwę"
        self.new_warn = 0.0
        self.T = pz.Teren(self.d)
        self.sky0 = yq.sky_surface()
        self.sky = None
        self.tool = "teren"
        self.z = .5 * U                               # zoom
        self.camx, self.camy = -100.0, -150.0         # lewy górny róg widoku w świecie
        self.undo, self.redo = [], []
        self.dirty = False
        self.drag = None                              # co jest przeciągane
        self.pan = None
        self.range_start = None
        self.zazn_start = None                        # Shift+przeciąganie: początek zaznaczenia
        self.zazn = None                              # zaznaczony fragment trasy (a, b)
        self.schowek = None                           # skopiowany fragment
        self.help = False
        self.modal = None                             # okno: zapisz jako / otwórz
        self.quit_warn = 0.0
        self.game = None                              # tryb jazdy testowej
        self.imgs = {}
        self.pedzel = None                            # malowanie rzędu obiektów: (typ, ostatni x, ostatni y)
        self.slad = None                              # ślad ostatniej jazdy testowej [(x, y), ...]
        self.odstep = ODSTEP_OSCYPKOW
        self.center()

    def center(self):
        """Ustawia widok na starcie poziomu."""
        x = self.d["start"]
        self.camx = x - 300 / self.z
        self.camy = self.T.surface(x) - 300 / self.z

    # ---- współrzędne
    def ws(self, x, y):
        return ((x - self.camx) * self.z, (y - self.camy) * self.z)

    def sw(self, sx, sy):
        return (self.camx + sx / self.z, self.camy + sy / self.z)

    # ---- zmiany i historia
    def snapshot(self):
        self.undo.append(copy.deepcopy(self.d))
        if len(self.undo) > 200:
            self.undo.pop(0)
        self.redo.clear()

    def changed(self):
        self.d["teren"].sort()
        self.T = pz.Teren(self.d)
        self.dirty = True

    def do_undo(self, back=True):
        src, dst = (self.undo, self.redo) if back else (self.redo, self.undo)
        if src:
            dst.append(copy.deepcopy(self.d))
            self.d = src.pop()
            self.changed()
            self.info = "Cofnięto" if back else "Ponowiono"

    def save(self):
        os.makedirs(os.path.dirname(self.sciezka), exist_ok=True)
        pz.zapisz(self.d, self.sciezka)
        self.dirty = False
        self.info = "Zapisano " + os.path.relpath(self.sciezka, KATALOG)

    def new_level(self):
        """Ctrl+N: czysty poziom bez nazwy (nazwę nadaje pierwszy zapis)."""
        if self.dirty and self.new_warn <= 0:
            self.info = "Niezapisane zmiany! Ctrl+S zapisuje, Ctrl+N jeszcze raz zaczyna nowy poziom"
            self.new_warn = 3.0
            return
        self.sciezka = None
        self.d = pz.nowy_poziom()
        self.undo.clear()
        self.redo.clear()
        self.changed()
        self.dirty = False
        self.tool = "teren"
        self.center()
        self.info = "Nowy poziom: Ctrl+S nada mu nazwę"
        pygame.display.set_caption("Yeti na Quadzie – edytor: nowy poziom")

    # ---- okna: zapisz jako / otwórz
    def ask_save_as(self):
        start = "" if self.d.get("nazwa", "Nowy poziom") == "Nowy poziom" else self.d["nazwa"]
        self.modal = {"typ": "zapisz", "tekst": start, "uwaga": "", "nadpisz": None}
        pygame.key.start_text_input()

    def ask_open(self):
        pliki = sorted(glob.glob(os.path.join(POZIOMY, "*.json")) + glob.glob(os.path.join(POZIOMY, "*", "*.json")))
        if not pliki:
            self.info = "Brak poziomów w folderze poziomy/"
            return
        i = pliki.index(self.sciezka) if self.sciezka in pliki else 0
        self.modal = {"typ": "otworz", "lista": pliki, "i": i, "uwaga": ""}

    def modal_event(self, e):
        m = self.modal
        if e.type == pygame.TEXTINPUT and m["typ"] == "zapisz":
            if len(m["tekst"]) < 40:
                m["tekst"] += e.text
                m["nadpisz"] = None
            return
        if e.type != pygame.KEYDOWN:
            return
        if e.key == pygame.K_ESCAPE:
            self.modal = None
            pygame.key.stop_text_input()
            return
        if m["typ"] == "zapisz":
            if e.key == pygame.K_BACKSPACE:
                m["tekst"] = m["tekst"][:-1]
                m["nadpisz"] = None
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                plik = nazwa_pliku(m["tekst"])
                if not plik:
                    m["uwaga"] = "Wpisz nazwę poziomu"
                    return
                sciezka = os.path.join(POZIOMY, plik + ".json")
                if os.path.exists(sciezka) and sciezka != self.sciezka and m["nadpisz"] != sciezka:
                    m["uwaga"] = "Plik %s.json już istnieje. Enter jeszcze raz nadpisuje." % plik
                    m["nadpisz"] = sciezka
                    return
                self.d["nazwa"] = m["tekst"].strip()
                self.sciezka = sciezka
                self.modal = None
                pygame.key.stop_text_input()
                self.save()
                pygame.display.set_caption("Yeti na Quadzie – edytor: " + self.d["nazwa"])
        else:
            n = len(m["lista"])
            if e.key in (pygame.K_UP, pygame.K_w):
                m["i"] = (m["i"] - 1) % n
            elif e.key in (pygame.K_DOWN, pygame.K_s):
                m["i"] = (m["i"] + 1) % n
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                if self.dirty and m["uwaga"] == "":
                    m["uwaga"] = "Niezapisane zmiany przepadną. Enter jeszcze raz otwiera."
                    return
                self.sciezka = m["lista"][m["i"]]
                self.d = pz.wczytaj(self.sciezka)
                self.undo.clear()
                self.redo.clear()
                self.changed()
                self.dirty = False
                self.modal = None
                self.info = "Wczytano " + os.path.basename(self.sciezka)
                self.center()
                pygame.display.set_caption("Yeti na Quadzie – edytor: " + self.d["nazwa"])

    def draw_modal(self, scr):
        m = self.modal
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((8, 22, 43, 190))
        scr.blit(ov, (0, 0))
        r = pygame.Rect(W // 2 - u(300), H // 2 - u(150), u(600), u(300))
        pygame.draw.rect(scr, (22, 60, 102), r, border_radius=18)
        pygame.draw.rect(scr, (8, 22, 43), r, 4, border_radius=18)
        if m["typ"] == "zapisz":
            txt(scr, "ZAPISZ POZIOM JAKO", W / 2, r.y + u(40), u(28), (255, 255, 255))
            box = pygame.Rect(r.x + u(40), r.y + u(90), r.w - u(80), u(44))
            pygame.draw.rect(scr, (240, 246, 252), box, border_radius=8)
            kursor = "|" if int(pygame.time.get_ticks() / 500) % 2 else ""
            img = yq.font(u(22)).render(m["tekst"] + kursor, True, (18, 35, 58))
            scr.blit(img, (box.x + u(12), box.centery - img.get_height() // 2))
            plik = nazwa_pliku(m["tekst"]) or "..."
            txt(scr, "plik: poziomy/%s.json" % plik, W / 2, r.y + u(165), u(16), ICE_TXT)
            txt(scr, m["uwaga"], W / 2, r.y + u(205), u(16), YEL)
            txt(scr, "Enter: zapisz    Esc: anuluj", W / 2, r.bottom - u(30), u(16), (255, 255, 255))
        else:
            txt(scr, "OTWÓRZ POZIOM", W / 2, r.y + u(36), u(28), (255, 255, 255))
            lista, i = m["lista"], m["i"]
            od = max(0, min(i - 3, len(lista) - 7))
            for j, p in enumerate(lista[od:od + 7]):
                k = od + j
                col = YEL if k == i else (220, 235, 250)
                txt(scr, ("> " if k == i else "") + os.path.basename(p), W / 2, r.y + u(80) + j * u(24), u(17), col)
            txt(scr, m["uwaga"], W / 2, r.bottom - u(58), u(15), YEL)
            txt(scr, "Strzałki: wybierz    Enter: otwórz    Esc: anuluj", W / 2, r.bottom - u(28), u(15), (255, 255, 255))

    # ---- co jest pod kursorem
    def hit(self, mx, my):
        """Zwraca (rodzaj, element) najbliższy kursorowi albo None."""
        best, bd = None, u(14)
        surf = self.T.surface
        if self.tool == "teren":
            for p in self.d["teren"]:
                sx, sy = self.ws(*p)
                dd = math.hypot(sx - mx, sy - my)
                if dd < bd:
                    best, bd = ("punkt", p), dd
            if best:
                return best
        for o in self.d["obiekty"]:
            sx, sy = self.ws(o["x"], surf(o["x"]) - o["o"] - (14 if o["typ"] not in WISZACE else 0))
            dd = math.hypot(sx - mx, sy - my)
            if dd < bd + 6:
                best, bd = ("obiekt", o), dd
        for r in self.d["skocznie"]:
            sx, sy = self.ws(r["x"] + r["w"], surf(r["x"] + r["w"] - 1))
            dd = math.hypot(sx - mx, sy - my)
            if dd < bd + 6:
                best, bd = ("skocznia", r), dd
        for p in self.d.get("platformy", []):                        # końce platform
            for kind, x, y in (("plat_a", p["x0"], p["y0"]), ("plat_b", p["x1"], p["y1"])):
                sx, sy = self.ws(x, y)
                dd = math.hypot(sx - mx, sy - my)
                if dd < bd + 6:
                    best, bd = (kind, p), dd
        for key in ("start", "meta"):
            sx, sy = self.ws(self.d[key], surf(self.d[key]) - 40)
            dd = math.hypot(sx - mx, sy - my)
            if dd < bd + 10:
                best, bd = (key, None), dd
        if best:
            return best
        wx, wy = self.sw(mx, my)
        for p in self.d.get("platformy", []):                        # środek platformy
            if p["x0"] <= wx <= p["x1"]:
                py = p["y0"] + (p["y1"] - p["y0"]) * (wx - p["x0"]) / max(1, p["x1"] - p["x0"])
                if abs(py - wy) * self.z < u(10):
                    return ("platforma", p)
        if abs(wy - surf(wx)) * self.z < 40:          # zakresy przy powierzchni
            for g in self.d["przepasci"]:
                if g["x"] <= wx <= g["x"] + g["w"]:
                    return ("przepasc", g)
            for n in self.d["nawierzchnie"]:
                if n["x0"] <= wx <= n["x1"]:
                    return ("nawierzchnia", n)
        return None

    def delete(self, h):
        kind, el = h
        if kind == "punkt":
            if len(self.d["teren"]) <= 2:
                self.info = "Teren musi mieć co najmniej 2 punkty"
                return
            self.snapshot()
            self.d["teren"].remove(el)
        elif kind in ("start", "meta"):
            self.info = "Startu i mety nie usuwa się, można je przesunąć"
            return
        else:
            self.snapshot()
            lst = {"obiekt": "obiekty", "skocznia": "skocznie", "przepasc": "przepasci",
                   "nawierzchnia": "nawierzchnie", "plat_a": "platformy", "plat_b": "platformy",
                   "platforma": "platformy"}[kind]
            self.d[lst].remove(el)
        self.changed()

    # ---- obsługa myszy
    def toolbar_hit(self, mx, my):
        if my > u(30):
            return None
        bw = W / len(NARZEDZIA)
        i = int(mx // bw)
        return NARZEDZIA[i][0] if 0 <= i < len(NARZEDZIA) else None

    def mouse_down(self, e):
        mx, my = e.pos
        if e.button == 2:
            self.pan = (mx, my, self.camx, self.camy)
            return
        if e.button in (4, 5):
            return
        if e.button == 1:
            t = self.toolbar_hit(mx, my)
            if t:
                self.tool = t
                return
        if e.button == 1 and pygame.key.get_mods() & pygame.KMOD_SHIFT:   # zaznaczanie fragmentu
            self.zazn_start = self.sw(mx, my)[0]
            self.zazn = None
            return
        if e.button == 1:
            self.zazn = None
        h = self.hit(mx, my)
        if e.button == 3:
            if h:
                self.delete(h)
            return
        wx, wy = self.sw(mx, my)
        tool = self.tool
        if h and (h[0] == "platforma" or (h[0] in ("plat_a", "plat_b") and h[1].get("winda"))):
            self.snapshot()                                           # cała platforma / winda za myszką
            p = h[1]
            self.drag = ("plat_cala", (p, wx, wy, p["x0"], p["y0"], p["x1"], p["y1"]))
            return
        if h and h[0] in ("punkt", "obiekt", "skocznia", "start", "meta", "plat_a", "plat_b"):
            self.snapshot()
            self.drag = h
            return
        if tool == "teren":
            self.snapshot()
            p = [round(wx), round(wy)]
            self.d["teren"].append(p)
            self.drag = ("punkt", p)
            self.changed()
        elif tool in ZAKRESY:
            self.range_start = wx
        elif tool == "platforma":
            self.snapshot()
            p = {"x0": round(wx), "y0": round(wy), "x1": round(wx) + 1, "y1": round(wy)}
            self.d.setdefault("platformy", []).append(p)
            self.drag = ("plat_b", p)
            self.changed()
        elif tool == "winda":
            self.snapshot()
            y = round(min(wy, self.T.surface(wx) - 8))                # tam, gdzie klikniesz (nie niżej niż teren)
            self.d.setdefault("platformy", []).append(
                {"x0": round(wx) - 80, "y0": y, "x1": round(wx) + 80, "y1": y, "winda": {"dy": 250, "okres": 6}})
            self.changed()
            self.info = "Winda: przeciągnij ją myszką, [ ] zmienia wysokość. Dół windy ma się stykać z platformą/terenem, góra z platformą wyżej"
        elif tool == "skocznia":
            self.snapshot()
            self.d["skocznie"].append({"x": round(wx) - 180, "w": 180, "h": 60})
            self.changed()
        elif tool in ("start", "meta"):
            self.snapshot()
            self.d[tool] = round(wx)
            self.changed()
        else:
            self.snapshot()
            if tool in PEDZEL:                                        # pędzel: dalsze obiekty przy przeciąganiu
                self.pedzel = (tool, wx, wy)
            o = {"typ": tool, "x": round(wx), "o": 0}
            if tool in WISZACE:
                o["o"] = max(20, round(self.T.surface(wx) - wy))
            if tool == "kloda":
                o["w"] = 60
            self.d["obiekty"].append(o)
            self.changed()

    def mouse_up(self, e):
        mx, my = e.pos
        if e.button == 2:
            self.pan = None
        if e.button == 1 and self.pedzel:
            self.pedzel = None
        if e.button == 1 and self.zazn_start is not None:
            wx, _ = self.sw(mx, my)
            a, b = sorted((self.zazn_start, wx))
            self.zazn_start = None
            if (b - a) * self.z > 6:
                self.zazn = (round(a), round(b))
                self.info = "Zaznaczono %d px: Ctrl+C kopiuj, Ctrl+X wytnij, Del usuń" % (b - a)
            return
        if e.button == 1:
            if self.range_start is not None:
                wx, _ = self.sw(mx, my)
                a, b = sorted((self.range_start, wx))
                if (b - a) * self.z > 6:
                    self.snapshot()
                    if self.tool == "przepasc":
                        self.d["przepasci"].append({"x": round(a), "w": round(b - a)})
                    else:
                        self.d["nawierzchnie"].append({"typ": self.tool, "x0": round(a), "x1": round(b)})
                    self.changed()
                self.range_start = None
            if self.drag and self.drag[0] in ("plat_a", "plat_b"):       # platforma zawsze od lewej do prawej
                p = self.drag[1]
                if p["x1"] < p["x0"]:
                    p["x0"], p["y0"], p["x1"], p["y1"] = p["x1"], p["y1"], p["x0"], p["y0"]
                if p["x1"] - p["x0"] < 20:
                    self.d["platformy"].remove(p)
                    self.info = "Za krótka platforma: przeciągnij dłużej"
                self.changed()
            self.drag = None

    def mouse_move(self, e):
        mx, my = e.pos
        if self.pan:
            px, py, cx, cy = self.pan
            self.camx = cx - (mx - px) / self.z
            self.camy = cy - (my - py) / self.z
            return
        if self.pedzel:
            self.maluj(*self.sw(mx, my))
            return
        if not self.drag:
            return
        wx, wy = self.sw(mx, my)
        kind, el = self.drag
        if kind == "punkt":
            el[0], el[1] = round(wx), round(wy)
        elif kind == "obiekt":
            el["x"] = round(wx)
            if el["typ"] in WISZACE:
                el["o"] = max(20, round(self.T.surface(wx) - wy))
        elif kind == "skocznia":
            el["x"] = round(wx - el["w"])
        elif kind == "plat_cala":
            p, mx0, my0, x0, y0, x1, y1 = el
            ddx, ddy = round(wx - mx0), round(wy - my0)
            p.update(x0=x0 + ddx, y0=y0 + ddy, x1=x1 + ddx, y1=y1 + ddy)
        elif kind in ("plat_a", "plat_b"):
            k = "0" if kind == "plat_a" else "1"
            el["x" + k], el["y" + k] = round(wx), round(wy)
        else:
            self.d[kind] = round(wx)
        self.changed()

    # ---- pędzel i oscypki ze śladu
    def postaw(self, typ, x, y):
        o = {"typ": typ, "x": round(x), "o": 0}
        if typ in WISZACE:
            o["o"] = max(20, round(self.T.surface(x) - y))
        self.d["obiekty"].append(o)

    def maluj(self, wx, wy):
        """Pędzel: kolejne obiekty co odstęp wzdłuż drogi myszy."""
        typ, lx, ly = self.pedzel
        krok = PEDZEL[typ] or self.odstep
        dl = math.hypot(wx - lx, wy - ly) if typ in WISZACE else abs(wx - lx)
        n = int(dl // krok)
        for i in range(1, n + 1):
            f = i * krok / dl
            self.postaw(typ, lx + (wx - lx) * f, ly + (wy - ly) * f)
        if n:
            f = n * krok / dl
            self.pedzel = (typ, lx + (wx - lx) * f, ly + (wy - ly) * f)
            self.changed()

    def zapamietaj_slad(self, g):
        """Po jeździe testowej: ślad kół (tylko do przodu; cofnięcia po wypadku pomijamy)."""
        pts, ost = [], -10 ** 9
        for x, y, _ in g.nagranie:
            if x > ost:
                pts.append((x, y))
                ost = x
        if len(pts) > 10:
            self.slad = pts
            self.info = "Zapisano ślad jazdy: O stawia na nim oscypki (zaznacz fragment Shiftem albo cały ślad)"

    def oscypki_ze_sladu(self):
        if not self.slad:
            self.info = "Najpierw przejedź poziom (T albo Enter), potem wróć Tabem i wciśnij O"
            return
        a, b = self.zazn or (-10 ** 9, 10 ** 9)
        stare = [o["x"] for o in self.d["obiekty"] if o["typ"] in WISZACE]
        self.snapshot()
        n, dl = 0, self.odstep                                        # pierwszy od razu na początku
        for (x0, y0), (x1, y1) in zip(self.slad, self.slad[1:]):
            dl += math.hypot(x1 - x0, y1 - y0)
            if dl < self.odstep or not a <= x1 <= b:
                continue
            dl = 0
            x = x1 + 10
            if any(abs(x - s) < 30 for s in stare):                   # tu już coś wisi
                continue
            self.postaw("oscypek", x, y1 - OSCYPEK_NAD_SLADEM)
            n += 1
        self.changed()
        self.info = "Postawiono %d oscypków co %d px wzdłuż śladu jazdy" % (n, self.odstep)

    def usun_oscypki(self):
        if self.zazn:
            a, b = self.zazn
        else:
            a, b = self.sw(0, 0)[0], self.sw(W, 0)[0]
        do = [o for o in self.d["obiekty"] if o["typ"] == "oscypek" and a <= o["x"] <= b]
        if not do:
            self.info = "Brak oscypków do usunięcia"
            return
        self.snapshot()
        for o in do:
            self.d["obiekty"].remove(o)
        self.changed()
        self.info = "Usunięto %d oscypków (%s)" % (len(do), "z zaznaczenia" if self.zazn else "z ekranu")

    def wheel(self, e):
        mx, my = pygame.mouse.get_pos()
        wx, wy = self.sw(mx, my)
        self.z = max(.05, min(3.0, self.z * (1.15 if e.y > 0 else 1 / 1.15)))
        self.camx, self.camy = wx - mx / self.z, wy - my / self.z

    # ---- kopiuj / wytnij / wklej fragment trasy
    def kopiuj(self, a, b):
        """Fragment trasy [a, b] do schowka, w układzie względem punktu (a, wysokość terenu w a)."""
        d, T = self.d, self.T
        ya, yb = T.base(a), T.base(b)
        teren = [[0, 0]] + [[p[0] - a, p[1] - ya] for p in d["teren"] if a < p[0] < b] + [[b - a, yb - ya]]
        self.schowek = {
            "w": b - a, "dh": yb - ya, "teren": teren,
            "nawierzchnie": [dict(n, x0=max(a, n["x0"]) - a, x1=min(b, n["x1"]) - a)
                             for n in d["nawierzchnie"] if n["x1"] > a and n["x0"] < b],
            "przepasci": [dict(g, x=max(a, g["x"]) - a, w=min(b, g["x"] + g["w"]) - max(a, g["x"]))
                          for g in d["przepasci"] if g["x"] + g["w"] > a and g["x"] < b],
            "skocznie": [dict(r, x=r["x"] - a) for r in d["skocznie"] if a <= r["x"] and r["x"] + r["w"] <= b],
            "obiekty": [dict(o, x=o["x"] - a) for o in d["obiekty"] if a <= o["x"] <= b],
            "platformy": [dict(p, x0=p["x0"] - a, x1=p["x1"] - a, y0=p["y0"] - ya, y1=p["y1"] - ya)
                          for p in d.get("platformy", []) if a <= p["x0"] and p["x1"] <= b],
        }

    def przesun_od(self, x, dx, dy):
        """Wszystko na prawo od x przesuwa o dx (teren też o dy). Zakresy przecinające x się rozciągają."""
        d = self.d
        for p in d["teren"]:
            if p[0] > x:
                p[0] += dx
                p[1] += dy
        for n in d["nawierzchnie"]:
            if n["x0"] >= x:
                n["x0"] += dx
            if n["x1"] > x:
                n["x1"] += dx
        for g in d["przepasci"]:
            if g["x"] >= x:
                g["x"] += dx
            elif g["x"] + g["w"] > x:
                g["w"] += dx
        for r in d["skocznie"]:
            if r["x"] >= x:
                r["x"] += dx
        for o in d["obiekty"]:
            if o["x"] > x:
                o["x"] += dx
        for k in ("start", "meta"):
            if d[k] > x:
                d[k] += dx
        for p in d.get("platformy", []):
            if p["x0"] > x:
                p["x0"] += dx
                p["x1"] += dx
                p["y0"] += dy
                p["y1"] += dy

    def wytnij(self, a, b):
        """Usuwa fragment [a, b] i dosuwa resztę trasy w lewo (i w pionie, żeby się łączyła)."""
        self.snapshot()
        d, T = self.d, self.T
        ya, yb = T.base(a), T.base(b)
        d["teren"] = [p for p in d["teren"] if not a <= p[0] <= b] + [[a, round(ya)], [b, round(yb)]]
        d["obiekty"] = [o for o in d["obiekty"] if not a <= o["x"] <= b]
        d["skocznie"] = [r for r in d["skocznie"] if not (a <= r["x"] and r["x"] + r["w"] <= b)]
        d["nawierzchnie"] = [n for n in d["nawierzchnie"] if not (a <= n["x0"] and n["x1"] <= b)]
        d["przepasci"] = [g for g in d["przepasci"] if not (a <= g["x"] and g["x"] + g["w"] <= b)]
        d["platformy"] = [p for p in d.get("platformy", []) if not (a <= p["x0"] and p["x1"] <= b)]
        for n in d["nawierzchnie"]:                                   # zakresy częściowo w środku: przycinamy
            if a < n["x1"] <= b:
                n["x1"] = a
            if a <= n["x0"] < b:
                n["x0"] = b
        for g in d["przepasci"]:
            if g["x"] < a < g["x"] + g["w"] <= b:
                g["w"] = a - g["x"]
            elif a <= g["x"] < b < g["x"] + g["w"]:
                g["w"], g["x"] = g["x"] + g["w"] - b, b
        d["teren"] = [p for p in d["teren"] if p[0] != a]               # punkt b zostaje i trafi w miejsce a
        self.przesun_od(b - 1, -(b - a), round(ya - yb))
        self.dedupe()
        self.changed()

    def wklej(self, x):
        """Wstawia fragment ze schowka w miejscu x i odsuwa resztę trasy w prawo."""
        c = self.schowek
        self.snapshot()
        d, T = self.d, self.T
        y = T.base(x)
        self.przesun_od(x, c["w"], round(c["dh"]))
        d["teren"] += [[x + p[0], round(y + p[1])] for p in c["teren"]]
        d["nawierzchnie"] += [dict(n, x0=n["x0"] + x, x1=n["x1"] + x) for n in c["nawierzchnie"]]
        d["przepasci"] += [dict(g, x=g["x"] + x) for g in c["przepasci"]]
        d["skocznie"] += [dict(r, x=r["x"] + x) for r in c["skocznie"]]
        d["obiekty"] += [dict(o, x=o["x"] + x) for o in c["obiekty"]]
        d.setdefault("platformy", []).extend(
            dict(p, x0=p["x0"] + x, x1=p["x1"] + x, y0=round(p["y0"] + y), y1=round(p["y1"] + y))
            for p in c.get("platformy", []))
        self.dedupe()
        self.changed()
        self.zazn = (x, x + c["w"])
        self.info = "Wklejono %d px trasy (Ctrl+Z cofa)" % c["w"]

    def dedupe(self):
        """Jeden punkt terenu na jedno x."""
        seen = {}
        for p in sorted(self.d["teren"]):
            seen[p[0]] = p
        self.d["teren"] = [list(p) for p in sorted(seen.values())]

    # ---- klawiatura
    def key(self, e):
        ctrl = e.mod & pygame.KMOD_CTRL
        shift = e.mod & pygame.KMOD_SHIFT
        if ctrl and e.key == pygame.K_n:
            self.new_level()
        elif ctrl and e.key == pygame.K_s:
            if shift or self.sciezka is None:
                self.ask_save_as()
            else:
                self.save()
        elif ctrl and e.key in (pygame.K_c, pygame.K_x):
            if not self.zazn:
                self.info = "Najpierw zaznacz fragment: Shift + przeciągnij myszą"
            else:
                self.kopiuj(*self.zazn)
                if e.key == pygame.K_x:
                    self.wytnij(*self.zazn)
                    self.zazn = None
                    self.info = "Wycięto %d px trasy (Ctrl+V wkleja pod kursorem)" % self.schowek["w"]
                else:
                    self.info = "Skopiowano %d px trasy (Ctrl+V wkleja pod kursorem)" % self.schowek["w"]
        elif ctrl and e.key == pygame.K_v:
            if not self.schowek:
                self.info = "Schowek jest pusty: zaznacz fragment i wciśnij Ctrl+C"
            else:
                mx, _ = pygame.mouse.get_pos()
                self.wklej(round(self.sw(mx, 0)[0]))
        elif ctrl and e.key == pygame.K_o:
            self.ask_open()
        elif ctrl and e.key == pygame.K_z:
            self.do_undo(not shift)
        elif ctrl and e.key == pygame.K_y:
            self.do_undo(False)
        elif e.key == pygame.K_o and not ctrl:
            self.oscypki_ze_sladu()
        elif e.key == pygame.K_u and not ctrl:
            self.usun_oscypki()
        elif e.key in (pygame.K_COMMA, pygame.K_PERIOD):
            self.odstep = max(40, min(250, self.odstep + (10 if e.key == pygame.K_PERIOD else -10)))
            self.info = "Odstęp oscypków: %d px" % self.odstep
        elif e.key in (pygame.K_F1, pygame.K_h):
            self.help = not self.help
        elif e.key == pygame.K_F7:                                  # kraina poziomu
            import kraina
            k = self.d.get("kraina", "tatry")
            self.d["kraina"] = kraina.KRAINY[(kraina.KRAINY.index(k) + 1) % len(kraina.KRAINY)] if k in kraina.KRAINY else "tatry"
            if self.d["kraina"] == "tatry":
                self.d.pop("kraina")
            self.info = "Kraina: %s" % self.d.get("kraina", "tatry").upper()
        elif e.key == pygame.K_t:
            mx, _ = pygame.mouse.get_pos()
            self.play(self.sw(mx, 0)[0])
        elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.play(None)
        elif e.key in (pygame.K_LEFTBRACKET, pygame.K_RIGHTBRACKET):
            h = self.hit(*pygame.mouse.get_pos())
            if h and h[0] in ("plat_a", "plat_b", "platforma") and h[1].get("winda"):
                self.snapshot()
                w = h[1]["winda"]
                krok = 100 if shift else 20                                  # Shift: większy krok
                w["dy"] = max(40, min(2000, w["dy"] + (krok if e.key == pygame.K_RIGHTBRACKET else -krok)))
                self.changed()
                self.info = "Winda: wysokość %d px (górna platforma powinna być na y = %d)" % (
                    w["dy"], h[1]["y0"] - w["dy"])
            elif h and h[0] == "skocznia":
                self.snapshot()
                r, sgn = h[1], (1 if e.key == pygame.K_RIGHTBRACKET else -1)
                if shift:
                    end = r["x"] + r["w"]
                    r["w"] = max(60, min(500, r["w"] + 20 * sgn))
                    r["x"] = end - r["w"]                    # krawędź wybicia zostaje w miejscu
                else:
                    r["h"] = max(10, min(200, r["h"] + 10 * sgn))
                self.changed()
                self.info = "Skocznia: wysokość %d, szerokość %d" % (r["h"], r["w"])
            else:
                self.info = "Najedź kursorem na krawędź skoczni"
        elif e.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS, pygame.K_MINUS, pygame.K_KP_MINUS):
            self.snapshot()
            up = e.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS)
            self.d["limit_czasu"] = max(0, self.d["limit_czasu"] + (5 if up else -5))
            self.changed()
            self.info = "Limit czasu: %s" % (("%d s" % self.d["limit_czasu"]) if self.d["limit_czasu"] else "brak")
        elif e.key == pygame.K_DELETE:
            if self.zazn:
                self.wytnij(*self.zazn)
                self.info = "Usunięto zaznaczony fragment"
                self.zazn = None
                return None
            h = self.hit(*pygame.mouse.get_pos())
            if h:
                self.delete(h)
        elif e.key == pygame.K_ESCAPE and self.zazn:
            self.zazn = None
            self.info = "Odznaczono"
        elif e.key == pygame.K_ESCAPE:
            if self.dirty and self.quit_warn <= 0:
                self.info = "Niezapisane zmiany! Ctrl+S zapisuje, Esc jeszcze raz wychodzi bez zapisu"
                self.quit_warn = 3.0
            else:
                return "quit"
        else:
            for t, _, k in NARZEDZIA:
                if e.key == k and not ctrl:
                    self.tool = t
        return None

    def play(self, x):
        if x is not None:
            x = max(self.d["teren"][0][0] + 20, min(self.d["meta"] - 200, x))
        self.game_start = x
        self.game = pz.PoziomGra(copy.deepcopy(self.d), x)

    # ---- rysowanie edytora
    def egipt(self):
        return self.d.get("kraina") == "egipt"

    def icon(self, typ):
        key = (typ, round(self.z, 3), self.d.get("kraina", "tatry"))
        if key not in self.imgs:
            import kraina as kr
            eg = {"owca": kr.skarabeusz_surface, "baran": kr.wielblad_surface, "cepr": kr.mumia_surface,
                  "kozica": kr.skoczek_surface}
            if self.egipt() and typ in eg:                            # Egipt: skarabeusz, wielbłąd, mumia, skoczek
                img, org = kr._plik({"owca": "skarabeusz", "baran": "wielblad", "cepr": "mumia",
                                     "kozica": "skoczek"}[typ]) or eg[typ]()
            elif typ in ("owca", "baran"):
                img, org = pz.owca_surface(typ == "baran")
            elif typ == "cepr":
                img, org = pz.cepr_surface()
            elif typ == "kozica":
                img, org = pz.kozica_surface()
            elif typ in WISZACE:
                img = pz.oscypek_surface(typ == "zloty")
                org = (25, 12)
            else:
                img, org = None, None
            if img is not None:
                s = max(.25, self.z)
                img = pygame.transform.rotozoom(img, 0, s)
                org = (org[0] * s, org[1] * s)
            self.imgs[key] = (img, org)
        return self.imgs[key]

    def draw(self, scr):
        d, surf, z = self.d, self.T.surface, self.z
        kraina_ = self.d.get("kraina", "tatry")
        if self.sky is None or self.sky.get_size() != (W, H) or getattr(self, "sky_kraina", None) != kraina_:
            if kraina_ == "egipt":
                import kraina as kr
                self.sky = kr.niebo_surface(W, H)
            else:
                self.sky = pygame.transform.smoothscale(self.sky0, (W, H))
            self.sky_kraina = kraina_
        scr.blit(self.sky, (0, 0))
        x0, _ = self.sw(0, 0)
        x1, _ = self.sw(W, 0)
        step = 500                                                    # siatka co 500 px świata
        gx = math.floor(x0 / step) * step
        while gx < x1:
            sx, _ = self.ws(gx, 0)
            pygame.draw.line(scr, (170, 200, 225), (sx, u(30)), (sx, H - u(24)), 1)
            txt(scr, str(gx), sx + 4, u(44), u(12), (220, 235, 250), "l")
            gx += step
        n = int(W / 6) + 2                                            # teren
        xs = [x0 + i * 6 / z for i in range(n)]
        top = [self.ws(x, surf(x)) for x in xs]
        if self.egipt():                                              # Egipt: piasek zamiast śniegu
            import kraina as kr
            pygame.draw.polygon(scr, kr.PIASEK, top + [(top[-1][0], H + 10), (top[0][0], H + 10)])
            low = [(px, py + 60 * z) for px, py in top]
            pygame.draw.polygon(scr, kr.PIASEK_CIEMNY, low + [(low[-1][0], H + 10), (low[0][0], H + 10)])
        else:
            pygame.draw.polygon(scr, (250, 253, 255), top + [(top[-1][0], H + 10), (top[0][0], H + 10)])
        for n_ in d["nawierzchnie"]:                                  # lód, zaspy, oazy, ruchome piaski
            col = ICE if n_["typ"] == "lod" else (60, 172, 222) if n_["typ"] == "oaza" else \
                (150, 104, 58) if n_["typ"] == "piaski" else ((88, 60, 44) if self.egipt() else (38, 46, 62)) if n_["typ"] == "grobowiec" else \
                (252, 232, 180) if self.egipt() else (205, 215, 240)
            if n_["typ"] == "grobowiec":                              # sufit grobowca
                gora = [self.ws(x, surf(x) - pz.GROBOWIEC_WYS) for x in self.span(n_["x0"], n_["x1"], x0, x1)]
                if len(gora) > 1:
                    pygame.draw.lines(scr, (196, 150, 92) if self.egipt() else (190, 230, 250), False, gora, max(3, int(10 * z)))
            pts = [self.ws(x, surf(x) + 4) for x in self.span(n_["x0"], n_["x1"], x0, x1)]
            if len(pts) > 1:
                pygame.draw.lines(scr, col, False, pts, max(4, int(18 * z)))
                c = self.ws((n_["x0"] + n_["x1"]) / 2, surf((n_["x0"] + n_["x1"]) / 2) + 30)
                txt(scr, {"lod": "LÓD", "oaza": "OAZA", "piaski": "RUCHOME PIASKI", "grobowiec": "GROBOWIEC" if self.egipt() else "JASKINIA"}.get(n_["typ"], "WYDMA" if self.egipt() else "ZASPA"), c[0], c[1], u(12), ICE_TXT if n_["typ"] == "lod" else (255, 255, 255))
        for g in d["przepasci"]:                                      # przepaści
            a, b = g["x"], g["x"] + g["w"]
            pts = [self.ws(x, surf(x)) for x in self.span(a, b, x0, x1)]
            if len(pts) > 1:
                poly_pts = pts + [(pts[-1][0], H + 10), (pts[0][0], H + 10)]
                pygame.draw.polygon(scr, (40, 52, 70), poly_pts)
                c = self.ws((a + b) / 2, surf((a + b) / 2) + 40)
                txt(scr, "PRZEPAŚĆ", c[0], c[1], u(12), (255, 140, 120))
        pygame.draw.lines(scr, (122, 80, 42) if self.egipt() else (43, 74, 102), False, top, 3)
        for r in d["skocznie"]:                                       # skocznie
            ex = r["x"] + r["w"]
            sx, sy = self.ws(ex, surf(ex - 1))
            pygame.draw.line(scr, RED, (sx, sy), (sx, sy - 60 * z), 3)
            pygame.draw.circle(scr, YEL, (int(sx), int(sy)), 6)
            pygame.draw.circle(scr, O, (int(sx), int(sy)), 6, 2)
        if self.tool == "teren":                                      # punkty terenu
            for p in d["teren"]:
                sx, sy = self.ws(*p)
                pygame.draw.circle(scr, YEL, (int(sx), int(sy)), 5)
                pygame.draw.circle(scr, O, (int(sx), int(sy)), 5, 2)
        for o in d["obiekty"]:                                        # obiekty
            gx_, gy_ = self.ws(o["x"], surf(o["x"]))
            if not (-60 < gx_ < W + 60):
                continue
            img, org = self.icon(o["typ"])
            if o["typ"] in WISZACE:
                sx, sy = self.ws(o["x"], surf(o["x"]) - o["o"])
                pygame.draw.line(scr, (190, 205, 220), (gx_, gy_), (sx, sy), 1)
                scr.blit(img, (sx - org[0], sy - org[1]))
            elif img is not None:
                scr.blit(img, (gx_ - org[0], gy_ - org[1]))
            elif o["typ"] == "kloda" and self.egipt():                # kamienny blok
                w = o.get("w", 60) * z
                yq.rrect(scr, (214, 182, 128), gx_ - w / 2, gy_ - 30 * z, w, max(6, 30 * z), 4)
                pygame.draw.line(scr, (170, 130, 80), (gx_ - w / 2 + 4, gy_ - 15 * z), (gx_ + w / 2 - 4, gy_ - 15 * z), 2)
            elif o["typ"] == "kloda":
                w = o.get("w", 60) * z
                yq.rrect(scr, KOLOR["kloda"], gx_ - w / 2, gy_ - 24 * z, w, max(6, 22 * z), 6)
            elif o["typ"] == "drzewo" and self.egipt():               # palma
                import kraina as kr
                kr.rysuj_palme(scr, gx_, gy_, max(.25, z), kontur=O)
            elif o["typ"] == "checkpoint":
                pygame.draw.line(scr, O, (gx_, gy_), (gx_, gy_ - 90 * z), 3)
                yq.poly(scr, KOLOR["checkpoint"], [(gx_, gy_ - 90 * z), (gx_ + 40 * z, gy_ - 78 * z), (gx_, gy_ - 66 * z)], w=2)
            elif o["typ"] == "drzewo":
                yq.poly(scr, KOLOR["drzewo"], [(gx_ - 30 * z, gy_), (gx_, gy_ - 110 * z), (gx_ + 30 * z, gy_)], w=2)
            elif o["typ"] == "sekret":                                # 1.0.16: ukryte wejście do tajnego poziomu
                sx, sy = self.ws(o["x"], surf(o["x"]) - o["o"])
                pygame.draw.line(scr, (190, 205, 220), (gx_, gy_), (sx, sy), 1)
                yq.ell(scr, (22, 26, 36), sx, sy - 22 * z, 30 * z, 26 * z)
                txt(scr, "SEKRET: %s" % o.get("poziom", "?"), sx, sy - 70 * z, u(12), (255, 220, 120))
        for p in d.get("platformy", []):                              # platformy i windy
            a_, b_ = self.ws(p["x0"], p["y0"]), self.ws(p["x1"], p["y1"])
            pygame.draw.line(scr, (176, 112, 60), a_, b_, max(3, int(12 * z)))
            pygame.draw.line(scr, O, a_, b_, 1)
            for q in (a_, b_):
                pygame.draw.circle(scr, (255, 255, 255), (int(q[0]), int(q[1])), u(4))
                pygame.draw.circle(scr, O, (int(q[0]), int(q[1])), u(4), 1)
            w = p.get("winda")
            if w:                                                     # zasięg windy
                ta, tb = self.ws(p["x0"], p["y0"] - w["dy"]), self.ws(p["x1"], p["y1"] - w["dy"])
                pygame.draw.line(scr, (176, 112, 60), ta, tb, 1)
                cx = (a_[0] + b_[0]) / 2
                pygame.draw.line(scr, (60, 60, 70), (cx, a_[1]), (cx, ta[1]), 2)
                txt(scr, "WINDA %d" % w["dy"], cx, ta[1] - u(12), u(12), (255, 255, 255))
        for key, col, label in (("start", (90, 200, 120), "START"), ("meta", RED, "META")):
            sx, sy = self.ws(d[key], surf(d[key]))
            pygame.draw.line(scr, col, (sx, u(30)), (sx, sy), 3)
            txt(scr, label, sx, sy - 40 * max(z, .5) - u(14), u(16), col)
        if self.slad:                                                # ślad ostatniej jazdy testowej
            pts = [self.ws(x, y - OSCYPEK_NAD_SLADEM) for x, y in self.slad[::2] if x0 - 50 < x < x1 + 50]
            for i, q in enumerate(pts):
                if i % 2 == 0:
                    pygame.draw.circle(scr, (255, 150, 60), (int(q[0]), int(q[1])), max(1, u(2)))
        zz = self.zazn
        if self.zazn_start is not None:
            zz = sorted((self.zazn_start, self.sw(*pygame.mouse.get_pos())[0]))
        if zz:                                                        # zaznaczony fragment
            a, _ = self.ws(zz[0], 0)
            b, _ = self.ws(zz[1], 0)
            ov = pygame.Surface((max(1, int(b - a)), H - u(54)), pygame.SRCALPHA)
            ov.fill((255, 214, 90, 50))
            scr.blit(ov, (a, u(30)))
            pygame.draw.rect(scr, YEL, (a, u(30), b - a, H - u(54)), 2)
            txt(scr, "%d px" % (zz[1] - zz[0]), (a + b) / 2, u(84), u(14), YEL)
        if self.range_start is not None:                              # malowany zakres
            mx, _ = pygame.mouse.get_pos()
            a, _ = self.ws(self.range_start, 0)
            pygame.draw.rect(scr, (255, 255, 255), (min(a, mx), u(30), abs(mx - a), H - u(54)), 2)
        h = self.hit(*pygame.mouse.get_pos())                         # podświetlenie
        if h:
            mx, my = pygame.mouse.get_pos()
            pygame.draw.circle(scr, (255, 255, 255), (mx, my), 16, 2)
        self.draw_ui(scr)
        if self.modal:
            self.draw_modal(scr)

    def span(self, a, b, x0, x1):
        a, b = max(a, x0 - 10), min(b, x1 + 10)
        if b <= a:
            return []
        n = max(2, int((b - a) * self.z / 6) + 1)
        return [a + (b - a) * i / (n - 1) for i in range(n)]

    def draw_ui(self, scr):
        bw = W / len(NARZEDZIA)                                       # pasek narzędzi
        pygame.draw.rect(scr, (18, 35, 58), (0, 0, W, u(30)))
        rozm = u(12)                                                  # mniejsza czcionka, gdy narzędzi jest dużo
        nazwy = [(t, NAZWY_EGIPT.get(t, n) if self.egipt() else n) for t, n, _ in NARZEDZIA]
        while rozm > 8 and max(yq.font(rozm).size("%s %s" % (KLAWISZ[t], n))[0] for t, n in nazwy) > bw - 6:
            rozm -= 1
        f = yq.font(rozm)
        for i, (t, name) in enumerate(nazwy):
            r = pygame.Rect(int(i * bw) + 1, u(2), int(bw) - 2, u(26))
            if t == self.tool:
                pygame.draw.rect(scr, (79, 134, 189), r, border_radius=5)
            img = f.render("%s %s" % (KLAWISZ[t], name), True, (255, 255, 255))
            scr.blit(img, img.get_rect(center=r.center))
        pygame.draw.rect(scr, (18, 35, 58), (0, H - u(24), W, u(24)))      # pasek stanu
        mx, my = pygame.mouse.get_pos()
        wx, wy = self.sw(mx, my)
        lim = ("%d s" % self.d["limit_czasu"]) if self.d["limit_czasu"] else "brak"
        m = pz.medale(self.d)
        left = "%s%s   %s   x %d  y %d   zoom %d%%   limit %s   medale %d/%d/%d s" % (
            os.path.basename(self.sciezka) if self.sciezka else "(bez nazwy)", " *" if self.dirty else "",
            self.d.get("kraina", "tatry").upper(), wx, wy,
            self.z * 100, lim, m["zloto"], m["srebro"], m["braz"])
        f = yq.font(u(13))
        scr.blit(f.render(left, True, (200, 220, 240)), (u(8), H - u(20)))
        info = f.render(self.info + "   F1: pomoc", True, YEL)
        scr.blit(info, (W - info.get_width() - u(8), H - u(20)))
        if self.help:
            ov = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((8, 22, 43, 200))
            scr.blit(ov, (0, 0))
            txt(scr, "EDYTOR POZIOMÓW", W / 2, u(110), u(34), (255, 255, 255))
            for i, line in enumerate(POMOC):
                txt(scr, line, W / 2, u(170) + i * u(36), u(17), ICE_TXT)

    # ---- pętla
    def tick(self, dt):
        self.quit_warn -= dt
        self.new_warn -= dt
        if self.game or self.modal:
            return
        k = pygame.key.get_pressed()
        if pygame.key.get_mods() & pygame.KMOD_CTRL:
            return
        sp = 900 / self.z * dt
        if k[pygame.K_LEFT] or k[pygame.K_a]:
            self.camx -= sp
        if k[pygame.K_RIGHT] or k[pygame.K_d]:
            self.camx += sp
        if k[pygame.K_UP] or k[pygame.K_w]:
            self.camy -= sp
        if k[pygame.K_DOWN] or k[pygame.K_s]:
            self.camy += sp


def main():
    if len(sys.argv) > 1:
        sciezka = os.path.abspath(sys.argv[1])
    else:
        sciezka = None                                                # nowy poziom bez nazwy
    # Windows: bez tego system rozciąga okno i napisy są rozmyte
    os.environ.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")
    pygame.mixer.pre_init(22050, -16, 1, 512)
    pygame.init()
    try:
        dw, dh = pygame.display.get_desktop_sizes()[0]
    except Exception:
        dw, dh = 1600, 900
    ustaw_okno(max(960, int(dw * .9)), max(540, int(dh * .85)))
    scr = pygame.display.set_mode((W, H), pygame.RESIZABLE)
    pasek_tytulu.dopasuj()
    game_surf = pygame.Surface((GW, GH))
    pygame.display.set_caption("Yeti na Quadzie – edytor poziomów")
    ikona = os.path.join(KATALOG, "yeti_ikona.png")
    if os.path.exists(ikona):
        pygame.display.set_icon(pygame.image.load(ikona))
    clock = pygame.time.Clock()
    focus_gained = getattr(pygame, "WINDOWFOCUSGAINED", None)
    ed = Edytor(sciezka)

    zegar = yq.Zegar()
    while True:
        kroki = zegar.kroki(clock.tick(yq.FPS))
        dt = yq.KROK * max(1, kroki)
        g = ed.game
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if focus_gained is not None and e.type == focus_gained:
                pasek_tytulu.dopasuj()
            if e.type == pygame.VIDEORESIZE:
                ustaw_okno(max(640, e.w), max(360, e.h))
                scr = pygame.display.set_mode((W, H), pygame.RESIZABLE)
                continue
            if g:                                                     # jazda testowa
                if e.type == pygame.KEYDOWN:
                    if e.key in (pygame.K_TAB, pygame.K_ESCAPE):
                        ed.zapamietaj_slad(g)
                        ed.game = None
                    elif e.key == pygame.K_p:
                        g.st = "pause" if g.st == "play" else ("play" if g.st == "pause" else g.st)
                    elif e.key == pygame.K_m:
                        g.snd.muted = not g.snd.muted
                    elif e.key == pygame.K_g and g.st == "done":       # ten przejazd = czas na złoto
                        z = math.ceil(g.time)
                        lim = ed.d["limit_czasu"] or 10 ** 6
                        ed.snapshot()
                        ed.d["medale"] = {"zloto": z, "srebro": min(lim, math.ceil(z * 1.3)),
                                          "braz": min(lim, math.ceil(z * 1.7))}
                        ed.changed()
                        ed.zapamietaj_slad(g)
                        ed.info = "Medale: złoto %d s, srebro %d s, brąz %d s" % (
                            z, ed.d["medale"]["srebro"], ed.d["medale"]["braz"])
                        ed.game = None
                    elif e.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        if g.st == "play":
                            g.jq = .15
                        elif g.st in ("done", "over") and e.key == pygame.K_SPACE:
                            ed.play(ed.game_start)
                continue
            if ed.modal:                                              # okno zapisu / otwierania
                ed.modal_event(e)
                continue
            if e.type == pygame.MOUSEBUTTONDOWN:
                ed.mouse_down(e)
            elif e.type == pygame.MOUSEBUTTONUP:
                ed.mouse_up(e)
            elif e.type == pygame.MOUSEMOTION:
                ed.mouse_move(e)
            elif e.type == pygame.MOUSEWHEEL:
                ed.wheel(e)
            elif e.type == pygame.KEYDOWN:
                if ed.key(e) == "quit":
                    pygame.quit()
                    sys.exit()
        if ed.game:
            k = pygame.key.get_pressed()
            ed.game.gas = bool(k[pygame.K_RIGHT] or k[pygame.K_d])
            ed.game.brk = bool(k[pygame.K_LEFT] or k[pygame.K_a])
            ed.game.dol = bool(k[pygame.K_DOWN] or k[pygame.K_s])
            for _ in range(kroki):                                  # stały krok fizyki, niezależnie od FPS
                ed.game.tick(yq.KROK)
            ed.game.draw(game_surf)                                   # gra rysuje w 960×540
            txt(game_surf, "JAZDA TESTOWA  ·  TAB: EDYTOR", GW / 2, GH - 16, 14, (255, 255, 255))
            k = min(W / GW, H / GH)                                   # skalowanie do okna
            size = (int(GW * k), int(GH * k))
            scr.fill((0, 0, 0))
            scr.blit(pygame.transform.smoothscale(game_surf, size), ((W - size[0]) // 2, (H - size[1]) // 2))
        else:
            ed.tick(dt)
            ed.draw(scr)
        pygame.display.flip()


if __name__ == "__main__":
    main()
