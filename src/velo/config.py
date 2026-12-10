"""Configuration de ``velo`` : création, lecture et écriture de ``config.yaml``."""

import re
from pathlib import Path

import yaml

from velo.stations import sans_accents

CHEMIN_CONFIG = Path.home() / ".config" / "velo" / "config.yaml"

NIVEAUX = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


def config_par_defaut() -> dict:
    """Renvoie la configuration par défaut (réseau V'Lille)."""
    return {
        # Réseau par défaut, utilisé quand on ne donne pas --network.
        "network": {
            "name": "V'Lille",
            "gbfs_url": "https://media.ilevia.fr/opendata/gbfs.json",
        },
        # Autres réseaux, ajoutés avec velo network add.
        "networks": [],
        "data": {"folder": str(Path.home() / ".local" / "share" / "velo")},
        "refresh": {"max_age_days": 7},
        "collect": {"interval_seconds": 120},
        "alerts": {"low_bikes": 2, "low_docks": 2},
        "dashboard": {"refresh_seconds": 60},
        "logging": {"level": "INFO"},
        # Catalogue officiel des réseaux GBFS (velo network search).
        "catalog": {"url": "https://raw.githubusercontent.com/MobilityData/gbfs/master/systems.csv"},
        # velo go : recherche d'adresse et lien vers la carte.
        "go": {
            "geocoding_url": "https://nominatim.openstreetmap.org/search",
            "map_url": "https://www.openstreetmap.org/directions"
            "?engine=fossgis_osrm_bike&route={depart};{arrivee}",
        },
    }


def ecrire_config(config: dict) -> None:
    """Enregistre la configuration dans ``config.yaml``."""
    CHEMIN_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    texte = yaml.safe_dump(config, allow_unicode=True, sort_keys=False)
    CHEMIN_CONFIG.write_text(texte, encoding="utf-8")


def creer_config(force: bool = False) -> bool:
    """Écrit ``config.yaml`` avec les valeurs par défaut.

    Un fichier existant n'est remplacé qu'avec ``force=True``.
    Renvoie ``True`` si le fichier a été écrit.
    """
    if CHEMIN_CONFIG.exists() and not force:
        return False
    ecrire_config(config_par_defaut())
    return True


def _section(config: dict, nom: str) -> dict:
    """Vérifie qu'une section est bien un dictionnaire."""
    section = config.get(nom)
    if not isinstance(section, dict):
        raise ValueError(f"le réglage {nom} est invalide (attendu : une section).")
    return section


def _texte(section: str, cle: str, valeur: object) -> str:
    """Vérifie qu'un réglage est un texte non vide."""
    if not isinstance(valeur, str) or not valeur.strip():
        raise ValueError(f"le réglage {section}.{cle} est invalide (attendu : un texte).")
    return valeur


def _url(section: str, cle: str, valeur: object) -> str:
    """Vérifie qu'un réglage est une adresse http ou https."""
    if not _texte(section, cle, valeur).startswith(("http://", "https://")):
        raise ValueError(
            f"le réglage {section}.{cle} est invalide (attendu : une URL http ou https)."
        )
    return valeur


def _entier(section: str, cle: str, valeur: object, minimum: int) -> int:
    """Vérifie qu'un réglage est un entier supérieur ou égal à ``minimum``."""
    # bool est une sous-classe de int, on le refuse.
    if isinstance(valeur, bool) or not isinstance(valeur, int):
        raise ValueError(f"le réglage {section}.{cle} est invalide (attendu : un entier).")
    if valeur < minimum:
        raise ValueError(f"le réglage {section}.{cle} est invalide (minimum {minimum}).")
    return valeur


def _reseau(section: str, reseau: object) -> None:
    """Vérifie un réseau : un nom et l'URL de son gbfs.json."""
    if not isinstance(reseau, dict):
        raise ValueError(f"le réglage {section} est invalide (attendu : name et gbfs_url).")
    if not identifiant_reseau(_texte(section, "name", reseau.get("name"))):
        raise ValueError(f"le réglage {section}.name doit contenir une lettre ou un chiffre.")
    _url(section, "gbfs_url", reseau.get("gbfs_url"))


