"""
YETI NA QUADZIE – rozwój yetiego (exp, poziomy, umiejętności)

Exp: wynik z poziomu / 10. Pierwsze ukończenie daje całość, kolejne tylko poprawę rekordu + EXP_ZA_UKONCZENIE.
Medytacja i Edukacja działają wstecz: bonus liczony od wszystkiego, co zarobiono od początku.
Wszystkie efekty trafiają do profilu quada (słownik q), który PoziomGra dostaje z garażu.

W zapisie: zapis["rozwoj"] = {"exp_baza": .., "kategorie": {"silownia": 0..6, ...},
                              "specjalne": [...], "super": None | "sila_gor" | ...,
                              "monety_baza": .., "edukacja_wyplacona": 0..6}
"""
import monety

EXP_DZIELNIK = 1                 # 1.0.16: punkty są 10× mniejsze, więc exp = punkty (jak dawniej punkty/10)
EXP_ZA_UKONCZENIE = 50
POZIOM_MAX = 30
EXP_START, EXP_PRZYROST = 400, 150          # exp(n -> n+1) = 400 + 150·(n-1)
MAX_STOPIEN = 6
KOSZT_STOPNIA, KOSZT_SPECJALNEJ, KOSZT_SUPER = 1, 2, 3
MEDYTACJA_EXP = .10                         # +10% expa za stopień (wstecz)
EDUKACJA_MONETY = .10                       # +10% monet za stopień (wstecz)

KATEGORIE = {
    "silownia": {"nazwa": "SIŁOWNIA", "opis": "więcej żyć, taranowanie baranów",
                 "stopnie": ["barany od 55 km/h", "+1 życie", "barany od 50 km/h", "+1 życie", "barany od 45 km/h", "+1 życie"]},
    "dieta": {"nazwa": "DIETA", "opis": "lżejszy yeti: zaspy, lądowania, salta",
              "stopnie": ["zaspy -15%", "lądowanie -15% straty", "salto +10% szybciej", "zaspy -30%",
                          "lądowanie -30% straty", "lądowanie salta +10°"]},
    "edukacja": {"nazwa": "EDUKACJA", "opis": "więcej monet (wstecz), magnes na oscypki",
                 "stopnie": ["+10% monet, magnes +20"] * 6},
    "medytacja": {"nazwa": "MEDYTACJA", "opis": "więcej expa (wstecz), spokojny silnik, dłuższa seria",
                  "stopnie": ["+10% expa, silnik -8% grzania, seria +0,2 s"] * 6},
}
KOLEJNOSC_KATEGORII = ["silownia", "dieta", "edukacja", "medytacja"]

SPECJALNE = {      # klucz: (kategoria, potrzebny stopień, nazwa, opis)
    "kask_yeti": ("silownia", 3, "TWARDA CZASZKA", "pierwsze zderzenie na poziomie nie zabiera życia"),
    "drugi_oddech": ("silownia", 5, "DRUGI ODDECH", "raz na poziom po stracie ostatniego życia wracasz z jednym"),
    "spadochron": ("dieta", 3, "SPADOCHRON", "pierwszy upadek w przepaść nie zabiera życia"),
    "akrobata": ("dieta", 5, "AKROBATA", "salta dają o 50% więcej punktów"),
    "sciaga": ("edukacja", 3, "ŚCIĄGA", "po stracie życia ruszasz od razu z rozpędem 45 km/h"),
    "negocjator": ("edukacja", 5, "NEGOCJATOR", "warsztat i wygląd 20% taniej"),
    "zen": ("medytacja", 3, "ZEN", "przy salcie czas zwalnia"),
    "spokoj": ("medytacja", 5, "WEWNĘTRZNY SPOKÓJ", "gleba i zderzenie nie zerują serii trików"),
}
KOLEJNOSC_SPECJALNYCH = ["kask_yeti", "drugi_oddech", "spadochron", "akrobata", "sciaga", "negocjator", "zen", "spokoj"]

SUPER = {          # klucz: (kategorie, nazwa, opis)
    "sila_gor": (("silownia", "dieta"), "SIŁA GÓR", "pasek się ładuje; pełny taranuje przeciwnika bez straty życia"),
    "wyrzutnia": (("silownia", "edukacja"), "WYRZUTNIA OSCYPKÓW", "klawisz SUPER: 3 strzały na poziom w przeciwników"),
    "tarcza": (("silownia", "medytacja"), "SKÓRA MAMUTA", "klawisz SUPER: 2 razy na poziom 2,5 s nietykalności"),
    "nitro": (("dieta", "edukacja"), "NITRO", "klawisz SUPER: 2 razy na poziom 2 s dopalacza"),
    "lewitacja": (("dieta", "medytacja"), "LEWITACJA", "klawisz SUPER w powietrzu: raz na poziom zawis na 1,5 s"),
    "oswiecenie": (("edukacja", "medytacja"), "OŚWIECENIE", "klawisz SUPER: 2 razy na poziom spowolnienie czasu na 3 s"),
}
KOLEJNOSC_SUPER = ["sila_gor", "wyrzutnia", "tarcza", "nitro", "lewitacja", "oswiecenie"]


