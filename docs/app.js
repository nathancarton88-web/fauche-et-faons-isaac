import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";

/* ==========================================================================
   FAUCHE & FAONS : défilement, mission, menu, matériel, drone 3D
   ========================================================================== */

const YOUTUBE_VIDEO_ID = "";

const media = (n) => ({
  clip: [`assets/chap_0${n}.mp4`, `assets/chap_0${n}_cine.jpg`],
  nadir: [`assets/chap_0${n}_nadir.mp4`, `assets/chap_0${n}_nadir.jpg`],
  rear: [`assets/chap_0${n}_rear.mp4`, `assets/chap_0${n}_rear.jpg`]
});

const STEPS = [
  {
    short: "Décollage",
    title: "Décollage depuis le toit de la cabine",
    text: "Le drone part avant le tracteur et contrôle les premiers mètres devant la barre de coupe.",
    more: "Ce premier passage couvre la zone de 2,2 à 9,5 m devant la faucheuse, qui serait sinon un angle mort au début de chaque bande. La mission est testée dans une prairie générée sous NVIDIA Isaac Sim avec Pegasus Simulator : environ 71 000 touffes d'herbe, 550 arbres et 4 faons cachés.",
    ...media(1)
  },
  {
    short: "Suivi",
    title: "Garder sa place devant le tracteur",
    text: "Une caméra tournée vers l'arrière vise un marqueur collé à l'avant du tracteur.",
    more: "C'est un marqueur ArUco, une sorte de petit QR code. En mesurant sa position dans l'image, le drone se maintient à 6,5 m de haut et 9,5 m devant la barre de fauche, qui fait 8 m de large. Pas besoin de GPS centimétrique.",
    ...media(2)
  },
  {
    short: "Demi-tour",
    title: "Les arbres en bout de parcelle",
    text: "Au demi-tour, près de la lisière, un télémètre laser qui tourne sur lui-même mesure la distance aux branches.",
    more: "Le capteur est un Slamtec RPLiDAR C1. Dans la simulation, il est reproduit par des rayons lancés sur 3 nappes verticales ; le drone corrige sa trajectoire s'il s'approche trop d'un arbre.",
    ...media(3)
  },
  {
    short: "Détection",
    title: "Un faon repéré, l'alarme sonne en cabine",
    text: "La caméra tournée vers le sol repère le faon. Le drone prévient le conducteur par radio.",
    more: "La détection tourne sur le Raspberry Pi 5, à environ 8 images par seconde. Il faut 3 images d'affilée avec un faon pour déclencher l'alerte, ce qui limite les fausses alarmes. La radio LoRa (868 MHz) ne dépend pas du réseau mobile ; en cabine, un écran et un avertisseur de 95 dB.",
    ...media(4)
  },
  {
    short: "Mise à l'abri",
    title: "Le faon mis à l'abri",
    text: "Le tracteur s'arrête. Le drone reste au-dessus du faon, à 4,6 m, pour montrer où il est.",
    more: "L'agriculteur le place dans une caisse ventilée, sans laisser d'odeur humaine sur lui, et le dépose en lisière. Puis la fauche reprend.",
    ...media(5)
  },
  {
    short: "Batterie",
    title: "Changement de batterie sur le toit",
    text: "Quand la batterie est presque vide, le drone se pose sur le tracteur. On change le pack et il repart.",
    more: "Un second marqueur ArUco, sur une plateforme de 72 cm posée sur le toit, guide l'atterrissage. Le pack de rechange attend dans le coffre arrière du tracteur.",
    ...media(6)
  }
];

const BOM_CONFIGS = {
  test7: {
    autonomy: "~20 min",
    price: "~723,10 €",
    footnote:
      "Cette version sert à valider les algorithmes en vol ; le matériel reste réutilisable par d'autres étudiants de Polytech. * Non compté dans le total : avec le Raspberry Pi 5, la version 7 pouces revient à 873 à 923 € TTC. Les prix précédés de « ~ » sont estimés.",
    rows: [
      ["Châssis", "Châssis carbone 7 pouces (type Mark4 7\")", "Structure, réutilisable pour d'autres projets", 1, "26,90 €"],
      ["Propulsion", "4× Moteurs brushless 2806.5 + hélices 7\"", "Porter le drone et ses capteurs", 1, "79,80 €"],
      ["Contrôleur de vol", "Stack GEPRC Taker F405 BLS 60A V2", "Stabiliser le vol, piloter les 4 moteurs", 1, "94,90 €"],
      ["Navigation satellite", "Module GPS Team BlackSheep M10", "Position, retour de sécurité", 1, "16,90 €"],
      ["Batterie (6S1P)", "6× Cellules Li-ion 21700 Molicel P42A 4200 mAh", "Pack 6S1P de 93 Wh, environ 20 min de vol", 6, "36,18 €"],
      ["Charge terrain", "Chargeur ToolkitRC M7 1-6S 15A 300W", "Recharger sur le terrain", 1, "45,90 €"],
      ["Radiocommande", "RadioMaster Pocket + Récepteur ELRS 2,4 GHz", "Reprendre la main en manuel", 1, "99,80 €"],
      ["Télémètre laser 360°", "Slamtec RPLiDAR C1", "Mesurer la distance aux arbres", 1, "81,12 €"],
      ["Caméras embarquées", "2× Module Caméra v3 Raspberry Pi (Sony IMX708 12 MP)", "Une vers le sol, une vers le tracteur", 2, "64,20 €"],
      ["Liaison radio cabine", "2× Heltec WiFi LoRa 32 V3 (868 MHz)", "Envoyer l'alerte du drone à la cabine", 2, "49,90 €"],
      ["Alimentation & alarme", "Régulateur BEC Matek 5V/5A + Buzzer 95 dB", "Alimenter le Pi 5, alarme en cabine", 1, "39,00 €"],
      ["Refroidissement du Pi", "Raspberry Pi Active Cooler", "Garder le Pi 5 sous 80 °C pendant la détection", 1, "~5,50 €"],
      ["Nappes des caméras", "2× Câble caméra Raspberry Pi 5 (22 vers 15 broches, 300 mm)", "Le Pi 5 a des prises plus petites que les nappes livrées avec les caméras", 2, "~6,00 €"],
      ["Montage du pack", "Bande nickel, XT60 mâle, câble silicone 12 AWG, gaine thermo, rondelles isolantes", "Assembler et protéger le pack de cellules", 1, "~15,00 €"],
      ["Câblage", "Câble USB-C court, câble USB-C vers USB-A, fils Dupont", "Alimenter le Pi, relier la radio LoRa et le contrôleur de vol au Pi", 1, "~8,00 €"],
      ["Pièces imprimées", "Filament ASA et TPU (fond de bobine)", "Impression des supports des caméras et pieds", 1, "~2,00 €"],
      ["Visserie et fixations", "Assortiment : vis M2 et M3, serre-câbles, sangle et patin antidérapant de batterie", "Fixer les moteurs, les caméras et la batterie", 1, "~12,00 €"],
      ["Batteries de la radiocommande", "2× Accus Li-ion 18650", "La RadioMaster Pocket est livrée sans accus", 2, "~10,00 €"],
      ["Alimentation du chargeur", "Alimentation 24 V 15 A (ou câble à pinces sur batterie de voiture)", "Le ToolkitRC M7 se branche sur du courant continu, pas sur le secteur", 1, "~30,00 €"],
      ["Calculateur embarqué", "Raspberry Pi 5 (4 Go ou 8 Go) et sa carte microSD", "Faire tourner la détection (déjà à l'école)", 1, "150–200 €*"]
    ]
  },
  long10: {
    autonomy: "~32 min",
    price: "~852,88 €",
    footnote:
      "Le pack 6S2P embarque deux fois plus d'énergie que la version d'essai. * Non compté dans le total : avec le Raspberry Pi 5, la version 10 pouces revient à 1 003 à 1 053 € TTC. Les prix précédés de « ~ » sont estimés.",
    rows: [
      ["Châssis", "Cadre Châssis Mark4 10 pouces (473 mm)", "Structure assez grande pour des hélices 10 pouces", 1, "44,90 €"],
      ["Propulsion", "4× Moteurs RCinpower EX 3115 Plus 900Kv", "Moteurs adaptés aux hélices 10 pouces", 4, "119,60 €"],
      ["Hélices", "Hélices tripales Gemfan 1050 (2 jeux)", "Hélices tripales, 2 jeux", 2, "14,40 €"],
      ["Contrôleur de vol", "Stack GEPRC Taker F405 BLS 60A V2", "Stabiliser le vol, piloter les 4 moteurs", 1, "94,90 €"],
      ["Navigation satellite", "Module GPS M10 avec compas magnétique", "Position et cap (compas intégré)", 1, "33,90 €"],
      ["Batterie (6S2P)", "12× Cellules Li-ion 21700 Molicel P42A 4200 mAh", "Pack 6S2P de 186 Wh, environ 32 min de vol", 12, "72,36 €"],
      ["Charge terrain", "Chargeur ToolkitRC M7 1-6S 15A 300W", "Recharger sur le terrain", 1, "45,90 €"],
      ["Radiocommande", "RadioMaster Pocket + Récepteur ELRS 2,4 GHz", "Reprendre la main en manuel", 1, "99,80 €"],
      ["Télémètre laser 360°", "Slamtec RPLiDAR C1", "Mesurer la distance aux arbres", 1, "81,12 €"],
      ["Caméras embarquées", "2× Module Caméra v3 Raspberry Pi (Sony IMX708 12 MP)", "Une vers le sol, une vers le tracteur", 2, "64,20 €"],
      ["Liaison radio cabine", "2× Heltec WiFi LoRa 32 V3 (868 MHz)", "Envoyer l'alerte du drone à la cabine", 2, "49,90 €"],
      ["Alimentation & alarme", "Régulateur BEC Matek 5V/5A + Buzzer 95 dB", "Alimenter le Pi 5, alarme en cabine", 1, "43,40 €"],
      ["Refroidissement du Pi", "Raspberry Pi Active Cooler", "Garder le Pi 5 sous 80 °C pendant la détection", 1, "~5,50 €"],
      ["Nappes des caméras", "2× Câble caméra Raspberry Pi 5 (22 vers 15 broches, 300 mm)", "Le Pi 5 a des prises plus petites que les nappes livrées avec les caméras", 2, "~6,00 €"],
      ["Montage du pack", "Bande nickel, XT60 mâle, câble silicone 12 AWG, gaine thermo, rondelles isolantes", "Assembler et protéger le pack de cellules", 1, "~15,00 €"],
      ["Câblage", "Câble USB-C court, câble USB-C vers USB-A, fils Dupont", "Alimenter le Pi, relier la radio LoRa et le contrôleur de vol au Pi", 1, "~8,00 €"],
      ["Pièces imprimées", "Filament ASA et TPU (fond de bobine)", "Impression des supports des caméras, plateau LoRa, mât GPS, jambes et patins (~35 g d'ASA, 3 g de TPU)", 1, "~2,00 €"],
      ["Visserie et fixations", "Assortiment : vis M3 × 14 des jambes, M2 des caméras, M2,5 du mât GPS, serre-câbles, sangle et patin antidérapant de batterie", "Fixer les moteurs, les caméras et la batterie", 1, "~12,00 €"],
      ["Batteries de la radiocommande", "2× Accus Li-ion 18650", "La RadioMaster Pocket est livrée sans accus", 2, "~10,00 €"],
      ["Alimentation du chargeur", "Alimentation 24 V 15 A (ou câble à pinces sur batterie de voiture)", "Le ToolkitRC M7 se branche sur du courant continu, pas sur le secteur", 1, "~30,00 €"],
      ["Calculateur embarqué", "Raspberry Pi 5 (4 Go ou 8 Go) et sa carte microSD", "Faire tourner la détection (déjà à l'école)", 1, "150–200 €*"]
    ]
  }
};

// version fermée : la liste du 10 pouces, plus la coque imprimée et son petit matériel (« ~ » : prix estimé)
BOM_CONFIGS.ferme10 = {
  autonomy: "~25 min",
  price: "~979 €",
  footnote:
    "La version fermée reprend la liste du 10 pouces et ajoute l'impression, la coque et son petit matériel. Les prix précédés de « ~ » sont estimés. Elle pèse environ 400 g de plus, d'où une autonomie d'environ 25 min (bilan détaillé : calculs/bilan_masse_thermique.md dans le dépôt). * Non compté dans le total : avec le Raspberry Pi 5, la version fermée revient à 1 129 à 1 179 € TTC.",
  rows: [
    ...BOM_CONFIGS.long10.rows.filter((r) => !["Calculateur embarqué", "Pièces imprimées", "Visserie et fixations"].includes(r[0])),
    ["Impression 3D", "Filament ASA 1 kg (Polymaker) + TPU 95A 1 kg (Elegoo)", "Coque, cassette, supports et jambes : environ 290 g d'ASA et 20 g de TPU, plus les supports d'impression", 2, "42,94 €"],
    ["Prise de la cassette", "Molex EXTreme PowerEdge 45911-0001", "Branche la batterie toute seule (2 × 40 A + 8 signaux)", 1, "~8,00 €"],
    ["Languette de la cassette", "Circuit imprimé 1,6 mm à doigts dorés (5 ex., JLCPCB)", "Contacts de la cassette dans la prise", 1, "~20,00 €"],
    ["Port de charge", "XT60E-F + JST-XH 7 broches + bouchons silicone", "Charger la cassette hors du drone", 1, "~5,00 €"],
    ["Hublots", "Plaque de polycarbonate 2 mm (chute) + joint silicone", "Fenêtres des deux caméras", 1, "~10,00 €"],
    ["Presse-étoupe", "RS PRO M12 nylon IP68 (lot de 5)", "Passage étanche du câble du LiDAR", 1, "6,04 €"],
    ["Inserts", "Inserts laiton M3 CNC Kitchen (lot de 100)", "Filetages durables dans les pièces imprimées", 1, "~10,50 €"],
    ["Visserie", "Vis inox M2, M2,5 et M3 (assortiment, dont M3 fraisées et M3 × 14 pour les jambes), serre-câbles", "Coque, rails, supports, caméras, jambes", 1, "~15,00 €"],
    ["Radiateur", "Dissipateur alu ~61 × 64 mm à ailettes de 18 mm (rebords latéraux pour les vis), bloc d'alu, pad thermique souple 1,5 mm", "Sortir la chaleur du Pi sans ouvrir la coque", 1, "~15,00 €"],
    ["Verrou de cassette", "Ressort de compression Ø 5 × 10 mm + 2 vis M2", "Le loquet qui retient la cassette", 1, "~3,00 €"],
    ["Fixation de la radio", "Adhésif 3M VHB + 2 barrettes femelles 1 × 18 au pas de 2,54", "Plateau de la radio LoRa", 1, "~5,00 €"],
    ["Calculateur embarqué", "Raspberry Pi 5 (4 Go ou 8 Go) et sa carte microSD", "Faire tourner la détection (déjà à l'école)", 1, "150–200 €*"]
  ]
};
// chaque ligne mène à sa pièce dans la maquette 3D
const BOM_PIECES = {
  "Châssis": "frame", "Propulsion": "propulsion", "Hélices": "propulsion", "Contrôleur de vol": "stack",
  "Navigation satellite": "gps", "Batterie (6S1P)": "battery", "Batterie (6S2P)": "battery", "Radiocommande": "radio",
  "Télémètre laser 360°": "lidar", "Caméras embarquées": "cam_nadir", "Liaison radio cabine": "lora",
  "Alimentation & alarme": "bec", "Calculateur embarqué": "pi5", "Impression 3D": "coque", "Prise de la cassette": "fond",
  "Languette de la cassette": "battery", "Port de charge": "battery", "Hublots": "coque", "Presse-étoupe": "coque",
  "Inserts": "fond", "Visserie": "fond", "Refroidissement du Pi": "pi5", "Nappes des caméras": "cam_nadir",
  "Montage du pack": "battery", "Pièces imprimées": "legs", "Visserie et fixations": "legs", "Batteries de la radiocommande": "radio", "Radiateur": "coque", "Verrou de cassette": "battery", "Fixation de la radio": "lora"
};

// à changer quand un fichier .glb est mis à jour, sinon le navigateur garde l'ancien
const MODELES_V = "2026-12-18d";

