#!/usr/bin/env python3
"""
YETI NA QUADZIE – generator muzyki (chiptune w góralskim klimacie)

Tworzy muzyka/gra.wav i muzyka/menu.wav. Melodia jest oryginalna, w skali
z podwyższoną czwartą (typowej dla muzyki Podhala), w rytmie krzesanego.
Wystarczy uruchomić raz:  python gen_muzyka.py
Pliki WAV można potem podmienić na prawdziwe nagrania o tych samych nazwach.
"""
import array
import math
import os
import random
import wave

SR = 22050
KATALOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "muzyka")

# Nuty jako numery MIDI, długość w ósemkach. 0 = pauza.
# Skala G z cis (lidyjska): G A H Cis D E Fis
A1 = [(74, 1), (74, 1), (79, 1), (74, 1), (73, 1), (74, 1), (76, 1), (74, 1),
      (71, 1), (74, 1), (73, 1), (71, 1), (69, 2), (69, 2),
      (74, 1), (74, 1), (79, 1), (74, 1), (73, 1), (74, 1), (76, 1), (78, 1),
      (79, 1), (78, 1), (76, 1), (73, 1), (74, 4)]
B1 = [(81, 1), (79, 1), (78, 1), (79, 1), (76, 1), (78, 1), (79, 1), (81, 1),
      (79, 1), (78, 1), (76, 1), (73, 1), (74, 2), (71, 2),
      (69, 1), (71, 1), (73, 1), (74, 1), (76, 1), (73, 1), (74, 1), (71, 1),
      (69, 1), (71, 1), (73, 1), (71, 1), (67, 4)]
# Akordy na takt (2 ćwierćnuty): prymy basu
HA = [43, 43, 43, 38, 43, 43, 38, 43]
HB = [38, 43, 38, 43, 38, 43, 38, 43]


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def ton(buf, start, dur, f, wave_, vol, atak=.005, zanik=.6):
    n = int(dur * SR)
    ph = 0.0
    for i in range(n):
        t = i / SR
        env = min(1, t / atak) * (1 - i / n) ** zanik
        ph += f / SR
        p = ph % 1
        if wave_ == "sq":
            v = 1 if p < .5 else -1
        elif wave_ == "sq25":
            v = 1 if p < .25 else -1
        elif wave_ == "tri":
            v = 4 * abs(p - .5) - 1
        else:
            v = 2 * p - 1
        j = start + i
        if j < len(buf):
            buf[j] += v * env * vol


def szum(buf, start, dur, vol, ton_=False):
    n = int(dur * SR)
    for i in range(n):
        j = start + i
        if j < len(buf):
            env = (1 - i / n) ** 3
            v = random.uniform(-1, 1)
            if ton_:                                   # „bęben”: opadający sinus
                v = math.sin(2 * math.pi * 90 * (1 - i / n) * i / SR) * 1.6
            buf[j] += v * env * vol


def utwor(bpm, czesci, takty_basu, lead, vol_lead, perkusja, oktawa=0):
    osemka = 60 / bpm / 2
    nuty = [n for c in czesci for n in c]
    dl = sum(d for _, d in nuty)
    buf = [0.0] * int(dl * osemka * SR + SR)
    t = 0
    for m, d in nuty:                                  # melodia
        if m:
            ton(buf, int(t * osemka * SR), d * osemka * .92, hz(m + oktawa), lead, vol_lead)
            if lead != "tri":                          # „druga skrzypka” tercję niżej, cicho
                ton(buf, int(t * osemka * SR), d * osemka * .9, hz(m + oktawa - 4), "sq25", vol_lead * .3)
        t += d
    for k, r in enumerate(takty_basu):                 # bas: um-pa um-pa
        for b in range(4):
            s0 = int((k * 4 + b) * osemka * SR)
            if b % 2 == 0:
                ton(buf, s0, osemka * .9, hz(r - 12 * (b == 2) + 12), "tri", .32, zanik=1.2)
            else:
                ton(buf, s0, osemka * .6, hz(r + 19), "sq25", .07, zanik=2)
                ton(buf, s0, osemka * .6, hz(r + 24), "sq25", .06, zanik=2)
        if perkusja:
            szum(buf, int(k * 4 * osemka * SR), .12, .45, ton_=True)
            szum(buf, int((k * 4 + 2) * osemka * SR), .1, .18)
            szum(buf, int((k * 4 + 1) * osemka * SR), .03, .06)
            szum(buf, int((k * 4 + 3) * osemka * SR), .03, .06)
    return buf[:int(dl * osemka * SR)]


def zapisz(nazwa, buf, glosnosc=.55, katalog=KATALOG):
    os.makedirs(katalog, exist_ok=True)
    szczyt = max(1e-6, max(abs(v) for v in buf))
    a = array.array("h", (int(max(-1, min(1, v / szczyt)) * glosnosc * 32767) for v in buf))
    with wave.open(os.path.join(katalog, nazwa), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(a.tobytes())
    print("zapisano", nazwa, "%.1f s" % (len(buf) / SR))


def main(katalog=KATALOG):
    random.seed(7)
    gra = utwor(152, [A1, A1, B1, B1, A1, B1], HA + HA + HB + HB + HA + HB, "sq", .30, True)
    zapisz("gra.wav", gra, katalog=katalog)
    menu = utwor(100, [A1, B1], HA + HB, "tri", .5, False, oktawa=-12)
    zapisz("menu.wav", menu, .45, katalog=katalog)


if __name__ == "__main__":
    main()
