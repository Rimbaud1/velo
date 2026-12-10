"""Historique des relevés : écriture CSV, périodes et requêtes.

Le seuil qui sépare deux périodes est choisi par l'appelant. Dans les
commandes, c'est trois fois l'intervalle de collecte.
"""

import csv
import statistics
from datetime import datetime, timedelta
from pathlib import Path

from velo.journal import LOG
from velo.stations import hors_service

COLONNES = [
    "timestamp",
    "station_id",
    "bikes",
    "docks",
    "is_installed",
    "is_renting",
    "is_returning",
    "last_reported",
]

METRIQUES = ("avg_bikes", "avg_docks", "empty_rate", "full_rate")

JOURS = {
    "lundi": 0,
    "mardi": 1,
    "mercredi": 2,
    "jeudi": 3,
    "vendredi": 4,
    "samedi": 5,
    "dimanche": 6,
}

NOMS_JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def formater_instant(moment: datetime) -> str:
    """Date locale au format ISO 8601, à la seconde, avec le décalage horaire."""
    return moment.astimezone().isoformat(timespec="seconds")


def parser_moment(texte: str, fin_si_date: bool = False) -> datetime:
    """Lit une date, avec ou sans heure.

    Une date seule (``AAAA-MM-JJ``) commence à minuit. Avec ``fin_si_date``,
    elle se termine à 23:59:59, ce qui sert pour l'option ``--to``.
    """
    texte = texte.strip()
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
    ):
        try:
            return datetime.strptime(texte, fmt).astimezone()
        except ValueError:
            continue
    try:
        jour = datetime.strptime(texte, "%Y-%m-%d")
    except ValueError as erreur:
        raise ValueError(
            f"date invalide : {texte} (attendu AAAA-MM-JJ ou AAAA-MM-JJ HH:MM)."
        ) from erreur
    if fin_si_date:
        jour = jour.replace(hour=23, minute=59, second=59)
    return jour.astimezone()


def parser_duree(texte: str) -> int:
    """Convertit ``3h``, ``90m``, ``45s`` ou un nombre de secondes en secondes."""
    texte = texte.strip().lower()
    unite = "s"
    if texte.endswith(("h", "m", "s")):
        unite = texte[-1]
        texte = texte[:-1].strip()
    if not texte.isdigit() or int(texte) <= 0:
        raise ValueError("durée invalide (exemples : 3h, 90m, 120).")
    facteur = {"h": 3600, "m": 60, "s": 1}[unite]
    return int(texte) * facteur


def jours_demandes(texte: str) -> set[int]:
    """Lit ``weekdays``, ``weekend`` ou une liste (``lundi,mardi``)."""
    texte = texte.strip().lower()
    if texte == "weekdays":
        return {0, 1, 2, 3, 4}
    if texte == "weekend":
        return {5, 6}
    morceaux = texte.replace(",", " ").split()
    if not morceaux:
        raise ValueError("jours invalides (weekdays, weekend, ou lundi, mardi...).")
    jours = set()
    for morceau in morceaux:
        if morceau not in JOURS:
            raise ValueError(f"jour inconnu : {morceau} (weekdays, weekend, ou lundi, mardi...).")
        jours.add(JOURS[morceau])
    return jours


def plage_horaire(texte: str) -> tuple[int, int]:
    """Lit une plage ``7-9``. Les deux bornes sont comprises."""
    morceaux = texte.strip().split("-")
    if len(morceaux) != 2 or not morceaux[0].isdigit() or not morceaux[1].isdigit():
        raise ValueError("plage horaire invalide, exemple : 7-9.")
    debut, fin = int(morceaux[0]), int(morceaux[1])
    if not (0 <= debut <= 23 and 0 <= fin <= 23) or debut > fin:
        raise ValueError("plage horaire invalide, exemple : 7-9.")
    return debut, fin


def ecrire_releve(dossier: Path, horodatage: datetime, etats: list[dict]) -> None:
    """Ajoute un relevé au CSV du jour (un fichier ``AAAA-MM-JJ.csv``)."""
    moment = horodatage.astimezone()
    chemin = dossier / "history" / f"{moment.strftime('%Y-%m-%d')}.csv"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    nouveau = not chemin.exists() or chemin.stat().st_size == 0
    texte = formater_instant(moment)
    with chemin.open("a", encoding="utf-8", newline="") as fichier:
        writer = csv.DictWriter(fichier, fieldnames=COLONNES)
        if nouveau:
            writer.writeheader()
        for etat in etats:
            reporte = datetime.fromtimestamp(etat["reporte"]).astimezone()
            writer.writerow(
                {
                    "timestamp": texte,
                    "station_id": etat["id"],
                    "bikes": etat["velos"],
                    "docks": etat["places"],
                    "is_installed": "true" if etat["installee"] else "false",
                    "is_renting": "true" if etat["location"] else "false",
                    "is_returning": "true" if etat["retour"] else "false",
                    "last_reported": formater_instant(reporte),
                }
            )


