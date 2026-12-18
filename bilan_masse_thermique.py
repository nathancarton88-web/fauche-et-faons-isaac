"""Bilan de masse, centre de gravité, autonomie et thermique du drone 10 pouces (ouvert et fermé).

Les pièces imprimées sont pesées à partir de leurs volumes réels (fichiers STL de impression/),
les composants d'après les fiches des fabricants ou des revendeurs (sources dans les tableaux),
et les positions viennent de la maquette 3D du site (centres des pièces, drone monté).

    python bilan_masse_thermique.py            # écrit calculs/bilan_masse_thermique.md

Repère du site : x vers la droite, y vers le haut, z vers l'avant ; 1 unité = 151,5 mm.
Ce qui est marqué « estimation » est à remplacer par une pesée ou une mesure dès que possible.
Remplace l'ancienne estimation_etanche.py, qui sous-estimait la masse des moteurs.
"""
import os
import math
import numpy as np
import trimesh

ICI = os.path.dirname(os.path.abspath(__file__))
IMPR = os.path.join(ICI, "impression")
SORTIE = os.path.join(ICI, "calculs", "bilan_masse_thermique.md")
MM = 1 / 0.0066                      # mm par unité du site

ASA, TPU, ALU, PC = 1.07, 1.21, 2.70, 1.20   # g/cm³

# ------------------------------------------------------------------ positions (maquette du site)
POS = {
    "frame": (0, 0.10, 0), "moteurs": (0, 0.12, 0), "helices": (0, 0.21, 0), "stack": (0, 0.101, 0),
    "pi5": (0.005, 0.308, -0.009), "cam_nadir": (0, -0.058, 0.54), "cam_rear": (0, 0.107, -0.777),
    "bec": (-0.08, 0.02, -0.38), "cables": (0, 0.08, 0),
}
POS_OUVERT = {
    "lidar": (0, 0.28, 0.67), "gps": (0, 0.407, -0.625), "elrs": (0.076, 0.032, -0.647),
    "battery": (0.042, -0.171, -0.25), "lora": (0.033, 0.374, -0.45), "legs": (0, -0.18, 0),
}
POS_FERME = {
    "lidar": (0, 0.62, -0.42), "gps": (0, 0.322, -0.625), "elrs": (0.01, 0.17, -0.584),
    "battery": (0, -0.222, -0.27), "lora": (0.033, 0.174, -0.45), "legs": (0, -0.231, 0),
    "fond": (0, -0.039, 0.039), "capot": (0, 0.226, -0.04), "menton": (0, -0.08, 0.47),
    "rails": (0, -0.06, -0.255), "socle": (0, 0.47, -0.42), "chapeau": (0, 0.68, -0.42),
    "toit": (0, 0.48, 0.0), "pont": (0, 0.40, -0.04), "passe_bras": (0, 0.025, 0), "verrou": (0, -0.07, -0.80),
}

# ------------------------------------------------------------------ composants communs (g)
COMPOSANTS = [
    # (nom, masse g, position, source)
    ("Châssis Mark4 10 pouces avec entretoises", 255, "frame", "revendeurs : 240 à 270 g selon la marque"),
    ("4 moteurs 3115 900 kV", 4 * 118, "moteurs", "3115 900 kV du marché : 111 à 125 g pièce, fils compris"),
    ("4 hélices Gemfan 1050 tripales", 4 * 17, "helices", "16,8 à 17 g pièce"),
    ("Contrôleur de vol + variateur 4-en-1 60 A", 15, "stack", "GEPRC Taker F405 BLS 60A V2 : 14,9 g"),
    ("Raspberry Pi 5", 46, "pi5", "fiche Raspberry Pi"),
    ("Active Cooler", 24, "pi5", "22,7 à 24 g selon les revendeurs"),
    ("Télémètre Benewake TFmini-S", 5, "lidar", "fiche Benewake : 5 g"),
    ("Caméra sol (Camera Module 3 + nappe)", 7, "cam_nadir", "estimation"),
    ("Caméra arrière (Camera Module 3 + nappe)", 7, "cam_rear", "estimation"),
    ("GPS M10 avec compas", 12, "gps", "estimation"),
    ("Récepteur ELRS RP3 + 2 antennes", 6, "elrs", "estimation"),
    ("Convertisseur BEC12S-PRO", 5, "bec", "fiche Matek : 5 g"),
    ("Heltec WiFi LoRa 32 V3 + antenne", 20, "lora", "Heltec annonce 35 g emballé ; 20 g estimés"),
    ("12 cellules Molicel P42A", 12 * 68, "battery", "67 à 70 g par cellule (70 g max. sur la fiche)"),
    ("Pack : nickel, fils d'équilibrage, gaine", 45, "battery", "estimation"),
    ("Câblage (fils moteurs, alimentation, signaux)", 45, "cables", "estimation"),
    ("Visserie des composants", 10, "frame", "estimation"),
]

