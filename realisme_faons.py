"""Réalisme graphique et interventions de l'agriculteur.

À importer APRÈS la création de SimulationApp (ce module utilise pxr).
"""
import json
import math
import os
import urllib.request

import cv2
import numpy as np
from pxr import Gf, Sdf, UsdGeom, UsdShade

# ==============================================================================
# 1. ASSETS PHOTO (Poly Haven, licence CC0) : téléchargés une seule fois
# ==============================================================================
_UA = {"User-Agent": "fauche-faons-isaac/1.0"}


def _get(url: str, timeout: float = 30.0) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=_UA), timeout=timeout) as r:
        return r.read()


def _fetch(url: str, dest: str):
    data = _get(url, timeout=120.0)
    with open(dest + ".part", "wb") as f:
        f.write(data)
    os.replace(dest + ".part", dest)


def telecharger_assets_photo(dossier: str, resolution_ciel: str = "4k") -> dict:
    """Retourne {"hdri": chemin_ou_None} (ciel Poly Haven CC0 téléchargé une seule fois)."""
    os.makedirs(dossier, exist_ok=True)
    out = {"hdri": None}

    hdri = os.path.join(dossier, f"ciel_{resolution_ciel}.hdr")
    if os.path.exists(hdri):
        out["hdri"] = hdri
    else:
        for asset in ("meadow_2", "farm_field", "kloofendal_43d_clear"):
            try:
                files = json.loads(_get(f"https://api.polyhaven.com/files/{asset}"))
                print(f"[ASSETS] Téléchargement du ciel photo '{asset}' (Poly Haven)...")
                _fetch(files["hdri"][resolution_ciel]["hdr"]["url"], hdri)
                out["hdri"] = hdri
                break
            except Exception as exc:
                print(f"[ASSETS] Ciel '{asset}' indisponible : {exc}")
    return out


# ==============================================================================
# 2. HERBE HAUTE EN VRAIE GÉOMÉTRIE (brins courbés, épis, fleurs)
# ==============================================================================
# Bandes horizontales (coordonnée u) de la texture atlas
_VERT, _OR, _BLANC, _VIOLET, _JAUNE = (0.02, 0.48), (0.52, 0.66), (0.70, 0.76), (0.80, 0.86), (0.90, 0.98)


def creer_atlas_herbe(path: str) -> str:
    if os.path.exists(path):
        return path
    h, w = 256, 256
    img = np.zeros((h, w, 3), np.float32)
    t = np.linspace(1.0, 0.0, h, dtype=np.float32)[:, None, None]  # t=0 en bas (pied du brin)
    rng = np.random.default_rng(5)

    def bande(u0, u1, bas_rgb, haut_rgb, variation):
        a, b = int(u0 * w) - 4, int(u1 * w) + 4
        a, b = max(a, 0), min(b, w)
        bas = np.array(bas_rgb[::-1], np.float32)
        haut = np.array(haut_rgb[::-1], np.float32)
        deg = bas[None, None, :] * (1.0 - t) + haut[None, None, :] * t
        teinte = cv2.resize(rng.uniform(1.0 - variation, 1.0 + variation, (1, 12)).astype(np.float32),
                            (b - a, 1), interpolation=cv2.INTER_LINEAR)
        img[:, a:b] = deg * teinte[:, :, None]

    bande(0.0, 0.50, (28, 48, 12), (132, 158, 58), 0.22)
    bande(*_OR, (96, 104, 40), (196, 172, 100), 0.12)
    bande(*_BLANC, (222, 222, 208), (240, 240, 230), 0.03)
    bande(*_VIOLET, (118, 70, 140), (160, 104, 176), 0.08)
    bande(*_JAUNE, (206, 164, 24), (236, 200, 44), 0.06)
    cv2.imwrite(path, np.clip(img, 0, 255).astype(np.uint8))
    return path


