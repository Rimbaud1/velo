"""Affichage commun à status, favorites, alerts et au tableau de bord."""

from datetime import datetime

from velo.stations import calculer_alertes, etat_en_texte, resume_reseau


def formater_date(timestamp: int) -> str:
    """Renvoie un timestamp Unix sous forme de texte, par exemple "16/11/2026 à 12:05"."""
    return datetime.fromtimestamp(timestamp).strftime("%d/%m/%Y à %H:%M")


def pluriel(nombre: int, mot: str) -> str:
    """Renvoie "1 vélo" ou "3 vélos"."""
    return f"{nombre} {mot}" + ("s" if nombre > 1 else "")


def afficher_status(nom: str, date: int, etats: list[dict]) -> None:
    """Affiche le résumé du réseau (velo status)."""
    r = resume_reseau(etats)
    print(f"{nom} - données du {formater_date(date)}")
    print()
    print(
        f"Stations      en service {r['en_service']} / {r['total']}"
        f"    hors service {r['hors_service']}"
    )
    print(f"              vides {r['vides']}    pleines {r['pleines']}")
    print(f"Vélos         disponibles {r['velos']}    places libres {r['places']}")
    print(f"              taux de remplissage {r['taux']} %")


def variation(valeur: int, avant: int | None) -> str:
    """Renvoie la valeur et son évolution : "4 (+2)", "3 (-1)" ou "5"."""
    if avant is None or valeur == avant:
        return str(valeur)
    return f"{valeur} ({valeur - avant:+d})"


def afficher_favoris(
    favoris: list[str], etats: list[dict], noms: dict[str, str], precedent: dict | None = None
) -> None:
    """Affiche l'état des favoris.

    Avec ``precedent`` (états de la mise à jour d'avant, par identifiant),
    l'évolution des vélos et des places est affichée (tableau de bord).
    """
    etats_par_id = {etat["id"]: etat for etat in etats}
    largeur = max(6, *(len(station_id) + 2 for station_id in favoris))
    print(f"{'ID':<{largeur}}{'Station':<30}{'Vélos':>10}{'Places':>10}")
    for station_id in favoris:
        nom = noms.get(station_id, "?")
        etat = etats_par_id.get(station_id)
        if etat is None:
            print(f"{station_id:<{largeur}}{nom:<30}  pas de données")
            continue
        avant = (precedent or {}).get(station_id)
        velos = variation(etat["velos"], avant["velos"] if avant else None)
        places = variation(etat["places"], avant["places"] if avant else None)
        print(f"{station_id:<{largeur}}{nom:<30}{velos:>10}{places:>10}   {etat_en_texte(etat)}")


def afficher_alertes(
    etats: list[dict], noms: dict[str, str], seuil_velos: int, seuil_places: int
) -> None:
    """Affiche les alertes par type, par exemple "18 Rihour (0 place)"."""
    alertes = calculer_alertes(etats, seuil_velos, seuil_places)

    def nom(etat: dict) -> str:
        return f"{etat['id']} {noms.get(etat['id'], '?')}"

    textes = {
        "Hors service": [nom(e) for e in alertes["hors_service"]],
        "Vide ou presque": [f"{nom(e)} ({pluriel(e['velos'], 'vélo')})" for e in alertes["vide"]],
        "Pleine ou presque": [
            f"{nom(e)} ({pluriel(e['places'], 'place')})" for e in alertes["pleine"]
        ],
    }
    if not any(textes.values()):
        print("Aucune alerte.")
    for titre, stations in textes.items():
        if stations:
            print(f"{titre} ({len(stations)}) : {', '.join(stations)}")
