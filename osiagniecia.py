"""
YETI NA QUADZIE – OSIĄGNIĘCIA

Lista osiągnięć, sprawdzanie warunków i wyskakujące powiadomienie.
Odblokowane osiągnięcia trafiają do yeti_zapis.json pod kluczem "osiagniecia"
jako {id: data odblokowania}.

Nowe osiągnięcie = nowy wpis w LISTA. Pole "kiedy" mówi, przy jakim zdarzeniu
sprawdzać warunek:
    "meta"   – po dojechaniu do schroniska (ctx: demo, gra, indeks poziomu)
    "start"  – przy uruchomieniu gry (np. dla starych zapisów)
Identyfikatory są w stylu Steam (ACH_...), żeby potem łatwo je podpiąć pod Steamworks.
"""
import jezyk
import math
import os
import sys
import time

import pygame

import yeti_na_quadzie as yq
from yeti_na_quadzie import NAVY, YEL, txt

BIALY = (255, 255, 255)
SZARY = (159, 195, 227)
ZLOTO = (255, 205, 60)


def _wszystkie_ukonczone(demo, gra=None, idx=None):
    return bool(demo.poziomy) and all(demo.wynik(i).get("ukonczony") for i in range(len(demo.poziomy)))


def _zlote_razem(demo):
    """(zebrane kiedykolwiek, wszystkie) złote oscypki ze wszystkich poziomów."""
    zeb = demo.zapis.get("staty", {}).get("zlote", {})
    wszystkie = zebrane = 0
    for i, sc in enumerate(demo.poziomy):
        xs = {o["x"] for o in demo.dane[i]["obiekty"] if o["typ"] == "zloty"}
        wszystkie += len(xs)
        zebrane += len(xs & set(zeb.get(os.path.basename(sc), [])))
    return zebrane, wszystkie


def _zlote_poziomu(demo, i):
    """Czy na poziomie i zebrano już wszystkie złote oscypki."""
    zeb = set(demo.zapis.get("staty", {}).get("zlote", {}).get(os.path.basename(demo.poziomy[i]), []))
    return {o["x"] for o in demo.dane[i]["obiekty"] if o["typ"] == "zloty"} <= zeb


# osiągnięcia „na każdym poziomie”: warunek dla jednego poziomu (do listy, czego brakuje)
NA_POZIOM = {
    "ACH_WSZYSTKIE_POZIOMY": lambda d, k: d.wynik(k).get("ukonczony"),
    "ACH_WSZYSTKIE_ZLOTE": _zlote_poziomu,
    "ACH_ZLOTO_WSZEDZIE": lambda d, k: d.wynik(k).get("medal", 0) >= 3,
    "ACH_MISTRZ_PODHALA": lambda d, k: d.wynik(k).get("bez_straty"),
}


def brakujace(demo, aid):
    """Nazwy poziomów, których jeszcze brakuje do osiągnięcia (pusta lista: nie dotyczy albo komplet)."""
    f = NA_POZIOM.get(aid)
    if f is None:
        return []
    out = []
    for k in range(len(demo.poziomy)):
        try:
            ok = f(demo, k)
        except Exception:
            ok = False
        if not ok:
            out.append(demo.dane[k].get("nazwa", os.path.basename(demo.poziomy[k])))
    return out


def _barany(demo):
    return demo.zapis.get("staty", {}).get("barany", 0)


