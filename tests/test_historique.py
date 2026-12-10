"""Tests de l'historique, sur de petits CSV écrits à la main."""

from datetime import datetime

from velo.historique import (
    a_des_trous,
    calculer_periodes,
    ecrire_releve,
    jours_demandes,
    lire_releves,
    selectionner,
    seuil_periodes,
    valeur_metrique,
)

ENTETE = "timestamp,station_id,bikes,docks,is_installed,is_renting,is_returning,last_reported\n"


def local(jour: int, heure: int, minute: int = 0) -> datetime:
    """Heure locale en novembre 2026, pour que le CSV reste sur la date demandée."""
    return datetime(2026, 11, jour, heure, minute).astimezone()


def etat(identifiant: str, velos: int, places: int) -> dict:
    return {"id": identifiant, "velos": velos, "places": places, "installee": True,
            "location": True, "retour": True, "reporte": 100}


def ecrire_csv(tmp_path, lignes: str) -> None:
    dossier = tmp_path / "history"
    dossier.mkdir()
    (dossier / "2026-11-18.csv").write_text(ENTETE + lignes, encoding="utf-8", newline="")


def test_ecriture_et_lecture(tmp_path) -> None:
    ecrire_releve(tmp_path, local(18, 8, 0), [etat("42", 3, 17)])
    ecrire_releve(tmp_path, local(18, 8, 2), [etat("42", 0, 20)])
    # Deux relevés le même jour : un seul fichier, un seul en-tête.
    texte = (tmp_path / "history" / "2026-11-18.csv").read_text(encoding="utf-8")
    assert texte.count("timestamp,station_id") == 1
    releves = lire_releves(tmp_path)
    assert [r["bikes"] for r in releves] == [3, 0]
    assert releves[0]["is_installed"] is True


def test_une_ligne_invalide_est_ignoree(tmp_path) -> None:
    ecrire_csv(
        tmp_path,
        "2026-11-18T08:00:00+01:00,1,2,3,true,true,true,2026-11-18T08:00:00+01:00\n"
        "pas une date,1,2,3,true,true,true,2026-11-18T08:00:00+01:00\n"
        # Date sans fuseau : impossible à comparer aux autres, refusée.
        "2026-11-18T08:02:00,1,2,3,true,true,true,2026-11-18T08:00:00\n",
    )
    assert len(lire_releves(tmp_path)) == 1


def test_periodes_et_minuit(tmp_path) -> None:
    # 2 minutes d'écart : même période, même si on change de jour.
    ecrire_releve(tmp_path, local(18, 23, 59), [etat("1", 1, 1)])
    ecrire_releve(tmp_path, local(19, 0, 1), [etat("1", 0, 2)])
    # 3 heures plus tard : nouvelle période (seuil = 3 x 120 s).
    ecrire_releve(tmp_path, local(19, 3, 0), [etat("1", 4, 0)])
    releves = lire_releves(tmp_path)
    periodes = calculer_periodes(releves, 360)
    assert [p["nb"] for p in periodes] == [2, 1]
    assert a_des_trous(releves, 360) is True


def test_le_seuil_suit_l_intervalle_reel() -> None:
    # Collecte lancée avec --interval 300 alors que la config dit 120 :
    # l'écart habituel (5 min) l'emporte, tout reste dans une période.
    releves = [{"timestamp": local(18, 8, minute)} for minute in (0, 5, 10, 15)]
    assert seuil_periodes(releves, 120) == 900
    assert len(calculer_periodes(releves, 900)) == 1


def test_selection_et_metriques(tmp_path) -> None:
    ecrire_csv(
        tmp_path,
        # Mercredi 18 à 8 h : station 2 vide, station 3 hors service (écartée).
        "2026-11-18T08:00:00+01:00,2,0,10,true,true,true,2026-11-18T08:00:00+01:00\n"
        "2026-11-18T08:00:00+01:00,3,0,10,true,false,false,2026-11-18T08:00:00+01:00\n"
        # Mercredi 18 à 12 h : hors de la plage 7-9.
        "2026-11-18T12:00:00+01:00,2,6,4,true,true,true,2026-11-18T12:00:00+01:00\n",
    )
    releves = lire_releves(tmp_path)
    periodes = calculer_periodes(releves, 360)
    choisis = selectionner(
        releves, periodes, jours=jours_demandes("weekdays"), heure_min=7, heure_max=9
    )
    assert [ligne["station_id"] for ligne in choisis] == ["2"]
    assert valeur_metrique("empty_rate", choisis) == 100
    assert selectionner(releves, periodes, jours=jours_demandes("weekend")) == []
