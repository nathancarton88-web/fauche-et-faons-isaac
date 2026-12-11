"""Comparatif visuel et chronométrage d'une image 4K (2880x1620) pour chaque mode de rendu.

Place ce script dans le même dossier que fauche_mission_isaac.py et scene_ferme.py, puis lance :
    .\venv_isaac\Scripts\python.exe comparer_rendus.py

Génère dans comparatif_rendus\ :
  - une image 2880x1620 par préréglage (DLSS Quality, DLSS Balanced, TAA, PathTracing 16/32/64 SPP) ;
  - une planche comparative zoom 100 % (comparatif_zoom_100pct.png) pour juger la netteté
    sur l'herbe, le tracteur et les ombres ;
  - un tableau console avec le temps exact par image et la durée estimée du film complet
    en 30 FPS (~11 000 images) et en 60 FPS (~22 000 images).
"""
import os
import sys
import time

# 1. Configuration RTX / DirectX 12 avant SimulationApp (identique à la mission)
sys.argv.extend([
    "--/renderer/activeGpu=0",
    "--/renderer/multiGpu/enabled=false",
    "--/renderer/multiGpu/autoEnable=false",
    "--/rtx/verifyDriverVersion/enabled=false",
    "--/rtx/raytracing/cached/enabled=false",
])

from isaacsim import SimulationApp

simulation_app = SimulationApp({
    "headless": True,
    "renderer": "PathTracing",
    "extra_args": ["--/app/vulkan=false"],
})

import carb.settings
import cv2
import numpy as np
import omni.timeline
import omni.usd
from isaacsim.core.api import World
from isaacsim.sensors.camera import Camera
from pxr import Gf
from scipy.spatial.transform import Rotation

from pegasus.simulator.logic.interface.pegasus_interface import PegasusInterface
from pegasus.simulator.logic.vehicles.multirotor import Multirotor, MultirotorConfig
from pegasus.simulator.params import ROBOTS

from generate_markers import save_marker_with_border
import realisme_faons as rf
import scene_ferme as sf
import video_realisateur as vr
import vol_drone as vd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(SCRIPT_DIR, "assets_photo")
OUT_DIR = os.path.join(SCRIPT_DIR, "comparatif_rendus")

# Préréglages testés : (nom_fichier, libelle, mode, spp, bounces, aa_op, dlss_mode, warmup)
PRESETS = [
    ("04_pt_16spp_b2",     "PT 16 SPP (bounces=2)", "PathTracing",      16, 2, 0, 2, 3),
    ("05_pt_32spp_b2",     "PT 32 SPP (bounces=2)", "PathTracing",      32, 2, 0, 2, 3),
    ("06_pt_64spp_b2",     "PT 64 SPP (bounces=2)", "PathTracing",      64, 2, 0, 2, 2),
    ("07_pt_64spp_b4",     "PT 64 SPP (bounces=4)", "PathTracing",      64, 4, 0, 2, 2),
]

NB_FRAMES_30FPS = 11000   # ~6 min de mission à 30 i/s
NB_FRAMES_60FPS = 22000   # ~6 min de mission à 60 i/s


def _fmt_duree(sec: float) -> str:
    s = max(0, int(sec))
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h{m:02d}m" if h > 0 else f"{m}m{s:02d}s"


def _rgba_vers_bgr(rgba):
    if rgba is None or getattr(rgba, "size", 0) == 0:
        return None
    img = np.asarray(rgba)[:, :, :3]
    if img.dtype != np.uint8:
        img = np.clip(img * (255.0 if img.max() <= 1.0 else 1.0), 0, 255).astype(np.uint8)
    return cv2.cvtColor(np.ascontiguousarray(img), cv2.COLOR_RGB2BGR)


