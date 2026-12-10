"""Lecture des flux GBFS.

Seul ``gbfs.json`` est connu à l'avance (son URL est dans la configuration).
Les autres fichiers sont découverts à partir de lui.

Le module accepte les principales versions de GBFS rencontrées sur les réseaux :
- 1.x : booléens écrits 0 ou 1, identifiants parfois numériques ;
- 2.x : le format de V'Lille ;
- 3.0 : dates en texte ISO 8601, noms traduits, ``num_vehicles_available``.
"""

import json
from datetime import datetime
from pathlib import Path

from velo.journal import LOG
from velo.web import telecharger_json

# Fichiers qui changent rarement, enregistrés par ``velo init`` et ``velo refresh``.
FICHIERS_GBFS = ["system_information", "station_information", "vehicle_types"]

# vehicle_types est facultatif dans GBFS : beaucoup de réseaux ne le publient pas.
FICHIERS_FACULTATIFS = ["vehicle_types"]


def requete_gbfs(url: str) -> dict:
    """Télécharge un fichier GBFS et renvoie son contenu JSON."""
    donnees = telecharger_json(url)
    if not isinstance(donnees, dict):
        raise ValueError(f"réponse invalide de {url}.")
    return donnees


def urls_des_fichiers(url_gbfs: str) -> dict[str, str]:
    """Renvoie l'URL de chaque fichier GBFS, à partir de gbfs.json."""
    gbfs = requete_gbfs(url_gbfs)
    try:
        data = gbfs["data"]
        if not isinstance(data, dict) or not data:
            raise TypeError
        if "feeds" in data:
            # GBFS 3.0 : la liste des fichiers est directement dans data.
            feeds = data["feeds"]
        else:
            # GBFS 1.x et 2.x : une liste par langue. On préfère le français.
            langue = "fr" if "fr" in data else next(iter(data))
            feeds = data[langue]["feeds"]
        urls: dict[str, str] = {}
        for fichier in feeds:
            nom = fichier["name"]
            url = fichier["url"]
            if not isinstance(nom, str) or not isinstance(url, str):
                raise TypeError
            urls[nom] = url
    except (KeyError, TypeError) as erreur:
        raise ValueError("le fichier gbfs.json est invalide.") from erreur
    return urls


def _entier(valeur: object, champ: str) -> int:
    """Vérifie un entier GBFS. ``bool`` est refusé (c'est un ``int`` en Python)."""
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 0:
        raise ValueError(f"champ GBFS {champ} invalide.")
    return valeur


def _booleen(valeur: object, champ: str) -> bool:
    """Vérifie un booléen GBFS (``true``/``false``, ou ``1``/``0`` en GBFS 1.x)."""
    if isinstance(valeur, bool):
        return valeur
    if valeur in (0, 1):
        return valeur == 1
    raise ValueError(f"champ GBFS {champ} invalide.")


def _date(valeur: object, champ: str) -> int:
    """Renvoie un timestamp Unix : entier (GBFS 1.x, 2.x) ou texte ISO 8601 (GBFS 3.0)."""
    if isinstance(valeur, str):
        try:
            return int(datetime.fromisoformat(valeur).timestamp())
        except ValueError as erreur:
            raise ValueError(f"champ GBFS {champ} invalide.") from erreur
    return _entier(valeur, champ)


def _identifiant(valeur: object) -> str:
    """Renvoie l'identifiant d'une station sous forme de texte."""
    if isinstance(valeur, str) and valeur.strip():
        return valeur.strip()
    if isinstance(valeur, int) and not isinstance(valeur, bool):
        # Certains réseaux (Vélib') écrivent l'identifiant comme un nombre.
        return str(valeur)
    raise ValueError("champ GBFS station_id invalide.")


def _nom(valeur: object) -> str:
    """Renvoie le nom d'une station. En GBFS 3.0, c'est une liste de traductions."""
    if isinstance(valeur, list):
        textes = {t.get("language"): t.get("text") for t in valeur if isinstance(t, dict)}
        valeur = textes.get("fr") or next(iter(textes.values()), None)
    if not isinstance(valeur, str) or not valeur.strip():
        raise ValueError("champ GBFS name invalide.")
    return valeur.strip()


def _coordonnee(valeur: object) -> float | None:
    """Renvoie une latitude ou une longitude, ou ``None`` si elle est absente."""
    if isinstance(valeur, int | float) and not isinstance(valeur, bool):
        return float(valeur)
    return None


