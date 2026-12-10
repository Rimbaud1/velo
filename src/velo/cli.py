"""Interface en ligne de commande de ``velo``."""

import argparse
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.error import URLError

from velo import config as config_mod
from velo.affichage import (
    afficher_alertes,
    afficher_favoris,
    afficher_status,
    formater_date,
    pluriel,
)
from velo.catalogue import chercher, telecharger_catalogue, trouver
from velo.config import (
    charger_config,
    creer_config,
    dossier_reseau,
    ecrire_config,
    identifiant_reseau,
    tous_les_reseaux,
    trouver_reseau,
)
from velo.dashboard import lancer_dashboard
from velo.favoris import ajouter_favori, lire_favoris, retirer_favori
from velo.gbfs import etat_des_stations, lire_stations, telecharger_fichiers_gbfs
from velo.historique import (
    METRIQUES,
    a_des_trous,
    calculer_periodes,
    dernier_horodatage,
    ecrire_releve,
    formater_duree,
    formater_instant,
    formater_valeur,
    index_periodes,
    jours_demandes,
    lire_releves,
    nb_releves,
    parser_duree,
    parser_moment,
    plage_horaire,
    regrouper,
    selectionner,
    seuil_periodes,
    valeur_metrique,
)
from velo.journal import LOG, configurer_logs
from velo.stations import sans_accents
from velo.trajet import (
    VITESSE_MARCHE,
    VITESSE_VELO,
    choisir_arrivee,
    choisir_depart,
    distance_m,
    geocoder,
    minutes,
    stations_proches,
    zone_du_reseau,
)

ENTETE_GROUPE = {
    None: "Résultat",
    "station": "Station",
    "hour": "Heure",
    "weekday": "Jour",
    "day": "Date",
}


def afficher_stations(stations: list[dict]) -> None:
    """Affiche les stations sous forme de tableau."""
    # Les identifiants n'ont pas tous la même longueur selon les réseaux.
    largeur = max(6, *(len(station["id"]) + 2 for station in stations))
    print(f"{'ID':<{largeur}}Station")
    for station in stations:
        print(f"{station['id']:<{largeur}}{station['nom']}")


def noms_des_stations(dossier: Path) -> dict[str, str]:
    """Renvoie ``{id: nom}`` à partir du fichier local."""
    return {station["id"]: station["nom"] for station in lire_stations(dossier)}


def avec_reseau(config: dict, reseau: dict) -> dict:
    """Renvoie une copie de la configuration où ``reseau`` est le réseau courant."""
    return {**config, "network": reseau}


def cmd_init(args: argparse.Namespace, config: dict) -> int:
    """Crée la configuration et le dossier de données, puis vérifie la connexion.

    Le fichier de configuration a déjà été créé par ``main`` (voir ``args.config_creee``).
    """
    if args.config_creee:
        print(f"Configuration créée : {config_mod.CHEMIN_CONFIG}")
    else:
        print(
            f"Configuration déjà présente : {config_mod.CHEMIN_CONFIG}"
            " (--force pour la remplacer)"
        )

    dossier = dossier_reseau(config)
    (dossier / "history").mkdir(parents=True, exist_ok=True)
    print(f"Dossier de données : {dossier}")

    nom = config["network"]["name"]
    try:
        nb_stations = telecharger_fichiers_gbfs(config["network"]["gbfs_url"], dossier)
    except (OSError, KeyError, TypeError, ValueError, URLError):
        # Simple avertissement : la configuration et les dossiers sont quand même créés.
        LOG.warning("connexion à %s impossible pendant init", nom)
        print(f"Avertissement : connexion à {nom} impossible, lancez velo refresh plus tard.")
        return 0
    print(f"Connexion à {nom} : OK ({nb_stations} stations)")
    return 0


def cmd_refresh(args: argparse.Namespace, config: dict) -> int:
    """Retélécharge les 3 fichiers GBFS qui changent rarement.

    Sans ``--network``, tous les réseaux connus sont mis à jour.
    Une erreur sur un réseau n'empêche pas de mettre à jour les autres.
    """
    if args.network:
        reseaux = [trouver_reseau(config, nom) for nom in args.network]
    else:
        reseaux = tous_les_reseaux(config)
    code = 0
    for reseau in reseaux:
        dossier = dossier_reseau(avec_reseau(config, reseau))
        try:
            nb_stations = telecharger_fichiers_gbfs(reseau["gbfs_url"], dossier)
        except (URLError, OSError, ValueError) as erreur:
            LOG.error("refresh %s : %s", reseau["name"], erreur)
            print(f"Erreur : {reseau['name']} n'a pas pu être mis à jour ({erreur}).")
            code = 1
            continue
        maintenant = datetime.now().strftime("%d/%m/%Y à %H:%M")
        print(f"{reseau['name']} mis à jour le {maintenant} : {nb_stations} stations")
    return code


