import os
import sys
import math
from datetime import datetime




def _option(nom: str):
    """Lit puis retire une option « --nom valeur » avant qu'Isaac Sim ne voie la ligne de commande."""
    if nom not in sys.argv:
        return None
    i = sys.argv.index(nom)
    if i + 1 >= len(sys.argv):
        sys.exit(f"Valeur manquante après {nom}")
    valeur = sys.argv[i + 1]
    del sys.argv[i:i + 2]
    return valeur


def _drapeau(nom: str) -> bool:
    """Lit puis retire une option sans valeur (« --video »)."""
    if nom in sys.argv:
        sys.argv.remove(nom)
        return True
    return False


NB_DATASET = int(_option("--dataset") or 0)
NB_TEST_NEGATIF = int(_option("--test-negatif") or 0)   # images SANS faon, jeu de test à part
GRAINE_DATASET = _option("--graine")
GRAINE_FAONS = _option("--faons")                    # faons placés au hasard (campagnes de test)
NB_FAONS = int(_option("--nb-faons") or 4)
CAMPAGNE = _option("--campagne")                     # fichier .jsonl : bilan de la mission ajouté à la fin
DUREE_MAX = float(_option("--duree-max") or 3600)    # secondes simulées, en campagne seulement
URL_PI = _option("--pi")
VIDEO = _drapeau("--video")
QUITTER = _drapeau("--quitter")
SANS_FENETRE = _drapeau("--headless")
RAPIDE = _drapeau("--rapide")
SPP_VIDEO = int(_option("--spp") or 32)
ECHELLE_VIDEO = 1 if (_option("--res") or "4k").lower() == "1080p" else 2
RES_VIDEO = (1440 * ECHELLE_VIDEO, 810 * ECHELLE_VIDEO)  # 2880x1620 (1:1 dans montage 4K) ou 1440x810 (1080p)
MODE_PATHTRACING = VIDEO and not RAPIDE
TEST_MODE = (_option("--test") or "").lower()

LEGER = _drapeau("--leger") or (bool(TEST_MODE) and TEST_MODE not in ("yolo", "anglemort"))



# 1. Configuration RTX / DirectX 12 avant le démarrage de SimulationApp
sys.argv.extend([
    "--/renderer/activeGpu=0",
    "--/renderer/multiGpu/enabled=false",
    "--/renderer/multiGpu/autoEnable=false",
    "--/rtx/verifyDriverVersion/enabled=false",
    "--/rtx/raytracing/cached/enabled=false",
])

from isaacsim import SimulationApp


simulation_app = SimulationApp({
    "headless": SANS_FENETRE,
    "renderer": "PathTracing" if MODE_PATHTRACING else "RayTracedLighting",
    "extra_args": ["--/app/vulkan=false"],
})

import carb.settings
import numpy as np
import cv2
import omni.timeline
import omni.usd
from pxr import Gf, Usd, UsdGeom
from isaacsim.core.api import World
from isaacsim.sensors.camera import Camera
from scipy.spatial.transform import Rotation

from pegasus.simulator.params import ROBOTS
from pegasus.simulator.logic.interface.pegasus_interface import PegasusInterface
from pegasus.simulator.logic.vehicles.multirotor import Multirotor, MultirotorConfig

from generate_markers import save_marker_with_border
import realisme_faons as rf
import detection_yolo as ia
import video_realisateur as vr
import vol_drone as vd
import scene_ferme as sf
from scene_ferme import (
    _add_box,
    animate_farmer,
    create_pbr_material,
    get_terrain_z,
    mow_grass_under_8m_bar,
    update_mower_clippings,
)

if not NB_DATASET and not NB_TEST_NEGATIF and not URL_PI and not ia.modele_disponible():
    simulation_app.close()
    sys.exit(
        f"Modèle IA faon absent ({ia.NOM_MODELE}). Dans l'ordre :\n"
        "  1) fauche_mission_isaac.py --dataset 3500   (génère les images d'entraînement)\n"
        "  2) entrainer_faon.py                        (entraîne YOLO26n et exporte pour le Pi 5)\n"
        "  3) fauche_mission_isaac.py                  (lance la mission)"
    )

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(SCRIPT_DIR, "assets_photo")
DENSITE_HERBE = 0.08 if LEGER else 1.0  # allège le chargement en mode --test / --leger



