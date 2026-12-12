import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

/* ==========================================================================
   FAUCHE & FAONS — Interface interactive & Jumeau matériel 3D
   ========================================================================== */

const YOUTUBE_VIDEO_ID = "";

const PRINCIPLE_DEFAULT_IMG = "assets/chap_02_cine.jpg";
const PRINCIPLE_DEFAULT_ALT = "Vue d'ensemble du drone en vol devant le tracteur dans la simulation";

const HOTSPOT_DETAILS = [
  {
    title: "Repérage visuel à basse altitude",
    image: "assets/chap_04_nadir.jpg",
    sensorView: true,
    alt: "Vue de la caméra verticale détectant un faon caché dans l'herbe haute",
    body: "À 6,5 mètres au-dessus de l'herbe, la caméra verticale distingue le pelage tacheté des faons entre les tiges. Le programme embarqué analyse environ 8 images par seconde et confirme chaque détection sur plusieurs images consécutives pour éviter les fausses alertes."
  },
  {
    title: "Positionnement automatique devant le tracteur",
    image: "assets/chap_02_rear.jpg",
    sensorView: true,
    alt: "Vue de la caméra arrière suivant le repère visuel fixé sur le tracteur",
    body: "Une seconde caméra orientée vers l'arrière suit un repère visuel (marqueur ArUco) fixé à l'avant du tracteur. Le drone maintient ainsi une distance constante de 9,5 mètres devant la barre de fauche sans avoir besoin d'un GPS centimétrique coûteux."
  },
  {
    title: "Détection des arbres et lisières à 360°",
    image: "assets/chap_03_cine.jpg",
    sensorView: false,
    alt: "Contournement des arbres en bordure de parcelle dans la simulation",
    body: "Un télémètre laser rotatif placé au sommet du drone surveille l'environnement sur 360° autour de l'appareil. Lors des demi-tours en bout de champ, il détecte les branches et les arbres pour contourner les obstacles automatiquement."
  },
  {
    title: "Arrêt du tracteur et mise à l'abri sans odeur",
    image: "assets/chap_05_cine.jpg",
    sensorView: false,
    alt: "Tracteur arrêté pendant que le drone reste au-dessus du faon pour guider sa mise à l'abri",
    body: "Dès qu'un faon est confirmé, une liaison radio longue portée (868 MHz) déclenche une alarme sonore et visuelle en cabine pour stopper le tracteur. Le drone reste en vol stationnaire au-dessus de l'animal afin que l'agriculteur le déplace dans une caisse aérée sans laisser d'odeur humaine."
  }
];

