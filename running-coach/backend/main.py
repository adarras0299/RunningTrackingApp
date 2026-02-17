"""
Running Coach - Main FastAPI Application
Local app for tracking running training with Strava sync and Claude AI chat.
"""

import os
import json
from datetime import datetime, date, timedelta
from typing import Optional
from contextlib import asynccontextmanager

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, Depends, HTTPException, Query, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func
import httpx

from database import (
    init_db, get_db, SessionLocal,
    TrainingPlan, PlannedWorkout, StravaActivity, ChatMessage,
    WorkoutStatus, WorkoutType,
)
from strava_sync import (
    get_auth_url, exchange_code, sync_activities, get_strava_status,
    speed_to_pace, format_duration,
)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="Running Coach", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Pydantic Models ---

class PlanCreate(BaseModel):
    name: str
    description: Optional[str] = None
    start_date: str  # YYYY-MM-DD
    end_date: str
    goal: Optional[str] = None

class PlanUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    goal: Optional[str] = None

class WorkoutCreate(BaseModel):
    plan_id: int
    date: str  # YYYY-MM-DD
    workout_type: str = "easy_run"
    title: str
    description: Optional[str] = None
    planned_distance_km: Optional[float] = None
    planned_duration_min: Optional[float] = None
    planned_pace_min_km: Optional[str] = None
    target_hr_zone: Optional[str] = None
    week_number: Optional[int] = None
    notes: Optional[str] = None

class WorkoutUpdate(BaseModel):
    date: Optional[str] = None
    week_number: Optional[int] = None
    workout_type: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    planned_distance_km: Optional[float] = None
    planned_duration_min: Optional[float] = None
    planned_pace_min_km: Optional[str] = None
    target_hr_zone: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None
    strava_activity_id: Optional[str] = None

class ChatRequest(BaseModel):
    message: str

class LinkActivityRequest(BaseModel):
    workout_id: int
    strava_activity_id: str


# ============================================================
# TRAINING PLAN ROUTES
# ============================================================

@app.get("/api/plans")
def list_plans(db: Session = Depends(get_db)):
    plans = db.query(TrainingPlan).order_by(TrainingPlan.start_date.desc()).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "description": p.description,
            "start_date": p.start_date.isoformat(),
            "end_date": p.end_date.isoformat(),
            "goal": p.goal,
        }
        for p in plans
    ]


@app.post("/api/plans")
def create_plan(plan: PlanCreate, db: Session = Depends(get_db)):
    new_plan = TrainingPlan(
        name=plan.name,
        description=plan.description,
        start_date=date.fromisoformat(plan.start_date),
        end_date=date.fromisoformat(plan.end_date),
        goal=plan.goal,
    )
    db.add(new_plan)
    db.commit()
    db.refresh(new_plan)
    return {"id": new_plan.id, "name": new_plan.name}


@app.put("/api/plans/{plan_id}")
def update_plan(plan_id: int, data: PlanUpdate, db: Session = Depends(get_db)):
    plan = db.query(TrainingPlan).filter_by(id=plan_id).first()
    if not plan:
        raise HTTPException(404, "Plan non trouvé")

    update_data = data.model_dump(exclude_unset=True)
    if "start_date" in update_data and update_data["start_date"] is not None:
        update_data["start_date"] = date.fromisoformat(update_data["start_date"])
    if "end_date" in update_data and update_data["end_date"] is not None:
        update_data["end_date"] = date.fromisoformat(update_data["end_date"])

    for key, value in update_data.items():
        setattr(plan, key, value)

    db.commit()
    db.refresh(plan)
    return {
        "id": plan.id,
        "name": plan.name,
        "description": plan.description,
        "start_date": plan.start_date.isoformat(),
        "end_date": plan.end_date.isoformat(),
        "goal": plan.goal,
    }


@app.delete("/api/plans/{plan_id}")
def delete_plan(plan_id: int, db: Session = Depends(get_db)):
    plan = db.query(TrainingPlan).filter_by(id=plan_id).first()
    if not plan:
        raise HTTPException(404, "Plan non trouvé")
    db.query(PlannedWorkout).filter_by(plan_id=plan_id).delete()
    db.delete(plan)
    db.commit()
    return {"ok": True}


# ============================================================
# WORKOUT ROUTES
# ============================================================

