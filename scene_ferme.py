"""Construction de la scène 3D (terrain, textures PBR, tracteur, agriculteur, faons, prairie/forêt).

À importer APRÈS l'instanciation de SimulationApp (utilise pxr et carb).
"""
import math
import os

import carb.settings
import cv2
import numpy as np
import omni.client
from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdPhysics, UsdShade, Vt

import realisme_faons as rf

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.join(SCRIPT_DIR, "textures_pbr_v2")

# ==============================================================================
# RELIEF NATUREL DU TERRAIN (PRAIRIE + COLLINES BOCAGÈRES)
# ==============================================================================
def get_terrain_z(x: float, y: float) -> float:
    """Altitude continue du terrain : micro-ondulations douces dans la parcelle, collines au loin."""
    micro = (
        0.055 * math.sin(0.085 * x + 0.045 * y)
        + 0.045 * math.cos(0.065 * y - 0.050 * x)
        + 0.025 * math.sin(0.19 * x - 0.14 * y)
    )
    dx_out = max(0.0, -18.0 - x, x - 26.0)
    dy_out = max(0.0, -16.0 - y, y - 24.0)
    d_out = math.hypot(dx_out, dy_out)

    macro_hills = 0.0
    if d_out > 4.0:
        t = min(1.0, (d_out - 4.0) / 55.0)
        smooth_t = t * t * (3.0 - 2.0 * t)
        ridge = 2.8 + 1.6 * math.sin(0.045 * x) * math.cos(0.045 * y) + 0.9 * math.sin(0.09 * x + 0.07 * y)
        macro_hills = smooth_t * max(0.4, ridge)

    return float(micro + macro_hills)


# ==============================================================================
# DÉCOUVERTE & CHARGEMENT DES ASSETS OFFICIELS NVIDIA ISAAC SIM (VÉGÉTATION)
# ==============================================================================
def get_nvidia_assets_root() -> str:
    for mod_name in ("isaacsim.storage.native", "isaacsim.core.utils.nucleus", "omni.isaac.core.utils.nucleus"):
        try:
            mod = __import__(mod_name, fromlist=["get_assets_root_path"])
            root = mod.get_assets_root_path()
            if root:
                return root.rstrip("/")
        except Exception:
            continue
    return ""


def _list_omni_dir(url: str):
    try:
        res, entries = omni.client.list(url)
        if res == omni.client.Result.OK:
            return entries
    except Exception:
        pass
    return []


def find_nvidia_usd_assets(base_urls: list, preferred_keywords: list, max_results: int = 4) -> list:
    found_urls = []
    for base in base_urls:
        entries = _list_omni_dir(base)
        if not entries:
            continue

        def score_name(name: str) -> int:
            low = name.lower()
            for idx, kw in enumerate(preferred_keywords):
                if kw in low:
                    return idx
            return len(preferred_keywords)

        sorted_entries = sorted(entries, key=lambda e: score_name(e.relative_path))
        for entry in sorted_entries:
            rel = entry.relative_path
            if rel.startswith("."):
                continue
            full_url = f"{base}/{rel}"
            is_dir = bool(entry.flags & omni.client.ItemFlags.CAN_HAVE_CHILDREN)

            if not is_dir and rel.lower().endswith((".usd", ".usda", ".usdc")):
                if not any(skip in rel.lower() for skip in ("_skel", "material", "prop")):
                    found_urls.append(full_url)
                    if len(found_urls) >= max_results:
                        return found_urls
            elif is_dir:
                sub_entries = _list_omni_dir(full_url)
                for sub in sub_entries:
                    srel = sub.relative_path
                    if srel.lower().endswith((".usd", ".usda", ".usdc")):
                        if not any(skip in srel.lower() for skip in ("_skel", "material")):
                            found_urls.append(f"{full_url}/{srel}")
                            break
                if len(found_urls) >= max_results:
                    return found_urls
    return found_urls


def attach_nvidia_usd_normalized(
    stage,
    prim_path: str,
    usd_url: str,
    target_height_m: float,
    yaw_deg: float = 0.0,
    xyz_pos: tuple = (0.0, 0.0, 0.0),
    collide: bool = False,
) -> bool:
    try:
        xform = UsdGeom.Xform.Define(stage, prim_path)
        t_op = xform.AddTranslateOp()
        rx_op = xform.AddRotateXOp()
        rz_op = xform.AddRotateZOp()
        s_op = xform.AddScaleOp()

        xform.GetPrim().GetReferences().AddReference(usd_url)

        bbox_cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_, UsdGeom.Tokens.render])
        rng = bbox_cache.ComputeLocalBound(xform.GetPrim()).ComputeAlignedRange()
        size = rng.GetSize()

        if size[0] < 1e-4 and size[1] < 1e-4 and size[2] < 1e-4:
            stage.RemovePrim(prim_path)
            return False

        if size[1] > size[2] * 1.35:
            rx_op.Set(90.0)
            bbox_cache.Clear()
            rng = bbox_cache.ComputeLocalBound(xform.GetPrim()).ComputeAlignedRange()
            size = rng.GetSize()

        min_pt = rng.GetMin()
        height_raw = max(float(size[2]), 1e-3)
        scale = target_height_m / height_raw
        z_ground = float(xyz_pos[2]) - float(min_pt[2]) * scale

        t_op.Set(Gf.Vec3d(float(xyz_pos[0]), float(xyz_pos[1]), z_ground))
        rz_op.Set(float(yaw_deg))
        s_op.Set(Gf.Vec3f(scale, scale, scale))
        if collide:
            for prim in Usd.PrimRange(xform.GetPrim()):
                if prim.IsA(UsdGeom.Mesh):
                    UsdPhysics.CollisionAPI.Apply(prim)
                    UsdPhysics.MeshCollisionAPI.Apply(prim).CreateApproximationAttr("convexHull")
        return True
    except Exception:
        if stage.GetPrimAtPath(prim_path).IsValid():
            stage.RemovePrim(prim_path)
        return False


# ==============================================================================
# CONFIGURATION POST-TRAITEMENT & ÉCLAIRAGE RTX CINÉMATIQUE
# ==============================================================================
def configure_cinematic_rtx(pathtracing: bool = False, spp: int = 32):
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

    if pathtracing:
        settings.set("/rtx/post/aa/op", 0)
        settings.set("/rtx/rendermode", "PathTracing")
        settings.set("/rtx/pathtracing/spp", int(spp))
        settings.set("/rtx/pathtracing/totalSpp", int(spp))
        settings.set("/rtx/pathtracing/clampSpp", int(spp))
        settings.set("/rtx/pathtracing/maxBounces", 4)
        settings.set("/rtx/pathtracing/optixDenoiser/enabled", True)
        settings.set("/rtx/pathtracing/fireflyFilter/enabled", True)
    else:
        settings.set("/rtx/post/aa/op", 3)
        settings.set("/rtx/rendermode", "RayTracedLighting")
        settings.set("/rtx/ambientOcclusion/enabled", True)
        settings.set("/rtx/ambientOcclusion/rayLength", 1.8)
        settings.set("/rtx/post/dlss/execMode", 2)

# ==============================================================================
# GÉNÉRATEUR DE TEXTURES BOTANIQUES ALPHA-CUTOUT & PELAGE DE FAON HD
# ==============================================================================
def _height_to_normal_bgr(height_map: np.ndarray, strength: float = 2.0) -> np.ndarray:
    gx = cv2.Sobel(height_map, cv2.CV_32F, 1, 0, ksize=3) * strength
    gy = cv2.Sobel(height_map, cv2.CV_32F, 0, 1, ksize=3) * strength
    nx, ny, nz = -gx, -gy, np.ones_like(height_map, dtype=np.float32)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    return np.stack([
        ((nz / norm) * 0.5 + 0.5) * 255.0,
        ((ny / norm) * 0.5 + 0.5) * 255.0,
        ((nx / norm) * 0.5 + 0.5) * 255.0,
    ], axis=-1).astype(np.uint8)