const SEQUENCES = [
  {
    title: "Décollage et balayage de départ",
    metrics: "Hauteur 6,5 m · Tracteur à l'arrêt",
    desc: "Avant que le tracteur n'avance, le drone décolle depuis le toit de la cabine et inspecte les premiers mètres devant la barre de coupe pour éviter tout angle mort au démarrage.",
    clip: "assets/chap_01.mp4",
    poster: "assets/chap_01_cine.jpg",
    nadirClip: "assets/chap_01_nadir.mp4",
    nadirPoster: "assets/chap_01_nadir.jpg",
    rearClip: "assets/chap_01_rear.mp4",
    rearPoster: "assets/chap_01_rear.jpg"
  },
  {
    title: "Suivi automatique du tracteur",
    metrics: "Hauteur 6,5 m · Avancement 8 km/h · Distance 9,5 m",
    desc: "Le tracteur avance avec sa barre de fauche de 8 m de large. Le drone maintient un écart constant devant la coupe en suivant le repère visuel fixé à l'avant.",
    clip: "assets/chap_02.mp4",
    poster: "assets/chap_02_cine.jpg",
    nadirClip: "assets/chap_02_nadir.mp4",
    nadirPoster: "assets/chap_02_nadir.jpg",
    rearClip: "assets/chap_02_rear.mp4",
    rearPoster: "assets/chap_02_rear.jpg"
  },
  {
    title: "Évitement des arbres en bordure",
    metrics: "Télémètre laser 360° · Demi-tour en bout de parcelle",
    desc: "À l'approche de la lisière boisée, le capteur laser 360° repère les arbres environnants et adapte la trajectoire du drone pendant les manœuvres de demi-tour.",
    clip: "assets/chap_03.mp4",
    poster: "assets/chap_03_cine.jpg",
    nadirClip: "assets/chap_03_nadir.mp4",
    nadirPoster: "assets/chap_03_nadir.jpg",
    rearClip: "assets/chap_03_rear.mp4",
    rearPoster: "assets/chap_03_rear.jpg"
  },
  {
    title: "Repérage d'un faon et alerte cabine",
    metrics: "Analyse ~8 images/s · Alerte radio 868 MHz",
    desc: "La caméra orientée vers le sol détecte un faon tapi dans les herbes hautes. Après confirmation sur plusieurs images, l'alerte radio déclenche l'arrêt du tracteur avant la zone critique.",
    clip: "assets/chap_04.mp4",
    poster: "assets/chap_04_cine.jpg",
    nadirClip: "assets/chap_04_nadir.mp4",
    nadirPoster: "assets/chap_04_nadir.jpg",
    rearClip: "assets/chap_04_rear.mp4",
    rearPoster: "assets/chap_04_rear.jpg"
  },
  {
    title: "Mise à l'abri sans contact humain",
    metrics: "Stationnaire balise à 4,6 m · Transport en caisse aérée",
    desc: "Le drone reste en vol stationnaire au-dessus du faon pour guider l'agriculteur. L'animal est déplacé dans une caisse ventilée jusqu'à la lisière, sans contact manuel.",
    clip: "assets/chap_05.mp4",
    poster: "assets/chap_05_cine.jpg",
    nadirClip: "assets/chap_05_nadir.mp4",
    nadirPoster: "assets/chap_05_nadir.jpg",
    rearClip: "assets/chap_05_rear.mp4",
    rearPoster: "assets/chap_05_rear.jpg"
  },
  {
    title: "Retour sur le toit pour changer la batterie",
    metrics: "Plateforme toit 72 cm · Relais batterie rapide",
    desc: "Lorsque le niveau de batterie devient faible, le drone se pose automatiquement sur le toit du tracteur grâce à un repère visuel, permettant un remplacement rapide du pack batterie.",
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
    autonomy: "~20 min",
    price: "634,60 €",
    summaryNote:
      "Batterie 6S1P (4 200 mAh) · Hors calculateur Raspberry Pi 5 (150 à 200 € selon mémoire 4 Go ou 8 Go, déjà disponible à l'école).",
    footnote:
      "Cette version d'essai 7 pouces permet de valider l'ensemble des algorithmes en vol tout en restant réutilisable par les étudiants de Polytech Grenoble. Avec le calculateur Raspberry Pi 5 inclus (4 Go ou 8 Go), le coût total s'établit entre 785 € et 835 € TTC.",
    rows: [
      ["Châssis", "Châssis carbone 7 pouces (type Mark4 7\")", "Structure légère réutilisable à Polytech", 1, "26,90 €"],
      ["Propulsion", "4× Moteurs brushless 2806.5 + hélices 7\"", "Sustentation adaptée aux capteurs embarqués", 1, "79,80 €"],
      ["Contrôleur de vol", "Stack GEPRC Taker F405 BLS 60A V2", "Stabilisation de vol et pilotage des 4 moteurs", 1, "94,90 €"],
      ["Navigation satellite", "Module GPS Team BlackSheep M10", "Positionnement et retour de sécurité", 1, "16,90 €"],
      ["Batterie (6S1P)", "6× Cellules Li-ion 21700 Molicel P42A 4200 mAh", "Pack 6S1P (93 Wh) · Autonomie ~20 min", 6, "36,18 €"],
      ["Charge terrain", "Chargeur ToolkitRC M7 1-6S 15A 300W", "Recharge rapide sur site", 1, "45,90 €"],
      ["Radiocommande", "RadioMaster Pocket + Récepteur ELRS 2,4 GHz", "Reprise manuelle de sécurité longue portée", 1, "99,80 €"],
      ["Télémètre laser 360°", "Slamtec RPLiDAR C1", "Détection des arbres et obstacles", 1, "81,12 €"],
      ["Caméras embarquées", "2× Module Caméra v3 Raspberry Pi (Sony IMX708 12 MP)", "Visée vers le sol et suivi du tracteur", 2, "64,20 €"],
      ["Liaison radio cabine", "2× Heltec WiFi LoRa 32 V3 (868 MHz)", "Transmission d'alerte drone ↔ tracteur", 2, "49,90 €"],
      ["Alimentation & alarme", "Régulateur BEC Matek 5V/5A + Buzzer 95 dB", "Alimentation du calculateur et alerte cabine", 1, "39,00 €"],
      ["Calculateur embarqué", "Raspberry Pi 5 (4 Go ou 8 Go)", "Exécution de la détection (matériel existant)", 1, "150–200 €*"]
    ]
  },
  long10: {
    autonomy: "~32 min",
    price: "764,38 €",
    summaryNote:
      "Batterie haute capacité 6S2P (8 400 mAh) · Hors calculateur Raspberry Pi 5 (150 à 200 € selon mémoire 4 Go ou 8 Go, déjà disponible à l'école).",
    footnote:
      "Cette version 10 pouces Mark4 double la capacité énergétique (pack 6S2P) pour atteindre environ 32 minutes de vol continu et évoluer vers un produit fini sur le terrain. Avec le calculateur Raspberry Pi 5 inclus (4 Go ou 8 Go), le coût total s'établit entre 914 € et 964 € TTC.",
    rows: [
      ["Châssis", "Cadre Châssis Mark4 10 pouces (473 mm)", "Structure renforcée pour usage terrain", 1, "44,90 €"],
      ["Propulsion", "4× Moteurs RCinpower EX 3115 Plus 900Kv", "Motorisation haut rendement 10 pouces", 4, "119,60 €"],
      ["Hélices", "Hélices tripales Gemfan 1050 (2 jeux)", "Propulsion silencieuse et portance accrue", 2, "14,40 €"],
      ["Contrôleur de vol", "Stack GEPRC Taker F405 BLS 60A V2", "Stabilisation de vol et variateurs 60A", 1, "94,90 €"],
      ["Navigation satellite", "Module GPS M10 avec compas magnétique", "Positionnement précis et maintien de cap", 1, "33,90 €"],
      ["Batterie (6S2P)", "12× Cellules Li-ion 21700 Molicel P42A 4200 mAh", "Pack 6S2P (186 Wh) · Autonomie ~32 min", 12, "72,36 €"],
      ["Charge terrain", "Chargeur ToolkitRC M7 1-6S 15A 300W", "Recharge équilibrée rapide", 1, "45,90 €"],
      ["Radiocommande", "RadioMaster Pocket + Récepteur ELRS 2,4 GHz", "Reprise manuelle de sécurité longue portée", 1, "99,80 €"],
      ["Télémètre laser 360°", "Slamtec RPLiDAR C1", "Détection des arbres et obstacles", 1, "81,12 €"],
      ["Caméras embarquées", "2× Module Caméra v3 Raspberry Pi (Sony IMX708 12 MP)", "Visée vers le sol et suivi du tracteur", 2, "64,20 €"],
      ["Liaison radio cabine", "2× Heltec WiFi LoRa 32 V3 (868 MHz)", "Transmission d'alerte drone ↔ tracteur", 2, "49,90 €"],
      ["Alimentation & alarme", "Régulateur BEC Matek 5V/5A + Buzzer 95 dB", "Alimentation du calculateur et alerte cabine", 1, "43,40 €"],
      ["Calculateur embarqué", "Raspberry Pi 5 (4 Go ou 8 Go)", "Exécution de la détection (matériel existant)", 1, "150–200 €*"]
    ]
  }
};

