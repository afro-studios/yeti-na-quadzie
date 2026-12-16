"""
YETI NA QUADZIE – zapis ducha w małym rozmiarze (1.0.16)

Duch to lista klatek [x, y, kąt] co 1/30 s. W zapisie gry była listą liczb, a przez wcięcia
w pliku JSON każda liczba zajmowała osobną linię (ok. 55 KB na poziom, 90% zapisu).
Teraz klatki zapisują się jako tekst: różnice między kolejnymi klatkami (x, y w pikselach,
kąt w setnych), spakowane zlibem i zakodowane base64. Stare listy dalej się wczytują.
"""
import array
import base64
import sys
import zlib

ZNACZNIK = "d1:"                       # wersja formatu na początku tekstu


def pakuj(klatki):
    """Lista [[x, y, kąt], ...] -> krótki tekst. Zły wpis -> None."""
    try:
        a = array.array("i")
        px = py = pk = 0
        for x, y, k in klatki:
            x, y, k = int(round(x)), int(round(y)), int(round(k * 100))
            a.extend((x - px, y - py, k - pk))
            px, py, pk = x, y, k
        if a.itemsize != 4:
            return None
        if sys.byteorder != "little":
            a.byteswap()
        return ZNACZNIK + base64.b64encode(zlib.compress(a.tobytes(), 9)).decode("ascii")
    except Exception:
        return None


def rozpakuj(k):
    """Tekst albo stara lista -> lista [[x, y, kąt], ...]. Zły wpis -> None."""
    if isinstance(k, list):
        return k
    if not (isinstance(k, str) and k.startswith(ZNACZNIK)):
        return None
    try:
        a = array.array("i")
        a.frombytes(zlib.decompress(base64.b64decode(k[len(ZNACZNIK):])))
        if sys.byteorder != "little":
            a.byteswap()
        if len(a) % 3:
            return None
        out, x, y, kat = [], 0, 0, 0
        for i in range(0, len(a), 3):
            x += a[i]
            y += a[i + 1]
            kat += a[i + 2]
            out.append([x, y, kat / 100])
        return out
    except Exception:
        return None


def poprawny(d):
    """Wpis ducha w zapisie: {"czas": ..., "k": lista albo tekst}."""
    return isinstance(d, dict) and "czas" in d and rozpakuj(d.get("k")) is not None
