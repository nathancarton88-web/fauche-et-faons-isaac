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
    x_flanc = key_at(BODY, -0.5)["W"]
    trous += cyl((-x_flanc, 0.13, -0.5), 4.1 * U, 0.1, axe="x")                      # presse-étoupe M8 de l'antenne LoRa
    trous += boite((0, SHB, 0.47), (0.2, 0.05, 0.36))                                # ouverture du menton
    for x, z in pos_bossages:                                                        # inserts (haut) / vis (bas)
        trous += cyl((x, Y_JOINT + 0.025, z), 2.0 * U, 0.05, seg=20)
        trous += cyl((x, (SHB + Y_JOINT) / 2, z), 1.7 * U, Y_JOINT - SHB + 0.01, seg=20)
        trous += cyl((x, SHB + 0.01, z), 3.1 * U, 0.024, seg=20)
    for x, z in RAILS + MENTON_VIS:                                                  # inserts M3 (par-dessous)
        trous += cyl((x, SHB + 0.015, z), 2.0 * U, 0.03, seg=16)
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
    keys = [k(-0.785, 0.012), k(-0.77), k(0.262), k(0.285, 0.03)]
    o = dict(rayon=0.025, nez=0.03, queue=0.03, fNez=0.8, fQueue=0.8)
    ext = loft(keys, o, stations=60)
    inte = loft(keys, o, retrait=PAROI, z0=-0.785 + PAROI, z1=0.285 - PAROI, stations=60)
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
    # avant : fente de la languette ; arrière : XT60E-F, JST-XH, bouton de verrou
    bac = bac - boite((0, -0.045, 0.28), (0.18, 0.02, 0.06))
    y_port = bot + 0.085
    bac = bac - boite((-0.085, y_port, -0.785), (0.108, 0.106, 0.06))
    for sx in (-1, 1):
        bac = bac - cyl((-0.085 + sx * 0.0865, y_port, -0.785), 1.6 * U, 0.06, axe="z", seg=16)
    bac = bac - boite((0.125, y_port, -0.785), (0.152, 0.044, 0.06))
    bac = bac - boite((0, top - 0.035, -0.785), (0.104, 0.038, 0.06))
    return bac, couvercle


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


def socle_lidar():
    s = mf.Manifold.cylinder(0.06, 0.112, 0.1, 64).rotate([-90, 0, 0])  # de y=0 à 0,06
    s = s - cyl((0, 0.03, 0), 0.07, 0.04)  # évidé
    for k in range(3):
        a = 2 * np.pi * k / 3
        s = s - cyl((0.075 * np.cos(a), 0.03, 0.075 * np.sin(a)), 1.7 * U, 0.1, seg=16)
    for k in range(4):  # fixation du RPLiDAR C1 (4 x M2,5)
        a = np.pi / 4 + np.pi / 2 * k
        s = s - cyl((0.095 * np.cos(a), 0.05, 0.095 * np.sin(a)), 1.4 * U, 0.03, seg=16)
    return s


def chapeau_lidar():
    R = 0.4
    calotte = mf.Manifold.sphere(R, 96) ^ boite((0, R * np.cos(0.5) + 0.5, 0), (2, 1, 2))
    interieur = mf.Manifold.sphere(R - 1.6 * U, 96)
    c = (calotte - interieur).scale([1, 0.3, 1])
    return c.translate([0, -0.3 * R * np.cos(0.5), 0])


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


def main():
    os.makedirs(IMPR, exist_ok=True)
    BLANC, NOIR, TPU = [0.75, 0.75, 0.73, 1], [0.03, 0.03, 0.035, 1], [0.02, 0.02, 0.02, 1]
    print("Coque…")
    capot, fond, (hd, hb, ht), bossages = coque()
    print("Menton, cassette, petites pièces…")
    mt, (md, mb, mtt) = menton()
    bac, couvercle = cassette()
    # sens d'impression : capot posé sur son bord ouvert (y du site -> z imprimante),
    # fond sur son fond, bac debout, couvercle à l'envers, rails à plat
    debout = rot([1, 0, 0], 90)       # y du site -> z
    renverse = rot([1, 0, 0], -90)    # -y du site -> z
    print("Pièces :")
    exporter("capot", capot, BLANC, debout)
    exporter("fond", fond, NOIR, debout)
    exporter("menton", mt, NOIR, renverse)
    exporter("cassette_bac", bac, BLANC, renverse)  # dessus (gorges) sur le plateau
    exporter("cassette_couvercle", couvercle, BLANC, debout)
    exporter("rail", rail(), NOIR, rot([0, 1, 0], 0) @ debout)
    exporter("socle_lidar", socle_lidar(), NOIR, debout)
    exporter("chapeau_lidar", chapeau_lidar(), BLANC, debout)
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