def fichiers_gbfs_trop_vieux(config: dict) -> bool:
    """Indique si les fichiers GBFS sont absents ou plus vieux que ``refresh.max_age_days``."""
    chemin = dossier_reseau(config) / "station_information.json"
    if not chemin.exists():
        return True
    age_jours = (datetime.now().timestamp() - chemin.stat().st_mtime) / 86400
    return age_jours > config["refresh"]["max_age_days"]


def cmd_station_list(args: argparse.Namespace, config: dict) -> int:
    """Affiche toutes les stations du réseau."""
    afficher_stations(lire_stations(dossier_reseau(config)))
    return 0


def cmd_station_search(args: argparse.Namespace, config: dict) -> int:
    """Cherche les stations dont le nom correspond au texte (expression régulière)."""
    stations = lire_stations(dossier_reseau(config))

    # On enlève les accents des deux côtés et on ignore la casse :
    # "gare" trouve "Gare", "republique" trouve "République".
    motif = re.compile(sans_accents(args.texte), re.IGNORECASE)
    trouvees = [s for s in stations if motif.search(sans_accents(s["nom"]))]
    if not trouvees:
        print("Aucune station trouvée.")
        return 1
    afficher_stations(trouvees)
    return 0


def cmd_status(args: argparse.Namespace, config: dict) -> int:
    """Affiche un résumé de l'état actuel du réseau."""
    date, etats = etat_des_stations(config["network"]["gbfs_url"])
    afficher_status(config["network"]["name"], date, etats)

    if fichiers_gbfs_trop_vieux(config):
        print()
        print("Avertissement : les informations des stations sont anciennes, lancez velo refresh.")
        LOG.info("fichiers GBFS trop anciens ou absents")
    return 0


def _seuils_alertes(args: argparse.Namespace, config: dict) -> tuple[int, int]:
    """Option de la commande, sinon config.yaml. Les deux doivent être >= 0."""
    seuil_velos = args.low_bikes if args.low_bikes is not None else config["alerts"]["low_bikes"]
    seuil_places = args.low_docks if args.low_docks is not None else config["alerts"]["low_docks"]
    if seuil_velos < 0 or seuil_places < 0:
        raise ValueError("les seuils --low-bikes et --low-docks doivent être positifs ou nuls.")
    return seuil_velos, seuil_places


def cmd_alerts(args: argparse.Namespace, config: dict) -> int:
    """Affiche les stations hors service, vides ou presque, pleines ou presque."""
    dossier = dossier_reseau(config)
    seuil_velos, seuil_places = _seuils_alertes(args, config)

    date, etats = etat_des_stations(config["network"]["gbfs_url"])
    noms = noms_des_stations(dossier)
    print(f"{config['network']['name']} - alertes du {formater_date(date)}")
    afficher_alertes(etats, noms, seuil_velos, seuil_places)
    return 0


def cmd_favorites(args: argparse.Namespace, config: dict) -> int:
    """Affiche l'état des stations favorites."""
    dossier = dossier_reseau(config)
    favoris = lire_favoris(dossier)
    if not favoris:
        print("Aucun favori. Trouvez l'identifiant d'une station avec velo station search,")
        print("puis ajoutez-la avec velo favorites add <id>.")
        return 0

    noms = noms_des_stations(dossier)
    _, etats = etat_des_stations(config["network"]["gbfs_url"])
    afficher_favoris(favoris, etats, noms)
    return 0


def cmd_favorites_add(args: argparse.Namespace, config: dict) -> int:
    """Ajoute une station aux favoris."""
    dossier = dossier_reseau(config)
    stations = lire_stations(dossier)
    ajouter_favori(dossier, args.id, {station["id"] for station in stations})
    print(f"Station {args.id} ajoutée aux favoris.")
    return 0


def cmd_favorites_remove(args: argparse.Namespace, config: dict) -> int:
    """Retire une station des favoris."""
    retirer_favori(dossier_reseau(config), args.id)
    print(f"Station {args.id} retirée des favoris.")
    return 0