const DRONE_PARTS = [
  {
    id: "frame",
    name: "Châssis carbone",
    specs7: "Mark4 7 pouces, bras de 5 mm",
    specs10: "Mark4 10 pouces (473 mm), bras de 6 mm",
    desc: "Deux plaques et quatre bras en fibre de carbone. Toutes les autres pièces s'y fixent, et l'électronique est protégée entre les plaques.",
    explodeOffset: [0, 0, 0]
  },
  {
    id: "propulsion",
    name: "Moteurs et hélices (×4)",
    specs7: "4 moteurs 2806.5, hélices 7 pouces",
    specs10: "4 moteurs 3115, hélices 10 pouces",
    desc: "Un moteur brushless au bout de chaque bras. Les hélices voisines tournent en sens inverse, sinon le drone pivoterait sur lui-même.",
    explodeOffset: [0, 0.38, 0]
  },
  {
    id: "stack",
    name: "Contrôleur de vol",
    specs7: "Carte F405 et variateur 4-en-1 60 A",
    specs10: "Carte F405 et variateur 4-en-1 60 A",
    desc: "Deux cartes empilées au centre : le contrôleur de vol garde le drone stable, le variateur alimente les moteurs. Le contrôleur suit les consignes de déplacement envoyées par le Raspberry Pi.",
    explodeOffset: [0, 0.55, 0]
  },
  {
    id: "pi5",
    name: "Calculateur embarqué (Raspberry Pi 5)",
    specs7: "4 cœurs, refroidissement actif",
    specs10: "4 cœurs, refroidissement actif",
    desc: "Il reçoit les images des deux caméras : il cherche les faons dans celles du sol et le marqueur du tracteur dans celles de l'arrière.",
    explodeOffset: [0, 1.15, 0]
  },
  {
    id: "lidar",
    name: "Télémètre laser 360°",
    specs7: "Slamtec RPLiDAR C1, portée 12 m",
    specs10: "Slamtec RPLiDAR C1, portée 12 m",
    desc: "Monté tout en haut pour que rien ne lui cache l'horizon. Il tourne sur lui-même et mesure la distance aux arbres autour du drone.",
    explodeOffset: [0, 1.85, 0]
  },
  {
    id: "cam_nadir",
    name: "Caméra orientée vers le sol",
    specs7: "Sony IMX708, 12 mégapixels",
    specs10: "Sony IMX708, 12 mégapixels",
    desc: "Fixée sous l'avant du drone, elle regarde droit vers le sol et couvre la bande de 8 m que la barre va faucher.",
    explodeOffset: [0, -0.85, 0.35]
  },
  {
    id: "cam_rear",
    name: "Caméra arrière",
    specs7: "Sony IMX708, inclinée de 24°",
    specs10: "Sony IMX708, inclinée de 24°",
    desc: "Elle vise le marqueur fixé à l'avant du tracteur, ce qui permet au drone de garder sa place devant lui.",
    explodeOffset: [0, 0.25, -0.9]
  },
  {
    id: "gps",
    name: "Module GPS",
    specs7: "GPS M10, multi-constellation",
    specs10: "GPS M10, multi-constellation",
    desc: "Monté sur un mât, loin des câbles de puissance qui brouillent la réception. Il donne la position absolue du drone et sert au retour de sécurité.",
    explodeOffset: [0, 0.95, -0.45]
  },
  {
    id: "elrs",
    name: "Récepteur de radiocommande",
    specs7: "ExpressLRS 2,4 GHz, deux antennes",
    specs10: "ExpressLRS 2,4 GHz, deux antennes",
    desc: "Il reçoit les ordres de la radiocommande : un pilote peut reprendre la main à tout moment. Ses antennes sortent à l'arrière, hors du carbone qui bloque les ondes.",
    explodeOffset: [0.75, 0.35, -0.55]
  },
  {
    id: "bec",
    name: "Convertisseur 5 V",
    specs7: "Matek BEC12S-PRO, 5,2 V, 5 A continus",
    specs10: "Matek BEC12S-PRO, 5,2 V, 5 A continus",
    desc: "Il abaisse la tension de la batterie (jusqu'à 25,2 V) à 5,2 V pour le Raspberry Pi, sur une alimentation séparée de celle des moteurs.",
    explodeOffset: [-0.7, 0.2, -0.35]
  },
  {
    id: "battery",
    name: "Batterie Li-ion",
    specs7: "6S1P Molicel P42A, 4 200 mAh, environ 20 min",
    specs10: "6S2P Molicel P42A, 8 400 mAh, environ 32 min",
    desc: "Sanglée sous le châssis, près du centre de gravité, et branchée par sa prise XT60. Sur la version fermée, elle est dans une cassette imprimée qui glisse sur deux rails sous la coque : en fin de course, une languette de circuit imprimé entre dans la prise Molex du menton, et le loquet à ressort de la cassette passe la gâche de la coque avec un clic. Pour la sortir, on appuie sur le bouton arrière. Pour la charger, on la sort et on branche un chargeur Li-ion 6S classique sur le port arrière (XT60 et prise d'équilibrage), protégé par des bouchons en silicone.",
    explodeOffset: [0, -0.7, 0]
  },
  {
    id: "radio",
    name: "Radiocommande du pilote",
    specs7: "RadioMaster Pocket, ExpressLRS 2,4 GHz",
    specs10: "RadioMaster Pocket, ExpressLRS 2,4 GHz",
    desc: "Elle reste au sol ou dans la cabine. Le vol est automatique, mais le pilote de sécurité peut reprendre la main à tout moment : ses ordres arrivent au récepteur RP3 du drone.",
    explodeOffset: [0, 0, 0]
  },
  {
    id: "lora",
    name: "Radio LoRa vers la cabine",
    specs7: "Heltec WiFi LoRa 32, 868 MHz, antenne ressort",
    specs10: "Heltec WiFi LoRa 32, 868 MHz, antenne ressort",
    desc: "Quand un faon est repéré, il envoie l'alerte au module jumeau installé dans la cabine. La carte est tenue dans un support imprimé à l'arrière ; l'antenne est verticale, comme celle de la cabine, ce qui donne la meilleure portée.",
    explodeOffset: [-0.3, 0.6, -0.8]
  },
  {
    id: "legs",
    name: "Pieds d'atterrissage",
    specs7: "4 pieds imprimés en TPU, sous les moteurs",
    specs10: "4 jambes en ASA vissées avec les moteurs, patins en TPU",
    desc: "La batterie pend sous le châssis : sans pieds, le drone se poserait dessus. Sur le 10 pouces, chaque jambe est tenue par les quatre vis de son moteur, et un patin en TPU emboîté au bout amortit les atterrissages sur le toit du tracteur.",
    explodeOffset: [0, -0.45, 0]
  },
  {
    id: "fond",
    name: "Fond de coque",
    specs7: "",
    specs10: "ASA noir imprimé : fond, menton, rails, passe-bras en TPU",
    desc: "La moitié basse de la coque, coupée à mi-hauteur des bras : on pose le châssis dedans, les bras dans leurs encoches garnies de passe-bras en TPU, puis on visse le capot par-dessous (6 vis M3 dans des inserts). Sous le fond : le menton qui porte la prise de la cassette et le hublot de la caméra sol, et les deux rails de la cassette.",
    explodeOffset: [0, -0.35, 0]
  },
  {
    id: "coque",
    name: "Coque fermée",
    specs7: "",
    specs10: "ASA mat imprimé, parois de 1,6 mm : environ 400 g de plus, autonomie estimée à 25 min au lieu de 32",
    desc: "Elle ferme toute l'électronique contre la poussière, la paille, la rosée et les averses ; ce n'est pas un drone étanche à l'immersion. Seuls les bras sortent, par des passe-bras en TPU ; le seul câble qui traverse, celui du LiDAR (IP54) posé sur le toit, passe par un presse-étoupe. Les antennes radio restent à l'intérieur : le plastique laisse passer les ondes. Les caméras regardent à travers des vitres. Le Raspberry Pi évacue sa chaleur par un bloc d'alu relié au radiateur du toit : avec des ailettes de 18 mm, il reste vers 62 °C en vol, en plein soleil à 30 °C. La batterie est dans une cassette qui se branche toute seule en glissant et se verrouille d'un clic.",
    explodeOffset: [0, 1.6, 0]
  }
];

const $ = (id) => document.getElementById(id);
const clamp = (v) => Math.max(0, Math.min(1, v));
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

document.addEventListener("DOMContentLoaded", () => {
  initMenu();
  initPitch();
  const mission = initMission();
  initBudget();
  initScroll(mission);
  initPresentation();
  initDrone3DViewer();
});

function initMenu() {
  const drawer = $("drawer");
  const links = [...drawer.querySelectorAll(".drawer-nav a")];
  $("btn-menu").addEventListener("click", () => {
    const current = links.filter((a) => document.querySelector(a.hash).getBoundingClientRect().top <= 10).pop();
    links.forEach((a) => a.setAttribute("aria-current", String(a === current)));
    drawer.showModal();
  });
  $("btn-menu-close").addEventListener("click", () => drawer.close());
  drawer.addEventListener("click", (e) => {
    if (e.target === drawer || e.target.closest("a")) drawer.close();
  });
}

function initPitch() {
  if (!YOUTUBE_VIDEO_ID) return;
  const dialog = $("pitch");
  $("btn-pitch").classList.remove("hidden");
  $("btn-pitch").addEventListener("click", () => {
    $("yt-container").innerHTML = `<iframe src="https://www.youtube-nocookie.com/embed/${YOUTUBE_VIDEO_ID}?rel=0" title="Vidéo de présentation" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen></iframe>`;
    dialog.showModal();
  });
  $("btn-pitch-close").addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => { $("yt-container").innerHTML = ""; });
}

/* ---------- La mission ---------- */
function initMission() {
  const stage = $("mission-stage");
  const pin = stage.parentElement;
  const layers = [...stage.querySelectorAll("video")];
  const rail = $("rail");
  const moreBtn = $("step-more-btn");
  const views = [...document.querySelectorAll(".view-switch [data-source]")];
  let step = -1;
  let source = "clip";
  let front = 0;
  let visible = false;
  let paused = reducedMotion;

  rail.innerHTML = STEPS.map((s) => `<li><button type="button" aria-label="${s.short}"><i></i><span>${s.short}</span></button></li>`).join("");
  const dots = [...rail.querySelectorAll("button")];

  const sync = () => {
    layers.forEach((v, i) => {
      if (i === front && visible && !paused) v.play().catch(() => {});
      else v.pause();
    });
  };

  const show = () => {
    const [src, poster] = STEPS[step][source];
    const current = layers[front];
    pin.classList.toggle("sensor", source !== "clip");
    if (current.getAttribute("src") === src) return;

    const first = !current.getAttribute("src");
    const next = first ? current : layers[1 - front];
    next.poster = poster;
    next.src = src;
    next.load();

    if (!first) {
      layers.forEach((v) => v.classList.remove("is-on", "is-under", "wipe"));
      current.classList.add("is-under");
      current.pause();
      void next.offsetWidth;
      next.classList.add("is-on", "wipe");
      front = 1 - front;
    }
    sync();
  };

  layers[0].addEventListener("animationend", () => layers[1].classList.remove("is-under"));
  layers[1].addEventListener("animationend", () => layers[0].classList.remove("is-under"));

  const setStep = (i) => {
    if (i === step) return;
    step = i;
    const s = STEPS[i];
    $("step-title").textContent = s.title;
    $("step-text").textContent = s.text;
    $("step-more").textContent = s.more;
    $("step-more").classList.add("hidden");
    pin.classList.remove("more-open");
    moreBtn.setAttribute("aria-expanded", "false");
    moreBtn.textContent = "Détails";
    dots.forEach((d, k) => d.setAttribute("aria-current", k === i ? "step" : "false"));
    show();
  };

  moreBtn.addEventListener("click", () => {
    const open = $("step-more").classList.toggle("hidden") === false;
    pin.classList.toggle("more-open", open);
    moreBtn.setAttribute("aria-expanded", String(open));
    moreBtn.textContent = open ? "Masquer les détails" : "Détails";
  });

  views.forEach((btn) => {
    btn.addEventListener("click", () => {
      source = btn.dataset.source;
      views.forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-pressed", String(b === btn));
      });
      show();
    });
  });

  const pauseBtn = $("btn-pause");
  const labelPause = () => {
    pauseBtn.textContent = paused ? "Lecture" : "Pause";
    pauseBtn.setAttribute("aria-pressed", String(paused));
  };
  pauseBtn.addEventListener("click", () => {
    paused = !paused;
    labelPause();
    sync();
  });
  labelPause();

  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    sync();
  }).observe(pin.parentElement);

  setStep(0);

  return {
    dots,
    progress(p) {
      const x = p * STEPS.length;
      setStep(Math.min(STEPS.length - 1, Math.floor(x)));
      dots.forEach((d, k) => d.style.setProperty("--fill", clamp(x - k).toFixed(3)));
    }
  };
}

/* ---------- Arrêt du tracteur ---------- */
function initBraking() {
  const PX_PER_M = (900 - 180) / 9.5; // de l'avant de la barre (x = 180) au faon
  const STOPS = [1.4, 4.7, 6.4];
  const LABELS = ["L'alerte radio part", "Le conducteur réagit", "Le tracteur freine", "Arrêté avant le faon"];
  const ticks = document.querySelector(".trk-ticks");
  ticks.innerHTML = [0, 2, 4, 6, 8]
    .map((m) => `<line x1="${180 + m * PX_PER_M}" y1="152" x2="${180 + m * PX_PER_M}" y2="164"/><text x="${180 + m * PX_PER_M}" y="184" text-anchor="middle">${m} m</text>`)
    .join("");
  const phases = [...$("phases").children];

  return (p) => {
    const travel = clamp((p - 0.08) / 0.72) * 6.4;
    const stopped = travel >= 6.39;
    const phase = stopped ? 3 : STOPS.findIndex((s) => travel < s);
    const index = phase === -1 ? 2 : phase;
    $("trk-tractor").setAttribute("transform", `translate(${(travel * PX_PER_M).toFixed(1)} 0)`);
    $("odo").textContent = `${travel.toFixed(1).replace(".", ",")} m`;
    $("odo-label").textContent = LABELS[index];
    phases.forEach((li, k) => li.classList.toggle("lit", k <= index));
    $("trk-margin").classList.toggle("lit", stopped);
  };
}

/* ---------- Défilement ---------- */
function initScroll(mission) {
  const scenes = [...document.querySelectorAll(".scene")];
  const braking = initBraking();

  let queued = false;
  const update = () => {
    queued = false;
    const rects = scenes.map((s) => s.getBoundingClientRect());

    scenes.forEach((scene, i) => {
      const rect = rects[i];
      const pin = scene.querySelector(".pin");
      if (!pin) return;

      // Avancement dans la scène, avant qu'elle soit recouverte
      const p = clamp(-rect.top / Math.max(1, rect.height - 2 * pin.offsetHeight));
      if (scene.classList.contains("mission")) mission.progress(Math.min(0.999, p));
      if (scene.classList.contains("braking")) braking(p);
      if (scene.classList.contains("drone")) document.dispatchEvent(new CustomEvent("drone:progress", { detail: p }));
    });
  };

  const queue = () => {
    if (!queued) {
      queued = true;
      requestAnimationFrame(update);
    }
  };
  window.addEventListener("scroll", queue, { passive: true });
  window.addEventListener("resize", queue);

  mission.dots.forEach((dot, k) => {
    dot.addEventListener("click", () => window.scrollTo({ top: stopAt($("mission"), (k + 0.15) / STEPS.length) }));
  });

  update();
}

// Position de défilement correspondant à un avancement donné dans une scène
function stopAt(scene, p) {
  const pin = scene.querySelector(".pin");
  const top = scene.getBoundingClientRect().top + window.scrollY;
  return pin ? top + p * (scene.offsetHeight - 2 * pin.offsetHeight) : top;
}

/* ---------- Mode présentation : plein écran et flèches ---------- */
function initPresentation() {
  const btn = $("btn-present");
  let active = false;

  const set = (on) => {
    active = on;
    btn.setAttribute("aria-pressed", String(on));
    btn.textContent = on ? "Quitter la présentation" : "Mode présentation";
  };

  btn.addEventListener("click", () => {
    set(!active);
    $("drawer").close();
    if (active) document.documentElement.requestFullscreen?.().catch(() => {});
    else if (document.fullscreenElement) document.exitFullscreen();
  });
  document.addEventListener("fullscreenchange", () => {
    if (!document.fullscreenElement) set(false);
  });

  document.addEventListener("keydown", (e) => {
    if (!active) return;
    const dir = ["ArrowRight", "PageDown", " "].includes(e.key) ? 1 : ["ArrowLeft", "PageUp"].includes(e.key) ? -1 : 0;
    if (!dir) return;
    e.preventDefault();
    const stops = [
      stopAt($("accueil"), 0),
      stopAt(document.querySelector(".statement"), 0),
      ...STEPS.map((_, k) => stopAt($("mission"), (k + 0.15) / STEPS.length)),
      stopAt($("detecteur"), 0),
      stopAt($("arret"), 0.92),
      stopAt($("drone"), 0),
      stopAt($("drone"), 0.85),
      stopAt($("materiel"), 0),
      stopAt($("equipe"), 0)
    ];
    const y = window.scrollY;
    const target = dir > 0 ? stops.find((s) => s > y + 4) : [...stops].reverse().find((s) => s < y - 4);
    if (target !== undefined) window.scrollTo({ top: target });
  });
}

/* ---------- Matériel ---------- */
function initBudget() {
  const offers = [...document.querySelectorAll(".offer")];
  const toggle = $("btn-toggle-bom");

  const render = (key) => {
    const cfg = BOM_CONFIGS[key];
    $("bom-footnote").textContent = cfg.footnote;
    $("bom-body").innerHTML = cfg.rows
      .map(([cat, ref, role, qty, price]) => {
        const piece = BOM_PIECES[cat];
        const voir = piece ? `<button type="button" class="bom-voir" data-piece="${piece}">Voir en 3D</button>` : "";
        return `<tr><td>${cat}${voir}</td><td><strong>${ref}</strong></td><td>${role}</td><td class="right">${qty}</td><td class="right">${price}</td></tr>`;
      })
      .join("");
    $("bom-body").querySelectorAll(".bom-voir").forEach((b) => b.addEventListener("click", () => {
      document.dispatchEvent(new CustomEvent("drone:voir", { detail: { piece: b.dataset.piece, version: key } }));
    }));
  };

  offers.forEach((btn) => {
    btn.addEventListener("click", () => {
      offers.forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-pressed", String(b === btn));
      });
      render(btn.dataset.config);
    });
  });

  toggle.addEventListener("click", () => {
    const open = $("bom-wrap").classList.toggle("hidden") === false;
    toggle.setAttribute("aria-expanded", String(open));
    toggle.textContent = open ? "Masquer la liste des pièces" : "Voir la liste des pièces";
  });

  render("test7");
}

/* ==========================================================================
   MOTEUR 3D INTERACTIF (GÉOMÉTRIE ET ALIGNEMENT CONSERVÉS À L'IDENTIQUE)
   ========================================================================== */

