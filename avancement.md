# Avancement

## Commandes

- [x] **init** : crée config.yaml + dossier de données, télécharge les 3 fichiers GBFS. `--force` pour écraser la config.
- [x] **refresh** : retélécharge les 3 fichiers GBFS, affiche la date et le nb de stations.
- [x] **status** : résumé du réseau (en service / hors service / vides / pleines, vélos, places, taux).
  - [x] affichage
  - [x] avertissement si les fichiers GBFS ont plus de `max_age_days` → « lancez velo refresh »
- [x] **station search / list** : chercher une station par regex / lister toutes les stations.
- [x] **favorites** : afficher / `add <id>` / `remove <id>`. Max 10, fichier à part (pas dans config.yaml). Erreur si id inconnu, déjà favori, pas favori.
- [x] **alerts** : hors service, vide ou presque, pleine ou presque. Options `--low-bikes`, `--low-docks`.
- [x] **dashboard** : status + favoris + alertes, rafraîchi toutes les N s (min 60). Garde les données si erreur réseau. Ctrl+C pour quitter.
- [x] **collect** : un relevé toutes les N s dans `history/AAAA-MM-JJ.csv`. Options `--interval`, `--duration`, `--until`, `--once`. Pas de doublon de `last_updated`, bilan à la fin.
- [x] **history** : liste des périodes (début, fin, durée, nb relevés). `--from`, `--to`.
- [x] **query** : métriques `avg_bikes`, `avg_docks`, `empty_rate`, `full_rate` sur une sélection (`--date`, `--from/--to`, `--period`, `--days`, `--hours`, `--station`), `--by`, `--top`.

## Bonus

- [x] **plusieurs réseaux** : `velo network list/add/remove/default/search`, `--network` partout, un dossier par réseau.
- [x] **catalogue mondial** : `velo network search` + `velo network add <id>` sans URL.
- [x] **GBFS 1.x / 2.x / 3.0** : booléens 0/1, dates en texte, noms traduits, vehicle_types facultatif.
- [x] **velo go** : trajet adresse -> station avec vélo -> station avec place -> adresse.

## Corrections

- [x] hors service = non installée, ou ni location ni retour.
- [x] query n'utilise plus les relevés hors service (une station fermée à 0 vélo faussait empty_rate).
- [x] `velo init --force` répare une config invalide.
- [x] ligne CSV sans fuseau horaire ignorée (faisait planter history et query).
- [x] seuil des périodes basé sur l'écart réel si collect a tourné avec un autre --interval.
- [x] section vide dans config.yaml = valeurs par défaut.
- [x] erreurs plus affichées en double (log console + message).

## Le reste

- [x] config.yaml lu par toutes les commandes (valeur par défaut si un réglage manque)
- [x] erreurs : message clair + code 1, pas de trace (géré dans `main()`)
- [x] vérifier le type de chaque réglage et nommer le réglage fautif (ex : `low_bikes: abc`)
- [x] `logging` vers la console (avertissements et erreurs) et un fichier de log
- [x] tests pytest (API simulée, petits fichiers à la main)
- [x] README : installation, chaque commande, nos choix (états d'une station, regex, seuil des périodes)
- [ ] vidéo de démo (8-10 min)

## Nos choix (à reporter dans le README)

- Hors service : `is_installed` faux, ou `is_renting` et `is_returning` faux tous les deux.
- Vide ou presque : vélos ≤ `low_bikes`. Pleine ou presque : places ≤ `low_docks`.
- Dans status, les favoris et les métriques, vide = 0 vélo et pleine = 0 place.
- Taux de remplissage : calculé sur les stations en service seulement.
- Recherche : regex, insensible à la casse et aux accents.
- Période : deux relevés restent ensemble si l'écart est < 3 × l'intervalle de collecte.
- Heures `7-9` : de 7 h à 9 h, bornes comprises.
- Âge des fichiers GBFS (avertissement de status) : date de modification de `station_information.json`.
- Config : `~/.config/velo/config.yaml`, données : `~/.local/share/velo/<réseau>/`.
- Favoris : `~/.local/share/velo/<réseau>/favorites.json`.
- Journal : `~/.local/share/velo/velo.log`. La console ne montre que warning et error.
