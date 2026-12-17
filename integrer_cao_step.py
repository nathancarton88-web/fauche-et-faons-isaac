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


RADIO_COULEURS = {  # sRGB, métal, rugosité
    "coque": ((40, 42, 46), 0.0, 0.62),       # gris anthracite
    "dessus": ((58, 61, 66), 0.0, 0.55),      # façade un ton plus clair
    "poignee": ((24, 25, 28), 0.0, 0.5),
    "manche": ((14, 14, 16), 0.0, 0.85),      # embouts caoutchouc
    "axe": ((176, 180, 186), 0.9, 0.3),       # axes et cardans métal
    "puits": ((20, 21, 24), 0.0, 0.7),
    "ecran": ((20, 48, 86), 0.2, 0.08),       # écran : bleu nuit brillant (allumé)
    "touches": ((150, 154, 160), 0.1, 0.45),  # boutons et inters
    "accent": ((214, 120, 38), 0.0, 0.45),    # touche orange
}


def _lin(c):
    """sRGB 0-255 -> linéaire, comme l'attend glTF"""
    c = c / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def convertir_pocket(chemin):
    """RadioMaster Pocket (scan STL, sans couleurs) : allégé, mis à plat, manches alignés sur x,
    poignée vers l'arrière (-z), posé sur y = 0, puis colorié zone par zone."""
    m = trimesh.load(chemin)
    m = m.simplify_quadric_decimation(face_count=60000)
    # 1. à plat : l'axe principal le plus court est l'épaisseur ; les manches sont du côté -axe
    v = m.vertices - m.vertices.mean(0)
    _, V = np.linalg.eigh(np.cov(v.T))
    ep, prof, larg = -V[:, 0], V[:, 1], V[:, 2]
    if np.dot(np.cross(larg, ep), prof) < 0:
        prof = -prof
    R = np.eye(4)
    R[:3, :3] = np.array([larg, ep, prof])
    m.apply_translation(-m.vertices.mean(0))
    m.apply_transform(R)
    m.apply_scale(ECHELLE / 1000)
    m.apply_translation([0, -m.bounds[0][1], 0])
    # 2. la ligne des deux manches (points les plus hauts) devient l'axe x ; poignée vers -z
    hi = m.vertices[m.vertices[:, 1] > m.vertices[:, 1].max() - 0.06]
    d = hi[:, [0, 2]] - hi[:, [0, 2]].mean(0)
    u = np.linalg.svd(d, full_matrices=False)[2][0]
    a, b = hi[d @ u > 0].mean(0), hi[d @ u <= 0].mean(0)
    phi = np.arctan2((a - b)[2], (a - b)[0])
    m.apply_transform(trimesh.transformations.rotation_matrix(phi, [0, 1, 0]))
    lo, hi2 = m.bounds
    m.apply_translation([-(lo[0] + hi2[0]) / 2, 0, -(lo[2] + hi2[2]) / 2])
    # avec cet angle, la poignée finit du côté -z (vérifié sur rendu)
    # 3. zones de couleur (repères mesurés sur la carte des hauteurs du scan)
    c = m.triangles_center
    n = m.face_normals
    x, y, z = c[:, 0], c[:, 1], c[:, 2]
    cl = np.full(len(c), "coque", object)
    cl[(n[:, 1] > 0.85) & (y > 0.33)] = "dessus"
    cl[z < -0.28] = "poignee"
    for sx in (-0.265, 0.255):
        r = np.hypot(x - sx, z)
        cl[(r < 0.13) & (y < 0.4) & (y > 0.25)] = "puits"
        cl[(r < 0.1) & (y >= 0.4)] = "axe"
        cl[(r < 0.1) & (y >= 0.47)] = "manche"
    ecran = (np.abs(x + 0.01) < 0.12) & (z > -0.17) & (z < -0.02) & (y > 0.3) & (n[:, 1] > 0.5)
    cl[ecran] = "ecran"
    touches = (y > 0.395) & (cl == "dessus") | ((y > 0.4) & (cl == "coque"))
    cl[touches] = "touches"
    cl[(touches) & (np.abs(x - 0.06) < 0.07) & (z > 0.06) & (z < 0.16)] = "accent"
    scene = trimesh.Scene()
    for nom, (rgb, met, rug) in RADIO_COULEURS.items():
        idx = np.where(cl == nom)[0]
        if not len(idx):
            continue
        sous = m.submesh([idx], append=True)
        sous.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(
            name=nom, baseColorFactor=[*[_lin(c) for c in rgb], 1.0], metallicFactor=met, roughnessFactor=rug,
            emissiveFactor=[0.02, 0.07, 0.16] if nom == "ecran" else [0, 0, 0]))
        scene.add_geometry(sous, geom_name=nom)
    dest = os.path.join(DOSSIER, "radio_pocket.glb")
    scene.export(dest)
    print(f"[OK] radio_pocket.glb  {np.round(m.extents, 3)} unités, " + ", ".join(f"{k} {int((cl == k).sum())}" for k in RADIO_COULEURS))

