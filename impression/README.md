# Pièces imprimées du drone 10 pouces

Les fichiers STL de ce dossier sont produits par `pieces_imprimables.py`, à la racine du dépôt :

```
python3 pieces_imprimables.py              # toutes les pièces
python3 pieces_imprimables.py --supports   # seulement les supports, les jambes et le verrou (plus rapide)
```

Le script écrit aussi les mêmes pièces en GLB dans `docs/assets/models/imp_*.glb`, puis les compresse (`outils/compresser_modeles.mjs`). C'est ce que le site affiche, donc la maquette 3D et les fichiers d'impression ne peuvent pas diverger.

Toutes les pièces sont fermées (« watertight ») et d'un seul tenant. Les cotes sont en millimètres et chaque pièce est posée dans son sens d'impression.

La masse de chaque version, le filament nécessaire, l'autonomie et les températures sont calculés par `bilan_masse_thermique.py` (résultats dans `calculs/bilan_masse_thermique.md`) : environ 35 g d'ASA pour la version ouverte, 290 g d'ASA et 20 g de TPU pour la version fermée, sans les supports d'impression.

## Pièces des deux versions

Elles se fixent sur le châssis Mark4 10 pouces, par ses propres vis ou entretoises.

| Fichier | Qté | Matière | Sens d'impression, supports |
|---|---|---|---|
| `support_camera_sol.stl` | 1 | ASA ou PETG | Face d'appui sur le plateau, sans support. Ses deux oreilles se serrent sous la plaque du bas par les vis des entretoises avant ; la caméra sol se visse dessous par 4 vis M2. |
| `support_camera_arriere.stl` | 1 | ASA ou PETG | Debout, supports arborescents sous la platine inclinée. Il se clipse sur les deux entretoises arrière ; la caméra tient par ses 2 vis M2 du haut, son bord bas posé dans une lèvre. |
| `support_lora.stl` | 1 | ASA ou PETG | À plat, sans support. Collé sur la plaque du haut (adhésif 3M VHB) ; deux barrettes femelles 1 × 18 au pas de 2,54 reçoivent la carte Heltec, l'antenne passe dans l'anneau. |
| `support_telemetre_plaque.stl` | 1 (ouverte) | ASA ou PETG | Semelle sur le plateau, sans support. Serré sur la plaque du haut par les vis des deux entretoises avant ; le télémètre y tient par 2 vis dans ses oreilles. |
| `mat_gps.stl` (ouverte), `mat_gps_court.stl` (fermée) | 1 | ASA ou PETG | Bride sur le plateau, supports sous le plateau du GPS. Vissé dans les deux fentes M2,5 de la plaque du haut ; le câble descend dans le mât. |
| `pied_10.stl` (ouverte), `pied_10_ferme.stl` (fermée) | 4 | ASA | Bride sur le plateau, sans support. 4 périmètres et 40 % de remplissage : les jambes encaissent les atterrissages. |
| `patin_pied_10.stl`, `patin_pied_10_ferme.stl` | 4 | TPU 95A | Pointe sur le plateau, sans support. S'emboîte au bout de la jambe. |

Les jambes de la version fermée sont plus longues : la cassette de batterie descend plus bas que le pack sanglé de la version ouverte.

## Pièces de la coque fermée

