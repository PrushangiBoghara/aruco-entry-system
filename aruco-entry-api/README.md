# aruco-entry-api

Flask backend for the workshop asset tracker. Serves the dashboard (Jinja templates from
`../aruco-entry-client/`), exposes JSON APIs, generates Excel/PDF reports, and runs the
ArUco-marker detector against a webcam.

## Layout

```
app/
  __init__.py          # create_app() factory
  auth.py              # @login_required decorator
  routes/              # blueprints: auth, dashboard, logs, analytics, reports, assets
  core/                # camera config, ROI tracker, OpenCV detector, sound
  db/                  # mongo client + assets / logs collections
  reports/             # excel + pdf generators
  config_files/
    cameras.json       # camera config (ROI polygons in normalized coords)
scripts/
  run_detector.py      # entrypoint for the OpenCV detector loop
run.py                 # flask entrypoint
.env.example           # copy to .env and edit
requirements.txt
```

## Setup

```powershell
cd aruco-entry-api
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

copy .env.example .env
# Edit .env: set SECRET_KEY, MONGO_URI, and admin credentials.
```

To generate a password hash for `ADMIN_PASSWORD_HASH`:

```powershell
flask --app run.py auth hash-password
```

## Run

Make sure MongoDB is running locally (default `mongodb://localhost:27017/`).

**Web dashboard:**
```powershell
flask --app run.py run --debug
# or
python run.py
```
Open http://127.0.0.1:5000/.

**Detector (webcam loop):**
```powershell
python scripts\run_detector.py
```
Press `Esc` in the OpenCV window to quit.

## How it works

1. Register your physical workshop tools in the dashboard (`/assets`). Each gets an
   ArUco marker ID 0–49 (matches `DICT_4X4_50`).
2. Print the corresponding ArUco markers and attach them to the tools.
3. Run the detector. When a marker crosses ROI 1 → ROI 2, the asset is logged as
   `REMOVED` (checked out). ROI 2 → ROI 1 logs `RETURNED`.
4. The dashboard shows real-time counts, history, and analytics.

ROI polygons live in `app/config_files/cameras.json` (normalized coordinates).
