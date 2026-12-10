# GBFS Ilevia/V'Lille - Informations pour le projet

> Documentation complète des données GBFS disponibles pour le projet `velo`.
> **Source** : `https://media.ilevia.fr/opendata/`

---

## 📡 Endpoints GBFS

| Feed | URL | Description |
|------|-----|-------------|
| **Auto-discovery** | `https://media.ilevia.fr/opendata/gbfs.json` | Fichier racine qui liste tous les feeds disponibles |
| **station_information** | `https://media.ilevia.fr/opendata/station_information.json` | Données statiques des stations |
| **station_status** | `https://media.ilevia.fr/opendata/station_status.json` | État en temps réel des stations |
| **vehicle_types** | `https://media.ilevia.fr/opendata/vehicle_types.json` | Types de véhicules disponibles |
| **system_information** | `https://media.ilevia.fr/opendata/system_information.json` | Informations générales sur le système |

---

## 📦 Structure des feeds

---

### 1. `station_information.json`
**Données statiques des stations** - Ne change pas souvent.

**Structure JSON :**
```json
{
  "ttl": 0,
  "version": "2.3",
  "last_updated": 1795508223,
  "data": {
    "stations": [
      {
        "station_id": "1",
        "name": "Metropole Europeenne de Lille (CB)",
        "lat": 50.641926,
        "lon": 3.075992,
        "capacity": 36,
        "post_code": "59000",
        "parking_type": "street_parking",
        "parking_hoop": true,
        "is_virtual_station": false
      }
    ]
  }
}
```

**Champs disponibles :**

| Champ | Type | Description | Exemple |
|-------|------|-------------|---------|
| `station_id` | string | Identifiant unique de la station | `"1"`, `"25"` |
| `name` | string | Nom de la station | `"Gare Lille Flandres"` |
| `lat` | float | Latitude (WGS84) | `50.636399` |
| `lon` | float | Longitude (WGS84) | `3.069354` |
| `capacity` | int | Nombre total de docks | `32` |
| `post_code` | string | Code postal | `"59000"` |
| `parking_type` | string | Type de parking | `"street_parking"` |
| `parking_hoop` | bool | Présence d'arceaux de parking | `true`/`false` |
| `is_virtual_station` | bool | Station virtuelle (sans infrastructure physique) | `false` |

---

### 2. `station_status.json`
**État en temps réel des stations** - Mise à jour fréquente.

**Structure JSON :**
```json
{
  "ttl": 0,
  "version": "2.3",
  "last_updated": 1795508225,
  "data": {
    "stations": [
      {
        "station_id": "2",
        "num_bikes_available": 30,
        "num_docks_available": 1,
        "vehicle_types_available": [
          {
            "vehicle_type_id": "bike",
            "count": 30
          }
        ],
        "is_installed": true,
        "is_renting": true,
        "is_returning": true,
        "last_reported": 1795508032
      }
    ]
  }
}
```

**Champs disponibles :**

| Champ | Type | Description | Exemple |
|-------|------|-------------|---------|
| `station_id` | string | Correspond à `station_id` dans `station_information` | `"2"` |
| `num_bikes_available` | int | Nombre de vélos disponibles | `30` |
| `num_docks_available` | int | Nombre de docks libres | `1` |
| `vehicle_types_available` | array | Détail par type de véhicule (voir ci-dessous) | `[{"vehicle_type_id": "bike", "count": 30}]` |
| `is_installed` | bool | Station physique installée | `true` |
| `is_renting` | bool | Location de vélos possible | `true` |
| `is_returning` | bool | Retour de vélos possible | `true` |
| `last_reported` | int | Timestamp Unix du dernier rapport | `1795508032` |

**Structure de `vehicle_types_available` :**
```json
{
  "vehicle_type_id": "bike",
  "count": 30
}
```

---

### 3. `vehicle_types.json`
**Types de véhicules disponibles dans le système.**

**Structure JSON :**
```json
{
  "ttl": 0,
  "version": "2.3",
  "last_updated": 1795508225,
  "data": {
    "vehicle_types": [
      {
        "vehicle_type_id": "bike",
        "form_factor": "bicycle",
        "propulsion_type": "human"
      }
    ]
  }
}
```

**Champs disponibles :**

