"""Stations favorites, enregistrées dans ``<dossier du réseau>/favorites.json``."""

import json
from pathlib import Path

MAX_FAVORIS = 10


def lire_favoris(dossier: Path) -> list[str]:
    """Renvoie la liste des identifiants favoris (vide s'il n'y en a pas encore)."""
    chemin = dossier / "favorites.json"
    if not chemin.exists():
        return []
    try:
        contenu = json.loads(chemin.read_text(encoding="utf-8"))
    except json.JSONDecodeError as erreur:
        raise ValueError(f"le fichier de favoris {chemin} est illisible.") from erreur
    if not isinstance(contenu, list) or not all(isinstance(item, str) for item in contenu):
        raise ValueError(f"le fichier de favoris {chemin} est invalide.")
    return contenu


def ecrire_favoris(dossier: Path, favoris: list[str]) -> None:
    """Enregistre la liste des identifiants favoris."""
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "favorites.json").write_text(json.dumps(favoris), encoding="utf-8")


def ajouter_favori(dossier: Path, station_id: str, ids_existants: set[str]) -> None:
    """Ajoute une station aux favoris ; lève ``ValueError`` si c'est impossible."""
    favoris = lire_favoris(dossier)
    if station_id not in ids_existants:
        raise ValueError(f"la station {station_id} n'existe pas (voir velo station search).")
    if station_id in favoris:
        raise ValueError(f"la station {station_id} est déjà en favori.")
    if len(favoris) >= MAX_FAVORIS:
        raise ValueError(f"{MAX_FAVORIS} favoris maximum, retirez-en un (velo favorites remove).")
    favoris.append(station_id)
    ecrire_favoris(dossier, favoris)


def retirer_favori(dossier: Path, station_id: str) -> None:
    """Retire une station des favoris ; lève ``ValueError`` si elle n'y est pas."""
    favoris = lire_favoris(dossier)
    if station_id not in favoris:
        raise ValueError(f"la station {station_id} n'est pas dans les favoris.")
    favoris.remove(station_id)
    ecrire_favoris(dossier, favoris)
