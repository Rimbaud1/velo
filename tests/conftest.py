"""Isolation des tests : rien n'est écrit dans le vrai dossier personnel."""

import logging
from pathlib import Path

import pytest

from velo.journal import LOG


@pytest.fixture(autouse=True)
def isole(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirige la configuration et le dossier personnel vers un dossier temporaire."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    chemin = tmp_path / ".config" / "velo" / "config.yaml"
    monkeypatch.setattr("velo.config.CHEMIN_CONFIG", chemin)
    for handler in list(LOG.handlers):
        handler.close()
        LOG.removeHandler(handler)
    LOG.setLevel(logging.INFO)
    yield tmp_path
    for handler in list(LOG.handlers):
        handler.close()
        LOG.removeHandler(handler)
