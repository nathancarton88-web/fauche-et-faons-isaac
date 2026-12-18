// Compresse les modèles 3D du site (docs/assets/models/*.glb) pour qu'ils se chargent vite, surtout sur mobile.
//   cd outils && npm install && node compresser_modeles.mjs
// - les maillages très lourds (châssis, pas de vis modélisés filet par filet) sont simplifiés avec meshoptimizer,
//   en gardant les arêtes vives (soudure par attributs, erreur max 0,05 % de la taille du modèle) ;
// - les sommets sont quantifiés (KHR_mesh_quantization) puis compressés (EXT_meshopt_compression) ;
// - le site décode avec MeshoptDecoder (three/addons/libs/meshopt_decoder.module.js).
// Un modèle déjà compressé est laissé tel quel : on peut relancer le script après chaque export.
import { readdirSync, statSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { dedup, prune, weld, simplify, meshopt } from "@gltf-transform/functions";
import { MeshoptEncoder, MeshoptDecoder, MeshoptSimplifier } from "meshoptimizer";

const ICI = dirname(fileURLToPath(import.meta.url));
const DOSSIER = join(ICI, "..", "docs", "assets", "models");
const PLAFOND = 120000; // triangles au-delà desquels on simplifie

await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready, MeshoptSimplifier.ready]);
const io = new NodeIO()
  .registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ "meshopt.encoder": MeshoptEncoder, "meshopt.decoder": MeshoptDecoder });

const triangles = (doc) => doc.getRoot().listMeshes().reduce((n, m) => n + m.listPrimitives().reduce((k, p) => {
  const idx = p.getIndices();
  return k + (idx ? idx.getCount() : p.getAttribute("POSITION").getCount()) / 3;
}, 0), 0);

let avant = 0, apres = 0;
const seuls = process.argv.slice(2);
for (const nom of readdirSync(DOSSIER).filter((f) => f.endsWith(".glb")).sort()) {
  if (seuls.length && !seuls.some((s) => nom.includes(s))) continue;
  const chemin = join(DOSSIER, nom);
  const taille0 = statSync(chemin).size;
  const doc = await io.read(chemin);
  if (doc.getRoot().listExtensionsUsed().some((e) => e.extensionName === "EXT_meshopt_compression")) continue;
  const t0 = triangles(doc);
  if (t0 > PLAFOND) {
    await doc.transform(weld(), simplify({ simplifier: MeshoptSimplifier, ratio: PLAFOND / t0, error: 0.0005 }));
  }
  await doc.transform(dedup(), prune(), meshopt({ encoder: MeshoptEncoder, level: "medium" }));
  await io.write(chemin, doc);
  const taille1 = statSync(chemin).size;
  avant += taille0; apres += taille1;
  console.log(`${nom.padEnd(34)} ${(taille0 / 1e6).toFixed(2).padStart(6)} Mo -> ${(taille1 / 1e6).toFixed(2).padStart(6)} Mo  (${Math.round(t0)} -> ${Math.round(triangles(doc))} triangles)`);
}
console.log(`total ${(avant / 1e6).toFixed(1)} Mo -> ${(apres / 1e6).toFixed(1)} Mo`);
