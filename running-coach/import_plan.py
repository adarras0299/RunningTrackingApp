#!/usr/bin/env python3
"""
Import du plan d'entraînement 10K depuis l'export Notion.
Lance ce script APRÈS avoir démarré l'app (python start.py).

Usage:
    python import_plan.py
"""

import sys
import os
import csv
import io
from datetime import datetime

try:
    import requests
except ImportError:
    print("Le module 'requests' n'est pas installe.")
    print("Activez le venv ou lancez :")
    ROOT = os.path.dirname(os.path.abspath(__file__))
    if sys.platform == "win32":
        pip = os.path.join(ROOT, "venv", "Scripts", "pip.exe")
    else:
        pip = os.path.join(ROOT, "venv", "bin", "pip")
    print(f'  "{pip}" install requests')
    sys.exit(1)

BASE = "http://localhost:8000"

# ============================================================
# Données du plan (extraites de l'export Notion)
# ============================================================

CSV_DATA = """Séance,Date,Execution,Exercice,Notes,Phase,RPE,Ressenti,Type
1.1,19/11/2025,Yes,Footing EF 45',,Fondation,5,"reprise, bonnes sensations",Footing
1.2,21/11/2025,Yes,Fartlek 6x1' rapide / 2' lente,,Fondation,6,Trop cool de courir ! Un peu froid !,Fartlek
1.3,22/11/2025,Yes,Footing EF 50',,Fondation,5,"Couru vachement plus vite que d'habitudes, super sensations ! Grosse avancée en économie de course et sur ma foulée",Footing
2.1,24/11/2025,Yes,Footing EF 50',,Fondation,4,"Couru en mode chill sous la pluie, pas de prise de tête",Footing
2.2,25/11/2025,Yes,Fartlek 8x1' rapide / 2' lente,,Fondation,7,"C'était dur, je me suis vraiment tué sur le dernier coup ! c'est hyper plaisant de faire des séances de qualité, pas de douleurs particulières",Fartlek
2.3,27/11/2025,Yes,Renfo + Footing EF 30',,Fondation,,,Footing
2.4,29/11/2025,Yes,Footing EF 60',,Fondation,4,,Sortie Longue
3.1,01/12/2025,Yes,Footing EF 50',,Fondation,5,"Un peu de fatigue, plus que d'habitude",Footing
3.2,02/12/2025,Yes,"Côtes : 8x20-25s",,Fondation,9,"Hyper difficile, fin d'entraînement après 6 côtes. Cardio plutôt elevé mais surtout plus de souffle. Impossible de trotiner entre les côtes, que de la marche",Fartlek
3.3,04/12/2025,Yes,Renfo + Footing EF 35',,Fondation,,,Footing
3.4,06/12/2025,Yes,Footing EF 70',,Fondation,,,Sortie Longue
4.1,08/12/2025,Yes,Footing EF 45',,Fondation,,,Footing
4.2,09/12/2025,Yes,Fartlek 6x1' rapide / 2' lente,,Fondation,,,Fartlek
4.3,11/12/2025,Yes,Footing EF 45',,Fondation,,,Footing
4.4,13/12/2025,Yes,Footing EF 70',,Fondation,,,Sortie Longue
5.1,15/12/2025,Yes,Footing EF 50',,Développement,,,Footing
5.2,17/12/2025,Yes,"12x300m, 1'30\" repos","Objectif par 300 m : 1'20 → 1'25. Départ lent : 1'25–1'26. Stabilisation : 1'22–1'24. Récup : marche + micro trot. Pas de sprint, jamais",Développement,,,VMA
5.3,18/12/2025,Yes,Footing EF 45',,Développement,,"1h avec un peu de marche au milieu, avec Mam's",Footing
5.4,20/12/2025,Yes,Footing EF 75',,Développement,,,Sortie Longue
6.1,22/12/2025,Yes,Footing EF 50',,Développement,,,Footing
6.2,23/12/2025,Yes,2x10' seuil (AS10+20"),"Allure cible : 5'45–5'50/km ! Interdiction de descendre sous 5'40",Développement,,,Seuil
6.3,25/12/2025,Yes,Footing EF 45',,Développement,,,Footing
6.4,27/12/2025,No,Footing EF 75',,Développement,,,Sortie Longue
7.1,29/12/2025,Yes,Footing EF 50',,Développement,,,Footing
7.2,30/12/2025,Yes,"10x400m, 1'30\" repos","Temps cible : 1'50 à 1'52. Si tu passes sous 1'48 → trop vite. Si tu es à 1'55 → trop lent",Développement,,,VMA
7.3,01/01/2026,Yes,Footing EF 45',,Développement,,,Footing
7.4,03/01/2026,Yes,Footing EF 80',,Développement,,,Sortie Longue
8.1,05/01/2026,Yes,Footing EF 50',,Développement,,,Footing
8.2,06/01/2026,Yes,3x8' seuil,"5'40–5'45/km. Tu dois finir la 3e répétition encore propre.",Développement,,,Seuil
8.3,08/01/2026,Yes,Footing EF 45',,Développement,,,Footing
8.4,10/01/2026,Yes,Footing EF 80',,Développement,,,Sortie Longue
9.1,12/01/2026,No,Footing EF 50',,Développement,,,Footing
9.2,13/01/2026,Yes,"15x200m, 1' repos","Temps cible : 46–50 s / 3'50–4'05/km",Développement,,"Explosé au bout de 3x200",VMA
9.3,15/01/2026,No,Footing EF 45',,Développement,,,Footing
9.4,17/01/2026,Yes,Footing EF 80',,Développement,,,Sortie Longue
10.1,02/02/2026,Yes,Footing EF 50',,Développement,,,Footing
10.2,05/02/2026,Yes,2x12' seuil,"5'35–5'40/km, 2,10 à 2,15 km",Développement,,,Seuil
10.3,05/02/2026,No,Footing EF 45',,Développement,,,Footing
10.4,07/02/2026,No,Footing EF 85',,Développement,,,Sortie Longue
11.1,09/02/2026,No,Footing EF 50',,Développement,,,Footing
11.2,10/02/2026,No,"8x500m, 1'30\" repos","2'18 à 2'22, 4'35 à 4'45 / km",Développement,,,VMA
11.3,12/02/2026,No,Footing EF 45',,Développement,,,Footing
11.4,14/02/2026,No,Footing EF 80',,Développement,,,Sortie Longue
12.1,16/02/2026,Yes,Footing EF 50',,Développement,,,Footing
12.2,17/02/2026,No,20' seuil,"Objectif : test déguisé. Allure cible : 5'35/km, tu dois finir solide, en étant constant",Développement,,,Seuil
12.3,19/02/2026,No,Footing EF 45',,Développement,,,Footing
12.4,21/02/2026,No,Footing EF 80',,Développement,,,Sortie Longue
13.1,23/02/2026,No,Footing EF 50',,Spécifique,,,Footing
13.2,24/02/2026,No,"3x2000m AS10, 1'30\" repos","5'10–5'15/km",Spécifique,,,AS10
13.3,26/02/2026,No,Footing EF 40' + éducatifs,,Spécifique,,,Footing
13.4,28/02/2026,No,Footing EF 70',,Spécifique,,,Sortie Longue
14.1,02/03/2026,No,Footing EF 50',,Spécifique,,,Footing
14.2,03/03/2026,No,"8×1000m AS10, 1'30\" repos","5'05–5'10/km",Spécifique,,,AS10
14.3,05/03/2026,No,Footing EF 40' + éducatifs,,Spécifique,,,Footing
14.4,07/03/2026,No,Footing EF 70',,Spécifique,,,Sortie Longue
15.1,09/03/2026,No,Footing EF 50',,Spécifique,,,Footing
15.2,10/03/2026,No,2×3000m + 1×1000m AS10,"5'00–5'05/km",Spécifique,,,AS10
15.3,12/03/2026,No,Footing EF 40' + éducatifs,,Spécifique,,,Footing
15.4,14/03/2026,No,Footing EF 70',,Spécifique,,,Sortie Longue
16.1,16/03/2026,No,Footing EF 50',,Spécifique,,,Footing
16.2,17/03/2026,No,6x400m AS10,"5'00/km",Spécifique,,,AS10
16.3,19/03/2026,No,Footing EF 40' + éducatifs,,Spécifique,,,Footing
16.4,21/03/2026,No,Footing EF 30',,Spécifique,,,Footing
17.1,23/03/2026,No,6km à 97% AS10,"Dernière séance de qualité avant la course (J-10)",Affûtage,,,AS10
17.2,24/03/2026,No,Footing EF 30',,Affûtage,,,Footing
"""

