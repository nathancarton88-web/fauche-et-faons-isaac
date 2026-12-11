"""Vidéo de la mission : caméra dynamique (réalisateur anti-occlusion arbres) + montage 1080p ou 4K.

À importer APRÈS la création de SimulationApp.

Composition 4K (3840x2160, echelle=2) ou Full HD (1920x1080, echelle=1) :
    - grande vue : caméra cinéma qui suit l'action (2880x1620 en 4K, 1440x810 en 1080p) ;
    - colonne de droite : caméra arrière du drone, caméra nadir (détections + LiDAR), plan du champ ;
    - bandeau du bas : phase, compteur temps réel, batterie, faons sauvés et journal.
"""
import math
import os
import queue
import shutil
import subprocess
import threading
import unicodedata
from collections import deque

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

try:
    from PIL import Image, ImageDraw, ImageFont
except Exception:  # Pillow absent : texte OpenCV sans accents
    Image = None

# ==============================================================================
# 1. TEXTE (accents corrects si Pillow est disponible)
# ==============================================================================
_POLICES = {}


def _police(taille: int, gras: bool):
    cle = (taille, gras)
    if cle not in _POLICES:
        if gras:
            chemins = ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf",
                       "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        else:
            chemins = ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
                       "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
        police = None
        for chemin in chemins:
            if os.path.exists(chemin):
                try:
                    police = ImageFont.truetype(chemin, taille)
                    break
                except Exception:
                    pass
        if police is None:
            try:
                police = ImageFont.load_default(taille)
            except Exception:
                police = ImageFont.load_default()
        _POLICES[cle] = police
    return _POLICES[cle]


def _sans_accents(texte: str) -> str:
    return unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()


def largeur_texte(texte: str, taille: int, gras: bool = False) -> float:
    if Image is None:
        return 0.55 * taille * len(texte)
    return _police(taille, gras).getlength(texte)


def ecrire(img: np.ndarray, textes):
    """Écrit dans img (modifiée sur place). textes : [(texte, (x, y), taille, (b, g, r), gras), ...]"""
    if not textes:
        return
    if Image is not None:
        pil = Image.fromarray(np.ascontiguousarray(img[:, :, ::-1]))
        dessin = ImageDraw.Draw(pil)
        for texte, (x, y), taille, couleur, gras in textes:
            dessin.text((x, y), texte, font=_police(taille, gras), fill=(couleur[2], couleur[1], couleur[0]))
        img[:] = np.asarray(pil)[:, :, ::-1]
    else:
        for texte, (x, y), taille, couleur, gras in textes:
            cv2.putText(img, _sans_accents(texte), (int(x), int(y + taille)), cv2.FONT_HERSHEY_SIMPLEX,
                        taille / 36.0, couleur, 2 if gras else 1, cv2.LINE_AA)


def _tronquer(texte: str, largeur_max: float, taille: int, gras: bool = False) -> str:
    if largeur_texte(texte, taille, gras) <= largeur_max:
        return texte
    while len(texte) > 4 and largeur_texte(texte + "…", taille, gras) > largeur_max:
        texte = texte[:-1]
    return texte + "…"


# ==============================================================================
# 2. RÉALISATEUR : place la caméra cinéma avec évitement 3D des arbres
# ==============================================================================
def orientation_regard(pos: np.ndarray, cible: np.ndarray) -> np.ndarray:
    """Quaternion (w, x, y, z) d'une caméra Isaac « axes monde » (avant +X, gauche +Y, haut +Z)."""
    avant = np.asarray(cible, float) - np.asarray(pos, float)
    n = np.linalg.norm(avant)
    avant = np.array([1.0, 0.0, 0.0]) if n < 1e-6 else avant / n
    haut = np.array([0.0, 0.0, 1.0]) if abs(avant[2]) < 0.995 else np.array([0.0, 1.0, 0.0])
    gauche = np.cross(haut, avant)
    gauche /= np.linalg.norm(gauche)
    q = Rotation.from_matrix(np.column_stack((avant, gauche, np.cross(avant, gauche)))).as_quat()
    return np.array([q[3], q[0], q[1], q[2]])


