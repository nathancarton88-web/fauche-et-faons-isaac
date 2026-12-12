"""Extrait les clips vidéo (Cinéma, Capteur Nadir, Capteur Arrière) et captures calés sur la simulation.

Utilisation dans E:\fauche_faons_isaac\ :
    .\venv_isaac\Scripts\python.exe extraire_medias_site.py

Segments configurés (début, fin en secondes) :
  - hero_loop : 1:16 -> 1:56 (76s -> 116s, durée 40s)
  - chap_01   : 2:55 -> 3:06 (175s -> 186s, durée 11s) — Décollage & PRE_SCAN
  - chap_02   : 0:49 -> 1:10 (49s -> 70s, durée 21s)   — Patrouille & suivi ArUco ID 1
  - chap_03   : 3:21 -> 3:29 (201s -> 209s, durée 8s)  — Évitement LiDAR 360°
  - chap_04   : 3:39 -> 3:42 (219s -> 222s, durée 3s)  — Détection YOLO26n & alerte LoRa
  - chap_05   : 3:43 -> 4:09 (223s -> 249s, durée 26s) — Sauvetage en caisse aérée
  - chap_06   : 2:21 -> 2:55 (141s -> 175s, durée 34s) — Relais batterie sur le toit
"""
import argparse
import glob
import os
import shutil
import subprocess

import cv2


def mmss(minutes: int, secondes: int) -> float:
    return float(minutes * 60 + secondes)


HERO_SEGMENT = (mmss(1, 16), mmss(1, 56))  # 76s -> 116s (40s)

CHAPITRES_SEGMENTS = [
    ("chap_01", mmss(2, 55), mmss(3, 6)),   # 175s -> 186s (11s) : Décollage & PRE_SCAN
    ("chap_02", mmss(0, 49), mmss(1, 10)),  # 49s  -> 70s  (21s) : Patrouille & ArUco ID 1
    ("chap_03", mmss(3, 21), mmss(3, 29)),  # 201s -> 209s (8s)  : Évitement LiDAR 360°
    ("chap_04", mmss(3, 39), mmss(3, 42)),  # 219s -> 222s (3s)  : Détection YOLO26n & LoRa
    ("chap_05", mmss(3, 43), mmss(4, 9)),   # 223s -> 249s (26s) : Sauvetage en caisse
    ("chap_06", mmss(2, 21), mmss(2, 55)),  # 141s -> 175s (34s) : Relais batterie toit
]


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


def sauver_captures_segment(cap, t_debut: float, t_fin: float, fps: float, total_frames: int, prefix: str, out_dir: str, cine_size=(1920, 1080)):
    t_capture = t_debut + 0.45 * (t_fin - t_debut)
    frame_idx = int(min(total_frames - 1, max(0, round(t_capture * fps))))
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
    ok, frame = cap.read()
    if not ok or frame is None:
        return
    h, w = frame.shape[:2]

    # 1. Vue Cinéma (quart supérieur gauche 75 % x 75 % de la composition multi-flux)
    cine = frame[0:int(h * 0.75), 0:int(w * 0.75)]
    cine_hd = cv2.resize(cine, cine_size, interpolation=cv2.INTER_AREA)
    cv2.imwrite(os.path.join(out_dir, f"{prefix}_cine.jpg"), cine_hd, [cv2.IMWRITE_JPEG_QUALITY, 92])

    # 2. Caméra Arrière ArUco (quart supérieur droit)
    rear = frame[0:int(h * 0.25), int(w * 0.75):w]
    cv2.imwrite(os.path.join(out_dir, f"{prefix}_rear.jpg"), rear, [cv2.IMWRITE_JPEG_QUALITY, 92])

    # 3. Caméra Nadir YOLO26n (milieu droit)
    nadir = frame[int(h * 0.25):int(h * 0.5833), int(w * 0.75):w]
    cv2.imwrite(os.path.join(out_dir, f"{prefix}_nadir.jpg"), nadir, [cv2.IMWRITE_JPEG_QUALITY, 92])


def exporter_clip_ffmpeg(ffmpeg_exe: str, src_video: str, start_sec: float, end_sec: float, vf_filter: str, out_mp4: str, maxrate: str = "4500k", bufsize: str = "9000k"):
    duree = max(1.0, end_sec - start_sec)
    cmd = [
        ffmpeg_exe,
        "-y",
        "-ss", f"{max(0.0, start_sec):.2f}",
        "-i", src_video,
        "-t", f"{duree:.2f}",
        "-vf", vf_filter,
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "23",
        "-maxrate", maxrate,
        "-bufsize", bufsize,
        "-pix_fmt", "yuv420p",
        "-an",
        "-movflags", "+faststart",
        out_mp4,
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)


