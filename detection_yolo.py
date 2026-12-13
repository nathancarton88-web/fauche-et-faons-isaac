"""Détection des faons : YOLO26n sur l'image RGB de la caméra nadir.

Deux possibilités :
  * en local sur le PC, au rythme d'un Raspberry Pi 5 ;
  * sur un VRAI Raspberry Pi 5 relié au réseau (pi5_detecteur.py --serveur), option --pi.
"""
import json
import os
import urllib.request

import cv2
import numpy as np

DOSSIER = os.path.dirname(os.path.abspath(__file__))
MODELE_BASE = "yolo26n.pt"
NOM_MODELE = "faon_yolo26n"
MODELE_NCNN = os.path.join(DOSSIER, "modeles", f"{NOM_MODELE}_ncnn_model")
MODELE_PT = os.path.join(DOSSIER, "modeles", f"{NOM_MODELE}.pt")
CADENCE_PI5 = 8.0   # images analysées par seconde ; à ajuster avec le temps mesuré sur ton Pi
# Seuil de confiance unique (simulation, filtre de vol_drone.py, étude). 0,65 : aucune fausse détection sur
# 5 000 images sans faon (test_fausses_alarmes.py), au moins 91 % des faons gardés par image (étude).
CONFIANCE = 0.65


def modele_disponible() -> bool:
    return os.path.isdir(MODELE_NCNN) or os.path.isfile(MODELE_PT)


class DetecteurYolo:
    def __init__(self, url_pi: str = None, cadence: float = CADENCE_PI5, conf: float = CONFIANCE):
        self.url_pi = url_pi.rstrip("/") if url_pi else None
        self.periode = 1.0 / cadence
        self.conf = conf
        self.dernier = -1e9
        self.derniers = []
        self.erreurs = 0
        self.modele = None
        if self.url_pi:
            self.nom = f"{NOM_MODELE} sur Raspberry Pi 5 ({self.url_pi})"
        else:
            self.modele, chemin = self._charger()
            self.nom = f"{NOM_MODELE} local ({os.path.basename(chemin)}), {cadence:.0f} images/s"
        print(f"[IA] {self.nom}")

    @staticmethod
    def _charger():
        from ultralytics import YOLO
        essai = np.zeros((480, 640, 3), np.uint8)
        for chemin in (MODELE_NCNN, MODELE_PT):  # NCNN d'abord : même fichier que sur le Pi
            if not os.path.exists(chemin):
                continue
            try:
                modele = YOLO(chemin, task="detect")
                modele.predict(essai, imgsz=640, verbose=False)
                return modele, chemin
            except Exception as exc:
                print(f"[IA] Chargement impossible de {chemin} : {exc}")
        raise RuntimeError(f"Aucun modèle {NOM_MODELE} utilisable : lance d'abord entrainer_faon.py")

    def _inferer(self, bgr):
        if self.url_pi:
            ok, jpg = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 92])
            req = urllib.request.Request(f"{self.url_pi}/detecter", data=jpg.tobytes(),
                                         headers={"Content-Type": "image/jpeg"})
            with urllib.request.urlopen(req, timeout=5.0) as r:
                return [(d["boite"], d["conf"]) for d in json.loads(r.read())["detections"]]
        # rect=False : image complétée en carré 640x640 comme le modèle NCNN, même avec le .pt
        # (sur l'image brute 640x480, le .pt dessine des cadres 19 % trop grands : diagnostic_detection.py)
        res = self.modele.predict(bgr, imgsz=640, conf=self.conf, verbose=False, rect=False)[0]
        return [(b.xyxy[0].tolist(), float(b.conf[0])) for b in res.boxes]

    def analyser(self, bgr: np.ndarray, t: float):
        """None si aucune nouvelle analyse à cet instant, sinon liste de (u, v, (x1, y1, x2, y2), conf)."""
        if t - self.dernier < self.periode:
            return None
        self.dernier = t
        try:
            brut = self._inferer(bgr)
            self.erreurs = 0
        except Exception as exc:
            self.erreurs += 1
            if self.erreurs in (1, 20):
                print(f"[IA] ERREUR de détection ({exc})")
            brut = []
        self.derniers = []
        for boite, conf in brut:
            x1, y1, x2, y2 = (int(v) for v in boite)
            if conf >= self.conf:
                self.derniers.append(((x1 + x2) / 2.0, (y1 + y2) / 2.0, (x1, y1, x2, y2), conf))
        return self.derniers

    def dessiner(self, image):
        for _, _, (x1, y1, x2, y2), conf in self.derniers:
            cv2.rectangle(image, (x1, y1), (x2, y2), (0, 200, 255), 2)
            cv2.putText(image, f"faon {conf:.2f}", (x1, max(62, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2)


class SuiviFaons:
    """Confirme une détection sur plusieurs analyses avant d'arrêter le tracteur."""

    def __init__(self, nb_confirmations: int = 4):
        self.nb = nb_confirmations
        self.candidats = []
        self.ignores = []

    def ignorer(self, xy):
        self.ignores.append(np.array(xy, float))
        self.candidats = []

    def ajouter(self, xy: np.ndarray, t: float):
        """Retourne la position confirmée (x, y) ou None."""
        if not (-13.5 <= xy[0] <= 21.5 and -12.5 <= xy[1] <= 20.5):
            return None  # hors de la parcelle à faucher
        if any(np.linalg.norm(xy - p) < 1.6 for p in self.ignores):
            return None
        self.candidats = [c for c in self.candidats if t - c["t"] < 1.2]
        for c in self.candidats:
            if np.linalg.norm(c["xy"] - xy) < 0.9:
                c["xy"] = 0.7 * c["xy"] + 0.3 * xy
                c["n"] += 1
                c["t"] = t
                return c["xy"].copy() if c["n"] >= self.nb else None
        self.candidats.append({"xy": xy.copy(), "n": 1, "t": t})
        return None