class Realisateur:
    """Choisit le plan, garantit une ligne de visée libre hors des arbres et lisse les mouvements."""

    OUVERTURE = 20.955  # mm, ouverture horizontale de la caméra cinéma
    CENTRE_PRAIRIE = np.array([4.0, 4.0], dtype=np.float64)

    def __init__(self, hauteur_sol, obstacles=None):
        self.sol = hauteur_sol
        self.obstacles = np.asarray(obstacles, dtype=np.float32) if obstacles is not None and len(obstacles) > 0 else None
        self.pos = None
        self.cible = None
        self.focale = 16.0
        self.plan = ""
        self.t_plan = -1e9
        self.phase = None
        self.t_phase = 0.0
        self.cap = np.array([1.0, 0.0])      # direction de marche de l'agriculteur
        self.derniere_pos_agri = None

    # -- anti-occlusion 3D (arbres, grange, silo) ------------------------------
    def _vue_degagee(self, pos: np.ndarray, cible: np.ndarray, marge: float = 2.4) -> bool:
        """Vérifie que ni la caméra ni le rayon caméra -> cible ne traversent une cime d'arbre."""
        if self.obstacles is None:
            return True
        px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])
        ox = self.obstacles[:, 0]
        oy = self.obstacles[:, 1]
        r = self.obstacles[:, 2] + marge
        z_bas = self.obstacles[:, 3] - 0.5
        z_haut = self.obstacles[:, 4] + 1.5

        # 1. Caméra dans une cime ou un bâtiment
        d_cam = np.hypot(ox - px, oy - py)
        if np.any((d_cam < r) & (pz >= z_bas) & (pz <= z_haut)):
            return False

        # 2. Rayon caméra -> cible coupé par un tronc ou un feuillage
        seg = cible - pos
        seg_xy2 = float(seg[0] * seg[0] + seg[1] * seg[1])
        if seg_xy2 < 1e-4:
            return True
        t = np.clip(((ox - px) * float(seg[0]) + (oy - py) * float(seg[1])) / seg_xy2, 0.0, 0.94)
        qx = px + t * float(seg[0])
        qy = py + t * float(seg[1])
        qz = pz + t * float(seg[2])
        d_ray = np.hypot(qx - ox, qy - oy)
        if np.any((d_ray < r) & (qz >= z_bas) & (qz <= z_haut)):
            return False
        return True

    def _signe_interieur(self, origine_xy: np.ndarray, axe_xy: np.ndarray) -> float:
        """Retourne +1 ou -1 pour pointer vers l'intérieur dégagé de la prairie."""
        vers_centre = self.CENTRE_PRAIRIE - origine_xy[:2]
        return 1.0 if float(np.dot(vers_centre, axe_xy[:2])) >= 0.0 else -1.0

    def _degager_camera(self, pos: np.ndarray, cible: np.ndarray) -> np.ndarray:
        """Garantit une position dégagée sans branche/feuille devant l'objectif."""
        pos = np.array(pos, dtype=np.float64)
        pos[2] = max(pos[2], self.sol(pos[0], pos[1]) + 0.6)
        if self._vue_degagee(pos, cible):
            return pos

        v = pos - cible
        d_xy = float(np.hypot(v[0], v[1]))
        dz = float(v[2])
        base_ang = math.atan2(v[1], v[0]) if d_xy > 0.2 else 0.0
        vers_centre = self.CENTRE_PRAIRIE - cible[:2]
        ang_centre = math.atan2(vers_centre[1], vers_centre[0]) if np.linalg.norm(vers_centre) > 0.2 else base_ang

        candidats = []
        # 1. Rapprocher légèrement la caméra dans la clairière
        for k in (0.76, 0.58):
            c = cible + np.array([v[0] * k, v[1] * k, max(dz, 1.8)])
            c[2] = max(c[2], self.sol(c[0], c[1]) + 0.7)
            candidats.append(c)

        # 2. Côté opposé (miroir latéral) puis angles tournés vers le centre du champ
        for ang in (base_ang + math.pi, ang_centre, base_ang + 0.65, base_ang - 0.65,
                    ang_centre + 0.55, ang_centre - 0.55, base_ang + 1.35, base_ang - 1.35):
            for k in (1.0, 0.72):
                r_c = max(2.8, d_xy * k)
                c = np.array([cible[0] + r_c * math.cos(ang), cible[1] + r_c * math.sin(ang), cible[2] + max(dz, 2.0)])
                c[2] = max(c[2], self.sol(c[0], c[1]) + 0.7)
                candidats.append(c)

        # 3. Vue plongeante depuis l'intérieur dégagé de la prairie (toujours libre)
        for h_sup in (6.0, 9.5, 13.0):
            r_c = max(3.5, min(d_xy, 9.0))
            c = np.array([cible[0] + r_c * math.cos(ang_centre), cible[1] + r_c * math.sin(ang_centre),
                          self.sol(cible[0], cible[1]) + h_sup])
            candidats.append(c)

        for cand in candidats:
            if self._vue_degagee(cand, cible, marge=2.2):
                return cand
        for cand in candidats:
            if self._vue_degagee(cand, cible, marge=1.2):
                return cand
        return candidats[-1]

    # -- plans -----------------------------------------------------------------
    def _suivi(self, c, tour):
        """Vues alternées pendant la fauche, toujours placées du côté ouvert de la prairie."""
        tr, dr, fwd, lat = c["tractor"], c["drone"], c["fwd"], c["lat"]
        milieu = 0.5 * (tr + dr)
        zc = max(3.0, 0.5 * (tr[2] + 1.5 + dr[2]))
        ecart = float(np.linalg.norm((dr - tr)[:2]))
        sgn = self._signe_interieur(milieu, lat)
        lat_ok = lat * sgn

        durees = [9.0, 7.0, 7.0, 8.0]
        t = (c["t"] - tour) % sum(durees)
        k = 0
        while t >= durees[k]:
            t -= durees[k]
            k += 1
        if k == 0:
            p = milieu + lat_ok * 12.5 - fwd * 1.0
            p[2] = self.sol(p[0], p[1]) + 4.0
            return ("Suivi latéral", p, np.array([milieu[0], milieu[1], zc]), 14.5)
        if k == 1:
            p = tr + fwd * (ecart + 5.5) + lat_ok * 5.0
            p[2] = self.sol(p[0], p[1]) + 2.8
            return ("Vue 3/4 avant", p, np.array([milieu[0], milieu[1], zc]), 15.0)
        if k == 2:
            p = milieu - fwd * 8.0 + lat_ok * 8.0
            p[2] = max(dr[2], 6.0) + 7.5
            return ("Vue aérienne", p, np.array([milieu[0], milieu[1], 2.0]), 15.0)
        p = tr - fwd * 7.5 + lat_ok * 2.4
        p[2] = tr[2] + 2.8
        cible = tr + fwd * ecart
        cible[2] = 4.5
        return ("Derrière le tracteur", p, cible, 20.0)

    def _plan(self, c):
        ph, t, tr, dr = c["phase"], c["t"], c["tractor"], c["drone"]
        if ph.startswith("FINAL_"):
            ph = "SWAP_" + ph[len("FINAL_"):]
        fwd, lat = c["fwd"], c["lat"]

        def monde(lx, ly, lz):
            p = tr + fwd * lx + lat * ly
            p[2] = tr[2] + lz
            return p

        agri = c["farmer"]
        seq = c["sequence"] or ""
        if agri is not None:
            h = self.cap
            perp = np.array([-h[1], h[0], 0.0])
            perp *= self._signe_interieur(agri, perp)
            h3 = np.array([h[0], h[1], 0.0])

        # Plans dédiés cabine (porte manipulée au bras + descente/montée sur les 3 marches)
        if ph in ("FAWN_RESCUE", "SWAP_EXCHANGING") and any(k in seq for k in ("porte cabine", "descente de cabine", "montée en cabine")):
            return "Cabine : porte et marchepied", monde(1.9, 3.8, 1.95), monde(-0.05, 0.75, 1.25), 22.0

        if ph == "TAKEOFF":
            milieu = 0.5 * (tr + dr)
            lat_ok = lat * self._signe_interieur(milieu, lat)
            p = milieu + lat_ok * 11.5
            p[2] = tr[2] + 2.4
            return "Décollage", p, np.array([milieu[0], milieu[1], 2.8]), 14.5

        if ph == "HEADLAND_TURN":
            nom, p, cible, f = self._suivi(c, c["t_phase"] + 16.0)
            return "Demi-tour", p, cible, f

        if ph in ("PRE_SCAN", "PATROL_PASS", "REJOIN"):
            return self._suivi(c, c["t_phase"])

        if ph == "FAWN_APPROACH" and c["fawn"] is not None:
            fz = self.sol(c["fawn"][0], c["fawn"][1])
            faon = np.array([c["fawn"][0], c["fawn"][1], fz])
            d = tr[:2] - faon[:2]
            d = d / (np.linalg.norm(d) + 1e-6)
            perp2 = np.array([-d[1], d[0], 0.0])
            perp2 *= self._signe_interieur(faon, perp2)
            p = faon + perp2 * 8.5 + np.array([d[0], d[1], 0.0]) * 2.5
            p[2] = fz + 4.8
            cible = 0.5 * (dr + faon + [0, 0, 0.4])
            return "Alerte faon", p, cible, 16.0

        if ph == "FAWN_RESCUE" and agri is not None:
            if any(k in seq for k in ("porte-caisse", "caisse de transport", "caisse sur le tracteur")):
                return "Porte-caisse arrière", monde(-4.6, 2.2, 1.85), monde(-2.15, -0.10, 0.95), 24.0
            if "mise en caisse" in seq or seq == "ramassage":
                return ("Gros plan mise en caisse", agri + perp * 2.8 - h3 * 0.5 + [0, 0, 1.15],
                        agri + h3 * 0.35 + [0, 0, 0.4], 28.0)
            if "relâcher" in seq or seq == "dépose":
                return ("Gros plan relâcher", agri + perp * 3.0 + [0, 0, 1.25],
                        agri + h3 * 0.4 + [0, 0, 0.5], 28.0)
            if "mise à l'abri" in seq:
                return ("Transport en caisse", agri + perp * 5.2 - h3 * 1.0 + [0, 0, 1.75],
                        agri + [0, 0, 1.1], 22.0)
            if "retour cabine" in seq:
                return ("Retour en cabine", agri - h3 * 5.5 + perp * 3.5 + [0, 0, 2.3],
                        agri + h3 * 1.8 + [0, 0, 1.25], 17.0)
            return ("Suivi de l'agriculteur", agri - h3 * 4.8 + perp * 2.6 + [0, 0, 2.2],
                    agri + h3 * 2.5 + [0, 0, 1.4], 20.0)

        if ph == "SWAP_EXCHANGING" and agri is not None:
            if any(k in seq for k in ("coffre", "prise batterie neuve", "dépôt batterie")):
                return "Coffre à batteries", monde(-4.1, 2.6, 1.85), monde(-1.95, 0.45, 1.05), 24.0
            if any(k in seq for k in ("montée", "descente", "bord", "retrait batterie", "pose batterie", "prise batterie usée")):
                return ("Changement de batterie", monde(-1.8, 4.3, 3.25),
                        monde(0.0, 0.35, c.get("pad_z", 2.368) - 0.10), 22.0)
            p = tr + lat * 6.8 - fwd * 2.6
            p[2] = self.sol(p[0], p[1]) + 2.6
            return "Pause batterie : l'agriculteur", p, 0.5 * (agri + tr) + [0, 0, 1.45], 18.0

        if ph in ("SWAP_SEARCH_PAD", "SWAP_ALIGN_PAD", "SWAP_DESCEND_PAD", "SWAP_TAKEOFF",
                  "FINAL_SEARCH_PAD", "SWAP_EXCHANGING"):
            pad = monde(-0.16, 0.0, c.get("pad_z", 2.368))
            dist = min(12.0, float(np.linalg.norm(dr - pad)))
            cible = 0.5 * (dr + pad)
            return ("Atterrissage sur le toit", monde(-4.0 - 0.35 * dist, 5.2 + 0.2 * dist, 3.2), cible,
                    18.0 if dist < 6.0 else 14.5)

        if ph == "LANDED":
            centre = monde(0.0, 0.0, 2.4)
            vers_c = self.CENTRE_PRAIRIE - centre[:2]
            a0 = math.atan2(vers_c[1], vers_c[0])
            a = a0 - 0.55 + 0.14 * min(t - c["t_phase"], 10.0)
            p = centre + np.array([12.0 * math.cos(a), 12.0 * math.sin(a), 0.0])
            p[2] = self.sol(p[0], p[1]) + 4.6 + 0.4 * min(t - c["t_phase"], 10.0)
            return "Plan final", p, centre, 18.0

        return self._suivi(c, c["t_phase"])

    # -- mise à jour -----------------------------------------------------------
    def mettre_a_jour(self, c, dt):
        """c : contexte de la mission (voir fauche_mission_isaac.py). Retourne le réglage de la caméra."""
        if c["phase"] != self.phase:
            self.phase = c["phase"]
            self.t_phase = c["t"]
        c["t_phase"] = self.t_phase

        if c["farmer"] is not None:
            if self.derniere_pos_agri is not None:
                d = (c["farmer"] - self.derniere_pos_agri)[:2]
                n = float(np.linalg.norm(d))
                if n > 0.004:
                    cap = 0.8 * self.cap + 0.2 * d / n
                    self.cap = cap / (np.linalg.norm(cap) + 1e-9)
            self.derniere_pos_agri = c["farmer"].copy()
        else:
            self.derniere_pos_agri = None

        nom, pos, cible, focale = self._plan(c)
        cible = np.array(cible, float)
        pos = self._degager_camera(pos, cible)

        coupe = False
        if self.pos is None:
            self.pos, self.cible, self.focale = pos, cible, focale
            self.plan, self.t_plan = nom, c["t"]
        else:
            if nom != self.plan:
                loin = float(np.linalg.norm(pos - self.pos)) > 14.0
                if loin and c["t"] - self.t_plan > 1.5:
                    coupe = True
                    self.pos, self.cible, self.focale = pos, cible, focale
                self.plan, self.t_plan = nom, c["t"]
            if not coupe:
                a_pos = 1.0 - math.exp(-dt / 0.55)
                a_cib = 1.0 - math.exp(-dt / 0.20)
                a_foc = 1.0 - math.exp(-dt / 0.55)
                cand_pos = self.pos + (pos - self.pos) * a_pos
                cand_cib = self.cible + (cible - self.cible) * a_cib
                if not self._vue_degagee(cand_pos, cand_cib, marge=1.8):
                    coupe = float(np.linalg.norm(pos - self.pos)) > 4.0
                    self.pos, self.cible, self.focale = pos, cible, focale
                else:
                    self.pos, self.cible = cand_pos, cand_cib
                    self.focale += (focale - self.focale) * a_foc

        return {"pos": self.pos.copy(), "quat": orientation_regard(self.pos, self.cible),
                "focale": float(self.focale), "coupe": coupe, "plan": self.plan}


