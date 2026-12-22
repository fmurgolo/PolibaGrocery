"""Ottimizzazione paniere, fronte di Pareto e classifica ricette."""
import itertools, math
from database import NEGOZI

VELOCITA_M_MIN = 80

def confezioni(dosi_totali, info):
    return {i: max(1, math.ceil(q / info[i][1] - 1e-9)) for i, q in dosi_totali.items()}

def costi(prezzi, pezzi):
    return {i: {s: p * n for s, p in prezzi.get(i, {}).items()} for i, n in pezzi.items()}

def costo_spostamento(negozio, euro_al_minuto):
    minuti = 2 * NEGOZI[negozio]["distanza_m"] / VELOCITA_M_MIN
    return minuti * euro_al_minuto


def ottimizza(costi, ingredienti, negozi_ammessi, n_max, lam, euro_al_minuto):
    if not ingredienti:
        return []
    soluzioni = {}
    for k in range(1, min(n_max, len(negozi_ammessi)) + 1):
        for sottoinsieme in itertools.combinations(negozi_ammessi, k):
            assegnazione = {}
            for ing in ingredienti:
                opzioni = [(costi.get(ing, {}).get(s), s) for s in sottoinsieme
                           if costi.get(ing, {}).get(s) is not None]
                if not opzioni:
                    assegnazione = None
                    break
                assegnazione[ing] = min(opzioni)[1]
            if assegnazione is None:
                continue
            usati = tuple(sorted(set(assegnazione.values())))
            if usati in soluzioni:
                continue
            spesa = sum(costi[i][s] for i, s in assegnazione.items())
            spostamenti = sum(costo_spostamento(s, euro_al_minuto) for s in usati)
            distanza = sum(2 * NEGOZI[s]["distanza_m"] for s in usati)
            soluzioni[usati] = {
                "negozi": list(usati),
                "assegnazione": assegnazione,
                "spesa": spesa,
                "distanza_m": distanza,
                "minuti": distanza / VELOCITA_M_MIN,
                "obiettivo": lam * spesa + (1 - lam) * spostamenti,
            }
    return list(soluzioni.values())


def pareto(soluzioni):
    fronte = []
    for a in soluzioni:
        dominata = any(
            b["spesa"] <= a["spesa"] and b["distanza_m"] <= a["distanza_m"]
            and (b["spesa"] < a["spesa"] or b["distanza_m"] < a["distanza_m"])
            for b in soluzioni
        )
        if not dominata:
            fronte.append(a)
    return sorted(fronte, key=lambda s: s["spesa"])


def tre_soluzioni(soluzioni):
    etichette = [
        ("💸 Economica", min(soluzioni, key=lambda s: (s["spesa"], s["distanza_m"]))),
        ("⚖️ Bilanciata", min(soluzioni, key=lambda s: s["obiettivo"])),
        ("🚶 Comoda", min(soluzioni, key=lambda s: (s["distanza_m"], s["spesa"]))),
    ]
    accorpate = []
    for nome, sol in etichette:
        for gia in accorpate:
            if gia[1]["negozi"] == sol["negozi"]:
                gia[0].append(nome)
                break
        else:
            accorpate.append(([nome], sol))
    return [(" / ".join(nomi), sol) for nomi, sol in accorpate]


def classifica_ricette(costi_di, ricette_ammesse, negozi_ammessi, dispensa, n_max, lam,
                       euro_al_minuto, pesi, cat_preferite, tempo_max):
    grezze, non_realizzabili = [], []
    for nome, r in ricette_ammesse.items():
        da_comprare = [i for i in r["dosi"] if i not in dispensa]
        sol = ottimizza(costi_di(nome), da_comprare, negozi_ammessi, n_max, lam, euro_al_minuto)
        if da_comprare and not sol:
            non_realizzabili.append(nome)
            continue
        costo = min(s["obiettivo"] for s in sol) if sol else 0.0
        spesa_bilanciata = min(sol, key=lambda s: s["obiettivo"])["spesa"] if sol else 0.0
        match_cat = 1.0 if (not cat_preferite or r["categoria"] in cat_preferite) else 0.0
        pref = 0.5 * match_cat + 0.5 * (1 - r["tempo"] / tempo_max)
        disp = 1 - len(da_comprare) / len(r["dosi"])
        grezze.append({"nome": nome, "r": r, "costo": costo, "spesa": spesa_bilanciata,
                       "pref": pref, "disp": disp, "da_comprare": da_comprare})
    if not grezze:
        return [], non_realizzabili
    c_min = min(g["costo"] for g in grezze)
    c_max = max(g["costo"] for g in grezze)
    w1, w2, w3 = pesi
    for g in grezze:
        c_norm = 0.0 if c_max == c_min else (g["costo"] - c_min) / (c_max - c_min)
        g["score"] = w1 * (1 - c_norm) + w2 * g["pref"] + w3 * g["disp"]
    return sorted(grezze, key=lambda g: g["score"], reverse=True), non_realizzabili