const DRONE_PARTS = [
  {
    id: "frame",
    name: "Châssis carbone",
    short: "Structure centrale et bras",
    specs7: "Mark4 7\" · Bras carbone 5 mm",
    specs10: "Mark4 10\" (473 mm) · Bras carbone 6 mm",
    desc: "Structure centrale en fibre de carbone relie les quatre bras moteurs et protège les cartes électroniques. Son architecture ouverte facilite le démontage et la réutilisation par les étudiants.",
    explodeOffset: [0, 0, 0]
  },
  {
    id: "propulsion",
    name: "Moteurs et hélices (×4)",
    short: "Sustentation et stabilité",
    specs7: "4× Moteurs 2806.5 · Hélices 7\"",
    specs10: "4× Moteurs 3115 · Hélices 10\"",
    desc: "Quatre moteurs brushless montés en bout de bras assurent le vol stationnaire et la tenue face au vent latéral au-dessus des prairies. Les hélices tournent en sens opposé deux à deux.",
    explodeOffset: [0, 0.38, 0]
  },
  {
    id: "stack",
    name: "Contrôleur de vol",
    short: "Stabilisation et pilotage moteurs",
    specs7: "Carte F405 + Variateur 4-en-1 60A",
    specs10: "Carte F405 + Variateur 4-en-1 60A",
    desc: "Double carte électronique placée au centre du châssis : elle maintient l'équilibre du drone en temps réel et exécute les trajectoires envoyées par le calculateur embarqué.",
    explodeOffset: [0, 0.55, 0]
  },
  {
    id: "pi5",
    name: "Calculateur embarqué (Raspberry Pi 5)",
    short: "Analyse d'image en temps réel",
    specs7: "Processeur 4 cœurs · Dissipateur ventilé · ~8 images/s",
    specs10: "Processeur 4 cœurs · Dissipateur ventilé · ~8 images/s",
    desc: "Mini-ordinateur fixé au-dessus du contrôleur de vol avec un refroidissement actif. Il traite les flux des deux caméras à environ 8 images par seconde pour détecter les faons et lire les repères du tracteur.",
    explodeOffset: [0, 1.15, 0]
  },
  {
    id: "lidar",
    name: "Télémètre laser 360°",
    short: "Détection des arbres et bordures",
    specs7: "Slamtec RPLiDAR C1 · Portée 12 m",
    specs10: "Slamtec RPLiDAR C1 · Portée 12 m",
    desc: "Placé au sommet pour dégager son champ de vision horizontal sur 360°, ce capteur laser mesure la distance aux arbres environnants afin d'éviter toute collision en bout de parcelle.",
    explodeOffset: [0, 1.85, 0]
  },
  {
    id: "cam_nadir",
    name: "Caméra orientée vers le sol",
    short: "Repérage des faons dans l'herbe",
    specs7: "Capteur Sony IMX708 · 12 mégapixels",
    specs10: "Capteur Sony IMX708 · 12 mégapixels",
    desc: "Fixée sous l'avant du drone avec visée verticale vers la prairie, elle filme la bande de 8 m devant la faucheuse pour repérer le pelage tacheté des faons.",
    explodeOffset: [0, -0.85, 0.35]
  },
  {
    id: "cam_rear",
    name: "Caméra arrière et antenne GPS",
    short: "Suivi du tracteur et positionnement",
    specs7: "Caméra inclinée + Module GPS M10",
    specs10: "Caméra inclinée + Module GPS M10",
    desc: "La caméra arrière verrouille visuellement le repère fixé sur le tracteur pour conserver 9,5 m d'avance, tandis que le module GPS assure le positionnement global et le retour de sécurité.",
    explodeOffset: [0, 0.72, -1.05]
  },
  {
    id: "battery_lora",
    name: "Batterie et émetteur radio cabine",
    short: "Énergie et alerte sans fil 868 MHz",
    specs7: "Pack 6S1P (~20 min) + Radio LoRa 868 MHz",
    specs10: "Pack 6S2P (~32 min) + Radio LoRa 868 MHz",
    desc: "Le pack batterie amovible alimente l'ensemble du système et se remplace rapidement sur le toit du tracteur. À ses côtés, l'émetteur radio LoRa transmet l'alerte d'arrêt jusqu'à la cabine.",
    explodeOffset: [0, 1.5, -0.45]
  }
];