# ==============================================================================
# 3. ENCODAGE (ffmpeg H.264 haute qualité si disponible, sinon OpenCV MPEG-4)
# ==============================================================================
class _Encodeur:
    def __init__(self, chemin: str, largeur: int, hauteur: int, fps: int, crf: int = 15, preset: str = "slow"):
        self.chemin, self.l, self.h, self.fps = chemin, largeur, hauteur, fps
        self.proc = None
        self.cv = None
        # File plafonnée à 24 images (~600 Mo max en 4K)
        self.file = queue.Queue(maxsize=24)
        self.methode = ""
        ffmpeg = self._ffmpeg()
        if ffmpeg:
            cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                   "-s", f"{largeur}x{hauteur}", "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264",
                   "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
                   "-movflags", "+frag_keyframe+empty_moov+default_base_moof", chemin]
            try:
                self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                self.methode = f"H.264 (ffmpeg {largeur}x{hauteur}, CRF {crf}, {preset})"
            except Exception:
                self.proc = None
        if self.proc is None:
            self._ouvrir_cv(chemin)
            self.methode = "MPEG-4 (OpenCV) - INSTALLEZ imageio-ffmpeg pour une 4K nette !"
        self.fil = threading.Thread(target=self._boucle, daemon=True)
        self.fil.start()

    @staticmethod
    def _ffmpeg():
        try:
            import imageio_ffmpeg
            return imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            return shutil.which("ffmpeg")

    def _ouvrir_cv(self, chemin):
        self.cv = cv2.VideoWriter(chemin, cv2.VideoWriter_fourcc(*"mp4v"), self.fps, (self.l, self.h))
        if not self.cv.isOpened():
            raise RuntimeError(f"Impossible de créer la vidéo {chemin}")

    def _boucle(self):
        while True:
            image = self.file.get()
            if image is None:
                break
            try:
                if self.proc is not None:
                    self.proc.stdin.write(image.tobytes())
                else:
                    self.cv.write(image)
            except Exception:
                if self.proc is not None:
                    self.proc = None
                    self._ouvrir_cv(self.chemin.replace(".mp4", "_secours.mp4"))
                    self.cv.write(image)

    def ecrire(self, image: np.ndarray):
        self.file.put(image)

    def fermer(self):
        self.file.put(None)
        self.fil.join(timeout=600)
        if self.proc is not None:
            try:
                self.proc.stdin.close()
                self.proc.wait(timeout=180)
            except Exception:
                pass
        if self.cv is not None:
            self.cv.release()


