"""Tests du catalogue des réseaux, sur un petit CSV écrit à la main."""

import pytest

from velo.catalogue import chercher, lire_catalogue, trouver

CSV = (
    "Country Code,Name,Location,System ID,Auto-Discovery URL,Authentication Type\n"
    "FR,Vélib' Metropole,Paris,Paris,https://velib.fr/gbfs.json,\n"
    "FR,Vélo'v,Lyon,velov,https://velov.fr/gbfs.json,\n"
    "US,Secret Bikes,Nowhere,secret,https://s.com/gbfs.json,api_key\n"
    "FR,Sans URL,Nulle part,vide,,\n"
)


def test_recherche_dans_le_catalogue() -> None:
    reseaux = lire_catalogue(CSV)
    assert [r["id"] for r in reseaux] == ["Paris", "velov", "secret"]
    assert [r["id"] for r in chercher(reseaux, "velib")] == ["Paris"]
    assert trouver(reseaux, "Vélo'v")["url"] == "https://velov.fr/gbfs.json"
    with pytest.raises(ValueError, match="clé"):
        trouver(reseaux, "secret")