def _booleen_csv(valeur: str) -> bool:
    if valeur == "true":
        return True
    if valeur == "false":
        return False
    raise ValueError


def _date_csv(texte: str) -> datetime:
    """Lit une date ISO 8601. Sans décalage horaire, la ligne est refusée."""
    moment = datetime.fromisoformat(texte)
    if moment.tzinfo is None:
        # Impossible de la comparer aux autres dates : on refuse la ligne.
        raise ValueError
    return moment


def _parser_ligne(ligne: dict[str, str]) -> dict:
    return {
        "timestamp": _date_csv(ligne["timestamp"]),
        "station_id": ligne["station_id"],
        "bikes": int(ligne["bikes"]),
        "docks": int(ligne["docks"]),
        "is_installed": _booleen_csv(ligne["is_installed"]),
        "is_renting": _booleen_csv(ligne["is_renting"]),
        "is_returning": _booleen_csv(ligne["is_returning"]),
        "last_reported": _date_csv(ligne["last_reported"]),
    }


def lire_releves(dossier: Path) -> list[dict]:
    """Lit tous les CSV du dossier ``history``.

    Une ligne illisible est ignorée et journalisée. Les trous ne sont pas comblés.
    """
    history = dossier / "history"
    if not history.is_dir():
        return []

    releves: list[dict] = []
    ignorees = 0
    for chemin in sorted(history.glob("*.csv")):
        with chemin.open(encoding="utf-8", newline="") as fichier:
            lecteur = csv.DictReader(fichier)
            if lecteur.fieldnames is None or list(lecteur.fieldnames) != COLONNES:
                LOG.warning("en-tête inattendu dans %s, fichier ignoré", chemin.name)
                continue
            for numero, ligne in enumerate(lecteur, start=2):
                try:
                    if ligne is None or any(ligne.get(colonne) is None for colonne in COLONNES):
                        raise ValueError
                    releves.append(_parser_ligne(ligne))
                except (ValueError, TypeError, KeyError):
                    ignorees += 1
                    LOG.info("ligne %s ignorée dans %s", numero, chemin.name)
    if ignorees:
        LOG.warning("%s ligne(s) illisible(s) ignorée(s)", ignorees)
    return releves


def dernier_horodatage(releves: list[dict]) -> datetime | None:
    """Renvoie l'horodatage du relevé le plus récent, ou ``None``."""
    if not releves:
        return None
    return max(releve["timestamp"] for releve in releves)


def seuil_periodes(releves: list[dict], intervalle: int) -> int:
    """Écart, en secondes, à partir duquel on commence une nouvelle période.

    C'est trois fois l'intervalle de collecte : un relevé raté ne coupe pas la
    période, une vraie pause si. Comme l'intervalle a pu être changé avec
    ``--interval``, on prend le plus grand entre l'intervalle de la configuration
    et l'écart habituel (médian) entre deux relevés.
    """
    instants = sorted({releve["timestamp"] for releve in releves})
    ecarts = [(b - a).total_seconds() for a, b in zip(instants, instants[1:], strict=False)]
    habituel = statistics.median(ecarts) if ecarts else 0
    return int(3 * max(intervalle, habituel))


def calculer_periodes(releves: list[dict], seuil_secondes: int) -> list[dict]:
    """Découpe les relevés en périodes, de la plus ancienne à la plus récente.

    Deux relevés consécutifs restent dans la même période si l'écart entre
    eux est strictement inférieur à ``seuil_secondes``.
    """
    instants = sorted({releve["timestamp"] for releve in releves})
    if not instants:
        return []

    groupes: list[list[datetime]] = [[instants[0]]]
    for instant in instants[1:]:
        ecart = (instant - groupes[-1][-1]).total_seconds()
        if ecart < seuil_secondes:
            groupes[-1].append(instant)
        else:
            groupes.append([instant])

    periodes = []
    for numero, groupe in enumerate(groupes, start=1):
        periodes.append(
            {
                "numero": numero,
                "debut": groupe[0],
                "fin": groupe[-1],
                "duree": groupe[-1] - groupe[0],
                "nb": len(groupe),
                "instants": set(groupe),
            }
        )
    return periodes


def index_periodes(periodes: list[dict]) -> dict[datetime, int]:
    """Associe chaque horodatage au numéro de sa période."""
    index = {}
    for periode in periodes:
        for instant in periode["instants"]:
            index[instant] = periode["numero"]
    return index


def a_des_trous(releves: list[dict], seuil_secondes: int) -> bool:
    """Indique si la sélection a au moins une interruption."""
    instants = sorted({releve["timestamp"] for releve in releves})
    return any(
        (suivant - precedent).total_seconds() >= seuil_secondes
        for precedent, suivant in zip(instants, instants[1:], strict=False)
    )


