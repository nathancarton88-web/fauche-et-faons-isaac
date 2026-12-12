import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

/* ==========================================================================
   FAUCHE & FAONS — Contrôleur vidéo multi-caméras, Assemblage 3D & Matériel
   ========================================================================== */

const YOUTUBE_VIDEO_ID = "";

const SEQUENCES = [
  {
    code: "PRE_SCAN",
    title: "Décollage & balayage initial PRE_SCAN",
    metrics: "Altitude 6,5 m · Vitesse tracteur 0,0 m/s · Zone 2,2 → 9,5 m",
    desc: "Avant l'avancée de la barre de fauche, le drone décolle depuis le toit du tracteur et inspecte la zone comprise entre 2,2 m et 9,5 m afin de supprimer tout angle mort au démarrage de la bande.",
    clip: "assets/chap_01.mp4",
    poster: "assets/chap_01_cine.jpg",
    nadirClip: "assets/chap_01_nadir.mp4",
    nadirPoster: "assets/chap_01_nadir.jpg",
    rearClip: "assets/chap_01_rear.mp4",
    rearPoster: "assets/chap_01_rear.jpg"
  },
  {
    code: "PATROL_PASS",
    title: "Patrouille & suivi visuel ArUco ID 1",
    metrics: "Altitude 6,5 m · Vitesse tracteur 2,2 m/s · Décalage +9,5 m",
    desc: "Le tracteur progresse à 2,2 m/s avec sa barre frontale de 8,0 m. Le drone maintient un décalage constant en verrouillant visuellement le marqueur ArUco ID 1 fixé à l'avant, sans nécessiter de GPS RTK.",
    clip: "assets/chap_02.mp4",
    poster: "assets/chap_02_cine.jpg",
    nadirClip: "assets/chap_02_nadir.mp4",
    nadirPoster: "assets/chap_02_nadir.jpg",
    rearClip: "assets/chap_02_rear.mp4",
    rearPoster: "assets/chap_02_rear.jpg"
  },
  {
    code: "LIDAR_AVOID",
    title: "Évitement d'obstacles LiDAR 360° PhysX",
    metrics: "RPLiDAR C1 · 3 nappes 3D · Demi-tour en bout de parcelle",
    desc: "À l'approche de la lisière boisée, le LiDAR 360° détecte les arbres environnants en temps réel et adapte la trajectoire du drone pendant les manœuvres de demi-tour.",
    clip: "assets/chap_03.mp4",
    poster: "assets/chap_03_cine.jpg",
    nadirClip: "assets/chap_03_nadir.mp4",
    nadirPoster: "assets/chap_03_nadir.jpg",
    rearClip: "assets/chap_03_rear.mp4",
    rearPoster: "assets/chap_03_rear.jpg"
  },
  {
    code: "FAWN_DETECT",
    title: "Détection YOLO26n & alerte cabine LoRa",
    metrics: "Inférence ~8 FPS (NCNN) · Alerte LoRa 868 MHz · Freinage immédiat",
    desc: "La caméra Nadir repère un faon tapi dans les herbes hautes. Après confirmation multi-trames anti-faux-positifs, une alerte LoRa déclenche l'arrêt automatique du tracteur avant la zone critique.",
    clip: "assets/chap_04.mp4",
    poster: "assets/chap_04_cine.jpg",
    nadirClip: "assets/chap_04_nadir.mp4",
    nadirPoster: "assets/chap_04_nadir.jpg",
    rearClip: "assets/chap_04_rear.mp4",
    rearPoster: "assets/chap_04_rear.jpg"
  },
  {
    code: "FAWN_RESCUE",
    title: "Sauvetage sans contact humain",
    metrics: "Stationnaire balise à 4,6 m · Mise à l'abri en caisse aérée",
    desc: "Le drone reste en vol stationnaire au-dessus du faon pour guider l'agriculteur. L'animal est transporté dans une caisse ventilée jusqu'à la lisière sécurisée, sans dépôt d'odeur humaine.",
    clip: "assets/chap_05.mp4",
    poster: "assets/chap_05_cine.jpg",
    nadirClip: "assets/chap_05_nadir.mp4",
    nadirPoster: "assets/chap_05_nadir.jpg",
    rearClip: "assets/chap_05_rear.mp4",
    rearPoster: "assets/chap_05_rear.jpg"
  },
  {
    code: "BATTERY_SWAP",
    title: "Relais batterie autonome sur marqueur ArUco ID 0",
    metrics: "Plateforme toit 72 cm · Pack Li-ion 6S · 100 % parcelle fauchée",
    desc: "Sous le seuil critique de batterie, le drone rejoint la plateforme du toit du tracteur via le marqueur ArUco ID 0, permet le remplacement rapide du pack batterie et achève la parcelle.",
    clip: "assets/chap_06.mp4",
    poster: "assets/chap_06_cine.jpg",
    nadirClip: "assets/chap_06_nadir.mp4",
    nadirPoster: "assets/chap_06_nadir.jpg",
    rearClip: "assets/chap_06_rear.mp4",
    rearPoster: "assets/chap_06_rear.jpg"
  }
];

