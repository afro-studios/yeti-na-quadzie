"""
YETI NA QUADZIE – tryb BEZ KOŃCA

Losowa trasa składana z gotowych kawałków (pagórki, zjazdy po lodzie, skocznie nad przepaścią,
ceprzy, kozice, barany...). Im dalej, tym trudniejsze kawałki i szersze przepaści.
Z tyłu goni lawina, która cały czas przyspiesza (logika w poziom.py, klucz "lawina" w danych poziomu).
Liczy się dystans i punkty; rekordy w yeti_zapis.json pod kluczem "bez_konca".
"""
import math
import random

DLUGOSC = 260000            # tyle px trasy (lawina i tak dogoni wcześniej)
PLIK = "bez_konca"          # nazwa „poziomu” w zapisie i dzienniku
EXP_DZIELNIK = 2            # exp za jazdę: punkty / 2 (połowa tego, co na zwykłym poziomie)
LAWINA = {"start": -3000, "v0": 700, "przysp": 14.0, "vmax": 3000}   # 1.0.16: przyspiesza 2× szybciej, max 2× (start dalej, żeby nie zabijała od razu)


class Trasa:
    def __init__(self, seed):
        self.r = random.Random(seed)
        self.T, self.ob, self.naw, self.sk, self.prz = [], [], [], [], []
        self.X, self.y = 0.0, 400.0

    # ---- pomocnicze
    def pt(self, x, y):
        self.T.append([round(x), round(y)])

    def o(self, typ, x, **k):
        self.ob.append(dict(typ=typ, x=round(x), o=round(k.pop("o", 0)), **k))

    def plasko(self, dl):
        self.X += dl
        self.pt(self.X, self.y)

    def zjazd(self, dl, spadek, n=10):
        for k in range(1, n + 1):
            self.pt(self.X + k * dl / n, self.y + spadek * (.5 - .5 * math.cos(math.pi * k / n)))
        self.X += dl
        self.y += spadek

    def drzewa(self, a, b, n):
        for _ in range(n):
            self.o("drzewo", self.r.uniform(a, b))

    # ---- kawałki trasy (każdy zaczyna się punktem kontrolnym)
    def pagorki(self, d):
        r, X, y = self.r, self.X, self.y
        amp, lam = r.uniform(50, 90), r.uniform(900, 1300)
        dl = lam * r.randint(2, 4)
        for k in range(1, int(dl / 100) + 1):
            self.pt(X + k * 100, y - amp * math.sin(k * 100 / lam * 2 * math.pi))
        for j in range(int(dl / lam)):
            self.o("oscypek", X + lam * (j + .25), o=amp + 60)
            dol = X + lam * (j + .75)
            for q in range(r.randint(1, 3)):
                self.o("owca", dol - 60 + q * 55)
        self.X = X + int(dl / 100) * 100
        self.plasko(300)
        self.drzewa(X, self.X, 2)

    def zjazd_lod(self, d):
        r = self.r
        dl, sp = r.uniform(2200, 3000), r.uniform(450, 800)
        X = self.X
        self.zjazd(dl, sp, 12)
        self.naw.append({"typ": "lod", "x0": round(X + dl * .2), "x1": round(X + dl * .8)})
        for j in range(4):
            self.o("oscypek", X + dl * (.2 + j * .18), o=70)
        self.plasko(600)

    def podjazd(self, d):
        r = self.r
        dl, w = r.uniform(1600, 2400), r.uniform(250, 450 + 150 * d)
        X = self.X
        self.zjazd(dl, -w, 8)
        for j in range(3):
            self.o("oscypek", X + dl * (.25 + j * .25), o=70)
        self.plasko(400)
        self.drzewa(X, self.X, 1)

    def skocznia_przepasc(self, d):
        r = self.r
        gap = min(650, r.uniform(380, 480) + 220 * d)
        h = 80 if gap < 520 else 100
        X, y = self.X, self.y
        self.zjazd(1600, 450, 8)
        y = self.y
        self.pt(self.X + 300, y + 20)
        self.pt(self.X + 600, y + 30)
        self.sk.append({"x": round(self.X + 400), "w": 200, "h": h})
        g = self.X + 660
        self.prz.append({"x": round(g), "w": round(gap)})
        for j in range(5):
            self.o("oscypek", g + 40 + j * (gap - 80) / 4, o=0, luk=1)
        yl = y + 30 + 260
        self.pt(g + gap + 20, yl)
        self.pt(g + gap + 700, yl + 150)
        self.pt(g + gap + 1400, yl + 180)
        self.X, self.y = g + gap + 1400, yl + 180

    def ceprzy(self, d):
        r = self.r
        n = r.randint(3, 4 + int(5 * d))
        dl = 600 + n * r.uniform(380, 480)
        X = self.X
        self.plasko(dl)
        for k in range(n):
            self.o("cepr", X + 600 + k * (dl - 700) / max(1, n - 1))
        for k in range(n // 2):
            self.o("oscypek", X + 600 + 2 * k * (dl - 700) / max(1, n - 1), o=140)
        self.drzewa(X, self.X, 3)

    def kozice(self, d):
        r = self.r
        n = r.randint(2, 3 + int(2 * d))
        X = self.X
        dl = 600 + n * 900
        for k in range(1, int(dl / 200) + 1):
            self.pt(X + k * 200, self.y - 40 * math.sin(k * 200 / 1800 * 2 * math.pi))
        self.X = X + int(dl / 200) * 200
        for k in range(n):
            self.o("kozica", X + 700 + k * 900)
            if r.random() < .3 + .5 * d:
                self.o("kloda", X + 1150 + k * 900, w=60)
        self.plasko(300)
        self.drzewa(X, self.X, 2)

    def barany(self, d):
        r = self.r
        X = self.X
        self.zjazd(1400, r.uniform(250, 400), 8)
        for k in range(r.randint(1, 3)):
            self.o("baran", self.X + 300 + k * 320)
        self.o("owca", self.X + 150)
        self.plasko(1400)

    def hopka(self, d):
        r = self.r
        self.zjazd(1600, r.uniform(600, 900), 9)
        y = self.y
        self.pt(self.X + 400, y + 30)
        self.pt(self.X + 700, y + 40)
        self.sk.append({"x": round(self.X + 500), "w": 200, "h": 100})
        for j in range(5):
            self.o("oscypek", self.X + 800 + j * 200, o=0, luk=1)
        X = self.X
        self.pt(X + 900, y + 80)
        self.pt(X + 1600, y + 300)
        self.pt(X + 2400, y + 420)
        self.pt(X + 3200, y + 450)
        self.X, self.y = X + 3200, y + 450

    def zaspy(self, d):
        r = self.r
        X = self.X
        self.plasko(r.uniform(2200, 3000))
        dl = self.X - X
        for j in range(r.randint(1, 2)):
            a = X + 500 + j * dl / 2
            self.naw.append({"typ": "zaspa", "x0": round(a), "x1": round(a + r.uniform(250, 400))})
        for q in range(3):
            self.o("owca", X + dl * .7 + q * 55)
        self.drzewa(X, self.X, 2)

    KAWALKI = [  # (funkcja, waga na starcie, waga daleko)
        ("pagorki", 4, 2), ("zjazd_lod", 2, 2), ("podjazd", 1, 3), ("skocznia_przepasc", 1, 3),
        ("ceprzy", 2, 3), ("kozice", 1, 3), ("barany", 2, 2), ("hopka", 1, 2), ("zaspy", 1, 2),
    ]

    def buduj(self):
        r = self.r
        self.pt(-2500, self.y)
        self.pt(0, self.y)
        self.drzewa(-2000, 0, 3)
        self.plasko(1500)
        ost = None
        while self.X < DLUGOSC:
            d = min(1.0, self.X / 120000)                              # trudność 0..1
            wagi = [(n, a + (b - a) * d) for n, a, b in self.KAWALKI if n != ost]
            n = r.choices([w[0] for w in wagi], [w[1] for w in wagi])[0]
            self.o("checkpoint", self.X + 100)
            getattr(self, n)(d)
            ost = n
        self.plasko(3000)
        for q in self.ob:                                              # oscypki nad przepaścią/hopką: łuk nad ziemią
            if q.pop("luk", 0):
                q["o"] = 160
        return {"format": 1, "nazwa": "BEZ KOŃCA", "limit_czasu": 0, "start": -1200, "meta": round(self.X + 2000),
                "teren": sorted(self.T), "nawierzchnie": self.naw, "skocznie": self.sk, "przepasci": self.prz,
                "obiekty": self.ob, "platformy": [], "lawina": dict(LAWINA),
                "podpowiedzi": [{"x": -1100, "ikona": "!", "tekst": "LAWINA!|Uciekaj jak najdalej, lawina cały czas przyspiesza",
                                 "w": 1200}]}


def trasa(seed=None):
    return Trasa(seed if seed is not None else random.randrange(1 << 30)).buduj()
