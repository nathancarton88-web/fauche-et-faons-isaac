# Bilan de masse, autonomie et thermique (10 pouces)

Généré par `bilan_masse_thermique.py`. Les pièces imprimées sont pesées d'après les volumes de leurs fichiers STL (ASA 1,07 g/cm³, TPU 1,21 g/cm³, pièces pleines). Les composants viennent des fiches des fabricants ou des revendeurs ; les lignes marquées « estimation » sont à remplacer par une pesée.

## Masse

| Version | Masse au décollage | Centre de gravité |
|---|---:|---|
| 10 pouces ouvert | **1921 g** | 19 mm en arrière du centre, 3 mm sur le côté, 7 mm sous le dessus des bras |
| 10 pouces fermé | **2331 g** (+410 g) | 20 mm en arrière du centre, centré en largeur, 8 mm sous le dessus des bras |

Le centre de poussée des quatre hélices est au centre du châssis. Le contrôleur de vol compense un centre de gravité décalé, mais les moteurs du côté lourd travaillent plus : sur la version fermée, les deux moteurs arrière portent environ 56 % du poids.

Filament des pièces imprimées, sans les supports d'impression : 41 g d'ASA et 3 g de TPU pour la version ouverte, 298 g d'ASA et 17 g de TPU pour la version fermée.

### Version ouverte
| Élément | Masse (g) | Source |
|---|---:|---|
| 12 cellules Molicel P42A | 816 | 67 à 70 g par cellule (70 g max. sur la fiche) |
| 4 moteurs 3115 900 kV | 472 | 3115 900 kV du marché : 111 à 125 g pièce, fils compris |
| Châssis Mark4 10 pouces avec entretoises | 255 | revendeurs : 240 à 270 g selon la marque |
| 4 hélices Gemfan 1050 tripales | 68 | 16,8 à 17 g pièce |
| Raspberry Pi 5 | 46 | fiche Raspberry Pi |
| Pack : nickel, fils d'équilibrage, gaine | 45 | estimation |
| Câblage (fils moteurs, alimentation, signaux) | 45 | estimation |
| Active Cooler | 24 | 22,7 à 24 g selon les revendeurs |
| 4 jambes | 22 | STL |
| Heltec WiFi LoRa 32 V3 + antenne | 20 | Heltec annonce 35 g emballé ; 20 g estimés |
| Sangles et patin de batterie | 20 | estimation |
| Contrôleur de vol + variateur 4-en-1 60 A | 15 | GEPRC Taker F405 BLS 60A V2 : 14,9 g |
| GPS M10 avec compas | 12 | estimation |
| Visserie des composants | 10 | estimation |
| Caméra sol (Camera Module 3 + nappe) | 7 | estimation |
| Caméra arrière (Camera Module 3 + nappe) | 7 | estimation |
| Récepteur ELRS RP3 + 2 antennes | 6 | estimation |
| Support du télémètre | 6 | STL |
| Télémètre Benewake TFmini-S | 5 | fiche Benewake : 5 g |
| Convertisseur BEC12S-PRO | 5 | fiche Matek : 5 g |
| Plateau de la radio LoRa | 5 | STL |
| Mât GPS | 5 | STL |
| 4 patins | 3 | STL |
| Support de la caméra arrière | 2 | STL |
| Support de la caméra sol | 1 | STL |

