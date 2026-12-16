"""
YETI NA QUADZIE – bezpieczny zapis gry (od 1.0.14)

Co tu jest:
- ZAPIS ATOMOWY: gra pisze najpierw do yeti_zapis.json.tmp, wymusza zapis na dysk (fsync),
  a dopiero potem podmienia plik (os.replace). Wyłączenie prądu albo wysypanie się gry
  w trakcie zapisu zostawia stary, cały plik zamiast uciętego.
- KOPIA ZAPASOWA: przy każdym uruchomieniu poprawny zapis jest kopiowany do yeti_zapis.bak.json.
- ODPORNOŚĆ: uszkodzony plik nie kasuje postępu. Gra odkłada go jako
  yeti_zapis_uszkodzony_<data>.json (do wysłania nam) i wczytuje kopię zapasową
  albo plik .tmp. Złe typy danych (np. lista zamiast słownika) są naprawiane.
- WERSJA FORMATU: klucz "wersja_zapisu". Starsze zapisy są migrowane krok po kroku (MIGRACJE).
- Gdy folder gry jest tylko do odczytu (np. Program Files), zapis trafia do
  %APPDATA%/YetiNaQuadzie (Windows) albo ~/.yeti_na_quadzie.
"""
import duch_kod
import json
import os
import shutil
import sys
import time

WERSJA_ZAPISU = 3


# ---------------------------------------------------------------- naprawa typów
def _int(v, d=0, lo=None, hi=None):
    try:
        v = int(v)
    except (TypeError, ValueError, OverflowError):
        v = d
    if lo is not None:
        v = max(lo, v)
    if hi is not None:
        v = min(hi, v)
    return v


def _float(v, d=0.0):
    try:
        v = float(v)
    except (TypeError, ValueError, OverflowError):
        return d
    return v if v == v and abs(v) != float("inf") else d          # bez NaN i nieskończoności


def _slownik(z, klucz):
    if not isinstance(z.get(klucz), dict):
        z[klucz] = {}
    return z[klucz]


def _lista(z, klucz):
    if not isinstance(z.get(klucz), list):
        z[klucz] = []
    return z[klucz]


def napraw(z):
    """Doprowadza zapis do poprawnych typów. Nieznane klucze zostają (np. z nowszej wersji gry)."""
    if not isinstance(z, dict):
        z = {}
    poz = _slownik(z, "poziomy")
    for k in list(poz):
        w = poz[k]
        if not isinstance(w, dict):
            del poz[k]
            continue
        for pole in ("punkty", "proby", "ukonczenia", "zlote", "zlote_max"):
            if pole in w:
                w[pole] = _int(w[pole], 0, 0)
        if "medal" in w:
            w["medal"] = _int(w["medal"], 0, 0, 3)
        if "czas" in w:
            w["czas"] = _float(w["czas"], 1e9)
    z["monety"] = _int(z.get("monety", 0), 0, 0)
    for k in ("ustawienia", "osiagniecia", "staty", "duchy", "garaz", "rozwoj", "bez_konca"):
        _slownik(z, k)
    for k in ("osiagniecia_odebrane", "osiagniecia_exp"):
        _lista(z, k)
    b = z["bez_konca"]
    for pole in ("dystans", "punkty", "jazdy", "proby"):
        if pole in b:
            b[pole] = _int(b[pole], 0, 0)
    for k, v in list(z["staty"].items()):
        if k != "zlote" and not isinstance(v, (int, float)):
            z["staty"][k] = _int(v, 0, 0)
    if "zlote" in z["staty"] and not isinstance(z["staty"]["zlote"], dict):
        z["staty"]["zlote"] = {}
    for k, d in list(z["duchy"].items()):
        if not duch_kod.poprawny(d):
            del z["duchy"][k]
        elif isinstance(d["k"], list):                            # 1.0.16: stary duch (lista) -> spakowany tekst
            d["k"] = duch_kod.pakuj(d["k"]) or d["k"]
    return z


# ---------------------------------------------------------------- migracje formatu
def _migruj_1_do_2(z):
    """1.0.14: rekordy w jednym miejscu, bez śmieci po trybie bez końca."""
    smiec = z["poziomy"].pop("bez_konca.json", None)            # 1.0.13 liczył próby bez końca jak poziom
    if isinstance(smiec, dict) and smiec.get("proby"):
        z["bez_konca"]["proby"] = z["bez_konca"].get("proby", 0) + _int(smiec.get("proby"), 0, 0)
    z["poziomy"].pop("wyzwanie_dnia.json", None)
    z["duchy"].pop("bez_konca.json", None)