# ==============================================================================
# 4. MONTAGE (1080p ou 4K natif)
# ==============================================================================
PHASES_FR = {
    "TAKEOFF": "Décollage du drone",
    "PRE_SCAN": "Balayage de sécurité en début de bande",
    "PATROL_PASS": "Fauche : le drone ouvre la route",
    "FAWN_APPROACH": "Faon détecté : arrêt du tracteur",
    "FAWN_RESCUE": "Sauvetage du faon",
    "REJOIN": "Le drone reprend sa place devant le tracteur",
    "HEADLAND_TURN": "Demi-tour en bout de champ",
    "SWAP_SEARCH_PAD": "Batterie : retour vers la base ArUco 0",
    "SWAP_ALIGN_PAD": "Batterie : alignement sur la base",
    "SWAP_DESCEND_PAD": "Batterie : descente sur le toit",
    "SWAP_EXCHANGING": "Changement de la batterie",
    "FINAL_ALIGN_PAD": "Fin de fauche : alignement sur la base",
    "FINAL_DESCEND_PAD": "Fin de fauche : descente sur le toit",
    "SWAP_TAKEOFF": "Redécollage après la pause",
    "FINAL_SEARCH_PAD": "Fin de fauche : atterrissage final",
    "LANDED": "Mission terminée",
}

