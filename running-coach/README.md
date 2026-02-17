# Running Coach

A local-first running training app with Strava sync and AI coaching powered by Claude.

Built as a personal tool to plan training blocks, track real performance from Strava, and get AI-driven feedback on progress.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![SQLite](https://img.shields.io/badge/SQLite-local-003B57?logo=sqlite&logoColor=white)

## Features

**Training Plan Management**
- Create structured training plans with goals and date ranges
- Add workouts with type, target distance, pace, heart rate zone
- Track completion status (planned / completed / skipped / partial)

**Strava Integration**
- OAuth2 connection to your Strava account
- Sync runs with full details: distance, pace, heart rate, cadence, elevation, splits
- Auto-link Strava activities to planned workouts by date

**AI Coach (Claude)**
- Chat with an AI coach that has full context on your training data
- Analyzes planned vs actual performance over the last 2 weeks
- Provides personalized advice based on your pace, HR trends, and plan adherence

**Dashboard & Calendar**
- Weekly volume chart (distance, time, pace, HR)
- Plan completion rate
- Monthly calendar view with planned and completed workouts

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python, FastAPI, SQLAlchemy, SQLite |
| Frontend | React 18 (single-file, CDN-loaded) |
| APIs | Strava API (OAuth2), Anthropic API (Claude) |
| Sync | httpx async HTTP client |

## Architecture

```
running-coach/
├── backend/
│   ├── main.py              # FastAPI server - all API routes
│   ├── database.py          # SQLAlchemy models (plans, workouts, activities, chat)
│   ├── strava_sync.py       # Strava OAuth + activity sync logic
│   └── requirements.txt     # Python dependencies
├── frontend/
│   └── index.html           # Full React SPA (single-file)
├── setup.py                 # Automated setup script
├── start.py                 # Launch script
└── start.bat                # Windows launcher
```

### API Endpoints

| Method | Route | Description |
|--------|-------|-------------|
| `GET` | `/api/plans` | List training plans |
| `POST` | `/api/plans` | Create a plan |
| `PUT` | `/api/plans/{id}` | Update a plan |
| `DELETE` | `/api/plans/{id}` | Delete a plan |
| `GET` | `/api/workouts` | List workouts (filter by plan, date range) |
| `POST` | `/api/workouts` | Create a workout |
| `POST` | `/api/workouts/batch` | Batch import workouts |
| `PUT` | `/api/workouts/{id}` | Update a workout |
| `DELETE` | `/api/workouts/{id}` | Delete a workout |
| `POST` | `/api/workouts/link` | Link workout to Strava activity |
| `GET` | `/api/strava/status` | Check Strava connection |
| `GET` | `/api/strava/auth` | Start Strava OAuth flow |
| `POST` | `/api/strava/sync` | Sync activities (last 30 days) |
| `POST` | `/api/strava/auto-link` | Auto-link activities to workouts by date |
| `GET` | `/api/strava/activities` | List synced activities |
| `GET` | `/api/stats` | Dashboard statistics |
| `POST` | `/api/chat` | Send message to AI coach |
| `GET` | `/api/chat/history` | Chat history |

## Getting Started

### Prerequisites

- Python 3.10+
- A [Strava](https://www.strava.com/settings/api) developer app (free)
- An [Anthropic API key](https://console.anthropic.com/) (for AI coaching)

### Installation

```bash
# Clone the repository
git clone https://github.com/your-username/running-coach.git
cd running-coach

# Run the setup script (creates venv, installs deps, initializes DB)
python setup.py

# Configure your API keys
cp backend/.env.example backend/.env
# Edit backend/.env with your actual keys
```

### Configuration

Edit `backend/.env`:

```env
STRAVA_CLIENT_ID=your_client_id
STRAVA_CLIENT_SECRET=your_client_secret
ANTHROPIC_API_KEY=sk-ant-api03-your_key_here
```

To get your Strava credentials:
1. Go to https://www.strava.com/settings/api
2. Create an app with **Authorization Callback Domain** set to `localhost`
3. Copy the Client ID and Client Secret

### Running

```bash
python start.py
```

Or on Windows, double-click `start.bat`.

The app opens at **http://localhost:8000**.

### First-time Strava Connection

1. Click the link icon in the sidebar
2. Authorize on Strava
3. Click the sync icon to import your activities

## Batch Import Example

Import a full training plan programmatically:

```python
import requests

# Create a plan
plan = requests.post("http://localhost:8000/api/plans", json={
    "name": "Half Marathon Prep",
    "start_date": "2026-03-01",
    "end_date": "2026-06-15",
    "goal": "Half marathon < 1h45"
}).json()

# Add workouts in batch
workouts = [
    {
        "plan_id": plan["id"],
        "date": "2026-03-02",
        "workout_type": "easy_run",
        "title": "Easy run",
        "planned_distance_km": 8,
        "planned_pace_min_km": "6:00",
        "target_hr_zone": "Zone 2",
        "week_number": 1,
    },
    {
        "plan_id": plan["id"],
        "date": "2026-03-04",
        "workout_type": "intervals",
        "title": "10x400m",
        "description": "10x400m @ 1'30 / 1'15 jog recovery",
        "planned_distance_km": 10,
        "week_number": 1,
    },
]
requests.post("http://localhost:8000/api/workouts/batch", json=workouts)
```

## License

This project is for personal use and portfolio demonstration.
