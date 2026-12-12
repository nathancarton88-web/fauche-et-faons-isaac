import argparse
import os
import tempfile
import numpy as np
import trimesh

PART_SPECS = {
    "frame_7":        (2.15, [42, 44, 48, 255]),
    "frame_10":       (2.85, [42, 44, 48, 255]),
    "motor_7":        (0.22, [155, 162, 172, 255]),
    "motor_10":       (0.26, [155, 162, 172, 255]),
    "propeller_7":    (0.88, [58, 61, 66, 235]),
    "propeller_10":   (1.24, [58, 61, 66, 235]),
    "stack_f405":     (0.30, [32, 54, 88, 255]),
    "raspberry_pi_5": (0.56, [34, 96, 62, 255]),
    "rplidar_c1":     (0.28, [43, 76, 126, 255]),
    "camera_nadir":   (0.18, [28, 34, 44, 255]),
    "camera_rear":    (0.18, [28, 34, 44, 255]),
    "gps_m10":        (0.14, [35, 38, 43, 255]),
    "battery_6s1p":   (0.46, [52, 86, 118, 255]),
    "battery_6s2p":   (0.56, [52, 86, 118, 255]),
    "lora_heltec":    (0.32, [30, 42, 58, 255]),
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

def convertir_et_normaliser(input_paths, part_name, out_dir, rot_x=0.0, rot_y=0.0, rot_z=0.0):
    meshes = [charger_maillage(p) for p in input_paths]
    mesh = meshes[0] if len(meshes) == 1 else trimesh.util.concatenate(meshes)
    for angle, axis in ((rot_x, [1, 0, 0]), (rot_y, [0, 1, 0]), (rot_z, [0, 0, 1])):
        if abs(angle) > 1e-3:
            mesh.apply_transform(trimesh.transformations.rotation_matrix(np.radians(angle), axis))
    bounds = mesh.bounds
    mesh.apply_translation(-(bounds[0] + bounds[1]) / 2.0)
    max_dim = float(np.max(mesh.extents))
    target_extent, rgba = PART_SPECS[part_name]
    mesh.apply_scale(target_extent / max_dim)
    mesh.visual = trimesh.visual.ColorVisuals(mesh=mesh, face_colors=rgba)
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"{part_name}.glb")
    mesh.export(out_path, file_type="glb")
    print(f"[OK] {out_path} généré ({len(mesh.faces)} triangles, {os.path.getsize(out_path) / 1024.0:.1f} Ko)")

def main():
    parser = argparse.ArgumentParser()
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