def cmd_dashboard(args: argparse.Namespace, config: dict) -> int:
    """Affiche le réseau, les favoris et les alertes, puis se met à jour tout seul."""
    intervalle = (
        args.refresh if args.refresh is not None else config["dashboard"]["refresh_seconds"]
    )
    if intervalle < 60:
        raise ValueError("l'intervalle du tableau de bord doit être d'au moins 60 secondes.")
    dossier = dossier_reseau(config)
    # La boucle tourne jusqu'à Ctrl+C, géré dans main() (code de sortie 0).
    lancer_dashboard(config, intervalle, dossier, noms_des_stations(dossier))
    return 0


def afficher_bilan(
    nb: int, premier: datetime | None, dernier: datetime | None
) -> None:
    """Affiche le bilan d'une collecte, y compris après Ctrl+C."""
    mot = "relevé" if nb == 1 else "relevés"
    print(f"Collecte terminée : {nb} {mot}.")
    if premier is None or dernier is None:
        print("Aucun relevé enregistré.")
        return
    print(f"Début : {premier.strftime('%d/%m/%Y à %H:%M')}")
    print(f"Fin : {dernier.strftime('%d/%m/%Y à %H:%M')}")


def attendre(secondes: int, debut: float, duree: int | None, jusqua: datetime | None) -> bool:
    """Attend ``secondes``. Renvoie False s'il faut arrêter la collecte avant."""
    for _ in range(secondes):
        if duree is not None and time.monotonic() - debut >= duree:
            return False
        if jusqua is not None and datetime.now().astimezone() >= jusqua:
            return False
        time.sleep(1)
    return True


def cmd_collect(args: argparse.Namespace, config: dict) -> int:
    """Enregistre l'état de toutes les stations à intervalle régulier."""
    intervalle = (
        args.interval if args.interval is not None else config["collect"]["interval_seconds"]
    )
    if intervalle < 60:
        raise ValueError("l'intervalle de collecte doit être d'au moins 60 secondes.")

    duree = parser_duree(args.duration) if args.duration else None
    jusqua = parser_moment(args.until) if args.until else None
    dossier = dossier_reseau(config)
    url = config["network"]["gbfs_url"]
    debut = time.monotonic()
    precedent = dernier_horodatage(lire_releves(dossier))
    nb = 0
    premier: datetime | None = None
    dernier_ok: datetime | None = None

    try:
        while True:
            if duree is not None and time.monotonic() - debut >= duree:
                break
            if jusqua is not None and datetime.now().astimezone() >= jusqua:
                break

            reussi = False
            try:
                date, etats = etat_des_stations(url)
                horodatage = datetime.fromtimestamp(date).astimezone().replace(microsecond=0)
                if precedent is not None and formater_instant(precedent) == formater_instant(
                    horodatage
                ):
                    print("Relevé inchangé, non enregistré.")
                    LOG.info("relevé inchangé, non enregistré")
                else:
                    ecrire_releve(dossier, horodatage, etats)
                    precedent = horodatage
                    nb += 1
                    if premier is None:
                        premier = horodatage
                    dernier_ok = horodatage
                    print(
                        f"Relevé enregistré : {horodatage.strftime('%d/%m/%Y à %H:%M')}"
                        f" ({len(etats)} stations)"
                    )
                    LOG.info("relevé enregistré (%s stations)", len(etats))
                reussi = True
            except (URLError, TimeoutError, OSError, ValueError) as erreur:
                LOG.warning("collecte : %s, nouvel essai", erreur)

            if args.once and reussi:
                break
            if not attendre(intervalle, debut, duree, jusqua):
                break
    except KeyboardInterrupt:
        LOG.info("collecte interrompue")

    afficher_bilan(nb, premier, dernier_ok)
    return 0


def afficher_historique(nom: str, periodes: list[dict], total: int) -> None:
    """Affiche le tableau des périodes."""
    mot_periode = "période" if len(periodes) == 1 else "périodes"
    mot_releve = "relevé" if total == 1 else "relevés"
    print(f"Historique {nom} : {len(periodes)} {mot_periode}, {total} {mot_releve}")
    print()
    print(f"{'#':<6}{'Début':<22}{'Fin':<22}{'Durée':<16}{'Relevés':>8}")
    for periode in periodes:
        print(
            f"{periode['numero']:<6}"
            f"{periode['debut'].strftime('%d/%m/%Y %H:%M'):<22}"
            f"{periode['fin'].strftime('%d/%m/%Y %H:%M'):<22}"
            f"{formater_duree(periode['duree']):<16}"
            f"{periode['nb']:>8}"
        )


