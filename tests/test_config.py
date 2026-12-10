"""Tests de la configuration."""

import pytest

from velo.config import charger_config


def ecrire(tmp_path, texte: str) -> None:
    chemin = tmp_path / ".config" / "velo" / "config.yaml"
    chemin.parent.mkdir(parents=True)
    chemin.write_text(texte, encoding="utf-8")


def test_un_reglage_absent_prend_la_valeur_par_defaut(tmp_path) -> None:
    assert charger_config()["network"]["name"] == "V'Lille"
    ecrire(tmp_path, "alerts:\n  low_bikes: 5\ncollect:\n")
    config = charger_config()
    assert config["alerts"]["low_bikes"] == 5
    assert config["alerts"]["low_docks"] == 2
    assert config["collect"]["interval_seconds"] == 120


def test_un_reglage_invalide_est_nomme(tmp_path) -> None:
    ecrire(tmp_path, "collect:\n  interval_seconds: 30\n")
    with pytest.raises(ValueError, match="collect.interval_seconds"):
        charger_config()
