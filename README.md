# Smart Resource & Timetable Optimizer (SRTO)

An AI-powered **Computational Intelligence** platform for university timetable generation, conflict resolution, and resource utilization analytics.

## Computational Intelligence Architecture

SRTO models university timetabling as a multi-constraint combinatorial optimization problem and provides **three selectable metaheuristic solvers** in Python (`backend/app/engine/`):

1. **Hybrid Memetic Genetic Algorithm (`hybrid`)** — Combines DEAP evolutionary search (elitism, tournament selection, two-point crossover, gene mutation) with a greedy **local-search conflict-repair operator** to eliminate hard clashes rapidly.
2. **Genetic Algorithm (`ga`)** — Pure evolutionary optimization using DEAP with per-generation population telemetry.
3. **Simulated Annealing (`sa`)** — Probabilistic metaheuristic with geometric cooling schedule and Metropolis acceptance criterion.

### Constraint Engine (`backend/app/engine/constraints.py`)
- **Hard Constraints** (penalty `-200` each):
  - Faculty Double-Booking (`FACULTY_DOUBLE_BOOKING`)
  - Classroom Double-Booking (`ROOM_DOUBLE_BOOKING`)
  - Student Section Overlap (`STUDENT_GROUP_OVERLAP`)
- **Soft Constraints** (penalty `-15` each):
  - Faculty Daily Overload (`FACULTY_DAILY_OVERLOAD`)
  - Consecutive Teaching Fatigue (`CONSECUTIVE_FACULTY_FATIGUE`)
  - Student Idle Gaps (`STUDENT_IDLE_GAP`)

### Key Features
- **Interactive CI Timetable Studio** (`/admin/timetable`): Select algorithm, tune generations & population size, run live optimization, inspect **Evolutionary Fitness Convergence Curves** (Chart.js), benchmark all 3 algorithms side-by-side, and export to CSV.
- **Role-Based Auth (JWT + bcrypt)**: Admin, Faculty, and Student portals with demo credentials (`admin@srto.com` / `admin123`).
- **Resource Analytics**: Room utilization percentage, faculty workload distribution (min/avg/max), and automated optimization suggestions.

## Quick Start (Unified Single Command)

```bash
python run.py
```

This seeds the database and launches both:
- **FastAPI + CI Engine**: `http://127.0.0.1:8000` (API Docs at `/docs`)
- **Web Dashboard**: `http://localhost:3000`

## Deployment
- **Frontend**: Deployed on Vercel (root directory `.`) with `NEXT_PUBLIC_API_URL` pointing to the backend URL.
- **Backend**: Deployed on Render (root directory `backend`, start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
- **Docker**: `docker-compose up --build`