| Fichier | Qté | Matière | Sens d'impression, supports |
|---|---|---|---|
| `capot.stl` | 1 | ASA (ou PETG) blanc ou noir | Posé sur son plan de joint, ouverture vers le plateau. Supports arborescents sous le toit et le logement du hublot arrière. 267 mm de long : il passe en diagonale sur un plateau de 256 × 256 mm. |
| `fond.stl` | 1 | ASA noir | Face extérieure sur le plateau, sans support |
| `menton.stl` | 1 | ASA noir | Bride sur le plateau, sans support |
| `rail.stl` | 2 | ASA ou PETG | Âme sur le plateau, sans support. Les fraisures des vis sont côté plateau. |
| `cassette_bac.stl` | 1 | ASA | Dessus (les gorges des rails) sur le plateau, ouverture en haut. Supports seulement dans les découpes XT60 et JST. |
| `cassette_couvercle.stl` | 1 | ASA | À plat, sans support. Il ferme le dessous de la cassette. |
| `verrou_cassette.stl` | 1 | ASA ou PETG | Sur le flanc, sans support. Le loquet coulisse dans son logement, au fond de la cassette. |
| `plaque_verrou.stl` | 1 | ASA ou PETG | À plat, sans support. Elle ferme le logement du loquet par-dessous et tient le ressort. |
| `gache_verrou.stl` | 1 | ASA ou PETG | Rampe vers le haut, sans support. Vissée sous la queue du capot. |
| `support_telemetre_toit.stl` | 1 | ASA noir | Debout, base sur le plateau, supports sous la casquette. Trois inserts M3 se posent par-dessous. Le faisceau du télémètre passe 7 mm au-dessus des ailettes du radiateur. |
| `bague_hublot_arriere.stl`, `bague_hublot_sol.stl` | 1 de chaque | ASA noir | À plat, sans support |
| `passe_bras_N_haut.stl`, `passe_bras_N_bas.stl` | 4 + 4 | TPU 95A | Face de coupe sur le plateau. Chaque passe-bras entoure le bras et ses 3 fils moteur, avec une collerette de chaque côté de la paroi. |

Réglages conseillés :
- Coque, cassette et bagues : couche de 0,2 mm, 4 périmètres (la paroi fait 1,6 mm et sera donc pleine), remplissage de 30 % en gyroïde.
- L'ASA tient mieux au soleil et à la chaleur du Pi que le PETG. Imprimez-le en enceinte fermée.

## Verrou de la cassette

Le loquet coulisse verticalement dans un logement au fond de la cassette, poussé vers le haut par un ressort de compression Ø 5 × 10 mm. Sa languette dépasse du dessus de la cassette, son bouton sort par l'arrière.

Quand on pousse la cassette sur les rails, la languette monte sur la rampe de la gâche, s'efface, puis remonte derrière la face d'arrêt : clic, la cassette est tenue, languette de circuit imprimé enfoncée dans la prise Molex. Pour la sortir, on appuie sur le bouton : le loquet descend sous la gâche et la cassette recule.

## Hublots

Les fenêtres des caméras ne sont pas imprimées. Ce sont des disques de polycarbonate (ou de PMMA) de 2 mm, découpés au laser ou à l'emporte-pièce.

Chaque disque se pose dans un logement creusé dans la paroi. Une bague imprimée le serre, tenue par 3 vis M2 ; un joint plat en silicone de 0,5 à 1 mm, ou un fin cordon de silicone neutre, se place sous la bague.

Il y a deux hublots :
- Le hublot arrière, sur la facette perpendiculaire à l'axe de la caméra arrière : disque de Ø 23 mm.
- Le hublot sol, sous le menton, devant la caméra nadir : disque de Ø 22 mm.

Les disques ronds se découpent facilement et serrent régulièrement sur tout leur tour. Le champ des deux caméras passe dans l'ouverture (vérifié sur la maquette).

## Radiateur

Le Pi 5 garde son Active Cooler. Un bloc d'alu de 32 × 18 × 11 mm, posé sur ses ailettes du côté opposé au ventilateur avec un pad thermique souple de 1,5 mm, monte jusqu'à la semelle du radiateur à travers l'ouverture du toit.

Le radiateur fait environ 61 × 64 mm, avec 14 ailettes de 18 mm sur 48 mm de large : il reste un rebord de 6 mm de chaque côté pour 4 vis M3 × 6, qui se serrent dans des inserts posés dans le toit (trous borgnes, rien ne traverse la coque). Un dissipateur du commerce de 64 × 64 mm convient, en retirant les ailettes des bords. Un cordon de silicone sous la semelle ferme l'ouverture. D'après le bilan thermique, le Pi reste vers 62 °C en vol en plein soleil à 30 °C ; avec des ailettes de 6 mm, il approcherait 74 °C.

## Visserie et achats

