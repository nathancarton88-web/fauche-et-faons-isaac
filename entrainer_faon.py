"""Entraîne YOLO26n à reconnaître les faons (sur la RTX 3080) puis l'exporte pour le Raspberry Pi 5.

    .\\venv_yolo\\Scripts\\python.exe entrainer_faon.py
Ferme Isaac Sim avant : l'entraînement a besoin de la mémoire de la carte graphique.
"""
import argparse
import os
import shutil

from detection_yolo import MODELE_BASE, NOM_MODELE

DOSSIER = os.path.dirname(os.path.abspath(__file__))
EPOQUES = 80
PATIENCE = 25
# vue du dessus : le faon peut avoir n'importe quelle orientation
AUGMENTATIONS = dict(degrees=180.0, flipud=0.5, fliplr=0.5, scale=0.4, hsv_v=0.5, hsv_s=0.6)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", default=os.path.join(DOSSIER, "dataset_faons", "data.yaml"))
    p.add_argument("--epochs", type=int, default=EPOQUES)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--device", default="0", help="0 = carte graphique, cpu sinon")
    a = p.parse_args()
    if not os.path.isfile(a.data):
        raise SystemExit("Dataset absent. Lance d'abord : fauche_mission_isaac.py --dataset 3500")

    from ultralytics import YOLO

    modele = YOLO(MODELE_BASE)
    modele.train(
        data=a.data, epochs=a.epochs, imgsz=640, batch=a.batch, device=a.device, workers=0,
        project=os.path.join(DOSSIER, "entrainements"), name="faon", exist_ok=True,
        patience=PATIENCE, **AUGMENTATIONS,
    )
    meilleur = str(modele.trainer.best)
    sortie = os.path.join(DOSSIER, "modeles")
    os.makedirs(sortie, exist_ok=True)
    pt = os.path.join(sortie, f"{NOM_MODELE}.pt")
    shutil.copy(meilleur, pt)

    score = YOLO(pt).val(data=a.data, imgsz=640, device=a.device, plots=False,
                         project=os.path.join(DOSSIER, "entrainements"), name="validation", exist_ok=True)
    print(f"\n[RÉSULTAT] mAP50 = {score.box.map50:.3f} | précision = {score.box.mp:.3f} | rappel = {score.box.mr:.3f}")
    print("(mesuré sur des images simulées : ce n'est pas la performance sur de vrais faons)")

    try:
        export = YOLO(pt).export(format="ncnn", imgsz=640)
        cible = os.path.join(sortie, f"{NOM_MODELE}_ncnn_model")
        shutil.rmtree(cible, ignore_errors=True)
        shutil.move(str(export), cible)
        print(f"[EXPORT] Dossier à copier sur le Raspberry Pi 5 : {cible}")
    except Exception as exc:
        print(f"[EXPORT] NCNN a échoué ({exc}). Le fichier {pt} reste utilisable ;"
              " l'export peut aussi être fait directement sur le Pi.")


if __name__ == "__main__":
    main()