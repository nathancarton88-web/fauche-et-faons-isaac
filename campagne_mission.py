"""Lance la mission simulée plusieurs fois, avec des faons placés au hasard, puis fait le bilan.

C'est le test qui répond directement au cahier des charges : chaque faon traverse le champ de la caméra
sur plusieurs images, avec la vraie règle de confirmation, le vrai seuil et le vrai freinage du tracteur.

    .\\venv_isaac\\Scripts\\python.exe campagne_mission.py --nombre 1        (d'abord : chronométrer UNE mission)
    .\\venv_isaac\\Scripts\\python.exe campagne_mission.py --nombre 40       (la campagne, à lancer le soir)
    .\\venv_isaac\\Scripts\\python.exe campagne_mission.py                   (bilan seul)

Chaque mission : graine différente (positions et orientations des faons), sans fenêtre, arrêt automatique
à l'atterrissage final. Le bilan de chaque mission s'ajoute à campagnes/campagne.jsonl ; la console
de chaque mission est gardée dans campagnes/journaux/. Ctrl+C arrête proprement ; en relançant,
les graines déjà faites sont sautées.

Le bilan donne, pour chaque faon : signalé à temps (le tracteur s'arrête avant), raté (passé sous la
barre sans alerte) ou écrasé (alerte trop tardive) ; les distances barre-faon à l'alerte et à l'arrêt ;
les fausses alertes par heure de fauche ; et la comparaison avec exigences_detection.py.
"""
import argparse
import json
import math
import os
import statistics
import subprocess
import sys
import time
from datetime import datetime, timedelta

import exigences_detection as ex

DOSSIER = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(DOSSIER, "campagnes")


def lire(fichier):
    if not os.path.isfile(fichier):
        return []
    fiches = []
    with open(fichier, encoding="utf-8") as f:
        for ligne in f:
            ligne = ligne.strip()
            if ligne:
                fiches.append(json.loads(ligne))
    return fiches


def ajouter(fichier, fiche):
    os.makedirs(os.path.dirname(os.path.abspath(fichier)), exist_ok=True)
    with open(fichier, "a", encoding="utf-8") as f:
        f.write(json.dumps(fiche, ensure_ascii=False) + "\n")


def duree(s):
    s = int(round(s))
    return f"{s // 3600} h {s % 3600 // 60:02d}" if s >= 3600 else f"{s // 60} min {s % 60:02d} s"


def lancer(a, graine):
    """Une mission dans un processus à part (Isaac Sim se ferme entre deux missions)."""
    os.makedirs(os.path.join(SORTIE, "journaux"), exist_ok=True)
    journal = os.path.join(SORTIE, "journaux", f"mission_{graine}.txt")
    commande = [sys.executable, a.script, "--headless", "--faons", str(graine), "--nb-faons", str(a.nb_faons),
                "--campagne", os.path.abspath(a.fichier), "--duree-max", str(a.duree_max)]
    with open(journal, "w", encoding="utf-8", errors="replace") as f:
        code = subprocess.call(commande, stdout=f, stderr=subprocess.STDOUT, cwd=os.path.dirname(os.path.abspath(a.script)))
    if not any(fi.get("graine") == graine for fi in lire(a.fichier)):
        ajouter(a.fichier, {"graine": graine, "termine": False, "plantage": True, "code": code,
                            "date": datetime.now().isoformat(timespec="seconds")})
    return journal


def statut_faon(faon, alertes):
    vu = any(al.get("faon") == faon["nom"] for al in alertes)
    if faon.get("ecrase") or faon.get("rate"):
        return "echec"
    if faon.get("sauve") or vu:
        return "a_temps"
    return "non_atteint"