class _Maillage:
    def __init__(self):
        self.pts, self.uvs, self.idx = [], [], []

    def sommet(self, p, uv):
        self.pts.append((float(p[0]), float(p[1]), float(p[2])))
        self.uvs.append((float(uv[0]), float(uv[1])))
        return len(self.pts) - 1

    def tri(self, a, b, c):
        self.idx.extend((a, b, c))

    def brin(self, base, azimut, hauteur, courbure, largeur, u, segments=4):
        d = np.array([math.cos(azimut), math.sin(azimut), 0.0])
        cote = np.array([-d[1], d[0], 0.0])
        paires, axe = [], []
        for s in range(segments):
            t = s / segments
            p = base + d * (courbure * t * t) + np.array([0.0, 0.0, hauteur * (t - 0.18 * t * t)])
            l = largeur * (1.0 - t ** 1.6) * 0.5
            paires.append((self.sommet(p - cote * l, (u, t)), self.sommet(p + cote * l, (u, t))))
            axe.append(p)
        bout = base + d * courbure + np.array([0.0, 0.0, hauteur * 0.82])
        i_bout = self.sommet(bout, (u, 1.0))
        for s in range(segments - 1):
            a, b = paires[s]
            c, e = paires[s + 1]
            self.tri(a, b, e)
            self.tri(a, e, c)
        self.tri(paires[-1][0], paires[-1][1], i_bout)
        return bout

    def grain(self, centre, rx, rz, u, v=0.6):
        """Petit octaèdre : grain d'épi ou bouton floral."""
        offs = [(rx, 0, 0), (0, rx, 0), (-rx, 0, 0), (0, -rx, 0), (0, 0, rz), (0, 0, -rz)]
        i = [self.sommet(centre + np.array(o, float), (u, v)) for o in offs]
        for k in range(4):
            a, b = i[k], i[(k + 1) % 4]
            self.tri(a, b, i[4])
            self.tri(b, a, i[5])

    def ecrire(self, stage, path, materiau):
        mesh = UsdGeom.Mesh.Define(stage, path)
        mesh.CreatePointsAttr(self.pts)
        mesh.CreateFaceVertexCountsAttr([3] * (len(self.idx) // 3))
        mesh.CreateFaceVertexIndicesAttr(self.idx)
        mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
        mesh.CreateDoubleSidedAttr(True)
        st = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.vertex)
        st.Set(self.uvs)
        UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(materiau)


def construire_touffe(stage, proto_path: str, materiau, genre: str, graine: int):
    """genre : 'prairie', 'epis', 'fleurs' ou 'andain' (herbe coupée couchée)."""
    rng = np.random.default_rng(graine)
    UsdGeom.Xform.Define(stage, proto_path)
    m = _Maillage()

    if genre == "andain":
        for _ in range(46):
            a = float(rng.normal(0.4, 0.7))
            d = np.array([math.cos(a), math.sin(a), 0.0])
            c = np.array([rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(0.03, 0.30)])
            demi = d * rng.uniform(0.10, 0.22)
            cote = np.array([-d[1], d[0], 0.0]) * 0.007
            u = rng.uniform(*_OR)
            q = [m.sommet(c - demi - cote, (u, 0.5)), m.sommet(c + demi - cote, (u, 0.9)),
                 m.sommet(c + demi + cote, (u, 0.9)), m.sommet(c - demi + cote, (u, 0.5))]
            m.tri(q[0], q[1], q[2])
            m.tri(q[0], q[2], q[3])
    else:
        hauteur_max = {"prairie": 0.82, "epis": 0.96, "fleurs": 0.66}[genre]
        for _ in range(48):
            r, a = 0.24 * math.sqrt(rng.uniform()), rng.uniform(0, 2 * math.pi)
            base = np.array([r * math.cos(a), r * math.sin(a), -0.02])
            m.brin(base, a + rng.uniform(-0.8, 0.8), hauteur_max * rng.uniform(0.42, 1.0),
                   rng.uniform(0.05, 0.34), rng.uniform(0.012, 0.024), rng.uniform(*_VERT))
        nb_tiges = {"prairie": 3, "epis": 11, "fleurs": 8}[genre]
        for i in range(nb_tiges):
            base = np.array([rng.uniform(-0.17, 0.17), rng.uniform(-0.17, 0.17), -0.02])
            u_tige = rng.uniform(*(_OR if genre == "epis" else _VERT))
            bout = m.brin(base, rng.uniform(0, 2 * math.pi), hauteur_max * rng.uniform(0.85, 1.12),
                          rng.uniform(0.02, 0.14), 0.007, u_tige)
            if genre == "epis" or (genre == "prairie" and i == 0):
                for k in range(5):
                    dec = np.array([rng.uniform(-0.008, 0.008), rng.uniform(-0.008, 0.008), -0.022 * k])
                    m.grain(bout + dec, 0.008, 0.018, rng.uniform(*_OR), 0.8)
            elif genre == "fleurs":
                couleur = (_BLANC, _VIOLET, _JAUNE)[i % 3]
                m.grain(bout, 0.024, 0.009, rng.uniform(*couleur))
                if couleur == _BLANC:
                    m.grain(bout + np.array([0, 0, 0.008]), 0.008, 0.006, rng.uniform(*_JAUNE))
    m.ecrire(stage, f"{proto_path}/Brins", materiau)


ECHELLES_SANS_NIDS = None  # copie de l'herbe intacte, utilisée par la génération du dataset


def amenager_nids(grass_xy: np.ndarray, grass_scales: np.ndarray, faons_xy: list, force: float = 1.0):
    """Un faon couché écrase l'herbe autour de lui : il reste partiellement caché, mais visible du ciel.
    force < 1 : nid moins marqué, faon plus caché."""
    global ECHELLES_SANS_NIDS
    if ECHELLES_SANS_NIDS is None:
        ECHELLES_SANS_NIDS = grass_scales.copy()
    for fx, fy in faons_xy:
        d = np.hypot(grass_xy[:, 0] - fx, grass_xy[:, 1] - fy)
        grass_scales[d < 0.62, 2] *= 1.0 - 0.70 * force
        grass_scales[d < 0.62, 0:2] *= 1.0 - 0.35 * force
        grass_scales[(d >= 0.62) & (d < 1.05), 2] *= 1.0 - 0.32 * force


# ==============================================================================
# 3. SÉQUENCES DE L'AGRICULTEUR (vitesse de marche réaliste)
# ==============================================================================
class Sequence:
    """Suite d'étapes jouées l'une après l'autre. Chaque étape : (nom, durée, maj(u, t), fin())."""

    def __init__(self):
        self.etapes = []
        self.i = 0
        self.debut = None

    def ajouter(self, nom: str, duree: float, maj, fin=None):
        self.etapes.append((nom, max(0.05, duree), maj, fin))
        return self

    @property
    def terminee(self):
        return self.i >= len(self.etapes)

    @property
    def nom(self):
        return "" if self.terminee else self.etapes[self.i][0]

    def avancer(self, t: float):
        if self.terminee:
            return
        if self.debut is None:
            self.debut = t
        nom, duree, maj, fin = self.etapes[self.i]
        u = min(1.0, (t - self.debut) / duree)
        maj(u, t)
        if u >= 1.0:
            if fin:
                fin()
            self.i += 1
            self.debut = t


class Agriculteur:
    VITESSE = 1.8  # m/s, pas rapide

    def __init__(self, rig: dict, animer, terrain_z):
        self.rig, self.animer, self.terrain_z = rig, animer, terrain_z
        self.pos = None  # dernière position (x, y, z), utile à la caméra de la vidéo

    def placer(self, xy, cap: float, dz: float = 0.0):
        z = self.terrain_z(float(xy[0]), float(xy[1])) + dz
        self.pos = np.array([float(xy[0]), float(xy[1]), float(z)])
        self.rig["pos_op"].Set(Gf.Vec3d(float(xy[0]), float(xy[1]), float(z)))
        self.rig["rot_op"].Set(math.degrees(cap))
        return z

    def lever_les_bras(self, k: float):
        for cote in ("L", "R"):
            self.rig["arms"][cote][0].Set(-128.0 * k)
            self.rig["arms"][cote][2].Set(-14.0)
        self.rig["torso_pitch"].Set(24.0 * k)

    def marche(self, seq: Sequence, nom: str, a, b, porte: bool = False, pendant=None, fin=None):
        a, b = np.array(a[:2], float), np.array(b[:2], float)
        cap = math.atan2(b[1] - a[1], b[0] - a[0])

        def maj(u, t):
            p = (1.0 - u) * a + u * b
            z = self.placer(p, cap)
            self.animer(self.rig, t, walking=True, crouch=0.0, carrying=porte)
            if pendant:
                pendant(p, cap, z)

        return seq.ajouter(nom, float(np.linalg.norm(b - a)) / self.VITESSE, maj, fin)

    def accroupi(self, seq: Sequence, nom: str, xy, cap: float, porte_avant: bool, pendant=None, fin=None):
        def maj(u, t):
            z = self.placer(xy, cap)
            porte = porte_avant if u < 0.5 else not porte_avant
            self.animer(self.rig, t, walking=False, crouch=math.sin(math.pi * u), carrying=porte)
            if pendant:
                pendant(u, z)

        return seq.ajouter(nom, 1.6, maj, fin)
