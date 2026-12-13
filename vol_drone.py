"""Vol du drone, perception (caméras, ArUco, LiDAR PhysX 360°) et couplage tracteur.

À importer APRÈS l'instanciation de SimulationApp (utilise pxr et pegasus).
"""
import math

import cv2
import numpy as np
from pxr import Gf, Sdf, UsdPhysics
from scipy.spatial.transform import Rotation

from detection_yolo import CONFIANCE

from pegasus.simulator.logic.backends.backend import Backend, BackendConfig

LIDAR_BRUIT_M = 0.08       # écart-type du bruit gaussien sur les mesures LiDAR (m)
DRONE_POS_BRUIT_M = 0.06   # écart-type du bruit de localisation GPS/VIO du drone en XY (m)


class DualCameraViewer:
    """Afficheur double caméra (OpenCV avec fallback Tkinter)."""

    def __init__(self):
        self.mode = "none"
        self.first_frame = True
        self.tk_root = None
        self.lbl_rear = None
        self.lbl_nadir = None
        self._img_rear_ref = None
        self._img_nadir_ref = None

        try:
            cv2.namedWindow("Camera 1 - Arriere (Suivi Tracteur ID 1)", cv2.WINDOW_NORMAL)
            cv2.resizeWindow("Camera 1 - Arriere (Suivi Tracteur ID 1)", 760, 428)
            cv2.moveWindow("Camera 1 - Arriere (Suivi Tracteur ID 1)", 20, 30)

            cv2.namedWindow("Camera 2 - Nadir (Plateforme ID 0 & Faons)", cv2.WINDOW_NORMAL)
            cv2.resizeWindow("Camera 2 - Nadir (Plateforme ID 0 & Faons)", 640, 480)
            cv2.moveWindow("Camera 2 - Nadir (Plateforme ID 0 & Faons)", 800, 30)
            self.mode = "opencv"
        except Exception:
            try:
                import tkinter as tk
                self.tk_root = tk.Tk()
                self.tk_root.title("Flux Caméras Drone - Arrière (ID 1) & Nadir (ID 0 / Faons)")
                self.tk_root.attributes("-topmost", True)
                self.lbl_rear = tk.Label(self.tk_root)
                self.lbl_rear.pack(side=tk.LEFT, padx=4, pady=4)
                self.lbl_nadir = tk.Label(self.tk_root)
                self.lbl_nadir.pack(side=tk.RIGHT, padx=4, pady=4)
                self.tk_root.update()
                self.tk_root.attributes("-topmost", False)
                self.mode = "tkinter"
            except Exception as exc:
                print(f"[AVERTISSEMENT] Affichage externe indisponible ({exc}).")

    def update(self, bgr_rear, bgr_nadir):
        if self.mode == "opencv":
            if bgr_rear is not None:
                cv2.imshow("Camera 1 - Arriere (Suivi Tracteur ID 1)", bgr_rear)
            if bgr_nadir is not None:
                cv2.imshow("Camera 2 - Nadir (Plateforme ID 0 & Faons)", bgr_nadir)
            if self.first_frame:
                try:
                    cv2.setWindowProperty("Camera 1 - Arriere (Suivi Tracteur ID 1)", cv2.WND_PROP_TOPMOST, 1)
                    cv2.setWindowProperty("Camera 2 - Nadir (Plateforme ID 0 & Faons)", cv2.WND_PROP_TOPMOST, 1)
                    cv2.waitKey(1)
                    cv2.setWindowProperty("Camera 1 - Arriere (Suivi Tracteur ID 1)", cv2.WND_PROP_TOPMOST, 0)
                    cv2.setWindowProperty("Camera 2 - Nadir (Plateforme ID 0 & Faons)", cv2.WND_PROP_TOPMOST, 0)
                except Exception:
                    pass
                self.first_frame = False
            cv2.waitKey(1)

        elif self.mode == "tkinter" and self.tk_root is not None:
            import tkinter as tk
            try:
                if bgr_rear is not None:
                    small_r = cv2.resize(bgr_rear, (640, 360))
                    rgb_r = cv2.cvtColor(small_r, cv2.COLOR_BGR2RGB)
                    ppm_r = f"P6 {rgb_r.shape[1]} {rgb_r.shape[0]} 255\n".encode("ascii") + rgb_r.tobytes()
                    self._img_rear_ref = tk.PhotoImage(data=ppm_r)
                    self.lbl_rear.configure(image=self._img_rear_ref)
                if bgr_nadir is not None:
                    small_n = cv2.resize(bgr_nadir, (int(360 * bgr_nadir.shape[1] / bgr_nadir.shape[0]), 360))
                    rgb_n = cv2.cvtColor(small_n, cv2.COLOR_BGR2RGB)
                    ppm_n = f"P6 {rgb_n.shape[1]} {rgb_n.shape[0]} 255\n".encode("ascii") + rgb_n.tobytes()
                    self._img_nadir_ref = tk.PhotoImage(data=ppm_n)
                    self.lbl_nadir.configure(image=self._img_nadir_ref)
                self.tk_root.update_idletasks()
                self.tk_root.update()
            except Exception:
                self.mode = "none"

    def close(self):
        if self.mode == "opencv":
            cv2.destroyAllWindows()
        elif self.mode == "tkinter" and self.tk_root is not None:
            try:
                self.tk_root.destroy()
            except Exception:
                pass


