"""Tests des calculs sur l'état des stations."""

from velo.stations import etat_en_texte, resume_reseau


def etat(velos: int, places: int, installee: bool = True, location: bool = True,
         retour: bool = True) -> dict:
    return {"id": "1", "velos": velos, "places": places, "installee": installee,
            "location": location, "retour": retour}


def test_etat_d_une_station() -> None:
    assert etat_en_texte(etat(0, 5)) == "vide"
    assert etat_en_texte(etat(5, 0)) == "pleine"
    assert etat_en_texte(etat(3, 3)) == ""
    assert etat_en_texte(etat(0, 0, installee=False)) == "hors service"
    assert etat_en_texte(etat(0, 0, location=False, retour=False)) == "hors service"
    # On peut encore rendre un vélo : la station reste en service.
    assert etat_en_texte(etat(0, 5, location=False)) == "vide"


def test_le_resume_ignore_les_stations_hors_service() -> None:
    r = resume_reseau([etat(1, 3), etat(9, 9, installee=False)])
    assert (r["en_service"], r["hors_service"]) == (1, 1)
    assert (r["velos"], r["places"], r["taux"]) == (1, 3, 25)
