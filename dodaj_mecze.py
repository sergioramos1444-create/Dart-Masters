# -*- coding: utf-8 -*-
import requests
import random

# Lista zawodników i ich moc (1-5)
zawodnicy = [
    ("A.Littler", 3),
    ("Dart Vaver", 1),
    ("Captain 26", 4),
    ("Zdechły Lotka", 3),
    ("The Polish Falcon", 2),
    ("Czarna Lotka", 2),
    ("Gigi Double Trouble", 4),
    ("The Blind GM", 1),
    ("Triple Miss", 1)
]

# Adres URL endpointu do dodawania meczu
url = "http://127.0.0.1:5000/dodaj_mecz"

def oblicz_kursy(moc1, moc2):
    """Oblicza kursy na podstawie mocy zawodników z dodatkową losowością."""
    suma_mocy = moc1 + moc2
    bazowy_kurs1 = 3 - (2 * moc1 / suma_mocy)
    bazowy_kurs2 = 3 - (2 * moc2 / suma_mocy)

    # Dodanie losowości w zakresie -0.2 do +0.2
    kurs1 = round(bazowy_kurs1 + random.uniform(-0.2, 0.2), 2)
    kurs2 = round(bazowy_kurs2 + random.uniform(-0.2, 0.2), 2)

    # Zapewnienie, że kursy mieszczą się w zakresie 1.2-3
    kurs1 = max(1.2, min(3, kurs1))
    kurs2 = max(1.2, min(3, kurs2))

    return kurs1, kurs2

# Generowanie meczów w formule każdy z każdym
for i in range(len(zawodnicy)):
    for j in range(i + 1, len(zawodnicy)):
        zawodnik1, moc1 = zawodnicy[i]
        zawodnik2, moc2 = zawodnicy[j]

        # Obliczanie kursów
        kurs1, kurs2 = oblicz_kursy(moc1, moc2)

        # Opcje zakładów: wygrana zawodnika 1 lub zawodnika 2
        opcje = f"{zawodnik1}:{kurs1}, {zawodnik2}:{kurs2}"

        # Dane meczu
        dane = {
            "tytul": f"{zawodnik1} vs {zawodnik2}",
            "opcje": opcje
        }

        # Wysłanie żądania POST do serwera
        response = requests.post(url, data=dane)

        # Sprawdzenie odpowiedzi serwera
        if response.status_code == 200:
            print(f"Dodano mecz: {zawodnik1} vs {zawodnik2}")
        else:
            print(f"Błąd podczas dodawania meczu: {zawodnik1} vs {zawodnik2}")
