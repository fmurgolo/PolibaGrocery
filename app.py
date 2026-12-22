"""Interfaccia Streamlit."""
import re
import streamlit as st
import database as db, optimizer as op, servizi as sv
from ai_matcher import abbina
from guida import html_guida

st.set_page_config(page_title="Spesa Poliba", page_icon="🥗", layout="centered")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Nunito:wght@500;700;800&display=swap');
html,body,[class*="st-"]:not([data-testid="stIconMaterial"]):not(span){font-family:Nunito,sans-serif}
h1,h2,h3{font-weight:800!important;letter-spacing:-.02em}
.stButton button{border-radius:99px;font-weight:800;min-height:46px}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:20px}
.logo{text-align:center;font-size:42px;font-weight:800;color:#6aa82a}
.sub{text-align:center;color:#778070;margin-bottom:12px}
</style><div class="logo">🥗 spesa poliba</div>
<div class="sub">cucina bene, spendi poco, cammina il giusto</div>""", unsafe_allow_html=True)

def segreto(nome, default=""):
    try: return st.secrets.get(nome, default)
    except Exception: return default

PREZZI, INFO, RICETTE = db.carica()
extra = st.session_state.setdefault("extra", {})   # prezzi trovati online
PREZZI.update(extra)

def valida_cap():
    v = st.session_state.cap_in.strip()
    if re.fullmatch(r"[0-9]{5}", v):
        st.session_state.cap, st.session_state.err = v, False
    else:
        st.session_state.err, st.session_state.cap_in = True, st.session_state.cap
st.session_state.setdefault("cap", "70125")

with st.sidebar:
    st.header("le tue preferenze")
    st.text_input("CAP", value="70125", key="cap_in", on_change=valida_cap, max_chars=10)
    if st.session_state.get("err"):
        st.error(f"CAP non valido: servono 5 cifre. Resta {st.session_state.cap}.")
    st.caption("Il listino locale copre la zona Campus (70125).")
    porzioni = st.number_input("Porzioni", 1, 12, 2)
    veg = st.checkbox("Solo vegetariane")
    vegana = st.checkbox("Solo vegane")
    evita = st.multiselect("Allergeni da evitare", ["glutine","lattosio","uova","pesce"])
    tempo_max = st.slider("Tempo massimo (min)", 15, 60, 40, 5)
    cat = st.multiselect("Categorie preferite", ["Primo","Secondo","Dolce"])
    dispensa = set(st.multiselect("Già in dispensa", sorted(PREZZI)))
    priorita = st.radio("Priorità", ["Risparmio","Bilanciata","Vicinanza"], index=1)
    raggio = st.slider("Raggio a piedi (m)", 200, 2000, 1200, 100)
    n_max = st.slider("Negozi massimi", 1, 3, 2)
    eur = st.slider("Valore del tuo tempo (€/min)", 0.0, 0.3, 0.1, 0.01)
    with st.expander("Pesi del punteggio"):
        w = [st.slider(n, 0.0, 1.0, v, 0.05) for n, v in (("Costo",.5),("Preferenze",.2),("Dispensa",.3))]
    with st.expander("Chiavi API"):
        gem = st.text_input("Gemini", type="password") or segreto("GEMINI_API_KEY")
        serp = st.text_input("SerpApi", type="password") or segreto("SERPAPI_KEY")
lam = {"Risparmio":.8,"Bilanciata":.5,"Vicinanza":.2}[priorita]
pesi = [x / (sum(w) or 1) for x in w]
negozi = [n for n, d in db.NEGOZI.items() if d["distanza_m"] <= raggio]
st.caption(f"📍 CAP {st.session_state.cap} · {len(negozi)} negozi: {', '.join(negozi) or 'nessuno'}")
if not negozi:
    st.error("Nessun negozio nel raggio scelto: aumentalo."); st.stop()

def unitario(i, p):
    if i not in INFO: return "€/kg n.d."
    _, f, u = INFO[i]
    if u == "pz": return f"{p/f:.2f} €/pz"
    return f"{p/f*1000:.2f} €/{'l' if u == 'ml' else 'kg'}"

def emoji(i): return INFO.get(i, ("🛒",))[0]

def spesa(pezzi, chiave):
    if not pezzi:
        st.success("Hai già tutto in dispensa 🎉"); return
    for i in pezzi:
        manca = [n for n in negozi if n not in PREZZI.get(i, {})]
        if manca and PREZZI.get(i):
            alt = [(p, n) for n, p in PREZZI[i].items() if n in negozi]
            testo = f"Alternativa: {min(alt)[1]} a {min(alt)[0]:.2f} €." if alt else "Nessuna alternativa nel raggio."
            st.warning(f"{emoji(i)} {i} non disponibile da {', '.join(manca)}. {testo}")
    sol = op.ottimizza(op.costi(PREZZI, pezzi), list(pezzi), negozi, n_max, lam, eur)
    if not sol:
        st.error("Non riesco a completare la lista con questi negozi. Aumenta raggio o numero di negozi."); return
    proposte = op.tre_soluzioni(sol)
    scelta = st.radio("Scegli dove fare la spesa", range(len(proposte)), key=chiave,
        format_func=lambda k: f"{proposte[k][0]} · {proposte[k][1]['spesa']:.2f} € · {proposte[k][1]['minuti']:.0f} min")
    s = proposte[scelta][1]
    for n in s["negozi"]:
        with st.container(border=True):
            st.subheader(f"🏪 {n}")
            st.caption(f"{db.NEGOZI[n]['indirizzo']} · {db.NEGOZI[n]['distanza_m']} m")
            for i, dove in s["assegnazione"].items():
                if dove == n:
                    p = PREZZI[i][n]
                    stima = " · stima online" if i in extra else ""
                    st.checkbox(f"{emoji(i)} **{i}** ×{pezzi[i]} · {p:.2f} € a conf. · {unitario(i,p)}{stima}", key=f"{chiave}{n}{i}")
    with st.expander("Soluzioni Pareto-ottimali"):
        st.dataframe([{"Negozi":" + ".join(x["negozi"]),"Spesa €":round(x["spesa"],2),"Distanza A/R m":x["distanza_m"]} for x in op.pareto(sol)], hide_index=True)

def guida(passi): st.iframe(html_guida(passi), height=330)

t1, t2, t3 = st.tabs(["🍝 ricette", "✨ chef AI", "🔍 prodotti"])
with t1:
    ok = {n:r for n,r in RICETTE.items() if (not veg or r["vegetariana"]) and (not vegana or r["vegana"])
          and not set(r["allergeni"]) & set(evita) and r["tempo"] <= tempo_max}
    def costi_di(n):
        return op.costi(PREZZI, op.confezioni({i:q*porzioni for i,q in RICETTE[n]["dosi"].items()}, INFO))
    classifica, _ = op.classifica_ricette(costi_di, ok, negozi, dispensa, n_max, lam, eur, pesi, cat, tempo_max)
    top = classifica[:5]
    if not top:
        st.warning("Nessuna ricetta rispetta i filtri.")
    else:
        st.subheader("le migliori per te")
        for k, g in enumerate(top, 1):
            with st.container(border=True):
                r = g["r"]
                st.markdown(f"**{k}. {''.join(emoji(i) for i in r['dosi'])} {g['nome']}**")
                st.caption(f"{r['categoria']} · ⏱ {r['tempo']} min · {porzioni} porz. · spesa {g['spesa']:.2f} €")
        scelte = st.multiselect("Cosa cucini? (anche più di una)", [g["nome"] for g in top], default=[top[0]["nome"]])
        if scelte:
            dosi = {}
            for n in scelte:
                for i, q in RICETTE[n]["dosi"].items():
                    if i not in dispensa: dosi[i] = dosi.get(i, 0) + q * porzioni
            st.subheader("la tua lista della spesa")
            spesa(op.confezioni(dosi, INFO), "cat")
            st.subheader("guida alla preparazione")
            n = st.selectbox("Ricetta", scelte)
            st.caption("Tempi indicativi. Cambiando passo il timer si azzera.")
            guida(RICETTE[n]["passi"])

with t2:
    q = st.text_input("cosa ti va oggi?", placeholder="es. pasta veloce con zucchine")
    if st.button("genera ricetta", type="primary", use_container_width=True):
        if not (sv.GENAI_DISPONIBILE and gem and q.strip()):
            st.warning("Servono una richiesta e la chiave Gemini.")
        else:
            try:
                with st.spinner("stiamo preparando la tua ricetta…"):
                    r = sv.genera_ricetta_ai(gem, q, dispensa, veg, evita, tempo_max, vegana)
                    st.session_state.ricetta_ai = r
                    for i in r["ingredienti"]:
                        if i not in PREZZI and serp:
                            prezzi = sv.query_google_shopping(i, serp)[0]
                            if prezzi: extra[i] = PREZZI[i] = prezzi
            except Exception as e:
                st.error(f"Errore servizio esterno: {type(e).__name__}")
    if r := st.session_state.get("ricetta_ai"):
        st.subheader(r["nome"]); st.write(r.get("descrizione", ""))
        st.caption("Controlla sempre allergeni e ingredienti: la ricetta è generata da un'AI. Quantità stimate: 1 confezione ogni 4 porzioni.")
        lista = {i: -(-porzioni // 4) for i in r["ingredienti"] if i not in dispensa}
        senza = [i for i in lista if not PREZZI.get(i)]
        if senza: st.info("Senza prezzo (esclusi dal totale): " + ", ".join(senza))
        spesa({i:n for i,n in lista.items() if i not in senza}, "ai")
        if r.get("passaggi"): guida([{"testo":p,"sec":0} for p in r["passaggi"]])

with t3:
    ing = st.selectbox("Prodotto", sorted(PREZZI))
    for n, p in sorted(PREZZI[ing].items(), key=lambda x: x[1]):
        st.markdown(f"**{n}** · {p:.2f} € · {unitario(ing, p)}")
    for n in db.NEGOZI:
        if n not in PREZZI[ing]: st.warning(f"Esaurito / non disponibile da {n}")
    if st.button("schede Open Food Facts"):
        schede = sv.schede_open_food_facts(ing, segreto("CONTACT_EMAIL", "contatto-non-configurato"))
        if not schede: st.info("Open Food Facts non disponibile o nessun risultato.")
        for nome, marca in schede or []:
            trovato, sim = abbina(nome)
            st.write(f"{nome} ({marca}) → {trovato or 'nessun abbinamento'} · similarità {sim:.2f}")
