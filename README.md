# Vélo

Outil en ligne de commande pour les vélos en libre-service (données ouvertes GBFS).
Le réseau par défaut est V'Lille, mais on peut ajouter n'importe quel réseau GBFS
(Vélib', Bicing...). On peut voir l'état des stations, garder des favoris,
enregistrer l'historique, l'interroger ensuite et préparer un trajet.

## Installation

Il faut [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
git clone <url-du-depot>
cd projetprogintegre
uv tool install .
velo init
```

`velo init` crée la configuration, le dossier de données, et vérifie la
connexion. Si le réseau ne répond pas, les dossiers sont quand même créés :
on relance `velo refresh` plus tard.

Pour travailler sur le code :

```bash
uv sync
uv run velo --help
uv run pytest
uv run ruff check
```

## Fichiers

| Fichier | Rôle |
|---|---|
| `~/.config/velo/config.yaml` | réglages, modifiables à la main |
| `~/.local/share/velo/<réseau>/` | stations, favoris, historique (un dossier par réseau, ex. `vlille`) |
| `~/.local/share/velo/velo.log` | journal |

L'URL du flux n'est écrite que dans `config.yaml`
(`https://media.ilevia.fr/opendata/gbfs.json`). Les autres adresses sont lues
dans `gbfs.json`.

Si un réglage est absent, la valeur par défaut du code est utilisée.
Si un réglage est du mauvais type, la commande s'arrête et cite le nom du
réglage (`alerts.low_bikes`, etc.). Pour une option de commande, l'ordre est :
option, puis `config.yaml`, puis la valeur par défaut.

Les messages de résultat sont affichés normalement. Le suivi (téléchargement,
ligne de CSV ignorée, erreur réseau pendant une collecte) passe par `logging`,
dans `velo.log` et, pour les avertissements et les erreurs, aussi dans le
terminal. Le niveau se change avec `logging.level`.

## Commandes

### velo init

`velo init` prépare l'outil. `velo init --force` réécrit `config.yaml`.

### velo refresh

Retélécharge `system_information`, `station_information` et `vehicle_types`.
À lancer quand une commande dit que ces fichiers sont anciens (7 jours par défaut).

### velo status

Résumé du réseau au moment de la commande. L'état des stations est retéléchargé
à chaque fois. Les vélos et le taux de remplissage ne comptent que les stations
en service.

### velo station

```bash
velo station search gare
velo station list
```

La recherche est une expression régulière, insensible à la casse et aux
accents : on enlève les accents du texte cherché et des noms avant de comparer.
`gare` trouve `Gare Lille Flandres`, `republique` trouve `République`.
La recherche est partielle (`flandres` suffit), et on peut utiliser une vraie
regex (`^gare`, `flandres|europe`). S'il n'y a aucun résultat, la commande
s'arrête avec le code 1.

### velo favorites

```bash
velo favorites
velo favorites add 43
velo favorites remove 43
```

Les favoris sont dans `vlille/favorites.json`, pas dans la configuration.
Maximum 10. Erreur si l'identifiant n'existe pas, s'il est déjà en favori,
ou s'il n'y est pas au moment de le retirer.

### velo alerts

```bash
velo alerts
velo alerts --low-bikes 5 --low-docks 1
```

Trois groupes : hors service, vide ou presque, pleine ou presque.
Une station hors service n'est pas aussi affichée comme vide ou pleine.
Exemple : `18 Rihour (0 place)`.

### velo dashboard

```bash
velo dashboard
velo dashboard --refresh 60
```

Écran mis à jour tout seul (60 secondes minimum), avec Rich :

- en-tête : réseau, date des données, temps avant la prochaine mise à jour ;
- quatre cartes : stations en service, vélos, places, taux de remplissage
  (avec une barre) ;
- favoris, avec l'évolution depuis la mise à jour précédente
  (`▲2` en vert, `▼1` en rouge) et leur état en couleur ;
- trois colonnes d'alertes (hors service, vide, pleine), les cas les plus
  graves en premier, 8 stations au plus par colonne pour que l'écran tienne
  dans le terminal (`velo alerts` donne la liste complète).

En cas d'erreur réseau, les dernières données restent affichées avec un
avertissement. On quitte avec Ctrl+C. Le code est dans `dashboard.py` et
réutilise les calculs de `velo status`, `velo favorites` et `velo alerts`.

### velo collect

```bash
velo collect
velo collect --interval 120
velo collect --duration 3h
velo collect --until "2026-11-18 18:00"
velo collect --once
```

Enregistre toutes les stations dans `vlille/history/AAAA-MM-JJ.csv`.
Sans option, la collecte tourne jusqu'à Ctrl+C. `--duration` accepte `3h`,
`90m` ou un nombre de secondes. L'intervalle minimum est 60 secondes.

Un relevé n'est pas réécrit si sa date `last_updated` est la même que le
relevé précédent. Une erreur réseau est journalisée et la collecte réessaie.
À la fin, même après Ctrl+C, un bilan affiche le nombre de relevés, le début
et la fin.

### velo history

```bash
velo history
velo history --from 2026-11-18 --to 2026-11-20
```

Liste les périodes. Une période continue tant que deux relevés se suivent
à moins de trois fois l'intervalle de collecte (2 minutes par défaut, donc
6 minutes). Un oubli de relevé ne coupe pas la période, une vraie pause si.
Si la collecte a été lancée avec un autre `--interval`, on prend l'écart
habituel (médian) entre deux relevés à la place, s'il est plus grand :
sinon une collecte à `--interval 300` serait coupée à chaque relevé.
Une période peut couvrir deux fichiers, et un fichier peut contenir plusieurs
périodes.

### velo query

```bash
velo query --metric empty_rate --days weekdays --hours 7-9 --by station --top 3
```

Métriques : `avg_bikes`, `avg_docks`, `empty_rate`, `full_rate`.
On peut en demander plusieurs.

Filtres, tous combinés :

- `--date 2026-11-18`
- `--from` et `--to` (`AAAA-MM-JJ` ou `AAAA-MM-JJ HH:MM`)
- `--period 1 2` (les numéros de `velo history`)
- `--days weekdays`, `weekend`, ou `lundi,mardi`
- `--hours 7-9` (7 h et 9 h comprises)
- `--station 43`

`--by` regroupe par `station`, `hour`, `weekday` ou `day`.
`--top N` garde les N plus grandes valeurs de la première métrique.

Le nombre de relevés utilisés est affiché. Les trous ne sont pas comblés.
Les lignes d'une station hors service sont écartées : une station fermée
avec 0 vélo n'est pas « vide », elle fausserait `empty_rate`.
S'il y a une interruption dans la sélection, un avertissement est affiché.
S'il n'y a aucune donnée, la commande montre les périodes disponibles et
s'arrête avec le code 1.

### velo network (fonctionnalité avancée : plusieurs réseaux)

```bash
velo network list                      # réseaux connus, * = défaut
velo network search lyon               # cherche dans le catalogue mondial GBFS
velo network add Paris                 # ajoute Vélib' depuis le catalogue
velo network add Bicing https://barcelona.publicbikesystem.net/customer/gbfs/v3.0/gbfs.json
velo network default velibmetropole    # change le réseau par défaut
velo network remove bicing
velo status --network bicing           # --network marche sur toutes les commandes
velo refresh                           # met à jour tous les réseaux
velo refresh --network vlille bicing
```

Les réseaux sont écrits dans `config.yaml` : `network` est le réseau par
défaut, `networks` la liste des autres. Chaque réseau a son dossier (favoris
et historique séparés). Le nom court d'un réseau est son nom sans accent,
espace ni ponctuation : `Vélib' Metropole` devient `velibmetropole`.

L'ajout télécharge les trois fichiers du réseau : si l'URL n'est pas un flux
GBFS, le réseau n'est pas ajouté.

**Catalogue mondial.** `velo network search` lit le catalogue officiel de
MobilityData (`systems.csv`, plus de 900 réseaux, URL dans `catalog.url`).
On cherche par nom, ville, pays ou identifiant (regex, sans accent ni casse),
puis `velo network add <identifiant>` ajoute le réseau sans chercher son URL.
Les réseaux qui demandent une clé d'accès ne sont pas pris en charge.

**Versions de GBFS.** Pour accepter n'importe quel réseau, la lecture tolère :

- GBFS 1.x : booléens `0`/`1`, identifiants numériques, `last_updated` absent
  (on prend alors le `last_reported` le plus récent) ;
- GBFS 3.0 : liste des fichiers sans langue, dates en texte ISO 8601, noms
  traduits (on prend le français s'il existe), `num_vehicles_available` ;
- `vehicle_types` absent (il est facultatif dans GBFS).

Testé en vrai sur V'Lille (2.3), Vélib' (1.0) et Bicing (3.0).

### velo go (fonctionnalité avancée : trajet entre deux adresses)

```bash
velo go "Gare Lille Flandres" "Citadelle de Lille"
velo go "Tour Eiffel" "Gare de Lyon" --network velibmetropole
```

```
Trajet V'Lille : Gare Lille Flandres -> Citadelle de Lille

  à pied       80 m  jusqu'à 25 Gare Lille Flandres (1 vélo)                   1 min
  à vélo     1,6 km  jusqu'à 15 Esplanade (22 places)                          6 min
  à pied      590 m  jusqu'à l'arrivée                                         7 min
  Total : environ 14 min (distances à vol d'oiseau)
  Info : Flandres Euralille est plus proche, mais sans vélo à prendre.

Itinéraire à vélo : https://www.openstreetmap.org/directions?...
```

1. Les deux adresses sont trouvées avec Nominatim (OpenStreetMap, gratuit et
   sans clé), seulement dans la zone des stations du réseau.
2. Le départ est la station la plus proche **en service**, qui autorise la
   location et qui a au moins un vélo. L'arrivée est la plus proche qui
   autorise le retour et qui a au moins une place.
3. Les distances sont à vol d'oiseau (formule de haversine), à 5 km/h à pied
   et 15 km/h à vélo. Si une station plus proche a été sautée, on le dit.
4. Un lien OpenStreetMap donne le vrai itinéraire à vélo.

Les URL (géocodage et carte) sont dans la section `go` de `config.yaml`.

## Choix

- **Hors service** : la station n'est pas installée (`is_installed` faux), ou
  elle est bloquée : on ne peut ni y prendre ni y rendre un vélo
  (`is_renting` et `is_returning` faux tous les deux). Une station qui accepte
  encore l'un des deux reste utile, elle est donc en service. `velo go` vérifie
  en plus `is_renting` pour le départ et `is_returning` pour l'arrivée.
- **Vide ou presque** (alertes) : vélos ≤ `alerts.low_bikes` (2 par défaut).
- **Pleine ou presque** : places libres ≤ `alerts.low_docks` (2 par défaut).
- **Vide et pleine** dans `velo status`, les favoris et les métriques :
  exactement 0 vélo ou 0 place, pour une station en service. Les relevés
  d'une station hors service ne comptent pas dans `velo query`.
- **Taux de remplissage** de `velo status` : vélos / (vélos + places) des
  stations en service seulement.
- **Âge des fichiers** : date de modification de `station_information.json`.
- **Recherche** : regex, sans casse ni accents, partielle.
- **Périodes** : écart strictement inférieur à 3 × l'intervalle de collecte
  (le plus grand entre `collect.interval_seconds` et l'écart médian réel).
- **Dates du CSV** : une ligne sans décalage horaire est ignorée (et
  journalisée), car on ne peut pas la comparer aux autres.

## Fonctionnalités avancées

- Plusieurs réseaux (`velo network`, `--network`), avec le catalogue mondial
  GBFS et la lecture des versions 1.x, 2.x et 3.0.
- Trajet entre deux adresses (`velo go`).

Les deux sont testées (`tests/test_cli.py`, `tests/test_catalogue.py`,
`tests/test_trajet.py`, `tests/test_gbfs.py`), sans appel réseau.
