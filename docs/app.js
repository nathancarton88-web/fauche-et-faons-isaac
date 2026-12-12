import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";

gsap.registerPlugin(ScrollTrigger);

/* ==========================================================================
   FAUCHE & FAONS — Contrôleur vidéo multi-caméras, Assemblage 3D PBR & Motion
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
    explodeOffset: [0, 0.38, 0]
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
    explodeOffset: [0, 0.72, -1.05]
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
let lenisInstance = null;

document.addEventListener("DOMContentLoaded", () => {
  initSmoothScrollAndMotion();
  initMagneticButtons();
  initHeroMediaFallback();
  initChapterVideoFallback();
  initSequenceControls();
  initViewTabs();
  initBomSwitcher();
  initJuryButton();
  initDrone3DViewer();
});

/* ==========================================================================
   LENIS SMOOTH SCROLL & GSAP SCROLLTRIGGER CHOREOGRAPHY
   ========================================================================== */
function initSmoothScrollAndMotion() {
  try {
    lenisInstance = new Lenis({
      duration: 1.05,
      easing: (t) => Math.min(1, 1.001 - Math.pow(2, -10 * t)),
      smoothWheel: true
    });

    lenisInstance.on("scroll", ScrollTrigger.update);
    gsap.ticker.add((time) => {
      lenisInstance.raf(time * 1000);
    });
    gsap.ticker.lagSmoothing(0);

    // Ancres internes fluides via Lenis
    document.querySelectorAll('a[href^="#"]').forEach((anchor) => {
      anchor.addEventListener("click", (e) => {
        const targetId = anchor.getAttribute("href");
        if (!targetId || targetId === "#") return;
        const targetEl = document.querySelector(targetId);
        if (targetEl && lenisInstance) {
          e.preventDefault();
          lenisInstance.scrollTo(targetEl, { offset: -72 });
        }
      });
    });
  } catch (_) {
    // Fallback natif si Lenis indisponible
  }

  // Entrée Hero séquentielle
  gsap.from(".reveal-hero", {
    y: 22,
    opacity: 0,
    duration: 0.85,
    stagger: 0.1,
    ease: "power3.out",
    clearProps: "transform,opacity"
  });

  // Apparitions au scroll
  gsap.utils.toArray(".reveal-up").forEach((el) => {
    gsap.from(el, {
      scrollTrigger: {
        trigger: el,
        start: "top 86%",
        once: true
      },
      y: 26,
      opacity: 0,
      duration: 0.75,
      ease: "power2.out",
      clearProps: "transform,opacity"
    });
  });

  // Compteurs chiffrés animés
  document.querySelectorAll(".metric-number[data-count]").forEach((el) => {
    const endVal = parseFloat(el.dataset.count);
    const decimals = parseInt(el.dataset.decimals || "0", 10);
    const prefix = el.dataset.prefix || "";
    const suffix = el.dataset.suffix || "";
    const state = { val: 0 };

    ScrollTrigger.create({
      trigger: el,
      start: "top 88%",
      once: true,
      onEnter: () => {
        gsap.to(state, {
          val: endVal,
          duration: 1.2,
          ease: "power2.out",
          onUpdate: () => {
            const formatted = state.val.toFixed(decimals).replace(".", ",");
            el.textContent = `${prefix}${formatted}${suffix}`;
          }
        });
      }
    });
  });
}

function initMagneticButtons() {
  document.querySelectorAll(".magnetic-btn").forEach((btn) => {
    btn.addEventListener("mousemove", (e) => {
      const rect = btn.getBoundingClientRect();
      const dx = (e.clientX - (rect.left + rect.width / 2)) * 0.16;
      const dy = (e.clientY - (rect.top + rect.height / 2)) * 0.22;
      btn.style.transform = `translate(${dx}px, ${dy}px)`;
    });
    btn.addEventListener("mouseleave", () => {
      btn.style.transform = "";
    });
  });
}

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
    ScrollTrigger.refresh();
  });
}

/* ==========================================================================
   MOTEUR 3D INTERACTIF PBR STUDIO (THREE.JS + ROOMENVIRONMENT + GLTF)
   ========================================================================== */