LISTA = [
    {
        "id": "ACH_WSZYSTKIE_POZIOMY",
        "nazwa": "Ostatni kurs przed zamknięciem",
        "opis": "Przejdź wszystkie poziomy",
        "kiedy": ("meta", "start"),
        "warunek": _wszystkie_ukonczone,
    },
    {
        "id": "ACH_PIERWSZY_ZLOTY",
        "nazwa": "Złota żyła",
        "opis": "Znajdź pierwszy złoty oscypek",
        "kiedy": ("zloty", "start"),
        "warunek": lambda d, g, i: _zlote_razem(d)[0] >= 1,
    },
    {
        "id": "ACH_WSZYSTKIE_ZLOTE",
        "nazwa": "Baca by się nie powstydził",
        "opis": "Znajdź wszystkie złote oscypki",
        "kiedy": ("zloty", "start"),
        "warunek": lambda d, g, i: _zlote_razem(d)[1] > 0 and _zlote_razem(d)[0] >= _zlote_razem(d)[1],
        "postep": _zlote_razem,
    },
    {
        "id": "ACH_100_BARANOW",
        "nazwa": "Postrach hal",
        "opis": "Pokonaj 100 baranów",
        "kiedy": ("baran", "start"),
        "warunek": lambda d, g, i: _barany(d) >= 100,
        "postep": lambda d: (min(100, _barany(d)), 100),
    },
    {
        "id": "ACH_PONIZEJ_30S",
        "nazwa": "Szybciej niż bus do Zakopca",
        "opis": "Ukończ poziom poniżej 30 sekund",
        "kiedy": ("meta",),
        "warunek": lambda d, g, i: g is not None and g.time < 30,
    },
    {
        "id": "ACH_SALTO",
        "nazwa": "Fikołek nad Gubałówką",
        "opis": "Zrób salto i wyląduj na kołach",
        "kiedy": ("salto",),
        "warunek": lambda d, g, i: True,
    },
    {
        "id": "ACH_PRZEPASC",
        "nazwa": "Ptaszek leci",
        "opis": "Wpadnij do przepaści",
        "kiedy": ("upadek",),
        "warunek": lambda d, g, i: True,
    },
]


def _staty(d, klucz):
    return d.zapis.get("staty", {}).get(klucz, 0)


def _ach(id_, nazwa, opis, kiedy, warunek, postep=None):
    a = {"id": id_, "nazwa": nazwa, "opis": opis, "kiedy": kiedy, "warunek": warunek}
    if postep:
        a["postep"] = postep
    return a