_VOL = {}


def volume(nom):
    """volume (cm³) d'une pièce imprimée, d'après son STL"""
    if nom not in _VOL:
        _VOL[nom] = trimesh.load(os.path.join(IMPR, nom + ".stl")).volume / 1000
    return _VOL[nom]


def imprimes(ferme):
    """(nom, masse g, position, source, matière) des pièces imprimées de chaque version"""
    v = volume
    out = [
        ("Support de la caméra sol", v("support_camera_sol") * ASA, "cam_nadir", "STL", "ASA"),
        ("Support de la caméra arrière", v("support_camera_arriere") * ASA, "cam_rear", "STL", "ASA"),
        ("Plateau de la radio LoRa", v("support_lora") * ASA, "lora", "STL", "ASA"),
        ("Mât GPS", v("mat_gps_court" if ferme else "mat_gps") * ASA, "gps", "STL", "ASA"),
        ("Support du télémètre", v("support_telemetre_toit" if ferme else "support_telemetre_plaque") * ASA, "lidar", "STL", "ASA"),
        ("4 jambes", 4 * v("pied_10_ferme" if ferme else "pied_10") * ASA, "legs", "STL", "ASA"),
        ("4 patins", 4 * v("patin_pied_10_ferme" if ferme else "patin_pied_10") * TPU, "legs", "STL", "TPU"),
    ]
    if not ferme:
        return out
    pb = sum(v(f"passe_bras_{i}_{c}") for i in range(4) for c in ("haut", "bas"))
    return out + [
        ("Capot", v("capot") * ASA, "capot", "STL", "ASA"),
        ("Fond", v("fond") * ASA, "fond", "STL", "ASA"),
        ("Menton", v("menton") * ASA, "menton", "STL", "ASA"),
        ("2 rails", 2 * v("rail") * ASA, "rails", "STL", "ASA"),
        ("Cassette : bac", v("cassette_bac") * ASA, "battery", "STL", "ASA"),
        ("Cassette : couvercle", v("cassette_couvercle") * ASA, "battery", "STL", "ASA"),
        ("Bagues des hublots", (v("bague_hublot_arriere") + v("bague_hublot_sol")) * ASA, "menton", "STL", "ASA"),
        ("8 demi-passe-bras", pb * TPU, "passe_bras", "STL", "TPU"),
        ("Verrou : loquet, plaque, gâche", (v("verrou_cassette") + v("plaque_verrou") + v("gache_verrou")) * ASA, "verrou", "STL", "ASA"),
    ]


# radiateur du toit : semelle 60,6 x 63,6 x 1,8 mm (rebords latéraux pour les vis), 14 ailettes de 0,9 mm
# au pas de 3,6 mm, longues de 60,6 mm
RAD_L, RAD_W, RAD_E, N_AILETTES, AIL_E, AIL_L = 63.6, 60.6, 1.8, 14, 0.9, 60.6
# bloc d'alu posé sur les ailettes de l'Active Cooler (côté opposé au ventilateur), pad souple de 1,5 mm
PONT = (31.8, 11.4, 18.2)


def radiateur(h_ailette_mm):
    """masse (g), surface d'échange (m²) et surface d'enveloppe (m²) du radiateur"""
    vol = RAD_L * RAD_W * RAD_E + N_AILETTES * AIL_E * h_ailette_mm * AIL_L
    aire = (RAD_L * RAD_W + N_AILETTES * 2 * h_ailette_mm * AIL_L) * 1e-6
    env = (RAD_L * RAD_W + 2 * (RAD_L + 48.2) * h_ailette_mm) * 1e-6     # le bloc d'ailettes fait 48,2 mm de large
    return vol / 1000 * ALU, aire, env


