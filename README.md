# Smart Solar Microgrid

A student-friendly project for exploring solar microgrid monitoring with simulated data.

> **Scope:** This project is for learning and software demonstration. It does not model electrical systems with real-world accuracy and is not intended for operational or safety-critical decisions.

## Current milestone

The backend includes a FastAPI health endpoint and a pure Python simulation domain for solar generation, load demand, battery state, and load shedding. A small React dashboard submits inputs to the simulation API and displays its results. Local SQLite persistence remains planned; no real hardware or cloud services are required.

The simulation is intentionally simplified: panel current scales linearly with irradiance, panel voltage is treated as constant, and battery charge/discharge is idealized. It demonstrates energy bookkeeping and load priority only; it is not a real-world electrical model.

## Simulation API

`POST /api/v1/simulation/step` runs one deterministic simulation timestep. The request requires irradiance (0–1), panel voltage and full-irradiance current, critical and non-critical load, battery state of charge (0–100%), battery capacity, and timestep duration. The JSON response reports solar output, served and shed loads, battery energy changes and state of charge, an operating status, and an explanation.

Example request:

```json
{
  "irradiance": 1,
  "panel_voltage": 24,
  "panel_current_at_full_irradiance": 10,
  "critical_load_w": 100,
  "noncritical_load_w": 50,
  "battery_soc_percent": 50,
  "battery_capacity_wh": 1000,
  "timestep_hours": 1
}
```

Example response:

```json
{
  "solar_power_w": 240,
  "total_load_w": 150,
  "served_critical_load_w": 100,
  "served_noncritical_load_w": 50,
  "shed_noncritical_load_w": 0,
  "battery_charge_wh": 90,
  "battery_discharge_wh": 0,
  "battery_soc_percent": 59,
  "operating_status": "solar_surplus",
  "explanation": "Solar generation exceeds the requested load; surplus energy charges the battery when capacity is available."
}
```

Inputs outside their documented ranges, non-finite numbers, or non-positive battery capacity or timestep duration return HTTP 422 with validation details. This is a simplified simulation, not a real electrical-control system.

`GET /api/v1/simulation/history` returns completed simulations newest first. Each history record contains a local sequential `id`, the original `input`, and the simulation `result`. The optional `limit` query parameter defaults to 20 and accepts values from 1 to 20.

Example response:

```json
[
  {
    "id": 1,
    "input": {
      "irradiance": 1,
      "panel_voltage": 24,
      "panel_current_at_full_irradiance": 10,
      "critical_load_w": 100,
      "noncritical_load_w": 50,
      "battery_soc_percent": 50,
      "battery_capacity_wh": 1000,
      "timestep_hours": 1
    },
    "result": {
      "solar_power_w": 240,
      "total_load_w": 150,
      "served_critical_load_w": 100,
      "served_noncritical_load_w": 50,
      "shed_noncritical_load_w": 0,
      "battery_charge_wh": 90,
      "battery_discharge_wh": 0,
      "battery_soc_percent": 59,
      "operating_status": "solar_surplus",
      "explanation": "Solar generation exceeds the requested load; surplus energy charges the battery when capacity is available."
    }
  }
]
```

History is held in memory only, keeps at most the latest 20 successful simulations, and resets when the backend restarts. Invalid requests and simulations that fail before producing a result are not recorded.

## Run locally

### Start the backend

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

### Start the frontend

In a second terminal, install the frontend dependencies and start the Vite development server:

```bash
cd frontend
npm install
npm run dev
```

Open <http://127.0.0.1:5173>. The dashboard sends simulation requests to `http://127.0.0.1:8000` by default. To use another API base URL, copy `frontend/.env.example` to `frontend/.env.local`, set `VITE_API_URL` to the backend origin (for example, `VITE_API_URL=http://127.0.0.1:8000`), and restart Vite. The backend allows local Vite requests from `localhost:5173` and `127.0.0.1:5173`.

### Example local workflow

1. Start the backend and confirm `http://127.0.0.1:8000/health` returns `{"status":"ok"}`.
2. Start the frontend in a separate terminal.
3. Adjust the system inputs in the dashboard and run the simulation; the results and operating explanation come from the backend.

The dashboard displays simulated model outputs, not real sensor measurements. It is not a real electrical-control system and must not be used for operational or safety-critical decisions.

## Run tests

From the `backend` directory with the virtual environment activated:

```bash
python -m pytest
python -m compileall -q src tests
```

## Continuous integration

GitHub Actions runs separate backend and frontend checks on pushes to `main` and pull requests targeting `main`. The backend job uses Python 3.12 to install development requirements, compile the source and tests, run pytest, and check dependencies with `pip check`. The frontend job uses Node.js 22 with `npm ci`, runs lint if a lint script is configured, checks TypeScript, and builds the Vite app. These checks do not start the backend for the frontend build and require no API keys, secrets, or external services.

## Project layout

```text
backend/
  pyproject.toml
  requirements-dev.txt
  src/
    solar_microgrid/
      __init__.py
      history.py
      main.py
      simulation.py
  tests/
    test_main.py
    test_simulation.py
frontend/
  package.json
  src/
    App.tsx
    main.tsx
    styles.css
```