CHAMP = (-17.0, 25.0, -14.0, 22.0)          # x0, x1, y0, y1 affichés sur le plan
PARCELLE = (-13.0, 21.0, -12.2, 20.2)       # zone fauchée
FOND = (28, 24, 22)


def _zone(canvas, z):
    x, y, w, h = z
    return canvas[y:y + h, x:x + w]


def _ajuster(img, w, h):
    """Copie directe si 1:1, sinon redimensionnement haute qualité avec bandes sombres."""
    if img is None:
        return np.full((h, w, 3), FOND, np.uint8)
    if img.shape[1] == w and img.shape[0] == h:
        return img
    sortie = np.full((h, w, 3), FOND, np.uint8)
    s = min(w / img.shape[1], h / img.shape[0])
    nw, nh = max(1, int(img.shape[1] * s)), max(1, int(img.shape[0] * s))
    interp = cv2.INTER_AREA if s < 1.0 else cv2.INTER_LANCZOS4
    petit = cv2.resize(img, (nw, nh), interpolation=interp)
    ox, oy = (w - nw) // 2, (h - nh) // 2
    sortie[oy:oy + nh, ox:ox + nw] = petit
    return sortie


def _bgr(rgba):
    if rgba is None or getattr(rgba, "size", 0) == 0:
        return None
    img = np.asarray(rgba)[:, :, :3]
    if img.dtype != np.uint8:
        img = np.clip(img * (255.0 if img.max() <= 1.0 else 1.0), 0, 255).astype(np.uint8)
    return cv2.cvtColor(np.ascontiguousarray(img), cv2.COLOR_RGB2BGR)


