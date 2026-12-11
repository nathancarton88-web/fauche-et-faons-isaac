import os
import cv2
import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DICTIONARY = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)


def verify_marker_file(filepath: str, expected_id: int) -> bool:
    """Vérifie qu'un fichier PNG existe et que OpenCV décode exactement expected_id."""
    if not os.path.exists(filepath):
        return False
    img = cv2.imread(filepath, cv2.IMREAD_GRAYSCALE)
    if img is None:
        return False

    # Ajout d'une marge blanche externe pour garantir la détection même si la bordure est fine
    padded = cv2.copyMakeBorder(img, 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=255)
    detector = cv2.aruco.ArucoDetector(DICTIONARY, cv2.aruco.DetectorParameters())
    corners, ids, _ = detector.detectMarkers(padded)
    if ids is None:
        return False
    detected_ids = [int(i) for i in ids.flatten()]
    return expected_id in detected_ids


def save_marker_with_border(
    marker_id: int,
    filename: str,
    size_px: int = 512,
    border_px: int = 64,
    force_regenerate: bool = False,
) -> str:
    """Génère (si absent ou invalide) et valide un marqueur ArUco DICT_4X4_50."""
    filepath = filename if os.path.isabs(filename) else os.path.join(SCRIPT_DIR, filename)

    if not force_regenerate and verify_marker_file(filepath, marker_id):
        print(f"[OK] Marqueur ArUco ID {marker_id} vérifié : {filepath}")
        return filepath

    marker = cv2.aruco.generateImageMarker(DICTIONARY, marker_id, size_px)
    canvas = np.full((size_px + 2 * border_px, size_px + 2 * border_px), 255, dtype=np.uint8)
    canvas[border_px : border_px + size_px, border_px : border_px + size_px] = marker
    cv2.imwrite(filepath, canvas)

    if not verify_marker_file(filepath, marker_id):
        raise RuntimeError(f"Échec de validation OpenCV après génération de {filepath} (ID {marker_id})")

    print(f"[GÉNÉRÉ] Marqueur ArUco ID {marker_id} créé et validé : {filepath}")
    return filepath


if __name__ == "__main__":
    save_marker_with_border(0, "aruco_base_0.png")     # Plateforme d'atterrissage sur le toit du tracteur
    save_marker_with_border(1, "aruco_tractor_1.png")  # Cible de suivi sur le tracteur