def _periodes_du_reseau(config: dict) -> tuple[Path, list[dict], list[dict], int]:
    """Lit l'historique du réseau et le découpe en périodes."""
    dossier = dossier_reseau(config)
    releves = lire_releves(dossier)
    seuil = seuil_periodes(releves, config["collect"]["interval_seconds"])
    return dossier, releves, calculer_periodes(releves, seuil), seuil


def filtrer_periodes(
    periodes: list[dict], debut: datetime | None, fin: datetime | None
) -> list[dict]:
    """Garde les périodes qui croisent l'intervalle demandé."""
    gardees = []
    for periode in periodes:
        if debut is not None and periode["fin"] < debut:
            continue
        if fin is not None and periode["debut"] > fin:
            continue
        gardees.append(periode)
    return gardees


def cmd_history(args: argparse.Namespace, config: dict) -> int:
    """Affiche les périodes enregistrées pour le réseau."""
    debut = parser_moment(args.debut) if args.debut else None
    fin = parser_moment(args.fin, fin_si_date=True) if args.fin else None
    if debut is not None and fin is not None and debut > fin:
        raise ValueError("l'intervalle de dates est vide (--from est après --to).")

    _, _, periodes, _ = _periodes_du_reseau(config)
    if not periodes:
        print("Aucun historique. Lancez velo collect pour enregistrer des relevés.")
        return 0
    gardees = filtrer_periodes(periodes, debut, fin)
    if not gardees:
        print("Aucune période sur cet intervalle.")
        return 0
    afficher_historique(config["network"]["name"], gardees, sum(p["nb"] for p in gardees))
    return 0


def bornes_de_la_requete(args: argparse.Namespace) -> tuple[datetime | None, datetime | None]:
    """Combine ``--date``, ``--from`` et ``--to``."""
    debut = parser_moment(args.debut) if args.debut else None
    fin = parser_moment(args.fin, fin_si_date=True) if args.fin else None
    if args.date:
        jour_debut = parser_moment(args.date)
        jour_fin = parser_moment(args.date, fin_si_date=True)
        if debut is None or jour_debut > debut:
            debut = jour_debut
        if fin is None or jour_fin < fin:
            fin = jour_fin
    if debut is not None and fin is not None and debut > fin:
        raise ValueError("l'intervalle de dates est vide (--from est après --to).")
    return debut, fin


def _aucune_donnee(nom: str, periodes: list[dict]) -> int:
    if periodes:
        afficher_historique(nom, periodes, sum(p["nb"] for p in periodes))
    else:
        print("Aucun historique. Lancez velo collect pour enregistrer des relevés.")
    print("Erreur : aucune donnée pour cette sélection.")
    print("(Les relevés d'une station hors service ne sont pas comptés.)")
    return 1


def afficher_resultats(par: str | None, metriques: list[str], resultats: list[dict]) -> None:
    """Affiche le tableau d'une requête."""
    entete = ENTETE_GROUPE[par]
    largeur = max(len(entete), *(len(resultat["cle"]) for resultat in resultats))
    colonnes = "  ".join(f"{metrique:>12}" for metrique in metriques)
    print(f"{entete:<{largeur}}  {colonnes}  {'Relevés':>8}")
    for resultat in resultats:
        valeurs = "  ".join(
            f"{formater_valeur(metrique, resultat['valeurs'][metrique]):>12}"
            for metrique in metriques
        )
        print(f"{resultat['cle']:<{largeur}}  {valeurs}  {resultat['nb']:>8}")