# ---------------------------------------------------------------- exp i poziomy
def exp_na_poziom(n):
    """Ile expa trzeba, żeby z poziomu n wejść na n+1."""
    return EXP_START + EXP_PRZYROST * (n - 1)


def poziom_z_expa(exp):
    """(poziom, exp w tym poziomie, exp potrzebny na następny)."""
    n = 1
    while n < POZIOM_MAX and exp >= exp_na_poziom(n):
        exp -= exp_na_poziom(n)
        n += 1
    return n, exp, (exp_na_poziom(n) if n < POZIOM_MAX else 0)


def stan(zapis):
    r = zapis.setdefault("rozwoj", {})
    if "exp_baza" not in r:                       # stary zapis: exp z dotychczasowych rekordów
        r["exp_baza"] = sum(min(w.get("punkty", 0), 1200) for w in zapis.get("poziomy", {}).values()
                            if w.get("ukonczony")) // EXP_DZIELNIK
    kat = r.setdefault("kategorie", {})
    for k in KATEGORIE:
        try:
            kat[k] = max(0, min(MAX_STOPIEN, int(float(kat.get(k, 0)))))
        except (TypeError, ValueError, OverflowError):
            kat[k] = 0
    r["specjalne"] = [{"mapa": "sciaga", "trzecie_oko": "spokoj"}.get(s, s) for s in r.get("specjalne", [])]
    r["specjalne"] = [s for s in r["specjalne"] if s in SPECJALNE]
    if r.get("super") not in SUPER:
        r["super"] = None
    r.setdefault("monety_baza", 0)
    r.setdefault("edukacja_wyplacona", 0)
    try:
        r["edukacja_ulamek"] = min(1.0, max(0.0, float(r.get("edukacja_ulamek", 0.0))))
    except (TypeError, ValueError):
        r["edukacja_ulamek"] = 0.0
    return r


def exp(zapis):
    r = stan(zapis)
    return int(r["exp_baza"] * (1 + MEDYTACJA_EXP * r["kategorie"]["medytacja"]))


def poziom(zapis):
    return poziom_z_expa(exp(zapis))[0]


def wydane(zapis):
    r = stan(zapis)
    return (sum(r["kategorie"].values()) * KOSZT_STOPNIA + len(r["specjalne"]) * KOSZT_SPECJALNEJ
            + (KOSZT_SUPER if r["super"] else 0))


def wolne_punkty(zapis):
    return poziom(zapis) - 1 - wydane(zapis)


def dodaj_exp_za_przejazd(zapis, stary_rekord, wynik, pierwszy_raz):
    """Zwraca (exp bazowy dodany, exp z bonusem)."""
    r = stan(zapis)
    if pierwszy_raz:
        baza = wynik // EXP_DZIELNIK
    else:
        baza = max(0, wynik - stary_rekord) // EXP_DZIELNIK + EXP_ZA_UKONCZENIE
    r["exp_baza"] += baza
    return baza, int(baza * (1 + MEDYTACJA_EXP * r["kategorie"]["medytacja"]))


def dodaj_exp(zapis, baza):
    """Exp spoza przejazdu (np. za osiągnięcia). Zwraca exp z bonusem Medytacji."""
    r = stan(zapis)
    r["exp_baza"] += int(baza)
    return int(baza * (1 + MEDYTACJA_EXP * r["kategorie"]["medytacja"]))


def zarobione_monety(zapis, ile):
    """Monety z jazdy z bonusem Edukacji. Zwraca ile naprawdę trafiło do portfela."""
    r = stan(zapis)
    r["monety_baza"] += ile
    # 1.0.16: bonus liczony narastająco – ułamki z małych wypłat (np. 5 monet × 10% = 0,5) już nie przepadają
    ulamek = r["edukacja_ulamek"] + ile * EDUKACJA_MONETY * r["kategorie"]["edukacja"]
    bonus = int(ulamek + 1e-9)
    r["edukacja_ulamek"] = ulamek - bonus
    return ile + bonus


