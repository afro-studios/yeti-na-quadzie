"""
YETI NA QUADZIE – dary w trybie BEZ KOŃCA (roguelite)

Co kawałek trasy jazda staje i gracz wybiera 1 z 3 losowych darów. Dar działa tylko do końca
tej jazdy: zmienia profil quada (g.quad), dokłada życie, kask, spadochron albo odpycha lawinę.

1.0.16 (przebudowa po uwagach autora):
- Bez limitów wzięć. Dary, które mnożą statystyki, mają malejący przyrost: każdy kolejny daje mniej
  i całość dąży do sufitu (np. turbo najwyżej +60% mocy), więc nic nie rośnie wykładniczo.
  Statystyki liczone są zawsze od profilu sprzed pierwszego daru, a nie mnożone po kolei.
- Im częściej dar już wzięty, tym rzadziej się losuje (waga × SPADEK_WAGI^ile).
- Łańcuchy, pług, niski środek ciężkości i dłuższa seria = jeden dar ZESTAW TERENOWY.
- Nowe: APTECZKA BACY (ćwiartka serca na punkcie kontrolnym) i ZDERZAK (po uderzeniu zostaje część rozpędu).
- Rzadkie dary (złota karta, najwyżej jedna na wybór): podwójny skok, drugi oddech i super umiejętności.
"""
import random

PIERWSZY = 500              # pierwszy wybór po tylu metrach
CO_ILE = 750                # odstęp do drugiego wyboru...
ROSNIE = 250                # ...i każdy następny dłuższy o tyle (500, 1250, 2250, 3500, 5000 m...)
BLOKADA = .6                # przez tyle sekund po pokazaniu kart nie da się wybrać (żeby skok nie kliknął)
SPADEK_WAGI = .8            # każdy już wzięty egzemplarz zmniejsza szansę na ten dar o 20%
SZANSA_RZADKI = .22         # szansa, że jedna z trzech kart będzie rzadka

# id: nazwa, opis (z %s na przyrost), waga losowania
DARY = {
    "turbo":      ("TURBO OD BACY", "%s mocy silnika i %s prędkości", 1.0),
    "zycie":      ("DODATKOWE ŻYCIE", "+1 życie (i +1 miejsce na serce)", .6),
    "kask":       ("ZAPASOWY KASK", "jedna wywrotka bez straty życia", 1.0),
    "spadochron": ("SPADOCHRON", "jeden upadek w przepaść bez straty życia", .8),
    "magnes":     ("MAGNES", "przyciąga oscypki z daleka (zasięg %s)", 1.0),
    "sprezyny":   ("SKOCZNE SPRĘŻYNY", "%s wysokości skoku", 1.0),
    "teren":      ("ZESTAW TERENOWY", "łańcuchy, pług i niski środek ciężkości: chwyt, zaspy, wywrotki, dłuższa seria", 1.0),
    "apteczka":   ("APTECZKA BACY", "na każdym punkcie kontrolnym odnawia %s serca", .9),
    "zderzak":    ("ZDERZAK", "po uderzeniu zostaje %s rozpędu zamiast odbicia w tył", .9),
    "monety":     ("ZŁOTA SKRZYNKA", "więcej monet za oscypki (teraz %s)", .7),
    "lawina":     ("ODSTRASZACZ LAWIN", "lawina cofa się o 250 m", 1.0),
}

# rzadkie: id: nazwa, opis, waga (wśród rzadkich)
RZADKIE = {
    "podwojny":   ("PODWÓJNY SKOK", "w powietrzu jeszcze jeden skok (każdy kolejny dar: +1 skok)", 1.0),
    "oddech":     ("DRUGI ODDECH", "po stracie ostatniego życia wracasz z jednym sercem", .8),
    "nitro":      ("NITRO", "super umiejętność: 2 ładunki nitro (klawisz super)", .7),
    "tarcza":     ("SKÓRA MAMUTA", "super umiejętność: 2 tarcze (klawisz super)", .7),
    "lewitacja":  ("LEWITACJA", "super umiejętność: 2 lewitacje w locie (klawisz super)", .7),
    "wyrzutnia":  ("WYRZUTNIA OSCYPKÓW", "super umiejętność: 6 strzałów oscypkami (klawisz super)", .7),
    "oswiecenie": ("OŚWIECENIE", "super umiejętność: 2 spowolnienia czasu (klawisz super)", .7),
}
SUPERY = {"nitro": 2, "tarcza": 2, "lewitacja": 2, "wyrzutnia": 6, "oswiecenie": 2}   # ile użyć daje dar


def _f(n, r):
    """Malejący przyrost: 0 dla n=0, dąży do 1. Każdy kolejny egzemplarz daje r razy mniej niż poprzedni."""
    return 1 - r ** max(0, n)


def turbo(n):
    return 1 + .6 * _f(n, .75), 1 + .32 * _f(n, .75)          # moc, prędkość max (sufit +60% / +32%)


def sprezyny(n):
    return 1 + .4 * _f(n, .75)                                 # sufit +40%


def magnes(n):
    return int(round(220 * _f(n, .7) / .3))                    # 220, 374, 482 ... sufit 733 px


def apteczka(n):
    return .5 * _f(n, .5)                                      # 1/4, 3/8, 7/16 ... sufit pół serca


def zderzak(n):
    return .8 * _f(n, .5)                                      # 40%, 60%, 70% ... sufit 80% rozpędu


def monety(n):
    return 1 + 3 * _f(n, .6)                                   # ×2.2, ×2.9, ×3.4 ... sufit ×4


def teren(n):
    return _f(n, .5)                                           # 0.5, 0.75, 0.875 ... sufit 1


