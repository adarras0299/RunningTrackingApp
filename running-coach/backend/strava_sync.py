"""
Strava API integration for Running Coach app.
Handles OAuth2 authentication and activity syncing.
"""

import os
import time
import json
import httpx
from datetime import datetime
from database import SessionLocal, StravaToken, StravaActivity

STRAVA_AUTH_URL = "https://www.strava.com/oauth/authorize"
STRAVA_TOKEN_URL = "https://www.strava.com/oauth/token"
STRAVA_API_BASE = "https://www.strava.com/api/v3"

CLIENT_ID = os.getenv("STRAVA_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("STRAVA_CLIENT_SECRET", "")
REDIRECT_URI = "http://localhost:8000/api/strava/callback"


def get_auth_url() -> str:
    """Generate Strava OAuth authorization URL"""
    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "approval_prompt": "force",
        "scope": "read_all,activity:read_all",
    }
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return f"{STRAVA_AUTH_URL}?{query}"


async def exchange_code(code: str) -> dict:
    """Exchange authorization code for tokens"""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            STRAVA_TOKEN_URL,
            data={
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
                "code": code,
                "grant_type": "authorization_code",
            },
        )
        response.raise_for_status()
        data = response.json()

    # Save tokens to database
    db = SessionLocal()
    try:
        token = db.query(StravaToken).first()
        if token:
            token.access_token = data["access_token"]
            token.refresh_token = data["refresh_token"]
            token.expires_at = data["expires_at"]
            token.athlete_id = str(data.get("athlete", {}).get("id", ""))
        else:
            token = StravaToken(
                access_token=data["access_token"],
                refresh_token=data["refresh_token"],
                expires_at=data["expires_at"],
                athlete_id=str(data.get("athlete", {}).get("id", "")),
            )
            db.add(token)
        db.commit()
    finally:
        db.close()

    return data


async def get_valid_token() -> str | None:
    """Get a valid access token, refreshing if needed"""
    db = SessionLocal()
    try:
        token = db.query(StravaToken).first()
        if not token:
            return None

        # Check if token is expired (with 5min buffer)
        if token.expires_at < time.time() + 300:
            # Refresh the token
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    STRAVA_TOKEN_URL,
                    data={
                        "client_id": CLIENT_ID,
                        "client_secret": CLIENT_SECRET,
                        "refresh_token": token.refresh_token,
                        "grant_type": "refresh_token",
                    },
                )
                response.raise_for_status()
                data = response.json()

            token.access_token = data["access_token"]
            token.refresh_token = data["refresh_token"]
            token.expires_at = data["expires_at"]
            db.commit()

        return token.access_token
    finally:
        db.close()


def speed_to_pace(speed_ms: float) -> str:
    """Convert m/s speed to min/km pace string"""
    if not speed_ms or speed_ms <= 0:
        return "--:--"
    pace_sec_per_km = 1000 / speed_ms
    minutes = int(pace_sec_per_km // 60)
    seconds = int(pace_sec_per_km % 60)
    return f"{minutes}:{seconds:02d}"


def format_duration(seconds: int) -> str:
    """Format seconds to HH:MM:SS or MM:SS"""
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


async def sync_activities(after_timestamp: int | None = None, per_page: int = 50) -> list[dict]:
    """
    Sync recent activities from Strava.
    Returns list of synced activities.
    """
    access_token = await get_valid_token()
    if not access_token:
        raise Exception("Pas de token Strava valide. Connectez-vous d'abord via /api/strava/auth")

    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"per_page": per_page, "page": 1}
    if after_timestamp:
        params["after"] = after_timestamp

    synced = []

    async with httpx.AsyncClient() as client:
        # Get list of activities
        response = await client.get(
            f"{STRAVA_API_BASE}/athlete/activities",
            headers=headers,
            params=params,
        )
        response.raise_for_status()
        activities = response.json()

        db = SessionLocal()
        try:
            for activity in activities:
                # Only process runs
                if activity.get("type") not in ("Run", "TrailRun", "VirtualRun"):
                    continue

                strava_id = str(activity["id"])

                # Check if already synced
                existing = db.query(StravaActivity).filter_by(strava_id=strava_id).first()
                if existing:
                    continue

                # Get detailed activity data (for splits, laps, etc.)
                detail_resp = await client.get(
                    f"{STRAVA_API_BASE}/activities/{strava_id}",
                    headers=headers,
                )
                detail = detail_resp.json() if detail_resp.status_code == 200 else activity

                # Extract splits
                splits = detail.get("splits_metric", [])
                splits_data = [
                    {
                        "km": s.get("split", i + 1),
                        "time": format_duration(s.get("moving_time", 0)),
                        "pace": speed_to_pace(s.get("average_speed", 0)),
                        "elevation": s.get("elevation_difference", 0),
                        "hr": s.get("average_heartrate"),
                    }
                    for i, s in enumerate(splits)
                ]

                # Extract laps
                laps = detail.get("laps", [])
                laps_data = [
                    {
                        "name": l.get("name", f"Lap {i+1}"),
                        "distance_km": round(l.get("distance", 0) / 1000, 2),
                        "time": format_duration(l.get("moving_time", 0)),
                        "pace": speed_to_pace(l.get("average_speed", 0)),
                        "hr": l.get("average_heartrate"),
                    }
                    for i, l in enumerate(laps)
                ]

                avg_speed = activity.get("average_speed", 0)

                new_activity = StravaActivity(
                    strava_id=strava_id,
                    name=activity.get("name", ""),
                    activity_type=activity.get("type", "Run"),
                    date=datetime.fromisoformat(
                        activity["start_date_local"].replace("Z", "+00:00")
                    ),
                    distance_km=round(activity.get("distance", 0) / 1000, 2),
                    moving_time_sec=activity.get("moving_time", 0),
                    elapsed_time_sec=activity.get("elapsed_time", 0),
                    average_speed_ms=avg_speed,
                    max_speed_ms=activity.get("max_speed", 0),
                    average_heartrate=activity.get("average_heartrate"),
                    max_heartrate=activity.get("max_heartrate"),
                    average_cadence=activity.get("average_cadence"),
                    total_elevation_gain=activity.get("total_elevation_gain", 0),
                    calories=detail.get("calories"),
                    suffer_score=detail.get("suffer_score"),
                    average_pace_min_km=speed_to_pace(avg_speed),
                    splits_json=json.dumps(splits_data, ensure_ascii=False),
                    laps_json=json.dumps(laps_data, ensure_ascii=False),
                    polyline=activity.get("map", {}).get("summary_polyline"),
                )

                db.add(new_activity)
                synced.append({
                    "strava_id": strava_id,
                    "name": activity.get("name"),
                    "date": activity.get("start_date_local"),
                    "distance_km": new_activity.distance_km,
                    "pace": new_activity.average_pace_min_km,
                })

            db.commit()
        finally:
            db.close()

    return synced


async def get_strava_status() -> dict:
    """Check if Strava is connected"""
    db = SessionLocal()
    try:
        token = db.query(StravaToken).first()
        if not token:
            return {"connected": False}
        return {
            "connected": True,
            "athlete_id": token.athlete_id,
            "token_valid": token.expires_at > time.time(),
        }
    finally:
        db.close()