# ---------------------------------------------------------------- zakupy
def mozna_specjalna(zapis, s):
    r = stan(zapis)
    kat, prog = SPECJALNE[s][:2]
    return s not in r["specjalne"] and r["kategorie"][kat] >= prog


def mozna_super(zapis, s):
    r = stan(zapis)
    a, b = SUPER[s][0]
    return r["super"] is None and r["kategorie"][a] >= MAX_STOPIEN and r["kategorie"][b] >= MAX_STOPIEN


def kup_stopien(zapis, k):
    """Zwraca komunikat. Edukacja wypłaca bonus wstecz za wszystkie zarobione monety."""
    r = stan(zapis)
    if r["kategorie"][k] >= MAX_STOPIEN:
        return "MAKSYMALNY STOPIEŃ"
    if wolne_punkty(zapis) < KOSZT_STOPNIA:
        return "ZA MAŁO PUNKTÓW"
    r["kategorie"][k] += 1
    if k == "edukacja" and r["kategorie"][k] > r["edukacja_wyplacona"]:
        wstecz = int(r["monety_baza"] * EDUKACJA_MONETY * (r["kategorie"][k] - r["edukacja_wyplacona"]))
        r["edukacja_wyplacona"] = r["kategorie"][k]
        if wstecz:
            monety.dodaj(zapis, wstecz)
            return "ULEPSZONE! +%d MONET WSTECZ" % wstecz
    return "ULEPSZONE!"


def kup_specjalna(zapis, s):
    if s in stan(zapis)["specjalne"]:
        return "JUŻ MASZ"
    if not mozna_specjalna(zapis, s):
        return "NAJPIERW STOPIEŃ %d" % SPECJALNE[s][1]
    if wolne_punkty(zapis) < KOSZT_SPECJALNEJ:
        return "ZA MAŁO PUNKTÓW"
    stan(zapis)["specjalne"].append(s)
    return "ODBLOKOWANE!"


def kup_super(zapis, s):
    r = stan(zapis)
    if r["super"] == s:
        return "JUŻ MASZ"
    if r["super"]:
        return "MOŻESZ MIEĆ TYLKO JEDNĄ"
    if not mozna_super(zapis, s):
        return "WYMAKSUJ OBIE KATEGORIE"
    if wolne_punkty(zapis) < KOSZT_SUPER:
        return "ZA MAŁO PUNKTÓW"
    r["super"] = s
    return "SUPER UMIEJĘTNOŚĆ!"


def reset(zapis):
    """Darmowy reset punktów. Wypłacone monety z Edukacji zostają (i nie są płacone drugi raz)."""
    r = stan(zapis)
    for k in r["kategorie"]:
        r["kategorie"][k] = 0
    r["specjalne"], r["super"] = [], None


# ---------------------------------------------------------------- efekty w jeździe
def zastosuj(q, zapis):
    """Dopisuje do profilu quada efekty umiejętności yetiego."""
    r = stan(zapis)
    k = r["kategorie"]
    s = k["silownia"]
    q["zycia"] = 3 + s // 2                                        # +1 życie na stopniach 2, 4, 6
    q["baran_v"] = 600 - 50 * ((s + 1) // 2)                       # barany od 55 / 50 / 45 km/h
    d = k["dieta"]
    q["zaspa_mnoznik"] = 1 - (.15 if d >= 1 else 0) - (.15 if d >= 4 else 0)
    q["ladowanie_strata"] = round(q.get("ladowanie_strata", .8) * (1 - (.15 if d >= 2 else 0) - (.15 if d >= 5 else 0)), 3)
    q["salto_obrot"] = 1.1 if d >= 3 else 1.0
    q["salto_tol"] = .17 if d >= 6 else 0.0                         # +10° tolerancji lądowania
    e = k["edukacja"]
    if e:
        q["magnes"] = q.get("magnes", 0) + 20 * e if q.get("magnes") else 40 + 20 * e
    m = k["medytacja"]
    q["chlodnica"] = q.get("chlodnica", 1.0) * (1 + .08 * m)
    q["seria_okno"] = 2.0 + .2 * m
    sp = r["specjalne"]
    if "kask_yeti" in sp:
        q["kask"] = q.get("kask", 0) + 1
    for nazwa in ("drugi_oddech", "spadochron", "akrobata", "sciaga", "zen", "spokoj"):
        q[nazwa] = 1 if nazwa in sp else 0
    q["super"] = r["super"]
    return q


def rabat(zapis):
    return .8 if "negocjator" in stan(zapis)["specjalne"] else 1.0
