"""Convertit et normalise vos fichiers CAO (.step, .stp, .stl, .obj, .3mf, .glb) en .glb prêts pour le site web.

Version rapide avec affichage de progression en temps réel et filtrage instantané
des micro-vis flottantes sans re-segmentation lente du maillage.
"""
import argparse
import os
import tempfile
import time
import numpy as np
import trimesh

# (dimension_max_threejs, couleur_rgba, mode_orientation)
PART_SPECS = {
    "frame_7":        (2.15, [38, 40, 44, 255],    "flat_xpos_up"),
    "frame_10":       (2.75, [38, 40, 44, 255],    "flat_xpos_up"),
    "motor_7":        (0.22, [150, 158, 168, 255], "flat_xneg_up"),
    "motor_10":       (0.26, [150, 158, 168, 255], "flat_xneg_up"),
    "propeller_7":    (0.86, [52, 55, 60, 235],    "flat_auto"),
    "propeller_10":   (1.18, [52, 55, 60, 235],    "flat_auto"),
    "stack_f405":     (0.30, [32, 54, 88, 255],    "flat_auto"),
    "raspberry_pi_5": (0.56, [34, 96, 62, 255],    "keep"),
    "rplidar_c1":     (0.28, [43, 76, 126, 255],   "keep"),
    "camera_nadir":   (0.17, [26, 32, 42, 255],    "flat_xneg_up"),
    "camera_rear":    (0.17, [26, 32, 42, 255],    "flat_xpos_up"),
    "gps_m10":        (0.15, [32, 35, 40, 255],    "keep"),
    "battery_6s1p":   (0.46, [48, 82, 114, 255],   "flat_auto"),
    "battery_6s2p":   (0.56, [48, 82, 114, 255],   "flat_auto"),
    "lora_heltec":    (0.32, [28, 40, 56, 255],    "antenna_up"),
}


def step_vers_scene(path: str):
    import cascadio

    size_mb = os.path.getsize(path) / (1024.0 * 1024.0)
    print(f"  [1/3] Tessellation STEP ({size_mb:.1f} Mo) via OpenCascade...", flush=True)
    t0 = time.time()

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

        scene = trimesh.load(tmp_glb, force="scene")
        print(f"        Décodé en {time.time() - t0:.1f} s.", flush=True)
        return scene
    finally:
        if os.path.exists(tmp_glb):
            os.remove(tmp_glb)


def charger_maillage(path: str, filter_outliers: bool = False) -> trimesh.Trimesh:
    ext = os.path.splitext(path)[1].lower()
    loaded = step_vers_scene(path) if ext in (".step", ".stp") else trimesh.load(path, force="scene")

    if isinstance(loaded, trimesh.Scene):
        # dump() applique les transformations de chaque sous-pièce en < 50 ms
        dumped = loaded.dump()
        meshes = [g for g in dumped if isinstance(g, trimesh.Trimesh) and len(g.faces) > 0]
        if not meshes:
            raise RuntimeError(f"Aucune géométrie 3D valide dans {path}")

        if filter_outliers and len(meshes) > 1:
            diags = [float(np.linalg.norm(m.extents)) for m in meshes]
            max_diag = max(diags)
            kept = [m for m, d in zip(meshes, diags) if d >= 0.08 * max_diag]
            if kept:
                removed = len(meshes) - len(kept)
                if removed > 0:
                    print(f"  [2/3] {removed} micro-pièce(s) isolée(s) filtrée(s) sur {len(meshes)}.", flush=True)
                meshes = kept

        return trimesh.util.concatenate(meshes)
    return loaded


def matrice_alignement(extents: np.ndarray, mode: str) -> np.ndarray:
    """Construit une matrice de rotation pure SO(3) (det = +1) selon les proportions du maillage."""
    if mode == "keep":
        return np.eye(4)

    order = np.argsort(extents)
    i_min, i_mid, i_max = int(order[0]), int(order[1]), int(order[2])

    new_y = np.zeros(3)
    new_z = np.zeros(3)

    if mode == "flat_xpos_up":
        new_y[i_min] = 1.0
        new_z[i_max] = 1.0
    elif mode == "flat_xneg_up":
        new_y[i_min] = -1.0
        new_z[i_max] = 1.0
    elif mode == "flat_auto":
        new_y[i_min] = 1.0
        new_z[i_max] = 1.0
    elif mode == "antenna_up":
        new_y[i_max] = -1.0
        new_z[i_mid] = 1.0
    else:
        return np.eye(4)

    new_x = np.cross(new_y, new_z)
    new_x /= np.linalg.norm(new_x)

    rot = np.eye(4)
    rot[0, :3] = new_x
    rot[1, :3] = new_y
    rot[2, :3] = new_z
    return rot


def convertir_et_normaliser(input_paths, part_name, out_dir, rot_x=0.0, rot_y=0.0, rot_z=0.0):
    target_extent, rgba, mode = PART_SPECS[part_name]
    print(f"-> Conversion de {part_name}...", flush=True)

    is_frame = part_name.startswith("frame_")
    meshes = [charger_maillage(p, filter_outliers=is_frame) for p in input_paths]
    mesh = meshes[0] if len(meshes) == 1 else trimesh.util.concatenate(meshes)

    mesh.apply_transform(matrice_alignement(mesh.extents, mode))

    for angle, axis in ((rot_x, [1, 0, 0]), (rot_y, [0, 1, 0]), (rot_z, [0, 0, 1])):
        if abs(angle) > 1e-3:
            mesh.apply_transform(trimesh.transformations.rotation_matrix(np.radians(angle), axis))

    bounds = mesh.bounds
    mesh.apply_translation(-(bounds[0] + bounds[1]) / 2.0)

    max_dim = float(np.max(mesh.extents))
    if max_dim <= 0:
        raise RuntimeError("Maillage dégénéré (dimension nulle).")

    mesh.apply_scale(target_extent / max_dim)
    mesh.visual = trimesh.visual.ColorVisuals(mesh=mesh, face_colors=rgba)

    print("  [3/3] Export GLB binaire...", flush=True)
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"{part_name}.glb")
    mesh.export(out_path, file_type="glb")
    ex = mesh.extents
    print(f"[OK] {part_name}.glb ({ex[0]:.2f} x {ex[1]:.2f} x {ex[2]:.2f}, {os.path.getsize(out_path) / 1024.0:.1f} Ko)\n", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Convertit et redresse automatiquement les fichiers CAO en .glb.")
    parser.add_argument("--input", nargs="+", required=True)
    parser.add_argument("--part", required=True, choices=list(PART_SPECS.keys()))
    parser.add_argument("--rx", type=float, default=0.0)
    parser.add_argument("--ry", type=float, default=0.0)
    parser.add_argument("--rz", type=float, default=0.0)
    args = parser.parse_args()

    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "assets", "models")
    convertir_et_normaliser(args.input, args.part, out_dir, args.rx, args.ry, args.rz)


if __name__ == "__main__":
    main()
