"""Pièces imprimables de la version 10 pouces fermée.

Produit, pour chaque pièce :
  - docs/assets/models/imp_<nom>.glb : la pièce à sa place sur le site (unités du site) ;
  - impression/<nom>.stl            : la pièce en millimètres, posée dans son sens d'impression.

Le dessin reprend exactement le profil de la coque du site (docs/app.js : bodyKeys, sections
octogonales aux coins arrondis, nez arrondi). Ici, les pièces deviennent de vrais solides :
parois de 1,6 mm, coque ouverte en deux au niveau des bras, lèvre d'emboîtement, bossages pour
inserts M3, encoches des bras avec passe-bras en TPU, hublots en polycarbonate tenus par bague.

    python pieces_imprimables.py
"""
import os
import numpy as np
import trimesh
import manifold3d as mf

ICI = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(ICI, "docs", "assets", "models")
IMPR = os.path.join(ICI, "impression")
MM = 1 / 0.0066           # millimètres par unité du site
U = 0.0066                # unités du site par millimètre

# ------------------------------------------------------------------ cotes (10 pouces, docs/app.js)
BELLY, DECK, ARM_TOP = -0.019, 0.23, 0.043
SHB = BELLY - 0.028       # fond de la coque
ROOF = 0.44
# radiateur du toit : semelle 60,6 x 63,6 mm (ailettes au centre, rebords de 6 mm sur les côtés pour les vis)
RAD_VIS = [(sx * 0.181, sz * 0.17) for sx in (-1, 1) for sz in (-1, 1)]
LIDAR_Z = -0.42
PAROI = 1.6 * U
Y_JOINT = 0.0255          # plan de joint capot / fond : à mi-épaisseur des bras
BAT_Y = BELLY - 0.006 - 0.057
PACK_H = 0.292

BODY = [
    dict(z=-0.92, W=0.19, T=0.3, B=SHB),
    dict(z=-0.84, W=0.25, T=ROOF, B=SHB),
    dict(z=-0.6, W=0.27, T=ROOF, B=SHB),
    dict(z=0.25, W=0.27, T=ROOF, B=SHB),
    dict(z=0.55, W=0.23, T=0.33, B=SHB),
    dict(z=0.76, W=0.17, T=0.27, B=SHB),
    dict(z=0.84, W=0.11, T=0.2, B=BELLY - 0.008, uh=0.08),
]
BODY_OPT = dict(rayon=0.03, nez=0.12, queue=0.04, fNez=0.35, fQueue=0.88)

# verrou de cassette : languette (dans la cassette) et gâche (sous la queue de la coque)
CAS_ARRIERE = -0.865          # face arrière de la cassette (allongée de 12 mm pour loger le verrou)
VERROU_Z = -0.7735            # axe de la languette, cassette en place
GACHE_VIS = [(-0.033, -0.797), (0.033, -0.797)]

# caméra arrière : objectif et axe (repère du site), d'après rearGroup et l'inclinaison de 24°
CAM_AR_LENTILLE = np.array([0.0, 0.0847, -0.834])
CAM_AR_AXE = np.array([0.0, -np.cos(np.pi / 2 - 0.42), -np.sin(np.pi / 2 - 0.42)])  # (0 ; -0,408 ; -0,913)


# ------------------------------------------------------------------ profil (même calcul que le site)
def pchip(keys, nom):
    zs = np.array([k["z"] for k in keys])
    v = np.array([k.get(nom, None) for k in keys], dtype=object)
    if v[0] is None:
        return None
    v = v.astype(float)
    d = np.diff(v) / np.diff(zs)
    m = np.zeros_like(v)
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(v) - 1):
        m[i] = 0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i])

    def f(z):
        z = min(zs[-1], max(zs[0], z))
        i = min(len(zs) - 2, max(0, np.searchsorted(zs, z) - 1))
        h = zs[i + 1] - zs[i]
        t = (z - zs[i]) / h
        return ((2 * t**3 - 3 * t * t + 1) * v[i] + (t**3 - 2 * t * t + t) * h * m[i]
                + (-2 * t**3 + 3 * t * t) * v[i + 1] + (t**3 - t * t) * h * m[i + 1])
    return f


def key_at(keys, z):
    out = {}
    for n in ("W", "T", "B", "ct", "cb", "uh"):
        f = pchip(keys, n)
        if f is not None:
            out[n] = f(z)
    return out


def sect(k):
    ct, cb, uh = k.get("ct", 0.05), k.get("cb", 0.035), k.get("uh", 0.1)
    W, T, B = k["W"], k["T"], k["B"]
    ys = T - uh
    return [(W - cb, B), (W, B + cb), (W, ys), (W - ct, T), (-(W - ct), T), (-W, ys), (-W, B + cb), (-(W - cb), B)]


def round_sect(k, rayon=0.03, pas=5):
    P = sect(k)
    out = []
    for i in range(len(P)):
        a, v, b = np.array(P[i - 1]), np.array(P[i]), np.array(P[(i + 1) % len(P)])
        la, lb = np.linalg.norm(a - v), np.linalg.norm(b - v)
        r = min(rayon, la * 0.45, lb * 0.45)
        p0 = v + (a - v) * r / la
        p2 = v + (b - v) * r / lb
        for j in range(pas + 1):
            t = j / pas
            out.append((1 - t) ** 2 * p0 + 2 * (1 - t) * t * v + t * t * p2)
    return np.array(out)


def section_at(keys, z, o):
    z0, z1 = keys[0]["z"], keys[-1]["z"]
    k = key_at(keys, z)
    poly = round_sect(k, o["rayon"])

    def arrondi(d, fmin):
        return 1 if d >= 1 else fmin + (1 - fmin) * np.sqrt(max(0, 1 - (1 - d) ** 2))
    f = min(arrondi((z1 - z) / o["nez"], o.get("fNez", 0.35)), arrondi((z - z0) / o["queue"], o.get("fQueue", 0.88)))
    if f < 1:
        cx = poly[:, 0].mean()
        cy = (k["T"] + k["B"]) / 2 + (k["T"] - k["B"]) * 0.1
        poly = np.c_[cx + (poly[:, 0] - cx) * f, cy + (poly[:, 1] - cy) * f]
    return poly


def inset(poly, d):
    """décale vers l'intérieur un polygone convexe (sens trigonométrique)"""
    n = len(poly)
    out = []
    for i in range(n):
        a, v, b = poly[i - 1], poly[i], poly[(i + 1) % n]
        e1, e2 = v - a, b - v
        n1 = np.array([-e1[1], e1[0]]) / (np.linalg.norm(e1) + 1e-12)
        n2 = np.array([-e2[1], e2[0]]) / (np.linalg.norm(e2) + 1e-12)
        nb = n1 + n2
        nb /= np.linalg.norm(nb) + 1e-12
        cosh = max(0.3, np.dot(nb, n1))
        out.append(v + nb * d / cosh)
    return np.array(out)


