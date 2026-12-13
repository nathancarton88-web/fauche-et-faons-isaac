"""Mesure les fausses détections sur un jeu d'images SANS faon, généré à part de l'entraînement.

1) Générer les images (Isaac Sim, quelques heures, dossier test_negatif) :
    .\\venv_isaac\\Scripts\\python.exe fauche_mission_isaac.py --test-negatif 5000 --headless
2) Mesurer un modèle (nom d'un dossier de l'étude, ou chemin d'un .pt) :
    .\\venv_yolo\\Scripts\\python.exe test_fausses_alarmes.py modeles\\faon_yolo26n.pt
    .\\venv_yolo\\Scripts\\python.exe test_fausses_alarmes.py n01000_g0

Pour chaque seuil de confiance : la part des images avec au moins un cadre (aucune ne contient de faon),
sa borne haute à 95 %, et la comparaison avec le maximum fixé par exigences_detection.py.
Les images en erreur sont enregistrées avec leurs cadres dans test_negatif/erreurs_<nom>/.

Préparation des images : comme le Pi (carré 640x640). Le filtre de taille et la limite de parcelle de la
simulation ne sont pas appliqués : pour la simulation, la mesure est donc un peu pessimiste.
"""
import argparse
import os
from types import SimpleNamespace

import cv2
import numpy as np

import etude_taille_dataset as etude
import exigences_detection as ex