def cmd_query(args: argparse.Namespace, config: dict) -> int:
    """Interroge l'historique et affiche les métriques demandées."""
    metriques: list[str] = []
    for nom in args.metric:
        if nom not in METRIQUES:
            raise ValueError(
                f"métrique inconnue : {nom} (avg_bikes, avg_docks, empty_rate, full_rate)."
            )
        if nom not in metriques:
            metriques.append(nom)
    if args.top is not None and args.top < 1:
        raise ValueError("l'option --top doit être un entier supérieur à 0.")

    dossier, releves, periodes, seuil = _periodes_du_reseau(config)
    nom = config["network"]["name"]
    if args.period:
        connus = {periode["numero"] for periode in periodes}
        inconnus = sorted(set(args.period) - connus)
        if inconnus:
            if periodes:
                afficher_historique(nom, periodes, sum(p["nb"] for p in periodes))
            else:
                print("Aucun historique. Lancez velo collect pour enregistrer des relevés.")
            print(f"Erreur : période inconnue : {', '.join(str(n) for n in inconnus)}.")
            return 1

    debut, fin = bornes_de_la_requete(args)
    jours = jours_demandes(args.days) if args.days else None
    heure_min, heure_max = plage_horaire(args.hours) if args.hours else (None, None)
    choisis = selectionner(
        releves,
        periodes,
        debut=debut,
        fin=fin,
        jours=jours,
        heure_min=heure_min,
        heure_max=heure_max,
        station=args.station,
        numeros=set(args.period) if args.period else None,
    )
    if not choisis:
        return _aucune_donnee(nom, periodes)

    index = index_periodes(periodes)
    numeros = sorted({index[ligne["timestamp"]] for ligne in choisis})
    nb = nb_releves(choisis)
    mot = "relevé" if nb == 1 else "relevés"
    print(f"Données : périodes {', '.join(str(n) for n in numeros)} - {nb} {mot}")
    if a_des_trous(choisis, seuil):
        print("Avertissement : la sélection comporte des interruptions.")
        LOG.info("la sélection comporte des interruptions")
    print()

    try:
        noms = noms_des_stations(dossier)
    except ValueError:
        noms = {}
        print("Avertissement : noms des stations indisponibles, lancez velo refresh.")
        print()

    groupes = regrouper(choisis, args.by, noms)
    resultats = []
    for groupe in groupes:
        resultats.append(
            {
                "cle": groupe["cle"],
                "valeurs": {
                    metrique: valeur_metrique(metrique, groupe["lignes"]) for metrique in metriques
                },
                "nb": nb_releves(groupe["lignes"]),
            }
        )
    if args.top is not None:
        premiere = metriques[0]
        resultats = sorted(resultats, key=lambda r: r["valeurs"][premiere], reverse=True)
        resultats = resultats[: args.top]
    afficher_resultats(args.by, metriques, resultats)
    return 0


def cmd_network_list(args: argparse.Namespace, config: dict) -> int:
    """Affiche les réseaux connus ; le réseau par défaut a une étoile."""
    print(f"  {'Réseau':<20}{'Nom':<30}gbfs.json")
    for reseau in tous_les_reseaux(config):
        marque = "*" if reseau is config["network"] else " "
        identifiant = identifiant_reseau(reseau["name"])
        print(f"{marque} {identifiant:<20}{reseau['name']:<30}{reseau['gbfs_url']}")
    print()
    print("* réseau par défaut. Les autres s'utilisent avec --network <réseau>.")
    return 0


def cmd_network_search(args: argparse.Namespace, config: dict) -> int:
    """Cherche un réseau dans le catalogue officiel GBFS."""
    trouves = chercher(telecharger_catalogue(config["catalog"]["url"]), args.texte)
    if not trouves:
        print("Aucun réseau trouvé dans le catalogue.")
        return 1
    print(f"{'Identifiant':<26}{'Nom':<32}{'Ville':<22}Pays")
    for reseau in trouves:
        cle = "(clé requise)" if reseau["authentification"] else ""
        print(f"{reseau['id']:<26}{reseau['nom']:<32}{reseau['ville']:<22}{reseau['pays']} {cle}")
    print()
    print("Ajoutez-en un avec velo network add <identifiant>.")
    return 0


def cmd_network_add(args: argparse.Namespace, config: dict) -> int:
    """Ajoute un réseau, depuis son URL ou depuis le catalogue, et télécharge ses fichiers."""
    if args.url is None:
        trouve = trouver(telecharger_catalogue(config["catalog"]["url"]), args.nom)
        nouveau = {"name": trouve["nom"], "gbfs_url": trouve["url"]}
    else:
        if not args.url.startswith(("http://", "https://")):
            raise ValueError("l'URL du réseau doit commencer par http:// ou https://.")
        nouveau = {"name": args.nom, "gbfs_url": args.url}

    identifiant = identifiant_reseau(nouveau["name"])
    if not identifiant:
        raise ValueError("le nom du réseau doit contenir une lettre ou un chiffre.")
    if any(identifiant_reseau(r["name"]) == identifiant for r in tous_les_reseaux(config)):
        raise ValueError(f"le réseau {identifiant} existe déjà (voir velo network list).")

    # Le téléchargement vérifie aussi que l'URL est bien un flux GBFS.
    nb_stations = telecharger_fichiers_gbfs(
        nouveau["gbfs_url"], dossier_reseau(avec_reseau(config, nouveau))
    )
    config["networks"].append(nouveau)
    ecrire_config(config)
    print(f"Réseau ajouté : {nouveau['name']} ({nb_stations} stations)")
    print(f"Exemple : velo status --network {identifiant}")
    return 0


