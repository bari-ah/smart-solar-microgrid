# Smart Solar Microgrid

A student-friendly project for exploring solar microgrid monitoring with simulated data.

> **Scope:** This project is for learning and software demonstration. It does not model electrical systems with real-world accuracy and is not intended for operational or safety-critical decisions.

## Current milestone

The backend includes a FastAPI health endpoint and a pure Python simulation domain for solar generation, load demand, battery state, and load shedding. Local SQLite persistence and a dashboard are planned for later milestones; no real hardware or cloud services are required.

The simulation is intentionally simplified: panel current scales linearly with irradiance, panel voltage is treated as constant, and battery charge/discharge is idealized. It demonstrates energy bookkeeping and load priority only; it is not a real-world electrical model.

## Run locally

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment (`source .venv/bin/activate` on macOS/Linux, or `.venv\Scripts\activate` on Windows), then install the development requirements and start the API:

```bash
python -m pip install -r requirements-dev.txt
uvicorn solar_microgrid.main:app --reload
```

The API is available at <http://127.0.0.1:8000>. Check its status at <http://127.0.0.1:8000/health>; interactive API documentation is at <http://127.0.0.1:8000/docs>.

## Run tests

From the `backend` directory with the virtual environment activated:

```bash
python -m pytest
python -m compileall -q src tests
```

## Project layout

```text
backend/
  pyproject.toml
  requirements-dev.txt
  src/
    solar_microgrid/
      __init__.py
      main.py
      simulation.py
  tests/
    test_main.py
    test_simulation.py
```
