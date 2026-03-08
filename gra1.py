# -*- coding: utf-8 -*-
from flask import Flask, render_template, request, redirect
import json, os, time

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
    if ip not in db["portfele"]:
        db["portfele"][ip] = 1000
        save_db(db)

    # Filtruj wydarzenia, aby wyświetlać tylko aktywne
    aktywne_wydarzenia = [ev for ev in db["wydarzenia"] if ev.get("aktywne", False)]

    # Pobierz wszystkie zakończone mecze do "Ostatnie Wyniki" - posortowane po timestampie (najnowsze pierwsze)
    zakonczone_wydarzenia = sorted(
        [ev for ev in db["wydarzenia"] if ev.get("zakonczone", False)],
        key=lambda x: x.get("timestamp", 0),
        reverse=True
    )

    # Pobierz aktualny mecz lub ustaw na None
    aktualny_mecz = db.get("aktualny_mecz", None)

    # Pobierz zakłady użytkownika na aktywne i niezakończone mecze
    user_bets = []
    for ev in aktywne_wydarzenia:
        if not ev.get("zakonczone", False) and "zaklady" in ev:
            for bet in ev["zaklady"]:
                if bet["ip"] == ip:
                    user_bets.append({
                        "mecz": ev["tytul"],
                        "kandydat": bet["wybor"],
                        "stawka": bet["stawka"],
                        "status": None  # Mecz nie zakończony
                    })

    # Pobierz zakłady użytkownika na wszystkie mecze (łącznie z zakończonymi) - do wyświetlenia wyniku
    all_user_bets = []
    for ev in db["wydarzenia"]:
        if "zaklady" in ev:
            for bet in ev["zaklady"]:
                if bet["ip"] == ip:
                    status = None
                    if ev.get("zakonczone", False):
                        # Mecz zakończony - sprawdź czy wygrał czy przegrał
                        status = "wygrana" if bet["wybor"] == ev["wygrany"] else "przegrana"

                    all_user_bets.append({
                        "mecz": ev["tytul"],
                        "kandydat": bet["wybor"],
                        "stawka": bet["stawka"],
                        "status": status
                    })

    # Pobierz zakłady specjalne
    zaklady_specjalne = db.get("zaklady_specjalne", {})

    # Sprawdź które specjalne zakłady użytkownik już obstawił
    user_special_bets = {}
    for bet_type, bet_data in zaklady_specjalne.items():
        for bet in bet_data.get("zaklady", []):
            if bet["ip"] == ip:
                status = None
                if bet_data.get("zakonczone", False):
                    # Zakład specjalny zakończony - sprawdź wynik
                    if bet_data["typ"] == "person_choice":
                        status = "wygrana" if bet["wybor"] == bet_data["wygrany"] else "przegrana"
                    elif bet_data["typ"] == "number_guess":
                        # Dla number_guess sprawdzamy czy liczba użytkownika była najbliższa
                        try:
                            user_number = int(bet["wybor"])
                            winning_number = int(bet_data["wygrany"])
                            # Oblicz odległość od wybranej liczby
                            all_distances = []
                            for b in bet_data.get("zaklady", []):
                                try:
                                    all_distances.append(abs(int(b["wybor"]) - winning_number))
                                except:
                                    pass
                            if all_distances:
                                min_distance = min(all_distances)
                                user_distance = abs(user_number - winning_number)
                                status = "wygrana" if user_distance == min_distance else "przegrana"
                        except:
                            status = "przegrana"

                user_special_bets[bet_type] = {
                    "wybor": bet["wybor"],
                    "stawka": bet["stawka"],
                    "status": status
                }
                break

    return render_template('index.html', portfel=db["portfele"][ip], wydarzenia=aktywne_wydarzenia, zakonczone_wydarzenia=zakonczone_wydarzenia, aktualny_mecz=aktualny_mecz, all_user_bets=all_user_bets, zaklady_specjalne=zaklady_specjalne, user_special_bets=user_special_bets)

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

    # Sprawdź, czy użytkownik już obstawił ten mecz
    for ev in db["wydarzenia"]:
        if ev["id"] == ev_id:
            if "zaklady" in ev and any(z["ip"] == ip for z in ev["zaklady"]):
                return redirect('/')  # Użytkownik już obstawił ten mecz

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