def _appliquer_preset(mode: str, spp: int, bounces: int, aa_op: int, dlss_mode: int):
    settings = carb.settings.get_settings()
    settings.set("/rtx/post/tonemap/op", 6)
    settings.set("/rtx/post/tonemap/whitepoint", 1.05)
    settings.set("/rtx/post/autoExposure/enabled", True)
    settings.set("/rtx/post/bloom/enabled", True)
    settings.set("/rtx/post/bloom/intensity", 0.08)
    settings.set("/rtx/shadows/enabled", True)
    settings.set("/rtx/reflections/enabled", True)
    settings.set("/rtx/translucency/enabled", True)
    settings.set("/rtx/indirectDiffuse/enabled", True)
    settings.set("/rtx/post/aa/op", int(aa_op))
    settings.set("/rtx/rendermode", mode)

    if mode == "PathTracing":
        settings.set("/rtx/pathtracing/spp", int(spp))
        settings.set("/rtx/pathtracing/totalSpp", int(spp))
        settings.set("/rtx/pathtracing/clampSpp", int(spp))
        settings.set("/rtx/pathtracing/maxBounces", int(bounces))
        settings.set("/rtx/pathtracing/optixDenoiser/enabled", True)
        settings.set("/rtx/pathtracing/fireflyFilter/enabled", True)
    else:
        settings.set("/rtx/post/dlss/execMode", int(dlss_mode))
        settings.set("/rtx/ambientOcclusion/enabled", True)
        settings.set("/rtx/ambientOcclusion/rayLength", 1.8)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    pbr_textures = sf.generate_pbr_texture_pack()
    tex_aruco_0 = save_marker_with_border(0, os.path.join(SCRIPT_DIR, "aruco_base_0.png"))
    tex_aruco_1 = save_marker_with_border(1, os.path.join(SCRIPT_DIR, "aruco_tractor_1.png"))
    nvidia_root = sf.get_nvidia_assets_root()
    photo = rf.telecharger_assets_photo(ASSETS_DIR)

    pg = PegasusInterface()
    pg._world = World(**pg._world_settings)
    world = pg.world
    stage = omni.usd.get_context().get_stage()

    # Scène complète à 100 % d'herbe pour des mesures réalistes
    grass_xy, grass_scales, grass_protos, scales_attr, protos_attr, _, _, _ = sf.build_full_field_and_fawns(
        stage, world, pbr_textures, nvidia_root, photo, densite_herbe=1.0
    )
    tractor_pos_op, tractor_rot_op, _, _, _, _, _, _ = sf.build_tractor(
        stage, tex_aruco_0, tex_aruco_1, pbr_textures, 0.72, 0.48
    )
    farmer_rig = sf.build_farmer(stage)

    # Mise en scène représentative : tracteur au milieu d'une bande, herbe fauchée derrière lui, drone devant
    tx, ty = 0.0, -8.0
    tz = sf.get_terrain_z(tx, ty)
    tractor_pos_op.Set(Gf.Vec3d(tx, ty, tz))
    tractor_rot_op.Set(0.0)

    # Fauchage d'une courte bande derrière le tracteur pour voir la limite herbe haute / andain
    grass_mowed = np.zeros(len(grass_scales), dtype=bool)
    for x_cut in np.linspace(-10.0, tx, 18):
        sf.mow_grass_under_8m_bar(
            float(x_cut), ty, 0.0, grass_xy, grass_scales, grass_protos, scales_attr, protos_attr, grass_mowed
        )

    # Agriculteur assis en cabine
    farmer_rig["img"].MakeVisible()
    farmer_rig["pos_op"].Set(Gf.Vec3d(tx - 0.46, ty, tz + 0.68))
    farmer_rig["rot_op"].Set(0.0)
    farmer_rig["pelvis_t"].Set(Gf.Vec3d(0.0, 0.0, 0.58))
    farmer_rig["torso_pitch"].Set(6.0)
    for side in ("L", "R"):
        farmer_rig["legs"][side][0].Set(-82.0)
        farmer_rig["legs"][side][1].Set(70.0)
        farmer_rig["arms"][side][0].Set(-34.0)
        farmer_rig["arms"][side][2].Set(-28.0)

    # Drone en vol devant le tracteur (sans world.step() pour qu'il reste figé en l'air)
    drone_pos = np.array([tx + 8.5, ty, 6.2])
    backend = vd.FaucheFlightBackend()
    backend.motors_enabled = False
    config = MultirotorConfig()
    config.backends = [backend]
    Multirotor(
        "/World/quadrotor",
        ROBOTS["Iris"],
        0,
        drone_pos.tolist(),
        Rotation.from_euler("XYZ", [0.0, 0.0, 0.0]).as_quat(),
        config=config,
    )

    # Les 3 caméras restent actives comme pendant la mission pour un chronométrage fidèle
    rear_cam = Camera(prim_path="/World/quadrotor/body/rear_picam3", resolution=(1280, 720))
    nadir_cam = Camera(prim_path="/World/quadrotor/body/nadir_picam3", resolution=(640, 480))
    cine_cam = Camera(prim_path="/World/CinemaCam", resolution=(2880, 1620))

    world.reset()
    omni.timeline.get_timeline_interface().play()
    rear_cam.initialize()
    nadir_cam.initialize()
    cine_cam.initialize()
    cine_cam.set_horizontal_aperture(vr.Realisateur.OUVERTURE)
    cine_cam.set_focal_length(16.0)
    cine_cam.set_clipping_range(0.1, 3000.0)

    # Point de vue 3/4 avant montrant tracteur, barre 8 m, herbe haute/coupée, drone et forêt
    cam_base = np.array([tx + 12.5, ty + 7.2, sf.get_terrain_z(tx + 12.5, ty + 7.2) + 3.1])
    cible = np.array([tx + 2.8, ty, tz + 2.2])
    cine_cam.set_world_pose(position=cam_base, orientation=vr.orientation_regard(cam_base, cible), camera_axes="world")

    # Pré-chauffage shaders & BVH
    _appliquer_preset("PathTracing", 4, 2, 0, 2)
    for _ in range(5):
        world.render()
    resultats = []
    vignettes = []

    try:
        for nom, libelle, mode, spp, bounces, aa_op, dlss_mode, warmup in PRESETS:
            print(f"\n[TEST] {libelle} ...", flush=True)
            _appliquer_preset(mode, spp, bounces, aa_op, dlss_mode)

            # Stabilisation du mode (exposition, buffers temporels DLSS/TAA, débruiteur)
            for _ in range(warmup):
                world.render()

            # Mesure sur 3 rendus consécutifs avec léger mouvement caméra (conditions réelles de vidéo)
            durees = []
            bgr = None
            for k in range(3):
                p_k = cam_base + np.array([0.04 * k, 0.0, 0.0])
                cine_cam.set_world_pose(position=p_k, orientation=vr.orientation_regard(p_k, cible), camera_axes="world")
                t0 = time.perf_counter()
                world.render()
                _ = rear_cam.get_rgba()
                _ = nadir_cam.get_rgba()
                rgba = cine_cam.get_rgba()
                durees.append(time.perf_counter() - t0)
                bgr = _rgba_vers_bgr(rgba)

            t_img = float(np.median(durees))
            chemin_img = os.path.join(OUT_DIR, f"{nom}.png")
            if bgr is not None:
                cv2.imwrite(chemin_img, bgr)
                # Découpe zoom 100 % (640x480) centrée sur tracteur + barre de fauche + herbe haute
                h, w = bgr.shape[:2]
                x0, y0 = max(0, w // 2 - 320), max(0, h // 2 - 200)
                crop = bgr[y0:y0 + 480, x0:x0 + 640].copy()
                cv2.rectangle(crop, (0, 0), (640, 56), (20, 20, 20), -1)
                cv2.putText(crop, f"{libelle}", (12, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2, cv2.LINE_AA)
                cv2.putText(
                    crop,
                    f"{t_img:.2f} s/img | 30fps: ~{_fmt_duree(t_img * NB_FRAMES_30FPS)} | 60fps: ~{_fmt_duree(t_img * NB_FRAMES_60FPS)}",
                    (12, 48), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (120, 235, 160), 1, cv2.LINE_AA,
                )
                vignettes.append(crop)

            resultats.append((nom, libelle, t_img))
            print(
                f"  -> {t_img:.2f} s/img | 30 FPS: ~{_fmt_duree(t_img * NB_FRAMES_30FPS)} | "
                f"60 FPS: ~{_fmt_duree(t_img * NB_FRAMES_60FPS)} | sauvegardé : {chemin_img}",
                flush=True,
            )

        # Planche comparative zoom 100 % (2 colonnes)
        if vignettes:
            if len(vignettes) % 2 == 1:
                vignettes.append(np.full_like(vignettes[0], 24))
            lignes = [np.hstack([vignettes[i], vignettes[i + 1]]) for i in range(0, len(vignettes), 2)]
            planche = np.vstack(lignes)
            chemin_planche = os.path.join(OUT_DIR, "comparatif_zoom_100pct.png")
            cv2.imwrite(chemin_planche, planche)
            print(f"\n[PLANCHE ZOOM 100%] {chemin_planche}")

        print("\n" + "=" * 78)
        print(f"{'Préréglage':<24} | {'s / img':>8} | {'Film 30 FPS':>13} | {'Film 60 FPS':>13}")
        print("-" * 78)
        for _, libelle, t_img in resultats:
            print(
                f"{libelle:<24} | {t_img:>7.2f}s | "
                f"{_fmt_duree(t_img * NB_FRAMES_30FPS):>13} | "
                f"{_fmt_duree(t_img * NB_FRAMES_60FPS):>13}"
            )
        print("=" * 78)
    finally:
        simulation_app.close()


if __name__ == "__main__":
    main()
