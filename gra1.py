# -*- coding: utf-8 -*-
from flask import Flask, render_template, request, redirect
import json, os

app = Flask(__name__)
DB_FILE = 'dane.json'

def load_db():
    if not os.path.exists(DB_FILE):
        d = {"wydarzenia": [], "portfele": {}}
        with open(DB_FILE, 'w', encoding='utf-8') as f: 
            json.dump(d, f)
        return d
    with open(DB_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_db(data):
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

@app.route('/')
def index():
    db = load_db()
    ip = request.remote_addr
    print('1.1')
    if ip not in db["portfele"]:
        db["portfele"][ip] = 1000
        print('1.2')
        save_db(db)
        print('2')
    print('3')
    return render_template('index.html', portfel=db["portfele"][ip], wydarzenia=db["wydarzenia"])

@app.route('/bet', methods=['POST'])
def bet():
    db = load_db()
    ip = request.remote_addr
    try:
        ev_id = int(request.form.get('ev_id'))
        kwota = int(request.form.get('kwota', 0))
        wybor = request.form.get('kandydat')
    except: 
        return redirect('/')

    if 0 < kwota <= db["portfele"].get(ip, 0):
        for ev in db["wydarzenia"]:
            if ev["id"] == ev_id and not ev["zakonczone"]:
                kurs = ev["opcje"].get(wybor, 1.0)
                db["portfele"][ip] -= kwota
                
                if "zaklady" not in ev:
                    ev["zaklady"] = []
                    
                ev["zaklady"].append({"ip": ip, "wybor": wybor, "stawka": kwota, "kurs": kurs})
                save_db(db)
                break
    return redirect('/')

@app.route('/admin')
def admin():
    return render_template('admin.html', wydarzenia=load_db()["wydarzenia"])

@app.route('/dodaj_mecz', methods=['POST'])
def dodaj_mecz():
    db = load_db()
    
    # Przerabiamy tekst np. "A:2.0, B:1.5" na slownik
    opcje_tekst = request.form.get('opcje', '')
    opcje_dict = {}
    if opcje_tekst:
        fragmenty = opcje_tekst.split(',')
        for frag in fragmenty:
            if ':' in frag:
                nazwa, kurs = frag.split(':')
                opcje_dict[nazwa.strip()] = float(kurs.strip())
                
    db["wydarzenia"].append({
        "id": len(db["wydarzenia"]),
        "tytul": request.form.get('tytul'),
        "opcje": opcje_dict,
        "zakonczone": False, 
        "wygrany": None, 
        "zaklady": []
    })
    save_db(db)
    return redirect('/admin')

@app.route('/wynik/<int:ev_id>/<wygrany>')
def wynik(ev_id, wygrany):
    db = load_db()
    for ev in db["wydarzenia"]:
        if ev["id"] == ev_id and not ev["zakonczone"]:
            ev["zakonczone"] = True
            ev["wygrany"] = wygrany
            for z in ev.get("zaklady", []):
                if z["wybor"] == wygrany:
                    wygrana = int(z["stawka"] * z["kurs"])
                    aktualna_kasa = db["portfele"].get(z["ip"], 1000)
                    db["portfele"][z["ip"]] = aktualna_kasa + wygrana
            save_db(db)
    return redirect('/admin')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)