LISTA += [
    # ceprzy i kozice
    _ach("ACH_50_CEPROW", "Dziękujemy za wizytę", "Przeskocz 50 ceprów", ("klatka", "start"),
         lambda d, g, i: _staty(d, "ceprzy") >= 50, lambda d: (min(50, _staty(d, "ceprzy")), 50)),
    _ach("ACH_KWESTIA_CEPROW", "Kwestia rozwiązana", "Zrzuć wszystkich ceprów z poziomu w przepaść",
         ("klatka",), lambda d, g, i: len(g.ceprzy) >= 10 and all(c.get("przepasc") for c in g.ceprzy)),
    _ach("ACH_10_KOZIC", "Na styk", "Przemknij obok 10 kozic", ("klatka", "start"),
         lambda d, g, i: _staty(d, "kozice") >= 10, lambda d: (min(10, _staty(d, "kozice")), 10)),
    _ach("ACH_KOZICA_BEZ_STRAT", "Kozica się nie kłania", "Ukończ poziom z kozicami bez straty życia",
         ("meta",), lambda d, g, i: bool(g.kozice) and g.lives >= getattr(g, "zycia_start", 3)),
    # salta i skoki
    _ach("ACH_PODWOJNE_SALTO", "Podwójny Kowboj", "Zrób podwójne salto w jednym skoku", ("klatka",),
         lambda d, g, i: g.max_salto >= 2),
    _ach("ACH_25_SALT", "Akrobata z Bukowiny", "Zrób w sumie 25 udanych salt", ("salto", "start"),
         lambda d, g, i: _staty(d, "salta") >= 25, lambda d: (min(25, _staty(d, "salta")), 25)),
    _ach("ACH_GLEBA", "Gleba roku", "Wyłóż się przy lądowaniu po salcie", ("klatka",),
         lambda d, g, i: g.gleby >= 1),
    _ach("ACH_DLUGI_LOT", "Lot jak z Wielkiej Krokwi", "Bądź w powietrzu dłużej niż 3 sekundy", ("klatka",),
         lambda d, g, i: g.max_lot > 3),
    # owce i barany
    _ach("ACH_OWCZA_SERIA", "Owcza seria", "Zrób serię x5 na owcach", ("klatka",),
         lambda d, g, i: g.max_seria >= 5),
    _ach("ACH_BACA_W_SZOKU", "Baca w szoku", "Wyślij w powietrze wszystkie owce z jednego poziomu w Tatrach",
         ("klatka",), lambda d, g, i: len(g.pens) >= 20 and all(p["st"] > 0 for p in g.pens)),   # 1.0.16: samouczek (5 owiec) się nie liczy
    # prędkość i czas
    _ach("ACH_150", "Szybciej niż TIR na zakopiance", "Rozpędź się do 150 km/h", ("klatka",),
         lambda d, g, i: g.max_v >= 1495),
    _ach("ACH_200", "Dwieście na liczniku", "Dobij do 200 km/h", ("klatka",),
         lambda d, g, i: g.max_v >= 1995),
    _ach("ACH_OSTATNIA_CHWILA", "Na ostatnią chwilę", "Zdąż do schroniska w ostatnich 3 sekundach",
         ("meta",), lambda d, g, i: bool(g.limit) and g.limit - g.time < 3),
    _ach("ACH_BEZ_ZADRAPANIA", "Ani zadrapania", "Ukończ poziom bez straty życia", ("meta",),
         lambda d, g, i: g.lives >= getattr(g, "zycia_start", 3)),
    # sekrety i głupotki
    _ach("ACH_W_LEWO", "Tam nikt nie jeździ", "Odjedź 1000 px w lewo od startu", ("klatka",),
         lambda d, g, i: g.min_x <= g.dane["start"] - 1000),
    _ach("ACH_ZA_DALEKO", "Za daleko", "Przeleć za schronisko i wróć do niego", ("meta",),
         lambda d, g, i: g.za_meta),
    _ach("ACH_CISZA", "Cisza w górach", "Wycisz muzykę", ("cisza",), lambda d, g, i: True),
    _ach("ACH_ZAWZIETY", "Zawzięty", "Zacznij ten sam poziom od nowa 10 razy z rzędu", ("restart",),
         lambda d, g, i: getattr(d, "restarty", 0) >= 10),
    # medale i duch
    _ach("ACH_ZLOTY_MEDAL", "Złoty baca", "Zdobądź złoty medal", ("meta", "start"),
         lambda d, g, i: any(d.wynik(k).get("medal", 0) >= 3 for k in range(len(d.poziomy)))),
    _ach("ACH_ZLOTO_WSZEDZIE", "Złoto z każdej hali", "Zdobądź złoty medal na każdym poziomie", ("meta", "start"),
         lambda d, g, i: bool(d.poziomy) and all(d.wynik(k).get("medal", 0) >= 3 for k in range(len(d.poziomy))),
         lambda d: (sum(1 for k in range(len(d.poziomy)) if d.wynik(k).get("medal", 0) >= 3), len(d.poziomy))),
    _ach("ACH_DUCH", "Wyprzedziłem ducha", "Pobij czas swojego ducha", ("meta",),
         lambda d, g, i: getattr(d, "pobity_duch", False)),
    # ukończenie
    _ach("ACH_PELNY_TALERZ", "Pełny talerz", "Zbierz wszystkie oscypki na poziomie", ("klatka",),
         lambda d, g, i: len(g.fish) >= 5 and all(f["got"] for f in g.fish)),
    _ach("ACH_MISTRZ_PODHALA", "Mistrz Podhala", "Przejdź każdy poziom bez straty życia", ("meta", "start"),
         lambda d, g, i: bool(d.poziomy) and all(d.wynik(k).get("bez_straty") for k in range(len(d.poziomy))),
         lambda d: (sum(1 for k in range(len(d.poziomy)) if d.wynik(k).get("bez_straty")), len(d.poziomy))),
]

# ---------------------------------------------------------------- rozwój, super umiejętności, długie poziomy
def _rozwoj():
    import rozwoj
    return rozwoj


def _poziom_yeti(d):
    return _rozwoj().poziom(d.zapis)


def _r(d):
    return _rozwoj().stan(d.zapis)


def _ukonczony(d, nazwa_pliku):
    return any(os.path.basename(p) == nazwa_pliku and d.wynik(k).get("ukonczony") for k, p in enumerate(d.poziomy))


