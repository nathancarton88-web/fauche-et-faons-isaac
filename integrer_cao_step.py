"""Convertit les fichiers STEP fournis par les fabricants en GLB pour le site,
à l'échelle réelle du drone (1 mm = 0,0066 unité, l'échelle du Raspberry Pi 5
et du châssis), en gardant les couleurs d'origine du fichier CAO.

    python integrer_cao_step.py batterie.step controleur.stp bec.stp

Chaque pièce est redressée (épaisseur vers le haut), centrée en x/z et posée
sur y = 0 (la batterie pend sous y = 0 car elle est sanglée sous le châssis).
"""
import sys, os
import numpy as np
import trimesh, cascadio

ECHELLE = 6.6  # unités du site par mètre (0,0066 par mm)
DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "assets", "models")

# matrice de passage modèle -> site (colonnes = où vont les axes x, y, z du fichier)
PIECES = {
    "battery_21700_6s2p": {"mot": "6s2p", "axes": [[0, 1, 0], [0, 0, 1], [1, 0, 0]], "pose": "dessous"},
    "stack_mamba_f405":   {"mot": "mamba", "axes": [[1, 0, 0], [0, 0, -1], [0, 1, 0]], "pose": "dessus"},
    "bec12s_pro":         {"mot": "bec12s", "axes": [[1, 0, 0], [0, 1, 0], [0, 0, 1]], "pose": "dessus"},
    # pas de couleurs dans ces deux fichiers : colorer_modeles_glb.py s'en charge ensuite
    "lora_heltec32":      {"mot": "heltec", "axes": [[1, 0, 0], [0, 1, 0], [0, 0, 1]], "pose": "dessus"},
    "antenne_lora":       {"mot": "antena", "axes": [[1, 0, 0], [0, 1, 0], [0, 0, 1]], "pose": "dessus"},
}


def convertir(chemin, nom, cfg):
    tmp = f"/tmp/{nom}_brut.glb"
    cascadio.step_to_glb(chemin, tmp, tol_linear=0.04, tol_angular=0.3)
    scene = trimesh.load(tmp)
    rot = np.eye(4)
    rot[:3, :3] = np.array(cfg["axes"], dtype=float).T  # colonnes
    out = trimesh.Scene()
    maillages = []
    for g in scene.dump(concatenate=False):
        g = g.copy()
        g.apply_transform(rot)
        g.apply_scale(ECHELLE)
        mat = getattr(g.visual, "material", None)
        if mat is not None and hasattr(mat, "metallicFactor"):
            # les exports CAO sont souvent tout mats : un peu de vernis
            if mat.roughnessFactor is None or mat.roughnessFactor > 0.8:
                mat.roughnessFactor = 0.55
            if mat.metallicFactor is None:
                mat.metallicFactor = 0.1
        maillages.append(g)
    lo = np.min([m.bounds[0] for m in maillages], axis=0)
    hi = np.max([m.bounds[1] for m in maillages], axis=0)
    dec = -(lo + hi) / 2
    dec[1] = -hi[1] if cfg["pose"] == "dessous" else -lo[1]
    for i, m in enumerate(maillages):
        m.apply_translation(dec)
        out.add_geometry(m, geom_name=f"{nom}_{i}")
    dest = os.path.join(DOSSIER, nom + ".glb")
    out.export(dest)
    print(f"[OK] {nom}.glb  {np.round(hi - lo, 3)} unités, {len(maillages)} sous-pièces, {os.path.getsize(dest) // 1024} Ko")


if __name__ == "__main__":
    for chemin in sys.argv[1:]:
        bas = os.path.basename(chemin).lower()
        for nom, cfg in PIECES.items():
            if cfg["mot"] in bas.replace("_", "").replace("-", "") or cfg["mot"] in bas:
                convertir(chemin, nom, cfg)
                break
        else:
            print("[??] pièce non reconnue :", chemin)