let currentSeq = 0;
let currentSource = "clip";
let close3DDetailCallback = null;

document.addEventListener("DOMContentLoaded", () => {
  initMobileNav();
  initHeroMediaFallback();
  initDiagramHotspots();
  initChapterVideoFallback();
  initSequenceControls();
  initViewTabs();
  initArchitectureAccordion();
  initBomSwitcher();
  initJuryButton();
  initDrone3DViewer();
  initGlobalEscapeAndPanelCoordination();
});

/* ==========================================================================
   COHÉRENCE DES PANNEAUX OUVERTS (1 SEUL PANNEAU À LA FOIS + TOUCHE ÉCHAP)
   ========================================================================== */
function closeAllDetailPanels(except = "") {
  if (except !== "diagram") {
    const panel = document.getElementById("diagram-detail-panel");
    if (panel) panel.classList.add("hidden");
    document.querySelectorAll(".principle-step-btn").forEach((btn) => {
      btn.classList.remove("active");
      btn.setAttribute("aria-expanded", "false");
    });
    const frame = document.querySelector(".principle-visual-frame");
    const img = document.getElementById("principle-visual-img");
    if (frame) frame.classList.remove("sensor-view");
    if (img) {
      img.src = PRINCIPLE_DEFAULT_IMG;
      img.alt = PRINCIPLE_DEFAULT_ALT;
    }
  }

  if (except !== "3d" && typeof close3DDetailCallback === "function") {
    close3DDetailCallback();
  }

  if (except !== "accordion") {
    document.querySelectorAll(".accordion-trigger").forEach((btn) => {
      btn.setAttribute("aria-expanded", "false");
      const icon = btn.querySelector(".accordion-icon");
      if (icon) icon.textContent = "+";
      const target = document.getElementById(btn.getAttribute("aria-controls"));
      if (target) target.classList.add("hidden");
    });
  }

  if (except !== "bom") {
    const bomBtn = document.getElementById("btn-toggle-bom");
    const bomWrap = document.getElementById("bom-table-wrapper");
    if (bomBtn && bomWrap && !bomWrap.classList.contains("hidden")) {
      bomWrap.classList.add("hidden");
      bomBtn.setAttribute("aria-expanded", "false");
      bomBtn.textContent = "Afficher la liste des composants";
    }
  }
}