def valider_config(config: dict) -> dict:
    """Vérifie les types et les minimums. Le message cite le réglage fautif."""
    _reseau("network", config.get("network"))
    autres = config.get("networks")
    if not isinstance(autres, list):
        raise ValueError("le réglage networks est invalide (attendu : une liste).")
    for reseau in autres:
        _reseau("networks", reseau)
    identifiants = [identifiant_reseau(r["name"]) for r in tous_les_reseaux(config)]
    if len(identifiants) != len(set(identifiants)):
        raise ValueError("le réglage networks est invalide (deux réseaux ont le même nom).")

    _texte("data", "folder", _section(config, "data").get("folder"))
    _entier("refresh", "max_age_days", _section(config, "refresh").get("max_age_days"), 1)
    collect = _section(config, "collect")
    _entier("collect", "interval_seconds", collect.get("interval_seconds"), 60)
    alertes = _section(config, "alerts")
    _entier("alerts", "low_bikes", alertes.get("low_bikes"), 0)
    _entier("alerts", "low_docks", alertes.get("low_docks"), 0)
    dashboard = _section(config, "dashboard")
    _entier("dashboard", "refresh_seconds", dashboard.get("refresh_seconds"), 60)
    _url("catalog", "url", _section(config, "catalog").get("url"))
    go = _section(config, "go")
    _url("go", "geocoding_url", go.get("geocoding_url"))
    _url("go", "map_url", go.get("map_url"))

    logs = _section(config, "logging")
    niveau = logs.get("level")
    if not isinstance(niveau, str) or niveau.upper() not in NIVEAUX:
        raise ValueError(
            "le réglage logging.level est invalide (DEBUG, INFO, WARNING, ERROR ou CRITICAL)."
        )
    logs["level"] = niveau.upper()
    return config


def charger_config() -> dict:
    """Lit ``config.yaml`` ; un réglage absent prend sa valeur par défaut.

    Lève ``ValueError`` si le fichier est invalide. Le message nomme le réglage.
    """
    config = config_par_defaut()
    if not CHEMIN_CONFIG.exists():
        return valider_config(config)

    try:
        contenu = yaml.safe_load(CHEMIN_CONFIG.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as erreur:
        raise ValueError(f"{CHEMIN_CONFIG} n'est pas un fichier YAML valide.") from erreur
    if not isinstance(contenu, dict):
        raise ValueError(f"{CHEMIN_CONFIG} doit contenir des sections (network, alerts...).")

    for section, reglages in contenu.items():
        if reglages is None:
            # Section vide dans le fichier (par exemple "alerts:") : valeurs par défaut.
            continue
        if section == "networks":
            config["networks"] = reglages
        elif isinstance(reglages, dict) and isinstance(config.get(section, {}), dict):
            config.setdefault(section, {}).update(reglages)
        else:
            raise ValueError(f"le réglage {section} est invalide (attendu : une section).")
    return valider_config(config)


def identifiant_reseau(nom: str) -> str:
    """Nom court d'un réseau, sans accent ni espace : "V'Lille" donne "vlille"."""
    return re.sub(r"[^a-z0-9]", "", sans_accents(nom).lower())


def tous_les_reseaux(config: dict) -> list[dict]:
    """Renvoie tous les réseaux connus, le réseau par défaut en premier."""
    return [config["network"], *config["networks"]]


def trouver_reseau(config: dict, nom: str) -> dict:
    """Renvoie le réseau dont le nom correspond à ``nom`` (casse et accents ignorés)."""
    cherche = identifiant_reseau(nom)
    for reseau in tous_les_reseaux(config):
        if identifiant_reseau(reseau["name"]) == cherche:
            return reseau
    connus = ", ".join(identifiant_reseau(r["name"]) for r in tous_les_reseaux(config))
    raise ValueError(f"réseau inconnu : {nom} (réseaux connus : {connus}).")


def dossier_reseau(config: dict) -> Path:
    """Renvoie le dossier du réseau courant, par exemple ``<dossier de données>/vlille``."""
    return Path(config["data"]["folder"]) / identifiant_reseau(config["network"]["name"])