| Champ | Type | Description | Exemple |
|-------|------|-------------|---------|
| `vehicle_type_id` | string | Identifiant du type de véhicule | `"bike"` |
| `form_factor` | string | Facteur de forme | `"bicycle"` |
| `propulsion_type` | string | Type de propulsion | `"human"` |

> ⚠️ **Note** : Actuellement, seul le type `"bike"` (vélo classique) est disponible dans le feed V'Lille.

---

### 4. `system_information.json`
**Informations générales sur le système V'Lille.**

**Structure JSON :**
```json
{
  "ttl": 0,
  "version": "2.3",
  "last_updated": 1795508227,
  "data": {
    "language": "fr",
    "timezone": "Europe/Paris",
    "system_id": "v_lille",
    "name": "V'lille"
  }
}
```

**Champs disponibles :**

| Champ | Type | Description | Exemple |
|-------|------|-------------|---------|
| `system_id` | string | Identifiant du système | `"v_lille"` |
| `name` | string | Nom du système | `"V'lille"` |
| `language` | string | Langue principale | `"fr"` |
| `timezone` | string | Fuseau horaire | `"Europe/Paris"` |

---

## 🎯 Commandes CLI suggérées

---

### 1. `velo stations`
**Lister les stations avec filtrage et tri.**

| Argument | Type | Description | Exemple |
|----------|------|-------------|---------|
| `--all` | flag | Afficher toutes les stations | `velo stations --all` |
| `--id STATION_ID` | string | Filtrer par ID de station | `velo stations --id 25` |
| `--name NAME` | string | Recherche par nom (partiel ou exact) | `velo stations --name "Gare"` |
| `--post-code CODE` | string | Filtrer par code postal | `velo stations --post-code 59000` |
| `--lat LAT --lon LON` | float | Coordonnées de référence pour recherche géographique | `velo stations --lat 50.636 --lon 3.069` |
| `--radius KM` | float | Rayon en kilomètres autour des coordonnées | `velo stations --lat 50.636 --lon 3.069 --radius 1` |
| `--capacity MIN` | int | Stations avec capacité ≥ MIN | `velo stations --capacity 20` |
| `--limit N` | int | Limiter à N résultats | `velo stations --limit 10` |
| `--sort {id,name,capacity,lat,lon}` | choice | Tri des résultats | `velo stations --sort name` |
| `--format {table,json,csv}` | choice | Format de sortie | `velo stations --format json` |
| `--with-status` | flag | Inclure l'état en temps réel (nécessite croisement avec `station_status`) | `velo stations --with-status` |

---

### 2. `velo status`
**Afficher l'état en temps réel des stations.**

| Argument | Type | Description | Exemple |
|----------|------|-------------|---------|
| `--station-id ID` | string | État d'une station spécifique | `velo status --station-id 25` |
| `--all` | flag | État de toutes les stations | `velo status --all` |
| `--available` | flag | Stations avec ≥1 vélo disponible | `velo status --available` |
| `--docks N` | int | Stations avec ≥N docks libres | `velo status --docks 3` |
| `--min-bikes N` | int | Stations avec ≥N vélos disponibles | `velo status --min-bikes 5` |
| `--max-bikes N` | int | Stations avec ≤N vélos disponibles | `velo status --max-bikes 5` |
| `--rentable` | flag | Stations où la location est possible (`is_renting == true`) | `velo status --rentable` |
| `--returnable` | flag | Stations où le retour est possible (`is_returning == true`) | `velo status --returnable` |
| `--installed` | flag | Stations physiques installées (`is_installed == true`) | `velo status --installed` |
| `--limit N` | int | Limiter le nombre de résultats | `velo status --limit 20` |
| `--sort {station_id,num_bikes,num_docks,last_reported}` | choice | Tri des résultats | `velo status --sort num_bikes` |
| `--format {table,json,csv}` | choice | Format de sortie | `velo status --format table` |

---

### 3. `velo search`
**Recherche avancée combinant plusieurs critères.**