def _fbm_noise(h: int, w: int, octaves: int = 5, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    total_amp = 0.0
    for o in range(octaves):
        gh = max(4, h // (2 ** (octaves - o)))
        gw = max(4, w // (2 ** (octaves - o)))
        grid = rng.uniform(0.0, 1.0, size=(gh, gw)).astype(np.float32)
        acc += cv2.resize(grid, (w, h), interpolation=cv2.INTER_CUBIC) * amp
        total_amp += amp
        amp *= 0.52
    return np.clip(acc / total_amp, 0.0, 1.0)





def _generate_realistic_fawn_coat(alb_path: str, nrm_path: str):
    sz = 1024
    v_grid = np.linspace(0.0, 1.0, sz, dtype=np.float32)[:, None]

    dist_spine = np.abs(v_grid - 0.5) * 2.0
    base_noise = _fbm_noise(sz, sz, octaves=6, seed=303)

    belly_blend = np.clip((dist_spine - 0.62) / 0.26, 0.0, 1.0)
    spine_stripe = np.exp(-((dist_spine / 0.07) ** 2)) * 0.45

    russet_b = 34.0 + 22.0 * base_noise
    russet_g = 94.0 + 38.0 * base_noise
    russet_r = 176.0 + 44.0 * base_noise

    cream_b, cream_g, cream_r = 198.0, 224.0, 242.0

    img = np.zeros((sz, sz, 3), dtype=np.float32)
    img[:, :, 0] = russet_b * (1.0 - belly_blend) + cream_b * belly_blend
    img[:, :, 1] = russet_g * (1.0 - belly_blend) + cream_g * belly_blend
    img[:, :, 2] = russet_r * (1.0 - belly_blend) + cream_r * belly_blend

    img[:, :, 0] *= (1.0 - 0.45 * spine_stripe)
    img[:, :, 1] *= (1.0 - 0.42 * spine_stripe)
    img[:, :, 2] *= (1.0 - 0.35 * spine_stripe)

    rng = np.random.default_rng(404)
    spot_layer = np.zeros((sz, sz), dtype=np.float32)
    for side in (-1.0, 1.0):
        for row_idx, v_offset in enumerate((0.065, 0.135, 0.210)):
            v_center = 0.5 + side * v_offset
            num_spots = 15 - row_idx * 2
            for s_i in range(num_spots):
                u_pos = 0.16 + (0.72 * s_i / max(1, num_spots - 1)) + float(rng.uniform(-0.018, 0.018))
                v_pos = v_center + float(rng.uniform(-0.014, 0.014))
                cx = int(np.clip(u_pos * sz, 20, sz - 20))
                cy = int(np.clip(v_pos * sz, 20, sz - 20))
                rx = int(rng.integers(12, 20))
                ry = int(rng.integers(8, 13))
                cv2.ellipse(spot_layer, (cx, cy), (rx, ry), float(rng.uniform(-12, 12)), 0, 360, 1.0, -1, lineType=cv2.LINE_AA)

    spot_layer = cv2.GaussianBlur(spot_layer, (11, 11), 0)
    img[:, :, 0] = img[:, :, 0] * (1.0 - 0.45 * spot_layer) + 226.0 * (0.45 * spot_layer)
    img[:, :, 1] = img[:, :, 1] * (1.0 - 0.45 * spot_layer) + 239.0 * (0.45 * spot_layer)
    img[:, :, 2] = img[:, :, 2] * (1.0 - 0.45 * spot_layer) + 248.0 * (0.45 * spot_layer)

    hair_noise = _fbm_noise(sz, sz, octaves=7, seed=505)
    hair_streaks = cv2.GaussianBlur(hair_noise, (31, 3), 0)
    hair_delta = (hair_streaks - 0.5) * 34.0
    for c in range(3):
        img[:, :, c] = np.clip(img[:, :, c] + hair_delta, 0, 255)
    img *= 0.78
    cv2.imwrite(alb_path, img.astype(np.uint8))
    cv2.imwrite(nrm_path, _height_to_normal_bgr(hair_streaks * 0.75 + 0.25 * base_noise, strength=2.4))


def generate_pbr_texture_pack() -> dict:
    os.makedirs(TEX_DIR, exist_ok=True)
    paths = {
        "sky_dome": os.path.join(TEX_DIR, "sky_dome_golden.png"),
        "soil_alb": os.path.join(TEX_DIR, "meadow_soil_albedo.png"),
        "soil_nrm": os.path.join(TEX_DIR, "meadow_soil_normal.png"),
        "soil_rgh": os.path.join(TEX_DIR, "meadow_soil_roughness.png"),
        "tire_alb": os.path.join(TEX_DIR, "tire_albedo.png"),
        "tire_nrm": os.path.join(TEX_DIR, "tire_normal.png"),
        "paint_alb": os.path.join(TEX_DIR, "paint_green_albedo.png"),
        "paint_nrm": os.path.join(TEX_DIR, "paint_metal_normal.png"),
        "bark_alb": os.path.join(TEX_DIR, "bark_albedo.png"),
        "bark_nrm": os.path.join(TEX_DIR, "bark_normal.png"),
        "wood_alb": os.path.join(TEX_DIR, "barn_wood_albedo.png"),
        "wood_nrm": os.path.join(TEX_DIR, "barn_wood_normal.png"),
        "fawn_alb": os.path.join(TEX_DIR, "fawn_realistic_albedo.png"),
        "fawn_nrm": os.path.join(TEX_DIR, "fawn_realistic_normal.png"),
        "steel_alb": os.path.join(TEX_DIR, "brushed_steel_albedo.png"),
        "steel_nrm": os.path.join(TEX_DIR, "brushed_steel_normal.png"),
       
    }

    if all(os.path.exists(p) for p in paths.values()):
        return paths

    sh, sw = 512, 1024
    y_norm = np.linspace(0.0, 1.0, sh, dtype=np.float32)[:, None]
    x_norm = np.linspace(0.0, 1.0, sw, dtype=np.float32)[None, :]
    sky = np.zeros((sh, sw, 3), dtype=np.float32)

    t_up = np.clip(y_norm / 0.5, 0.0, 1.0)
    horizon_glow = np.power(t_up, 2.4)
    sky[:, :, 0] = (1.0 - horizon_glow) * 218.0 + horizon_glow * 195.0
    sky[:, :, 1] = (1.0 - horizon_glow) * 135.0 + horizon_glow * 226.0
    sky[:, :, 2] = (1.0 - horizon_glow) * 58.0 + horizon_glow * 250.0

    clouds = _fbm_noise(sh, sw, octaves=5, seed=101)
    cloud_mask = np.clip((clouds - 0.50) * 3.2, 0.0, 1.0) * (1.0 - np.power(t_up, 3.0)) * (y_norm < 0.50)
    sky[:, :, 0] = sky[:, :, 0] * (1.0 - 0.55 * cloud_mask) + 252.0 * (0.55 * cloud_mask)
    sky[:, :, 1] = sky[:, :, 1] * (1.0 - 0.55 * cloud_mask) + 250.0 * (0.55 * cloud_mask)
    sky[:, :, 2] = sky[:, :, 2] * (1.0 - 0.55 * cloud_mask) + 248.0 * (0.55 * cloud_mask)

    sun_dx = (x_norm - 0.35) * 2.0
    sun_dy = (y_norm - 0.33)
    sun_dist = np.sqrt(sun_dx * sun_dx + sun_dy * sun_dy)
    sun_halo = np.exp(-sun_dist * 14.0) * 140.0 + np.exp(-sun_dist * 55.0) * 255.0
    sky[:, :, 0] += sun_halo * 0.72
    sky[:, :, 1] += sun_halo * 0.92
    sky[:, :, 2] += sun_halo * 1.00

    ground_mask = (y_norm >= 0.50).astype(np.float32)
    sky[:, :, 0] = sky[:, :, 0] * (1.0 - ground_mask) + 34.0 * ground_mask
    sky[:, :, 1] = sky[:, :, 1] * (1.0 - ground_mask) + 68.0 * ground_mask
    sky[:, :, 2] = sky[:, :, 2] * (1.0 - ground_mask) + 42.0 * ground_mask
    cv2.imwrite(paths["sky_dome"], np.clip(sky, 0, 255).astype(np.uint8))

    sz = 1024
    n_macro = _fbm_noise(sz, sz, octaves=6, seed=11)
    n_micro = _fbm_noise(sz, sz, octaves=7, seed=12)
    moss_patch = np.clip((n_macro - 0.42) * 2.6, 0.0, 1.0)

    soil_bgr = np.zeros((sz, sz, 3), dtype=np.float32)
    soil_bgr[:, :, 0] = 20.0 + 22.0 * n_micro
    soil_bgr[:, :, 1] = 36.0 + 34.0 * n_micro
    soil_bgr[:, :, 2] = 48.0 + 42.0 * n_micro
    soil_bgr[:, :, 0] = soil_bgr[:, :, 0] * (1.0 - 0.65 * moss_patch) + (16.0 + 18.0 * n_micro) * (0.65 * moss_patch)
    soil_bgr[:, :, 1] = soil_bgr[:, :, 1] * (1.0 - 0.65 * moss_patch) + (56.0 + 44.0 * n_micro) * (0.65 * moss_patch)
    soil_bgr[:, :, 2] = soil_bgr[:, :, 2] * (1.0 - 0.65 * moss_patch) + (34.0 + 30.0 * n_micro) * (0.65 * moss_patch)

    soil_u8 = np.clip(soil_bgr, 0, 255).astype(np.uint8)
    rng_s = np.random.default_rng(19)
    for _ in range(2800):
        x0 = int(rng_s.integers(0, sz))
        y0 = int(rng_s.integers(0, sz))
        ang = float(rng_s.uniform(0, 2 * math.pi))
        ln = int(rng_s.integers(8, 22))
        x1 = int(x0 + ln * math.cos(ang))
        y1 = int(y0 + ln * math.sin(ang))
        cv2.line(soil_u8, (x0, y0), (x1, y1), (42, 86, 98), 1, lineType=cv2.LINE_AA)

    cv2.imwrite(paths["soil_alb"], soil_u8)
    cv2.imwrite(paths["soil_nrm"], _height_to_normal_bgr(0.55 * n_macro + 0.45 * n_micro, strength=3.4))
    cv2.imwrite(paths["soil_rgh"], np.clip(200 + 50 * (1.0 - n_micro), 165, 252).astype(np.uint8))

    

    _generate_realistic_fawn_coat(paths["fawn_alb"], paths["fawn_nrm"])

    sz5 = 512
    ty, tx = np.mgrid[0:sz5, 0:sz5].astype(np.float32)
    chevron = np.sin((ty * 0.22) + np.abs(tx - sz5 * 0.5) * 0.16)
    lug_h = np.clip(chevron * 2.5, 0.0, 1.0) * 0.75 + 0.25 * _fbm_noise(sz5, sz5, octaves=4, seed=22)
    tire_bgr = np.zeros((sz5, sz5, 3), dtype=np.uint8)
    dust = _fbm_noise(sz5, sz5, octaves=4, seed=23)
    tire_bgr[:, :, 0] = np.clip(14 + 18 * dust * (1.0 - 0.5 * lug_h), 0, 255)
    tire_bgr[:, :, 1] = np.clip(16 + 22 * dust * (1.0 - 0.5 * lug_h), 0, 255)
    tire_bgr[:, :, 2] = np.clip(18 + 26 * dust * (1.0 - 0.5 * lug_h), 0, 255)
    cv2.imwrite(paths["tire_alb"], tire_bgr)
    cv2.imwrite(paths["tire_nrm"], _height_to_normal_bgr(lug_h, strength=4.0))

    flake = _fbm_noise(sz5, sz5, octaves=5, seed=33)
    paint_bgr = np.zeros((sz5, sz5, 3), dtype=np.uint8)
    paint_bgr[:, :, 0] = np.clip(16 + 14 * flake, 0, 255)
    paint_bgr[:, :, 1] = np.clip(95 + 32 * flake, 0, 255)
    paint_bgr[:, :, 2] = np.clip(22 + 16 * flake, 0, 255)
    cv2.imwrite(paths["paint_alb"], paint_bgr)
    cv2.imwrite(paths["paint_nrm"], _height_to_normal_bgr(flake, strength=0.45))

    bark_n = _fbm_noise(sz5, sz5, octaves=6, seed=44)
    x_bark = np.linspace(0, 34 * math.pi, sz5, dtype=np.float32)[None, :]
    bark_h = 0.55 * (0.5 + 0.5 * np.sin(x_bark + 4.5 * bark_n)) + 0.45 * bark_n
    bark_bgr = np.zeros((sz5, sz5, 3), dtype=np.uint8)
    bark_bgr[:, :, 0] = np.clip(18 + 24 * bark_h, 0, 255)
    bark_bgr[:, :, 1] = np.clip(28 + 38 * bark_h, 0, 255)
    bark_bgr[:, :, 2] = np.clip(42 + 54 * bark_h, 0, 255)
    cv2.imwrite(paths["bark_alb"], bark_bgr)
    cv2.imwrite(paths["bark_nrm"], _height_to_normal_bgr(bark_h, strength=4.2))

    wood_n = _fbm_noise(sz5, sz5, octaves=5, seed=55)
    plank_seam = ((np.arange(sz5) % 32) < 2).astype(np.float32)[None, :]
    wood_h = wood_n * (1.0 - 0.85 * plank_seam)
    wood_bgr = np.zeros((sz5, sz5, 3), dtype=np.uint8)
    wood_bgr[:, :, 0] = np.clip(22 + 18 * wood_h, 0, 255)
    wood_bgr[:, :, 1] = np.clip(28 + 24 * wood_h, 0, 255)
    wood_bgr[:, :, 2] = np.clip(110 + 55 * wood_h, 0, 255)
    cv2.imwrite(paths["wood_alb"], wood_bgr)
    cv2.imwrite(paths["wood_nrm"], _height_to_normal_bgr(wood_h, strength=2.6))

    streak = cv2.GaussianBlur(_fbm_noise(sz5, sz5, octaves=4, seed=88), (25, 1), 0)
    steel_bgr = np.zeros((sz5, sz5, 3), dtype=np.uint8)
    val_s = np.clip(145 + 65 * streak, 0, 255).astype(np.uint8)
    steel_bgr[:, :, 0] = val_s
    steel_bgr[:, :, 1] = np.clip(val_s + 4, 0, 255)
    steel_bgr[:, :, 2] = np.clip(val_s + 8, 0, 255)
    cv2.imwrite(paths["steel_alb"], steel_bgr)
    cv2.imwrite(paths["steel_nrm"], _height_to_normal_bgr(streak, strength=1.1))

    return paths



# ==============================================================================
# UTILITAIRES MATÉRIAUX PBR & MAILLAGES ORGANIQUES
# ==============================================================================
def create_pbr_material(
    stage,
    mat_path: str,
    color: tuple = (1.0, 1.0, 1.0),
    roughness: float = 0.5,
    metallic: float = 0.0,
    opacity: float = 1.0,
    opacity_threshold: float = 0.0,
    emissive: tuple = (0.0, 0.0, 0.0),
    clearcoat: float = 0.0,
    specular_level: float = 0.5,
    albedo_tex: str = None,
    normal_tex: str = None,
    roughness_tex: str = None,
    use_alpha_cutout: bool = False,
    uv_scale: tuple = (1.0, 1.0),
    wrap_mode: str = "repeat",
):
    material = UsdShade.Material.Define(stage, mat_path)
    shader = UsdShade.Shader.Define(stage, f"{mat_path}/Shader")
    shader.CreateIdAttr("UsdPreviewSurface")
    shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(float(metallic))
    shader.CreateInput("specularLevel", Sdf.ValueTypeNames.Float).Set(float(specular_level))
    shader.CreateInput("clearcoat", Sdf.ValueTypeNames.Float).Set(float(clearcoat))
    shader.CreateInput("clearcoatRoughness", Sdf.ValueTypeNames.Float).Set(0.12)
    emissive_input = shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f)
    emissive_input.Set(Gf.Vec3f(*emissive))

    if opacity_threshold > 0.0:
        shader.CreateInput("opacityThreshold", Sdf.ValueTypeNames.Float).Set(float(opacity_threshold))

    has_tex = any(t is not None for t in (albedo_tex, normal_tex, roughness_tex))
    if has_tex:
        st_reader = UsdShade.Shader.Define(stage, f"{mat_path}/PrimvarReader")
        st_reader.CreateIdAttr("UsdPrimvarReader_float2")
        st_reader.CreateInput("varname", Sdf.ValueTypeNames.Token).Set("st")
        st_reader.CreateOutput("result", Sdf.ValueTypeNames.Float2)

        st_xform = UsdShade.Shader.Define(stage, f"{mat_path}/Transform2d")
        st_xform.CreateIdAttr("UsdTransform2d")
        st_xform.CreateInput("in", Sdf.ValueTypeNames.Float2).ConnectToSource(st_reader.ConnectableAPI(), "result")
        st_xform.CreateInput("scale", Sdf.ValueTypeNames.Float2).Set(Gf.Vec2f(*uv_scale))
        st_xform.CreateOutput("result", Sdf.ValueTypeNames.Float2)
        uv_out = st_xform.ConnectableAPI()

    if albedo_tex and os.path.exists(albedo_tex):
        tex_a = UsdShade.Shader.Define(stage, f"{mat_path}/AlbedoTex")
        tex_a.CreateIdAttr("UsdUVTexture")
        tex_a.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(os.path.abspath(albedo_tex).replace("\\", "/")))
        tex_a.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set("sRGB")
        tex_a.CreateInput("wrapS", Sdf.ValueTypeNames.Token).Set(wrap_mode)
        tex_a.CreateInput("wrapT", Sdf.ValueTypeNames.Token).Set(wrap_mode)
        tex_a.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(uv_out, "result")
        tex_a.CreateOutput("rgb", Sdf.ValueTypeNames.Float3)
        tex_a.CreateOutput("a", Sdf.ValueTypeNames.Float)
        shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).ConnectToSource(tex_a.ConnectableAPI(), "rgb")
        if use_alpha_cutout:
            shader.CreateInput("opacity", Sdf.ValueTypeNames.Float).ConnectToSource(tex_a.ConnectableAPI(), "a")
        else:
            shader.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(float(opacity))
    else:
        shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
        shader.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(float(opacity))

    if roughness_tex and os.path.exists(roughness_tex):
        tex_r = UsdShade.Shader.Define(stage, f"{mat_path}/RoughnessTex")
        tex_r.CreateIdAttr("UsdUVTexture")
        tex_r.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(os.path.abspath(roughness_tex).replace("\\", "/")))
        tex_r.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set("raw")
        tex_r.CreateInput("wrapS", Sdf.ValueTypeNames.Token).Set(wrap_mode)
        tex_r.CreateInput("wrapT", Sdf.ValueTypeNames.Token).Set(wrap_mode)
        tex_r.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(uv_out, "result")
        tex_r.CreateOutput("r", Sdf.ValueTypeNames.Float)
        shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).ConnectToSource(tex_r.ConnectableAPI(), "r")
    else:
        shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(float(roughness))

    if normal_tex and os.path.exists(normal_tex):
        tex_n = UsdShade.Shader.Define(stage, f"{mat_path}/NormalTex")
        tex_n.CreateIdAttr("UsdUVTexture")
        tex_n.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(os.path.abspath(normal_tex).replace("\\", "/")))
        tex_n.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set("raw")
        tex_n.CreateInput("wrapS", Sdf.ValueTypeNames.Token).Set(wrap_mode)
        tex_n.CreateInput("wrapT", Sdf.ValueTypeNames.Token).Set(wrap_mode)
        tex_n.CreateInput("scale", Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(2.0, 2.0, 2.0, 1.0))
        tex_n.CreateInput("bias", Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(-1.0, -1.0, -1.0, 0.0))
        tex_n.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(uv_out, "result")
        tex_n.CreateOutput("rgb", Sdf.ValueTypeNames.Float3)
        shader.CreateInput("normal", Sdf.ValueTypeNames.Normal3f).ConnectToSource(tex_n.ConnectableAPI(), "rgb")

    material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "out")
    return material, shader