const BOM_CONFIGS = {
  test7: {
    autonomy: "~18 à 22 min",
    price: "634,60 €",
    footnote:
      "Version d'essai 7 pouces (pack 6S1P 4 200 mAh, ~18 à 22 min d'autonomie par batterie avec relais sur le toit du tracteur) : plateforme agile et réutilisable par les étudiants de Polytech Grenoble pour valider les algorithmes de détection et d'évitement. Calculateur Raspberry Pi 5 (150 € en version 4 Go à 200 € en version 8 Go) mobilisé sur matériel existant ou à ajouter selon dotation (soit ~785 € à 835 € TTC au total).",
    rows: [
      ["Châssis", "Châssis carbone 7 pouces (type Mark4 7\")", "Plateforme d'essai réutilisable à Polytech", 1, "26,90 €"],
      ["Propulsion", "4× Moteurs brushless 2806.5 + hélices 7\"", "Poussée adaptée à la charge utile capteurs", 1, "79,80 €"],
      ["Contrôleur de vol", "Stack GEPRC Taker F405 BLS 60A V2 ICM42688-P", "Stabilisation de vol et régulation ESC 4-en-1", 1, "94,90 €"],
      ["Navigation GNSS", "GPS Team BlackSheep M10 GLONASS", "Positionnement satellite et sécurité RTH", 1, "16,90 €"],
      ["Batterie vol (6S1P)", "6× Cellules Li-ion 21700 Molicel P42A 4200 mAh", "Pack 6S1P (93 Wh) · Autonomie ~18 à 22 min", 6, "36,18 €"],
      ["Charge terrain", "Chargeur ToolkitRC M7 1-6S 15A 300W DC", "Charge équilibrée rapide sur site", 1, "45,90 €"],
      ["Radiocommande", "RadioMaster Pocket + Récepteur RP1 V2 ELRS 2.4 GHz", "Télécommande de sécurité longue portée", 1, "99,80 €"],
      ["LiDAR 360°", "LiDAR Slamtec RPLiDAR C1", "Détection d'obstacles et cartographie SLAM", 1, "81,12 €"],
      ["Vision embarquée", "Module Caméra v3 Raspberry Pi (Sony IMX708 12 MP)", "Caméras Nadir (YOLO26n) et Arrière (ArUco)", 2, "64,20 €"],
      ["Liaison LoRa", "2× Heltec WiFi LoRa 32 V3 (ESP32-S3 + SX1262)", "Communication drone ↔ cabine tracteur", 2, "49,90 €"],
      ["Alimentation & alerte", "BEC Matek 12S Pro 5/8/12V 5A + Buzzer 95 dB", "Régulation 5V Raspberry Pi et alarme cabine", 1, "39,00 €"],
      ["Calculateur IA", "Raspberry Pi 5 (4 Go ~150 € / 8 Go ~200 €)", "Exécution YOLO26n NCNN (matériel existant)", 1, "150–200 €*"]
    ]
  },
  long10: {
    autonomy: "~30 à 35 min",
    price: "804,68 €",
    footnote:
      "Version produit fini 10 pouces Mark4 (pack haute capacité 6S2P 8 400 mAh, ~30 à 35 min d'autonomie continue par vol) : réutilisable pour les projets de recherche et robotique à Polytech Grenoble et directement dimensionnée pour une exploitation agricole en produit fini. Avec un Raspberry Pi 5 (150 € en 4 Go à 200 € en 8 Go), l'ensemble s'établit entre ~955 € et ~1 005 € TTC.",
    rows: [
      ["Châssis", "Cadre Châssis Mark4 10 pouces (473 mm)", "Architecture produit fini & réutilisable Polytech", 1, "44,90 €"],
      ["Propulsion", "4× Moteurs RCinpower EX 3115 Plus 900Kv", "Motorisation haut rendement 10 pouces", 4, "119,60 €"],
      ["Hélices", "Hélices Gemfan tripales 1050 (10×5×3) shaft M5", "2 jeux complets d'hélices 10 pouces", 2, "14,40 €"],
      ["Contrôleur de vol", "Stack GEPRC Taker F405 BLS 60A V2 ICM42688-P", "Contrôleur de vol + ESC 60A", 1, "94,90 €"],
      ["Navigation GNSS", "Module GPS M10 avec magnétomètre QMC5883 - Axisflying", "Positionnement GNSS et compas externe", 1, "33,90 €"],
      ["Batterie vol (6S2P)", "12× Cellules Li-ion 21700 Molicel P42A 4200 mAh", "Pack 6S2P (8 400 mAh / 186 Wh) · ~30 à 35 min", 12, "72,36 €"],
      ["Charge terrain", "Chargeur ToolkitRC M7 1-6S 15A 300W DC", "Chargeur équilibré 300W", 1, "45,90 €"],
      ["Radiocommande", "RadioMaster Pocket + Récepteur RP1 V2 ELRS 2.4 GHz", "Liaison commande sécurité 2,4 GHz", 1, "99,80 €"],
      ["LiDAR 360°", "LiDAR Slamtec RPLiDAR C1", "Évitement d'obstacles 360°", 1, "81,12 €"],
      ["Vision embarquée", "Module Caméra v3 Raspberry Pi (Sony IMX708 12 MP)", "Caméras Nadir et Arrière", 2, "64,20 €"],
      ["Liaison LoRa", "2× Heltec WiFi LoRa 32 V3 (ESP32-S3 + SX1262)", "Télémétrie drone ↔ tracteur", 2, "49,90 €"],
      ["Alimentation & alerte", "BEC Matek 12S Pro 5/8/12V 5A + Buzzer SFM-27 95 dB", "Régulation 5V/5A et alarme sonore cabine", 1, "43,40 €"],
      ["Calculateur IA", "Raspberry Pi 5 (4 Go ~150 € / 8 Go ~200 €)", "Exécution YOLO26n NCNN (matériel existant)", 1, "150–200 €*"]
    ]
  }
};

