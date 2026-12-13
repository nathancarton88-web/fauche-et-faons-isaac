#!/usr/bin/env python3
"""Détecteur de faons sur Raspberry Pi 5 (YOLO26n NCNN).

Installation sur le Pi (Raspberry Pi OS 64 bits) :
    sudo apt install -y python3-picamera2
    python3 -m venv --system-site-packages venv && source venv/bin/activate
    pip install ultralytics ncnn
Copier à côté de ce script le dossier faon_yolo26n_ncnn_model.

    python3 pi5_detecteur.py --serveur          # reçoit les images de la simulation (PC : --pi http://IP_DU_PI:8000)
    python3 pi5_detecteur.py --camera           # analyse la vraie caméra nadir (Pi Camera Module 3)
    python3 pi5_detecteur.py --image photo.jpg  # essai sur une image
"""
import argparse
import json
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import cv2
import numpy as np
from ultralytics import YOLO

try:
    from detection_yolo import NOM_MODELE
except ImportError:
    NOM_MODELE = "faon_yolo26n"

DOSSIER = os.path.dirname(os.path.abspath(__file__))


def _modele_defaut() -> str:
    nom_ncnn = f"{NOM_MODELE}_ncnn_model"
    for chemin in (os.path.join(DOSSIER, nom_ncnn), os.path.join(DOSSIER, "modeles", nom_ncnn)):
        if os.path.exists(chemin):
            return chemin
    return os.path.join(DOSSIER, nom_ncnn)


class Detecteur:
    def __init__(self, chemin, conf):
        self.modele = YOLO(chemin, task="detect")
        self.conf = conf
        self.modele.predict(np.zeros((480, 640, 3), np.uint8), imgsz=640, verbose=False)

    def __call__(self, bgr):
        t0 = time.perf_counter()
        # rect=False : image complétée en carré 640x640, comme le modèle NCNN (utile si on charge un .pt)
        res = self.modele.predict(bgr, imgsz=640, conf=self.conf, verbose=False, rect=False)[0]
        ms = 1000.0 * (time.perf_counter() - t0)
        return [{"boite": b.xyxy[0].tolist(), "conf": float(b.conf[0])} for b in res.boxes], ms


def serveur(detecteur, port):
    compteur = [0]

    class Requetes(BaseHTTPRequestHandler):
        def do_POST(self):
            taille = int(self.headers.get("Content-Length", 0))
            if self.path != "/detecter" or not 0 < taille < 5_000_000:
                return self.send_error(400)
            image = cv2.imdecode(np.frombuffer(self.rfile.read(taille), np.uint8), cv2.IMREAD_COLOR)
            if image is None:
                return self.send_error(400)
            detections, ms = detecteur(image)
            compteur[0] += 1
            if detections or compteur[0] % 50 == 0:
                print(f"{len(detections)} faon(s) | {ms:.0f} ms ({1000 / ms:.1f} images/s)")
            corps = json.dumps({"detections": detections, "ms": ms}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            self.wfile.write(corps)

        def log_message(self, *args):
            pass

    print(f"Serveur de détection prêt sur le port {port} (réseau local uniquement).")
    HTTPServer(("0.0.0.0", port), Requetes).serve_forever()


def camera(detecteur, confirmations):
    from picamera2 import Picamera2

    cam = Picamera2()
    cam.configure(cam.create_preview_configuration(main={"size": (640, 480), "format": "RGB888"}))
    cam.start()
    suite = 0
    os.makedirs(os.path.join(DOSSIER, "alertes"), exist_ok=True)
    print("Caméra nadir active. Ctrl+C pour arrêter.")
    try:
        while True:
            image = cam.capture_array()  # « RGB888 » de picamera2 = ordre BGR, comme OpenCV
            detections, ms = detecteur(image)
            suite = suite + 1 if detections else 0
            if suite == confirmations:
                meilleur = max(detections, key=lambda d: d["conf"])
                nom = os.path.join(DOSSIER, "alertes", time.strftime("faon_%Y%m%d_%H%M%S.jpg"))
                x1, y1, x2, y2 = map(int, meilleur["boite"])
                cv2.rectangle(image, (x1, y1), (x2, y2), (0, 0, 255), 2)
                cv2.imwrite(nom, image)
                # Point de branchement de la radio (LoRa) ou de la liaison avec le contrôleur de vol
                print(f"ALERTE FAON confiance {meilleur['conf']:.2f}, centre image "
                      f"({(x1 + x2) // 2}, {(y1 + y2) // 2}), {ms:.0f} ms -> {nom}")
    except KeyboardInterrupt:
        cam.stop()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--modele", default=_modele_defaut())
    # même seuil que detection_yolo.CONFIANCE (fichier autonome sur le Pi, d'où la valeur recopiée)
    p.add_argument("--conf", type=float, default=0.65)
    p.add_argument("--port", type=int, default=8000)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--serveur", action="store_true")
    g.add_argument("--camera", action="store_true")
    g.add_argument("--image")
    a = p.parse_args()
    if not os.path.exists(a.modele):
        raise SystemExit(f"Modèle introuvable : {a.modele}")
    detecteur = Detecteur(a.modele, a.conf)
    if a.serveur:
        serveur(detecteur, a.port)
    elif a.camera:
        camera(detecteur, confirmations=3)
    else:
        image = cv2.imread(a.image)
        if image is None:
            raise SystemExit("Image illisible")
        print(detecteur(image))


if __name__ == "__main__":
    main()