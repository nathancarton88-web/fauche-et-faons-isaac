"""Estimation de la perte d'autonomie de la version 10 pouces étanche.

Les dimensions de la coque sont celles du modèle 3D du site (docs/app.js), converties en mm
(1 unité du site = 1 / 0,0066 mm). La référence est l'autonomie du README : 32 min avec le
pack 6S2P (186 Wh).

En vol stationnaire, la puissance des hélices croît comme la masse puissance 1,5
(théorie de Froude, mêmes hélices). L'électronique consomme à peu près la même chose
avec ou sans coque.

    python estimation_etanche.py
"""

MM = 1 / 0.0066  # mm par unité du site

# ---------------------------------------------------------------- masse de référence (g)
# Estimations à partir des fiches constructeur ; à remplacer par la pesée du vrai drone.
REFERENCE = {
    "châssis Mark4 10 pouces": 230,
    "4 moteurs 3115": 300,
    "4 hélices 10 pouces": 64,
    "contrôleur de vol + variateur": 25,
    "Raspberry Pi 5 + refroidisseur": 66,
    "LiDAR RPLiDAR C1": 110,
    "2 caméras IMX708": 8,
    "GPS M10 + mât": 20,
    "Heltec LoRa + antenne": 15,
    "récepteur ExpressLRS": 3,
    "convertisseur BEC12S-PRO": 5,
    "batterie 6S2P P42A (12 x 70 g + câbles)": 880,
    "câbles, visserie, sangles, pieds, supports": 80,
}

# ---------------------------------------------------------------- coque (dimensions du site)
def boite(lx, ly, lz):
    """surface d'une boîte fermée, dimensions en unités du site -> cm²"""
    x, y, z = lx * MM, ly * MM, lz * MM
    return 2 * (x * y + x * z + y * z) / 100


PACK_H, BAS_COQUE = 0.292, -0.019 - 0.014
COQUE = {
    "coque principale": boite(0.47, 0.415 - BAS_COQUE, 1.08),
    "avant (sous le LiDAR)": boite(0.40, 0.26 - BAS_COQUE, 0.40) - 2 * (0.40 * MM) * ((0.26 - BAS_COQUE) * MM) / 100,
    "boîtier batterie": boite(0.60, 0.026 + PACK_H + 0.04, 1.06),
    "boîtier caméra sol": boite(0.25, 0.10, 0.25),
    "boîtier caméra arrière": boite(0.25, 0.10, 0.24),
    "dôme GPS": boite(0.19, 0.09, 0.18),
}
PAROI_CM = 0.16          # 1,6 mm : 4 périmètres de 0,4 mm, étanche sans remplissage
DENSITE_PETG = 1.27      # g/cm³
ACCESSOIRES = {
    "joints TPU": 15,
    "radiateur alu à ailettes": 27,
    "vitres caméras (polycarbonate)": 4,
    "presse-étoupes (4)": 12,
    "inserts et vis": 15,
    "vernis de tropicalisation": 5,
}

# ---------------------------------------------------------------- énergie
ENERGIE_WH = 186
UTILE = 0.85             # on atterrit avec ~15 % de réserve
AUTONOMIE_REF_MIN = 32   # README
P_ELEC_W = 8 + 1.15 + 3  # Pi 5 en charge, LiDAR (fiche Slamtec), FC/caméras/GPS/radios


def main():
    m0 = sum(REFERENCE.values())
    surface = sum(COQUE.values())
    m_coque = surface * PAROI_CM * DENSITE_PETG
    m_acc = sum(ACCESSOIRES.values())
    m1 = m0 + m_coque + m_acc

    e = ENERGIE_WH * UTILE
    p0 = e / (AUTONOMIE_REF_MIN / 60)
    p_helices0 = p0 - P_ELEC_W
    p1 = p_helices0 * (m1 / m0) ** 1.5 + P_ELEC_W
    t1 = e / p1 * 60

    print(f"Masse de référence      : {m0:5.0f} g")
    for k, v in COQUE.items():
        print(f"  {k:24s} {v:6.0f} cm²")
    print(f"Coque PETG ({surface:.0f} cm², 1,6 mm) : {m_coque:5.0f} g")
    print(f"Accessoires d'étanchéité : {m_acc:5.0f} g")
    print(f"Masse version étanche   : {m1:5.0f} g  (+{m1 - m0:.0f} g, +{100 * (m1 / m0 - 1):.0f} %)")
    print(f"Puissance en stationnaire : {p0:.0f} W -> {p1:.0f} W")
    print(f"Autonomie : {AUTONOMIE_REF_MIN} min -> {t1:.1f} min (-{AUTONOMIE_REF_MIN - t1:.1f} min, -{100 * (1 - t1 / AUTONOMIE_REF_MIN):.0f} %)")
    for paroi in (0.12, 0.2):
        m = m0 + surface * paroi * DENSITE_PETG + m_acc
        t = e / (p_helices0 * (m / m0) ** 1.5 + P_ELEC_W) * 60
        print(f"  avec des parois de {paroi * 10:.1f} mm : {m - m0:.0f} g en plus, {t:.1f} min")


if __name__ == "__main__":
    main()