const DRONE_PARTS = [
  {
    id: "frame",
    name: "Châssis carbone X-Frame",
    short: "Structure centrale & bras 3K",
    specs7: "Mark4 7\" · Bras carbone 5 mm · Entretoises M3",
    specs10: "Mark4 10\" (473 mm) · Bras carbone 6 mm · Portance élevée",
    desc: "Structure centrale composée d'une plaque inférieure, d'une plaque supérieure et de quatre bras en fibre de carbone 3K reliés par entretoises aluminium. Supporte l'empilement électronique au centre et les capteurs en extrémité.",
    explodeOffset: [0, 0, 0]
  },
  {
    id: "propulsion",
    name: "Propulsion (4× Moteurs & Hélices)",
    short: "Moteurs brushless + hélices 7\" / 10\"",
    specs7: "4× Brushless 2806.5 + Hélices 7 pouces",
    specs10: "4× Brushless 3115 + Hélices 10 pouces",
    desc: "Quatre moteurs brushless montés en bout de bras assurent la sustentation et la stabilité face au vent latéral au-dessus des prairies. Les hélices tournent en sens opposé deux à deux (CW / CCW).",
    explodeOffset: [0, 0.35, 0]
  },
  {
    id: "stack",
    name: "Stack Contrôleur de Vol F405",
    short: "Stack F405-MK2 / GEPRC + ESC 4-en-1",
    specs7: "Entraxe 30,5×30,5 mm · Gyro ICM42688-P · UART MAVLink",
    specs10: "Entraxe 30,5×30,5 mm · Gyro ICM42688-P · UART MAVLink",
    desc: "Double carte empilée sur amortisseurs silicone au cœur du châssis : l'ESC 4-en-1 pilote les moteurs tandis que le contrôleur de vol F405 exécute l'asservissement d'attitude et reçoit les consignes du Raspberry Pi 5.",
    explodeOffset: [0, 0.55, 0]
  },
  {
    id: "pi5",
    name: "Calculateur IA Raspberry Pi 5",
    short: "Raspberry Pi 5 + Active Cooler",
    specs7: "Cortex-A76 2,4 GHz · Dissipateur actif · YOLO26n NCNN",
    specs10: "Cortex-A76 2,4 GHz · Dissipateur actif · YOLO26n NCNN",
    desc: "Cerveau embarqué fixé au-dessus de la stack F405 avec son dissipateur actif ventilé. Exécute simultanément l'inférence YOLO26n (~8 à 15 FPS), le décodage ArUco et l'évitement d'obstacles LiDAR.",
    explodeOffset: [0, 1.15, 0]
  },
  {
    id: "lidar",
    name: "LiDAR 360° Slamtec RPLiDAR C1",
    short: "Dôme télémètre laser supérieur",
    specs7: "Portée 12 m · Balayage 360° · Liaison USB/UART",
    specs10: "Portée 12 m · Balayage 360° · Liaison USB/UART",
    desc: "Monté sur la platine supérieure dégagée pour offrir un champ de vision horizontal complet à 360°, il détecte les arbres et lisières boisées en bout de parcelle lors des demi-tours.",
    explodeOffset: [0, 1.85, 0]
  },
  {
    id: "cam_nadir",
    name: "Caméra Nadir (Sony IMX708)",
    short: "Visée verticale sol · YOLO26n",
    specs7: "Raspberry Pi Camera Module 3 · 12 MP · Détection faons",
    specs10: "Raspberry Pi Camera Module 3 · 12 MP · Détection faons",
    desc: "Installée sous le nez du châssis avec visée verticale vers le sol, elle inspecte en continu la bande de 8,0 m devant la faucheuse pour repérer le pelage tacheté des faons.",
    explodeOffset: [0, -0.85, 0.35]
  },
  {
    id: "cam_rear",
    name: "Caméra Arrière ArUco & GPS M10",
    short: "Suivi tracteur + module GNSS M10",
    specs7: "Caméra Module 3 + GPS M10 GLONASS",
    specs10: "Caméra Module 3 + GPS M10 magnétomètre",
    desc: "La caméra arrière verrouille visuellement les marqueurs ArUco du tracteur (ID 1 en patrouille, ID 0 pour l'atterrissage sur le toit), tandis que le module GPS M10 assure le positionnement global et le retour sécurité.",
    explodeOffset: [0, 0.7, -1.05]
  },
  {
    id: "battery_lora",
    name: "Pack Batterie 6S & Liaison LoRa",
    short: "Cellules 21700 + ESP32 Heltec LoRa",
    specs7: "Pack 6S1P (4 200 mAh / 93 Wh) + Heltec LoRa 868 MHz",
    specs10: "Pack 6S2P (8 400 mAh / 186 Wh) + Heltec LoRa 868 MHz",
    desc: "Le pack batterie Li-ion 21700 s'installe sur le berceau supérieur à changement rapide, accompagné du nœud radio Heltec WiFi LoRa 32 V3 qui transmet l'alerte de freinage à la cabine du tracteur.",
    explodeOffset: [0, 1.5, -0.45]
  }
];

let currentSeq = 0;
let currentSource = "clip";

document.addEventListener("DOMContentLoaded", () => {
  initHeroMediaFallback();
  initChapterVideoFallback();
  initSequenceControls();
  initViewTabs();
  initBomSwitcher();
  initJuryButton();
  initDrone3DViewer();
});

function initHeroMediaFallback() {
  const heroVideo = document.getElementById("hero-video");
  const heroSource = heroVideo ? heroVideo.querySelector("source") : null;
  const heroImg = document.getElementById("hero-fallback-img");
  const notice = document.getElementById("hero-setup-notice");

  if (!heroVideo) return;

  const showImg = () => {
    heroVideo.classList.add("hidden");
    heroImg.classList.remove("hidden");
  };

  heroVideo.addEventListener("error", showImg);
  if (heroSource) heroSource.addEventListener("error", showImg);

  heroImg.addEventListener("error", () => {
    heroImg.classList.add("hidden");
    notice.classList.remove("hidden");
  });
}

function initChapterVideoFallback() {
  const video = document.getElementById("chapter-video");
  const source = document.getElementById("chapter-video-src");
  const videoBox = document.getElementById("sim-video-box");
  const imageBox = document.getElementById("sim-image-box");

  if (!video || !source) return;

  const fallbackToPoster = () => {
    if (currentSource === "youtube") return;
    const seq = SEQUENCES[currentSeq];
    const img = document.getElementById("chapter-sensor-img");
    img.src =
      currentSource === "nadir"
        ? seq.nadirPoster
        : currentSource === "rear"
        ? seq.rearPoster
        : seq.poster;
    videoBox.classList.add("hidden");
    imageBox.classList.remove("hidden");
  };

  video.addEventListener("error", fallbackToPoster);
  source.addEventListener("error", fallbackToPoster);
}