### Version fermée
| Élément | Masse (g) | Source |
|---|---:|---|
| 12 cellules Molicel P42A | 816 | 67 à 70 g par cellule (70 g max. sur la fiche) |
| 4 moteurs 3115 900 kV | 472 | 3115 900 kV du marché : 111 à 125 g pièce, fils compris |
| Châssis Mark4 10 pouces avec entretoises | 255 | revendeurs : 240 à 270 g selon la marque |
| Capot | 85 | STL |
| Cassette : bac | 77 | STL |
| 4 hélices Gemfan 1050 tripales | 68 | 16,8 à 17 g pièce |
| Radiateur alu du toit (ailettes de 18 mm) | 56 | calculé (alu 2,70 g/cm³) |
| Raspberry Pi 5 | 46 | fiche Raspberry Pi |
| Pack : nickel, fils d'équilibrage, gaine | 45 | estimation |
| Câblage (fils moteurs, alimentation, signaux) | 45 | estimation |
| Fond | 37 | STL |
| Vis M3 (34) et M2 (16) | 28 | estimation |
| 4 jambes | 26 | STL |
| Cassette : couvercle | 26 | STL |
| Active Cooler | 24 | 22,7 à 24 g selon les revendeurs |
| Port de charge XT60E-F + JST-XH, fils internes | 22 | estimation |
| Heltec WiFi LoRa 32 V3 + antenne | 20 | Heltec annonce 35 g emballé ; 20 g estimés |
| Bloc d'alu entre l'Active Cooler et le radiateur, pad | 20 | calculé |
| Contrôleur de vol + variateur 4-en-1 60 A | 15 | GEPRC Taker F405 BLS 60A V2 : 14,9 g |
| Support du télémètre | 15 | STL |
| 8 demi-passe-bras | 14 | STL |
| GPS M10 avec compas | 12 | estimation |
| Prise Molex 45911 + languette de circuit imprimé | 12 | estimation |
| 2 rails | 10 | STL |
| Visserie des composants | 10 | estimation |
| Inserts laiton M3 (27) | 9 | estimation |
| Menton | 9 | STL |
| Caméra sol (Camera Module 3 + nappe) | 7 | estimation |
| Caméra arrière (Camera Module 3 + nappe) | 7 | estimation |
| Récepteur ELRS RP3 + 2 antennes | 6 | estimation |
| Télémètre Benewake TFmini-S | 5 | fiche Benewake : 5 g |
| Convertisseur BEC12S-PRO | 5 | fiche Matek : 5 g |
| Ressort, joints, bouchons silicone | 5 | estimation |
| Plateau de la radio LoRa | 5 | STL |
| Presse-étoupe M12 | 4 | estimation |
| Mât GPS | 3 | STL |
| 4 patins | 3 | STL |
| Support de la caméra arrière | 2 | STL |
| 2 disques de polycarbonate 2 mm | 2 | calculé |
| Bagues des hublots | 2 | STL |
| Support de la caméra sol | 1 | STL |
| Verrou : loquet, plaque, gâche | 1 | STL |

Avec l'ancien radiateur (ailettes de 6 mm), la version fermée pèserait 2306 g.

## Autonomie

