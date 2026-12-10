"""Tests des calculs de velo go (sans appel réseau)."""

from velo.trajet import choisir_arrivee, choisir_depart, distance_m, minutes, stations_proches


def etat(identifiant: str, velos: int, places: int, location: bool = True) -> dict:
    return {"id": identifiant, "velos": velos, "places": places, "installee": True,
            "location": location, "retour": True}


def test_distance_et_duree() -> None:
    # 0,01 degré de latitude fait environ 1,1 km.
    assert 1100 < distance_m(50.63, 3.06, 50.64, 3.06) < 1120
    assert minutes(1250, 5) == 15


def test_choix_des_stations() -> None:
    stations = [
        {"id": "1", "nom": "Près", "lat": 50.6300, "lon": 3.06},
        {"id": "2", "nom": "Moyen", "lat": 50.6350, "lon": 3.06},
        {"id": "3", "nom": "Loin", "lat": 50.6500, "lon": 3.06},
    ]
    # 1 est vide, 2 bloque la location : le départ est 3. L'arrivée est 1.
    etats = [etat("1", 0, 10), etat("2", 5, 5, location=False), etat("3", 2, 0)]
    proches = stations_proches(stations, etats, {"lat": 50.63, "lon": 3.06})
    assert choisir_depart(proches)["id"] == "3"
    assert choisir_arrivee(proches)["id"] == "1"