def materiel_ferme(h_ailette_mm):
    m_rad, _, _ = radiateur(h_ailette_mm)
    return [
        (f"Radiateur alu du toit (ailettes de {h_ailette_mm} mm)", m_rad, "toit", "calculé (alu 2,70 g/cm³)"),
        ("Bloc d'alu entre l'Active Cooler et le radiateur, pad", PONT[0] * PONT[1] * PONT[2] / 1000 * ALU + 2, "pont", "calculé"),
        ("2 disques de polycarbonate 2 mm", (math.pi * 1.15 ** 2 + math.pi * 1.1 ** 2) * 0.2 * PC, "menton", "calculé"),
        ("Presse-étoupe M12", 4, "chapeau", "estimation"),
        ("Inserts laiton M3 (27)", 27 * 0.35, "fond", "estimation"),
        ("Vis M3 (34) et M2 (16)", 34 * 0.7 + 16 * 0.25, "fond", "estimation"),
        ("Prise Molex 45911 + languette de circuit imprimé", 12, "menton", "estimation"),
        ("Port de charge XT60E-F + JST-XH, fils internes", 22, "battery", "estimation"),
        ("Ressort, joints, bouchons silicone", 5, "verrou", "estimation"),
    ]


def bilan(ferme, h_ailette_mm=18):
    pos = dict(POS, **(POS_FERME if ferme else POS_OUVERT))
    lignes = list(COMPOSANTS) + [l[:4] for l in imprimes(ferme)]
    lignes += materiel_ferme(h_ailette_mm) if ferme else [("Sangles et patin de batterie", 20, "battery", "estimation")]
    masse = sum(m for _, m, _, _ in lignes)
    cg = sum(np.array(pos[p], float) * m for _, m, p, _ in lignes) / masse
    return lignes, masse, cg


def filament(ferme):
    """grammes d'ASA et de TPU des pièces imprimées d'une version (sans les supports d'impression)"""
    asa = sum(m for _, m, _, _, mat in imprimes(ferme) if mat == "ASA")
    tpu = sum(m for _, m, _, _, mat in imprimes(ferme) if mat == "TPU")
    return asa, tpu


# ------------------------------------------------------------------ autonomie (théorie de Froude)
RHO = 1.225
DISQUE = 4 * math.pi * (0.254 / 2) ** 2     # 4 hélices de 10 pouces (m²)
E_PACK = 12 * 15.5                          # Wh : 12 cellules P42A, 15,5 Wh chacune (fiche Molicel)
RESERVE = 0.85                              # on se pose avec 15 % de réserve
P_AVIONIQUE = (8 + 0.7 + 0.6 + 0.4) / 0.92 + 0.15 + 0.2 + 1.0   # Pi, télémètre, caméras, LoRa via le BEC ; GPS, ELRS, contrôleur
M_REF_32 = 2021     # masse de la version ouverte (avec l'ancien LiDAR RPLiDAR C1) pour laquelle le site annonçait 32 min


def p_rotors(masse_g, fm, eta):
    t = masse_g / 1000 * 9.81
    return t ** 1.5 / math.sqrt(2 * RHO * DISQUE) / fm / eta


def autonomie(masse_g, fm=0.65, eta=0.80):
    p = p_rotors(masse_g, fm, eta) + P_AVIONIQUE
    return E_PACK * RESERVE / p * 60, p


def fm_pour(minutes, masse_g, eta=0.78):
    """figure de mérite qui donne une autonomie annoncée"""
    p = E_PACK * RESERVE * 60 / minutes - P_AVIONIQUE
    return p_rotors(masse_g, 1, eta) / p


# ------------------------------------------------------------------ thermique
K_ASA, E_PAROI = 0.17, 1.6e-3      # W/m.K, m
H_INT = 4.0                         # convection naturelle dans l'air enfermé (W/m².K)
SIGMA = 5.67e-8
R_PUCE = 1.0                        # puce -> semelle de l'Active Cooler (K/W)
R_COOLER_AIR = 3.5                  # Active Cooler -> air de la coque, ventilateur en marche (K/W)
R_COOLER_RAD = 1.2                  # bouts d'ailettes -> pad -> bloc d'alu -> radiateur (K/W)


def h_ext(v):
    """convection forcée sur une paroi (corrélation usuelle) ; à l'arrêt, convection naturelle"""
    return 5.0 if v < 1 else 10.45 - v + 10 * math.sqrt(v)


def h_ray(ta, emissivite=0.9, echauffement=20):
    """rayonnement vers l'environnement, linéarisé autour de ta + échauffement"""
    t = ta + 273.15 + echauffement
    return 4 * emissivite * SIGMA * t ** 3