function initGlobalEscapeAndPanelCoordination() {
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    closeAllDetailPanels();
    closeMobileNav();
  });
}

/* ==========================================================================
   MENU MOBILE
   ========================================================================== */
function closeMobileNav() {
  const btn = document.getElementById("btn-mobile-menu");
  const panel = document.getElementById("mobile-nav-panel");
  if (!btn || !panel) return;
  panel.classList.add("hidden");
  btn.setAttribute("aria-expanded", "false");
  btn.textContent = "Menu";
}

function initMobileNav() {
  const btn = document.getElementById("btn-mobile-menu");
  const panel = document.getElementById("mobile-nav-panel");
  if (!btn || !panel) return;

  btn.addEventListener("click", () => {
    const isOpen = !panel.classList.contains("hidden");
    if (isOpen) {
      closeMobileNav();
    } else {
      panel.classList.remove("hidden");
      btn.setAttribute("aria-expanded", "true");
      btn.textContent = "Fermer";
    }
  });

  panel.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", closeMobileNav);
  });
}

/* ==========================================================================
   SCHÉMA INTERACTIF (4 POINTS CLIQUABLES)
   ========================================================================== */
function initDiagramHotspots() {
  const buttons = document.querySelectorAll(".principle-step-btn");
  const panel = document.getElementById("diagram-detail-panel");
  const titleEl = document.getElementById("diagram-detail-title");
  const bodyEl = document.getElementById("diagram-detail-body");
  const frame = document.querySelector(".principle-visual-frame");
  const img = document.getElementById("principle-visual-img");
  if (!buttons.length || !panel) return;

  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = Number(btn.dataset.hotspot);
      const wasActive = btn.classList.contains("active");

      closeAllDetailPanels("diagram");

      if (wasActive) {
        return;
      }

      buttons.forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-expanded", b === btn ? "true" : "false");
      });

      const info = HOTSPOT_DETAILS[idx];
      titleEl.textContent = info.title;
      bodyEl.textContent = info.body;
      if (img) {
        img.src = info.image;
        img.alt = info.alt;
      }
      if (frame) {
        frame.classList.toggle("sensor-view", Boolean(info.sensorView));
      }
      panel.classList.remove("hidden");
    });
  });

  panel.querySelector("[data-close-panel]")?.addEventListener("click", () => {
    closeAllDetailPanels();
  });
}

/* ==========================================================================
   ACCORDÉON ARCHITECTURE (1 SEUL BLOC OUVERT À LA FOIS)
   ========================================================================== */
function initArchitectureAccordion() {
  const triggers = document.querySelectorAll(".accordion-trigger");
  triggers.forEach((btn) => {
    btn.addEventListener("click", () => {
      const isExpanded = btn.getAttribute("aria-expanded") === "true";
      closeAllDetailPanels("accordion");

      triggers.forEach((other) => {
        other.setAttribute("aria-expanded", "false");
        const icon = other.querySelector(".accordion-icon");
        if (icon) icon.textContent = "+";
        const p = document.getElementById(other.getAttribute("aria-controls"));
        if (p) p.classList.add("hidden");
      });

      if (!isExpanded) {
        btn.setAttribute("aria-expanded", "true");
        const icon = btn.querySelector(".accordion-icon");
        if (icon) icon.textContent = "−";
        const target = document.getElementById(btn.getAttribute("aria-controls"));
        if (target) target.classList.remove("hidden");
      }
    });
  });
}

