/* ==========================================================================
   FAUCHE & FAONS — Interactive Simulation Canvas, Telemetry & BOM Explorer
   ========================================================================== */

// Remplacez cette chaîne par l'ID de votre vidéo YouTube une fois publiée (ex: "dQw4w9WgXcQ")
const YOUTUBE_VIDEO_ID = "";

// --------------------------------------------------------------------------
// 1. DONNÉES DES CHAPITRES DE MISSION
// --------------------------------------------------------------------------
const CHAPTERS = [
  {
    id: 0,
    phase: "PRE_SCAN",
    title: "01 · Décollage & Balayage PRE_SCAN",
    tech: "Pegasus Flight Controller · MAVLink",
    desc: "Avant que le tracteur n'avance, le drone décolle de sa plateforme de toit et balaye la zone entre 2,2 m et 9,5 m devant la barre de fauche pour éliminer tout angle mort initial.",
    alt: "6,50 m",
    speed: "0,00 m/s",
    yolo: "Scan initial",
    bat: "100 %",
    mowed: "0 %",
    saved: "0 / 4",
    alert: false,
    ytSeconds: 15
  },
  {
    id: 1,
    phase: "PATROL_PASS",
    title: "02 · Patrouille & Suivi Visuel ArUco ID 1",
    tech: "OpenCV ArUco DICT_4X4_50 · Caméra Arrière",
    desc: "Le tracteur progresse à 2,2 m/s avec sa barre frontale de 8,0 m. Le drone maintient un décalage constant de +9,5 m en verrouillant le marqueur ArUco ID 1 sans nécessiter de GPS RTK coûteux.",
    alt: "6,50 m",
    speed: "2,20 m/s",
    yolo: "Actif (~8 FPS)",
    bat: "88 %",
    mowed: "24 %",
    saved: "0 / 4",
    alert: false,
    ytSeconds: 48
  },
  {
    id: 2,
    phase: "LIDAR_AVOID",
    title: "03 · Évitement d'Obstacles LiDAR 360° PhysX",
    tech: "RPLiDAR C1 · 3 nappes raycast 3D",
    desc: "En approchant la lisière boisée en bout de parcelle, le LiDAR 360° détecte les troncs et branches en temps réel et génère une trajectoire d'évitement fluide pendant le demi-tour.",
    alt: "6,50 m",
    speed: "1,40 m/s",
    yolo: "Actif (~8 FPS)",
    bat: "74 %",
    mowed: "48 %",
    saved: "1 / 4",
    alert: false,
    ytSeconds: 85
  },
  {
    id: 3,
    phase: "FAWN_DETECT",
    title: "04 · Détection YOLO26n & Alerte Cabine LoRa",
    tech: "YOLO26n NCNN (Pi 5) · Heltec LoRa 868 MHz",
    desc: "La caméra Nadir repère un faon tapi dans les herbes hautes. Après confirmation multi-trames anti-faux-positifs, une alerte LoRa déclenche le freinage automatique du tracteur et le buzzer cabine.",
    alt: "4,60 m",
    speed: "0,00 m/s",
    yolo: "FAON 94,2 %",
    bat: "61 %",
    mowed: "62 %",
    saved: "2 / 4",
    alert: true,
    ytSeconds: 125
  },
  {
    id: 4,
    phase: "FAWN_RESCUE",
    title: "05 · Sauvetage Sans Contact Humain",
    tech: "Stationnaire balise · Caisse aérée lisière",
    desc: "Le drone reste en vol stationnaire à 4,6 m au-dessus du faon pour guider l'agriculteur. Le faon est déplacé dans une caisse ventilée (zéro odeur humaine) jusqu'à la zone refuge.",
    alt: "4,60 m",
    speed: "0,00 m/s",
    yolo: "Verrouillé",
    bat: "53 %",
    mowed: "64 %",
    saved: "3 / 4",
    alert: true,
    ytSeconds: 165
  },
  {
    id: 5,
    phase: "BATTERY_SWAP",
    title: "06 · Relais Batterie Autonome (ArUco ID 0)",
    tech: "Posé de précision · Pack Li-ion 6S Molicel",
    desc: "Sous 25 % de batterie, le drone rejoint automatiquement la plateforme de toit du tracteur via le marqueur ArUco ID 0 (72 cm), permet l'échange rapide du pack batterie et termine les 100 % de la parcelle.",
    alt: "0,00 m (Posé)",
    speed: "0,00 m/s",
    yolo: "En pause",
    bat: "22 % → 100 %",
    mowed: "100 %",
    saved: "4 / 4",
    alert: false,
    ytSeconds: 210
  }
];