def aires_coque():
    """aire extérieure (m²) et surface vue du dessus (m²) de la coque, d'après le profil de pieces_imprimables.py"""
    import pieces_imprimables as pi
    ext = pi.vers_tm(pi.loft(pi.BODY, pi.BODY_OPT))
    aire = ext.area * MM ** 2 * 1e-6                     # unités du site² -> mm² -> m²
    dim = ext.bounds[1] - ext.bounds[0]
    dessus = dim[0] * dim[2] * 0.85 * MM ** 2 * 1e-6      # coins arrondis
    return aire, dessus


def thermique(sc, aire_coque, aire_dessus, h_ailette_mm=18, alpha_coque=0.3, r_cooler_rad=R_COOLER_RAD, q_int=6.4):
    """températures en régime établi. Noeuds : Active Cooler, radiateur du toit, air de la coque ;
    la puce est R_PUCE au-dessus de l'Active Cooler."""
    ta, sol, v = sc["ta"], sc["soleil"], sc["v"]
    q_pi = sc.get("pi", 8.0)
    he = h_ext(v) + h_ray(ta)                                        # paroi d'ASA : convection + rayonnement
    u_in = 1 / (1 / H_INT + E_PAROI / K_ASA)
    g_air = 1 / (1 / u_in + 1 / he) * aire_coque                     # air intérieur -> dehors, à travers la coque
    _, a_rad, a_env = radiateur(h_ailette_mm)
    # ailettes : rendement 0,9 ; à l'arrêt, l'air circule mal entre des ailettes serrées (2,7 mm) ;
    # rayonnement par l'enveloppe seulement (les ailettes se voient entre elles)
    g_rad = h_ext(v) * a_rad * 0.9 * (0.4 if v < 1 else 1) + h_ray(ta, 0.85, 30) * a_env
    g_hs_air, g_hs_rad = 1 / R_COOLER_AIR, 1 / r_cooler_rad
    q_sol_rad = 0.85 * sol * RAD_L * RAD_W * 1e-6                     # radiateur anodisé noir au soleil
    q_sol_coque = alpha_coque * sol * aire_dessus * u_in / (u_in + he)  # part du soleil absorbé qui entre
    A = np.array([
        [g_hs_air + g_hs_rad, -g_hs_rad, -g_hs_air],
        [-g_hs_rad, g_hs_rad + g_rad, 0],
        [-g_hs_air, 0, g_hs_air + g_air],
    ])
    b = np.array([q_pi, g_rad * ta + q_sol_rad, q_int + q_sol_coque + g_air * ta])
    t_hs, t_rad, t_air = np.linalg.solve(A, b)
    return dict(puce=t_hs + q_pi * R_PUCE, cooler=t_hs, radiateur=t_rad, air=t_air,
                part_radiateur=g_hs_rad * (t_hs - t_rad) / q_pi)


def batterie_cassette(masse_g, duree_min, t_air_coque, ta=30.0, v=2.5, r_cellule=0.018):
    """échauffement des cellules dans la cassette fermée (une seule capacité thermique) :
    dessous, flancs et arrière dans l'air extérieur ; dessus contre le fond de la coque, dont l'air est chaud"""
    _, p = autonomie(masse_g)
    i_cellule = p / (6 * 3.6) / 2                                   # 3,6 V nominal par cellule
    q = 12 * i_cellule ** 2 * (r_cellule + 0.002)                    # cellules + nickel
    c = 12 * 68 * 0.9 + (volume("cassette_bac") + volume("cassette_couvercle")) * ASA * 1.3   # J/K
    d = sorted(trimesh.load(os.path.join(IMPR, "cassette_bac.stl")).extents)   # mm : hauteur, largeur, longueur
    h, l, L = d[0] * 1e-3, d[1] * 1e-3, d[2] * 1e-3
    a_haut, a_dehors = L * l, L * l + 2 * L * h + l * h
    u_dehors = 1 / (1 / 8 + E_PAROI / K_ASA + 1 / h_ext(v))
    u_haut = 1 / (1 / 8 + 2 * E_PAROI / K_ASA + 1 / H_INT)
    ua = u_dehors * a_dehors + u_haut * a_haut
    t_eq = (q + u_dehors * a_dehors * ta + u_haut * a_haut * t_air_coque) / ua
    tau = c / ua
    t_fin = t_eq + (ta - t_eq) * math.exp(-duree_min * 60 / tau)     # départ à la température de l'air
    return q, t_fin, i_cellule


