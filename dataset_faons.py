"""Génère des images annotées de la caméra nadir pour entraîner YOLO26n à reconnaître les faons.

Les positions des faons simulés servent UNIQUEMENT à annoter les images d'entraînement.
En vol, le drone ne voit que l'image RGB.

Appelé par : fauche_mission_isaac.py --dataset 3500
         ou : fauche_mission_isaac.py --test-negatif 5000   (images SANS faon, dossier test_negatif,
              prises comme en mission au-dessus de la prairie, pour mesurer les fausses détections)
"""
import math
import os
import shutil

import cv2
import numpy as np
from pxr import Gf, Usd, UsdGeom, Vt
from scipy.spatial.transform import Rotation

import realisme_faons as rf

W, H = 640, 480
FX = FY = 640.0 * (3.4 / 5.10)   # identique à la caméra nadir de la mission


def _points_monde(stage, chemin):
    """Sommets de tous les maillages visibles d'un faon (repère monde)."""
    cache = UsdGeom.XformCache(Usd.TimeCode.Default())
    prim_racine = stage.GetPrimAtPath(chemin)
    if not prim_racine.IsValid():
        return None
    pts = []
    for prim in Usd.PrimRange(prim_racine, Usd.TraverseInstanceProxies()):
        if not prim.IsA(UsdGeom.Mesh):
            continue
        if UsdGeom.Imageable(prim).ComputeVisibility() == UsdGeom.Tokens.invisible:
            continue
        brut = UsdGeom.Mesh(prim).GetPointsAttr().Get()
        if not brut:
            continue
        local = np.asarray(brut, np.float64)
        m = np.array(cache.GetLocalToWorldTransform(prim))
        pts.append(local @ m[:3, :3] + m[3, :3])
    return np.concatenate(pts) if pts else None


def _boite(points, cam_pos, rot_corps):
    """Boîte englobante (x1, y1, x2, y2) du faon dans l'image, ou None si trop hors champ."""
    if points is None or len(points) == 0:
        return None
    rel = rot_corps.inv().apply(points - cam_pos)
    prof = -rel[:, 2]
    if np.any(prof < 0.3):
        return None
    u = W / 2 - FX * rel[:, 1] / prof
    v = H / 2 - FY * rel[:, 0] / prof
    x1, y1, x2, y2 = u.min(), v.min(), u.max(), v.max()
    cx1, cy1, cx2, cy2 = max(x1, 0), max(y1, 0), min(x2, W - 1), min(y2, H - 1)
    if cx2 - cx1 < 8 or cy2 - cy1 < 8:
        return None
    if (cx2 - cx1) * (cy2 - cy1) < 0.35 * (x2 - x1) * (y2 - y1):
        return None
    return cx1, cy1, cx2, cy2


def _point_negatif_foret(rng):
    """Tire une vue sans faon sur la lisière, les cimes d'arbres (dont feuillage roux) ou la grange."""
    zone = int(rng.integers(0, 6))
    if zone == 0:    # lisière ouest (herbe + piquets + premiers arbres)
        return float(rng.uniform(-27.0, -17.5)), float(rng.uniform(-16.0, 24.0)), float(rng.uniform(6.5, 11.5))
    if zone == 1:    # lisière est (herbe + feuillage roux en bout de bande)
        return float(rng.uniform(23.5, 33.0)), float(rng.uniform(-16.0, 24.0)), float(rng.uniform(6.5, 11.5))
    if zone == 2:    # lisière sud (clôture + forêt)
        return float(rng.uniform(-18.0, 24.0)), float(rng.uniform(-22.0, -13.5)), float(rng.uniform(6.5, 11.5))
    if zone == 3:    # lisière nord (clôture + forêt)
        return float(rng.uniform(-18.0, 24.0)), float(rng.uniform(21.5, 30.0)), float(rng.uniform(6.5, 11.5))
    if zone == 4:    # survol de la forêt dense (cimes 6..13 m -> caméra à 12,5..16,5 m)
        for _ in range(20):
            cx = float(rng.uniform(-52.0, 62.0))
            cy = float(rng.uniform(-48.0, 56.0))
            if not (-21.0 <= cx <= 27.0 and -16.0 <= cy <= 24.0):
                return cx, cy, float(rng.uniform(12.5, 16.5))
        return 34.0, 12.0, 14.0
    # zone 5 : grange rouge et silo métallique
    return float(rng.uniform(35.0, 45.0)), float(rng.uniform(-24.0, -16.0)), float(rng.uniform(11.0, 14.5))


