"""
YETI NA QUADZIE – dziennik testu

Każda próba poziomu dopisuje jedną linię do yeti_dziennik.csv (obok gry).
Plik otwiera się w Excelu lub Arkuszach Google (separator: średnik).
Testerzy odsyłają ten plik razem z ankietą.

Kolumny:
    data, wersja, poziom, wynik (meta / smierc / przerwany), czas_s, punkty, medal,
    zycia_stracone, straty (x:przyczyna | ...), salta, zlote, oscypki, max_kmh, proba_nr,
    fps_sr (średnie FPS w czasie jazdy), fps_min (najgorsza sekunda), klatka_max_ms (najdłuższa klatka całej jazdy),
    klatka_max_po_starcie_ms (najdłuższa klatka bez pierwszych 30, czyli bez wczytywania; od 1.0.16),
    ocena (1–5 z pytania „Jak było?” na ekranie końca jazdy, puste = bez odpowiedzi; od 1.0.16)
"""
import os
import time

KOLUMNY = ["data", "wersja", "poziom", "wynik", "czas_s", "punkty", "medal", "zycia_stracone",
           "straty", "salta", "zlote", "oscypki", "max_kmh", "proba_nr", "fps_sr", "fps_min", "klatka_max_ms",
           "klatka_max_po_starcie_ms", "ocena"]
MEDALE = ["", "braz", "srebro", "zloto"]


class Dziennik:
    def __init__(self, sciezka, wersja):
        self.sciezka = sciezka
        self.wersja = wersja
        self.proba = None
        self.ostatni = None                                           # początek ostatnio zapisanej linii (do oceny)

    def start(self, poziom, proba_nr, zycia):
        self.ostatni = None
        self.proba = {"poziom": poziom, "proba_nr": proba_nr, "straty": [], "zycia": zycia,
                      "klatki": 0, "ms": 0.0, "max_ms": 0.0, "max_ms_start": 0.0, "sek": [0, 0.0], "fps_min": None}

    def klatka(self, ms):
        """Czas jednej klatki w czasie jazdy (do pomiaru wydajności)."""
        p = self.proba
        if p is None or ms <= 0:
            return
        p["klatki"] += 1
        p["ms"] += ms
        p["max_ms"] = max(p["max_ms"], ms)                            # 1.0.16: cała jazda, razem z początkiem
        if p["klatki"] > 30:                                          # pierwsze klatki to wczytywanie
            p["max_ms_start"] = max(p["max_ms_start"], ms)
        s = p["sek"]                                                  # FPS w każdej pełnej sekundzie
        s[0] += 1
        s[1] += ms
        if s[1] >= 1000:
            fps = s[0] * 1000 / s[1]
            p["fps_min"] = fps if p["fps_min"] is None else min(p["fps_min"], fps)
            p["sek"] = [0, 0.0]

    def _naglowek(self):
        """Stary plik (sprzed 1.0.16) dostaje nowy nagłówek z dodatkową kolumną."""
        if not os.path.exists(self.sciezka):
            return
        with open(self.sciezka, encoding="utf-8-sig") as f:
            linie = f.read().split("\n")
        if linie and linie[0] != ";".join(KOLUMNY) and linie[0].startswith("data;"):
            linie[0] = ";".join(KOLUMNY)
            with open(self.sciezka, "w", encoding="utf-8-sig") as f:
                f.write("\n".join(linie))

    def strata(self, x, przyczyna):
        if self.proba is not None:
            self.proba["straty"].append("%d:%s" % (x, przyczyna.replace(";", ",")))

    def koniec(self, wynik, g, medal=0):
        """Zapisuje próbę. Wołane raz: po mecie, śmierci albo przerwaniu."""
        p, self.proba = self.proba, None
        if p is None or g is None:
            return
        wiersz = {
            "data": time.strftime("%Y-%m-%d %H:%M:%S"), "wersja": self.wersja, "poziom": p["poziom"],
            "wynik": wynik, "czas_s": "%.1f" % g.time, "punkty": g.score, "medal": MEDALE[medal],
            "zycia_stracone": len(p["straty"]), "straty": " | ".join(p["straty"]),
            "salta": getattr(g, "salta", 0), "zlote": "%d/%d" % (sum(f["got"] for f in g.gold), len(g.gold)),
            "oscypki": "%d/%d" % (sum(f["got"] for f in g.fish), len(g.fish)),
            "max_kmh": round(getattr(g, "max_v", 0) / 10), "proba_nr": p["proba_nr"],
            "fps_sr": round(p["klatki"] * 1000 / p["ms"]) if p["ms"] > 0 else "",
            "fps_min": round(p["fps_min"]) if p["fps_min"] is not None else "",
            "klatka_max_ms": round(p["max_ms"]),
            "klatka_max_po_starcie_ms": round(p["max_ms_start"]),
            "ocena": "",
        }
        try:
            self._naglowek()
            nowy = not os.path.exists(self.sciezka)
            with open(self.sciezka, "a", encoding="utf-8-sig" if nowy else "utf-8") as f:
                if nowy:
                    f.write(";".join(KOLUMNY) + "\n")
                linia = ";".join(str(wiersz[k]) for k in KOLUMNY)
                f.write(linia + "\n")
            self.ostatni = linia                                      # kończy się „;”, ocena idzie na koniec
        except Exception:
            self.ostatni = None

    def ocen(self, ocena):
        """Ocena 1–5 ostatniej jazdy. Dopisuje ją do ostatniej linii; ponowna ocena ją zmienia."""
        if not self.ostatni or not os.path.exists(self.sciezka):
            return False
        try:
            with open(self.sciezka, encoding="utf-8-sig") as f:
                linie = f.read().split("\n")
            while linie and not linie[-1]:
                linie.pop()
            if not linie or not linie[-1].startswith(self.ostatni) or linie[-1].count(";") != len(KOLUMNY) - 1:
                return False
            linie[-1] = self.ostatni + str(int(ocena))
            with open(self.sciezka, "w", encoding="utf-8-sig") as f:
                f.write("\n".join(linie) + "\n")
            return True
        except Exception:
            return False
