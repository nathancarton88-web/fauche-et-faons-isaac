"""Extrait automatiquement les images et courts clips vidéo de la simulation pour le site web.

Place ce script dans E:\fauche_faons_isaac\ et lance :
    .\venv_isaac\Scripts\python.exe extraire_medias_site.py

Le script repère automatiquement la dernière vidéo MP4 dans videos\ (ou utilise --video chemin.mp4),
puis génère dans docs\assets\ :
  - hero_poster.jpg et hero_loop.mp4 (boucle fluide 1080p pour la bannière d'accueil) ;
  - chap_01.mp4 .. chap_06.mp4 (extraits web légers H.264 pour chaque séquence de mission) ;
  - chap_01_cine.jpg, chap_01_nadir.jpg, chap_01_rear.jpg .. chap_06_*.jpg (captures nettes par capteur).
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys

import cv2


# Repères relatifs par défaut (0.0 à 1.0 de la durée totale) si aucun timestamp exact n'est fourni
DEFAULT_RATIOS = [0.03, 0.16, 0.34, 0.52, 0.68, 0.88]


def trouver_derniere_video(script_dir: str) -> str:
    candidats = sorted(
        glob.glob(os.path.join(script_dir, "videos", "*.mp4")),
        key=os.path.getmtime,
        reverse=True,
    )
    if not candidats:
        raise FileNotFoundError("Aucune vidéo .mp4 trouvée dans le dossier videos\\.")
    return candidats[0]


def trouver_ffmpeg() -> str | None:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def sauver_captures_chapitre(cap, frame_idx: int, prefix: str, out_dir: str):
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, frame_idx))
    ok, frame = cap.read()
    if not ok or frame is None:
        return
    h, w = frame.shape[:2]

    # 1. Vue Cinéma (quart supérieur gauche 75 % x 75 % de la composition multi-flux)
    cine = frame[0:int(h * 0.75), 0:int(w * 0.75)]
    cine_hd = cv2.resize(cine, (1600, 900), interpolation=cv2.INTER_AREA)
    cv2.imwrite(os.path.join(out_dir, f"{prefix}_cine.jpg"), cine_hd, [cv2.IMWRITE_JPEG_QUALITY, 90])

    # 2. Caméra Arrière ArUco (quart supérieur droit)
    rear = frame[0:int(h * 0.25), int(w * 0.75):w]
    cv2.imwrite(os.path.join(out_dir, f"{prefix}_rear.jpg"), rear, [cv2.IMWRITE_JPEG_QUALITY, 90])

    # 3. Caméra Nadir YOLO26n (milieu droit)
    nadir = frame[int(h * 0.25):int(h * 0.5833), int(w * 0.75):w]
    cv2.imwrite(os.path.join(out_dir, f"{prefix}_nadir.jpg"), nadir, [cv2.IMWRITE_JPEG_QUALITY, 90])


def exporter_clip_ffmpeg(ffmpeg_exe: str, src_video: str, start_sec: float, duration_sec: float, out_mp4: str):
    cmd = [
        ffmpeg_exe,
        "-y",
        "-ss", f"{max(0.0, start_sec):.2f}",
        "-i", src_video,
        "-t", f"{duration_sec:.2f}",
        "-vf", "crop=iw*0.75:ih*0.75:0:0,scale=1280:720",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-an",
        "-movflags", "+faststart",
        out_mp4,
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)


def main():
    parser = argparse.ArgumentParser(description="Prépare les extraits vidéo et images pour GitHub Pages.")
    parser.add_argument("--video", type=str, default=None, help="Chemin vers la vidéo MP4 source.")
    parser.add_argument(
        "--temps",
        nargs=6,
        type=float,
        default=None,
        help="6 repères en secondes pour les 6 chapitres (ex: --temps 10 55 130 210 290 380).",
    )
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.join(script_dir, "docs", "assets")
    os.makedirs(out_dir, exist_ok=True)

    src_video = args.video if args.video else trouver_derniere_video(script_dir)
    print(f"[SOURCE] {src_video}")

    cap = cv2.VideoCapture(src_video)
    if not cap.isOpened():
        raise RuntimeError(f"Impossible d'ouvrir {src_video}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duree_totale = total_frames / fps
    print(f"[INFO] {total_frames} images @ {fps:.1f} FPS ({duree_totale:.1f} s)")

    if args.temps:
        temps_chapitres = args.temps
    else:
        temps_chapitres = [r * duree_totale for r in DEFAULT_RATIOS]

    # Captures haute résolution pour chaque chapitre + bannière Hero
    for idx, t_sec in enumerate(temps_chapitres, start=1):
        f_idx = int(min(total_frames - 1, max(0, t_sec * fps)))
        sauver_captures_chapitre(cap, f_idx, f"chap_0{idx}", out_dir)
        print(f"  -> Images chap_0{idx}_*.jpg générées (@ {t_sec:.1f}s)")

    shutil.copyfile(os.path.join(out_dir, "chap_02_cine.jpg"), os.path.join(out_dir, "hero_poster.jpg"))
    cap.release()

    # Découpe des courts clips MP4 web-ready via ffmpeg
    ffmpeg_exe = trouver_ffmpeg()
    if ffmpeg_exe:
        print("[FFMPEG] Encodage des extraits web MP4 (720p H.264)...")
        exporter_clip_ffmpeg(ffmpeg_exe, src_video, temps_chapitres[1], 8.0, os.path.join(out_dir, "hero_loop.mp4"))
        for idx, t_sec in enumerate(temps_chapitres, start=1):
            out_clip = os.path.join(out_dir, f"chap_0{idx}.mp4")
            exporter_clip_ffmpeg(ffmpeg_exe, src_video, t_sec, 7.0, out_clip)
            taille_mo = os.path.getsize(out_clip) / (1024 * 1024)
            print(f"  -> {os.path.basename(out_clip)} ({taille_mo:.2f} Mo)")
    else:
        print("[AVERTISSEMENT] ffmpeg introuvable : seules les images JPG ont été générées.")

    print(f"\n[OK] Tous les médias sont prêts dans {out_dir}")


if __name__ == "__main__":
    main()
