"""Montre où un modèle de l'étude se trompe, image par image.

    .\\venv_yolo\\Scripts\\python.exe diagnostic_detection.py n00500_g0
    .\\venv_yolo\\Scripts\\python.exe diagnostic_detection.py modeles\\faon_yolo26n.pt

Affiche :
  * les scores d'Ultralytics et ceux de etude_taille_dataset.py au MÊME seuil (ils doivent être proches) ;
  * pour chaque cadre faux, son recouvrement avec le faon annoté le plus proche :
      - 0 à 10 %  : cadre ailleurs (objet du décor, ou faon visible mais non annoté) ;
      - 10 % et plus, sur un faon que rien d'autre n'a trouvé : cadre décalé ou de mauvaise taille
        (le faon compte alors comme raté ET le cadre comme faux) ;
      - 10 % et plus, sur un faon déjà trouvé par un autre cadre : doublon ;
  * la part des faons qui ont au moins un cadre posé dessus : c'est ce qui compte en mission ;
  * les images en erreur, enregistrées avec les cadres dessinés dans
    entrainements/etude_dataset/diagnostic_<nom>/ et une planche planche.jpg à regarder en premier.
    Vert : faon annoté. Bleu : détection correcte. Rouge : cadre faux. Orange pointillé : faon raté.
"""
import argparse
import os
from types import SimpleNamespace

import cv2
import numpy as np

import etude_taille_dataset as etude
from detection_yolo import CONFIANCE

DOSSIER = os.path.dirname(os.path.abspath(__file__))


def trouver_poids(nom):
    if os.path.isfile(nom):
        return nom, os.path.splitext(os.path.basename(nom))[0]
    chemin = os.path.join(etude.SORTIE, nom, "weights", "best.pt")
    if not os.path.isfile(chemin):
        raise SystemExit(f"Modèle introuvable : {nom} (ni fichier, ni dossier {chemin})")
    return chemin, nom


def ecrire_yaml_val(dossier_val):
    os.makedirs(etude.SORTIE, exist_ok=True)
    chemin = os.path.join(etude.SORTIE, "diagnostic_val.yaml")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(f"train: {os.path.abspath(dossier_val)}\nval: {os.path.abspath(dossier_val)}\nnames:\n  0: faon\n")
    return chemin


def pointilles(img, x1, y1, x2, y2, couleur):
    for a, b in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))):
        longueur = int(np.hypot(b[0] - a[0], b[1] - a[1]))
        for t in range(0, longueur, 8):
            p = (int(a[0] + (b[0] - a[0]) * t / max(longueur, 1)), int(a[1] + (b[1] - a[1]) * t / max(longueur, 1)))
            q = (int(a[0] + (b[0] - a[0]) * min(t + 4, longueur) / max(longueur, 1)),
                 int(a[1] + (b[1] - a[1]) * min(t + 4, longueur) / max(longueur, 1)))
            cv2.line(img, p, q, couleur, 2)


