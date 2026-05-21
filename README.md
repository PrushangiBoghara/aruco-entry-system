# Workshop Asset Tracker

ArUco-marker-based check-out / return tracking for workshop tools. A camera at the
checkout desk watches printed markers attached to tools; when a tool moves through
the camera view, it's automatically logged as **REMOVED** or **RETURNED**. An
admin dashboard registers tools, generates printable markers, shows live status,
movement history, analytics, and downloadable reports — and provides a manual
fallback for when the camera is offline.

---

## Quick Start

**Prerequisite:** MongoDB running locally on `mongodb://localhost:27017/`
(install via [mongodb.com/try/download/community](https://www.mongodb.com/try/download/community)).

```powershell
# 1. Clone or open the project
cd aruco_entry_system
cd aruco-entry-api

# 2. Set up environment (one-time)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env

# 3. Start the dashboard
python run.py
# Open http://127.0.0.1:5000   →   user: admin   password: admin

# 4. (Separate terminal) Start the detector
.\.venv\Scripts\Activate.ps1
python scripts\run_detector.py
```

Or use the bundled launcher to do steps 3 and 4 in one go:

```powershell
cd aruco-entry-api
copy .env.example .env
powershell -ExecutionPolicy Bypass -File .\scripts\run_all.ps1
```
# push code
git add .
git commit -m "updated files"
git push
---

## Table of Contents

1. [What problem this solves](#what-problem-this-solves)
2. [How it works (60-second overview)](#how-it-works-60-second-overview)
3. [Project structure](#project-structure)
4. [Architecture](#architecture)
5. [Tech stack](#tech-stack)
6. [Features in depth](#features-in-depth)
7. [Database schema](#database-schema)
8. [HTTP API reference](#http-api-reference)
9. [Detector internals](#detector-internals)
10. [Resilience & failure modes](#resilience--failure-modes)
11. [Configuration](#configuration)
12. [Operational notes](#operational-notes)
13. [Development](#development)

---

## What problem this solves

A workshop with shared tools has a recurring inventory problem: tools walk off,
nobody knows who has the drill, the cordless saw was last seen "Tuesday". Manual
sign-out sheets get ignored. RFID systems are expensive. Barcodes need handheld
scanners.

This system gives every tool a printed visual marker. A single fixed camera at
the storage doorway watches the markers. When a marker moves past the camera the
event is logged automatically — no operator action needed. Each event is tied to
a named asset record (Bosch Power Drill, Workshop A, S/N BD-2024-018, etc.), so
the dashboard always knows what's currently checked out and the full movement
history of every tool.

When the camera fails (unplugged, lens covered, lighting issue) the system does
**not** stop — operators see an "offline" indicator and use the **Manual Check
Out / Return** buttons on each asset page. Every event is tagged `auto` or
`manual` for audit reconciliation.

---

## How it works (60-second overview)

```
┌──────────────────────────────────────────────────────────────────────┐
│                                                                      │
│   [Tool with printed marker]                                         │
│            │                                                         │
│            ▼                                                         │
│   ┌──────────────────┐    detected event   ┌─────────────────────┐   │
│   │  Camera + ArUco  ├────────────────────►│   MongoDB           │   │
│   │  Detector loop   │   (asset_id +       │   ├ assets          │   │
│   │  (Python +       │    REMOVED /        │   ├ logs            │   │
│   │   OpenCV)        │    RETURNED)        │   └ system_state    │   │
│   └────────┬─────────┘                     └──────────┬──────────┘   │
│            │ heartbeat file                           │              │
│            ▼ (every 3s)                               │ reads        │0
│   ┌──────────────────┐                                ▼              │
│   │ runtime/         │              ┌─────────────────────────────┐  │
│   │ detector.json    │◄─────────────│  Flask backend              │  │
│   └──────────────────┘   reads      │  (Waitress + Jinja2)        │  │
│                                     │  + Manual buttons + REST    │  │
│                                     └──────────────┬──────────────┘  │
│                                                    │ HTML / JSON     │
│                                                    ▼                 │
│                                           [ Admin dashboard ]        │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

Two **independent processes** share state through MongoDB plus a tiny heartbeat
file. The dashboard works even if the detector is down. The detector works even
if the dashboard is down. Either one can be restarted at any time without
data loss.

---

## Project structure

```text
aruco-entry-system/
│
├── README.md                              ← you are here
├── .gitignore
│
├── aruco-entry-api/                       ← Flask backend + detector
│   ├── run.py                             ← web entrypoint (Waitress)
│   ├── requirements.txt
│   ├── .env.example
│   │
│   ├── app/
│   │   ├── __init__.py                    ← Flask app factory
│   │   ├── auth.py                        ← @login_required decorator
│   │   │
│   │   ├── routes/                        ← URL handlers (one blueprint each)
│   │   │   ├── auth_routes.py             ← /login, /logout
│   │   │   ├── dashboard.py               ← /
│   │   │   ├── assets.py                  ← /assets, /assets/<id>, manual fallback,
│   │   │   │                                 marker download
│   │   │   ├── logs.py                    ← /api/logs
│   │   │   ├── analytics.py               ← /api/analytics
│   │   │   ├── reports.py                 ← /download/excel, /download/pdf
│   │   │   └── health.py                  ← /api/health/detector
│   │   │
│   │   ├── core/                          ← detection + camera logic
│   │   │   ├── config.py                  ← reads cameras.json
│   │   │   ├── markers.py                 ← printable PNG generation
│   │   │   ├── tracker.py                 ← AssetTracker (ROI), PresenceTracker (toggle)
│   │   │   ├── detector.py                ← OpenCV main loop + auto-reconnect
│   │   │   ├── heartbeat.py               ← detector ↔ Flask status file
│   │   │   └── sound.py                   ← cross-platform beep wrapper
│   │   │
│   │   ├── db/                            ← MongoDB access
│   │   │   ├── client.py                  ← pymongo client factory
│   │   │   ├── assets.py                  ← asset CRUD + status updates
│   │   │   └── logs.py                    ← log_event, query_logs, query_analytics
│   │   │
│   │   ├── reports/
│   │   │   ├── excel.py                   ← styled multi-sheet workbook + chart
│   │   │   └── pdf.py                     ← summary + daily + detail tables
│   │   │
│   │   └── config_files/
│   │       └── cameras.json               ← camera + ROI polygon definitions
│   │
│   ├── scripts/
│   │   ├── run_detector.py                ← detector CLI entrypoint
│   │   └── run_all.ps1                    ← one-command launcher (web + detector)
│   │
│   ├── runtime/                           ← created at runtime; gitignored
│   │   └── detector.json                  ← heartbeat (atomic-write status snapshot)
│   │
│   └── generated_markers/                 ← created on registration; gitignored
│       └── asset_07_drill_machine_aruco_marker.png
│
└── aruco-entry-client/                    ← server-rendered frontend
    ├── images/LOGO.png
    │
    ├── templates/                         ← Jinja2 templates
    │   ├── base.html                      ← shared layout, sidebar, theme switcher
    │   ├── auth/login.html
    │   ├── dashboard/index.html           ← cards, charts, log table, analytics
    │   └── assets/
    │       ├── list.html                  ← registry table + filters + manual delete
    │       ├── form.html                  ← register / edit + client-side validation
    │       └── detail.html                ← single asset, history, manual buttons
    │
    └── static/
        ├── css/style.css                  ← brand-coloured theme + light mode
        ├── js/dashboard.js                ← Chart.js wiring + live polling
        └── images/LOGO.png
```

---

## Architecture

### Process model

| Process | What it does | Started by |
|---|---|---|
| **Flask web server** (`run.py` → Waitress, port 5000) | Serves the dashboard, asset CRUD, JSON APIs, report downloads. Reads + writes MongoDB. Reads detector heartbeat. | `python run.py` |
| **Detector** (`scripts/run_detector.py`) | Opens the webcam, detects ArUco markers, applies presence tracking, writes events to MongoDB. Writes heartbeat every 3 s. | `python scripts/run_detector.py` |
| **MongoDB** | Persists assets + logs. Source of truth. | OS service / `mongod` |

The two Python processes never talk directly. They share state through:
- **MongoDB** — assets and logs
- **Heartbeat file** (`aruco-entry-api/runtime/detector.json`) — detector → Flask
  status pings. Written atomically (temp-file + rename) so readers never see a
  partial write.

This loose coupling is deliberate: either process can crash, restart, or be
upgraded independently without data loss or coordination protocols.

### Request flow

```
Browser ──► Flask (Jinja render)                  ── HTML
        ──► Flask /api/logs (PyMongo find)         ── JSON ──► dashboard.js → Chart.js
        ──► Flask /api/logs?asset_id=<id>          ── JSON ──► detail page live polling
        ──► Flask /api/health/detector             ── reads runtime/detector.json
        ──► Flask /api/health/detector/stop  POST  ── taskkill PID + delete heartbeat
        ──► Flask /api/health/detector/start POST  ── Popen CREATE_NEW_CONSOLE
        ──► Flask /assets/<id>/check-out     POST  ── PyMongo update + insert log
```

### Light/dark theming

The default theme is light (`<body class="light">` in `base.html`). User
preference is persisted in `localStorage` and applied via an inline pre-render
script so there's no flash of the wrong theme on navigation.

---

## Tech stack

| Layer | Library / tech | Why |
|---|---|---|
| Web framework | **Flask 3.x** | Tiny, well-documented, perfect for an admin tool of this size. |
| WSGI server | **Waitress 3.x** | Clean Ctrl+C on Windows; production-grade WSGI without the Werkzeug dev-server `WinError 10038` issue. |
| Templating | **Jinja2** | Bundled with Flask; server-rendered = no JS build pipeline. |
| Auth | **werkzeug.security** + Flask sessions | bcrypt-equivalent password hashing without extra dependencies. |
| Database | **MongoDB 6+** via **PyMongo 4.x** | Schemaless logs collection (event docs), document-shaped assets with embedded metadata. Easy to query and inspect via Compass. |
| Computer vision | **opencv-contrib-python 4.9+** | Provides the `cv2.aruco` module (DICT_4X4_50, sub-pixel corner refinement). |
| Geometry | **shapely 2.x** | ROI polygon containment checks (`polygon.contains(point)`). |
| Numeric | **numpy 1.26+** | Required by OpenCV; also used for marker side-length calculations. |
| Reporting | **pandas + openpyxl** (Excel), **reportlab** (PDF) | Mature, formatting-heavy output without LaTeX or browser dependencies. |
| Frontend | **Vanilla JS + Chart.js** (CDN) | No build step, no framework. Charts drawn with brand colours, sub-pixel-correct rendering. |
| OS-specific sound | **winsound** (optional) | Used only on Windows; gracefully no-op on other platforms. |

---

## Features in depth

### 1. Asset registry with auto-generated markers

| Aspect | Detail |
|---|---|
| **Problem** | Each tool needs a unique, durable, low-cost identifier that a camera can read. |
| **Solution** | ArUco DICT_4X4_50 markers (IDs 0–49) — printable B/W squares. Each registered tool is bound to one marker ID. The system auto-assigns the next free ID and generates a print-ready PNG with the asset name labeled below the marker. |
| **Tech** | `opencv-contrib-python` (`aruco.generateImageMarker`), file I/O for the PNG, MongoDB `assets` collection. |
| **Files** | [app/core/markers.py](aruco-entry-api/app/core/markers.py), [app/db/assets.py](aruco-entry-api/app/db/assets.py), [app/routes/assets.py](aruco-entry-api/app/routes/assets.py) |
| **UI** | [Assets > Register](aruco-entry-client/templates/assets/form.html) — form with client-side validation, server-side uniqueness check, asterisks on required fields, generated marker downloadable from list and detail pages. |

### 2. Robust ArUco detection

| Aspect | Detail |
|---|---|
| **Problem** | Naive ArUco detection fires on single-frame false positives (random pixel patterns occasionally decode to a valid marker ID). Continuous presence triggers repeat events. Brief occlusion triggers spurious "rearm" events. |
| **Solution** | A four-layer defense: (a) sub-pixel corner refinement (`CORNER_REFINE_SUBPIX`); (b) minimum-side-length filter (rejects markers smaller than 40 px); (c) confirmation gate — must be detected for 5 consecutive frames before logging; (d) presence state machine with cooldown — must transition through `ABSENT` for 15 frames before another event can fire, plus a 3-second per-marker time cooldown. |
| **Tech** | `cv2.aruco.ArucoDetector` with custom `DetectorParameters`, custom `PresenceTracker` class. |
| **Files** | [app/core/tracker.py](aruco-entry-api/app/core/tracker.py) (`PresenceTracker`), [app/core/detector.py](aruco-entry-api/app/core/detector.py) (main loop). |
| **Behaviour** | Unit-tested for: single-frame noise, continuous presence, brief occlusion, cooldown, toggle direction. |

### 3. Two detection modes

| Mode | Behaviour |
|---|---|
| **`toggle`** (default) | Full-frame: first scan = RETURNED, next scan after marker leaves view = REMOVED, alternating. Easy for users — no positioning required. |
| **`roi`** | Zone-crossing: marker must move from polygon "1" (storage) to polygon "2" (out) for REMOVED, reverse for RETURNED. Polygons configured in [cameras.json](aruco-entry-api/app/config_files/cameras.json). |

CLI: `python scripts\run_detector.py --mode roi`

### 4. Real-time admin dashboard

| Aspect | Detail |
|---|---|
| **Problem** | Operators need to see live status at a glance — what's checked out, who's been active, peak hours — without waiting for batch reports. |
| **Solution** | Single-page dashboard with three tabs (Overview, Activity Log, Analytics). Server-rendered Jinja shell + JS that polls `/api/logs` every 5 seconds. 8 different chart types with brand-coloured Chart.js. Live "currently checked out" count animates on changes. Search, multi-column filters, pagination on the activity log. |
| **Tech** | Flask + Jinja2 for the shell, vanilla JS for interactivity, Chart.js (CDN) for visualization. CSS custom properties for the brand palette. |
| **Files** | [templates/dashboard/index.html](aruco-entry-client/templates/dashboard/index.html), [static/js/dashboard.js](aruco-entry-client/static/js/dashboard.js). |

### 5. Live status polling on the assets list

The `/assets` page polls `/api/assets` every 10 seconds and updates each row's
status badge and last-activity timestamp **in place** (no full reload, no
flicker). When status changes, active filters are re-applied automatically so
filtered views stay correct.

### 6. Excel & PDF reports

| Aspect | Detail |
|---|---|
| **Problem** | Audit / compliance often need offline reports that can be emailed or filed. |
| **Solution** | One-click download of styled Excel (`Raw Data` + `Daily Summary` sheets, embedded bar chart, conditional row coloring) or PDF (header, summary table, daily breakdown, detailed log with row colours). Both support optional `?date=YYYY-MM-DD` filter. |
| **Tech** | `pandas` for shaping, `openpyxl` for Excel formatting, `reportlab` for PDF. |
| **Files** | [app/reports/excel.py](aruco-entry-api/app/reports/excel.py), [app/reports/pdf.py](aruco-entry-api/app/reports/pdf.py). |

### 7. Manual check-out / return (camera-independent fallback)

| Aspect | Detail |
|---|---|
| **Problem** | Cameras fail. USB cables get unplugged. Lighting changes. Without a fallback the whole system stops. |
| **Solution** | Every asset's detail page has a context-aware button: **Manual Check Out** when in storage, **Manual Return** when checked out. Confirmation dialog, then writes a log event tagged `source: "manual"` with the operator's username. |
| **Tech** | Flask routes `POST /assets/<id>/check-out` and `POST /assets/<id>/return`, session-based auth. |
| **Files** | [app/routes/assets.py](aruco-entry-api/app/routes/assets.py), [templates/assets/detail.html](aruco-entry-client/templates/assets/detail.html). |

### 8. Detector health indicator + heartbeat

| Aspect | Detail |
|---|---|
| **Problem** | Operators need to know whether the auto-detection is currently working without checking a separate console. |
| **Solution** | Detector writes `{ camera_status, items_checked_out, timestamp }` to `runtime/detector.json` every 3 seconds. Flask reads this on `/api/health/detector` requests. Sidebar pill on every page polls every 5 s and shows three states with colour: 🟢 Online, 🟡 Camera Offline (process alive, camera disconnected), 🔴 Detector Offline (no recent heartbeat). On the Assets list, an amber banner auto-appears when offline reminding operators to use manual buttons. |
| **Tech** | File-based heartbeat (no DB writes per frame), atomic write via temp-file rename. |
| **Files** | [app/core/heartbeat.py](aruco-entry-api/app/core/heartbeat.py), [app/routes/health.py](aruco-entry-api/app/routes/health.py), [templates/base.html](aruco-entry-client/templates/base.html) (sidebar pill + JS poller). |

### 9. Auto-reconnect detector

| Aspect | Detail |
|---|---|
| **Problem** | A naive detector exits with `RuntimeError` if the camera is unplugged at startup or disappears mid-session. |
| **Solution** | Camera is opened **lazily** inside the main loop. If unavailable, an exponential-backoff retry runs (1 s → 1.5 s → ... capped at 30 s) while showing a "CAMERA DISCONNECTED — Reconnecting..." overlay. ESC exits cleanly during retry. When the camera returns, detection resumes seamlessly. Mid-session read failures (>1 s of failed `cap.read()`) trigger a release + reopen. |
| **Files** | `_try_open_camera()` and main loop in [app/core/detector.py](aruco-entry-api/app/core/detector.py). |

### 10. Start / Stop detector from the dashboard

| Aspect | Detail |
|---|---|
| **Problem** | Starting or stopping the detector required switching to a separate terminal — disruptive when the detector needs to be toggled during a session. |
| **Solution** | Sidebar footer shows a **▶ Start** or **■ Stop** button next to the detector status pill. Stop sends `taskkill /F /PID` (Windows) / `SIGTERM` (Linux) to the detector process and immediately deletes the heartbeat file so the UI flips to offline without waiting for the 10-second stale threshold. Start spawns a new console window using `CREATE_NEW_CONSOLE` so the OpenCV camera feed is visible. The button is disabled and shows `…` until the status actually confirms the change (polls every second, gives up after 15 attempts). |
| **Why CREATE_NEW_CONSOLE** | The project path contains `&` (Demo **&** Assignment), which `cmd.exe` interprets as a command separator. Passing `[python, script]` directly to the Win32 API bypasses the shell and works with any characters in the path. |
| **Files** | `start_detector()` / `stop_detector()` in [app/core/heartbeat.py](aruco-entry-api/app/core/heartbeat.py), [app/routes/health.py](aruco-entry-api/app/routes/health.py), sidebar JS in [templates/base.html](aruco-entry-client/templates/base.html). |

### 11. Asset detail page — live data without page reload

The asset detail page polls two endpoints every 5 seconds:
- `GET /api/assets` — checks if `current_status` changed; updates the status badge and Manual Check Out / Return button in place.
- `GET /api/logs?asset_id=<id>` — checks if the event count changed; re-renders the movement history table with animated row entry.

Last Activity timestamp always refreshes. The DOM is only mutated when data actually changes, so there is no visible flicker.

### 12. Audit trail (auto vs manual events)

Every log entry carries `source: "auto" \| "manual"` and (for manual entries)
`operator: <username>`. The asset detail page's history table displays a small
badge on each row: `◉ Auto` or `✎ Manual · <username>`. Lets daily inventory
reconciliation distinguish camera-detected events from manual overrides.

### 13. Light/dark theme with persistence

Default theme is light. Toggle button on the dashboard saves the choice to
`localStorage`. An inline pre-render script in `base.html` applies the saved
theme before any paint, so there's no flash of the wrong theme during page
navigation.

---

## Database schema

### `assets` collection

```javascript
{
  asset_id: 7,                          // matches printed ArUco marker (0–49)
  name: "Bosch Power Drill",
  category: "Power Tools",              // Power Tools | Hand Tools | Measuring | Safety | Other
  serial_number: "BD-2024-018",
  description: "Cordless 18V, blue body",
  owner: "Workshop A",
  notes: "",
  registered_at: ISODate("2026-01-15T10:30:00"),
  is_active: true,                      // soft delete
  current_status: "in_storage",         // in_storage | checked_out
  last_event_at: ISODate("2026-05-04T16:42:11")
}
```

### `logs` collection

```javascript
{
  asset_id: 7,
  asset_name: "Bosch Power Drill",      // denormalized — survives asset deletion
  action: "REMOVED",                    // REMOVED | RETURNED
  source: "auto",                       // auto (camera) | manual (dashboard)
  operator: null,                       // username for manual events; null for auto
  timestamp: ISODate("2026-05-04T16:42:11")
}
```

Logs are **append-only**. The asset's current status lives on the asset
document and is updated atomically alongside each log insertion.

### Indexes (recommended for >10k logs)

```javascript
db.logs.createIndex({ timestamp: -1 })
db.logs.createIndex({ asset_id: 1, timestamp: -1 })
db.assets.createIndex({ asset_id: 1 }, { unique: true })
```

---

## HTTP API reference

All endpoints require an authenticated session (cookie-based) unless noted.
JSON endpoints return 401 with `{ "error": "Unauthorized" }` when not logged in.

| Method | Path | Returns | Purpose |
|---|---|---|---|
| GET | `/login` | HTML | Login form |
| POST | `/login` | redirect | Authenticate (form: `username`, `password`) |
| GET | `/logout` | redirect | Clear session |
| GET | `/` | HTML | Dashboard |
| GET | `/api/logs?date=YYYY-MM-DD` | JSON `[{...}]` | All log events, optional date filter |
| GET | `/api/logs?asset_id=<id>` | JSON `[{...}]` | Movement history for one asset (used by live polling on the detail page) |
| GET | `/api/analytics?date=YYYY-MM-DD` | JSON `{hours, counts, unique_assets}` | Aggregates for dashboard cards |
| GET | `/download/excel?date=YYYY-MM-DD` | `report.xlsx` | Styled Excel report |
| GET | `/download/pdf?date=YYYY-MM-DD` | `final_report.pdf` | PDF report |
| GET | `/assets` | HTML | Registry table |
| GET | `/assets/new` | HTML | Registration form |
| POST | `/assets/new` | redirect | Create asset + generate marker |
| GET | `/assets/<id>` | HTML | Asset detail + history |
| GET | `/assets/<id>/edit` | HTML | Edit form |
| POST | `/assets/<id>/edit` | redirect | Update asset |
| POST | `/assets/<id>/delete` | redirect | Soft-delete (sets `is_active: false`) |
| POST | `/assets/<id>/check-out` | redirect | **Manual checkout** (when camera offline) |
| POST | `/assets/<id>/return` | redirect | **Manual return** (when camera offline) |
| GET | `/assets/<id>/marker` | `image/png` | Download printable marker |
| GET | `/api/assets` | JSON `[{...}]` | All active assets (for live polling) |
| GET | `/api/health/detector` | JSON | `{ status, camera_status, last_seen, seconds_ago, items_checked_out, pid }` |
| POST | `/api/health/detector/stop` | JSON `{ success, message }` | Kill the detector process (reads PID from heartbeat, then clears the heartbeat file) |
| POST | `/api/health/detector/start` | JSON `{ success, message }` | Spawn the detector in a new console window (Windows) or background process (Linux) |

---

## Detector internals

### Tunable parameters

```powershell
python scripts\run_detector.py `
    --camera-index    0   `   # webcam index (default 0)
    --mode            toggle `# toggle | roi
    --confirm-frames  5   `   # consecutive frames to confirm a detection
    --lose-frames     15  `   # consecutive missing frames to reset presence
    --cooldown        3.0 `   # seconds between events for the same marker
    --min-pixels      40  `   # reject detections below this side length
    --confirm-seconds 2.0     # how long to display the confirmation panel
```

### Why each parameter exists

| Parameter | What it defends against | Tradeoff |
|---|---|---|
| `confirm-frames` | Single-frame ArUco false positives (DICT_4X4_50 occasionally decodes random patterns to valid IDs) | Higher = more reliable but slower scan response. 5 frames ≈ 167 ms at 30 fps. |
| `lose-frames` | Brief occlusion (hand passing, blink, motion blur) being interpreted as "marker left" | Lower = more sensitive to brief occlusion. 15 frames ≈ 500 ms. |
| `cooldown` | Same marker firing repeatedly during one continuous scan | Acts as a belt-and-braces gate alongside the state machine. |
| `min-pixels` | Distant or noisy detections that decode unreliably | Below ~40 px on the smallest side, ArUco decoding is unreliable. |

### Presence state machine

```
                     marker seen N times
                      consecutive
   ┌─────────┐    ───────────────────►    ┌─────────────┐
   │ ABSENT  │                            │  PRESENT    │ ← event fires here
   │         │    ◄───────────────        │             │   (subject to cooldown)
   └─────────┘    M missed frames         └─────────────┘
```

While a marker is in `PRESENT`, no further events fire — even if it stays in
view for hours. This is the core property that prevents repeat-fires from
continuous presence.

### What the user sees in the OpenCV window

| Marker outline colour | Meaning |
|---|---|
| Yellow + progress bar (e.g. "Bosch Drill 3/5") | Confirming — building up consecutive frames |
| Green | Confirmed and event fired (or in cooldown) |
| Red banner at top + "REMOVED"/"RETURNED" overlay | Just-fired event |

---

## Resilience & failure modes

| Failure | What happens | What the operator does |
|---|---|---|
| Camera unplugged at startup | Detector shows "CAMERA DISCONNECTED" overlay; retries with backoff | Plug camera in — auto-reconnects |
| Camera disconnects mid-run | Detector detects 30 consecutive read failures, releases, reconnects | Same — wait for reconnect |
| MongoDB down | Flask returns 500 on data routes; detector logs error and continues trying. **Inserts will fail until DB returns.** | Restart MongoDB. No detector restart needed. |
| Detector process crashes | Heartbeat goes stale → sidebar pill turns red after 10 s; banner appears on assets list | Use manual buttons; restart detector when ready |
| Whole machine reboots | Both processes need to be restarted | Run `scripts/run_all.ps1` |
| User forgets to scan a tool | No event fires | Click **Manual Check Out** on the asset's page |
| User scans wrong tool | Wrong event fires | Manual fix not yet built — would require an "edit log" feature |

The system **never fully stops working**: every state has a fallback. Manual
buttons + audit trail mean operators can always log events even with the camera
permanently broken; reconciliation later distinguishes which events were
auto-detected vs entered by hand.

---

## Configuration

### `aruco-entry-api/.env`

```env
# Flask
SECRET_KEY=change-me-to-a-long-random-string

# MongoDB
MONGO_URI=mongodb://localhost:27017/
MONGO_DB=aruco_system

# Admin login (use ADMIN_PASSWORD_HASH for production)
ADMIN_USER=admin
ADMIN_PASSWORD_HASH=
ADMIN_PASSWORD=admin
```

### Generate a bcrypt-style password hash

```powershell
cd aruco-entry-api
.\.venv\Scripts\Activate.ps1
flask --app run.py auth hash-password
# Paste the output into ADMIN_PASSWORD_HASH and remove ADMIN_PASSWORD
```

### `aruco-entry-api/app/config_files/cameras.json`

Defines camera resolution + ROI polygons (used in `--mode roi`). Polygon points
are normalized to `[0..1]` so a single config works across resolutions:

```json
[{
  "camera_name": "video1",
  "width": 1920,
  "height": 1080,
  "is_active": true,
  "rois": [
    { "roi_name": "1", "points": [[0.30, 0.37], [0.58, 0.65], ...] },
    { "roi_name": "2", "points": [[0.31, 0.37], [0.46, 0.18], ...] }
  ]
}]
```

---

## Operational notes

### Inspecting data with MongoDB Compass

1. Install [Compass](https://www.mongodb.com/products/compass).
2. Connection string: `mongodb://localhost:27017`
3. Database: `aruco_system` → collections: `assets`, `logs`.

Useful Compass filters for the `logs` collection:

```javascript
{ "source": "manual" }                                  // only manual entries
{ "asset_id": 7 }                                       // history of one tool
{ "timestamp": { "$gte": ISODate("2026-05-05") } }      // today's events
{ "source": { "$exists": false } }                      // legacy (pre-source) events
```

### Backfilling legacy log events

If you have logs from before the audit-flag change (no `source` field), backfill
them as `auto`:

```javascript
db.logs.updateMany(
  { source: { $exists: false } },
  { $set: { source: "auto" } }
)
```

### Stopping the detector

Press **Esc** in the OpenCV window. The process exits cleanly, `cv2.destroyAllWindows()`
is called, the camera is released. The heartbeat file goes stale within 10 s
and the dashboard pill turns red.

### Stopping Flask

Press **Ctrl+C** in the terminal. Waitress handles the shutdown cleanly without
the `WinError 10038` socket error you'd get from the Werkzeug dev server.

---

## Development

### Running tests

There's no formal test suite yet, but the presence tracker has a smoke test
script in commit history that exercises:

- Single-frame false positive (no event fires)
- 5 consecutive frames (exactly one event)
- Continuous presence (no repeat fires)
- Marker leaves and returns (next event with toggled action)
- Cooldown gate (no event during cooldown window)
- Brief occlusion (presence not lost)

### Adding a new chart to the dashboard

1. Add a `<canvas>` inside `<div class="chart-canvas-wrap">` in
   [dashboard/index.html](aruco-entry-client/templates/dashboard/index.html).
2. Add a chart constructor in [dashboard.js](aruco-entry-client/static/js/dashboard.js)
   inside `loadAnalytics(data)`.
3. Use `window.GREEN`, `window.CYAN`, `window.DANGER` for brand colours.
4. Charts inherit `responsive: true, maintainAspectRatio: false` globally.

### Adding a new asset category

The category enum is duplicated in two places (single source of truth would be
better — it's a known minor improvement):

- [templates/assets/form.html](aruco-entry-client/templates/assets/form.html) — `<option>` list
- [templates/assets/list.html](aruco-entry-client/templates/assets/list.html) — filter dropdown

### Adding a new HTTP endpoint

1. Create or extend a blueprint in [app/routes/](aruco-entry-api/app/routes/).
2. Register it in [app/__init__.py](aruco-entry-api/app/__init__.py).
3. JSON endpoints should be under `/api/`. Add `@login_required` from `app.auth`.

### Project conventions

- Server-rendered Jinja first — JavaScript only for interactivity that can't be
  done server-side (live polling, filters, chart redraw, theme toggle).
- Brand colours are CSS custom properties on `:root`. Light mode redefines them
  via the `.light` class on `<body>`.
- Status changes are append-only (one new log entry, asset doc updated). No
  destructive history edits.
- All datetimes stored as native MongoDB `Date`; serialized to ISO-8601 strings
  on the way out for the JSON API.

---

## License & Credits

Internal project. ArUco markers via OpenCV's `cv2.aruco` module
([Garrido-Jurado et al., 2014](https://www.uco.es/investiga/grupos/ava/portfolio/aruco-marker-detection/)).