/* ==========================================================================
   VIDÉOS DE SIMULATION & FALLBACKS SANS MESSAGE TECHNIQUE
   ========================================================================== */
function initHeroMediaFallback() {
  const heroVideo = document.getElementById("hero-video");
  const heroSource = heroVideo ? heroVideo.querySelector("source") : null;
  const heroImg = document.getElementById("hero-fallback-img");
  const placeholder = document.getElementById("hero-placeholder");

  if (!heroVideo) return;

  const showImg = () => {
    heroVideo.classList.add("hidden");
    heroImg.classList.remove("hidden");
  };

  heroVideo.addEventListener("error", showImg);
  if (heroSource) heroSource.addEventListener("error", showImg);

  heroImg.addEventListener("error", () => {
    heroImg.classList.add("hidden");
    placeholder?.classList.remove("hidden");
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
  const pitchTab = document.getElementById("tab-pitch-video");
  if (pitchTab && YOUTUBE_VIDEO_ID) {
    pitchTab.classList.remove("hidden");
  }

  const tabs = document.querySelectorAll("#simulation .view-tab");
  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      currentSource = tab.dataset.source;
      tabs.forEach((t) => t.classList.toggle("active", t === tab));
      updateShowcase();
    });
  });
}

function updateShowcase() {
  const seq = SEQUENCES[currentSeq];

  document.getElementById("chap-title").textContent = seq.title;
  document.getElementById("chap-metrics").textContent = seq.metrics;
  document.getElementById("chap-desc").textContent = seq.desc;

  const videoBox = document.getElementById("sim-video-box");
  const imageBox = document.getElementById("sim-image-box");
  const ytBox = document.getElementById("sim-youtube-box");

  videoBox.classList.add("hidden");
  imageBox.classList.add("hidden");
  ytBox.classList.add("hidden");

  if (currentSource === "youtube" && YOUTUBE_VIDEO_ID) {
    ytBox.classList.remove("hidden");
    const container = document.getElementById("yt-container");
    container.innerHTML = `<iframe src="https://www.youtube-nocookie.com/embed/${YOUTUBE_VIDEO_ID}?rel=0" title="Vidéo de présentation Fauche et Faons" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>`;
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

/* ==========================================================================
   MATÉRIEL & BUDGET (TABLEAU REPLIÉ PAR DÉFAUT)
   ========================================================================== */
function initBomSwitcher() {
  const tabs = document.querySelectorAll(".bom-tab");
  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      tabs.forEach((t) => t.classList.toggle("active", t === tab));
      renderBomConfig(tab.dataset.config);
    });
  });

  const toggleBtn = document.getElementById("btn-toggle-bom");
  const wrapper = document.getElementById("bom-table-wrapper");
  if (toggleBtn && wrapper) {
    toggleBtn.addEventListener("click", () => {
      const isHidden = wrapper.classList.contains("hidden");
      closeAllDetailPanels("bom");
      if (isHidden) {
        wrapper.classList.remove("hidden");
        toggleBtn.setAttribute("aria-expanded", "true");
        toggleBtn.textContent = "Masquer la liste des composants";
      } else {
        wrapper.classList.add("hidden");
        toggleBtn.setAttribute("aria-expanded", "false");
        toggleBtn.textContent = "Afficher la liste des composants";
      }
    });
  }

  renderBomConfig("test7");
}

function renderBomConfig(key) {
  const cfg = BOM_CONFIGS[key];
  document.getElementById("bom-autonomy-display").textContent = cfg.autonomy;
  document.getElementById("bom-price-display").textContent = cfg.price;
  document.getElementById("bom-summary-note").textContent = cfg.summaryNote;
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
  const toggleJury = () => {
    const active = document.body.classList.toggle("jury-mode");
    const btnDesk = document.getElementById("btn-jury");
    const btnMob = document.getElementById("btn-jury-mobile");
    if (btnDesk) {
      btnDesk.classList.toggle("active", active);
      btnDesk.setAttribute("aria-pressed", active ? "true" : "false");
    }
    if (btnMob) {
      btnMob.classList.toggle("active", active);
      btnMob.textContent = active ? "Mode présentation (actif)" : "Mode présentation";
    }
    closeMobileNav();
  };

  document.getElementById("btn-jury")?.addEventListener("click", toggleJury);
  document.getElementById("btn-jury-mobile")?.addEventListener("click", toggleJury);
}

