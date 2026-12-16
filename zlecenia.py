"""
YETI NA QUADZIE – ZLECENIA BACY (od 1.0.14)

Tablica ogłoszeń w Jamie Yeti (zakładka ZLECENIA). Zawsze wiszą 3 zlecenia.
W odróżnieniu od osiągnięć są powtarzalne: po odebraniu nagrody w to miejsce
wisi nowe zlecenie. Postęp liczy się we wszystkich trybach (kampania, bez końca,
wyzwanie dnia).

Nowy dzień: zlecenia bez żadnego postępu baca zamienia na świeże, a gracz dostaje
jedną darmową wymianę dowolnego zlecenia (klawisz Delete / Backspace na tablicy).

W zapisie: zapis["zlecenia"] = {"aktywne": [{"typ", "cel", "postep", "monety", "exp"}, ...],
                                "dzien", "wymiana", "wykonane", "zarobione"}
Nowe zlecenie = nowy wpis w TYPY (statystyka musi być zgłaszana przez dodaj()).
"""
import random
import time

ILE = 3
NIEDOSTEPNE = set()          # typy, których teraz nie da się zrobić (ustawia gra, np. "kair" bez Egiptu)

# typ: (nazwa, opis z %d, statystyka, możliwe cele, monety za 1, exp za 1)
TYPY = {
    "owce": ("STRZYŻENIE PO GÓRALSKU", "Rozjedź %d owiec", "owce", [15, 25, 40], 6, 8),
    "barany": ("BARANIE ROGI", "Staranuj %d baranów", "barany", [5, 10, 15], 25, 30),
    "oscypki": ("DOSTAWA DO SCHRONISKA", "Zbierz %d oscypków", "oscypki", [50, 100, 150], 2.5, 3),
    "salta": ("LATAJĄCY GÓRAL", "Zrób %d salt", "salta", [10, 20, 30], 12, 15),
    "podwojne": ("PODWÓJNY PRZEMYT", "Zrób %d podwójnych salt", "podwojne", [5, 8, 10], 50, 60),
    "ceprzy": ("PROBLEMY Z TURYSTAMI", "Przeskocz %d ceprów", "ceprzy", [10, 20, 30], 12, 15),
    "kozice": ("KOZIA BRÓDKA", "Przeskocz %d kozic", "kozice", [8, 15, 25], 15, 18),
    "lawina": ("YETI KONTRA NATURA", "Przejedź w sumie %d m przed lawiną", "lawina", [3000, 5000, 8000], .06, .08),
    "punkty": ("RACHUNEK OD BACY", "Zdobądź w sumie %d punktów", "punkty", [3000, 6000, 10000], .05, .06),
    "zloty_medal": ("ZŁOTA CIUPAGA", "Zdobądź %d złote medale na mecie", "zloty_medal", [2, 3], 120, 150),
    "bez_straty": ("UBEZPIECZENIE OC", "Ukończ %d poziomy bez straty życia", "bez_straty", [2, 3], 120, 150),
    "wyzwanie": ("GAZETA PODHALAŃSKA", "Zagraj %d razy w wyzwanie dnia", "wyzwanie", [2, 3, 5], 40, 50),
    "kair": ("GLOBALNE OCIEPLENIE", "Ukończ Kair bez przegrzania silnika", "kair", [1], 400, 500),
}


def _dzis():
    return time.strftime("%Y-%m-%d")


def _zaokr(v, co=10):
    return max(co, int(round(v / co)) * co)


def losuj(r, zajete=()):
    """Nowe zlecenie innego typu niż już wiszące."""
    typy = [t for t in TYPY if t not in zajete and t not in NIEDOSTEPNE] or list(TYPY)
    t = r.choice(typy)
    nazwa, opis, stat, cele, m, e = TYPY[t]
    cel = r.choice(cele)
    return {"typ": t, "cel": cel, "postep": 0, "monety": _zaokr(cel * m), "exp": _zaokr(cel * e)}


def _liczba(v, d=0):
    try:
        return int(float(v))
    except (TypeError, ValueError, OverflowError):
        return d


def stan(zapis):
    """Tablica w zapisie (naprawia złe wpisy, uzupełnia do 3, odświeża po zmianie dnia)."""
    z = zapis.get("zlecenia")
    if not isinstance(z, dict):
        z = zapis["zlecenia"] = {}
    r = random.Random()
    akt = z.get("aktywne") if isinstance(z.get("aktywne"), list) else []
    akt = [a for a in akt if isinstance(a, dict) and isinstance(a.get("typ"), str) and a.get("typ") in TYPY]
    for a in akt:                                                  # 1.0.16: tekst zamiast liczby nie blokuje startu
        a["cel"] = max(1, _liczba(a.get("cel", 1), 1))
        a["postep"] = max(0, min(a["cel"], _liczba(a.get("postep", 0))))
        for pole in ("monety", "exp"):
            a[pole] = max(0, _liczba(a.get(pole, 0)))
    dzien = _dzis()
    if z.get("dzien") != dzien:                                    # nowy dzień: świeże ogłoszenia
        akt = [a for a in akt if a["postep"] > 0]
        z["dzien"], z["wymiana"] = dzien, 1
    while len(akt) < ILE:
        akt.append(losuj(r, [a["typ"] for a in akt]))
    z["aktywne"] = akt[:ILE]
    for pole in ("wykonane", "zarobione", "wymiana"):
        z[pole] = max(0, _liczba(z.get(pole, 0)))
    return z


def nazwa(a):
    return TYPY[a["typ"]][0]


def opis(a):
    o = TYPY[a["typ"]][1]
    return o % a["cel"] if "%d" in o else o


def gotowe(a):
    return a["postep"] >= a["cel"]


def do_odebrania(zapis):
    return sum(1 for a in stan(zapis)["aktywne"] if gotowe(a))


def dodaj(zapis, stat, ile=1):
    """Zgłasza postęp statystyki. Zwraca listę zleceń, które właśnie się wykonały."""
    if ile <= 0:
        return []
    nowe = []
    for a in stan(zapis)["aktywne"]:
        if TYPY[a["typ"]][2] == stat and not gotowe(a):
            a["postep"] = min(a["cel"], a["postep"] + int(ile))
            if gotowe(a):
                nowe.append(a)
    return nowe


def odbierz(zapis, i):
    """Odbiera nagrodę za zlecenie i wiesza nowe. Zwraca (monety, exp) albo None."""
    z = stan(zapis)
    a = z["aktywne"][i]
    if not gotowe(a):
        return None
    inne = [b["typ"] for j, b in enumerate(z["aktywne"]) if j != i]
    z["aktywne"][i] = losuj(random.Random(), inne + [a["typ"]])
    z["wykonane"] += 1
    z["zarobione"] += a["monety"]
    return a["monety"], a["exp"]


def wymien(zapis, i):
    """Darmowa wymiana raz dziennie. Zwraca True, gdy się udało."""
    z = stan(zapis)
    if z.get("wymiana", 0) <= 0 or gotowe(z["aktywne"][i]):
        return False
    inne = [b["typ"] for b in z["aktywne"]]
    z["aktywne"][i] = losuj(random.Random(), inne)
    z["wymiana"] -= 1
    return True
