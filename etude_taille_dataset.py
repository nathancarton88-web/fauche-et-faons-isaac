"""Combien d'images faut-il pour entraîner le détecteur de faons ?

Entraîne YOLO26n plusieurs fois sur une partie seulement des images d'entraînement
(250, 500, 1000, 2000, puis toutes), avec les mêmes réglages que entrainer_faon.py, et compare
les modèles sur LES MÊMES 500 images de validation. Chaque modèle est aussi jugé au seuil de
confiance réellement utilisé en mission (0,45), puis comparé aux exigences de exigences_detection.py.

    .\\venv_yolo\\Scripts\\python.exe etude_taille_dataset.py
    .\\venv_yolo\\Scripts\\python.exe etude_taille_dataset.py --tailles 500 1000 3000 --graines 0 1
    .\\venv_yolo\\Scripts\\python.exe etude_taille_dataset.py --reevaluer   (remesure sans réentraîner)

Ferme Isaac Sim avant. Compter 3 à 4 h sur la RTX 3080 pour les 5 tailles. Le script peut être
arrêté (Ctrl+C) et relancé : il reprend aux modèles qui manquent.

Résultats dans entrainements/etude_dataset/ :
  resultats.csv  une ligne par modèle, au seuil de confiance de la mission
  seuils.csv     les mêmes modèles à d'autres seuils de confiance (0,25 à 0,65)
  courbes.png    rappel et fausses détections selon le nombre d'images
  resume.txt     le bilan affiché à la fin

Préparation des images (--preparation) : par défaut « pi », l'image est complétée en carré 640x640 comme
le fait le modèle NCNN sur le Raspberry Pi. Sur l'image brute 640x480 (« brute »), un fichier .pt dessine
des cadres trop grands : diagnostic_detection.py le montre.

Deux rappels sont donnés : « rappel_seuil » (cadre bien placé, recouvrement >= 50 %) et « rappel_mission »
(au moins un cadre posé sur le faon, recouvrement >= 10 %). C'est le second qui déclenche l'alerte en
mission ; c'est lui qui est comparé aux exigences.

Les petits jeux voient chaque image plus souvent : le nombre d'époques est augmenté pour garder
à peu près le même nombre d'étapes d'entraînement que la référence (80 époques sur tout le jeu),
avec au plus --epoques-max époques et l'arrêt anticipé habituel (patience 25).
"""
import argparse
import csv
import json
import math
import os
import random
import time

import exigences_detection as ex
from detection_yolo import CONFIANCE, MODELE_BASE
from entrainer_faon import AUGMENTATIONS, EPOQUES, PATIENCE

DOSSIER = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(DOSSIER, "entrainements", "etude_dataset")
EXTENSIONS = (".jpg", ".jpeg", ".png")
# Taille du faon dans l'image (plus grand côté du cadre). À 6,5 m d'altitude, un faon fait ~40 px.
CLASSES_TAILLE = (("petits", 0, 36), ("moyens", 36, 50), ("grands", 50, 10_000))
SEUIL_BAS = 0.05                          # prédictions gardées pour balayer les seuils
SEUILS = (0.25, 0.35, 0.45, 0.55, 0.65)   # seuils de confiance comparés dans seuils.csv
ENTIERS = {"taille", "graine", "epoques_prevues", "epoques_faites", "faons", "faons_trouves", "faons_vus",
           "images_sans_faon", "images_sans_faon_avec_erreur"}
PREPARATIONS = {
    "pi": "image complétée en carré 640x640, comme le modèle NCNN du Raspberry Pi",
    "brute": "image brute 640x480, comme predict() avec un fichier .pt",
    "validation": "image bordée de 16 px de gris, comme la validation Ultralytics",
}
COLONNES_SEUILS = ["taille", "graine", "seuil", "faons", "faons_trouves", "rappel_seuil", "rappel_bas",
                   "faons_vus", "rappel_mission", "rappel_mission_bas",
                   "images_sans_faon", "images_sans_faon_avec_erreur", "q", "q_haut", "fausses_par_image"]
COLONNES = [
    "taille", "graine", "epoques_prevues", "epoques_faites", "duree_min",
    "map50", "map50_95", "precision", "rappel",
    "faons", "faons_trouves", "rappel_seuil", "rappel_bas", "rappel_haut",
    "faons_vus", "rappel_mission", "rappel_mission_bas", "rappel_mission_haut",
    "rappel_petits", "rappel_moyens", "rappel_grands",
    "images_sans_faon", "images_sans_faon_avec_erreur", "q", "q_bas", "q_haut", "fausses_par_image",
    "p_signale_pi", "p_signale_simulation", "alarmes_h_favorable", "alarmes_h_defavorable",
]