/* Implantation mesurée sur les .glb de assets/models (axes Three.js : +Y = haut,
   +Z = avant du drone). À revoir si les modèles sont régénérés. */
const FRAME_Y = 0.1;
const DRONE_GEOMETRY = {
  7: {
    motorX: 0.896, motorZ: 0.784,  // axes des perçages moteurs en bout de bras
    armTop: 0.045,                 // face supérieure des bras
    deckTop: 0.226,                // face supérieure de la platine haute
    bellyY: -0.016,                // face inférieure du châssis
    motorHalf: 0.07,               // demi-hauteur du moteur (base → bout d'arbre)
    motorAxis: 0.044,              // décalage de l'axe (les câbles faussent le centrage)
    bellTop: 0.088,                // dessus de la cloche, depuis la base moteur
    propHalf: 0.027,
    propHub: [-0.1009, 0.018],     // centre du moyeu (x, z) dans le modèle
    propSpin: 1                    // sens de rotation correspondant au pas du modèle
  },
  10: {
    motorX: 1.202, motorZ: 1.157,
    armTop: 0.043,
    deckTop: 0.23,
    bellyY: -0.019,
    motorHalf: 0.083,
    motorAxis: 0.0525,
    bellTop: 0.107,
    propHalf: 0.037,
    propHub: [0.1525, -0.0113],
    propSpin: -1
  }
};