def _build_lofted_organic_mesh(stage, path: str, sections: list, material, radial_segs: int = 24):
    mesh = UsdGeom.Mesh.Define(stage, path)
    pts, uvs, counts, indices = [], [], [], []

    for center, rx, ry, flat_bottom, u_val in sections:
        cx, cy, cz = center
        for j in range(radial_segs + 1):
            v_val = j / radial_segs
            theta = v_val * 2.0 * math.pi
            ct = math.cos(theta)
            st = math.sin(theta)
            y_local = ry * st
            z_local = rx * ct
            if flat_bottom > 0.0 and z_local < -rx * (1.0 - flat_bottom):
                z_local = -rx * (1.0 - flat_bottom)
            pts.append((float(cx), float(cy + y_local), float(cz + z_local)))
            uvs.append((float(u_val), float(v_val)))

    stride = radial_segs + 1
    for i in range(len(sections) - 1):
        for j in range(radial_segs):
            p0 = i * stride + j
            p1 = p0 + 1
            p2 = (i + 1) * stride + j + 1
            p3 = (i + 1) * stride + j
            counts.append(4)
            indices.extend([p0, p3, p2, p1])

    c_front = len(pts)
    pts.append(tuple(float(v) for v in sections[0][0]))
    uvs.append((0.0, 0.5))
    for j in range(radial_segs):
        counts.append(3)
        indices.extend([c_front, j + 1, j])

    c_back = len(pts)
    pts.append(tuple(float(v) for v in sections[-1][0]))
    uvs.append((1.0, 0.5))
    last_base = (len(sections) - 1) * stride
    for j in range(radial_segs):
        counts.append(3)
        indices.extend([c_back, last_base + j, last_base + j + 1])

    mesh.CreatePointsAttr(pts)
    mesh.CreateFaceVertexCountsAttr(counts)
    mesh.CreateFaceVertexIndicesAttr(indices)
    mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
    st = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.varying)
    st.Set(uvs)
    UsdShade.MaterialBindingAPI(mesh).Bind(material)
    return mesh


def _add_box(stage, path: str, pos: tuple, half_extents: tuple, material, collide: bool = False, rot_xyz: tuple = None):
    hx, hy, hz = half_extents
    mesh = UsdGeom.Mesh.Define(stage, path)
    mesh.AddTranslateOp().Set(Gf.Vec3d(*pos))
    if rot_xyz is not None:
        mesh.AddRotateXYZOp().Set(Gf.Vec3f(*rot_xyz))

    faces = [
        ([(hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz), (hx, -hy, hz)], (1.0, 0.0, 0.0), [(0, 0), (1, 0), (1, 1), (0, 1)]),
        ([(-hx, hy, -hz), (-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz)], (-1.0, 0.0, 0.0), [(0, 0), (1, 0), (1, 1), (0, 1)]),
        ([(hx, hy, -hz), (-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz)], (0.0, 1.0, 0.0), [(0, 0), (1, 0), (1, 1), (0, 1)]),
        ([(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)], (0.0, -1.0, 0.0), [(0, 0), (1, 0), (1, 1), (0, 1)]),
        ([(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)], (0.0, 0.0, 1.0), [(0, 0), (1, 0), (1, 1), (0, 1)]),
        ([(-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz), (-hx, -hy, -hz)], (0.0, 0.0, -1.0), [(0, 0), (1, 0), (1, 1), (0, 1)]),
    ]

    pts, normals, uvs, counts, indices = [], [], [], [], []
    for quad, nrm, q_uvs in faces:
        base = len(pts)
        pts.extend(quad)
        normals.extend([nrm] * 4)
        uvs.extend(q_uvs)
        counts.append(4)
        indices.extend([base, base + 1, base + 2, base + 3])

    mesh.CreatePointsAttr(pts)
    mesh.CreateFaceVertexCountsAttr(counts)
    mesh.CreateFaceVertexIndicesAttr(indices)
    mesh.CreateNormalsAttr(normals)
    mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
    st = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.varying)
    st.Set(uvs)
    UsdShade.MaterialBindingAPI(mesh).Bind(material)

    if collide:
        UsdPhysics.CollisionAPI.Apply(mesh.GetPrim())
        UsdPhysics.MeshCollisionAPI.Apply(mesh.GetPrim()).CreateApproximationAttr("convexHull")
    return mesh
def _add_fender_arch(stage, path: str, center: tuple, r_in: float, r_out: float, width: float,
                     a_start_deg: float, a_end_deg: float, material, segs: int = 16):
    """Construit un garde-boue cintré monobloc sans aucun espace autour de la roue."""
    mesh = UsdGeom.Mesh.Define(stage, path)
    mesh.CreateDoubleSidedAttr(True)
    cx, cy, cz = center
    hy = width * 0.5
    pts, uvs, counts, indices = [], [], [], []

    for i in range(segs + 1):
        u = i / segs
        ang = math.radians(a_start_deg + (a_end_deg - a_start_deg) * u)
        ca, sa = math.cos(ang), math.sin(ang)
        pts.extend([
            (cx + r_out * ca, cy - hy, cz + r_out * sa),
            (cx + r_out * ca, cy + hy, cz + r_out * sa),
            (cx + r_in * ca,  cy + hy, cz + r_in * sa),
            (cx + r_in * ca,  cy - hy, cz + r_in * sa),
        ])
        uvs.extend([(u, 0.0), (u, 1.0), (u, 1.0), (u, 0.0)])

    for i in range(segs):
        b0, b1 = 4 * i, 4 * (i + 1)
        for quad in (
            [b0 + 0, b0 + 1, b1 + 1, b1 + 0],  # dessus
            [b0 + 2, b0 + 3, b1 + 3, b1 + 2],  # dessous
            [b0 + 1, b0 + 2, b1 + 2, b1 + 1],  # flanc gauche
            [b0 + 3, b0 + 0, b1 + 0, b1 + 3],  # flanc droit
        ):
            counts.append(4)
            indices.extend(quad)

    # Fermetures avant et arrière
    be = 4 * segs
    counts.extend([4, 4])
    indices.extend([0, 3, 2, 1, be + 0, be + 1, be + 2, be + 3])

    mesh.CreatePointsAttr(pts)
    mesh.CreateFaceVertexCountsAttr(counts)
    mesh.CreateFaceVertexIndicesAttr(indices)
    mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
    st = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.varying)
    st.Set(uvs)
    UsdShade.MaterialBindingAPI(mesh).Bind(material)
    return mesh

def _add_cylinder(stage, path: str, pos: tuple, radius: float, height: float, axis: str, material, rot_xyz: tuple = None, segs: int = 24, collide: bool = False):
    mesh = UsdGeom.Mesh.Define(stage, path)
    mesh.AddTranslateOp().Set(Gf.Vec3d(*pos))
    if rot_xyz is not None:
        mesh.AddRotateXYZOp().Set(Gf.Vec3f(*rot_xyz))

    hh = height * 0.5
    pts, normals, uvs, counts, indices = [], [], [], [], []

    def orient(x, y, z):
        if axis == "Z":
            return (x, y, z)
        if axis == "Y":
            return (x, z, y)
        return (z, x, y)

    for i in range(segs):
        a0 = (2.0 * math.pi * i) / segs
        a1 = (2.0 * math.pi * (i + 1)) / segs
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        u0, u1 = i / segs, (i + 1) / segs

        base = len(pts)
        pts.extend([
            orient(radius * c0, radius * s0, -hh),
            orient(radius * c1, radius * s1, -hh),
            orient(radius * c1, radius * s1, hh),
            orient(radius * c0, radius * s0, hh),
        ])
        normals.extend([orient(c0, s0, 0.0), orient(c1, s1, 0.0), orient(c1, s1, 0.0), orient(c0, s0, 0.0)])
        uvs.extend([(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)])
        counts.append(4)
        indices.extend([base, base + 1, base + 2, base + 3])

    for sign in (-1.0, 1.0):
        c_idx = len(pts)
        pts.append(orient(0.0, 0.0, sign * hh))
        normals.append(orient(0.0, 0.0, sign))
        uvs.append((0.5, 0.5))
        ring_start = len(pts)
        for i in range(segs):
            a = (2.0 * math.pi * i) / segs
            ca, sa = math.cos(a), math.sin(a)
            pts.append(orient(radius * ca, radius * sa, sign * hh))
            normals.append(orient(0.0, 0.0, sign))
            uvs.append((0.5 + 0.5 * ca, 0.5 + 0.5 * sa))
        for i in range(segs):
            i_next = (i + 1) % segs
            counts.append(3)
            if sign > 0:
                indices.extend([c_idx, ring_start + i, ring_start + i_next])
            else:
                indices.extend([c_idx, ring_start + i_next, ring_start + i])

    mesh.CreatePointsAttr(pts)
    mesh.CreateFaceVertexCountsAttr(counts)
    mesh.CreateFaceVertexIndicesAttr(indices)
    mesh.CreateNormalsAttr(normals)
    mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
    st = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.varying)
    st.Set(uvs)
    UsdShade.MaterialBindingAPI(mesh).Bind(material)
    if collide:
        UsdPhysics.CollisionAPI.Apply(mesh.GetPrim())
        UsdPhysics.MeshCollisionAPI.Apply(mesh.GetPrim()).CreateApproximationAttr("convexHull")
    return mesh


def _add_organic_sphere(stage, path: str, pos: tuple, scale_xyz: tuple, material, noise_amp: float = 0.0, seed: int = 1, rings: int = 16, sectors: int = 24, collide: bool = False):
    mesh = UsdGeom.Mesh.Define(stage, path)
    mesh.AddTranslateOp().Set(Gf.Vec3d(*pos))
    sx, sy, sz = scale_xyz

    pts, normals, uvs, counts, indices = [], [], [], [], []
    for r in range(rings + 1):
        v = r / rings
        phi = v * math.pi
        sp, cp = math.sin(phi), math.cos(phi)
        for s in range(sectors + 1):
            u = s / sectors
            theta = u * 2.0 * math.pi
            ct, st_ang = math.cos(theta), math.sin(theta)
            nx, ny, nz = sp * ct, sp * st_ang, cp

            disp = 1.0
            if noise_amp > 0.0:
                disp += noise_amp * (
                    0.55 * math.sin(3.0 * phi + seed) * math.cos(4.0 * theta - seed)
                    + 0.45 * math.cos(5.0 * phi - 2.0 * seed) * math.sin(3.0 * theta + seed)
                )
            pts.append((nx * sx * disp, ny * sy * disp, nz * sz * disp))
            normals.append((nx, ny, nz))
            uvs.append((u, v))

    stride = sectors + 1
    for r in range(rings):
        for s in range(sectors):
            p0 = r * stride + s
            p1 = p0 + 1
            p2 = (r + 1) * stride + s + 1
            p3 = (r + 1) * stride + s
            counts.append(4)
            indices.extend([p0, p3, p2, p1])

    mesh.CreatePointsAttr(pts)
    mesh.CreateFaceVertexCountsAttr(counts)
    mesh.CreateFaceVertexIndicesAttr(indices)
    mesh.CreateNormalsAttr(normals)
    mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
    st = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.varying)
    st.Set(uvs)
    UsdShade.MaterialBindingAPI(mesh).Bind(material)
    if collide:
        UsdPhysics.CollisionAPI.Apply(mesh.GetPrim())
        UsdPhysics.MeshCollisionAPI.Apply(mesh.GetPrim()).CreateApproximationAttr("convexHull")
    return mesh


def create_aruco_plane(stage, prim_path: str, width: float, height: float, texture_path: str, orientation: str = "horizontal_up"):
    abs_tex = os.path.abspath(texture_path).replace("\\", "/")
    mesh = UsdGeom.Mesh.Define(stage, prim_path)
    mesh.CreateDoubleSidedAttr(True)
    hw, hh = width / 2.0, height / 2.0

    if orientation == "horizontal_up":
        points = [(-hw, -hh, 0.0), (hw, -hh, 0.0), (hw, hh, 0.0), (-hw, hh, 0.0)]
        normals = [(0.0, 0.0, 1.0)] * 4
    else:
        points = [(0.0, -hw, -hh), (0.0, hw, -hh), (0.0, hw, hh), (0.0, -hw, hh)]
        normals = [(1.0, 0.0, 0.0)] * 4

    mesh.CreatePointsAttr(points)
    mesh.CreateFaceVertexCountsAttr([4])
    mesh.CreateFaceVertexIndicesAttr([0, 1, 2, 3])
    mesh.CreateNormalsAttr(normals)
    mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)

    texcoords = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.varying)
    texcoords.Set([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])

    mat_path = f"{prim_path}_Mat"
    material = UsdShade.Material.Define(stage, mat_path)
    shader = UsdShade.Shader.Define(stage, f"{mat_path}/Shader")
    shader.CreateIdAttr("UsdPreviewSurface")
    # Mat anti-reflet pour garantir un contraste noir/blanc maximal sous le soleil
    shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(0.96)
    shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(0.0)
    shader.CreateInput("specularLevel", Sdf.ValueTypeNames.Float).Set(0.0)

    st_reader = UsdShade.Shader.Define(stage, f"{mat_path}/PrimvarReader")
    st_reader.CreateIdAttr("UsdPrimvarReader_float2")
    st_reader.CreateInput("varname", Sdf.ValueTypeNames.Token).Set("st")
    st_reader.CreateOutput("result", Sdf.ValueTypeNames.Float2)

    tex = UsdShade.Shader.Define(stage, f"{mat_path}/Tex")
    tex.CreateIdAttr("UsdUVTexture")
    tex.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(abs_tex))
    tex.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set("sRGB")
    tex.CreateInput("wrapS", Sdf.ValueTypeNames.Token).Set("clamp")
    tex.CreateInput("wrapT", Sdf.ValueTypeNames.Token).Set("clamp")
    tex.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(st_reader.ConnectableAPI(), "result")
    tex.CreateOutput("rgb", Sdf.ValueTypeNames.Float3)

    shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).ConnectToSource(tex.ConnectableAPI(), "rgb")
    material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "out")
    UsdShade.MaterialBindingAPI(mesh).Bind(material)