# ---------------------------------------------------------------------------------------------
# Jeu de données
# ---------------------------------------------------------------------------------------------
def chemin_label(image):
    tete, nom = os.path.split(image)
    parent, lot = os.path.split(tete)
    racine = os.path.dirname(parent)
    return os.path.join(racine, "labels", lot, os.path.splitext(nom)[0] + ".txt")


def lire_labels(image):
    """Cadres annotés au format YOLO normalisé : [(cx, cy, l, h), ...]."""
    chemin = chemin_label(image)
    if not os.path.isfile(chemin):
        return []
    boites = []
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            morceaux = ligne.split()
            if len(morceaux) == 5:
                boites.append(tuple(float(v) for v in morceaux[1:]))
    return boites


def lister(dossier):
    return sorted(os.path.join(dossier, n) for n in os.listdir(dossier) if n.lower().endswith(EXTENSIONS))


def sous_ensembles(images, tailles, graine):
    """Sous-ensembles emboîtés (500 contient 250, etc.) qui gardent la part d'images sans faon."""
    avec = [i for i in images if lire_labels(i)]
    sans = [i for i in images if not lire_labels(i)]
    alea = random.Random(graine)
    alea.shuffle(avec)
    alea.shuffle(sans)
    part_sans = len(sans) / len(images)
    lots = {}
    for n in tailles:
        n_sans = round(n * part_sans)
        lots[n] = avec[: n - n_sans] + sans[:n_sans]
    return lots


def ecrire_yaml(nom, images_train, dossier_val):
    dossier = os.path.join(SORTIE, "listes")
    os.makedirs(dossier, exist_ok=True)
    liste = os.path.join(dossier, f"{nom}.txt")
    with open(liste, "w", encoding="utf-8") as f:
        f.write("\n".join(os.path.abspath(i) for i in images_train) + "\n")
    yaml = os.path.join(dossier, f"{nom}.yaml")
    with open(yaml, "w", encoding="utf-8") as f:
        f.write(f"train: {os.path.abspath(liste)}\nval: {os.path.abspath(dossier_val)}\nnames:\n  0: faon\n")
    return yaml


def yaml_validation(dossier_val):
    """Fichier de données qui ne sert qu'à la validation (même dossier pour train et val)."""
    dossier = os.path.join(SORTIE, "listes")
    os.makedirs(dossier, exist_ok=True)
    yaml = os.path.join(dossier, "validation.yaml")
    with open(yaml, "w", encoding="utf-8") as f:
        f.write(f"train: {os.path.abspath(dossier_val)}\nval: {os.path.abspath(dossier_val)}\nnames:\n  0: faon\n")
    return yaml


# ---------------------------------------------------------------------------------------------
# Entraînement et évaluation
# ---------------------------------------------------------------------------------------------
def entrainer(yaml, nom, epoques, graine, a):
    from ultralytics import YOLO

    debut = time.time()
    modele = YOLO(MODELE_BASE)
    modele.train(
        data=yaml, epochs=epoques, imgsz=a.imgsz, batch=a.batch, device=a.device, workers=0,
        project=SORTIE, name=nom, exist_ok=True, seed=graine, deterministic=True, plots=False,
        patience=PATIENCE, **AUGMENTATIONS,
    )
    faites = 0
    resultats = os.path.join(str(modele.trainer.save_dir), "results.csv")
    if os.path.isfile(resultats):
        with open(resultats, encoding="utf-8") as f:
            faites = max(0, sum(1 for _ in f) - 1)
    return str(modele.trainer.best), faites, (time.time() - debut) / 60


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def predire(modele, chemins, a, conf):
    """Pour chaque image : (chemin, (hauteur, largeur), cadres xyxy, confiances), dans les coordonnées
    de l'image d'origine, avec la préparation choisie (--preparation)."""
    if a.preparation == "validation":
        import cv2
        for chemin in chemins:
            img = cv2.imread(chemin)
            bord = cv2.copyMakeBorder(img, 16, 16, 16, 16, cv2.BORDER_CONSTANT, value=(114, 114, 114))
            res = modele.predict(bord, imgsz=a.imgsz + 32, conf=conf, device=a.device, verbose=False)[0]
            cadres = [[x1 - 16, y1 - 16, x2 - 16, y2 - 16] for x1, y1, x2, y2 in res.boxes.xyxy.tolist()]
            yield chemin, img.shape[:2], cadres, res.boxes.conf.tolist()
        return
    for k in range(0, len(chemins), 32):
        lot = chemins[k:k + 32]
        resultats = modele.predict(lot, imgsz=a.imgsz, conf=conf, device=a.device, verbose=False,
                                   rect=a.preparation == "brute")
        for chemin, res in zip(lot, resultats):
            yield chemin, res.orig_shape, res.boxes.xyxy.tolist(), res.boxes.conf.tolist()