def comparer_cadres(modele, images_val, json_val, seuil, a):
    """Mêmes images, même modèle : cadres de la validation Ultralytics contre cadres de predict()
    (celle qu'utilisent la mission et le Raspberry Pi)."""
    import json

    if not os.path.isfile(json_val):
        print("  (cadres de la validation introuvables, comparaison impossible)")
        return
    par_image = {}
    for d in json.load(open(json_val, encoding="utf-8")):
        if d["score"] >= seuil:
            x, y, w, h = d["bbox"]
            par_image.setdefault(str(d["image_id"]), []).append([x, y, x + w, y + h])
    ecarts = {"pred": ([], [], []), "carre": ([], [], []), "bord": ([], [], [])}
    trouves = {"val": 0, "pred": 0, "carre": 0, "bord": 0}
    faons = 0
    for chemin in images_val:
        stem = os.path.splitext(os.path.basename(chemin))[0]
        cles = {stem, stem.lstrip("0") or "0"}
        boites_val = next((par_image[c] for c in cles if c in par_image), [])
        res = modele.predict(chemin, imgsz=a.imgsz, conf=seuil, device=a.device, verbose=False)[0]
        boites_pred = res.boxes.xyxy.tolist()
        h, l = res.orig_shape
        # même image entourée de 16 px de gris, comme la validation la prépare (640x480 -> 672x512)
        img = cv2.imread(chemin)
        bord = cv2.copyMakeBorder(img, 16, 16, 16, 16, cv2.BORDER_CONSTANT, value=(114, 114, 114))
        rb = modele.predict(bord, imgsz=a.imgsz + 32, conf=seuil, device=a.device, verbose=False)[0]
        boites_bord = [[x1 - 16, y1 - 16, x2 - 16, y2 - 16] for x1, y1, x2, y2 in rb.boxes.xyxy.tolist()]
        # complétée en carré 640x640 (bandes grises en haut et en bas), comme le fait le modèle NCNN du Pi
        rc = modele.predict(chemin, imgsz=a.imgsz, conf=seuil, device=a.device, verbose=False, rect=False)[0]
        boites_carre = rc.boxes.xyxy.tolist()
        verites = [((cx - w / 2) * l, (cy - hh / 2) * h, (cx + w / 2) * l, (cy + hh / 2) * h)
                   for cx, cy, w, hh in etude.lire_labels(chemin)]
        faons += len(verites)
        for cle, boites in (("val", boites_val), ("pred", boites_pred), ("carre", boites_carre), ("bord", boites_bord)):
            libres = list(range(len(boites)))
            for v in verites:
                meilleur = max(libres, key=lambda j: etude.iou(boites[j], v), default=None)
                if meilleur is not None and etude.iou(boites[meilleur], v) >= a.iou:
                    libres.remove(meilleur)
                    trouves[cle] += 1
        for cle, boites in (("pred", boites_pred), ("carre", boites_carre), ("bord", boites_bord)):
            libres = list(range(len(boites_val)))
            for bp in boites:
                j = max(libres, key=lambda k: etude.iou(boites_val[k], bp), default=None)
                if j is None or etude.iou(boites_val[j], bp) < 0.1:
                    continue
                bv = boites_val[j]
                libres.remove(j)
                ecarts[cle][0].append((bp[2] - bp[0]) / max(bv[2] - bv[0], 1e-6))
                ecarts[cle][1].append((bp[3] - bp[1]) / max(bv[3] - bv[1], 1e-6))
                ecarts[cle][2].append(etude.iou(bp, bv))
    print(f"\n  Mêmes images, même modèle, seuil {seuil:.2f} : cadres comparés à ceux de la validation Ultralytics")
    noms = {"pred": "image brute 640x480 (fichier .pt)",
            "carre": "image complétée en carré 640x640 (modèle NCNN du Pi)",
            "bord": "image bordée de gris (comme la validation)"}
    for cle in ("pred", "carre", "bord"):
        l_, h_, r_ = ecarts[cle]
        if l_:
            print(f"    {noms[cle]} : largeur ×{np.median(l_):.2f}, hauteur ×{np.median(h_):.2f}, "
                  f"recouvrement médian {np.median(r_):.0%} ({len(l_)} paires)")
    print(f"    faons trouvés (règle des 50 %) : validation {trouves['val']}/{faons}, image brute {trouves['pred']}, "
          f"carré {trouves['carre']}, bordée {trouves['bord']}")
    l_, h_, _ = ecarts["pred"]
    if l_ and (abs(np.median(l_) - 1) > 0.08 or abs(np.median(h_) - 1) > 0.08):
        print("    => Sur l'image brute, le modèle ne dessine pas les mêmes cadres que pendant la validation :"
              " l'écart vient de la préparation de l'image, pas des annotations ni du calcul.")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("modele", help="nom d'un dossier de l'étude (ex. n00500_g0) ou chemin d'un .pt")
    p.add_argument("--data", default=os.path.join(DOSSIER, "dataset_faons"))
    p.add_argument("--conf", type=float, default=CONFIANCE)
    p.add_argument("--iou", type=float, default=0.5)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--device", default="0")
    p.add_argument("--preparation", choices=sorted(etude.PREPARATIONS), default="pi",
                   help="préparation de l'image pour la ligne « Étude » et les images en erreur (défaut : comme le Pi)")
    p.add_argument("--max-images", type=int, default=40)
    a = p.parse_args()

    from ultralytics import YOLO
    from ultralytics.utils.metrics import smooth

    poids, nom = trouver_poids(a.modele)
    dossier_val = os.path.join(a.data, "images", "val")
    images_val = etude.lister(dossier_val)
    modele = YOLO(poids)
    reglages = SimpleNamespace(imgsz=a.imgsz, device=a.device, iou=a.iou, preparation=a.preparation)

    # 1. Les deux calculs au même seuil
    dossier_json = os.path.join(etude.SORTIE, "validation")
    json_val = os.path.join(dossier_json, "predictions.json")
    if os.path.isfile(json_val):
        os.remove(json_val)
    score = modele.val(data=ecrire_yaml_val(dossier_val), imgsz=a.imgsz, device=a.device, plots=False,
                       verbose=False, project=etude.SORTIE, name="validation", exist_ok=True, save_json=True)
    f1 = score.box.f1_curve.mean(0)
    seuil_u = float(np.linspace(0, 1, 1000)[smooth(f1, 0.1).argmax()])
    instances = int(score.nt_per_class.sum()) if getattr(score, "nt_per_class", None) is not None else -1
    resultats = etude.apparier(images_val, modele, reglages)
    faons = sum(len(t) for t, *_ in resultats)

    def compte(seuil):
        tp = sum(c is not None and c >= seuil for t, *_ in resultats for c in t)
        fp = sum(c >= seuil for _, _, f, _ in resultats for c in f)
        return tp, fp

    tp, fp = compte(seuil_u)
    print(f"\n[DIAGNOSTIC] {nom}")
    print(f"  Ultralytics   : {instances} faons annotés, précision {score.box.mp:.3f}, rappel {score.box.mr:.3f}"
          f" au seuil {seuil_u:.2f}, mAP50 {score.box.map50:.3f}")
    print(f"  Étude ({a.preparation:>5}) : {faons} faons annotés, précision {tp / max(tp + fp, 1):.3f}, rappel {tp / max(faons, 1):.3f}"
          f" au même seuil ({tp} trouvés, {fp} cadres faux)")
    if instances >= 0 and instances != faons:
        print("  !! Les deux ne comptent pas le même nombre de faons : des étiquettes sont lues différemment.")
    comparer_cadres(modele, images_val, json_val, seuil_u, a)

    # 2. Classement des erreurs au seuil de la mission
    from ultralytics.utils.metrics import box_iou
    import torch

    sortie = os.path.join(etude.SORTIE, f"diagnostic_{nom}")
    os.makedirs(sortie, exist_ok=True)
    classes = {"ailleurs": 0, "decale": 0, "doublon": 0}
    rates = 0
    vus_mission = 0   # faons avec au moins un cadre posé dessus (recouvrement >= 10 %)
    vignettes = []
    for chemin in images_val:
        _, (h, l), cadres, confs = next(etude.predire(modele, [chemin], reglages, a.conf))
        verites = [((cx - w / 2) * l, (cy - hh / 2) * h, (cx + w / 2) * l, (cy + hh / 2) * h)
                   for cx, cy, w, hh in etude.lire_labels(chemin)]
        preds = sorted(zip(cadres, confs), key=lambda q: -q[1])
        trouve = [False] * len(verites)
        etats = []
        for boite, conf in preds:
            meilleur, idx = 0.0, None
            for j, v in enumerate(verites):
                if not trouve[j]:
                    r = etude.iou(boite, v)
                    if r > meilleur:
                        meilleur, idx = r, j
            if idx is not None and meilleur >= a.iou:
                trouve[idx] = True
                etats.append([boite, conf, "ok", meilleur])
            else:
                etats.append([boite, conf, None, 0.0])
        # classement des cadres faux, une fois tous les faons appariés
        for e in etats:
            if e[2] is not None:
                continue
            j, proche = None, 0.0
            if verites:
                recouvrements = box_iou(torch.tensor([e[0]]), torch.tensor(verites))[0]
                j, proche = int(recouvrements.argmax()), float(recouvrements.max())
            if proche < 0.1:
                e[2] = "ailleurs"
            elif trouve[j]:
                e[2] = "doublon"
            else:
                e[2] = "decale"
            e[3] = proche
            classes[e[2]] += 1
        rates += trouve.count(False)
        for v in verites:
            vus_mission += any(etude.iou(b, v) >= 0.1 for b, _ in preds)
        if all(trouve) and all(e[2] == "ok" for e in etats):
            continue
        if len(vignettes) >= a.max_images:
            continue
        img = cv2.imread(chemin)
        for j, v in enumerate(verites):
            x1, y1, x2, y2 = map(int, v)
            if trouve[j]:
                cv2.rectangle(img, (x1, y1), (x2, y2), (0, 200, 0), 2)
            else:
                pointilles(img, x1, y1, x2, y2, (0, 140, 255))
        for boite, conf, genre, r in etats:
            x1, y1, x2, y2 = map(int, boite)
            couleur = (255, 120, 0) if genre == "ok" else (0, 0, 230)
            cv2.rectangle(img, (x1, y1), (x2, y2), couleur, 1 if genre == "ok" else 2)
            texte = f"{conf:.2f}" + ("" if genre == "ok" else f" {genre} {r:.0%}")
            cv2.putText(img, texte, (x1, max(14, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, couleur, 1, cv2.LINE_AA)
        cv2.putText(img, os.path.basename(chemin), (6, h - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1,
                    cv2.LINE_AA)
        cv2.imwrite(os.path.join(sortie, os.path.basename(chemin)), img)
        vignettes.append(cv2.resize(img, (320, 240)))

    total = sum(classes.values())
    print(f"\n  Au seuil {a.conf:.2f} : {rates} faons ratés, {total} cadres faux")
    print(f"    ailleurs (recouvrement < 10 %) : {classes['ailleurs']}")
    print(f"    décalés sur un faon raté (recouvrement 10 à 50 %) : {classes['decale']}")
    print(f"    doublons sur un faon déjà trouvé : {classes['doublon']}")
    print("\n  Pour la mission, un cadre décalé ou un doublon montre quand même où est le faon :")
    print(f"    faons avec au moins un cadre dessus : {vus_mission}/{faons} ({vus_mission / max(faons, 1):.1%})"
          f" contre {faons - rates}/{faons} avec la règle des 50 %")
    print(f"    vraies fausses alarmes possibles (cadres ailleurs) : {classes['ailleurs']}")
    if vignettes:
        while len(vignettes) % 5:
            vignettes.append(np.zeros_like(vignettes[0]))
        lignes = [np.hstack(vignettes[k:k + 5]) for k in range(0, len(vignettes), 5)]
        cv2.imwrite(os.path.join(sortie, "planche.jpg"), np.vstack(lignes[:6]), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f"\n  Images en erreur : {sortie} (commencez par planche.jpg)")


if __name__ == "__main__":
    main()