def rzadki(d):
    return d in RZADKIE


def nazwa(d):
    return (RZADKIE.get(d) or DARY[d])[0]


def _proc(x):
    return "+%d%%" % round(x * 100)


def opis(d, ile=0):
    """Opis karty: przy darach z malejącym przyrostem pokazuje, ile da TEN egzemplarz."""
    if d in RZADKIE:
        return RZADKIE[d][1]
    o = DARY[d][1]
    if d == "turbo":
        a, b = turbo(ile + 1), turbo(ile)
        return o % (_proc(a[0] / b[0] - 1), _proc(a[1] / b[1] - 1))
    if d == "sprezyny":
        return o % _proc(sprezyny(ile + 1) / sprezyny(ile) - 1)
    if d == "magnes":
        return o % ("%d → %d" % (magnes(ile), magnes(ile + 1)) if ile else "%d" % magnes(1))
    if d == "apteczka":
        return o % ("1/4" if ile == 0 else "%d%%" % round(apteczka(ile + 1) * 100))
    if d == "zderzak":
        return o % ("%d%%" % round(zderzak(ile + 1) * 100))
    if d == "monety":
        return o % ("×%s → ×%s" % (("%.1f" % monety(ile)).replace(".0", ""), "%.1f" % monety(ile + 1)))
    return o


def dostepny(d, g):
    """Super umiejętność z daru tylko, gdy gracz nie ma innej (siła gór działa inaczej i nie ma ładunków)."""
    if d in SUPERY and g is not None:
        s = getattr(g, "super", None)
        return s is None or s == d
    return True


def _waga(d, wziete):
    w = (RZADKIE.get(d) or DARY[d])[2]
    return w * SPADEK_WAGI ** wziete.get(d, 0)


def losuj(wziete, r=random, g=None):
    """3 różne dary. Najwyżej jedna karta rzadka (z szansą SZANSA_RZADKI)."""
    pula = [d for d in DARY if dostepny(d, g)]
    wynik = []
    rz = [d for d in RZADKIE if dostepny(d, g)]
    if rz and r.random() < SZANSA_RZADKI:
        wynik.append(r.choices(rz, [_waga(d, wziete) for d in rz])[0])
    while pula and len(wynik) < 3:
        d = r.choices(pula, [_waga(p, wziete) for p in pula])[0]
        wynik.append(d)
        pula.remove(d)
    r.shuffle(wynik)
    return wynik


# klucze profilu quada, które dary przeliczają od bazy
_KLUCZE = ("moc", "moc_lod", "predkosc_max", "skok", "przyczepnosc", "przyczepnosc_lod", "hamulec_lod",
           "zaspa_mnoznik", "stabilnosc", "wywrotka_tyl", "wywrotka_przod", "magnes", "monety_oscypki")


def _moc_lod(g):
    b = g.dary_baza.get("moc_lod") or 0.0
    return b * turbo(g.__dict__.get("dary_turbo", 0))[0] * (1 + .25 * teren(g.__dict__.get("dary_teren", 0)))


def zastosuj(g, d, n=1):
    """Daje dar grze g (PoziomGra). n = ile egzemplarzy tego daru gracz ma PO wzięciu."""
    q = g.quad
    baza = g.__dict__.get("dary_baza")
    if baza is None:                                           # profil sprzed pierwszego daru
        baza = g.dary_baza = {k: q.get(k) for k in _KLUCZE}
        g.dary_baza_seria = g.seria_okno

    def b(k, dom=0.0):
        v = baza.get(k)
        return dom if v is None else v

    if d == "turbo":
        g.dary_turbo = n
        km, kv = turbo(n)
        q["moc"], q["predkosc_max"] = b("moc") * km, b("predkosc_max") * kv
        q["moc_lod"] = _moc_lod(g)
    elif d == "zycie":
        g.lives += 1
        g.max_zycia = getattr(g, "max_zycia", g.zycia_start) + 1
    elif d == "kask":
        g.kask += 1
    elif d == "spadochron":
        g.spadochron += 1
    elif d == "magnes":
        q["magnes"] = b("magnes") + magnes(n)
    elif d == "sprezyny":
        q["skok"] = b("skok") * sprezyny(n)
    elif d == "teren":
        g.dary_teren = n
        f = teren(n)
        q["przyczepnosc"] = b("przyczepnosc") * (1 + .3 * f)
        q["przyczepnosc_lod"] = b("przyczepnosc_lod") * (1 + .6 * f)
        q["moc_lod"] = _moc_lod(g)
        q["hamulec_lod"] = b("hamulec_lod") * (1 + .6 * f)
        q["zaspa_mnoznik"] = b("zaspa_mnoznik", 1.0) * (1 - .8 * f)
        q["stabilnosc"] = b("stabilnosc") * (1 + .5 * f)
        q["wywrotka_tyl"] = min(1.5, b("wywrotka_tyl") * (1 + .12 * f))
        q["wywrotka_przod"] = min(1.2, b("wywrotka_przod") * (1 + .12 * f))
        g.seria_okno = g.dary_baza_seria + 2.0 * f
    elif d == "apteczka":
        q["apteczka"] = apteczka(n)
    elif d == "zderzak":
        q["zderzak"] = zderzak(n)
    elif d == "monety":
        q["monety_oscypki"] = b("monety_oscypki", 1.0) * monety(n)
    elif d == "lawina" and g.lawina:
        g.lawina["x"] -= 2500
    elif d == "podwojny":
        q["podwojny_skok"] = n
        g.skoki_w_locie = n
    elif d == "oddech":
        g.drugi_oddech += 1
    elif d in SUPERY:
        g.super = d
        g.super_razy += SUPERY[d]