/* ==========================================================================
   MOTEUR 3D INTERACTIF (GÉOMÉTRIE ET ALIGNEMENT CONSERVÉS À L'IDENTIQUE)
   ========================================================================== */

const FRAME_Y = 0.1;
const DRONE_GEOMETRY = {
  7: {
    motorX: 0.896, motorZ: 0.784,
    armTop: 0.045,
    deckTop: 0.226,
    bellyY: -0.016,
    motorHalf: 0.07,
    motorAxis: 0.044,
    bellTop: 0.088,
    propHalf: 0.027,
    propHub: [-0.1009, 0.018],
    propSpin: 1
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
  grad.addColorStop(0, "rgba(20, 20, 19, 0.22)");
  grad.addColorStop(0.55, "rgba(20, 20, 19, 0.07)");
  grad.addColorStop(1, "rgba(20, 20, 19, 0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);
  return new THREE.CanvasTexture(c);
}

function initDrone3DViewer() {
  const canvas = document.getElementById("drone-3d-canvas");
  const wrap = document.getElementById("cad-canvas-wrap");
  const tooltip = document.getElementById("cad-hover-tooltip");
  const closeDetailBtn = document.getElementById("btn-3d-close-detail");
  if (!canvas || !wrap) return;

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(wrap.clientWidth, wrap.clientHeight);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();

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

  const keyLight = new THREE.DirectionalLight(0xffffff, 1.35);
  keyLight.position.set(4.5, 7.5, 4.2);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(1024, 1024);
  keyLight.shadow.bias = -0.0005;
  scene.add(keyLight);

  const rimLight = new THREE.DirectionalLight(0xdcebe1, 0.55);
  rimLight.position.set(-4.5, 3.2, -4.0);
  scene.add(rimLight);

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

    load([...models("motor"), "assets/models/motor.glb"], (template) => {
      motorHolders.forEach((holder, i) => {
        const m = motorMounts[i];
        const armHeading = Math.atan2(m.x - m.sx * 0.145, m.z - m.sz * 0.21);
        const motor = orient(template.clone(true), [0, 0, Math.PI / 2], [0, geo.motorHalf, -geo.motorAxis]);
        replaceContent(holder, pivot(motor, armHeading), "propulsion");
      });
    });

    load([...models("propeller"), "assets/models/propeller.glb"], (template) => {
      rotorHolders.forEach((rotor, i) => {
        const [hx, hz] = geo.propHub;
        const blade = pivot(orient(template.clone(true), [0, 0, 0], [-hx, 0, -hz]));
        blade.scale.x = motorMounts[i].dir === geo.propSpin ? 1 : -1;
        replaceContent(rotor, blade, "propulsion");
      });
    });

    // 3. Contrôleur de vol F405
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

    // 4. Raspberry Pi 5
    const piGroup = new THREE.Group();
    piGroup.position.set(0, geo.deckTop + 0.068, 0);
    const piBoard = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.018, 0.56), mats.pcbGreen);
    const cooler = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.055, 0.36), mats.alu);
    cooler.position.set(0, 0.036, -0.02);
    piGroup.add(piBoard, cooler);
    registerPart(DRONE_PARTS[3], piGroup);
    load(["assets/models/raspberry_pi_5.glb"], (model) => {
      replaceContent(piGroup, orient(model, [0, Math.PI / 2, 0]), "pi5");
    });

    // 5. LiDAR 360°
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
    lidarGroup.add(lidarBeamMesh);
    load(["assets/models/rplidar_c1.glb"], (model) => {
      replaceContent(lidarHolder, model, "lidar");
    });

    // 6. Caméra Nadir
    const nadirGroup = new THREE.Group();
    nadirGroup.position.set(0, geo.bellyY - 0.037, 0.42);
    const nadirCamHolder = new THREE.Group();
    const camBoard = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.018, 0.17), mats.pcbDark);
    const lensBarrel = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.048, 0.03, 18), mats.lens);
    lensBarrel.position.y = -0.022;
    nadirCamHolder.add(camBoard, lensBarrel);

    nadirConeMesh = new THREE.Mesh(new THREE.ConeGeometry(0.42, 0.72, 24, 1, true), mats.fovCone);
    nadirConeMesh.position.y = -0.397;
    nadirGroup.add(nadirCamHolder, nadirConeMesh);
    registerPart(DRONE_PARTS[5], nadirGroup);
    load(["assets/models/camera_nadir.glb"], (model) => {
      replaceContent(nadirCamHolder, model, "cam_nadir");
    });

    // 7. Caméra Arrière + GPS M10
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
    load(["assets/models/camera_nadir.glb"], (model) => {
      replaceContent(rearCamHolder, orient(model, [Math.PI / 2 - 0.42, 0, 0]), "cam_rear");
    });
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

  function selectPart(partId, keepOtherPanels = false) {
    selectedPartId = partId;
    const part = DRONE_PARTS.find((p) => p.id === partId);

    if (part && !keepOtherPanels) {
      closeAllDetailPanels("3d");
    }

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
          ? "Modèle complet 10\" — Vue d'ensemble"
          : "Modèle d'essai 7\" — Vue d'ensemble";
      specsEl.textContent =
        cadSize === 10
          ? "Autonomie ~32 min · Batterie 6S2P"
          : "Autonomie ~20 min · Batterie 6S1P";
      descEl.textContent =
        "Cliquez sur un élément directement sur le modèle 3D ou dans la liste ci-contre pour afficher sa fonction et ses caractéristiques.";
      closeDetailBtn?.classList.add("hidden");
      desiredTarget = DEFAULT_TARGET.clone();
      return;
    }

    titleEl.textContent = part.name;
    specsEl.textContent = cadSize === 10 ? part.specs10 : part.specs7;
    descEl.textContent = part.desc;
    closeDetailBtn?.classList.remove("hidden");

    const grp = partGroups[partId];
    if (grp) {
      desiredTarget = grp.position.clone();
      const dir = camera.position.clone().sub(controls.target).normalize();
      desiredCamPos = desiredTarget.clone().addScaledVector(dir, 2.85);
    }
  }

  close3DDetailCallback = () => {
    if (selectedPartId !== null) {
      selectPart(null, true);
    }
  };

  closeDetailBtn?.addEventListener("click", () => {
    selectPart(null, true);
  });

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
      explodeFactor > 0.05 ? `Vue éclatée · ${Math.round(explodeFactor * 100)} %` : "Assemblage complet · 8 composants";
  });

  document.getElementById("btn-3d-explode")?.addEventListener("click", () => {
    assemblyAnimActive = false;
    targetExplode = targetExplode > 0.5 ? 0 : 1;
    document.getElementById("cad-step-badge").textContent =
      targetExplode > 0.5 ? "Vue éclatée · 100 %" : "Assemblage complet · 8 composants";
  });

  document.getElementById("btn-3d-assemble")?.addEventListener("click", () => {
    assemblyAnimActive = true;
    assemblyStepProgress = 0;
    explodeFactor = 1;
    targetExplode = 0;
    selectPart(null, true);
  });

  document.getElementById("btn-3d-reset")?.addEventListener("click", () => {
    desiredCamPos = DEFAULT_CAM_POS.clone();
    desiredTarget = DEFAULT_TARGET.clone();
    selectPart(null, true);
  });

  document.querySelectorAll(".cad-size-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      cadSize = Number(btn.dataset.cadSize);
      document.querySelectorAll(".cad-size-btn").forEach((b) => b.classList.toggle("active", b === btn));
      buildDroneAssembly();
      selectPart(selectedPartId, true);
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
      selectPart(null, true);
    }
  });

  window.addEventListener("resize", () => {
    if (!wrap.clientWidth || !wrap.clientHeight) return;
    camera.aspect = wrap.clientWidth / wrap.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(wrap.clientWidth, wrap.clientHeight);
  });

  buildDroneAssembly();
  selectPart(null, true);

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
        `Montage ${mountedCount}/${DRONE_PARTS.length} · ${DRONE_PARTS[stepIdx].name}`;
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

    if (lidarBeamMesh) {
      lidarBeamMesh.rotation.y += 4.2 * dt;
      lidarBeamMesh.visible = explodeFactor < 0.25;
    }

    if (nadirConeMesh) {
      nadirConeMesh.material.opacity = 0.07 + 0.035 * Math.sin(now * 0.0035);
    }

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