def apparier(images_val, modele, a):
    """Prédit une seule fois avec un seuil très bas, puis apparie chaque prédiction à un faon annoté
    (de la plus confiante à la moins confiante, recouvrement >= a.iou). Ce classement ne dépend
    pas du seuil : un seuil plus haut retire seulement les prédictions de queue.

    Renvoie une liste par image : (confiances des faons annotés trouvés ou None, classes de taille,
    confiances des fausses détections, meilleure confiance d'un cadre posé sur chaque faon ou None)."""
    images = []
    for chemin, (h, l), cadres, confs in predire(modele, images_val, a, SEUIL_BAS):
        verites = [((cx - w / 2) * l, (cy - hh / 2) * h, (cx + w / 2) * l, (cy + hh / 2) * h)
                   for cx, cy, w, hh in lire_labels(chemin)]
        trouve = [None] * len(verites)
        vus = [None] * len(verites)
        fausses = []
        for boite, conf in sorted(zip(cadres, confs), key=lambda p: -p[1]):
            meilleur, idx = 0.0, None
            for j, v in enumerate(verites):
                r = iou(boite, v)
                if r >= 0.1 and vus[j] is None:
                    vus[j] = conf          # premier cadre (le plus confiant) posé sur ce faon
                if trouve[j] is None and r > meilleur:
                    meilleur, idx = r, j
            if idx is not None and meilleur >= a.iou:
                trouve[idx] = conf
            else:
                fausses.append(conf)
        tailles = []
        for v in verites:
            cote = max(v[2] - v[0], v[3] - v[1])
            tailles.append(next(nom for nom, mini, maxi in CLASSES_TAILLE if mini <= cote < maxi))
        images.append((trouve, tailles, fausses, vus))
    return images


def scores_au_seuil(images, seuil):
    faons = trouves = vus = sans = sans_erreur = fausses = 0
    par_taille = {nom: [0, 0] for nom, _, _ in CLASSES_TAILLE}
    for trouve, tailles, fp, vu in images:
        vus += sum(c is not None and c >= seuil for c in vu)
        for conf, cl in zip(trouve, tailles):
            ok = conf is not None and conf >= seuil
            faons += 1
            trouves += ok
            par_taille[cl][0] += 1
            par_taille[cl][1] += ok
        erreurs = sum(c >= seuil for c in fp)
        fausses += erreurs
        if not trouve:
            sans += 1
            sans_erreur += erreurs > 0
    r = {"faons": faons, "faons_trouves": trouves,
         "rappel_seuil": trouves / faons if faons else float("nan"),
         "images_sans_faon": sans, "images_sans_faon_avec_erreur": sans_erreur,
         "q": sans_erreur / sans if sans else float("nan"),
         "fausses_par_image": fausses / len(images) if images else float("nan")}
    r["rappel_bas"], r["rappel_haut"] = ex.wilson(trouves, faons)
    r["faons_vus"] = vus
    r["rappel_mission"] = vus / faons if faons else float("nan")
    r["rappel_mission_bas"], r["rappel_mission_haut"] = ex.wilson(vus, faons)
    r["q_bas"], r["q_haut"] = ex.wilson(sans_erreur, sans)
    for nom, (total, ok) in par_taille.items():
        r[f"rappel_{nom}"] = ok / total if total else float("nan")
    return r


def evaluer(poids, yaml, images_val, a):
    """Scores Ultralytics habituels + scores au seuil de la mission et à d'autres seuils.
    yaml : fichier de données dont le « val » pointe sur les images de validation."""
    from ultralytics import YOLO

    modele = YOLO(poids)
    score = modele.val(data=yaml, imgsz=a.imgsz, device=a.device, plots=False, verbose=False,
                       project=SORTIE, name="validation", exist_ok=True)
    r = {"map50": score.box.map50, "map50_95": score.box.map, "precision": score.box.mp, "rappel": score.box.mr}
    images = apparier(images_val, modele, a)
    r.update(scores_au_seuil(images, a.conf))
    seuils = {s: scores_au_seuil(images, s) for s in sorted(set(SEUILS) | {a.conf})}
    return r, seuils