class FaucheFlightBackend(Backend):
    """Contrôleur de vol Pegasus (asservissement position/vitesse + attitude)."""

    def __init__(self):
        super().__init__(config=BackendConfig())
        self.t = 0.0
        self.pos = np.zeros(3)
        self.vel = np.zeros(3)
        self.rot = Rotation.identity()
        self.ang_vel = np.zeros(3)

        self.target_pos = np.array([-5.3, -8.0, 0.2])
        self.target_vel = np.array([0.0, 0.0, 0.0])
        self.target_yaw = 0.0
        self.motors_enabled = True
        self.rotor_speeds = [0.0, 0.0, 0.0, 0.0]

        self.mass = 1.5
        self.g = 9.81
        self.kt = 8.54858e-6
        self.arm_x = 0.13
        self.arm_y = 0.22
        self.km = 1.0e-6

    def start(self):
        pass

    def stop(self):
        pass

    def reset(self):
        self.t = 0.0

    def update_sensor(self, sensor_type: str, data):
        pass

    def update_graphical_sensor(self, sensor_type: str, data):
        pass

    def update_state(self, state):
        self.pos = np.array(state.position)
        self.vel = np.array(state.linear_velocity)
        self.rot = Rotation.from_quat(state.attitude)
        self.ang_vel = np.array(state.angular_velocity)

    def update(self, dt: float):
        self.t += dt
        if not self.motors_enabled:
            self.rotor_speeds = [0.0, 0.0, 0.0, 0.0]
            return

        self.target_pos = self.target_pos + self.target_vel * dt

        kp_pos = np.array([2.6, 2.6, 4.8])
        kd_vel = np.array([2.7, 2.7, 3.4])
        acc_des = kp_pos * (self.target_pos - self.pos) + kd_vel * (self.target_vel - self.vel)
        acc_des[2] += self.g
        acc_des = np.clip(acc_des, [-5.0, -5.0, 2.0], [5.0, 5.0, 18.0])

        f_world = self.mass * acc_des
        z_body = self.rot.apply([0.0, 0.0, 1.0])
        total_thrust = max(0.0, float(np.dot(f_world, z_body)))

        z_b_des = f_world / (np.linalg.norm(f_world) + 1e-6)
        x_c = np.array([math.cos(self.target_yaw), math.sin(self.target_yaw), 0.0])
        y_b_des = np.cross(z_b_des, x_c)
        y_b_des /= (np.linalg.norm(y_b_des) + 1e-6)
        x_b_des = np.cross(y_b_des, z_b_des)
        r_des = Rotation.from_matrix(np.column_stack((x_b_des, y_b_des, z_b_des)))

        r_err_mat = r_des.as_matrix().T @ self.rot.as_matrix()
        rot_err = 0.5 * np.array([
            r_err_mat[2, 1] - r_err_mat[1, 2],
            r_err_mat[0, 2] - r_err_mat[2, 0],
            r_err_mat[1, 0] - r_err_mat[0, 1],
        ])

        torques = -np.array([4.5, 4.5, 1.4]) * rot_err - np.array([0.8, 0.8, 0.35]) * self.ang_vel

        t_per_motor = total_thrust / 4.0
        d_roll = torques[0] / (4.0 * self.arm_y)
        d_pitch = torques[1] / (4.0 * self.arm_x)
        d_yaw = torques[2] / (4.0 * self.km / self.kt)

        f_motors = [
            t_per_motor - d_roll - d_pitch - d_yaw,
            t_per_motor + d_roll + d_pitch - d_yaw,
            t_per_motor + d_roll - d_pitch + d_yaw,
            t_per_motor - d_roll + d_pitch + d_yaw,
        ]
        self.rotor_speeds = [
            float(np.clip(math.sqrt(max(0.0, f) / self.kt), 0.0, 1100.0))
            for f in f_motors
        ]

    def input_reference(self):
        return self.rotor_speeds


