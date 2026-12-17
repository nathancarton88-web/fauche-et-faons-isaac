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


def _vers_site(m, axes):
    """applique la matrice de passage (colonnes = où vont x, y, z du fichier) et l'échelle du site"""
    rot = np.eye(4)
    rot[:3, :3] = np.array(axes, dtype=float).T
    m.apply_transform(rot)
    m.apply_scale(ECHELLE)
    return m


def convertir_rp3(chemin):
    """RadioMaster RP3 V2 : la carte (avec ses prises IPEX) et une tête d'antenne en T, à part.
    Les câbles coaxiaux sont redessinés sur le site, selon l'endroit où l'on fixe les antennes."""
    tmp = "/tmp/rp3_brut.glb"
    cascadio.step_to_glb(chemin, tmp, tol_linear=0.03, tol_angular=0.3)
    scene = trimesh.load(tmp)
    carte, tete = trimesh.Scene(), trimesh.Scene()
    for i, n in enumerate(scene.graph.nodes_geometry):
        T, g = scene.graph[n]
        m = scene.geometry[g].copy()
        m.apply_transform(T)
        m.apply_scale(1000)  # en mm
        if n.startswith("ANT2_Nils"):
            # tête de l'antenne 2 : on tourne de 45° pour que le câble arrive selon +y, dipôle selon x,
            # et on met le point d'entrée du câble (bout du coax, 48,1 ; 53,4 ; 2,45 mm) à l'origine
            m.apply_translation([-48.1, -53.4, -2.45])
            m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 4, [0, 0, 1]))
            m.apply_scale(1 / 1000)
            tete.add_geometry(_vers_site(m, [[1, 0, 0], [0, 1, 0], [0, 0, 1]]), geom_name=f"tete_{i}")
        elif not n.startswith("ANT"):
            m.apply_scale(1 / 1000)
            # carte à plat : y du fichier -> -z du site (prises IPEX vers l'arrière), z du fichier -> haut
            carte.add_geometry(_vers_site(m, [[1, 0, 0], [0, 0, -1], [0, 1, 0]]), geom_name=f"carte_{i}")
        elif "IPEX" in n:
            m.apply_scale(1 / 1000)
            carte.add_geometry(_vers_site(m, [[1, 0, 0], [0, 0, -1], [0, 1, 0]]), geom_name=f"ipex_{i}")
    lo, hi = carte.bounds
    carte.apply_translation([-(lo[0] + hi[0]) / 2, -lo[1], -(lo[2] + hi[2]) / 2])
    for nom, sc in (("elrs_rp3", carte), ("elrs_rp3_antenne", tete)):
        dest = os.path.join(DOSSIER, nom + ".glb")
        sc.export(dest)
        print(f"[OK] {nom}.glb  {np.round(sc.extents, 3)} unités, {os.path.getsize(dest) // 1024} Ko")


def convertir_pocket(chemin):
    """RadioMaster Pocket (scan STL, sans couleurs) : allégé, redressé, posé sur y = 0"""
    m = trimesh.load(chemin)
    m = m.simplify_quadric_decimation(face_count=45000)
    m.apply_scale(1 / 1000)
    # dans le scan, les manches regardent vers -z : on retourne la radio, poignée vers l'arrière
    _vers_site(m, [[-1, 0, 0], [0, 0, -1], [0, -1, 0]])
    lo, hi = m.bounds
    m.apply_translation([-(lo[0] + hi[0]) / 2, -lo[1], -(lo[2] + hi[2]) / 2])
    m.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(
        name="plastique_radio", baseColorFactor=[0.13, 0.135, 0.145, 1.0], metallicFactor=0.0, roughnessFactor=0.6))
    dest = os.path.join(DOSSIER, "radio_pocket.glb")
    m.export(dest)
    print(f"[OK] radio_pocket.glb  {np.round(m.extents, 3)} unités, {len(m.faces)} faces, {os.path.getsize(dest) // 1024} Ko")


if __name__ == "__main__":
    for chemin in sys.argv[1:]:
        bas = os.path.basename(chemin).lower()
        if "rp3" in bas:
            convertir_rp3(chemin)
            continue
        if "pocket" in bas:
            convertir_pocket(chemin)
            continue
        for nom, cfg in PIECES.items():
            if cfg["mot"] in bas.replace("_", "").replace("-", "") or cfg["mot"] in bas:
                convertir(chemin, nom, cfg)
                break
        else:
            print("[??] pièce non reconnue :", chemin)