def bilan(fiches):
    exig_texte, exig = ex.bilan()
    geo = exig["geo"]
    obj_faons = ex.OBJECTIFS["faons_signales_a_temps"]
    obj_alarmes = ex.OBJECTIFS["fausses_alarmes_par_heure"]
    missions = [f for f in fiches if not f.get("plantage")]
    t = ["BILAN DE CAMPAGNE", ""]
    if not fiches:
        return "Aucune mission dans le fichier : lancez d'abord campagne_mission.py --nombre 1"
    t.append(f"  Missions : {len(fiches)} lancées, {sum(1 for f in missions if f.get('termine'))} terminées, "
             f"{sum(1 for f in missions if not f.get('termine'))} interrompues (durée maximale), "
             f"{len(fiches) - len(missions)} plantées (voir campagnes/journaux)")
    if not missions:
        return "\n".join(t)
    seuils = sorted({f.get("seuil") for f in missions})
    vitesses = sorted({f.get("vitesse_tracteur_ms") for f in missions})
    t.append(f"  Seuil de confiance : {', '.join(ex.nb(s, 2) for s in seuils if s is not None)} ; "
             f"modèle : {', '.join(sorted({str(f.get('modele')) for f in missions}))} ; "
             f"tracteur à {', '.join(ex.nb(v * 3.6, 1) for v in vitesses if v)} km/h")
    if len(seuils) > 1:
        t.append("  !! Missions faites à des seuils différents : le bilan les mélange.")

    # Faons
    statuts = {"a_temps": 0, "echec": 0, "non_atteint": 0}
    details_echecs = []
    for m in missions:
        for faon in m.get("faons", []):
            s = statut_faon(faon, m.get("alertes", []))
            statuts[s] += 1
            if s == "echec":
                details_echecs.append(f"graine {m.get('graine')}, {faon['nom']} ({ex.nb(faon['x'])} ; {ex.nb(faon['y'])}) : "
                                      + ("écrasé pendant le freinage" if faon.get("ecrase") else "jamais signalé"))
    evalues = statuts["a_temps"] + statuts["echec"]
    t += ["", "FAONS"]
    if evalues:
        bas = 1 - ex.borne_haute(statuts["echec"], evalues)
        t.append(f"  {statuts['a_temps']}/{evalues} signalés à temps ({ex.pc(statuts['a_temps'] / evalues)}), "
                 f"au moins {ex.pc(bas)} avec 95 % de confiance ; {statuts['non_atteint']} jamais atteints "
                 "(mission interrompue avant)")
        if bas >= obj_faons:
            t.append(f"  => Objectif de {ex.pc(obj_faons)} PROUVÉ en simulation.")
        else:
            besoin = math.ceil(math.log(0.05) / math.log(obj_faons)) if statuts["echec"] == 0 else None
            t.append(f"  => Objectif de {ex.pc(obj_faons)} pas encore prouvé"
                     + (f" : il faut au moins {besoin} faons sans aucun échec, soit environ "
                        f"{math.ceil((besoin - evalues) / max(1, evalues / len(missions)))} missions de plus."
                        if besoin else " : il y a des échecs, voir ci-dessous."))
    for d in details_echecs[:20]:
        t.append(f"    échec : {d}")

    # Distances
    vraies = [al for m in missions for al in m.get("alertes", []) if al.get("faon")]
    alerte = [al["barre_alerte_m"] for al in vraies if al.get("barre_alerte_m") is not None]
    arret = [al["barre_arret_m"] for al in vraies if al.get("barre_arret_m") is not None]
    t += ["", "DISTANCE ENTRE L'AVANT DE LA BARRE ET LE FAON"]
    if alerte:
        t.append(f"  À l'alerte : minimum {ex.nb(min(alerte), 2)} m, médiane {ex.nb(statistics.median(alerte), 2)} m "
                 f"({len(alerte)} alertes)")
        trop_tard = sum(1 for d in alerte if d < geo["distance_arret_m"])
        t.append(f"    à 12 km/h avec 1 s de réaction, il faut {ex.nb(geo['distance_arret_m'])} m : "
                 f"{trop_tard} alerte(s) seraient arrivées trop tard")
    if arret:
        t.append(f"  À l'arrêt du tracteur (freinage simulé) : minimum {ex.nb(min(arret), 2)} m, "
                 f"médiane {ex.nb(statistics.median(arret), 2)} m")

    # Fausses alertes
    fausses = sum(1 for m in missions for al in m.get("alertes", []) if not al.get("faon"))
    heures = sum(m.get("temps_fauche_s", 0.0) for m in missions) / 3600
    t += ["", "FAUSSES ALERTES"]
    if heures > 0:
        par_h = fausses / heures
        haut = ex.borne_haute_poisson(fausses) / heures
        t.append(f"  {fausses} en {ex.nb(heures * 60, 0)} min de fauche simulée : {ex.nb(par_h, 2)} par heure, "
                 f"au plus {ex.nb(haut, 2)} par heure avec 95 % de confiance")
        if haut <= obj_alarmes:
            t.append(f"  => Objectif de {ex.nb(obj_alarmes, 1)} par heure PROUVÉ en simulation.")
        else:
            besoin_h = ex.borne_haute_poisson(fausses) / obj_alarmes
            t.append(f"  => Objectif de {ex.nb(obj_alarmes, 1)} par heure pas encore prouvé"
                     + (f" : il faut au moins {ex.nb(besoin_h, 1)} h de fauche sans fausse alerte."
                        if fausses == 0 else "."))
    t.append(f"  Vérifications sur place sans faon : {sum(m.get('verifications_sans_faon', 0) for m in missions)} ; "
             f"signalements abandonnés par le drone : {sum(m.get('abandons', 0) for m in missions)}")

    t += ["", "LIMITES",
          "  Une seule prairie simulée et un seul modèle de faon : la preuve vaut pour la simulation.",
          "  Le tracteur simulé freine sans temps de réaction : la distance à l'arrêt est optimiste ;",
          "  la ligne « à 12 km/h avec 1 s de réaction » se fonde sur la distance à l'alerte."]
    return exig_texte + "\n\n" + "\n".join(t)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--nombre", type=int, default=0, help="missions à lancer (0 = bilan seul)")
    p.add_argument("--nb-faons", type=int, default=6, help="faons par mission")
    p.add_argument("--graine-depart", type=int, default=1000)
    p.add_argument("--fichier", default=os.path.join(SORTIE, "campagne.jsonl"))
    p.add_argument("--duree-max", type=float, default=3600, help="secondes simulées par mission, au plus")
    p.add_argument("--script", default=os.path.join(DOSSIER, "fauche_mission_isaac.py"))
    a = p.parse_args()

    faites = {f.get("graine") for f in lire(a.fichier)}
    graines, g = [], a.graine_depart
    while len(graines) < a.nombre:
        if g not in faites:
            graines.append(g)
        g += 1
    debut = time.time()
    try:
        for k, graine in enumerate(graines, 1):
            t0 = time.time()
            print(f"[CAMPAGNE] Mission {k}/{len(graines)}, graine {graine}, {a.nb_faons} faons...", flush=True)
            journal = lancer(a, graine)
            fiche = next((f for f in reversed(lire(a.fichier)) if f.get("graine") == graine), {})
            if fiche.get("plantage"):
                resume = f"PLANTÉE (code {fiche.get('code')}), voir {journal}"
            else:
                vus = sum(1 for faon in fiche.get("faons", []) if statut_faon(faon, fiche.get("alertes", [])) == "a_temps")
                fausses = sum(1 for al in fiche.get("alertes", []) if not al.get("faon"))
                resume = (f"{vus}/{len(fiche.get('faons', []))} faons signalés à temps, {fausses} fausse(s) alerte(s)"
                          + ("" if fiche.get("termine") else ", interrompue"))
            par_mission = (time.time() - debut) / k
            fin = datetime.now() + timedelta(seconds=par_mission * (len(graines) - k))
            print(f"[CAMPAGNE]   {resume} - {duree(time.time() - t0)}"
                  + (f" ; fin estimée vers {fin:%H:%M}" if k < len(graines) else ""), flush=True)
    except KeyboardInterrupt:
        print("\n[CAMPAGNE] Arrêtée. Relancez la même commande pour continuer.")

    texte = bilan(lire(a.fichier))
    os.makedirs(SORTIE, exist_ok=True)
    with open(os.path.join(SORTIE, "bilan.txt"), "w", encoding="utf-8") as f:
        f.write(texte + "\n")
    print("\n" + texte + f"\n\n[CAMPAGNE] Bilan : {os.path.join(SORTIE, 'bilan.txt')}")


if __name__ == "__main__":
    main()