def convertir_duraswap(chemin, cote):
    """Amphenol DuraSwap : AU10171110 côté batterie, AU10171111 côté drone.
    Axe d'enfichage = y du fichier (face d'accouplement vers -y). On garde l'origine du fichier,
    pour pouvoir placer les deux moitiés l'une contre l'autre sur le site.
    Côté batterie : face d'accouplement vers +z (l'avant) ; côté drone : vers -z (l'arrière).
    Les amorces de câble rouges sont retirées : les câbles sont redessinés sur le site."""
    tmp = f"/tmp/ds_{cote}.glb"
    cascadio.step_to_glb(chemin, tmp, tol_linear=0.03, tol_angular=0.3)
    scene = trimesh.load(tmp)
    axes = [[1, 0, 0], [0, 0, -1], [0, 1, 0]] if cote == "batterie" else [[-1, 0, 0], [0, 0, 1], [0, 1, 0]]
    out = trimesh.Scene()
    for i, n in enumerate(scene.graph.nodes_geometry):
        T, g = scene.graph[n]
        m = scene.geometry[g].copy()
        m.apply_transform(T)
        mat = getattr(m.visual, "material", None)
        bc = getattr(mat, "baseColorFactor", None)
        if bc is not None and bc[0] > 100 and bc[1] < 30:
            continue  # amorce de câble
        if mat is not None and getattr(mat, "roughnessFactor", None) in (None, 1.0):
            mat.roughnessFactor = 0.5
        out.add_geometry(_vers_site(m, axes), geom_name=f"{cote}_{i}")
    nom = "duraswap_batterie" if cote == "batterie" else "duraswap_drone"
    dest = os.path.join(DOSSIER, nom + ".glb")
    out.export(dest)
    lo, hi = out.bounds
    print(f"[OK] {nom}.glb  de {np.round(lo, 3)} à {np.round(hi, 3)}, {os.path.getsize(dest) // 1024} Ko")


# Petites pièces : mot-clé du nom de fichier -> (nom sur le site, axes, couleur par défaut si le STEP n'en a pas)
# Après conversion, la pièce est centrée sur sa boîte englobante.
PETITES_PIECES = {
    # caméra : carte à plat, objectif vers le bas (-y), connecteur de nappe vers +z
    "camera_module_3": ("camera_module3", [[1, 0, 0], [0, 0, 1], [0, -1, 0]], None),
    # Molex EXTreme PowerEdge 45911-0001 : fente vers l'arrière (-z), la carte de la cassette y entre
    "459110001": ("molex_poweredge", [[1, 0, 0], [0, 0, -1], [0, 1, 0]], (22, 22, 24)),
    # XT60E-F (femelle de panneau) : face d'accouplement vers l'arrière (-z)
    "xt60e_f": ("xt60e_f", [[-1, 0, 0], [0, 1, 0], [0, 0, -1]], None),
    # XT60 mâle à câble : face d'accouplement vers l'arrière (-z)
    "xt60_m": ("xt60_m", [[-1, 0, 0], [0, 1, 0], [0, 0, -1]], None),
    # JST-XH 7 broches à entrée latérale (équilibrage) : les 7 ouvertures sont sur la face +y du fichier,
    # on les tourne vers l'arrière (-z), broches à l'horizontale
    "jst-xh7": ("jst_xh7", [[-1, 0, 0], [0, 0, 1], [0, 1, 0]], None),
}


def convertir_petite_piece(chemin, nom, axes, couleur):
    tmp = f"/tmp/{nom}_brut.glb"
    cascadio.step_to_glb(chemin, tmp, tol_linear=0.02, tol_angular=0.3)
    scene = trimesh.load(tmp)
    out = trimesh.Scene()
    for i, n in enumerate(scene.graph.nodes_geometry):
        T, g = scene.graph[n]
        m = scene.geometry[g]
        if not isinstance(m, trimesh.Trimesh):
            continue  # courbes de construction
        m = m.copy()
        m.apply_transform(T)
        mat = getattr(m.visual, "material", None)
        if couleur is not None or mat is None or getattr(mat, "baseColorFactor", None) is None:
            rgb = couleur or (200, 200, 200)
            m.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(
                name="matiere", baseColorFactor=[*[_lin(c) for c in rgb], 1.0], metallicFactor=0.0, roughnessFactor=0.5))
        elif getattr(mat, "roughnessFactor", None) in (None, 1.0):
            mat.roughnessFactor = 0.5
        out.add_geometry(_vers_site(m, axes), geom_name=f"{nom}_{i}")
    lo, hi = out.bounds
    out.apply_translation(-(lo + hi) / 2)
    dest = os.path.join(DOSSIER, nom + ".glb")
    out.export(dest)
    print(f"[OK] {nom}.glb  {np.round(out.extents, 3)} unités, {os.path.getsize(dest) // 1024} Ko")


if __name__ == "__main__":
    for chemin in sys.argv[1:]:
        bas = os.path.basename(chemin).lower()
        cle = next((k for k in PETITES_PIECES if k in bas.replace(" ", "_")), None)
        if cle:
            convertir_petite_piece(chemin, *PETITES_PIECES[cle])
            continue
        if "au10171110" in bas or "au10171111" in bas:
            convertir_duraswap(chemin, "batterie" if "au10171110" in bas else "drone")
            continue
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