// --------------------------------------------------------------------------
// 2. ARCHITECTURE PIPELINE INSPECTOR
// --------------------------------------------------------------------------
const ARCH_NODES = [
  {
    tag: "OPENUSD · PHYSX · RAYTRACING",
    title: "Simulation physique haute fidélité & génération de dataset",
    desc: "Modélisation complète d'une prairie vallonnée (~71 000 touffes d'herbe instanciées), d'un tracteur avec barre de fauche 8 m, d'une lisière de 550 arbres avec colliders PhysX et d'un drone quadricoptère sous Pegasus. Génération de 3 500+ images synthétiques annotées pour entraîner YOLO26n.",
    specs: [
      "<strong>Moteur physique :</strong> Isaac Sim + Pegasus Multirotor",
      "<strong>Capteurs simulés :</strong> Caméras Nadir/Arrière + LiDAR 360°",
      "<strong>Code modulaire :</strong> <code>fauche_mission_isaac.py</code>, <code>scene_ferme.py</code>, <code>vol_drone.py</code>"
    ]
  },
  {
    tag: "RASPBERRY PI 5 · YOLO26n · NCNN",
    title: "Vision embarquée basse consommation sur Raspberry Pi 5",
    desc: "Le modèle YOLO26n entraîné sur nos données est exporté au format NCNN pour tourner directement sur le CPU ARM du Raspberry Pi 5 à ~8 FPS sans GPU externe, couplé à un suivi spatio-temporel qui filtre les faux positifs dus au vent.",
    specs: [
      "<strong>Capteur optique :</strong> Module Caméra v3 Raspberry Pi (Sony IMX708 12 MP)",
      "<strong>Inférence :</strong> YOLO26n quantifié NCNN (~125 ms / trame)",
      "<strong>Filtrage :</strong> Suivi multi-trames + projection géométrique sol"
    ]
  },
  {
    tag: "FLIGHT STACK F405 · LIDAR · ELRS",
    title: "Contrôle de vol stabilisé, LiDAR 360° & radiocommande longue portée",
    desc: "La stack GEPRC Taker F405 60A gère la stabilisation du châssis et la navigation GPS M10, tandis que le RPLiDAR C1 sécurise les évolutions proches des arbres et la liaison RadioMaster ELRS 2.4 GHz assure la reprise manuelle instantanée.",
    specs: [
      "<strong>Contrôleur :</strong> Stack GEPRC Taker F405 BLS 60A V2 + GPS M10",
      "<strong>Évitement :</strong> LiDAR Slamtec RPLiDAR C1 (360° temps réel)",
      "<strong>Lien sécurité :</strong> RadioMaster Pocket + Récepteur RP1 V2 ELRS"
    ]
  },
  {
    tag: "ESP32-S3 · SX1262 LORA 868 MHZ",
    title: "Liaison télémétrique LoRa & alerte immédiate en cabine tracteur",
    desc: "Deux nœuds Heltec WiFi LoRa 32 (V3) assurent une communication robuste sur plusieurs centaines de mètres sans réseau mobile : dès qu'un faon est confirmé, l'écran OLED et un buzzer 95 dB alertent immédiatement le conducteur.",
    specs: [
      "<strong>Émetteur / Récepteur :</strong> 2× Heltec WiFi LoRa 32 V3 (ESP32-S3 + SX1262)",
      "<strong>Alerte sonore :</strong> Buzzer piézo actif 95 dB en cabine",
      "<strong>Réutilisabilité :</strong> Architecture ouverte réexploitable sur d'autres projets Polytech"
    ]
  }
];

