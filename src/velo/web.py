"""Téléchargements HTTP : flux GBFS, catalogue des réseaux, géocodage."""

import json
import urllib.request


def telecharger(url: str) -> bytes:
    """Télécharge une adresse et renvoie son contenu brut."""
    # Certains serveurs refusent les requêtes sans User-Agent (erreur 403).
    requete = urllib.request.Request(url, headers={"User-Agent": "velo-projet-isen"})
    with urllib.request.urlopen(requete, timeout=10) as reponse:
        return reponse.read()


def telecharger_json(url: str) -> object:
    """Télécharge une adresse et renvoie son contenu JSON."""
    try:
        return json.loads(telecharger(url))
    except ValueError as erreur:
        raise ValueError(f"réponse invalide de {url}.") from erreur
