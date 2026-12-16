# Jak pomagać przy Yeti na Quadzie

Dzięki, że chcesz pomóc! Każdy ma mało czasu, więc zasady są proste.

## Zasada główna

Nikt nie wrzuca zmian prosto do gałęzi `main`. Każda poprawka idzie jako **pull request** (PR), a autor gry (afro) go przegląda i scala.

Wysyłając pull request, zgadzasz się, że Twoja zmiana może trafić do gry i być rozpowszechniana razem z nią, także w wersji płatnej. Twoje nazwisko lub nick trafi do napisów końcowych.

## Krok po kroku

1. Na stronie repo kliknij **Fork**, żeby zrobić własną kopię, i sklonuj ją (albo w GitHub Desktop: File > Clone repository):
   ```bash
   git clone https://github.com/<twoj-login>/yeti-na-quadzie.git
   cd yeti-na-quadzie
   pip install -r requirements.txt
   ```
2. Zrób własną gałąź z krótką nazwą, co robisz:
   ```bash
   git checkout -b fps-profilowanie
   ```
3. Wprowadź zmiany i **zagraj chociaż jeden poziom**, żeby sprawdzić, że nic się nie wysypało (`python yeti_dev.py` pokazuje FPS i fizykę).
4. Zapisz i wyślij:
   ```bash
   git add .
   git commit -m "Szybsze rysowanie śniegu"
   git push -u origin fps-profilowanie
   ```
5. Na GitHubie, w swoim forku, kliknij **Compare & pull request** i w opisie napisz po ludzku: co zmieniłeś, dlaczego i jak to sprawdzić.

## Dobre praktyki

- **Jeden PR = jedna rzecz.** Mały PR łatwo przejrzeć, duży czeka tygodniami.
- **Nie zmieniaj fizyki jazdy przy okazji.** Prędkości, skoki i tolerancje lądowania są dostrojone pod poziomy. Jeśli chcesz je ruszyć, opisz to osobno w PR.
- **Nie wrzucaj plików z grania ani budowania** (`yeti_zapis.json`, `yeti_dziennik.csv`, `muzyka/`, `.exe`, `.zip`). `.gitignore` pilnuje tego za Ciebie.
- **Optymalizacja:** napisz w PR, ile FPS było przed zmianą i ile po, na którym poziomie i w którym miejscu (F3 w grze).
- **Dźwięk:** muzyka powstaje w `gen_muzyka.py`. Własne nagrania wrzucaj jako `.ogg`, najlepiej krótkie i zapętlone, i najpierw zapytaj o format.
- **Poziomy:** edytuj w edytorze (`python yeti_edytor.py`), a nie ręcznie w JSON-ie. Długie poziomy Tatr składają się z części w `poziomy/czesci/`.
- **Dwóch graczy:** jeśli zmieniasz jazdę, HUD albo garaż, sprawdź też tryb na dwóch graczy (`dwoch_graczy.py`), bo korzysta z tego samego kodu.
- **Teksty w grze:** jeśli dodajesz nowy napis, dopisz go też do `teksty/en.json`.
- Kod i komentarze piszemy po polsku, tak jak reszta gry.

## Znalazłeś błąd, ale nie chcesz go poprawiać?

Załóż zgłoszenie w zakładce **Issues**: na którym poziomie, w którym miejscu, co się stało. Najlepiej ze zrzutem ekranu z licznikiem FPS (F3) i plikiem `yeti_blad.txt`, jeśli gra się wysypała.
