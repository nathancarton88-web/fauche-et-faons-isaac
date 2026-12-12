"""Convertit et normalise vos fichiers CAO (.step, .stp, .stl, .obj, .3mf, .glb) en .glb prêts pour le site web.

Applique automatiquement le redressement Z-up -> Y-up adapté à chaque composant
(modifiable via --rx / --ry / --rz si besoin).
"""
import argparse
import os
import tempfile
import numpy as np
import trimesh

# (dimension_max_threejs, couleur_rgba, [rx_defaut, ry_defaut, rz_defaut])
PART_SPECS = {
    "frame_7":        (2.15, [38, 40, 44, 255],    (-90.0, 0.0, 0.0)),   # Châssis Mark4 7" (STEP Z-up -> plat XZ)
    "frame_10":       (2.75, [38, 40, 44, 255],    (-90.0, 0.0, 0.0)),   # Châssis Mark4 10" (STEP Z-up -> plat XZ)
    "motor_7":        (0.22, [150, 158, 168, 255], (-90.0, 0.0, 0.0)),   # Moteur 2806.5 (axe Z -> axe vertical Y)
    "motor_10":       (0.26, [150, 158, 168, 255], (-90.0, 0.0, 0.0)),   # Moteur 3115 (axe Z -> axe vertical Y)
    "propeller_7":    (0.86, [52, 55, 60, 235],    (-90.0, 0.0, 0.0)),   # Hélice 7" (disque horizontal XZ)
    "propeller_10":   (1.18, [52, 55, 60, 235],    (-90.0, 0.0, 0.0)),   # Hélice 10" (disque horizontal XZ)
    "stack_f405":     (0.30, [32, 54, 88, 255],    (-90.0, 0.0, 0.0)),   # Stack Mamba F405 (cartes à plat)
    "raspberry_pi_5": (0.56, [34, 96, 62, 255],    (0.0, 0.0, 0.0)),     # Raspberry Pi 5 (déjà en Y-up)
    "rplidar_c1":     (0.28, [43, 76, 126, 255],   (0.0, 0.0, 0.0)),     # LiDAR 360° RPLiDAR C1 (déjà en Y-up)
    "camera_nadir":   (0.17, [26, 32, 42, 255],    (90.0, 0.0, 0.0)),    # Caméra Nadir (objectif pointé vers -Y)
    "camera_rear":    (0.17, [26, 32, 42, 255],    (-90.0, 0.0, 0.0)),   # Caméra Arrière (objectif +Y puis incliné)
    "gps_m10":        (0.15, [32, 35, 40, 255],    (-90.0, 0.0, 0.0)),   # Module GPS M10 à plat
    "battery_6s1p":   (0.46, [48, 82, 114, 255],   (-90.0, 0.0, 0.0)),   # Pack 6S1P à plat
    "battery_6s2p":   (0.56, [48, 82, 114, 255],   (-90.0, 0.0, 0.0)),   # Pack 6S2P à plat (2 étages × 6 cellules)
    "lora_heltec":    (0.32, [28, 40, 56, 255],    (-90.0, 0.0, 0.0)),   # Heltec LoRa à plat + antenne verticale +Y
}


def step_vers_scene(path: str):
    import cascadio

    fd, tmp_glb = tempfile.mkstemp(suffix=".glb")
    os.close(fd)
    try:
        if hasattr(cascadio, "step_to_glb"):
            cascadio.step_to_glb(path, tmp_glb)
        elif hasattr(cascadio, "load_step"):
            data = cascadio.load_step(path)
            if isinstance(data, (bytes, bytearray)):
                with open(tmp_glb, "wb") as f:
                    f.write(data)
            else:
                return data
        else:
            raise RuntimeError(f"API cascadio non reconnue : {dir(cascadio)}")
        return trimesh.load(tmp_glb, force="scene")
    finally:
        if os.path.exists(tmp_glb):
            os.remove(tmp_glb)


def charger_maillage(path: str) -> trimesh.Trimesh:
    ext = os.path.splitext(path)[1].lower()
    loaded = step_vers_scene(path) if ext in (".step", ".stp") else trimesh.load(path, force="scene")
    if isinstance(loaded, trimesh.Scene):
        meshes = [g for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh) and len(g.faces) > 0]
        if not meshes:
            raise RuntimeError(f"Aucune géométrie 3D valide dans {path}")
        return trimesh.util.concatenate(meshes)
    return loaded


def convertir_et_normaliser(input_paths, part_name, out_dir, rot_x=None, rot_y=None, rot_z=None):
    target_extent, rgba, default_rot = PART_SPECS[part_name]
    rx = default_rot[0] if rot_x is None else rot_x
    ry = default_rot[1] if rot_y is None else rot_y
    rz = default_rot[2] if rot_z is None else rot_z

    meshes = [charger_maillage(p) for p in input_paths]
    mesh = meshes[0] if len(meshes) == 1 else trimesh.util.concatenate(meshes)

    for angle, axis in ((rx, [1, 0, 0]), (ry, [0, 1, 0]), (rz, [0, 0, 1])):
        if abs(angle) > 1e-3:
            mesh.apply_transform(trimesh.transformations.rotation_matrix(np.radians(angle), axis))

    bounds = mesh.bounds
    mesh.apply_translation(-(bounds[0] + bounds[1]) / 2.0)

    max_dim = float(np.max(mesh.extents))
    if max_dim <= 0:
        raise RuntimeError("Maillage dégénéré (dimension nulle).")

    mesh.apply_scale(target_extent / max_dim)
    mesh.visual = trimesh.visual.ColorVisuals(mesh=mesh, face_colors=rgba)

    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"{part_name}.glb")
    mesh.export(out_path, file_type="glb")
    print(f"[OK] {out_path} généré ({len(mesh.faces)} triangles, {os.path.getsize(out_path) / 1024.0:.1f} Ko)")


def main():
    parser = argparse.ArgumentParser(description="Convertit et redresse les fichiers CAO en .glb.")
    parser.add_argument("--input", nargs="+", required=True)
    parser.add_argument("--part", required=True, choices=list(PART_SPECS.keys()))
    parser.add_argument("--rx", type=float, default=None, help="Surcharge rotation X en degrés.")
    parser.add_argument("--ry", type=float, default=None, help="Surcharge rotation Y en degrés.")
    parser.add_argument("--rz", type=float, default=None, help="Surcharge rotation Z en degrés.")
    args = parser.parse_args()

    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "assets", "models")
    convertir_et_normaliser(args.input, args.part, out_dir, args.rx, args.ry, args.rz)


if __name__ == "__main__":
    main()