def loft(keys, o, retrait=0.0, z0=None, z1=None, stations=110):
    """solide fermé : sections le long de z (resserrées aux bouts), décalées de `retrait` vers l'intérieur"""
    z0 = keys[0]["z"] if z0 is None else z0
    z1 = keys[-1]["z"] if z1 is None else z1
    anneaux = []
    for i in range(stations + 1):
        t = i / stations
        z = z0 + (z1 - z0) * (0.5 - 0.5 * np.cos(np.pi * t))
        p = section_at(keys, z, o)
        if retrait:
            p = inset(p, retrait)
        anneaux.append(np.c_[p, np.full(len(p), z)])
    n = len(anneaux[0])
    V = np.vstack(anneaux)
    F = []
    for i in range(stations):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            c, d = (i + 1) * n + j, (i + 1) * n + (j + 1) % n
            F += [[a, d, b], [a, c, d]]
    c0 = len(V)
    c1 = c0 + 1
    V = np.vstack([V, anneaux[0].mean(0), anneaux[-1].mean(0)])
    for j in range(n):
        F.append([c0, (j + 1) % n, j])
        F.append([c1, stations * n + j, stations * n + (j + 1) % n])
    m = trimesh.Trimesh(V, np.array(F), process=True)
    trimesh.repair.fix_winding(m)
    if m.volume < 0:
        m.invert()
    return vers_mf(m)


# ------------------------------------------------------------------ outils manifold
def vers_mf(m):
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))


def vers_tm(s):
    mesh = s.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=True)


def boite(c, taille, rot_y=0.0):
    b = mf.Manifold.cube(list(taille), center=True)
    if rot_y:
        b = b.rotate([0, np.degrees(rot_y), 0])
    return b.translate(list(c))


def cyl(c, r, h, axe="y", seg=48):
    """cylindre centré en c, d'axe x, y ou z"""
    s = mf.Manifold.cylinder(h, r, r, seg, center=True)  # axe z
    if axe == "y":
        s = s.rotate([90, 0, 0])
    elif axe == "x":
        s = s.rotate([0, 90, 0])
    return s.translate(list(c))


def cyl_axe(c, r, h, axe, seg=48):
    """cylindre centré en c, le long d'un vecteur quelconque"""
    s = mf.Manifold.cylinder(h, r, r, seg, center=True)
    a = np.asarray(axe, float) / np.linalg.norm(axe)
    z = np.array([0, 0, 1.0])
    v = np.cross(z, a)
    if np.linalg.norm(v) < 1e-9:
        R = np.eye(3) if a[2] > 0 else np.diag([1, -1, -1])
    else:
        ang = np.arccos(np.clip(np.dot(z, a), -1, 1))
        R = trimesh.transformations.rotation_matrix(ang, v)[:3, :3]
    M = np.c_[R, np.asarray(c)]
    return s.transform(M.tolist())


def demi_espace(normale, point, cote=+1, taille=6.0):
    """grand cube qui occupe le côté `cote` du plan (normale, point)"""
    n = np.asarray(normale, float) / np.linalg.norm(normale)
    z = np.array([0, 0, 1.0])
    v = np.cross(z, n)
    if np.linalg.norm(v) < 1e-9:
        R = np.eye(3) if n[2] > 0 else np.diag([1.0, -1, -1])
    else:
        R = trimesh.transformations.rotation_matrix(np.arccos(np.clip(np.dot(z, n), -1, 1)), v)[:3, :3]
    centre = np.asarray(point, float) + n * cote * taille / 2
    return mf.Manifold.cube([taille, taille, taille], center=True).transform(np.c_[R, centre].tolist())


# ------------------------------------------------------------------ éléments communs
def bras():
    """les 4 bras (mesurés sur le modèle du châssis) : axe, largeur, hauteur"""
    out = []
    for sx in (1, -1):
        for sz in (1, -1):
            p0 = np.array([0.3 * sx, 0.3825 * sz])
            d = np.array([0.759 * sx, 0.651 * sz])
            out.append((p0, d))
    return out


# section réelle des bras (relevée par lancer de rayons sur le modèle du châssis) : 108 mm de large, y 0,001..0,043,
# et les 3 fils moteur posés à plat sur le dessus (jusqu'à y 0,055) : l'ouverture prend les deux
OUV_U = 0.057                 # demi-largeur de l'ouverture (bras 0,054 + jeu)
OUV_Y0, OUV_Y1 = -0.002, 0.061
TPU = 0.012                   # épaisseur du passe-bras (1,8 mm)


def _prisme(p0, d, t0, t1, du, y0, y1):
    """prisme rectangulaire le long du bras, de t0 à t1, demi-largeur du, hauteur y0..y1"""
    b = mf.Manifold.cube([2 * du, y1 - y0, t1 - t0], center=True)
    b = b.rotate([0, np.degrees(np.arctan2(d[0], d[1])), 0])
    c = np.array([p0[0], (y0 + y1) / 2, p0[1]]) + np.array([d[0], 0, d[1]]) * (t0 + t1) / 2
    return b.translate(list(c))


def traversee(p0, d):
    """point où l'axe du bras coupe la face extérieure de la coque, et normale sortante de la paroi à cet endroit"""
    t = 0.0
    while t < 1.0:
        x, z = p0 + d * t
        if abs(x) >= key_at(BODY, z)["W"]:
            break
        t += 0.0005
    x, z = p0 + d * t
    dw = (key_at(BODY, z + 0.005)["W"] - key_at(BODY, z - 0.005)["W"]) / 0.01
    n = np.array([np.sign(x), 0.0, -np.sign(x) * dw])
    return t, np.array([x, (OUV_Y0 + OUV_Y1) / 2, z]), n / np.linalg.norm(n)


def encoches_bras():
    """trou dans la paroi pour chaque bras : la section extérieure du passe-bras, juste autour de la traversée"""
    vol = None
    for p0, d in bras():
        t, _, _ = traversee(p0, d)
        b = _prisme(p0, d, t - 0.08, t + 0.08, OUV_U + TPU, OUV_Y0 - TPU, OUV_Y1 + TPU)
        vol = b if vol is None else vol + b
    return vol