function initSequenceControls() {
  const buttons = document.querySelectorAll("#chapter-nav .chapter-btn");
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      currentSeq = Number(btn.dataset.idx);
      buttons.forEach((b, i) => b.classList.toggle("active", i === currentSeq));
      updateShowcase();
    });
  });
  updateShowcase();
}

function initViewTabs() {
  const tabs = document.querySelectorAll("#simulation .view-tab");
  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      currentSource = tab.dataset.source;
      tabs.forEach((t) => t.classList.toggle("active", t === tab));
      updateShowcase();
    });
  });

  const btnYt = document.getElementById("btn-yt-load");
  if (btnYt) {
    btnYt.addEventListener("click", () => {
      const raw = document.getElementById("yt-input").value.trim();
      const id = parseYouTubeId(raw);
      if (id) mountYouTube(id);
    });
  }
}

function updateShowcase() {
  const seq = SEQUENCES[currentSeq];

  document.getElementById("phase-indicator").textContent = `Phase active · ${seq.code}`;
  document.getElementById("chap-title").textContent = seq.title;
  document.getElementById("chap-metrics").textContent = seq.metrics;
  document.getElementById("chap-desc").textContent = seq.desc;

  const videoBox = document.getElementById("sim-video-box");
  const imageBox = document.getElementById("sim-image-box");
  const ytBox = document.getElementById("sim-youtube-box");

  videoBox.classList.add("hidden");
  imageBox.classList.add("hidden");
  ytBox.classList.add("hidden");

  if (currentSource === "youtube") {
    ytBox.classList.remove("hidden");
    if (YOUTUBE_VIDEO_ID) mountYouTube(YOUTUBE_VIDEO_ID);
    return;
  }

  videoBox.classList.remove("hidden");
  const isSensor = currentSource === "nadir" || currentSource === "rear";
  videoBox.classList.toggle("sensor-fit", isSensor);

  const video = document.getElementById("chapter-video");
  const source = document.getElementById("chapter-video-src");

  const targetClip =
    currentSource === "nadir"
      ? seq.nadirClip
      : currentSource === "rear"
      ? seq.rearClip
      : seq.clip;

  const targetPoster =
    currentSource === "nadir"
      ? seq.nadirPoster
      : currentSource === "rear"
      ? seq.rearPoster
      : seq.poster;

  video.poster = targetPoster;
  if (source.getAttribute("src") !== targetClip) {
    source.setAttribute("src", targetClip);
    video.load();
    video.play().catch(() => {});
  }
}

function parseYouTubeId(str) {
  if (!str) return "";
  const m = str.match(/(?:v=|youtu\.be\/|embed\/)([A-Za-z0-9_-]{11})/);
  return m ? m[1] : str;
}

function mountYouTube(id) {
  const container = document.getElementById("yt-container");
  container.innerHTML = `<iframe src="https://www.youtube-nocookie.com/embed/${id}?rel=0" title="Vidéo Pitch Fauche et Faons" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>`;
}

function initBomSwitcher() {
  const tabs = document.querySelectorAll(".bom-tab");
  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      tabs.forEach((t) => t.classList.toggle("active", t === tab));
      renderBomConfig(tab.dataset.config);
    });
  });
  renderBomConfig("test7");
}

function renderBomConfig(key) {
  const cfg = BOM_CONFIGS[key];
  document.getElementById("bom-autonomy-display").textContent = cfg.autonomy;
  document.getElementById("bom-price-display").textContent = cfg.price;
  document.getElementById("bom-footnote").textContent = cfg.footnote;

  const tbody = document.getElementById("bom-body");
  tbody.innerHTML = cfg.rows
    .map(
      ([cat, ref, role, qty, price]) => `
      <tr>
        <td>${cat}</td>
        <td><strong>${ref}</strong></td>
        <td>${role}</td>
        <td class="right">${qty}</td>
        <td class="right"><strong>${price}</strong></td>
      </tr>`
    )
    .join("");
}

function initJuryButton() {
  const btn = document.getElementById("btn-jury");
  if (!btn) return;
  btn.addEventListener("click", () => {
    document.body.classList.toggle("jury-mode");
    btn.classList.toggle("active");
  });
}

/* ==========================================================================
   MOTEUR 3D INTERACTIF & SIMULATION DE MONTAGE (THREE.JS + GLTF)
   ========================================================================== */