# ==============================================================================
# CONSTRUCTION HAUTE PRÉCISION DU TRACTEUR + BARRE DE FAUCHE DE 8 M
# ==============================================================================
def _build_wheel(stage, base_path: str, pos: tuple, tire_r: float, tire_w: float, rim_r: float, num_lugs: int, mat_tire, mat_rim, mat_dark, mat_steel):
    wheel_xform = UsdGeom.Xform.Define(stage, base_path)
    wheel_xform.AddTranslateOp().Set(Gf.Vec3d(*pos))
    spin_op = wheel_xform.AddRotateYOp()
    spin_op.Set(0.0)

    _add_cylinder(stage, f"{base_path}/Tire", (0.0, 0.0, 0.0), tire_r, tire_w, "Y", mat_tire, segs=32)
    _add_cylinder(stage, f"{base_path}/RimOuter", (0.0, 0.0, 0.0), rim_r, tire_w + 0.02, "Y", mat_rim, segs=24)
    _add_cylinder(stage, f"{base_path}/RimDish", (0.0, 0.0, 0.0), rim_r * 0.72, tire_w + 0.04, "Y", mat_rim, segs=24)
    _add_cylinder(stage, f"{base_path}/Hub", (0.0, 0.0, 0.0), rim_r * 0.34, tire_w + 0.07, "Y", mat_dark, segs=18)

    for b_i in range(8):
        ba = (2.0 * math.pi * b_i) / 8.0
        bx = rim_r * 0.50 * math.cos(ba)
        bz = rim_r * 0.50 * math.sin(ba)
        _add_cylinder(stage, f"{base_path}/Bolt_{b_i}", (bx, 0.0, bz), 0.018, tire_w + 0.08, "Y", mat_steel, segs=8)

    lug_h = 0.036
    for i in range(num_lugs):
        angle = (2.0 * math.pi * i) / num_lugs
        lx = (tire_r + lug_h * 0.32) * math.cos(angle)
        lz = (tire_r + lug_h * 0.32) * math.sin(angle)
        deg = -math.degrees(angle)
        for side_idx, y_off in enumerate((-tire_w * 0.23, tire_w * 0.23)):
            lug = UsdGeom.Cube.Define(stage, f"{base_path}/Lug_{i}_{side_idx}")
            lug.AddTranslateOp().Set(Gf.Vec3d(lx, y_off, lz))
            lug.AddRotateYOp().Set(deg)
            lug.AddScaleOp().Set(Gf.Vec3d(lug_h * 0.5, tire_w * 0.21, 0.036))
            UsdShade.MaterialBindingAPI(lug).Bind(mat_tire)

    return spin_op


def build_front_mower_bar_8m(stage, mat_red, mat_yellow, mat_chassis, mat_tire, mat_steel, mat_white):
    base = "/World/Tractor/FrontMower"
    UsdGeom.Xform.Define(stage, base)

    _add_box(stage, f"{base}/HitchMount", (1.68, 0.0, 0.62), (0.14, 0.44, 0.16), mat_chassis)
    _add_box(stage, f"{base}/LowerLinkL", (1.96, 0.40, 0.42), (0.30, 0.03, 0.045), mat_chassis)
    _add_box(stage, f"{base}/LowerLinkR", (1.96, -0.40, 0.42), (0.30, 0.03, 0.045), mat_chassis)
    _add_cylinder(stage, f"{base}/HydraulicPiston", (1.94, 0.0, 0.66), 0.038, 0.56, "X", mat_yellow, segs=16)
    _add_cylinder(stage, f"{base}/HydraulicRod", (2.18, 0.0, 0.66), 0.022, 0.32, "X", mat_steel, segs=16)
    _add_box(stage, f"{base}/CenterGearbox", (2.18, 0.0, 0.36), (0.18, 0.38, 0.14), mat_chassis)

    _add_box(stage, f"{base}/CutterBeam8m", (2.28, 0.0, 0.21), (0.15, 4.00, 0.065), mat_red)
    _add_box(stage, f"{base}/TopHood8m", (2.22, 0.0, 0.42), (0.24, 4.00, 0.035), mat_yellow)
    _add_box(stage, f"{base}/RearFrameBeam", (2.04, 0.0, 0.34), (0.045, 3.95, 0.045), mat_chassis)
    _add_box(stage, f"{base}/FrontSkirt", (2.45, 0.0, 0.25), (0.012, 3.98, 0.14), mat_tire)
    _add_box(stage, f"{base}/SideShieldL", (2.22, 4.01, 0.27), (0.26, 0.02, 0.15), mat_red)
    _add_box(stage, f"{base}/SideShieldR", (2.22, -4.01, 0.27), (0.26, 0.02, 0.15), mat_red)

    for side, sy in [("L", 4.04), ("R", -4.04)]:
        _add_box(stage, f"{base}/WarnPlate_{side}", (2.24, sy, 0.48), (0.11, 0.012, 0.11), mat_white)
        _add_box(stage, f"{base}/WarnStripe1_{side}", (2.24, sy * 1.004, 0.52), (0.10, 0.004, 0.025), mat_red)
        _add_box(stage, f"{base}/WarnStripe2_{side}", (2.24, sy * 1.004, 0.44), (0.10, 0.004, 0.025), mat_red)

    for idx, sy in enumerate((-3.6, -1.8, 0.0, 1.8, 3.6)):
        _add_box(stage, f"{base}/Skid_{idx}", (2.26, sy, 0.09), (0.20, 0.07, 0.02), mat_steel)

    disc_ops = []
    num_discs = 16
    for i in range(num_discs):
        dy = -3.65 + i * (7.30 / (num_discs - 1))
        d_xform = UsdGeom.Xform.Define(stage, f"{base}/Disc_{i}")
        d_xform.AddTranslateOp().Set(Gf.Vec3d(2.30, dy, 0.13))
        rot_z = d_xform.AddRotateZOp()
        rot_z.Set(float(i * 22.5))
        _add_cylinder(stage, f"{base}/Disc_{i}/Plate", (0.0, 0.0, 0.0), 0.20, 0.025, "Z", mat_steel, segs=18)
        _add_box(stage, f"{base}/Disc_{i}/Blade", (0.0, 0.0, -0.005), (0.24, 0.03, 0.006), mat_white)
        disc_ops.append(rot_z)

    return disc_ops