// --------------------------------------------------------------------------
// 3. DONNÉES BUDGET / BOM (DOWNGRADE 7" OPTIMISÉ VS 10" MARK4)
// --------------------------------------------------------------------------
const BOM_DATA = {
  downgrade: {
    total: "634,60 €",
    note: "* Configuration d'essai 7 pouces optimisée : conserve 100 % des capteurs IA/LiDAR/LoRa tout en réduisant le coût châssis/propulsion, et constitue une plateforme réutilisable pour les futurs projets étudiants de Polytech Grenoble. (Raspberry Pi 5 mobilisé sur matériel étudiant, ou +85 € TTC si inclus).",
    items: [
      ["Châssis", "Châssis carbone 7 pouces (type Mark4 7\" / Apex 7\")", "Plateforme d'essai agile et réutilisable Polytech", 1, "26,90 €"],
      ["Propulsion", "4× Moteurs brushless 2806.5 1300KV + Hélices 7\"", "Poussée adaptée charge utile Pi + LiDAR", 1, "79,80 €"],
      ["Contrôleur", "Stack GEPRC Taker F405 BLS 60A V2 ICM42688-P", "Contrôleur de vol + ESC 4-en-1 haute fiabilité", 1, "94,90 €"],
      ["Navigation", "GPS Team BlackSheep M10 GLONASS", "Positionnement GNSS & RTH sécurité", 1, "16,90 €"],
      ["Alimentation", "6× Cellules Li-ion 21700 Molicel P42A 4200mAh (pack 6S)", "Endurance de vol élevée pour patrouille", 6, "36,18 €"],
      ["Charge", "Chargeur ToolkitRC M7 1-6S 15A 300W DC", "Charge équilibrée rapide sur le terrain", 1, "45,90 €"],
      ["Radio RC", "Radiocommande RadioMaster Pocket + Récepteur RP1 V2 ELRS", "Télécommande sécurité 2,4 GHz longue portée", 1, "99,80 €"],
      ["LiDAR 360°", "LiDAR Slamtec RPLiDAR C1", "Cartographie SLAM & évitement d'obstacles", 1, "81,12 €"],
      ["Vision IA", "Module Caméra v3 Raspberry Pi (Sony IMX708 12 MP)", "Détection faons YOLO26n & suivi ArUco", 2, "64,20 €"],
      ["Liaison LoRa", "2× Heltec WiFi LoRa 32 (V3) ESP32-S3 + SX1262", "Télémétrie drone ↔ cabine tracteur", 2, "49,90 €"],
      ["Sécurité", "BEC Matek 12S Pro 5/8/12V 5A + Buzzer alarme", "Alimentation régulée Pi 5 & alerte sonore", 1, "39,00 €"]
    ]
  },
  full10: {
    total: "768,50 €",
    note: "* Configuration 10 pouces longue endurance avec moteurs RCinpower EX 3115 900Kv et GPS avec magnétomètre intégré, également incluse dans l'enveloppe BeSponsored by JPP (500 € – 1 100 €).",
    items: [
      ["Châssis", "Cadre Châssis Mark4 10 pouces (473 mm)", "Portance élevée pour autonomie étendue", 1, "44,90 €"],
      ["Propulsion", "4× Moteurs RCinpower EX 3115 Plus 900Kv", "Motorisation haut rendement 10 pouces", 4, "119,60 €"],
      ["Hélices", "Hélices Gemfan tripales 1050 (10×5×3) shaft M5", "2 jeux complets d'hélices 10 pouces", 2, "14,40 €"],
      ["Contrôleur", "Stack GEPRC Taker F405 BLS 60A V2 ICM42688-P", "Contrôleur de vol + ESC 60A", 1, "94,90 €"],
      ["Navigation", "Module GPS M10 avec magnétomètre QMC5883 - Axisflying", "GNSS + compas magnétique externe", 1, "33,90 €"],
      ["Alimentation", "6× Cellules Li-ion 21700 Molicel P42A 4200mAh (pack 6S)", "Pack haute capacité 45A", 6, "36,18 €"],
      ["Charge", "Chargeur ToolkitRC M7 1-6S 15A 300W DC", "Chargeur terrain 300W", 1, "45,90 €"],
      ["Radio RC", "Radiocommande RadioMaster Pocket + Récepteur RP1 V2 ELRS", "Liaison commande ELRS 2,4 GHz", 1, "99,80 €"],
      ["LiDAR 360°", "LiDAR Slamtec RPLiDAR C1", "Détection d'obstacles 360°", 1, "81,12 €"],
      ["Vision IA", "Module Caméra v3 Raspberry Pi (Sony IMX708 12 MP)", "Caméras Nadir & Arrière", 2, "64,20 €"],
      ["Liaison LoRa", "2× Heltec WiFi LoRa 32 (V3) ESP32-S3 + SX1262", "Liaison radio drone ↔ tracteur", 2, "49,90 €"],
      ["Sécurité", "BEC Matek 12S Pro 5/8/12V 5A + Buzzer 95 dB", "Régulation 5V/5A & alarme cabine", 1, "43,40 €"]
    ]
  }
};

