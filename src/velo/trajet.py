"""Calculs de ``velo go`` : adresse -> station de départ -> station d'arrivée -> adresse."""

import math
import urllib.parse

from velo.stations import est_hors_service
from velo.web import telecharger_json

VITESSE_MARCHE = 5  # km/h
VITESSE_VELO = 15  # km/h


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance à vol d'oiseau entre deux points, en mètres (formule de haversine)."""
    rayon = 6_371_000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * rayon * math.asin(math.sqrt(a))


def minutes(distance: float, vitesse_kmh: int) -> int:
    """Temps de parcours en minutes (au moins 1)."""
    return max(1, round(distance / 1000 / vitesse_kmh * 60))


def zone_du_reseau(stations: list[dict]) -> tuple[float, float, float, float]:
    """Renvoie (lon min, lat max, lon max, lat min) des stations, avec une petite marge."""
    lats = [s["lat"] for s in stations if s["lat"] is not None]
    lons = [s["lon"] for s in stations if s["lon"] is not None]
    if not lats or not lons:
        raise ValueError("les stations de ce réseau n'ont pas de coordonnées.")
    marge = 0.02  # environ 2 km
    return min(lons) - marge, max(lats) + marge, max(lons) + marge, min(lats) - marge


def geocoder(url: str, adresse: str, zone: tuple[float, float, float, float]) -> dict:
    """Cherche une adresse (API Nominatim d'OpenStreetMap), seulement dans la zone du réseau.

    Renvoie ``{"lat", "lon", "nom"}``.
    """
    parametres = urllib.parse.urlencode(
        {
            "q": adresse,
            "format": "json",
            "limit": 1,
            "viewbox": ",".join(str(x) for x in zone),
            "bounded": 1,
        }
    )
    resultats = telecharger_json(f"{url}?{parametres}")
    if not isinstance(resultats, list) or not resultats:
        raise ValueError(f"adresse introuvable près du réseau : {adresse}.")
    try:
        premier = resultats[0]
        return {
            "lat": float(premier["lat"]),
            "lon": float(premier["lon"]),
            "nom": str(premier.get("display_name", adresse)),
        }
    except (KeyError, TypeError, ValueError) as erreur:
        raise ValueError("réponse invalide du service de géocodage.") from erreur


def stations_proches(stations: list[dict], etats: list[dict], point: dict) -> list[dict]:
    """Renvoie les stations en service, de la plus proche à la plus lointaine.

    Chaque station reçoit son ``etat`` et sa ``distance`` (en mètres) au point.
    """
    etats_par_id = {etat["id"]: etat for etat in etats}
    proches = []
    for station in stations:
        etat = etats_par_id.get(station["id"])
        if etat is None or station["lat"] is None or station["lon"] is None:
            continue
        if est_hors_service(etat):
            continue
        distance = distance_m(point["lat"], point["lon"], station["lat"], station["lon"])
        proches.append({**station, "etat": etat, "distance": distance})
    return sorted(proches, key=lambda s: s["distance"])


def choisir_depart(proches: list[dict]) -> dict | None:
    """Station la plus proche où l'on peut prendre un vélo."""
    for station in proches:
        if station["etat"]["location"] and station["etat"]["velos"] > 0:
            return station
    return None


def choisir_arrivee(proches: list[dict]) -> dict | None:
    """Station la plus proche où l'on peut rendre un vélo."""
    for station in proches:
        if station["etat"]["retour"] and station["etat"]["places"] > 0:
            return station
    return None
