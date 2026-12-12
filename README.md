# Fauche & Faons — Système Drone-Tracteur Autonome pour la Protection de la Faune Sauvage

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![NVIDIA Isaac Sim](https://img.shields.io/badge/NVIDIA-Isaac%20Sim%20%2F%20OpenUSD-76B900?logo=nvidia&logoColor=white)
![Pegasus Simulator](https://img.shields.io/badge/UAV-Pegasus%20Simulator-0A66C2)
![Edge AI](https://img.shields.io/badge/Edge%20AI-YOLO26n%20%2F%20NCNN%20(Raspberry%20Pi%205)-C51A4A)
![Polytech Grenoble](https://img.shields.io/badge/Polytech%20Grenoble-IESE%20%7C%20BeSponsored%202027-0055A4)

Simulation physique et photoréaliste sous **NVIDIA Isaac Sim** et **Pegasus Simulator** d'un système collaboratif **drone éclaireur + tracteur agricole** destiné à détecter et mettre à l'abri les faons cachés dans les prairies avant le passage de la barre de fauche.

---

## 🎯 Contexte & Enjeux

Chaque printemps, la fauche mécanique des prairies représente une cause majeure de mortalité chez les jeunes faons de chevreuil, qui restent tapis immobiles dans les herbes hautes à l'approche des machines. Les caméras thermiques embarquées perdant en efficacité en pleine journée lorsque le sol et l'herbe sont chauds, ce projet propose une approche **vision RGB + IA embarquée à basse altitude** :

1. **Détection précoce** devant une barre de fauche frontale de **8,0 m** grâce à un drone volant à **6,5 m** d'altitude et **9,5 m** en avant du tracteur.
2. **Suivi visuel relatif sans GPS centimétrique** via deux marqueurs **ArUco (`DICT_4X4_50`)** fixés sur le tracteur (ID `1` à l'avant pour le suivi en patrouille, ID `0` sur le toit pour l'atterrissage de précision).
3. **Évitement d'obstacles 3D** par **LiDAR 360° physique** (raycast PhysX sur 3 nappes verticales avec bruit capteur modélisé) le long des lisières boisées.
4. **Sauvetage sans contact humain** : arrêt automatique du tracteur, mise en caisse aérée par l'agriculteur (sans dépôt d'odeur humaine) et relâcher en lisière sécurisée.
5. **Continuité de chantier** grâce à un **relais batterie autonome** sur la plateforme du toit de cabine lorsque la batterie atteint un seuil critique.

---

## ⚙️ Scénario de Mission Simulé

La machine à états complète enchaîne automatiquement toutes les phases d'un chantier agricole réel :

* **`TAKEOFF` & `PRE_SCAN`** : décollage depuis le toit du tracteur puis balayage initial entre `2,2 m` et `9,5 m` devant la faucheuse afin d'éliminer tout angle mort au démarrage de chaque bande.
* **`PATROL_PASS` & `HEADLAND_TURN`** : fauche sur 4 bandes parallèles (vitesse de croisière `2,2 m/s`, 16 disques rotatifs, projection de brins coupés et formation d'andains) avec demi-tours en bout de parcelle.
* **`FAWN_APPROACH` & `FAWN_RESCUE`** : confirmation multi-trames des détections YOLO26n, freinage du tracteur, passage en stationnaire à `4,6 m` au-dessus du faon, sortie de cabine de l'agriculteur articulé, transport en caisse vers la zone refuge et reprise de la fauche.
* **`SWAP_SEARCH_PAD` → `SWAP_EXCHANGING`** : retour automatique sur le marqueur ArUco ID `0` du toit (`72 cm`), verrouillage physique (`UsdPhysics.FixedJoint`), remplacement du pack LiPo depuis le coffre arrière du tracteur et redécollage.

---

## 🗂️ Architecture du Dépôt

| Fichier | Rôle |
| :--- | :--- |
| `fauche_mission_isaac.py` | Point d'entrée principal, boucle de simulation, machine à états de la mission et séquences animées de l'agriculteur. |
| `scene_ferme.py` | Génération procédurale OpenUSD de l'environnement (terrain vallonné, textures PBR, ~71 000 touffes d'herbe via `PointInstancer`, 4 faons, forêt de 550 arbres avec colliders PhysX, tracteur 8 m et rig articulé de l'agriculteur). |
| `vol_drone.py` | Contrôleur de vol multirotor Pegasus (`FaucheFlightBackend`), LiDAR 360° PhysX (`Lidar360`), projection géométrique des caméras Nadir/Arrière, détection ArUco et couplage physique drone-tracteur. |
| `detection_yolo.py` | Pipeline d'inférence **YOLO26n** (local ou déporté sur Raspberry Pi 5) et suivi spatio-temporel anti-faux-positifs (`SuiviFaons`). |
| `realisme_faons.py` | Atlas botanique d'herbe haute, aménagement des nids autour des faons, séquenceur d'actions (`Sequence`, `Agriculteur`) et récupération du ciel HDRI. |
| `video_realisateur.py` | Caméra cinéma virtuelle intelligente (cadrage dynamique, évitement d'obstacles) et montage multi-flux 4K/1080p avec télémétrie et mini-carte tactique. |
| `generate_markers.py` | Génération des marqueurs ArUco haute résolution avec bordure blanche calibrée. |
| `comparer_rendus.py` | Benchmark visuel et chronométrage en `2880×1620` comparant `RayTracedLighting` (DLSS Quality / Balanced / TAA) et `PathTracing` (16 / 32 / 64 SPP). |

---

## 🚀 Installation & Utilisation

### Prérequis
* **NVIDIA Isaac Sim** (testé sous Windows avec GPU RTX) et **Pegasus Simulator** installés dans l'environnement Python (`venv_isaac`).
* Dépendances Python : `numpy`, `opencv-python` (`opencv-contrib-python` pour `cv2.aruco`), `scipy`, `ultralytics`, `pillow`, `imageio-ffmpeg`.

### Commandes principales

```powershell
# 1. Lancer la mission complète avec visualisation temps réel des 2 caméras drone
.\venv_isaac\Scripts\python.exe fauche_mission_isaac.py

# 2. Enregistrer le rendu vidéo complet en 4K (temps réel RTX + DLSS Quality) sans fenêtre
.\venv_isaac\Scripts\python.exe fauche_mission_isaac.py --video --res 4k --rapide --headless --quitter

# 3. Enregistrer le rendu vidéo en PathTracing (ex. 32 SPP)
.\venv_isaac\Scripts\python.exe fauche_mission_isaac.py --video --res 4k --spp 32 --headless --quitter

# 4. Lancer un test unitaire ciblé (sauvetage | batterie | atterrissage | demitour | lidar | yolo)
.\venv_isaac\Scripts\python.exe fauche_mission_isaac.py --test sauvetage --quitter

# 5. Générer un jeu de données synthétiques annotées pour l'entraînement YOLO
.\venv_isaac\Scripts\python.exe fauche_mission_isaac.py --dataset 3500 --headless

# 6. Comparer les modes de rendu RTX / PathTracing sur une image de référence
.\venv_isaac\Scripts\python.exe comparer_rendus.py