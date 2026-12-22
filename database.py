"""Database SQLite locale: listino, formati e ricette."""
import json, sqlite3
from pathlib import Path

DB = Path(__file__).with_name("spesa.db")
NEGOZI = {"Famila": {"indirizzo": "Via Re David", "distanza_m": 350},
          "Conad": {"indirizzo": "Via Amendola", "distanza_m": 600},
          "MD": {"indirizzo": "Via Oberdan", "distanza_m": 1200}}
# ingrediente: (emoji, formato, unità, Famila, Conad, MD)  None = esaurito
# I formati sono ipotesi da verificare a scaffale.
LISTINO = {
 "pasta":("🍝",500,"g",.85,.95,.65), "olio":("🫒",1000,"ml",5.4,5.9,4.8),
 "pomodoro":("🍅",700,"g",1.1,1.25,.9), "latte":("🥛",1000,"ml",1.3,1.4,1.1),
 "uova":("🥚",6,"pz",2.1,2.3,1.8), "pane":("🍞",500,"g",1.5,1.6,1.2),
 "farina":("🌾",1000,"g",.9,1.05,.7), "zucchero":("🍬",1000,"g",1.2,1.3,.95),
 "burro":("🧈",250,"g",2.3,2.5,1.9), "patate":("🥔",1500,"g",1.8,1.99,1.49),
 "cipolla":("🧅",1000,"g",1.1,1.2,.89), "tonno":("🐟",240,"g",2.6,2.9,None),
 "riso":("🍚",1000,"g",1.7,1.85,1.4), "parmigiano":("🧀",200,"g",3.9,4.2,None)}

def _r(cat, tempo, veg, vegana, allergeni, dosi, passi):
    return dict(categoria=cat, tempo=tempo, vegetariana=veg, vegana=vegana, allergeni=allergeni,
                dosi=dosi, passi=[{"testo": t, "sec": s} for t, s in passi])

# dosi per 1 porzione
RICETTE = {
 "Pasta al pomodoro": _r("Primo",20,True,True,["glutine"],{"pasta":90,"pomodoro":120,"olio":10},[
   ("Porta a ebollizione l'acqua salata.",480),("Scalda olio e pomodoro in padella.",480),("Cuoci la pasta.",600),("Scola e manteca nel sugo.",60)]),
 "Pasta al tonno": _r("Primo",20,False,False,["glutine","pesce"],{"pasta":90,"tonno":60,"pomodoro":100,"olio":8},[
   ("Porta a ebollizione l'acqua salata.",480),("Cuoci pomodoro e olio, poi unisci il tonno.",420),("Cuoci la pasta.",600),("Scola e condisci.",0)]),
 "Risotto al parmigiano": _r("Primo",30,True,False,["lattosio"],{"riso":80,"burro":15,"parmigiano":25,"cipolla":40},[
   ("Trita la cipolla e falla appassire in metà burro.",300),("Tosta il riso.",120),("Cuoci aggiungendo acqua calda salata poco alla volta.",1020),("Manteca con burro e parmigiano e lascia riposare.",120)]),
 "Frittata di patate": _r("Secondo",30,True,False,["uova"],{"uova":2,"patate":150,"cipolla":40,"olio":10},[
   ("Taglia sottili patate e cipolla.",0),("Cuocile in padella coperta.",900),("Unisci le uova sbattute e cuoci il primo lato.",360),("Gira e completa la cottura.",240)]),
 "Pane e frittata": _r("Secondo",15,True,False,["glutine","uova"],{"uova":2,"pane":100,"olio":8},[
   ("Sbatti le uova con un pizzico di sale.",0),("Cuoci il primo lato.",240),("Gira e cuoci ancora.",120),("Farcisci il pane.",0)]),
 "Riso e tonno": _r("Secondo",20,False,False,["pesce"],{"riso":80,"tonno":80,"olio":8},[
   ("Porta a ebollizione l'acqua salata.",480),("Cuoci il riso.",720),("Scola e condisci con tonno e olio.",0)]),
 "Riso, patate e cipolla": _r("Primo",30,True,True,[],{"riso":80,"patate":120,"cipolla":40,"olio":10},[
   ("Fai appassire la cipolla nell'olio.",300),("Aggiungi le patate a cubetti e acqua salata.",420),("Unisci il riso e cuoci.",900)]),
 "Pancake": _r("Dolce",25,True,False,["glutine","uova","lattosio"],{"farina":50,"uova":.5,"latte":80,"zucchero":10,"burro":8},[
   ("Mescola tutti gli ingredienti con il burro fuso.",0),("Fai riposare la pastella.",600),("Cuoci il primo lato di ogni pancake.",90),("Gira e cuoci.",60)])}

def init():
    with sqlite3.connect(DB) as c:
        c.execute("CREATE TABLE IF NOT EXISTS prodotti(ingrediente TEXT, negozio TEXT, prezzo REAL, formato REAL, unita TEXT, emoji TEXT, PRIMARY KEY(ingrediente,negozio))")
        c.execute("CREATE TABLE IF NOT EXISTS ricette(nome TEXT PRIMARY KEY, dati TEXT)")
        for ing,(e,f,u,*p) in LISTINO.items():
            for neg,pr in zip(NEGOZI,p):
                c.execute("INSERT OR REPLACE INTO prodotti VALUES(?,?,?,?,?,?)",(ing,neg,pr,f,u,e))
        c.executemany("INSERT OR REPLACE INTO ricette VALUES(?,?)",[(n,json.dumps(r)) for n,r in RICETTE.items()])

def carica():
    """Ritorna (prezzi, info, ricette)."""
    init()
    prezzi, info = {}, {}
    with sqlite3.connect(DB) as c:
        for i,n,p,f,u,e in c.execute("SELECT * FROM prodotti"):
            info[i]=(e,f,u)
            prezzi.setdefault(i,{})
            if p is not None: prezzi[i][n]=p
        ric={n:json.loads(d) for n,d in c.execute("SELECT * FROM ricette")}
    return prezzi, info, ric
