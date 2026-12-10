"""Tableau de bord de ``velo dashboard``.

L'écran réutilise les fonctions d'affichage de status, favorites et alerts
(module ``affichage``) : il efface le terminal et les rappelle à chaque mise à jour.
"""

import os
import time
from pathlib import Path
from urllib.error import URLError

from velo.affichage import afficher_alertes, afficher_favoris, afficher_status
from velo.favoris import lire_favoris
from velo.gbfs import etat_des_stations
from velo.journal import LOG


def mettre_a_jour(url: str, memo: dict) -> None:
    """Interroge le réseau. En cas d'erreur, conserve le dernier état connu."""
    try:
        date, etats = etat_des_stations(url)
    except (URLError, TimeoutError, OSError, ValueError) as erreur:
        LOG.warning("tableau de bord : %s", erreur)
        if memo["etats"] is None:
            memo["erreur"] = "erreur réseau, aucune donnée pour l'instant"
        else:
            memo["erreur"] = "erreur réseau, dernières données conservées"
        return
    # On garde l'état précédent pour afficher l'évolution des favoris.
    memo["precedent"] = {etat["id"]: etat for etat in memo["etats"] or []}
    memo["etats"] = etats
    memo["date"] = date
    memo["erreur"] = None


def afficher_ecran(config: dict, memo: dict, favoris: list[str], noms: dict[str, str]) -> None:
    """Affiche le réseau, les favoris et les alertes."""
    if memo["erreur"]:
        print(f"Avertissement : {memo['erreur']}.")
        print()
    if memo["etats"] is None:
        return
    afficher_status(config["network"]["name"], memo["date"], memo["etats"])
    print()
    print("Favoris")
    if favoris:
        afficher_favoris(favoris, memo["etats"], noms, memo["precedent"])
    else:
        print("Aucun favori (velo favorites add <id>).")
    print()
    print("Alertes")
    afficher_alertes(
        memo["etats"], noms, config["alerts"]["low_bikes"], config["alerts"]["low_docks"]
    )
    print()


def effacer_ecran() -> None:
    """Efface le terminal (cls sous Windows, clear sous Linux)."""
    os.system("cls" if os.name == "nt" else "clear")


def lancer_dashboard(config: dict, intervalle: int, dossier: Path, noms: dict[str, str]) -> None:
    """Affiche le tableau de bord et le met à jour toutes les ``intervalle`` secondes."""
    memo: dict = {"etats": None, "date": None, "precedent": {}, "erreur": None}
    while True:
        mettre_a_jour(config["network"]["gbfs_url"], memo)
        effacer_ecran()
        afficher_ecran(config, memo, lire_favoris(dossier), noms)
        # Compte à rebours sur la dernière ligne, réécrite chaque seconde.
        for reste in range(intervalle, 0, -1):
            texte = f"\rProchaine mise à jour dans {reste} s (Ctrl+C pour quitter)  "
            print(texte, end="", flush=True)
            time.sleep(1)