Puissance en vol stationnaire d'après la théorie de Froude : quatre disques de 10 pouces (0,203 m²), figure de mérite 0,65, rendement moteurs et variateur 0,80, électronique 11,9 W. Énergie du pack 6S2P : 186 Wh (15,5 Wh par cellule d'après la fiche Molicel), dont 85 % utilisés (réserve à l'atterrissage).

| Version | Puissance | Autonomie calculée | Fourchette (figure de mérite 0,58 à 0,70, rendement 0,78 à 0,82) | Rapportée aux 32 min de l'ancienne version ouverte |
|---|---:|---:|---:|---:|
| Ouvert | 235 W | 40,3 min | 35 à 44 min | **34 min** |
| Fermé | 310 W | 30,6 min | 27 à 34 min | **26 min** |

Les 32 min annoncés au départ pour la version ouverte, avec le RPLiDAR C1 de 110 g (2021 g au décollage), correspondent à une figure de mérite de 0,56 avec un rendement de 0,78, une valeur prudente pour des hélices tripales : ce chiffre sert de référence, et les autonomies de la dernière colonne en sont déduites. La coque coûte 24 % d'autonomie. Ces durées valent pour du vol stationnaire sans vent ; le vent et les manœuvres les réduisent.

## Thermique

Coque : 767 cm² de surface extérieure, ASA de 1,6 mm, échanges par convection (vent relatif ou souffle des hélices, 2,5 m/s en stationnaire) et par rayonnement. Chaleur dégagée dans la coque en vol, hors Pi : environ 6,4 W (variateur et contrôleur 3 W, pertes du BEC 1,1 W, caméras 0,6 W, radios et GPS 0,8 W, câbles 0,9 W). Pi 5 : 8 W en détection continue. Le Pi ralentit à partir de 80 °C, et plus fort à 85 °C.

Chemin de la chaleur du Pi : la puce chauffe son Active Cooler ; un bloc d'alu posé sur ses ailettes (côté opposé au ventilateur, pad thermique souple de 1,5 mm) la conduit au radiateur vissé sur le toit. Le ventilateur continue de brasser l'air de la coque. Résistances retenues : puce → Active Cooler 1,0 K/W, Active Cooler → air de la coque 3,5 K/W, Active Cooler → radiateur 1,2 K/W.

Température de la puce du Pi / de l'air dans la coque, en régime établi :

| Situation | Ailettes 6 mm (ancien radiateur) | Ailettes 18 mm, coque blanche | Ailettes 18 mm, coque noire | Ailettes 18 mm, contact médiocre (2 K/W) |
|---|---:|---:|---:|---:|
| Vol stationnaire, 30 °C, plein soleil | 74 °C / 62 °C | 62 °C / 55 °C | 63 °C / 58 °C | 67 °C / 58 °C |
| Vol d'avancement à 5 m/s, 30 °C, plein soleil | 72 °C / 60 °C | 61 °C / 54 °C | 61 °C / 56 °C | 65 °C / 57 °C |
| Au sol, moteurs coupés, 30 °C, plein soleil, détection en marche | 110 °C / 78 °C | 95 °C / 70 °C | 101 °C / 78 °C | 96 °C / 71 °C |
| Au sol, moteurs coupés, 30 °C, plein soleil, Pi au repos (3 W) | 77 °C / 63 °C | 68 °C / 58 °C | 74 °C / 66 °C | 68 °C / 58 °C |
| Vol stationnaire, 20 °C, ciel couvert | 59 °C / 48 °C | 50 °C / 43 °C | 50 °C / 44 °C | 54 °C / 46 °C |

En vol stationnaire au soleil, toute la chaleur du Pi part par le radiateur, qui récupère même 0,3 W de l'air de la coque grâce au ventilateur de l'Active Cooler.

Batterie dans la cassette fermée : 7,2 A par cellule en vol stationnaire, soit 12 W de chaleur dans les cellules. Au bout de 26 min de vol à 30 °C, les cellules atteignent environ 50 °C, pour une limite de décharge de 60 °C (fiche Molicel P42A) : la cassette fermée n'est pas un problème, mais il vaut mieux ne pas enchaîner deux vols avec la même batterie sans la laisser refroidir.

## Ce qu'il faut en retenir

- Le télémètre TFmini-S à la place du RPLiDAR C1 allège le drone d'environ 105 g : la version ouverte passe à 1921 g et environ 34 min.
- La coque fermée ajoute 410 g : l'autonomie passe d'environ 34 à 26 min.
- Les moteurs 3115 pèsent plus lourd que dans la première estimation (environ 118 g pièce au lieu de 75 g) : c'est le premier poste après la batterie.
- Radiateur : avec des ailettes de 6 mm, le Pi atteindrait 74 °C en vol au soleil à 30 °C. Avec des ailettes de 18 mm, il reste vers 62 °C, pour 25 g de plus : c'est la solution retenue sur la maquette. Leur sommet reste 7 mm sous le faisceau du télémètre. Une entrée d'air n'est pas nécessaire en vol.
- Le point sensible est le contact entre le bloc d'alu et les ailettes de l'Active Cooler : s'il est médiocre (2 K/W), le Pi monte à 67 °C. Il faut un pad souple bien écrasé ; à défaut, remplacer l'Active Cooler par un bloc posé directement sur la puce.
- Coque blanche plutôt que noire : en noir, l'air de la coque prend 3 °C de plus en vol au soleil.
- Au sol, moteurs coupés et en plein soleil, il n'y a plus de flux d'air : avec la détection en marche, le Pi monterait vers 95 °C et ralentirait. Il faut garder le Pi au repos avant le décollage (environ 68 °C) et ne lancer la détection qu'en vol.
- Le centre de gravité est 20 mm en arrière du centre sur la version fermée (19 mm sur l'ouverte). La batterie et sa cassette en expliquent 89 % : elles sont reculées pour dégager la caméra sol. Les moteurs arrière portent environ 56 % du poids au lieu de 50 %, ce que le contrôleur de vol compense sans difficulté.
- Au premier essai : peser le drone, puis mesurer la température du Pi (`vcgencmd measure_temp`) et celle des cellules après un vol complet.