def _migruj_2_do_3(z):
    """1.0.16: punkty w grze podzielone przez 10, więc rekordy i zlecenia też (exp i monety bez zmian)."""
    for w in z["poziomy"].values():
        if "punkty" in w:
            w["punkty"] = _int(w["punkty"], 0, 0) // 10
    b = z["bez_konca"]
    if "punkty" in b:
        b["punkty"] = b["punkty"] // 10
    wd = z.get("wyzwanie_dnia")
    if isinstance(wd, dict):
        if "punkty" in wd:
            wd["punkty"] = _int(wd["punkty"], 0, 0) // 10
        h = wd.get("historia")
        if isinstance(h, dict):
            for e in h.values():
                if isinstance(e, dict) and "punkty" in e:
                    e["punkty"] = _int(e["punkty"], 0, 0) // 10
    zl = z.get("zlecenia")
    if isinstance(zl, dict):
        for a in zl.get("aktywne", []) if isinstance(zl.get("aktywne"), list) else []:
            if isinstance(a, dict) and a.get("typ") == "punkty":
                a["cel"] = max(1, _int(a.get("cel", 0), 0, 0) // 10)
                a["postep"] = _int(a.get("postep", 0), 0, 0) // 10


MIGRACJE = {1: _migruj_1_do_2, 2: _migruj_2_do_3}                                   # z wersji n do n+1


def migruj(z):
    """Zwraca (zapis, opis). Zapis bez numeru wersji to wersja 1 (gra do 1.0.13)."""
    z = napraw(z)
    v = _int(z.get("wersja_zapisu", 1), 1, 1)
    opis = ""
    if v > WERSJA_ZAPISU:
        opis = "Zapis pochodzi z nowszej wersji gry"
    while v < WERSJA_ZAPISU:
        MIGRACJE[v](z)
        v += 1
        z["wersja_zapisu"] = v
    z["wersja_zapisu"] = max(v, _int(z.get("wersja_zapisu", 1), 1))
    return z, opis


def nowy():
    return {"wersja_zapisu": WERSJA_ZAPISU, "poziomy": {}}


# ---------------------------------------------------------------- plik
def _folder_zapasowy():
    if sys.platform.startswith("win") and os.environ.get("APPDATA"):
        return os.path.join(os.environ["APPDATA"], "YetiNaQuadzie")
    return os.path.join(os.path.expanduser("~"), ".yeti_na_quadzie")


def _mozna_pisac(folder):
    try:
        os.makedirs(folder, exist_ok=True)
        p = os.path.join(folder, ".yeti_test_zapisu")
        with open(p, "w") as f:
            f.write("ok")
        os.remove(p)
        return True
    except OSError:
        return False


class Magazyn:
    """Plik zapisu z kopią zapasową. wczytaj() nigdy nie rzuca wyjątku."""

    def __init__(self, sciezka):
        folder, nazwa = os.path.split(sciezka)
        if not _mozna_pisac(folder):
            zap = _folder_zapasowy()
            if _mozna_pisac(zap):
                if not os.path.exists(os.path.join(zap, nazwa)) and os.path.exists(sciezka):
                    try:
                        shutil.copy2(sciezka, os.path.join(zap, nazwa))   # przenosimy stary postęp
                    except OSError:
                        pass
                folder = zap
        self.sciezka = os.path.join(folder, nazwa)
        baza = os.path.splitext(self.sciezka)[0]
        self.kopia = baza + ".bak.json"
        self.tmp = self.sciezka + ".tmp"
        self.blad = ""                 # ostatni błąd zapisu (pokazywany w menu)
        self.komunikat = ""            # co się stało przy wczytywaniu (pokazywany w menu)
        self.zapisy = 0

    @staticmethod
    def _czytaj(p):
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            raise ValueError("zapis nie jest słownikiem")
        return d

    def wczytaj(self):
        z, skad = None, None
        uszkodzony = False
        if os.path.exists(self.sciezka):
            try:
                z, skad = self._czytaj(self.sciezka), "plik"
            except Exception:
                uszkodzony = True
                try:
                    os.replace(self.sciezka, os.path.splitext(self.sciezka)[0] + "_uszkodzony_%s.json"
                               % time.strftime("%Y%m%d_%H%M%S"))
                except OSError:
                    pass
        if z is None:                                             # plik .tmp z przerwanego zapisu, potem kopia
            for p, nazwa in ((self.tmp, "tmp"), (self.kopia, "kopia")):
                if os.path.exists(p):
                    try:
                        z, skad = self._czytaj(p), nazwa
                        break
                    except Exception:
                        pass
        if z is None:
            z = nowy()
            if uszkodzony:
                self.komunikat = "Zapis gry był uszkodzony i nie było kopii. Zaczynasz od nowa."
        elif uszkodzony:
            self.komunikat = "Zapis gry był uszkodzony. Wczytano kopię zapasową."
        elif skad != "plik":
            self.komunikat = "Wczytano kopię zapasową zapisu gry."
        z, opis = migruj(z)
        if opis and not self.komunikat:
            self.komunikat = opis
        if skad == "plik":                                        # poprawny plik: odśwież kopię zapasową
            try:
                shutil.copy2(self.sciezka, self.kopia)
            except OSError:
                pass
        elif skad in ("tmp", "kopia"):
            self.zapisz(z)
        return z

    def zapisz(self, z):
        """Zapis atomowy. Zwraca True, gdy się udało. Przy błędzie stary plik zostaje nietknięty."""
        try:
            tekst = json.dumps(z, ensure_ascii=False, indent=1)
        except (TypeError, ValueError) as e:                      # coś niezapisywalnego w danych
            self.blad = "błąd danych: %s" % e
            return False
        for proba in range(3):                                    # Windows: antywirus potrafi chwilę trzymać plik
            try:
                with open(self.tmp, "w", encoding="utf-8") as f:
                    f.write(tekst)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(self.tmp, self.sciezka)
                self.blad = ""
                self.zapisy += 1
                return True
            except OSError as e:
                self.blad = str(e)
                time.sleep(.05 * (proba + 1))
        return False