// --------------------------------------------------------------------------
// 4. ÉTAT GLOBAL & INITIALISATION UI
// --------------------------------------------------------------------------
let activeChapter = 0;
let activeView = "tactical";
let isPlaying = true;
let simTick = 0;

document.addEventListener("DOMContentLoaded", () => {
  initScrollReveal();
  initNavbarActions();
  initChapters();
  initViewSwitcher();
  initArchitecture();
  initBomTable();
  startHeroRadar();
  startMissionCanvas();
});

function initScrollReveal() {
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("visible");
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.12 }
  );
  document.querySelectorAll(".reveal").forEach((el) => observer.observe(el));
}

function initNavbarActions() {
  const btnJury = document.getElementById("btn-jury-mode");
  btnJury.addEventListener("click", () => {
    document.body.classList.toggle("jury-mode");
    btnJury.classList.toggle("active");
  });
}

function initChapters() {
  const buttons = document.querySelectorAll(".chapter-item");
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = Number(btn.dataset.chapter);
      selectChapter(idx);
    });
  });
  selectChapter(0);
}

function selectChapter(idx) {
  activeChapter = idx;
  const ch = CHAPTERS[idx];

  document.querySelectorAll(".chapter-item").forEach((b, i) => {
    b.classList.toggle("active", i === idx);
  });

  document.getElementById("sim-phase-badge").textContent = `PHASE : ${ch.phase}`;
  document.getElementById("detail-title").textContent = ch.title;
  document.getElementById("detail-tech").textContent = ch.tech;
  document.getElementById("detail-desc").textContent = ch.desc;

  document.getElementById("tel-alt").textContent = ch.alt;
  document.getElementById("tel-speed").textContent = ch.speed;
  document.getElementById("tel-yolo").textContent = ch.yolo;
  document.getElementById("tel-bat").textContent = ch.bat;
  document.getElementById("tel-mowed").textContent = ch.mowed;
  document.getElementById("tel-saved").textContent = ch.saved;

  const alertChip = document.getElementById("hud-alert-label");
  if (ch.alert) {
    alertChip.textContent = "▲ ALERTE FAON DÉTECTÉ — FREINAGE TRACTEUR";
    alertChip.className = "hud-chip hud-chip-alert";
  } else {
    alertChip.textContent = "● NOMINAL — LIAISON LORA OK";
    alertChip.className = "hud-chip hud-chip-green";
  }
}

function initViewSwitcher() {
  const switchBtns = document.querySelectorAll(".switch-btn");
  const canvasStage = document.getElementById("canvas-stage");
  const ytStage = document.getElementById("youtube-stage");
  const camLabel = document.getElementById("hud-cam-label");

  const labels = {
    tactical: "VUE TACTIQUE PARCELLE · 100×80 m",
    nadir: "CAMÉRA NADIR PI 3 (IMX708) · INFÉRENCE YOLO26n NCNN",
    rear: "CAMÉRA ARRIÈRE PI 3 · SUIVI VISUEL ARUCO DICT_4X4"
  };

  switchBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      activeView = btn.dataset.view;
      switchBtns.forEach((b) => b.classList.toggle("active", b === btn));

      if (activeView === "youtube") {
        canvasStage.classList.add("hidden");
        ytStage.classList.remove("hidden");
        if (YOUTUBE_VIDEO_ID) loadYouTubeIframe(YOUTUBE_VIDEO_ID);
      } else {
        ytStage.classList.add("hidden");
        canvasStage.classList.remove("hidden");
        camLabel.textContent = labels[activeView] || labels.tactical;
      }
    });
  });

  const btnPlay = document.getElementById("btn-play-pause");
  btnPlay.addEventListener("click", () => {
    isPlaying = !isPlaying;
    btnPlay.textContent = isPlaying ? "⏸ Pause simu" : "▶ Reprendre simu";
  });

  document.getElementById("btn-load-yt").addEventListener("click", () => {
    const raw = document.getElementById("yt-url-input").value.trim();
    const id = extractYouTubeId(raw);
    if (id) loadYouTubeIframe(id);
  });
}

function extractYouTubeId(input) {
  if (!input) return "";
  const match = input.match(/(?:v=|youtu\.be\/|embed\/)([A-Za-z0-9_-]{11})/);
  return match ? match[1] : input;
}

