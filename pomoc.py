"""
YETI NA QUADZIE – poradnik „JAK GRAĆ”

Kilka stron: po lewej ruchoma ilustracja z grafik gry, po prawej opis.
Strzałki lewo/prawo zmieniają stronę, Enter idzie dalej, Esc wraca.
"""
import math

import pygame

import grafiki as gr
import monety
import yeti_na_quadzie as yq
from yeti_na_quadzie import O, ell, poly, rrect, txt

NIEBO, NIEBO2 = (112, 176, 232), (172, 214, 244)
SNIEG, SNIEG_CIEN = (246, 250, 255), (206, 222, 238)
OPIS, AKCENT, SZARY = (255, 255, 255), (143, 224, 255), (159, 195, 227)


def _strony(d):
    """(tytuł, rysunek, linie). Linia zaczynająca się od '!' jest wyróżniona."""
    k = d.opis_klawiszy
    return [
        ("CEL GRY", "cel", [
            "Jedziesz quadem do schroniska.",
            "Na mecie trzeba się ZATRZYMAĆ:",
            "!zwolnij poniżej 25 km/h przy domku.",
            "Zdąż, zanim zamkną kuchnię:",
            "czas widzisz u góry ekranu.",
            "Masz 3 życia. Po wypadku",
            "wracasz kawałek wcześniej.",
        ]),
        ("STEROWANIE", "klawisze", [
            "!%s  gaz" % k("gaz"),
            "!%s  hamulec i wsteczny" % k("hamulec"),
            "!%s  skok w górę" % k("skok"),
            "!%s + %s  skok w dal" % (k("gaz"), k("skok")),
            "!%s  salto (w powietrzu)" % k("salto"),
            "%s  pauza" % k("pauza"),
            "%s  restart   %s  duch" % (k("restart"), k("duch")),
            "M dźwięk   F pełny ekran",
            "Pad: %s gaz  %s skok" % (d.uklad.pad("gaz"), d.uklad.pad("skok")),
        ]),
        ("JAZDA NA KOŁACH", "kola", [
            "Gaz w pędzie podnosi przód,",
            "hamulec podnosi tył.",
            "!Za wysoko = GLEBA.",
            "Puść gaz, a yeti pochyli się",
            "i opuści przód.",
            "Pod górę przód rośnie szybciej.",
            "Jazda na jednym kole daje punkty!",
        ]),
        ("SKOKI I SALTA", "salto", [
            "%s skacze w górę, z gazem w dal." % k("skok"),
            "Ze skoczni lecisz wyżej.",
            "W powietrzu trzymaj %s:" % k("salto"),
            "quad się obraca.",
            "!Ląduj na kołach, inaczej gleba!",
            "Puszczony klawisz sam dokręca",
            "salto albo wraca do poziomu.",
            "Salto 500, podwójne 1500!",
        ]),
        ("OWCE I BARANY", "owce", [
            "Owce bacy rozjeżdżasz zawsze.",
            "!Baran jest ciężki: potrzeba",
            "!co najmniej 60 km/h.",
            "Za wolno = odbijasz się",
            "i tracisz życie.",
            "Owce, salta i triki pod rząd",
            "= seria: x2, x3... aż do x5.",
        ]),
        ("PRZESZKODY", "przeszkody", [
            "Kłody, ceprów na sankach",
            "i kozice trzeba przeskoczyć.",
            "!Przepaść = życie mniej.",
            "Zaspy mocno hamują.",
            "Na lodzie łatwo o poślizg:",
            "hamuj wcześniej.",
            "Strome progi: podjedź i skacz.",
        ]),
        ("OSCYPKI I MEDALE", "skarby", [
            "Oscypek: punkty i 5 monet.",
            "!Złoty oscypek: 100 monet",
            "!(za pierwszym razem).",
            "Medale za czas przejazdu:",
            "brąz 50, srebro 100, złoto 150.",
            "Osiągnięcia: odbierz monety",
            "w zakładce OSIĄGNIĘCIA.",
        ]),
        ("JAMA YETI", "garaz", [
            "Za monety: wygląd, ulepszenia,",
            "5 modeli quada i wyposażenie.",
            "Model ma swoją fizykę i sloty.",
            "!Punkty z trasy to exp yetiego.",
            "!Nowy poziom = punkt rozwoju.",
            "Siłownia, Dieta, Edukacja,",
            "Medytacja: zdolności i super",
            "umiejętność (klawisz %s)." % k("super").split(" ")[0],
        ]),
        ("ZLECENIA I WYZWANIE DNIA", "garaz", [
            "W Jamie Yeti (zakładka ZLECENIA)",
            "wiszą 3 zlecenia od bacy.",
            "!Wykonaj, odbierz monety i exp,",
            "!a baca powiesi nowe.",
            "WYZWANIE DNIA: jedna trasa",
            "dla wszystkich, ten sam quad.",
            "Pobij swój rekord dnia!",
        ]),
    ]


