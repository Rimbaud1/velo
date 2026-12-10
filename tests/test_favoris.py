"""Tests des favoris (les cas simples sont testés par la commande, dans test_cli)."""

import pytest

from velo.favoris import ajouter_favori, lire_favoris


def test_dix_favoris_au_maximum(tmp_path) -> None:
    assert lire_favoris(tmp_path) == []
    ids = {str(i) for i in range(11)}
    for i in range(10):
        ajouter_favori(tmp_path, str(i), ids)
    with pytest.raises(ValueError, match="10 favoris maximum"):
        ajouter_favori(tmp_path, "10", ids)