function loadYouTubeIframe(videoId) {
  const wrapper = document.getElementById("yt-embed-wrapper");
  wrapper.innerHTML = `<iframe src="https://www.youtube-nocookie.com/embed/${videoId}?rel=0" title="Pitch Fauche et Faons" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>`;
}

function initArchitecture() {
  const nodes = document.querySelectorAll(".arch-node");
  nodes.forEach((node) => {
    node.addEventListener("click", () => {
      const idx = Number(node.dataset.node);
      nodes.forEach((n) => n.classList.toggle("active", n === node));
      const data = ARCH_NODES[idx];
      document.getElementById("insp-tag").textContent = data.tag;
      document.getElementById("insp-title").textContent = data.title;
      document.getElementById("insp-desc").textContent = data.desc;
      document.getElementById("insp-specs").innerHTML = data.specs.map((s) => `<li>${s}</li>`).join("");
    });
  });
}

function initBomTable() {
  const buttons = document.querySelectorAll(".bom-btn");
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      buttons.forEach((b) => b.classList.toggle("active", b === btn));
      renderBom(btn.dataset.bom);
    });
  });
  renderBom("downgrade");
}

function renderBom(key) {
  const pack = BOM_DATA[key];
  document.getElementById("bom-total-price").textContent = pack.total;
  document.getElementById("bom-note").textContent = pack.note;

  const tbody = document.getElementById("bom-tbody");
  tbody.innerHTML = pack.items
    .map(
      ([cat, name, role, qty, price]) => `
      <tr>
        <td><span class="cat-pill">${cat}</span></td>
        <td><strong>${name}</strong></td>
        <td>${role}</td>
        <td class="num">${qty}</td>
        <td class="num"><strong>${price}</strong></td>
      </tr>`
    )
    .join("");
}