def analyser_stations(donnees: dict) -> list[dict]:
    """Renvoie les stations d'un fichier ``station_information``.

    Chaque station contient ``id``, ``nom``, ``lat`` et ``lon``.
    """
    try:
        brutes = donnees["data"]["stations"]
    except (KeyError, TypeError) as erreur:
        raise ValueError("le fichier station_information est invalide.") from erreur
    if not isinstance(brutes, list):
        raise ValueError("le fichier station_information est invalide.")

    stations = []
    for station in brutes:
        try:
            stations.append(
                {
                    "id": _identifiant(station["station_id"]),
                    "nom": _nom(station["name"]),
                    "lat": _coordonnee(station.get("lat")),
                    "lon": _coordonnee(station.get("lon")),
                }
            )
        except (KeyError, TypeError, AttributeError, ValueError):
            LOG.info("station ignorée dans station_information")
    if not stations:
        raise ValueError("aucune station valide dans station_information.")
    return stations


def lire_json(dossier: Path, nom: str) -> dict:
    """Lit un fichier GBFS déjà téléchargé par ``velo init`` ou ``velo refresh``."""
    chemin = dossier / f"{nom}.json"
    if not chemin.is_file():
        raise ValueError(
            f"fichier {nom}.json introuvable dans {dossier}. Lancez velo init ou velo refresh."
        )
    try:
        donnees = json.loads(chemin.read_text(encoding="utf-8"))
    except json.JSONDecodeError as erreur:
        raise ValueError(f"{chemin} n'est pas un JSON valide.") from erreur
    if not isinstance(donnees, dict):
        raise ValueError(f"{chemin} est invalide.")
    return donnees


def lire_stations(dossier: Path) -> list[dict]:
    """Renvoie les stations enregistrées localement."""
    return analyser_stations(lire_json(dossier, "station_information"))


def _etat_station(station: dict) -> dict:
    """Renvoie l'état d'une station du flux ``station_status``."""
    # GBFS 3.0 a renommé num_bikes_available en num_vehicles_available.
    if "num_bikes_available" in station:
        velos = station["num_bikes_available"]
    else:
        velos = station["num_vehicles_available"]
    return {
        "id": _identifiant(station["station_id"]),
        "velos": _entier(velos, "num_bikes_available"),
        "places": _entier(station["num_docks_available"], "num_docks_available"),
        "installee": _booleen(station["is_installed"], "is_installed"),
        "location": _booleen(station["is_renting"], "is_renting"),
        "retour": _booleen(station["is_returning"], "is_returning"),
        "reporte": _date(station["last_reported"], "last_reported"),
    }


def etat_des_stations(url_gbfs: str) -> tuple[int, list[dict]]:
    """Renvoie la date des données (timestamp) et l'état de chaque station.

    Chaque état contient ``id``, ``velos``, ``places``, ``installee``,
    ``location``, ``retour`` et ``reporte`` (timestamp du dernier rapport).
    Une station illisible est ignorée. Si aucune n'est valide, lève ``ValueError``.
    """
    urls = urls_des_fichiers(url_gbfs)
    if "station_status" not in urls:
        raise ValueError("le flux GBFS ne fournit pas station_status.")
    donnees = requete_gbfs(urls["station_status"])
    try:
        brutes = donnees["data"]["stations"]
        if not isinstance(brutes, list):
            raise TypeError
    except (KeyError, TypeError) as erreur:
        raise ValueError("le flux station_status est invalide.") from erreur

    etats = []
    for station in brutes:
        try:
            etats.append(_etat_station(station))
        except (KeyError, TypeError, AttributeError, ValueError):
            LOG.info("station ignorée dans station_status")
    if not etats:
        raise ValueError("aucune station valide dans station_status.")

    if "last_updated" in donnees:
        try:
            date = _date(donnees["last_updated"], "last_updated")
        except ValueError as erreur:
            raise ValueError("le flux station_status est invalide (last_updated).") from erreur
    else:
        # Champ obligatoire, mais absent chez certains réseaux (Vélib') :
        # on prend le rapport de station le plus récent.
        date = max(etat["reporte"] for etat in etats)
    return date, etats


def telecharger_fichiers_gbfs(url_gbfs: str, dossier: Path) -> int:
    """Télécharge les fichiers qui changent rarement dans ``dossier``.

    Renvoie le nombre de stations du réseau.
    """
    urls = urls_des_fichiers(url_gbfs)
    dossier.mkdir(parents=True, exist_ok=True)
    nb_stations = 0
    for nom in FICHIERS_GBFS:
        if nom not in urls:
            if nom in FICHIERS_FACULTATIFS:
                LOG.info("le flux GBFS ne fournit pas %s (facultatif)", nom)
                continue
            raise ValueError(f"le flux GBFS ne fournit pas {nom}.")
        donnees = requete_gbfs(urls[nom])
        if not isinstance(donnees.get("data"), dict):
            raise ValueError(f"le fichier {nom} est invalide.")
        if nom == "station_information":
            nb_stations = len(analyser_stations(donnees))
        chemin = dossier / f"{nom}.json"
        chemin.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")
    LOG.info("fichiers GBFS enregistrés dans %s (%s stations)", dossier, nb_stations)
    return nb_stations
