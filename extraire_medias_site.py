"""Extrait les clips vidÃ©o 1080p et captures de capteurs calÃ©s sur les sÃ©quences exactes de la simulation.

Utilisation dans E:\fauche_faons_isaac\ :
    .\venv_isaac\Scripts\python.exe extraire_medias_site.py

Segments configurÃ©s (dÃ©but, fin en secondes) :
  - hero_loop : 1:16 -> 1:56 (76s -> 116s, durÃ©e 40s)
  - chap_01   : 2:55 -> 3:06 (175s -> 186s, durÃ©e 11s) â€” DÃ©collage & PRE_SCAN
  - chap_02   : 0:49 -> 1:10 (49s -> 70s, durÃ©e 21s)   â€” Patrouille & suivi ArUco ID 1
  - chap_03   : 3:21 -> 3:29 (201s -> 209s, durÃ©e 8s)  â€” Ã‰vitement LiDAR 360Â°
  - chap_04   : 3:39 -> 3:42 (219s -> 222s, durÃ©e 3s)  â€” DÃ©tection YOLO26n & alerte LoRa
  - chap_05   : 3:43 -> 4:09 (223s -> 249s, durÃ©e 26s) â€” Sauvetage en caisse aÃ©rÃ©e
  - chap_06   : 2:21 -> 2:55 (141s -> 175s, durÃ©e 34s) â€” Relais batterie sur le toit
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
    ("chap_01", mmss(2, 55), mmss(3, 6)),   # 175s -> 186s (11s) : DÃ©collage & PRE_SCAN
    ("chap_02", mmss(0, 49), mmss(1, 10)),  # 49s  -> 70s  (21s) : Patrouille & ArUco ID 1
    ("chap_03", mmss(3, 21), mmss(3, 29)),  # 201s -> 209s (8s)  : Ã‰vitement LiDAR 360Â°
    ("chap_04", mmss(3, 39), mmss(3, 42)),  # 219s -> 222s (3s)  : DÃ©tection YOLO26n & LoRa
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
        raise FileNotFoundError("Aucune vidÃ©o .mp4 trouvÃ©e dans le dossier videos\\.")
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


def sauver_captures_segment(cap, t_debut: float, t_fin: float, fps: float, total_frames: int, prefix: str, out_dir: str):
    t_capture = t_debut + 0.45 * (t_fin - t_debut)
    frame_idx = int(min(total_frames - 1, max(0, round(t_capture * fps))))
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
    ok, frame = cap.read()
    if not ok or frame is None:
        return
    h, w = frame.shape[:2]

    # 1. Vue CinÃ©ma 1080p (quart supÃ©rieur gauche 75 % x 75 % de la composition multi-flux)
    cine = frame[0:int(h * 0.75), 0:int(w * 0.75)]
    cine_hd = cv2.resize(cine, (2880, 1620), interpolation=cv2.INTER_AREA)
    cv2.imwrite(os.path.join(out_dir, f"{prefix}_cine.jpg"), cine_hd, [cv2.IMWRITE_JPEG_QUALITY, 92])

    # 2. CamÃ©ra ArriÃ¨re ArUco (quart supÃ©rieur droit)
    rear = frame[0:int(h * 0.25), int(w * 0.75):w]
    cv2.imwrite(os.path.join(out_dir, f"{prefix}_rear.jpg"), rear, [cv2.IMWRITE_JPEG_QUALITY, 92])

    # 3. CamÃ©ra Nadir YOLO26n (milieu droit)
    nadir = frame[int(h * 0.25):int(h * 0.5833), int(w * 0.75):w]
    cv2.imwrite(os.path.join(out_dir, f"{prefix}_nadir.jpg"), nadir, [cv2.IMWRITE_JPEG_QUALITY, 92])


def exporter_clip_ffmpeg(ffmpeg_exe: str, src_video: str, start_sec: float, end_sec: float, out_mp4: str):
    duree = max(1.0, end_sec - start_sec)
    cmd = [
        ffmpeg_exe,
        "-y",
        "-ss", f"{max(0.0, start_sec):.2f}",
        "-i", src_video,
        "-t", f"{duree:.2f}",
        "-vf", "crop=iw*0.75:ih*0.75:0:0,scale=2880:1620",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "23",
        "-maxrate", "9000k",
        "-bufsize", "18000k",
        "-pix_fmt", "yuv420p",
        "-an",
        "-movflags", "+faststart",
        out_mp4,
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)


def main():
    parser = argparse.ArgumentParser(description="Extrait les clips 1080p exacts de la simulation pour GitHub Pages.")
    parser.add_argument("--video", type=str, default=None, help="Chemin vers la vidÃ©o MP4 source.")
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

    # Captures JPG 1080p pour les 6 chapitres + poster Hero (pris au milieu de 1:16 -> 1:56)
    for nom, t_deb, t_fin in CHAPITRES_SEGMENTS:
        sauver_captures_segment(cap, t_deb, t_fin, fps, total_frames, nom, out_dir)
        print(f"  -> Images {nom}_*.jpg ({t_deb:.0f}s -> {t_fin:.0f}s)")

    sauver_captures_segment(cap, HERO_SEGMENT[0], HERO_SEGMENT[1], fps, total_frames, "hero_tmp", out_dir)
    shutil.move(os.path.join(out_dir, "hero_tmp_cine.jpg"), os.path.join(out_dir, "hero_poster.jpg"))
    for suffix in ("rear", "nadir"):
        tmp_f = os.path.join(out_dir, f"hero_tmp_{suffix}.jpg")
        if os.path.exists(tmp_f):
            os.remove(tmp_f)
    cap.release()

    # DÃ©coupe des 7 extraits MP4 exacts en 1080p via ffmpeg
    ffmpeg_exe = trouver_ffmpeg()
    if not ffmpeg_exe:
        raise RuntimeError(
            "ffmpeg introuvable. Installez-le avec : .\\venv_isaac\\Scripts\\pip.exe install imageio-ffmpeg"
        )

    print("[FFMPEG] Encodage des extraits exacts (1920x1080 H.264 web)...")
    hero_mp4 = os.path.join(out_dir, "hero_loop.mp4")
    exporter_clip_ffmpeg(ffmpeg_exe, src_video, HERO_SEGMENT[0], HERO_SEGMENT[1], hero_mp4)
    print(f"  -> hero_loop.mp4 ({HERO_SEGMENT[0]:.0f}s -> {HERO_SEGMENT[1]:.0f}s, {os.path.getsize(hero_mp4) / 1048576:.2f} Mo)")

    for nom, t_deb, t_fin in CHAPITRES_SEGMENTS:
        out_mp4 = os.path.join(out_dir, f"{nom}.mp4")
        exporter_clip_ffmpeg(ffmpeg_exe, src_video, t_deb, t_fin, out_mp4)
        print(f"  -> {nom}.mp4 ({t_deb:.0f}s -> {t_fin:.0f}s, {os.path.getsize(out_mp4) / 1048576:.2f} Mo)")

    print(f"\n[OK] Extraction 1080p terminÃ©e dans {out_dir}")


if __name__ == "__main__":
    main()