@app.get("/api/workouts")
def list_workouts(
    plan_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(PlannedWorkout)
    if plan_id:
        query = query.filter(PlannedWorkout.plan_id == plan_id)
    if start_date:
        query = query.filter(PlannedWorkout.date >= date.fromisoformat(start_date))
    if end_date:
        query = query.filter(PlannedWorkout.date <= date.fromisoformat(end_date))
    
    workouts = query.order_by(PlannedWorkout.date).all()

    result = []
    for w in workouts:
        # If linked to a Strava activity, get the actual data
        actual = None
        if w.strava_activity_id:
            sa = db.query(StravaActivity).filter_by(strava_id=w.strava_activity_id).first()
            if sa:
                actual = {
                    "distance_km": sa.distance_km,
                    "duration": format_duration(sa.moving_time_sec or 0),
                    "pace": sa.average_pace_min_km,
                    "avg_hr": sa.average_heartrate,
                    "max_hr": sa.max_heartrate,
                    "cadence": sa.average_cadence,
                    "elevation": sa.total_elevation_gain,
                    "calories": sa.calories,
                }

        result.append({
            "id": w.id,
            "plan_id": w.plan_id,
            "date": w.date.isoformat(),
            "workout_type": w.workout_type,
            "title": w.title,
            "description": w.description,
            "planned_distance_km": w.planned_distance_km,
            "planned_duration_min": w.planned_duration_min,
            "planned_pace_min_km": w.planned_pace_min_km,
            "target_hr_zone": w.target_hr_zone,
            "week_number": w.week_number,
            "status": w.status,
            "notes": w.notes,
            "strava_activity_id": w.strava_activity_id,
            "actual": actual,
        })

    return result


@app.post("/api/workouts")
def create_workout(workout: WorkoutCreate, db: Session = Depends(get_db)):
    new_workout = PlannedWorkout(
        plan_id=workout.plan_id,
        date=date.fromisoformat(workout.date),
        workout_type=workout.workout_type,
        title=workout.title,
        description=workout.description,
        planned_distance_km=workout.planned_distance_km,
        planned_duration_min=workout.planned_duration_min,
        planned_pace_min_km=workout.planned_pace_min_km,
        target_hr_zone=workout.target_hr_zone,
        week_number=workout.week_number,
        notes=workout.notes,
    )
    db.add(new_workout)
    db.commit()
    db.refresh(new_workout)
    return {"id": new_workout.id}


@app.post("/api/workouts/batch")
def create_workouts_batch(workouts: list[WorkoutCreate], db: Session = Depends(get_db)):
    """Create multiple workouts at once (useful for importing a plan)"""
    ids = []
    for w in workouts:
        new_w = PlannedWorkout(
            plan_id=w.plan_id,
            date=date.fromisoformat(w.date),
            workout_type=w.workout_type,
            title=w.title,
            description=w.description,
            planned_distance_km=w.planned_distance_km,
            planned_duration_min=w.planned_duration_min,
            planned_pace_min_km=w.planned_pace_min_km,
            target_hr_zone=w.target_hr_zone,
            week_number=w.week_number,
            notes=w.notes,
        )
        db.add(new_w)
        db.flush()
        ids.append(new_w.id)
    db.commit()
    return {"created": len(ids), "ids": ids}


@app.put("/api/workouts/{workout_id}")
def update_workout(workout_id: int, data: WorkoutUpdate, db: Session = Depends(get_db)):
    workout = db.query(PlannedWorkout).filter_by(id=workout_id).first()
    if not workout:
        raise HTTPException(404, "Entraînement non trouvé")
    
    update_data = data.model_dump(exclude_unset=True)
    if "date" in update_data and update_data["date"] is not None:
        update_data["date"] = date.fromisoformat(update_data["date"])
    for key, value in update_data.items():
        setattr(workout, key, value)

    db.commit()
    return {"ok": True}


@app.delete("/api/workouts/{workout_id}")
def delete_workout(workout_id: int, db: Session = Depends(get_db)):
    workout = db.query(PlannedWorkout).filter_by(id=workout_id).first()
    if not workout:
        raise HTTPException(404)
    db.delete(workout)
    db.commit()
    return {"ok": True}


@app.post("/api/workouts/link")
def link_workout_to_activity(data: LinkActivityRequest, db: Session = Depends(get_db)):
    """Link a planned workout to a Strava activity"""
    workout = db.query(PlannedWorkout).filter_by(id=data.workout_id).first()
    if not workout:
        raise HTTPException(404, "Entraînement non trouvé")
    
    workout.strava_activity_id = data.strava_activity_id
    workout.status = WorkoutStatus.COMPLETED
    db.commit()
    return {"ok": True}


# ============================================================
# STRAVA ROUTES
# ============================================================

@app.get("/api/strava/status")
async def strava_status():
    return await get_strava_status()


@app.get("/api/strava/auth")
async def strava_auth():
    """Redirect to Strava authorization"""
    url = get_auth_url()
    return RedirectResponse(url)


@app.get("/api/strava/callback")
async def strava_callback(code: str = Query(...)):
    """Handle Strava OAuth callback"""
    try:
        await exchange_code(code)
        return RedirectResponse("/?strava=connected")
    except Exception as e:
        return RedirectResponse(f"/?strava=error&message={str(e)}")


@app.post("/api/strava/sync")
async def trigger_sync():
    """Sync latest activities from Strava"""
    try:
        # Sync activities from last 30 days
        after = int((datetime.utcnow() - timedelta(days=30)).timestamp())
        synced = await sync_activities(after_timestamp=after)
        return {"synced": len(synced), "activities": synced}
    except Exception as e:
        raise HTTPException(500, str(e))


@app.get("/api/strava/activities")
def list_strava_activities(
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    activities = (
        db.query(StravaActivity)
        .order_by(StravaActivity.date.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": a.id,
            "strava_id": a.strava_id,
            "name": a.name,
            "type": a.activity_type,
            "date": a.date.isoformat() if a.date else None,
            "distance_km": a.distance_km,
            "moving_time": format_duration(a.moving_time_sec or 0),
            "pace": a.average_pace_min_km,
            "avg_hr": a.average_heartrate,
            "max_hr": a.max_heartrate,
            "cadence": a.average_cadence,
            "elevation": a.total_elevation_gain,
            "calories": a.calories,
            "splits": json.loads(a.splits_json) if a.splits_json else [],
            "laps": json.loads(a.laps_json) if a.laps_json else [],
        }
        for a in activities
    ]


@app.post("/api/strava/auto-link")
def auto_link_activities(db: Session = Depends(get_db)):
    """
    Auto-link Strava activities to planned workouts based on date matching.
    """
    unlinked = db.query(PlannedWorkout).filter(
        PlannedWorkout.strava_activity_id.is_(None),
        PlannedWorkout.status == WorkoutStatus.PLANNED,
        PlannedWorkout.workout_type != WorkoutType.REST,
    ).all()

    linked_count = 0
    for workout in unlinked:
        # Find Strava activity on the same date
        activity = (
            db.query(StravaActivity)
            .filter(
                func.date(StravaActivity.date) == workout.date,
                StravaActivity.activity_type.in_(["Run", "TrailRun", "VirtualRun"]),
            )
            .first()
        )
        if activity:
            workout.strava_activity_id = activity.strava_id
            workout.status = WorkoutStatus.COMPLETED
            linked_count += 1

    db.commit()
    return {"linked": linked_count}


# ============================================================
# STATS & DASHBOARD
# ============================================================

@app.get("/api/stats")
def get_stats(
    weeks: int = 4,
    db: Session = Depends(get_db),
):
    """Get training stats for the dashboard"""
    since = date.today() - timedelta(weeks=weeks)
    
    activities = (
        db.query(StravaActivity)
        .filter(func.date(StravaActivity.date) >= since)
        .order_by(StravaActivity.date)
        .all()
    )

    # Weekly aggregation
    weekly = {}
    for a in activities:
        week_start = a.date.date() - timedelta(days=a.date.weekday())
        key = week_start.isoformat()
        if key not in weekly:
            weekly[key] = {
                "week": key,
                "runs": 0,
                "distance_km": 0,
                "time_min": 0,
                "avg_pace_values": [],
                "avg_hr_values": [],
            }
        weekly[key]["runs"] += 1
        weekly[key]["distance_km"] += a.distance_km or 0
        weekly[key]["time_min"] += (a.moving_time_sec or 0) / 60
        if a.average_speed_ms:
            weekly[key]["avg_pace_values"].append(a.average_speed_ms)
        if a.average_heartrate:
            weekly[key]["avg_hr_values"].append(a.average_heartrate)

    for w in weekly.values():
        if w["avg_pace_values"]:
            avg_speed = sum(w["avg_pace_values"]) / len(w["avg_pace_values"])
            w["avg_pace"] = speed_to_pace(avg_speed)
        else:
            w["avg_pace"] = "--:--"
        if w["avg_hr_values"]:
            w["avg_hr"] = round(sum(w["avg_hr_values"]) / len(w["avg_hr_values"]))
        else:
            w["avg_hr"] = None
        w["distance_km"] = round(w["distance_km"], 1)
        w["time_min"] = round(w["time_min"])
        del w["avg_pace_values"]
        del w["avg_hr_values"]

    # Plan completion
    total_planned = db.query(PlannedWorkout).filter(
        PlannedWorkout.date >= since,
        PlannedWorkout.date <= date.today(),
        PlannedWorkout.workout_type != WorkoutType.REST,
    ).count()
    completed = db.query(PlannedWorkout).filter(
        PlannedWorkout.date >= since,
        PlannedWorkout.date <= date.today(),
        PlannedWorkout.status == WorkoutStatus.COMPLETED,
    ).count()

    return {
        "weekly": list(weekly.values()),
        "total_runs": len(activities),
        "total_distance_km": round(sum(a.distance_km or 0 for a in activities), 1),
        "total_time_min": round(sum((a.moving_time_sec or 0) / 60 for a in activities)),
        "plan_completion": {
            "planned": total_planned,
            "completed": completed,
            "rate": round(completed / total_planned * 100) if total_planned > 0 else 0,
        },
    }


# ============================================================
# CHAT WITH CLAUDE
# ============================================================

def build_training_context(db: Session) -> str:
    """Build context string from training data for Claude"""
    # Get current plan
    plans = db.query(TrainingPlan).order_by(TrainingPlan.start_date.desc()).first()
    
    # Get upcoming workouts
    upcoming = (
        db.query(PlannedWorkout)
        .filter(PlannedWorkout.date >= date.today())
        .order_by(PlannedWorkout.date)
        .limit(14)
        .all()
    )

    # Get recent activities
    recent = (
        db.query(StravaActivity)
        .order_by(StravaActivity.date.desc())
        .limit(10)
        .all()
    )

    # Get recent completed workouts with comparison
    recent_workouts = (
        db.query(PlannedWorkout)
        .filter(
            PlannedWorkout.date <= date.today(),
            PlannedWorkout.date >= date.today() - timedelta(days=14),
        )
        .order_by(PlannedWorkout.date.desc())
        .all()
    )

    ctx = f"📅 Date du jour : {date.today().isoformat()}\n\n"
    
    if plans:
        ctx += f"🎯 PLAN ACTUEL : {plans.name}\n"
        ctx += f"   Objectif : {plans.goal or 'Non défini'}\n"
        ctx += f"   Période : {plans.start_date} → {plans.end_date}\n\n"

    if upcoming:
        ctx += "📋 PROCHAINS ENTRAÎNEMENTS PRÉVUS :\n"
        for w in upcoming:
            status_icon = "✅" if w.status == "completed" else "⏳" if w.status == "planned" else "⏭️"
            ctx += f"  {status_icon} {w.date} - {w.title}"
            if w.planned_distance_km:
                ctx += f" | {w.planned_distance_km}km"
            if w.planned_pace_min_km:
                ctx += f" | Allure cible: {w.planned_pace_min_km}/km"
            if w.description:
                ctx += f"\n     → {w.description}"
            ctx += "\n"
        ctx += "\n"

    if recent:
        ctx += "📊 ACTIVITÉS RÉCENTES (Strava) :\n"
        for a in recent:
            ctx += f"  🏃 {a.date.strftime('%Y-%m-%d')} - {a.name}\n"
            ctx += f"     Distance: {a.distance_km}km | Durée: {format_duration(a.moving_time_sec or 0)}"
            ctx += f" | Allure moy: {a.average_pace_min_km}/km"
            if a.average_heartrate:
                ctx += f" | FC moy: {a.average_heartrate:.0f}bpm"
            if a.average_cadence:
                ctx += f" | Cadence: {a.average_cadence:.0f}spm"
            if a.total_elevation_gain:
                ctx += f" | D+: {a.total_elevation_gain:.0f}m"

            # Add splits if available
            if a.splits_json:
                splits = json.loads(a.splits_json)
                if splits:
                    ctx += "\n     Splits: " + " | ".join(
                        f"Km{s['km']}: {s['pace']}" for s in splits[:5]
                    )
                    if len(splits) > 5:
                        ctx += f" ... ({len(splits)} km total)"
            ctx += "\n"
        ctx += "\n"

    if recent_workouts:
        ctx += "📈 COMPARAISON PRÉVU vs RÉALISÉ (2 dernières semaines) :\n"
        for w in recent_workouts:
            if w.strava_activity_id:
                sa = db.query(StravaActivity).filter_by(strava_id=w.strava_activity_id).first()
                if sa:
                    ctx += f"  {w.date} - {w.title}\n"
                    ctx += f"     Prévu: {w.planned_distance_km or '?'}km @ {w.planned_pace_min_km or '?'}/km"
                    ctx += f" → Réalisé: {sa.distance_km}km @ {sa.average_pace_min_km}/km"
                    if sa.average_heartrate:
                        ctx += f" (FC: {sa.average_heartrate:.0f}bpm)"
                    ctx += "\n"

    return ctx


@app.get("/api/chat/history")
def chat_history(limit: int = 50, db: Session = Depends(get_db)):
    messages = (
        db.query(ChatMessage)
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "created_at": m.created_at.isoformat(),
        }
        for m in reversed(messages)
    ]


@app.post("/api/chat")
async def chat_with_claude(req: ChatRequest, db: Session = Depends(get_db)):
    if not ANTHROPIC_API_KEY:
        raise HTTPException(400, "Clé API Anthropic non configurée. Ajoutez ANTHROPIC_API_KEY dans .env")

    # Build training context
    context = build_training_context(db)

    # Get recent chat history
    history = (
        db.query(ChatMessage)
        .order_by(ChatMessage.created_at.desc())
        .limit(20)
        .all()
    )
    history = list(reversed(history))

    # Build messages for Claude
    system_prompt = f"""Tu es un coach de course à pied expert et bienveillant. Tu parles en français.
Tu as accès aux données d'entraînement complètes de l'athlète ci-dessous.

Tu dois :
- Analyser les performances réelles vs les objectifs du plan
- Donner des conseils personnalisés basés sur les données concrètes
- Adapter les suggestions au niveau et à la progression de l'athlète
- Être attentif aux signes de surentraînement (FC élevée, allures dégradées, fatigue)
- Proposer des ajustements concrets au plan si nécessaire
- Répondre de manière conversationnelle et encourageante

DONNÉES D'ENTRAÎNEMENT :
{context}
"""

    messages = []
    for m in history:
        messages.append({"role": m.role, "content": m.content})
    messages.append({"role": "user", "content": req.message})

    # Call Claude API
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": ANTHROPIC_API_KEY,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": "claude-sonnet-4-20250514",
                    "max_tokens": 2048,
                    "system": system_prompt,
                    "messages": messages,
                },
            )
            response.raise_for_status()
            data = response.json()
            assistant_message = data["content"][0]["text"]
        except httpx.HTTPStatusError as e:
            raise HTTPException(500, f"Erreur API Claude : {e.response.text}")
        except Exception as e:
            raise HTTPException(500, f"Erreur : {str(e)}")

    # Save messages to DB
    db.add(ChatMessage(role="user", content=req.message))
    db.add(ChatMessage(role="assistant", content=assistant_message))
    db.commit()

    return {"response": assistant_message}


@app.delete("/api/chat/history")
def clear_chat(db: Session = Depends(get_db)):
    db.query(ChatMessage).delete()
    db.commit()
    return {"ok": True}


# ============================================================
# SERVE FRONTEND
# ============================================================

FRONTEND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend")

@app.get("/")
async def serve_frontend():
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return HTMLResponse(f.read())
    return HTMLResponse("<h1>Frontend not found</h1><p>Place index.html in the frontend/ directory.</p>")


# Serve static assets
if os.path.exists(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