ROZW = ("meta", "start", "rozwoj")
LISTA += [
    # rozwój yetiego
    _ach("ACH_YETI_5", "Yeti z ambicjami", "Osiągnij 5. poziom yetiego", ROZW,
         lambda d, g, i: _poziom_yeti(d) >= 5, lambda d: (min(5, _poziom_yeti(d)), 5)),
    _ach("ACH_YETI_15", "Stary wyga", "Osiągnij 15. poziom yetiego", ROZW,
         lambda d, g, i: _poziom_yeti(d) >= 15, lambda d: (min(15, _poziom_yeti(d)), 15)),
    _ach("ACH_YETI_30", "Legenda Podhala", "Osiągnij 30. poziom yetiego", ROZW,
         lambda d, g, i: _poziom_yeti(d) >= 30, lambda d: (min(30, _poziom_yeti(d)), 30)),
    _ach("ACH_PIERWSZY_TRENING", "Pierwszy trening", "Wydaj pierwszy punkt rozwoju w jamie", ROZW,
         lambda d, g, i: sum(_r(d)["kategorie"].values()) >= 1),
    _ach("ACH_SPECJALNA", "Talent z gór", "Odblokuj zdolność specjalną", ROZW,
         lambda d, g, i: bool(_r(d).get("specjalne"))),
    _ach("ACH_SUPER_KUPIONA", "Coś więcej niż yeti", "Odblokuj super umiejętność", ROZW,
         lambda d, g, i: bool(_r(d).get("super"))),
    _ach("ACH_KATEGORIA_MAX", "Mistrz jednej dziedziny", "Rozwiń jedną kategorię do końca", ROZW,
         lambda d, g, i: max(_r(d)["kategorie"].values()) >= 6,
         lambda d: (max(_r(d)["kategorie"].values()), 6)),
    # super umiejętności i zdolności w akcji
    _ach("ACH_SUPER_UZYTA", "Moc z jamy", "Użyj super umiejętności w trakcie jazdy", ("klatka",),
         lambda d, g, i: g.super_uzyte >= 1),
    _ach("ACH_SNAJPER", "Oscypkowy snajper", "Traf 3 ceprów albo kozice oscypkiem w jednej jeździe", ("klatka",),
         lambda d, g, i: g.trafienia >= 3),
    _ach("ACH_URATOWANY", "Jeszcze nie dziś", "Niech kask, drugi oddech albo siła gór uratują ci życie", ("klatka",),
         lambda d, g, i: g.ratunki >= 1),
    # jazda
    _ach("ACH_POTROJNE_SALTO", "Potrójny Kowboj", "Zrób potrójne salto w jednym skoku", ("klatka",),
         lambda d, g, i: g.max_salto >= 3),
    _ach("ACH_KOLO_5S", "Kaskader z Krupówek", "Jedź 5 sekund na jednym kole", ("klatka",),
         lambda d, g, i: max(g.max_kola, g.kola["t"]) >= 5),
    _ach("ACH_DALEKIE_SKOKI", "Orzeł z Zakopanego", "Oddaj 4 dalekie skoki w jednej jeździe", ("klatka",),
         lambda d, g, i: g.dalekie_skoki >= 4),
    _ach("ACH_10000_PKT", "Pięciocyfrowy baca", "Zdobądź 10 000 punktów w jednej jeździe", ("klatka",),
         lambda d, g, i: g.score >= 10000),   # 1.0.16: próg zostaje mimo punktów /10 (prośba autora: było za łatwe)
    _ach("ACH_30000_PKT", "Rekordzista hal", "Zdobądź 30 000 punktów w jednej jeździe", ("klatka",),
         lambda d, g, i: g.score >= 30000),
    _ach("ACH_500_OSCYPKOW", "Wędzarnia na kołach", "Zbierz w sumie 500 oscypków", ("klatka", "start"),
         lambda d, g, i: _staty(d, "oscypki") >= 500, lambda d: (min(500, _staty(d, "oscypki")), 500)),
    _ach("ACH_SKARBONKA", "Skarbonka bacy", "Miej 1000 monet naraz", ("klatka", "meta", "start", "rozwoj"),
         lambda d, g, i: d.zapis.get("monety", 0) >= 1000, lambda d: (min(1000, d.zapis.get("monety", 0)), 1000)),
    # tryb bez końca
    _ach("ACH_LAWINA_3KM", "Szybszy niż lawina", "Ucieknij lawinie na 3000 m w trybie bez końca", ("lawina", "start"),
         lambda d, g, i: d.zapis.get("bez_konca", {}).get("dystans", 0) >= 3000,
         lambda d: (min(3000, d.zapis.get("bez_konca", {}).get("dystans", 0)), 3000)),
    _ach("ACH_LAWINA_8KM", "Król ucieczki", "Ucieknij lawinie na 8000 m w trybie bez końca", ("lawina", "start"),
         lambda d, g, i: d.zapis.get("bez_konca", {}).get("dystans", 0) >= 8000,
         lambda d: (min(8000, d.zapis.get("bez_konca", {}).get("dystans", 0)), 8000)),
    # zlecenia bacy i wyzwanie dnia (1.0.14)
    _ach("ACH_ZLECENIE", "Na usługach bacy", "Odbierz nagrodę za pierwsze zlecenie bacy", ("zlecenie", "start"),
         lambda d, g, i: d.zapis.get("zlecenia", {}).get("wykonane", 0) >= 1),
    _ach("ACH_ZLECENIA_25", "Prawa ręka bacy", "Wykonaj 25 zleceń bacy", ("zlecenie", "start"),
         lambda d, g, i: d.zapis.get("zlecenia", {}).get("wykonane", 0) >= 25,
         lambda d: (min(25, d.zapis.get("zlecenia", {}).get("wykonane", 0)), 25)),
    _ach("ACH_CEL_DNIA", "Dzienna norma bacy", "Zalicz cel wyzwania dnia", ("wyzwanie", "start"),
         lambda d, g, i: d.zapis.get("wyzwanie_dnia", {}).get("nagroda", False)),
    _ach("ACH_SERIA_DNI", "Stały bywalec", "Zagraj w wyzwanie dnia 5 dni z rzędu", ("wyzwanie", "start"),
         lambda d, g, i: d.zapis.get("wyzwanie_dnia", {}).get("seria", 0) >= 5,
         lambda d: (min(5, d.zapis.get("wyzwanie_dnia", {}).get("seria", 0)), 5)),
    # modele quadów (1.0.15)
    _ach("ACH_NOWY_QUAD", "Nowy nabytek", "Kup drugi model quada", ROZW,
         lambda d, g, i: len(d.zapis.get("garaz", {}).get("modele", [])) >= 2),
    _ach("ACH_WSZYSTKIE_QUADY", "Kolekcjoner z Podhala", "Kup wszystkie modele quadów", ROZW,
         lambda d, g, i: len(d.zapis.get("garaz", {}).get("modele", [])) >= 5,
         lambda d: (min(5, len(d.zapis.get("garaz", {}).get("modele", ["bura"]))), 5)),
    _ach("ACH_PELNE_SLOTY", "Wyposażony po zęby", "Jedź quadem z kompletem wyposażenia w 3 slotach", ("meta",),
         lambda d, g, i: len(d.zapis.get("garaz", {}).get("akcesoria", {}).get("zalozone", [])) >= 3),
    # długie poziomy Tatr
    _ach("ACH_KULIG", "Kulig na Gubałówkę", "Ukończ TATRY II: FERIE U BACY", ("meta", "start"),
         lambda d, g, i: _ukonczony(d, "poziom_2_tatry_ferie.json")),
    _ach("ACH_TURNIEJ", "Turniej 4 skoczni", "Ukończ TATRY IV: NA SZCZYT", ("meta", "start"),
         lambda d, g, i: _ukonczony(d, "poziom_4_tatry_giewont.json")),
    _ach("ACH_DLUGI_BEZ_STRAT", "Maraton bez zadrapania", "Ukończ długi poziom Tatr bez straty życia", ("meta",),
         lambda d, g, i: bool(g.dane.get("czesci")) and g.lives >= getattr(g, "zycia_start", 3)),
    # 1.0.16: sekrety
    _ach("ACH_MUFLON", "Gość muflona", "Znajdź ukryte wejście do jaskini muflona", ("start", "meta"),
         lambda d, g, i: "sekret_jaskinia_muflona.json" in (d.zapis.get("sekrety") or [])),
    _ach("ACH_HERBATKA", "Herbatka u muflona", "Dojedź do muflona w fotelu i nie zemdlej", ("meta", "start"),
         lambda d, g, i: bool(d.zapis.get("poziomy", {}).get("sekret_jaskinia_muflona.json", {}).get("ukonczony"))),
]

