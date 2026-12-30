# -*- mode: python ; coding: utf-8 -*-
# Przepis dla PyInstallera: podane programy ze wspólnym folderem _internal (jeden Python i jedno pygame dla wszystkich).
# Uruchamia go budowa_dystrybucji.py, podając po "--" wersję gry i listę programów w JSON-ie:
#     1.0.16 '[{"plik_wejsciowy": "yeti_demo.py", "nazwa": "YetiDemo"}]'
# Czcionek i tekstów tu nie ma, bo leżą obok programów (kopiuje je budowa_dystrybucji.py).
import json
import sys

wersja = sys.argv[1]
programy = json.loads(sys.argv[2])

czesci = []
for program in programy:
    a = Analysis([program["plik_wejsciowy"]])
    czesci += [
        EXE(
            PYZ(a.pure),
            a.scripts,
            exclude_binaries=True,
            name=program["nazwa"],
            console=False,
            icon="yeti.ico",           # na Linuksie PyInstaller ją pomija
        ),
        a.binaries,
        a.datas,
    ]

COLLECT(*czesci, name="YetiNaQuadzie_" + wersja)
