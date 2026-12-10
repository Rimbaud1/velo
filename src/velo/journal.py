"""Journal de l'outil : console et fichier ``velo.log``."""

import logging
from pathlib import Path

LOG = logging.getLogger("velo")


def configurer_logs(niveau: str, dossier: Path) -> None:
    """Prépare le journal dans ``dossier/velo.log`` et sur la console.

    Le fichier reçoit tout à partir du niveau demandé. La console ne reçoit
    que les avertissements, pour laisser lisible le résultat des commandes
    (les erreurs y sont affichées par ``main``). Si le niveau demandé est plus
    sévère, la console le suit.
    """
    valeur = getattr(logging, niveau.upper())
    dossier.mkdir(parents=True, exist_ok=True)

    for handler in list(LOG.handlers):
        handler.close()
        LOG.removeHandler(handler)

    LOG.setLevel(valeur)
    formatteur = logging.Formatter(
        "%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    fichier = logging.FileHandler(dossier / "velo.log", encoding="utf-8")
    fichier.setLevel(valeur)
    fichier.setFormatter(formatteur)

    # WARNING = 30, INFO = 20 : on ne descend pas sous WARNING à l'écran.
    niveau_console = max(valeur, logging.WARNING)
    console = logging.StreamHandler()
    console.setLevel(niveau_console)
    console.setFormatter(formatteur)
    # Les erreurs sont déjà affichées par main() ("Erreur : ..."), on ne les répète pas.
    console.addFilter(lambda record: record.levelno < logging.ERROR)

    LOG.addHandler(fichier)
    LOG.addHandler(console)