function createContactShadowTexture() {
  const size = 256;
  const c = document.createElement("canvas");
  c.width = size;
  c.height = size;
  const ctx = c.getContext("2d");
  const grad = ctx.createRadialGradient(size / 2, size / 2, 10, size / 2, size / 2, size / 2);
  grad.addColorStop(0, "rgba(20, 20, 19, 0.24)");
  grad.addColorStop(0.55, "rgba(20, 20, 19, 0.08)");
  grad.addColorStop(1, "rgba(20, 20, 19, 0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);
  return new THREE.CanvasTexture(c);
}

function initDrone3DViewer() {
  const canvas = document.getElementById("drone-3d-canvas");
  const wrap = document.getElementById("cad-canvas-wrap");
  const tooltip = document.getElementById("cad-hover-tooltip");
  if (!canvas || !wrap) return;

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(wrap.clientWidth, wrap.clientHeight);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();

  // Éclairage studio HDRI procédural (reflets réalistes sur métal, carbone et optiques)
  const pmremGenerator = new THREE.PMREMGenerator(renderer);
  const envTex = pmremGenerator.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environment = envTex;
  scene.environmentIntensity = 0.72;

  const camera = new THREE.PerspectiveCamera(36, wrap.clientWidth / wrap.clientHeight, 0.1, 50);
  const DEFAULT_CAM_POS = new THREE.Vector3(3.35, 2.25, 3.55);
  const DEFAULT_TARGET = new THREE.Vector3(0, 0.18, 0);
  camera.position.copy(DEFAULT_CAM_POS);

  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.06;
  controls.minDistance = 1.65;
  controls.maxDistance = 9.5;
  controls.target.copy(DEFAULT_TARGET);

  let desiredCamPos = null;
  let desiredTarget = null;
  controls.addEventListener("start", () => {
    desiredCamPos = null;
    desiredTarget = null;
  });

  // Lumières studio complémentaires
  const keyLight = new THREE.DirectionalLight(0xffffff, 1.35);
  keyLight.position.set(4.5, 7.5, 4.2);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(1024, 1024);
  keyLight.shadow.bias = -0.0005;
  scene.add(keyLight);

  const rimLight = new THREE.DirectionalLight(0xdcebe1, 0.55);
  rimLight.position.set(-4.5, 3.2, -4.0);
  scene.add(rimLight);

  // Ombre de contact douce + grille technique discrète
  const shadowPlane = new THREE.Mesh(
    new THREE.PlaneGeometry(3.6, 3.6),
    new THREE.MeshBasicMaterial({ map: createContactShadowTexture(), transparent: true, depthWrite: false })
  );
  shadowPlane.rotation.x = -Math.PI / 2;
  shadowPlane.position.y = -0.84;
  scene.add(shadowPlane);

  const grid = new THREE.GridHelper(6, 24, 0xcac6bc, 0xe2dfd7);
  grid.position.y = -0.85;
  scene.add(grid);

  // Matériaux PBR calibrés
  const mats = {
    carbon: new THREE.MeshStandardMaterial({ color: 0x1d1e21, roughness: 0.36, metalness: 0.32 }),
    alu: new THREE.MeshStandardMaterial({ color: 0xb0b7c2, roughness: 0.24, metalness: 0.88 }),
    pcbDark: new THREE.MeshStandardMaterial({ color: 0x161a1e, roughness: 0.42, metalness: 0.22 }),
    pcbGreen: new THREE.MeshStandardMaterial({ color: 0x1b4d30, roughness: 0.44, metalness: 0.18 }),
    copper: new THREE.MeshStandardMaterial({ color: 0xc27038, roughness: 0.28, metalness: 0.92 }),
    accentForest: new THREE.MeshStandardMaterial({ color: 0x1e5631, roughness: 0.32, metalness: 0.35 }),
    batteryCell: new THREE.MeshStandardMaterial({ color: 0x2c4c3b, roughness: 0.35, metalness: 0.3 }),
    lens: new THREE.MeshPhysicalMaterial({ color: 0x0b0e12, roughness: 0.08, metalness: 0.85, clearcoat: 1.0, clearcoatRoughness: 0.05 }),
    prop: new THREE.MeshStandardMaterial({ color: 0x2f3136, roughness: 0.35, metalness: 0.18, transparent: true, opacity: 0.88 }),
    fovCone: new THREE.MeshBasicMaterial({ color: 0x1e5631, transparent: true, opacity: 0.09, side: THREE.DoubleSide, depthWrite: false }),
    lidarSweep: new THREE.MeshBasicMaterial({ color: 0x1e5631, transparent: true, opacity: 0.16, side: THREE.DoubleSide, depthWrite: false }),
    guideLine: new THREE.LineDashedMaterial({ color: 0x1e5631, dashSize: 0.06, gapSize: 0.04, transparent: true, opacity: 0.5 })
  };

  let cadSize = 7;
  let explodeFactor = 0;
  let targetExplode = 0;
  let selectedPartId = null;
  let hoveredPartId = null;
  let assemblyAnimActive = false;
  let assemblyStepProgress = 8;

  const droneRoot = new THREE.Group();
  scene.add(droneRoot);

  const partGroups = {};
  const propellers = [];
  const guideLines = [];
  const selectableMeshes = [];
  const gltfLoader = new GLTFLoader();
  let buildId = 0;
  let lidarBeamMesh = null;
  let nadirConeMesh = null;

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

  function registerPart(partDef, group) {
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
  }

  // Remplace la forme provisoire d'un support par le modèle chargé
  function replaceContent(holder, object, partId) {
    holder.traverse((obj) => {
      const i = selectableMeshes.indexOf(obj);
      if (i !== -1) selectableMeshes.splice(i, 1);
    });
    holder.clear();
    attachInteractiveMeshes(object, partId);
    holder.add(object);
    updateHighlights();
  }

  // Redresse et recentre un modèle : rotation d'abord, puis position
  function orient(model, [rx, ry, rz], [x, y, z] = [0, 0, 0]) {
    model.rotation.set(rx, ry, rz);
    model.position.set(x, y, z);
    return model;
  }

  function pivot(object, ry = 0) {
    const group = new THREE.Group();
    group.rotation.y = ry;
    group.add(object);
    return group;
  }

  function buildDroneAssembly() {
    while (droneRoot.children.length) droneRoot.remove(droneRoot.children[0]);
    propellers.length = 0;
    guideLines.length = 0;
    selectableMeshes.length = 0;

    // Ignore les chargements encore en cours d'un châssis précédent
    const build = ++buildId;
    const load = (urls, onLoaded) =>
      tryLoadGlbCandidates(urls, (model) => {
        if (build === buildId) onLoaded(model);
      });

    const geo = DRONE_GEOMETRY[cadSize];
    const propRadius = cadSize === 10 ? 0.67 : 0.49;
    const models = (name) =>
      cadSize === 10
        ? [`assets/models/${name}_10.glb`, `assets/models/${name}_7.glb`]
        : [`assets/models/${name}_7.glb`];

    const motorMounts = [
      { sx: 1, sz: 1, dir: 1 },
      { sx: -1, sz: 1, dir: -1 },
      { sx: 1, sz: -1, dir: -1 },
      { sx: -1, sz: -1, dir: 1 }
    ].map((m) => ({ ...m, x: m.sx * geo.motorX, z: m.sz * geo.motorZ }));

    // 1. Châssis carbone
    const frameGroup = new THREE.Group();
    frameGroup.position.set(0, FRAME_Y, 0);
    const bottomPlate = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.03, 1.4), mats.carbon);
    bottomPlate.position.y = -0.1;
    const topPlate = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.025, 1.4), mats.carbon);
    topPlate.position.y = 0.113;
    frameGroup.add(bottomPlate, topPlate);

    motorMounts.forEach((m) => {
      const arm = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.04, Math.hypot(m.x, m.z)), mats.carbon);
      arm.position.set(m.x / 2, -0.075, m.z / 2);
      arm.rotation.y = Math.atan2(m.x, m.z);
      frameGroup.add(arm);
    });
    [-0.6, -0.2, 0.2, 0.55].forEach((sz) => {
      [-0.1, 0.1].forEach((sx) => {
        const standoff = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.2, 12), mats.alu);
        standoff.position.set(sx, 0.01, sz);
        frameGroup.add(standoff);
      });
    });
    registerPart(DRONE_PARTS[0], frameGroup);

    // Le modèle est exporté à l'envers, nez vers +X : retournement puis cap vers +Z
    load([...models("frame"), "assets/models/frame.glb"], (model) => {
      replaceContent(frameGroup, pivot(orient(model, [Math.PI, 0, 0]), -Math.PI / 2), "frame");
    });

    // 2. Propulsion
    const propGroup = new THREE.Group();
    const motorHolders = [];
    const rotorHolders = [];

    motorMounts.forEach((m, idx) => {
      const motorUnit = new THREE.Group();
      motorUnit.position.set(m.x, geo.armTop, m.z);

      const motorBodyHolder = new THREE.Group();
      const stator = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.03, 20), mats.copper);
      stator.position.y = 0.015;
      const bell = new THREE.Mesh(new THREE.CylinderGeometry(0.068, 0.068, geo.bellTop - 0.03, 20), mats.alu);
      bell.position.y = 0.03 + (geo.bellTop - 0.03) / 2;
      const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.01, 0.05, 12), mats.alu);
      shaft.position.y = geo.bellTop + 0.025;
      motorBodyHolder.add(stator, bell, shaft);
      motorUnit.add(motorBodyHolder);
      motorHolders.push(motorBodyHolder);

      const rotor = new THREE.Group();
      rotor.position.y = geo.bellTop + geo.propHalf;
      for (let b = 0; b < 3; b++) {
        const blade = new THREE.Mesh(new THREE.BoxGeometry(0.055, 0.008, propRadius), mats.prop);
        const bAng = (b * 2 * Math.PI) / 3;
        blade.position.set(Math.sin(bAng) * (propRadius * 0.5), 0, Math.cos(bAng) * (propRadius * 0.5));
        blade.rotation.y = bAng;
        blade.rotation.z = idx % 2 === 0 ? 0.14 : -0.14;
        rotor.add(blade);
      }
      motorUnit.add(rotor);
      rotorHolders.push(rotor);
      propellers.push({ mesh: rotor, dir: m.dir });
      propGroup.add(motorUnit);
    });
    registerPart(DRONE_PARTS[1], propGroup);

    // Moteur exporté couché (arbre vers +X) : redressé, câbles orientés vers le centre
    load([...models("motor"), "assets/models/motor.glb"], (template) => {
      motorHolders.forEach((holder, i) => {
        const m = motorMounts[i];
        const armHeading = Math.atan2(m.x - m.sx * 0.145, m.z - m.sz * 0.21);
        const motor = orient(template.clone(true), [0, 0, Math.PI / 2], [0, geo.motorHalf, -geo.motorAxis]);
        replaceContent(holder, pivot(motor, armHeading), "propulsion");
      });
    });

    // Hélice recentrée sur son moyeu, en miroir pour les moteurs contrarotatifs
    load([...models("propeller"), "assets/models/propeller.glb"], (template) => {
      rotorHolders.forEach((rotor, i) => {
        const [hx, hz] = geo.propHub;
        const blade = pivot(orient(template.clone(true), [0, 0, 0], [-hx, 0, -hz]));
        blade.scale.x = motorMounts[i].dir === geo.propSpin ? 1 : -1;
        replaceContent(rotor, blade, "propulsion");
      });
    });

    // 3. Stack Contrôleur de vol F405, entre les deux platines
    const stackGroup = new THREE.Group();
    stackGroup.position.set(0, geo.armTop + 0.062, 0);
    const escBoard = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.02, 0.22), mats.pcbDark);
    const fcBoard = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.02, 0.2), mats.accentForest);
    fcBoard.position.y = 0.045;
    stackGroup.add(escBoard, fcBoard);
    registerPart(DRONE_PARTS[2], stackGroup);
    load(["assets/models/stack_f405.glb"], (model) => {
      replaceContent(stackGroup, orient(model, [0, 0, 0], [0, 0, -0.011]), "stack");
    });

    // 4. Raspberry Pi 5 + Active Cooler, au centre de la platine haute
    const piGroup = new THREE.Group();
    piGroup.position.set(0, geo.deckTop + 0.068, 0);
    const piBoard = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.018, 0.56), mats.pcbGreen);
    const cooler = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.055, 0.36), mats.alu);
    cooler.position.set(0, 0.036, -0.02);
    piGroup.add(piBoard, cooler);
    registerPart(DRONE_PARTS[3], piGroup);
    // Grand côté dans l'axe du drone, ports USB vers l'arrière
    load(["assets/models/raspberry_pi_5.glb"], (model) => {
      replaceContent(piGroup, orient(model, [0, Math.PI / 2, 0]), "pi5");
    });

    // 5. LiDAR 360° Slamtec RPLiDAR C1 + nappe laser rotative
    const lidarGroup = new THREE.Group();
    lidarGroup.position.set(0, geo.deckTop + 0.089, 0.46);
    const lidarHolder = new THREE.Group();
    const lidarBase = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.08, 0.24), mats.carbon);
    lidarBase.position.y = -0.049;
    const lidarTurret = new THREE.Mesh(new THREE.CylinderGeometry(0.105, 0.105, 0.085, 24), mats.accentForest);
    lidarTurret.position.y = 0.035;
    lidarHolder.add(lidarBase, lidarTurret);

    const sweepGeom = new THREE.RingGeometry(0.14, 0.95, 24, 1, 0, Math.PI * 0.45);
    sweepGeom.rotateX(-Math.PI / 2);
    lidarBeamMesh = new THREE.Mesh(sweepGeom, mats.lidarSweep);
    lidarBeamMesh.position.y = 0.045;

    lidarGroup.add(lidarHolder);
    registerPart(DRONE_PARTS[4], lidarGroup);
    lidarGroup.add(lidarBeamMesh); // ajoutée après : décorative, non cliquable
    load(["assets/models/rplidar_c1.glb"], (model) => {
      replaceContent(lidarHolder, model, "lidar");
    });

    // 6. Caméra Nadir sous le nez + cône de détection sol
    const nadirGroup = new THREE.Group();
    nadirGroup.position.set(0, geo.bellyY - 0.037, 0.42);
    const nadirCamHolder = new THREE.Group();
    const camBoard = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.018, 0.17), mats.pcbDark);
    const lensBarrel = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.048, 0.03, 18), mats.lens);
    lensBarrel.position.y = -0.022;
    nadirCamHolder.add(camBoard, lensBarrel);

    nadirConeMesh = new THREE.Mesh(new THREE.ConeGeometry(0.42, 0.72, 24, 1, true), mats.fovCone);
    nadirConeMesh.position.y = -0.397; // sommet du cône sur l'objectif
    nadirGroup.add(nadirCamHolder, nadirConeMesh);
    registerPart(DRONE_PARTS[5], nadirGroup);
    load(["assets/models/camera_nadir.glb"], (model) => {
      replaceContent(nadirCamHolder, model, "cam_nadir");
    });

    // 7. Caméra Arrière ArUco + GPS M10 sur mât
    const rearGroup = new THREE.Group();
    rearGroup.position.set(0, FRAME_Y, -0.8);

    const rearCamHolder = new THREE.Group();
    const rearMount = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.12, 0.04), mats.carbon);
    rearMount.rotation.x = -0.42;
    const rearLens = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.042, 0.05, 16), mats.lens);
    rearLens.rotation.x = Math.PI / 2 - 0.42;
    rearLens.position.set(0, -0.015, -0.035);
    rearCamHolder.add(rearMount, rearLens);

    const mastBase = geo.deckTop - FRAME_Y;
    const gpsMast = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.28, 10), mats.alu);
    gpsMast.position.set(0, mastBase + 0.14, 0.07);
    const gpsHolder = new THREE.Group();
    gpsHolder.position.set(0, mastBase + 0.31, 0.07);
    gpsHolder.add(new THREE.Mesh(new THREE.BoxGeometry(0.15, 0.05, 0.14), mats.carbon));

    rearGroup.add(rearCamHolder, gpsMast, gpsHolder);
    registerPart(DRONE_PARTS[6], rearGroup);
    // Objectif vers l'arrière, incliné vers le sol (marqueurs du tracteur)
    load(["assets/models/camera_nadir.glb"], (model) => {
      replaceContent(rearCamHolder, orient(model, [Math.PI / 2 - 0.42, 0, 0]), "cam_rear");
    });
    // Antenne céramique vers le ciel
    load(["assets/models/gps_m10.glb"], (model) => {
      replaceContent(gpsHolder, orient(model, [Math.PI / 2, 0, 0]), "cam_rear");
    });

    // 8. Pack Batterie 6S & Liaison LoRa
    const batGroup = new THREE.Group();
    batGroup.position.set(0, geo.deckTop, -0.5);

    const packHolder = new THREE.Group();
    packHolder.position.y = 0.062;
    const cols = 6;
    const rows = cadSize === 10 ? 2 : 1;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const cell = new THREE.Mesh(new THREE.CylinderGeometry(0.031, 0.031, 0.2, 14), mats.batteryCell);
        cell.rotation.z = Math.PI / 2;
        cell.position.set(0, -0.031 + r * 0.062, (c - (cols - 1) / 2) * 0.062);
        packHolder.add(cell);
      }
    }

    // Nœud LoRa fixé sur le flanc gauche, antenne vers le haut
    const loraHolder = new THREE.Group();
    loraHolder.position.set(-0.17, FRAME_Y + 0.07 - geo.deckTop, 0.05);
    const loraBoard = new THREE.Mesh(new THREE.BoxGeometry(0.025, 0.12, 0.07), mats.pcbDark);
    const loraAntenna = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.1, 10), mats.carbon);
    loraAntenna.position.y = 0.11;
    loraHolder.add(loraBoard, loraAntenna);

    batGroup.add(packHolder, loraHolder);
    registerPart(DRONE_PARTS[7], batGroup);

    const batGlbs =
      cadSize === 10
        ? ["assets/models/battery_6s2p.glb", "assets/models/battery_6s1p.glb", "assets/models/battery_lora.glb"]
        : ["assets/models/battery_6s1p.glb", "assets/models/battery_6s2p.glb", "assets/models/battery_lora.glb"];

    // Recentrage sur le corps du pack (les câbles décalent la boîte englobante)
    load(batGlbs, (model) => {
      replaceContent(packHolder, orient(model, [0, 0, 0], [0.083, 0.064, -0.097]), "battery_lora");
    });
    load(["assets/models/lora_heltec.glb"], (model) => {
      replaceContent(loraHolder, orient(model, [0, 0, 0], [0, -0.06, 0.062]), "battery_lora");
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

  function updateHighlights() {
    Object.entries(partGroups).forEach(([id, grp]) => {
      grp.traverse((obj) => {
        if (obj.isMesh && obj.material && obj.material.emissive) {
          if (id === selectedPartId) {
            obj.material.emissive.setHex(0x164225);
          } else if (id === hoveredPartId) {
            obj.material.emissive.setHex(0x0d2817);
          } else {
            obj.material.emissive.setHex(0x000000);
          }
        }
      });
    });
  }

  function selectPart(partId) {
    selectedPartId = partId;
    const part = DRONE_PARTS.find((p) => p.id === partId);

    document.querySelectorAll("#cad-parts-list .chapter-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.partId === partId);
    });

    updateHighlights();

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
      desiredTarget = DEFAULT_TARGET.clone();
      return;
    }

    titleEl.textContent = part.name;
    specsEl.textContent = cadSize === 10 ? part.specs10 : part.specs7;
    descEl.textContent = part.desc;

    // Travelling doux vers le sous-ensemble sélectionné
    const grp = partGroups[partId];
    if (grp) {
      desiredTarget = grp.position.clone();
      const dir = camera.position.clone().sub(controls.target).normalize();
      desiredCamPos = desiredTarget.clone().addScaledVector(dir, 2.85);
    }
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
    desiredCamPos = DEFAULT_CAM_POS.clone();
    desiredTarget = DEFAULT_TARGET.clone();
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

  canvas.addEventListener("pointermove", (e) => {
    const rect = canvas.getBoundingClientRect();
    pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects(selectableMeshes, false);

    if (hits.length > 0 && hits[0].object.userData.partId) {
      const partId = hits[0].object.userData.partId;
      if (hoveredPartId !== partId) {
        hoveredPartId = partId;
        updateHighlights();
      }
      wrap.style.cursor = "pointer";
      if (tooltip) {
        const part = DRONE_PARTS.find((p) => p.id === partId);
        if (part) {
          tooltip.textContent = part.name;
          tooltip.style.left = `${e.clientX - rect.left}px`;
          tooltip.style.top = `${e.clientY - rect.top}px`;
          tooltip.classList.remove("hidden");
        }
      }
    } else {
      if (hoveredPartId !== null) {
        hoveredPartId = null;
        updateHighlights();
      }
      wrap.style.cursor = "";
      tooltip?.classList.add("hidden");
    }
  });

  canvas.addEventListener("pointerleave", () => {
    hoveredPartId = null;
    updateHighlights();
    tooltip?.classList.add("hidden");
  });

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

    // Rotation hélices + balayage LiDAR 360° + respiration cône Nadir
    const spinSpeed = explodeFactor < 0.08 && !assemblyAnimActive ? 6.5 : 0.4;
    propellers.forEach((p) => {
      p.mesh.rotation.y += p.dir * spinSpeed * dt;
    });

    if (lidarBeamMesh) {
      lidarBeamMesh.rotation.y += 4.2 * dt;
      lidarBeamMesh.visible = explodeFactor < 0.25;
    }

    if (nadirConeMesh) {
      nadirConeMesh.material.opacity = 0.07 + 0.035 * Math.sin(now * 0.0035);
    }

    // Travelling caméra fluide vers la pièce sélectionnée
    if (desiredTarget) {
      controls.target.lerp(desiredTarget, Math.min(1, dt * 6));
      if (controls.target.distanceTo(desiredTarget) < 0.01) desiredTarget = null;
    }
    if (desiredCamPos) {
      camera.position.lerp(desiredCamPos, Math.min(1, dt * 5));
      if (camera.position.distanceTo(desiredCamPos) < 0.02) desiredCamPos = null;
    }

    controls.update();
    renderer.render(scene, camera);
  }

  requestAnimationFrame(animate);
}