def consequences(r, geo):
    """Ce que les scores par image donnent sur une mission (voir exigences_detection.py)."""
    for cle, regle in ex.REGLES.items():
        r[f"p_signale_{cle}"] = ex.p_signale(r["rappel_mission_bas"], geo["images"], regle["n"], regle["trou_max"])
    r["alarmes_h_favorable"], r["alarmes_h_defavorable"] = ex.fausses_alarmes_par_heure(
        r["q_haut"], ex.REGLES["pi"]["n"], geo)
    return r


# ---------------------------------------------------------------------------------------------
# Résultats
# ---------------------------------------------------------------------------------------------
def lire_csv(chemin):
    if not os.path.isfile(chemin):
        return []
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        lignes = list(csv.DictReader(f, delimiter=";"))
    for ligne in lignes:
        for k, v in ligne.items():
            ligne[k] = float(v.replace(",", ".")) if v not in ("", None) else float("nan")
            if k in ENTIERS and not math.isnan(ligne[k]):
                ligne[k] = int(ligne[k])
    return lignes


def ecrire_csv(chemin, lignes, colonnes=COLONNES):
    """Point-virgule et virgule décimale : s'ouvre directement dans Excel en français."""
    with open(chemin, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(colonnes)
        for ligne in sorted(lignes, key=lambda l: (l["taille"], l["graine"], l.get("seuil", 0))):
            valeurs = [ligne.get(c, float("nan")) for c in colonnes]
            w.writerow([v if c in ENTIERS and not (isinstance(v, float) and math.isnan(v))
                        else f"{v:.5f}".replace(".", ",") for c, v in zip(colonnes, valeurs)])


def moyennes(lignes):
    par_taille = {}
    for ligne in lignes:
        par_taille.setdefault(ligne["taille"], []).append(ligne)
    resume = []
    for n in sorted(par_taille):
        groupe = par_taille[n]
        m = {"taille": n, "modeles": len(groupe)}
        for c in COLONNES[2:]:
            vals = [g.get(c, float("nan")) for g in groupe]
            vals = [v for v in vals if not math.isnan(v)]
            m[c] = sum(vals) / len(vals) if vals else float("nan")
        # pour les intervalles, on cumule les comptes de toutes les graines
        m["rappel_bas"], m["rappel_haut"] = ex.wilson(sum(g["faons_trouves"] for g in groupe),
                                                       sum(g["faons"] for g in groupe))
        m["rappel_mission_bas"], m["rappel_mission_haut"] = ex.wilson(sum(g["faons_vus"] for g in groupe),
                                                                       sum(g["faons"] for g in groupe))
        m["q_bas"], m["q_haut"] = ex.wilson(sum(g["images_sans_faon_avec_erreur"] for g in groupe),
                                             sum(g["images_sans_faon"] for g in groupe))
        resume.append(m)
    return resume


def tracer(resume, lignes, exig, chemin, note="", conf=CONFIANCE):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    encre, encre2, grille, serie, bande = "#191919", "#666666", "#e6e6e6", "#257de0", "#cce3fd"
    tailles = [m["taille"] for m in resume]

    def etiquette(ax, y, texte, couleur, gauche=False, dessous=False):
        """Nom d'une ligne d'objectif, posé à une extrémité, sur fond blanc."""
        ax.annotate(texte, (0.01 if gauche else 0.99, y), xycoords=("axes fraction", "data"),
                    xytext=(0, -5 if dessous else 5), textcoords="offset points",
                    ha="left" if gauche else "right", va="top" if dessous else "bottom", fontsize=8, color=couleur,
                    bbox=dict(boxstyle="square,pad=0.15", facecolor="white", edgecolor="none"), zorder=3.5)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6), dpi=150)
    for ax in (ax1, ax2):
        ax.set_xscale("log")
        ax.set_xticks(tailles)
        ax.set_xticklabels([str(t) for t in tailles])
        ax.minorticks_off()
        ax.grid(axis="y", color=grille, linewidth=0.8)
        ax.set_axisbelow(True)
        for cote in ("top", "right"):
            ax.spines[cote].set_visible(False)
        for cote in ("left", "bottom"):
            ax.spines[cote].set_color(encre2)
        ax.tick_params(colors=encre2, labelsize=9)
        ax.set_xlabel("Images d'entraînement", color=encre2, fontsize=9)

    # Faons avec au moins un cadre posé dessus, au seuil de la mission
    ax1.fill_between(tailles, [m["rappel_mission_bas"] * 100 for m in resume],
                     [m["rappel_mission_haut"] * 100 for m in resume], color=bande, linewidth=0)
    if len({l["graine"] for l in lignes}) > 1:
        ax1.scatter([l["taille"] for l in lignes], [l.get("rappel_mission", float("nan")) * 100 for l in lignes],
                    s=10, color=serie, alpha=0.45, linewidths=0, zorder=3)
    ax1.plot(tailles, [m["rappel_mission"] * 100 for m in resume], color=serie, linewidth=2, marker="o",
             markersize=6, markeredgecolor="white", markeredgewidth=1.5, zorder=4)
    rmin = exig["regles"]["pi"]["rappel_min"]
    if rmin:
        ax1.axhline(rmin * 100, color=encre2, linewidth=1, linestyle=(0, (4, 3)))
        etiquette(ax1, rmin * 100, f"minimum si les ratés sont dus au hasard ({ex.pc(rmin, 0)})", encre2)
    ax1.axhline(ex.OBJECTIFS["faons_signales_a_temps"] * 100, color=encre, linewidth=1, linestyle=(0, (1, 2)))
    etiquette(ax1, ex.OBJECTIFS["faons_signales_a_temps"] * 100,
              f"minimum pour un faon caché ({ex.pc(ex.OBJECTIFS['faons_signales_a_temps'], 0)})", encre, gauche=True)
    bas = min([m["rappel_mission_bas"] * 100 for m in resume] + [(rmin or 1) * 100]) - 3
    ax1.set_ylim(max(0, bas), 101.5)
    ax1.set_title(f"Faons avec un cadre posé dessus, au seuil {ex.nb(conf, 2)} (%)", loc="left",
                  fontsize=11, color=encre)

    # Images sans faon avec au moins une fausse détection
    ax2.fill_between(tailles, [m["q_bas"] * 100 for m in resume], [m["q_haut"] * 100 for m in resume],
                     color=bande, linewidth=0)
    ax2.plot(tailles, [m["q"] * 100 for m in resume], color=serie, linewidth=2, marker="o", markersize=6,
             markeredgecolor="white", markeredgewidth=1.5, zorder=4)
    qf = exig["regles"]["pi"]["q_max_favorable"]
    qd = exig["regles"]["pi"]["q_max_defavorable"]
    ax2.axhline(qf * 100, color=encre2, linewidth=1, linestyle=(0, (4, 3)))
    etiquette(ax2, qf * 100, f"maximum si les erreurs sont dues au hasard ({ex.pc(qf, 1)})", encre2)
    ax2.axhline(qd * 100, color=encre, linewidth=1, linestyle=(0, (1, 2)))
    haut2 = max([m["q_haut"] * 100 for m in resume] + [qf * 100 * 4]) * 1.15
    ax2.set_ylim(0, haut2)
    # la ligne est collée à zéro : son nom est posé au-dessus des résultats, relié par un trait vertical
    plus_haut = max(m["q_haut"] * 100 for m in resume)
    y_texte = max(plus_haut + (haut2 - plus_haut) * 0.35, qf * 100 * 1.8)
    ax2.annotate(f"maximum pour un objet trompeur ({ex.pc(qd, 2)})", xy=(0.03, qd * 100),
                 xycoords=("axes fraction", "data"), xytext=(0.03, y_texte),
                 textcoords=("axes fraction", "data"), ha="left", va="bottom", fontsize=8, color=encre,
                 arrowprops=dict(arrowstyle="-", color=encre, linewidth=0.8, shrinkA=0, shrinkB=0,
                                 relpos=(0, 0)),
                 bbox=dict(boxstyle="square,pad=0.15", facecolor="white", edgecolor="none"), zorder=3.5)
    ax2.set_title("Images sans faon avec une fausse détection (%)", loc="left", fontsize=11, color=encre)

    n_val = int(resume[-1]["faons"]) if resume else 0
    fig.text(0.01, 0.01, f"Bande claire : intervalle de confiance à 95 % ({n_val} faons de validation). "
             f"Règle du Raspberry Pi : 3 images d'affilée. Objectifs : exigences_detection.py.\n{note}",
             fontsize=8, color=encre2, linespacing=1.5)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(chemin, facecolor="white")
    plt.close(fig)


