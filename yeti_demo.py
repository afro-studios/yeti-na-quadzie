#!/usr/bin/env python3
"""
YETI NA QUADZIE – DEMO ALPHA

Menu, wybór poziomu, wyniki i rekordy. Poziomy kampanii są w folderze poziomy/,
a ich kolejność w pliku poziomy/kampania.txt (jedna nazwa pliku w linii).

Uruchomienie (obok yeti_na_quadzie.py i poziom.py):
    python yeti_demo.py

Sterowanie w grze:
    → / D gaz     ← / A hamulec i wsteczny     ↑ / W / Spacja skok
    w powietrzu: ↓ / S salto w przód (wyląduj na kołach!)
    P pauza       M dźwięk i muzyka       G duch       F pełny ekran       Esc menu

Muzyka: muzyka/menu.wav i muzyka/gra.wav. Gdy ich nie ma, gra sama je tworzy
(gen_muzyka.py). Można je podmienić na własne nagrania o tych samych nazwach.
"""
import json
import math
import os
import re
import sys
import time

import pygame

import atexit
import traceback

import dziennik as dz
import duch_kod
import efekty
import jezyk
import monety
import garaz
import rozwoj
import bez_konca as bk
import dary
import rekordy
import wyzwanie as wz
import zapis as zp
import zlecenia as zl
import wersja_demo
import pomoc
import ekran
import pasek_tytulu
import sterowanie
import gen_muzyka
import osiagniecia as os_
import poziom as pz
import dwoch_graczy
import swieta
import yeti_na_quadzie as yq
from yeti_na_quadzie import H, ICE_TXT, ORANGE, W, YEL, rrect, txt

if getattr(sys, "frozen", False):          # uruchomione jako .exe: pliki leżą obok exe
    KATALOG = os.path.dirname(os.path.abspath(sys.executable))
else:
    KATALOG = os.path.dirname(os.path.abspath(__file__))
POZIOMY = os.path.join(KATALOG, "poziomy")
KAMPANIA = os.path.join(POZIOMY, "kampania.txt")
ZAPIS = os.path.join(KATALOG, "yeti_zapis.json")
MUZYKA = os.path.join(KATALOG, "muzyka")
WERSJA = "1.0.16"
DZIENNIK = os.path.join(KATALOG, "yeti_dziennik.csv")
ZAPIS_DEMA = os.path.join(zp._folder_zapasowy(), wersja_demo.NAZWA_ZAPISU)   # wspólny dla dema i pełnej gry
if wersja_demo.wczytaj(KATALOG):       # demo.json obok gry = wersja demo (1.0.16)
    ZAPIS = ZAPIS_DEMA
BLAD = os.path.join(KATALOG, "yeti_blad.txt")
ODLICZANIE = 2.1                       # 3, 2, 1 po 0,7 s
POKAZ_TEST = False                     # pozycja TEST: PLATFORMY w menu (platformy są już w kampanii)
TEST_PLIK = os.path.join(POZIOMY, "test", "test_platformy.json")
SEKRETY = os.path.join(POZIOMY, "sekrety")   # 1.0.16: tajne poziomy (wejście ukryte na trasie)
SEKRET_INTRO = 2.6                           # tyle sekund plansza „ODKRYŁEŚ SEKRET!” przed startem
BIALY = (255, 255, 255)
SZARY = (159, 195, 227)
DEWELOPER = False                      # wersja deweloperska (yeti_dev.py): FPS, nakładka z fizyką, menu DEWELOPER


# ---------------------------------------------------------------- dane
BRAKUJACE_POZIOMY = []                 # pliki z kampania.txt, których nie ma w folderze (1.0.16: gra o tym mówi)


OCENY_KLAWISZE = {pygame.K_1: 1, pygame.K_2: 2, pygame.K_3: 3, pygame.K_4: 4, pygame.K_5: 5,
                  pygame.K_KP1: 1, pygame.K_KP2: 2, pygame.K_KP3: 3, pygame.K_KP4: 4, pygame.K_KP5: 5}


def lista_poziomow():
    """Kolejność z kampania.txt, a bez niego wszystkie poziom_*.json po numerach."""
    if os.path.exists(KAMPANIA):
        with open(KAMPANIA, encoding="utf-8-sig") as f:
            nazwy = [l.strip() for l in f if l.strip() and not l.startswith("#")]
        BRAKUJACE_POZIOMY[:] = [n for n in nazwy if not os.path.exists(os.path.join(POZIOMY, n))]
        for n in BRAKUJACE_POZIOMY:
            print("UWAGA: brak pliku poziomu z kampania.txt:", n)
        return [os.path.join(POZIOMY, n) for n in nazwy if os.path.exists(os.path.join(POZIOMY, n))]
    pliki = [p for p in os.listdir(POZIOMY) if p.startswith("poziom_") and p.endswith(".json")]
    num = lambda n: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", n)]
    return [os.path.join(POZIOMY, p) for p in sorted(pliki, key=num)]


# ---- zapis gry (zapis.py: zapis atomowy, kopia zapasowa, migracje formatu)
MAGAZYN = None
ODSTEP_ZAPISU = 8.0                    # w trakcie jazdy zapis na dysk najwyżej co tyle sekund
_ODLOZONY = {"z": None, "t": 0.0, "odkladaj": False}


def magazyn():
    global MAGAZYN
    if MAGAZYN is None:
        z_dema = (not wersja_demo.jest() and not os.path.exists(ZAPIS) and not os.path.exists(zp.Magazyn(ZAPIS).sciezka)
                  and os.path.exists(ZAPIS_DEMA))
        MAGAZYN = zp.Magazyn(ZAPIS)
        if z_dema:                                                    # pełna gra po demie: postęp z dema przechodzi
            try:
                with open(ZAPIS_DEMA, encoding="utf-8") as f:
                    z = json.load(f)
                if isinstance(z, dict) and MAGAZYN.zapisz(z):
                    MAGAZYN.z_dema = True
            except Exception:
                pass
    return MAGAZYN


def wczytaj_zapis():
    return magazyn().wczytaj()


def zapisz_zapis(z, teraz=False):
    """Poza jazdą zapisuje od razu. W trakcie jazdy odkłada zapis (Demo.tick zapisuje co ODSTEP_ZAPISU s
    i zaraz po końcu jazdy), żeby zbieranie oscypków nie szarpało gry. teraz=True: zawsze od razu."""
    if _ODLOZONY["odkladaj"] and not teraz:
        _ODLOZONY["z"] = z
        return
    _ODLOZONY["z"] = None
    _ODLOZONY["t"] = time.monotonic()
    magazyn().zapisz(z)


def dokoncz_zapis():
    """Zapisuje odłożony zapis (wyjście z gry, koniec jazdy)."""
    if _ODLOZONY["z"] is not None:
        zapisz_zapis(_ODLOZONY["z"], True)


atexit.register(dokoncz_zapis)