def main():
    parser = argparse.ArgumentParser(description="Extrait les clips vidéo (Cinéma, Nadir, Arrière) pour GitHub Pages.")
    parser.add_argument("--video", type=str, default=None, help="Chemin vers la vidéo MP4 source.")
    parser.add_argument("--uhd", action="store_true", help="Exporter la vue cinéma en résolution native 2880x1620 au lieu de 1920x1080.")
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

    cine_w, cine_h = (2880, 1620) if args.uhd else (1920, 1080)
    cine_maxrate = "9000k" if args.uhd else "4500k"
    cine_bufsize = "18000k" if args.uhd else "9000k"

    # Captures JPG (posters) pour les 6 chapitres + Hero
    for nom, t_deb, t_fin in CHAPITRES_SEGMENTS:
        sauver_captures_segment(cap, t_deb, t_fin, fps, total_frames, nom, out_dir, cine_size=(cine_w, cine_h))
        print(f"  -> Posters {nom}_*.jpg ({t_deb:.0f}s -> {t_fin:.0f}s)")

    sauver_captures_segment(cap, HERO_SEGMENT[0], HERO_SEGMENT[1], fps, total_frames, "hero_tmp", out_dir, cine_size=(cine_w, cine_h))
    shutil.move(os.path.join(out_dir, "hero_tmp_cine.jpg"), os.path.join(out_dir, "hero_poster.jpg"))
    for suffix in ("rear", "nadir"):
        tmp_f = os.path.join(out_dir, f"hero_tmp_{suffix}.jpg")
        if os.path.exists(tmp_f):
            os.remove(tmp_f)
    cap.release()

    ffmpeg_exe = trouver_ffmpeg()
    if not ffmpeg_exe:
        raise RuntimeError(
            "ffmpeg introuvable. Installez-le avec : .\\venv_isaac\\Scripts\\pip.exe install imageio-ffmpeg"
        )

    vf_cine = f"crop=iw*0.75:ih*0.75:0:0,scale={cine_w}:{cine_h}"
    vf_nadir = "crop=iw*0.25:ih*0.3333:iw*0.75:ih*0.25,scale=trunc(iw/2)*2:trunc(ih/2)*2"
    vf_rear = "crop=iw*0.25:ih*0.25:iw*0.75:0,scale=trunc(iw/2)*2:trunc(ih/2)*2"

    print(f"[FFMPEG] Encodage des extraits vidéo (Cinéma {cine_w}x{cine_h} + Capteurs Nadir & Arrière)...")
    hero_mp4 = os.path.join(out_dir, "hero_loop.mp4")
    exporter_clip_ffmpeg(ffmpeg_exe, src_video, HERO_SEGMENT[0], HERO_SEGMENT[1], vf_cine, hero_mp4, cine_maxrate, cine_bufsize)
    print(f"  -> hero_loop.mp4 ({os.path.getsize(hero_mp4) / 1048576:.2f} Mo)")

    for nom, t_deb, t_fin in CHAPITRES_SEGMENTS:
        out_cine = os.path.join(out_dir, f"{nom}.mp4")
        out_nadir = os.path.join(out_dir, f"{nom}_nadir.mp4")
        out_rear = os.path.join(out_dir, f"{nom}_rear.mp4")

        exporter_clip_ffmpeg(ffmpeg_exe, src_video, t_deb, t_fin, vf_cine, out_cine, cine_maxrate, cine_bufsize)
        exporter_clip_ffmpeg(ffmpeg_exe, src_video, t_deb, t_fin, vf_nadir, out_nadir, "2500k", "5000k")
        exporter_clip_ffmpeg(ffmpeg_exe, src_video, t_deb, t_fin, vf_rear, out_rear, "2500k", "5000k")

        sz_c = os.path.getsize(out_cine) / 1048576
        sz_n = os.path.getsize(out_nadir) / 1048576
        sz_r = os.path.getsize(out_rear) / 1048576
        print(f"  -> {nom} : cinéma ({sz_c:.2f} Mo) | nadir ({sz_n:.2f} Mo) | arrière ({sz_r:.2f} Mo)")

    print(f"\n[OK] Tous les clips vidéo (Cinéma, Nadir, Arrière) sont prêts dans {out_dir}")


if __name__ == "__main__":
    main()