| Argument | Type | Description | Exemple |
|----------|------|-------------|---------|
| `--name NAME` | string | Recherche par nom | `velo search --name "Lille"` |
| `--post-code CODE` | string | Filtrer par code postal | `velo search --post-code 59000` |
| `--lat LAT --lon LON` | float | Recherche autour de coordonnées | `velo search --lat 50.636 --lon 3.069` |
| `--radius KM` | float | Rayon de recherche | `velo search --radius 2` |
| `--available` | flag | Uniquement stations avec vélos disponibles | `velo search --available` |
| `--min-bikes N` | int | Minimum de vélos disponibles | `velo search --min-bikes 3` |
| `--capacity MIN` | int | Minimum de capacité | `velo search --capacity 15` |
| `--rentable` | flag | Stations où on peut louer | `velo search --rentable` |
| `--limit N` | int | Limiter résultats | `velo search --limit 5` |
| `--format {table,json,csv}` | choice | Format de sortie | `velo search --format json` |

---

### 4. `velo nearest`
**Trouver les stations les plus proches de coordonnées données.**

| Argument | Type | Description | Exemple |
|----------|------|-------------|---------|
| `--lat LAT` | float | **Requis** - Latitude | `velo nearest --lat 50.636399` |
| `--lon LON` | float | **Requis** - Longitude | `velo nearest --lon 3.069354` |
| `--limit N` | int | Nombre de résultats (par défaut : 10) | `velo nearest --lat 50.636 --lon 3.069 --limit 5` |
| `--radius KM` | float | Rayon maximum en km | `velo nearest --lat 50.636 --lon 3.069 --radius 1` |
| `--available` | flag | Uniquement stations avec vélos disponibles | `velo nearest --lat 50.636 --lon 3.069 --available` |
| `--rentable` | flag | Uniquement stations où on peut louer | `velo nearest --lat 50.636 --lon 3.069 --rentable` |
| `--format {table,json,csv}` | choice | Format de sortie | `velo nearest --lat 50.636 --lon 3.069 --format json` |

---

### 5. `velo info`
**Informations générales sur le système.**

| Argument | Type | Description | Exemple |
|----------|------|-------------|---------|
| `--system` | flag | Afficher les informations système | `velo info --system` |
| `--count` | flag | Afficher le nombre total de stations | `velo info --count` |
| `--version` | flag | Afficher la version GBFS | `velo info --version` |
| `--all` | flag | Toutes les informations | `velo info --all` |

---

### 6. `velo init`
**Initialisation de la configuration.**

| Argument | Type | Description | Exemple |
|----------|------|-------------|---------|
| `--check` | flag | Vérifier la connexion aux endpoints GBFS | `velo init --check` |
| `--timeout SECONDS` | int | Timeout des requêtes (par défaut : 10) | `velo init --timeout 15` |
| `--format FORMAT` | choice | Format de sortie par défaut | `velo init --format json` |

> ⚠️ **À implémenter** : Création d'un fichier de configuration (ex: `~/.velo/config.json`).

---

## 🔗 Croissements de données

Pour des commandes avancées, il faut **croiser les feeds** :

| Besoin | Feeds à croiser | Clé de jointure | Exemple de commande |
|--------|----------------|----------------|---------------------|
| **Lister les stations avec leur état** | `station_information` + `station_status` | `station_id` | `velo stations --with-status` |
| **Stations proches AVEC vélos** | `station_information` (coords) + `station_status` (bikes) | `station_id` | `velo nearest --lat X --lon Y --available` |
| **Capacité + disponibilité** | `station_information.capacity` + `station_status.num_bikes_available` | `station_id` | `velo status --all` |
| **Recherche géographique + filtres** | `station_information` (lat/lon) + `station_status` (filtres) | `station_id` | `velo search --lat X --lon Y --radius 1 --min-bikes 5` |

---

## 📊 Exemples d'utilisation

```bash
# 1. Lister toutes les stations au format tableau
velo stations --all --format table

# 2. Trouver les 5 stations les plus proches de Lille Flandres avec vélos disponibles
velo nearest --lat 50.636399 --lon 3.069354 --limit 5 --available

# 3. Voir l'état de la station Gare Lille Flandres (ID 25)
velo status --station-id 25

# 4. Lister les stations à Lille (59000) avec au moins 10 vélos disponibles
velo stations --post-code 59000 --min-bikes 10 --format json

# 5. Rechercher une station par nom
velo search --name "Rihour"

# 6. Trouver toutes les stations où on peut louer un vélo
velo status --rentable --limit 20

# 7. Afficher les informations système
velo info --system

# 8. Initialiser la configuration
velo init --check
```

---

## 🏗️ Structure suggérée pour `src/velo/gbfs.py`