DOSSIER = os.path.dirname(os.path.abspath(__file__))


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("modele", help="dossier de l'étude (ex. n01000_g0) ou chemin d'un .pt")
    p.add_argument("--data", default=os.path.join(DOSSIER, "test_negatif"))
    p.add_argument("--seuils", type=float, nargs="+", default=[0.45, 0.55, 0.58, 0.65])
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--device", default="0")
    p.add_argument("--preparation", choices=sorted(etude.PREPARATIONS), default="pi")
    p.add_argument("--max-images", type=int, default=40, help="images en erreur enregistrées, au plus")
    a = p.parse_args()

    from ultralytics import YOLO

    if os.path.isfile(a.modele):
        poids, nom = a.modele, os.path.splitext(os.path.basename(a.modele))[0]
    else:
        poids, nom = os.path.join(etude.SORTIE, a.modele, "weights", "best.pt"), a.modele
        if not os.path.isfile(poids):
            raise SystemExit(f"Modèle introuvable : {a.modele}")
    dossier_img = os.path.join(a.data, "images", "test")
    if not os.path.isdir(dossier_img):
        raise SystemExit("Jeu sans faon absent. Lance d'abord : fauche_mission_isaac.py --test-negatif 5000 --headless")
    images = etude.lister(dossier_img)
    avec_faon = [i for i in images if etude.lire_labels(i)]
    if avec_faon:
        raise SystemExit(f"{len(avec_faon)} images de {dossier_img} contiennent un faon annoté : ce n'est pas un jeu sans faon.")

    modele = YOLO(poids)
    reglages = SimpleNamespace(imgsz=a.imgsz, device=a.device, preparation=a.preparation)
    plus_bas = min(a.seuils)
    resultats = []   # (chemin, cadres, confiances)
    for chemin, _, cadres, confs in etude.predire(modele, images, reglages, plus_bas):
        resultats.append((chemin, cadres, confs))

    _, exig = ex.bilan()
    geo = exig["geo"]
    regle = ex.REGLES["pi"]
    qf, qd = exig["regles"]["pi"]["q_max_favorable"], exig["regles"]["pi"]["q_max_defavorable"]
    n = len(resultats)
    print(f"\n[FAUSSES ALARMES] {nom} sur {n} images sans faon ({etude.PREPARATIONS[a.preparation]})")
    print(f"  Maximum fixé : {ex.pc(qf, 2)} si les erreurs tombent au hasard, {ex.pc(qd, 3)} si un objet du champ"
          f" trompe le modèle à chaque passage ({ex.nb(ex.OBJECTIFS['fausses_alarmes_par_heure'])} alarme/h)")
    print(f"\n  {'seuil':>5} {'images en erreur':>17} {'taux':>9} {'borne haute 95 %':>17}  {'alarmes/h (hasard - objet)':>27}  verdict")
    for seuil in sorted(a.seuils):
        erreurs = sum(any(c >= seuil for c in confs) for _, _, confs in resultats)
        q = erreurs / n
        haut = ex.borne_haute(erreurs, n)
        fav, defav = ex.fausses_alarmes_par_heure(haut, regle["n"], geo)
        if haut <= qd:
            verdict = "prouvé, même dans le pire cas"
        elif haut <= qf:
            verdict = "prouvé si les erreurs tombent au hasard"
        else:
            verdict = "pas prouvé"
        print(f"  {ex.nb(seuil, 2):>5} {erreurs:>11} / {n:<4} {ex.pc(q, 2):>9} {ex.pc(haut, 3):>17}  "
              f"{ex.nb(fav, 3):>12} - {ex.nb(defav, 1):<12}  {verdict}")

    # Combien d'images faudrait-il pour prouver le pire cas avec le nombre d'erreurs actuel ?
    seuil = sorted(a.seuils)[-1]
    erreurs = sum(any(c >= seuil for c in confs) for _, _, confs in resultats)
    if ex.borne_haute(erreurs, n) > qd:
        def suffit(m):
            return ex.borne_haute(round(erreurs * m / n), m) <= qd

        bas, haut = n, n
        while not suffit(haut) and haut < 2_000_000:
            bas, haut = haut, haut * 2
        while haut - bas > 1 and haut < 2_000_000:
            mil = (bas + haut) // 2
            bas, haut = (bas, mil) if suffit(mil) else (mil, haut)
        besoin = haut
        if besoin < 2_000_000:
            print(f"\n  Au seuil {ex.nb(seuil, 2)}, avec le même taux d'erreur, il faudrait environ {besoin} images "
                  "sans faon pour prouver le pire cas.")
        else:
            print(f"\n  Au seuil {ex.nb(seuil, 2)}, le taux d'erreur mesuré dépasse le maximum du pire cas : "
                  "plus d'images ne suffira pas, il faut corriger le modèle.")

    # Images en erreur, au seuil le plus bas, avec leurs cadres
    sortie = os.path.join(a.data, f"erreurs_{nom}")
    os.makedirs(sortie, exist_ok=True)
    vignettes = []
    for chemin, cadres, confs in resultats:
        if not confs or len(vignettes) >= a.max_images:
            continue
        img = cv2.imread(chemin)
        for (x1, y1, x2, y2), c in zip(cadres, confs):
            cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), (0, 0, 230), 2)
            cv2.putText(img, f"{c:.2f}", (int(x1), max(14, int(y1) - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (0, 0, 230), 1, cv2.LINE_AA)
        cv2.putText(img, os.path.basename(chemin), (6, img.shape[0] - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (255, 255, 255), 1, cv2.LINE_AA)
        cv2.imwrite(os.path.join(sortie, os.path.basename(chemin)), img)
        vignettes.append(cv2.resize(img, (320, 240)))
    if vignettes:
        while len(vignettes) % 5:
            vignettes.append(np.zeros_like(vignettes[0]))
        lignes = [np.hstack(vignettes[k:k + 5]) for k in range(0, len(vignettes), 5)]
        cv2.imwrite(os.path.join(sortie, "planche.jpg"), np.vstack(lignes[:8]), [cv2.IMWRITE_JPEG_QUALITY, 88])
        print(f"\n  Images en erreur (seuil {ex.nb(plus_bas, 2)}) : {sortie} (commencez par planche.jpg)")
    else:
        print(f"\n  Aucune image en erreur, même au seuil {ex.nb(plus_bas, 2)}.")


if __name__ == "__main__":
    main()
