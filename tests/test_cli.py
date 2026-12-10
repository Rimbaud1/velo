"""Tests des commandes, sans appel réseau."""

import json
import time
from urllib.error import URLError

from rich.console import Console

from velo.cli import main
from velo.config import charger_config, creer_config, dossier_reseau
from velo.dashboard import construire_dashboard, mettre_a_jour

DATE = 1_763_500_000


def preparer(stations: list[tuple[str, str]] | None = None):
    """Crée la configuration et, si demandé, un station_information.json."""
    creer_config()
    dossier = dossier_reseau(charger_config())
    dossier.mkdir(parents=True, exist_ok=True)
    if stations:
        contenu = {"data": {"stations": [{"station_id": i, "name": n} for i, n in stations]}}
        (dossier / "station_information.json").write_text(json.dumps(contenu), encoding="utf-8")
    return dossier


def etat(identifiant: str, velos: int, places: int, hors_service: bool = False) -> dict:
    return {"id": identifiant, "velos": velos, "places": places,
            "installee": not hors_service, "location": not hors_service,
            "retour": not hors_service, "reporte": 100}


def simuler_reseau(monkeypatch, etats: list[dict], date: int = DATE) -> None:
    monkeypatch.setattr("velo.cli.etat_des_stations", lambda url: (date, etats))


def test_init(capsys, monkeypatch) -> None:
    monkeypatch.setattr("velo.cli.telecharger_fichiers_gbfs", lambda url, dossier: 12)
    assert main(["init"]) == 0
    assert "OK (12 stations)" in capsys.readouterr().out
    assert main(["init"]) == 0
    assert "déjà présente" in capsys.readouterr().out

    # Sans réseau : simple avertissement, la configuration existe quand même.
    def panne(url, dossier):
        raise URLError("down")

    monkeypatch.setattr("velo.cli.telecharger_fichiers_gbfs", panne)
    assert main(["init", "--force"]) == 0
    assert "Avertissement" in capsys.readouterr().out


def test_erreurs_sans_trace(tmp_path, capsys, monkeypatch) -> None:
    chemin = tmp_path / ".config" / "velo" / "config.yaml"
    chemin.parent.mkdir(parents=True)
    chemin.write_text("alerts:\n  low_bikes: abc\n", encoding="utf-8")
    assert main(["status"]) == 1
    assert "alerts.low_bikes" in capsys.readouterr().out

    chemin.unlink()
    preparer()

    def lent(url):
        raise TimeoutError

    monkeypatch.setattr("velo.cli.etat_des_stations", lent)
    assert main(["status"]) == 1
    sortie = capsys.readouterr().out
    assert "trop de temps" in sortie
    assert "Traceback" not in sortie


def test_status(capsys, monkeypatch) -> None:
    preparer()
    simuler_reseau(monkeypatch, [etat("1", 1, 3), etat("2", 0, 0, hors_service=True)])
    assert main(["status"]) == 0
    sortie = capsys.readouterr().out
    assert "en service 1 / 2" in sortie
    assert "lancez velo refresh" in sortie  # station_information.json absent


def test_recherche_de_station(capsys) -> None:
    preparer([("43", "Gare Lille Flandres"), ("10", "République")])
    assert main(["station", "search", "republique"]) == 0
    assert "10" in capsys.readouterr().out
    assert main(["station", "search", "^GARE"]) == 0
    assert "43" in capsys.readouterr().out
    assert main(["station", "search", "zzz"]) == 1
    assert main(["station", "search", "("]) == 1  # regex invalide


def test_favoris(capsys, monkeypatch) -> None:
    preparer([("42", "Vauban"), ("43", "Gare Lille Flandres")])
    simuler_reseau(monkeypatch, [etat("42", 3, 17), etat("43", 0, 40)])
    assert main(["favorites"]) == 0
    assert "velo favorites add" in capsys.readouterr().out
    assert main(["favorites", "add", "43"]) == 0
    assert main(["favorites", "add", "43"]) == 1  # déjà en favori
    assert main(["favorites", "add", "99"]) == 1  # inconnue
    assert main(["favorites"]) == 0
    assert "vide" in capsys.readouterr().out
    assert main(["favorites", "remove", "43"]) == 0
    assert main(["favorites", "remove", "43"]) == 1  # plus en favori


