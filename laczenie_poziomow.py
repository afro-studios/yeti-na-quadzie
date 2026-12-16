"""Skleja części z poziomy/czesci/ w długie poziomy kampanii. Użycie: python laczenie_poziomow.py poziomy"""
import os, sys, json, copy
os.environ["SDL_VIDEODRIVER"]="dummy"; os.environ["SDL_AUDIODRIVER"]="dummy"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import poziom as pz
P=os.path.join(os.path.dirname(os.path.abspath(__file__)), "poziomy", "czesci") + os.sep
def wcz(f): return pz.popraw(json.load(open(P+f)))
def ter(d): return pz.Teren(copy.deepcopy(d))
ZAPAS=300
def polacz(A, B):
    A=copy.deepcopy(A); B=copy.deepcopy(B)
    tA, tB = ter(A), ter(B)
    a_kon = A["meta"] + ZAPAS
    b_pocz = B["start"] - ZAPAS
    yA, yB = tA.surface(a_kon), tB.surface(b_pocz)
    lacz = max(900, abs(yA - yB) * 3)
    dx = a_kon + lacz - b_pocz
    dy = yA - yB
    C = copy.deepcopy(A)
    C["teren"] = [p for p in A["teren"] if p[0] <= a_kon] + [[round(a_kon), round(yA)]]
    # łącznik: łagodna krzywa (3 punkty)
    for f in (.25, .5, .75):
        C["teren"].append([round(a_kon + lacz * f), round(yA + (yB + dy - yA) * (3 * f * f - 2 * f ** 3))])
    C["teren"] += [[round(p[0] + dx), round(p[1] + dy)] for p in B["teren"] if p[0] >= b_pocz] + [[round(b_pocz + dx), round(yB + dy)]]
    if not any(p[0] > B["meta"] + 500 for p in B["teren"]):
        C["teren"].append([round(B["meta"] + dx + 3000), round(tB.surface(B["meta"]) + dy)])
    C["teren"] = sorted({p[0]: p for p in C["teren"]}.values())
    ok = lambda x, kto: (x <= a_kon) if kto == "A" else (x >= b_pocz)
    C["nawierzchnie"] = [n for n in A["nawierzchnie"] if n["x0"] <= a_kon] + \
        [dict(n, x0=n["x0"] + dx, x1=n["x1"] + dx) for n in B["nawierzchnie"] if n["x1"] >= b_pocz]
    C["skocznie"] = [r for r in A["skocznie"] if r["x"] <= A["meta"]] + [dict(r, x=r["x"] + dx) for r in B["skocznie"] if r["x"] >= b_pocz]
    C["przepasci"] = [dict(r, w=min(r["w"], A["meta"] - r["x"])) for r in A["przepasci"] if r["x"] < A["meta"] - 60] + \
        [dict(r, x=max(r["x"], B["start"] + 60) + dx, w=r["x"] + r["w"] - max(r["x"], B["start"] + 60)) for r in B["przepasci"]
         if r["x"] + r["w"] > B["start"] + 120]
    C["obiekty"] = [o for o in A["obiekty"] if o["x"] <= A["meta"] - 50] + \
        [dict(o, x=o["x"] + dx) for o in B["obiekty"] if o["x"] >= b_pocz]
    C["obiekty"].append({"typ": "checkpoint", "x": round(a_kon + lacz / 2), "o": 0})
    C["platformy"] = [p for p in A.get("platformy", []) if p["x0"] <= a_kon] + \
        [dict(p, x0=p["x0"] + dx, x1=p["x1"] + dx, y0=p["y0"] + dy, y1=p["y1"] + dy) for p in B.get("platformy", []) if p["x1"] >= b_pocz]
    C["podpowiedzi"] = [p for p in A.get("podpowiedzi", []) if p["x"] <= a_kon] + \
        [dict(p, x=p["x"] + dx) for p in B.get("podpowiedzi", []) if p["x"] >= b_pocz]
    C["meta"] = B["meta"] + dx
    mA, mB = pz.medale(A), pz.medale(B)
    C["medale"] = {k: mA[k] + mB[k] for k in mA}
    C["limit_czasu"] = (A.get("limit_czasu") or 60) + (B.get("limit_czasu") or 60)
    C["laczenia"] = A.get("laczenia", []) + [round(a_kon + lacz / 2)]
    return C
GRUPY = [("poziom_1_tatry_zakopane.json", "TATRY I: ZAKOPANE", ["poziom_1_milosc_w_zakopanem.json", "poziom_2_oscypkowy_raj.json", "poziom_3_ptaszek_leci.json"]),
         ("poziom_2_tatry_ferie.json", "TATRY II: FERIE U BACY", ["poziom_4_ferie_zimowe.json", "poziom_5_rozwiazanie_kwestii_ceprow.json", "poziom_5b_kulig_na_gubalowke.json", "poziom_6_a_co_to.json"]),
         ("poziom_3_tatry_chmury.json", "TATRY III: W CHMURACH", ["poziom_7_spacer_w_chmurach.json", "poziom_8_winda_do_nieba.json", "poziom_9_labirynt_fauna.json"]),
         ("poziom_4_tatry_giewont.json", "TATRY IV: NA SZCZYT", ["poziom_10_szczyt_grani.json", "poziom_11_droga_na_giewont.json", "poziom_13_turniej_4_skoczni.json"])]
if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for plik, nazwa, czesci in GRUPY:
        C = wcz(czesci[0])
        for c in czesci[1:]:
            C = polacz(C, wcz(c))
        C["nazwa"] = nazwa
        C["czesci"] = czesci
        json.dump(C, open(os.path.join(out, plik), "w"), ensure_ascii=False, indent=1)
        print(plik, "dł. %d px" % (C["meta"] - C["start"]), "medale", C["medale"], "łączenia", C["laczenia"], "klimat", C.get("klimat"))
