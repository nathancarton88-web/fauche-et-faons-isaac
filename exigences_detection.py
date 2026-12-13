"""Traduit les exigences du projet en scores que le détecteur de faons doit atteindre.

Un faon n'est pas vu sur une seule image : il traverse le champ de la caméra nadir pendant
quelques secondes, et l'alerte part après plusieurs détections. Ce module calcule donc :
  * combien d'images voient le faon avant qu'il soit trop tard pour arrêter le tracteur ;
  * le rappel MINIMAL par image pour que le faon soit signalé à temps avec la probabilité visée ;
  * le taux MAXIMAL d'images sans faon où le modèle se trompe, pour le nombre de fausses alarmes visé ;
  * combien d'images de test il faut pour PROUVER ces valeurs (intervalles de confiance).

    python exigences_detection.py            (affiche le bilan avec les valeurs ci-dessous)

Les OBJECTIFS sont des hypothèses : remplacez-les par les valeurs de votre cahier des charges.
"""
import math

# --- Objectifs (à reprendre du cahier des charges) -------------------------------------------
OBJECTIFS = {
    "faons_signales_a_temps": 0.99,   # part des faons qui doivent déclencher l'alerte assez tôt
    "fausses_alarmes_par_heure": 1.0,  # arrêts du tracteur pour rien, au maximum, par heure de fauche
}

# --- Mission (valeurs du site, de fauche_mission_isaac.py et de detection_yolo.py) -------------
MISSION = {
    "vitesse_kmh": 12.0,        # site et calcul de freinage (la simulation roule à 2,2 m/s = 7,9 km/h)
    "cadence_hz": 8.0,          # CADENCE_PI5 : images analysées par seconde sur le Pi 5
    "altitude_m": 6.5,          # CRUISE_ALT
    "avance_drone_m": 9.5,      # TARGET_LEAD_DIST : drone devant la barre de fauche
    "focale_mm": 3.4,           # caméra nadir
    "ouverture_h_mm": 5.10,     # largeur du capteur simulé
    "image_px": (640, 480),     # largeur, hauteur ; la hauteur de l'image suit le sens d'avancement
    "longueur_faon_m": 0.6,     # le faon doit être entièrement dans l'image pour compter
    "latence_radio_s": 0.1,     # hypothèse LoRa, à mesurer
    "reaction_s": 1.0,          # conducteur
    "freinage_s": 0.5,          # compté à pleine vitesse, comme sur le site
    "marge_exigee_m": 0.0,      # distance minimale à garder devant le faon, si le cahier des charges en fixe une
}

# Règles de confirmation réellement codées
REGLES = {
    "pi": {"nom": "Raspberry Pi (pi5_detecteur.py) : 3 images d'affilée", "n": 3, "trou_max": 0},
    # SuiviFaons() : 4 détections, jamais plus de 1,2 s entre deux (9 images à 8 i/s)
    "simulation": {"nom": "Simulation (SuiviFaons) : 4 détections, 1,2 s d'écart au plus", "n": 4, "trou_max": 9},
}


def pc(x, chiffres=1):
    """0.0326 -> '3,3 %'"""
    return f"{x * 100:.{chiffres}f}\u00a0%".replace(".", ",")


def nb(x, chiffres=1):
    """2.014 -> '2,0'"""
    return f"{x:.{chiffres}f}".replace(".", ",")


def geometrie(m=MISSION):
    """Temps et nombre d'images pendant lesquels un faon peut être détecté à temps."""
    v = m["vitesse_kmh"] / 3.6
    largeur, hauteur = m["image_px"]
    fy = largeur * m["focale_mm"] / m["ouverture_h_mm"]
    champ_long = 2 * m["altitude_m"] * (hauteur / 2) / fy            # longueur au sol, sens d'avancement
    champ_large = 2 * m["altitude_m"] * (largeur / 2) / fy
    entree = m["avance_drone_m"] + champ_long / 2 - m["longueur_faon_m"] / 2   # distance faon-barre
    sortie = m["avance_drone_m"] - champ_long / 2 + m["longueur_faon_m"] / 2
    arret = v * (m["latence_radio_s"] + m["reaction_s"] + m["freinage_s"]) + m["marge_exigee_m"]
    limite = max(sortie, arret)          # au-delà, le faon est sorti du champ ou il est trop tard
    duree = max(0.0, (entree - limite) / v)
    return {
        "vitesse_ms": v, "champ_long_m": champ_long, "champ_large_m": champ_large,
        "entree_m": entree, "sortie_m": sortie, "distance_arret_m": arret,
        "duree_s": duree, "images": int(math.floor(duree * m["cadence_hz"])),
    }