@app.route('/bet_special', methods=['POST'])
def bet_special():
    db = load_db()
    ip = request.remote_addr
    try:
        bet_type = request.form.get('bet_type')
        wybor = request.form.get('wybor')
        kwota = int(request.form.get('kwota', 0))
    except:
        return redirect('/')

    zaklady_specjalne = db.get("zaklady_specjalne", {})

    if bet_type not in zaklady_specjalne:
        return redirect('/')

    # Sprawdź, czy użytkownik już obstawił ten typ zakładu
    bet_data = zaklady_specjalne[bet_type]
    if any(z["ip"] == ip for z in bet_data.get("zaklady", [])):
        return redirect('/')  # Użytkownik już obstawił ten typ

    # Sprawdź, czy zakład jest aktywny
    if not bet_data.get("aktywne", False):
        return redirect('/')

    # Sprawdź, czy wybór jest w opcjach (dla person_choice)
    if bet_data["typ"] == "person_choice":
        if wybor not in bet_data.get("opcje", []):
            return redirect('/')

    # Sprawdź czy użytkownik ma wystarczającą ilość żetonów
    user_balance = db["portfele"].get(ip, 0)
    if kwota <= 0 or kwota > user_balance:
        return redirect('/')

    # Odejmij żetony od użytkownika
    db["portfele"][ip] -= kwota

    # Dodaj zakład
    if "zaklady" not in bet_data:
        bet_data["zaklady"] = []

    bet_data["zaklady"].append({
        "ip": ip,
        "wybor": wybor,
        "stawka": kwota,
        "timestamp": None
    })

    save_db(db)
    return redirect('/')

@app.route('/admin')
def admin():
    db = load_db()
    wydarzenia = db["wydarzenia"]
    aktualny_mecz = db.get("aktualny_mecz", None)
    zaklady_specjalne = db.get("zaklady_specjalne", {})
    return render_template('admin.html', wydarzenia=wydarzenia, aktualny_mecz=aktualny_mecz, zaklady_specjalne=zaklady_specjalne)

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
        "zaklady": [],
        "aktywne": False  # Zakład jest nieaktywny domyślnie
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
            ev["aktywne"] = False
            ev["timestamp"] = int(time.time())  # Dodaj timestamp
            for z in ev.get("zaklady", []):
                if z["wybor"] == wygrany:
                    wygrana = int(z["stawka"] * z["kurs"])
                    aktualna_kasa = db["portfele"].get(z["ip"], 1000)
                    db["portfele"][z["ip"]] = aktualna_kasa + wygrana
            save_db(db)
    return redirect('/admin')

