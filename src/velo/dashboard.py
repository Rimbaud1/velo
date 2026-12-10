"""Tableau de bord de ``velo dashboard``.

L'écran réutilise les calculs de status, favorites et alerts
(``resume_reseau``, ``etat_en_texte``, ``calculer_alertes``).
"""

import time
from datetime import datetime
from pathlib import Path
from urllib.error import URLError

from rich import box
from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from velo.favoris import lire_favoris
from velo.gbfs import etat_des_stations
from velo.journal import LOG
from velo.stations import calculer_alertes, etat_en_texte, resume_reseau

# Nombre de stations montrées par type d'alerte (velo alerts montre tout).
MAX_ALERTES = 8

COULEUR_ETAT = {"vide": "red", "pleine": "yellow", "hors service": "bright_black"}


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


def evolution(valeur: int, avant: int | None) -> Text:
    """Renvoie la valeur suivie de sa variation : "4 ▲2" en vert, "3 ▼1" en rouge."""
    texte = Text(str(valeur))
    if avant is not None and valeur > avant:
        texte.append(f" ▲{valeur - avant}", style="green")
    elif avant is not None and valeur < avant:
        texte.append(f" ▼{avant - valeur}", style="red")
    return texte


def barre(pourcentage: int, largeur: int = 20) -> str:
    """Dessine une barre de remplissage : "████████░░░░░░░░░░░░"."""
    pleins = round(pourcentage * largeur / 100)
    return "█" * pleins + "░" * (largeur - pleins)


def entete(nom: str, date: int | None, reste: int, erreur: str | None) -> Text:
    """Première ligne : nom du réseau, date des données, prochaine mise à jour."""
    texte = Text()
    texte.append(f" {nom} ", style="bold white on blue")
    if date is None:
        texte.append("  pas encore de données", style="dim")
    else:
        moment = datetime.fromtimestamp(date).strftime("%d/%m/%Y à %H:%M")
        texte.append(f"  données du {moment}")
    texte.append(f"   prochaine mise à jour dans {reste} s", style="dim")
    if erreur:
        texte.append(f"\n ⚠ {erreur}", style="bold yellow")
    return texte


def carte(titre: str, valeur: str, detail: str, couleur: str) -> Panel:
    """Petite carte avec un grand chiffre."""
    contenu = Text(valeur, style=f"bold {couleur}")
    contenu.append(f"\n{detail}", style="dim")
    return Panel(contenu, title=titre, title_align="left", border_style=couleur)


def cartes_reseau(etats: list[dict]) -> Table:
    """Les chiffres de ``velo status`` sous forme de quatre cartes."""
    r = resume_reseau(etats)
    ligne = Table.grid(expand=True, padding=(0, 1))
    for _ in range(4):
        ligne.add_column(ratio=1)
    ligne.add_row(
        carte("Stations en service", f"{r['en_service']} / {r['total']}",
              f"hors service : {r['hors_service']}", "cyan"),
        carte("Vélos disponibles", str(r["velos"]), f"stations vides : {r['vides']}", "green"),
        carte("Places libres", str(r["places"]), f"stations pleines : {r['pleines']}", "blue"),
        carte("Remplissage", f"{r['taux']} %", barre(r["taux"]), "magenta"),
    )
    return ligne


def table_favoris(
    favoris: list[str], etats: list[dict], precedent: dict, noms: dict[str, str]
) -> Panel:
    """Les favoris avec l'évolution depuis la mise à jour précédente."""
    if not favoris:
        texte = Text("Aucun favori. Ajoutez-en avec velo favorites add <id>.", style="dim")
        return Panel(texte, title="Favoris", title_align="left", border_style="white")

    table = Table(box=box.SIMPLE_HEAD, expand=True)
    # La colonne Station prend la place libre, les autres gardent une largeur fixe.
    table.add_column("ID", style="dim", width=8)
    table.add_column("Station", ratio=1)
    table.add_column("Vélos", justify="right", width=10)
    table.add_column("Places", justify="right", width=10)
    table.add_column("État", width=14)

    par_id = {etat["id"]: etat for etat in etats}
    for station_id in favoris:
        nom = noms.get(station_id, "?")
        etat = par_id.get(station_id)
        if etat is None:
            table.add_row(station_id, nom, "-", "-", Text("pas de données", style="dim"))
            continue
        avant = precedent.get(station_id)
        texte_etat = etat_en_texte(etat) or "ok"
        table.add_row(
            station_id,
            nom,
            evolution(etat["velos"], avant["velos"] if avant else None),
            evolution(etat["places"], avant["places"] if avant else None),
            Text(texte_etat, style=COULEUR_ETAT.get(texte_etat, "green")),
        )
    return Panel(table, title="Favoris", title_align="left", border_style="white")