function initDrone3DViewer() {
  const canvas = document.getElementById("drone-3d-canvas");
  const wrap = document.getElementById("cad-canvas-wrap");
  if (!canvas || !wrap) return;

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(wrap.clientWidth, wrap.clientHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();

  const camera = new THREE.PerspectiveCamera(38, wrap.clientWidth / wrap.clientHeight, 0.1, 50);
  const DEFAULT_CAM_POS = new THREE.Vector3(3.4, 2.35, 3.65);
  camera.position.copy(DEFAULT_CAM_POS);

  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.06;
  controls.minDistance = 1.8;
  controls.maxDistance = 9.5;
  controls.target.set(0, 0.2, 0);

  // Éclairage studio
  const hemiLight = new THREE.HemisphereLight(0xffffff, 0xe8e4dc, 1.35);
  scene.add(hemiLight);

  const dirLight = new THREE.DirectionalLight(0xffffff, 1.45);
  dirLight.position.set(4.5, 7, 4);
  dirLight.castShadow = true;
  dirLight.shadow.mapSize.set(1024, 1024);
  scene.add(dirLight);

  const rimLight = new THREE.DirectionalLight(0xdbe7f8, 0.65);
  rimLight.position.set(-4, 3, -4);
  scene.add(rimLight);

  const grid = new THREE.GridHelper(6, 24, 0xd8d3c8, 0xe8e4dc);
  grid.position.y = -0.85;
  scene.add(grid);

  const mats = {
    carbon: new THREE.MeshStandardMaterial({ color: 0x222326, roughness: 0.42, metalness: 0.25 }),
    alu: new THREE.MeshStandardMaterial({ color: 0x9aa2ae, roughness: 0.3, metalness: 0.8 }),
    pcbDark: new THREE.MeshStandardMaterial({ color: 0x1b2838, roughness: 0.45, metalness: 0.15 }),
    pcbGreen: new THREE.MeshStandardMaterial({ color: 0x1f5e3b, roughness: 0.48, metalness: 0.12 }),
    copper: new THREE.MeshStandardMaterial({ color: 0xb86b35, roughness: 0.35, metalness: 0.85 }),
    accentBlue: new THREE.MeshStandardMaterial({ color: 0x2b4c7e, roughness: 0.35, metalness: 0.3 }),
    batteryCell: new THREE.MeshStandardMaterial({ color: 0x3a5a78, roughness: 0.4, metalness: 0.2 }),
    lens: new THREE.MeshStandardMaterial({ color: 0x101318, roughness: 0.15, metalness: 0.9 }),
    prop: new THREE.MeshStandardMaterial({ color: 0x3b3d42, roughness: 0.4, metalness: 0.1, transparent: true, opacity: 0.86 }),
    fovCone: new THREE.MeshBasicMaterial({ color: 0x2b4c7e, transparent: true, opacity: 0.1, side: THREE.DoubleSide, depthWrite: false }),
    guideLine: new THREE.LineDashedMaterial({ color: 0x2b4c7e, dashSize: 0.06, gapSize: 0.04, transparent: true, opacity: 0.55 })
  };

  let cadSize = 7;
  let explodeFactor = 0;
  let targetExplode = 0;
  let selectedPartId = null;
  let assemblyAnimActive = false;
  let assemblyStepProgress = 8;

  const droneRoot = new THREE.Group();
  scene.add(droneRoot);

  const partGroups = {};
  const propellers = [];
  const guideLines = [];
  const selectableMeshes = [];
  const gltfLoader = new GLTFLoader();

  function attachInteractiveMeshes(rootObj, partId) {
    rootObj.traverse((obj) => {
      if (obj.isMesh) {
        obj.userData.partId = partId;
        obj.castShadow = true;
        obj.receiveShadow = true;
        if (!selectableMeshes.includes(obj)) {
          selectableMeshes.push(obj);
        }
      }
    });
  }

  // Tente de charger une liste ordonnée de .glb (ex: ["assets/models/motor_7.glb", "assets/models/motor.glb"])
  function tryLoadGlbCandidates(urls, onLoaded) {
    if (!urls || urls.length === 0) return;
    const [first, ...rest] = urls;
    gltfLoader.load(
      first,
      (gltf) => onLoaded(gltf.scene),
      undefined,
      () => tryLoadGlbCandidates(rest, onLoaded)
    );
  }

  function registerPart(partDef, group, glbCandidates = []) {
    group.userData.partId = partDef.id;
    group.userData.basePos = group.position.clone();
    group.userData.explodeOffset = new THREE.Vector3(...partDef.explodeOffset);
    attachInteractiveMeshes(group, partDef.id);

    partGroups[partDef.id] = group;
    droneRoot.add(group);

    const offset = group.userData.explodeOffset;
    if (offset.lengthSq() > 0.001) {
      const pts = [
        group.userData.basePos.clone(),
        group.userData.basePos.clone().add(offset)
      ];
      const geom = new THREE.BufferGeometry().setFromPoints(pts);
      const line = new THREE.Line(geom, mats.guideLine);
      line.computeLineDistances();
      line.visible = false;
      droneRoot.add(line);
      guideLines.push(line);
    }

    if (glbCandidates.length > 0) {
      tryLoadGlbCandidates(glbCandidates, (model) => {
        while (group.children.length) group.remove(group.children[0]);
        attachInteractiveMeshes(model, partDef.id);
        group.add(model);
      });
    }
  }

  function buildDroneAssembly() {
    while (droneRoot.children.length) droneRoot.remove(droneRoot.children[0]);
    propellers.length = 0;
    guideLines.length = 0;
    selectableMeshes.length = 0;

    const scaleArm = cadSize === 10 ? 1.32 : 1.0;
    const propRadius = cadSize === 10 ? 0.62 : 0.44;
    const armAngles = [Math.PI / 4, (3 * Math.PI) / 4, -Math.PI / 4, (-3 * Math.PI) / 4];

    // 1. Châssis carbone (GEPRC Mark4 7" ou 10")
    const frameGroup = new THREE.Group();
    const bottomPlate = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.03, 1.15), mats.carbon);
    const topPlate = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.025, 1.02), mats.carbon);
    topPlate.position.y = 0.24;
    frameGroup.add(bottomPlate, topPlate);

    armAngles.forEach((ang) => {
      const armLen = 1.15 * scaleArm;
      const arm = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.035, armLen), mats.carbon);
      arm.position.set(Math.sin(ang) * (armLen * 0.48), 0.02, Math.cos(ang) * (armLen * 0.48));
      arm.rotation.y = ang;
      frameGroup.add(arm);
    });
    [
      [-0.22, -0.4], [0.22, -0.4], [-0.22, 0.4], [0.22, 0.4],
      [-0.22, 0], [0.22, 0]
    ].forEach(([sx, sz]) => {
      const standoff = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.22, 12), mats.alu);
      standoff.position.set(sx, 0.12, sz);
      frameGroup.add(standoff);
    });

    const frameGlbs =
      cadSize === 10
        ? ["assets/models/frame_10.glb", "assets/models/frame_7.glb", "assets/models/frame.glb"]
        : ["assets/models/frame_7.glb", "assets/models/frame.glb"];
    registerPart(DRONE_PARTS[0], frameGroup, frameGlbs);

    // 2. Propulsion : 4 moteurs individuels + 4 hélices tournantes
    const propGroup = new THREE.Group();
    const motorGlbs =
      cadSize === 10
        ? ["assets/models/motor_10.glb", "assets/models/motor_7.glb", "assets/models/motor.glb"]
        : ["assets/models/motor_7.glb", "assets/models/motor.glb"];
    const propGlbs =
      cadSize === 10
        ? ["assets/models/propeller_10.glb", "assets/models/propeller_7.glb", "assets/models/propeller.glb"]
        : ["assets/models/propeller_7.glb", "assets/models/propeller.glb"];

    const motorHolders = [];
    const rotorHolders = [];

    armAngles.forEach((ang, idx) => {
      const dist = 0.98 * scaleArm;
      const mx = Math.sin(ang) * dist;
      const mz = Math.cos(ang) * dist;

      const motorUnit = new THREE.Group();
      motorUnit.position.set(mx, 0.04, mz);

      const motorBodyHolder = new THREE.Group();
      const stator = new THREE.Mesh(new THREE.CylinderGeometry(0.095, 0.095, 0.06, 20), mats.copper);
      stator.position.y = 0.03;
      const bell = new THREE.Mesh(new THREE.CylinderGeometry(0.105, 0.105, 0.075, 20), mats.alu);
      bell.position.y = 0.085;
      const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.07, 12), mats.alu);
      shaft.position.y = 0.14;
      motorBodyHolder.add(stator, bell, shaft);
      motorUnit.add(motorBodyHolder);
      motorHolders.push(motorBodyHolder);

      const rotor = new THREE.Group();
      rotor.position.y = 0.145;
      for (let b = 0; b < 3; b++) {
        const blade = new THREE.Mesh(new THREE.BoxGeometry(0.055, 0.008, propRadius), mats.prop);
        const bAng = (b * 2 * Math.PI) / 3;
        blade.position.set(Math.sin(bAng) * (propRadius * 0.48), 0, Math.cos(bAng) * (propRadius * 0.48));
        blade.rotation.y = bAng;
        blade.rotation.z = idx % 2 === 0 ? 0.14 : -0.14;
        rotor.add(blade);
      }
      motorUnit.add(rotor);
      rotorHolders.push(rotor);
      propellers.push({ mesh: rotor, dir: idx % 2 === 0 ? 1 : -1 });
      propGroup.add(motorUnit);
    });

    registerPart(DRONE_PARTS[1], propGroup, []);

    tryLoadGlbCandidates(motorGlbs, (motorTemplate) => {
      motorHolders.forEach((holder) => {
        while (holder.children.length) holder.remove(holder.children[0]);
        const clone = motorTemplate.clone(true);
        clone.position.y = 0.07;
        attachInteractiveMeshes(clone, "propulsion");
        holder.add(clone);
      });
    });

    tryLoadGlbCandidates(propGlbs, (propTemplate) => {
      rotorHolders.forEach((rotor, idx) => {
        while (rotor.children.length) rotor.remove(rotor.children[0]);
        const clone = propTemplate.clone(true);
        if (idx % 2 === 1) clone.scale.x *= -1; // Sens de pas inversé CW / CCW
        attachInteractiveMeshes(clone, "propulsion");
        rotor.add(clone);
      });
    });

    // 3. Stack Contrôleur de vol Mamba / GEPRC F405 + ESC 4-en-1
    const stackGroup = new THREE.Group();
    stackGroup.position.set(0, 0.07, 0.05);
    const escBoard = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.02, 0.28), mats.pcbDark);
    const fcBoard = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.02, 0.26), mats.accentBlue);
    fcBoard.position.y = 0.055;
    const mcu = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.015, 0.07), mats.carbon);
    mcu.position.y = 0.07;
    stackGroup.add(escBoard, fcBoard, mcu);
    registerPart(DRONE_PARTS[2], stackGroup, ["assets/models/stack_f405.glb"]);

    // 4. Raspberry Pi 5 + Active Cooler
    const piGroup = new THREE.Group();
    piGroup.position.set(0, 0.27, 0.12);
    const piBoard = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.018, 0.54), mats.pcbGreen);
    const cooler = new THREE.Mesh(new THREE.BoxGeometry(0.30, 0.055, 0.36), mats.alu);
    cooler.position.set(0, 0.036, -0.02);
    const fanHub = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.06, 20), mats.carbon);
    fanHub.position.set(0, 0.038, 0.02);
    const usbPort = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.07, 0.09), mats.alu);
    usbPort.position.set(0, 0.04, 0.23);
    piGroup.add(piBoard, cooler, fanHub, usbPort);
    registerPart(DRONE_PARTS[3], piGroup, ["assets/models/raspberry_pi_5.glb"]);

    // 5. LiDAR 360° Slamtec RPLiDAR C1
    const lidarGroup = new THREE.Group();
    lidarGroup.position.set(0, 0.36, 0.28);
    const lidarBase = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.05, 0.24), mats.carbon);
    const lidarTurret = new THREE.Mesh(new THREE.CylinderGeometry(0.105, 0.105, 0.085, 24), mats.accentBlue);
    lidarTurret.position.y = 0.065;
    const lidarCap = new THREE.Mesh(new THREE.CylinderGeometry(0.108, 0.108, 0.015, 24), mats.alu);
    lidarCap.position.y = 0.11;
    lidarGroup.add(lidarBase, lidarTurret, lidarCap);
    registerPart(DRONE_PARTS[4], lidarGroup, ["assets/models/rplidar_c1.glb"]);

    // 6. Caméra Nadir (Sony IMX708) + cône de détection
    const nadirGroup = new THREE.Group();
    nadirGroup.position.set(0, -0.05, 0.42);
    const nadirCamHolder = new THREE.Group();
    const camBoard = new THREE.Mesh(new THREE.BoxGeometry(0.15, 0.018, 0.15), mats.pcbDark);
    const lensBarrel = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.048, 0.055, 18), mats.lens);
    lensBarrel.position.y = -0.032;
    nadirCamHolder.add(camBoard, lensBarrel);

    const cone = new THREE.Mesh(new THREE.ConeGeometry(0.42, 0.72, 24, 1, true), mats.fovCone);
    cone.position.y = -0.40;
    nadirGroup.add(nadirCamHolder, cone);
    registerPart(DRONE_PARTS[5], nadirGroup, []);

    tryLoadGlbCandidates(["assets/models/camera_nadir.glb"], (camModel) => {
      while (nadirCamHolder.children.length) nadirCamHolder.remove(nadirCamHolder.children[0]);
      attachInteractiveMeshes(camModel, "cam_nadir");
      nadirCamHolder.add(camModel);
    });

    // 7. Caméra Arrière ArUco + Module GPS M10
    const rearGroup = new THREE.Group();
    rearGroup.position.set(0, 0.24, -0.52);

    const rearCamHolder = new THREE.Group();
    const rearMount = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.12, 0.06), mats.carbon);
    rearMount.rotation.x = 0.42;
    const rearLens = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.042, 0.05, 16), mats.lens);
    rearLens.rotation.x = Math.PI / 2 + 0.42;
    rearLens.position.set(0, -0.01, -0.035);
    rearCamHolder.add(rearMount, rearLens);

    const gpsHolder = new THREE.Group();
    gpsHolder.position.set(0.16, 0.14, 0.04);
    const gpsMast = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.14, 10), mats.alu);
    gpsMast.position.set(0.16, 0.07, 0.04);
    const gpsPuck = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.03, 0.12), mats.carbon);
    gpsHolder.add(gpsPuck);

    rearGroup.add(rearCamHolder, gpsMast, gpsHolder);
    registerPart(DRONE_PARTS[6], rearGroup, []);

    tryLoadGlbCandidates(["assets/models/camera_rear.glb", "assets/models/camera_nadir.glb"], (camModel) => {
      while (rearCamHolder.children.length) rearCamHolder.remove(rearCamHolder.children[0]);
      const clone = camModel.clone(true);
      clone.rotation.x = 0.42;
      attachInteractiveMeshes(clone, "cam_rear");
      rearCamHolder.add(clone);
    });

    tryLoadGlbCandidates(["assets/models/gps_m10.glb"], (gpsModel) => {
      while (gpsHolder.children.length) gpsHolder.remove(gpsHolder.children[0]);
      attachInteractiveMeshes(gpsModel, "cam_rear");
      gpsHolder.add(gpsModel);
    });

    // 8. Pack Batterie Li-ion (6S1P / 6S2P) + Module Heltec LoRa 868 MHz
    const batGroup = new THREE.Group();
    batGroup.position.set(0, 0.34, -0.26);

    const packHolder = new THREE.Group();
    const cols = cadSize === 10 ? 6 : 3;
    const rows = 2;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const cell = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.038, 0.26, 14), mats.batteryCell);
        cell.rotation.z = Math.PI / 2;
        cell.position.set(0, r * 0.078, (c - (cols - 1) / 2) * 0.078);
        packHolder.add(cell);
      }
    }

    const loraHolder = new THREE.Group();
    loraHolder.position.set(-0.24, 0.04, 0);
    const loraBoard = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.025, 0.26), mats.pcbDark);
    const loraAntenna = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.014, 0.28, 10), mats.carbon);
    loraAntenna.position.set(0, 0.14, -0.1);
    loraHolder.add(loraBoard, loraAntenna);

    batGroup.add(packHolder, loraHolder);
    registerPart(DRONE_PARTS[7], batGroup, []);

    const batGlbs =
      cadSize === 10
        ? ["assets/models/battery_6s2p.glb", "assets/models/battery_6s1p.glb", "assets/models/battery_lora.glb"]
        : ["assets/models/battery_6s1p.glb", "assets/models/battery_6s2p.glb", "assets/models/battery_lora.glb"];

    tryLoadGlbCandidates(batGlbs, (batModel) => {
      while (packHolder.children.length) packHolder.remove(packHolder.children[0]);
      const clone = batModel.clone(true);
      clone.position.y = 0.06;
      attachInteractiveMeshes(clone, "battery_lora");
      packHolder.add(clone);
    });

    tryLoadGlbCandidates(["assets/models/lora_heltec.glb"], (loraModel) => {
      while (loraHolder.children.length) loraHolder.remove(loraHolder.children[0]);
      attachInteractiveMeshes(loraModel, "battery_lora");
      loraHolder.add(loraModel);
    });

    applyExplodeState(explodeFactor);
    renderPartsSidebar();
  }

  function applyExplodeState(factor) {
    DRONE_PARTS.forEach((p, idx) => {
      const grp = partGroups[p.id];
      if (!grp) return;

      let localFactor = factor;
      if (assemblyAnimActive) {
        const mountedRatio = Math.max(0, Math.min(1, assemblyStepProgress - idx));
        localFactor = 1 - mountedRatio;
      }

      grp.position.copy(grp.userData.basePos).addScaledVector(grp.userData.explodeOffset, localFactor);
    });

    guideLines.forEach((line) => {
      line.visible = factor > 0.04 || assemblyAnimActive;
    });

    const pct = Math.round(factor * 100);
    const slider = document.getElementById("explode-slider");
    const valEl = document.getElementById("explode-value");
    if (slider) slider.value = String(pct);
    if (valEl) valEl.textContent = `${pct} %`;
  }

  function selectPart(partId) {
    selectedPartId = partId;
    const part = DRONE_PARTS.find((p) => p.id === partId);

    document.querySelectorAll("#cad-parts-list .chapter-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.partId === partId);
    });

    Object.entries(partGroups).forEach(([id, grp]) => {
      grp.traverse((obj) => {
        if (obj.isMesh && obj.material && obj.material.emissive) {
          obj.material.emissive.setHex(id === partId ? 0x1b3358 : 0x000000);
        }
      });
    });

    const titleEl = document.getElementById("cad-part-title");
    const specsEl = document.getElementById("cad-part-specs");
    const descEl = document.getElementById("cad-part-desc");

    if (!part) {
      titleEl.textContent =
        cadSize === 10
          ? "Drone 10\" Mark4 — Configuration produit fini (6S2P)"
          : "Drone 7\" — Configuration d'essai (6S1P)";
      specsEl.textContent =
        cadSize === 10
          ? "Empattement 473 mm · Pack 6S2P · Autonomie ~32 min"
          : "Empattement 315 mm · Pack 6S1P · Autonomie ~20 min";
      descEl.textContent =
        "Cliquez sur un composant directement dans la vue 3D ou dans la liste ci-contre pour isoler son emplacement, son interface de communication et son rôle dans la boucle autonome.";
      return;
    }

    titleEl.textContent = part.name;
    specsEl.textContent = cadSize === 10 ? part.specs10 : part.specs7;
    descEl.textContent = part.desc;
  }

  function renderPartsSidebar() {
    const listEl = document.getElementById("cad-parts-list");
    if (!listEl) return;
    listEl.innerHTML = DRONE_PARTS.map(
      (p) => `
      <button type="button" class="chapter-btn ${selectedPartId === p.id ? "active" : ""}" data-part-id="${p.id}">
        <span class="chapter-dot" aria-hidden="true"></span>
        <div class="chapter-meta">
          <strong>${p.name}</strong>
          <span>${p.short}</span>
        </div>
      </button>`
    ).join("");

    listEl.querySelectorAll(".chapter-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.partId;
        selectPart(selectedPartId === id ? null : id);
      });
    });
  }

  const slider = document.getElementById("explode-slider");
  slider?.addEventListener("input", () => {
    assemblyAnimActive = false;
    targetExplode = Number(slider.value) / 100;
    explodeFactor = targetExplode;
    applyExplodeState(explodeFactor);
    document.getElementById("cad-step-badge").textContent =
      explodeFactor > 0.05 ? `Vue éclatée · ${Math.round(explodeFactor * 100)} %` : "Assemblage complet · 8 / 8 sous-ensembles";
  });

  document.getElementById("btn-3d-explode")?.addEventListener("click", () => {
    assemblyAnimActive = false;
    targetExplode = targetExplode > 0.5 ? 0 : 1;
    document.getElementById("cad-step-badge").textContent =
      targetExplode > 0.5 ? "Vue éclatée · 100 %" : "Assemblage complet · 8 / 8 sous-ensembles";
  });

  document.getElementById("btn-3d-assemble")?.addEventListener("click", () => {
    assemblyAnimActive = true;
    assemblyStepProgress = 0;
    explodeFactor = 1;
    targetExplode = 0;
    selectPart(null);
  });

  document.getElementById("btn-3d-reset")?.addEventListener("click", () => {
    camera.position.copy(DEFAULT_CAM_POS);
    controls.target.set(0, 0.2, 0);
    selectPart(null);
  });

  document.querySelectorAll(".cad-size-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      cadSize = Number(btn.dataset.cadSize);
      document.querySelectorAll(".cad-size-btn").forEach((b) => b.classList.toggle("active", b === btn));
      buildDroneAssembly();
      selectPart(selectedPartId);
    });
  });

  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  let downPos = { x: 0, y: 0 };

  canvas.addEventListener("pointerdown", (e) => {
    downPos = { x: e.clientX, y: e.clientY };
  });

  canvas.addEventListener("pointerup", (e) => {
    if (Math.hypot(e.clientX - downPos.x, e.clientY - downPos.y) > 5) return;
    const rect = canvas.getBoundingClientRect();
    pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects(selectableMeshes, false);
    if (hits.length > 0 && hits[0].object.userData.partId) {
      selectPart(hits[0].object.userData.partId);
    } else {
      selectPart(null);
    }
  });

  window.addEventListener("resize", () => {
    if (!wrap.clientWidth || !wrap.clientHeight) return;
    camera.aspect = wrap.clientWidth / wrap.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(wrap.clientWidth, wrap.clientHeight);
  });

  buildDroneAssembly();
  selectPart(null);

  let lastTime = performance.now();
  function animate(now) {
    requestAnimationFrame(animate);
    const dt = Math.min(0.05, (now - lastTime) / 1000);
    lastTime = now;

    if (assemblyAnimActive) {
      assemblyStepProgress += dt * 1.45;
      const stepIdx = Math.min(DRONE_PARTS.length - 1, Math.floor(assemblyStepProgress));
      const mountedCount = Math.min(DRONE_PARTS.length, Math.floor(assemblyStepProgress) + 1);
      document.getElementById("cad-step-badge").textContent =
        `Montage étape ${mountedCount}/${DRONE_PARTS.length} · ${DRONE_PARTS[stepIdx].name}`;
      applyExplodeState(1);

      if (assemblyStepProgress >= DRONE_PARTS.length) {
        assemblyAnimActive = false;
        explodeFactor = 0;
        targetExplode = 0;
        applyExplodeState(0);
        document.getElementById("cad-step-badge").textContent = "Assemblage terminé · Prêt au vol";
      }
    } else if (Math.abs(explodeFactor - targetExplode) > 0.002) {
      explodeFactor += (targetExplode - explodeFactor) * Math.min(1, dt * 8);
      applyExplodeState(explodeFactor);
    }

    const spinSpeed = explodeFactor < 0.08 && !assemblyAnimActive ? 6.5 : 0.4;
    propellers.forEach((p) => {
      p.mesh.rotation.y += p.dir * spinSpeed * dt;
    });

    controls.update();
    renderer.render(scene, camera);
  }

  requestAnimationFrame(animate);
}