# ============================================================
# Mapping des types Notion → types app
# ============================================================

TYPE_MAP = {
    "Footing": "easy_run",
    "Fartlek": "fartlek",
    "Sortie Longue": "long_run",
    "VMA": "intervals",
    "Seuil": "tempo",
    "AS10": "tempo",  # allure spécifique 10K = tempo/seuil
}

# ============================================================
# Estimation de la distance d'après la durée (footing ~6:30/km)
# ============================================================

def estimate_distance(exercice: str, workout_type: str) -> float | None:
    """Estime la distance en km d'après la description de la séance"""
    import re

    # Chercher une durée en minutes dans le titre
    match = re.search(r"(\d+)'", exercice)
    if match:
        minutes = int(match.group(1))
        # Footing EF ≈ 6:15-6:30/km, Seuil ≈ 5:30-5:45/km
        if workout_type in ("easy_run", "recovery"):
            return round(minutes / 6.4, 1)
        elif workout_type in ("long_run",):
            return round(minutes / 6.5, 1)
        elif workout_type in ("tempo",):
            return round(minutes / 5.7, 1)
        else:
            return round(minutes / 6.2, 1)

    # Séances spécifiques avec distances connues
    if "300m" in exercice:
        # 12x300m + échauffement + récup ≈ 8-9km total
        match_reps = re.search(r"(\d+)x300", exercice)
        if match_reps:
            return round(int(match_reps.group(1)) * 0.3 + 4, 1)
    if "400m" in exercice:
        match_reps = re.search(r"(\d+)x?400", exercice.replace("×", "x"))
        if match_reps:
            return round(int(match_reps.group(1)) * 0.4 + 4, 1)
    if "500m" in exercice:
        match_reps = re.search(r"(\d+)x500", exercice)
        if match_reps:
            return round(int(match_reps.group(1)) * 0.5 + 4, 1)
    if "200m" in exercice:
        match_reps = re.search(r"(\d+)x200", exercice)
        if match_reps:
            return round(int(match_reps.group(1)) * 0.2 + 3, 1)
    if "1000m" in exercice:
        match_reps = re.search(r"(\d+)x?1000|(\d+)×1000", exercice)
        if match_reps:
            n = int(match_reps.group(1) or match_reps.group(2))
            return round(n * 1.0 + 4, 1)
    if "2000m" in exercice:
        match_reps = re.search(r"(\d+)x?2000", exercice)
        if match_reps:
            return round(int(match_reps.group(1)) * 2.0 + 3, 1)
    if "3000m" in exercice:
        return round(2 * 3.0 + 1.0 + 3, 1)  # 2×3000 + 1×1000

    # 6km à 97% AS10
    if "6km" in exercice:
        return 8.0  # avec échauffement/retour au calme

    # Côtes
    if "Côtes" in exercice:
        return 6.0

    return None