```python
"""Client GBFS pour interagir avec l'API Ilevia/V'Lille."""

import requests
from typing import Dict, List, Optional, Any
from datetime import datetime

BASE_URL = "https://media.ilevia.fr/opendata/"


class GBFSClient:
    """Client pour récupérer et manipuler les données GBFS."""

    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self._cache: Dict[str, Any] = {}
        self._cache_ttl: Dict[str, int] = {}

    def get_discovery(self) -> Dict:
        """Récupère le fichier gbfs.json (auto-discovery)."""
        return self._fetch_json("gbfs.json")

    def get_station_information(self) -> List[Dict]:
        """Récupère la liste complète des stations (données statiques)."""
        data = self._fetch_json("station_information.json")
        return data["data"]["stations"]

    def get_station_status(self) -> List[Dict]:
        """Récupère l'état en temps réel de toutes les stations."""
        data = self._fetch_json("station_status.json")
        return data["data"]["stations"]

    def get_station_by_id(self, station_id: str) -> Optional[Dict]:
        """Récupère les informations + état d'une station par son ID."""
        info = self._get_station_info_by_id(station_id)
        status = self._get_station_status_by_id(station_id)
        
        if info and status:
            return {**info, **status}
        return None

    def get_nearby_stations(
        self, lat: float, lon: float, radius_km: float = 1, limit: int = 10
    ) -> List[Dict]:
        """Trouve les stations dans un rayon donné autour de coordonnées."""
        stations = self.get_station_information()
        nearby = []
        
        for station in stations:
            distance = self._haversine(lat, lon, station["lat"], station["lon"])
            if distance <= radius_km:
                nearby.append(station)
        
        # Tri par distance
        nearby.sort(key=lambda s: self._haversine(lat, lon, s["lat"], s["lon"]))
        return nearby[:limit]

    def get_available_stations(self, min_bikes: int = 1) -> List[Dict]:
        """Récupère les stations avec au moins min_bikes vélos disponibles."""
        statuses = self.get_station_status()
        return [
            s for s in statuses 
            if s.get("num_bikes_available", 0) >= min_bikes and s.get("is_installed", False)
        ]

    def search_stations(
        self,
        name: Optional[str] = None,
        post_code: Optional[str] = None,
        min_capacity: Optional[int] = None,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        radius_km: Optional[float] = None,
    ) -> List[Dict]:
        """Recherche avancée de stations avec plusieurs critères."""
        stations = self.get_station_information()
        
        if name:
            stations = [s for s in stations if name.lower() in s["name"].lower()]
        
        if post_code:
            stations = [s for s in stations if s.get("post_code") == post_code]
        
        if min_capacity:
            stations = [s for s in stations if s.get("capacity", 0) >= min_capacity]
        
        if lat is not None and lon is not None and radius_km:
            stations = [
                s for s in stations 
                if self._haversine(lat, lon, s["lat"], s["lon"]) <= radius_km
            ]
        
        return stations

    def _get_station_info_by_id(self, station_id: str) -> Optional[Dict]:
        """Récupère une station par ID dans station_information."""
        stations = self.get_station_information()
        return next((s for s in stations if s["station_id"] == station_id), None)

    def _get_station_status_by_id(self, station_id: str) -> Optional[Dict]:
        """Récupère une station par ID dans station_status."""
        statuses = self.get_station_status()
        return next((s for s in statuses if s["station_id"] == station_id), None)

    def _fetch_json(self, endpoint: str) -> Dict:
        """Effectue une requête HTTP et retourne le JSON."""
        url = f"{BASE_URL}{endpoint}"
        response = requests.get(url, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    @staticmethod
    def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calcule la distance entre deux points en km (formule de Haversine)."""
        from math import radians, sin, cos, sqrt, asin
        
        R = 6371  # Rayon de la Terre en km
        
        lat1_rad = radians(lat1)
        lon1_rad = radians(lon1)
        lat2_rad = radians(lat2)
        lon2_rad = radians(lon2)
        
        dlat = lat2_rad - lat1_rad
        dlon = lon2_rad - lon1_rad
        
        a = sin(dlat / 2)**2 + cos(lat1_rad) * cos(lat2_rad) * sin(dlon / 2)**2
        c = 2 * asin(sqrt(a))
        
        return R * c


class GBFSData:
    """Utilitaires pour manipuler les données GBFS."""

    @staticmethod
    def merge_station_data(info_stations: List[Dict], status_stations: List[Dict]) -> List[Dict]:
        """Fusionne les données statiques et dynamiques des stations."""
        status_map = {s["station_id"]: s for s in status_stations}
        merged = []
        
        for info in info_stations:
            status = status_map.get(info["station_id"])
            if status:
                merged.append({**info, **status})
        
        return merged

    @staticmethod
    def filter_by_availability(stations: List[Dict], min_bikes: int = 1) -> List[Dict]:
        """Filtre les stations avec au moins min_bikes vélos disponibles."""
        return [
            s for s in stations 
            if s.get("num_bikes_available", 0) >= min_bikes
        ]

    @staticmethod
    def sort_stations(stations: List[Dict], sort_by: str = "station_id", reverse: bool = False) -> List[Dict]:
        """Trie une liste de stations."""
        valid_keys = {"station_id", "name", "capacity", "lat", "lon", "num_bikes_available", "num_docks_available"}
        
        if sort_by not in valid_keys:
            sort_by = "station_id"
        
        return sorted(stations, key=lambda x: x.get(sort_by, 0), reverse=reverse)
```

