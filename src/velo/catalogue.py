"""Catalogue officiel des réseaux GBFS (fichier systems.csv de MobilityData).

Il recense plus de 900 réseaux dans le monde. On peut y chercher un réseau,
puis l'ajouter sans connaître l'adresse de son gbfs.json.
"""

import csv
import io
import re

from velo.config import identifiant_reseau
from velo.stations import sans_accents
from velo.web import telecharger


def telecharger_catalogue(url: str) -> list[dict]:
    """Télécharge le catalogue et renvoie un réseau par ligne."""
    try:
        texte = telecharger(url).decode("utf-8-sig")
    except UnicodeDecodeError as erreur:
        raise ValueError("le catalogue des réseaux est illisible.") from erreur
    return lire_catalogue(texte)


def lire_catalogue(texte: str) -> list[dict]:
    """Lit le contenu CSV du catalogue. Les lignes incomplètes sont ignorées."""
    reseaux = []
    for ligne in csv.DictReader(io.StringIO(texte)):
        nom = (ligne.get("Name") or "").strip()
        url = (ligne.get("Auto-Discovery URL") or "").strip()
        if not nom or not url.startswith(("http://", "https://")):
            continue
        reseaux.append(
            {
                "id": (ligne.get("System ID") or "").strip(),
                "nom": nom,
                "ville": (ligne.get("Location") or "").strip(),
                "pays": (ligne.get("Country Code") or "").strip(),
                "url": url,
                # Certains réseaux demandent une clé d'accès : on ne les gère pas.
                "authentification": bool((ligne.get("Authentication Type") or "").strip()),
            }
        )
    if not reseaux:
        raise ValueError("le catalogue des réseaux est vide ou invalide.")
    return reseaux


def chercher(reseaux: list[dict], texte: str) -> list[dict]:
    """Cherche une expression régulière dans le nom, la ville, le pays ou l'identifiant."""
    motif = re.compile(sans_accents(texte), re.IGNORECASE)
    trouves = []
    for reseau in reseaux:
        champs = f"{reseau['nom']} {reseau['ville']} {reseau['pays']} {reseau['id']}"
        if motif.search(sans_accents(champs)):
            trouves.append(reseau)
    return trouves


def trouver(reseaux: list[dict], nom: str) -> dict:
    """Renvoie le réseau dont l'identifiant ou le nom correspond exactement à ``nom``."""
    cherche = identifiant_reseau(nom)
    trouves = [
        r
        for r in reseaux
        if cherche in (identifiant_reseau(r["id"]), identifiant_reseau(r["nom"]))
    ]
    if not trouves:
        raise ValueError(f"{nom} n'est pas dans le catalogue (voir velo network search).")
    if len(trouves) > 1:
        raise ValueError(f"plusieurs réseaux s'appellent {nom}, donnez l'URL de son gbfs.json.")
    if trouves[0]["authentification"]:
        raise ValueError(f"le réseau {nom} demande une clé d'accès, il n'est pas pris en charge.")
    return trouves[0]