def test_alertes(capsys, monkeypatch) -> None:
    preparer([("5", "Cormontaigne"), ("6", "Gambetta"), ("18", "Rihour")])
    simuler_reseau(
        monkeypatch, [etat("5", 0, 0, hors_service=True), etat("6", 1, 4), etat("18", 9, 0)]
    )
    assert main(["alerts", "--low-bikes", "1"]) == 0
    sortie = capsys.readouterr().out
    assert "Hors service (1) : 5 Cormontaigne" in sortie
    assert "Vide ou presque (1) : 6 Gambetta (1 vélo)" in sortie
    assert "Pleine ou presque (1) : 18 Rihour (0 place)" in sortie


def test_collect_une_fois_sans_doublon(capsys, monkeypatch) -> None:
    dossier = preparer()
    simuler_reseau(monkeypatch, [etat("42", 3, 17)])
    assert main(["collect", "--once"]) == 0
    assert main(["collect", "--once"]) == 0  # même last_updated
    assert "inchangé" in capsys.readouterr().out
    lignes = next((dossier / "history").glob("*.csv")).read_text(encoding="utf-8").splitlines()
    assert len(lignes) == 2  # en-tête + une station
    assert main(["collect", "--interval", "10", "--once"]) == 1  # minimum 60 s


def test_collect_continue_apres_une_erreur_reseau(capsys, monkeypatch) -> None:
    preparer()
    horloge = {"t": 0.0}
    monkeypatch.setattr(time, "monotonic", lambda: horloge["t"])
    monkeypatch.setattr("velo.cli.time.sleep", lambda s: horloge.update(t=horloge["t"] + s))
    appels = {"n": 0}

    def reseau(url):
        appels["n"] += 1
        if appels["n"] == 1:
            raise URLError("down")
        return DATE + appels["n"], [etat("1", 1, 1)]

    monkeypatch.setattr("velo.cli.etat_des_stations", reseau)
    assert main(["collect", "--interval", "60", "--duration", "3m"]) == 0
    assert "Collecte terminée : 2 relevés" in capsys.readouterr().out


def test_history_et_query(capsys, monkeypatch) -> None:
    preparer()
    assert main(["history"]) == 0
    assert "velo collect" in capsys.readouterr().out
    assert main(["query", "--metric", "avg_bikes"]) == 1

    simuler_reseau(monkeypatch, [etat("61", 0, 2), etat("12", 4, 0)])
    assert main(["collect", "--once"]) == 0
    capsys.readouterr()
    argv = ["query", "--metric", "empty_rate", "--by", "station", "--top", "1"]
    assert main(argv) == 0
    sortie = capsys.readouterr().out
    assert "Données : périodes 1 - 1 relevé" in sortie
    assert "61 ?" in sortie
    assert "12 ?" not in sortie


def test_dashboard(monkeypatch) -> None:
    memo = {"etats": [etat("1", 2, 5)], "date": DATE, "precedent": {}, "erreur": None}
    monkeypatch.setattr("velo.dashboard.etat_des_stations", lambda url: (DATE, [etat("1", 4, 3)]))
    mettre_a_jour("http://x/gbfs.json", memo)

    def panne(url):
        raise URLError("down")

    monkeypatch.setattr("velo.dashboard.etat_des_stations", panne)
    mettre_a_jour("http://x/gbfs.json", memo)
    ecran = construire_dashboard("V'Lille", 60, memo, ["1"], {"1": "Gare"}, 2, 2)
    console = Console(width=120, color_system=None)
    with console.capture() as capture:
        console.print(ecran)
    texte = capture.get()
    assert "dernières données conservées" in texte
    assert "mise à jour dans 60 s" in texte
    assert "4 ▲2" in texte and "3 ▼2" in texte
    assert "1 / 1" in texte