class Lidar360:
    """LiDAR 360° par raycast PhysX 3D (3 nappes verticales) avec bruit réglable."""

    PHASES_ACTIVES = (
        "TAKEOFF", "PRE_SCAN", "PATROL_PASS", "HEADLAND_TURN",
        "FAWN_APPROACH", "FAWN_RESCUE", "REJOIN",
        "SWAP_SEARCH_PAD", "FINAL_SEARCH_PAD", "SWAP_TAKEOFF",
    )

    def __init__(self, n_rays: int = 36, portee: float = 12.0, marge_xy: float = 4.2,
                 bruit_m: float = LIDAR_BRUIT_M, seed: int = 77):
        self.n_rays = n_rays
        self.portee = portee
        self.marge_xy = marge_xy
        self.bruit_m = float(bruit_m)
        self.rng = np.random.default_rng(seed)
        self.angles_locaux = np.linspace(0.0, 2.0 * math.pi, n_rays, endpoint=False, dtype=np.float32)
        self.derniers_rayons = np.full(n_rays, portee, dtype=np.float32)
        self.dist_min = portee
        self.evitement_actif = False
        self._sq = None

    def _scene_query(self):
        if self._sq is None:
            import omni.physx
            self._sq = omni.physx.get_physx_scene_query_interface()
        return self._sq

    def scanner(self, drone_pos: np.ndarray, drone_yaw: float):
        sq = self._scene_query()
        rayons = np.full(self.n_rays, self.portee, dtype=np.float32)
        z_max_proche = float(drone_pos[2])

        px, py, pz = float(drone_pos[0]), float(drone_pos[1]), float(drone_pos[2])
        angles_monde = drone_yaw + self.angles_locaux
        r_depart = 0.45
        dist_max = max(0.5, self.portee - r_depart)

        for dz in (-0.4, 0.0, 0.6):
            oz = pz + dz
            for i in range(self.n_rays):
                ux = math.cos(float(angles_monde[i]))
                uy = math.sin(float(angles_monde[i]))
                origine = (px + r_depart * ux, py + r_depart * uy, oz)
                hit = sq.raycast_closest(origine, (ux, uy, 0.0), dist_max)
                if hit and hit.get("hit"):
                    d_mes = r_depart + float(hit["distance"])
                    if d_mes < rayons[i]:
                        rayons[i] = d_mes

        if self.bruit_m > 0.0:
            echos = rayons < (self.portee - 0.05)
            if np.any(echos):
                bruit = self.rng.normal(0.0, self.bruit_m, size=int(np.sum(echos))).astype(np.float32)
                rayons[echos] = np.clip(rayons[echos] + bruit, 0.25, self.portee)

        self.derniers_rayons = rayons
        self.dist_min = float(np.min(rayons))

        if self.dist_min < 3.2:
            idx_min = int(np.argmin(rayons))
            a_min = float(angles_monde[idx_min])
            d_probe = min(self.portee, float(rayons[idx_min]) + 1.2)
            hx = px + d_probe * math.cos(a_min)
            hy = py + d_probe * math.sin(a_min)
            hit_top = sq.raycast_closest((hx, hy, pz + 12.0), (0.0, 0.0, -1.0), 16.0)
            if hit_top and hit_top.get("hit"):
                z_max_proche = max(z_max_proche, (pz + 12.0) - float(hit_top["distance"]))
            else:
                z_max_proche = max(z_max_proche, pz + 2.5)

        return rayons, z_max_proche

    def eviter(self, drone_pos: np.ndarray, drone_yaw: float, target_pos: np.ndarray, target_vel: np.ndarray, phase: str):
        rayons, z_max_proche = self.scanner(drone_pos, drone_yaw)
        if phase not in self.PHASES_ACTIVES or self.dist_min >= self.marge_xy:
            self.evitement_actif = False
            return target_pos, target_vel

        self.evitement_actif = True
        angles_monde = drone_yaw + self.angles_locaux
        v_des = target_pos[:2] - drone_pos[:2]
        n_des = float(np.linalg.norm(v_des))
        dir_des = (v_des / n_des) if n_des > 0.1 else np.array([math.cos(drone_yaw), math.sin(drone_yaw)])

        repulsion = np.zeros(2, dtype=np.float64)
        tangente = np.zeros(2, dtype=np.float64)
        for i in range(self.n_rays):
            d = float(rayons[i])
            if d >= self.marge_xy:
                continue
            w = ((self.marge_xy - d) / self.marge_xy) ** 2
            ux, uy = math.cos(float(angles_monde[i])), math.sin(float(angles_monde[i]))
            repulsion[0] -= ux * w
            repulsion[1] -= uy * w
            t_gauche = np.array([-uy, ux])
            signe = 1.0 if float(np.dot(t_gauche, dir_des)) >= 0.0 else -1.0
            tangente += signe * t_gauche * (0.65 * w)

        v_evit = repulsion * 3.0 + tangente * 1.6
        norme_evit = float(np.linalg.norm(v_evit))
        if norme_evit > 3.2:
            v_evit = v_evit * (3.2 / norme_evit)

        idx_min = int(np.argmin(rayons))
        obs_dir = np.array([math.cos(float(angles_monde[idx_min])), math.sin(float(angles_monde[idx_min]))])
        new_vel = target_vel.copy()
        proj_vel = float(np.dot(new_vel[:2], obs_dir))
        if proj_vel > 0.0 and self.dist_min < 3.4:
            k_frein = np.clip((3.4 - self.dist_min) / 1.8, 0.0, 1.0)
            new_vel[:2] -= obs_dir * (proj_vel * k_frein)

        new_vel[:2] += v_evit
        v_xy_norm = float(np.linalg.norm(new_vel[:2]))
        if v_xy_norm > 3.4:
            new_vel[:2] *= 3.4 / v_xy_norm

        new_pos = target_pos.copy()
        new_pos[:2] = drone_pos[:2] + new_vel[:2] * 0.45

        if self.dist_min < 2.8:
            z_securite = min(13.0, z_max_proche + 1.6)
            new_pos[2] = max(float(new_pos[2]), z_securite)

        return new_pos, new_vel

    def dessiner_radar(self, bgr: np.ndarray):
        if bgr is None:
            return
        h, w = bgr.shape[:2]
        cx, cy, rad = w - 58, h - 58, 42
        cv2.circle(bgr, (cx, cy), rad + 4, (20, 20, 20), -1)
        cv2.circle(bgr, (cx, cy), rad, (80, 90, 80), 1)
        cv2.circle(bgr, (cx, cy), int(rad * self.marge_xy / self.portee), (0, 140, 255), 1)

        for i in range(self.n_rays):
            d = float(self.derniers_rayons[i])
            a = float(self.angles_locaux[i])
            px = int(cx - math.sin(a) * (d / self.portee) * rad)
            py = int(cy - math.cos(a) * (d / self.portee) * rad)
            col = (0, 60, 255) if d < self.marge_xy else (50, 210, 70)
            cv2.line(bgr, (cx, cy), (px, py), col, 1)
            if d < self.portee - 0.1:
                cv2.circle(bgr, (px, py), 2, (0, 180, 255), -1)

        cv2.circle(bgr, (cx, cy), 3, (255, 255, 255), -1)
        txt = f"LIDAR:{self.dist_min:.1f}m" + (" EVIT!" if self.evitement_actif else "")
        col_txt = (0, 140, 255) if self.evitement_actif else (180, 255, 180)
        cv2.putText(bgr, txt, (w - 132, h - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.44, col_txt, 1)


def marker_fraction(path: str, marker_id: int) -> float:
    img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    padded = cv2.copyMakeBorder(img, 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=255)
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    corners, ids, _ = cv2.aruco.ArucoDetector(dictionary, cv2.aruco.DetectorParameters()).detectMarkers(padded)
    c = corners[list(ids.flatten()).index(marker_id)][0]
    return float(np.linalg.norm(c[0] - c[1]) / img.shape[1])


def locate_on_ground_plane(u: float, v: float, drone_pos, drone_rot, fx: float, fy: float, cx: float, cy: float, plane_z: float):
    cam_pos = drone_pos + drone_rot.apply([0.0, 0.0, -0.05])
    ray = drone_rot.apply([-(v - cy) / fy, -(u - cx) / fx, -1.0])
    if ray[2] > -0.1 or cam_pos[2] <= plane_z:
        return None
    return (cam_pos + ray * ((plane_z - cam_pos[2]) / ray[2]))[:2]


def locate_rear_target(u: float, v: float, depth: float, drone_rot, fx: float, fy: float, cx: float, cy: float):
    cam_rot = Rotation.from_euler("ZY", [180.0, 32.0], degrees=True)
    ray = np.array([1.0, -(u - cx) / fx, -(v - cy) / fy]) * depth
    return drone_rot.apply(np.array([-0.15, 0.0, 0.05]) + cam_rot.apply(ray))


def detection_faon_valide(u: float, v: float, box, conf: float, xy: np.ndarray,
                          drone_pos: np.ndarray, fx: float, fy: float, sol_z: float) -> tuple:
    """Filtre géométrique : confiance, géofence parcelle et taille physique du faon."""
    if conf < CONFIANCE:
        return False, "conf"
    if not (-13.5 <= float(xy[0]) <= 21.5 and -12.5 <= float(xy[1]) <= 20.5):
        return False, "hors_champ"
    if hasattr(box, "__len__") and len(box) == 4:
        alt = max(1.0, float(drone_pos[2]) - sol_z)
        w_m = abs(float(box[2]) - float(box[0])) * alt / fx
        h_m = abs(float(box[3]) - float(box[1])) * alt / fy
        diam_m = max(w_m, h_m)
        if diam_m < 0.18 or diam_m > 1.35:
            return False, "taille"
    return True, "ok"


def attach_drone_to_tractor(stage, drone_pos, tractor_x: float, tractor_y: float, tractor_yaw: float, pad_z: float):
    if stage.GetPrimAtPath("/World/TractorLandingJoint").IsValid():
        return
    drone_body_path = "/World/quadrotor/body"
    if not stage.GetPrimAtPath(drone_body_path).IsValid():
        for prim in stage.Traverse():
            p_str = str(prim.GetPath())
            if p_str.startswith("/World/quadrotor") and prim.HasAPI(UsdPhysics.RigidBodyAPI):
                drone_body_path = p_str
                break

    dx = float(drone_pos[0] - tractor_x)
    dy = float(drone_pos[1] - tractor_y)
    ca, sa = math.cos(-tractor_yaw), math.sin(-tractor_yaw)
    rel_x = ca * dx - sa * dy
    rel_y = sa * dx + ca * dy
    rel_z = float(pad_z + 0.15)

    joint = UsdPhysics.FixedJoint.Define(stage, "/World/TractorLandingJoint")
    joint.CreateBody0Rel().SetTargets([Sdf.Path("/World/Tractor")])
    joint.CreateBody1Rel().SetTargets([Sdf.Path(drone_body_path)])
    joint.CreateLocalPos0Attr().Set(Gf.Vec3f(rel_x, rel_y, rel_z))
    joint.CreateLocalRot0Attr().Set(Gf.Quatf(1.0, 0.0, 0.0, 0.0))
    joint.CreateLocalPos1Attr().Set(Gf.Vec3f(0.0, 0.0, 0.0))
    joint.CreateLocalRot1Attr().Set(Gf.Quatf(1.0, 0.0, 0.0, 0.0))


def detach_drone_from_tractor(stage):
    if stage.GetPrimAtPath("/World/TractorLandingJoint").IsValid():
        stage.RemovePrim("/World/TractorLandingJoint")