def palier(resume):
    """Plus petite taille à partir de laquelle les tailles suivantes gagnent moins d'un point."""
    for i, m in enumerate(resume):
        suite = resume[i:]
        if (max(x["rappel_mission"] for x in suite) - m["rappel_mission"] < 0.01
                and max(x["map50"] for x in suite) - m["map50"] < 0.01):
            return m
    return resume[-1]


def seuil_conseille(lignes_seuils, n, rmin):
    """Seuil le plus haut (donc le moins de fausses détections) qui garde le rappel minimal."""
    choix = None
    for s in sorted({l["seuil"] for l in lignes_seuils if l["taille"] == n}):
        groupe = [l for l in lignes_seuils if l["taille"] == n and l["seuil"] == s]
        bas, _ = ex.wilson(sum(l.get("faons_vus", l["faons_trouves"]) for l in groupe), sum(l["faons"] for l in groupe))
        sans = sum(l["images_sans_faon"] for l in groupe)
        q = sum(l["images_sans_faon_avec_erreur"] for l in groupe) / sans if sans else float("nan")
        if rmin is not None and bas >= rmin:
            choix = (s, bas, q)
    return choix


def bilan(resume, exig, geo, lignes_seuils, preparation, conf=CONFIANCE):
    obj = ex.OBJECTIFS["faons_signales_a_temps"]
    rmin = exig["regles"]["pi"]["rappel_min"]
    qf = exig["regles"]["pi"]["q_max_favorable"]
    qd = exig["regles"]["pi"]["q_max_defavorable"]
    t = ["RÉSULTATS PAR TAILLE (seuil de confiance %s, mêmes images de validation)" % ex.nb(conf, 2),
         f"Préparation des images : {PREPARATIONS[preparation]}",
         "Cadre juste : recouvrement >= 50 %. En mission : au moins un cadre posé sur le faon (>= 10 %).", ""]
    t.append(f"{'images':>7} {'modèles':>7} {'mAP50':>6} {'cadre juste':>12} {'en mission':>19} "
             f"{'erreurs/img sans faon':>22}")
    for m in resume:
        t.append(f"{m['taille']:>7} {m['modeles']:>7} {ex.nb(m['map50'], 3):>6} {ex.pc(m['rappel_seuil']):>12} "
                 f"{ex.pc(m['rappel_mission']):>7} [{ex.pc(m['rappel_mission_bas'], 0)}-"
                 f"{ex.pc(m['rappel_mission_haut'], 0)}] {ex.pc(m['q']):>9} [{ex.pc(m['q_bas'], 1)}-{ex.pc(m['q_haut'], 1)}]")
    t += ["", "LECTURE"]
    pal = palier(resume)
    if pal is resume[-1] and len(resume) > 1:
        t.append(f"  Le rappel ou le mAP50 progresse encore jusqu'à {pal['taille']} images : "
                 "plus d'images aideraient probablement.")
    else:
        t.append(f"  À partir de {pal['taille']} images, en ajouter fait gagner moins d'un point "
                 "(rappel en mission et mAP50).")
    for m in resume:
        ok_hasard = rmin is not None and m["rappel_mission_bas"] >= rmin
        ok_cache = m["rappel_mission_bas"] >= obj
        if ok_cache:
            m["verdict_rappel"] = "atteint même pour des faons cachés"
        elif ok_hasard:
            m["verdict_rappel"] = "atteint si les ratés sont dus au hasard, pas prouvé pour des faons cachés"
        else:
            m["verdict_rappel"] = "insuffisant"
    premier = next((m for m in resume if m["verdict_rappel"] != "insuffisant"), None)
    seuil = ex.nb(conf, 2)
    if premier:
        t.append(f"  Au seuil {seuil}, plus petit jeu qui atteint le rappel minimal (borne basse à 95 %) : "
                 f"{premier['taille']} images ({premier['verdict_rappel']}).")
    else:
        t.append(f"  Au seuil {seuil}, aucun jeu n'atteint le rappel minimal ({ex.pc(rmin or 1, 0)} par image). "
                 "Les lignes suivantes disent si un autre seuil suffit.")
    for m in resume:
        choix = seuil_conseille(lignes_seuils, m["taille"], rmin)
        if choix:
            t.append(f"  {m['taille']} images : seuil le plus haut qui garde le rappel minimal = {ex.nb(choix[0], 2)} "
                     f"(rappel ≥ {ex.pc(choix[1], 0)}, images sans faon avec erreur {ex.pc(choix[2])}).")
        else:
            t.append(f"  {m['taille']} images : aucun seuil entre {ex.nb(min(SEUILS), 2)} et {ex.nb(max(SEUILS), 2)} "
                     "ne garde le rappel minimal.")
    q_ok = [m for m in resume if m["q_haut"] <= qf]
    t.append(f"  Fausses détections : objectif {ex.pc(qf, 1)} (au hasard) à {ex.pc(qd, 3)} (objet trompeur). "
             + (f"Prouvé pour le cas favorable dès {q_ok[0]['taille']} images." if q_ok else
                "Pas prouvé, même dans le cas favorable."))
    neg = int(resume[-1]["images_sans_faon"])
    t.append(f"  Avec {neg} images sans faon en validation, on ne peut pas prouver mieux que "
             f"{ex.pc(3 / max(neg, 1), 1)} : il en faudrait {ex.taille_test_negatifs(qd)} pour le cas défavorable.")
    t += ["", "LIMITES",
          "  Toutes les images viennent de la même prairie simulée : un palier ici veut dire que d'autres images",
          "  du MÊME générateur n'apportent plus rien, pas que le modèle marchera sur de vraies photos.",
          "  Les 500 images de validation servent aussi à choisir la meilleure époque (best.pt) : léger optimisme.",
          "  Un seul entraînement par taille peut varier de ±1 point ; --graines 0 1 2 répète chaque taille."]
    return "\n".join(t)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--data", default=os.path.join(DOSSIER, "dataset_faons"),
                   help="dossier du jeu d'images (images/train, images/val, labels/...)")
    p.add_argument("--tailles", type=int, nargs="+", default=[250, 500, 1000, 2000, 0],
                   help="nombres d'images d'entraînement ; 0 = toutes")
    p.add_argument("--graines", type=int, nargs="+", default=[0], help="une série d'entraînements par graine")
    p.add_argument("--epoques-ref", type=int, default=EPOQUES, help="époques de la référence sur tout le jeu")
    p.add_argument("--epoques-max", type=int, default=300)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--device", default="0", help="0 = carte graphique, cpu sinon")
    p.add_argument("--conf", type=float, default=CONFIANCE, help="seuil de confiance de la mission")
    p.add_argument("--iou", type=float, default=0.5, help="recouvrement minimal pour compter un faon trouvé")
    p.add_argument("--reference", help="réutilise ce modèle (ex. modeles/faon_yolo26n.pt) pour « toutes les images »,"
                                       " s'il a été entraîné sur ce même jeu")
    p.add_argument("--refaire", action="store_true", help="réentraîne même les tailles déjà faites")
    p.add_argument("--reevaluer", action="store_true",
                   help="remesure tous les modèles déjà entraînés, sans les réentraîner")
    p.add_argument("--preparation", choices=sorted(PREPARATIONS), default="pi",
                   help="façon de préparer l'image avant le modèle (défaut : comme le Pi)")
    a = p.parse_args()

    dossier_train = os.path.join(a.data, "images", "train")
    dossier_val = os.path.join(a.data, "images", "val")
    if not (os.path.isdir(dossier_train) and os.path.isdir(dossier_val)):
        raise SystemExit("Jeu d'images absent. Lance d'abord : fauche_mission_isaac.py --dataset 3500")
    images_train, images_val = lister(dossier_train), lister(dossier_val)
    total = len(images_train)
    tailles = sorted({total if n in (0, None) or n > total else n for n in a.tailles})
    os.makedirs(SORTIE, exist_ok=True)

    texte_exig, exig = ex.bilan()
    geo = exig["geo"]
    print(texte_exig, "\n")
    print(f"[ÉTUDE] {total} images d'entraînement, {len(images_val)} de validation ; tailles {tailles}, "
          f"graines {a.graines}")

    chemin_csv = os.path.join(SORTIE, "resultats.csv")
    chemin_seuils = os.path.join(SORTIE, "seuils.csv")
    chemin_etat = os.path.join(SORTIE, "etude.json")
    lignes = [] if a.refaire else lire_csv(chemin_csv)
    lignes_seuils = [] if a.refaire else lire_csv(chemin_seuils)
    etat = {}
    if os.path.isfile(chemin_etat) and not a.refaire:
        with open(chemin_etat, encoding="utf-8") as f:
            etat = json.load(f)
    elif lignes:
        etat = {"preparation": "brute"}   # études lancées avant l'option --preparation
    etat.setdefault("poids", {})
    conf_existante = etat.get("conf", 0.45)   # études lancées avant que le seuil soit mémorisé : 0,45
    if lignes and not a.reevaluer and (etat.get("preparation") != a.preparation or abs(conf_existante - a.conf) > 1e-9):
        raise SystemExit(
            f"Les résultats existants ont été mesurés au seuil {ex.nb(conf_existante, 2)}, sur "
            f"l'{PREPARATIONS[etat.get('preparation', 'brute')]}.\n"
            f"Demandé : seuil {ex.nb(a.conf, 2)}, {PREPARATIONS[a.preparation]}.\n"
            "Pour ne pas mélanger deux façons de mesurer, relancez avec --reevaluer : tous les modèles déjà "
            "entraînés seront remesurés, sans être réentraînés.")

    def sauver_etat():
        etat["preparation"] = a.preparation
        etat["conf"] = a.conf
        with open(chemin_etat, "w", encoding="utf-8") as f:
            json.dump(etat, f, ensure_ascii=False, indent=1)

    yaml_val = yaml_validation(dossier_val)
    a_faire = [(n, g) for g in a.graines for n in tailles]
    if a.reevaluer:
        a_faire += sorted({(l["taille"], l["graine"]) for l in lignes} - set(a_faire))
    lots = {}
    for n, graine in sorted(a_faire, key=lambda x: (x[1], x[0])):
        nom = f"n{n:05d}_g{graine}"
        ancienne = next((l for l in lignes if (l["taille"], l["graine"]) == (n, graine)), None)
        if ancienne and not a.reevaluer:
            print(f"[ÉTUDE] {n} images, graine {graine} : déjà fait")
            continue
        poids_etude = os.path.join(SORTIE, nom, "weights", "best.pt")
        if a.reference and n == total and graine == a.graines[0]:
            print(f"[ÉTUDE] {n} images : modèle de référence {a.reference}")
            poids, epoques, faites, duree = a.reference, a.epoques_ref, float("nan"), float("nan")
        elif ancienne:
            poids = etat["poids"].get(nom) or poids_etude
            if not os.path.isfile(poids):
                print(f"[ÉTUDE] {n} images, graine {graine} : modèle introuvable ({poids}), ligne retirée. "
                      "Si c'était le modèle de référence, relancez avec --reference modeles\\faon_yolo26n.pt")
                lignes = [l for l in lignes if (l["taille"], l["graine"]) != (n, graine)]
                lignes_seuils = [l for l in lignes_seuils if (l["taille"], l["graine"]) != (n, graine)]
                continue
            print(f"[ÉTUDE] {n} images, graine {graine} : nouvelle mesure de {poids}")
            epoques, faites, duree = ancienne["epoques_prevues"], ancienne["epoques_faites"], ancienne["duree_min"]
        else:
            if graine not in lots:
                lots[graine] = sous_ensembles(images_train, tailles + [n], graine)
            lot = lots[graine].get(n) or sous_ensembles(images_train, [n], graine)[n]
            yaml = ecrire_yaml(nom, lot, dossier_val)
            epoques = min(a.epoques_max, math.ceil(a.epoques_ref * total / n))
            print(f"\n[ÉTUDE] {n} images, graine {graine} : {epoques} époques au plus")
            poids, faites, duree = entrainer(yaml, nom, epoques, graine, a)
        r, seuils = evaluer(poids, yaml_val, images_val, a)
        r.update(taille=n, graine=graine, epoques_prevues=epoques, epoques_faites=faites, duree_min=duree)
        lignes = [l for l in lignes if (l["taille"], l["graine"]) != (n, graine)] + [consequences(r, geo)]
        lignes_seuils = [l for l in lignes_seuils if (l["taille"], l["graine"]) != (n, graine)]
        lignes_seuils += [dict(v, taille=n, graine=graine, seuil=s) for s, v in seuils.items()]
        etat["poids"][nom] = os.path.abspath(poids)
        ecrire_csv(chemin_csv, lignes)
        ecrire_csv(chemin_seuils, lignes_seuils, COLONNES_SEUILS)
        sauver_etat()
        print(f"[ÉTUDE] {n} images : en mission {ex.pc(r['rappel_mission'])}, cadre juste {ex.pc(r['rappel_seuil'])}, "
              f"mAP50 {ex.nb(r['map50'], 3)}, images sans faon avec erreur {ex.pc(r['q'])}")

    if lignes:
        ecrire_csv(chemin_csv, lignes)
        ecrire_csv(chemin_seuils, lignes_seuils, COLONNES_SEUILS)
    resume = moyennes([l for l in lignes if l["taille"] in tailles and l["graine"] in a.graines])
    if not resume:
        return
    texte = bilan(resume, exig, geo, [l for l in lignes_seuils if l["graine"] in a.graines], a.preparation, a.conf)
    tracer(resume, [l for l in lignes if l["taille"] in tailles and l["graine"] in a.graines], exig,
           os.path.join(SORTIE, "courbes.png"), f"Images : {PREPARATIONS[a.preparation]}.", a.conf)
    with open(os.path.join(SORTIE, "resume.txt"), "w", encoding="utf-8") as f:
        f.write(texte_exig + "\n\n" + texte + "\n")
    print("\n" + texte)
    print(f"\n[ÉTUDE] Résultats : {SORTIE}")


if __name__ == "__main__":
    main()
