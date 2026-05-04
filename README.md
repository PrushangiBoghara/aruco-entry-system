# Workshop Asset Tracker (V2)

ArUco-marker-based tracking for workshop tools. A camera watches a checkout zone;
when a tagged tool crosses the boundary, it's logged as REMOVED or RETURNED. An
admin dashboard shows registered assets, live status, history, and analytics.

## Project structure

```
aruco-entry-system/
├── aruco-entry-api/        # Flask backend + OpenCV detector
├── aruco-entry-client/     # Jinja2 templates + static assets
└── README.md               # you are here
```

Each subproject has its own README with setup details.

## Quick start

1. **Install MongoDB** locally (default `mongodb://localhost:27017/`).
2. **Backend:**
   ```powershell
   cd aruco-entry-api
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   copy .env.example .env       # edit credentials
   python run.py
   ```
3. **Dashboard:** open http://127.0.0.1:5000/, log in.
4. **Register an asset** under the Assets tab — bind ArUco marker IDs (0–49) to your tools.
5. **Run the detector:**
   ```powershell
   python scripts\run_detector.py
   ```

## How it works

- The detector reads camera config (ROI polygons) from
  `aruco-entry-api/app/config_files/cameras.json`.
- ROI "1" is the in-storage zone; ROI "2" is outside. A marker moving 1 → 2 is
  logged as `REMOVED`; 2 → 1 is `RETURNED`. The asset's `current_status` updates
  in real time.
- Logs are written to MongoDB collection `logs`; assets to `assets`.

## V2 changes from V1

- **Asset tracker reframe** — workshop tools, not human entry/exit.
- **Code separation** — backend and frontend in distinct folders.
- **Asset registry** — printed markers bind to named tools with category, owner, etc.
- **Cleaned config** — `config.json` shrunk from 7.6 MB to 2 KB (a base64 image
  field had been embedded in the camera config; removed).
- **Env-based credentials** — no more hardcoded admin password.
- **Cross-platform sound** — `winsound` is now optional; detector runs on non-Windows.
