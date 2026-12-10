"""Calculs sur l'état des stations (sans affichage)."""

import unicodedata


def sans_accents(texte: str) -> str:
    """Enlève les accents : "Rép" devient "Rep"."""
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(lettre for lettre in decompose if not unicodedata.combining(lettre))


def hors_service(installee: bool, location: bool, retour: bool) -> bool:
    """Indique si une station est hors service.

    C'est le cas si elle n'est pas installée, ou si elle est bloquée :
    on ne peut ni y prendre ni y rendre un vélo. Une station qui accepte
    encore l'un des deux reste en service.
    """
    return not installee or not (location or retour)


def est_hors_service(etat: dict) -> bool:
    """Indique si une station (état venant de ``station_status``) est hors service."""
    return hors_service(etat["installee"], etat["location"], etat["retour"])


def calculer_alertes(etats: list, seuil_velos: int, seuil_places: int) -> dict:
    """Range les stations à problème en trois listes : hors service, vide, pleine.

    Une station hors service n'est pas signalée une seconde fois comme vide ou pleine.
    """
    alertes = {"hors_service": [], "vide": [], "pleine": []}
    for etat in etats:
        if est_hors_service(etat):
            alertes["hors_service"].append(etat)
            continue
        if etat["velos"] <= seuil_velos:
            alertes["vide"].append(etat)
        if etat["places"] <= seuil_places:
            alertes["pleine"].append(etat)
    return alertes


def resume_reseau(etats: list) -> dict:
    """Renvoie les chiffres globaux du réseau affichés par ``velo status``."""
    en_service = [etat for etat in etats if not est_hors_service(etat)]
    velos = sum(etat["velos"] for etat in en_service)
    places = sum(etat["places"] for etat in en_service)

    taux = round(100 * velos / (velos + places)) if velos + places > 0 else 0

    return {
        "total": len(etats),
        "en_service": len(en_service),
        "hors_service": len(etats) - len(en_service),
        "vides": sum(1 for etat in en_service if etat["velos"] == 0),
        "pleines": sum(1 for etat in en_service if etat["places"] == 0),
        "velos": velos,
        "places": places,
        "taux": taux,
    }


def etat_en_texte(etat: dict) -> str:
    """Renvoie "hors service", "vide", "pleine" ou "" pour une station."""
    if est_hors_service(etat):
        return "hors service"
    if etat["velos"] == 0:
        return "vide"
    if etat["places"] == 0:
        return "pleine"
    return ""
