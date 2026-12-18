# Pièces imprimées de la version 10 pouces fermée

Les fichiers STL de ce dossier sont produits par `pieces_imprimables.py`, à la racine du dépôt :

```
python3 pieces_imprimables.py
```

Le script écrit aussi les mêmes pièces en GLB dans `docs/assets/models/imp_*.glb`. C'est ce que le site affiche, donc la maquette 3D et les fichiers d'impression ne peuvent pas diverger.

Toutes les pièces sont fermées (« watertight »). Les cotes sont en millimètres et chaque pièce est posée dans son sens d'impression.

## Pièces

| Fichier | Qté | Matière | Sens d'impression, supports |
|---|---|---|---|
| `capot.stl` | 1 | ASA (ou PETG) blanc ou noir | Posé sur son plan de joint, ouverture vers le plateau. Supports arborescents sous le toit et le logement du hublot arrière. 267 mm de long : il passe en diagonale sur un plateau de 256 × 256 mm. |
| `fond.stl` | 1 | ASA noir | Face extérieure sur le plateau, sans support |
| `menton.stl` | 1 | ASA noir | Bride sur le plateau, sans support |
| `rail.stl` | 2 | ASA ou PETG | Âme sur le plateau, sans support. Les fraisures des vis sont côté plateau. |
| `cassette_bac.stl` | 1 | ASA | Dessus (les gorges des rails) sur le plateau, ouverture en haut. Supports seulement dans les découpes XT60 et JST. |
| `cassette_couvercle.stl` | 1 | ASA | À plat, sans support. Il ferme le dessous de la cassette. |
| `socle_lidar.stl` | 1 | ASA noir | À plat, sans support |
| `chapeau_lidar.stl` | 1 | ASA | Bord sur le plateau, sans support |
| `bague_hublot_arriere.stl`, `bague_hublot_sol.stl` | 1 de chaque | ASA noir | À plat, sans support |
| `passe_bras_N_haut.stl`, `passe_bras_N_bas.stl` | 4 + 4 | TPU 95A | Face de coupe sur le plateau. Chaque passe-bras entoure le bras et ses 3 fils moteur, avec une collerette de chaque côté de la paroi. |

Réglages conseillés :
- Coque, cassette et bagues : couche de 0,2 mm, 4 périmètres (la paroi fait 1,6 mm et sera donc pleine), remplissage de 30 % en gyroïde.
- L'ASA tient mieux au soleil et à la chaleur du Pi que le PETG. Imprimez-le en enceinte fermée.

## Hublots

Les fenêtres des caméras ne sont pas imprimées. Ce sont des disques de polycarbonate (ou de PMMA) de 2 mm, découpés au laser ou à l'emporte-pièce.

Chaque disque se pose dans un logement creusé dans la paroi. Une bague imprimée le serre, tenue par 3 vis M2 ; un joint plat en silicone de 0,5 à 1 mm, ou un fin cordon de silicone neutre, se place sous la bague.

Il y a deux hublots :
- Le hublot arrière, sur la facette perpendiculaire à l'axe de la caméra arrière : disque de Ø 23 mm.
- Le hublot sol, sous le menton, devant la caméra nadir : disque de Ø 22 mm.

Les disques ronds se découpent facilement et serrent régulièrement sur tout leur tour. Le champ des deux caméras passe dans l'ouverture (vérifié sur la maquette).

## Visserie et achats

| Pièce | Qté | Usage |
|---|---|---|
| Inserts laiton M3 (à chaud, L 4 mm) | 6 + 6 + 4 + 4 | Joint capot/fond, rails, menton, couvercle de cassette |
| Vis M3 × 6 tête fraisée (ISO 10642) | 6 | Rails : la tête est noyée dans l'âme, rien ne dépasse sous le rail |
| Vis M3 × 10 BHC | 14 | Capot/fond et pions (têtes dans les lamages du fond), menton, couvercle de cassette (par-dessous) |
| Vis M2 × 6 | 6 | Bagues des hublots |
| Vis M2,5 × 6 | 4 | RPLiDAR C1 sur son socle |
| Disques polycarbonate 2 mm | Ø 23 et Ø 22 | Hublots |
| Presse-étoupe M12 (câble 3–6,5 mm) | 1 | Câble du LiDAR, dans le toit |
| Presse-étoupe M8 | 1 | Câble d'antenne LoRa, sur le flanc |
| Bouchons silicone XT60 + JST-XH | 1 + 1 | Port de charge de la cassette |
| Molex EXTreme PowerEdge 45911-0001 | 1 | Prise de la cassette, dans le menton |

## Ordre de montage

1. Posez les inserts M3 au fer à souder (230 °C pour l'ASA) dans le capot, le fond, le bac de cassette et le menton.
2. Vissez les deux rails sous le fond, puis le menton avec sa prise Molex. Posez le disque et la bague du hublot sol.
3. Posez le châssis complet dans le fond, avec les bras dans leurs encoches. Placez les demi-passe-bras du bas sous chaque bras, puis ceux du haut par-dessus. Vissez les pions sur les entretoises du châssis.
4. Dans le capot, posez le hublot arrière, le socle du LiDAR et les deux presse-étoupes. Passez les câbles du LiDAR et de l'antenne dans les presse-étoupes avant de serrer leurs écrous.
5. Fermez le capot sur le fond : la lèvre du fond entre dans la feuillure du capot. Serrez les 6 vis M3 par-dessous, et serrez les écrous des presse-étoupes.
6. Fixez le LiDAR sur le socle, puis posez le chapeau.
7. Retournez le bac, glissez-y le pack par le dessous et vissez le couvercle (4 vis par-dessous). Engagez la cassette sur les rails par l'arrière et poussez jusqu'à ce que la languette entre dans la prise Molex.

## Limites

- Les supports imprimés intérieurs sont encore les modèles du site, sans STL : supports des caméras, support LoRa, clip d'antenne, pieds en TPU.
- La coque protège de la pluie et des projections, pas de l'immersion. Le plan de joint n'a pas de joint torique ; un cordon de silicone dans la feuillure améliore l'étanchéité.