class EnregistreurVideo:
    def __init__(self, chemin: str, fps: int = 30, echelle: int = 2, crf: int = 15, preset: str = "slow"):
        os.makedirs(os.path.dirname(os.path.abspath(chemin)), exist_ok=True)
        self.chemin, self.fps = chemin, fps
        self.s = max(1, int(echelle))
        s = self.s

        self.L, self.H = 1920 * s, 1080 * s
        self.Z_PRINCIPAL = (0, 0, 1440 * s, 810 * s)
        self.Z_ARRIERE = (1440 * s, 0, 480 * s, 270 * s)
        self.Z_NADIR = (1440 * s, 270 * s, 480 * s, 360 * s)
        self.Z_CARTE = (1440 * s, 630 * s, 480 * s, 450 * s)
        self.Z_BANDEAU = (0, 810 * s, 1440 * s, 270 * s)

        self.enc = _Encodeur(chemin, self.L, self.H, fps, crf=crf, preset=preset)
        self.t0 = None
        self.prochain = None
        self.t_horloge_courant = 0.0
        self.derniere_principale = None
        self.precedente = None
        self.fondu_debut = None
        self.evenements = []
        self.trace_drone = deque(maxlen=110)
        self.dernier_tracteur = None
        self.nb_images = 0

        # plan du champ mis à l'échelle
        self.e = 10.8 * s
        self.cw, self.ch = int((CHAMP[1] - CHAMP[0]) * self.e), int((CHAMP[3] - CHAMP[2]) * self.e)
        self.fauche = np.zeros((self.ch, self.cw), np.uint8)
        self.fond_carte = np.full((self.ch, self.cw, 3), (46, 88, 52), np.uint8)
        p = self._px((PARCELLE[0], PARCELLE[3])), self._px((PARCELLE[1], PARCELLE[2]))
        cv2.rectangle(self.fond_carte, p[0], p[1], (210, 210, 210), s, cv2.LINE_AA)
        print(f"[VIDÉO] Enregistrement dans {chemin} - {self.enc.methode}")

    # -- utilitaires -----------------------------------------------------------
    def _px(self, xy):
        return (int((xy[0] - CHAMP[0]) * self.e), int((CHAMP[3] - xy[1]) * self.e))

    def evenement(self, texte: str):
        t = self.t_horloge_courant
        texte = texte.strip().replace("->", "→")
        if texte.startswith("["):
            fin = texte.find("]")
            if fin > 0:
                tag = texte[1:fin].capitalize()
                texte = tag + (" · " + texte[fin + 1:].strip() if texte[fin + 1:].strip() else "")
        if texte:
            self.evenements.append((t, texte))

    @staticmethod
    def _horloge(t):
        sec = max(0, int(t))
        h, rem = divmod(sec, 3600)
        m, s = divmod(rem, 60)
        return f"{h:02d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"

    # -- éléments --------------------------------------------------------------
    def _carte(self, etat):
        s = self.s
        carte = self.fond_carte.copy()
        tx, ty, yaw = etat["tracteur"]
        if etat["fauche_en_cours"]:
            if self.dernier_tracteur is not None:
                cv2.line(self.fauche, self._px(self.dernier_tracteur), self._px((tx, ty)), 255, int(8.0 * self.e))
            self.dernier_tracteur = (tx, ty)
        else:
            self.dernier_tracteur = None
        carte[self.fauche > 0] = (112, 176, 128)

        c, sn = math.cos(yaw), math.sin(yaw)

        def loc(lx, ly):
            return self._px((tx + lx * c - ly * sn, ty + lx * sn + ly * c))

        cv2.line(carte, loc(3.3, -4.0), loc(3.3, 4.0), (255, 255, 255), s, cv2.LINE_AA)
        cv2.fillConvexPoly(carte, np.array([loc(-2.2, -1.1), loc(2.2, -1.1), loc(2.2, 1.1), loc(-2.2, 1.1)], np.int32),
                           (50, 70, 225), cv2.LINE_AA)
        cv2.line(carte, loc(0.0, 0.0), loc(2.2, 0.0), (255, 255, 255), 2 * s, cv2.LINE_AA)

        for x, y, sauve in etat["faons"]:
            cv2.circle(carte, self._px((x, y)), 6 * s, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(carte, self._px((x, y)), 4 * s, (90, 215, 90) if sauve else (0, 150, 255), -1, cv2.LINE_AA)

        dx, dy, _ = etat["drone"]
        self.trace_drone.append(self._px((dx, dy)))
        if len(self.trace_drone) > 1:
            cv2.polylines(carte, [np.array(self.trace_drone, np.int32)], False, (255, 220, 90), s, cv2.LINE_AA)
        cv2.circle(carte, self._px((dx, dy)), 6 * s, (255, 220, 90), -1, cv2.LINE_AA)
        cv2.circle(carte, self._px((dx, dy)), 8 * s, (20, 20, 20), s, cv2.LINE_AA)
        if etat["agriculteur"] is not None:
            cv2.circle(carte, self._px(etat["agriculteur"][:2]), 4 * s, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(carte, self._px(etat["agriculteur"][:2]), 6 * s, (30, 30, 30), s, cv2.LINE_AA)
        if etat["phase"] in ("FAWN_APPROACH", "FAWN_RESCUE") and etat["alerte"] is not None:
            rad = int((16 + 4 * math.sin(6 * etat["t"])) * s)
            cv2.circle(carte, self._px(etat["alerte"]), rad, (60, 60, 255), 2 * s, cv2.LINE_AA)
        return carte

    def _bandeau(self, zone, etat, plan):
        s = self.s
        zone[:] = FOND
        t_sim = max(0.0, etat["t"] - self.t0)
        t_reel = float(etat.get("temps_reel", t_sim))
        t_fauche = float(etat.get("temps_fauche_reel", t_reel))
        batt = float(np.clip(etat["batterie"], 0.0, 100.0))
        couleur_b = (80, 200, 90) if batt > 40 else (40, 190, 240) if batt > 22 else (60, 60, 235)

        cv2.rectangle(zone, (24 * s, 128 * s), (324 * s, 156 * s), (60, 56, 52), -1)
        cv2.rectangle(zone, (24 * s, 128 * s), (24 * s + int(300 * s * batt / 100.0), 156 * s), couleur_b, -1)
        cv2.rectangle(zone, (24 * s, 128 * s), (324 * s, 156 * s), (200, 200, 200), s)
        cv2.line(zone, (24 * s + int(300 * s * 0.22), 124 * s), (24 * s + int(300 * s * 0.22), 160 * s),
                 (60, 60, 235), 2 * s)

        textes = [
            (PHASES_FR.get(etat["phase"], etat["phase"]), (24 * s, 18 * s), 30 * s, (255, 255, 255), True),
            (f"Caméra : {plan}", (24 * s, 58 * s), 19 * s, (190, 190, 190), False),
            (f"Mission : {self._horloge(t_reel)}  |  Fauche : {self._horloge(t_fauche)}",
             (24 * s, 88 * s), 21 * s, (230, 230, 230), False),
            (f"Batterie {batt:.0f} %", (336 * s, 128 * s), 22 * s, couleur_b, True),
            (f"Faons à l'abri   {etat['sauves']} / {etat['total_faons']}", (24 * s, 174 * s), 24 * s, (120, 220, 255), True),
            (f"Champ fauché   {etat['fauche_pct']:.0f} %", (24 * s, 214 * s), 24 * s, (150, 235, 160), True),
            ("Journal de mission", (600 * s, 14 * s), 20 * s, (170, 170, 170), True),
        ]
        derniers = self.evenements[-7:]
        for i, (te, texte) in enumerate(derniers):
            neuf = i == len(derniers) - 1
            ligne = _tronquer(f"{self._horloge(te)}  {texte}", 810 * s, 20 * s, neuf)
            textes.append((ligne, (600 * s, (44 + 31 * i) * s), 20 * s, (255, 255, 255) if neuf else (170, 170, 170), neuf))
        ecrire(zone, textes)
        cv2.line(zone, (580 * s, 12 * s), (580 * s, 258 * s), (80, 80, 80), s)

    def _composer(self, principal, rear, nadir, etat, plan):
        s = self.s
        canvas = np.full((self.H, self.L, 3), FOND, np.uint8)
        _zone(canvas, self.Z_PRINCIPAL)[:] = _ajuster(principal, self.Z_PRINCIPAL[2], self.Z_PRINCIPAL[3])
        _zone(canvas, self.Z_ARRIERE)[:] = _ajuster(rear, self.Z_ARRIERE[2], self.Z_ARRIERE[3])
        _zone(canvas, self.Z_NADIR)[:] = _ajuster(nadir, self.Z_NADIR[2], self.Z_NADIR[3])

        carte_zone = _zone(canvas, self.Z_CARTE)
        carte_zone[:] = FOND
        carte_zone[44 * s:44 * s + self.ch, 13 * s:13 * s + self.cw] = self._carte(etat)

        for z in (self.Z_PRINCIPAL, self.Z_ARRIERE, self.Z_NADIR, self.Z_CARTE):
            x, y, w, h = z
            cv2.rectangle(canvas, (x, y), (x + w - 1, y + h - 1), (90, 90, 90), s)

        ecrire(_zone(canvas, (0, 0, 560 * s, 44 * s)), [("Caméra : " + plan, (14 * s, 8 * s), 22 * s, (255, 255, 255), True)])
        for (zx, zy, zw, zh), titre in ((self.Z_ARRIERE, "CAMÉRA ARRIÈRE · suivi ArUco ID 1"),
                                        (self.Z_NADIR, "CAMÉRA NADIR · YOLO + LiDAR 360°")):
            bande = canvas[zy + zh - 28 * s:zy + zh - s, zx + s:zx + zw - s]
            bande[:] = (bande * 0.25).astype(np.uint8)
            ecrire(bande, [(titre, (8 * s, 3 * s), 16 * s, (255, 255, 255), True)])
        ecrire(carte_zone[0:42 * s, :], [("PLAN DU CHAMP (positions réelles)", (12 * s, 8 * s), 18 * s, (255, 255, 255), True)])
        ecrire(carte_zone[44 * s + self.ch - 24 * s:44 * s + self.ch - 2 * s, 13 * s:13 * s + self.cw],
               [("▲ drone   ■ tracteur   ● faon / à l'abri", (6 * s, 0), 16 * s, (255, 255, 255), False)])
        self._bandeau(_zone(canvas, self.Z_BANDEAU), etat, plan)
        return canvas

    # -- interface -------------------------------------------------------------
    def image(self, t, principal_rgba, rear_bgr, nadir_bgr, etat, plan_info) -> bool:
        """Appelé à chaque image de simulation ; écrit une image vidéo si c'est le moment."""
        if self.t0 is None:
            self.t0 = t
            self.prochain = t
        self.t_horloge_courant = float(etat.get("temps_reel", max(0.0, t - self.t0)))
        if t + 1e-9 < self.prochain:
            return False

        principal = _bgr(principal_rgba)
        if principal is None:
            principal = self.derniere_principale
        if principal is not None:
            if plan_info["coupe"] and self.derniere_principale is not None:
                self.precedente = self.derniere_principale
                self.fondu_debut = t
            self.derniere_principale = principal.copy()
            if self.fondu_debut is not None:
                a = (t - self.fondu_debut) / 0.6
                if a >= 1.0 or self.precedente is None:
                    self.fondu_debut = None
                else:
                    principal = cv2.addWeighted(self.precedente, 1.0 - a, principal, a, 0.0)

        etat = dict(etat, t=t)
        canvas = self._composer(principal, rear_bgr, nadir_bgr, etat, plan_info["plan"])
        n = 0
        while t + 1e-9 >= self.prochain and n < 3:
            self.enc.ecrire(canvas)
            self.prochain += 1.0 / self.fps
            self.nb_images += 1
            n += 1
        if t > self.prochain + 0.5:
            self.prochain = t
        return True

    def duree(self):
        return self.nb_images / self.fps

    def fermer(self):
        if self.enc is not None:
            self.enc.fermer()
            print(f"[VIDÉO] Terminée : {self.chemin} ({self.duree():.0f} s, {self.nb_images} images)")
            self.enc = None