def faux_telechargement(url: str, dossier) -> int:
    dossier.mkdir(parents=True, exist_ok=True)
    contenu = {"data": {"stations": [{"station_id": "1", "name": f"Station de {url}"}]}}
    (dossier / "station_information.json").write_text(json.dumps(contenu), encoding="utf-8")
    return 1


def test_plusieurs_reseaux(capsys, monkeypatch) -> None:
    preparer()
    monkeypatch.setattr("velo.cli.telecharger_fichiers_gbfs", faux_telechargement)
    assert main(["network", "add", "Vélo'v", "https://lyon/gbfs.json"]) == 0
    assert main(["network", "add", "velov", "https://autre/gbfs.json"]) == 1  # existe déjà
    # Chaque réseau a son dossier et ses favoris.
    assert main(["station", "list", "--network", "velov"]) == 0
    assert "Station de https://lyon" in capsys.readouterr().out
    assert main(["favorites", "--network", "velov", "add", "1"]) == 0
    assert main(["status", "--network", "paris"]) == 1
    assert "réseau inconnu" in capsys.readouterr().out

    assert main(["network", "default", "velov"]) == 0
    assert main(["network", "remove", "velov"]) == 1  # réseau par défaut
    assert main(["network", "remove", "vlille"]) == 0
    assert charger_config()["networks"] == []

    # Depuis le catalogue, sans donner l'URL.
    catalogue = [{"id": "Paris", "nom": "Vélib' Metropole", "ville": "Paris", "pays": "FR",
                  "url": "https://velib/gbfs.json", "authentification": False}]
    monkeypatch.setattr("velo.cli.telecharger_catalogue", lambda url: catalogue)
    assert main(["network", "add", "Paris"]) == 0
    assert charger_config()["networks"][0]["gbfs_url"] == "https://velib/gbfs.json"


def test_refresh_continue_si_un_reseau_echoue(capsys, monkeypatch) -> None:
    preparer()
    monkeypatch.setattr("velo.cli.telecharger_fichiers_gbfs", faux_telechargement)
    assert main(["network", "add", "Lyon", "https://lyon/gbfs.json"]) == 0

    def moitie(url: str, dossier) -> int:
        if "lyon" in url:
            raise URLError("down")
        return 5

    monkeypatch.setattr("velo.cli.telecharger_fichiers_gbfs", moitie)
    assert main(["refresh"]) == 1
    sortie = capsys.readouterr().out
    assert "V'Lille mis à jour" in sortie
    assert "Lyon n'a pas pu" in sortie


def test_go(capsys, monkeypatch) -> None:
    dossier = preparer()
    stations = [
        {"station_id": "1", "name": "Flandres", "lat": 50.6365, "lon": 3.0700},
        {"station_id": "2", "name": "Europe", "lat": 50.6390, "lon": 3.0750},
        {"station_id": "3", "name": "Citadelle", "lat": 50.6400, "lon": 3.0450},
    ]
    (dossier / "station_information.json").write_text(
        json.dumps({"data": {"stations": stations}}), encoding="utf-8"
    )
    points = {
        "gare": {"lat": 50.6366, "lon": 3.0701, "nom": "gare"},
        "citadelle": {"lat": 50.6401, "lon": 3.0451, "nom": "citadelle"},
    }
    monkeypatch.setattr("velo.cli.geocoder", lambda url, adresse, zone: points[adresse])
    simuler_reseau(monkeypatch, [etat("1", 0, 10), etat("2", 4, 3), etat("3", 2, 8)])
    assert main(["go", "gare", "citadelle"]) == 0
    sortie = capsys.readouterr().out
    assert "2 Europe (4 vélos)" in sortie
    assert "3 Citadelle (8 places)" in sortie
    assert "Flandres est plus proche" in sortie