def extract_pace(notes: str, workout_type: str) -> str | None:
    """Extrait l'allure cible des notes"""
    import re

    if not notes:
        if workout_type == "easy_run":
            return "6:15-6:30"
        elif workout_type == "long_run":
            return "6:20-6:40"
        return None

    # Chercher des patterns d'allure (X'XX/km)
    match = re.search(r"(\d[':]\d{2})[–-](\d[':]\d{2})/km", notes)
    if match:
        p1 = match.group(1).replace("'", ":")
        p2 = match.group(2).replace("'", ":")
        return f"{p1}-{p2}"

    match = re.search(r"(\d[':]\d{2})/km", notes)
    if match:
        return match.group(1).replace("'", ":")

    if workout_type == "easy_run":
        return "6:15-6:30"
    elif workout_type == "long_run":
        return "6:20-6:40"

    return None


def main():
    print("Import du plan 10K dans Running Coach")
    print("=" * 50)

    # 1. Créer le plan
    print("\n[1/3] Creation du plan...")
    try:
        resp = requests.post(f"{BASE}/api/plans", timeout=5, json={
            "name": "Prépa 10K — Début 2026",
            "description": (
                "Plan de préparation 10K sur 17 semaines + affûtage.\n"
                "4 phases : Fondation (S1-4), Développement (S5-12), "
                "Spécifique (S13-16), Affûtage (S17+).\n"
                "Pause de 2 semaines entre S9 et S10.\n"
                "Course le 5 avril 2026."
            ),
            "start_date": "2025-11-19",
            "end_date": "2026-04-05",
            "goal": "10K — objectif ~51-52 min (allure 5'10/km)",
        })
        resp.raise_for_status()
        plan = resp.json()
        plan_id = plan["id"]
        print(f"   OK - Plan cree (ID: {plan_id})")
    except Exception as e:
        print(f"   ERREUR : {e}")
        print("   Vérifiez que l'app est lancée sur http://localhost:8000")
        return

    # 2. Parser et importer les séances
    print("\n[2/3] Import des seances...")

    reader = csv.DictReader(io.StringIO(CSV_DATA.strip()))
    workouts = []

    for row in reader:
        seance = row["Séance"].strip()
        date_str = row["Date"].strip()
        execution = row["Execution"].strip()
        exercice = row["Exercice"].strip()
        notes = row["Notes"].strip()
        phase = row["Phase"].strip()
        rpe = row["RPE"].strip()
        ressenti = row["Ressenti"].strip()
        workout_type_raw = row["Type"].strip()

        if not date_str or not exercice:
            continue

        # Parse date (DD/MM/YYYY → YYYY-MM-DD)
        try:
            dt = datetime.strptime(date_str, "%d/%m/%Y")
            date_iso = dt.strftime("%Y-%m-%d")
        except ValueError:
            print(f"   ATTENTION: Date invalide pour {seance}: {date_str}")
            continue

        # Map type
        app_type = TYPE_MAP.get(workout_type_raw, "other")

        # Week number
        week_num = None
        if seance and "." in seance:
            try:
                week_num = int(seance.split(".")[0])
            except ValueError:
                pass

        # Status
        status = "completed" if execution == "Yes" else "planned"

        # Estimate distance
        distance = estimate_distance(exercice, app_type)

        # Extract target pace
        pace = extract_pace(notes, app_type)

        # Build notes field
        all_notes = []
        if phase:
            all_notes.append(f"Phase: {phase}")
        if rpe:
            all_notes.append(f"RPE: {rpe}/10")
        if ressenti:
            all_notes.append(f"Ressenti: {ressenti}")

        workout = {
            "plan_id": plan_id,
            "date": date_iso,
            "workout_type": app_type,
            "title": f"[{seance}] {exercice}" if seance else exercice,
            "description": notes if notes else None,
            "planned_distance_km": distance,
            "planned_duration_min": None,
            "planned_pace_min_km": pace,
            "target_hr_zone": None,
            "week_number": week_num,
            "notes": " | ".join(all_notes) if all_notes else None,
        }
        workouts.append((workout, status))

    # Sort by date
    workouts.sort(key=lambda x: x[0]["date"])

    # Batch create
    payloads = [w for w, _ in workouts]
    try:
        resp = requests.post(f"{BASE}/api/workouts/batch", timeout=10, json=payloads)
        resp.raise_for_status()
        result = resp.json()
        print(f"   OK - {result['created']} seances importees")
    except Exception as e:
        print(f"   ERREUR batch : {e}")
        return

    # 3. Update statuses for completed workouts
    print("\n[3/3] Mise a jour des statuts (seances deja faites)...")
    ids = result["ids"]
    completed = 0
    skipped = 0
    for i, (_, status) in enumerate(workouts):
        if status == "completed" and i < len(ids):
            try:
                requests.put(f"{BASE}/api/workouts/{ids[i]}", timeout=5, json={"status": "completed"})
                completed += 1
            except:
                pass
        elif status != "completed":
            # Check if date is past and not done → skipped
            w_date = workouts[i][0]["date"]
            if w_date < datetime.now().strftime("%Y-%m-%d") and status != "completed":
                try:
                    requests.put(f"{BASE}/api/workouts/{ids[i]}", timeout=5, json={"status": "skipped"})
                    skipped += 1
                except:
                    pass

    print(f"   OK - {completed} seances marquees comme faites")
    print(f"   {skipped} seances marquees comme ratees")

    # Summary
    print("\n" + "=" * 50)
    print("  Import termine !")
    print("=" * 50)

    total = len(workouts)
    types_count = {}
    for w, _ in workouts:
        t = w["workout_type"]
        types_count[t] = types_count.get(t, 0) + 1

    print(f"\nResume :")
    print(f"   Total : {total} seances sur 17 semaines")
    print(f"   Faites : {completed}")
    print(f"   A venir : {total - completed - skipped}")
    print(f"   Ratees : {skipped}")
    print(f"\nRepartition :")
    type_labels = {
        "easy_run": "Footing EF",
        "long_run": "Sortie longue",
        "fartlek": "Fartlek",
        "intervals": "VMA",
        "tempo": "Seuil / AS10",
    }
    for t, count in sorted(types_count.items(), key=lambda x: -x[1]):
        label = type_labels.get(t, t)
        print(f"   {label}: {count} seances")

    print(f"\nObjectif : 10K ~ 51-52 min (AS10 : 5'10/km)")
    print(f"Course : 5 avril 2026")
    print(f"\nOuvrez http://localhost:8000 pour voir votre plan !")


if __name__ == "__main__":
    main()