@app.route('/wynik_special/<bet_type>/<wygrany>', methods=['GET', 'POST'])
def wynik_special(bet_type, wygrany):
    db = load_db()
    zaklady_specjalne = db.get("zaklady_specjalne", {})

    if bet_type not in zaklady_specjalne:
        return redirect('/admin')

    bet_data = zaklady_specjalne[bet_type]

    # Dla number_guess pobierz wartość z formularza
    if request.method == 'POST':
        wygrany = request.form.get('wartosc', wygrany)

    if not bet_data.get("zakonczone", False):
        bet_data["zakonczone"] = True
        bet_data["aktywne"] = False
        bet_data["wygrany"] = wygrany
        bet_data["timestamp"] = int(time.time())  # Dodaj timestamp

        # Jeśli to number_guess, zapisz wartość
        if bet_data["typ"] == "number_guess":
            try:
                bet_data["wartosc"] = int(wygrany)
            except:
                bet_data["wartosc"] = wygrany

        # Oblicz kurs na podstawie typu zakładu
        if bet_data["typ"] == "person_choice":
            # Kurs = liczba opcji * 1.05
            num_options = len(bet_data.get("opcje", []))
            kurs = num_options * 1.05
        elif bet_data["typ"] == "number_guess":
            # Dla number_guess specjalny kurs - 3.5 dla głównego zakładu
            kurs = 3.5
        else:
            kurs = 1.0

        # Rozlicz zakłady
        for bet in bet_data.get("zaklady", []):
            if bet_data["typ"] == "person_choice":
                # Dla person_choice - dokładne dopasowanie
                if bet["wybor"] == wygrany:
                    wygrana = bet["stawka"] * kurs
                    aktualna_kasa = db["portfele"].get(bet["ip"], 1000)
                    db["portfele"][bet["ip"]] = aktualna_kasa + wygrana
            elif bet_data["typ"] == "number_guess":
                # Dla number_guess - liczba najbliższa wygrywa
                try:
                    user_number = int(bet["wybor"])
                    winning_number = int(wygrany)

                    # Znajdź wszystkie liczby i która jest najbliższa
                    all_bets = []
                    for b in bet_data.get("zaklady", []):
                        try:
                            all_bets.append({
                                "ip": b["ip"],
                                "number": int(b["wybor"]),
                                "stawka": b["stawka"],
                                "distance": abs(int(b["wybor"]) - winning_number)
                            })
                        except:
                            pass

                    if all_bets:
                        # Znajdź minimalną odległość
                        min_distance = min(b["distance"] for b in all_bets)
                        # Wszyscy gracze z minimalną odległością wygrywają
                        winners = [b for b in all_bets if b["distance"] == min_distance]

                        if any(w["ip"] == bet["ip"] for w in winners):
                            # Wygrana = stawka * 3.5
                            wygrana = bet["stawka"] * kurs
                            aktualna_kasa = db["portfele"].get(bet["ip"], 1000)
                            db["portfele"][bet["ip"]] = aktualna_kasa + wygrana
                except:
                    pass

        save_db(db)

    return redirect('/admin')

@app.route('/aktualny_mecz')
def aktualny_mecz():
    """Wyświetla aktualny mecz dla odwiedzających."""
    db = load_db()
    aktualny = db.get("aktualny_mecz", None)
    return render_template('index.html', aktualny_mecz=aktualny, portfel=db["portfele"].get(request.remote_addr, 1000))

@app.route('/ustaw_aktualny/<int:ev_id>', methods=['POST'])
def ustaw_aktualny(ev_id):
    """Ustawia aktualny mecz przez administratora i oznacza go jako aktywny."""
    db = load_db()
    for ev in db["wydarzenia"]:
        if ev["id"] == ev_id:
            db["aktualny_mecz"] = ev
            ev["aktywne"] = True  # Oznacz mecz jako aktywny
            save_db(db)
            break
    return redirect('/admin')

@app.route('/toggle_active/<int:ev_id>', methods=['POST'])
def toggle_active(ev_id):
    """Aktywuje/deaktywuje zwykły zakład. Zakończone nie mogą być zmieniane."""
    db = load_db()
    for ev in db["wydarzenia"]:
        if ev["id"] == ev_id and not ev["zakonczone"]:
            ev["aktywne"] = not ev.get("aktywne", False)
            save_db(db)
            break
    return redirect('/admin')

@app.route('/toggle_active_special/<bet_type>', methods=['POST'])
def toggle_active_special(bet_type):
    """Aktywuje/deaktywuje zakład specjalny. Zakończone nie mogą być zmieniane."""
    db = load_db()
    zaklady_specjalne = db.get("zaklady_specjalne", {})

    if bet_type in zaklady_specjalne:
        bet_data = zaklady_specjalne[bet_type]
        if not bet_data.get("zakonczone", False):
            bet_data["aktywne"] = not bet_data.get("aktywne", False)
            save_db(db)

    return redirect('/admin')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)