// --------------------------------------------------------------------------
// 5. CANVAS HERO RADAR (ANIMATION TEMPS RÉEL)
// --------------------------------------------------------------------------
function startHeroRadar() {
  const canvas = document.getElementById("hero-radar-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  let t = 0;

  function draw() {
    t += 0.02;
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    // Prairie & bandes fauchées
    ctx.fillStyle = "#0a1710";
    ctx.fillRect(0, 0, w, h);

    ctx.fillStyle = "rgba(16, 185, 129, 0.08)";
    ctx.fillRect(0, 75, w, 58);
    ctx.fillRect(0, 195, w * 0.52, 58);

    // Grille télémétrique
    ctx.strokeStyle = "rgba(52, 211, 153, 0.12)";
    ctx.lineWidth = 1;
    for (let x = 0; x < w; x += 45) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }
    for (let y = 0; y < h; y += 45) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(w, y);
      ctx.stroke();
    }

    const tx = 140 + Math.sin(t * 0.6) * 45 + 90;
    const ty = 224;
    const dx = tx + 115;
    const dy = ty + Math.sin(t * 1.4) * 14;

    // Cône caméra Nadir du drone
    const grad = ctx.createRadialGradient(dx, dy, 6, dx, dy, 74);
    grad.addColorStop(0, "rgba(52, 211, 153, 0.34)");
    grad.addColorStop(1, "rgba(52, 211, 153, 0.02)");
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(dx, dy, 74, 0, Math.PI * 2);
    ctx.fill();

    // Liaison visuelle ArUco drone -> tracteur
    ctx.setLineDash([5, 5]);
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(dx, dy);
    ctx.lineTo(tx + 24, ty);
    ctx.stroke();
    ctx.setLineDash([]);

    // Faon détecté devant la zone de balayage
    const fx = 425;
    const fy = 226;
    const pulse = 10 + Math.sin(t * 5) * 4;
    ctx.strokeStyle = "#f59e0b";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(fx, fy, pulse, 0, Math.PI * 2);
    ctx.stroke();
    ctx.fillStyle = "#f59e0b";
    ctx.beginPath();
    ctx.arc(fx, fy, 4.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.font = "600 11px 'JetBrains Mono', monospace";
    ctx.fillText("FAON #1 (YOLO 94%)", fx - 44, fy - 18);

    // Barre de fauche 8 m + Tracteur
    ctx.fillStyle = "#f59e0b";
    ctx.fillRect(tx + 20, ty - 26, 6, 52);
    ctx.fillStyle = "#10b981";
    ctx.fillRect(tx - 24, ty - 14, 44, 28);
    ctx.fillStyle = "#f2f7f4";
    ctx.fillText("TRACTEUR + 8m", tx - 38, ty - 22);

    // Drone
    ctx.fillStyle = "#34d399";
    ctx.beginPath();
    ctx.arc(dx, dy, 8, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = "#f2f7f4";
    ctx.lineWidth = 1.5;
    ctx.strokeRect(dx - 14, dy - 14, 28, 28);
    ctx.fillStyle = "#34d399";
    ctx.fillText("DRONE (6.5m)", dx - 36, dy - 22);

    requestAnimationFrame(draw);
  }
  draw();
}

// --------------------------------------------------------------------------
// 6. CANVAS SIMULATEUR MISSION INTERACTIF (3 MODES DE CAMÉRA)
// --------------------------------------------------------------------------
function startMissionCanvas() {
  const canvas = document.getElementById("mission-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");

  function loop() {
    if (isPlaying) simTick += 0.025;
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    if (activeView === "nadir") {
      drawNadirView(ctx, w, h, simTick, activeChapter);
    } else if (activeView === "rear") {
      drawRearArucoView(ctx, w, h, simTick, activeChapter);
    } else {
      drawTacticalFieldView(ctx, w, h, simTick, activeChapter);
    }
    requestAnimationFrame(loop);
  }
  loop();
}

function drawTacticalFieldView(ctx, w, h, t, chap) {
  // Fond prairie
  ctx.fillStyle = "#0b1a12";
  ctx.fillRect(0, 0, w, h);

  // Lisière forêt en haut et à droite
  ctx.fillStyle = "#07110c";
  ctx.fillRect(0, 0, w, 54);
  ctx.fillRect(w - 78, 0, 78, h);
  for (let i = 24; i < w - 60; i += 44) {
    ctx.fillStyle = "#132e20";
    ctx.beginPath();
    ctx.arc(i, 28, 17, 0, Math.PI * 2);
    ctx.fill();
  }

  // Bandes fauchées
  ctx.fillStyle = "rgba(52, 211, 153, 0.11)";
  ctx.fillRect(60, 82, 650, 62);
  ctx.fillRect(60, 162, 650, 62);
  const progressX = chap >= 3 ? 430 : 220 + ((t * 48) % 360);
  ctx.fillRect(60, 242, progressX - 60, 62);

  // Zone refuge en lisière
  ctx.strokeStyle = "rgba(56, 189, 248, 0.6)";
  ctx.setLineDash([6, 4]);
  ctx.strokeRect(640, 14, 155, 34);
  ctx.setLineDash([]);
  ctx.fillStyle = "#38bdf8";
  ctx.font = "600 11px 'JetBrains Mono', monospace";
  ctx.fillText("ZONE REFUGE LISIÈRE", 652, 35);

  // Position tracteur & drone selon le chapitre
  let tx = progressX;
  let ty = 273;
  let dx = tx + 135;
  let dy = ty;

  if (chap === 0) {
    tx = 130;
    dx = 130 + ((t * 70) % 135);
  } else if (chap === 2) {
    tx = 610;
    ty = 195;
    dx = 685;
    dy = 165 + Math.sin(t * 2) * 18;
  } else if (chap === 3 || chap === 4) {
    tx = 430;
    dx = 535;
  } else if (chap === 5) {
    tx = 510;
    dx = tx;
    dy = ty;
  }

  // Rayons LiDAR 360°
  ctx.strokeStyle = "rgba(56, 189, 248, 0.25)";
  ctx.lineWidth = 1;
  for (let a = 0; a < Math.PI * 2; a += Math.PI / 8) {
    ctx.beginPath();
    ctx.moveTo(dx, dy);
    ctx.lineTo(dx + Math.cos(a + t) * 78, dy + Math.sin(a + t) * 78);
    ctx.stroke();
  }

  // Champ de vision Nadir
  ctx.fillStyle = chap >= 3 && chap <= 4 ? "rgba(245, 158, 11, 0.22)" : "rgba(16, 185, 129, 0.2)";
  ctx.beginPath();
  ctx.arc(dx, dy, 66, 0, Math.PI * 2);
  ctx.fill();

  // Faon sur la bande 3
  const fawnX = 535;
  const fawnY = chap === 4 ? 273 - Math.min(240, (t * 45) % 245) : 273;
  ctx.fillStyle = chap === 4 ? "#38bdf8" : "#f59e0b";
  ctx.beginPath();
  ctx.arc(fawnX, fawnY, 6, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillText(chap === 4 ? "CAISSE -> LISIÈRE" : "FAON #3", fawnX - 28, fawnY - 14);

  // Tracteur + Barre 8m
  ctx.fillStyle = "#f59e0b";
  ctx.fillRect(tx + 24, ty - 31, 7, 62);
  ctx.fillStyle = "#10b981";
  ctx.fillRect(tx - 28, ty - 16, 52, 32);
  ctx.fillStyle = "#f2f7f4";
  ctx.fillText("TRACTEUR (8m)", tx - 36, ty - 24);

  // Drone
  ctx.fillStyle = "#34d399";
  ctx.beginPath();
  ctx.arc(dx, dy, 9, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = "#ffffff";
  ctx.strokeRect(dx - 15, dy - 15, 30, 30);
  ctx.fillText(chap === 5 ? "POSÉ ARUCO ID 0" : "DRONE ÉCLAIREUR", dx - 44, dy - 22);
}

function drawNadirView(ctx, w, h, t, chap) {
  ctx.fillStyle = "#132618";
  ctx.fillRect(0, 0, w, h);

  // Texture herbe vue du dessus
  for (let i = 0; i < 160; i++) {
    const gx = ((i * 73 + t * 35) % w);
    const gy = ((i * 41) % h);
    ctx.strokeStyle = i % 3 === 0 ? "#3f6212" : "#15803d";
    ctx.beginPath();
    ctx.moveTo(gx, gy);
    ctx.lineTo(gx + 6, gy - 10);
    ctx.stroke();
  }

  // Réticule Nadir
  ctx.strokeStyle = "rgba(52, 211, 153, 0.45)";
  ctx.strokeRect(w * 0.25, h * 0.2, w * 0.5, h * 0.6);

  // Bounding box YOLO26n
  const bx = w * 0.46 + Math.sin(t) * 12;
  const by = h * 0.44 + Math.cos(t * 0.8) * 8;
  ctx.fillStyle = "#b45309";
  ctx.beginPath();
  ctx.ellipse(bx + 32, by + 22, 24, 14, 0.3, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = "#f59e0b";
  ctx.lineWidth = 2.5;
  ctx.strokeRect(bx, by, 68, 46);
  ctx.fillStyle = "#f59e0b";
  ctx.fillRect(bx, by - 20, 128, 20);
  ctx.fillStyle = "#070d0a";
  ctx.font = "700 11px 'JetBrains Mono', monospace";
  ctx.fillText(chap >= 3 ? "faon 0.94 [LOCK]" : "faon 0.89 [SCAN]", bx + 5, by - 6);
}

function drawRearArucoView(ctx, w, h, t, chap) {
  // Ciel + Prairie horizon
  ctx.fillStyle = "#0c1f2d";
  ctx.fillRect(0, 0, w, h * 0.42);
  ctx.fillStyle = "#102819";
  ctx.fillRect(0, h * 0.42, w, h * 0.58);

  // Silhouette tracteur & marqueur ArUco ID 1
  const cx = w * 0.5 + Math.sin(t * 1.2) * 18;
  const cy = h * 0.52;
  ctx.fillStyle = "#15803d";
  ctx.fillRect(cx - 85, cy - 55, 170, 110);
  ctx.fillStyle = "#f59e0b";
  ctx.fillRect(cx - 150, cy + 35, 300, 14);

  // Marqueur ArUco blanc + motif noir
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(cx - 34, cy - 28, 68, 68);
  ctx.fillStyle = "#090d0b";
  ctx.fillRect(cx - 24, cy - 18, 48, 48);
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(cx - 12, cy - 6, 14, 14);
  ctx.fillRect(cx + 6, cy + 8, 10, 10);

  // Cadre de détection OpenCV ArUco
  ctx.strokeStyle = "#34d399";
  ctx.lineWidth = 2.5;
  ctx.strokeRect(cx - 38, cy - 32, 76, 76);
  ctx.fillStyle = "#34d399";
  ctx.font = "700 12px 'JetBrains Mono', monospace";
  ctx.fillText(
    chap === 5 ? "ARUCO ID 0 (PAD TOIT) · DIST 0.4 m" : "ARUCO ID 1 VERROUILLÉ · Δx = 9.52 m",
    cx - 125,
    cy - 44
  );
}
