# Yeti na Quadzie

Gra zręcznościowa 2D: yeti jedzie quadem przez Tatry i Egipt, skacze ze skoczni, robi salta i zbiera oscypki.
Napisana w Pythonie z biblioteką [pygame-ce](https://pyga.me/).

Aktualna wersja: **1.0.16** (co nowego: [ZMIANY_1.0.16.txt](ZMIANY_1.0.16.txt)).

## Uruchomienie

Potrzebny jest Python 3.10 lub nowszy ([python.org](https://www.python.org/downloads/), na Windowsie zaznacz „Add Python to PATH”).

```bash
pip install -r requirements.txt
python yeti_demo.py
```

Na Windowsie wystarczy też dwuklik na `URUCHOM_DEMO.bat`.

| Plik | Co uruchamia |
|---|---|
| `yeti_demo.py` / `URUCHOM_DEMO.bat` | gra |
| `yeti_dev.py` / `URUCHOM_DEV.bat` | gra w trybie deweloperskim: licznik FPS, nakładka z fizyką, menu DEWELOPER |
| `yeti_edytor.py` / `EDYTOR.bat` | edytor poziomów |
| `budowa_dystrybucji.py` | buduje paczkę z grą, która nie potrzebuje Pythona (Windows i Linux) |
| `ZBUDUJ_EXE.bat` | Windows: folder z grą, edytorem i wersją dev |
| `ZBUDUJ_DLA_TESTEROW.bat` | Windows: zip z samą grą dla testerów |

Przy pierwszym uruchomieniu gra sama tworzy muzykę (`muzyka/`) i zapis (`yeti_zapis.json`). Tych plików nie wrzucamy do repo.

## Budowanie paczki

Paczka działa na tym systemie, na którym powstała: wersję na Windowsa buduj na Windowsie, a na Linuksa na Linuksie.

**Windows:** dwuklik na `ZBUDUJ_EXE.bat` albo `ZBUDUJ_DLA_TESTEROW.bat`. Oba same instalują narzędzia i wołają `budowa_dystrybucji.py`.

**Linux** (Debian/Ubuntu):

```bash
sudo apt install python3-venv binutils
python3 -m venv .venv
.venv/bin/pip install --upgrade pygame-ce pyinstaller
.venv/bin/python budowa_dystrybucji.py
```

## Sterowanie

Strzałki lub WASD, spacja skok, w powietrzu strzałka w dół to salto, E lub lewy Shift to super umiejętność.
Esc/P pauza, M dźwięk, G duch, F pełny ekran, F3 licznik FPS. Pełny opis jest w grze: menu > JAK GRAĆ.

## Co gdzie jest

| Plik / folder | Zawartość |
|---|---|
| `yeti_na_quadzie.py` | silnik: fizyka quada, rysowanie, kolory, wspólne funkcje |
| `yeti_demo.py` | menu, kampania, zapis gry, muzyka, pętla gry |
| `poziom.py` | przeszkody, zwierzęta, skocznie, punkty na trasie |
| `laczenie_poziomow.py` | skleja krótkie części z `poziomy/czesci/` w długie poziomy Tatr |
| `garaz.py` | jama yeti: wygląd, quad, rozwój postaci |
| `rozwoj.py` | exp, poziomy yetiego i umiejętności |
| `osiagniecia.py` | osiągnięcia |
| `monety.py` | ile monet za co |
| `zapis.py`, `rekordy.py` | bezpieczny zapis gry (z kopią zapasową) i rekordy |
| `bez_konca.py`, `dary.py` | tryb BEZ KOŃCA (losowa trasa) i dary do wyboru w trakcie jazdy |
| `wyzwanie.py` | wyzwanie dnia |
| `zlecenia.py` | zlecenia bacy w Jamie Yeti |
| `kraina.py` | krainy (Tatry, Egipt): wygląd świata i przeciwnicy |
| `duch_kod.py` | zapis ducha w małym rozmiarze |
| `dwoch_graczy.py` | dwóch graczy na podzielonym ekranie |
| `swieta.py` | świąteczne dekoracje |
| `wersja_demo.py`, `demo.json.wzor` | wersja demo (włącza się, gdy obok gry leży `demo.json`) |
| `sterowanie.py` | klawiatura, pad, zmiana klawiszy |
| `efekty.py`, `ekran.py`, `grafiki.py` | efekty wizualne, skalowanie ekranu, rysunki |
| `pomoc.py` | ekran JAK GRAĆ |
| `jezyk.py`, `teksty/` | tłumaczenia (`en.json`, `szablon.json` dla nowych języków) |
| `dziennik.py` | zapis każdej próby do `yeti_dziennik.csv` (dane z testów) |
| `gen_muzyka.py` | generator muzyki chiptune |
| `budowa_dystrybucji.py`, `YetiNaQuadzie.spec` | budowanie paczek i przepis dla PyInstallera |
| `poziomy/` | poziomy w JSON, kolejność w `kampania.txt`; `poziomy/czesci/` to fragmenty długich poziomów, `poziomy/sekrety/` ukryte poziomy |
| `czcionki/` | czcionka Titan One (licencja OFL w `OFL_TitanOne.txt`) |

## Chcesz pomóc?

Przeczytaj [CONTRIBUTING.md](CONTRIBUTING.md).

## Prawa autorskie

© 2026 afro. Wszelkie prawa zastrzeżone.

Kod jest publiczny, żeby łatwiej było pomagać w rozwoju gry. Możesz go czytać, uruchamiać u siebie i wysyłać poprawki przez pull requesty. Bez zgody autora nie wolno go kopiować do innych projektów, rozpowszechniać ani sprzedawać, w całości ani w części. Dotyczy to też nazwy gry, grafik, muzyki i poziomów.

Czcionka Titan One ma własną licencję SIL Open Font License (`czcionki/OFL_TitanOne.txt`).