# ------------------------------------------------------------------ rapport
def fr(x, n=0):
    """nombre à la française"""
    return f"{x:.{n}f}".replace(".", ",")


def tableau(lignes):
    out = ["| Élément | Masse (g) | Source |", "|---|---:|---|"]
    for n, m, _, s in sorted(lignes, key=lambda l: -l[1]):
        out.append(f"| {n} | {fr(m)} | {s} |")
    return "\n".join(out)


VOL = "Vol stationnaire, 30 °C, plein soleil"
AVANCE = "Vol d'avancement à 5 m/s, 30 °C, plein soleil"
SOL = "Au sol, moteurs coupés, 30 °C, plein soleil, détection en marche"
SOL_REPOS = "Au sol, moteurs coupés, 30 °C, plein soleil, Pi au repos (3 W)"
COUVERT = "Vol stationnaire, 20 °C, ciel couvert"
SCENARIOS = {
    VOL: dict(ta=30, soleil=900, v=2.5),
    AVANCE: dict(ta=30, soleil=900, v=5),
    SOL: dict(ta=30, soleil=900, v=0),
    SOL_REPOS: dict(ta=30, soleil=900, v=0, pi=3.0),
    COUVERT: dict(ta=20, soleil=150, v=2.5),
}
VARIANTES = [   # (titre de colonne, ailettes mm, absorption de la coque, résistance cooler -> radiateur)
    ("Ailettes 6 mm (ancien radiateur)", 6, 0.3, R_COOLER_RAD),
    ("Ailettes 18 mm, coque blanche", 18, 0.3, R_COOLER_RAD),
    ("Ailettes 18 mm, coque noire", 18, 0.9, R_COOLER_RAD),
    ("Ailettes 18 mm, contact médiocre (2 K/W)", 18, 0.3, 2.0),
]