def build_tractor(stage, tex_aruco_0: str, tex_aruco_1: str, pbr: dict, pad_marker_size: float = 0.72, front_marker_size: float = 0.48):
    PAD_Z = 2.368
    tractor_xform = UsdGeom.Xform.Define(stage, "/World/Tractor")
    translate_op = tractor_xform.AddTranslateOp()
    translate_op.Set(Gf.Vec3d(-14.8, -8.0, get_terrain_z(-14.8, -8.0)))
    rotate_z_op = tractor_xform.AddRotateZOp()
    rotate_z_op.Set(0.0)

    UsdPhysics.RigidBodyAPI.Apply(tractor_xform.GetPrim()).CreateKinematicEnabledAttr(True)

    mat_green, _ = create_pbr_material(
        stage, "/World/Materials/TractorGreen", (0.07, 0.40, 0.09),
        roughness=0.26, metallic=0.22, clearcoat=0.65,
        albedo_tex=pbr["paint_alb"], normal_tex=pbr["paint_nrm"], uv_scale=(3.0, 3.0)
    )
    mat_yellow, _ = create_pbr_material(stage, "/World/Materials/TractorYellow", (0.94, 0.76, 0.05), roughness=0.28, metallic=0.25, clearcoat=0.45)
    mat_red, _ = create_pbr_material(stage, "/World/Materials/MowerRed", (0.80, 0.09, 0.07), roughness=0.30, metallic=0.25, clearcoat=0.40)
    mat_steel, _ = create_pbr_material(
        stage, "/World/Materials/MowerSteel", (0.72, 0.75, 0.78),
        roughness=0.24, metallic=0.88,
        albedo_tex=pbr["steel_alb"], normal_tex=pbr["steel_nrm"], uv_scale=(4.0, 4.0)
    )
    mat_chassis, _ = create_pbr_material(stage, "/World/Materials/TractorChassis", (0.09, 0.10, 0.11), roughness=0.52, metallic=0.55)
    mat_tire, _ = create_pbr_material(
        stage, "/World/Materials/TractorTire", (0.06, 0.06, 0.07),
        roughness=0.84, metallic=0.0,
        albedo_tex=pbr["tire_alb"], normal_tex=pbr["tire_nrm"], uv_scale=(1.0, 4.0)
    )
    mat_glass, _ = create_pbr_material(stage, "/World/Materials/TractorGlass", (0.42, 0.62, 0.65), roughness=0.05, metallic=0.15, opacity=0.26, clearcoat=0.90)
    mat_mirror, _ = create_pbr_material(stage, "/World/Materials/TractorMirror", (0.90, 0.93, 0.95), roughness=0.04, metallic=0.98)
    mat_headlight, _ = create_pbr_material(stage, "/World/Materials/TractorHeadlight", (1.0, 0.97, 0.88), roughness=0.10, emissive=(1.6, 1.5, 1.25))
    mat_taillight, _ = create_pbr_material(stage, "/World/Materials/TractorTaillight", (0.88, 0.06, 0.04), roughness=0.20, emissive=(1.1, 0.06, 0.04))
    mat_beacon, _ = create_pbr_material(stage, "/World/Materials/TractorBeacon", (1.0, 0.50, 0.02), roughness=0.15, emissive=(1.8, 0.75, 0.0))
    mat_white, _ = create_pbr_material(stage, "/World/Materials/TargetBacking", (0.96, 0.96, 0.96), roughness=0.95, specular_level=0.0)
    mat_cab_alert, cab_alert_shader = create_pbr_material(stage, "/World/Materials/CabAlertMat", (0.12, 0.14, 0.16), roughness=0.25, emissive=(0.0, 0.0, 0.0))

    _add_box(stage, "/World/Tractor/ChassisMain", (0.05, 0.0, 0.72), (1.50, 0.36, 0.24), mat_chassis, collide=True)
    _add_box(stage, "/World/Tractor/FrontAxle", (1.25, 0.0, 0.48), (0.14, 0.68, 0.10), mat_chassis)
    _add_box(stage, "/World/Tractor/RearAxle", (-0.90, 0.0, 0.72), (0.18, 0.78, 0.16), mat_chassis)

    _add_box(stage, "/World/Tractor/HoodLower", (1.00, 0.0, 1.15), (0.62, 0.44, 0.26), mat_green, collide=True)
    _add_box(stage, "/World/Tractor/HoodUpper", (0.98, 0.0, 1.44), (0.60, 0.38, 0.07), mat_green)
    _add_box(stage, "/World/Tractor/HoodStripeL", (1.00, 0.445, 1.26), (0.58, 0.008, 0.035), mat_yellow)
    _add_box(stage, "/World/Tractor/HoodStripeR", (1.00, -0.445, 1.26), (0.58, 0.008, 0.035), mat_yellow)
    _add_box(stage, "/World/Tractor/HoodVentL", (1.06, 0.443, 1.12), (0.30, 0.008, 0.11), mat_chassis)
    _add_box(stage, "/World/Tractor/HoodVentR", (1.06, -0.443, 1.12), (0.30, 0.008, 0.11), mat_chassis)
    _add_box(stage, "/World/Tractor/FrontGrille", (1.625, 0.0, 1.16), (0.015, 0.36, 0.24), mat_chassis)
    _add_box(stage, "/World/Tractor/HeadlightL", (1.635, 0.24, 1.22), (0.015, 0.08, 0.055), mat_headlight)
    _add_box(stage, "/World/Tractor/HeadlightR", (1.635, -0.24, 1.22), (0.015, 0.08, 0.055), mat_headlight)

    _add_cylinder(stage, "/World/Tractor/ExhaustMuffler", (0.82, -0.50, 1.42), 0.065, 0.55, "Z", mat_chassis)
    _add_cylinder(stage, "/World/Tractor/HeatShield", (0.82, -0.50, 1.44), 0.082, 0.46, "Z", mat_steel)
    _add_cylinder(stage, "/World/Tractor/ExhaustPipe", (0.82, -0.50, 1.98), 0.034, 0.62, "Z", mat_chassis)
    _add_box(stage, "/World/Tractor/ExhaustCap", (0.84, -0.50, 2.30), (0.055, 0.045, 0.01), mat_chassis)

    # Cabine étendue (ouverture porte 0,58 m de large pour sortir sans toucher les montants)
    _add_box(stage, "/World/Tractor/CabFloor", (-0.23, 0.0, 1.02), (0.68, 0.62, 0.06), mat_chassis, collide=True)
    for name, px, py in [
        ("PillarFL", 0.42, 0.58), ("PillarFR", 0.42, -0.58),
        ("PillarML", -0.16, 0.58),
        ("PillarRL", -0.88, 0.58), ("PillarRR", -0.88, -0.58),
    ]:
        _add_box(stage, f"/World/Tractor/{name}", (px, py, 1.66), (0.04, 0.04, 0.60), mat_chassis)

    _add_box(stage, "/World/Tractor/GlassFront", (0.43, 0.0, 1.72), (0.01, 0.53, 0.50), mat_glass)
    _add_box(stage, "/World/Tractor/GlassRear", (-0.89, 0.0, 1.72), (0.01, 0.53, 0.50), mat_glass)
    _add_box(stage, "/World/Tractor/GlassLeftRear", (-0.52, 0.59, 1.72), (0.34, 0.01, 0.48), mat_glass)

    # Porte gauche sur charnières ARRIÈRE (x = -0.16) : s'ouvre vers l'avant entre les roues (0 -> +88°)
    door_xform = UsdGeom.Xform.Define(stage, "/World/Tractor/CabDoorL")
    door_xform.AddTranslateOp().Set(Gf.Vec3d(-0.16, 0.59, 1.05))
    door_rot_op = door_xform.AddRotateZOp()
    door_rot_op.Set(0.0)
    _add_box(stage, "/World/Tractor/CabDoorL/FrameRear", (0.02, 0.0, 0.62), (0.02, 0.018, 0.58), mat_chassis)
    _add_box(stage, "/World/Tractor/CabDoorL/FrameFront", (0.56, 0.0, 0.62), (0.02, 0.018, 0.58), mat_chassis)
    _add_box(stage, "/World/Tractor/CabDoorL/FrameTop", (0.29, 0.0, 1.18), (0.29, 0.018, 0.02), mat_chassis)
    _add_box(stage, "/World/Tractor/CabDoorL/FrameBot", (0.29, 0.0, 0.06), (0.29, 0.018, 0.04), mat_green)
    _add_box(stage, "/World/Tractor/CabDoorL/Glass", (0.29, 0.0, 0.62), (0.25, 0.008, 0.52), mat_glass)
    _add_box(stage, "/World/Tractor/CabDoorL/Handle", (0.50, 0.028, 0.44), (0.06, 0.018, 0.018), mat_chassis)

    _add_box(stage, "/World/Tractor/GlassRight", (-0.23, -0.59, 1.68), (0.64, 0.01, 0.52), mat_glass)
    _add_box(stage, "/World/Tractor/FuelTankL", (0.36, 0.44, 0.68), (0.24, 0.12, 0.18), mat_chassis)
    _add_box(stage, "/World/Tractor/AirFilter", (1.28, 0.48, 1.28), (0.14, 0.09, 0.16), mat_chassis)
    _add_box(stage, "/World/Tractor/FrontWeightBlock", (1.76, 0.0, 0.74), (0.14, 0.34, 0.16), mat_chassis)

    _add_box(stage, "/World/Tractor/CabAlertTopBar", (0.37, 0.0, 2.08), (0.03, 0.42, 0.065), mat_cab_alert)
    _add_box(stage, "/World/Tractor/CabAlertTerminal", (0.18, -0.34, 1.56), (0.03, 0.14, 0.10), mat_cab_alert)

    _add_box(stage, "/World/Tractor/SeatBase", (-0.48, 0.0, 1.24), (0.20, 0.22, 0.12), mat_chassis)
    _add_box(stage, "/World/Tractor/SeatBack", (-0.64, 0.0, 1.48), (0.06, 0.21, 0.22), mat_chassis)
    _add_box(stage, "/World/Tractor/ArmrestConsole", (-0.42, -0.34, 1.34), (0.24, 0.08, 0.06), mat_chassis)
    _add_cylinder(stage, "/World/Tractor/SteeringCol", (-0.02, 0.0, 1.32), 0.03, 0.42, "Z", mat_chassis, rot_xyz=(0.0, -22.0, 0.0))
    _add_cylinder(stage, "/World/Tractor/SteeringWheel", (-0.09, 0.0, 1.52), 0.17, 0.025, "Z", mat_chassis, rot_xyz=(0.0, -22.0, 0.0))

    # Rétroviseurs
    for side, sy in [("L", 0.68), ("R", -0.68)]:
        _add_box(stage, f"/World/Tractor/MirrorArm_{side}", (0.42, sy * 1.12, 1.88), (0.02, 0.16, 0.015), mat_chassis)
        _add_box(stage, f"/World/Tractor/MirrorHousing_{side}", (0.42, sy * 1.28, 1.82), (0.025, 0.02, 0.11), mat_chassis)
        _add_box(stage, f"/World/Tractor/MirrorGlass_{side}", (0.392, sy * 1.28, 1.82), (0.004, 0.016, 0.10), mat_mirror)

    # Marchepied UNIQUE haut (z = 0,66 m, 64 cm de garde au sol) solidement fixé au plancher + châssis
    for side, sgn in [("L", 1.0), ("R", -1.0)]:
        _add_box(stage, f"/World/Tractor/Marchepied_{side}", (0.14, 0.92 * sgn, 0.66), (0.22, 0.14, 0.018), mat_steel)
        for idx_s, sx in enumerate((-0.05, 0.33)):
            _add_box(stage, f"/World/Tractor/MarcheStrut_{side}_{idx_s}", (sx, 0.76 * sgn, 0.83),
                     (0.016, 0.018, 0.23), mat_chassis, rot_xyz=(43.0 * sgn, 0.0, 0.0))
            _add_box(stage, f"/World/Tractor/MarcheBrace_{side}_{idx_s}", (sx, 0.57 * sgn, 0.66),
                     (0.016, 0.22, 0.016), mat_chassis)
    # Escalier gauche 3 marches décalées vers l'extérieur (zéro superposition / zéro traversage)
    
    

    # Garde-boue monobloc cintré autour de la roue arrière (-0.90, ±0.82, 0.72), r = 0.81..0.85 m
    for side, fy in [("L", 0.82), ("R", -0.82)]:
        _add_fender_arch(stage, f"/World/Tractor/FenderArch_{side}", (-0.90, fy, 0.72), 0.81, 0.85, 0.48, 28.0, 166.0, mat_green, segs=18)
        _add_box(stage, f"/World/Tractor/Mudflap_{side}", (-1.71, fy, 0.76), (0.02, 0.23, 0.19), mat_chassis)
        _add_box(stage, f"/World/Tractor/Taillight_{side}", (-1.735, fy, 0.93), (0.015, 0.07, 0.04), mat_taillight)
        _add_box(stage, f"/World/Tractor/WorkLight_{side}", (0.34, fy * 0.68, 2.24), (0.03, 0.06, 0.035), mat_headlight)

    # Relevage arrière + porte-caisse dégagé du 3e point jaune + coffre batterie sans collision
    _add_box(stage, "/World/Tractor/RearHitchBlock", (-1.52, 0.0, 0.72), (0.14, 0.24, 0.18), mat_chassis)
    _add_box(stage, "/World/Tractor/HitchArmL", (-1.82, 0.24, 0.68), (0.26, 0.025, 0.035), mat_chassis)
    _add_box(stage, "/World/Tractor/HitchArmR", (-1.82, -0.24, 0.68), (0.26, 0.025, 0.035), mat_chassis)
    _add_box(stage, "/World/Tractor/HitchTopLink", (-1.66, 0.0, 0.86), (0.16, 0.022, 0.022), mat_yellow)
    _add_box(stage, "/World/Tractor/PorteCaisseArriere", (-2.06, -0.10, 0.75), (0.23, 0.30, 0.03), mat_steel)

    
    # Coffre à batteries creux (4 parois + mousse intérieure + séparateur + couvercle articulé)
    coffre_xform = UsdGeom.Xform.Define(stage, "/World/Tractor/CoffreBatteries")
    coffre_xform.AddTranslateOp().Set(Gf.Vec3d(-1.86, 0.42, 0.82))
    _add_box(stage, "/World/Tractor/CoffreBatteries/Support", (0.14, -0.08, 0.02), (0.08, 0.06, 0.015), mat_chassis)
    _add_box(stage, "/World/Tractor/CoffreBatteries/Fond", (0.0, 0.0, 0.010), (0.14, 0.15, 0.010), mat_yellow)
    _add_box(stage, "/World/Tractor/CoffreBatteries/ParoiAvant", (0.130, 0.0, 0.105), (0.010, 0.15, 0.085), mat_yellow)
    _add_box(stage, "/World/Tractor/CoffreBatteries/ParoiArriere", (-0.130, 0.0, 0.105), (0.010, 0.15, 0.085), mat_yellow)
    _add_box(stage, "/World/Tractor/CoffreBatteries/ParoiGauche", (0.0, 0.140, 0.105), (0.120, 0.010, 0.085), mat_yellow)
    _add_box(stage, "/World/Tractor/CoffreBatteries/ParoiDroite", (0.0, -0.140, 0.105), (0.120, 0.010, 0.085), mat_yellow)
    _add_box(stage, "/World/Tractor/CoffreBatteries/MousseFond", (0.0, 0.0, 0.028), (0.120, 0.130, 0.008), mat_chassis)
    _add_box(stage, "/World/Tractor/CoffreBatteries/Separateur", (0.0, 0.0, 0.070), (0.120, 0.006, 0.035), mat_chassis)

    coffre_lid = UsdGeom.Xform.Define(stage, "/World/Tractor/CoffreBatteries/Couvercle")
    coffre_lid.AddTranslateOp().Set(Gf.Vec3d(0.135, 0.0, 0.195))
    coffre_lid_op = coffre_lid.AddRotateYOp()
    coffre_lid_op.Set(0.0)
    _add_box(stage, "/World/Tractor/CoffreBatteries/Couvercle/Plateau", (-0.135, 0.0, 0.010), (0.145, 0.155, 0.010), mat_yellow)
    _add_box(stage, "/World/Tractor/CoffreBatteries/Couvercle/Loquet", (-0.282, 0.0, -0.015), (0.008, 0.030, 0.022), mat_chassis)
    _add_box(stage, "/World/Tractor/CoffreBatteries/Couvercle/Poignee", (-0.135, 0.0, 0.026), (0.012, 0.055, 0.008), mat_chassis)
    disc_ops = build_front_mower_bar_8m(stage, mat_red, mat_yellow, mat_chassis, mat_tire, mat_steel, mat_white)

    # Toit de cabine + plateforme d'atterrissage surélevée sans Z-fighting
    _add_box(stage, "/World/Tractor/CabRoof", (-0.23, 0.0, 2.28), (0.70, 0.64, 0.06), mat_green, collide=True)
    _add_cylinder(stage, "/World/Tractor/Beacon", (0.36, 0.52, 2.40), 0.045, 0.12, "Z", mat_beacon)

    pad_half = (pad_marker_size / 2.0) + 0.09
    _add_box(stage, "/World/Tractor/LandingPadBase", (-0.16, 0.0, 2.348), (pad_half, pad_half, 0.008), mat_chassis, collide=True)
    _add_box(stage, "/World/Tractor/LandingPadWhiteDeck", (-0.16, 0.0, 2.359), (pad_half - 0.03, pad_half - 0.03, 0.003), mat_white)

    for ci, (cx_off, cy_off) in enumerate([(-1, -1), (1, -1), (1, 1), (-1, 1)]):
        _add_box(
            stage,
            f"/World/Tractor/PadCorner_{ci}",
            (-0.16 + cx_off * (pad_half - 0.03), cy_off * (pad_half - 0.03), 2.364),
            (0.035, 0.035, 0.004),
            mat_yellow,
        )

    pad_xform = UsdGeom.Xform.Define(stage, "/World/Tractor/LandingPad")
    pad_xform.AddTranslateOp().Set(Gf.Vec3d(-0.16, 0.0, PAD_Z))
    create_aruco_plane(stage, "/World/Tractor/LandingPad/Aruco0", pad_marker_size, pad_marker_size, tex_aruco_0, orientation="horizontal_up")

    bracket_half = (front_marker_size / 2.0) + 0.03
    _add_box(stage, "/World/Tractor/TargetPillar", (1.72, 0.0, 1.38), (0.025, 0.04, 0.22), mat_chassis)
    _add_box(stage, "/World/Tractor/TargetBracket", (1.75, 0.0, 1.56), (0.015, bracket_half, bracket_half), mat_white)
    target_xform = UsdGeom.Xform.Define(stage, "/World/Tractor/FrontTarget")
    target_xform.AddTranslateOp().Set(Gf.Vec3d(1.77, 0.0, 1.56))
    create_aruco_plane(stage, "/World/Tractor/FrontTarget/Aruco1", front_marker_size, front_marker_size, tex_aruco_1, orientation="vertical_plus_x")

    wheel_ops = [
        (_build_wheel(stage, "/World/Tractor/WheelRL", (-0.90, 0.82, 0.72), 0.72, 0.42, 0.40, 16, mat_tire, mat_yellow, mat_chassis, mat_steel), 0.72),
        (_build_wheel(stage, "/World/Tractor/WheelRR", (-0.90, -0.82, 0.72), 0.72, 0.42, 0.40, 16, mat_tire, mat_yellow, mat_chassis, mat_steel), 0.72),
        (_build_wheel(stage, "/World/Tractor/WheelFL", (1.25, 0.72, 0.46), 0.46, 0.28, 0.25, 12, mat_tire, mat_yellow, mat_chassis, mat_steel), 0.46),
        (_build_wheel(stage, "/World/Tractor/WheelFR", (1.25, -0.72, 0.46), 0.46, 0.28, 0.25, 12, mat_tire, mat_yellow, mat_chassis, mat_steel), 0.46),
    ]

    return translate_op, rotate_z_op, wheel_ops, disc_ops, cab_alert_shader, PAD_Z, door_rot_op, coffre_lid_op