def cmd_network_remove(args: argparse.Namespace, config: dict) -> int:
    """Retire un réseau de la configuration (ses données restent sur le disque)."""
    reseau = trouver_reseau(config, args.nom)
    if reseau is config["network"]:
        raise ValueError(
            "impossible de retirer le réseau par défaut "
            "(changez-le d'abord avec velo network default)."
        )
    config["networks"].remove(reseau)
    ecrire_config(config)
    print(f"Réseau retiré : {reseau['name']}")
    print(f"Ses données sont conservées dans {dossier_reseau(avec_reseau(config, reseau))}.")
    return 0


def cmd_network_default(args: argparse.Namespace, config: dict) -> int:
    """Change le réseau utilisé par défaut."""
    reseau = trouver_reseau(config, args.nom)
    if reseau is not config["network"]:
        config["networks"].remove(reseau)
        config["networks"].insert(0, config["network"])
        config["network"] = reseau
        ecrire_config(config)
    print(f"Réseau par défaut : {reseau['name']}")
    return 0


def texte_distance(metres: float) -> str:
    """Affiche une distance : "350 m" ou "2,1 km"."""
    if metres < 1000:
        return f"{round(metres / 10) * 10:.0f} m"
    return f"{metres / 1000:.1f} km".replace(".", ",")


