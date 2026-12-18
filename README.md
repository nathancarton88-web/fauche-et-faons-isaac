# Fauche & Faons — Système Drone-Tracteur Autonome pour la Protection de la Faune Sauvage

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![NVIDIA Isaac Sim](https://img.shields.io/badge/NVIDIA-Isaac%20Sim%20%2F%20OpenUSD-76B900?logo=nvidia&logoColor=white)
![Pegasus Simulator](https://img.shields.io/badge/UAV-Pegasus%20Simulator-0A66C2)
![Edge AI](https://img.shields.io/badge/Edge%20AI-YOLO26n%20%2F%20NCNN%20(Raspberry%20Pi%205)-C51A4A)


Simulation physique et photoréaliste sous **NVIDIA Isaac Sim** et **Pegasus Simulator**, jumeau matériel 3D interactif et vitrine web d'un système collaboratif **drone éclaireur + tracteur agricole** destiné à détecter et mettre à l'abri les faons cachés dans les prairies avant le passage de la barre de fauche.

🌐 **Site de présentation interactif (GitHub Pages) :** [nathancarton88-web.github.io/fauche-et-faons-isaac](https://nathancarton88-web.github.io/fauche-et-faons-isaac/)

---

## 🎯 Contexte & Enjeux

Chaque printemps, la fauche mécanique des prairies représente une cause majeure de mortalité chez les jeunes faons de chevreuil, qui restent tapis immobiles dans les herbes hautes à l'approche des machines. Les caméras thermiques embarquées perdant en efficacité en pleine journée lorsque le sol et l'herbe sont chauds, ce projet propose une approche **vision RGB + IA embarquée à basse altitude** :

1. **Détection précoce** devant une barre de fauche frontale de **8,0 m** grâce à un drone volant à **6,5 m** d'altitude et **9,5 m** en avant du tracteur (permettant l'arrêt complet en **~6,4 m** à **12 km/h**, soit **+3,1 m** de marge de sécurité avant le faon).
2. **Suivi visuel relatif sans GPS centimétrique** via deux marqueurs **ArUco (`DICT_4X4_50`)** fixés sur le tracteur (ID `1` à l'avant pour le suivi en patrouille, ID `0` sur le toit pour l'atterrissage de précision).
3. **Évitement d'obstacles** par **télémètre laser** pointé vers l'avant (Benewake TFmini-S, portée `12 m`) le long des lisières boisées ; la simulation modélise encore un LiDAR 360° (raycast PhysX sur 3 nappes verticales).
4. **Sauvetage sans contact humain** : alerte cabine par liaison radio **LoRa 868 MHz**, arrêt du tracteur, stationnaire de guidage à `4,6 m` au-dessus du faon et mise en caisse aérée par l'agriculteur (sans dépôt d'odeur humaine).
5. **Continuité de chantier** grâce à un **relais batterie autonome** sur la plateforme du toit de cabine (`72 cm`) lorsque la batterie atteint un seuil critique.

---

## ⚙️ Scénario de Mission Simulé

La machine à états complète enchaîne automatiquement toutes les phases d'un chantier agricole réel :

* **`TAKEOFF` & `PRE_SCAN`** : décollage depuis le toit du tracteur puis balayage initial entre `2,2 m` et `9,5 m` devant la faucheuse afin d'éliminer tout angle mort au démarrage de chaque bande.
* **`PATROL_PASS` & `HEADLAND_TURN`** : fauche sur 4 bandes parallèles (barre frontale de `8,0 m`, 16 disques rotatifs, projection de brins coupés et formation d'andains) avec demi-tours en bout de parcelle.
* **`FAWN_APPROACH` & `FAWN_RESCUE`** : confirmation multi-trames des détections **YOLO26n** (`~8 FPS` sur Raspberry Pi 5), freinage du tracteur, passage en stationnaire à `4,6 m` au-dessus du faon, sortie de cabine de l'agriculteur articulé, transport en caisse ventilée vers la zone refuge et reprise de la fauche.
* **`SWAP_SEARCH_PAD` → `SWAP_EXCHANGING`** : retour automatique sur le marqueur ArUco ID `0` du toit (`72 cm`), verrouillage physique (`UsdPhysics.FixedJoint`), remplacement du pack batterie depuis le coffre arrière du tracteur et redécollage.

---

## 🛠️ Architecture Matérielle & Configurations

Deux configurations modulaires réutilisables par les étudiants de **Polytech Grenoble** ont été dimensionnées :

| Paramètre | Version d'essai (7") | Version complète (10" Mark4) |
| :--- | :--- | :--- |
| **Châssis** | Carbone 7 pouces (type Mark4 7") | Carbone 10 pouces Mark4 (`473 mm`) |
| **Propulsion** | 4× Brushless `2806.5` + hélices 7" | 4× RCinpower EX `3115` 900Kv + tripales Gemfan `1050` |
| **Batterie Li-ion** | Pack `6S1P` Molicel P42A (`4 200 mAh` / `93 Wh`) | Pack `6S2P` Molicel P42A (`8 400 mAh` / `186 Wh`) |
| **Autonomie estimée** | **~20 min** | **~34 min** |
| **Calculateur & Capteurs** | Raspberry Pi 5 + dissipateur actif, 2× Sony IMX708 12 MP, télémètre Benewake TFmini-S, Stack GEPRC F405 60A, GPS M10, 2× Heltec LoRa `868 MHz`, ELRS `2,4 GHz` | Identique |
| **Masse au décollage (calculée)** | — | **≈ 1,9 kg** (fermée : ≈ 2,3 kg) |
| **Budget matériel (hors Pi 5)** | **≈ 666 € TTC** | **≈ 796 € TTC** (fermée : ≈ 868 €) |

> **Option fermée (10 pouces)** : coque anguleuse en ASA mat (blanc ou noir, parois de 1,6 mm), bras qui sortent par des passe-bras en TPU, un seul presse-étoupe (câble du télémètre), antennes radio à l'intérieur. Radiateur alu à ailettes de 18 mm sur le toit, relié à l'Active Cooler du Pi 5 par un bloc d'alu : le Pi reste vers 62 °C en vol en plein soleil à 30 °C. télémètre sur le toit sous une casquette imprimée, caméras derrière des hublots en polycarbonate. Batterie dans une cassette à rails : une languette de circuit imprimé s'enfiche seule dans une prise Molex EXTreme PowerEdge, un loquet à ressort la verrouille d'un clic, port de charge XT60 + équilibrage à l'arrière sous des bouchons silicone. Protège de la poussière, de la rosée et des averses, pas de l'immersion ; les moteurs restent à l'air. Environ **+410 g**, autonomie estimée à **~26 min** au lieu de 34 (bilan complet : `calculs/bilan_masse_thermique.md`). Toutes les pièces imprimées, supports et jambes compris, sont dans `impression/`. Récepteur RadioMaster RP3 V2, radiocommande RadioMaster Pocket. Les modèles CAO fabricants se convertissent pour le site avec `integrer_cao_step.py`.

*(Avec le calculateur Raspberry Pi 5 inclus — `150 €` à `200 €` selon la version 4 Go ou 8 Go — l'ensemble revient entre `816 €` et `866 €` TTC en version 7", entre `946 €` et `996 €` TTC en version 10", et entre `1 018 €` et `1 068 €` TTC en version 10" fermée.)*

---

## 🗂️ Architecture du Dépôt

### Simulation physique & IA embarquée
| Fichier | Rôle |
| :--- | :--- |
| `fauche_mission_isaac.py` | Point d'entrée principal, boucle de simulation, machine à états de la mission et séquences animées de l'agriculteur. |
| `scene_ferme.py` | Génération procédurale OpenUSD de l'environnement (terrain vallonné, textures PBR, ~71 000 touffes d'herbe via `PointInstancer`, 4 faons, forêt de 550 arbres avec colliders PhysX, tracteur 8 m et rig articulé de l'agriculteur). |
| `vol_drone.py` | Contrôleur de vol multirotor Pegasus (`FaucheFlightBackend`), LiDAR 360° PhysX (`Lidar360`), projection géométrique des caméras Nadir/Arrière, détection ArUco et couplage physique drone-tracteur. |
| `detection_yolo.py` | Pipeline d'inférence **YOLO26n** (local ou déporté sur Raspberry Pi 5 au format NCNN) et suivi spatio-temporel anti-faux-positifs (`SuiviFaons`). |
| `realisme_faons.py` | Atlas botanique d'herbe haute, aménagement des nids autour des faons, séquenceur d'actions (`Sequence`, `Agriculteur`) et récupération du ciel HDRI. |
| `video_realisateur.py` | Caméra cinéma virtuelle intelligente (cadrage dynamique, évitement d'obstacles) et montage multi-flux 4K/1080p avec télémétrie et mini-carte tactique. |
| `generate_markers.py` | Génération des marqueurs ArUco haute résolution avec bordure blanche calibrée. |
| `comparer_rendus.py` | Benchmark visuel et chronométrage en `2880×1620` comparant `RayTracedLighting` (DLSS Quality / Balanced / TAA) et `PathTracing` (16 / 32 / 64 SPP). |

### Site web interactif & Jumeau 3D (`docs/`)
| Fichier / Dossier | Rôle |
| :--- | :--- |
| `docs/index.html`, `docs/style.css`, `docs/app.js` | Vitrine web GitHub Pages : schéma interactif à `12 km/h`, lecteur vidéo multi-caméras (Cinéma, Nadir YOLO26n, Arrière ArUco), explorateur 3D Three.js avec vue éclatée et simulation de montage. |
| `docs/assets/` | Séquences vidéo découpées (`hero_loop.mp4`, `chap_01` à `chap_06` en vues cinéma, Nadir et arrière) et captures associées. |
| `docs/assets/models/` | Modèles CAO `.glb` normalisés des composants réels du drone (châssis Mark4 7"/10", moteurs `2806.5`/`3115`, hélices, stack F405, Raspberry Pi 5 refroidi, RPLiDAR C1, caméras IMX708, GPS M10, pack `6S2P`, Heltec LoRa). |
| `extraire_medias_site.py` | Découpe et encode automatiquement les séquences vidéo et miniatures depuis la capture Isaac Sim vers `docs/assets/`. |
| `preparer_modeles_glb.py` | Convertit, redresse et normalise les fichiers CAO (`.step`, `.stp`, `.stl`, `.3mf`) en `.glb` prêts pour la scène Three.js. |
| `pieces_imprimables.py` | Dessine les pièces imprimées du 10" (coque fermée, cassette et son verrou, supports des caméras et de la radio LoRa, mât GPS, jambes) et les exporte en STL dans `impression/` et en `.glb` pour le site. |
| `bilan_masse_thermique.py` | Masse, centre de gravité, autonomie et températures (Pi 5, batterie) des versions 10" ouverte et fermée, à partir des volumes des STL ; écrit `calculs/bilan_masse_thermique.md`. |
| `outils/compresser_modeles.mjs` | Compresse les `.glb` du site avec meshoptimizer (environ 91 Mo → 13 Mo) ; `npm install` dans `outils/` avant la première utilisation. |

---

## 🚀 Installation & Utilisation

### 1. Simulation Isaac Sim & Pegasus
* **Prérequis :** **NVIDIA Isaac Sim** (Windows avec GPU RTX) et **Pegasus Simulator** installés dans `venv_isaac`, ainsi que `numpy`, `opencv-contrib-python`, `scipy`, `ultralytics`, `pillow`, `imageio-ffmpeg`.

```powershell
# Lancer la mission complète avec visualisation temps réel des 2 caméras drone
.\venv_isaac\Scripts\python.exe fauche_mission_isaac.py

# Enregistrer le rendu vidéo complet en 4K (temps réel RTX + DLSS Quality) sans fenêtre
.\venv_isaac\Scripts\python.exe fauche_mission_isaac.py --video --res 4k --rapide --headless --quitter

# Enregistrer le rendu vidéo en PathTracing (ex. 32 SPP)
.\venv_isaac\Scripts\python.exe fauche_mission_isaac.py --video --res 4k --spp 32 --headless --quitter

# Lancer un test unitaire ciblé (sauvetage | batterie | atterrissage | demitour | lidar | yolo)
.\venv_isaac\Scripts\python.exe fauche_mission_isaac.py --test sauvetage --quitter

# Générer un jeu de données synthétiques annotées pour l'entraînement YOLO
.\venv_isaac\Scripts\python.exe fauche_mission_isaac.py --dataset 3500 --headless

# Comparer les modes de rendu RTX / PathTracing sur une image de référence
.\venv_isaac\Scripts\python.exe comparer_rendus.py
```

### 2. Mise à jour des médias et modèles 3D du site web
* **Prérequis supplémentaires :** `trimesh`, `cascadio` (dans `venv_isaac`).

```powershell
# Extraire les extraits vidéo multi-caméras (Cinéma, Nadir, Arrière) vers docs\assets\
.\venv_isaac\Scripts\python.exe extraire_medias_site.py

# Convertir un fichier CAO (.step / .stl / .3mf) en .glb normalisé dans docs\assets\models\
.\venv_isaac\Scripts\python.exe preparer_modeles_glb.py --input ".\cao_brut\RPLIDAR C1.STEP" --part rplidar_c1
```

---

## 👥 Équipe Projet — Polytech Grenoble (4A IESE)

* **Arthur Abt** — Chef de projet · Architecture drone, propulsion/batteries et intégration électronique
* **Nathan Carton** — Simulation NVIDIA Isaac Sim / Pegasus, entraînement & déploiement YOLO26n (Raspberry Pi 5) et machine à états
* **Gabriel Palanché** — Télécommunications LoRa `868 MHz`, boîtier d'alerte cabine et essais terrain