# ==============================================================================
# AGRICULTEUR ARTICULÉ HIÉRARCHIQUE (MARCHE, ACCROUPISSEMENT, PORTAGE)
# ==============================================================================
def build_farmer(stage):
    """
    Construit un agriculteur articulé hiérarchiquement :
    Pelvis -> Torso -> Head / ShoulderL -> ElbowL / ShoulderR -> ElbowR
    Pelvis -> HipL -> KneeL / HipR -> KneeR
    """
    fpath = "/World/Farmer"
    farmer_xform = UsdGeom.Xform.Define(stage, fpath)
    t_op = farmer_xform.AddTranslateOp()
    t_op.Set(Gf.Vec3d(-14.8, -8.0, get_terrain_z(-14.8, -8.0)))
    rz_op = farmer_xform.AddRotateZOp()
    rz_op.Set(0.0)

    mat_overalls, _ = create_pbr_material(stage, "/World/Materials/FarmerOveralls", (0.10, 0.23, 0.46), roughness=0.78)
    mat_hi_vis, _ = create_pbr_material(stage, "/World/Materials/FarmerHiVis", (0.94, 0.42, 0.04), roughness=0.55)
    mat_stripe, _ = create_pbr_material(stage, "/World/Materials/FarmerReflective", (0.85, 0.90, 0.25), roughness=0.32, metallic=0.35)
    mat_skin, _ = create_pbr_material(stage, "/World/Materials/FarmerSkin", (0.84, 0.63, 0.49), roughness=0.55)
    mat_hat, _ = create_pbr_material(stage, "/World/Materials/FarmerHat", (0.78, 0.67, 0.38), roughness=0.85)
    mat_boots, _ = create_pbr_material(stage, "/World/Materials/FarmerBoots", (0.07, 0.06, 0.05), roughness=0.65)
    mat_hair, _ = create_pbr_material(stage, "/World/Materials/FarmerHair", (0.16, 0.11, 0.07), roughness=0.80)

    # Bassin (Pelvis) : contrôle la hauteur lors de l'accroupissement
    pelvis = UsdGeom.Xform.Define(stage, f"{fpath}/Pelvis")
    pelvis_t_op = pelvis.AddTranslateOp()
    pelvis_t_op.Set(Gf.Vec3d(0.0, 0.0, 0.90))
    _add_organic_sphere(stage, f"{fpath}/Pelvis/HipsMesh", (0.0, 0.0, 0.0), (0.13, 0.17, 0.10), mat_overalls)

    # Tronc (Torso) : penche vers l'avant lors de l'accroupissement
    torso = UsdGeom.Xform.Define(stage, f"{fpath}/Pelvis/Torso")
    torso.AddTranslateOp().Set(Gf.Vec3d(0.0, 0.0, 0.06))
    torso_pitch_op = torso.AddRotateYOp()
    torso_pitch_op.Set(0.0)

    _add_cylinder(stage, f"{fpath}/Pelvis/Torso/Chest", (0.0, 0.0, 0.24), 0.165, 0.48, "Z", mat_hi_vis)
    _add_cylinder(stage, f"{fpath}/Pelvis/Torso/HiVisBand1", (0.0, 0.0, 0.14), 0.169, 0.04, "Z", mat_stripe)
    _add_cylinder(stage, f"{fpath}/Pelvis/Torso/HiVisBand2", (0.0, 0.0, 0.28), 0.169, 0.04, "Z", mat_stripe)
    _add_box(stage, f"{fpath}/Pelvis/Torso/StrapL", (0.15, 0.09, 0.25), (0.015, 0.025, 0.22), mat_overalls)
    _add_box(stage, f"{fpath}/Pelvis/Torso/StrapR", (0.15, -0.09, 0.25), (0.015, 0.025, 0.22), mat_overalls)

    # Tête & Cou (Head)
    head = UsdGeom.Xform.Define(stage, f"{fpath}/Pelvis/Torso/Head")
    head.AddTranslateOp().Set(Gf.Vec3d(0.0, 0.0, 0.50))
    head_pitch_op = head.AddRotateYOp()
    head_pitch_op.Set(0.0)
    _add_cylinder(stage, f"{fpath}/Pelvis/Torso/Head/Neck", (0.0, 0.0, 0.03), 0.055, 0.08, "Z", mat_skin)
    _add_organic_sphere(stage, f"{fpath}/Pelvis/Torso/Head/Skull", (0.01, 0.0, 0.14), (0.105, 0.095, 0.115), mat_skin)
    _add_organic_sphere(stage, f"{fpath}/Pelvis/Torso/Head/Hair", (-0.02, 0.0, 0.15), (0.108, 0.098, 0.112), mat_hair)
    _add_cylinder(stage, f"{fpath}/Pelvis/Torso/Head/HatBrim", (0.02, 0.0, 0.21), 0.21, 0.016, "Z", mat_hat)
    _add_cylinder(stage, f"{fpath}/Pelvis/Torso/Head/HatCrown", (0.01, 0.0, 0.26), 0.11, 0.09, "Z", mat_hat)

    # Bras articulés (Épaules + Coudes + Mains) - posture naturelle le long du corps par défaut
    arms_ops = {}
    for side, sy, roll_default in [("L", 0.21, 6.0), ("R", -0.21, -6.0)]:
        sh = UsdGeom.Xform.Define(stage, f"{fpath}/Pelvis/Torso/Shoulder_{side}")
        sh.AddTranslateOp().Set(Gf.Vec3d(0.0, sy, 0.44))
        sh_pitch = sh.AddRotateYOp()
        sh_roll = sh.AddRotateXOp()
        sh_pitch.Set(0.0)
        sh_roll.Set(roll_default)

        _add_organic_sphere(stage, f"{fpath}/Pelvis/Torso/Shoulder_{side}/Deltoid", (0.0, 0.0, 0.0), (0.062, 0.062, 0.062), mat_hi_vis)
        _add_cylinder(stage, f"{fpath}/Pelvis/Torso/Shoulder_{side}/UpperArm", (0.0, 0.0, -0.14), 0.052, 0.28, "Z", mat_hi_vis)

        el = UsdGeom.Xform.Define(stage, f"{fpath}/Pelvis/Torso/Shoulder_{side}/Elbow_{side}")
        el.AddTranslateOp().Set(Gf.Vec3d(0.0, 0.0, -0.28))
        el_pitch = el.AddRotateYOp()
        el_pitch.Set(-12.0)

        _add_organic_sphere(stage, f"{fpath}/Pelvis/Torso/Shoulder_{side}/Elbow_{side}/Joint", (0.0, 0.0, 0.0), (0.045, 0.045, 0.045), mat_skin)
        _add_cylinder(stage, f"{fpath}/Pelvis/Torso/Shoulder_{side}/Elbow_{side}/Forearm", (0.0, 0.0, -0.12), 0.044, 0.24, "Z", mat_skin)
        _add_organic_sphere(stage, f"{fpath}/Pelvis/Torso/Shoulder_{side}/Elbow_{side}/Hand", (0.01, 0.0, -0.26), (0.048, 0.034, 0.055), mat_skin)

        arms_ops[side] = (sh_pitch, sh_roll, el_pitch)

    # Jambes articulées (Hanches + Genoux + Bottes)
    legs_ops = {}
    for side, ly in [("L", 0.105), ("R", -0.105)]:
        hip = UsdGeom.Xform.Define(stage, f"{fpath}/Pelvis/Hip_{side}")
        hip.AddTranslateOp().Set(Gf.Vec3d(0.0, ly, -0.02))
        hip_pitch = hip.AddRotateYOp()
        hip_pitch.Set(0.0)

        _add_cylinder(stage, f"{fpath}/Pelvis/Hip_{side}/Thigh", (0.0, 0.0, -0.21), 0.078, 0.42, "Z", mat_overalls)

        knee = UsdGeom.Xform.Define(stage, f"{fpath}/Pelvis/Hip_{side}/Knee_{side}")
        knee.AddTranslateOp().Set(Gf.Vec3d(0.0, 0.0, -0.42))
        knee_pitch = knee.AddRotateYOp()
        knee_pitch.Set(0.0)

        _add_organic_sphere(stage, f"{fpath}/Pelvis/Hip_{side}/Knee_{side}/Joint", (0.0, 0.0, 0.0), (0.065, 0.065, 0.065), mat_overalls)
        _add_cylinder(stage, f"{fpath}/Pelvis/Hip_{side}/Knee_{side}/Shin", (0.0, 0.0, -0.20), 0.064, 0.40, "Z", mat_overalls)
        _add_box(stage, f"{fpath}/Pelvis/Hip_{side}/Knee_{side}/Boot", (0.045, 0.0, -0.43), (0.115, 0.065, 0.055), mat_boots)

        legs_ops[side] = (hip_pitch, knee_pitch)

    img = UsdGeom.Imageable(farmer_xform.GetPrim())
    img.MakeInvisible()
    
    return {
        "img": img,
        "pos_op": t_op,
        "rot_op": rz_op,
        "pelvis_t": pelvis_t_op,
        "torso_pitch": torso_pitch_op,
        "head_pitch": head_pitch_op,
        "arms": arms_ops,
        "legs": legs_ops,
    }


def animate_farmer(rig: dict, phase_time: float, walking: bool, crouch: float, carrying: bool):
    """Articule toutes les articulations de l'agriculteur (marche, accroupissement, portage du faon)."""
    c = float(np.clip(crouch, 0.0, 1.0))

    # Cycle de marche (hanches + flexion naturelle des genoux)
    if walking and c < 0.35:
        stride = math.sin(phase_time * 9.5)
        hip_l = -32.0 * stride
        hip_r = 32.0 * stride
        knee_l = max(0.0, 48.0 * math.sin(phase_time * 9.5 - 0.55))
        knee_r = max(0.0, -48.0 * math.sin(phase_time * 9.5 - 0.55))
        bob = 0.025 * abs(math.cos(phase_time * 9.5))
    else:
        stride = 0.0
        hip_l = hip_r = 0.0
        knee_l = knee_r = 0.0
        bob = 0.0

    # Fusion avec l'accroupissement (ramassage / dépose du faon)
    pelvis_z = 0.90 - bob - 0.30 * c
    rig["pelvis_t"].Set(Gf.Vec3d(0.0, 0.0, pelvis_z))

    rig["legs"]["L"][0].Set(hip_l * (1.0 - c) - 54.0 * c)
    rig["legs"]["L"][1].Set(knee_l * (1.0 - c) + 102.0 * c)
    rig["legs"]["R"][0].Set(hip_r * (1.0 - c) - 54.0 * c)
    rig["legs"]["R"][1].Set(knee_r * (1.0 - c) + 102.0 * c)

    # Inclinaison du buste et de la tête
    torso_p = (5.0 if carrying else 2.0) * (1.0 - c) + 42.0 * c
    head_p = (18.0 if carrying else 4.0) * (1.0 - c) + 22.0 * c
    rig["torso_pitch"].Set(torso_p)
    rig["head_pitch"].Set(head_p)

    # Bras : portage du faon (coudes fléchis à 88°) vs ramassage au sol vs balancement naturel
    if c > 0.05:
        # Tend les bras vers le faon au sol
        sh_l_p = -58.0 * c
        sh_r_p = -58.0 * c
        sh_l_r = 12.0
        sh_r_r = -12.0
        el_l_p = -32.0 * c
        el_r_p = -32.0 * c
    elif carrying:
        # Avant-bras horizontaux (z = 1,14 m, écartement y = ±0,27 m) pour saisir les côtés de la caisse
        sway = 2.0 * math.sin(phase_time * 9.5) if walking else 0.0
        sh_l_p = -22.0 + sway
        sh_r_p = -22.0 - sway
        sh_l_r = 18.0
        sh_r_r = -18.0
        el_l_p = -68.0
        el_r_p = -68.0
    else:
        # Balancement naturel des bras en marchant (jamais en éventail)
        arm_swing = 26.0 * stride if walking else 0.0
        sh_l_p = arm_swing
        sh_r_p = -arm_swing
        sh_l_r = 6.0
        sh_r_r = -6.0
        el_l_p = -14.0 - max(0.0, -arm_swing) * 0.6
        el_r_p = -14.0 - max(0.0, arm_swing) * 0.6

    rig["arms"]["L"][0].Set(sh_l_p)
    rig["arms"]["L"][1].Set(sh_l_r)
    rig["arms"]["L"][2].Set(el_l_p)

    rig["arms"]["R"][0].Set(sh_r_p)
    rig["arms"]["R"][1].Set(sh_r_r)
    rig["arms"]["R"][2].Set(el_r_p)


# ==============================================================================
# CONSTRUCTION ANATOMIQUE SCULPTÉE DES FAONS COUCHÉS EN BOULE
# ==============================================================================
def tirer_faons(graine: int, nb: int = 4) -> list:
    """Faons placés au hasard pour les campagnes de test : sur les 4 bandes de fauche de la mission
    (axes y = -8, 0, 8, 16 ; barre de 8 m), à au moins 4 m les uns des autres, orientation quelconque.
    Même format que la liste fixe : (nom, x, y, cap en degrés, x refuge, y refuge)."""
    rng = np.random.default_rng(graine)
    bandes = (-8.0, 0.0, 8.0, 16.0)
    specs, pris = [], []
    for _ in range(2000):
        if len(specs) >= nb:
            break
        yb = bandes[int(rng.integers(len(bandes)))]
        fx = float(rng.uniform(-11.0, 19.0))
        fy = yb + float(rng.uniform(-3.4, 3.4))
        if any(math.hypot(fx - x, fy - y) < 4.0 for x, y in pris):
            continue
        pris.append((fx, fy))
        refuge_y = -15.2 if yb < 4.0 else 23.2   # lisière la plus proche, comme les faons fixes
        specs.append((f"Fawn_{len(specs)}", fx, fy, float(rng.uniform(-180.0, 180.0)), fx, refuge_y))
    return specs