def p_signale(rappel, images, n, trou_max):
    """Probabilité de confirmer le faon dans les `images` disponibles, si chaque image le détecte
    avec la probabilité `rappel`, indépendamment des autres (hypothèse optimiste).

    Règle : n détections, avec au plus `trou_max` images manquées entre deux (0 = d'affilée).
    """
    # état : (nb de détections du candidat en cours, images manquées depuis la dernière)
    etats = {(0, 0): 1.0}
    confirme = 0.0
    for _ in range(images):
        suivant = {}
        for (c, g), p in etats.items():
            # détection
            c2 = c + 1 if (c > 0 and g <= trou_max) else 1
            if c2 >= n:
                confirme += p * rappel
            else:
                suivant[(c2, 0)] = suivant.get((c2, 0), 0.0) + p * rappel
            # pas de détection
            g2 = min(g + 1, trou_max + 1)
            cle = (c, g2) if c > 0 else (0, 0)
            suivant[cle] = suivant.get(cle, 0.0) + p * (1 - rappel)
        etats = suivant
    return confirme


def rappel_minimal(objectif, images, n, trou_max):
    """Plus petit rappel par image qui atteint l'objectif (hypothèse d'indépendance)."""
    if p_signale(1.0, images, n, trou_max) < objectif:
        return None  # impossible : pas assez d'images
    bas, haut = 0.0, 1.0
    for _ in range(40):
        mil = (bas + haut) / 2
        if p_signale(mil, images, n, trou_max) >= objectif:
            haut = mil
        else:
            bas = mil
    return haut


def fausses_alarmes_par_heure(q, n, geo, m=MISSION):
    """Fausses alarmes par heure si une image sans faon contient une fausse détection avec la
    probabilité q. Renvoie (cas favorable, cas défavorable) :
      * favorable : erreurs indépendantes d'une image à l'autre, il en faut n d'affilée ;
      * défavorable : l'erreur vient d'un objet du champ (souche, pierre) vu sur toutes les images
        tant qu'il est sous le drone, donc une alarme par objet trompeur rencontré.
    """
    images_h = 3600 * m["cadence_hz"]
    favorable = images_h * (q ** n) * (1 - q)
    defavorable = 3600 * geo["vitesse_ms"] / geo["champ_long_m"] * q
    return favorable, defavorable


def q_maximal(alarmes_h, n, geo, m=MISSION):
    """Taux maximal d'images sans faon avec une fausse détection (favorable, défavorable)."""
    images_h = 3600 * m["cadence_hz"]
    favorable = (alarmes_h / images_h) ** (1 / n)
    defavorable = alarmes_h / (3600 * geo["vitesse_ms"] / geo["champ_long_m"])
    return min(favorable, 1.0), min(defavorable, 1.0)


def wilson(succes, total, z=1.96):
    """Intervalle de confiance à 95 % d'une proportion (méthode de Wilson)."""
    if total == 0:
        return float("nan"), float("nan")
    p = succes / total
    d = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / d
    demi = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / d
    return max(0.0, centre - demi), min(1.0, centre + demi)


def borne_haute(erreurs, total, risque=0.05):
    """Borne haute exacte (unilatérale, 95 %) d'un taux d'erreur observé : erreurs sur total.
    Avec 0 erreur, elle vaut environ 3/total (« règle de trois »)."""
    if total == 0:
        return float("nan")
    if erreurs >= total:
        return 1.0

    def cumul(p):   # P(X <= erreurs) pour une loi binomiale(total, p)
        s, log1p = 0.0, math.log1p(-p)
        for k in range(erreurs + 1):
            s += math.exp(math.lgamma(total + 1) - math.lgamma(k + 1) - math.lgamma(total - k + 1)
                          + k * math.log(p) + (total - k) * log1p)
        return s

    bas, haut = erreurs / total, 1.0
    for _ in range(60):
        mil = (bas + haut) / 2
        if mil <= 0 or cumul(mil) > risque:
            bas = mil
        else:
            haut = mil
    return haut