# exp za odebranie osiągnięcia: łatwe 100, średnie 250, trudne 500
EXP_LATWE, EXP_SREDNIE, EXP_TRUDNE = 100, 250, 500
EXP_OSIAGNIEC = {
    "ACH_PIERWSZY_ZLOTY": EXP_LATWE, "ACH_SALTO": EXP_LATWE, "ACH_PRZEPASC": EXP_LATWE, "ACH_GLEBA": EXP_LATWE,
    "ACH_CISZA": EXP_LATWE, "ACH_W_LEWO": EXP_LATWE, "ACH_ZAWZIETY": EXP_LATWE, "ACH_PIERWSZY_TRENING": EXP_LATWE,
    "ACH_SUPER_UZYTA": EXP_LATWE, "ACH_YETI_5": EXP_LATWE, "ACH_ZA_DALEKO": EXP_LATWE, "ACH_150": EXP_LATWE,
    "ACH_DLUGI_LOT": EXP_LATWE, "ACH_URATOWANY": EXP_LATWE,
    "ACH_WSZYSTKIE_POZIOMY": EXP_TRUDNE, "ACH_WSZYSTKIE_ZLOTE": EXP_TRUDNE, "ACH_100_BARANOW": EXP_TRUDNE,
    "ACH_ZLOTO_WSZEDZIE": EXP_TRUDNE, "ACH_MISTRZ_PODHALA": EXP_TRUDNE, "ACH_YETI_30": EXP_TRUDNE,
    "ACH_POTROJNE_SALTO": EXP_TRUDNE, "ACH_30000_PKT": EXP_TRUDNE, "ACH_KATEGORIA_MAX": EXP_TRUDNE,
    "ACH_ZLECENIE": EXP_LATWE, "ACH_CEL_DNIA": EXP_LATWE, "ACH_ZLECENIA_25": EXP_TRUDNE,
    "ACH_NOWY_QUAD": EXP_LATWE, "ACH_WSZYSTKIE_QUADY": EXP_TRUDNE,
    "ACH_DLUGI_BEZ_STRAT": EXP_TRUDNE, "ACH_LAWINA_8KM": EXP_TRUDNE, "ACH_TURNIEJ": EXP_TRUDNE, "ACH_500_OSCYPKOW": EXP_TRUDNE,
}