def passe_bras():
    """passe-bras TPU : manchon autour du bras et des fils, avec une collerette de chaque côté de la paroi,
    à plat contre elle (la paroi se loge dans la gorge entre les deux collerettes)"""
    pieces = []
    for p0, d in bras():
        t, P, nw = traversee(p0, d)
        manchon = _prisme(p0, d, t - 0.035, t + 0.035, OUV_U + TPU, OUV_Y0 - TPU, OUV_Y1 + TPU)
        empreinte = _prisme(p0, d, t - 0.4, t + 0.4, OUV_U + TPU + 0.028, OUV_Y0 - TPU - 0.022, OUV_Y1 + TPU + 0.022)
        dehors = (demi_espace(nw, P, +1) ^ demi_espace(nw, P + nw * TPU, -1)) ^ empreinte
        dedans = (demi_espace(nw, P - nw * (PAROI + TPU), +1) ^ demi_espace(nw, P - nw * PAROI, -1)) ^ empreinte
        trou = _prisme(p0, d, t - 0.5, t + 0.5, OUV_U, OUV_Y0, OUV_Y1)
        pieces.append((manchon + dehors + dedans) - trou)
    return pieces


# ------------------------------------------------------------------ hublots
def hublot(centre, normale, r_trou, r_disque, r_bague, ep_disque=2.0 * U):
    """trou + logement du disque dans la paroi ; disque PC ; bague vissée (3 vis M2)"""
    n = np.asarray(normale, float) / np.linalg.norm(normale)
    c = np.asarray(centre, float)
    trou = cyl_axe(c, r_trou, 0.2, n)
    logement = cyl_axe(c + n * (ep_disque / 2 - 0.0005), r_disque + 0.3 * U, ep_disque + 0.001, n)
    disque = cyl_axe(c + n * (ep_disque / 2 - 0.0005), r_disque, ep_disque, n, seg=64)
    bague = cyl_axe(c + n * (ep_disque + 0.006), r_bague, 0.012, n, seg=64) - cyl_axe(c + n * (ep_disque + 0.006), r_trou + 0.002, 0.02, n)
    # trois vis M2
    e1 = np.cross(n, [0, 1, 0] if abs(n[1]) < 0.9 else [1, 0, 0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    vis_trous, vis = None, []
    for k in range(3):
        a = 2 * np.pi * k / 3 + np.pi / 2
        p = c + (e1 * np.cos(a) + e2 * np.sin(a)) * (r_disque + r_bague) / 2
        t = cyl_axe(p, 1.1 * U, 0.06, n, seg=16)
        vis_trous = t if vis_trous is None else vis_trous + t
        vis.append(cyl_axe(p + n * (ep_disque + 0.014), 1.9 * U, 1.4 * U, n, seg=16))
    bague = bague - vis_trous
    return trou + logement, vis_trous, disque, bague, vis


# ------------------------------------------------------------------ coque
def coque():
    ext = loft(BODY, BODY_OPT)
    inte = loft(BODY, BODY_OPT, retrait=PAROI, z0=BODY[0]["z"] + PAROI, z1=BODY[-1]["z"] - PAROI)
    peau = ext - inte

    # facette arrière perpendiculaire à l'axe de la caméra arrière, hublot au centre
    P = CAM_AR_LENTILLE + CAM_AR_AXE * 0.03
    peau = peau.trim_by_plane(list(-CAM_AR_AXE), float(np.dot(-CAM_AR_AXE, P)))
    # paroi de la facette (la coupe a laissé la coque ouverte) : plaque épaisse dans le plan
    facette = (ext ^ demi_espace(CAM_AR_AXE, P, cote=-1)) ^ demi_espace(CAM_AR_AXE, P - CAM_AR_AXE * PAROI, cote=+1)
    peau = peau + facette

    # bossages pour inserts M3 (capot) et vis (fond)
    pos_bossages = []
    for z in (-0.62, -0.05, 0.6):
        w = key_at(BODY, z)["W"]
        for sx in (1, -1):
            pos_bossages.append((sx * (w - 0.034), z))
    bossages = None
    for x, z in pos_bossages:
        b = cyl((x, (SHB + Y_JOINT + 0.06) / 2, z), 4.2 * U, Y_JOINT + 0.06 - SHB)
        bossages = b if bossages is None else bossages + b
    bossages = bossages ^ ext  # rognés par l'extérieur de la coque
    # pions qui portent la plaque du bas (vis M3 par-dessous dans les entretoises du châssis)
    PIONS = [(sx * 0.1, z) for sx in (-1, 1) for z in (-0.2, 0.2)]
    for x, z in PIONS:
        bossages = bossages + cyl((x, (SHB + BELLY) / 2, z), 4.0 * U, BELLY - SHB)
    # bossages des inserts M3 des rails, sur le fond
    RAILS = [(x, z) for x in (-0.18, 0.18) for z in (-0.655, -0.255, 0.145)]
    for x, z in RAILS:
        bossages = bossages + cyl((x, SHB + 0.02, z), 3.6 * U, 0.04)
    # bossages des vis du menton
    MENTON_VIS = [(sx * 0.125, z) for sx in (-1, 1) for z in (0.31, 0.63)]
    for x, z in MENTON_VIS:
        bossages = bossages + cyl((x, SHB + 0.02, z), 3.6 * U, 0.04)
    # bossages de la gâche du verrou de cassette (2 vis M2 auto-taraudeuses), sous la queue
    for x, z in GACHE_VIS:
        bossages = bossages + (cyl((x, SHB + 0.02, z), 1.9 * U, 0.04) ^ ext)
    # bossages des inserts M3 du radiateur, sous le toit (trous borgnes : rien ne traverse la coque)
    for x, z in RAD_VIS:
        bossages = bossages + (cyl((x, ROOF - 0.022, z), 3.8 * U, 0.044) ^ ext)
    peau = peau + bossages

    # lèvre d'emboîtement (sur le fond, entre dans le capot)
    levre = (loft(BODY, BODY_OPT, retrait=PAROI + 0.3 * U) - loft(BODY, BODY_OPT, retrait=PAROI + 1.5 * U))
    levre = levre ^ boite((0, Y_JOINT + 0.01, 0), (2, 0.02, 2))
    levre = levre ^ demi_espace(CAM_AR_AXE, P - CAM_AR_AXE * 0.09, cote=-1)

    # ouvertures
    trous = encoches_bras()
    trous += boite((0, ROOF - 0.02, 0.0), (0.26, 0.08, 0.34))                       # radiateur
    trous += cyl((0.13, ROOF - 0.02, LIDAR_Z + 0.11), 6.1 * U, 0.1)                  # presse-étoupe M12 du LiDAR
    for k in range(3):                                                               # vis du socle LiDAR
        a = 2 * np.pi * k / 3
        trous += cyl((0.075 * np.cos(a), ROOF - 0.02, LIDAR_Z + 0.075 * np.sin(a)), 1.7 * U, 0.1, seg=16)
    # (l'antenne LoRa est à l'intérieur : l'ASA laisse passer le 868 MHz, un trou de moins dans la coque)
    trous += boite((0, SHB, 0.47), (0.2, 0.05, 0.36))                                # ouverture du menton
    for x, z in pos_bossages:                                                        # inserts (haut) / vis (bas)
        trous += cyl((x, Y_JOINT + 0.025, z), 2.0 * U, 0.05, seg=20)
        trous += cyl((x, (SHB + Y_JOINT) / 2, z), 1.7 * U, Y_JOINT - SHB + 0.01, seg=20)
        trous += cyl((x, SHB + 0.01, z), 3.1 * U, 0.024, seg=20)
    for x, z in RAILS + MENTON_VIS:                                                  # inserts M3 (par-dessous)
        trous += cyl((x, SHB + 0.015, z), 2.0 * U, 0.03, seg=16)
    for x, z in GACHE_VIS:                                                           # avant-trous M2 de la gâche
        trous += cyl((x, SHB + 0.015, z), 0.8 * U, 0.03, seg=12)
    for x, z in RAD_VIS:                                                             # inserts M3 du radiateur, posés par le dessus
        trous += cyl((x, ROOF - 0.0185, z), 2.0 * U, 0.039, seg=16)
    for x, z in PIONS:                                                               # vis M3 des pions
        trous += cyl((x, (SHB + BELLY) / 2, z), 1.7 * U, 0.1, seg=16)
        trous += cyl((x, SHB + 0.01, z), 3.1 * U, 0.024, seg=16)
    h_trou, h_vis, h_disque, h_bague, h_tetes = hublot(P, -CAM_AR_AXE, 9 * U, 11.5 * U, 15 * U)
    trous += h_trou + h_vis
    peau = peau - trous

    # découpe capot / fond : plan de joint + facette arrière entièrement dans le capot
    cote_capot = boite((0, Y_JOINT + 1, 0), (6, 2, 6)) + demi_espace(CAM_AR_AXE, P - CAM_AR_AXE * 0.09, cote=+1)
    logement_levre = (loft(BODY, BODY_OPT, retrait=PAROI + 0.1 * U) - loft(BODY, BODY_OPT, retrait=PAROI + 1.7 * U)) ^ boite((0, Y_JOINT + 0.0105, 0), (2, 0.021, 2))
    capot = (peau ^ cote_capot) - logement_levre
    fond = (peau - cote_capot) + levre
    return capot, fond, (h_disque, h_bague, h_tetes), pos_bossages


# ------------------------------------------------------------------ menton (prise Molex + caméra sol)
def menton():
    y_carte = BAT_Y - 0.045
    B1, B2 = y_carte - 0.045, -0.112

    def mk(z, B):
        return dict(z=z, W=0.14, T=SHB + 0.012, B=B, ct=0.01, cb=0.028, uh=0.02)
    keys = [mk(0.29, B1), mk(0.41, B1), mk(0.48, B2), mk(0.67, B2)]
    o = dict(rayon=0.022, nez=0.06, queue=0.01, fNez=0.55, fQueue=0.97)
    ext = loft(keys, o, stations=70)
    inte = loft(keys, o, retrait=PAROI, z0=0.29 + PAROI, z1=0.67 - PAROI, stations=70)  # face arrière pleine
    m = ext - inte
    m = m ^ boite((0, SHB - 0.5, 0), (4, 1, 4))  # ouvert en haut, sous le fond de la coque
    bride = boite((0, SHB - 0.006, 0.47), (0.29, 0.012, 0.4)) - boite((0, SHB - 0.006, 0.47), (0.2, 0.03, 0.36))
    m = m + bride
    for sx in (-1, 1):
        for z in (0.31, 0.63):
            m = m - cyl((sx * 0.125, SHB - 0.006, z), 1.7 * U, 0.04, seg=16)
    # face arrière : ouverture de la languette
    m = m - boite((0, y_carte, 0.29), (0.2, 0.064, 0.04))
    # glissières de la prise Molex
    for sx in (-1, 1):
        m = m + boite((sx * 0.1, y_carte, 0.355), (0.016, 0.07, 0.13))
    c = np.array([0, B2 + PAROI / 2, 0.557])
    h_trou, h_vis, disque, bague, tetes = hublot(c, [0, -1, 0], 8 * U, 11 * U, 14 * U)
    m = m - h_trou - h_vis
    return m, (disque, bague, tetes)


# ------------------------------------------------------------------ cassette (repère de la batterie)
def cassette():
    top = SHB - 0.02 - BAT_Y
    bot = -PACK_H - 0.02

    def k(z, d=0):
        return dict(z=z, W=0.285, T=top - d, B=bot + d, ct=0.014, cb=0.03, uh=0.04)
    za = CAS_ARRIERE
    keys = [k(za, 0.012), k(za + 0.015), k(0.262), k(0.285, 0.03)]
    o = dict(rayon=0.025, nez=0.03, queue=0.03, fNez=0.8, fQueue=0.8)
    ext = loft(keys, o, stations=60)
    inte = loft(keys, o, retrait=PAROI, z0=za + PAROI, z1=0.285 - PAROI, stations=60)
    peau = ext - inte
    # le dessus (gorges des rails) fait partie du bac ; le couvercle ferme le dessous : ses vis ne gênent pas les rails
    y_couv = bot + 0.012
    # nervures sous les gorges : la gorge fait 1,2 mm de profondeur, il reste 2 mm de matière dessous
    for x in (-0.18, 0.18):
        peau = peau + (boite((x, top - 0.012, -0.26), (0.075, 0.024, 1.2)) ^ ext)
    bac = peau - boite((0, y_couv - 0.5, 0), (2, 1, 2))
    couvercle = peau ^ boite((0, y_couv - 0.5, 0), (2, 1, 2))
    couvercle = couvercle + (ext ^ boite((0, y_couv - PAROI / 2, 0), (2, PAROI, 2)))
    # gorges des rails : l'âme (6 mm) y entre de 1 mm, avec 0,6 mm de jeu de chaque côté
    for x in (-0.18, 0.18):
        bac = bac - boite((x, top - 0.004, -0.26), (RAIL_AME[0] + 0.008, 0.008 + 0.0002, 1.2))
    # bossages de fixation du couvercle (4 vis M3 par-dessous, inserts dans le bac)
    for x in (-0.24, 0.24):
        for z in (-0.68, 0.2):
            bac = bac + (cyl((x, (y_couv + top) / 2, z), 4 * U, top - y_couv) ^ ext)
            bac = bac - cyl((x, y_couv + 0.012, z), 2.0 * U, 0.03, seg=20)
            couvercle = couvercle - cyl((x, bot, z), 1.7 * U, 0.05, seg=16)
    # avant : fente de la languette ; arrière : XT60E-F, JST-XH, bouton du verrou
    bac = bac - boite((0, -0.045, 0.28), (0.18, 0.02, 0.06))
    y_port = bot + 0.085
    bac = bac - boite((-0.085, y_port, za), (0.108, 0.106, 0.06))
    for sx in (-1, 1):
        bac = bac - cyl((-0.085 + sx * 0.0865, y_port, za), 1.6 * U, 0.06, axe="z", seg=16)
    bac = bac - boite((0.125, y_port, za), (0.152, 0.044, 0.06))
    # logement du verrou, derrière le pack : deux joues, une cloison avant, deux bossages pour la plaque de retenue
    zi = za + PAROI                       # face intérieure de l'arrière
    ytop = top - PAROI                    # dessous du dessus
    yb = V_RETENUE[1]                     # dessus de la plaque de retenue
    for sx in (-1, 1):
        bac = bac + boite((sx * 0.026, (ytop + yb) / 2, (zi + V_AVANT) / 2), (0.006, ytop - yb, V_AVANT - zi + 0.002))
        bac = bac + (cyl((sx * V_BOSS[0], (ytop + yb) / 2, V_BOSS[1]), 0.0095, ytop - yb) ^ ext)
        bac = bac - cyl((sx * V_BOSS[0], yb + 0.015, V_BOSS[1]), 0.8 * U, 0.032, seg=12)
    bac = bac + boite((0, (ytop + yb) / 2, V_AVANT + 0.002), (0.058, ytop - yb, 0.004))
    # fente de la languette dans le dessus, fente du bouton dans l'arrière (course de 3 mm vers le bas)
    bac = bac - boite((0, top, VERROU_Z), (0.041, 0.04, 0.015))
    bac = bac - boite((0, -0.0135, za), (0.04, 0.035, 0.06))
    return bac, couvercle


# ------------------------------------------------------------------ verrou de cassette
# repère de la cassette (comme la batterie) ; le loquet coulisse verticalement, un ressort le pousse vers le haut
V_AVANT = -0.763                      # cloison avant du logement (le pack commence à -0,759)
V_BOSS = (0.036, -0.842)              # vis M2 de la plaque de retenue
V_RETENUE = (-0.0736, -0.0616)        # plaque de retenue (bas, haut)
V_COURSE = 0.02                       # 3 mm : la languette passe sous la face de la cassette


def verrou_cassette():
    """loquet : corps guidé entre les joues, languette qui sort par le dessus, bouton qui sort par l'arrière"""
    top = SHB - 0.02 - BAT_Y
    ytop = top - PAROI
    corps = boite((0, ytop - 0.013, VERROU_Z - 0.0065), (0.043, 0.026, 0.03))
    langue = boite((0, (ytop + top + 0.0165) / 2, VERROU_Z), (0.038, top + 0.0165 - ytop, 0.013))
    # chanfrein à l'avant du haut de la languette : la rampe de la gâche la repousse en douceur
    langue = langue - demi_espace([0, 1, 1], [0, top + 0.0165, VERROU_Z + 0.0065 - 0.007], cote=+1)
    bouton = boite((0, ytop - 0.008, (CAS_ARRIERE - 0.01 + VERROU_Z - 0.0215) / 2), (0.036, 0.012, VERROU_Z - 0.0215 - CAS_ARRIERE + 0.01))
    picot = cyl((0, ytop - 0.026 - 0.004, VERROU_Z - 0.0065), 0.009, 0.008, seg=24)
    return corps + langue + bouton + picot


def plaque_verrou():
    """plaque de retenue : ferme le logement par-dessous, porte le ressort (Ø 5 x 10 mm)"""
    za = CAS_ARRIERE + PAROI
    y0, y1 = V_RETENUE
    p = boite((0, (y0 + y1) / 2, (za + V_AVANT) / 2), (0.092, y1 - y0, V_AVANT - za))
    p = p + cyl((0, y1 + 0.004, VERROU_Z - 0.0065), 0.009, 0.008, seg=24)
    for sx in (-1, 1):
        p = p - cyl((sx * V_BOSS[0], (y0 + y1) / 2, V_BOSS[1]), 1.1 * U, 0.03, seg=16)
    return p


def gache_verrou():
    """gâche vissée sous la queue de la coque : rampe côté arrière, face d'arrêt verticale côté avant"""
    z0, z1 = -0.806, -0.785
    g = boite((0, SHB - 0.008, (z0 + z1) / 2), (0.1, 0.016, z1 - z0))
    # rampe : de 0,6 mm sous la coque à l'arrière jusqu'au bas de la dent (2,4 mm), sur 2 mm
    g = g - demi_espace([0, -0.014, -0.012], [0, SHB - 0.004, z0], cote=+1)
    for x, z in GACHE_VIS:
        g = g - cyl((x, SHB - 0.01, z), 1.1 * U, 0.03, seg=16)
        # fraisure : tête M2 noyée dans la rampe (la rampe fait 1,8 mm d'épaisseur à cet endroit)
        frais = mf.Manifold.cylinder(1.1 * U + 0.0004, 1.9 * U + 0.0004, 1.0 * U, 24).rotate([-90, 0, 0])
        g = g - frais.translate([x, SHB - 0.0117 - 0.0004, z])
    return g


# ------------------------------------------------------------------ supports (châssis 10 pouces)
# relevés sur le modèle du châssis (coupes horizontales des plaques, repère du site)
PLAQUE_HAUT, PLAQUE_BAS = 0.230, -0.020             # dessus de la plaque du haut, dessous de la plaque du bas
ENTRETOISES_AR = [(-0.0791, -0.7277), (0.0791, -0.7277)]
ENTRETOISES_AV = [(-0.1307, 0.5744), (0.1307, 0.5744)]
R_ENTRETOISE = 0.025                                 # entretoises de 7,6 mm sur angles
GPS_Z, GPS_FENTE = -0.625, 0.0494                    # trou Ø 10 + deux fentes M2,5 de la plaque du haut
NADIR = np.array([0.0, BELLY - 0.037, 0.54])         # repère de la caméra sol
ARRIERE = np.array([0.0, 0.1, -0.806])               # repère de la caméra arrière (reculée de 1 mm : entretoises)
TILT = np.pi / 2 - 0.42
TROUS_CAM = [(-0.069, -0.018), (0.069, -0.018), (-0.069, 0.066), (0.069, 0.066)]  # Camera Module 3
LORA = np.array([0.0, DECK, -0.45])
ANT_X = 0.22                                         # anneau de l'antenne LoRa (repère de LORA)
MOTEUR_TROUS = [(0.072, 0), (-0.072, 0), (0, 0.072), (0, -0.072)]


def transformer(solide, M):
    return solide.transform(np.asarray(M)[:3, :].tolist())


def tronc(r_bas, r_haut, y0, y1, seg=48):
    """tronc de cône d'axe y, de y0 à y1"""
    return mf.Manifold.cylinder(y1 - y0, r_bas, r_haut, seg).rotate([-90, 0, 0]).translate([0, y0, 0])


def support_camera_sol():
    """platine vissée sous la plaque du bas par les vis des deux entretoises avant ; caméra tenue par 4 vis M2"""
    y0, y1 = 0.024, 0.037                 # repère de la caméra : la face haute touche la plaque du bas
    ym = (y0 + y1) / 2
    p = boite((0, ym, 0), (0.18, y1 - y0, 0.165))
    for x, z in ENTRETOISES_AV:
        zl = z - NADIR[2]
        p = p + boite(((x + np.sign(x) * 0.07) / 2, ym, zl), (abs(x) - 0.07, y1 - y0, 0.052)) + cyl((x, ym, zl), 0.026, y1 - y0)
    p = p - boite((0, ym, -0.06425), (0.144, 0.04, 0.0565))          # encoche de la prise de nappe
    for x, z in TROUS_CAM:
        p = p + cyl((x, (0.016 + y0) / 2 + 0.0005, z), 0.011, y0 - 0.016 + 0.001, seg=24)
        p = p - cyl((x, 0.03, z), 0.0055, 0.05, seg=16)
    for x, z in ENTRETOISES_AV:
        zl = z - NADIR[2]
        p = p - cyl((x, ym, zl), 1.75 * U, 0.05, seg=16)
        frais = mf.Manifold.cylinder(1.3 * U + 0.0004, 2.9 * U + 0.0004, 1.6 * U, 24).rotate([-90, 0, 0])
        p = p - frais.translate([x, y0 - 0.0004, zl])
    return p.translate(list(NADIR))


def support_camera_arriere():
    """platine inclinée (24°) clipsée sur les deux entretoises arrière ; caméra tenue par les 2 vis M2 du haut,
    son bord bas posé dans une lèvre (les trous du bas tombent sur les entretoises)"""
    M = trimesh.transformations.translation_matrix(ARRIERE) @ rot([1, 0, 0], np.degrees(TILT))
    a = boite((0, 0.039, -0.04), (0.176, 0.012, 0.09))                       # ailes (moitié haute)
    a = a - boite((0, 0.039, -0.07), (0.144, 0.03, 0.068))                    # encoche de la prise de nappe
    a = a + boite((0, 0.039, 0.0475), (0.096, 0.012, 0.085))                  # dos (passe entre les entretoises)
    a = a + boite((0, 0.0265, 0.087), (0.07, 0.037, 0.012))                   # lèvre sous le bord bas de la carte
    for x, z in TROUS_CAM[:2]:
        a = a + cyl((x, 0.0265, z), 0.011, 0.014, seg=24)
        a = a - cyl((x, 0.03, z), 0.0055, 0.05, seg=16)
    a = transformer(a, M)
    ey = np.array([0, np.cos(TILT), np.sin(TILT)])
    Cp = ARRIERE + ey * 0.039
    for x0, z0 in ENTRETOISES_AR:
        anneau = cyl((x0, 0.1475, z0), R_ENTRETOISE + 0.0145, 0.065) - boite((x0, 0.1475, z0 + 0.03), (0.034, 0.1, 0.04))
        pont = boite((x0, 0.1475, z0 - 0.035), (0.04, 0.065, 0.07)) ^ demi_espace(ey, Cp, cote=+1)
        a = a + anneau + pont
    carte = transformer(boite((0, 0.005, 0), (0.168, 0.032, 0.162)), M)
    for x0, z0 in ENTRETOISES_AR:
        a = a - cyl((x0, 0.1, z0), R_ENTRETOISE + 0.0008, 0.4)
    return a - carte


def support_lora():
    """plateau collé sur la plaque du haut (adhésif 3M VHB) : deux barrettes femelles 1 x 18 au pas de 2,54
    reçoivent la carte Heltec ; anneau d'antenne au bout, côté prise IPEX"""
    e = 0.012
    p = boite((0, e / 2, 0), (0.38, e, 0.2))
    for z in (-0.0762, 0.0762):
        cadre = boite((0.0106, e + 0.015, z), (0.322, 0.03, 0.0344)) - boite((0.0106, e + 0.02, z), (0.306, 0.04, 0.0184))
        p = p + cadre
    p = p + boite(((0.19 + ANT_X) / 2, e / 2, 0), (ANT_X - 0.19, e, 0.04))
    p = p + (cyl((ANT_X, 0.02, 0), 0.034, 0.04) - cyl((ANT_X, 0.02, 0), 0.0235, 0.05))
    p = p - boite((ANT_X + 0.03, 0.02, 0), (0.03, 0.05, 0.012))            # fente : l'anneau serre la gaine
    return p.translate(list(LORA))


def mat_gps(h):
    """mât imprimé vissé sur les deux fentes M2,5 de la plaque du haut ; le câble descend dans le mât"""
    p = boite((0, 0.008, 0), (2 * GPS_FENTE, 0.016, 0.052))
    for sx in (-1, 1):
        p = p + cyl((sx * GPS_FENTE, 0.008, 0), 0.026, 0.016)
    p = p + tronc(0.045, 0.03, 0.016, 0.036) + cyl((0, (0.016 + 0.012 + h) / 2, 0), 0.03, 0.012 + h - 0.016)
    p = p + tronc(0.03, 0.07, 0.012 + h - 0.04, 0.012 + h)                  # cône sous le plateau : sans support
    plateau = boite((0, 0.018 + h, 0), (0.172, 0.012, 0.162))
    plateau = plateau + (boite((0, 0.03 + h, 0), (0.172, 0.012, 0.162)) - boite((0, 0.03 + h, 0), (0.156, 0.02, 0.146)))
    p = p + plateau
    p = p - cyl((0, 0.1, 0), 0.017, 2.0)
    for sx in (-1, 1):
        p = p - cyl((sx * GPS_FENTE, 0.008, 0), 1.4 * U, 0.05, seg=16)
    return p.translate([0, PLAQUE_HAUT, GPS_Z])


def pied(y_bout):
    """jambe en ASA vissée sous le bras par les 4 vis du moteur (repère : dessous du bras en y = 0, axe du moteur)"""
    p = cyl((0, -0.01, 0), 0.095, 0.02)
    p = p + tronc(0.036, 0.05, y_bout, -0.02)
    p = p - tronc(0.023, 0.037, y_bout - 0.001, -0.0195)
    p = p - cyl((0, -0.01, 0), 0.03, 0.05)
    for x, z in MOTEUR_TROUS:
        p = p - cyl((x, -0.01, z), 1.7 * U, 0.05, seg=16)
    return p


def patin(y_bout):
    """patin en TPU emboîté au bout de la jambe (repère de la jambe)"""
    p = tronc(0.036, 0.047, y_bout - 0.012, y_bout - 0.002) + cyl((0, y_bout + 0.0165, 0), 0.047, 0.037)
    return p - cyl((0, y_bout + 0.02, 0), 0.0362, 0.04)


# ------------------------------------------------------------------ petites pièces
RAIL_AME = (6.0 * U, 2.5 * U)  # largeur, hauteur de l'âme (elle entre de 1 mm dans la gorge de la cassette)


def rail():
    """rail en T : semelle 12 x 1,5 mm vissée sous le fond, âme 6 x 2,5 mm qui glisse dans la gorge de la cassette.
    3 vis M3 fraisées : la tête est noyée dans l'âme, rien ne dépasse de la face qui frotte."""
    ep = 1.5 * U
    semelle = boite((0, -ep / 2, 0), (12 * U, ep, 1.0))
    l, h = RAIL_AME
    ame = boite((0, -ep - h / 2, 0), (l, h, 0.98))
    r = semelle + ame
    bas = -ep - h
    for z in (-0.4, 0.0, 0.4):
        # fraisure à 90° : Ø 5,8 mm sur la face de l'âme, Ø 3,2 mm à 1,3 mm de profondeur
        fraisure = mf.Manifold.cylinder(1.3 * U + 0.0004, 2.9 * U + 0.0004, 1.6 * U, 32).rotate([-90, 0, 0]).translate([0, bas - 0.0004, z])
        r = r - cyl((0, 0, z), 1.7 * U, 0.06, seg=16) - fraisure
    return r


# télémètre Benewake TFmini-S (41,7 x 15 x 16 mm), lentilles vers l'avant (+z), prise sous l'arrière.
# Repère des deux supports : origine au milieu du bas de la face arrière du capteur.
TF_L, TF_H, TF_P = 41.7 * U, 15 * U, 16 * U
TF_OREILLE_X, TF_OREILLE_Y = 18 * U, 7.5 * U      # trous des oreilles (axe z), au dos du capteur
TF_JEU = 0.4 * U


def _berceau(hauteur_flancs, capuche):
    """parois autour du capteur : dos percé pour 2 vis dans les oreilles, flancs, capuche éventuelle"""
    demi = TF_L / 2 + TF_JEU
    e = 1.8 * U
    h_dos = TF_H + (2.2 * U if capuche else 0.4 * U)
    b = boite((0, h_dos / 2, -e / 2 - TF_JEU), (2 * demi + 2 * e, h_dos, e))                       # dos
    for sx in (-1, 1):
        b = b + boite((sx * (demi + e / 2), hauteur_flancs / 2, TF_P / 2), (e, hauteur_flancs, TF_P + 2 * TF_JEU))
    if capuche:  # toit qui déborde de 4 mm devant les lentilles : la pluie et la rosée tombent devant
        b = b + boite((0, TF_H + TF_JEU + e / 2, (TF_P + 4 * U - e) / 2), (2 * demi + 2 * e, e, TF_P + 4 * U + e + 2 * TF_JEU))
    for sx in (-1, 1):  # vis autotaraudeuses 1,6 mm dans les oreilles, par l'arrière
        b = b - cyl((sx * TF_OREILLE_X, TF_OREILLE_Y, -e), 0.9 * U, 3 * e, axe="z", seg=16)
    return b


def _passage_prise():
    """logement de la prise, sous l'arrière du capteur (z 0 à 4,4 mm, x ±4,1 mm)"""
    return boite((0, -0.03, 0.022), (0.07, 0.07, 0.05))


def support_telemetre_toit():
    """version fermée : sur le toit, à la place de l'ancien socle (mêmes 3 inserts M3 et même presse-étoupe).
    Le faisceau passe 7 mm au-dessus des ailettes du radiateur."""
    dy, dz = -0.13, 0.053                                   # toit -> repère du capteur
    base = tronc(0.112, 0.1, 0, 0.05).translate([0, dy, dz])
    base = base - cyl((0, dy + 0.026, dz), 0.055, 0.028)
    for k in range(3):  # inserts M3 posés par-dessous : 3 vis M3 x 6 par l'intérieur du capot
        a = 2 * np.pi * k / 3
        base = base - cyl((0.075 * np.cos(a), dy + 0.0215, dz + 0.075 * np.sin(a)), 2.0 * U, 0.043, seg=16)
    colonne = boite((0, dy + 0.09, dz), (0.2, 0.08, 0.1))
    plateau = boite((0, -0.005, TF_P / 2), (TF_L + 2 * TF_JEU + 3.6 * U, 0.01, TF_P + 2 * TF_JEU))
    s = base + colonne + plateau + _berceau(TF_H * 0.7, True)
    s = s - _passage_prise()
    s = s - boite((0.08, -0.045, 0.022), (0.16, 0.03, 0.03))   # sortie du câble vers le presse-étoupe (+x)
    return s


# entretoises avant du 10 pouces, sur la plaque du haut
TF_PLAQUE_Z = 0.62                                          # dos du capteur, version ouverte


def support_telemetre_plaque():
    """version ouverte : serré sur la plaque du haut par les vis des deux entretoises avant"""
    e = 0.02
    z_vis = ENTRETOISES_AV[0][1] - TF_PLAQUE_Z
    z0, z1 = z_vis - 0.03, TF_P + TF_JEU
    s = boite((0, -e / 2, (z0 + z1) / 2), (2 * abs(ENTRETOISES_AV[0][0]) + 0.06, e, z1 - z0))
    s = s + _berceau(TF_H * 0.45, False)
    for x, _ in ENTRETOISES_AV:
        s = s - cyl((x, -e / 2, z_vis), 1.7 * U, 0.06, seg=16)
    s = s - _passage_prise()
    s = s - boite((0, -e + 0.006, -0.02), (0.05, 0.012, 0.1))   # rainure du câble sous la semelle, vers l'arrière
    return s


def exporter(nom, solide, couleur, orient=None, glb=True):
    m = vers_tm(solide)
    if glb:
        # arêtes vives au-delà de 30°, ombrage lisse ailleurs : normales calculées ici, le site ne les recalcule pas
        g = trimesh.graph.smooth_shade(m.copy(), angle=np.radians(30), facet_minarea=None)
        g.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(
            name=nom, baseColorFactor=couleur, metallicFactor=0.0, roughnessFactor=0.7))
        g.export(os.path.join(SITE, f"imp_{nom}.glb"), include_normals=True)
    s = m.copy()
    s.apply_scale(MM)
    if orient is not None:
        s.apply_transform(orient)
    lo = s.bounds[0]
    s.apply_translation([-s.bounds.mean(0)[0], -s.bounds.mean(0)[1], -lo[2]])
    s.export(os.path.join(IMPR, f"{nom}.stl"))
    ext = s.extents
    print(f"  {nom:24s} {ext[0]:6.1f} x {ext[1]:6.1f} x {ext[2]:6.1f} mm  {s.volume / 1000:6.1f} cm³  étanche={m.is_watertight}")
    return s


def rot(axe, deg):
    return trimesh.transformations.rotation_matrix(np.radians(deg), axe)


def supports_et_verrou(BLANC, NOIR, TPU, debout, renverse):
    """supports imprimés du châssis 10 pouces, jambes, verrou de cassette"""
    GRIS = [0.23, 0.24, 0.26, 1]
    print("Supports, jambes, verrou :")
    exporter("support_camera_sol", support_camera_sol(), GRIS, renverse)
    exporter("support_camera_arriere", support_camera_arriere(), GRIS, debout)
    exporter("support_lora", support_lora(), GRIS, debout)
    exporter("support_telemetre_plaque", support_telemetre_plaque(), GRIS, debout)
    exporter("mat_gps", mat_gps(0.27), GRIS, debout)
    exporter("mat_gps_court", mat_gps(0.1), GRIS, debout)
    # jambes : repère local (dessous du bras en y = 0) ; sol à -0,464 (fermé) ou -0,362 (ouvert), bras à 0,001
    for nom, sol in (("pied_10", -0.362), ("pied_10_ferme", -0.464)):
        y_bout = sol - 0.001 + 0.012
        exporter(nom, pied(y_bout), GRIS, renverse)
        exporter(f"patin_{nom}", patin(y_bout), TPU, debout)
    exporter("verrou_cassette", verrou_cassette(), NOIR, rot([0, 1, 0], -90))
    exporter("plaque_verrou", plaque_verrou(), NOIR, debout)
    exporter("gache_verrou", gache_verrou(), NOIR, renverse)


def main():
    import sys
    os.makedirs(IMPR, exist_ok=True)
    BLANC, NOIR, TPU = [0.75, 0.75, 0.73, 1], [0.03, 0.03, 0.035, 1], [0.02, 0.02, 0.02, 1]
    debout = rot([1, 0, 0], 90)       # y du site -> z
    renverse = rot([1, 0, 0], -90)    # -y du site -> z
    try:
        supports_et_verrou(BLANC, NOIR, TPU, debout, renverse)
        if "--supports" in sys.argv:
            return
        pieces_coque(BLANC, NOIR, TPU, debout, renverse)
    finally:
        compresser()


def compresser():
    """compresse les GLB exportés (outils/compresser_modeles.mjs), si les outils node sont installés"""
    import subprocess
    outils = os.path.join(ICI, "outils")
    if os.path.isdir(os.path.join(outils, "node_modules")):
        subprocess.run(["node", "compresser_modeles.mjs", "imp_"], cwd=outils, check=False)
    else:
        print("(GLB non compressés : cd outils && npm install, puis node compresser_modeles.mjs)")


def pieces_coque(BLANC, NOIR, TPU, debout, renverse):
    print("Coque…")
    capot, fond, (hd, hb, ht), bossages = coque()
    print("Menton, cassette, petites pièces…")
    mt, (md, mb, mtt) = menton()
    bac, couvercle = cassette()
    # sens d'impression : capot posé sur son bord ouvert (y du site -> z imprimante),
    # fond sur son fond, bac à l'envers, couvercle à plat, rails à plat
    print("Pièces :")
    exporter("capot", capot, BLANC, debout)
    exporter("fond", fond, NOIR, debout)
    exporter("menton", mt, NOIR, renverse)
    exporter("cassette_bac", bac, BLANC, renverse)  # dessus (gorges) sur le plateau
    exporter("cassette_couvercle", couvercle, BLANC, debout)
    exporter("rail", rail(), NOIR, rot([0, 1, 0], 0) @ debout)
    exporter("support_telemetre_toit", support_telemetre_toit(), NOIR, debout)
    exporter("bague_hublot_arriere", hb, NOIR)
    exporter("bague_hublot_sol", mb, NOIR)
    for i, pb in enumerate(passe_bras()):
        haut = pb ^ boite((0, Y_JOINT + 1, 0), (6, 2, 6))
        bas = pb - boite((0, Y_JOINT + 1, 0), (6, 2, 6))
        exporter(f"passe_bras_{i}_haut", haut, TPU, glb=True)
        exporter(f"passe_bras_{i}_bas", bas, TPU, glb=True)
    # disques en polycarbonate (achetés ou découpés, pas imprimés) : GLB seulement
    for nom, d in (("hublot_arriere", hd), ("hublot_sol", md)):
        g = vers_tm(d)
        g.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(
            name="polycarbonate", baseColorFactor=[0.75, 0.82, 0.86, 0.25], alphaMode="BLEND", metallicFactor=0.0, roughnessFactor=0.05))
        g.export(os.path.join(SITE, f"imp_{nom}.glb"), include_normals=True)
    # têtes des vis M2 des bagues, une GLB par hublot (le montage du site les visse séparément)
    for nom, tetes in (("arriere", ht), ("sol", mtt)):
        vis = trimesh.util.concatenate([vers_tm(t) for t in tetes])
        vis.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(
            name="inox", baseColorFactor=[0.6, 0.62, 0.64, 1], metallicFactor=0.9, roughnessFactor=0.3))
        vis.export(os.path.join(SITE, f"imp_vis_hublot_{nom}.glb"), include_normals=True)


if __name__ == "__main__":
    main()