def build_realistic_fawns(stage, pbr: dict, specs: list = None) -> list:
    mat_coat, _ = create_pbr_material(
        stage, "/World/Materials/FawnRealisticCoat", (0.68, 0.38, 0.16),
        roughness=0.82, albedo_tex=pbr["fawn_alb"], normal_tex=pbr["fawn_nrm"], uv_scale=(1.0, 1.0)
    )
    mat_cream, _ = create_pbr_material(stage, "/World/Materials/FawnCreamFur", (0.92, 0.87, 0.76), roughness=0.84)
    mat_ear_in, _ = create_pbr_material(stage, "/World/Materials/FawnEarInner", (0.86, 0.72, 0.64), roughness=0.78)
    mat_nose, _ = create_pbr_material(stage, "/World/Materials/FawnWetNose", (0.03, 0.03, 0.03), roughness=0.14, clearcoat=0.85)
    mat_eye, _ = create_pbr_material(stage, "/World/Materials/FawnDarkEye", (0.02, 0.015, 0.01), roughness=0.04, clearcoat=1.0)
    mat_hoof, _ = create_pbr_material(stage, "/World/Materials/FawnHoof", (0.07, 0.06, 0.05), roughness=0.35)

    fawn_specs = specs or [
        ("Fawn_0", -11.0, -8.0, 25.0, -11.0, -15.2),
        ("Fawn_1", 5.5, 1.1, -40.0, 5.5, -15.2),
        ("Fawn_2", 3.0, 8.8, 155.0, 3.0, 23.2),
        ("Fawn_3", 7.5, 15.1, -135.0, 7.5, 23.2),
    ]

    fawns_data = []
    for fname, fx, fy, fyaw, sx, sy in fawn_specs:
        fz = get_terrain_z(fx, fy)
        sz_safe = get_terrain_z(sx, sy)
        fpath = f"/World/Fawns/{fname}"
        fxform = UsdGeom.Xform.Define(stage, fpath)
        ft_op = fxform.AddTranslateOp()
        ft_op.Set(Gf.Vec3d(fx, fy, fz - 0.03))
        frot_op = fxform.AddRotateZOp()
        frot_op.Set(fyaw)

        torso_sections = [
            (( 0.34,  0.04, 0.13), 0.065, 0.060, 0.35, 0.12),
            (( 0.28,  0.03, 0.16), 0.115, 0.105, 0.35, 0.22),
            (( 0.18,  0.01, 0.18), 0.145, 0.130, 0.32, 0.35),
            (( 0.05,  0.00, 0.18), 0.152, 0.142, 0.30, 0.48),
            ((-0.09, -0.02, 0.17), 0.148, 0.145, 0.30, 0.62),
            ((-0.22, -0.05, 0.16), 0.138, 0.135, 0.32, 0.76),
            ((-0.32, -0.09, 0.13), 0.105, 0.102, 0.35, 0.88),
            ((-0.38, -0.12, 0.09), 0.055, 0.052, 0.30, 0.96),
        ]
        _build_lofted_organic_mesh(stage, f"{fpath}/TorsoSculpt", torso_sections, mat_coat, radial_segs=28)

        _add_organic_sphere(stage, f"{fpath}/RumpWhite", (-0.36, -0.11, 0.12), (0.065, 0.075, 0.065), mat_cream)
        tail_sections = [
            ((-0.35, -0.10, 0.17), 0.024, 0.026, 0.0, 0.85),
            ((-0.41, -0.13, 0.15), 0.020, 0.022, 0.0, 0.92),
            ((-0.45, -0.15, 0.11), 0.010, 0.012, 0.0, 0.98),
        ]
        _build_lofted_organic_mesh(stage, f"{fpath}/Tail", tail_sections, mat_coat, radial_segs=14)

        neck_head_sections = [
            ((0.26, 0.03, 0.17), 0.078, 0.070, 0.0, 0.15),
            ((0.31, 0.05, 0.24), 0.062, 0.055, 0.0, 0.11),
            ((0.34, 0.08, 0.31), 0.054, 0.048, 0.0, 0.08),
            ((0.36, 0.10, 0.36), 0.068, 0.062, 0.0, 0.06),
            ((0.42, 0.13, 0.35), 0.056, 0.052, 0.0, 0.04),
            ((0.48, 0.16, 0.33), 0.036, 0.034, 0.0, 0.02),
            ((0.52, 0.18, 0.32), 0.022, 0.022, 0.0, 0.01),
        ]
        _build_lofted_organic_mesh(stage, f"{fpath}/NeckAndHead", neck_head_sections, mat_coat, radial_segs=22)

        _add_organic_sphere(stage, f"{fpath}/ThroatCream", (0.35, 0.08, 0.25), (0.045, 0.038, 0.065), mat_cream)
        _add_organic_sphere(stage, f"{fpath}/WetNose", (0.525, 0.182, 0.322), (0.016, 0.016, 0.014), mat_nose)
        _add_organic_sphere(stage, f"{fpath}/EyeL", (0.415, 0.178, 0.368), (0.015, 0.013, 0.014), mat_eye)
        _add_organic_sphere(stage, f"{fpath}/EyeR", (0.445, 0.095, 0.368), (0.015, 0.013, 0.014), mat_eye)

        for side, dy_e, yaw_e in [("L", 0.075, 48.0), ("R", -0.072, -25.0)]:
            ear_xform = UsdGeom.Xform.Define(stage, f"{fpath}/Ear_{side}")
            ear_xform.AddTranslateOp().Set(Gf.Vec3d(0.34, 0.10 + dy_e, 0.40))
            ear_xform.AddRotateXYZOp().Set(Gf.Vec3f(22.0 if side == "L" else -22.0, -32.0, yaw_e))
            _add_organic_sphere(stage, f"{fpath}/Ear_{side}/Outer", (0.0, 0.0, 0.055), (0.022, 0.036, 0.068), mat_coat)
            _add_organic_sphere(stage, f"{fpath}/Ear_{side}/Inner", (0.008, 0.0, 0.052), (0.014, 0.026, 0.054), mat_ear_in)

        fl_sections = [
            ((0.24, -0.09, 0.11), 0.036, 0.032, 0.2, 0.25),
            ((0.33, -0.12, 0.04), 0.026, 0.024, 0.4, 0.22),
            ((0.23, -0.14, 0.025), 0.020, 0.018, 0.4, 0.20),
            ((0.14, -0.13, 0.020), 0.016, 0.015, 0.4, 0.18),
        ]
        _build_lofted_organic_mesh(stage, f"{fpath}/ForeLegR", fl_sections, mat_coat, radial_segs=14)
        _add_organic_sphere(stage, f"{fpath}/HoofFR", (0.13, -0.13, 0.018), (0.020, 0.014, 0.014), mat_hoof)

        hl_sections = [
            ((-0.20, 0.11, 0.12), 0.055, 0.042, 0.2, 0.72),
            ((-0.31, 0.14, 0.05), 0.034, 0.028, 0.4, 0.76),
            ((-0.17, 0.16, 0.028), 0.024, 0.020, 0.4, 0.70),
            ((-0.03, 0.15, 0.022), 0.018, 0.016, 0.4, 0.65),
        ]
        _build_lofted_organic_mesh(stage, f"{fpath}/HindLegL", hl_sections, mat_coat, radial_segs=16)
        _add_organic_sphere(stage, f"{fpath}/HoofHL", (-0.02, 0.15, 0.020), (0.022, 0.015, 0.015), mat_hoof)

        modele = os.path.join(SCRIPT_DIR, "modeles", "faon.usd")
        if os.path.exists(modele):
            # Modèle 3D réaliste fourni par l'utilisateur : il remplace le faon généré
            for enfant in fxform.GetPrim().GetChildren():
                UsdGeom.Imageable(enfant).MakeInvisible()
            attach_nvidia_usd_normalized(stage, f"{fpath}/Modele", modele.replace("\\", "/"), target_height_m=0.42)

        fawns_data.append({
            "name": fname,
            "pos": np.array([fx, fy, fz + 0.20], dtype=np.float64),
            "safe_pos": np.array([sx, sy, sz_safe], dtype=np.float64),
            "translate_op": ft_op,
            "rot_op": frot_op,
            "rescued": False,
        })

    return fawns_data


# ==============================================================================
# PRAIRIE PHOTORÉALISTE (TERRAIN VALLONNÉ + 85 000 PLANTES ALPHA-CUTOUT + HAIE)
# ==============================================================================
def _build_terrain_mesh(stage, mat_soil):
    mesh = UsdGeom.Mesh.Define(stage, "/World/Field/TerrainMesh")
    nx, ny = 140, 140
    x_min, x_max = -240.0, 260.0
    y_min, y_max = -240.0, 250.0

    xs = np.linspace(x_min, x_max, nx + 1)
    ys = np.linspace(y_min, y_max, ny + 1)

    pts, uvs, counts, indices = [], [], [], []
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            z = get_terrain_z(float(x), float(y))
            pts.append((float(x), float(y), float(z)))
            uvs.append((float(i / nx), float(j / ny)))

    stride = nx + 1
    for j in range(ny):
        for i in range(nx):
            p0 = j * stride + i
            p1 = p0 + 1
            p2 = (j + 1) * stride + i + 1
            p3 = (j + 1) * stride + i
            counts.append(4)
            indices.extend([p0, p1, p2, p3])

    mesh.CreatePointsAttr(pts)
    mesh.CreateFaceVertexCountsAttr(counts)
    mesh.CreateFaceVertexIndicesAttr(indices)
    st = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.varying)
    st.Set(uvs)
    UsdShade.MaterialBindingAPI(mesh).Bind(mat_soil)
    return mesh