def generer(nb_images: int, dossier: str, app, world, stage, camera, faons, herbe_xy, herbe_echelles,
            attr_echelles, op_tracteur, op_tracteur_rot, fermier, terrain_z, graine: int = 1234, negatifs: bool = False):
    """negatifs=True : aucune image avec faon, tout dans images/test, vues de la prairie à l'altitude de la
    mission (5,5 à 7,5 m) avec, comme à l'entraînement, bandes fauchées, tracteur et agriculteur."""
    rng = np.random.default_rng(graine)
    lots = ("test",) if negatifs else ("train", "val")
    for sous in [f"images/{l}" for l in lots] + [f"labels/{l}" for l in lots] + ["apercu"]:
        chemin = os.path.join(dossier, sous)
        shutil.rmtree(chemin, ignore_errors=True)
        os.makedirs(chemin)

    dome = stage.GetPrimAtPath("/World/SkyDome").GetAttribute("inputs:intensity")
    soleil = stage.GetPrimAtPath("/World/SunLight").GetAttribute("inputs:intensity")
    dome0, soleil0 = dome.Get(), soleil.Get()
    rot_soleil = UsdGeom.Xformable(stage.GetPrimAtPath("/World/SunLight")).GetOrderedXformOps()[0]

    ops = []
    for f in faons:
        x = UsdGeom.Xformable(f["translate_op"].GetAttr().GetPrim())
        ordre = x.GetOrderedXformOps()
        ops.append((ordre[0], ordre[1], x.AddScaleOp()))

    intacte = rf.ECHELLES_SANS_NIDS.copy()
    camera.initialize()
    camera.set_focal_length(3.4)
    camera.set_horizontal_aperture(5.10)
    camera.set_clipping_range(0.05, 1000.0)

    nb_boites = 0
    nb_neg_foret = 0
    for i in range(nb_images):
        if not app.is_running():
            break

        if negatifs:   # jeu de test : jamais de faon, toujours au-dessus de la parcelle, altitude de mission
            nb, neg_foret = 0, False
        else:
            # 35 % d'images négatives (sans faon), dont ~65 % sur la lisière, la forêt rousse et les bâtiments
            nb = int(rng.choice([0, 1, 2, 3], p=[0.35, 0.42, 0.16, 0.07]))
            neg_foret = (nb == 0) and (rng.uniform() < 0.65)
        if negatifs:
            h = float(rng.uniform(5.5, 7.5))
            cx, cy = float(rng.uniform(-11.0, 19.0)), float(rng.uniform(-10.5, 18.5))
        elif neg_foret:
            cx, cy, h = _point_negatif_foret(rng)
            nb_neg_foret += 1
        else:
            h = float(rng.uniform(3.4, 7.8))
            cx, cy = float(rng.uniform(-11.0, 19.0)), float(rng.uniform(-10.5, 18.5))

        lacet = float(rng.uniform(-math.pi, math.pi))
        rot = Rotation.from_euler("ZYX", [lacet, rng.normal(0, 0.09), rng.normal(0, 0.09)])
        sol = terrain_z(cx, cy)
        cam_pos = np.array([cx, cy, sol + h])

        places = []
        for k, (op_t, op_r, op_s) in enumerate(ops):
            if k < nb:
                local = rot.apply([rng.uniform(-0.48, 0.48) * h, rng.uniform(-0.66, 0.66) * h, 0.0])
                fx, fy = cx + local[0], cy + local[1]
                places.append((k, fx, fy))
            else:
                fx, fy = -70.0 - 3 * k, -70.0
            op_t.Set(Gf.Vec3d(float(fx), float(fy), float(terrain_z(fx, fy) - 0.03)))
            op_r.Set(float(rng.uniform(0, 360)))
            e = float(rng.uniform(0.85, 1.2))
            op_s.Set(Gf.Vec3f(e, e, e))

        # Herbe : nids plus ou moins marqués, parfois une bande déjà fauchée
        echelles = intacte.copy()
        rf.amenager_nids(herbe_xy, echelles, [(p[1], p[2]) for p in places], force=float(rng.uniform(0.4, 1.0)))
        if not neg_foret and rng.uniform() < 0.3:
            bande = np.abs(herbe_xy[:, 1] - (cy + rng.uniform(-6, 6))) < rng.uniform(1.0, 4.0)
            for _, fx, fy in places:
                bande &= np.hypot(herbe_xy[:, 0] - fx, herbe_xy[:, 1] - fy) > 0.8
            echelles[bande, 2] = 0.16
        attr_echelles.Set(Vt.Vec3fArray.FromNumpy(echelles.astype(np.float32)))

        # Distracteurs : tracteur et agriculteur (dans la parcelle uniquement)
        if not neg_foret and rng.uniform() < 0.2:
            tx, ty = cx + rng.uniform(-5, 5), cy + rng.uniform(-5, 5)
            if any(math.hypot(tx - p[1], ty - p[2]) < 3.5 for p in places):
                tx, ty = -60.0, 40.0
        else:
            tx, ty = -60.0, 40.0
        op_tracteur.Set(Gf.Vec3d(float(tx), float(ty), float(terrain_z(tx, ty))))
        op_tracteur_rot.Set(float(rng.uniform(0, 360)))
        if not neg_foret and rng.uniform() < 0.15:
            px, py = cx + rng.uniform(-3, 3), cy + rng.uniform(-3, 3)
            fermier["img"].MakeVisible()
            fermier["pos_op"].Set(Gf.Vec3d(float(px), float(py), float(terrain_z(px, py))))
            fermier["rot_op"].Set(float(rng.uniform(0, 360)))
        else:
            fermier["img"].MakeInvisible()

        dome.Set(float(dome0 * rng.uniform(0.65, 1.35)))
        soleil.Set(float(soleil0 * rng.uniform(0.3, 1.8)))
        rot_soleil.Set(Gf.Vec3f(float(rng.uniform(15, 55)), float(rng.uniform(-65, -25)), float(rng.uniform(-180, 180))))

        q = (rot * Rotation.from_euler("Y", 90.0, degrees=True)).as_quat()
        camera.set_world_pose(position=cam_pos, orientation=np.array([q[3], q[0], q[1], q[2]]), camera_axes="world")
        for _ in range(14):  # laisse le rendu RTX se stabiliser
            world.step(render=True)
        rgba = camera.get_rgba()
        if rgba is None or rgba.size == 0:
            continue
        image = cv2.cvtColor(np.ascontiguousarray(rgba[:, :, :3]), cv2.COLOR_RGB2BGR)
        if rng.uniform() < 0.3:  # flou de bougé léger
            image = cv2.GaussianBlur(image, (3, 3), 0)

        lignes, boites = [], []
        for k, _, _ in places:
            b = _boite(_points_monde(stage, f"/World/Fawns/{faons[k]['name']}"), cam_pos, rot)
            if b:
                x1, y1, x2, y2 = b
                boites.append(b)
                lignes.append(f"0 {(x1 + x2) / 2 / W:.6f} {(y1 + y2) / 2 / H:.6f} {(x2 - x1) / W:.6f} {(y2 - y1) / H:.6f}")
        nb_boites += len(lignes)

        lot = "test" if negatifs else ("val" if i % 7 == 0 else "train")
        cv2.imwrite(os.path.join(dossier, "images", lot, f"{i:05d}.jpg"), image, [cv2.IMWRITE_JPEG_QUALITY, 93])
        with open(os.path.join(dossier, "labels", lot, f"{i:05d}.txt"), "w") as f:
            f.write("\n".join(lignes))
        if (lignes or negatifs) and len(os.listdir(os.path.join(dossier, "apercu"))) < 20:
            vue = image.copy()
            for x1, y1, x2, y2 in boites:
                cv2.rectangle(vue, (int(x1), int(y1)), (int(x2), int(y2)), (0, 0, 255), 2)
            cv2.imwrite(os.path.join(dossier, "apercu", f"{i:05d}.jpg"), vue)
        if i % 100 == 0:
            print(f"[DATASET] {i}/{nb_images} images, {nb_boites} faons annotés (dont {nb_neg_foret} négatifs forêt/lisière)", flush=True)

    with open(os.path.join(dossier, "data.yaml"), "w", encoding="utf-8") as f:
        racine = os.path.abspath(dossier).replace("\\", "/")
        if negatifs:
            f.write(f"path: {racine}\ntrain: images/test\nval: images/test\nnames:\n  0: faon\n")
        else:
            f.write(f"path: {racine}\ntrain: images/train\nval: images/val\nnames:\n  0: faon\n")
    print(f"[DATASET] Terminé : {nb_boites} faons annotés, {nb_neg_foret} négatifs forêt/lisière. Vérifie {dossier}/apercu")