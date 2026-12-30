#!/usr/bin/env python3
"""
YETI NA QUADZIE - budowanie paczki z grą
    przykłady:
    - gra, edytor i wersja dev w folderze
        python budowa_dystrybucji.py
    - sama gra w archiwum .zip
        python budowa_dystrybucji.py --cele gra --archiwum

Wynik ląduje w głównym folderze repo. Paczka celuje w ten system, na którym powstała (uruchomione na Windowsie tworzy wersję na Windowsa itd).
Potrzebne są pygame-ce i PyInstaller (pip install pygame-ce pyinstaller).
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, NamedTuple

_WERSJA_GRY = "1.0.16"

_NAZWA_PACZKI = "YetiNaQuadzie_" + _WERSJA_GRY

_SCIEZKA_DO_REPO = Path(__file__).resolve().parent
_SCIEZKA_DO_TYMCZASOWYCH = _SCIEZKA_DO_REPO / "tymczasowe" / "budowa_dystrybucji"

_ETAP_ZASOBY = 1
_ETAP_BUDOWA_EXE = 2
_ETAP_SKLADANIE_PACZKI = 3
_ETAP_SPRZATANIE = 4
_ETAP_MAX = _ETAP_SPRZATANIE

# --- konfiguracja możliwych celów ---


class _Program(NamedTuple):
    """Program budowany przez PyInstallera."""
    plik_wejsciowy: str
    nazwa: str


# cel (opcja --cele): program
_PROGRAMY = {
    "gra": _Program("yeti_demo.py", "YetiDemo"),
    "edytor": _Program("yeti_edytor.py", "YetiEdytor"),
    "dev": _Program("yeti_dev.py", "YetiDemo_DEV"),
}

# --- konfiguracja tego co trafia do paczki ---


class _Zasob(NamedTuple):
    """Plik albo folder kopiowany do paczki, w to samo miejsce co w repo."""
    wzorzec: str                    # ścieżka względem repo, może zawierać *
    czy_kopiowac: Callable[[list[str]], bool] = lambda cele: True
    czy_krytyczny: bool = True      # brak przerywa budowanie


def _czy_edytor_jest_celem(cele):
    return "edytor" in cele


_WSZYSTKIE_ZASOBY = [
    _Zasob("czcionki"),
    _Zasob("teksty"),
    _Zasob("grafiki", czy_krytyczny=False),
    _Zasob("poziomy/kampania.txt"),
    _Zasob("poziomy/*.json"),
    _Zasob("poziomy/sekrety"),
    _Zasob("poziomy/czesci", czy_kopiowac=_czy_edytor_jest_celem),
    _Zasob("poziomy/test", czy_kopiowac=_czy_edytor_jest_celem,
           czy_krytyczny=False),
    _Zasob("yeti_ikona.png"),
    _Zasob("CZYTAJ_TO.txt"),
    _Zasob("ZMIANY_1.0.16.txt"),
    _Zasob("YetiNaQuadzie_zmiany_1.0.15-1.0.16.pdf", czy_krytyczny=False),
]


def _wypisz_komunikat(tresc, etap=None):
    """Wypisuje postęp budowy. Z podanym etapem dodaje na początku jego numer, np. [2/4]."""
    if etap is not None:
        tresc = f"[{etap}/{_ETAP_MAX}] {tresc}"
    print(tresc, flush=True)


def _przerwij_budowe(powod):
    """Przerywa budowę i wypisuje powód."""
    _wypisz_komunikat(f"Budowa przerwana przez krytyczny błąd: {powod}")
    sys.exit(1)


def _okresl_sciezki_do_zasobow(cele):
    """Zwraca ścieżki do skopiowania jeśli nie brakuje krytycznego zasobu."""
    sciezki_do_zasobow = []
    czy_sukces = True
    for zasob in _WSZYSTKIE_ZASOBY:
        if not zasob.czy_kopiowac(cele):
            continue
        znalezione_sciezki = sorted(_SCIEZKA_DO_REPO.glob(zasob.wzorzec))
        if not znalezione_sciezki:
            if zasob.czy_krytyczny:
                czy_sukces = False
                _wypisz_komunikat(
                    f"Brakuje krytycznego zasobu: {zasob.wzorzec}", etap=_ETAP_ZASOBY)
            else:
                _wypisz_komunikat(
                    f"Brakuje opcjonalnego zasobu: {zasob.wzorzec}", etap=_ETAP_ZASOBY)
        sciezki_do_zasobow += znalezione_sciezki

    if not czy_sukces:
        _przerwij_budowe("Brakuje co najmniej jednego krytycznego zasobu")
    return sciezki_do_zasobow


def _zbuduj_programy(cele):
    """PyInstaller: program(y) ze wspólnym folderem _internal. Zwraca scieżkę do folderu z nimi."""
    shutil.rmtree(_SCIEZKA_DO_TYMCZASOWYCH, ignore_errors=True)
    sciezka_do_wyniku = _SCIEZKA_DO_TYMCZASOWYCH / "wynik"
    programy = [_PROGRAMY[c]._asdict() for c in cele]

    try:
        # -u: komunikaty PyInstallera widać od razu i we właściwej kolejności
        subprocess.run([
            sys.executable, "-u", "-m", "PyInstaller", "--noconfirm",
            "--workpath", str(_SCIEZKA_DO_TYMCZASOWYCH / "build"),
            "--distpath", str(sciezka_do_wyniku),
            str(_SCIEZKA_DO_REPO / "YetiNaQuadzie.spec"),
            "--", _WERSJA_GRY, json.dumps(programy),
        ], cwd=_SCIEZKA_DO_REPO, stdout=sys.stdout, stderr=sys.stderr, check=True)
    except subprocess.CalledProcessError as e:
        _przerwij_budowe(
            f"PyInstaller zakończył się błędem (kod {e.returncode}), szczegóły są wyżej.")

    return sciezka_do_wyniku / _NAZWA_PACZKI


def _skopiuj_zasoby(sciezki_do_zasobow, sciezka_do_paczki):
    for sciezka_zasobu in sciezki_do_zasobow:
        sciezka_zasobu_w_repo = sciezka_zasobu.relative_to(_SCIEZKA_DO_REPO)
        _wypisz_komunikat(
            f"Kopiuję: {sciezka_zasobu_w_repo.as_posix()}", etap=_ETAP_SKLADANIE_PACZKI)

        sciezka_zasobu_docelowa = sciezka_do_paczki / sciezka_zasobu_w_repo
        try:
            if sciezka_zasobu.is_dir():
                shutil.copytree(sciezka_zasobu, sciezka_zasobu_docelowa)
            else:
                sciezka_zasobu_docelowa.parent.mkdir(
                    parents=True, exist_ok=True)
                shutil.copy2(sciezka_zasobu, sciezka_zasobu_docelowa)
        except Exception as e:
            _przerwij_budowe(
                f"Nie udalo sie skopiowac {sciezka_zasobu_w_repo.as_posix()} - {e}")


def _spakuj_do_archiwum(sciezka_do_paczki):
    """Archiwum zip obok folderu paczki."""
    _wypisz_komunikat("Pakuję do archiwum zip...", etap=_ETAP_SKLADANIE_PACZKI)

    try:
        return Path(shutil.make_archive(str(sciezka_do_paczki), "zip", sciezka_do_paczki.parent, sciezka_do_paczki.name))
    except Exception as e:
        _przerwij_budowe(
            f"Nie udało się zapakować paczki do archiwum zip - {e}")


def _podmien_gotowa_paczke(sciezka_do_nowej_paczki):
    """Usuwa poprzednią paczkę jeśli istnieje, a na jej miejsce daje nową."""
    for nazwa_starej_paczki in (_NAZWA_PACZKI, _NAZWA_PACZKI + ".zip"):
        sciezka_do_starej_paczki = _SCIEZKA_DO_REPO / nazwa_starej_paczki
        if sciezka_do_starej_paczki.exists():
            try:
                shutil.rmtree(sciezka_do_starej_paczki)
            except Exception as e:
                _przerwij_budowe(
                    f"Nie udało się usunąć starej paczki {sciezka_do_starej_paczki.as_posix()} - {e}")
            _wypisz_komunikat("Usunięto starą paczkę",
                              etap=_ETAP_SKLADANIE_PACZKI)

    finalna_sciezka_nowej_paczki = _SCIEZKA_DO_REPO / sciezka_do_nowej_paczki.name
    try:
        shutil.move(sciezka_do_nowej_paczki, finalna_sciezka_nowej_paczki)
    except Exception as e:
        _przerwij_budowe(
            f"Nie udało się skopiować nowej paczki do docelowej lokalizacji {finalna_sciezka_nowej_paczki.as_posix()} - {e}")

    return finalna_sciezka_nowej_paczki


def _wylisz_rozmiar_mb(sciezka):
    pliki = sciezka.rglob("*") if sciezka.is_dir() else [sciezka]
    return sum(p.stat().st_size for p in pliki if p.is_file()) / 1e6


def _lista_celow(tekst):
    cele = [c.strip().lower() for c in tekst.split(",") if c.strip()]
    zle = [c for c in cele if c not in _PROGRAMY]
    if zle or not cele:
        raise argparse.ArgumentTypeError("nieznany cel: %s (do wyboru: %s)" % (
            ", ".join(zle) or "(pusto)", ", ".join(_PROGRAMY)))
    return [c for c in _PROGRAMY if c in cele]


def _wczytaj_opcje():
    ap = argparse.ArgumentParser(
        description=f"Buduje paczkę z Yeti na Quadzie {_WERSJA_GRY} dla tego systemu.")
    ap.add_argument("--cele", type=_lista_celow, default=list(_PROGRAMY), metavar="CEL,CEL",
                    help=f"co zbudować, po przecinku: {", ".join(_PROGRAMY)} (domyślnie wszystko)")
    ap.add_argument("--archiwum", action="store_true",
                    help="zamiast folderu zrób archiwum .zip")
    return ap.parse_args()


def main():
    for wyjscie in (sys.stdout, sys.stderr):
        # konsola bez polskich liter nie przerywa budowania
        wyjscie.reconfigure(errors="replace")

    if sys.platform not in ("win32", "linux"):
        _przerwij_budowe(f"Ten skrypt nie wspiera platformy {sys.platform}")

    opcje = _wczytaj_opcje()

    _wypisz_komunikat("Sprawdzam zasoby...", etap=_ETAP_ZASOBY)
    sciezki_do_zasobow = _okresl_sciezki_do_zasobow(opcje.cele)

    _wypisz_komunikat(
        f"Buduję: {", ".join(_PROGRAMY[c].nazwa for c in opcje.cele)}...", etap=_ETAP_BUDOWA_EXE)

    sciezka_do_paczki = _zbuduj_programy(opcje.cele)

    _wypisz_komunikat("Składam paczkę...", etap=_ETAP_SKLADANIE_PACZKI)
    _skopiuj_zasoby(sciezki_do_zasobow, sciezka_do_paczki)
    if opcje.archiwum:
        sciezka_do_paczki = _spakuj_do_archiwum(sciezka_do_paczki)

    _wypisz_komunikat("Podmieniam poprzednią paczkę...",
                      etap=_ETAP_SKLADANIE_PACZKI)
    try:
        finalna_sciezka_nowej_paczki = _podmien_gotowa_paczke(
            sciezka_do_paczki)
    except OSError as e:
        sys.exit("Nie udało się podmienić poprzedniej paczki. Zamknij grę i okna z jej folderem, potem spróbuj znowu.\n%s" % e)

    _wypisz_komunikat("Sprzątam...", etap=_ETAP_SPRZATANIE)
    try:
        shutil.rmtree(_SCIEZKA_DO_TYMCZASOWYCH)
    except Exception as e:
        _wypisz_komunikat(
            f"Nie udało się usunąć tymczasowych plików w {_SCIEZKA_DO_TYMCZASOWYCH.as_posix()} - {e}", etap=_ETAP_SPRZATANIE)

    _wypisz_komunikat(
        f"GOTOWE! {finalna_sciezka_nowej_paczki.as_posix()} ({_wylisz_rozmiar_mb(finalna_sciezka_nowej_paczki):.2f} MB)")


if __name__ == "__main__":
    main()