def build_full_field_and_fawns(stage, world, pbr: dict, nvidia_root: str, photo: dict, densite_herbe: float = 1.0,
                               faons: list = None):
    world.scene.add_default_ground_plane(static_friction=1.0, dynamic_friction=1.0, restitution=0.0)
    default_ground = stage.GetPrimAtPath("/World/defaultGroundPlane")
    if default_ground.IsValid():
        UsdGeom.Imageable(default_ground).MakeInvisible()

    sun = UsdLux.DistantLight.Define(stage, "/World/SunLight")
    sun.CreateIntensityAttr(3650.0)
    sun.CreateColorAttr(Gf.Vec3f(1.0, 0.93, 0.80))
    sun.CreateAngleAttr(2.4)
    sun.AddRotateXYZOp().Set(Gf.Vec3f(34.0, -56.0, 24.0))

    dome = UsdLux.DomeLight.Define(stage, "/World/SkyDome")
    dome.CreateIntensityAttr(1150.0)
    ciel = photo["hdri"] or pbr["sky_dome"]
    dome.CreateTextureFileAttr(Sdf.AssetPath(os.path.abspath(ciel).replace("\\", "/")))
    if photo["hdri"]:
        # Le ciel photo éclaire déjà la scène : soleil additionnel faible pour garder des ombres nettes
        sun.GetIntensityAttr().Set(900.0)
        dome.GetIntensityAttr().Set(1000.0)
    dome.CreateTextureFormatAttr(UsdLux.Tokens.latlong)

    mat_soil, _ = create_pbr_material(
        stage, "/World/Materials/MeadowSoil", (0.14, 0.24, 0.09),
        roughness=0.92, albedo_tex=pbr["soil_alb"], normal_tex=pbr["soil_nrm"],
        roughness_tex=pbr["soil_rgh"], uv_scale=(180.0, 180.0)
    )
    
    mat_trunk, _ = create_pbr_material(
        stage, "/World/Materials/TreeTrunk", (0.22, 0.14, 0.08),
        roughness=0.92, albedo_tex=pbr["bark_alb"], normal_tex=pbr["bark_nrm"], uv_scale=(2.0, 4.0)
    )
    mat_barn_red, _ = create_pbr_material(
        stage, "/World/Materials/BarnRed", (0.52, 0.11, 0.09),
        roughness=0.76, albedo_tex=pbr["wood_alb"], normal_tex=pbr["wood_nrm"], uv_scale=(4.0, 3.0)
    )
    mat_barn_roof, _ = create_pbr_material(
        stage, "/World/Materials/BarnRoof", (0.20, 0.21, 0.23),
        roughness=0.52, metallic=0.45, albedo_tex=pbr["steel_alb"], normal_tex=pbr["steel_nrm"], uv_scale=(6.0, 6.0)
    )
    mat_silo, _ = create_pbr_material(
        stage, "/World/Materials/SiloMetal", (0.72, 0.74, 0.76),
        roughness=0.28, metallic=0.85, albedo_tex=pbr["steel_alb"], normal_tex=pbr["steel_nrm"], uv_scale=(5.0, 8.0)
    )

    _build_terrain_mesh(stage, mat_soil)

    for idx, px in enumerate(range(-14, 24, 4)):
        fz_s = get_terrain_z(float(px), -13.6)
        fz_n = get_terrain_z(float(px), 21.6)
        _add_cylinder(stage, f"/World/Field/FencePostS_{idx}", (float(px), -13.6, fz_s + 0.55), 0.055, 1.1, "Z", mat_trunk, segs=12)
        _add_cylinder(stage, f"/World/Field/FencePostN_{idx}", (float(px), 21.6, fz_n + 0.55), 0.055, 1.1, "Z", mat_trunk, segs=12)

    instancer = UsdGeom.PointInstancer.Define(stage, "/World/Field/GrassInstancer")
    UsdGeom.Scope.Define(stage, "/World/Field/GrassInstancer/Prototypes")

    atlas = rf.creer_atlas_herbe(os.path.join(TEX_DIR, "atlas_herbe_v3.png"))
    mat_herbe, _ = create_pbr_material(
        stage, "/World/Materials/HerbeHaute", roughness=0.88, specular_level=0.06, albedo_tex=atlas, wrap_mode="clamp"
    )
    # L'ordre compte : l'indice 3 est l'andain d'herbe coupée utilisé par la barre de fauche
    proto_paths = []
    for name, genre, graine in [("P0_Prairie", "prairie", 1), ("P1_Epis", "epis", 2), ("P2_Fleurs", "fleurs", 3),
                                ("P3_Andain", "andain", 4), ("P4_PrairieB", "prairie", 5), ("P5_EpisB", "epis", 6)]:
        p_path = f"/World/Field/GrassInstancer/Prototypes/{name}"
        rf.construire_touffe(stage, p_path, mat_herbe, genre, graine)
        proto_paths.append(Sdf.Path(p_path))

    instancer.CreatePrototypesRel().SetTargets(proto_paths)

    rng = np.random.default_rng(42)
    xs_main = rng.uniform(-12.2, 20.2, size=int(60000 * densite_herbe))
    ys_main = rng.uniform(-12.2, 20.2, size=int(60000 * densite_herbe))
    xs_border = rng.uniform(-20.0, 28.0, size=int(11000 * densite_herbe))
    ys_border = rng.uniform(-17.5, 25.5, size=int(11000 * densite_herbe))

    xs = np.concatenate([xs_main, xs_border])
    ys = np.concatenate([ys_main, ys_border])

    positions, proto_indices, orientations, scales, xy_list = [], [], [], [], []
    for x, y in zip(xs, ys):
        if math.hypot(x - (-5.3), y - (-8.0)) < 0.85:
            continue

        patch = math.sin(0.18 * x + 0.11 * y) + math.cos(0.14 * y - 0.09 * x)
        if patch > 0.75:
            p_idx = int(rng.choice([1, 2], p=[0.45, 0.55]))
        elif patch < -0.65:
            p_idx = int(rng.choice([0, 1], p=[0.40, 0.60]))
        else:
            p_idx = int(rng.choice([0, 1, 2], p=[0.55, 0.28, 0.17]))

        if p_idx == 0 and rng.uniform() < 0.45:
            p_idx = 4
        elif p_idx == 1 and rng.uniform() < 0.45:
            p_idx = 5

        yaw = float(rng.uniform(0.0, 2.0 * math.pi))
        s_xy = float(rng.uniform(0.90, 1.35))
        s_z = float(rng.uniform(0.82, 1.32))
        gz = get_terrain_z(float(x), float(y))

        positions.append(Gf.Vec3f(float(x), float(y), gz))
        proto_indices.append(p_idx)
        orientations.append(Gf.Quath(math.cos(yaw * 0.5), 0.0, 0.0, math.sin(yaw * 0.5)))
        scales.append([s_xy, s_xy, s_z])
        xy_list.append([float(x), float(y)])

    grass_xy = np.array(xy_list, dtype=np.float32)
    grass_scales = np.array(scales, dtype=np.float32)
    grass_protos = np.array(proto_indices, dtype=np.int32)
    fawns_data = build_realistic_fawns(stage, pbr, faons)
    rf.amenager_nids(grass_xy, grass_scales, [(f["pos"][0], f["pos"][1]) for f in fawns_data])

    instancer.CreatePositionsAttr().Set(Vt.Vec3fArray(positions))
    protos_attr = instancer.CreateProtoIndicesAttr()
    protos_attr.Set(Vt.IntArray(grass_protos.tolist()))
    instancer.CreateOrientationsAttr().Set(Vt.QuathArray(orientations))
    scales_attr = instancer.CreateScalesAttr()
    scales_attr.Set(Vt.Vec3fArray([Gf.Vec3f(float(s[0]), float(s[1]), float(s[2])) for s in grass_scales]))

    clippings_inst = UsdGeom.PointInstancer.Define(stage, "/World/Field/MowerClippings")
    UsdGeom.Scope.Define(stage, "/World/Field/MowerClippings/Protos")
    clip_proto = "/World/Field/MowerClippings/Protos/BladeBit"
    UsdGeom.Xform.Define(stage, clip_proto)
    mat_clip, _ = create_pbr_material(stage, "/World/Materials/ClipMat", (0.24, 0.48, 0.11), roughness=0.70)
    _add_box(stage, f"{clip_proto}/Mesh", (0.0, 0.0, 0.0), (0.04, 0.015, 0.005), mat_clip)
    clippings_inst.CreatePrototypesRel().SetTargets([Sdf.Path(clip_proto)])
    num_clips = 160
    clip_pos_attr = clippings_inst.CreatePositionsAttr()
    clip_pos_attr.Set(Vt.Vec3fArray([Gf.Vec3f(0.0, 0.0, -5.0)] * num_clips))
    clippings_inst.CreateProtoIndicesAttr().Set(Vt.IntArray([0] * num_clips))
    clippings_inst.CreateOrientationsAttr().Set(Vt.QuathArray([Gf.Quath(1.0, 0.0, 0.0, 0.0)] * num_clips))
    clippings_inst.CreateScalesAttr().Set(Vt.Vec3fArray([Gf.Vec3f(1.0, 1.0, 1.0)] * num_clips))

    
    nvidia_tree_urls = []
    if nvidia_root:
        nvidia_tree_urls = find_nvidia_usd_assets(
            [
                f"{nvidia_root}/NVIDIA/Assets/Vegetation/Trees",
                f"{nvidia_root}/NVIDIA/Assets/Vegetation",
                f"{nvidia_root}/Isaac/Environments/Outdoor",
            ],
            preferred_keywords=["oak", "birch", "maple", "pine", "spruce", "beech", "tree", "ash"],
            max_results=8,
        )

    # Génération d'une vraie forêt autour de la clairière (lisière dense + collines)
    # Génération d'une forêt dense et continue autour de la clairière (550 arbres)
    rng_foret = np.random.default_rng(123)
    tree_coords = []

    def _zone_libre(x: float, y: float) -> bool:
        # Parcelle + demi-tours (rayon 4 m + barre 8 m) + refuges faons (-15.2 / 23.2)
        if -22.5 <= x <= 28.5 and -17.5 <= y <= 25.5:
            return False
        # Emprise stricte de la grange (42, -19) et du silo (37.5, -22.5)
        if 37.5 <= x <= 46.5 and -25.0 <= y <= -14.5:
            return False
        return True

    # 1. Lisière forestière très serrée autour du champ (260 arbres, cimes jointives)
    for _ in range(5000):
        if len(tree_coords) >= 260:
            break
        tx = float(rng_foret.uniform(-48.0, 58.0))
        ty = float(rng_foret.uniform(-44.0, 52.0))
        if not _zone_libre(tx, ty):
            continue
        if all(math.hypot(tx - ox, ty - oy) >= 2.4 for ox, oy, _, _ in tree_coords):
            tree_coords.append((tx, ty, float(rng_foret.uniform(6.0, 10.5)), float(rng_foret.uniform(0.0, 360.0))))

    # 2. Massif forestier profond sur les collines (290 grands arbres supplémentaires)
    for _ in range(6000):
        if len(tree_coords) >= 550:
            break
        tx = float(rng_foret.uniform(-115.0, 125.0))
        ty = float(rng_foret.uniform(-110.0, 115.0))
        if not _zone_libre(tx, ty):
            continue
        if all(math.hypot(tx - ox, ty - oy) >= 3.4 for ox, oy, _, _ in tree_coords):
            tree_coords.append((tx, ty, float(rng_foret.uniform(7.5, 13.0)), float(rng_foret.uniform(0.0, 360.0))))

    if nvidia_tree_urls:
        tree_instancer = UsdGeom.PointInstancer.Define(stage, "/World/Field/TreeInstancer")
        UsdGeom.Scope.Define(stage, "/World/Field/TreeInstancer/Prototypes")
        tree_protos = []
        for k, t_url in enumerate(nvidia_tree_urls):
            p_path = f"/World/Field/TreeInstancer/Prototypes/TreeProto_{k}"
            if attach_nvidia_usd_normalized(stage, p_path, t_url, target_height_m=1.0, yaw_deg=0.0, xyz_pos=(0.0, 0.0, 0.0)):
                tree_protos.append(Sdf.Path(p_path))

        if tree_protos:
            tree_instancer.CreatePrototypesRel().SetTargets(tree_protos)
            t_positions, t_indices, t_orientations, t_scales = [], [], [], []
            for tx, ty, hauteur, yaw in tree_coords:
                tz = get_terrain_z(tx, ty)
                rad = math.radians(yaw)
                t_positions.append(Gf.Vec3f(float(tx), float(ty), float(tz)))
                t_indices.append(int(rng_foret.integers(0, len(tree_protos))))
                t_orientations.append(Gf.Quath(math.cos(rad * 0.5), 0.0, 0.0, math.sin(rad * 0.5)))
                t_scales.append(Gf.Vec3f(float(hauteur), float(hauteur), float(hauteur)))

            tree_instancer.CreatePositionsAttr().Set(Vt.Vec3fArray(t_positions))
            tree_instancer.CreateProtoIndicesAttr().Set(Vt.IntArray(t_indices))
            tree_instancer.CreateOrientationsAttr().Set(Vt.QuathArray(t_orientations))
            tree_instancer.CreateScalesAttr().Set(Vt.Vec3fArray(t_scales))
            
    # Colliders statiques PhysX invisibles pour les arbres (les PointInstancer statiques ne répondent pas aux raycasts PhysX)
    UsdGeom.Scope.Define(stage, "/World/Field/TreeColliders")
    for idx_t, (tx, ty, hauteur, _) in enumerate(tree_coords):
        tz = get_terrain_z(tx, ty)
        rad_col = max(1.4, 0.30 * hauteur)
        cyl = UsdGeom.Cylinder.Define(stage, f"/World/Field/TreeColliders/TreeCol_{idx_t}")
        cyl.CreateRadiusAttr(float(rad_col))
        cyl.CreateHeightAttr(float(hauteur + 0.6))
        cyl.CreateAxisAttr("Z")
        cyl.AddTranslateOp().Set(Gf.Vec3d(float(tx), float(ty), float(tz + 0.5 * (hauteur + 0.6))))
        UsdGeom.Imageable(cyl.GetPrim()).MakeInvisible()
        UsdPhysics.CollisionAPI.Apply(cyl.GetPrim())

    barn_z = get_terrain_z(42.0, -19.0)
    _add_box(stage, "/World/Field/BarnBody", (42.0, -19.0, barn_z + 2.4), (4.2, 3.0, 2.4), mat_barn_red, collide=True)
    _add_box(stage, "/World/Field/BarnRoof", (42.0, -19.0, barn_z + 5.2), (4.5, 3.3, 0.5), mat_barn_roof, collide=True)
    silo_z = get_terrain_z(37.5, -22.5)
    _add_cylinder(stage, "/World/Field/GrainSilo", (37.5, -22.5, silo_z + 4.5), 1.45, 9.0, "Z", mat_silo, segs=28, collide=True)
    _add_organic_sphere(stage, "/World/Field/SiloDome", (37.5, -22.5, silo_z + 9.0), (1.45, 1.45, 0.75), mat_silo, collide=True)

    # Liste des obstacles 3D (arbres + grange + silo) pour le LiDAR 360° du drone
    obs_list = []
    for tx, ty, hauteur, _ in tree_coords:
        tz = get_terrain_z(tx, ty)
        obs_list.append([tx, ty, max(1.6, 0.34 * hauteur), tz, tz + hauteur + 0.6])
    obs_list.append([42.0, -19.0, 5.2, barn_z, barn_z + 6.0])
    obs_list.append([37.5, -22.5, 2.0, silo_z, silo_z + 10.2])
    obstacles = np.array(obs_list, dtype=np.float32)

    return grass_xy, grass_scales, grass_protos, scales_attr, protos_attr, clip_pos_attr, fawns_data, obstacles

def mow_grass_under_8m_bar(tractor_x: float, tractor_y: float, tractor_yaw: float, grass_xy, grass_scales, grass_protos, scales_attr, protos_attr, grass_mowed):
    fwd_x, fwd_y = math.cos(tractor_yaw), math.sin(tractor_yaw)
    lat_x, lat_y = -fwd_y, fwd_x

    bar_x = tractor_x + 2.28 * fwd_x
    bar_y = tractor_y + 2.28 * fwd_y

    dx = grass_xy[:, 0] - bar_x
    dy = grass_xy[:, 1] - bar_y
    along = dx * fwd_x + dy * fwd_y
    across = dx * lat_x + dy * lat_y

    mask = (np.abs(along) < 0.65) & (np.abs(across) < 4.08) & (~grass_mowed)
    if np.any(mask):
        idx_cut = np.where(mask)[0]
        grass_mowed[idx_cut] = True
        grass_scales[idx_cut, 2] = 0.16
        swath_sel = idx_cut[(idx_cut % 3) == 0]
        grass_protos[swath_sel] = 3
        grass_scales[swath_sel, 2] = 0.24

        scales_attr.Set(Vt.Vec3fArray.FromNumpy(grass_scales))
        protos_attr.Set(Vt.IntArray.FromNumpy(grass_protos))


def update_mower_clippings(clip_pos_attr, tractor_x: float, tractor_y: float, tractor_yaw: float, active: bool, now: float):
    num_clips = 160
    if not active:
        clip_pos_attr.Set(Vt.Vec3fArray([Gf.Vec3f(0.0, 0.0, -5.0)] * num_clips))
        return

    fwd_x, fwd_y = math.cos(tractor_yaw), math.sin(tractor_yaw)
    lat_x, lat_y = -fwd_y, fwd_x
    bar_x = tractor_x + 2.15 * fwd_x
    bar_y = tractor_y + 2.15 * fwd_y

    pts = []
    for i in range(num_clips):
        phase_i = ((now * 4.2 + i * 0.037) % 1.0)
        lat_off = -3.85 + (7.70 * ((i * 29) % num_clips) / num_clips)
        back_off = -0.55 * phase_i
        px = bar_x + back_off * fwd_x + lat_off * lat_x
        py = bar_y + back_off * fwd_y + lat_off * lat_y
        gz = get_terrain_z(px, py)
        z_arc = gz + 0.12 + 0.42 * math.sin(math.pi * phase_i)
        pts.append(Gf.Vec3f(float(px), float(py), float(z_arc)))
    clip_pos_attr.Set(Vt.Vec3fArray(pts))