def selectionner(
    releves: list[dict],
    periodes: list[dict],
    *,
    debut: datetime | None = None,
    fin: datetime | None = None,
    jours: set[int] | None = None,
    heure_min: int | None = None,
    heure_max: int | None = None,
    station: str | None = None,
    numeros: set[int] | None = None,
) -> list[dict]:
    """Garde les lignes qui respectent tous les filtres demandés.

    Les lignes d'une station hors service sont toujours écartées : une station
    fermée avec 0 vélo n'est pas « vide », elle fausserait les métriques.
    """
    index = index_periodes(periodes)
    choisis = []
    for releve in releves:
        moment = releve["timestamp"]
        if hors_service(releve["is_installed"], releve["is_renting"], releve["is_returning"]):
            continue
        if debut is not None and moment < debut:
            continue
        if fin is not None and moment > fin:
            continue
        if jours is not None and moment.weekday() not in jours:
            continue
        if heure_min is not None and heure_max is not None and not (
            heure_min <= moment.hour <= heure_max
        ):
            continue
        if station is not None and releve["station_id"] != station:
            continue
        if numeros is not None and index.get(moment) not in numeros:
            continue
        choisis.append(releve)
    return choisis


def nb_releves(lignes: list[dict]) -> int:
    """Compte les relevés (horodatages distincts), pas les lignes de stations."""
    return len({ligne["timestamp"] for ligne in lignes})


def valeur_metrique(nom: str, lignes: list[dict]) -> float:
    """Renvoie une métrique calculée sur des lignes de relevé.

    ``empty_rate`` et ``full_rate`` sont des pourcentages.
    Une station est vide à 0 vélo, pleine à 0 place (les lignes hors service
    ont déjà été écartées par ``selectionner``).
    """
    if not lignes:
        raise ValueError(f"métrique {nom} calculée sans donnée.")
    if nom == "avg_bikes":
        return sum(ligne["bikes"] for ligne in lignes) / len(lignes)
    if nom == "avg_docks":
        return sum(ligne["docks"] for ligne in lignes) / len(lignes)
    if nom == "empty_rate":
        vides = sum(1 for ligne in lignes if ligne["bikes"] == 0)
        return 100 * vides / len(lignes)
    if nom == "full_rate":
        pleines = sum(1 for ligne in lignes if ligne["docks"] == 0)
        return 100 * pleines / len(lignes)
    raise ValueError(
        f"métrique inconnue : {nom} (avg_bikes, avg_docks, empty_rate, full_rate)."
    )


def _cle_station(identifiant: str, noms: dict[str, str]) -> str:
    return f"{identifiant} {noms.get(identifiant, '?')}"


def regrouper(lignes: list[dict], par: str | None, noms: dict[str, str]) -> list[dict]:
    """Regroupe les lignes par station, heure, jour de semaine ou date.

    Sans regroupement, tout tient dans un seul groupe ``Total``.
    """
    groupes: dict[str, list[dict]] = {}
    if par is None:
        return [{"cle": "Total", "lignes": lignes}]
    if par == "station":
        for ligne in lignes:
            cle = _cle_station(ligne["station_id"], noms)
            groupes.setdefault(cle, []).append(ligne)
        ordre = sorted(groupes, key=_tri_station)
    elif par == "hour":
        for ligne in lignes:
            cle = f"{ligne['timestamp'].hour} h"
            groupes.setdefault(cle, []).append(ligne)
        ordre = sorted(groupes, key=lambda cle: int(cle.split()[0]))
    elif par == "weekday":
        for ligne in lignes:
            cle = NOMS_JOURS[ligne["timestamp"].weekday()]
            groupes.setdefault(cle, []).append(ligne)
        ordre = [jour for jour in NOMS_JOURS if jour in groupes]
    elif par == "day":
        for ligne in lignes:
            cle = ligne["timestamp"].strftime("%d/%m/%Y")
            groupes.setdefault(cle, []).append(ligne)
        ordre = sorted(groupes, key=lambda cle: datetime.strptime(cle, "%d/%m/%Y"))
    else:
        raise ValueError("regroupement inconnu (station, hour, weekday ou day).")
    return [{"cle": cle, "lignes": groupes[cle]} for cle in ordre]


def _tri_station(cle: str) -> tuple[int, int | str]:
    identifiant = cle.split(" ", 1)[0]
    if identifiant.isdigit():
        return (0, int(identifiant))
    return (1, identifiant)


def formater_duree(duree: timedelta) -> str:
    """Affiche une durée, par exemple ``3 h 00``."""
    minutes, _secondes = divmod(int(duree.total_seconds()), 60)
    heures, minutes = divmod(minutes, 60)
    jours, heures = divmod(heures, 24)
    if jours:
        return f"{jours} j {heures:02d} h {minutes:02d}"
    return f"{heures} h {minutes:02d}"


def formater_valeur(metrique: str, valeur: float) -> str:
    """Affiche une moyenne, ou un taux arrondi suivi de ``%``."""
    if metrique in ("empty_rate", "full_rate"):
        return f"{round(valeur)} %"
    if abs(valeur - round(valeur)) < 1e-9:
        return str(int(round(valeur)))
    return f"{valeur:.1f}"