def exp_za(aid):
    return EXP_OSIAGNIEC.get(aid, EXP_SREDNIE)

PO_ID = {a["id"]: a for a in LISTA}


class Osiagniecia:
    """Pilnuje odblokowań i kolejki powiadomień."""

    CZAS_TOAST = 4.0

    def __init__(self, zapis, zapisz):
        self.zapis = zapis
        self.zapisz = zapisz
        self.odblokowane = zapis.setdefault("osiagniecia", {})
        self.kolejka = []          # [id, czas od pokazania]

    def sprawdz(self, zdarzenie, demo, gra=None, idx=None):
        nowe = []
        for a in LISTA:
            if a["id"] in self.odblokowane or zdarzenie not in a["kiedy"]:
                continue
            try:
                ok = a["warunek"](demo, gra, idx)
            except Exception:
                ok = False
            if ok:
                self.odblokowane[a["id"]] = time.strftime("%Y-%m-%d %H:%M")
                self.kolejka.append([a["id"], 0.0])
                nowe.append(a["id"])
        if nowe:
            self.zapisz(self.zapis)
        return nowe

    def ile(self):
        return sum(1 for a in LISTA if a["id"] in self.odblokowane)

    # ---- powiadomienie w prawym górnym rogu
    def tick(self, dt):
        if self.kolejka:
            self.kolejka[0][1] += dt
            if self.kolejka[0][1] > self.CZAS_TOAST:
                self.kolejka.pop(0)

    def draw(self, scr):
        if not self.kolejka:
            return
        aid, t = self.kolejka[0]
        a = PO_ID[aid]
        wjazd = min(1.0, t / .35, (self.CZAS_TOAST - t) / .35)
        wjazd = 1 - (1 - max(0.0, wjazd)) ** 3
        sw, sh = max(340, yq.font(20).size(jezyk.t(a["nazwa"]))[0] + 112, yq.font(13).size(jezyk.t(a["opis"]))[0] + 112), 84
        x = scr.get_width() - 16 - sw * wjazd
        y = 16
        r = pygame.Rect(int(x), y, sw, sh)
        if "ekran" in sys.modules:                                   # napisy pod dymkiem zostają pod nim
            sys.modules["ekran"].zaslon(r)
        pygame.draw.rect(scr, (22, 60, 102), r, border_radius=14)
        pygame.draw.rect(scr, NAVY, r, 4, border_radius=14)
        pygame.draw.rect(scr, ZLOTO, r.inflate(-12, -12), 2, border_radius=10)
        rysuj_puchar(scr, r.x + 46, r.y + sh // 2, 1.0, True, t)
        txt(scr, "OSIĄGNIĘCIE ODBLOKOWANE!", r.x + 86, r.y + 20, 14, ZLOTO, "l")
        txt(scr, a["nazwa"], r.x + 86, r.y + 44, 20, BIALY, "l")
        txt(scr, a["opis"], r.x + 86, r.y + 66, 13, SZARY, "l")


def rysuj_puchar(scr, cx, cy, s, zdobyty, t=0.0):
    """Mały puchar; szary i z kłódką, gdy niezdobyty."""
    kol = ZLOTO if zdobyty else (90, 110, 135)
    ciem = (200, 140, 20) if zdobyty else (60, 75, 95)
    if zdobyty:
        for i in range(8):                 # promienie
            a = t * 1.2 + i * math.pi / 4
            p1 = (cx + math.cos(a) * 18 * s, cy - 4 * s + math.sin(a) * 18 * s)
            p2 = (cx + math.cos(a) * 28 * s, cy - 4 * s + math.sin(a) * 28 * s)
            pygame.draw.line(scr, (255, 235, 150), p1, p2, max(1, int(2 * s)))
    czasza = [(cx - 16 * s, cy - 20 * s), (cx + 16 * s, cy - 20 * s), (cx + 10 * s, cy + 2 * s),
              (cx - 10 * s, cy + 2 * s)]
    pygame.draw.circle(scr, ciem, (cx - 16 * s, cy - 12 * s), 7 * s, max(1, int(3 * s)))
    pygame.draw.circle(scr, ciem, (cx + 16 * s, cy - 12 * s), 7 * s, max(1, int(3 * s)))
    pygame.draw.polygon(scr, kol, czasza)
    pygame.draw.polygon(scr, NAVY, czasza, max(1, int(2 * s)))
    pygame.draw.rect(scr, ciem, (cx - 3 * s, cy + 2 * s, 6 * s, 9 * s))
    pygame.draw.rect(scr, kol, (cx - 11 * s, cy + 11 * s, 22 * s, 6 * s), border_radius=2)
    pygame.draw.rect(scr, NAVY, (cx - 11 * s, cy + 11 * s, 22 * s, 6 * s), max(1, int(2 * s)), border_radius=2)
    if not zdobyty:                        # kłódka
        pygame.draw.circle(scr, (200, 210, 225), (cx, cy - 12 * s), 5 * s, max(1, int(2 * s)))
        pygame.draw.rect(scr, (200, 210, 225), (cx - 6 * s, cy - 11 * s, 12 * s, 10 * s), border_radius=2)