def cmd_go(args: argparse.Namespace, config: dict) -> int:
    """Prépare un trajet à vélo entre deux adresses du réseau."""
    stations = lire_stations(dossier_reseau(config))
    zone = zone_du_reseau(stations)
    url = config["go"]["geocoding_url"]
    origine = geocoder(url, args.depart, zone)
    destination = geocoder(url, args.arrivee, zone)
    _, etats = etat_des_stations(config["network"]["gbfs_url"])

    proches_depart = stations_proches(stations, etats, origine)
    proches_arrivee = stations_proches(stations, etats, destination)
    depart = choisir_depart(proches_depart)
    arrivee = choisir_arrivee(proches_arrivee)
    if depart is None or arrivee is None:
        raise ValueError("aucune station disponible pour ce trajet en ce moment.")

    print(f"Trajet {config['network']['name']} : {args.depart} -> {args.arrivee}")
    print()
    if depart["id"] == arrivee["id"]:
        a_pied = distance_m(origine["lat"], origine["lon"], destination["lat"], destination["lon"])
        print(
            f"Les deux adresses sont près de la même station : allez-y à pied "
            f"(environ {minutes(a_pied, VITESSE_MARCHE)} min)."
        )
        return 0

    pas_de_velo = proches_depart[0] is not depart
    pas_de_place = proches_arrivee[0] is not arrivee
    distance_velo = distance_m(depart["lat"], depart["lon"], arrivee["lat"], arrivee["lon"])
    velos = pluriel(depart["etat"]["velos"], "vélo")
    places = pluriel(arrivee["etat"]["places"], "place")
    etapes = [
        ("à pied", depart["distance"], VITESSE_MARCHE,
         f"jusqu'à {depart['id']} {depart['nom']} ({velos})"),
        ("à vélo", distance_velo, VITESSE_VELO,
         f"jusqu'à {arrivee['id']} {arrivee['nom']} ({places})"),
        ("à pied", arrivee["distance"], VITESSE_MARCHE, "jusqu'à l'arrivée"),
    ]
    total = 0
    for mode, distance, vitesse, texte in etapes:
        duree = minutes(distance, vitesse)
        total += duree
        print(f"  {mode:<8}{texte_distance(distance):>9}  {texte:<55}{duree:>4} min")
    print(f"  Total : environ {total} min (distances à vol d'oiseau)")
    if pas_de_velo:
        plus_proche = proches_depart[0]["nom"]
        print(f"  Info : {plus_proche} est plus proche, mais sans vélo à prendre.")
    if pas_de_place:
        plus_proche = proches_arrivee[0]["nom"]
        print(f"  Info : {plus_proche} est plus proche, mais sans place pour rendre le vélo.")
    print()
    lien = config["go"]["map_url"].format(
        depart=f"{depart['lat']},{depart['lon']}", arrivee=f"{arrivee['lat']},{arrivee['lon']}"
    )
    print(f"Itinéraire à vélo : {lien}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Construit l'analyseur d'arguments et ses sous-commandes."""
    parser = argparse.ArgumentParser(
        prog="velo",
        description="Données des vélos en libre-service (GBFS).",
    )
    subparsers = parser.add_subparsers(title="commandes")

    # Option --network, ajoutée à chaque commande qui travaille sur un réseau.
    # SUPPRESS : une sous-commande (favorites add) n'efface pas la valeur donnée avant.
    option_reseau = argparse.ArgumentParser(add_help=False)
    option_reseau.add_argument(
        "--network",
        metavar="NOM",
        default=argparse.SUPPRESS,
        help="réseau à utiliser (défaut : celui de config.yaml)",
    )
    avec = [option_reseau]

    init = subparsers.add_parser("init", help="crée la configuration et vérifie la connexion")
    init.add_argument("--force", action="store_true", help="remplace la configuration existante")
    init.set_defaults(func=cmd_init)

    refresh = subparsers.add_parser("refresh", help="met à jour les stations, le réseau, les vélos")
    refresh.add_argument(
        "--network", nargs="+", metavar="NOM", help="réseaux à mettre à jour (défaut : tous)"
    )
    refresh.set_defaults(func=cmd_refresh)

    network = subparsers.add_parser("network", help="gère plusieurs réseaux GBFS")
    network.set_defaults(func=cmd_network_list)
    network_sub = network.add_subparsers(title="sous-commandes")
    network_list = network_sub.add_parser("list", help="liste des réseaux")
    network_list.set_defaults(func=cmd_network_list)
    network_search = network_sub.add_parser(
        "search", help="cherche un réseau dans le catalogue mondial GBFS"
    )
    network_search.add_argument("texte", help="nom, ville ou pays (expression régulière)")
    network_search.set_defaults(func=cmd_network_search)
    network_add = network_sub.add_parser("add", help="ajoute un réseau")
    network_add.add_argument("nom", help="nom du réseau, ou identifiant du catalogue")
    network_add.add_argument("url", nargs="?", help="URL du gbfs.json (sinon : catalogue)")
    network_add.set_defaults(func=cmd_network_add)
    network_remove = network_sub.add_parser("remove", help="retire un réseau")
    network_remove.add_argument("nom", help="nom du réseau")
    network_remove.set_defaults(func=cmd_network_remove)
    network_default = network_sub.add_parser("default", help="change le réseau par défaut")
    network_default.add_argument("nom", help="nom du réseau")
    network_default.set_defaults(func=cmd_network_default)

    station = subparsers.add_parser("station", help="liste et recherche des stations")
    station_sub = station.add_subparsers(title="sous-commandes")

    station_list = station_sub.add_parser("list", parents=avec, help="liste toutes les stations")
    station_list.set_defaults(func=cmd_station_list)

    station_search = station_sub.add_parser(
        "search", parents=avec, help="cherche une station par son nom"
    )
    station_search.add_argument("texte", help="texte ou expression régulière")
    station_search.set_defaults(func=cmd_station_search)

    status = subparsers.add_parser(
        "status", parents=avec, help="résumé de l'état du réseau en temps réel"
    )
    status.set_defaults(func=cmd_status)

    alerts = subparsers.add_parser(
        "alerts",
        parents=avec,
        help="liste les stations vides, presque vides, pleines, presque pleines ou hors service",
    )
    alerts.add_argument(
        "--low-bikes",
        type=int,
        metavar="N",
        help="seuil de vélos pour une station vide ou presque vide",
    )
    alerts.add_argument(
        "--low-docks",
        type=int,
        metavar="N",
        help="seuil de places libres pour une station pleine ou presque pleine",
    )
    alerts.set_defaults(func=cmd_alerts)

    favorites = subparsers.add_parser(
        "favorites", parents=avec, help="affiche, ajoute et retire des favoris"
    )
    favorites.set_defaults(func=cmd_favorites)
    favorites_sub = favorites.add_subparsers(title="sous-commandes")

    favorites_add = favorites_sub.add_parser(
        "add", parents=avec, help="ajoute une station aux favoris"
    )
    favorites_add.add_argument("id", help="identifiant de la station")
    favorites_add.set_defaults(func=cmd_favorites_add)

    favorites_remove = favorites_sub.add_parser(
        "remove", parents=avec, help="retire une station des favoris"
    )
    favorites_remove.add_argument("id", help="identifiant de la station")
    favorites_remove.set_defaults(func=cmd_favorites_remove)

    dashboard = subparsers.add_parser(
        "dashboard", parents=avec, help="tableau de bord mis à jour en continu"
    )
    dashboard.add_argument(
        "--refresh",
        type=int,
        metavar="SECONDES",
        help="secondes entre deux mises à jour (minimum 60)",
    )
    dashboard.set_defaults(func=cmd_dashboard)

    collect = subparsers.add_parser("collect", parents=avec, help="enregistre l'état des stations")
    collect.add_argument(
        "--interval",
        type=int,
        metavar="SECONDES",
        help="secondes entre deux relevés (minimum 60)",
    )
    arret = collect.add_mutually_exclusive_group()
    arret.add_argument("--duration", metavar="DUREE", help="durée, par exemple 3h ou 90m")
    arret.add_argument(
        "--until",
        metavar="DATE",
        help='arrêt à une date, par exemple "2026-11-18 18:00"',
    )
    arret.add_argument("--once", action="store_true", help="un seul relevé, puis arrêt")
    collect.set_defaults(func=cmd_collect)

    history = subparsers.add_parser(
        "history", parents=avec, help="affiche les périodes enregistrées"
    )
    history.add_argument("--from", dest="debut", metavar="DATE", help="à partir de cette date")
    history.add_argument("--to", dest="fin", metavar="DATE", help="jusqu'à cette date")
    history.set_defaults(func=cmd_history)

    query = subparsers.add_parser("query", parents=avec, help="analyse l'historique")
    query.add_argument(
        "--metric",
        nargs="+",
        required=True,
        metavar="METRIQUE",
        help="avg_bikes, avg_docks, empty_rate, full_rate",
    )
    query.add_argument("--date", metavar="DATE", help="un seul jour (AAAA-MM-JJ)")
    query.add_argument("--from", dest="debut", metavar="DATE", help="début de l'intervalle")
    query.add_argument("--to", dest="fin", metavar="DATE", help="fin de l'intervalle")
    query.add_argument("--period", nargs="+", type=int, metavar="N", help="numéros de périodes")
    query.add_argument(
        "--days",
        metavar="JOURS",
        help="weekdays, weekend, ou une liste (lundi,mardi)",
    )
    query.add_argument("--hours", metavar="PLAGE", help="plage horaire, par exemple 7-9")
    query.add_argument("--station", metavar="ID", help="une seule station")
    query.add_argument("--by", choices=["station", "hour", "weekday", "day"], help="regroupement")
    query.add_argument("--top", type=int, metavar="N", help="garde les N premiers résultats")
    query.set_defaults(func=cmd_query)

    go = subparsers.add_parser(
        "go", parents=avec, help="prépare un trajet à vélo entre deux adresses"
    )
    go.add_argument("depart", help='adresse de départ, par exemple "Gare Lille Flandres"')
    go.add_argument("arrivee", help='adresse d\'arrivée, par exemple "Citadelle"')
    go.set_defaults(func=cmd_go)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée de la commande ``velo``.

    Les erreurs sont gérées ici, une seule fois pour toutes les commandes :
    un message clair et un code de sortie 1, jamais de trace d'exception.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    if not hasattr(args, "func"):
        parser.print_help()
        return 0

    try:
        if args.func is cmd_init:
            # Avant de lire la configuration : ainsi "velo init --force"
            # répare un config.yaml invalide au lieu d'échouer dessus.
            args.config_creee = creer_config(force=args.force)
        config = charger_config()
    except (ValueError, OSError) as erreur:
        configurer_logs("INFO", config_mod.CHEMIN_CONFIG.parent)
        LOG.error("configuration : %s", erreur)
        print(f"Erreur : {erreur}")
        return 1

    configurer_logs(config["logging"]["level"], Path(config["data"]["folder"]))
    try:
        nom_reseau = getattr(args, "network", None)
        if isinstance(nom_reseau, str):
            config["network"] = trouver_reseau(config, nom_reseau)
        return args.func(args, config)
    except TimeoutError:
        LOG.error("délai dépassé")
        print("Erreur : le serveur met trop de temps à répondre.")
    except URLError as erreur:
        LOG.error("réseau : %s", erreur)
        print("Erreur : impossible de se connecter au réseau.")
    except OSError as erreur:
        LOG.error("fichier : %s", erreur)
        print(f"Erreur de fichier : {erreur}")
    except (ValueError, re.error) as erreur:
        LOG.error("%s", erreur)
        print(f"Erreur : {erreur}")
    except (KeyError, TypeError):
        LOG.error("données invalides")
        print("Erreur : données invalides (réseau ou configuration).")
    except KeyboardInterrupt:
        print()
        return 0
    return 1
