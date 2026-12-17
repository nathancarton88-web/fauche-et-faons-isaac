"""Donne aux modèles 3D du site des matériaux réalistes (couleur, métal, rugosité), pièce par pièce.

preparer_modeles_glb.py exporte chaque modèle avec une seule couleur sombre : toutes les pièces du drone
se ressemblent. Ce script découpe chaque modèle en sous-éléments (morceaux de maillage non reliés :
circuit imprimé, connecteurs, radiateur, cellules, câbles...), reconnaît chacun par sa taille et sa
position, et lui attribue un matériau. Il réécrit les fichiers .glb en place, sans changer leur forme
ni leur orientation (sauf la lora : le fil qui pend sous le module est retiré, il traversait le châssis).

    python colorer_modeles_glb.py                       (tous les modèles de docs/assets/models)
    python colorer_modeles_glb.py raspberry_pi_5        (un seul)

À relancer après preparer_modeles_glb.py. On peut le relancer sur des fichiers déjà colorés.
Dépendances : numpy, scipy.
"""
import json
import os
import struct
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "assets", "models")

# nom : (couleur sRGB, métal, rugosité)
MATERIAUX = {
    "carbone":         ((30, 31, 34), 0.15, 0.42),
    "alu":             ((178, 183, 190), 0.9, 0.3),
    "alu_sombre":      ((64, 68, 74), 0.85, 0.34),
    "entretoise":      ((34, 86, 54), 0.8, 0.34),     # aluminium anodisé vert sapin
    "acier":           ((196, 199, 204), 1.0, 0.24),
    "cuivre":          ((186, 110, 56), 1.0, 0.32),
    "or":              ((214, 178, 96), 1.0, 0.3),
    "pcb_vert":        ((24, 96, 56), 0.0, 0.5),
    "pcb_noir":        ((28, 30, 34), 0.0, 0.52),
    "pcb_bleu":        ((30, 62, 122), 0.0, 0.5),
    "puce":            ((20, 21, 24), 0.05, 0.45),
    "plastique_noir":  ((24, 25, 28), 0.0, 0.55),
    "plastique_blanc": ((232, 229, 220), 0.0, 0.6),
    "etiquette":       ((214, 210, 200), 0.0, 0.7),
    "verre":           ((12, 14, 18), 0.5, 0.06),
    "noir_brillant":   ((14, 14, 16), 0.3, 0.18),
    "film_batterie":   ((30, 70, 128), 0.05, 0.36),
    "gaine":           ((20, 20, 22), 0.0, 0.62),
    "fil_rouge":       ((178, 30, 32), 0.0, 0.5),
    "fil_noir":        ((26, 26, 28), 0.0, 0.5),
    "xt_jaune":        ((228, 180, 24), 0.0, 0.42),
    "helice":          ((44, 46, 50), 0.0, 0.38),
    "ceramique":       ((206, 192, 160), 0.0, 0.62),
}

CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


# ------------------------------------------------------------------------------------------------
# Lecture / écriture GLB
# ------------------------------------------------------------------------------------------------
def _accesseur(j, b, i):
    a = j["accessors"][i]
    bv = j["bufferViews"][a["bufferView"]]
    dt = np.dtype(CT[a["componentType"]])
    n = NC[a["type"]]
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    pas = bv.get("byteStride", 0) or n * dt.itemsize
    brut = np.frombuffer(b, dtype=np.uint8, count=pas * a["count"], offset=off).reshape(a["count"], pas)
    return brut[:, :n * dt.itemsize].copy().view(dt).reshape(a["count"], n)