---

## 📌 Résumé des champs exploitables

| Catégorie | Champs | Type | Feed | Utilisation typique |
|-----------|--------|------|------|---------------------|
| **Identification** | `station_id` | string | Tous | Clé de jointure entre les feeds |
| | `name` | string | station_information | Affichage, recherche |
| | `system_id` | string | system_information | Identification du système |
| **Géographie** | `lat` | float | station_information | Calcul de distance, filtrage géographique |
| | `lon` | float | station_information | Calcul de distance, filtrage géographique |
| | `post_code` | string | station_information | Filtrage par code postal |
| **Capacité** | `capacity` | int | station_information | Filtrage par taille de station |
| | `num_bikes_available` | int | station_status | Filtrage par disponibilité |
| | `num_docks_available` | int | station_status | Filtrage par docks libres |
| **Statut** | `is_installed` | bool | station_status | Exclure stations non installées |
| | `is_renting` | bool | station_status | Filtrer stations où on peut louer |
| | `is_returning` | bool | station_status | Filtrer stations où on peut retourner |
| | `is_virtual_station` | bool | station_information | Exclure stations virtuelles |
| **Temps** | `last_reported` | int | station_status | Vérifier fraîcheur des données |
| | `last_updated` | int | Tous | Timestamp de la dernière mise à jour |
| **Metadata** | `parking_type` | string | station_information | Type de stationnement |
| | `parking_hoop` | bool | station_information | Présence d'arceaux |
| | `language` | string | system_information | Langue du système |
| | `timezone` | string | system_information | Fuseau horaire |

---

## 🎯 Points clés à retenir

1. **URL de base** : `https://media.ilevia.fr/opendata/`
2. **Version GBFS** : 2.3
3. **4 feeds principaux** à utiliser :
   - `station_information.json` (statique)
   - `station_status.json` (dynamique)
   - `vehicle_types.json` (types de véhicules)
   - `system_information.json` (infos système)
4. **Clé de jointure** : `station_id` pour croiser les feeds
5. **Géolocalisation** : Utiliser `lat`/`lon` avec la formule de Haversine pour calculer les distances
6. **Format des réponses** : JSON avec structure `{"ttl": ..., "version": ..., "last_updated": ..., "data": {...}}`
7. **Cache** : Le champ `ttl` (Time To Live) dans les réponses indique la durée de validité du cache

---

## 📚 Ressources supplémentaires

- **Documentation GBFS officielle** : [https://gbfs.org/](https://gbfs.org/)
- **Spécification GBFS v2.3** : [https://github.com/MobilityData/gbfs/blob/master/gbfs.md](https://github.com/MobilityData/gbfs/blob/master/gbfs.md)
- **Page Mobility Database** : [https://mobilitydatabase.org/feeds/gbfs/gbfs-v_lille](https://mobilitydatabase.org/feeds/gbfs/gbfs-v_lille)
- **Site Ilevia** : [https://www.ilevia.fr/v-lille](https://www.ilevia.fr/v-lille)

---

*Document généré le 24/11/2026 - À mettre à jour si le feed GBFS change.*