def colonne_alerte(
    titre: str, etats: list[dict], noms: dict[str, str], champ: str | None, couleur: str
) -> Panel:
    """Une colonne d'alertes : les premières stations, puis "+ N autres"."""
    table = Table.grid(expand=True)
    table.add_column()
    table.add_column(justify="right")
    for etat in etats[:MAX_ALERTES]:
        nombre = str(etat[champ]) if champ else ""
        table.add_row(f"{etat['id']} {noms.get(etat['id'], '?')}", Text(nombre, style=couleur))
    if not etats:
        table.add_row(Text("aucune", style="dim"), "")
    if len(etats) > MAX_ALERTES:
        table.add_row(Text(f"+ {len(etats) - MAX_ALERTES} autres", style="dim"), "")
    # Hauteur fixe (stations + "+ N autres" + 2 bords) : les trois colonnes sont alignées.
    return Panel(
        table,
        title=f"{titre} ({len(etats)})",
        title_align="left",
        border_style=couleur,
        height=MAX_ALERTES + 3,
    )


def colonnes_alertes(
    etats: list[dict], noms: dict[str, str], seuil_velos: int, seuil_places: int
) -> Table:
    """Les trois types d'alertes côte à côte, les cas les plus graves en premier."""
    alertes = calculer_alertes(etats, seuil_velos, seuil_places)
    vides = sorted(alertes["vide"], key=lambda e: e["velos"])
    pleines = sorted(alertes["pleine"], key=lambda e: e["places"])
    ligne = Table.grid(expand=True, padding=(0, 1))
    for _ in range(3):
        ligne.add_column(ratio=1)
    ligne.add_row(
        colonne_alerte("Hors service", alertes["hors_service"], noms, None, "bright_black"),
        colonne_alerte("Vide ou presque", vides, noms, "velos", "red"),
        colonne_alerte("Pleine ou presque", pleines, noms, "places", "yellow"),
    )
    return ligne


def construire_dashboard(
    nom: str,
    reste: int,
    memo: dict,
    favoris: list[str],
    noms: dict[str, str],
    seuil_velos: int,
    seuil_places: int,
) -> Group:
    """Construit l'écran complet du tableau de bord."""
    haut = entete(nom, memo["date"], reste, memo["erreur"])
    if memo["etats"] is None:
        return Group(haut)
    return Group(
        haut,
        Text(),
        cartes_reseau(memo["etats"]),
        table_favoris(favoris, memo["etats"], memo["precedent"], noms),
        colonnes_alertes(memo["etats"], noms, seuil_velos, seuil_places),
        Text(" Ctrl+C pour quitter · velo alerts pour la liste complète", style="dim"),
    )


def lancer_dashboard(
    config: dict, intervalle: int, dossier: Path, noms: dict[str, str]
) -> None:
    """Affiche le tableau de bord et le met à jour toutes les ``intervalle`` secondes."""
    url = config["network"]["gbfs_url"]
    memo: dict = {"etats": None, "date": None, "precedent": {}, "erreur": None}
    console = Console()

    with Live(console=console, screen=console.is_terminal, auto_refresh=False) as live:
        while True:
            mettre_a_jour(url, memo)
            favoris = lire_favoris(dossier)
            for reste in range(intervalle, 0, -1):
                ecran = construire_dashboard(
                    config["network"]["name"],
                    reste,
                    memo,
                    favoris,
                    noms,
                    config["alerts"]["low_bikes"],
                    config["alerts"]["low_docks"],
                )
                live.update(ecran, refresh=True)
                time.sleep(1)