def lire(chemin):
    """Positions et triangles de toutes les primitives (elles partagent les mêmes sommets)."""
    d = open(chemin, "rb").read()
    n = struct.unpack("<I", d[12:16])[0]
    j = json.loads(d[20:20 + n])
    b = d[20 + n + 8:]
    prims = j["meshes"][0]["primitives"]
    pos_i = {p["attributes"]["POSITION"] for p in prims}
    if len(j["meshes"]) != 1 or len(pos_i) != 1:
        raise SystemExit(f"{chemin} : structure inattendue (un maillage, des sommets communs)")
    pos = _accesseur(j, b, pos_i.pop()).astype(np.float64)
    faces = []
    for p in prims:
        if "indices" in p:
            faces.append(_accesseur(j, b, p["indices"]).reshape(-1, 3).astype(np.int64))
        else:
            faces.append(np.arange(len(pos)).reshape(-1, 3))
    return pos, np.concatenate(faces)


def normales(pos, faces):
    v0, v1, v2 = pos[faces[:, 0]], pos[faces[:, 1]], pos[faces[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    n = np.zeros_like(pos)
    for k in range(3):
        np.add.at(n, faces[:, k], fn)
    l = np.linalg.norm(n, axis=1, keepdims=True)
    l[l == 0] = 1
    return (n / l).astype(np.float32)


def ecrire(chemin, pos, faces, classes):
    """Un maillage, une primitive par matériau. classes : nom de matériau par face."""
    # garde seulement les sommets utilisés (utile quand des faces ont été retirées)
    utilises = np.unique(faces)
    renum = -np.ones(len(pos), np.int64)
    renum[utilises] = np.arange(len(utilises))
    pos = pos[utilises]
    faces = renum[faces]
    nrm = normales(pos, faces)

    blocs, vues, acc = [], [], []

    def ajouter(tableau, cible):
        off = sum(len(x) for x in blocs)
        data = tableau.tobytes()
        blocs.append(data + b"\0" * ((-len(data)) % 4))
        vues.append({"buffer": 0, "byteOffset": off, "byteLength": len(data), "target": cible})
        return len(vues) - 1

    p32 = pos.astype(np.float32)
    acc.append({"bufferView": ajouter(p32, 34962), "componentType": 5126, "count": len(p32), "type": "VEC3",
                "min": p32.min(0).tolist(), "max": p32.max(0).tolist()})
    acc.append({"bufferView": ajouter(nrm, 34962), "componentType": 5126, "count": len(nrm), "type": "VEC3"})
    prims, mats = [], []
    for nom in sorted(set(classes)):
        f = faces[classes == nom].astype(np.uint32).ravel()
        acc.append({"bufferView": ajouter(f, 34963), "componentType": 5125, "count": len(f), "type": "SCALAR"})
        rgb, metal, rug = MATERIAUX[nom]
        mats.append({"name": nom, "pbrMetallicRoughness": {
            "baseColorFactor": [*(_lineaire(c) for c in rgb), 1.0], "metallicFactor": metal, "roughnessFactor": rug}})
        prims.append({"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": len(acc) - 1, "material": len(mats) - 1})
    binaire = b"".join(blocs)
    j = {"asset": {"version": "2.0", "generator": "colorer_modeles_glb.py"}, "scene": 0,
         "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}], "meshes": [{"primitives": prims}],
         "materials": mats, "accessors": acc, "bufferViews": vues, "buffers": [{"byteLength": len(binaire)}]}
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * ((-len(js)) % 4)
    with open(chemin, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(binaire)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(binaire), 0x004E4942) + binaire)


def _lineaire(c):
    """sRGB 0-255 -> linéaire, comme l'attend glTF pour baseColorFactor"""
    c = c / 255
    return round(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4, 5)


# ------------------------------------------------------------------------------------------------
# Sous-éléments
# ------------------------------------------------------------------------------------------------
class Element:
    def __init__(self, k, faces_k, pos, faces):
        self.k = k
        self.faces = faces_k                      # indices des faces de cet élément
        v = pos[np.unique(faces[faces_k])]
        self.lo, self.hi = v.min(0), v.max(0)
        self.ext = self.hi - self.lo
        self.ctr = (self.lo + self.hi) / 2
        self.n = len(faces_k)

    def proche(self, ext, tol=0.25):
        """même taille (à tol près, en relatif), quel que soit l'ordre des axes donné"""
        e = np.array(ext, float)
        return bool(np.all(np.abs(self.ext - e) <= tol * np.maximum(e, 0.004)))


def elements(pos, faces):
    q = np.round(pos / 1e-5).astype(np.int64)
    _, inv = np.unique(q, axis=0, return_inverse=True)
    inv = inv.ravel()
    f = inv[faces]
    n = inv.max() + 1
    lignes = np.concatenate([f[:, 0], f[:, 1]])
    cols = np.concatenate([f[:, 1], f[:, 2]])
    k, lab = connected_components(coo_matrix((np.ones(len(lignes)), (lignes, cols)), shape=(n, n)), directed=False)
    lab_f = lab[f[:, 0]]
    ordre = np.argsort(lab_f, kind="stable")
    coupures = np.searchsorted(lab_f[ordre], np.arange(k + 1))
    els = [Element(c, ordre[coupures[c]:coupures[c + 1]], pos, faces) for c in range(k)]
    return sorted(els, key=lambda e: -e.n)


# ------------------------------------------------------------------------------------------------
# Règles, modèle par modèle (coordonnées du modèle, avant placement dans le site)
# ------------------------------------------------------------------------------------------------
def regle_batterie(e, pos, faces, tous):
    vol = np.prod(np.maximum(e.ext, 1e-4))
    if vol == max(np.prod(np.maximum(x.ext, 1e-4)) for x in tous):
        return "film_batterie"                                   # le bloc de cellules
    if e.ext[1] > 0.04 and e.ctr[1] > 0.06 and e.ext[0] > 0.018:
        return "xt_jaune"                                        # prise d'alimentation
    if e.ext[1] > 0.04 and e.ctr[1] > 0.06:
        return "fil_rouge" if e.ctr[2] > -0.2 else "fil_noir"    # fils qui entrent dans la prise
    if e.ext[1] > 0.15:                                          # boucles du câble d'alimentation
        return "fil_rouge" if e.ctr[2] > -0.2 else "fil_noir"
    if e.ext[0] > 0.12 and e.ext[1] < 0.02:                      # nappe d'équilibrage
        return "fil_noir" if e.ctr[1] == min(x.ctr[1] for x in tous if x.ext[0] > 0.12 and x.ext[1] < 0.02) else "fil_rouge"
    if e.ctr[2] < -0.24:
        return "plastique_blanc"                                 # prise d'équilibrage
    return "gaine"                                               # gaine thermo du câble principal


def regle_lora(e, pos, faces, tous):
    if e is tous[0]:
        return None                                              # antenne : traitée face par face
    if e is tous[1]:
        return "pcb_bleu"
    return "or"


def faces_lora(e, pos, faces, tous):
    """L'antenne ressort au-dessus du module ; le fil qui pend dessous est retiré."""
    haut_module = tous[1].hi[1]
    bas_module = tous[1].lo[1]
    ys = pos[faces[e.faces]][:, :, 1]
    cls = np.where(ys.mean(1) > haut_module - 0.004, "cuivre", "gaine").astype(object)
    cls[ys.min(1) < bas_module - 0.001] = None                   # None = face retirée
    return cls


def regle_gps(e, pos, faces, tous):
    if e.ext[2] < 0.002 and e.ext[0] > 0.08:
        return "etiquette" if e.ctr[2] > 0 else "plastique_noir"
    if e.ext[0] > 0.1 and e.ext[1] > 0.1:
        return "plastique_noir"                                  # boîtier
    if e.ext[0] > 0.03 and e.ext[1] > 0.03:
        return "pcb_bleu"
    if max(e.ext) < 0.008:
        return "or"
    return "plastique_blanc"                                     # connecteurs


def regle_camera(e, pos, faces, tous):
    if e is tous[0]:
        return "pcb_vert"
    if e.ext[1] < 0.002 and e.ext[0] > 0.02 and e.ctr[1] < -0.03:
        return "verre"                                           # face avant de l'objectif
    if e.ext[0] > 0.03 and e.ext[2] > 0.03:
        return "plastique_noir"                                  # objectif et capteur
    if e.ext[2] > 0.1 or e.ext[0] > 0.1:
        return "plastique_blanc" if e.n == max(x.n for x in tous if max(x.ext) > 0.1 and x is not tous[0]) else "plastique_noir"
    if e.ext[1] < 0.002:
        return "or"
    return "puce"


def regle_moteur(e, pos, faces, tous):
    grand = max(tous[0].ext)
    if e is tous[0]:
        return "alu_sombre"                                      # cloche
    if e.ext[0] < 0.25 * e.ext[1] and e.ext[1] > 0.95 * grand:
        return "entretoise"                                      # liseré de la cloche
    if e.ext[0] < 0.2 * e.ext[1] and e.ext[1] > 0.75 * grand:
        return "alu"                                             # embase
    if e.ext[0] > 0.8 * grand:
        return "acier"                                           # axe
    if e.ext[2] > 0.6 * grand and max(e.ext[0], e.ext[1]) < 0.01:
        return "cuivre"                                          # fils du moteur
    if e.n > 1000 and e.ext[1] < 0.3 * grand:
        return "cuivre"                                          # bobinage
    return "alu_sombre"


def regle_pile(e, pos, faces, tous):
    if e.ext[1] < 0.012 and e.ext[0] > 0.2:
        return "pcb_noir"                                        # cartes contrôleur et variateur
    if e.ext[1] > 0.08 and e.ext[2] > 0.05 and e.ext[0] < 0.03:
        couleurs = ["fil_rouge", "fil_noir", "plastique_blanc", "pcb_bleu", "xt_jaune", "fil_noir", "fil_rouge"]
        fils = sorted([x for x in tous if x.ext[1] > 0.08 and x.ext[2] > 0.05 and x.ext[0] < 0.03], key=lambda x: x.ctr[0])
        return couleurs[fils.index(e) % len(couleurs)]           # nappe de câbles
    if e.proche([0.039, 0.039, 0.039], 0.2):
        return "alu"                                             # condensateur
    if e.ext[2] > 0.02 and e.ext[0] > 0.02 and e.ext[1] > 0.015:
        return "plastique_blanc"                                 # connecteurs
    if max(e.ext) < 0.006:
        return "or"
    return "puce"


def regle_chassis(e, pos, faces, tous):
    x, y, z = e.ext
    if abs(x - z) < 0.004 and x < 0.06:
        if y > 0.06:
            return "entretoise"                                  # entretoises
        return "acier"                                           # vis et écrous
    return "carbone"


def regle_pi(e, pos, faces, tous):
    x, y, z = e.ext
    if x > 0.5 and y < 0.02:
        return "pcb_vert"
    if e.proche([0.399, 0.058, 0.267], 0.1):
        return "alu"                                             # radiateur du ventilateur
    if e.proche([0.176, 0.044, 0.176], 0.1) or e.proche([0.189, 0.044, 0.189], 0.1):
        return "plastique_noir"                                  # ventilateur
    if y > 0.07 and min(x, z) > 0.07:
        return "acier"                                           # USB, Ethernet
    if y > 0.06 and min(x, z) < 0.03:
        return "plastique_blanc"                                 # agrafes du ventilateur
    if z > 0.09 and x < 0.025:
        return "plastique_noir"                                  # connecteur GPIO
    if max(x, y, z) < 0.006:
        return "or"
    if y < 0.008 and x * z > 4e-4:
        return "puce"
    if y > 0.03:
        return "acier"
    return "puce"


def faces_lidar(pos, faces):
    """D'un seul bloc : socle mat, dôme brillant au-dessus."""
    y = pos[faces].mean(1)[:, 1]
    lo, hi = pos[:, 1].min(), pos[:, 1].max()
    return np.where(y > lo + 0.5 * (hi - lo), "noir_brillant", "plastique_noir").astype(object)


def faces_heltec(pos, faces):
    """Heltec WiFi LoRa 32 (fichier STEP sans couleurs, un seul solide) : classement par hauteur.
    Repères mesurés : picots sous 0,038 ; barrettes noires 0,038-0,053 ; PCB blanc 0,053-0,065 ;
    écran OLED au-dessus de 0,084 ; ressort d'antenne (le plus haut) vers x = -0,09, z = -0,06."""
    c = pos[faces].mean(1)
    x, y, z = c[:, 0], c[:, 1], c[:, 2]
    cl = np.full(len(faces), "puce", object)                       # composants par défaut
    cl[y < 0.038] = "acier"                                        # picots
    cl[(y >= 0.038) & (y < 0.0528)] = "plastique_noir"            # barrettes
    cl[(y >= 0.0528) & (y <= 0.0656)] = "plastique_blanc"         # carte blanche
    bord = (np.abs(z) > 0.068) & (y > 0.0656) & (y < 0.077)
    cl[bord] = "acier"                                             # têtes des picots
    usb = (x < -0.082) & (y > 0.0656) & (y < 0.085) & (z > -0.068) & (z < 0.024)
    cl[usb] = "acier"
    ecran = (x > -0.098) & (x < 0.137) & (z > -0.068) & (z < 0.012)
    cl[ecran & (y > 0.0656) & (y < 0.0975)] = "plastique_blanc"   # cadre transparent de l'écran
    cl[ecran & (y >= 0.0975)] = "noir_brillant"                    # dalle OLED
    cl[(x > -0.1) & (x < -0.08) & (z > -0.07) & (z < -0.05) & (y > 0.066)] = "cuivre"
    cl[(x > 0.12) & (y > 0.0656) & (y < 0.072) & (np.abs(z) < 0.04)] = "or"   # prise IPEX
    return cl


def faces_antenne(pos, faces):
    """antenne 868 MHz : ressort, manchon, câble coaxial, prise IPEX au bout"""
    c = pos[faces].mean(1)
    cl = np.full(len(faces), "fil_noir", object)
    cl[c[:, 0] < -0.1] = "gaine"
    cl[c[:, 0] < -0.27] = "cuivre"
    bout = np.argmax(np.where(c[:, 0] > 0, c[:, 2], -9))
    cl[np.linalg.norm(c - c[bout], axis=1) < 0.02] = "or"
    return cl


REGLES = {
    "battery_6s1p": regle_batterie, "battery_6s2p": regle_batterie, "lora_heltec": regle_lora,
    "gps_m10": regle_gps, "camera_nadir": regle_camera, "camera_rear": regle_camera,
    "motor_7": regle_moteur, "motor_10": regle_moteur, "stack_f405": regle_pile,
    "frame_7": regle_chassis, "frame_10": regle_chassis, "raspberry_pi_5": regle_pi,
}


def colorer(nom):
    chemin = os.path.join(DOSSIER, f"{nom}.glb")
    pos, faces = lire(chemin)
    if nom.startswith("propeller_"):
        classes = np.full(len(faces), "helice", object)
    elif nom == "rplidar_c1":
        classes = faces_lidar(pos, faces)
    elif nom == "lora_heltec32":
        classes = faces_heltec(pos, faces)
    elif nom == "antenne_lora":
        classes = faces_antenne(pos, faces)
    else:
        regle = REGLES[nom]
        tous = elements(pos, faces)
        classes = np.empty(len(faces), object)
        for e in tous:
            c = regle(e, pos, faces, tous)
            classes[e.faces] = faces_lora(e, pos, faces, tous) if c is None else c
    garder = classes != None  # noqa: E711 (tableau d'objets)
    faces, classes = faces[garder], classes[garder].astype(str)
    ecrire(chemin, pos, faces, classes)
    resume = ", ".join(f"{c} {n}" for c, n in zip(*np.unique(classes, return_counts=True)))
    print(f"[OK] {nom}.glb : {resume}")


def main():
    noms = sys.argv[1:] or sorted(os.path.splitext(f)[0] for f in os.listdir(DOSSIER) if f.endswith(".glb"))
    for nom in noms:
        colorer(nom)


if __name__ == "__main__":
    main()
