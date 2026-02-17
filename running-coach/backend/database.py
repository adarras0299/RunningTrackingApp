"""
Database models and setup for Running Coach app.
Uses SQLAlchemy with SQLite.
"""

import os
from datetime import datetime, date
from sqlalchemy import create_engine, Column, Integer, String, Float, Date, DateTime, Text, Boolean, Enum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import enum

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "running_coach.db")
engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class WorkoutStatus(str, enum.Enum):
    PLANNED = "planned"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    PARTIAL = "partial"


class WorkoutType(str, enum.Enum):
    EASY_RUN = "easy_run"
    LONG_RUN = "long_run"
    TEMPO = "tempo"
    INTERVALS = "intervals"
    RECOVERY = "recovery"
    RACE = "race"
    FARTLEK = "fartlek"
    HILL_REPEATS = "hill_repeats"
    REST = "rest"
    CROSS_TRAINING = "cross_training"
    OTHER = "other"


class TrainingPlan(Base):
    """A training plan (e.g., 'Prépa Semi-Marathon Printemps 2026')"""
    __tablename__ = "training_plans"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    description = Column(Text)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    goal = Column(String(200))  # e.g., "Semi-marathon < 1h45"
    created_at = Column(DateTime, default=datetime.utcnow)


class PlannedWorkout(Base):
    """A planned workout in the training plan"""
    __tablename__ = "planned_workouts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    plan_id = Column(Integer, nullable=False)
    date = Column(Date, nullable=False)
    workout_type = Column(String(50), default=WorkoutType.EASY_RUN)
    title = Column(String(200), nullable=False)
    description = Column(Text)  # Detailed instructions
    planned_distance_km = Column(Float)
    planned_duration_min = Column(Float)
    planned_pace_min_km = Column(String(20))  # e.g., "5:30"
    target_hr_zone = Column(String(50))  # e.g., "Zone 2" or "140-155 bpm"
    week_number = Column(Integer)
    status = Column(String(20), default=WorkoutStatus.PLANNED)
    notes = Column(Text)
    strava_activity_id = Column(String(50))  # Linked Strava activity
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class StravaActivity(Base):
    """Synced activity from Strava"""
    __tablename__ = "strava_activities"

    id = Column(Integer, primary_key=True, autoincrement=True)
    strava_id = Column(String(50), unique=True, nullable=False)
    name = Column(String(200))
    activity_type = Column(String(50))
    date = Column(DateTime, nullable=False)
    distance_km = Column(Float)
    moving_time_sec = Column(Integer)
    elapsed_time_sec = Column(Integer)
    average_speed_ms = Column(Float)
    max_speed_ms = Column(Float)
    average_heartrate = Column(Float)
    max_heartrate = Column(Float)
    average_cadence = Column(Float)
    total_elevation_gain = Column(Float)
    calories = Column(Float)
    suffer_score = Column(Integer)
    average_pace_min_km = Column(String(20))
    splits_json = Column(Text)  # JSON string of per-km splits
    laps_json = Column(Text)  # JSON string of laps
    polyline = Column(Text)  # Encoded polyline for map
    workout_id = Column(Integer)  # Link to planned workout
    synced_at = Column(DateTime, default=datetime.utcnow)


class StravaToken(Base):
    """Strava OAuth tokens"""
    __tablename__ = "strava_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    access_token = Column(String(200), nullable=False)
    refresh_token = Column(String(200), nullable=False)
    expires_at = Column(Integer, nullable=False)
    athlete_id = Column(String(50))
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ChatMessage(Base):
    """Chat history with Claude"""
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    role = Column(String(20), nullable=False)  # user or assistant
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


def init_db():
    """Create all tables"""
    Base.metadata.create_all(engine)
    print(f"Base de donnees initialisee : {DB_PATH}")


def get_db():
    """Get a database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


if __name__ == "__main__":
    init_db()