| Pièce | Qté | Usage |
|---|---|---|
| Inserts laiton M3 (à chaud, L 5,7 mm au plus) | 6 + 6 + 4 + 4 + 4 + 3 | Joint capot/fond, rails, menton, couvercle de cassette, radiateur (toit), support du télémètre |
| Vis M3 × 14 | 16 | Moteurs : chaque vis traverse la jambe et le bras. Vérifiez la profondeur des trous du moteur : la vis ne doit pas toucher le bobinage. |
| Vis M3 × 6 tête fraisée (ISO 10642) | 6 | Rails : la tête est noyée dans l'âme, rien ne dépasse sous le rail |
| Vis M3 × 10 BHC | 14 | Capot/fond et pions (têtes dans les lamages du fond), menton, couvercle de cassette (par-dessous) |
| Vis M3 × 6 BHC | 7 | Radiateur (4, par le dessus), support du télémètre (3, par l'intérieur du capot) |
| Vis M2 × 5 | 6 | Caméra sol (4), caméra arrière (2) |
| Vis M2 × 6 | 8 | Bagues des hublots (6), plaque du verrou (2) |
| Vis M2 × 6 tête fraisée | 2 | Gâche du verrou, sous le capot |
| Vis M2,5 × 6 + écrous | 2 + 2 | Mât GPS |
| Vis autotaraudeuses 1,6 × 8 mm | 2 | Télémètre, dans ses oreilles, par le dos du support |
| Ressort de compression Ø 5 × 10 mm | 1 | Verrou de la cassette |
| Barrettes femelles 1 × 18, pas de 2,54 | 2 | Plateau de la radio LoRa |
| Adhésif 3M VHB | 1 morceau | Plateau de la radio LoRa sur la plaque du haut |
| Disques polycarbonate 2 mm | Ø 23 et Ø 22 | Hublots |
| Presse-étoupe M12 (câble 3–6,5 mm) | 1 | Câble du télémètre, dans le toit |
| Bouchons silicone XT60 + JST-XH | 1 + 1 | Port de charge de la cassette |
| Molex EXTreme PowerEdge 45911-0001 | 1 | Prise de la cassette, dans le menton |
| Radiateur, bloc d'alu, pad thermique 1,5 mm | 1 | Refroidissement du Pi 5 (voir plus haut) |

Les antennes des radios restent à l'intérieur de la coque : l'ASA laisse passer le 868 MHz et le 2,4 GHz, il n'y a donc pas de presse-étoupe d'antenne.

## Ordre de montage

Le site montre chaque étape en 3D (bouton « Montage pièce par pièce »).

1. Posez les inserts M3 au fer à souder (230 °C pour l'ASA) dans le capot (joint et toit), le fond, le bac de cassette, le menton et le support du télémètre.
2. Vissez les deux rails sous le fond, puis le menton avec sa prise Molex. Posez le disque et la bague du hublot sol.
3. Montez les moteurs sur les bras avec les jambes par-dessous (4 vis M3 × 14 par moteur), puis les patins.
4. Posez le châssis complet dans le fond, avec les bras dans leurs encoches. Placez les demi-passe-bras du bas sous chaque bras, puis ceux du haut par-dessus. Vissez les pions sur les entretoises du châssis.
5. Montez l'électronique : caméra sol sur son support, support de la caméra arrière clipsé sur les entretoises, mât GPS, plateau de la radio LoRa collé.
6. Dans le capot, vissez la gâche du verrou, posez le hublot arrière, le support du télémètre, le presse-étoupe et le radiateur. Passez le câble du télémètre dans le presse-étoupe avant de serrer son écrou.
7. Fermez le capot sur le fond : la lèvre du fond entre dans la feuillure du capot. Serrez les 6 vis M3 par-dessous, puis l'écrou du presse-étoupe.
8. Glissez le télémètre par l'avant sous la casquette de son support et tenez-le par 2 vis dans ses oreilles.
9. Retournez le bac : posez le loquet et son ressort, puis la plaque du verrou (2 vis M2). Glissez le pack par le dessous et vissez le couvercle (4 vis). Engagez la cassette sur les rails par l'arrière et poussez jusqu'au clic.

## Limites

- Les pièces sont dessinées pour le châssis Mark4 10 pouces. La version d'essai 7 pouces garde des pieds emboîtés génériques et ses supports d'origine.
- Sur le modèle 3D du châssis 10 pouces, les trous de la plaque du bas ne tombent pas exactement sur le carré de 30,5 mm du contrôleur de vol : à vérifier sur le vrai châssis avant de percer quoi que ce soit.
- La coque protège de la pluie et des projections, pas de l'immersion. Le plan de joint n'a pas de joint torique ; un cordon de silicone dans la feuillure améliore l'étanchéité.
