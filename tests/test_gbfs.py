"""Tests de lecture GBFS, avec l'API simulée."""

import pytest

from velo.gbfs import analyser_stations, etat_des_stations, urls_des_fichiers


def station_brute(**kwargs: object) -> dict:
    base = {
        "station_id": "1",
        "num_bikes_available": 2,
        "num_docks_available": 3,
        "is_installed": True,
        "is_renting": True,
        "is_returning": True,
        "last_reported": 90,
    }
    base.update(kwargs)
    return base


def simuler(monkeypatch, status: dict, gbfs: dict | None = None) -> None:
    """Simule gbfs.json (liste des fichiers) puis station_status."""
    gbfs = gbfs or {"data": {"fr": {"feeds": [{"name": "station_status", "url": "http://x/s"}]}}}
    monkeypatch.setattr(
        "velo.gbfs.requete_gbfs", lambda url: gbfs if url.endswith("gbfs.json") else status
    )


def test_liste_des_fichiers(monkeypatch: pytest.MonkeyPatch) -> None:
    # GBFS 2.x : une liste par langue, on préfère le français.
    deux_langues = {
        "data": {
            "en": {"feeds": [{"name": "station_status", "url": "http://en"}]},
            "fr": {"feeds": [{"name": "station_status", "url": "http://fr"}]},
        }
    }
    monkeypatch.setattr("velo.gbfs.requete_gbfs", lambda url: deux_langues)
    assert urls_des_fichiers("http://x/gbfs.json")["station_status"] == "http://fr"
    # GBFS 3.0 : la liste est directement dans data.
    v3 = {"data": {"feeds": [{"name": "station_status", "url": "http://v3"}]}}
    monkeypatch.setattr("velo.gbfs.requete_gbfs", lambda url: v3)
    assert urls_des_fichiers("http://x/gbfs.json")["station_status"] == "http://v3"


def test_une_station_illisible_est_ignoree(monkeypatch: pytest.MonkeyPatch) -> None:
    status = {
        "last_updated": 100,
        "data": {"stations": [station_brute(), {"station_id": "2", "num_bikes_available": "x"}]},
    }
    simuler(monkeypatch, status)
    date, etats = etat_des_stations("http://x/gbfs.json")
    assert date == 100
    assert [etat["id"] for etat in etats] == ["1"]


def test_gbfs_1(monkeypatch: pytest.MonkeyPatch) -> None:
    # Identifiant numérique, booléens 0/1, last_updated absent.
    status = {
        "data": {
            "stations": [
                station_brute(station_id=5, is_renting=0, is_returning=0, last_reported=150),
                station_brute(last_reported=120),
            ]
        }
    }
    simuler(monkeypatch, status)
    date, etats = etat_des_stations("http://x/gbfs.json")
    assert date == 150
    assert etats[0]["id"] == "5"
    assert etats[0]["location"] is False


def test_gbfs_3(monkeypatch: pytest.MonkeyPatch) -> None:
    # Dates en texte, num_vehicles_available, noms traduits.
    brute = station_brute(last_reported="2026-12-06T22:49:51Z")
    brute["num_vehicles_available"] = brute.pop("num_bikes_available")
    status = {"last_updated": "2026-12-06T22:51:23Z", "data": {"stations": [brute]}}
    simuler(monkeypatch, status)
    date, etats = etat_des_stations("http://x/gbfs.json")
    assert date == 1796597483
    assert etats[0]["velos"] == 2

    noms = [{"text": "Gran Via", "language": "ca"}, {"text": "Grande Voie", "language": "fr"}]
    stations = analyser_stations({"data": {"stations": [{"station_id": "1", "name": noms}]}})
    assert stations[0]["nom"] == "Grande Voie"