const FRAME_Y = 0.1;
// gâche du verrou de cassette : 2 vis M2 sous la queue de la coque (pieces_imprimables.py : GACHE_VIS)
const GACHE_VIS = [[-0.033, -0.797], [0.033, -0.797]];
// vis du radiateur du toit, dans des inserts (pieces_imprimables.py : RAD_VIS)
const RAD_VIS = [[-0.181, -0.17], [-0.181, 0.17], [0.181, -0.17], [0.181, 0.17]];
// trous de fixation du Camera Module 3 dans le repère de la caméra (relevés sur le modèle : 21 x 12,7 mm, côté objectif)
const TROUS_CAM = [[-0.069, -0.018], [0.069, -0.018], [-0.069, 0.066], [0.069, 0.066]];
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
  const card = document.getElementById("part-card");
  if (!canvas || !wrap) return;

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(wrap.clientWidth, wrap.clientHeight);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.localClippingEnabled = true; // vue en coupe
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();

  const pmremGenerator = new THREE.PMREMGenerator(renderer);
  const envTex = pmremGenerator.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environment = envTex;
  scene.environmentIntensity = 0.72;

  const camera = new THREE.PerspectiveCamera(36, wrap.clientWidth / wrap.clientHeight, 0.1, 50);
  const BASE_DISTANCE = 5.2;
  const DEFAULT_CAM_POS = new THREE.Vector3(3.35, 2.25, 3.55);
  const DEFAULT_TARGET = new THREE.Vector3(0, 0.18, 0);
  camera.position.copy(DEFAULT_CAM_POS);

  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.06;
  controls.minDistance = 1.65;
  controls.maxDistance = 30;
  controls.enableZoom = false;
  controls.enablePan = false;
  canvas.style.touchAction = "pan-y";
  controls.target.copy(DEFAULT_TARGET);


  const keyLight = new THREE.DirectionalLight(0xffffff, 1.35);
  keyLight.position.set(4.5, 7.5, 4.2);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(2048, 2048);
  keyLight.shadow.bias = -0.0003;
  keyLight.shadow.normalBias = 0.015;
  Object.assign(keyLight.shadow.camera, { left: -2.6, right: 2.6, top: 2.6, bottom: -2.6, near: 1, far: 20 });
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
  // ombre portée du drone sur le sol, en plus de l'ombre de contact
  const solOmbre = new THREE.Mesh(new THREE.PlaneGeometry(8, 8), new THREE.ShadowMaterial({ opacity: 0.13 }));
  solOmbre.rotation.x = -Math.PI / 2;
  solOmbre.position.y = -0.849;
  solOmbre.receiveShadow = true;
  scene.add(solOmbre);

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
    printed: new THREE.MeshStandardMaterial({ color: 0x3b3e43, roughness: 0.82, metalness: 0.0 }), // PETG gris anthracite mat
    shell: new THREE.MeshPhysicalMaterial({ color: 0x5a5e64, roughness: 0.42, metalness: 0.05, clearcoat: 0.35, clearcoatRoughness: 0.4, side: THREE.DoubleSide }),
    shellDark: new THREE.MeshPhysicalMaterial({ color: 0x1c1e21, roughness: 0.25, metalness: 0.1, clearcoat: 0.8, clearcoatRoughness: 0.15, side: THREE.DoubleSide }),
    window: new THREE.MeshPhysicalMaterial({ color: 0xcfe3ee, roughness: 0.05, transmission: 0.9, transparent: true, opacity: 0.35, depthWrite: false }),
    guideLine: new THREE.LineDashedMaterial({ color: 0x1e5631, dashSize: 0.06, gapSize: 0.04, transparent: true, opacity: 0.5 })
  };

  let cadSize = 7;
  let etanche = false; // version 10 pouces avec coque anti-pluie
  let shellSeeThrough = false; // coque opaque par défaut, translucide sur demande
  let shellBlack = false;      // blanc mat par défaut, noir mat sur demande
  let shellMats = [];
  let shellColorMats = [];
  const SHELL_WHITE = 0xe2e2de, SHELL_BLACK = 0x2a2b2e;
  function applyShellView(m) {
    m.transparent = shellSeeThrough;
    m.opacity = shellSeeThrough ? 0.3 : 1;
    m.depthWrite = !shellSeeThrough;
    m.needsUpdate = true;
  }
  let explodeFactor = 0;
  let targetExplode = 0;
  let selectedPartId = null;
  let hoveredPartId = null;
  let assemblyAnimActive = false;
  // retrait de la batterie : 0 = en place, 1 = sortie
  let batterySwap = 0;
  let batterySwapTarget = 0;
  function batterySwapOffset(p) {
    // elle recule d'abord (la prise se débranche, elle quitte les rails ou les sangles), puis descend
    const recul = etanche ? 0.4 : 0.95;
    const a = Math.min(1, p / 0.55), b = Math.max(0, (p - 0.55) / 0.45);
    const e = (t) => t * t * (3 - 2 * t);
    return new THREE.Vector3(0, -0.45 * e(b), -recul * e(a));
  }

  const droneRoot = new THREE.Group();
  scene.add(droneRoot);

  const partGroups = {};
  let cablesGroup = null;
  let strapRef = null;
  let verrouCassette = null; // loquet de la cassette : il s'enfonce quand on la retire ou qu'on la remet
  let etapesMontage = [];
  let constructeurEtapes = () => [];
  const propellers = [];
  const guideLines = [];
  const selectableMeshes = [];
  const gltfLoader = new GLTFLoader();
  gltfLoader.setMeshoptDecoder(MeshoptDecoder); // modèles quantifiés et compressés (outils/compresser_modeles.mjs)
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
      `${first}?v=${MODELES_V}`, // change à chaque mise à jour des modèles : évite l'ancien fichier en cache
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
    Object.keys(partGroups).forEach((k) => delete partGroups[k]); // sinon le fond et le capot restent listés en 7 pouces
    strapRef = null;
    verrouCassette = null;
    etapesMontage = [];
    constructeurEtapes = () => [];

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

    const V = (x, y, z) => new THREE.Vector3(x, y, z);
    // sous-pièces que le montage pose une par une (et que la vue isolée sait cadrer)
    const pieces = {};
    const nommer = (obj, nom) => { obj.userData.nomPiece = nom; return obj; };
    // supports imprimés du châssis 10 pouces : GLB à sa place sur le site, ramené dans le repère du groupe
    const surSite = (nom, grp, mat, part, titre, fallback) => {
      const h = new THREE.Group();
      h.position.copy(grp.position).negate();
      if (titre) nommer(h, titre);
      grp.add(h);
      load([`assets/models/${nom}.glb`], (m) => {
        if (fallback) fallback.visible = false;
        h.add(m);
        m.traverse((o) => { if (o.isMesh) o.material = mat; });
        attachInteractiveMeshes(grp, part);
      });
      return h;
    };
    const C10 = cadSize === 10;
    shellMats = [];
    shellColorMats = [];
    // chaque pièce a ses propres matériaux, pour que la surbrillance ne déborde pas sur les autres
    const printedMat = () => mats.printed.clone();
    const shellMat = (base = mats.shell) => {
      const m = base.clone();
      m.userData.coque = true;
      shellMats.push(m);
      applyShellView(m);
      return m;
    };
    // Coque anguleuse façon DJI Mini : section octogonale (fond et dessus chanfreinés),
    // interpolée en ligne droite entre quelques stations le long de z -> facettes nettes.
    const sect = (k) => {
      const ct = k.ct ?? 0.05, cb = k.cb ?? 0.035, ys = k.T - (k.uh ?? 0.1);
      return [[k.W - cb, k.B], [k.W, k.B + cb], [k.W, ys], [k.W - ct, k.T], [-(k.W - ct), k.T], [-k.W, ys], [-k.W, k.B + cb], [-(k.W - cb), k.B]];
    };
    // Paramètres de section interpolés en douceur entre les stations (Hermite monotone : pas de dépassement)
    const pchipCache = new WeakMap();
    const keyAt = (keys, z) => {
      let c = pchipCache.get(keys);
      if (!c) {
        c = {};
        const zs = keys.map((k) => k.z);
        ["W", "T", "B", "ct", "cb", "uh"].forEach((n) => {
          if (keys[0][n] === undefined) return;
          const v = keys.map((k) => k[n]);
          const d = [];
          for (let i = 0; i < v.length - 1; i++) d.push((v[i + 1] - v[i]) / (zs[i + 1] - zs[i]));
          const m = v.map((_, i) => {
            if (i === 0) return d[0];
            if (i === v.length - 1) return d[d.length - 1];
            return d[i - 1] * d[i] <= 0 ? 0 : (2 * d[i - 1] * d[i]) / (d[i - 1] + d[i]);
          });
          c[n] = { v, m };
        });
        c.zs = zs;
        pchipCache.set(keys, c);
      }
      const zs = c.zs;
      const zc = Math.min(zs[zs.length - 1], Math.max(zs[0], z));
      let i = 0;
      while (i < zs.length - 2 && zc > zs[i + 1]) i++;
      const h = zs[i + 1] - zs[i], t = (zc - zs[i]) / h;
      const h00 = 2 * t ** 3 - 3 * t * t + 1, h10 = t ** 3 - 2 * t * t + t, h01 = -2 * t ** 3 + 3 * t * t, h11 = t ** 3 - t * t;
      const o = {};
      Object.entries(c).forEach(([n, q]) => {
        if (n === "zs") return;
        o[n] = h00 * q.v[i] + h10 * h * q.m[i] + h01 * q.v[i + 1] + h11 * h * q.m[i + 1];
      });
      return o;
    };
    // section octogonale aux coins arrondis (congés) : même dessin, rendu plus doux
    const roundSect = (k, rayon = 0.03, pas = 5) => {
      const P = sect(k);
      const out = [];
      for (let i = 0; i < P.length; i++) {
        const a = P[(i + P.length - 1) % P.length], v = P[i], b = P[(i + 1) % P.length];
        const la = Math.hypot(a[0] - v[0], a[1] - v[1]), lb = Math.hypot(b[0] - v[0], b[1] - v[1]);
        const r = Math.min(rayon, la * 0.45, lb * 0.45);
        const p0 = [v[0] + ((a[0] - v[0]) * r) / la, v[1] + ((a[1] - v[1]) * r) / la];
        const p2 = [v[0] + ((b[0] - v[0]) * r) / lb, v[1] + ((b[1] - v[1]) * r) / lb];
        for (let j = 0; j <= pas; j++) {
          const t = j / pas, u = 1 - t;
          out.push([u * u * p0[0] + 2 * u * t * v[0] + t * t * p2[0], u * u * p0[1] + 2 * u * t * v[1] + t * t * p2[1]]);
        }
      }
      return out;
    };
    // section à la cote z, avec le nez (et un peu la queue) arrondis
    const sectionAt = (keys, z, o) => {
      const z0 = keys[0].z, z1 = keys[keys.length - 1].z;
      const k = keyAt(keys, z);
      let poly = roundSect(k, o.rayon);
      const arrondi = (d, fmin) => (d >= 1 ? 1 : fmin + (1 - fmin) * Math.sqrt(Math.max(0, 1 - (1 - d) * (1 - d))));
      const f = Math.min(arrondi((z1 - z) / o.nez, o.fNez ?? 0.35), arrondi((z - z0) / o.queue, o.fQueue ?? 0.88));
      if (f < 1) {
        const cx = poly.reduce((s2, p2) => s2 + p2[0], 0) / poly.length;
        const cy = (k.T + k.B) / 2 + (k.T - k.B) * 0.1; // le nez se resserre vers le haut, comme un capot
        poly = poly.map(([x, y]) => [cx + (x - cx) * f, cy + (y - cy) * f]);
      }
      return { poly, k };
    };
    const insidePoly = (poly, x, y) => {
      let inside = false;
      for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
        const [xi, yi] = poly[i], [xj, yj] = poly[j];
        if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
      }
      return inside;
    };
    const insideKeys = (keys, p, o = { rayon: 0.03, nez: 0.12, queue: 0.04 }) => {
      if (p.z < keys[0].z || p.z > keys[keys.length - 1].z) return false;
      return insidePoly(sectionAt(keys, p.z, o).poly, p.x, p.y);
    };
    // maillage lissé : normales moyennées, fond et chanfreins du bas en sombre (deux tons)
    const angLoft = (keys, mat, capMats = [], o = {}) => {
      o = { rayon: 0.03, nez: 0.12, queue: 0.04, stations: 90, ...o };
      const z0 = keys[0].z, z1 = keys[keys.length - 1].z;
      const pos = [], col = [], idx = [];
      let n = 0;
      const anneaux = [];
      for (let i = 0; i <= o.stations; i++) {
        // stations plus serrées aux deux bouts (là où ça s'arrondit)
        const t = i / o.stations;
        const z = z0 + (z1 - z0) * (0.5 - 0.5 * Math.cos(Math.PI * t));
        const { poly, k } = sectionAt(keys, z, o);
        n = poly.length;
        anneaux.push(poly);
        const seuil = k.B + (k.cb ?? 0.035) * 0.8;
        poly.forEach(([x, y]) => {
          pos.push(x, y, z);
          const c = y < seuil ? 0.14 : 1;
          col.push(c, c, c);
        });
      }
      const ouvert = (v) => o.trou && o.trou(pos[v * 3], pos[v * 3 + 1], pos[v * 3 + 2]);
      for (let i = 0; i < o.stations; i++) {
        for (let j = 0; j < n; j++) {
          const a = i * n + j, b = i * n + ((j + 1) % n), c = (i + 1) * n + j, d = (i + 1) * n + ((j + 1) % n);
          if (ouvert(a) && ouvert(b) && ouvert(c) && ouvert(d)) continue; // fenêtre découpée dans la paroi
          idx.push(a, b, d, a, d, c);
        }
      }
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
      g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
      g.setIndex(idx);
      g.computeVertexNormals();
      const grp = new THREE.Group();
      grp.add(new THREE.Mesh(g, mat));
      [0, o.stations].forEach((i, e) => {
        if (o.sansBouchon && o.sansBouchon[e]) return;
        const poly = anneaux[i];
        const z = pos[i * n * 3 + 2];
        const cg = new THREE.ShapeGeometry(new THREE.Shape(poly.map(([x, y]) => new THREE.Vector2(x, y))));
        cg.translate(0, 0, z);
        cg.setAttribute("color", new THREE.Float32BufferAttribute(new Array(cg.attributes.position.count * 3).fill(1), 3));
        grp.add(new THREE.Mesh(cg, capMats[e] || mat));
      });
      grp.userData.inside = (p) => insideKeys(keys, p, o);
      return grp;
    };
    const shellMain = (deuxTons = false) => {
      const m = shellMat(new THREE.MeshStandardMaterial({ color: shellBlack ? SHELL_BLACK : SHELL_WHITE, roughness: 0.72, metalness: 0, vertexColors: deuxTons, side: THREE.DoubleSide }));
      shellColorMats.push(m);
      return m;
    };
    // barre au profil arrondi, extrudée le long de z (rails, joncs)
    const barreArrondie = (w, h, long, r, mat) => {
      const sh = new THREE.Shape();
      sh.moveTo(-w / 2 + r, -h / 2);
      sh.lineTo(w / 2 - r, -h / 2); sh.quadraticCurveTo(w / 2, -h / 2, w / 2, -h / 2 + r);
      sh.lineTo(w / 2, h / 2 - r); sh.quadraticCurveTo(w / 2, h / 2, w / 2 - r, h / 2);
      sh.lineTo(-w / 2 + r, h / 2); sh.quadraticCurveTo(-w / 2, h / 2, -w / 2, h / 2 - r);
      sh.lineTo(-w / 2, -h / 2 + r); sh.quadraticCurveTo(-w / 2, -h / 2, -w / 2 + r, -h / 2);
      const g = new THREE.ExtrudeGeometry(sh, { depth: long, bevelEnabled: true, bevelThickness: r * 0.6, bevelSize: r * 0.4, bevelSegments: 3, curveSegments: 6 });
      g.translate(0, 0, -long / 2);
      return new THREE.Mesh(g, mat);
    };
    // les pièces imprimées arrivent en GLB : on leur met les matériaux du site (couleur, transparence)
    const habiller = (model, mat) => {
      model.traverse((o) => { if (o.isMesh) o.material = mat; });
      return model;
    };
    const shellAccent = () => shellMat(new THREE.MeshStandardMaterial({ color: 0x1c1d1f, roughness: 0.85, metalness: 0, side: THREE.DoubleSide }));
    const glass = new THREE.MeshStandardMaterial({ color: 0x1c252c, roughness: 0.05, metalness: 0.3, transparent: true, opacity: 0.3, depthWrite: false, side: THREE.DoubleSide });
    // profil de la coque : contient les plaques (z -0,83 à 0,73), le Pi, la carte LoRa, le GPS et la caméra arrière
    const SHB = geo.bellyY - 0.028;
    const ROOF = 0.44;
    const bodyKeys = [
      { z: -0.92, W: 0.19, T: 0.3, B: SHB },
      { z: -0.84, W: 0.25, T: ROOF, B: SHB },
      { z: -0.6, W: 0.27, T: ROOF, B: SHB },
      { z: 0.25, W: 0.27, T: ROOF, B: SHB },
      { z: 0.55, W: 0.23, T: 0.33, B: SHB },
      { z: 0.76, W: 0.17, T: 0.27, B: SHB },
      { z: 0.84, W: 0.11, T: 0.2, B: geo.bellyY - 0.008, uh: 0.08 },
    ];
    const LIDAR_Z = -0.42;
    shellColorMats = [];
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
    load(["assets/models/stack_mamba_f405.glb", "assets/models/stack_f405.glb"], (model) => {
      // modèle CAO du fabricant, posé sur ses entretoises (bas du modèle à y = 0)
      replaceContent(stackGroup, orient(model, [0, 0, 0], [0, 0.04 - stackGroup.position.y, 0]), "stack");
    });

    // 4. Raspberry Pi 5 (modèle officiel) + Active Cooler, posé sur 4 entretoises M2,5 de 6 mm
    const piGroup = new THREE.Group();
    piGroup.position.set(0, geo.deckTop + 0.068, 0);
    const PI_PCB = 0.04 - 0.068; // dessous de la carte : 6 mm au-dessus de la plaque
    const piHolder = new THREE.Group();
    piHolder.position.y = PI_PCB;
    const piBoard = new THREE.Mesh(new THREE.BoxGeometry(0.37, 0.009, 0.561), mats.pcbGreen);
    piBoard.position.y = 0.0045;
    const cooler = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.09, 0.3), mats.alu);
    cooler.position.set(0, 0.055, -0.02);
    piHolder.add(piBoard, cooler);
    // trous de fixation de la carte (mm, repère de la carte 85 x 56) -> repère du site
    const laiton = new THREE.MeshStandardMaterial({ color: 0xc9a54a, metalness: 0.9, roughness: 0.35 });
    [[3.5, 3.5], [61.5, 3.5], [3.5, 52.5], [61.5, 52.5]].forEach(([bx, by]) => {
      const ent = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.016, 0.04, 6), laiton);
      ent.position.set(-(by - 28) * 0.0066, PI_PCB - 0.02, -(bx - 42.5) * 0.0066);
      piGroup.add(ent);
    });
    piGroup.add(piHolder);
    registerPart(DRONE_PARTS[3], piGroup);
    load(["assets/models/raspberry_pi_5_officiel.glb", "assets/models/raspberry_pi_5.glb"], (model) => {
      replaceContent(piHolder, model, "pi5");
    });

    // 5. LiDAR 360°
    const lidarGroup = new THREE.Group();
    // version fermée : sur le toit, au-dessus de tout le reste, pour garder un tour d'horizon complet
    if (etanche) lidarGroup.position.set(0, ROOF + 0.06 + 0.089, LIDAR_Z);
    else lidarGroup.position.set(0, geo.deckTop + 0.089, 0.46);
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
      const haut = new THREE.Box3().setFromObject(model).max.y; // modèle pas encore placé : coordonnées locales
      replaceContent(lidarHolder, model, "lidar");
      if (etanche) {
        // chapeau anti-pluie collé sur le dessus fixe du LiDAR : il déborde pour que l'eau tombe loin de la fenêtre
        const R = 0.4; // bord du chapeau à 0,19 : il dépasse le LiDAR (0,14) tout autour
        const chapeau = new THREE.Group();
        // pièce imprimée : bord du dôme à y = 0 ; à 0,14 du centre, le dôme est 0,0071 plus haut que son bord
        chapeau.position.y = haut - 0.3 * (Math.sqrt(R * R - 0.14 * 0.14) - R * Math.cos(0.5)) + 0.003;
        lidarHolder.add(nommer(chapeau, "Chapeau du LiDAR"));
        pieces.chapeau = chapeau;
        const matChapeau = shellMain();
        load(["assets/models/imp_chapeau_lidar.glb"], (m) => replaceContent(chapeau, habiller(m, matChapeau), "lidar"));
        attachInteractiveMeshes(lidarHolder, "lidar");
      }
    });

    // 6. Caméra Nadir
    const nadirPrinted = printedMat();
    const nadirGroup = new THREE.Group();
    // assez en avant pour que la batterie (et, version fermée, la prise de la cassette) reste hors du champ
    nadirGroup.position.set(0, geo.bellyY - 0.037, cadSize === 10 ? 0.54 : 0.5);
    const nadirCamHolder = new THREE.Group();
    const camBoard = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.018, 0.17), mats.pcbDark);
    const lensBarrel = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.048, 0.03, 18), mats.lens);
    lensBarrel.position.y = -0.022;
    nadirCamHolder.add(camBoard, lensBarrel);

    nadirConeMesh = new THREE.Mesh(new THREE.ConeGeometry(0.42, 0.72, 24, 1, true), mats.fovCone);
    nadirConeMesh.position.y = -0.397;
    nadirCamHolder.position.y = -0.004; // laisse la place au support
    // support imprimé : une plaque de 1,5 mm vissée sous la plaque du bas, caméra tenue par 4 vis M2
    // platine imprimée qui porte une caméra, encochée au droit de la prise de nappe (bord z négatif de la carte)
    function platineCamera(w, d, ep, mat) {
      const f = new THREE.Shape();
      const n = 0.072, zn = -0.036; // encoche : la prise fait 2 x 0,069 de large et finit à z = -0,039
      f.moveTo(-w / 2, d / 2); f.lineTo(w / 2, d / 2); f.lineTo(w / 2, -d / 2); f.lineTo(n, -d / 2); f.lineTo(n, zn);
      f.lineTo(-n, zn); f.lineTo(-n, -d / 2); f.lineTo(-w / 2, -d / 2); f.lineTo(-w / 2, d / 2);
      const g = new THREE.ExtrudeGeometry(f, { depth: ep, bevelEnabled: false });
      g.rotateX(Math.PI / 2); // forme (x, y) -> plan (x, z) ; épaisseur vers le bas
      g.translate(0, ep / 2, 0);
      return new THREE.Mesh(g, mat);
    }
    const nadirMount = new THREE.Group();
    const nmPlate = platineCamera(0.18, 0.165, 0.008, nadirPrinted);
    nmPlate.position.y = 0.033;
    nadirMount.add(nmPlate);
    if (cadSize === 10) {
      // platine imprimée : vissée par les vis des deux entretoises avant, encochée pour la prise de nappe
      const h = new THREE.Group();
      h.position.copy(nadirGroup.position).negate();
      nadirMount.add(h);
      pieces.supportSol = nommer(nadirMount, "Support imprimé de la caméra sol");
      load(["assets/models/imp_support_camera_sol.glb"], (m) => {
        nmPlate.visible = false;
        m.traverse((o) => { if (o.isMesh) o.material = nadirPrinted; });
        h.add(m);
        attachInteractiveMeshes(nadirGroup, "cam_nadir");
      });
    }
    // 4 vis M2 par-dessous, dans les trous de la carte (côté objectif, pas sur la prise)
    const nadirVis = nommer(new THREE.Group(), "Vis M2 de la caméra sol");
    TROUS_CAM.forEach(([x, z]) => {
      const vis = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.03, 8), mats.alu);
      vis.position.set(x, 0.022, z);
      const tete = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.011, 0.004, 12), mats.alu);
      tete.position.set(x, 0.006, z);
      nadirVis.add(vis, tete);
    });
    pieces.visNadir = nadirVis;
    nadirMount.add(nadirVis);
    nadirGroup.add(nadirCamHolder, nadirMount, nadirConeMesh);
    registerPart(DRONE_PARTS[5], nadirGroup);
    load(["assets/models/camera_module3.glb", "assets/models/camera_nadir.glb"], (model) => {
      replaceContent(nadirCamHolder, model, "cam_nadir");
    });

    // 7. Caméra arrière
    const rearGroup = new THREE.Group();
    rearGroup.position.set(0, FRAME_Y, cadSize === 10 ? -0.806 : -0.8);
    const rearCamHolder = new THREE.Group();
    const rearMount = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.12, 0.04), mats.carbon);
    rearMount.rotation.x = -0.42;
    const rearLens = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.042, 0.05, 16), mats.lens);
    rearLens.rotation.x = Math.PI / 2 - 0.42;
    rearLens.position.set(0, -0.015, -0.035);
    rearCamHolder.add(rearMount, rearLens);
    rearGroup.add(rearCamHolder);
    // support imprimé : deux joues serrées entre les plaques + une platine inclinée de 24° où la caméra est vissée
    const plateLow = geo.bellyY + 0.02 - FRAME_Y;   // dessus de la plaque du bas
    const plateHigh = geo.deckTop - 0.02 - FRAME_Y; // dessous de la plaque du haut
    const rearPrinted = printedMat();
    const rearBracket = new THREE.Group();
    [-1, 1].forEach((sx) => {
      const joue = new THREE.Mesh(new THREE.BoxGeometry(0.01, plateHigh - plateLow, 0.1), rearPrinted);
      joue.position.set(sx * 0.095, (plateHigh + plateLow) / 2, 0.08);
      rearBracket.add(joue);
    });
    [plateLow + 0.007, plateHigh - 0.007].forEach((y) => {
      const barre = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.008, 0.05), rearPrinted);
      barre.position.set(0, y, 0.105);
      rearBracket.add(barre);
    });
    const tilt = new THREE.Group();
    tilt.rotation.x = Math.PI / 2 - 0.42; // même inclinaison que la caméra
    const platine = platineCamera(0.18, 0.17, 0.01, rearPrinted);
    platine.position.y = 0.039;
    tilt.add(platine);
    const rearVis = nommer(new THREE.Group(), "Vis M2 de la caméra arrière");
    // en 10 pouces, les trous du bas tombent sur les entretoises : 2 vis en haut, le bas de la carte posé dans une lèvre
    (cadSize === 10 ? TROUS_CAM.slice(0, 2) : TROUS_CAM).forEach(([x, z]) => {
      const vis = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.03, 8), mats.alu);
      vis.position.set(x, 0.022, z);
      const tete = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.011, 0.004, 12), mats.alu);
      tete.position.set(x, 0.006, z);
      rearVis.add(vis, tete);
    });
    pieces.visArr = rearVis;
    tilt.add(rearVis);
    rearBracket.add(tilt);
    rearGroup.add(rearBracket);
    if (cadSize === 10) {
      // support imprimé clipsé sur les deux entretoises arrière : remplace les joues dessinées
      const fixe = [];
      rearBracket.children.forEach((c) => { if (c !== tilt) fixe.push(c); });
      tilt.children.forEach((c) => { if (c !== rearVis) fixe.push(c); });
      const h = new THREE.Group();
      h.position.copy(rearGroup.position).negate();
      rearGroup.add(h);
      load(["assets/models/imp_support_camera_arriere.glb"], (m) => {
        fixe.forEach((c) => { c.visible = false; });
        m.traverse((o) => { if (o.isMesh) o.material = rearPrinted; });
        h.add(m);
        attachInteractiveMeshes(rearGroup, "cam_rear");
      });
    }
    registerPart(DRONE_PARTS[6], rearGroup);
    load(["assets/models/camera_module3.glb", "assets/models/camera_nadir.glb"], (model) => {
      replaceContent(rearCamHolder, orient(model, [Math.PI / 2 - 0.42, 0, 0]), "cam_rear");
    });

    // 8. GPS sur son mât, vissé sur la partie pleine de la plaque du haut (z = -0,66)
    const gpsGroup = new THREE.Group();
    gpsGroup.position.set(0, geo.deckTop, cadSize === 10 ? -0.625 : -0.607); // trou Ø 10 et fentes M2,5 du châssis
    const mastFoot = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.034, 0.016, 20), mats.pcbDark);
    mastFoot.position.y = 0.008;
    // version fermée : mât court, le GPS capte à travers le toit en plastique
    const mastH = etanche ? 0.1 : 0.27;
    const gpsMast = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.011, mastH, 12), mats.alu);
    gpsMast.position.y = 0.016 + mastH / 2;
    const gpsPlate = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.008, 0.1), mats.pcbDark);
    gpsPlate.position.y = 0.02 + mastH;
    const gpsHolder = new THREE.Group();
    gpsHolder.position.y = 0.024 + mastH + 0.03; // le module est centré : sa demi-épaisseur au-dessus du plateau
    gpsHolder.add(new THREE.Mesh(new THREE.BoxGeometry(0.15, 0.05, 0.14), mats.carbon));
    gpsGroup.add(mastFoot, gpsMast, gpsPlate, gpsHolder);
    if (cadSize === 10) {
      const h = new THREE.Group();
      h.position.copy(gpsGroup.position).negate(); // GLB à sa place sur le site
      nommer(h, "Mât GPS imprimé");
      gpsGroup.add(h);
      load([`assets/models/imp_mat_gps${etanche ? "_court" : ""}.glb`], (m) => {
        [mastFoot, gpsMast, gpsPlate].forEach((c) => { c.visible = false; });
        m.traverse((o) => { if (o.isMesh) o.material = printedMat(); });
        h.add(m);
        attachInteractiveMeshes(gpsGroup, "gps");
      });
    }
    registerPart(DRONE_PARTS[7], gpsGroup);
    load(["assets/models/gps_m10.glb"], (model) => {
      replaceContent(gpsHolder, orient(model, [-Math.PI / 2, 0, 0]), "gps"); // antenne vers le ciel
    });

    // 9. Récepteur ExpressLRS entre les plaques, antennes en T sorties à l'arrière
    const elrsGroup = new THREE.Group();
    elrsGroup.position.set(0.075, geo.bellyY + 0.02, -0.47); // posé sur la plaque du bas
    const coaxMat = new THREE.MeshStandardMaterial({ color: 0x15161a, roughness: 0.5, metalness: 0.1 });
    // RadioMaster RP3 V2 : la carte (modèle du fabricant) ; fils vers le contrôleur de vol à l'avant
    const rxHolder = new THREE.Group();
    const rxBody = new THREE.Mesh(new THREE.BoxGeometry(0.086, 0.02, 0.145), mats.pcbDark);
    rxBody.position.y = 0.01;
    rxHolder.add(rxBody);
    const rxWires = new THREE.Group();
    [0xc0392b, 0x15161a, 0xe0c040, 0xf2f2f2].forEach((c, i) => {
      const w = new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.004, 0.06, 6), new THREE.MeshStandardMaterial({ color: c, roughness: 0.5 }));
      w.rotation.x = Math.PI / 2;
      w.position.set(-0.024 + i * 0.016, 0.006, 0.105);
      rxWires.add(w);
    });
    elrsGroup.add(rxHolder, rxWires);
    load(["assets/models/elrs_rp3.glb"], (model) => replaceContent(rxHolder, model, "elrs"));
    // deux antennes en T : câbles coaxiaux depuis les prises IPEX, têtes orientées en diversité
    const elrsAnt = etanche
      ? [ // version fermée : dans la queue (le plastique laisse passer le 2,4 GHz), de part et d'autre du support caméra
          [-0.033, [V(-0.2, 0.03, -0.08), V(-0.265, 0.15, -0.12), V(-0.265, 0.169, -0.15)], V(-0.265, 0.169, -0.19), V(0, 1, 0)],
          // la seconde tête, couchée le long du flanc droit : le haut de la queue est pris par la nappe de la caméra arrière
          [0.033, [V(0.08, 0.03, -0.1), V(0.135, 0.05, -0.19)], V(0.135, 0.099, -0.19), V(0, 0, 1)],
        ]
      : [ // dehors, à l'arrière : une tête verticale, l'autre horizontale
          [-0.033, [V(-0.12, 0.025, -0.2)], V(-0.2, 0.03, -0.36), V(0, 1, 0)],
          [0.033, [V(0.06, 0.025, -0.2)], V(0.08, 0.03, -0.38), V(1, 0, 0)],
        ];
    const tetes = [];
    elrsAnt.forEach(([x0, via, end, dip]) => {
      const pts = [V(x0, 0.022, -0.068), ...via, end];
      elrsGroup.add(new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 40, 0.0045, 6), coaxMat));
      // repère de la tête : +y = sens d'arrivée du câble, x = dipôle
      const yv = end.clone().sub(pts[pts.length - 2]).normalize();
      const xv = dip.clone().addScaledVector(yv, -dip.dot(yv)).normalize();
      const zv = new THREE.Vector3().crossVectors(xv, yv);
      const tete = new THREE.Group();
      tete.position.copy(end);
      tete.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(xv, yv, zv));
      const repli = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.012, 0.012), coaxMat);
      repli.position.y = 0.05;
      tete.add(repli);
      elrsGroup.add(tete);
      tetes.push(tete);
    });
    load(["assets/models/elrs_rp3_antenne.glb"], (model) => tetes.forEach((t) => replaceContent(t, model.clone(true), "elrs")));
    registerPart(DRONE_PARTS[8], elrsGroup);

    // 10. Convertisseur 5 V entre les plaques, à l'arrière gauche
    const becGroup = new THREE.Group();
    becGroup.position.set(-0.08, geo.bellyY + 0.02, -0.38);
    becGroup.rotation.y = Math.PI / 2; // le grand côté dans l'axe du drone
    const becBoard = new THREE.Mesh(new THREE.BoxGeometry(0.231, 0.012, 0.158), new THREE.MeshStandardMaterial({ color: 0x1030b0, roughness: 0.5 }));
    becBoard.position.y = 0.006;
    becGroup.add(becBoard);
    registerPart(DRONE_PARTS[9], becGroup);
    load(["assets/models/bec12s_pro.glb"], (model) => replaceContent(becGroup, model, "bec"));

    // 11. Batterie sanglée sous le châssis
    // modèle du pack 6S2P en 21700 (12 cellules) ; pour le 6S1P du 7 pouces on garde une seule épaisseur
    const e = cadSize === 10 ? 1 : 0.5;
    const packH = 0.292 * e;
    const batGroup = new THREE.Group();
    // 0,006 : l'épaisseur de la sangle ; version fermée : 0,057 de plus pour le fond de coque, les rails et la cassette
    batGroup.position.set(0, geo.bellyY - 0.006 - (etanche ? 0.057 : 0), 0);
    const packHolder = new THREE.Group();
    const rows = cadSize === 10 ? 2 : 1;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < 6; c++) {
        const cell = new THREE.Mesh(new THREE.CylinderGeometry(0.071, 0.071, 0.46, 16), mats.batteryCell);
        cell.rotation.z = Math.PI / 2;
        cell.position.set(0, -0.073 - r * 0.146, -0.54 + c * 0.142);
        packHolder.add(cell);
      }
    }

    batGroup.add(nommer(packHolder, "Pack 6S2P"));
    pieces.pack = packHolder;
    // patin antidérapant + deux sangles qui passent par les fentes de la plaque du bas
    const strapMat = new THREE.MeshStandardMaterial({ color: 0x1b1c1f, roughness: 0.8 });
    const patin = new THREE.Mesh(new THREE.BoxGeometry(0.47, 0.006, 0.86), strapMat);
    patin.position.set(0, 0.003, -0.174);
    // les sangles et le patin restent sur le châssis quand on retire la batterie
    const strapGroup = new THREE.Group();
    strapGroup.position.copy(batGroup.position);
    if (!etanche) strapGroup.add(patin); // dans la cassette, c'est une mousse qui tient le pack
    const strapTop = geo.bellyY + 0.02 - batGroup.position.y; // dessus de la plaque du bas
    const strapBot = -packH;
    (etanche ? [] : [-0.2, 0.15]).forEach((z) => {
      const t = 0.009;
      const shape = new THREE.Shape();
      shape.moveTo(-0.248, strapBot - t); shape.lineTo(0.248, strapBot - t);
      shape.lineTo(0.248, strapTop + t); shape.lineTo(-0.248, strapTop + t); shape.closePath();
      const hole = new THREE.Path();
      hole.moveTo(-0.239, strapBot); hole.lineTo(-0.239, strapTop); hole.lineTo(0.239, strapTop); hole.lineTo(0.239, strapBot); hole.closePath();
      shape.holes.push(hole);
      const g = new THREE.ExtrudeGeometry(shape, { depth: 0.12, bevelEnabled: false });
      g.translate(0, 0, -0.06);
      const strap = new THREE.Mesh(g, strapMat);
      strap.position.z = z;
      const boucle = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.014, 0.13), mats.alu);
      boucle.position.set(0.06, strapBot - t - 0.007, z);
      strapGroup.add(strap, boucle);
    });
    droneRoot.add(strapGroup);
    strapRef = strapGroup;
    if (etanche) {
      // cassette amovible, à la manière des batteries DJI : elle glisse sur deux rails sous la coque
      // et se verrouille d'un clic (loquet à ressort) ; un bouton à l'arrière la libère. Rien à débrancher à la main.
      const top = SHB - 0.02 - batGroup.position.y, bot = -packH - 0.02; // 0,02 sous la coque : la hauteur des rails
      const k = (z, d = 0) => ({ z, W: 0.285, T: top - d, B: bot + d, ct: 0.014, cb: 0.03, uh: 0.04 });
      // arrière allongé de 12 mm : le verrou loge derrière le pack ; avant biseauté : hors du champ de la caméra sol
      const CAS_AR = -0.865;
      const casKeys = [k(CAS_AR, 0.012), k(CAS_AR + 0.015), k(0.262), k(0.285, 0.03)];
      const cassette = new THREE.Group();
      const casRef = angLoft(casKeys, shellMain(true), [], { rayon: 0.025, nez: 0.03, queue: 0.03, fNez: 0.8, fQueue: 0.8, stations: 60 });
      casRef.userData.isCassette = true;
      cassette.add(casRef);
      // pièces imprimées : bac (debout) et couvercle (4 vis M3) ; dès qu'elles sont là, la forme du site sert aux contrôles
      const casImp = new THREE.Group();
      cassette.add(casImp);
      const matCas = shellMain();
      const couvercle = nommer(new THREE.Group(), "Couvercle de cassette");
      pieces.couvercle = couvercle;
      casImp.add(couvercle);
      [["imp_cassette_bac", casImp], ["imp_cassette_couvercle", couvercle]].forEach(([nom, dest]) => load([`assets/models/${nom}.glb`], (m) => {
        casRef.children.forEach((c) => { c.visible = false; });
        dest.add(habiller(m, matCas));
        attachInteractiveMeshes(casImp, "battery");
      }));
      const accent = shellAccent();
      // verrou : loquet imprimé poussé vers le haut par un ressort ; sa languette sort par le dessus et s'accroche
      // derrière la gâche vissée sous la queue de la coque ; on appuie sur le bouton arrière pour le libérer
      const matVerrou = new THREE.MeshStandardMaterial({ color: 0x1d1e21, roughness: 0.6 });
      const verrou = nommer(new THREE.Group(), "Loquet du verrou");
      const ressort = nommer(new THREE.Group(), "Ressort du verrou (Ø 5 x 10 mm)");
      const plaqueVerrou = nommer(new THREE.Group(), "Plaque de retenue du verrou");
      {
        // ressort : hélice de 5 spires, entre le loquet (y -0,0216) et la plaque (y -0,0616), axe en z = -0,78
        const pts = [];
        for (let i = 0; i <= 160; i++) {
          const a = (i / 160) * Math.PI * 2 * 5;
          pts.push(V(0.0145 * Math.cos(a), -0.0616 + (i / 160) * 0.04, -0.78 + 0.0145 * Math.sin(a)));
        }
        const spire = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 200, 0.0018, 6), new THREE.MeshStandardMaterial({ color: 0xb8bcc2, metalness: 0.9, roughness: 0.35 }));
        ressort.add(spire);
        ressort.userData.base = -0.0616;
      }
      [["imp_verrou_cassette", verrou], ["imp_plaque_verrou", plaqueVerrou]].forEach(([nom, dest]) => load([`assets/models/${nom}.glb`], (m) => {
        m.traverse((o) => { if (o.isMesh) o.material = matVerrou; });
        dest.add(m);
        attachInteractiveMeshes(casImp, "battery");
      }));
      cassette.add(verrou, ressort, plaqueVerrou);
      pieces.verrou = verrou;
      pieces.ressort = ressort;
      pieces.plaqueVerrou = plaqueVerrou;
      verrouCassette = { loquet: verrou, ressort };
      // Languette à contacts dorés (circuit imprimé de 1,57 mm) à l'avant de la cassette : en fin de course,
      // elle entre dans la prise Molex EXTreme PowerEdge de la coque (2 puissances 40 A + 8 signaux).
      const CARTE_Y = -0.045; // hauteur de la languette dans la cassette (repère de la batterie)
      const carte = new THREE.Group();
      const pcb = new THREE.Mesh(new THREE.BoxGeometry(0.17, 0.0104, 0.075), new THREE.MeshStandardMaterial({ color: 0x1b5e3a, roughness: 0.5 }));
      pcb.position.z = 0.2975;
      carte.add(pcb);
      const or = new THREE.MeshStandardMaterial({ color: 0xd4af37, metalness: 1, roughness: 0.25 });
      [[-0.052, 0.07], [0.052, 0.07], [0, 0.07]].forEach(([x, w], i) => {
        // deux larges plages de puissance de chaque côté, et un peigne de signal au milieu (plus court : se branche en dernier)
        [-1, 1].forEach((face) => {
          const plage = new THREE.Mesh(new THREE.BoxGeometry(i === 2 ? 0.02 : w * 0.6, 0.002, i === 2 ? 0.028 : 0.04), or);
          plage.position.set(x, face * 0.0062, i === 2 ? 0.316 : 0.31);
          carte.add(plage);
        });
      });
      carte.position.y = CARTE_Y;
      cassette.add(carte);
      // port de charge à l'arrière, centré dans une niche : XT60E-F (femelle, côté batterie) + équilibrage
      // JST-XH 7 broches, côte à côte et à la même hauteur ; bouchons en silicone pour la pluie
      const yPort = bot + 0.085;
      // fond de niche : plaque sombre à coins arrondis, juste derrière la face des prises
      const nicheForme = new THREE.Shape();
      const nw = 0.22, nh = 0.068, nr = 0.02;
      nicheForme.moveTo(-nw + nr, -nh); nicheForme.lineTo(nw - nr, -nh); nicheForme.quadraticCurveTo(nw, -nh, nw, -nh + nr);
      nicheForme.lineTo(nw, nh - nr); nicheForme.quadraticCurveTo(nw, nh, nw - nr, nh); nicheForme.lineTo(-nw + nr, nh);
      nicheForme.quadraticCurveTo(-nw, nh, -nw, nh - nr); nicheForme.lineTo(-nw, -nh + nr); nicheForme.quadraticCurveTo(-nw, -nh, -nw + nr, -nh);
      const niche = new THREE.Mesh(new THREE.ShapeGeometry(nicheForme, 8), new THREE.MeshStandardMaterial({ color: 0x18191b, roughness: 0.8, side: THREE.DoubleSide }));
      niche.position.set(0.02, yPort, CAS_AR - 0.0015);
      const xtC = new THREE.Group();
      xtC.position.set(-0.085, yPort, CAS_AR - 0.007 + 0.066); // face d'accouplement 5 mm en saillie
      xtC.add(new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.1, 0.13), new THREE.MeshStandardMaterial({ color: 0xe0b21c, roughness: 0.5 })));
      const bal = new THREE.Group();
      bal.position.set(0.125, yPort, CAS_AR - 0.007 + 0.0335); // face des 7 ouvertures au ras de la niche
      bal.add(new THREE.Mesh(new THREE.BoxGeometry(0.149, 0.04, 0.067), new THREE.MeshStandardMaterial({ color: 0xf2f2ee, roughness: 0.6 })));
      cassette.add(niche, xtC, bal);
      load(["assets/models/xt60e_f.glb"], (m) => replaceContent(xtC, m, "battery"));
      load(["assets/models/jst_xh7.glb"], (m) => replaceContent(bal, m, "battery"));
      // dans la cassette : du XT60 du pack, le long du flanc droit, jusqu'à la languette
      const lead = (pts, c) => new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 40, 0.01, 6), new THREE.MeshStandardMaterial({ color: c, roughness: 0.55 }));
      const fils = new THREE.Group();
      pieces.fils = fils;
      cassette.add(fils);
      [[0xc0262a, 0.03], [0x17181b, -0.03]].forEach(([c, dx]) => {
        fils.add(lead([V(0.222, -0.163, -0.22), V(0.245, -0.12, 0.0), V(0.245, -0.07, 0.2), V(0.1 + dx, CARTE_Y, 0.258), V(0.05 + dx, CARTE_Y, 0.262)], c));
      });
      batGroup.add(cassette);
    }
    registerPart(DRONE_PARTS[10], batGroup);

    const loraPrinted = printedMat();
    // 12. Radio LoRa : carte Heltec enfichée dans deux barrettes femelles, sur un plateau imprimé collé sur la plaque du haut
    const loraGroup = new THREE.Group();
    loraGroup.position.set(0, geo.deckTop, -0.45);
    const loraTray = new THREE.Group();
    const semelleL = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.012, 0.2), loraPrinted);
    semelleL.position.y = 0.006;
    loraTray.add(semelleL);
    // barrettes femelles 1 x 18 au pas de 2,54 (achetées), dans les logements du plateau
    [-0.0762, 0.0762].forEach((z) => {
      const barrette = new THREE.Mesh(new THREE.BoxGeometry(0.302, 0.056, 0.0168), mats.pcbDark);
      barrette.position.set(0.0106, 0.012 + 0.028, z);
      loraGroup.add(barrette);
    });
    const loraHolder = new THREE.Group();
    loraHolder.rotation.y = Math.PI; // prise USB-C à gauche (vers les ports USB du Pi), IPEX à droite (vers l'antenne)
    loraHolder.position.y = 0.0403;  // les picots entrent de 4 mm dans les barrettes
    const loraBoard = new THREE.Mesh(new THREE.BoxGeometry(0.342, 0.05, 0.167), new THREE.MeshStandardMaterial({ color: 0xe8e5dc, roughness: 0.6 }));
    loraBoard.position.y = 0.075;
    loraHolder.add(loraBoard);
    // antenne 868 MHz tenue par l'anneau du plateau : vers le haut sur le drone ouvert, vers le bas dans la coque fermée
    // (l'ASA laisse passer le 868 MHz : plus de presse-étoupe ni de capot d'antenne)
    const ANT_X = 0.22;
    const antBase = etanche ? V(ANT_X, 0.04, 0) : V(ANT_X, 0.005, 0);
    const antHolder = new THREE.Group();
    const antFallback = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.3, 12), mats.pcbDark);
    antFallback.position.copy(antBase).add(V(0, etanche ? -0.15 : 0.15, 0));
    antHolder.add(antFallback);
    const anneau = new THREE.Mesh(new THREE.TorusGeometry(0.029, 0.006, 8, 24), loraPrinted);
    anneau.rotation.x = Math.PI / 2;
    anneau.position.set(ANT_X, 0.02, 0);
    loraTray.add(anneau);
    const ipex = V(0.09, 0.125, 0.06);
    const coax = new THREE.Mesh(
      new THREE.TubeGeometry(new THREE.CatmullRomCurve3(etanche
        ? [ipex, V(0.13, 0.13, 0.05), V(0.2, 0.1, 0.02), V(ANT_X, 0.07, 0), V(ANT_X, 0.045, 0)]
        : [ipex, V(0.13, 0.1, 0.05), V(0.2, 0.02, 0.03), V(ANT_X + 0.01, -0.01, 0.01), V(ANT_X, 0.0, 0)]), 32, 0.0045, 6),
      new THREE.MeshStandardMaterial({ color: 0x2b2c30, roughness: 0.55 })
    );
    loraGroup.add(loraTray, loraHolder, antHolder, coax);
    if (cadSize === 10) {
      const h = new THREE.Group();
      h.position.copy(loraGroup.position).negate();
      nommer(h, "Plateau imprimé de la radio LoRa");
      loraGroup.add(h);
      load(["assets/models/imp_support_lora.glb"], (m) => {
        loraTray.visible = false;
        m.traverse((o) => { if (o.isMesh) o.material = loraPrinted; });
        h.add(m);
        attachInteractiveMeshes(loraGroup, "lora");
      });
    }
    registerPart(DRONE_PARTS.find((p) => p.id === "lora"), loraGroup);
    load(["assets/models/lora_heltec32.glb"], (model) => replaceContent(loraHolder, model, "lora"));
    load(["assets/models/antenne_lora.glb"], (model) => {
      // on garde le ressort et son manchon ; le câble coaxial est redessiné jusqu'à la carte
      const caches = [];
      model.traverse((o) => { if (o.isMesh && ["fil_noir", "or"].includes(o.material.name)) caches.push(o); });
      caches.forEach((o) => o.removeFromParent());
      // modèle couché le long de x -> debout, ressort en haut (ou en bas dans la coque fermée)
      if (etanche) {
        model.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(V(0, 1, 0), V(-1, 0, 0), V(0, 0, 1)));
        model.position.copy(antBase).add(V(0.023, 0.119, 0.19));
      } else {
        model.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(V(0, -1, 0), V(1, 0, 0), V(0, 0, 1)));
        model.position.copy(antBase).sub(V(0.023, 0.119, -0.19));
      }
      replaceContent(antHolder, model, "lora");
    });

    const legsPrinted = printedMat();
    if (etanche) legsPrinted.color.setHex(0x1c1d1f); // TPU noir, assorti à la coque
    // Radiocommande posée au sol devant à gauche, loin des hélices et sous le texte,
    // façade tournée vers la vue par défaut (caméra en 3,35 ; 2,25 ; 3,55)
    const radioGroup = new THREE.Group();
    radioGroup.position.set(-0.95, -0.85, 1.7);
    radioGroup.rotation.y = Math.atan2(3.35 + 0.95, 3.55 - 1.7);
    const radioBox = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.3, 0.75), mats.pcbDark);
    radioBox.position.y = 0.15;
    radioGroup.add(radioBox);
    registerPart(DRONE_PARTS.find((p) => p.id === "radio"), radioGroup);
    load(["assets/models/radio_pocket.glb"], (model) => replaceContent(radioGroup, model, "radio"));

    // 13. Pieds d'atterrissage imprimés en TPU, sous les moteurs
    const legsGroup = new THREE.Group();
    const armBottom = geo.armTop - (cadSize === 10 ? 0.04 : 0.033);
    const legBottom = batGroup.position.y - packH - (etanche ? 0.09 : 0.045); // sous la batterie (ou sa cassette)
    motorMounts.forEach((m) => {
      const h = armBottom - legBottom;
      const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.014, h, 12), legsPrinted);
      leg.position.set(m.x, legBottom + h / 2, m.z);
      const pied = new THREE.Mesh(new THREE.SphereGeometry(0.022, 12, 8), legsPrinted);
      pied.scale.y = 0.55;
      pied.position.set(m.x, legBottom + 0.006, m.z);
      const embase = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.01, 20), legsPrinted);
      embase.position.set(m.x, armBottom - 0.006, m.z);
      legsGroup.add(leg, pied, embase);
    });
    if (cadSize === 10) {
      // jambes en ASA vissées sous les bras par les vis des moteurs, patins en TPU
      const fixe = [...legsGroup.children];
      const tpuPied = new THREE.MeshStandardMaterial({ color: 0x141416, roughness: 0.9 });
      const suffixe = etanche ? "_ferme" : "";
      const yBras = 0.001; // dessous du bras sous le moteur (relevé sur le châssis)
      const porte = motorMounts.map((m) => {
        const h = new THREE.Group();
        h.position.set(m.x, yBras, m.z);
        legsGroup.add(h);
        return h;
      });
      let charges = 0;
      [[`imp_pied_10${suffixe}`, legsPrinted], [`imp_patin_pied_10${suffixe}`, tpuPied]].forEach(([nom, mat]) => load([`assets/models/${nom}.glb`], (m) => {
        m.traverse((o) => { if (o.isMesh) o.material = mat; });
        porte.forEach((h, i) => h.add(i ? m.clone(true) : m));
        if (++charges === 2) fixe.forEach((c) => { c.visible = false; });
        attachInteractiveMeshes(legsGroup, "legs");
      }));
    }
    registerPart(DRONE_PARTS.find((p) => p.id === "legs"), legsGroup);

    // 14. Coque fermée anguleuse (version 10 pouces anti-pluie)
    if (etanche) {
      const coque = new THREE.Group();   // capot
      const fondG = new THREE.Group();   // fond, menton, rails, passe-bras du bas
      // forme du site (gardée cachée) : sert aux contrôles de placement et en attendant les pièces imprimées
      const body = angLoft(bodyKeys, shellMain(true), [glass, shellMain(true)]);
      body.userData.isBody = true;
      coque.add(body);
      // chaque pièce imprimée a son porte-pièce, créé tout de suite : le montage peut la déplacer avant qu'elle soit chargée
      const imp = (nom, grp, mat, part, pos, titre) => {
        const h = new THREE.Group();
        if (pos) h.position.copy(pos);
        if (titre) nommer(h, titre);
        grp.add(h);
        load([`assets/models/${nom}.glb`], (m) => {
          h.add(habiller(m, mat));
          attachInteractiveMeshes(grp, part);
        });
        return h;
      };
      const matCapot = shellMain();
      load(["assets/models/imp_capot.glb"], (m) => {
        body.children.forEach((c) => { c.visible = false; });
        coque.add(habiller(m, matCapot));
        attachInteractiveMeshes(coque, "coque");
      });
      const noir = shellAccent();
      imp("imp_fond", fondG, noir, "fond", null, "Fond de coque");
      pieces.menton = imp("imp_menton", fondG, noir, "fond", null, "Menton");
      pieces.rails = [-0.18, 0.18].map((x) => imp("imp_rail", fondG, noir, "fond", V(x, SHB, -0.255), "Rail de la cassette"));
      // passe-bras en TPU, en deux moitiés serrées entre capot et fond (posées avec le fond, autour des bras)
      const tpu = shellMat(new THREE.MeshStandardMaterial({ color: 0x121214, roughness: 0.85 }));
      pieces.pbBas = [0, 1, 2, 3].map((i) => imp(`imp_passe_bras_${i}_bas`, fondG, tpu, "fond", null, "Passe-bras en TPU (moitié basse)"));
      pieces.pbHaut = [0, 1, 2, 3].map((i) => imp(`imp_passe_bras_${i}_haut`, fondG, tpu, "fond", null, "Passe-bras en TPU (moitié haute)"));
      // hublots : disque de polycarbonate 2 mm, joint, bague vissée (3 vis M2)
      const inox = new THREE.MeshStandardMaterial({ color: 0x9a9ea4, metalness: 0.9, roughness: 0.3 });
      pieces.gache = imp("imp_gache_verrou", coque, noir, "coque", null, "Gâche du verrou de cassette");
      pieces.hublotAr = imp("imp_hublot_arriere", coque, glass, "coque", null, "Hublot arrière (polycarbonate 2 mm)");
      pieces.bagueAr = imp("imp_bague_hublot_arriere", coque, noir, "coque", null, "Bague du hublot arrière");
      pieces.visAr = imp("imp_vis_hublot_arriere", coque, inox, "coque", null, "Vis M2 du hublot arrière");
      pieces.hublotSol = imp("imp_hublot_sol", fondG, glass, "fond", null, "Hublot sol (polycarbonate 2 mm)");
      pieces.bagueSol = imp("imp_bague_hublot_sol", fondG, noir, "fond", null, "Bague du hublot sol");
      pieces.visSol = imp("imp_vis_hublot_sol", fondG, inox, "fond", null, "Vis M2 du hublot sol");
      // socle du LiDAR : assez haut pour que son plan de balayage passe au-dessus du radiateur
      const socle = new THREE.Group();
      socle.position.set(0, ROOF, LIDAR_Z);
      const socleFb = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.112, 0.06, 48), shellAccent());
      socleFb.position.y = 0.03;
      socle.add(socleFb);
      load(["assets/models/imp_socle_lidar.glb"], (m) => replaceContent(socle, habiller(m, noir), "coque"));
      pieces.socle = nommer(socle, "Socle du LiDAR");
      // prise Molex de la cassette, dans le menton
      const yCarte = batGroup.position.y - 0.045;
      const molex = new THREE.Group();
      molex.position.set(0, yCarte, 0.29 + 0.0645);
      molex.add(new THREE.Mesh(new THREE.BoxGeometry(0.182, 0.059, 0.129), new THREE.MeshStandardMaterial({ color: 0x1a1a1c, roughness: 0.6 })));
      load(["assets/models/molex_poweredge.glb"], (m) => replaceContent(molex, m, "fond"));
      const pcbBaie = new THREE.Mesh(new THREE.BoxGeometry(0.21, 0.07, 0.01), new THREE.MeshStandardMaterial({ color: 0x1b5e3a, roughness: 0.5 }));
      pcbBaie.position.set(0, yCarte, 0.425);
      const prise = nommer(new THREE.Group(), "Prise Molex de la cassette");
      prise.add(molex, pcbBaie);
      fondG.add(prise);
      pieces.prise = prise;
      registerPart(DRONE_PARTS.find((p) => p.id === "fond"), fondG);
      // presse-étoupes : écrou hexagonal + dôme, le câble passe au centre
      const presse = (pos, axe, d = 12) => {
        const g = new THREE.Group();
        const m = shellAccent();
        const s = d / 12; // presse-étoupe M12 : écrou de 15 mm sur plats
        const ecrou = new THREE.Mesh(new THREE.CylinderGeometry(0.057 * s, 0.057 * s, 0.025 * s, 6), m);
        ecrou.position.y = 0.0125 * s;
        const dome = new THREE.Mesh(new THREE.CylinderGeometry(0.033 * s, 0.045 * s, 0.05 * s, 24), m);
        dome.position.y = 0.05 * s;
        g.add(ecrou, dome);
        g.position.copy(pos);
        g.quaternion.setFromUnitVectors(V(0, 1, 0), axe);
        return g;
      };
      const presses = [presse(V(0.13, ROOF, LIDAR_Z + 0.11), V(0, 1, 0))]; // câble du LiDAR (M12)
      // radiateur : le Pi y est relié par un bloc d'alu et un pad thermique, la chaleur sort sans ouvrir la coque
      const radiateur = new THREE.Group();
      const alu = shellMat(new THREE.MeshStandardMaterial({ color: 0x222427, roughness: 0.5, metalness: 0.7 }));
      // semelle 60,6 x 63,6 mm : ailettes au centre, rebords de 6 mm sur les côtés pour les 4 vis
      const semelle = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.012, 0.42), alu);
      semelle.position.y = ROOF + 0.006;
      radiateur.add(semelle);
      // ailettes de 18 mm : le Pi reste sous 80 °C en vol au soleil (bilan_masse_thermique.py) ;
      // leur sommet (0,571) reste sous le plan de balayage du LiDAR (0,634)
      for (let i = 0; i < 14; i++) {
        const ailette = new THREE.Mesh(new THREE.BoxGeometry(0.006, 0.119, 0.4), alu);
        ailette.position.set(-0.156 + i * 0.024, ROOF + 0.012 + 0.0595, 0);
        radiateur.add(ailette);
      }
      // bloc d'alu posé sur les ailettes de l'Active Cooler, du côté opposé au ventilateur (pad souple de 1,5 mm),
      // monté jusqu'à la semelle du radiateur à travers l'ouverture du toit
      const pontMat = new THREE.MeshStandardMaterial({ color: 0x2a2c30, roughness: 0.45, metalness: 0.7 });
      const ailettesCooler = geo.deckTop + 0.1246; // bout des ailettes de l'Active Cooler (modèle officiel)
      // décalé vers -x : les nappes des caméras montent de leurs prises à x = 0,09
      const pad = new THREE.Mesh(new THREE.BoxGeometry(0.215, 0.01, 0.13), new THREE.MeshStandardMaterial({ color: 0x8f949a, roughness: 0.9 }));
      pad.position.set(-0.0255, ailettesCooler + 0.005, -0.04);
      const pont = new THREE.Mesh(new THREE.BoxGeometry(0.21, ROOF - ailettesCooler - 0.01, 0.12), pontMat);
      pont.position.set(-0.025, (ROOF + ailettesCooler + 0.01) / 2, -0.04);
      radiateur.add(pont, pad);
      radiateur.position.z = 0.0;
      presses.forEach((g) => nommer(g, "Presse-étoupe M12 (LiDAR)"));
      pieces.presses = presses;
      pieces.radiateur = nommer(radiateur, "Radiateur");
      coque.add(...presses, socle, radiateur);
      registerPart(DRONE_PARTS.find((p) => p.id === "coque"), coque);
    }

    load(["assets/models/battery_21700_6s2p.glb"], (model) => {
      model.scale.set(1, e, 1); // le haut du pack reste contre la sangle
      // boîtier centré, reculé pour la caméra sol ; dans la cassette, c'est l'ensemble pack + câbles qui est centré
      model.position.set(etanche ? 0 : 0.042, 0, -0.25);
      replaceContent(packHolder, model, "battery");
    });

    // 15. Câblage : visible seulement quand le drone est monté
    const wireMats = {};
    const wireMat = (c) => (wireMats[c] ??= new THREE.MeshStandardMaterial({ color: c, roughness: 0.55, metalness: 0.05 }));
    const wire = (pts, r, c) =>
      new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), Math.max(24, pts.length * 14), r, 7), wireMat(c));
    // plusieurs fils côte à côte, décalés selon "side"
    const bundle = (pts, r, colors, side) => colors.map((c, i) => {
      const k = (i - (colors.length - 1) / 2) * r * 2.1;
      return wire(pts.map((p) => p.clone().addScaledVector(side, k)), r, c);
    });
    // nappe plate (caméras CSI) : largeur portée par "side", surface visible des deux côtés
    const ribbonMat = new THREE.MeshStandardMaterial({ color: 0xe8e4d8, roughness: 0.6, side: THREE.DoubleSide });
    // nappe le long de points, avec la normale du plat à chaque point (la largeur est dans le plan, perpendiculaire au trajet)
    // et une largeur qui passe de w0 (côté Pi : 22 broches au pas de 0,5) à w1 (côté caméra : 15 broches au pas de 1)
    const nappe = (pts, normales, w0, w1) => {
      const curve = new THREE.CatmullRomCurve3(pts, false, "centripetal");
      const N = 120;
      const pos = [], idx = [];
      let prev = null;
      for (let i = 0; i <= N; i++) {
        const u = i / N;
        const q = curve.getPointAt(u), T = curve.getTangentAt(u);
        const f = u * (normales.length - 1), k = Math.min(normales.length - 2, Math.floor(f));
        const nrm = normales[k].clone().lerp(normales[k + 1], f - k).normalize();
        const side = new THREE.Vector3().crossVectors(T, nrm).normalize();
        if (prev && side.dot(prev) < 0) side.negate();
        prev = side;
        const w = (w0 + (w1 - w0) * u) / 2;
        pos.push(...q.clone().addScaledVector(side, -w).toArray(), ...q.clone().addScaledVector(side, w).toArray());
        if (i) idx.push(2 * i - 2, 2 * i - 1, 2 * i, 2 * i - 1, 2 * i + 1, 2 * i);
      }
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
      g.setIndex(idx);
      g.computeVertexNormals();
      return new THREE.Mesh(g, ribbonMat);
    };
    const RED = 0xc0262a, BLACK = 0x17181b, YEL = 0xe3b23c, WHITE = 0xe9e9e4, BLUE = 0x2d5fa8, GREEN = 0x2f8a4b;
    const deck = geo.deckTop;
    const belly = geo.bellyY;
    const xtY = batGroup.position.y - 0.163 * e; // prise XT60 du pack
    const cables = new THREE.Group();
    const X = V(1, 0, 0), Z = V(0, 0, 1);

    // puissance : prise XT60 de la batterie -> variateur
    if (etanche) {
      // de la carte de la prise Molex, par le fond de la coque, jusqu'au variateur
      const yC = batGroup.position.y - 0.045;
      cables.add(...bundle([V(0.04, yC, 0.43), V(0.05, yC + 0.05, 0.44), V(0.08, 0.0, 0.36), V(0.11, 0.05, 0.2), V(0.12, 0.07, 0.12)], 0.011, [RED, BLACK], X));
      cables.add(...bundle([V(-0.05, yC, 0.43), V(-0.05, yC + 0.05, 0.44), V(-0.05, 0.02, 0.33), V(-0.05, 0.15, 0.12)], 0.004, [YEL, WHITE], X)); // signaux : présence batterie, anti-étincelle
    } else {
      // XT60 mâle du drone, enfiché sur le XT60 femelle du pack (côté source = femelle)
      const xtM = new THREE.Group();
      xtM.position.set(0.264, xtY, -0.228 + 0.0675);
      xtM.add(new THREE.Mesh(new THREE.BoxGeometry(0.053, 0.108, 0.135), new THREE.MeshStandardMaterial({ color: 0xe0b21c, roughness: 0.5 })));
      load(["assets/models/xt60_m.glb"], (m) => replaceContent(xtM, m, "battery"));
      cables.add(xtM);
      cables.add(...bundle([V(0.264, xtY, -0.09), V(0.26, xtY + 0.03, -0.02), V(0.27, belly + 0.02, 0.0), V(0.24, 0.06, -0.06), V(0.15, 0.065, -0.1)], 0.011, [RED, BLACK], Z));
    }
    // variateur -> moteurs : trois fils à plat au milieu du dessus de chaque bras (l'axe du bras ne passe pas par le centre :
    // il est relevé sur le modèle du châssis), ils traversent la coque dans le passe-bras avec lui
    const brasZ = cadSize === 10 ? 0.3825 : 0.367;
    motorMounts.forEach((m) => {
      const a = V(0.3 * m.sx, 0, brasZ * m.sz);
      const dir = V(m.x, 0, m.z).sub(a).normalize();
      const side = V(-dir.z, 0, dir.x);
      const L = V(m.x, 0, m.z).sub(a).length();
      const at = (t, y) => a.clone().addScaledVector(dir, t).setY(y);
      const y = geo.armTop + 0.0058;
      cables.add(...bundle([V(m.sx * 0.15, 0.06, m.sz * 0.1), at(-0.1, y + 0.012), at(0.02, y), at(L * 0.5, y), at(L - 0.16, y), at(L - 0.08, y + 0.025)], 0.0055, [BLACK, BLACK, BLACK], side));
    });
    // variateur -> convertisseur 5 V -> Raspberry Pi (alimentation séparée)
    cables.add(...bundle([V(0.12, 0.06, -0.12), V(0.02, 0.05, -0.2), V(-0.08, 0.035, -0.24), V(-0.08, belly + 0.034, -0.265)], 0.006, [RED, BLACK], X));
    cables.add(...bundle([V(-0.1, belly + 0.034, -0.265), V(-0.18, 0.08, -0.24), V(-0.21, 0.19, -0.15), V(-0.205, deck + 0.1, -0.02), V(-0.16, deck + 0.1, 0.02)], 0.006, [RED, BLACK], Z));
    // contrôleur de vol <-> Raspberry Pi (liaison série, consignes de vol)
    cables.add(...bundle([V(-0.05, 0.17, 0.06), V(-0.14, 0.2, 0.1), V(-0.21, 0.21, 0.1), V(-0.205, deck + 0.1, 0.08), V(-0.16, deck + 0.1, 0.07)], 0.004, [YEL, GREEN, BLACK], Z));
    // GPS -> contrôleur, le long du mât
    {
      const zG = gpsGroup.position.z;
      cables.add(...bundle([V(0, deck + 0.02 + mastH, zG), V(0, deck + 0.02 + mastH * 0.5, zG), V(0, deck - 0.01, zG), V(0.03, deck - 0.05, zG + 0.06), V(0.07, 0.17, -0.3), V(0.09, 0.165, -0.12)], 0.0035, [RED, BLACK, YEL, WHITE], X));
    }
    // récepteur radiocommande -> contrôleur
    cables.add(...bundle([V(0.075, belly + 0.028, -0.315), V(0.09, 0.07, -0.24), V(0.12, 0.15, -0.16), V(0.12, 0.165, -0.11)], 0.004, [RED, BLACK, YEL, WHITE], X));
    // caméras -> Raspberry Pi : nappes plates
    // Pi 5 : deux prises MIPI à insertion verticale, côté HDMI, entre les ports HDMI et les USB (relevées sur le modèle officiel)
    const fente = piGroup.position.y + 0.007, xF = 0.131;
    const Zn = V(0, 0, 1), Yn = V(0, 1, 0);
    // caméra sol (prise CAM/DISP 1) : monte de la prise, passe le bord de la carte, descend le long du Pi hors des plaques,
    // file vers l'avant au-dessus des bras et des fils moteur, puis passe sous la plaque du bas jusqu'à la prise de la caméra
    {
      const zP = -0.04;
      const yC = nadirGroup.position.y + 0.0254, zC = nadirGroup.position.z - 0.075;
      cables.add(nappe([
        V(xF, fente, zP), V(xF, fente + 0.03, zP), V(xF + 0.03, fente + 0.05, zP), V(0.2, fente + 0.035, zP),
        V(0.205, deck - 0.06, zP + 0.01), V(0.2, 0.09, zP + 0.07), V(0.2, 0.078, 0.2), V(0.2, 0.07, zC - 0.12),
        V(0.2, yC + 0.01, zC - 0.065), V(0.12, yC, zC - 0.06), V(0.03, yC, zC - 0.05), V(0, yC, zC - 0.02), V(0, yC, zC)
      ], [Zn, Zn, Zn, Zn, Zn, V(0, 0.7, 0.7), Yn, Yn, Yn, Yn, Yn, Yn, Yn], 0.079, 0.106));
    }
    // caméra arrière (prise CAM/DISP 0) : sort par le haut de la carte, remonte sous le toit, file vers l'avant
    // au-dessus du GPS (décalée sur la droite) et des ports USB, puis plonge dans la prise
    {
      const zP = -0.084;
      const yC = rearGroup.position.y + 0.084, zC = rearGroup.position.z + 0.003;
      const haut = Math.max(0.395, fente + 0.09);
      const plat = V(0, 0.913, -0.408), nCam = V(0, -0.408, -0.913);
      // elle se décale vers la droite derrière le GPS (z < -0,75), puis file à x = 0,14 : le GPS s'arrête à x = 0,08
      const xR = 0.14;
      cables.add(nappe([
        V(0, yC, zC), V(0, yC, zC).addScaledVector(plat, 0.04), V(0.06, yC + 0.1, zC - 0.012), V(xR, yC + 0.17, zC - 0.005),
        V(xR, haut - 0.01, zC + 0.04), V(xR, haut, zC + 0.12), V(xR, haut, zP - 0.12), V(xF, haut - 0.015, zP - 0.03),
        V(xF, fente + 0.035, zP), V(xF, fente, zP)
      ], [nCam, nCam, nCam, V(0, 0.3, -0.9), V(0, 0.7, -0.6), Yn, Yn, V(0, 0.6, -0.8), Zn, Zn], 0.106, 0.079));
    }
    // télémètre laser -> USB du Pi
    if (etanche) {
      // du LiDAR sur le toit au port USB du Pi, à travers un presse-étoupe du toit
      // sort du LiDAR, descend dans le presse-étoupe (à l'abri du chapeau), puis va à l'USB du Pi
      cables.add(wire([V(0.07, ROOF + 0.075, LIDAR_Z + 0.08), V(0.115, ROOF + 0.06, LIDAR_Z + 0.105), V(0.13, ROOF + 0.03, LIDAR_Z + 0.11), V(0.13, ROOF - 0.012, LIDAR_Z + 0.11), V(0.07, ROOF - 0.018, LIDAR_Z + 0.11), V(0.03, ROOF - 0.03, -0.33), V(0.03, deck + 0.12, -0.33), V(0.06, deck + 0.1, -0.3)], 0.009, BLACK));
    } else {
      cables.add(wire([V(0.1, deck + 0.05, 0.34), V(0.2, deck + 0.025, 0.24), V(0.205, deck + 0.02, -0.1), V(0.2, deck + 0.05, -0.31), V(0.1, deck + 0.1, -0.33), V(0.06, deck + 0.1, -0.3)], 0.009, BLACK));
    }
    // radio LoRa -> USB du Pi
    cables.add(wire([V(-0.17, deck + 0.105, -0.44), V(-0.205, deck + 0.12, -0.4), V(-0.16, deck + 0.125, -0.34), V(-0.08, deck + 0.105, -0.32), V(-0.075, deck + 0.1, -0.3)], 0.008, BLUE));
    cables.traverse((o) => { o.castShadow = true; });
    cablesGroup = cables;
    droneRoot.add(cables);

    // ---------- montage pièce par pièce : ordre réel, trajectoire, fixation ----------
    // construit au lancement du montage : certaines pièces (chapeau du LiDAR) n'existent qu'une fois leur modèle chargé
    constructeurEtapes = () => {
      const pg = partGroups;
      const bas = V(0, -1, 0), haut = V(0, 1, 0);
      const vis = (pts, n, d = 3, L = 0.06, type = "bombee") => pts.map((p) => ({ p, n, d, L, type }));
      // dessous du châssis à la verticale d'un point (lancer de rayon sur le modèle chargé)
      const rc = new THREE.Raycaster();
      const basChassis = (x, z, defaut) => {
        const M = [];
        pg.frame.traverse((o) => { if (o.isMesh) M.push(o); });
        pg.frame.updateMatrixWorld(true);
        rc.set(new THREE.Vector3(x, -2, z), new THREE.Vector3(0, 1, 0));
        const h = rc.intersectObjects(M, false).filter((k) => k.point.y < 0.2);
        return h.length ? droneRoot.worldToLocal(h[0].point.clone()).y : defaut;
      };
      // pièce entière : elle arrive le long de son décalage d'éclaté (raccourci s'il est grand)
      const bloc = (id, off) => {
        const g = pg[id];
        if (!g) return null;
        const o = off || g.userData.explodeOffset.clone();
        if (o.length() < 0.05) o.set(0, 0.5, 0);
        if (o.length() > 1.1) o.setLength(1.1);
        return { o: g, off: o };
      };
      const sous = (obj, off, extra = {}) => (obj ? { o: obj, off, ...extra } : null);
      const armBottom = geo.armTop - (cadSize === 10 ? 0.04 : 0.033);
      // 4 vis M3 sous chaque moteur : trous du bras en croix à 11 mm du centre (relevés sur le châssis)
      const visMoteurs = [];
      motorMounts.forEach((m) => {
        const yb = basChassis(m.x + 0.035, m.z + 0.035, armBottom);
        [[0.072, 0], [-0.072, 0], [0, 0.072], [0, -0.072]].forEach(([dx, dz]) => visMoteurs.push(V(m.x + dx, yb, m.z + dz)));
      });
      // contrôleur de vol : une vis M3 dans chaque silentbloc (les silentblocs du modèle donnent les trous)
      const visStack = () => {
        const out = [];
        pg.stack.updateMatrixWorld(true);
        pg.stack.traverse((o) => {
          if (!o.isMesh || o.material.name !== "mat_9") return;
          const b = new THREE.Box3().setFromObject(o);
          const c = droneRoot.worldToLocal(b.getCenter(new THREE.Vector3()));
          out.push(V(c.x, droneRoot.worldToLocal(b.max.clone()).y, c.z));
        });
        if (!out.length) [-1, 1].forEach((a) => [-1, 1].forEach((k) => out.push(V(a * 0.1, pg.stack.position.y + 0.1, k * 0.1))));
        return vis(out, haut, 3, 0.05);
      };
      // Raspberry Pi : 4 vis M2,5 sur les entretoises laiton, tête sur le dessus de la carte
      const visPi = () => vis([[3.5, 3.5], [61.5, 3.5], [3.5, 52.5], [61.5, 52.5]].map(([bx, by]) =>
        V(-(by - 28) * 0.0066, pg.pi5.position.y + PI_PCB + 0.0106, -(bx - 42.5) * 0.0066)), haut, 2.5, 0.04);
      const visLidar = () => {
        const b = boiteDans(pg.lidar, droneRoot), c = b.getCenter(V(0, 0, 0));
        return vis([0, 1, 2, 3].map((k) => V(c.x + 0.095 * Math.cos(Math.PI / 4 + k * Math.PI / 2), b.min.y, c.z + 0.095 * Math.sin(Math.PI / 4 + k * Math.PI / 2))), bas, 2.5, 0.04);
      };
      // moteurs + jambes : en 10 pouces, les 4 vis de chaque moteur traversent la semelle de la jambe et le bras
      const yVisMoteur = C10 ? 0.001 - 0.02 : null;
      const visMot = C10 ? vis(visMoteurs.map((p) => V(p.x, yVisMoteur, p.z)), bas, 3, 0.093) : vis(visMoteurs, bas, 3, 0.04);
      const etapeMoteurs = () => C10
        ? etape("Moteurs et jambes", "le moteur par-dessus, la jambe par-dessous, 4 vis M3 × 14 traversent la jambe et le bras", [bloc("propulsion"), bloc("legs", V(0, -0.5, 0))], { vis: visMot })
        : etape("Moteurs", "vissés sur les bras (4 vis M3 chacun)", [bloc("propulsion")], { vis: visMot });
      // caméra sol (10 pouces) : la platine est serrée par les vis des deux entretoises avant (têtes fraisées)
      const visOreilles = C10 ? vis([-0.1307, 0.1307].map((x) => V(x, pg.cam_nadir.userData.basePos.y + 0.024, 0.5744)), bas, 3, 0.06, "fraisee") : [];
      const visGps = C10 ? vis([-0.0494, 0.0494].map((x) => V(x, 0.23 + 0.016, pg.gps.userData.basePos.z)), haut, 2.5, 0.035) : [];
      const E = [];
      const etape = (nom, action, objs, extra = {}) => {
        const o = objs.filter(Boolean);
        if (o.length) E.push({ nom, action, objs: o, ...extra });
      };
      const P = pieces;
      if (etanche) {
        const W = (z) => keyAt(bodyKeys, z).W;
        const axeAr = V(0, -0.408, -0.913);
        etape("Fond de coque", "posé sur l'établi", [bloc("fond", V(0, -0.5, 0))]);
        // vis fraisées : la tête est noyée dans l'âme du rail, rien ne dépasse de la face où glisse la cassette
        etape("Rails de la cassette", "vissés sous le fond (6 vis M3 fraisées, têtes noyées)", P.rails.map((r) => sous(r, V(0, -0.35, 0))),
          { vis: vis([-0.18, 0.18].flatMap((x) => [-0.655, -0.255, 0.145].map((z) => V(x, SHB - 0.0264, z))), bas, 3, 0.04, "fraisee"), repere: pg.fond });
        etape("Menton", "vissé sous le fond (4 vis M3)", [sous(P.menton, V(0, -0.35, 0))],
          { vis: vis([-0.125, 0.125].flatMap((x) => [0.31, 0.63].map((z) => V(x, SHB - 0.015, z))), bas), repere: pg.fond });
        etape("Hublot sol", "disque de polycarbonate posé dans son logement, sur son joint", [sous(P.hublotSol, V(0, -0.3, 0))]);
        etape("Bague du hublot sol", "serrée par 3 vis M2", [sous(P.bagueSol, V(0, -0.35, 0)), sous(P.visSol, V(0, -0.25, 0), { retard: 0.5 })]);
        etape("Prise Molex", "clipsée dans le menton, par l'intérieur", [sous(P.prise, V(0, 0.4, 0))], { clip: true });
        etape("Passe-bras du bas (×4)", "posés dans les encoches du fond", P.pbBas.map((o) => sous(o, V(0, 0.3, 0))), { clip: true });
        etape("Châssis carbone", "posé dans le fond, vissé sur les 4 pions (M3)", [bloc("frame", V(0, 0.7, 0))],
          { vis: vis([-0.1, 0.1].flatMap((x) => [-0.2, 0.2].map((z) => V(x, SHB + 0.022, z))), bas, 3, 0.07) });
        etapeMoteurs();
        etape("Contrôleur de vol", "empilé sur les entretoises, serré par 4 vis M3", [bloc("stack", V(0, 0.6, 0))], { vis: visStack });
        etape("Raspberry Pi 5", "vissé sur ses entretoises laiton (4 vis M2,5)", [bloc("pi5", V(0, 0.7, 0))], { vis: visPi });
        etape("Caméra sol", "vissée sous sa platine (4 vis M2), platine serrée par les vis des entretoises avant", [bloc("cam_nadir", V(0, -0.5, 0.2)), sous(P.visNadir, V(0, -0.2, 0), { retard: D.trajet })], { vis: visOreilles });
        etape("Caméra arrière", "support clipsé sur les entretoises arrière, caméra tenue par 2 vis M2 en haut, le bas posé dans une lèvre", [bloc("cam_rear", V(0, 0.2, -0.6)), sous(P.visArr, V(0, -0.2, 0), { retard: D.trajet })], { vue: V(0.6, 0.5, -1) });
        etape("Module GPS", "mât vissé sur la plaque (2 vis M2,5), module collé sur son plateau", [bloc("gps", V(0, 0.7, -0.3))], { vis: visGps });
        etape("Récepteur de radiocommande", "branché sur le contrôleur de vol", [bloc("elrs")], { clip: true });
        etape("Convertisseur 5 V", "collé sur la plaque (adhésif double face)", [bloc("bec")], { clip: true });
        etape("Radio LoRa", "plateau collé sur la plaque (adhésif VHB), carte enfichée, antenne dans son anneau", [bloc("lora")], { clip: true });
        etape("Câblage", "batterie, moteurs, caméras et radios branchés", [sous(cablesGroup, V(0, 0, 0))]);
        etape("Passe-bras du haut (×4)", "posés sur les bras", P.pbHaut.map((o) => sous(o, V(0, 0.3, 0))), { clip: true });
        etape("Capot", "préparé à côté, avant de le fermer", [bloc("coque", V(0, 1.0, 0))], { parque: true });
        etape("Gâche du verrou", "vissée sous la queue (2 vis M2 fraisées)", [sous(P.gache, V(0, -0.25, 0))],
          { vis: vis(GACHE_VIS.map(([x, z]) => V(x, SHB - 0.0117, z)), bas, 2, 0.04, "fraisee"), repere: pg.coque, elev: -0.25 });
        const vueArriere = V(0.55, 0.1, -1);
        etape("Hublot arrière", "disque de polycarbonate posé sur son joint", [sous(P.hublotAr, axeAr.clone().multiplyScalar(0.3))], { vue: vueArriere });
        etape("Bague du hublot arrière", "serrée par 3 vis M2", [sous(P.bagueAr, axeAr.clone().multiplyScalar(0.42)), sous(P.visAr, axeAr.clone().multiplyScalar(0.25), { retard: 0.5 })], { vue: vueArriere });
        etape("Presse-étoupe", "vissé dans le toit (M12), câble du LiDAR passé", (P.presses || []).map((g) => sous(g, V(0, 0.3, 0), { tourner: true })));
        etape("Socle du LiDAR", "3 vis M3 par l'intérieur du capot, dans les inserts du socle", [sous(P.socle, V(0, 0.35, 0))],
          { vis: vis([0, 1, 2].map((k) => V(0.075 * Math.cos(2 * Math.PI * k / 3), ROOF - 0.0106, LIDAR_Z + 0.075 * Math.sin(2 * Math.PI * k / 3))), bas, 3, 0.04), repere: pg.coque });
        etape("Radiateur", "4 vis M3 dans les inserts du toit ; son bloc d'alu appuie sur l'Active Cooler du Pi à travers un pad thermique", [sous(P.radiateur, V(0, 0.4, 0))],
          { vis: vis(RAD_VIS.map(([x, z]) => V(x, ROOF + 0.012, z)), haut, 3, 0.04), repere: pg.coque });
        etape("Capot fermé", "la lèvre du fond entre dans la feuillure, 6 vis M3 par-dessous", [{ o: pg.coque }],
          { vis: vis([-0.62, -0.05, 0.6].flatMap((z) => [-1, 1].map((sx) => V(sx * (W(z) - 0.034), SHB + 0.022, z))), bas, 3, 0.09) });
        etape("LiDAR", "vissé sur son socle (4 vis M2,5)", [bloc("lidar", V(0, 0.6, 0))], { vis: visLidar, elev: 0.4 });
        etape("Chapeau du LiDAR", "clipsé au-dessus", [sous(P.chapeau, V(0, 0.35, 0))], { clip: true });
        etape("Cassette", "bac préparé à côté, retourné", [{ o: pg.battery, off: batterySwapOffset(1) }], { parque: true });
        etape("Verrou de cassette", "loquet, ressort, puis plaque de retenue (2 vis M2), par le dessous",
          [sous(P.verrou, V(0, -0.3, 0)), sous(P.ressort, V(0, -0.3, 0), { retard: 0.35 }), sous(P.plaqueVerrou, V(0, -0.3, 0), { retard: 0.7 })],
          { vis: vis([-0.036, 0.036].map((x) => V(x, -0.0736, -0.842)), bas, 2, 0.03), repere: pg.battery, elev: -0.25, vue: V(0.7, -0.3, -1) });
        etape("Pack 6S2P", "glissé dans le bac par dessous, branché à la languette", [sous(P.pack, V(0, -0.45, 0)), sous(P.fils, V(0, -0.45, 0))], { elev: -0.2 });
        etape("Couvercle de cassette", "fermé par dessous (4 vis M3 dans des inserts)", [sous(P.couvercle, V(0, -0.35, 0))],
          { vis: vis([-0.24, 0.24].flatMap((x) => [-0.68, 0.2].map((z) => V(x, -packH - 0.02, z))), bas, 3, 0.04), repere: pg.battery });
        etape("Cassette", "glissée sur les rails : la languette passe la gâche et fait « clic »", [{ o: pg.battery, via: [batterySwapOffset(0.55)] }], { clip: true, vue: V(1, 0.15, -0.6) });
      } else {
        etape("Châssis carbone", "plaques et bras assemblés", [bloc("frame", V(0, 0.5, 0))]);
        etapeMoteurs();
        etape("Contrôleur de vol", "empilé sur les entretoises, serré par 4 vis M3", [bloc("stack")], { vis: visStack });
        etape("Raspberry Pi 5", "vissé sur ses entretoises laiton (4 vis M2,5)", [bloc("pi5")], { vis: visPi });
        etape("LiDAR", "vissé sur la plaque (4 vis M2,5)", [bloc("lidar")], { vis: visLidar });
        etape("Caméra sol", "vissée sous sa platine (4 vis M2)", [bloc("cam_nadir"), sous(P.visNadir, V(0, -0.2, 0), { retard: D.trajet })], { vis: visOreilles });
        etape("Caméra arrière", C10 ? "support clipsé sur les entretoises arrière, caméra tenue par 2 vis M2 en haut, le bas posé dans une lèvre" : "vissée sur sa platine inclinée (4 vis M2)", [bloc("cam_rear"), sous(P.visArr, V(0, -0.2, 0), { retard: D.trajet })], { vue: V(0.6, 0.5, -1) });
        etape("Module GPS", C10 ? "mât vissé sur la plaque (2 vis M2,5), module collé" : "mât vissé sur la plaque, module collé", [bloc("gps")], C10 ? { vis: visGps } : { clip: true });
        etape("Récepteur de radiocommande", "branché sur le contrôleur de vol", [bloc("elrs")], { clip: true });
        etape("Convertisseur 5 V", "collé sur la plaque", [bloc("bec")], { clip: true });
        etape("Radio LoRa", "plateau collé sur la plaque (adhésif VHB), carte enfichée dans les barrettes", [bloc("lora")], { clip: true });
        etape("Batterie", "sanglée sous le châssis", [bloc("battery"), strapRef && strapRef.children.length ? { o: strapRef, off: pg.battery.userData.explodeOffset.clone().setLength(Math.min(1.1, pg.battery.userData.explodeOffset.length())) } : null], { clip: true });
        etape("Câblage", "tout est branché", [sous(cablesGroup, V(0, 0, 0))]);
        if (!C10) etape("Pieds d'atterrissage", "emboîtés sous les bras", [bloc("legs")], { clip: true });
      }
      return E;
    };

    applyExplodeState(explodeFactor);
    renderPartsSidebar();
    ["btn-shell-view", "btn-shell-color"].forEach((id) => {
      const b = document.getElementById(id);
      if (b) b.hidden = !etanche;
    });
  }


  function applyExplodeState(factor) {
    DRONE_PARTS.forEach((p) => {
      const grp = partGroups[p.id];
      if (!grp) return;
      grp.position.copy(grp.userData.basePos).addScaledVector(grp.userData.explodeOffset, factor);
      if (p.id === "battery") {
        grp.position.add(batterySwapOffset(batterySwap));
        // le loquet s'enfonce de 3 mm : pouce sur le bouton au début du retrait, rampe de la gâche en fin de remise
        if (verrouCassette) {
          const e = (t) => t * t * (3 - 2 * t);
          const k = e(Math.min(1, Math.max(0, batterySwap / 0.02))) * (1 - e(Math.min(1, Math.max(0, (batterySwap - 0.12) / 0.04))));
          verrouCassette.loquet.position.y = -0.02 * k;
          verrouCassette.ressort.scale.y = 1 - 0.5 * k;
          verrouCassette.ressort.position.y = verrouCassette.ressort.userData.base * 0.5 * k;
        }
      }
    });

    guideLines.forEach((line) => {
      line.visible = factor > 0.04 && !isole;
    });
    // les câbles relient des pièces fixes : on ne les montre que drone monté
    if (cablesGroup) cablesGroup.visible = factor < 0.02 && !isole;

  }

  // ---------- montage pièce par pièce ----------
  const acier = new THREE.MeshStandardMaterial({ color: 0x8f949a, metalness: 0.9, roughness: 0.3 });
  const empreinteMat = new THREE.MeshStandardMaterial({ color: 0x141517, roughness: 0.6 });
  const visTemp = [];
  const flashs = [];
  const D = { apparition: 0.35, trajet: 0.95, vis: 1.0, clip: 0.45, pose: 0.25, pause: 0.35 };
  const clamp01 = (t) => Math.max(0, Math.min(1, t));
  const easeIO = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const easeBack = (t) => 1 + 2.70158 * Math.pow(t - 1, 3) + 1.70158 * Math.pow(t - 1, 2);
  const sansHalo = (m) => m === mats.fovCone || m === mats.lidarSweep || m === mats.guideLine;

  // boîte des maillages d'une pièce (sans les cônes de visée ni les vitres), dans le repère donné
  const _inv = new THREE.Matrix4(), _b = new THREE.Box3();
  function boiteDans(obj, repere) {
    obj.updateMatrixWorld(true);
    if (repere) repere.updateMatrixWorld(true);
    const box = new THREE.Box3();
    if (repere) _inv.copy(repere.matrixWorld).invert();
    obj.traverse((o) => {
      if (!o.isMesh || !o.geometry || sansHalo(o.material)) return;
      if (o.material && o.material.transparent && o.material.opacity < 0.5 && !o.material.userData.coque) return;
      if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
      _b.copy(o.geometry.boundingBox).applyMatrix4(o.matrixWorld);
      if (repere) _b.applyMatrix4(_inv);
      box.union(_b);
    });
    return box;
  }

  function creerVis(d, L, type = "bombee") {
    const s = d / 3;
    const g = new THREE.Group();
    if (type === "fraisee") {
      // tête conique à 90° : sa face plate affleure au point de pose, le cône est noyé dans la pièce
      const tete = new THREE.Mesh(new THREE.CylinderGeometry(0.0185 * s, 0.0098 * s, 0.0086 * s, 18), acier);
      tete.position.y = -0.0043 * s;
      const empreinte = new THREE.Mesh(new THREE.CylinderGeometry(0.008 * s, 0.008 * s, 0.003, 6), empreinteMat);
      empreinte.position.y = 0.0006;
      const tige = new THREE.Mesh(new THREE.CylinderGeometry(0.0098 * s, 0.0098 * s, L, 10), acier);
      tige.position.y = -L / 2;
      g.add(tete, empreinte, tige);
      return g;
    }
    const tete = new THREE.Mesh(new THREE.CylinderGeometry(0.018 * s, 0.018 * s, 0.02 * s, 18), acier);
    tete.position.y = 0.01 * s;
    const empreinte = new THREE.Mesh(new THREE.CylinderGeometry(0.008 * s, 0.008 * s, 0.003, 6), empreinteMat);
    empreinte.position.y = 0.02 * s + 0.0005;
    const tige = new THREE.Mesh(new THREE.CylinderGeometry(0.0098 * s, 0.0098 * s, L, 10), acier);
    tige.position.y = -L / 2;
    g.add(tete, empreinte, tige);
    return g;
  }

  function flash(centre, rayon) {
    const m = new THREE.Mesh(new THREE.RingGeometry(0.92, 1, 48), new THREE.MeshBasicMaterial({ color: 0x2f8a4c, transparent: true, opacity: 0.8, depthTest: false, side: THREE.DoubleSide }));
    m.position.copy(centre);
    m.renderOrder = 10;
    m.userData = { t: 0, r: Math.max(0.08, rayon) };
    scene.add(m);
    flashs.push(m);
  }

  let montage = null;
  const majBoutonsMontage = () => {
    const b = document.getElementById("btn-3d-assemble");
    if (b) b.textContent = montage ? "Arrêter le montage" : "Voir le montage";
    const n = document.getElementById("btn-montage-suivant");
    if (n) n.hidden = !montage;
  };

  function demarrerMontage() {
    const sw = document.getElementById("btn-battery-swap");
    if (sw) sw.textContent = "Retirer la batterie";
    etapesMontage = constructeurEtapes();
    if (!etapesMontage.length) return;
    selectPart(null);
    batterySwap = batterySwapTarget = 0;
    explodeFactor = targetExplode = 0;
    applyExplodeState(0);
    const etats = new Map();
    etapesMontage.forEach((e) => e.objs.forEach((s) => {
      if (!etats.has(s.o)) etats.set(s.o, { pos: s.o.position.clone(), quat: s.o.quaternion.clone(), scale: s.o.scale.clone(), visible: s.o.visible });
    }));
    etats.forEach((st, o) => { o.visible = false; o.userData.mParque = null; });
    guideLines.forEach((l) => { l.visible = false; });
    montage = { i: 0, t: 0, init: false, etats, focus: null };
    assemblyAnimActive = true;
    controls.enabled = false;
    majBoutonsMontage();
  }

  function finirMontage(message = "Montage terminé") {
    if (!montage) return;
    montage.etats.forEach((st, o) => {
      o.position.copy(st.pos); o.quaternion.copy(st.quat); o.scale.copy(st.scale); o.visible = st.visible;
    });
    visTemp.splice(0).forEach((v) => v.parent && v.parent.remove(v));
    flashs.splice(0).forEach((f) => scene.remove(f));
    montage = null;
    assemblyAnimActive = false;
    controls.enabled = true;
    explodeFactor = targetExplode = 0;
    applyExplodeState(0);
    document.getElementById("cad-step-badge").textContent = message;
    majBoutonsMontage();
  }

  const dureeEtape = (e) => (e.parque ? D.apparition + 0.5 : D.apparition + D.trajet + (e.visList && e.visList.length ? D.vis : e.clip ? D.clip : D.pose)) + D.pause
    + Math.max(0, ...e.objs.map((s) => s.retard || 0));

  function initEtape(e) {
    const m = montage;
    // vis et cadrage : calculés sur les pièces à leur place
    e.objs.forEach((s) => {
      const st = m.etats.get(s.o);
      s.chemin = null;
      const off = s.off || s.o.userData.mParque || new THREE.Vector3();
      s.chemin = [off.clone(), ...(s.via || []).map((v) => v.clone()), new THREE.Vector3()];
      if (e.parque) s.o.userData.mParque = off.clone();
      s.pop = !s.o.visible;
      s.o.visible = true;
      s.o.position.copy(st.pos).add(e.parque ? off : new THREE.Vector3());
    });
    e.visList = typeof e.vis === "function" ? e.vis() : e.vis || [];
    const box = new THREE.Box3();
    e.objs.forEach((s) => box.union(boiteDans(s.o)));
    const c = box.isEmpty() ? new THREE.Vector3(0, 0.1, 0) : box.getCenter(new THREE.Vector3());
    const r = box.isEmpty() ? 0.3 : box.getSize(new THREE.Vector3()).length() / 2;
    const dessous = e.visList.some((v) => v.n.y < -0.5);
    m.focus = { c, r, elev: e.elev ?? (e.vue ? e.vue.clone().normalize().y : dessous ? -0.24 : 0.42), theta: e.vue ? Math.atan2(e.vue.x, e.vue.z) : null };
    // les pièces repartent à leur point de départ
    e.objs.forEach((s) => {
      const st = m.etats.get(s.o);
      s.o.position.copy(st.pos).add(s.chemin[0]);
      if (s.pop) s.o.scale.copy(st.scale).multiplyScalar(0.001);
    });
    const repere = e.repere || droneRoot;
    e.visObjs = e.visList.map((v) => {
      const g = creerVis(v.d, v.L, v.type);
      g.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), v.n.clone().normalize());
      g.visible = false;
      g.userData.v = v;
      repere.add(g);
      visTemp.push(g);
      return g;
    });
    e.flashFait = false;
    const total = etapesMontage.length;
    document.getElementById("cad-step-badge").textContent = `Étape ${m.i + 1} sur ${total} : ${e.nom}, ${e.action}`;
  }

  const _p = new THREE.Vector3(), _q = new THREE.Quaternion(), _axeY = new THREE.Vector3(0, 1, 0);
  function majMontage(dt) {
    const m = montage;
    const e = etapesMontage[m.i];
    if (!m.init) { initEtape(e); m.init = true; m.t = 0; }
    m.t += dt;
    const u = e.parque ? 0 : clamp01((m.t - D.apparition) / D.trajet);
    e.objs.forEach((s) => {
      const st = m.etats.get(s.o);
      // une pièce peut partir en retard (les vis d'une caméra, après la caméra)
      const tS = m.t - (s.retard || 0);
      const tA = clamp01(tS / D.apparition);
      const uS = e.parque ? 0 : clamp01((tS - D.apparition) / D.trajet);
      const k = easeIO(uS);
      if (s.pop) {
        s.o.visible = tS > 0;
        s.o.scale.copy(st.scale).multiplyScalar(Math.max(0.001, easeBack(tA)));
      }
      const ch = s.chemin, S = ch.length - 1;
      const x = k * S, i = Math.min(S - 1, Math.floor(x)), f = x - i;
      _p.copy(ch[i]).lerp(ch[i + 1], f);
      // clipsage : la pièce dépasse un peu sa place et revient, comme quand ça fait « clic »
      if (e.clip && uS > 0.8 && S > 0) {
        const dir = ch[S].clone().sub(ch[S - 1]);
        if (dir.lengthSq() > 1e-6) _p.addScaledVector(dir.normalize(), -0.018 * Math.sin(Math.PI * (uS - 0.8) / 0.2));
      }
      s.o.position.copy(st.pos).add(_p);
      if (s.tourner || s.visser) {
        // presse-étoupes et vis : ils tournent en avançant
        _q.setFromAxisAngle(_axeY, (1 - k) * Math.PI * 8);
        if (s.tourner) s.o.quaternion.copy(st.quat).multiply(_q);
      }
    });
    if (e.clip && !e.flashFait && u >= 0.98) {
      e.flashFait = true;
      flash(montage.focus.c, Math.min(0.35, montage.focus.r * 0.6));
    }
    // vissage : chaque vis approche, puis s'enfonce en tournant ; elles partent l'une après l'autre
    const tV = m.t - D.apparition - D.trajet;
    if (!e.parque && e.visObjs.length && tV > 0) {
      const n = e.visObjs.length, ecart = Math.min(0.06, 0.45 / n);
      e.visObjs.forEach((g, j) => {
        const v = g.userData.v;
        const sv = clamp01((tV - j * ecart) / (D.vis - 0.45));
        g.visible = sv > 0;
        const approche = easeIO(clamp01(sv / 0.35)), enfonce = clamp01((sv - 0.35) / 0.65);
        g.position.copy(v.p).addScaledVector(v.n, approche < 1 ? v.L + 0.12 * (1 - approche) : v.L * (1 - enfonce));
        _q.setFromAxisAngle(_axeY, enfonce * Math.PI * 10);
        g.quaternion.setFromUnitVectors(_axeY, v.n).multiply(_q);
      });
    }
    if (m.t >= dureeEtape(e)) {
      e.objs.forEach((s) => {
        const st = m.etats.get(s.o);
        if (!e.parque) s.o.position.copy(st.pos);
        s.o.scale.copy(st.scale);
        if (s.tourner) s.o.quaternion.copy(st.quat);
      });
      e.visObjs.forEach((g) => { g.visible = true; g.position.copy(g.userData.v.p); });
      m.i += 1;
      m.init = false;
      if (m.i >= etapesMontage.length) finirMontage();
    }
  }

  function majFlashs(dt) {
    for (let i = flashs.length - 1; i >= 0; i--) {
      const f = flashs[i];
      f.userData.t += dt / 0.5;
      const t = f.userData.t;
      f.scale.setScalar(f.userData.r * (0.8 + 0.7 * t));
      f.material.opacity = 0.8 * (1 - t);
      f.lookAt(camera.position);
      if (t >= 1) { scene.remove(f); flashs.splice(i, 1); }
    }
  }

  // ---------- vue en coupe : un plan tranche le drone, les faces coupées sont hachurées ----------
  // Chaque matériau garde son rendu ; on ajoute le plan de coupe et, pour les faces vues de l'intérieur
  // (le dos des surfaces, visible seulement là où la pièce est tranchée), une couleur hachurée.
  const planCoupe = new THREE.Plane(new THREE.Vector3(-1, 0, 0), 0);
  const PLANS_COUPE = [planCoupe]; // même tableau partout : pas de recompilation inutile
  const uCoupe = { value: 0 };
  const COUPE = { x: { n: [-1, 0, 0], min: -0.34, max: 0.34 }, z: { n: [0, 0, -1], min: -0.95, max: 0.9 }, y: { n: [0, -1, 0], min: -0.42, max: 0.62 } };
  let coupe = null; // { axe, t } ou null
  let coupeScan = 0;
  function preparerCoupe(m) {
    if (m.userData.coupePrete || m.transparent || sansHalo(m) || !("color" in m)) return;
    m.userData.coupePrete = true;
    m.userData.coteOrigine = m.side;
    const avant = m.onBeforeCompile;
    m.onBeforeCompile = (shader, r) => {
      if (avant) avant(shader, r);
      shader.uniforms.uCoupe = uCoupe;
      shader.fragmentShader = "uniform float uCoupe;\n" + shader.fragmentShader.replace("#include <dithering_fragment>",
        "#include <dithering_fragment>\n  if (uCoupe > 0.5 && !gl_FrontFacing) {\n    float h = step(0.5, fract((gl_FragCoord.x - gl_FragCoord.y) / 10.0));\n    vec3 c = mix(diffuse * 0.8 + 0.08, diffuse * 0.35, h);\n    gl_FragColor = linearToOutputTexel(vec4(c, 1.0));\n  }");
    };
    const cle = m.customProgramCacheKey ? m.customProgramCacheKey.bind(m) : () => "";
    m.customProgramCacheKey = () => cle() + "|coupe";
    m.needsUpdate = true;
  }
  function appliquerCoupe() {
    const actif = !!coupe;
    uCoupe.value = actif ? 1 : 0;
    if (actif) {
      const c = COUPE[coupe.axe];
      planCoupe.normal.set(...c.n);
      planCoupe.constant = c.min + (c.max - c.min) * coupe.t; // garde ce qui est du côté « moins » de l'axe
    }
    droneRoot.traverse((o) => {
      if (!o.isMesh || !o.material) return;
      (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => {
        if (actif) preparerCoupe(m);
        if (!m.userData.coupePrete) return;
        const voulu = actif ? PLANS_COUPE : null;
        if (m.clippingPlanes !== voulu) {
          m.clippingPlanes = voulu;
          m.clipShadows = actif;
          m.side = actif ? THREE.DoubleSide : m.userData.coteOrigine;
          m.needsUpdate = true;
        }
      });
    });
  }
  document.getElementById("btn-coupe")?.addEventListener("click", (e) => {
    coupe = coupe ? null : { axe: document.querySelector(".coupe-axe.active")?.dataset.axe || "x", t: Number(document.getElementById("coupe-pos").value) };
    e.currentTarget.setAttribute("aria-pressed", String(!!coupe));
    e.currentTarget.textContent = coupe ? "Fermer la coupe" : "Vue en coupe";
    document.getElementById("coupe-ctrl").hidden = !coupe;
    appliquerCoupe();
  });
  document.querySelectorAll(".coupe-axe").forEach((b) => b.addEventListener("click", () => {
    document.querySelectorAll(".coupe-axe").forEach((x) => x.classList.toggle("active", x === b));
    const pos = document.getElementById("coupe-pos");
    pos.value = b.dataset.axe === "y" ? 0.55 : 0.5;
    if (coupe) { coupe.axe = b.dataset.axe; coupe.t = Number(pos.value); appliquerCoupe(); }
  }));
  document.getElementById("coupe-pos")?.addEventListener("input", (e) => {
    if (!coupe) return;
    coupe.t = Number(e.target.value);
    const c = COUPE[coupe.axe];
    planCoupe.constant = c.min + (c.max - c.min) * coupe.t;
  });

  // ---------- pièce isolée : seule à l'écran, cadrée, zoom libre ----------
  let isole = null;
  let eclatEnAttente = null;
  const visibleDansScene = (o) => { for (let x = o; x; x = x.parent) if (!x.visible) return false; return true; };
  function cadrer(obj) {
    if (!isole) return;
    const b = boiteDans(obj);
    if (b.isEmpty()) return;
    const c = b.getCenter(new THREE.Vector3());
    const r = Math.max(0.05, b.getSize(new THREE.Vector3()).length() / 2);
    const vfov = THREE.MathUtils.degToRad(camera.fov);
    const fov = Math.min(vfov, 2 * Math.atan(Math.tan(vfov / 2) * camera.aspect));
    isole.c = c;
    isole.d = Math.max(0.35, (r / Math.sin(fov / 2)) * 1.08);
    isole.t = 0;
    isole.depart = { c: controls.target.clone(), d: camera.position.distanceTo(controls.target) };
  }
  function isoler(id) {
    isole = id ? { id } : null;
    Object.entries(partGroups).forEach(([pid, g]) => { g.visible = !id || pid === id; });
    if (strapRef) strapRef.visible = !id || id === "battery";
    if (cablesGroup) cablesGroup.visible = !id && explodeFactor < 0.02;
    guideLines.forEach((l) => { l.visible = !id && explodeFactor > 0.04; });
    controls.enableZoom = !!id;
    controls.enablePan = !!id;
    controls.minDistance = id ? 0.2 : 1.65;
    canvas.style.touchAction = id ? "none" : "pan-y";
    if (id) cadrer(partGroups[id]);
    else if (eclatEnAttente !== null) { targetExplode = eclatEnAttente; eclatEnAttente = null; }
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
    if (!montage) isoler(partGroups[partId] ? partId : null);
    const part = DRONE_PARTS.find((p) => p.id === partId);

    document.querySelectorAll("#cad-parts-list button").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.partId === partId);
      btn.setAttribute("aria-pressed", String(btn.dataset.partId === partId));
    });
    updateHighlights();
    card.classList.toggle("hidden", !part);
    if (!part) return;

    document.getElementById("cad-part-title").textContent = part.name;
    document.getElementById("cad-part-specs").textContent = cadSize === 10 ? part.specs10 : part.specs7;
    document.getElementById("cad-part-desc").textContent = part.desc;
  }

  closeDetailBtn?.addEventListener("click", () => selectPart(null));
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") selectPart(null);
  });

  function renderPartsSidebar() {
    const listEl = document.getElementById("cad-parts-list");
    listEl.innerHTML = DRONE_PARTS.filter((p) => partGroups[p.id]).map(
      (p) => `<button type="button" data-part-id="${p.id}" class="${selectedPartId === p.id ? "active" : ""}">${p.name}</button>`
    ).join("");
    listEl.querySelectorAll("button").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.partId;
        selectPart(selectedPartId === id ? null : id);
      });
    });
  }

  // Le défilement de la page écarte les pièces
  document.addEventListener("drone:progress", (e) => {
    const next = Math.max(0, Math.min(1, (e.detail - 0.12) / 0.55));
    if (assemblyAnimActive) return;
    if (isole) { eclatEnAttente = next; return; }
    targetExplode = next;
  });

  document.getElementById("btn-3d-assemble")?.addEventListener("click", () => {
    if (montage) finirMontage("Montage arrêté");
    else demarrerMontage();
  });
  document.getElementById("btn-montage-suivant")?.addEventListener("click", () => {
    if (!montage) return;
    if (!montage.init) majMontage(0);
    const e = etapesMontage[montage.i];
    majMontage(Math.max(0, dureeEtape(e) - montage.t));
  });

  document.getElementById("btn-shell-view")?.addEventListener("click", (e) => {
    shellSeeThrough = !shellSeeThrough;
    shellMats.forEach(applyShellView);
    e.currentTarget.textContent = shellSeeThrough ? "Coque opaque" : "Voir l'intérieur";
    e.currentTarget.setAttribute("aria-pressed", String(shellSeeThrough));
  });

  // sur la vue d'ensemble : on voit la cassette (ou le pack) sortir du drone entier
  document.getElementById("btn-battery-swap")?.addEventListener("click", (e) => {
    if (montage) finirMontage("");
    if (selectedPartId) selectPart(null);
    batterySwapTarget = batterySwapTarget ? 0 : 1;
    targetExplode = 0; // on regarde le drone monté
    e.currentTarget.textContent = batterySwapTarget ? "Remettre la batterie" : "Retirer la batterie";
  });

  document.getElementById("btn-shell-color")?.addEventListener("click", (e) => {
    shellBlack = !shellBlack;
    shellColorMats.forEach((m) => m.color.setHex(shellBlack ? SHELL_BLACK : SHELL_WHITE));
    e.currentTarget.textContent = shellBlack ? "Coque blanche" : "Coque noire";
  });

  document.querySelectorAll(".cad-size-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      finirMontage("");
      construit = true;
      cadSize = Number(btn.dataset.cadSize);
      batterySwap = batterySwapTarget = 0;
      const sw = document.getElementById("btn-battery-swap");
      if (sw) sw.textContent = "Retirer la batterie";
      etanche = btn.dataset.etanche === "1";
      document.querySelectorAll(".cad-size-btn").forEach((b) => b.classList.toggle("active", b === btn));
      buildDroneAssembly();
      selectPart(selectedPartId);
    });
  });

  // depuis la liste d'achats : on remonte à la maquette, dans la bonne version, et on isole la pièce
  document.addEventListener("drone:voir", (e) => {
    const { piece, version } = e.detail;
    const sel = version === "ferme10" ? '.cad-size-btn[data-etanche="1"]'
      : version === "long10" ? '.cad-size-btn[data-cad-size="10"]:not([data-etanche])' : '.cad-size-btn[data-cad-size="7"]';
    const b = document.querySelector(sel);
    if (b && !b.classList.contains("active")) b.click();
    construireUneFois();
    const sec = document.getElementById("drone");
    window.scrollTo({ top: sec.getBoundingClientRect().top + window.scrollY + 5, behavior: "instant" });
    // drone remonté d'un coup, puis pièce isolée ; on recadre quand ses modèles ont fini de charger
    explodeFactor = targetExplode = 0;
    eclatEnAttente = null;
    requestAnimationFrame(() => requestAnimationFrame(() => selectPart(piece)));
    const recadrer = () => { if (isole && isole.id === piece) cadrer(partGroups[piece]); };
    setTimeout(recadrer, 1200);
    setTimeout(recadrer, 2600);
  });
  const nomSousPiece = (o) => { for (let x = o; x && !x.userData.basePos; x = x.parent) if (x.userData.nomPiece) return x; return null; };
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  let downPos = { x: 0, y: 0 };

  canvas.addEventListener("pointermove", (e) => {
    const rect = canvas.getBoundingClientRect();
    pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects(selectableMeshes, false).filter((h) => visibleDansScene(h.object));

    if (hits.length > 0 && hits[0].object.userData.partId) {
      const partId = hits[0].object.userData.partId;
      const sousPiece = isole ? nomSousPiece(hits[0].object) : null;
      if (hoveredPartId !== partId) {
        hoveredPartId = partId;
        updateHighlights();
      }
      wrap.style.cursor = "pointer";
      if (tooltip) {
        const part = DRONE_PARTS.find((p) => p.id === partId);
        if (part) {
          tooltip.textContent = sousPiece ? sousPiece.userData.nomPiece : part.name;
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
    const hits = raycaster.intersectObjects(selectableMeshes, false).filter((h) => visibleDansScene(h.object));
    if (hits.length > 0 && hits[0].object.userData.partId) {
      const id = hits[0].object.userData.partId;
      // pièce déjà isolée : on cadre l'élément cliqué (rail, menton, hublot…)
      const sp = isole && isole.id === id ? nomSousPiece(hits[0].object) : null;
      if (sp) {
        cadrer(sp);
        document.getElementById("cad-step-badge").textContent = sp.userData.nomPiece;
      } else if (isole && isole.id === id) {
        cadrer(partGroups[id]);
      } else {
        selectPart(id);
      }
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

  // les modèles ne sont téléchargés qu'à l'approche de la section 3D : la page s'affiche plus vite sur mobile
  let construit = false;
  const construireUneFois = () => {
    if (construit) return;
    construit = true;
    buildDroneAssembly();
    selectPart(null);
  };
  new IntersectionObserver(([e], obs) => {
    if (e.isIntersecting) { construireUneFois(); obs.disconnect(); }
  }, { rootMargin: "120% 0px" }).observe(wrap);

  let onScreen = false;
  new IntersectionObserver(([entry]) => { onScreen = entry.isIntersecting; }).observe(wrap);

  let decalVue = 0;
  let lastTime = performance.now();
  function animate(now) {
    requestAnimationFrame(animate);
    const dt = Math.min(0.05, (now - lastTime) / 1000);
    lastTime = now;
    if (!onScreen) return;

    if (montage) {
      majMontage(dt);
    } else if (Math.abs(batterySwap - batterySwapTarget) > 0.001) {
      batterySwap += Math.sign(batterySwapTarget - batterySwap) * Math.min(Math.abs(batterySwapTarget - batterySwap), dt * 0.7);
      applyExplodeState(explodeFactor);
    } else if (Math.abs(explodeFactor - targetExplode) > 0.002) {
      explodeFactor += (targetExplode - explodeFactor) * Math.min(1, dt * 8);
      applyExplodeState(explodeFactor);
    }

    const spinSpeed = explodeFactor < 0.08 && !assemblyAnimActive && !isole ? 6.5 : 0.4;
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

    majFlashs(dt);
    if (coupe && (coupeScan += dt) > 0.8) { coupeScan = 0; appliquerCoupe(); }
    // sur écran large, la pièce suivie ou isolée glisse vers la droite, hors du texte et de la fiche
    const decalCible = (isole || montage) && camera.aspect > 1.2 ? 0.12 : 0;
    decalVue += (decalCible - decalVue) * Math.min(1, dt * 4);
    if (Math.abs(decalVue) > 0.001) {
      const w = wrap.clientWidth, h = wrap.clientHeight;
      camera.setViewOffset(w, h, -w * decalVue, 0, w, h);
    } else if (camera.view && camera.view.enabled) camera.clearViewOffset();
    const fit = Math.max(1, 1.25 / camera.aspect) * (cadSize === 10 ? 1.18 : 1);
    if (montage && montage.focus) {
      // la caméra suit la pièce en cours, passe dessous quand on visse par-dessous, et tourne doucement
      const f = montage.focus;
      const ease = Math.min(1, dt * 2.2);
      controls.target.lerp(f.c, ease);
      const sph = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
      const dist = THREE.MathUtils.clamp(f.r * 3.2 + 1.3, 1.9, BASE_DISTANCE * fit * 0.95);
      sph.radius += (dist - sph.radius) * ease;
      sph.phi += (Math.PI / 2 - Math.asin(f.elev) - sph.phi) * ease;
      if (f.theta === null) sph.theta += dt * 0.12;
      else sph.theta += Math.atan2(Math.sin(f.theta - sph.theta), Math.cos(f.theta - sph.theta)) * ease;
      camera.position.copy(controls.target).add(new THREE.Vector3().setFromSpherical(sph));
      camera.lookAt(controls.target);
    } else if (isole) {
      // vue isolée : on glisse vers la pièce, puis l'utilisateur tourne et zoome librement
      if (isole.c && isole.t < 1) {
        isole.t = Math.min(1, isole.t + dt * 1.6);
        const k = easeIO(isole.t);
        const dir = camera.position.clone().sub(controls.target).normalize();
        controls.target.lerpVectors(isole.depart.c, isole.c, k);
        const d = isole.depart.d + (isole.d - isole.depart.d) * k;
        camera.position.copy(controls.target).addScaledVector(dir, d);
      }
    } else {
      // La caméra recule quand le drone s'ouvre, et sur les écrans étroits
      const distance = BASE_DISTANCE * fit * (1 + 0.38 * explodeFactor);
      const ease = Math.min(1, dt * 5);
      controls.target.x += (0 - controls.target.x) * ease;
      controls.target.z += (0 - controls.target.z) * ease;
      controls.target.y += (0.18 + 0.55 * explodeFactor - controls.target.y) * ease;
      const offset = camera.position.clone().sub(controls.target);
      offset.setLength(offset.length() + (distance - offset.length()) * ease);
      const minElev = 0.12; // retour au-dessus du sol après une vue par-dessous
      if (offset.y < minElev * offset.length()) offset.y += (minElev * offset.length() - offset.y) * ease;
      camera.position.copy(controls.target).add(offset);
    }

    controls.update();
    renderer.render(scene, camera);
  }

  requestAnimationFrame(animate);
}
