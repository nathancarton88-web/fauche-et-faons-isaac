/* ==========================================================================
   FAUCHE & FAONS — Contrôleur d'extraits vidéo multi-caméras & comparateur
   ========================================================================== */

// Renseignez l'identifiant de votre vidéo YouTube une fois publiée (ex: "dQw4w9WgXcQ")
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

let currentSeq = 0;
let currentSource = "clip";

document.addEventListener("DOMContentLoaded", () => {
  initHeroMediaFallback();
  initChapterVideoFallback();
  initSequenceControls();
  initViewTabs();
  initBomSwitcher();
  initJuryButton();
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
  const buttons = document.querySelectorAll(".chapter-btn");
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
  const tabs = document.querySelectorAll(".view-tab");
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