# ---------------------------------------------------------------- demo
class Demo:
    def __init__(self, zapis=None):
        self.poziomy = wersja_demo.poziomy(lista_poziomow())          # w demie tylko poziomy z demo.json
        self.dane = [pz.wczytaj(p) for p in self.poziomy]
        self.sekrety = {}                                             # 1.0.16: tajne poziomy {plik: dane}
        if os.path.isdir(SEKRETY):
            for n in sorted(os.listdir(SEKRETY)):
                if n.endswith(".json"):
                    try:
                        self.sekrety[n] = pz.wczytaj(os.path.join(SEKRETY, n))
                    except Exception as e:
                        print("UWAGA: zły plik sekretu", n, e)
        self.sekret_plik = None
        self.split, self.wybor_split = None, False                     # 1.0.16: dwóch graczy
        self.zapis = zapis if zapis is not None else wczytaj_zapis()
        self.info_zapis = magazyn().komunikat                         # np. „wczytano kopię zapasową”
        if getattr(magazyn(), "z_dema", False) and not self.info_zapis:
            self.info_zapis = "Wczytano postęp z dema. Dzięki, że grasz dalej!"
        if BRAKUJACE_POZIOMY:                                         # niepełna paczka: kampania byłaby po cichu krótsza
            self.info_zapis = "Brak pliku poziomu: %s. Kampania jest niepełna." % ", ".join(BRAKUJACE_POZIOMY)
        if not any(d.get("kraina") == "egipt" for d in self.dane):
            zl.NIEDOSTEPNE.add("kair")
        zl.stan(self.zapis)
        self.toasty = []                                              # [tekst, czas] – wykonane zlecenia
        self.st = "menu"
        self.sel = 0
        self.game = None
        self.idx = 0
        self.t = 0.0
        self.rekord = False
        self.tlo = pz.PoziomGra(self.dane[0]) if self.dane else None   # przewijany krajobraz w menu
        self.menu = ["GRAJ", "WYBÓR POZIOMU", "BEZ KOŃCA", "WYZWANIE DNIA", "DWÓCH GRACZY", "JAMA YETI", "OSIĄGNIĘCIA", "USTAWIENIA", "JAK GRAĆ", "WYJŚCIE"]
        if wersja_demo.jest():                                        # demo: przycisk do strony sklepu
            self.menu.insert(self.menu.index("WYJŚCIE"), "LISTA ŻYCZEŃ")
        self.test_dane = None
        if POKAZ_TEST and os.path.exists(TEST_PLIK):                   # prototyp platformowy (wyłączony)
            self.menu.insert(3, "TEST: PLATFORMY")
        self.osi = os_.Osiagniecia(self.zapis, zapisz_zapis)
        self.cisza = False
        self.utwor = None
        self.ust = self.zapis.setdefault("ustawienia", {"muzyka": 6, "efekty": 8, "duch": False})
        ekran.OSTRY = bool(self.ust.get("ostry_obraz", True)) if isinstance(self.ust, dict) else True
        if not self.ust.get("duch_1_0_07"):                           # od 1.0.07 duch domyślnie wyłączony
            self.ust["duch"], self.ust["duch_1_0_07"] = False, True
        jezyk.ustaw(self.ust.get("jezyk", "pl"))
        self.pokaz_ducha = self.ust.get("duch", False)
        self.medal_teraz = 0
        self.dziennik = dz.Dziennik(DZIENNIK, WERSJA)
        self.uklad = sterowanie.Uklad(self.ust)
        self.pady = sterowanie.Pady(self.uklad)
        self.czeka = None                                             # (akcja, kolumna) przy zmianie klawisza
        self.silnik = efekty.Silnik()
        self.pauza_sel = 0
        self.odliczanie = 0.0
        self.jazda_t = 0.0
        for aid in self.zapis.get("osiagniecia_odebrane", []):          # exp za osiągnięcia odebrane przed 1.0.08
            if aid in os_.PO_ID and aid not in self.zapis.setdefault("osiagniecia_exp", []):
                rozwoj.dodaj_exp(self.zapis, os_.exp_za(aid))
                self.zapis["osiagniecia_exp"].append(aid)
        self.osi.sprawdz("start", self)
        self.monety_jazda = 0
        self.garaz = None
        garaz.zastosuj_wyglad(self.zapis)                             # kolory i skin z garażu
        self.dev_sel, self.dev_nakladka = 0, True
        if DEWELOPER:
            self.fps_pokaz = True
            self.menu.insert(self.menu.index("WYJŚCIE"), "DEWELOPER")
        if not self.zapis.get("pomoc_widziana"):                      # pierwsze uruchomienie: jak grać
            self.st, self.po_pomocy = "pomoc", "menu"

    def wynik(self, i):
        return self.zapis["poziomy"].get(os.path.basename(self.plik(i)), {})

    # poziom testowy (prototyp platformowy) ma indeks -1 i nie należy do kampanii
    def plik(self, i):
        return (TEST_PLIK if i == -1 else bk.PLIK + ".json" if i == -2 else wz.PLIK + ".json" if i == -3
                else os.path.join(SEKRETY, self.sekret_plik or "") if i == -4 else self.poziomy[i])

    def dane_poz(self, i):
        if i == -2:                                                   # bez końca: przy każdym starcie nowa trasa
            if getattr(self, "bk_dane", None) is None:
                self.bk_dane = bk.trasa()
            return self.bk_dane
        if i == -3:                                                   # wyzwanie dnia: trasa z daty
            if getattr(self, "wz_dane", None) is None:
                self.wz_dane = wz.trasa(getattr(self, "wz_dzien", None))
            return self.wz_dane
        if i == -4:
            return self.sekrety[self.sekret_plik]
        if i == -1:
            if self.test_dane is None:
                self.test_dane = pz.wczytaj(TEST_PLIK)
            return self.test_dane
        return self.dane[i]

    # ---- 1.0.16: sekrety
    def znalezione_sekrety(self):
        """Odkryte tajne poziomy (pliki), w kolejności odkrycia."""
        z = self.zapis.get("sekrety")
        return [n for n in (z if isinstance(z, list) else []) if n in self.sekrety]

    def wybor_pozycje(self):
        """Wiersze WYBORU POZIOMU: kampania, a pod nią odkryte sekrety (ujemne = sekret)."""
        return list(range(len(self.poziomy))) + [("s", n) for n in self.znalezione_sekrety()]

    def odkryj_sekret(self, s_):
        n = s_.get("poziom")
        if n not in self.sekrety:
            return False
        z = self.zapis.setdefault("sekrety", [])
        if not isinstance(z, list):
            z = self.zapis["sekrety"] = []
        nowy = n not in z
        if nowy:
            z.append(n)
        self.sekret_plik = n
        self.sekret_intro = (s_.get("nazwa") or self.sekrety[n].get("nazwa", "SEKRET"), 0.0, nowy)
        self.dziennik.koniec("sekret", self.game)
        zapisz_zapis(self.zapis, True)
        self.osi.sprawdz("start", self)
        self.st = "sekret_intro"
        return True

    def start_wybor(self, j):
        poz = self.wybor_pozycje()[j]
        if isinstance(poz, tuple):
            self.sekret_plik = poz[1]
            self.start(-4)
        else:
            self.start(poz)

    def nastepny_nieukonczony(self):
        for i in range(len(self.poziomy)):
            if not self.wynik(i).get("ukonczony"):
                return i
        return 0

    def przerwij(self):
        """Zapisuje w dzienniku przerwaną próbę (wyjście, restart w trakcie jazdy)."""
        g = self.game
        if g is not None and self.dziennik.proba is not None and g.st in ("play", "pause", "start", "dar"):
            self.dziennik.koniec("przerwany", g)

    def start(self, i):
        self.przerwij()
        self.wybor_split = False
        self.ocena = None
        g = self.game                                                 # seria restartów do osiągnięcia
        if g is not None and self.st == "gra" and i == self.idx and g.st != "done":
            self.restarty = getattr(self, "restarty", 0) + 1
        else:
            self.restarty = 0
        self.idx = i
        if i == -2:
            self.bk_dane = None                                       # nowa losowa trasa
        if i == -3:
            self.wz_dane = None                                       # trasa dnia od nowa (północ zmienia dzień)
            self.wz_dzien = wz.stan(self.zapis)["data"]               # 1.0.16: dzień ustalony w chwili startu
        quad = wz.profil(pz.QUAD, getattr(self, "wz_dzien", None)) if i == -3 else self.profil_quada()
        garaz.zastosuj_wyglad(self.zapis)
        if i == -3:
            yq.WYGLAD["model"] = "bura"                               # wyzwanie dnia: wszyscy na Burze
        self.game = pz.PoziomGra(self.dane_poz(i), quad=quad)
        self.monety_jazda, self.osc_ulamek = 0, 0.0
        kr = self.opis_klawiszy("restart").split(" / ")[0]           # 1.0.16: podpowiedź z przypisanym klawiszem restartu
        self.game.podpowiedz = (("ENTER: DALEJ   %s: JESZCZE RAZ   ESC: MENU" % kr) if 0 <= i and i + 1 < len(self.dane)
                                else ("ENTER: WYBÓR POZIOMU   %s: JESZCZE RAZ" % kr) if i == -4
                                else ("%s: JESZCZE RAZ   ESC: MENU" % kr) if i in (-1, -2, -3)
                                else ("ENTER: KONIEC DEMA   %s: JESZCZE RAZ" % kr))
        self.game.podpowiedz_over = (("%s: JESZCZE RAZ   ESC: MENU" % kr) if pygame.K_SPACE in self.uklad.klawisze("restart")
                                     else ("SPACJA LUB %s: JESZCZE RAZ   ESC: MENU" % kr))
        self.st = "gra"
        self.rekord = False
        self.ost = {"barany": 0, "upadki": 0, "salta": 0, "ceprzy": 0, "kozice": 0, "oscypki": 0,
                    "owce": 0, "podwojne": 0, "punkty": 0, "dystans": 0}
        tryb = {-2: "bez_konca", -3: "wyzwanie"}.get(i, "poziom")
        proba = rekordy.proba(self.zapis, os.path.basename(self.plik(i)), tryb)
        zapisz_zapis(self.zapis)
        self.dziennik.start(os.path.basename(self.plik(i)), proba, self.game.lives)
        self.zycia = self.game.lives
        self.game.st = "start"                                        # odliczanie 3-2-1
        self.odliczanie, self.jazda_t = ODLICZANIE, 0.0
        self.pauza_sel = 0
        self.glosnosc()
        duch = (None if i == -2 else wz.stan(self.zapis).get("duch") if i == -3
                else self.zapis.get("duchy", {}).get(os.path.basename(self.plik(i))))
        self.game.duch = duch_kod.rozpakuj(duch["k"]) if isinstance(duch, dict) else None   # 1.0.16: spakowany
        self.game.pokaz_ducha = self.pokaz_ducha
        self.duch_czas = duch["czas"] if duch else None
        self.medal_teraz = 0
        self.pobity_duch = False
        self.game.snd.muted = self.cisza
        self.game.klawisz_super = self.opis_klawiszy("super").split(" ")[0] if "super" in sterowanie.AKCJE else "E"
        self.exp_info = None
        self.dary, self.dar_opcje = {}, []                            # bez końca: dary na tę jazdę
        self.dar_nast = dary.PIERWSZY if i == -2 else None
        if i == -2:
            self.game.rekord_dystans = self.zapis.get("bez_konca", {}).get("dystans", 0)
        elif i == -3:
            self.game.rekord_dystans = wz.stan(self.zapis).get("dystans", 0)
        if self.restarty:
            self.osi.sprawdz("restart", self, self.game, i)

    def profil_quada(self):
        """Profil jazdy: domyślny quad, w wersji deweloperskiej z poprawkami z menu DEWELOPER (później: garaż)."""
        q = garaz.profil(self.zapis, pz.QUAD)                         # ulepszenia quada z jamy yeti
        rozwoj.zastosuj(q, self.zapis)                                # umiejętności yetiego
        garaz.zastosuj_model(q, self.zapis)                           # model quada (po rozwoju: zmienia życia, salta)
        if DEWELOPER:
            q.update(self.zapis.get("dev_quad", {}))
        return q

    def quad_bazowy(self):
        return pz.QUAD

    def zapisz(self):
        zapisz_zapis(self.zapis)
        if self.st == "garaz":                                        # zakupy w jamie: osiągnięcia rozwoju
            self.osi.sprawdz("rozwoj", self)

    def dzwiek(self, nazwa):
        try:
            (self.tlo.snd if self.tlo else self.game.snd).play(nazwa)
        except Exception:
            pass

    def zarob(self, ile):
        """Monety do portfela i do licznika tej jazdy."""
        if ile:
            ile = rozwoj.zarobione_monety(self.zapis, ile)            # Edukacja: +10% za stopień
            monety.dodaj(self.zapis, ile)
            self.monety_jazda += ile
            zapisz_zapis(self.zapis)

    def do_odebrania(self):
        """Osiągnięcia zdobyte, ale bez odebranych monet."""
        odebrane = self.zapis.get("osiagniecia_odebrane", [])
        return [a["id"] for a in os_.LISTA if a["id"] in self.osi.odblokowane and a["id"] not in odebrane]

    def zakoncz(self):
        """Zapisuje wynik po dojechaniu do schroniska."""
        g, key = self.game, os.path.basename(self.plik(self.idx))
        w = rekordy.poziom(self.zapis, key)
        gold = sum(f["got"] for f in g.gold)
        poz_przed = rozwoj.poziom(self.zapis)
        _, exp_dodany = rozwoj.dodaj_exp_za_przejazd(self.zapis, w.get("punkty", 0), g.score, not w.get("ukonczony"))
        self.exp_info = (exp_dodany, poz_przed, rozwoj.poziom(self.zapis))
        self.medal_teraz = pz.medal_za(self.dane_poz(self.idx), g.time)
        self.zarob(monety.za_medal(w.get("medal", 0), self.medal_teraz))   # monety za medal
        pobite = rekordy.meta(self.zapis, key, g.score, g.time, gold, len(g.gold), self.medal_teraz,
                              g.lives >= getattr(g, "zycia_start", 3))
        self.rekord = pobite["punkty"]
        czas = round(g.time, 2)
        self.pobity_duch = self.duch_czas is not None and czas < self.duch_czas
        rekordy.duch(self.zapis, key, czas, g.nagranie)               # nowy duch = najszybszy przejazd
        if self.medal_teraz == 3:                                     # zlecenia bacy za metę
            self.zlecenie("zloty_medal")
        if g.lives >= getattr(g, "zycia_start", 3):
            self.zlecenie("bez_straty")
        if "kair" in key and not getattr(g, "przegrzania", 0):          # 1.0.16: tylko Kair, nie każdy poziom w Egipcie
            self.zlecenie("kair")
        zapisz_zapis(self.zapis, True)
        self.dziennik.koniec("meta", g, self.medal_teraz)
        self.osi.sprawdz("meta", self, g, self.idx)

    # ---- bez końca: dary (roguelite)
    def pokaz_dary(self):
        """Jazda staje, gracz wybiera 1 z 3 darów na resztę jazdy."""
        g = self.game
        self.dar_nast += dary.CO_ILE + dary.ROSNIE * sum(self.dary.values())
        self.dar_opcje = dary.losuj(self.dary, g=g)
        if not self.dar_opcje:
            return
        g.st, self.dar_sel, self.dar_t = "dar", 1 if len(self.dar_opcje) > 1 else 0, 0.0
        self.dzwiek("win")

    def wybierz_dar(self, i=None):
        if self.dar_t < dary.BLOKADA:
            return
        g = self.game
        d = self.dar_opcje[self.dar_sel if i is None else i]
        self.dary[d] = self.dary.get(d, 0) + 1
        dary.zastosuj(g, d, self.dary[d])
        st = self.zapis.setdefault("bez_konca", {}).setdefault("dary", {})
        st[d] = st.get(d, 0) + 1
        if g.lives > self.zycia:                                      # dodatkowe życie nie jest stratą w dzienniku
            self.zycia = g.lives
        g.pop(dary.nazwa(d) + "!", g.Y["x"], g.Y["y"] - 150, YEL)
        g.st, self.jazda_t, self.dar_opcje = "play", .7, []
        self.dzwiek("fish")

    def key_dar(self, k):
        n = len(self.dar_opcje)
        if self.uklad.akcja_klawisza(k) == "skok":                     # każdy przypisany klawisz skoku (spacja, W, ↑...)
            self.wybierz_dar()
        elif k in (pygame.K_LEFT, pygame.K_a):
            self.dar_sel = (self.dar_sel - 1) % n
        elif k in (pygame.K_RIGHT, pygame.K_d):
            self.dar_sel = (self.dar_sel + 1) % n
        elif k in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_KP1, pygame.K_KP2, pygame.K_KP3):
            i = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_KP1: 0, pygame.K_KP2: 1, pygame.K_KP3: 2}[k]
            if i < n:
                self.dar_sel = i
                self.wybierz_dar(i)
        elif k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            self.wybierz_dar()
        elif k == pygame.K_m:
            self.wycisz()

    def draw_dar(self, scr):
        ekran.zaslon()
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((8, 22, 43, 160))
        scr.blit(ov, (0, 0))
        txt(scr, "WYBIERZ DAR", W / 2, 140, 40, YEL)
        txt(scr, "działa do końca tej jazdy", W / 2, 176, 17, SZARY)
        n = len(self.dar_opcje)
        kw, odst = 250, 24
        x0 = W / 2 - (n * kw + (n - 1) * odst) / 2
        for i, d in enumerate(self.dar_opcje):
            sel = i == self.dar_sel
            r = pygame.Rect(int(x0 + i * (kw + odst)), 206 - (8 if sel else 0), kw, 230)
            rz = dary.rzadki(d)                                       # 1.0.16: rzadki dar = złota karta
            pygame.draw.rect(scr, ((120, 92, 30) if sel else (86, 64, 22)) if rz else (40, 92, 150) if sel else (22, 60, 102),
                             r, border_radius=18)
            pygame.draw.rect(scr, YEL if sel or rz else (8, 22, 43), r, 5 if sel or rz else 4, border_radius=18)
            if rz:
                txt(scr, "RZADKI DAR", r.centerx, r.bottom - 20, 15, YEL)
            txt(scr, "%d" % (i + 1), r.x + 22, r.y + 24, 20, SZARY)
            ile = self.dary.get(d, 0)
            if ile:
                txt(scr, "MASZ x%d" % ile, r.right - 16, r.y + 24, 14, ICE_TXT, "r")
            slowa, linie = jezyk.t(dary.nazwa(d)).split(" "), [""]
            for w in slowa:                                           # nazwa w 1–2 linijkach
                if linie[-1] and len(linie[-1]) + len(w) > 13:
                    linie.append(w)
                else:
                    linie[-1] = (linie[-1] + " " + w).strip()
            for j, l in enumerate(linie):
                txt(scr, l, r.centerx, r.y + 78 + j * 30 - 15 * (len(linie) - 1), 24, YEL if sel else BIALY)
            slowa, linie = jezyk.t(dary.opis(d, ile)).split(" "), [""]
            for w in slowa:                                           # opis zawijany
                if linie[-1] and len(linie[-1]) + len(w) > 22:
                    linie.append(w)
                else:
                    linie[-1] = (linie[-1] + " " + w).strip()
            for j, l in enumerate(linie[:4]):
                txt(scr, l, r.centerx, r.y + 140 + j * 22, 16, BIALY)
        if self.dar_t >= dary.BLOKADA:
            txt(scr, "STRZAŁKI: WYBÓR   ENTER / SKOK: BIERZ   1-3: OD RAZU", W / 2, 470, 16, SZARY)

    def draw_dary_hud(self, scr):
        y = 100
        for d, ile in self.dary.items():
            txt(scr, dary.nazwa(d), W - 44, y, 13, ICE_TXT, "r")
            if ile > 1:
                txt(scr, "x%d" % ile, W - 16, y, 13, YEL, "r")
            y += 18

    def zakoncz_bez_konca(self):
        """Koniec jazdy w trybie bez końca: rekordy, exp za punkty (połowa stawki), osiągnięcia."""
        g = self.game
        nowy = rekordy.bez_konca(self.zapis, g.dystans, g.score)["dystans"]
        b = self.zapis["bez_konca"]
        poz_przed = rozwoj.poziom(self.zapis)
        exp = rozwoj.dodaj_exp(self.zapis, g.score // bk.EXP_DZIELNIK)
        linie = [("NOWY REKORD!" if nowy else "Rekord: %d m" % b["dystans"], YEL if nowy else (200, 225, 255)),
                 ("+%d EXP   +%d monet" % (exp, self.monety_jazda), (170, 220, 255))]
        if rozwoj.poziom(self.zapis) > poz_przed:
            linie.append(("POZIOM YETI %d!  +1 PUNKT ROZWOJU" % rozwoj.poziom(self.zapis), YEL))
        if self.dary:
            linie.append(("Dary w tej jeździe: %d" % sum(self.dary.values()), ICE_TXT))
        g.wynik_linie = linie
        zapisz_zapis(self.zapis, True)
        self.osi.sprawdz("lawina", self, g, self.idx)

    def zakoncz_wyzwanie(self):
        """Koniec jazdy w wyzwaniu dnia: rekord dnia, nagroda za cel (raz dziennie), exp jak w bez końca."""
        g = self.game
        wynik = wz.koniec(self.zapis, g.dystans, g.score, g.time, g.nagranie, getattr(self, "wz_dzien", None))
        w = {"dystans": wynik["dystans"], "nagroda": wynik["nagroda_dnia"]}
        o = {"cel": wynik["cel"]}
        poz_przed = rozwoj.poziom(self.zapis)
        exp = rozwoj.dodaj_exp(self.zapis, g.score // bk.EXP_DZIELNIK)
        linie = [("NOWY REKORD DNIA!" if wynik["rekord"] else "Rekord dnia: %d m   cel: %d m" % (w["dystans"], o["cel"]),
                  YEL if wynik["rekord"] else (200, 225, 255))]
        if wynik["nagroda"]:
            m, e = wynik["nagroda"]
            monety.dodaj(self.zapis, m)
            self.monety_jazda += m
            exp += rozwoj.dodaj_exp(self.zapis, e)
            linie.append(("CEL DNIA ZALICZONY!  +%d monet" % m, YEL))
        elif not w.get("nagroda"):
            linie.append(("Do celu dnia brakło %d m" % max(0, o["cel"] - g.dystans), (200, 225, 255)))
        linie.append(("+%d EXP   +%d monet" % (exp, self.monety_jazda), (170, 220, 255)))
        if rozwoj.poziom(self.zapis) > poz_przed:
            linie[-1] = ("+%d EXP   +%d monet   POZIOM YETI %d!" % (exp, self.monety_jazda, rozwoj.poziom(self.zapis)), YEL)
        g.wynik_linie = linie[:3]
        self.zlecenie("wyzwanie")
        zapisz_zapis(self.zapis, True)
        self.osi.sprawdz("wyzwanie", self, g, self.idx)

    def zlecenie(self, stat, ile=1):
        """Postęp zleceń bacy. Wykonane zlecenie: napis na dole ekranu."""
        for a in zl.dodaj(self.zapis, stat, ile):
            self.toasty.append(["ZLECENIE BACY WYKONANE: %s" % zl.nazwa(a), 0.0])
            self.osi_snd()
        zapisz_zapis(self.zapis)

    # ---- klawisze
    def akcja_gry(self, a):
        """Akcja z tabeli sterowania (klawiatura albo pad) w trakcie gry."""
        if self.st != "gra" or self.game is None:
            return
        g = self.game
        if g.st == "dar":                                             # wybór daru: skok bierze zaznaczony
            if a == "skok":
                self.wybierz_dar()
            return
        if a == "skok" and g.st == "play":
            g.jq = .15
        elif a == "super" and g.st == "play":
            g.uzyj_super()
        elif a == "pauza":
            if g.st == "play":
                g.st, self.pauza_sel = "pause", 0
            elif g.st == "pause":
                g.st = "play"
        elif a == "restart" and g.st in ("play", "start", "done", "over", "pause"):
            self.start(self.idx)
        elif a == "duch":
            self.pokaz_ducha = g.pokaz_ducha = not g.pokaz_ducha
            self.ust["duch"] = self.pokaz_ducha
            zapisz_zapis(self.zapis)

    def zdarzenie_pada(self, el):
        """Element z Pady.zdarzenie: klawisz menu, akcja gry albo przycisk do przypisania."""
        if self.st == "split" and self.split is not None and self.split.faza == "garaz":
            return None                                               # garaż dwóch graczy czyta pady sam
        if isinstance(el, tuple):
            if self.czeka and self.czeka[1] == 3:
                self.uklad.ustaw_pad(self.czeka[0], el[1])
                zapisz_zapis(self.zapis)
            self.czeka, self.pady.przechwyt = None, False
            return None
        if isinstance(el, str):
            return self.akcja_gry(el)
        return self.key(sterowanie.Pady.klawisz(el))

    def key(self, e):
        k = e.key
        if self.czeka is not None:                                    # czekamy na nowy klawisz
            return self.key_przypisz(k)
        if self.st == "split" and self.split is not None and self.split.pisze():
            return self.split.tekst(e)                                # nazwa gracza: litery nie są skrótami
        if k == pygame.K_f:
            self.pelny_ekran()
            return
        if k == pygame.K_F3:                                          # licznik FPS (dla testerów)
            self.fps_pokaz = not getattr(self, "fps_pokaz", False)
            return
        if k == pygame.K_m and self.st != "gra":
            self.wycisz()
            return
        if self.st == "split":
            if self.split.key(k) == "menu":
                self.split, self.st, self.sel = None, "wybor", self.sel
                garaz.zastosuj_wyglad(self.zapis)
            return None
        if self.st == "pomoc":
            if self.daj_pomoc().key(k) == "wyjdz":
                self.pomoc = None
                self.zapis["pomoc_widziana"] = True
                zapisz_zapis(self.zapis)
                self.st = getattr(self, "po_pomocy", "menu")
                self.sel = self.menu.index("JAK GRAĆ") if self.st == "menu" and self.sel else 0
            return None
        if self.st == "ustawienia":
            return self.key_ustawienia(k)
        if self.st == "dev":
            return self.key_dev(k)
        if self.st == "garaz":
            if self.garaz.key(k) == "wyjdz":
                self.st, self.sel = "menu", self.menu.index("JAMA YETI")
            return None
        if self.st == "gra" and self.game.st == "pause":
            return self.key_pauza(k)
        if self.st == "gra" and self.game.st == "dar":
            return self.key_dar(k)
        if self.st == "menu":
            if k in (pygame.K_UP, pygame.K_w):
                self.sel = (self.sel - 1) % len(self.menu)
            elif k in (pygame.K_DOWN, pygame.K_s):
                self.sel = (self.sel + 1) % len(self.menu)
            elif k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.wybierz_menu()
            elif k == pygame.K_ESCAPE:
                return "quit"
        elif self.st == "sekret_intro":
            if k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.start(-4)
        elif self.st == "wybor":
            n = len(self.wybor_pozycje())
            self.sel %= n
            if k in (pygame.K_UP, pygame.K_w):
                self.sel = (self.sel - 1) % n
            elif k in (pygame.K_DOWN, pygame.K_s):
                self.sel = (self.sel + 1) % n
            elif k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                if getattr(self, "wybor_split", False):
                    poz = self.wybor_pozycje()[self.sel]
                    dane = self.sekrety[poz[1]] if isinstance(poz, tuple) else self.dane[poz]
                    self.split, self.st = dwoch_graczy.Split(self, dane), "split"
                else:
                    self.start_wybor(self.sel)
            elif k == pygame.K_ESCAPE:
                if getattr(self, "wybor_split", False):
                    self.wybor_split, self.st, self.sel = False, "menu", self.menu.index("DWÓCH GRACZY")
                else:
                    self.st, self.sel = "menu", 1
        elif self.st == "osiagniecia":
            n = len(os_.LISTA)
            if k in (pygame.K_UP, pygame.K_w):
                self.sel = (self.sel - 1) % n
            elif k in (pygame.K_DOWN, pygame.K_s):
                self.sel = (self.sel + 1) % n
            elif k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                aid = os_.LISTA[self.sel]["id"]
                if aid in self.do_odebrania():                        # odbierz monety za osiągnięcie
                    self.zapis.setdefault("osiagniecia_odebrane", []).append(aid)
                    monety.dodaj(self.zapis, monety.MONETY_OSIAGNIECIE)
                    poz_przed = rozwoj.poziom(self.zapis)
                    if aid not in self.zapis.setdefault("osiagniecia_exp", []):
                        rozwoj.dodaj_exp(self.zapis, os_.exp_za(aid))
                        self.zapis["osiagniecia_exp"].append(aid)
                    zapisz_zapis(self.zapis)
                    self.odebrane_t = (aid, self.t, rozwoj.poziom(self.zapis) - poz_przed)
                    self.osi.sprawdz("rozwoj", self)
                    self.osi_snd()
                else:
                    self.st, self.sel = "menu", self.menu.index("OSIĄGNIĘCIA")
            elif k == pygame.K_ESCAPE:
                self.st, self.sel = "menu", self.menu.index("OSIĄGNIĘCIA")
        elif self.st == "wyzwanie":
            if k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.start(-3)
            elif k == pygame.K_ESCAPE:
                self.st, self.sel = "menu", self.menu.index("WYZWANIE DNIA")
        elif self.st == "koniec_dema":
            if wersja_demo.jest() and k in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.lista_zyczen()
            elif k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE, pygame.K_KP_ENTER):
                self.st, self.sel = "menu", 0
        elif self.st == "sterowanie":
            return self.key_sterowanie(k)
        elif self.st == "gra" and self.game.st in ("play", "start"):   # jazda: klawisze z tabeli akcji
            g = self.game
            if k == pygame.K_ESCAPE:
                if g.st == "play":
                    g.st, self.pauza_sel = "pause", 0
                else:
                    self.wyjdz_z_gry()
            elif k == pygame.K_m:
                self.wycisz()
            else:
                a = self.uklad.akcja_klawisza(k)
                if a and a not in sterowanie.TRZYMANE:
                    self.akcja_gry(a)
        elif self.st == "gra":
            g = self.game
            if g.st in ("done", "over") and k in OCENY_KLAWISZE and not self.uklad.akcja_klawisza(k):
                if self.dziennik.ocen(OCENY_KLAWISZE[k]):                 # 1.0.16: „Jak było?” do dziennika
                    self.ocena = OCENY_KLAWISZE[k]
                return None
            if k in (pygame.K_ESCAPE, pygame.K_p) and g.st == "play":
                g.st, self.pauza_sel = "pause", 0
            elif k == pygame.K_ESCAPE:
                self.wyjdz_z_gry()
            elif k == pygame.K_m:
                self.wycisz()
            elif k == pygame.K_g:
                self.pokaz_ducha = g.pokaz_ducha = not g.pokaz_ducha
                self.ust["duch"] = self.pokaz_ducha
                zapisz_zapis(self.zapis)
            elif self.uklad.akcja_klawisza(k) == "restart" and g.st in ("done", "over", "start"):
                self.start(self.idx)
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER) and g.st == "done" and self.idx == -1:
                self.st, self.sel = "menu", self.menu.index("TEST: PLATFORMY")
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER) and g.st == "done" and self.idx == -4:
                self.wyjdz_z_gry()
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER) and g.st == "done":
                if self.idx + 1 < len(self.dane):
                    self.start(self.idx + 1)
                else:
                    self.st = "koniec_dema"
            elif k in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                if g.st == "play":
                    g.jq = .15
                elif g.st == "over" and k == pygame.K_SPACE:
                    self.start(self.idx)
        return None

    # ---- muzyka
    def wycisz(self):
        self.cisza = not self.cisza
        if self.cisza:
            self.osi.sprawdz("cisza", self)
        if self.game:
            self.game.snd.muted = self.cisza
        self.glosnosc()

    def glosnosc(self):
        """Głośność muzyki i efektów z ustawień (M wycisza wszystko)."""
        try:
            pygame.mixer.music.set_volume(0 if self.cisza else self.ust.get("muzyka", 6) / 10)
        except pygame.error:
            pass
        if self.game and self.game.snd.ok:
            self.game.snd.muted = self.cisza
            for snd in self.game.snd.s.values():
                snd.set_volume(self.ust.get("efekty", 8) / 10)

    def wyjdz_z_gry(self):
        self.przerwij()
        if self.idx == -1:
            self.st, self.sel = "menu", 0
        elif self.idx == -2:
            self.st, self.sel = "menu", self.menu.index("BEZ KOŃCA")
        elif self.idx == -3:
            self.st, self.sel = "wyzwanie", 0
        elif self.idx == -4:
            zn = self.znalezione_sekrety()
            self.st, self.sel = "wybor", len(self.poziomy) + (zn.index(self.sekret_plik) if self.sekret_plik in zn else 0)
        else:
            self.st, self.sel = "wybor", self.idx

    # ---- pauza: wznów / od nowa / wyjdź
    PAUZA = ["WZNÓW", "OD NOWA", "USTAWIENIA", "WYJDŹ DO MENU"]

    def key_pauza(self, k):
        g = self.game
        if k in (pygame.K_UP, pygame.K_w):
            self.pauza_sel = (self.pauza_sel - 1) % len(self.PAUZA)
        elif k in (pygame.K_DOWN, pygame.K_s):
            self.pauza_sel = (self.pauza_sel + 1) % len(self.PAUZA)
        elif k in (pygame.K_ESCAPE, pygame.K_p) or self.uklad.akcja_klawisza(k) == "pauza":
            g.st = "play"
        elif k == pygame.K_m:
            self.wycisz()
        elif self.uklad.akcja_klawisza(k) == "restart":
            self.start(self.idx)
        elif k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            co = self.PAUZA[self.pauza_sel]
            if co == "WZNÓW":
                g.st = "play"
            elif co == "OD NOWA":
                self.start(self.idx)
            elif co == "USTAWIENIA":
                self.st, self.ust_sel, self.ust_powrot = "ustawienia", 0, "gra"
            else:
                self.wyjdz_z_gry()
        return None

    # ---- ustawienia
    USTAWIENIA = ["MUZYKA", "EFEKTY", "DUCH", "PEŁNY EKRAN", "OBRAZ", "JĘZYK", "STEROWANIE", "WRÓĆ"]

    def key_ustawienia(self, k):
        n = len(self.USTAWIENIA)
        co = self.USTAWIENIA[getattr(self, "ust_sel", 0)]
        zmiana = {pygame.K_LEFT: -1, pygame.K_a: -1, pygame.K_RIGHT: 1, pygame.K_d: 1}.get(k, 0)
        if k in (pygame.K_UP, pygame.K_w):
            self.ust_sel = (self.ust_sel - 1) % n
        elif k in (pygame.K_DOWN, pygame.K_s):
            self.ust_sel = (self.ust_sel + 1) % n
        elif k == pygame.K_ESCAPE or (co == "WRÓĆ" and k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER)):
            zapisz_zapis(self.zapis)
            if getattr(self, "ust_powrot", "menu") == "gra":
                self.st = "gra"
            else:
                self.st, self.sel = "menu", self.menu.index("USTAWIENIA")
        elif co in ("MUZYKA", "EFEKTY") and zmiana:
            klucz = co.lower()
            self.ust[klucz] = max(0, min(10, self.ust.get(klucz, 6) + zmiana))
            if co == "MUZYKA" and self.ust[klucz] == 0:               # suwak na 0 to też wyciszenie
                self.osi.sprawdz("cisza", self)
            elif zmiana > 0 and self.cisza:                          # podgłaśniasz: koniec wyciszenia z M
                self.wycisz()
            self.glosnosc()
            if co == "EFEKTY" and self.game:
                self.game.snd.play("fish")
        elif co == "DUCH" and (zmiana or k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER)):
            self.pokaz_ducha = self.ust["duch"] = not self.ust.get("duch", True)
            if self.game:
                self.game.pokaz_ducha = self.pokaz_ducha
        elif co == "JĘZYK" and (zmiana or k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER)):
            kody = [kod for kod, _ in jezyk.dostepne()]
            i = kody.index(jezyk.KOD) if jezyk.KOD in kody else 0
            self.ust["jezyk"] = kody[(i + (zmiana or 1)) % len(kody)]
            jezyk.ustaw(self.ust["jezyk"])
        elif co == "PEŁNY EKRAN" and k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            self.pelny_ekran()
        elif co == "OBRAZ" and (zmiana or k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER)):
            ekran.OSTRY = self.ust["ostry_obraz"] = not self.ust.get("ostry_obraz", True)
        elif co == "STEROWANIE" and k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            self.st, self.ster_w, self.ster_k = "sterowanie", 0, 0
        return None

    # ---- sterowanie: zmiana klawiszy i przycisków pada
    def key_sterowanie(self, k):
        wiersze = sterowanie.KOLEJNOSC + ["DOMYŚLNE", "WRÓĆ"]
        co = wiersze[self.ster_w]
        if k in (pygame.K_UP, pygame.K_w):
            self.ster_w = (self.ster_w - 1) % len(wiersze)
        elif k in (pygame.K_DOWN, pygame.K_s):
            self.ster_w = (self.ster_w + 1) % len(wiersze)
        elif k in (pygame.K_LEFT, pygame.K_a):
            self.ster_k = (self.ster_k - 1) % 4
        elif k in (pygame.K_RIGHT, pygame.K_d):
            self.ster_k = (self.ster_k + 1) % 4
        elif k == pygame.K_ESCAPE or (co == "WRÓĆ" and k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER)):
            zapisz_zapis(self.zapis)
            self.st, self.ust_sel = "ustawienia", self.USTAWIENIA.index("STEROWANIE")
        elif co == "DOMYŚLNE" and k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            self.uklad.domyslne()
            zapisz_zapis(self.zapis)
        elif co in sterowanie.AKCJE and k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            self.czeka = (co, self.ster_k)                            # następny klawisz / przycisk
            self.pady.przechwyt = self.ster_k == 3
        elif co in sterowanie.AKCJE and k in (pygame.K_DELETE, pygame.K_BACKSPACE) and self.ster_k < 3:
            self.uklad.usun_klawisz(co, self.ster_k)
            zapisz_zapis(self.zapis)
        return None

    def key_przypisz(self, k):
        a, kol = self.czeka
        if k == pygame.K_ESCAPE:
            pass
        elif kol == 3:
            return None                                               # pad: czekamy na przycisk pada
        elif k in (pygame.K_DELETE, pygame.K_BACKSPACE):
            self.uklad.usun_klawisz(a, kol)
        elif k in sterowanie.ZAKAZANE or k in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.info_ster = "Ten klawisz jest zajęty na stałe (Esc, Enter, F, F3, M)"
            return None
        else:
            w = self.uklad.ustaw_klawisz(a, min(kol, len(self.uklad.klawisze(a))), k)
            if w and w[0] == "odmowa":                                # inna akcja straciłaby jedyny klawisz
                self.info_ster = "To jedyny klawisz akcji %s. Najpierw daj jej inny." % sterowanie.AKCJE[w[1]][0]
                return None
            zapisz_zapis(self.zapis)
            self.czeka, self.pady.przechwyt = None, False
            self.info_ster = ("Zamiana: %s dostaje poprzedni klawisz." % sterowanie.AKCJE[w[1]][0]) if w else ""
            return None
        zapisz_zapis(self.zapis)
        self.czeka, self.pady.przechwyt, self.info_ster = None, False, ""
        return None

    def pelny_ekran(self):
        if ekran.okno is None:                                        # testy bez okna
            return
        self.ust["pelny"] = ekran.przelacz_pelny()
        zapisz_zapis(self.zapis)

    def muzyka(self):
        """Gra w menu menu.wav, a na trasie gra.wav. Brak dźwięku = cisza bez błędu."""
        nazwa = "gra.wav" if self.st == "gra" or getattr(self, "ust_powrot", "") == "gra" and self.st == "ustawienia" else "menu.wav"
        if nazwa == self.utwor:
            return
        self.utwor = nazwa
        try:
            if not os.path.exists(os.path.join(MUZYKA, nazwa)):
                gen_muzyka.main(MUZYKA)
            pygame.mixer.music.load(os.path.join(MUZYKA, nazwa))
            pygame.mixer.music.play(-1, fade_ms=600)
            self.glosnosc()
        except Exception:
            pass

    def wybierz_menu(self):
        co = self.menu[self.sel]
        if co == "GRAJ":
            self.start(self.nastepny_nieukonczony())
        elif co == "WYBÓR POZIOMU":
            self.st, self.sel, self.wybor_split = "wybor", self.nastepny_nieukonczony(), False
        elif co == "BEZ KOŃCA":
            self.start(-2)
        elif co == "WYZWANIE DNIA":
            self.st = "wyzwanie"
        elif co == "DWÓCH GRACZY":                                     # 1.0.16: podzielony ekran
            self.wybor_split, self.st, self.sel = True, "wybor", 0
        elif co == "TEST: PLATFORMY":
            self.start(-1)
        elif co == "OSIĄGNIĘCIA":
            self.st, self.sel = "osiagniecia", 0
        elif co == "USTAWIENIA":
            self.st, self.ust_sel, self.ust_powrot = "ustawienia", 0, "menu"
        elif co == "JAK GRAĆ":
            self.st, self.po_pomocy = "pomoc", "menu"
        elif co == "PEŁNY EKRAN":
            self.pelny_ekran()
        elif co == "DEWELOPER":
            self.st = "dev"
        elif co == "LISTA ŻYCZEŃ":
            self.lista_zyczen()
        elif co == "JAMA YETI":
            self.garaz, self.st = garaz.Garaz(self), "garaz"
            if zl.do_odebrania(self.zapis):                           # zlecenie czeka: od razu tablica
                self.garaz.otworz_zakladke("ZLECENIA")
        else:
            dokoncz_zapis()
            pygame.quit()
            sys.exit()

    def lista_zyczen(self):
        """Demo: otwiera stronę gry na Steamie w przeglądarce (albo Steamie)."""
        url = (wersja_demo.AKTYWNE or {}).get("strona_steam", "")
        if not url:
            self.toasty.append(["Strona gry na Steamie jeszcze nie działa. Zajrzyj wkrótce!", 0.0])
            return False
        try:
            import webbrowser
            if webbrowser.open(url):
                self.toasty.append(["Otwieram stronę gry na Steamie...", 0.0])
                return True
        except Exception:
            pass
        self.toasty.append([url, 0.0])                                # nie dało się otworzyć: pokaż adres
        return False

    # ---- klatka
    def tick(self, dt):
        self.t += dt
        self.osi.tick(dt)
        jazda = self.st == "gra" and self.game is not None and self.game.st == "play"
        _ODLOZONY["odkladaj"] = jazda
        if _ODLOZONY["z"] is not None and (not jazda or time.monotonic() - _ODLOZONY["t"] > ODSTEP_ZAPISU):
            dokoncz_zapis()
        if self.toasty:
            self.toasty[0][1] += dt
            if self.toasty[0][1] > 3.5:
                self.toasty.pop(0)
        self.muzyka()
        self.dzwiek_silnika(dt)
        if self.st == "garaz" and self.garaz:
            self.garaz.tick(dt)
        if self.st == "split" and self.split is not None:
            self.split.tick(dt)
            if self.split.wyjscie:
                self.split, self.st = None, "wybor"
                garaz.zastosuj_wyglad(self.zapis)
        if self.st == "sekret_intro":
            n, t, nowy = self.sekret_intro
            self.sekret_intro = (n, t + dt, nowy)
            if t + dt > SEKRET_INTRO:
                self.start(-4)
        if self.st == "pomoc":
            self.daj_pomoc().tick(dt)
        if self.st == "gra":
            g = self.game
            k = pygame.key.get_pressed()
            p_gaz, p_ham, p_dol = self.pady.stan()
            u = self.uklad
            g.gas = bool(u.wcisniety("gaz", k) or p_gaz)
            g.brk = bool(u.wcisniety("hamulec", k) or p_ham)
            g.dol = bool(u.wcisniety("salto", k) or p_dol)
            if g.st == "dar":
                self.dar_t += dt
            if g.st == "start":                                       # odliczanie
                self.odliczanie -= dt
                if self.odliczanie <= 0:
                    g.st, self.jazda_t = "play", .7
            self.jazda_t -= dt
            stare = list(g.pops)                                      # 1.0.16: trzymamy stare napisy, żeby nowy nie dostał
            before, x_przed, stare_pops = g.st, g.Y["x"] - g.dx, set(map(id, stare))   # tego samego id (przyczyna „?” w dzienniku)
            dt_gry = dt * pz.TEMPO_GRY                                # bazowe tempo gry (1.0.08: wolniej)
            if g.zwolnienie > 0:                                      # zwolnienie po salcie
                g.zwolnienie -= dt
                dt_gry = dt * pz.ZWOLNIENIE_TEMPO
            g.tick(dt_gry)
            self.liczniki(g)
            if g.lives < self.zycia:                                  # strata życia do dziennika
                czerwone = [q["t"] for q in g.pops if id(q) not in stare_pops and q["c"] == (255, 107, 94)]   # nowy napis o stracie (stare napisy mogły zniknąć w tej klatce)
                przyczyna = czerwone[-1] if czerwone else (g.reason or "?")
                przyczyna = {"Ratunku!": "Przepaść", "Spadłeś w przepaść!": "Przepaść",
                             "Ruchome piaski!": "Ruchome piaski", "Wciągnęły cię ruchome piaski!": "Ruchome piaski"}.get(przyczyna, przyczyna)
                for _ in range(self.zycia - g.lives):
                    self.dziennik.strata(x_przed, przyczyna)
                self.zycia = g.lives
            if before == "play" and g.st == "over" and self.idx == -2:
                self.zakoncz_bez_konca()
            elif g.st == "play" and self.dar_nast is not None and g.dystans >= self.dar_nast:
                self.pokaz_dary()
            if before == "play" and g.st == "over" and self.idx == -3:
                self.zakoncz_wyzwanie()
            if before == "play" and g.st == "sekret" and not self.odkryj_sekret(g.sekret):
                g.st = "play"                                         # brak pliku sekretu: jedziemy dalej
            if before == "play" and g.st == "done":
                self.zakoncz()
            elif g.st == "over" and self.dziennik.proba is not None:
                self.dziennik.koniec("smierc", g)

    def dzwiek_silnika(self, dt):
        g = self.game if self.st == "gra" else None
        self.silnik.update(g, dt, self.ust.get("efekty", 8), self.cisza)

    def liczniki(self, g):
        """Zbiera statystyki do osiągnięć: barany, złote oscypki, upadki."""
        st = self.zapis.setdefault("staty", {})
        barany = sum(1 for p in g.pens if p["big"] and p["st"] > 0)
        if barany > self.ost["barany"]:
            st["barany"] = st.get("barany", 0) + barany - self.ost["barany"]
            self.zlecenie("barany", barany - self.ost["barany"])
            self.ost["barany"] = barany
            zapisz_zapis(self.zapis)
            self.osi.sprawdz("baran", self, g, self.idx)
        zeb = st.setdefault("zlote", {}).setdefault(os.path.basename(self.plik(self.idx)), [])
        nowe = [f["x"] - g.dx for f in g.gold if f["got"] and f["x"] - g.dx not in zeb]   # x jak w pliku poziomu
        if nowe:
            zeb.extend(nowe)
            self.zarob(monety.MONETY_ZLOTY_OSCYPEK * len(nowe))        # złoty oscypek pierwszy raz
            zapisz_zapis(self.zapis)
            self.osi.sprawdz("zloty", self, g, self.idx)
        osc = sum(1 for f in g.fish if f["got"])                      # zwykłe oscypki na trasie
        if osc > self.ost["oscypki"]:
            st["oscypki"] = st.get("oscypki", 0) + osc - self.ost["oscypki"]
            self.zlecenie("oscypki", osc - self.ost["oscypki"])
            # 1.0.16: premia skrzynki narastająco w jeździe, żeby kolejność zbierania nie zmieniała wypłaty
            self.osc_ulamek = getattr(self, "osc_ulamek", 0.0) + monety.MONETY_OSCYPEK * (osc - self.ost["oscypki"]) * g.quad.get("monety_oscypki", 1)
            ile = int(self.osc_ulamek + 1e-9)
            self.osc_ulamek -= ile
            self.zarob(ile)
            self.ost["oscypki"] = osc
        if g.salta > self.ost["salta"]:
            st["salta"] = st.get("salta", 0) + g.salta - self.ost["salta"]
            self.zlecenie("salta", g.salta - self.ost["salta"])
            self.ost["salta"] = g.salta
            zapisz_zapis(self.zapis)
            self.osi.sprawdz("salto", self, g, self.idx)
        for co, lista in (("ceprzy", g.ceprzy), ("kozice", g.kozice)):   # przeskoczeni ceprzy, kozice na styk
            n = sum(1 for c in lista if c["nad"])
            if n > self.ost[co]:
                st[co] = st.get(co, 0) + n - self.ost[co]
                self.zlecenie(co, n - self.ost[co])
                self.ost[co] = n
                zapisz_zapis(self.zapis)
        owce = sum(1 for p in g.pens if not p["big"] and p["st"] > 0)   # zlecenia bacy
        if owce > self.ost["owce"]:
            st["owce"] = st.get("owce", 0) + owce - self.ost["owce"]
            self.zlecenie("owce", owce - self.ost["owce"])
            self.ost["owce"] = owce
        for co, n in (("podwojne", getattr(g, "salta_wielokrotne", 0)), ("punkty", g.score),
                      ("dystans", g.dystans if g.lawina else 0)):
            if n > self.ost[co]:
                self.zlecenie("lawina" if co == "dystans" else co, n - self.ost[co])
                self.ost[co] = n
        if g.st == "play":
            self.osi.sprawdz("klatka", self, g, self.idx)
        upadki = getattr(g, "upadki", 0)
        if upadki > self.ost["upadki"]:
            self.ost["upadki"] = upadki
            self.osi.sprawdz("upadek", self, g, self.idx)

    def draw(self, scr):
        self.draw_ekran(scr)
        self.osi.draw(scr)
        if self.toasty:
            self.draw_toast(scr)
        if getattr(self, "fps_pokaz", False):
            fps = self.zegar.get_fps() if getattr(self, "zegar", None) else 0
            ms = getattr(self, "ms_klatki", 0.0)
            kol = (120, 230, 120) if fps >= 55 else ((255, 210, 63) if fps >= 40 else (255, 107, 94))
            txt(scr, "FPS %d   klatka %.1f ms" % (round(fps), ms), 12, H - 16, 15, kol, "l")

    def draw_ekran(self, scr):
        if self.st == "gra":
            pauza = self.game.st == "pause"
            if pauza:                                                 # własne menu pauzy zamiast napisu z gry
                self.game.st = "play"
            self.game.draw(scr)
            if pauza:
                self.game.st = "pause"
            g = self.game
            monety.rysuj(scr, 30, 186, 9)                              # monety z tej jazdy
            txt(scr, "%d" % self.monety_jazda, 46, 186, 20, YEL, "l")
            if DEWELOPER and self.dev_nakladka and g.st in ("play", "start"):
                self.draw_nakladka(scr)
            if self.game.st == "done" and self.rekord:
                txt(scr, "NOWY REKORD!", W / 2, H / 2 + 208, 30, YEL)
            if self.game.st in ("done", "over") and self.dziennik.ostatni and not getattr(self.game, "wybuch_trwa", lambda: False)():
                self.draw_ocena(scr)
            if self.game.st == "done":
                self.draw_medal_wynik(scr)
            elif self.game.st == "start":
                n = int(self.odliczanie / (ODLICZANIE / 3)) + 1
                txt(scr, str(min(3, n)), W / 2, H / 2 - 60, 90, YEL)
            elif self.game.st == "pause":
                self.draw_pauza(scr)
            elif self.game.st == "dar":
                self.draw_dar(scr)
            if self.idx == -2 and self.dary and self.game.st == "play":
                self.draw_dary_hud(scr)
            if self.jazda_t > 0 and self.game.st == "play":
                txt(scr, "JAZDA!", W / 2, H / 2 - 60, 70, YEL)
            return
        if self.st == "garaz":
            self.garaz.draw(scr)
            return
        if self.st == "sekret_intro":
            return self.draw_sekret_intro(scr)
        if self.st == "split" and self.split is not None:
            return self.split.draw(scr)
        self.draw_tlo(scr)
        if self.st == "menu":
            self.draw_menu(scr)
        elif self.st == "wybor":
            self.draw_wybor(scr)
        elif self.st == "osiagniecia":
            self.draw_osiagniecia(scr)
        elif self.st == "ustawienia":
            self.draw_ustawienia(scr)
        elif self.st == "sterowanie":
            self.draw_sterowanie(scr)
        elif self.st == "pomoc":
            self.daj_pomoc().draw(scr)
        elif self.st == "dev":
            self.draw_dev(scr)
        elif self.st == "wyzwanie":
            self.draw_wyzwanie(scr)
        elif self.st == "koniec_dema":
            self.panel(scr)
            txt(scr, "KONIEC DEMA!", W / 2, H / 2 - 90, 52, YEL)
            txt(scr, "Yeti zdążył przed zamknięciem.", W / 2, H / 2 - 20, 24, BIALY)
            suma = sum(self.wynik(i).get("punkty", 0) for i in range(len(self.poziomy)))
            txt(scr, "Suma rekordów: %d" % suma, W / 2, H / 2 + 20, 24, ICE_TXT)
            if wersja_demo.jest():                                    # demo: zaproszenie do pełnej gry
                txt(scr, "W pełnej grze: kolejne krainy, więcej quadów i ulepszeń.", W / 2, H / 2 + 56, 18, BIALY)
                txt(scr, "Twój postęp z dema przejdzie do pełnej gry.", W / 2, H / 2 + 82, 18, SZARY)
                txt(scr, "ENTER: DODAJ DO LISTY ŻYCZEŃ NA STEAMIE   ESC: MENU", W / 2, H / 2 + 125, 20, self.blink())
            else:
                txt(scr, "Dzięki za grę w wersję alpha!", W / 2, H / 2 + 60, 20, SZARY)
                txt(scr, "ENTER: MENU", W / 2, H / 2 + 115, 22, self.blink())

    def draw_toast(self, scr):
        """Napis na dole ekranu: wykonane zlecenie bacy."""
        tekst, t = self.toasty[0]
        wjazd = max(0.0, min(1.0, t / .3, (3.5 - t) / .3))
        w = yq.font(18).size(jezyk.t(tekst))[0] + 60
        r = pygame.Rect(int(W / 2 - w / 2), int(H - 64 * wjazd), int(w), 44)
        ekran.zaslon(r)
        pygame.draw.rect(scr, (96, 62, 34), r, border_radius=12)
        pygame.draw.rect(scr, (8, 22, 43), r, 3, border_radius=12)
        pygame.draw.rect(scr, (230, 200, 140), r.inflate(-10, -10), 1, border_radius=9)
        txt(scr, tekst, r.centerx, r.centery, 18, YEL)

    def draw_wyzwanie(self, scr):
        """Ekran przed wyzwaniem dnia: trasa, zestaw dnia, cel, rekord i seria."""
        self.panel(scr)
        w = wz.stan(self.zapis)
        o = wz.opis(w["data"])
        r_, m_, d_ = w["data"].split("-")
        txt(scr, "WYZWANIE DNIA", W / 2, H / 2 - 160, 36, BIALY)
        txt(scr, "%s.%s.%s  ·  ta sama trasa dla wszystkich" % (d_, m_, r_), W / 2, H / 2 - 126, 16, YEL)
        nazwa, opis_mod, _ = o["mod"]
        txt(scr, nazwa, W / 2 - 280, H / 2 - 92, 22, ORANGE, "l")
        txt(scr, opis_mod, W / 2 - 280, H / 2 - 68, 15, BIALY, "l")
        sup = rozwoj.SUPER[o["super"]][1]
        txt(scr, "Super umiejętność dnia: %s (klawisz %s)" % (sup, self.opis_klawiszy("super").split(" ")[0]),
            W / 2 - 280, H / 2 - 40, 15, (170, 220, 255), "l")
        u = o["ulepszenia"]
        txt(scr, "Quad dnia: silnik %d  moc %d  opony %d  zawieszenie %d  hamulce %d  magnes %d" % tuple(
            u[k] for k in wz.KOLEJNOSC_ULEPSZEN), W / 2 - 280, H / 2 - 16, 14, SZARY, "l")
        txt(scr, "Twój garaż i rozwój yetiego dziś się nie liczą!", W / 2 - 280, H / 2 + 6, 14, SZARY, "l")
        txt(scr, "CEL DNIA: %d m" % o["cel"], W / 2 - 280, H / 2 + 40, 22, YEL, "l")
        if w.get("nagroda"):
            txt(scr, "NAGRODA ODEBRANA", W / 2 + 280, H / 2 + 40, 18, (120, 230, 140), "r")
        else:
            monety.rysuj(scr, W / 2 + 120, H / 2 + 40, 9, self.t)
            txt(scr, "%d  +%d EXP" % (o["nagroda_monety"], o["nagroda_exp"]), W / 2 + 280, H / 2 + 40, 18, YEL, "r")
        txt(scr, "Rekord dnia: %d m   punkty: %d   próby: %d" % (w.get("dystans", 0), w.get("punkty", 0),
                                                              w.get("proby", 0)), W / 2 - 280, H / 2 + 76, 17, BIALY, "l")
        hist = sorted(w.get("historia", {}).items())[-3:]
        if hist:
            txt(scr, "Poprzednie dni: " + "   ".join("%s: %d m" % (d[8:10] + "." + d[5:7], v.get("dystans", 0))
                                                     for d, v in hist), W / 2 - 280, H / 2 + 104, 14, SZARY, "l")
        if w.get("seria", 0) > 1:
            txt(scr, "Seria: %d dni z rzędu" % w["seria"], W / 2 + 280, H / 2 + 76, 15, ORANGE, "r")
        txt(scr, "ENTER: JEDŹ!   ESC: MENU", W / 2, H / 2 + 150, 22, self.blink())

    def draw_pauza(self, scr):
        self.panel(scr)
        txt(scr, "PAUZA", W / 2, H / 2 - 130, 48, BIALY)
        for i, m in enumerate(self.PAUZA):
            sel = i == self.pauza_sel
            txt(scr, ("> %s <" % m) if sel else m, W / 2, H / 2 - 50 + i * 46, 28, YEL if sel else BIALY)
        txt(scr, "Esc / P: wznów   %s: od nowa   M: dźwięk" % self.opis_klawiszy("restart").split(" / ")[0], W / 2, H / 2 + 170, 16, SZARY)

    def draw_ustawienia(self, scr):
        self.panel(scr)
        txt(scr, "USTAWIENIA", W / 2, H / 2 - 150, 40, BIALY)
        for i, m in enumerate(self.USTAWIENIA):
            sel = i == getattr(self, "ust_sel", 0)
            y = H / 2 - 92 + i * 36
            col = YEL if sel else BIALY
            if m in ("MUZYKA", "EFEKTY"):
                v = self.ust.get(m.lower(), 6)
                txt(scr, m, W / 2 - 230, y, 26, col, "l")
                for j in range(10):                                     # pasek głośności
                    r = pygame.Rect(W / 2 + 10 + j * 22, y - 10, 18, 20)
                    pygame.draw.rect(scr, YEL if j < v else (40, 62, 92), r, border_radius=3)
                txt(scr, "WYCISZONE (M)" if self.cisza else "%d" % (v * 10), W / 2 + 250, y, 18 if not self.cisza else 13,
                    ORANGE if self.cisza else col, "l")
            elif m == "PEŁNY EKRAN":
                txt(scr, m, W / 2 - 230, y, 26, col, "l")
                txt(scr, "TAK" if ekran.pelny else "NIE", W / 2 + 10, y, 24, col, "l")
            elif m == "OBRAZ":
                txt(scr, m, W / 2 - 230, y, 26, col, "l")
                txt(scr, "OSTRY (PIKSELE)" if self.ust.get("ostry_obraz", True) else "GŁADKI", W / 2 + 10, y, 24, col, "l")
            elif m == "JĘZYK":
                txt(scr, m, W / 2 - 230, y, 26, col, "l")
                nazwy = dict(jezyk.dostepne())
                ekran_naz = nazwy.get(jezyk.KOD, "POLSKI")
                txt(scr, ("< %s >" % ekran_naz) if sel else ekran_naz, W / 2 + 10, y, 24, col, "l")
            elif m == "DUCH":
                txt(scr, m, W / 2 - 230, y, 26, col, "l")
                txt(scr, "WŁĄCZONY" if self.ust.get("duch", True) else "WYŁĄCZONY", W / 2 + 10, y, 24, col, "l")
            else:
                txt(scr, ("> %s <" % m) if sel else m, W / 2, y, 26, col)
        txt(scr, "Strzałki góra/dół: wybór   lewo/prawo: zmiana   Esc: wróć", W / 2, H / 2 + 176, 16, SZARY)

    def draw_sterowanie(self, scr):
        ekran.zaslon()
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((8, 22, 43, 150))
        scr.blit(ov, (0, 0))
        r = pygame.Rect(W // 2 - 400, H // 2 - 240, 800, 480)
        pygame.draw.rect(scr, (22, 60, 102), r, border_radius=22)
        pygame.draw.rect(scr, (8, 22, 43), r, 5, border_radius=22)
        pygame.draw.rect(scr, (79, 134, 189), r.inflate(-24, -24), 2, border_radius=16)
        txt(scr, "STEROWANIE", W / 2, H / 2 - 200, 34, BIALY)
        kol_x = [W / 2 - 60, W / 2 + 50, W / 2 + 160, W / 2 + 290]
        for j, n in enumerate(("KLAWISZ 1", "KLAWISZ 2", "KLAWISZ 3", "PAD")):
            txt(scr, n, kol_x[j], H / 2 - 160, 13, SZARY)
        wiersze = sterowanie.KOLEJNOSC + ["DOMYŚLNE", "WRÓĆ"]
        for i, a in enumerate(wiersze):
            y = H / 2 - 128 + i * 32
            sel = i == self.ster_w
            if a in sterowanie.AKCJE:
                txt(scr, sterowanie.AKCJE[a][0], W / 2 - 370, y, 16, YEL if sel else BIALY, "l")
                kl = self.uklad.klawisze(a)
                for j in range(4):
                    tekst = (sterowanie.nazwa_klawisza(kl[j]) if j < len(kl) else "-") if j < 3 else self.uklad.pad(a)
                    if self.czeka == (a, j):
                        tekst = "NACIŚNIJ…" if j < 3 else "PRZYCISK PADA…"
                    if sel and j == self.ster_k:
                        pygame.draw.rect(scr, (52, 104, 158), (kol_x[j] - 52, y - 13, 104, 26), border_radius=7)
                    txt(scr, tekst, kol_x[j], y, 14 if len(tekst) < 10 else 11,
                        YEL if (sel and j == self.ster_k) else BIALY)
            else:
                nap = "PRZYWRÓĆ DOMYŚLNE" if a == "DOMYŚLNE" else "WRÓĆ"
                txt(scr, ("> %s <" % nap) if sel else nap, W / 2, y + 6, 20, YEL if sel else BIALY)
        info = getattr(self, "info_ster", "") or ("Esc: anuluj   Delete: usuń klawisz" if self.czeka else
                                                  "Enter: zmień   Delete: usuń   strzałki: wybór   Esc: wróć")
        txt(scr, info, W / 2, H / 2 + 212, 14, SZARY)

    def opis_klawiszy(self, a):
        return " / ".join(jezyk.t(sterowanie.nazwa_klawisza(k)) for k in self.uklad.klawisze(a))

    def daj_pomoc(self):
        if getattr(self, "pomoc", None) is None:
            self.pomoc = pomoc.Pomoc(self)
        return self.pomoc

    def draw_pomoc(self, scr):
        self.panel(scr)
        txt(scr, "JAK GRAĆ", W / 2, H / 2 - 160, 40, YEL)
        linie = [
            ("Dojedź do schroniska i ZATRZYMAJ SIĘ przy nim przed zamknięciem.", BIALY),
            ("%s  gaz      %s  hamulec i wsteczny" % (self.opis_klawiszy("gaz"), self.opis_klawiszy("hamulec")), BIALY),
            ("%s  skok      %s  w powietrzu salto" % (self.opis_klawiszy("skok"), self.opis_klawiszy("salto")), BIALY),
            ("Owce rozjedziesz zawsze, barany tylko przy 60 km/h.", ICE_TXT),
            ("Kłody, ceprów i kozice przeskakuj. Ląduj na kołach!", ICE_TXT),
            ("Zbieraj oscypki i złote oscypki, bij czasy na medale.", ICE_TXT),
            ("Esc / %s pauza   %s restart   %s duch   M dźwięk   F pełny ekran   F3 FPS" % (
                self.opis_klawiszy("pauza"), self.opis_klawiszy("restart"), self.opis_klawiszy("duch")), SZARY),
            ("Pad: %s gaz   %s hamulec   %s skok   %s salto   %s pauza" % tuple(
                self.uklad.pad(a) for a in ("gaz", "hamulec", "skok", "salto", "pauza")), SZARY),
        ]
        for i, (l, c) in enumerate(linie):
            txt(scr, l, W / 2, H / 2 - 112 + i * 34, 18 if i in (0, 7) else 19, c)
        txt(scr, "ENTER / A: GRAMY!", W / 2, H / 2 + 172, 22, self.blink())

    def blink(self):
        return BIALY if int(self.t * 2) % 2 else ORANGE

    def draw_tlo(self, scr):
        ekran.ostre = False                                           # tło jak świat gry
        self._draw_tlo(scr)
        ekran.ostre = True

    def _draw_tlo(self, scr):
        g = self.tlo
        if not g:
            scr.fill((26, 111, 181))
            return
        x = g.dane["start"] + (self.t * 160) % max(1000, g.meta - g.dane["start"])
        g.cam, g.shx, g.shy = x - 280, 0, 0
        g.camYs = g.T.surface(x + 200) - 390
        g.draw_back(scr, g.cam)
        g.draw_ground(scr)
        g.draw_extra(scr)
        img, org = yq.yeti_surface(self.t * 30, self.t, 500)
        ang = math.atan((g.T.surface(x + 2) - g.T.surface(x - 2)) / 4)
        yq.blit_rot(scr, img, ang, org, g.sp(x, g.T.surface(x)))

    def panel(self, scr):
        ekran.zaslon()                                                # napisy pod panelem zostają pod nim
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((8, 22, 43, 150))
        scr.blit(ov, (0, 0))
        r = pygame.Rect(W // 2 - 320, H // 2 - 200, 640, 400)
        pygame.draw.rect(scr, (22, 60, 102), r, border_radius=22)
        pygame.draw.rect(scr, (8, 22, 43), r, 5, border_radius=22)
        pygame.draw.rect(scr, (79, 134, 189), r.inflate(-24, -24), 2, border_radius=16)

    def draw_menu(self, scr):
        self.panel(scr)
        if swieta.jest():                                             # 1.0.16: świąteczne menu
            swieta.choinka(scr, W / 2 - 392, H - 22, 220, self.t)
            swieta.lancuch_lampek(scr, W / 2 - 300, W / 2 + 300, H / 2 - 198, self.t)
            txt(scr, "WESOŁYCH", W / 2 + 400, H / 2 - 160, 20, (255, 120, 110))
            txt(scr, "ŚWIĄT!", W / 2 + 400, H / 2 - 136, 20, (255, 120, 110))
        txt(scr, "YETI NA QUADZIE", W / 2, H / 2 - 140, 56, BIALY)
        txt(scr, ("WERSJA DEWELOPERSKA  ·  %s" if DEWELOPER else "DEMO  ·  WERSJA %s" if wersja_demo.jest()
                  else "DEMO ALPHA  ·  WERSJA %s") % WERSJA,
            W / 2, H / 2 - 88, 22, (255, 140, 90) if DEWELOPER else YEL)
        for i, m in enumerate(self.menu):
            col = YEL if i == self.sel else BIALY
            y = H / 2 - 50 + i * min(36, 196 / max(1, len(self.menu) - 1))
            txt(scr, ("> %s <" % m) if i == self.sel else m, W / 2, y, 26, col)
            n = (len(self.do_odebrania()) if m == "OSIĄGNIĘCIA" else zl.do_odebrania(self.zapis) if m == "JAMA YETI"
                 else 0)
            if n:                                                     # monety czekają na odebranie
                bx = W / 2 + yq.font(26).size(jezyk.t(("> %s <" % m) if i == self.sel else m))[0] / 2 + 18
                pygame.draw.circle(scr, (230, 70, 60), (int(bx), int(y)), 11)
                txt(scr, str(n), bx, y, 14, BIALY)
        self.draw_portfel(scr, W / 2 + 296, H / 2 - 176)
        txt(scr, "Strzałki: wybór   Enter: zatwierdź   M: muzyka %s" % (
            "wył." if self.cisza or self.ust.get("muzyka", 6) == 0 else "wł."),
            W / 2, H / 2 + 180, 16, SZARY)
        uwaga = ("Nie można zapisać gry! Sprawdź miejsce na dysku." if magazyn().blad
                 else self.info_zapis if self.t < 12 else "")
        if uwaga:
            txt(scr, uwaga, W / 2, H / 2 + 226, 16, (255, 107, 94) if magazyn().blad else YEL)

    def draw_portfel(self, scr, x, y):
        """Stan portfela w prawym górnym rogu panelu (x = prawa krawędź)."""
        tekst = "%d" % monety.stan(self.zapis)
        w = yq.font(22).size(tekst)[0]
        monety.rysuj(scr, x - w - 16, y, 11, self.t)
        txt(scr, tekst, x, y, 22, YEL, "r")

    def draw_sekret_intro(self, scr):
        """Plansza po wjechaniu w ukryte wejście."""
        nazwa, t, nowy = self.sekret_intro
        if self.game is not None:
            self.game.draw_kadr(scr)
        zaslona = pygame.Surface((W, H), pygame.SRCALPHA)
        zaslona.fill((10, 12, 24, min(235, int(t / .6 * 235))))
        scr.blit(zaslona, (0, 0))
        if t > .4:
            txt(scr, "ODKRYŁEŚ SEKRET!" if nowy else "SEKRET", W / 2, H / 2 - 50, 52, YEL)
            txt(scr, nazwa, W / 2, H / 2 + 14, 30, BIALY)
            txt(scr, "Od teraz znajdziesz go w WYBORZE POZIOMU.", W / 2, H / 2 + 58, 18, SZARY)

    def draw_wybor(self, scr):
        self.panel(scr)
        txt(scr, "DWÓCH GRACZY: WYBIERZ TRASĘ" if getattr(self, "wybor_split", False) else "WYBÓR POZIOMU", W / 2, H / 2 - 160, 36, BIALY)
        if getattr(self, "wybor_split", False):
            txt(scr, "Gracz 1: A/D, W lub spacja, S, E    Gracz 2: strzałki, prawy Ctrl    (pad = gracz 2)", W / 2, H / 2 - 128, 14, SZARY)
        pozycje = self.wybor_pozycje()
        n = len(pozycje)
        self.sel %= max(1, n)
        od = max(0, min(self.sel - 2, n - 5))
        for j, jj in enumerate(range(od, min(n, od + 5))):
            y = H / 2 - 100 + j * 56
            poz = pozycje[jj]
            sekret = isinstance(poz, tuple)
            if sekret:
                dane_i = self.sekrety[poz[1]]
                w = self.zapis["poziomy"].get(poz[1], {})
            else:
                i, dane_i = poz, self.dane[poz]
                w = self.wynik(i)
            sel = jj == self.sel
            if sel:
                pygame.draw.rect(scr, (150, 110, 40) if sekret else (79, 134, 189), (W / 2 - 290, y - 24, 580, 50), border_radius=10)
            nazwa = dane_i.get("nazwa", poz[1] if sekret else os.path.basename(self.poziomy[i]))
            napis = ("SEKRET: %s" % nazwa[:24]) if sekret else "%d. %s" % (i + 1, nazwa[:30])
            txt(scr, napis, W / 2 - 274, y - 6, 22, YEL if sel else BIALY, "l")
            if w.get("ukonczony"):                                    # serce: przejechany bez straty życia
                hx = W / 2 - 274 + yq.font(22).size(jezyk.t(napis))[0] + 18
                self.serce(scr, hx, y - 6, w.get("bez_straty"))
            m = pz.medale(dane_i)
            if w.get("ukonczony"):
                info = "rekord %d   czas %.1f s   złote %d/%d   próby %d" % (
                    w.get("punkty", 0), w.get("czas", 0), w.get("zlote", 0), w.get("zlote_max", 0), w.get("proby", 0))
            else:
                info = "jeszcze nie ukończony" + ("   próby %d" % w["proby"] if w.get("proby") else "")
            txt(scr, info, W / 2 - 274, y + 16, 14, SZARY, "l")
            for j_, k in enumerate(pz.MEDALE):                       # trzy medale: zdobyte kolorowe
                mx = W / 2 + 196 + j_ * 34
                pz.rysuj_medal(scr, mx, y - 2, 11, j_ + 1 if w.get("medal", 0) > j_ else 0)
                txt(scr, pz.mmss(m[k]), mx, y + 18, 11, pz.KOLORY_MEDALI[k])
        txt(scr, "Enter: graj   Esc: menu   (w grze G: duch)   serce: bez straty życia", W / 2, H / 2 + 176, 15, SZARY)

    @staticmethod
    def serce(scr, x, y, pelne):
        """Małe serce: czerwone = poziom przejechany bez straty życia, puste = jeszcze nie."""
        kol = (230, 60, 70) if pelne else (8, 22, 43)
        pkt = [(x - 9, y - 2), (x, y + 9), (x + 9, y - 2)]
        for p_ in ((x - 4.5, y - 3), (x + 4.5, y - 3)):
            pygame.draw.circle(scr, kol, p_, 5)
        pygame.draw.polygon(scr, kol, pkt)
        if not pelne:
            pygame.draw.circle(scr, (159, 195, 227), (x - 4.5, y - 3), 5, 2, draw_top_left=True, draw_top_right=True,
                               draw_bottom_left=True)
            pygame.draw.circle(scr, (159, 195, 227), (x + 4.5, y - 3), 5, 2, draw_top_left=True, draw_top_right=True,
                               draw_bottom_right=True)
            pygame.draw.lines(scr, (159, 195, 227), False, pkt, 2)

    def draw_ocena(self, scr):
        """Pytanie po jeździe: ocena 1–5 klawiszami cyfr, trafia do dziennika testu."""
        y = H / 2 + 174                                               # pod panelem wyników, na ciemnej pigułce
        rrect(scr, (18, 35, 58), W / 2 - 250, y - 13, 500, 26, 10, olw=2)
        if getattr(self, "ocena", None):
            txt(scr, "Twoja ocena tej jazdy: %d/5. Dzięki!" % self.ocena, W / 2, y, 16, YEL)
        else:
            txt(scr, "Jak było? Oceń jazdę klawiszem 1–5 (1 słabo, 5 super)", W / 2, y, 16, (170, 220, 255))

    def draw_medal_wynik(self, scr):
        """Medal po prawej stronie panelu wyników i ile zabrakło do lepszego."""
        g, m = self.game, self.medal_teraz
        cx, cy = W / 2 + 222, H / 2 - 40
        pz.rysuj_medal(scr, cx, cy, 30, m)
        if m:
            k = pz.MEDALE[m - 1]
            txt(scr, pz.NAZWY_MEDALI[k], cx, cy + 48, 20, pz.KOLORY_MEDALI[k])
        else:
            txt(scr, "BEZ MEDALU", cx, cy + 48, 16, SZARY)
        if m < 3:
            k = pz.MEDALE[m]
            brak = g.time - pz.medale(self.dane_poz(self.idx))[k]
            if brak < 60:
                napis = {"braz": "do brązu: %.1f s", "srebro": "do srebra: %.1f s",
                         "zloto": "do złota: %.1f s"}[k] % brak
            else:                                                    # dłużej niż minuta: minuty i sekundy
                napis = {"braz": "do brązu: %s", "srebro": "do srebra: %s", "zloto": "do złota: %s"}[k] % pz.mmss(brak, True)
            txt(scr, napis, cx, cy + 72, 17, pz.KOLORY_MEDALI[k])   # 1.0.16: wyraźniej
        if getattr(self, "pobity_duch", False):
            txt(scr, "DUCH POBITY!", cx, cy - 52, 16, (210, 230, 250))
        monety.rysuj(scr, cx - 44, cy + 124, 10, self.t)
        txt(scr, "+%d" % self.monety_jazda, cx - 28, cy + 124, 22, YEL, "l")
        e = getattr(self, "exp_info", None)
        if e:
            txt(scr, "+%d EXP" % e[0], cx, cy + 98, 16, (170, 220, 255))
            if e[2] > e[1]:
                txt(scr, "POZIOM YETI %d!  +%d PUNKT ROZWOJU (JAMA YETI)" % (e[2], e[2] - e[1]), W / 2, H / 2 + 238, 20,
                    YEL if int(self.t * 3) % 2 else (255, 255, 255))

    def draw_osiagniecia(self, scr):
        self.panel(scr)
        txt(scr, "OSIĄGNIĘCIA", W / 2, H / 2 - 160, 36, BIALY)
        txt(scr, "%d / %d" % (self.osi.ile(), len(os_.LISTA)), W / 2, H / 2 - 126, 18, YEL)
        n = len(os_.LISTA)
        od = max(0, min(self.sel - 2, n - 5))
        for j, i in enumerate(range(od, min(n, od + 5))):
            a = os_.LISTA[i]
            y = H / 2 - 84 + j * 52
            kiedy = self.osi.odblokowane.get(a["id"])
            if i == self.sel:
                pygame.draw.rect(scr, (79, 134, 189), (W / 2 - 290, y - 24, 580, 50), border_radius=10)
            os_.rysuj_puchar(scr, W / 2 - 254, y + 2, .75, bool(kiedy), self.t)
            txt(scr, a["nazwa"], W / 2 - 214, y - 8, 20, YEL if kiedy else SZARY, "l")
            txt(scr, a["opis"], W / 2 - 214, y + 14, 14, BIALY if kiedy else SZARY, "l")
            if kiedy and a["id"] in self.do_odebrania():               # monety do odebrania
                puls = int(20 * math.sin(self.t * 5))
                pygame.draw.rect(scr, (226, 140 + puls, 30), (W / 2 + 128, y - 20, 150, 40), border_radius=8)
                pygame.draw.rect(scr, (120, 60, 10), (W / 2 + 128, y - 20, 150, 40), 2, border_radius=8)
                monety.rysuj(scr, W / 2 + 145, y, 8, self.t)
                txt(scr, "ODBIERZ +%d" % monety.MONETY_OSIAGNIECIE, W / 2 + 264, y - 8, 15, BIALY, "r")
                txt(scr, "+%d EXP" % os_.exp_za(a["id"]), W / 2 + 264, y + 9, 14, (150, 235, 255), "r")
            elif kiedy:
                txt(scr, kiedy, W / 2 + 274, y - 8, 13, (120, 230, 140), "r")
                ost = getattr(self, "odebrane_t", None)
                if ost and ost[0] == a["id"] and self.t - ost[1] < 1.2:
                    txt(scr, "+%d  +%d EXP" % (monety.MONETY_OSIAGNIECIE, os_.exp_za(a["id"])), W / 2 + 274,
                        y + 12 - (self.t - ost[1]) * 20, 16, YEL, "r")
            elif "postep" in a:
                ile, ma = a["postep"](self)
                txt(scr, "%d / %d" % (ile, ma), W / 2 + 274, y - 8, 15, SZARY, "r")
                pygame.draw.rect(scr, (8, 22, 43), (W / 2 + 174, y + 8, 100, 8), border_radius=4)
                if ma:
                    pygame.draw.rect(scr, YEL, (W / 2 + 174, y + 8, 100 * ile // ma, 8), border_radius=4)
                txt(scr, "+%d EXP" % os_.exp_za(a["id"]), W / 2 + 164, y - 8, 13, (110, 170, 200), "r")
            else:
                txt(scr, "+%d EXP" % os_.exp_za(a["id"]), W / 2 + 274, y, 14, (110, 170, 200), "r")
        wyb = os_.LISTA[self.sel]["id"]
        brak = [] if wyb in self.osi.odblokowane else os_.brakujace(self, wyb)
        if brak:                                                      # które poziomy jeszcze zostały
            krotkie = [n.split(": ", 1)[0] for n in brak]            # „TATRY II: FERIE U BACY” -> „TATRY II”
            tekst = "Zostały: " + ", ".join(krotkie)
            rozm = 14
            while rozm > 10 and yq.font(rozm).size(jezyk.t(tekst))[0] > 590:
                rozm -= 1
            txt(scr, tekst, W / 2, H / 2 + 154, rozm, ORANGE)
        ost = getattr(self, "odebrane_t", None)
        if ost and len(ost) > 2 and ost[2] > 0 and self.t - ost[1] < 3:
            txt(scr, "POZIOM YETI %d!  +%d PUNKT ROZWOJU (JAMA YETI)" % (rozwoj.poziom(self.zapis), ost[2]), W / 2, H / 2 + 176,
                16, YEL if int(self.t * 3) % 2 else BIALY)
        else:
            txt(scr, "Enter: odbierz monety i exp   Esc: menu" if self.do_odebrania() else "Esc: menu", W / 2, H / 2 + 176, 16,
                SZARY)
        self.draw_portfel(scr, W / 2 + 296, H / 2 - 176)

    def osi_snd(self):
        try:
            (self.tlo.snd if self.tlo else self.game.snd).play("fish")
        except Exception:
            pass

    # ---- wersja deweloperska
    DEV_AKCJE = ["NAKŁADKA W GRZE", "KOŁA (WHEELIE)", "MONETY +1000", "MONETY = 0", "ODBLOKUJ POZIOMY",
                 "DOMYŚLNY QUAD", "WRÓĆ"]

    def dev_wiersze(self):
        return self.DEV_AKCJE[:-1] + list(pz.QUAD) + ["WRÓĆ"]

    def key_dev(self, k):
        rows = self.dev_wiersze()
        n = len(rows)
        co = rows[self.dev_sel]
        zmiana = {pygame.K_LEFT: -1, pygame.K_a: -1, pygame.K_RIGHT: 1, pygame.K_d: 1}.get(k, 0)
        ok = k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER)
        dq = self.zapis.setdefault("dev_quad", {})
        if k in (pygame.K_UP, pygame.K_w):
            self.dev_sel = (self.dev_sel - 1) % n
        elif k in (pygame.K_DOWN, pygame.K_s):
            self.dev_sel = (self.dev_sel + 1) % n
        elif k == pygame.K_PAGEUP:
            self.dev_sel = max(0, self.dev_sel - 8)
        elif k == pygame.K_PAGEDOWN:
            self.dev_sel = min(n - 1, self.dev_sel + 8)
        elif k == pygame.K_ESCAPE or (co == "WRÓĆ" and ok):
            zapisz_zapis(self.zapis)
            self.st, self.sel = "menu", self.menu.index("DEWELOPER")
        elif co == "NAKŁADKA W GRZE" and (ok or zmiana):
            self.dev_nakladka = not self.dev_nakladka
        elif co == "KOŁA (WHEELIE)" and (ok or zmiana):
            pz.KOLA = not pz.KOLA
        elif co == "MONETY +1000" and ok:
            monety.dodaj(self.zapis, 1000)
        elif co == "MONETY = 0" and ok:
            self.zapis["monety"] = 0
        elif co == "ODBLOKUJ POZIOMY" and ok:
            for p in self.poziomy:
                self.zapis["poziomy"].setdefault(os.path.basename(p), {})["ukonczony"] = True
        elif co == "DOMYŚLNY QUAD" and ok:
            dq.clear()
        elif co in pz.QUAD:
            if ok:                                                    # Enter: wartość domyślna
                dq.pop(co, None)
            elif zmiana:
                d = pz.QUAD[co]
                krok = abs(d) * .05 or .01                            # 5% wartości domyślnej
                if pygame.key.get_mods() & pygame.KMOD_SHIFT:
                    krok *= 4
                v = dq.get(co, d) + zmiana * krok
                dq[co] = round(v) if isinstance(d, int) and not isinstance(d, bool) else round(v, 3)
        zapisz_zapis(self.zapis)
        return None

    def draw_dev(self, scr):
        ekran.zaslon()
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((8, 22, 43, 170))
        scr.blit(ov, (0, 0))
        r = pygame.Rect(W // 2 - 400, H // 2 - 250, 800, 500)
        pygame.draw.rect(scr, (22, 60, 102), r, border_radius=22)
        pygame.draw.rect(scr, (8, 22, 43), r, 5, border_radius=22)
        txt(scr, "DEWELOPER", W / 2, H / 2 - 222, 30, YEL)
        self.draw_portfel(scr, W / 2 + 370, H / 2 - 222)
        rows = self.dev_wiersze()
        dq = self.zapis.get("dev_quad", {})
        widac = 12
        od = max(0, min(self.dev_sel - widac // 2, len(rows) - widac))
        for j, i in enumerate(range(od, min(len(rows), od + widac))):
            co = rows[i]
            y = H / 2 - 180 + j * 30
            sel = i == self.dev_sel
            if sel:
                pygame.draw.rect(scr, (79, 134, 189), (W / 2 - 370, y - 14, 740, 28), border_radius=7)
            col = YEL if sel else BIALY
            if co in pz.QUAD:
                zm = co in dq
                txt(scr, "quad: " + co, W / 2 - 350, y, 15, col, "l")
                txt(scr, str(dq.get(co, pz.QUAD[co])), W / 2 + 200, y, 16, (255, 170, 90) if zm else col, "r")
                txt(scr, "dom. %s" % pz.QUAD[co], W / 2 + 350, y, 13, SZARY, "r")
            else:
                stan = {"NAKŁADKA W GRZE": "WŁĄCZONY" if self.dev_nakladka else "WYŁĄCZONY",
                        "KOŁA (WHEELIE)": "WŁĄCZONY" if pz.KOLA else "WYŁĄCZONY"}.get(co, "")
                txt(scr, co, W / 2 - 350, y, 17, col, "l")
                if stan:
                    txt(scr, stan, W / 2 + 200, y, 16, col, "r")
        txt(scr, "Strzałki: wybór   lewo/prawo: zmiana (Shift x4)   Enter: domyślne / wykonaj   Esc: wróć",
            W / 2, H / 2 + 196, 13, SZARY)
        txt(scr, "Zmiany quada działają od następnego przejazdu", W / 2, H / 2 + 220, 13, SZARY)

    def draw_nakladka(self, scr):
        """Wersja deweloperska: na żywo fizyka quada."""
        g = self.game
        Y, K = g.Y, g.kola
        linie = [
            "v %d px/s  (%d km/h)" % (Y["v"], Y["v"] / 10),
            "x %d   y %d" % (Y["x"] - g.dx, Y["y"]),
            "stok %.0f°   w powietrzu %s %.1fs" % (math.degrees(math.atan(g.slope(Y["x"]))), "tak" if Y["air"] else "nie",
                                                  Y.get("airT", 0) if Y["air"] else 0),
            "przechył %.0f°   obrót %.1f rad/s" % (math.degrees(K["p"]), K["w"]),
            "napęd %d   buksuje %s" % (getattr(g, "naped", 0), "TAK" if getattr(g, "buksuje", False) else "nie"),
            "gaz %s  hamulec %s  salto %s" % tuple("■" if b else "·" for b in (g.gas, g.brk, getattr(g, "dol", False))),
            "życia %d   gleby %d   salta %d" % (g.lives, g.gleby, g.salta),
            "koła %s   quad: %d zmian" % ("wł." if pz.KOLA else "wył.", len(self.zapis.get("dev_quad", {}))),
        ]
        r = pygame.Rect(12, 212, 250, 14 + 17 * len(linie))
        ekran.zaslon(r)
        s = pygame.Surface(r.size, pygame.SRCALPHA)
        s.fill((8, 22, 43, 160))
        scr.blit(s, r)
        for i, l in enumerate(linie):
            txt(scr, l, 20, 222 + i * 17, 12, (200, 230, 255), "l")


def main():
    pygame.mixer.pre_init(22050, -16, 1, 512)
    pygame.init()
    zapis = wczytaj_zapis()
    scr = ekran.otworz("Yeti na Quadzie – demo alpha %s" % WERSJA,
                       zapis.get("ustawienia", {}).get("pelny", False))
    ikona = os.path.join(KATALOG, "yeti_ikona.png")
    if os.path.exists(ikona):
        pygame.display.set_icon(pygame.image.load(ikona))
    clock = pygame.time.Clock()
    demo = None
    try:
        demo = uruchom_demo(zapis)
        demo.zegar = clock
        if not demo.poziomy:
            print("Brak poziomów w folderze poziomy/ (albo w poziomy/kampania.txt).")
            return
        focus_lost = getattr(pygame, "WINDOWFOCUSLOST", None)
        focus_gained = getattr(pygame, "WINDOWFOCUSGAINED", None)
        zegar = yq.Zegar()
        while True:
            ms = clock.tick(yq.FPS)
            kroki = zegar.kroki(ms)
            if demo.st == "gra" and demo.game is not None and demo.game.st == "play":
                demo.dziennik.klatka(ms)                            # FPS do dziennika testu
            for e in pygame.event.get():
                if focus_gained is not None and e.type == focus_gained:
                    pasek_tytulu.dopasuj()
                if e.type == pygame.QUIT:
                    demo.przerwij()
                    dokoncz_zapis()
                    pygame.quit()
                    sys.exit()
                elif focus_lost is not None and e.type == focus_lost and demo.st == "gra" and demo.game.st == "play":
                    demo.game.st, demo.pauza_sel = "pause", 0
                elif e.type == pygame.VIDEORESIZE:
                    ekran.zmiana_rozmiaru(e.w, e.h)
                elif e.type == pygame.KEYDOWN:
                    if demo.key(e) == "quit":
                        demo.przerwij()
                        dokoncz_zapis()
                        pygame.quit()
                        sys.exit()
                else:                                                 # pad: przyciski udają klawisze
                    for el in demo.pady.zdarzenie(e, demo):
                        if demo.zdarzenie_pada(el) == "quit":
                            demo.przerwij()
                            dokoncz_zapis()
                            pygame.quit()
                            sys.exit()
            t0 = time.perf_counter()
            for _ in range(kroki):                                  # stały krok fizyki, niezależnie od FPS
                demo.tick(yq.KROK)
            demo.draw(scr)
            ekran.pokaz()
            demo.ms_klatki = demo.ms_klatki * .9 + (time.perf_counter() - t0) * 100 if hasattr(demo, "ms_klatki") \
                else (time.perf_counter() - t0) * 1000
    except Exception:
        blad(scr, clock, demo)


def raport_bledu(tekst, demo=None, naglowek=""):
    """Dopisuje błąd do yeti_blad.txt. Zwraca ścieżkę pliku albo None, gdy zapis się nie udał."""
    try:
        ekr = demo.st if demo is not None else "start gry"
        poz = os.path.basename(demo.plik(demo.idx)) if demo is not None and demo.game else "-"
        with open(BLAD, "a", encoding="utf-8") as f:
            f.write("==== %s  wersja %s  ekran %s  poziom %s %s\n%s\n" % (
                time.strftime("%Y-%m-%d %H:%M:%S"), WERSJA, ekr, poz, naglowek, tekst))
        return BLAD
    except Exception:
        return None


SEKCJE_DO_POMINIECIA = ["wyzwanie_dnia", "zlecenia", "duchy", "ustawienia", "bez_konca", "staty"]


def uruchom_demo(zapis):
    """1.0.16: start gry odporny na zły wpis w zapisie. Gdy Demo się nie tworzy, gra zapisuje błąd,
    robi kopię zapisu i próbuje bez kolejnych mniej ważnych sekcji (monety, garaż, rozwój i wyniki tras zostają)."""
    try:
        return Demo(zapis)
    except Exception:
        raport_bledu(traceback.format_exc(), None, "(próba naprawy zapisu)")
    try:
        sc = magazyn().sciezka
        if os.path.exists(sc):
            import shutil
            shutil.copy2(sc, os.path.splitext(sc)[0] + "_przed_naprawa_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
    except Exception:
        pass
    z = dict(zapis)
    for sekcja in SEKCJE_DO_POMINIECIA:
        z.pop(sekcja, None)
        try:
            demo = Demo(z)
        except Exception:
            continue
        demo.info_zapis = "Zapis miał błąd, gra go naprawiła. Kopia sprzed naprawy jest obok zapisu."
        zapisz_zapis(demo.zapis, True)
        return demo
    raise RuntimeError("Nie udało się uruchomić gry z tym zapisem")


def blad(scr, clock, demo):
    """Gra się wysypała: zapis do yeti_blad.txt i komunikat zamiast znikającego okna."""
    tekst = traceback.format_exc()
    try:
        dokoncz_zapis()                                               # postęp z jazdy nie przepada
    except Exception:
        pass
    plik = raport_bledu(tekst, demo)
    ostatnia = [l for l in tekst.strip().splitlines() if l.strip()][-1][:90] if tekst.strip() else ""
    while True:
        for e in pygame.event.get():
            if e.type in (pygame.QUIT, pygame.KEYDOWN):
                pygame.quit()
                sys.exit()
        scr.fill((22, 60, 102))
        txt(scr, "UPS! GRA NAPOTKAŁA BŁĄD", W / 2, H / 2 - 80, 40, YEL)
        if plik:                                                      # 1.0.16: tylko gdy plik naprawdę powstał
            txt(scr, "Opis błędu zapisano w pliku:", W / 2, H / 2 - 24, 20, BIALY)
            txt(scr, plik[-80:], W / 2, H / 2 + 4, 14, SZARY)
            txt(scr, "Wyślij nam ten plik razem z yeti_dziennik.csv. Dzięki!", W / 2, H / 2 + 40, 20, BIALY)
        else:
            txt(scr, "Nie udało się zapisać raportu błędu (brak dostępu do folderu gry).", W / 2, H / 2 - 24, 18, BIALY)
            txt(scr, ostatnia, W / 2, H / 2 + 6, 14, SZARY)
            txt(scr, "Zrób zrzut ekranu i wyślij go nam. Dzięki!", W / 2, H / 2 + 40, 20, BIALY)
        txt(scr, "Dowolny klawisz: wyjście", W / 2, H / 2 + 100, 18, SZARY)
        ekran.pokaz()
        clock.tick(30)


if __name__ == "__main__":
    main()