def borne_haute_poisson(evenements, risque=0.05):
    """Borne haute exacte (unilatérale, 95 %) du nombre moyen d'événements quand on en a compté
    `evenements` (loi de Poisson). Avec 0 événement, elle vaut environ 3."""
    def cumul(lam):   # P(X <= evenements) pour une loi de Poisson(lam)
        terme = total = math.exp(-lam)
        for k in range(1, evenements + 1):
            terme *= lam / k
            total += terme
        return total

    bas, haut = float(evenements), evenements + 10.0 + 10.0 * math.sqrt(evenements + 1)
    for _ in range(80):
        mil = (bas + haut) / 2
        if cumul(mil) > risque:
            bas = mil
        else:
            haut = mil
    return haut


def taille_test_rappel(rappel_vise, rappel_attendu):
    """Nombre de faons à tester pour que la borne basse à 95 % dépasse rappel_vise,
    si le modèle fait réellement rappel_attendu."""
    if rappel_attendu <= rappel_vise:
        return None
    for total in range(10, 200000, 10):
        ok = round(rappel_attendu * total)
        if wilson(ok, total)[0] >= rappel_vise:
            return total
    return None


def taille_test_negatifs(q_vise):
    """Images sans faon à tester pour prouver q <= q_vise (95 %) s'il n'y a AUCUNE erreur (≈ règle de trois)."""
    return math.ceil(math.log(0.05) / math.log(1 - q_vise)) if 0 < q_vise < 1 else None


def bilan(objectifs=OBJECTIFS, m=MISSION):
    geo = geometrie(m)
    lignes = [
        "EXIGENCES SUR LE DÉTECTEUR",
        f"  Vitesse {nb(m['vitesse_kmh'], 0)} km/h ({nb(geo['vitesse_ms'], 2)} m/s), drone à {nb(m['altitude_m'])} m de haut, "
        f"{nb(m['avance_drone_m'])} m devant la barre",
        f"  Champ de la caméra au sol : {nb(geo['champ_long_m'], 2)} m dans le sens d'avancement, "
        f"{nb(geo['champ_large_m'], 2)} m en largeur",
        f"  Le faon entre dans le champ à {nb(geo['entree_m'])} m de la barre ; l'alerte doit partir avant "
        f"{nb(geo['distance_arret_m'])} m (radio + réaction + freinage) et il sort du champ à {nb(geo['sortie_m'])} m",
        f"  => {nb(geo['duree_s'], 2)} s utiles, soit {geo['images']} images analysées à {nb(m['cadence_hz'], 0)} i/s",
        "",
        f"  Objectif : {pc(objectifs['faons_signales_a_temps'])} des faons signalés à temps, "
        f"au plus {nb(objectifs['fausses_alarmes_par_heure'], 1)} fausse alarme par heure",
    ]
    resultat = {"geo": geo, "regles": {}}
    for cle, r in REGLES.items():
        rmin = rappel_minimal(objectifs["faons_signales_a_temps"], geo["images"], r["n"], r["trou_max"])
        qf, qd = q_maximal(objectifs["fausses_alarmes_par_heure"], r["n"], geo, m)
        resultat["regles"][cle] = {"rappel_min": rmin, "q_max_favorable": qf, "q_max_defavorable": qd}
        lignes += [
            "",
            f"  Règle {r['nom']}",
            ("    Rappel par image nécessaire : impossible, pas assez d'images" if rmin is None else
             f"    Rappel par image nécessaire : {pc(rmin)} si les ratés sont indépendants d'une image à l'autre ;"
             f"\n      {pc(objectifs['faons_signales_a_temps'])} si un faon raté l'est sur toutes ses images (faon caché)"),
            f"    Images sans faon avec une fausse détection, au plus : {pc(qf, 2)} (erreurs indépendantes)"
            f" à {pc(qd, 3)} (erreur due à un objet du champ, vu à chaque image)",
        ]
    rv = objectifs["faons_signales_a_temps"]
    q_strict = min(v["q_max_defavorable"] for v in resultat["regles"].values())
    lignes += [
        "",
        "  Taille du jeu de TEST pour le prouver (intervalle de confiance à 95 %)",
        f"    Rappel de {pc(rv, 0)} par faon : il faut au moins "
        f"{taille_test_rappel(rv, min(0.999, rv + (1 - rv) / 2)) or '?'} faons de test si le modèle fait réellement "
        f"{pc(min(0.999, rv + (1 - rv) / 2))}",
        f"    Fausses détections ≤ {pc(q_strict, 3)} : au moins {taille_test_negatifs(q_strict)} images sans faon, "
        "toutes sans erreur",
    ]
    return "\n".join(lignes), resultat


if __name__ == "__main__":
    texte, _ = bilan()
    print(texte)