# ==============================================================================
# BOUCLE PRINCIPALE DE SIMULATION
# ==============================================================================
def main():
    PAD_MARKER_M = 0.72
    FRONT_MARKER_M = 0.48
    PAD_LOCAL_X = -0.16

    pbr_textures = sf.generate_pbr_texture_pack()
    tex_aruco_0 = save_marker_with_border(0, os.path.join(SCRIPT_DIR, "aruco_base_0.png"))
    tex_aruco_1 = save_marker_with_border(1, os.path.join(SCRIPT_DIR, "aruco_tractor_1.png"))
    front_inner_size = FRONT_MARKER_M * vd.marker_fraction(tex_aruco_1, 1)

    nvidia_root = sf.get_nvidia_assets_root()
    photo = rf.telecharger_assets_photo(ASSETS_DIR)

    pg = PegasusInterface()
    pg._world = World(**pg._world_settings)
    world = pg.world
    stage = omni.usd.get_context().get_stage()
    sf.configure_cinematic_rtx(pathtracing=MODE_PATHTRACING, spp=SPP_VIDEO)
    grass_xy, grass_scales, grass_protos, scales_attr, protos_attr, clip_pos_attr, fawns_data, obstacles = sf.build_full_field_and_fawns(
        stage, world, pbr_textures, nvidia_root, photo, densite_herbe=DENSITE_HERBE,
        faons=sf.tirer_faons(int(GRAINE_FAONS), NB_FAONS) if GRAINE_FAONS else None,
    )
    if GRAINE_FAONS:
        print("[FAONS] Graine", GRAINE_FAONS, ":",
              ", ".join(f"{f['name']} ({f['pos'][0]:.1f} ; {f['pos'][1]:.1f})" for f in fawns_data))
    lidar = vd.Lidar360(n_rays=36, portee=12.0, marge_xy=4.2, bruit_m=vd.LIDAR_BRUIT_M)
    rng_capteurs = np.random.default_rng(909)
    grass_mowed = np.zeros(len(grass_scales), dtype=bool)
    masque_parcelle = (
        (-12.2 <= grass_xy[:, 0]) & (grass_xy[:, 0] <= 20.2)
        & (-12.0 <= grass_xy[:, 1]) & (grass_xy[:, 1] <= 20.0)
    )
    total_parcelle = max(1, int(np.sum(masque_parcelle)))

    tractor_pos_op, tractor_rot_op, wheel_ops, disc_ops, cab_alert_shader, PAD_Z, door_rot_op, coffre_lid_op = sf.build_tractor(
        stage, tex_aruco_0, tex_aruco_1, pbr_textures, PAD_MARKER_M, FRONT_MARKER_M
    )
    farmer_rig = sf.build_farmer(stage)
    farmer = rf.Agriculteur(farmer_rig, animate_farmer, get_terrain_z)

    # Batteries : la déchargée (rouge) et la neuve (verte)
    packs = {}
    for nom, couleur in (("Usee", (0.85, 0.08, 0.04)), ("Neuve", (0.08, 0.85, 0.16))):
        mat_pack, _ = create_pbr_material(stage, f"/World/Materials/Batterie{nom}", couleur, roughness=0.4,
                                          emissive=tuple(0.35 * c for c in couleur))
        UsdGeom.Xform.Define(stage, f"/World/Batterie{nom}")
        boite = _add_box(stage, f"/World/Batterie{nom}/Pack", (0.0, 0.0, 0.0), (0.052, 0.022, 0.018), mat_pack)
        op = boite.GetOrderedXformOps()[0]
        img_pack = UsdGeom.Imageable(boite.GetPrim())
        img_pack.MakeInvisible()
        packs[nom] = (op, img_pack)

    # Caisse de transport aérée (évite tout contact humain / dépôt d'odeur sur le faon)
    caisse_xform = UsdGeom.Xform.Define(stage, "/World/CaisseSauvetage")
    caisse_pos_op = caisse_xform.AddTranslateOp()
    caisse_rot_op = caisse_xform.AddRotateZOp()
    mat_caisse, _ = create_pbr_material(
        stage, "/World/Materials/CaisseSauvetageMat", (0.62, 0.44, 0.22),
        roughness=0.78, albedo_tex=pbr_textures["wood_alb"], normal_tex=pbr_textures["wood_nrm"], uv_scale=(2.0, 2.0)
    )
    mat_litiere, _ = create_pbr_material(stage, "/World/Materials/LitiereCaisseMat", (0.42, 0.54, 0.16), roughness=0.90)
    _add_box(stage, "/World/CaisseSauvetage/Fond", (0.0, 0.0, 0.012), (0.23, 0.18, 0.012), mat_caisse)
    _add_box(stage, "/World/CaisseSauvetage/Litiere", (0.0, 0.0, 0.032), (0.20, 0.15, 0.012), mat_litiere)
    _add_box(stage, "/World/CaisseSauvetage/ParoiAvant", (0.22, 0.0, 0.12), (0.012, 0.18, 0.12), mat_caisse)
    _add_box(stage, "/World/CaisseSauvetage/ParoiArriere", (-0.22, 0.0, 0.12), (0.012, 0.18, 0.12), mat_caisse)
    _add_box(stage, "/World/CaisseSauvetage/ParoiGauche", (0.0, 0.17, 0.12), (0.21, 0.012, 0.12), mat_caisse)
    _add_box(stage, "/World/CaisseSauvetage/ParoiDroite", (0.0, -0.17, 0.12), (0.21, 0.012, 0.12), mat_caisse)
    caisse_img = UsdGeom.Imageable(caisse_xform.GetPrim())
    caisse_img.MakeVisible()
    caisse_en_main = False
    

    usd_ctx = omni.usd.get_context()
    usd_ctx.get_selection().clear_selected_prim_paths()
    for unpickable in ("/World/Field", "/World/SkyDome", "/World/defaultGroundPlane", "/World/Farmer", "/World/Fawns", "/World/BatterieUsee", "/World/BatterieNeuve", "/World/CaisseSauvetage"):
        try:
            usd_ctx.set_pickable(unpickable, False)
        except Exception:
            pass

    PASSES = [
        {"y": -8.0, "x_start": -14.8, "x_end":  22.8, "yaw": 0.0},
        {"y":  0.0, "x_start":  22.8, "x_end": -14.8, "yaw": math.pi},
        {"y":  8.0, "x_start": -14.8, "x_end":  22.8, "yaw": 0.0},
        {"y": 16.0, "x_start":  22.8, "x_end": -14.8, "yaw": math.pi},
    ]
    current_pass_idx = 0

    tractor_x = PASSES[0]["x_start"]
    tractor_y = PASSES[0]["y"]
    tractor_z = get_terrain_z(tractor_x, tractor_y)
    tractor_yaw = PASSES[0]["yaw"]
    current_tractor_speed = 0.0
    wheel_angles = [0.0 for _ in wheel_ops]
    disc_angles = [float(i * 22.5) for i in range(len(disc_ops))]

    drone_start_x = tractor_x + PAD_LOCAL_X * math.cos(tractor_yaw)
    drone_start_y = tractor_y + PAD_LOCAL_X * math.sin(tractor_yaw)
    drone_start_z = tractor_z + PAD_Z + 0.15
    if TEST_MODE == "sauvetage":
        fx0, fy0 = float(fawns_data[0]["pos"][0]), float(fawns_data[0]["pos"][1])
        tractor_x, tractor_y, tractor_yaw = fx0 - 6.0, fy0, 0.0
        tractor_z = get_terrain_z(tractor_x, tractor_y)
        drone_start_x, drone_start_y, drone_start_z = fx0, fy0, get_terrain_z(fx0, fy0) + 4.6
    elif TEST_MODE == "atterrissage":
        drone_start_x, drone_start_y, drone_start_z = tractor_x + 2.2, tractor_y + 1.4, 6.5
    elif TEST_MODE == "demitour":
        tractor_x, tractor_y, tractor_yaw = PASSES[0]["x_end"], PASSES[0]["y"], 0.0
        tractor_z = get_terrain_z(tractor_x, tractor_y)
        drone_start_x, drone_start_y, drone_start_z = tractor_x + 4.5, tractor_y, 6.5
    elif TEST_MODE == "lidar":
        tractor_x, tractor_y, tractor_yaw = 20.5, -8.0, 0.0
        tractor_z = get_terrain_z(tractor_x, tractor_y)
        drone_start_x, drone_start_y, drone_start_z = 26.5, -8.0, 6.5
    elif TEST_MODE == "yolo":
        fx0, fy0 = float(fawns_data[0]["pos"][0]), float(fawns_data[0]["pos"][1])
        tractor_x, tractor_y, tractor_yaw = fx0 - 13.0, fy0, 0.0
        tractor_z = get_terrain_z(tractor_x, tractor_y)
        drone_start_x, drone_start_y, drone_start_z = fx0 - 3.5, fy0, 6.5
    
    tractor_pos_op.Set(Gf.Vec3d(tractor_x, tractor_y, tractor_z))
    tractor_rot_op.Set(math.degrees(tractor_yaw))
    

    backend = vd.FaucheFlightBackend()
    backend.target_pos = np.array([drone_start_x, drone_start_y, drone_start_z])
    config = MultirotorConfig()
    config.backends = [backend]
    Multirotor(
        "/World/quadrotor",
        ROBOTS["Iris"],
         0,
        [drone_start_x, drone_start_y, drone_start_z],
        Rotation.from_euler("XYZ", [0.0, 0.0, 0.0]).as_quat(),
        config=config,
    )

    rear_cam = Camera(prim_path="/World/quadrotor/body/rear_picam3", resolution=(1280, 720))
    nadir_cam = Camera(prim_path="/World/quadrotor/body/nadir_picam3", resolution=(640, 480))
    cine_cam = Camera(prim_path="/World/CinemaCam", resolution=RES_VIDEO) if VIDEO else None

    world.reset()
    rear_cam.initialize()
    nadir_cam.initialize()
    if cine_cam is not None:
        cine_cam.initialize()
        cine_cam.set_horizontal_aperture(vr.Realisateur.OUVERTURE)
        cine_cam.set_focal_length(16.0)
        cine_cam.set_clipping_range(0.1, 3000.0)

    q_rear = Rotation.from_euler("ZY", [180.0, 32.0], degrees=True).as_quat()
    rear_cam.set_local_pose(
        translation=np.array([-0.15, 0.0, 0.05]),
        orientation=np.array([q_rear[3], q_rear[0], q_rear[1], q_rear[2]]),
        camera_axes="world",
    )
    rear_cam.set_focal_length(3.6)
    rear_cam.set_horizontal_aperture(4.66)
    rear_cam.set_clipping_range(0.05, 1000.0)

    q_nadir = Rotation.from_euler("Y", 90.0, degrees=True).as_quat()
    nadir_cam.set_local_pose(
        translation=np.array([0.0, 0.0, -0.05]),
        orientation=np.array([q_nadir[3], q_nadir[0], q_nadir[1], q_nadir[2]]),
        camera_axes="world",
    )
    nadir_cam.set_focal_length(3.4)
    nadir_cam.set_horizontal_aperture(5.10)
    nadir_cam.set_clipping_range(0.05, 1000.0)

    fx_rear = 1280.0 * (3.6 / 4.66)
    fy_rear = fx_rear
    cx_rear, cy_rear = 640.0, 360.0

    fx_nadir = 640.0 * (3.4 / 5.10)
    fy_nadir = fx_nadir
    cx_nadir, cy_nadir = 320.0, 240.0

    aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    aruco_params = cv2.aruco.DetectorParameters()
    aruco_params.minMarkerPerimeterRate = 0.015
    aruco_params.adaptiveThreshWinSizeMin = 3
    aruco_params.adaptiveThreshWinSizeMax = 35
    aruco_params.polygonalApproxAccuracyRate = 0.05
    detector = cv2.aruco.ArucoDetector(aruco_dict, aruco_params)

    if NB_DATASET or NB_TEST_NEGATIF:
        import dataset_faons

        omni.timeline.get_timeline_interface().play()
        cam_dataset = Camera(prim_path="/World/CameraDataset", resolution=(640, 480))
        negatifs = bool(NB_TEST_NEGATIF)
        # graine différente par défaut pour le test : pas les mêmes tirages que l'entraînement
        graine = int(GRAINE_DATASET) if GRAINE_DATASET else (4321 if negatifs else 1234)
        try:
            dataset_faons.generer(
                NB_TEST_NEGATIF or NB_DATASET, os.path.join(SCRIPT_DIR, "test_negatif" if negatifs else "dataset_faons"),
                simulation_app, world, stage, cam_dataset,
                fawns_data, grass_xy, grass_scales, scales_attr, tractor_pos_op, tractor_rot_op, farmer_rig, get_terrain_z,
                graine=graine, negatifs=negatifs,
            )
        finally:
            simulation_app.close()
        return

    detecteur = ia.DetecteurYolo(URL_PI)
    suivi = ia.SuiviFaons()
    viewer = None if SANS_FENETRE else vd.DualCameraViewer()

    video = None
    realisateur = None
    t_video_prec = None
    fin_video = None
    if VIDEO:
        os.makedirs(os.path.join(SCRIPT_DIR, "videos"), exist_ok=True)
        nom_video = os.path.join(SCRIPT_DIR, "videos", "mission_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".mp4")
        video = vr.EnregistreurVideo(nom_video, fps=60, echelle=ECHELLE_VIDEO, crf=15, preset="slow")
        realisateur = vr.Realisateur(get_terrain_z, obstacles=obstacles)

    def repere_tracteur(faon):
        """(distance devant le centre du tracteur, écart latéral) du faon."""
        d = faon["pos"][:2] - np.array([tractor_x, tractor_y])
        devant = d[0] * math.cos(tractor_yaw) + d[1] * math.sin(tractor_yaw)
        cote = -d[0] * math.sin(tractor_yaw) + d[1] * math.cos(tractor_yaw)
        return float(devant), float(cote)

    def journal(texte):
        """Affiche un événement de la mission dans la console ET dans le bandeau de la vidéo."""
        print(texte)
        if video is not None:
            video.evenement(texte)

    CRUISE_ALT = 6.5
    TARGET_LEAD_DIST = 9.5
    TRACTOR_CRUISE_SPEED = 2.2
    TURN_RADIUS = 4.0
    TURN_DURATION = 6.5
    SCAN_START_DIST = 2.2   # juste devant la barre de fauche (2,28 m) : couvre dès lx = -1,4 m à 6,5 m d'alt.
    SCAN_SPEED = 2.0        # m/s : ~29 images YOLO sur les 7,3 m balayés
    scan_stage = 0          # 0 : mise en place à SCAN_START_DIST, 1 : balayage vers TARGET_LEAD_DIST
    scan_dist = SCAN_START_DIST

    battery_pct = 100.0
    battery_swap_done = False

    phase = "TAKEOFF"
    step = 0
    pad_estimate = None
    pad_seen_at = 0.0

    turn_start_time = 0.0
    turn_cx = 0.0
    turn_cy = 0.0
    turn_direction = 1

    rescued_count = 0
    missed = set()
    rejets_fp = {}
    # Campagne de test : ce qui arrive à chaque faon et à chaque alerte
    BARRE_AVANT = 2.28      # avant de la barre de fauche, devant le centre du tracteur
    alertes = []
    alerte_en_cours = None
    ecrases = set()
    compteurs = {"verif_sans_faon": 0, "abandons": 0}
    termine = False
    fin_campagne = None
    mowed_pct = 0.0
    brutes_yolo = 0
    valides_yolo = 0
    HOVER_ALT = 4.6
    DRAIN = 0.60            # % de batterie par seconde de vol
    BATTERIE_CRITIQUE = 22.0

    fawn_xy = None          # position du faon estimée par la caméra du drone
    approach_start = 0.0
    stable_since = None
    seen_fawn_at = 0.0
    sequence = None         # séquence en cours de l'agriculteur
    release_drone = False
    rejoin_start = 0.0
    lock_since = None
    last_rear_seen = 0.0
    swap_resume = "HEADLAND_TURN"

    def point_tracteur(lx, ly):
        c, sn = math.cos(tractor_yaw), math.sin(tractor_yaw)
        return np.array([tractor_x + lx * c - ly * sn, tractor_y + lx * sn + ly * c])

    def porte_cabine():
        return point_tracteur(0.14, 1.32)
    
    def poser_caisse_sur_tracteur():
        rack = point_tracteur(-2.06, -0.10)
        caisse_pos_op.Set(Gf.Vec3d(float(rack[0]), float(rack[1]), float(tractor_z + 0.78)))
        caisse_rot_op.Set(math.degrees(tractor_yaw) + 90.0)
        caisse_img.MakeVisible()

    def local_tracteur(xy):
        dx, dy = float(xy[0] - tractor_x), float(xy[1] - tractor_y)
        c, sn = math.cos(tractor_yaw), math.sin(tractor_yaw)
        return dx * c + dy * sn, -dx * sn + dy * c

    def marcher_sans_lame(seq, nom, p_depart, p_arrivee, porte=False, pendant=None, fin=None):
        """Contourne les roues arrière du tracteur et les extrémités (±4,65 m) de la barre de 8 m."""
        lx0, ly0 = local_tracteur(p_depart)
        lx1, ly1 = local_tracteur(p_arrivee)
        waypoints = [p_depart]

        if lx0 < 2.2 and lx1 > 1.6:
            if ly1 >= -2.2:
                if lx0 < -1.5 and ly0 < 0.8:
                    waypoints.append(point_tracteur(-2.58, 1.50))
                waypoints.extend([point_tracteur(1.45, 4.65), point_tracteur(2.70, 4.65)])
            else:
                if ly0 > 0.5:
                    waypoints.append(point_tracteur(-2.58, 1.50))
                waypoints.extend([point_tracteur(-2.58, -4.65), point_tracteur(2.70, -4.65)])
        elif lx0 > 1.6 and lx1 < 2.2:
            if ly0 >= -2.2:
                waypoints.extend([point_tracteur(2.70, 4.65), point_tracteur(1.45, 4.65)])
                if lx1 < -1.5 and ly1 < 0.8:
                    waypoints.append(point_tracteur(-2.58, 1.50))
            else:
                waypoints.extend([point_tracteur(2.70, -4.65), point_tracteur(-2.58, -4.65)])
                if ly1 > 0.5:
                    waypoints.append(point_tracteur(-2.58, 1.50))

        waypoints.append(p_arrivee)
        for i in range(len(waypoints) - 1):
            est_dernier = (i == len(waypoints) - 2)
            farmer.marche(
                seq,
                nom,
                waypoints[i],
                waypoints[i + 1],
                porte=porte,
                pendant=pendant,
                fin=fin if est_dernier else None,
            )

    def asseoir_agriculteur_cabine():
        """Place le rig articulé assis sur le siège conducteur (chapeau à 2,12 m < toit 2,22 m)."""
        siege = point_tracteur(-0.46, 0.0)
        farmer_rig["img"].MakeVisible()
        farmer_rig["pos_op"].Set(Gf.Vec3d(float(siege[0]), float(siege[1]), float(tractor_z + 0.68)))
        farmer_rig["rot_op"].Set(math.degrees(tractor_yaw))
        farmer_rig["pelvis_t"].Set(Gf.Vec3d(0.0, 0.0, 0.58))
        farmer_rig["torso_pitch"].Set(6.0)
        farmer_rig["head_pitch"].Set(3.0)
        for side in ("L", "R"):
            farmer_rig["legs"][side][0].Set(-82.0)
            farmer_rig["legs"][side][1].Set(70.0)
        braquage = 8.0 * turn_direction if phase == "HEADLAND_TURN" else 0.0
        farmer_rig["arms"]["L"][0].Set(-34.0 + braquage)
        farmer_rig["arms"]["L"][1].Set(-8.0)
        farmer_rig["arms"]["L"][2].Set(-28.0)
        farmer_rig["arms"]["R"][0].Set(-34.0 - braquage)
        farmer_rig["arms"]["R"][1].Set(8.0)
        farmer_rig["arms"]["R"][2].Set(-28.0)
        door_rot_op.Set(0.0)
        coffre_lid_op.Set(0.0)

    def _pose_porte_interieur(s: float):
        """Assis en cabine : le bras gauche pousse/tire la porte (0 <-> 88°)."""
        siege = point_tracteur(-0.46, 0.0)
        yaw_deg = math.degrees(tractor_yaw)
        farmer.pos = np.array([float(siege[0]), float(siege[1]), float(tractor_z + 0.68)])
        farmer_rig["img"].MakeVisible()
        farmer_rig["pos_op"].Set(Gf.Vec3d(float(siege[0]), float(siege[1]), float(tractor_z + 0.68)))
        farmer_rig["rot_op"].Set(yaw_deg + 22.0 * s)
        farmer_rig["pelvis_t"].Set(Gf.Vec3d(0.0, 0.0, 0.58))
        farmer_rig["torso_pitch"].Set(6.0 + 12.0 * s)
        farmer_rig["head_pitch"].Set(5.0)
        for side in ("L", "R"):
            farmer_rig["legs"][side][0].Set(-82.0)
            farmer_rig["legs"][side][1].Set(70.0)
        farmer_rig["arms"]["L"][0].Set(-34.0 - 44.0 * s)
        farmer_rig["arms"]["L"][1].Set(-8.0 + 54.0 * s)
        farmer_rig["arms"]["L"][2].Set(-28.0 + 18.0 * s)
        farmer_rig["arms"]["R"][0].Set(-34.0 + 16.0 * s)
        farmer_rig["arms"]["R"][1].Set(8.0 - 12.0 * s)
        farmer_rig["arms"]["R"][2].Set(-28.0 - 8.0 * s)
        door_rot_op.Set(88.0 * s)

    def _pose_porte_exterieur(u: float, ouvrir: bool):
        """Debout devant l'unique marche : le bras droit ouvre ou referme la porte."""
        sol_p = porte_cabine()
        yaw_face = math.degrees(tractor_yaw) - 90.0
        z_sol = get_terrain_z(float(sol_p[0]), float(sol_p[1]))
        farmer.pos = np.array([float(sol_p[0]), float(sol_p[1]), float(z_sol)])
        farmer_rig["img"].MakeVisible()
        farmer_rig["pos_op"].Set(Gf.Vec3d(float(sol_p[0]), float(sol_p[1]), float(z_sol)))
        animate_farmer(farmer_rig, u, walking=False, crouch=0.0, carrying=False)

        if u < 0.22:
            a = u / 0.22
            s = a * a * (3.0 - 2.0 * a)
            if ouvrir:
                door_rot_op.Set(0.0)
                farmer_rig["rot_op"].Set(yaw_face - 18.0 * s)
                farmer_rig["arms"]["R"][0].Set(-76.0 * s)
                farmer_rig["arms"]["R"][1].Set(-6.0 - 8.0 * s)
                farmer_rig["arms"]["R"][2].Set(-14.0)
            else:
                door_rot_op.Set(88.0)
                farmer_rig["rot_op"].Set(yaw_face + 24.0 * s)
                farmer_rig["arms"]["R"][0].Set(-54.0 * s)
                farmer_rig["arms"]["R"][1].Set(-6.0 + 24.0 * s)
                farmer_rig["arms"]["R"][2].Set(-14.0 - 22.0 * s)
        elif u < 0.80:
            a = (u - 0.22) / 0.58
            s = a * a * (3.0 - 2.0 * a)
            k = s if ouvrir else (1.0 - s)  # 0 : fermée, 1 : ouverte (88°)
            door_rot_op.Set(88.0 * k)
            farmer_rig["rot_op"].Set(yaw_face - 18.0 + 42.0 * k)
            farmer_rig["torso_pitch"].Set(10.0 * math.sin(math.pi * a))
            farmer_rig["arms"]["R"][0].Set(-76.0 + 22.0 * k)
            farmer_rig["arms"]["R"][1].Set(-14.0 + 32.0 * k)
            farmer_rig["arms"]["R"][2].Set(-14.0 - 22.0 * k)
        else:
            a = (u - 0.80) / 0.20
            s = a * a * (3.0 - 2.0 * a)
            door_rot_op.Set(88.0 if ouvrir else 0.0)
            if ouvrir:
                farmer_rig["rot_op"].Set(yaw_face + 24.0 * (1.0 - s))
                farmer_rig["arms"]["R"][0].Set(-54.0 * (1.0 - s))
                farmer_rig["arms"]["R"][1].Set(18.0 * (1.0 - s) - 6.0 * s)
                farmer_rig["arms"]["R"][2].Set(-36.0 * (1.0 - s) - 14.0 * s)
            else:
                farmer_rig["rot_op"].Set(yaw_face - 18.0 * (1.0 - s))
                farmer_rig["arms"]["R"][0].Set(-76.0 * (1.0 - s))
                farmer_rig["arms"]["R"][1].Set(-14.0 * (1.0 - s) - 6.0 * s)
                farmer_rig["arms"]["R"][2].Set(-14.0)

    def _escalier_cabine(u: float, monter: bool):
        """Sortie/entrée cabine en se baissant nettement sous le toit (chapeau <= 1,98 m) puis 1 pas sur la marche."""
        siege = point_tracteur(-0.46, 0.0)
        courbe = point_tracteur(-0.16, 0.36)   # contourne le volant
        seuil = point_tracteur(0.14, 0.52)     # encadrement de porte (toit à 2,22 m)
        marche = point_tracteur(0.14, 0.94)    # unique marchepied (hors toit)
        sol_p = porte_cabine()
        z_sol = get_terrain_z(float(sol_p[0]), float(sol_p[1]))
        yaw_deg = math.degrees(tractor_yaw)
        yaw_face = yaw_deg - 90.0

        k = (1.0 - u) if monter else u  # k=0 : assis au siège, k=1 : au sol devant la marche
        door_rot_op.Set(88.0)
        farmer_rig["img"].MakeVisible()

        if k <= 0.36:
            # 1. Se penche bas dans la cabine et glisse du siège au seuil (chapeau ~1,97 m < 2,22 m)
            a = k / 0.36
            s = a * a * (3.0 - 2.0 * a)
            xy = (1.0 - s) ** 2 * siege + 2.0 * (1.0 - s) * s * courbe + (s ** 2) * seuil
            z = (1.0 - s) * (tractor_z + 0.68) + s * (tractor_z + 0.94)
            farmer.pos = np.array([float(xy[0]), float(xy[1]), float(z)])
            farmer_rig["pos_op"].Set(Gf.Vec3d(float(xy[0]), float(xy[1]), float(z)))
            farmer_rig["rot_op"].Set(yaw_deg - 90.0 * s)
            farmer_rig["pelvis_t"].Set(Gf.Vec3d(0.0, 0.0, 0.58 - 0.06 * s))
            farmer_rig["torso_pitch"].Set(6.0 + 46.0 * s)
            farmer_rig["head_pitch"].Set(4.0 + 12.0 * s)
            for side in ("L", "R"):
                farmer_rig["legs"][side][0].Set(-82.0 + 14.0 * s)
                farmer_rig["legs"][side][1].Set(70.0 + 44.0 * s)
            farmer_rig["arms"]["L"][0].Set(-78.0 * (1.0 - s) - 36.0 * s)
            farmer_rig["arms"]["L"][1].Set(46.0 * (1.0 - s) + 12.0 * s)
            farmer_rig["arms"]["L"][2].Set(-10.0 * (1.0 - s) - 24.0 * s)
            farmer_rig["arms"]["R"][0].Set(-18.0 * (1.0 - s) - 36.0 * s)
            farmer_rig["arms"]["R"][1].Set(-4.0 * (1.0 - s) - 12.0 * s)
            farmer_rig["arms"]["R"][2].Set(-36.0 * (1.0 - s) - 24.0 * s)
        elif k <= 0.68:
            # 2. Passe sous le toit baissé puis pose les pieds sur l'unique marche et se redresse dehors
            a = (k - 0.36) / 0.32
            s = a * a * (3.0 - 2.0 * a)
            xy = (1.0 - s) * seuil + s * marche
            z = (1.0 - s) * (tractor_z + 0.94) + s * (tractor_z + 0.68)
            redresse = max(0.0, (a - 0.40) / 0.60)
            rs = redresse * redresse * (3.0 - 2.0 * redresse)
            farmer.pos = np.array([float(xy[0]), float(xy[1]), float(z)])
            farmer_rig["pos_op"].Set(Gf.Vec3d(float(xy[0]), float(xy[1]), float(z)))
            farmer_rig["rot_op"].Set(yaw_face)
            farmer_rig["pelvis_t"].Set(Gf.Vec3d(0.0, 0.0, 0.52 + 0.38 * rs))
            farmer_rig["torso_pitch"].Set(52.0 * (1.0 - rs) + 12.0 * rs)
            farmer_rig["head_pitch"].Set(16.0 * (1.0 - rs) + 6.0 * rs)
            levee = math.sin(math.pi * a)
            farmer_rig["legs"]["L"][0].Set(-68.0 * (1.0 - rs) - 32.0 * levee)
            farmer_rig["legs"]["L"][1].Set(114.0 * (1.0 - rs) + 46.0 * levee)
            farmer_rig["legs"]["R"][0].Set(-68.0 * (1.0 - rs))
            farmer_rig["legs"]["R"][1].Set(114.0 * (1.0 - rs))
            farmer_rig["arms"]["L"][0].Set(-36.0)
            farmer_rig["arms"]["L"][1].Set(12.0)
            farmer_rig["arms"]["L"][2].Set(-24.0)
            farmer_rig["arms"]["R"][0].Set(-36.0)
            farmer_rig["arms"]["R"][1].Set(-12.0)
            farmer_rig["arms"]["R"][2].Set(-24.0)
        else:
            # 3. Un seul pas rapide entre le marchepied (z = 0,68 m) et le sol (jambe pliée en appui)
            a = (k - 0.68) / 0.32
            s = a * a * (3.0 - 2.0 * a)
            xy = (1.0 - s) * marche + s * sol_p
            z = (1.0 - s) * (tractor_z + 0.68) + s * z_sol
            farmer.pos = np.array([float(xy[0]), float(xy[1]), float(z)])
            farmer_rig["pos_op"].Set(Gf.Vec3d(float(xy[0]), float(xy[1]), float(z)))
            farmer_rig["rot_op"].Set(yaw_face)
            farmer_rig["pelvis_t"].Set(Gf.Vec3d(0.0, 0.0, 0.90))
            appui = math.sin(math.pi * a)
            farmer_rig["legs"]["R"][0].Set(-76.0 * appui)
            farmer_rig["legs"]["R"][1].Set(96.0 * appui)
            farmer_rig["legs"]["L"][0].Set(-18.0 * appui)
            farmer_rig["legs"]["L"][1].Set(24.0 * appui)
            farmer_rig["torso_pitch"].Set(12.0 * (1.0 - s) + 2.0 * s)
            farmer_rig["head_pitch"].Set(6.0)
            farmer_rig["arms"]["L"][0].Set(-36.0 * (1.0 - s))
            farmer_rig["arms"]["L"][1].Set(12.0 * (1.0 - s) + 6.0 * s)
            farmer_rig["arms"]["L"][2].Set(-24.0 * (1.0 - s) - 14.0 * s)
            farmer_rig["arms"]["R"][0].Set(-36.0 * (1.0 - s))
            farmer_rig["arms"]["R"][1].Set(-12.0 * (1.0 - s) - 6.0 * s)
            farmer_rig["arms"]["R"][2].Set(-24.0 * (1.0 - s) - 14.0 * s)

    def sortir_de_cabine(seq, fermer_apres: bool = True):
        seq.ajouter("ouverture porte cabine", 0.85, lambda u, t: _pose_porte_interieur(u * u * (3.0 - 2.0 * u)))
        seq.ajouter("descente de cabine", 1.5, lambda u, t: _escalier_cabine(u, monter=False))
        if fermer_apres:
            seq.ajouter("fermeture porte cabine", 0.85, lambda u, t: _pose_porte_exterieur(u, ouvrir=False))

    def monter_en_cabine(seq, porte_fermee: bool = True):
        if porte_fermee:
            seq.ajouter("ouverture porte cabine", 0.85, lambda u, t: _pose_porte_exterieur(u, ouvrir=True))
        seq.ajouter("montée en cabine", 1.5, lambda u, t: _escalier_cabine(u, monter=True))
        seq.ajouter("fermeture porte cabine", 0.85, lambda u, t: _pose_porte_interieur((1.0 - u) * (1.0 - u) * (3.0 - 2.0 * (1.0 - u))))
    def ranger_agriculteur():
        nonlocal caisse_en_main
        caisse_en_main = False
        asseoir_agriculteur_cabine()
        poser_caisse_sur_tracteur()
        for _, img_pack in packs.values():
            img_pack.MakeInvisible()
    def alerte_cabine(active, t):
        k = (1.0 if int(t * 6.0) % 2 == 0 else 0.15) if active else 0.0
        cab_alert_shader.GetInput("emissiveColor").Set(Gf.Vec3f(1.8 * k, 0.16 * k, 0.02 * k))
        cab_alert_shader.GetInput("diffuseColor").Set(Gf.Vec3f(0.95, 0.10, 0.05) if active else Gf.Vec3f(0.12, 0.14, 0.16))

    def sequence_sauvetage():
        """Cabine -> contournement roue arrière -> prise caisse -> sauvetage -> dépose caisse -> cabine."""
        nonlocal release_drone, caisse_en_main
        release_drone = False
        cible = fawn_xy.copy()
        porte = porte_cabine()
        coin_arriere = point_tracteur(-2.58, 1.50)
        rack_caisse = point_tracteur(-2.06, -0.10)
        poste_caisse = point_tracteur(-2.58, -0.10)
        candidats = [f for f in fawns_data if not f["rescued"] and np.linalg.norm(f["pos"][:2] - cible) < 1.5]
        seq = rf.Sequence()
        farmer_rig["img"].MakeVisible()

        if not candidats:
            def liberer():
                nonlocal release_drone, caisse_en_main
                release_drone = True
                suivi.ignorer(cible)
                compteurs["verif_sans_faon"] += 1
                journal("[VÉRIFICATION] Aucun faon à l'endroit signalé (fausse alerte).")
            sortir_de_cabine(seq)
            
            
            marcher_sans_lame(seq, "vers le signalement", porte, cible, fin=liberer)
            marcher_sans_lame(seq, "retour cabine", cible, porte)
            
            monter_en_cabine(seq)
            return seq, None

        faon = min(candidats, key=lambda f: np.linalg.norm(f["pos"][:2] - cible))
        depart = faon["pos"][:2].copy()
        refuge = faon["safe_pos"][:2].copy()
        cap1 = math.atan2(depart[1] - porte[1], depart[0] - porte[0])
        cap2 = math.atan2(refuge[1] - depart[1], refuge[0] - depart[0])
        approche = depart - 0.55 * np.array([math.cos(cap1), math.sin(cap1)])
        approche_refuge = refuge - 0.55 * np.array([math.cos(cap2), math.sin(cap2)])

        def placer_caisse(xy, z, cap):
            caisse_pos_op.Set(Gf.Vec3d(float(xy[0]), float(xy[1]), float(z)))
            caisse_rot_op.Set(math.degrees(cap) + 90.0)
            caisse_img.MakeVisible()

        # La caisse est visible dès le départ sur le porte-caisse arrière du tracteur
        placer_caisse(rack_caisse, tractor_z + 0.78, tractor_yaw)

        def porter_caisse_vide(p, cap, z):
            c_xy = p + 0.42 * np.array([math.cos(cap), math.sin(cap)])
            placer_caisse(c_xy, z + 1.02, cap)

        def porter_caisse_avec_faon(p, cap, z):
            c_xy = p + 0.42 * np.array([math.cos(cap), math.sin(cap)])
            placer_caisse(c_xy, z + 1.02, cap)
            faon["translate_op"].Set(Gf.Vec3d(float(c_xy[0]), float(c_xy[1]), float(z + 1.06)))
            faon["rot_op"].Set(math.degrees(cap) + 90.0)

        def prise_caisse(u, t):
            nonlocal caisse_en_main
            caisse_en_main = True
            z = farmer.placer(poste_caisse, tractor_yaw)
            animate_farmer(farmer_rig, t, walking=False, crouch=0.0, carrying=False)
            mains_xy = poste_caisse + 0.42 * np.array([math.cos(tractor_yaw), math.sin(tractor_yaw)])
            if u <= 0.5:
                k = u * 2.0
                sh_p, el_p, t_p, pz = -32.0 * k, -14.0 - 10.0 * k, 2.0 + 16.0 * k, 0.90 - 0.05 * k
                placer_caisse(rack_caisse, tractor_z + 0.78, tractor_yaw)
            else:
                k = (u - 0.5) * 2.0
                sh_p = -32.0 * (1.0 - k) - 22.0 * k
                el_p = -24.0 * (1.0 - k) - 68.0 * k
                t_p = 18.0 * (1.0 - k) + 5.0 * k
                pz = 0.85 + 0.05 * k
                xy_c = (1.0 - k) * rack_caisse + k * mains_xy
                z_c = (1.0 - k) * (tractor_z + 0.78) + k * (z + 1.02)
                placer_caisse(xy_c, z_c, tractor_yaw)
            farmer_rig["pelvis_t"].Set(Gf.Vec3d(0.0, 0.0, pz))
            farmer_rig["torso_pitch"].Set(t_p)
            for side, r_sign in (("L", 1.0), ("R", -1.0)):
                farmer_rig["arms"][side][0].Set(sh_p)
                farmer_rig["arms"][side][1].Set(18.0 * r_sign)
                farmer_rig["arms"][side][2].Set(el_p)
        def fin_depose(): nonlocal caisse_en_main; caisse_en_main = False
        def depose_caisse(u, t):
            z = farmer.placer(poste_caisse, tractor_yaw)
            animate_farmer(farmer_rig, t, walking=False, crouch=0.0, carrying=False)
            mains_xy = poste_caisse + 0.42 * np.array([math.cos(tractor_yaw), math.sin(tractor_yaw)])
            if u <= 0.5:
                k = u * 2.0
                sh_p = -22.0 * (1.0 - k) - 32.0 * k
                el_p = -68.0 * (1.0 - k) - 24.0 * k
                t_p = 5.0 * (1.0 - k) + 18.0 * k
                pz = 0.90 - 0.05 * k
                xy_c = (1.0 - k) * mains_xy + k * rack_caisse
                z_c = (1.0 - k) * (z + 1.02) + k * (tractor_z + 0.78)
                placer_caisse(xy_c, z_c, tractor_yaw)
            else:
                k = (u - 0.5) * 2.0
                sh_p, el_p, t_p, pz = -32.0 * (1.0 - k), -24.0 * (1.0 - k) - 14.0 * k, 18.0 * (1.0 - k) + 2.0 * k, 0.85 + 0.05 * k
                placer_caisse(rack_caisse, tractor_z + 0.78, tractor_yaw)
            farmer_rig["pelvis_t"].Set(Gf.Vec3d(0.0, 0.0, pz))
            farmer_rig["torso_pitch"].Set(t_p)
            for side, r_sign in (("L", 1.0), ("R", -1.0)):
                farmer_rig["arms"][side][0].Set(sh_p)
                farmer_rig["arms"][side][1].Set(18.0 * r_sign)
                farmer_rig["arms"][side][2].Set(el_p)

        def mise_en_caisse(u, z):
            sol_caisse = depart - 0.12 * np.array([math.cos(cap1), math.sin(cap1)])
            z_sol = get_terrain_z(*sol_caisse)
            mains_xy = approche + 0.40 * np.array([math.cos(cap1), math.sin(cap1)])
            if u <= 0.5:
                k = u * 2.0
                xy_c = (1.0 - k) * mains_xy + k * sol_caisse
                z_c = (1.0 - k) * (z + 1.02) + k * z_sol
                placer_caisse(xy_c, z_c, cap1)
            else:
                k = (u - 0.5) * 2.0
                placer_caisse(sol_caisse, z_sol, cap1)
                xy_f = (1.0 - k) * depart + k * sol_caisse
                z_f = get_terrain_z(*depart) * (1.0 - k) + (z_sol + 0.04) * k
                faon["translate_op"].Set(Gf.Vec3d(float(xy_f[0]), float(xy_f[1]), float(z_f)))
                faon["rot_op"].Set(math.degrees(cap1) + 90.0)

        def pris():
            nonlocal release_drone
            release_drone = True
            journal(f"[AGRICULTEUR] {faon['name']} installé en caisse (sans contact humain) -> le drone repart devant.")

        def relacher_faon(u, z):
            sol_caisse = refuge - 0.15 * np.array([math.cos(cap2), math.sin(cap2)])
            z_sol = get_terrain_z(*sol_caisse)
            mains_xy = approche_refuge + 0.40 * np.array([math.cos(cap2), math.sin(cap2)])
            if u <= 0.5:
                k = u * 2.0
                xy_c = (1.0 - k) * mains_xy + k * sol_caisse
                z_c = (1.0 - k) * (z + 1.02) + k * z_sol
                placer_caisse(xy_c, z_c, cap2)
                faon["translate_op"].Set(Gf.Vec3d(float(xy_c[0]), float(xy_c[1]), float(z_c + 0.04)))
            else:
                k = (u - 0.5) * 2.0
                xy_f = (1.0 - k) * sol_caisse + k * refuge
                z_f = (z_sol + 0.04) * (1.0 - k) + get_terrain_z(*refuge) * k
                faon["translate_op"].Set(Gf.Vec3d(float(xy_f[0]), float(xy_f[1]), float(z_f)))
                xy_c = (1.0 - k) * sol_caisse + k * mains_xy
                z_c = (1.0 - k) * z_sol + k * (z + 1.02)
                placer_caisse(xy_c, z_c, cap2)

        def en_securite():
            faon["translate_op"].Set(Gf.Vec3d(float(refuge[0]), float(refuge[1]), float(get_terrain_z(*refuge))))
            faon["rescued"] = True
            faon["pos"][:2] = refuge
        sortir_de_cabine(seq)
        farmer.marche(seq, "sortie cabine", porte, coin_arriere)
        farmer.marche(seq, "vers le porte-caisse", coin_arriere, poste_caisse)
        seq.ajouter("prise caisse de transport", 1.4, prise_caisse)
        marcher_sans_lame(seq, "vers le faon (caisse)", poste_caisse, approche, porte=True, pendant=porter_caisse_vide)
        farmer.accroupi(seq, "mise en caisse du faon", approche, cap1, True, pendant=mise_en_caisse, fin=pris)
        marcher_sans_lame(seq, "mise à l'abri (en caisse)", approche, approche_refuge, porte=True, pendant=porter_caisse_avec_faon)
        farmer.accroupi(seq, "relâcher en lisière", approche_refuge, cap2, True, pendant=relacher_faon, fin=en_securite)
        marcher_sans_lame(seq, "retour porte-caisse", approche_refuge, poste_caisse, porte=True, pendant=porter_caisse_vide)
        seq.ajouter("dépose caisse sur le tracteur", 1.4, depose_caisse, fin=fin_depose)
        farmer.marche(seq, "contournement roue arrière", poste_caisse, coin_arriere)
        farmer.marche(seq, "retour cabine", coin_arriere, porte)
        monter_en_cabine(seq)
        return seq, faon
    def pos_main(side: str):
        """Position monde exacte d'une main ('L' ou 'R')."""
        cache = UsdGeom.XformCache(Usd.TimeCode.Default())
        p = cache.GetLocalToWorldTransform(
            stage.GetPrimAtPath(f"/World/Farmer/Pelvis/Torso/Shoulder_{side}/Elbow_{side}/Hand")
        ).ExtractTranslation()
        return np.array([p[0], p[1], p[2]], dtype=np.float64)

    def milieu_mains():
        """Point milieu exact entre les deux mains (repère monde)."""
        return 0.5 * (pos_main("L") + pos_main("R"))

    def pose_mains_batterie(phase_t: float, walking: bool):
        """Tient le pack LiPo tout contre le torse (coudes reculés -> zéro clipping avec le tracteur)."""
        sway = 2.0 * math.sin(phase_t * 9.5) if walking else 0.0
        farmer_rig["arms"]["L"][0].Set(8.0 + sway)
        farmer_rig["arms"]["L"][1].Set(-14.0)
        farmer_rig["arms"]["L"][2].Set(-96.0)
        farmer_rig["arms"]["R"][0].Set(8.0 - sway)
        farmer_rig["arms"]["R"][1].Set(14.0)
        farmer_rig["arms"]["R"][2].Set(-96.0)

    def sequence_batterie(niveau_depart):
        """Échange batterie : couvercle ouvert/fermé à la main, 1 seul pas rapide sur le marchepied, zéro clipping."""
        seq = rf.Sequence()
        porte = porte_cabine()
        coin_arriere = point_tracteur(-2.58, 1.50)
        poste_coffre = point_tracteur(-2.32, 0.42)
        slot_neuve = np.array([*point_tracteur(-1.86, 0.485), tractor_z + 0.874])
        slot_usee = np.array([*point_tracteur(-1.86, 0.355), tractor_z + 0.874])
        pied_marche = point_tracteur(0.14, 1.32)
        poste_haut = point_tracteur(0.14, 0.94)
        pad = point_tracteur(PAD_LOCAL_X, 0.0)
        face_marche = tractor_yaw - math.pi / 2.0
        face_drone = math.atan2(pad[1] - poste_haut[1], pad[0] - poste_haut[0])

        z_toit = tractor_z + 2.358
        pose_neuve = np.array([*point_tracteur(0.24, 0.50), z_toit])
        pose_usee = np.array([*point_tracteur(0.02, 0.50), z_toit])
        farmer_rig["img"].MakeVisible()

        def tenir(nom, pos):
            op, img_pack = packs[nom]
            op.Set(Gf.Vec3d(float(pos[0]), float(pos[1]), float(pos[2])))
            img_pack.MakeVisible()

        def porter_marche(nom):
            def _maj(p, cap, z):
                pose_mains_batterie(world.current_time, walking=True)
                tenir(nom, milieu_mains())
            return _maj

        def action_coffre(nom, prendre: bool):
            """La main droite ouvre le couvercle, les deux mains prennent/posent la batterie, la main droite referme."""
            slot = slot_neuve if prendre else slot_usee

            def tenir_gauche():
                farmer_rig["arms"]["L"][0].Set(8.0)
                farmer_rig["arms"]["L"][1].Set(-10.0)
                farmer_rig["arms"]["L"][2].Set(-96.0)
                tenir(nom, pos_main("L"))

            def maj(u, t):
                farmer.placer(poste_coffre, tractor_yaw)
                animate_farmer(farmer_rig, t, walking=False, crouch=0.0, carrying=False)

                if u < 0.30:
                    # 1. Main droite saisit le loquet puis soulève le couvercle (0 -> 95°)
                    if u < 0.10:
                        s = (u / 0.10)
                        s = s * s * (3.0 - 2.0 * s)
                        coffre_lid_op.Set(0.0)
                        farmer_rig["torso_pitch"].Set(12.0 * s)
                        farmer_rig["arms"]["R"][0].Set(-48.0 * s)
                        farmer_rig["arms"]["R"][1].Set(-6.0 + 20.0 * s)
                        farmer_rig["arms"]["R"][2].Set(-14.0 - 14.0 * s)
                    else:
                        s = (u - 0.10) / 0.20
                        s = s * s * (3.0 - 2.0 * s)
                        coffre_lid_op.Set(95.0 * s)
                        farmer_rig["torso_pitch"].Set(12.0 - 8.0 * s)
                        farmer_rig["arms"]["R"][0].Set(-48.0 - 64.0 * s)
                        farmer_rig["arms"]["R"][1].Set(14.0)
                        farmer_rig["arms"]["R"][2].Set(-28.0 + 16.0 * s)
                    if prendre:
                        tenir(nom, slot)
                    else:
                        tenir_gauche()

                elif u < 0.68:
                    # 2. Couvercle ouvert : prise ou dépôt de la batterie dans son compartiment
                    coffre_lid_op.Set(95.0)
                    k = (u - 0.30) / 0.38
                    tendre = math.sin(math.pi * k)
                    farmer_rig["torso_pitch"].Set(4.0 + 18.0 * tendre)
                    farmer_rig["head_pitch"].Set(18.0 * tendre)
                    for side, r_s in (("L", -1.0), ("R", 1.0)):
                        farmer_rig["arms"][side][0].Set(8.0 - 64.0 * tendre)
                        farmer_rig["arms"][side][1].Set(14.0 * r_s)
                        farmer_rig["arms"][side][2].Set(-96.0 + 70.0 * tendre)
                    if prendre:
                        tenir(nom, slot if k < 0.5 else milieu_mains())
                    else:
                        tenir(nom, milieu_mains() if k < 0.5 else slot)

                else:
                    # 3. Main droite attrape le couvercle levé et le referme (95 -> 0°)
                    if u < 0.76:
                        s = (u - 0.68) / 0.08
                        s = s * s * (3.0 - 2.0 * s)
                        coffre_lid_op.Set(95.0)
                        farmer_rig["arms"]["R"][0].Set(8.0 * (1.0 - s) - 112.0 * s)
                        farmer_rig["arms"]["R"][1].Set(14.0)
                        farmer_rig["arms"]["R"][2].Set(-96.0 * (1.0 - s) - 12.0 * s)
                    elif u < 0.94:
                        s = (u - 0.76) / 0.18
                        s = s * s * (3.0 - 2.0 * s)
                        coffre_lid_op.Set(95.0 * (1.0 - s))
                        farmer_rig["torso_pitch"].Set(4.0 + 10.0 * s)
                        farmer_rig["arms"]["R"][0].Set(-112.0 + 64.0 * s)
                        farmer_rig["arms"]["R"][1].Set(14.0)
                        farmer_rig["arms"]["R"][2].Set(-12.0 - 16.0 * s)
                    else:
                        s = (u - 0.94) / 0.06
                        coffre_lid_op.Set(0.0)
                        farmer_rig["torso_pitch"].Set(14.0 * (1.0 - s))
                        farmer_rig["arms"]["R"][0].Set(-48.0 * (1.0 - s) + (8.0 if prendre else 0.0) * s)
                        farmer_rig["arms"]["R"][1].Set(14.0 * (1.0 - s) + (14.0 if prendre else -6.0) * s)
                        farmer_rig["arms"]["R"][2].Set(-28.0 * (1.0 - s) + (-96.0 if prendre else -14.0) * s)

                    if prendre:
                        tenir_gauche() if u < 0.96 else tenir(nom, milieu_mains())
                    else:
                        if u < 0.92:
                            tenir(nom, slot)
                        else:
                            packs[nom][1].MakeInvisible()
            return maj

        def animer_marchepied(monter: bool, nom_pack: str):
            """Montée/descente rapide en 1 pas : plie une jambe, prend appui sur l'unique marche, bras collés au torse."""
            def maj(u, t):
                k = u if monter else (1.0 - u)  # k=0 : au sol, k=1 : debout sur le marchepied
                if k < 0.38:
                    # Lève et plie la jambe gauche pour poser le pied sur la marche
                    a = k / 0.38
                    s = a * a * (3.0 - 2.0 * a)
                    xy = (1.0 - 0.15 * s) * pied_marche + (0.15 * s) * poste_haut
                    dz = 0.0
                    hip_l, knee_l = -86.0 * s, 102.0 * s
                    hip_r, knee_r = 0.0, 0.0
                    torso_p = 14.0 * s
                else:
                    # Pousse sur la jambe pliée et monte sur la marche en un seul mouvement fluide
                    a = (k - 0.38) / 0.62
                    s = a * a * (3.0 - 2.0 * a)
                    xy = (1.0 - s) * ((0.85 * pied_marche) + (0.15 * poste_haut)) + s * poste_haut
                    dz = 0.68 * s
                    hip_l, knee_l = -86.0 * (1.0 - s), 102.0 * (1.0 - s)
                    trail = math.sin(math.pi * a)
                    hip_r, knee_r = -46.0 * trail, 66.0 * trail
                    torso_p = 14.0 * (1.0 - s)

                cap = face_marche if monter else (face_drone + (face_marche - face_drone) * min(1.0, u * 2.5))
                farmer.placer(xy, cap, dz=dz)
                animate_farmer(farmer_rig, t, walking=False, crouch=0.0, carrying=False)
                farmer_rig["legs"]["L"][0].Set(hip_l)
                farmer_rig["legs"]["L"][1].Set(knee_l)
                farmer_rig["legs"]["R"][0].Set(hip_r)
                farmer_rig["legs"]["R"][1].Set(knee_r)
                farmer_rig["torso_pitch"].Set(torso_p)
                pose_mains_batterie(t, walking=False)
                tenir(nom_pack, milieu_mains())
            return maj

        def pose_toit_bras(k: float, cap_cible: float = face_drone):
            """Lève d'abord les bras coudes pliés hors carrosserie (k<=0.45), puis tend au-dessus du toit (k>0.45)."""
            farmer.placer(poste_haut, cap_cible, dz=0.68)
            animate_farmer(farmer_rig, world.current_time, walking=False, crouch=0.0, carrying=False)
            farmer_rig["pelvis_t"].Set(Gf.Vec3d(0.0, 0.0, 0.90 + 0.04 * k))
            farmer_rig["torso_pitch"].Set(2.0 * k)
            farmer_rig["head_pitch"].Set(-18.0 * k)
            if k <= 0.45:
                a = k / 0.45
                s = a * a * (3.0 - 2.0 * a)
                sh_p = 8.0 * (1.0 - s) - 140.0 * s
                el_p = -96.0 * (1.0 - s) - 102.0 * s
            else:
                a = (k - 0.45) / 0.55
                s = a * a * (3.0 - 2.0 * a)
                sh_p = -140.0 + 6.0 * s
                el_p = -102.0 * (1.0 - s) - 6.0 * s
            for side, r_s in (("L", -1.0), ("R", 1.0)):
                farmer_rig["arms"][side][0].Set(sh_p)
                farmer_rig["arms"][side][1].Set(14.0 * r_s)
                farmer_rig["arms"][side][2].Set(el_p)

        def poser_neuve_bord(u, t):
            a = math.sin(math.pi * u)
            pose_toit_bras(0.78 * a)
            tenir("Neuve", milieu_mains() if u < 0.5 else pose_neuve)

        def retirer_usee(u, t):
            a = math.sin(math.pi * u)
            pose_toit_bras(1.0 * a)
            tenir("Neuve", pose_neuve)
            if 0.45 <= u < 0.85:
                tenir("Usee", milieu_mains())
            elif u >= 0.85:
                tenir("Usee", pose_usee)

        def installer_neuve(u, t):
            a = math.sin(math.pi * u)
            pose_toit_bras(1.0 * a)
            tenir("Usee", pose_usee)
            if u < 0.20:
                tenir("Neuve", pose_neuve)
            elif u < 0.62:
                tenir("Neuve", milieu_mains())
            else:
                packs["Neuve"][1].MakeInvisible()

        def installee():
            nonlocal battery_pct, battery_swap_done
            battery_pct = 100.0
            battery_swap_done = True
            packs["Neuve"][1].MakeInvisible()
            journal("[BATTERIE 100%] Batterie neuve installée.")

        def reprendre_usee(u, t):
            a = math.sin(math.pi * u)
            pose_toit_bras(0.78 * a)
            tenir("Usee", pose_usee if u < 0.48 else milieu_mains())

        # Séquence complète
        sortir_de_cabine(seq)
        farmer.marche(seq, "sortie de cabine", porte, coin_arriere)
        farmer.marche(seq, "vers le coffre batterie", coin_arriere, poste_coffre)
        seq.ajouter("prise batterie neuve", 2.2, action_coffre("Neuve", prendre=True))
        farmer.marche(seq, "contournement roue arrière", poste_coffre, coin_arriere, porte=True, pendant=porter_marche("Neuve"))
        farmer.marche(seq, "vers le marchepied", coin_arriere, pied_marche, porte=True, pendant=porter_marche("Neuve"))
        seq.ajouter("montée", 1.0, animer_marchepied(monter=True, nom_pack="Neuve"))
        seq.ajouter("dépose batterie neuve sur le bord", 1.0, poser_neuve_bord)
        seq.ajouter("retrait batterie usée", 2.0, retirer_usee)
        seq.ajouter("pose batterie neuve", 2.0, installer_neuve, fin=installee)
        seq.ajouter("prise batterie usée", 0.9, reprendre_usee)
        seq.ajouter("descente", 1.0, animer_marchepied(monter=False, nom_pack="Usee"))
        farmer.marche(seq, "rangement batterie usée", pied_marche, coin_arriere, porte=True, pendant=porter_marche("Usee"))
        farmer.marche(seq, "vers le coffre batterie", coin_arriere, poste_coffre, porte=True, pendant=porter_marche("Usee"))
        seq.ajouter("dépôt batterie usée au coffre", 2.2, action_coffre("Usee", prendre=False))
        farmer.marche(seq, "contournement roue arrière", poste_coffre, coin_arriere)
        farmer.marche(seq, "retour cabine", coin_arriere, porte)
        monter_en_cabine(seq)
        return seq

        

    def demarrer_demi_tour(t):
        nonlocal phase, turn_start_time, turn_cx, turn_cy, turn_direction
        phase = "HEADLAND_TURN"
        turn_start_time = t
        turn_cx = tractor_x
        turn_cy = tractor_y + TURN_RADIUS
        turn_direction = 1 if math.cos(tractor_yaw) > 0 else -1
    def demarrer_pre_scan():
        nonlocal phase, scan_stage, scan_dist
        phase = "PRE_SCAN"
        scan_stage = 0
        scan_dist = SCAN_START_DIST
    print("\n=== SIMULATION PRAIRIE BOTANIQUE + AGRICULTEUR ARTICULÉ + ARUCO TOIT ===")
    print("[PHASE 1] Décollage vertical du drone vers 6,50 m...")
    def _fmt_duree(sec: float) -> str:
        s = max(0, int(sec))
        h, rem = divmod(s, 3600)
        m, s = divmod(rem, 60)
        return f"{h:02d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"

    
    omni.timeline.get_timeline_interface().play()
    # Pré-stabilisation RTX (shaders, BVH herbe, exposition) avant la frame 1
    if MODE_PATHTRACING:
        carb.settings.get_settings().set("/rtx/pathtracing/spp", 2)
        carb.settings.get_settings().set("/rtx/pathtracing/totalSpp", 2)
        carb.settings.get_settings().set("/rtx/pathtracing/clampSpp", 2)
    for _ in range(5 if (LEGER or TEST_MODE) else 60):
        world.render()
    if MODE_PATHTRACING:
        carb.settings.get_settings().set("/rtx/pathtracing/spp", SPP_VIDEO)
        carb.settings.get_settings().set("/rtx/pathtracing/totalSpp", SPP_VIDEO)
        carb.settings.get_settings().set("/rtx/pathtracing/clampSpp", SPP_VIDEO)
        for _ in range(4):
            world.render()
    
    prev_cine_pos = None
    temps_mission = 0.0
    temps_fauche_actif = 0.0
    t_depart_rendu = datetime.now()
    last_time = world.current_time
    asseoir_agriculteur_cabine()
    poser_caisse_sur_tracteur()
    if TEST_MODE == "sauvetage":
        fawn_xy = fawns_data[0]["pos"][:2].copy()
        phase = "FAWN_RESCUE"
        sequence, _ = sequence_sauvetage()
        journal("[TEST] Démarrage direct sur la séquence sauvetage (porte + caisse + faon).")
    elif TEST_MODE == "batterie":
        battery_pct = 20.0
        backend.motors_enabled = False
        vd.attach_drone_to_tractor(stage, np.array([drone_start_x, drone_start_y, drone_start_z]), tractor_x, tractor_y, tractor_yaw, PAD_Z)
        phase = "SWAP_EXCHANGING"
        sequence = sequence_batterie(battery_pct)
        journal("[TEST] Démarrage direct sur l'échange de batterie.")
    elif TEST_MODE == "atterrissage":
        phase = "FINAL_SEARCH_PAD"
        journal("[TEST] Démarrage direct sur recherche + atterrissage ArUco ID 0.")
    elif TEST_MODE == "demitour":
        demarrer_demi_tour(last_time)
        journal("[TEST] Démarrage direct sur le demi-tour en bout de bande.")
    elif TEST_MODE in ("lidar", "yolo"):
        phase = "PATROL_PASS"
        last_rear_seen = last_time
        journal(f"[TEST] Démarrage direct en patrouille ({TEST_MODE}).")
    
    try:
        while simulation_app.is_running():
            world.step(render=True)
            now = world.current_time
            dt = max(0.0, now - last_time)
            last_time = now
            step += 1
            temps_mission += dt
            if phase in ("PATROL_PASS", "HEADLAND_TURN") and current_tractor_speed > 0.05:
                temps_fauche_actif += dt
            if CAMPAGNE:   # pas de fenêtre à fermer : la mission s'arrête d'elle-même
                if phase == "LANDED":
                    fin_campagne = now + 3.0 if fin_campagne is None else fin_campagne
                    if now >= fin_campagne:
                        termine = True
                        break
                elif temps_mission > DUREE_MAX:
                    journal(f"[CAMPAGNE] Mission interrompue après {DUREE_MAX:.0f} s simulées.")
                    break
            

            if dt > 0.0 and backend.motors_enabled and phase not in ("LANDED", "SWAP_EXCHANGING"):
                battery_pct = max(5.0, battery_pct - DRAIN * dt)

            if dt > 0.0:
                if phase == "TAKEOFF":
                    current_tractor_speed = 0.0

                elif phase in ("PATROL_PASS", "FAWN_APPROACH"):
                    p = PASSES[current_pass_idx]
                    tractor_yaw = p["yaw"]
                    consigne = TRACTOR_CRUISE_SPEED
                    if phase == "FAWN_APPROACH":
                        consigne = 0.0  # faon signalé : le tracteur freine
                    elif now - last_rear_seen > 2.0:
                        consigne = 0.8  # drone perdu de vue (ArUco ID 1) : on ralentit
                    accel = 0.8 if consigne > current_tractor_speed else 1.8
                    current_tractor_speed += float(np.clip(consigne - current_tractor_speed, -accel * dt, accel * dt))
                    tractor_x += math.cos(tractor_yaw) * current_tractor_speed * dt

                    pass_done = (tractor_x >= p["x_end"]) if math.cos(tractor_yaw) > 0 else (tractor_x <= p["x_end"])
                    if pass_done and phase == "PATROL_PASS":
                        tractor_x = p["x_end"]
                        current_tractor_speed = 0.0
                        mow_grass_under_8m_bar(tractor_x, tractor_y, tractor_yaw, grass_xy, grass_scales, grass_protos, scales_attr, protos_attr, grass_mowed)

                        if current_pass_idx == 1 and not battery_swap_done:
                            phase = "SWAP_SEARCH_PAD"
                            swap_resume = "HEADLAND_TURN"
                            pad_estimate = None
                            journal(f"[PAUSE BATTERIE ({battery_pct:.0f}%)] Mi-chantier -> tracteur arrêté, le drone rentre sur le toit...")
                        elif current_pass_idx < len(PASSES) - 1:
                            demarrer_demi_tour(now)
                            journal(f"[DEMI-TOUR {current_pass_idx + 1}/3] -> bande {current_pass_idx + 2}")
                        else:
                            phase = "FINAL_SEARCH_PAD"
                            pad_estimate = None
                            journal("[FIN DE FAUCHE] Tracteur arrêté, atterrissage final...")

                elif phase == "HEADLAND_TURN":
                    tau = min(1.0, (now - turn_start_time) / TURN_DURATION)
                    theta = math.pi * 0.5 * (1.0 - math.cos(math.pi * tau))
                    dtheta_dt = (math.pi * math.pi / (2.0 * TURN_DURATION)) * math.sin(math.pi * tau)

                    if turn_direction == 1:
                        tractor_yaw = theta
                        tractor_x = turn_cx + TURN_RADIUS * math.sin(theta)
                    else:
                        tractor_yaw = math.pi - theta
                        tractor_x = turn_cx - TURN_RADIUS * math.sin(theta)
                    tractor_y = turn_cy - TURN_RADIUS * math.cos(theta)
                    current_tractor_speed = TURN_RADIUS * dtheta_dt

                    if tau >= 1.0:
                        last_rear_seen = now
                        current_pass_idx += 1
                        tractor_x = PASSES[current_pass_idx]["x_start"]
                        tractor_y = PASSES[current_pass_idx]["y"]
                        tractor_yaw = PASSES[current_pass_idx]["yaw"]
                        demarrer_pre_scan()
                        journal(f"[BANDE {current_pass_idx + 1}/{len(PASSES)}] Balayage initial de sécurité avant fauche...")

                else:
                    current_tractor_speed = 0.0

                tractor_z = get_terrain_z(tractor_x, tractor_y)
                tractor_pos_op.Set(Gf.Vec3d(tractor_x, tractor_y, tractor_z))
                tractor_rot_op.Set(math.degrees(tractor_yaw))
                if sequence is None:
                    asseoir_agriculteur_cabine()
                if not caisse_en_main:
                    poser_caisse_sur_tracteur()
                if current_tractor_speed > 1e-4:
                    for idx, (spin_op, radius) in enumerate(wheel_ops):
                        wheel_angles[idx] = (wheel_angles[idx] + math.degrees((current_tractor_speed * dt) / radius)) % 360.0
                        spin_op.Set(wheel_angles[idx])

                if phase in ("PATROL_PASS", "HEADLAND_TURN") and current_tractor_speed > 0.05:
                    for idx, d_op in enumerate(disc_ops):
                        disc_angles[idx] = (disc_angles[idx] + 950.0 * dt) % 360.0
                        d_op.Set(disc_angles[idx])

                if sequence is not None:
                    sequence.avancer(now)
                if phase in ("FAWN_APPROACH", "FAWN_RESCUE"):
                    alerte_cabine(True, now)

                if current_tractor_speed > 0.05 and step % 2 == 0:
                    mow_grass_under_8m_bar(tractor_x, tractor_y, tractor_yaw, grass_xy, grass_scales, grass_protos, scales_attr, protos_attr, grass_mowed)
                
                update_mower_clippings(clip_pos_attr, tractor_x, tractor_y, tractor_yaw, phase == "PATROL_PASS", now)

            

            bruit_xy = rng_capteurs.normal(0.0, vd.DRONE_POS_BRUIT_M, size=2)
            bruit_z = float(rng_capteurs.normal(0.0, 0.65 * vd.DRONE_POS_BRUIT_M))
            drone_pos_est = backend.pos + np.array([bruit_xy[0], bruit_xy[1], bruit_z])

            pad_world_z = tractor_z + PAD_Z
            resting_world_z = pad_world_z + 0.15
            mowed_pct = 100.0 * float(np.sum(grass_mowed & masque_parcelle)) / total_parcelle

            # ==================================================================
            # CAMÉRA 1 : ARRIÈRE (SUIVI TRACTEUR VIA ARUCO ID 1)
            # ==================================================================
            rear_id1 = None
            bgr_rear = None
            rgba_rear = rear_cam.get_rgba()
            if rgba_rear is not None and rgba_rear.size > 0:
                bgr_rear = cv2.cvtColor(rgba_rear[:, :, :3], cv2.COLOR_RGB2BGR)
                corners, ids, _ = detector.detectMarkers(bgr_rear)
                if ids is not None:
                    cv2.aruco.drawDetectedMarkers(bgr_rear, corners, ids)
                    for c, mid in zip(corners, ids.flatten()):
                        if int(mid) == 1:
                            pts = c[0]
                            w_px = float(np.linalg.norm(pts[0] - pts[1]))
                            if w_px > 4.0:
                                dist_m = (front_inner_size * fx_rear) / w_px
                                u, v = pts.mean(axis=0)
                                rel_vec = vd.locate_rear_target(u, v, dist_m, backend.rot, fx_rear, fy_rear, cx_rear, cy_rear)
                                fwd_d = np.array([math.cos(backend.target_yaw), math.sin(backend.target_yaw)])
                                lat_d = np.array([-fwd_d[1], fwd_d[0]])
                                long_dist = float(-np.dot(rel_vec[:2], fwd_d))
                                lat_err = float(-np.dot(rel_vec[:2], lat_d))
                                rear_id1 = (long_dist, lat_err, float(u), float(v))
                                last_rear_seen = now

                                cv2.circle(bgr_rear, (int(u), int(v)), 5, (0, 255, 0), -1)
                                cv2.putText(
                                    bgr_rear,
                                    f"ID 1 (48cm) | Dist: {long_dist:.2f}m | Lat: {lat_err:+.2f}m",
                                    (max(10, int(u) - 180), max(30, int(v) - 16)),
                                    cv2.FONT_HERSHEY_SIMPLEX,
                                    0.60,
                                    (0, 255, 0),
                                    2,
                                )

                cv2.rectangle(bgr_rear, (10, 10), (745, 96), (20, 20, 20), -1)
                bat_col = (0, 230, 80) if battery_pct > 35.0 else (0, 140, 255)
                cv2.putText(bgr_rear, f"PHASE: {phase} | Bande {current_pass_idx + 1}/{len(PASSES)} | Fauche: {mowed_pct:.1f}%", (20, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.60, (255, 255, 255), 2)
                cv2.putText(
                    bgr_rear,
                    f"Bat: {battery_pct:.0f}% | Faons: {rescued_count}/{len(fawns_data)} | Mission: {_fmt_duree(temps_mission)} | Fauche: {_fmt_duree(temps_fauche_actif)}",
                    (20, 68), cv2.FONT_HERSHEY_SIMPLEX, 0.55, bat_col, 2,
                )
                bandeau = ""
                if phase in ("FAWN_APPROACH", "FAWN_RESCUE"):
                    bandeau = "FAON DETECTE - " + (sequence.nom.upper() if sequence else "TRACTEUR EN FREINAGE")
                elif phase == "SWAP_EXCHANGING":
                    bandeau = "PAUSE BATTERIE - " + (sequence.nom.upper() if sequence else "")
                if bandeau:
                    cv2.rectangle(bgr_rear, (10, 106), (745, 148), (0, 0, 210), -1)
                    ascii_txt = bandeau.encode("ascii", "ignore").decode()
                    cv2.putText(bgr_rear, ascii_txt, (20, 134), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (255, 255, 255), 2)

            # ==================================================================
            # CAMÉRA 2 : NADIR (DÉTECTION FAONS + ARUCO ID 0 TOIT)
            # ==================================================================
            bgr_nadir = None
            rgba_nadir = nadir_cam.get_rgba()
            if rgba_nadir is not None and rgba_nadir.size > 0:
                propre = cv2.cvtColor(rgba_nadir[:, :, :3], cv2.COLOR_RGB2BGR)
                bgr_nadir = propre.copy()

                # 1. ArUco ID 0, lu sur l'image brute (avant tout dessin)
                corners, ids, _ = detector.detectMarkers(propre)
                if ids is not None:
                    cv2.aruco.drawDetectedMarkers(bgr_nadir, corners, ids)
                    for c, mid in zip(corners, ids.flatten()):
                        if int(mid) == 0:
                            u, v = (float(a) for a in c[0].mean(axis=0))
                            found = vd.locate_on_ground_plane(u, v, drone_pos_est, backend.rot, fx_nadir, fy_nadir, cx_nadir, cy_nadir, pad_world_z)
                            if found is not None:
                                pad_estimate = found
                                pad_seen_at = now
                                ex, ey = pad_estimate - drone_pos_est[:2]
                                cv2.line(bgr_nadir, (320, 240), (int(u), int(v)), (0, 220, 255), 2)
                                cv2.putText(bgr_nadir, f"ID 0 | dX={ex:+.2f}m dY={ey:+.2f}m", (12, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)

                # 2. Faons : YOLO sur l'image RGB brute + filtrage géométrique
                sol_z = get_terrain_z(float(drone_pos_est[0]), float(drone_pos_est[1]))
                nouvelles = detecteur.analyser(propre, now) if drone_pos_est[2] - sol_z > 2.5 else None
                for u, v, box, conf in (nouvelles or []):
                    brutes_yolo += 1
                    xy = vd.locate_on_ground_plane(u, v, drone_pos_est, backend.rot, fx_nadir, fy_nadir, cx_nadir, cy_nadir, sol_z + 0.2)
                    if xy is None:
                        continue
                    z_xy = get_terrain_z(float(xy[0]), float(xy[1]))
                    xy = vd.locate_on_ground_plane(u, v, drone_pos_est, backend.rot, fx_nadir, fy_nadir, cx_nadir, cy_nadir, z_xy + 0.2)
                    if xy is None:
                        continue

                    valide, motif = vd.detection_faon_valide(
                        u, v, box, conf, xy, drone_pos_est, fx_nadir, fy_nadir, z_xy
                    )
                    if valide and phase in ("PRE_SCAN", "PATROL_PASS", "REJOIN"):
                        lx, ly = local_tracteur(xy)
                        lx_min = 1.8 if phase in ("PRE_SCAN", "REJOIN") else 2.5
                        if lx < lx_min or abs(ly) > 5.5:
                            valide, motif = False, "hors_bande"

                    if not valide:
                        rejets_fp[motif] = rejets_fp.get(motif, 0) + 1
                        cv2.drawMarker(bgr_nadir, (int(u), int(v)), (160, 160, 160), cv2.MARKER_TILTED_CROSS, 12, 1)
                        cv2.putText(bgr_nadir, f"FP:{motif}", (max(4, int(u) - 30), max(18, int(v) - 10)),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.42, (160, 160, 160), 1)
                        continue

                    valides_yolo += 1
                    if phase in ("PRE_SCAN", "PATROL_PASS", "REJOIN"):
                        confirme = suivi.ajouter(xy, now)
                        if confirme is not None:
                            fawn_xy = confirme
                            phase = "FAWN_APPROACH"
                            approach_start = seen_fawn_at = now
                            stable_since = None
                            journal(f"\n[ALERTE FAON] YOLO {conf:.2f}, confirmé à ({fawn_xy[0]:.1f} ; {fawn_xy[1]:.1f}) -> freinage du tracteur")
                            if CAMPAGNE:
                                restants = [f for f in fawns_data if not f["rescued"]]
                                proche = min(restants, key=lambda f: float(np.linalg.norm(f["pos"][:2] - fawn_xy)), default=None)
                                ecart = None if proche is None else float(np.linalg.norm(proche["pos"][:2] - fawn_xy))
                                vrai = proche if ecart is not None and ecart < 1.5 else None
                                alerte_en_cours = {
                                    "t": round(float(now), 2), "conf": round(float(conf), 3),
                                    "estime": [round(float(fawn_xy[0]), 2), round(float(fawn_xy[1]), 2)],
                                    "faon": None if vrai is None else vrai["name"],
                                    "ecart_m": None if ecart is None else round(ecart, 2),
                                    "barre_alerte_m": None if vrai is None else round(repere_tracteur(vrai)[0] - BARRE_AVANT, 2),
                                    "barre_arret_m": None, "vitesse_alerte": round(float(current_tractor_speed), 2),
                                }
                                alertes.append(alerte_en_cours)
                                if vrai is None:
                                    alerte_en_cours = None
                            break
                    elif phase == "FAWN_APPROACH" and np.linalg.norm(xy - fawn_xy) < 1.2:
                        fawn_xy = 0.75 * fawn_xy + 0.25 * xy  # la position s'affine au-dessus du faon
                        seen_fawn_at = now

                detecteur.dessiner(bgr_nadir)

                cv2.line(bgr_nadir, (300, 240), (340, 240), (255, 220, 0), 1)
                cv2.line(bgr_nadir, (320, 220), (320, 260), (255, 220, 0), 1)
                cv2.rectangle(bgr_nadir, (8, 8), (540, 46), (20, 20, 20), -1)
                cv2.putText(bgr_nadir, f"NADIR | {phase} | Z={drone_pos_est[2]:.2f}m | Bat={battery_pct:.0f}%", (16, 33), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (255, 255, 255), 2)
                lidar.dessiner_radar(bgr_nadir)
                    
                

                
            # Contrôle honnête : un faon qui arrive sous la barre sans avoir été détecté est signalé
            if phase == "PATROL_PASS" and current_tractor_speed > 0.3:
                for faon in fawns_data:
                    d = faon["pos"][:2] - np.array([tractor_x, tractor_y])
                    devant = d[0] * math.cos(tractor_yaw) + d[1] * math.sin(tractor_yaw)
                    cote = -d[0] * math.sin(tractor_yaw) + d[1] * math.cos(tractor_yaw)
                    if not faon["rescued"] and faon["name"] not in missed and 1.5 < devant < 2.9 and abs(cote) < 4.0:
                        missed.add(faon["name"])
                        journal(f"[ÉCHEC DÉTECTION] {faon['name']} passe sous la barre de fauche sans avoir été vu !")

            # Même contrôle pendant le freinage : la barre passe-t-elle sur un faon avant l'arrêt ?
            if phase == "FAWN_APPROACH" and current_tractor_speed > 0.3:
                for faon in fawns_data:
                    devant, cote = repere_tracteur(faon)
                    if not faon["rescued"] and faon["name"] not in ecrases and 1.5 < devant < 2.9 and abs(cote) < 4.0:
                        ecrases.add(faon["name"])
                        journal(f"[ÉCHEC FREINAGE] {faon['name']} : la barre passe dessus avant l'arrêt du tracteur !")

            # Campagne : distance entre la barre et le faon une fois le tracteur arrêté
            if alerte_en_cours is not None:
                if phase not in ("FAWN_APPROACH", "FAWN_RESCUE"):
                    alerte_en_cours = None
                elif current_tractor_speed < 0.05:
                    cible_alerte = next(f for f in fawns_data if f["name"] == alerte_en_cours["faon"])
                    alerte_en_cours["barre_arret_m"] = round(repere_tracteur(cible_alerte)[0] - BARRE_AVANT, 2)
                    alerte_en_cours = None

            # Batterie critique : retour immédiat, même au milieu d'une bande
            if phase == "PATROL_PASS" and battery_pct <= BATTERIE_CRITIQUE:
                phase = "SWAP_SEARCH_PAD"
                swap_resume = "REJOIN"
                pad_estimate = None
                current_tractor_speed = 0.0
                journal(f"[BATTERIE CRITIQUE ({battery_pct:.0f}%)] Pause immédiate, retour sur le toit...")

            if viewer is not None:
                viewer.update(bgr_rear, bgr_nadir)

            if video is not None:
                seq_nom = sequence.nom if sequence is not None else None
                agri_pos = farmer.pos.copy() if (sequence is not None and farmer.pos is not None) else None
                f_tr = np.array([math.cos(tractor_yaw), math.sin(tractor_yaw), 0.0])
                ctx = {
                    "t": now, "phase": phase, "yaw": tractor_yaw, "pad_z": PAD_Z,
                    "tractor": np.array([tractor_x, tractor_y, tractor_z]),
                    "drone": np.array(backend.pos, float),
                    "fwd": f_tr, "lat": np.array([-f_tr[1], f_tr[0], 0.0]),
                    "farmer": agri_pos, "sequence": seq_nom,
                    "fawn": fawn_xy if phase in ("FAWN_APPROACH", "FAWN_RESCUE") else None,
                }
                plan = realisateur.mettre_a_jour(ctx, 0.033 if t_video_prec is None else max(1e-3, now - t_video_prec))
                t_video_prec = now
                cine_cam.set_world_pose(position=plan["pos"], orientation=plan["quat"], camera_axes="world")
                cine_cam.set_focal_length(plan["focale"])
                world.render()
                if prev_cine_pos is not None and float(np.linalg.norm(plan["pos"] - prev_cine_pos)) > 2.5:
                    world.render()
                prev_cine_pos = np.array(plan["pos"], dtype=np.float64)
                etat = {
                    "phase": phase, "tracteur": (tractor_x, tractor_y, tractor_yaw),
                    "fauche_en_cours": current_tractor_speed > 0.05,
                    "faons": [(float(f["pos"][0]), float(f["pos"][1]), bool(f["rescued"])) for f in fawns_data],
                    "drone": backend.pos, "agriculteur": agri_pos, "alerte": fawn_xy,
                    "batterie": battery_pct, "sauves": sum(1 for f in fawns_data if f["rescued"]),
                    "total_faons": len(fawns_data), "fauche_pct": mowed_pct,
                    
                    "temps_reel": temps_mission, "temps_fauche_reel": temps_fauche_actif,
                }
                ecrit = video.image(now, cine_cam.get_rgba(), bgr_rear, bgr_nadir, etat, plan)
                if ecrit and video.nb_images % 30 == 0:
                    ecoule = (datetime.now() - t_depart_rendu).total_seconds()
                    s_img = ecoule / max(1, video.nb_images)
                    eta = max(0.0, (26000 - video.nb_images) * s_img)
                    print(
                        f"[RENDU] {video.nb_images} img ({video.duree():.0f}s vidéo) | "
                        f"{s_img:.2f} s/img | Fauche {mowed_pct:.1f}% | "
                        f"Faons {rescued_count}/{len(fawns_data)} | {phase} | "
                        f"Écoulé {_fmt_duree(ecoule)} | ETA ~{_fmt_duree(eta)}",
                        flush=True,
                    )
                if phase == "LANDED":
                    if fin_video is None:
                        fin_video = now + 9.0
                    elif now >= fin_video:
                        video.fermer()
                        video = None
                        if QUITTER:
                            break

            if phase == "FAWN_RESCUE" and sequence is not None and sequence.terminee:
                sequence = None
                ranger_agriculteur()
                alerte_cabine(False, now)
                rescued_count = sum(1 for f in fawns_data if f["rescued"])
                journal(f"[SAUVETAGE TERMINÉ] {rescued_count}/{len(fawns_data)} faons à l'abri, agriculteur en cabine.")
                demarrer_pre_scan()
                

            # ==================================================================
            # GUIDAGE DU DRONE
            # ==================================================================
            fwd_tractor = np.array([math.cos(tractor_yaw), math.sin(tractor_yaw)])
            lat_tractor = np.array([-fwd_tractor[1], fwd_tractor[0]])

            if phase == "TAKEOFF":
                pad_xy = np.array([tractor_x + PAD_LOCAL_X * fwd_tractor[0], tractor_y + PAD_LOCAL_X * fwd_tractor[1]])
                backend.target_yaw = tractor_yaw
                backend.target_pos = np.array([pad_xy[0], pad_xy[1], CRUISE_ALT])
                backend.target_vel = np.zeros(3)
                if abs(drone_pos_est[2] - CRUISE_ALT) < 0.30:
                    demarrer_pre_scan()
                    journal("[BANDE 1/4] Décollage terminé -> balayage de la zone devant le tracteur...")

            elif phase == "PRE_SCAN":
                backend.target_yaw = tractor_yaw
                p_debut = np.array([tractor_x, tractor_y]) + SCAN_START_DIST * fwd_tractor
                p_fin = np.array([tractor_x, tractor_y]) + TARGET_LEAD_DIST * fwd_tractor
                if scan_stage == 0:
                    to_start = p_debut - drone_pos_est[:2]
                    d_start = float(np.linalg.norm(to_start))
                    vel_xy = (to_start / d_start) * min(2.2, 1.3 * d_start) if d_start > 0.20 else np.zeros(2)
                    backend.target_vel = np.array([vel_xy[0], vel_xy[1], 0.0])
                    backend.target_pos = np.array([p_debut[0], p_debut[1], CRUISE_ALT])
                    if d_start < 0.45 and abs(drone_pos_est[2] - CRUISE_ALT) < 0.30:
                        scan_stage = 1
                        scan_dist = SCAN_START_DIST
                else:
                    scan_dist = min(TARGET_LEAD_DIST, scan_dist + SCAN_SPEED * dt)
                    cible_scan = np.array([tractor_x, tractor_y]) + scan_dist * fwd_tractor
                    backend.target_pos = np.array([cible_scan[0], cible_scan[1], CRUISE_ALT])
                    backend.target_vel = np.array([fwd_tractor[0] * SCAN_SPEED, fwd_tractor[1] * SCAN_SPEED, 0.0]) if scan_dist < TARGET_LEAD_DIST else np.zeros(3)
                    d_fin = float(np.linalg.norm(p_fin - drone_pos_est[:2]))
                    if scan_dist >= TARGET_LEAD_DIST and d_fin < 0.65 and abs(drone_pos_est[2] - CRUISE_ALT) < 0.30:
                        phase = "PATROL_PASS"
                        last_rear_seen = now
                        journal(f"[BANDE {current_pass_idx + 1}/{len(PASSES)}] Balayage initial terminé -> Début de la fauche sur 8,0 m de large...")

            elif phase == "PATROL_PASS":
                backend.target_yaw = tractor_yaw
                lead_anchor = np.array([tractor_x, tractor_y]) + TARGET_LEAD_DIST * fwd_tractor

                if rear_id1 is not None:
                    long_dist, lat_err, _, _ = rear_id1
                    v_fwd = current_tractor_speed + 0.85 * ((TARGET_LEAD_DIST - 1.77) - long_dist)
                    v_lat = -1.1 * lat_err
                    vel_xy = v_fwd * fwd_tractor + v_lat * lat_tractor
                    backend.target_vel = np.array([vel_xy[0], vel_xy[1], 0.0])
                    backend.target_pos = np.array([drone_pos_est[0] + vel_xy[0] * 0.25, drone_pos_est[1] + vel_xy[1] * 0.25, CRUISE_ALT])
                else:
                    vel_xy = current_tractor_speed * fwd_tractor
                    backend.target_vel = np.array([vel_xy[0], vel_xy[1], 0.0])
                    backend.target_pos = np.array([lead_anchor[0], lead_anchor[1], CRUISE_ALT])

            elif phase == "HEADLAND_TURN":
                backend.target_yaw = tractor_yaw
                lead_anchor = np.array([tractor_x, tractor_y]) + TARGET_LEAD_DIST * fwd_tractor
                vel_xy = current_tractor_speed * fwd_tractor
                backend.target_vel = np.array([vel_xy[0], vel_xy[1], 0.0])
                backend.target_pos = np.array([lead_anchor[0], lead_anchor[1], CRUISE_ALT])

            elif phase in ("FAWN_APPROACH", "FAWN_RESCUE") and not (phase == "FAWN_RESCUE" and release_drone):
                # Freinage progressif puis stationnaire à la verticale du faon
                vers = fawn_xy - drone_pos_est[:2]
                d = float(np.linalg.norm(vers))
                vitesse = min(2.0, 1.1 * d, math.sqrt(2.0 * 1.0 * d))
                vel_xy = vers / d * vitesse if d > 0.35 else np.zeros(2)
                cible = drone_pos_est[:2] + vel_xy * 0.4 if d > 0.9 else fawn_xy
                sol = get_terrain_z(float(fawn_xy[0]), float(fawn_xy[1]))
                altitude = sol + HOVER_ALT if d < 0.9 else CRUISE_ALT
                backend.target_pos = np.array([cible[0], cible[1], altitude])
                backend.target_vel = np.array([vel_xy[0], vel_xy[1], 0.0])
                backend.target_yaw = tractor_yaw

                if phase == "FAWN_APPROACH":
                    calme = d < 0.30 and float(np.linalg.norm(backend.vel)) < 0.30 and abs(drone_pos_est[2] - sol - HOVER_ALT) < 0.35
                    stable_since = (stable_since or now) if calme else None
                    verrou = stable_since is not None and now - stable_since > 1.2 and current_tractor_speed < 0.05
                    if verrou and now - seen_fawn_at > 4.0:
                        compteurs["abandons"] += 1
                        journal("[VÉRIFICATION] Plus rien de visible sous le drone : signalement abandonné.")
                        suivi.ignorer(fawn_xy)
                        alerte_cabine(False, now)
                        phase = "REJOIN"
                        rejoin_start = now
                        lock_since = None
                    elif verrou or now - approach_start > 25.0:
                        phase = "FAWN_RESCUE"
                        sequence, _ = sequence_sauvetage()
                        journal(f"[STATIONNAIRE] Drone à la verticale du faon (écart {d:.2f} m) -> l'agriculteur descend.")

            elif phase in ("FAWN_RESCUE", "REJOIN"):
                # Le drone reprend sa place devant le tracteur, asservi sur l'ArUco ID 1
                ancre = np.array([tractor_x, tractor_y]) + TARGET_LEAD_DIST * fwd_tractor
                backend.target_yaw = tractor_yaw
                vers = ancre - drone_pos_est[:2]
                d = float(np.linalg.norm(vers))
                if rear_id1 is not None and d < 1.5:
                    long_dist, lat_err, _, _ = rear_id1
                    vel_xy = 0.85 * ((TARGET_LEAD_DIST - 1.77) - long_dist) * fwd_tractor - 0.8 * lat_err * lat_tractor
                    cible = drone_pos_est[:2] + vel_xy * 0.4
                else:
                    vel_xy = vers / d * min(1.8, 1.1 * d) if d > 0.3 else np.zeros(2)
                    cible = drone_pos_est[:2] + vel_xy * 0.4 if d > 0.9 else ancre
                backend.target_pos = np.array([cible[0], cible[1], CRUISE_ALT])
                backend.target_vel = np.array([vel_xy[0], vel_xy[1], 0.0])

                if phase == "REJOIN":
                    bon = rear_id1 is not None and d < 0.9 and abs(drone_pos_est[2] - CRUISE_ALT) < 0.4
                    lock_since = (lock_since or now) if bon else None
                    if (lock_since is not None and now - lock_since > 1.0) or now - rejoin_start > 20.0:
                        phase = "PATROL_PASS"
                        last_rear_seen = now
                        journal(f"[REPRISE] Drone replacé devant le tracteur -> fauche, bande {current_pass_idx + 1}/{len(PASSES)}")

            elif phase in ("SWAP_SEARCH_PAD", "FINAL_SEARCH_PAD"):
                is_swap = phase.startswith("SWAP_")
                backend.target_yaw = tractor_yaw
                roof_xy = np.array([tractor_x + PAD_LOCAL_X * fwd_tractor[0], tractor_y + PAD_LOCAL_X * fwd_tractor[1]])
                to_roof = roof_xy - drone_pos_est[:2]
                dist_roof = float(np.linalg.norm(to_roof))
                vel_xy = (to_roof / dist_roof) * min(2.2, 1.3 * dist_roof) if dist_roof > 0.15 else np.zeros(2)

                backend.target_vel = np.array([vel_xy[0], vel_xy[1], 0.0])
                backend.target_pos = np.array([roof_xy[0], roof_xy[1], CRUISE_ALT])

                if pad_estimate is not None and (now - pad_seen_at) < 0.6:
                    phase = "SWAP_ALIGN_PAD" if is_swap else "FINAL_ALIGN_PAD"
                    journal("[APPROCHE TOIT] Marqueur ArUco ID 0 (72 cm) verrouillé sur tracteur immobile -> Alignement...")

            elif phase in ("SWAP_ALIGN_PAD", "FINAL_ALIGN_PAD"):
                is_swap = phase.startswith("SWAP_")
                if pad_estimate is None or (now - pad_seen_at) > 1.8:
                    phase = "SWAP_SEARCH_PAD" if is_swap else "FINAL_SEARCH_PAD"
                    pad_estimate = None
                else:
                    err_x, err_y = pad_estimate - drone_pos_est[:2]
                    horiz_err = math.hypot(err_x, err_y)
                    speed_xy = math.hypot(backend.vel[0], backend.vel[1])

                    backend.target_vel = np.array([1.6 * err_x, 1.6 * err_y, 0.0])
                    backend.target_pos = np.array([pad_estimate[0], pad_estimate[1], 4.8])

                    if horiz_err < 0.22 and speed_xy < 0.30 and (now - pad_seen_at) < 0.45:
                        phase = "SWAP_DESCEND_PAD" if is_swap else "FINAL_DESCEND_PAD"
                        journal(f"[DESCENTE TOIT] Alignement validé (err={horiz_err:.2f} m) -> Descente sur le toit...")

            elif phase in ("SWAP_DESCEND_PAD", "FINAL_DESCEND_PAD"):
                is_swap = phase.startswith("SWAP_")
                height_above_pad = drone_pos_est[2] - pad_world_z
                if pad_estimate is None or ((now - pad_seen_at) > 0.90 and height_above_pad > 0.65):
                    phase = "SWAP_ALIGN_PAD" if is_swap else "FINAL_ALIGN_PAD"
                    backend.target_vel = np.array([0.0, 0.0, 0.6])
                    backend.target_pos = np.array([drone_pos_est[0], drone_pos_est[1], pad_world_z + 2.4])
                else:
                    err_x, err_y = pad_estimate - drone_pos_est[:2]
                    horiz_err = math.hypot(err_x, err_y)
                    vz = -0.62 if height_above_pad > 0.85 else -0.32
                    z_target = max(resting_world_z - 0.02, drone_pos_est[2] + vz * 0.25)

                    backend.target_vel = np.array([1.8 * err_x, 1.8 * err_y, vz])
                    backend.target_pos = np.array([pad_estimate[0], pad_estimate[1], z_target])

                    if backend.pos[2] <= (resting_world_z + 0.07) and horiz_err < 0.24 and abs(backend.vel[2]) < 0.42:
                        backend.motors_enabled = False
                        vd.attach_drone_to_tractor(stage, backend.pos, tractor_x, tractor_y, tractor_yaw, PAD_Z)
                        if is_swap:
                            phase = "SWAP_EXCHANGING"
                            sequence = sequence_batterie(battery_pct)
                            journal("[BATTERIE] Drone posé, moteurs coupés -> l'agriculteur change la batterie...")
                        else:
                            phase = "LANDED"
                            journal(f"\n[MISSION 100% ACCOMPLIE] Champ entièrement fauché ({mowed_pct:.1f}%), {rescued_count}/{len(fawns_data)} faons sauvés et drone posé !")

            elif phase == "SWAP_EXCHANGING":
                backend.motors_enabled = False
                if sequence is not None and sequence.terminee:
                    sequence = None
                    ranger_agriculteur()
                    vd.detach_drone_from_tractor(stage)
                    backend.motors_enabled = True
                    backend.target_pos = np.array([backend.pos[0], backend.pos[1], CRUISE_ALT])
                    backend.target_vel = np.zeros(3)
                    phase = "SWAP_TAKEOFF"
                    journal("[PAUSE TERMINÉE] Redécollage du drone...")

            elif phase == "SWAP_TAKEOFF":
                lead_anchor = np.array([tractor_x, tractor_y]) + TARGET_LEAD_DIST * fwd_tractor
                backend.target_yaw = tractor_yaw
                if drone_pos_est[2] < CRUISE_ALT - 0.4:
                    backend.target_pos = np.array([drone_pos_est[0], drone_pos_est[1], CRUISE_ALT])
                    backend.target_vel = np.zeros(3)
                else:
                    to_lead = lead_anchor - drone_pos_est[:2]
                    d_lead = float(np.linalg.norm(to_lead))
                    vel_xy = (to_lead / d_lead) * min(2.4, 1.3 * d_lead) if d_lead > 0.25 else np.zeros(2)
                    backend.target_vel = np.array([vel_xy[0], vel_xy[1], 0.0])
                    backend.target_pos = np.array([lead_anchor[0], lead_anchor[1], CRUISE_ALT])

                    if d_lead < 0.65 and abs(drone_pos_est[2] - CRUISE_ALT) < 0.30:
                        if swap_resume == "HEADLAND_TURN":
                            demarrer_demi_tour(now)
                            journal("[REPRISE CHANTIER] -> demi-tour vers la bande 3")
                        else:
                            demarrer_pre_scan()
                            journal("[REPRISE CHANTIER] Balayage de sécurité avant reprise de la fauche...")

            elif phase == "LANDED":
                backend.motors_enabled = False

            # Sécurité collision LiDAR 360° (raycast PhysX + bruit)
            if backend.motors_enabled:
                backend.target_pos, backend.target_vel = lidar.eviter(
                    drone_pos_est, backend.target_yaw, backend.target_pos, backend.target_vel, phase
                )

    finally:
        print(
            f"[BILAN IA] Faons sauvés: {rescued_count}/{len(fawns_data)} | "
            f"Brutes YOLO: {brutes_yolo} | Validées: {valides_yolo} | Rejets filtres: {rejets_fp}"
        )
        if CAMPAGNE:
            import json
            fiche = {
                "graine": int(GRAINE_FAONS) if GRAINE_FAONS else None, "termine": termine,
                "seuil": ia.CONFIANCE, "modele": "ncnn" if os.path.isdir(ia.MODELE_NCNN) else "pt",
                "vitesse_tracteur_ms": TRACTOR_CRUISE_SPEED,
                "temps_mission_s": round(temps_mission, 1), "temps_fauche_s": round(temps_fauche_actif, 1),
                "fauche_pct": round(float(mowed_pct), 1),
                "faons": [{"nom": f["name"], "x": round(float(f["pos"][0]), 2), "y": round(float(f["pos"][1]), 2),
                           "sauve": bool(f["rescued"]), "rate": f["name"] in missed, "ecrase": f["name"] in ecrases}
                          for f in fawns_data],
                "alertes": alertes,
                "verifications_sans_faon": compteurs["verif_sans_faon"], "abandons": compteurs["abandons"],
                "brutes_yolo": brutes_yolo, "validees_yolo": valides_yolo, "rejets": rejets_fp,
                "date": datetime.now().isoformat(timespec="seconds"),
            }
            os.makedirs(os.path.dirname(os.path.abspath(CAMPAGNE)), exist_ok=True)
            with open(CAMPAGNE, "a", encoding="utf-8") as f:
                f.write(json.dumps(fiche, ensure_ascii=False) + "\n")
            print(f"[CAMPAGNE] Bilan ajouté à {CAMPAGNE}")
        if video is not None:
            video.fermer()
        if viewer is not None:
            viewer.close()
        simulation_app.close()


if __name__ == "__main__":
    main()