def main():
    os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
    l0, m0, cg0 = bilan(False)
    l1, m1, cg1 = bilan(True)
    _, m6, _ = bilan(True, h_ailette_mm=6)
    t0, p0 = autonomie(m0)
    t1, p1 = autonomie(m1)
    bandes = {}
    for nom, m in (("ouvert", m0), ("ferme", m1)):
        vals = [autonomie(m, fm, eta)[0] for fm in (0.58, 0.7) for eta in (0.78, 0.82)]
        bandes[nom] = (min(vals), max(vals))
    ref = 32.0
    t_ref = autonomie(M_REF_32)[0]
    t0_ref, t1_ref = ref * t0 / t_ref, ref * t1 / t_ref
    fm32 = fm_pour(ref, M_REF_32)
    asa0, tpu0 = filament(False)
    asa1, tpu1 = filament(True)

    aire, dessus = aires_coque()
    q_int_vol, q_int_sol = 6.4, 3.0
    res, th = {}, []
    for nom, s in SCENARIOS.items():
        qi = q_int_sol if s["v"] == 0 else q_int_vol
        ligne = [nom]
        for titre, h, alpha, r in VARIANTES:
            r_ = thermique(s, aire, dessus, h_ailette_mm=h, alpha_coque=alpha, r_cooler_rad=r, q_int=qi)
            res[(nom, titre)] = r_
            ligne.append(f"{fr(r_['puce'])} °C / {fr(r_['air'])} °C")
        th.append(ligne)
    V6, V18, VNOIR, VMED = (v[0] for v in VARIANTES)
    q_bat, t_bat, i_cel = batterie_cassette(m1, t1_ref, res[(VOL, V18)]["air"])
    part_ar = 50 + 50 * abs(cg1[2]) / 1.157          # moteurs arrière à z = -1,157
    # d'où vient le recul du centre de gravité (version fermée) : moments autour du centre, en z
    pos1 = dict(POS, **POS_FERME)
    moments = {}
    for _, m, p, _ in l1:
        cle = "batterie" if p in ("battery", "verrou") else "lidar" if p == "lidar" else "autre"
        moments[cle] = moments.get(cle, 0) + m * pos1[p][2]
    total_m = sum(moments.values())
    part_bat, part_lidar = moments["batterie"] / total_m, moments["lidar"] / total_m

    def fmt_cg(cg):
        cote = "centré en largeur" if abs(cg[0] * MM) < 1 else f"{fr(abs(cg[0] * MM))} mm sur le côté"
        return (f"{fr(abs(cg[2] * MM))} mm {'en avant' if cg[2] > 0 else 'en arrière'} du centre, {cote}, "
                f"{fr(abs(cg[1] - 0.043) * MM)} mm {'sous le' if cg[1] < 0.043 else 'au-dessus du'} dessus des bras")

    r18 = res[(VOL, V18)]
    if r18["part_radiateur"] >= 1:
        phrase_radiateur = (f"En vol stationnaire au soleil, toute la chaleur du Pi part par le radiateur, qui récupère même "
                            f"{fr((r18['part_radiateur'] - 1) * 8, 1)} W de l'air de la coque grâce au ventilateur de l'Active Cooler.")
    else:
        phrase_radiateur = (f"En vol stationnaire au soleil, {fr(r18['part_radiateur'] * 100)} % de la chaleur du Pi part par "
                            f"le radiateur ; le reste chauffe l'air de la coque.")
    entete = " | ".join(v[0] for v in VARIANTES)
    lignes_th = "\n".join("| " + " | ".join(l) + " |" for l in th)
    md = f"""# Bilan de masse, autonomie et thermique (10 pouces)

Généré par `bilan_masse_thermique.py`. Les pièces imprimées sont pesées d'après les volumes de leurs fichiers STL (ASA 1,07 g/cm³, TPU 1,21 g/cm³, pièces pleines). Les composants viennent des fiches des fabricants ou des revendeurs ; les lignes marquées « estimation » sont à remplacer par une pesée.

## Masse

| Version | Masse au décollage | Centre de gravité |
|---|---:|---|
| 10 pouces ouvert | **{fr(m0)} g** | {fmt_cg(cg0)} |
| 10 pouces fermé | **{fr(m1)} g** (+{fr(m1 - m0)} g) | {fmt_cg(cg1)} |

Le centre de poussée des quatre hélices est au centre du châssis. Le contrôleur de vol compense un centre de gravité décalé, mais les moteurs du côté lourd travaillent plus : sur la version fermée, les deux moteurs arrière portent environ {fr(part_ar)} % du poids.

Filament des pièces imprimées, sans les supports d'impression : {fr(asa0)} g d'ASA et {fr(tpu0)} g de TPU pour la version ouverte, {fr(asa1)} g d'ASA et {fr(tpu1)} g de TPU pour la version fermée.

### Version ouverte
{tableau(l0)}

### Version fermée
{tableau(l1)}

Avec l'ancien radiateur (ailettes de 6 mm), la version fermée pèserait {fr(m6)} g.

## Autonomie

Puissance en vol stationnaire d'après la théorie de Froude : quatre disques de 10 pouces ({fr(DISQUE, 3)} m²), figure de mérite 0,65, rendement moteurs et variateur 0,80, électronique {fr(P_AVIONIQUE, 1)} W. Énergie du pack 6S2P : {fr(E_PACK)} Wh (15,5 Wh par cellule d'après la fiche Molicel), dont {fr(RESERVE * 100)} % utilisés (réserve à l'atterrissage).

| Version | Puissance | Autonomie calculée | Fourchette (figure de mérite 0,58 à 0,70, rendement 0,78 à 0,82) | Rapportée aux 32 min de l'ancienne version ouverte |
|---|---:|---:|---:|---:|
| Ouvert | {fr(p0)} W | {fr(t0, 1)} min | {fr(bandes['ouvert'][0])} à {fr(bandes['ouvert'][1])} min | **{fr(t0_ref)} min** |
| Fermé | {fr(p1)} W | {fr(t1, 1)} min | {fr(bandes['ferme'][0])} à {fr(bandes['ferme'][1])} min | **{fr(t1_ref)} min** |

Les 32 min annoncés au départ pour la version ouverte, avec le RPLiDAR C1 de 110 g ({fr(M_REF_32)} g au décollage), correspondent à une figure de mérite de {fr(fm32, 2)} avec un rendement de 0,78, une valeur prudente pour des hélices tripales : ce chiffre sert de référence, et les autonomies de la dernière colonne en sont déduites. La coque coûte {fr(100 * (1 - t1 / t0))} % d'autonomie. Ces durées valent pour du vol stationnaire sans vent ; le vent et les manœuvres les réduisent.

## Thermique

Coque : {fr(aire * 1e4)} cm² de surface extérieure, ASA de 1,6 mm, échanges par convection (vent relatif ou souffle des hélices, 2,5 m/s en stationnaire) et par rayonnement. Chaleur dégagée dans la coque en vol, hors Pi : environ {fr(q_int_vol, 1)} W (variateur et contrôleur 3 W, pertes du BEC 1,1 W, caméras 0,6 W, radios et GPS 0,8 W, câbles 0,9 W). Pi 5 : 8 W en détection continue. Le Pi ralentit à partir de 80 °C, et plus fort à 85 °C.

Chemin de la chaleur du Pi : la puce chauffe son Active Cooler ; un bloc d'alu posé sur ses ailettes (côté opposé au ventilateur, pad thermique souple de 1,5 mm) la conduit au radiateur vissé sur le toit. Le ventilateur continue de brasser l'air de la coque. Résistances retenues : puce → Active Cooler {fr(R_PUCE, 1)} K/W, Active Cooler → air de la coque {fr(R_COOLER_AIR, 1)} K/W, Active Cooler → radiateur {fr(R_COOLER_RAD, 1)} K/W.

Température de la puce du Pi / de l'air dans la coque, en régime établi :

| Situation | {entete} |
|---|{"---:|" * len(VARIANTES)}
{lignes_th}

{phrase_radiateur}

Batterie dans la cassette fermée : {fr(i_cel, 1)} A par cellule en vol stationnaire, soit {fr(q_bat)} W de chaleur dans les cellules. Au bout de {fr(t1_ref)} min de vol à 30 °C, les cellules atteignent environ {fr(t_bat)} °C, pour une limite de décharge de 60 °C (fiche Molicel P42A) : la cassette fermée n'est pas un problème, mais il vaut mieux ne pas enchaîner deux vols avec la même batterie sans la laisser refroidir.

## Ce qu'il faut en retenir

- Le télémètre TFmini-S à la place du RPLiDAR C1 allège le drone d'environ 105 g : la version ouverte passe à {fr(m0)} g et environ {fr(t0_ref)} min.
- La coque fermée ajoute {fr(m1 - m0)} g : l'autonomie passe d'environ {fr(t0_ref)} à {fr(t1_ref)} min.
- Les moteurs 3115 pèsent plus lourd que dans la première estimation (environ 118 g pièce au lieu de 75 g) : c'est le premier poste après la batterie.
- Radiateur : avec des ailettes de 6 mm, le Pi atteindrait {fr(res[(VOL, V6)]['puce'])} °C en vol au soleil à 30 °C. Avec des ailettes de 18 mm, il reste vers {fr(res[(VOL, V18)]['puce'])} °C, pour {fr(m1 - m6)} g de plus : c'est la solution retenue sur la maquette. Leur sommet reste 7 mm sous le faisceau du télémètre. Une entrée d'air n'est pas nécessaire en vol.
- Le point sensible est le contact entre le bloc d'alu et les ailettes de l'Active Cooler : s'il est médiocre (2 K/W), le Pi monte à {fr(res[(VOL, VMED)]['puce'])} °C. Il faut un pad souple bien écrasé ; à défaut, remplacer l'Active Cooler par un bloc posé directement sur la puce.
- Coque blanche plutôt que noire : en noir, l'air de la coque prend {fr(res[(VOL, VNOIR)]['air'] - res[(VOL, V18)]['air'])} °C de plus en vol au soleil.
- Au sol, moteurs coupés et en plein soleil, il n'y a plus de flux d'air : avec la détection en marche, le Pi monterait vers {fr(res[(SOL, V18)]['puce'])} °C et ralentirait. Il faut garder le Pi au repos avant le décollage (environ {fr(res[(SOL_REPOS, V18)]['puce'])} °C) et ne lancer la détection qu'en vol.
- Le centre de gravité est {fr(abs(cg1[2] * MM))} mm en arrière du centre sur la version fermée ({fr(abs(cg0[2] * MM))} mm sur l'ouverte). La batterie et sa cassette en expliquent {fr(100 * part_bat)} % : elles sont reculées pour dégager la caméra sol. Les moteurs arrière portent environ 56 % du poids au lieu de 50 %, ce que le contrôleur de vol compense sans difficulté.
- Au premier essai : peser le drone, puis mesurer la température du Pi (`vcgencmd measure_temp`) et celle des cellules après un vol complet.
"""
    with open(SORTIE, "w", encoding="utf-8") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    main()