class Pomoc:
    def __init__(self, demo):
        self.demo = demo
        self.strona = 0
        self.t = 0.0
        self.owca = None
        self.chatka = gr.wczytaj("schronisko")

    def ile(self):
        return len(_strony(self.demo))

    def tick(self, dt):
        self.t += dt

    def zmien(self, o):
        n = self.strona + o
        if 0 <= n < self.ile():
            self.strona, self.t = n, 0.0
            self.demo.dzwiek("hit")

    def key(self, k):
        """Zwraca "wyjdz", gdy poradnik się kończy."""
        if k in (pygame.K_LEFT, pygame.K_a):
            self.zmien(-1)
        elif k in (pygame.K_RIGHT, pygame.K_d):
            self.zmien(1)
        elif k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            if self.strona >= self.ile() - 1:
                return "wyjdz"
            self.zmien(1)
        elif k == pygame.K_ESCAPE:
            return "wyjdz"
        return None

    # ---------------------------------------------------------------- rysowanie
    def draw(self, scr):
        W, H = yq.W, yq.H
        tytul, rys, linie = _strony(self.demo)[self.strona]
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((8, 22, 43, 150))
        scr.blit(ov, (0, 0))
        r = pygame.Rect(36, 26, W - 72, H - 52)
        if "ekran" in __import__("sys").modules:
            __import__("sys").modules["ekran"].zaslon()
        pygame.draw.rect(scr, (22, 60, 102), r, border_radius=22)
        pygame.draw.rect(scr, (8, 22, 43), r, 5, border_radius=22)
        txt(scr, "JAK GRAĆ", r.x + 30, r.y + 32, 22, SZARY, "l")
        txt(scr, tytul, r.centerx, r.y + 34, 34, yq.YEL)
        txt(scr, "%d / %d" % (self.strona + 1, self.ile()), r.right - 30, r.y + 32, 20, SZARY, "r")
        box = pygame.Rect(r.x + 24, r.y + 70, 430, 320)
        self.draw_ilustracja(scr, box, rys)
        pygame.draw.rect(scr, (8, 22, 43), box, 5, border_radius=14)
        x, y = box.right + 26, box.y + 22
        for ln in linie:
            wyr = ln.startswith("!")
            txt(scr, ln[1:] if wyr else ln, x, y, 18, AKCENT if wyr else OPIS, "l")
            y += 38
        n = self.ile()                                                 # kropki stron
        for i in range(n):
            cx = r.centerx + (i - (n - 1) / 2) * 22
            pygame.draw.circle(scr, yq.YEL if i == self.strona else (8, 22, 43), (int(cx), r.bottom - 50), 6)
        ost = self.strona == n - 1
        dalej = "ENTER: GRAMY!" if ost else "ENTER: DALEJ"
        txt(scr, "<  >  strony      %s      Esc: wyjdź" % dalej, r.centerx, r.bottom - 22, 16,
            (yq.WHITE if int(self.t * 2) % 2 else yq.ORANGE) if ost else SZARY)
        if self.strona > 0:
            poly(scr, yq.YEL, [(r.x + 8, r.centery), (r.x + 22, r.centery - 14), (r.x + 22, r.centery + 14)])
        if not ost:
            poly(scr, yq.YEL, [(r.right - 8, r.centery), (r.right - 22, r.centery - 14), (r.right - 22, r.centery + 14)])

    def tlo(self, scr, box, ziemia):
        for i in range(box.h):                                         # niebo z gradientem
            f = i / box.h
            c = tuple(int(NIEBO[j] + (NIEBO2[j] - NIEBO[j]) * f) for j in range(3))
            pygame.draw.line(scr, c, (box.x, box.y + i), (box.right, box.y + i))
        poly(scr, (230, 240, 250), [(box.x, ziemia - 40), (box.x + 90, ziemia - 120), (box.x + 170, ziemia - 60),
                                    (box.x + 260, ziemia - 140), (box.x + 360, ziemia - 50), (box.right, ziemia - 90),
                                    (box.right, ziemia), (box.x, ziemia)], False)
        pygame.draw.rect(scr, SNIEG, (box.x, ziemia, box.w, box.bottom - ziemia))
        pygame.draw.line(scr, SNIEG_CIEN, (box.x, ziemia), (box.right, ziemia), 3)

    def yeti(self, scr, x, y, ang=0.0, k=.8, wh=None, v=400):
        img, org = yq.yeti_surface(self.t * 20 if wh is None else wh, self.t, v)
        img = pygame.transform.smoothscale(img, (int(img.get_width() * k), int(img.get_height() * k)))
        yq.blit_rot(scr, img, ang, (org[0] * k, org[1] * k), (x, y))

    def draw_ilustracja(self, scr, box, rys):
        scr.set_clip(box)
        t = self.t
        zm = box.bottom - 70
        self.tlo(scr, box, zm)
        getattr(self, "rys_" + rys)(scr, box, zm, t)
        scr.set_clip(None)

    # ---- poszczególne rysunki
    def rys_cel(self, scr, box, zm, t):
        cx = box.right - 110
        if self.chatka is not None:
            scr.blit(self.chatka, (cx - self.chatka.get_width() / 2, zm - self.chatka.get_height() + 6))
        else:
            poly(scr, (150, 96, 56), [(cx - 70, zm), (cx - 70, zm - 64), (cx + 70, zm - 64), (cx + 70, zm)])
            poly(scr, (70, 50, 44), [(cx - 86, zm - 62), (cx, zm - 120), (cx + 86, zm - 62)])
            rrect(scr, (255, 214, 110), cx + 20, zm - 50, 28, 22, 4)
        pygame.draw.rect(scr, O, (cx + 80, zm - 150, 5, 150))
        poly(scr, yq.RED, [(cx + 85, zm - 150), (cx + 130, zm - 139), (cx + 85, zm - 128)])
        f = (t % 4.0) / 3.0                                            # dojazd i hamowanie
        f = min(1.0, f)
        x = box.x + 40 + (cx - 120 - box.x - 40) * (1 - (1 - f) ** 2)
        v = (1 - f) * 90
        self.yeti(scr, x, zm, 0.06 * (1 - f) if f < 1 else 0, wh=x / 18, v=v * 10)
        if f >= 1:
            txt(scr, "STOP!", x, zm - 150, 26, yq.YEL)
        txt(scr, "%d km/h" % round(v), box.x + 70, box.y + 26, 20, yq.YEL if v < 25 else OPIS)

    def rys_klawisze(self, scr, box, zm, t):
        d = self.demo

        def kl(x, y, w, napis, akt):
            c = (240, 150, 40) if akt else (70, 96, 132)
            rrect(scr, (30, 40, 56), x - w / 2, y - 24 + 5, w, 46, 8)
            rrect(scr, c, x - w / 2, y - 24 - (0 if akt else 4), w, 46, 8)
            txt(scr, napis, x, y - (0 if akt else 4), 20, OPIS)

        faza = int(t * 1.5) % 4
        cx, cy = box.centerx, box.y + 120
        kl(cx, cy - 52, 56, "W", faza == 2)
        kl(cx - 62, cy, 56, "A", faza == 1)
        kl(cx, cy, 56, "S", faza == 3)
        kl(cx + 62, cy, 56, "D", faza == 0)
        kl(cx, cy + 70, 220, "SPACJA", faza == 2)
        opis = ["GAZ", "HAMULEC", "SKOK", "SALTO"][faza]
        txt(scr, opis, cx, box.y + 32, 26, yq.YEL)
        txt(scr, "albo strzałki", cx, cy + 116, 16, OPIS)
        self.yeti(scr, box.x + 90, zm + 40, [-.25, .2, 0, .6][faza] if faza != 2 else 0, k=.5, v=400)

    def rys_kola(self, scr, box, zm, t):
        cyk = t % 4.0
        if cyk < 2:                                                    # wheelie: gaz
            a = -math.sin(min(1, cyk / 1.2) * math.pi / 2) * .55
            if cyk > 1.6:
                a *= max(0, (2 - cyk) / .4)
            napis, kol = "GAZ: PRZÓD W GÓRĘ", yq.YEL
        else:                                                          # stoppie: hamulec
            c2 = cyk - 2
            a = math.sin(min(1, c2 / 1.0) * math.pi / 2) * .35
            if c2 > 1.5:
                a *= max(0, (2 - c2) / .5)
            napis, kol = "HAMULEC: TYŁ W GÓRĘ", AKCENT
        x = box.centerx - 10
        piv = (x - 24, zm) if a < 0 else (x + 26, zm)                  # obrót wokół koła na ziemi
        dx, dy = x - piv[0], 0
        c, s = math.cos(a), math.sin(a)
        pos = (piv[0] + dx * c - dy * s, piv[1] + dx * s + dy * c)
        self.yeti(scr, pos[0], pos[1], a, k=1.0)
        txt(scr, napis, box.centerx, box.y + 30, 22, kol)
        txt(scr, "%d°" % round(abs(math.degrees(a))), box.centerx, box.y + 62, 20, OPIS)

    def rys_salto(self, scr, box, zm, t):
        poly(scr, (196, 160, 110), [(box.x, zm), (box.x + 110, zm), (box.x + 110, zm - 50)], False)   # skocznia
        cyk = t % 2.6
        f = min(1.0, cyk / 1.8)
        x0, x1 = box.x + 110, box.right - 80
        x = x0 + (x1 - x0) * f
        y = zm - 50 + (50) * f - 4 * 140 * f * (1 - f)
        if f < 1:
            ang = -.4 + (2 * math.pi + .4) * min(1, f / .8)
            self.yeti(scr, x, y, ang, k=.75)
            if .1 < f < .8:
                txt(scr, "%s" % self.demo.opis_klawiszy("salto"), box.x + 90, box.y + 30, 20, yq.YEL)
        else:
            self.yeti(scr, x1, zm, 0, k=.75)
            txt(scr, "SALTO +750", x1 - 40, zm - 150, 26, yq.YEL)
        pygame.draw.lines(scr, (255, 255, 255), False,
                          [(x0 + (x1 - x0) * i / 20, zm - 50 + 50 * i / 20 - 4 * 140 * (i / 20) * (1 - i / 20))
                           for i in range(21)], 1)

    def rys_owce(self, scr, box, zm, t):
        if self.owca is None:
            import poziom
            self.owca = {False: poziom.owca_surface(False), True: poziom.owca_surface(True)}
        cyk = t % 5.0
        baran = cyk >= 2.5
        c = cyk - (2.5 if baran else 0)
        cel = box.x + 260
        x = box.x + 30 + c * 190
        img, org = self.owca[baran]
        v = 70 if baran else 40
        if x + 50 < cel:
            scr.blit(img, (cel - org[0], zm - org[1]))
        else:                                                          # owca leci w powietrze
            f = (x + 50 - cel) / 190
            ox, oy = cel + f * 260, zm - f * 420 + f * f * 700
            r = pygame.transform.rotate(img, -f * 600)
            scr.blit(r, r.get_rect(center=(ox, oy - org[1] / 2)))
            if f < .6:
                txt(scr, "+300" if baran else "+100", cel + 30, zm - 150, 24, yq.YEL if baran else OPIS)
        self.yeti(scr, x, zm, 0, k=.8, v=v * 10)
        txt(scr, "BARAN: MIN. 60 km/h" if baran else "OWCA: ZAWSZE", box.centerx, box.y + 30, 22,
            yq.YEL if baran else OPIS)
        txt(scr, "%d km/h" % v, box.centerx, box.y + 60, 18, AKCENT)

    def rys_przeszkody(self, scr, box, zm, t):
        kx = box.x + 230
        rrect(scr, (128, 82, 46), kx - 40, zm - 24, 80, 22, 10)        # kłoda
        ell(scr, (214, 170, 116), kx + 32, zm - 13, 8, 10)
        pygame.draw.rect(scr, (200, 230, 250), (box.right - 120, zm, 120, 8))   # lód
        cyk = t % 2.4
        x = box.x + 40 + cyk * 160
        y = zm
        if kx - 150 < x < kx + 110:                                    # skok nad kłodą
            f = (x - (kx - 150)) / 260
            y = zm - 4 * 110 * f * (1 - f)
        self.yeti(scr, x, y, 0, k=.7)
        txt(scr, "SKACZ!", kx, box.y + 30, 24, yq.YEL)
        txt(scr, "LÓD", box.right - 60, zm + 30, 16, AKCENT)

    def rys_skarby(self, scr, box, zm, t):
        import poziom
        if not hasattr(self, "_osc"):
            self._osc = (poziom.oscypek_surface(), poziom.oscypek_surface(True))
        for i, (img, napis) in enumerate(((self._osc[0], "+5"), (self._osc[1], "+100"))):
            x, y = box.x + 100 + i * 130, box.y + 90 + math.sin(t * 4 + i) * 6
            big = pygame.transform.smoothscale(img, (img.get_width() * 2, img.get_height() * 2))
            scr.blit(big, (x - big.get_width() / 2, y - big.get_height() / 2))
            monety.rysuj(scr, x - 16, y + 50, 10)
            txt(scr, napis, x + 12, y + 50, 20, yq.YEL)
        for i, (c, n) in enumerate((((205, 127, 50), "50"), ((200, 205, 215), "100"), ((255, 205, 60), "150"))):
            x, y = box.x + 90 + i * 120, zm + 4
            pygame.draw.polygon(scr, (200, 60, 60), [(x - 12, y - 60), (x + 12, y - 60), (x + 4, y - 34), (x - 4, y - 34)])
            pygame.draw.circle(scr, O, (x, y - 18), 20)
            pygame.draw.circle(scr, c, (x, y - 18), 17)
            monety.rysuj(scr, x - 14, y + 22, 8)
            txt(scr, n, x + 10, y + 22, 18, yq.YEL)

    def rys_garaz(self, scr, box, zm, t):
        scr.fill((88, 60, 42), box)
        for y in range(box.y, box.bottom, 26):
            pygame.draw.line(scr, (70, 47, 32), (box.x, y), (box.right, y), 3)
        pygame.draw.rect(scr, (118, 124, 134), (box.x, zm, box.w, box.bottom - zm))
        self.yeti(scr, box.centerx, zm + 10, 0, k=1.2, wh=0, v=0)
        for i in range(10):                                            # iskry z warsztatu
            a = t * 3 + i * .63
            x = box.centerx + math.cos(a) * (120 + (i % 3) * 20)
            y = zm - 90 + math.sin(a * 1.3) * 60
            pygame.draw.circle(scr, (255, 200, 80), (int(x), int(y)), 3)
        txt(scr, "JAMA YETI", box.centerx, box.y + 30, 24, yq.YEL)
