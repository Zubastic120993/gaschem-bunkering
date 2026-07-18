# Gaschem Bunkering Monitor

Flask web application replicating the **Bunkering_Monitoring_Final_macr.xlsm** workbook for MV Gaschem Europe.

**Repository:** https://github.com/Zubastic120993/gaschem-bunkering

## Download

1. Open **[Releases](https://github.com/Zubastic120993/gaschem-bunkering/releases)**
2. Download **Source code (zip)** for the latest release
3. Unzip, then follow **Setup** below

Or clone:

```bash
git clone https://github.com/Zubastic120993/gaschem-bunkering.git
cd gaschem-bunkering
```

## Features

- Vessel defaults and tank capacity master data
- Sounding table calibration with trim interpolation
- Bunker info (supply details, fuel grades, bunkering start/finish date & time)
- Auto-calculated bunker plan and hourly tank monitoring with live recalc
- Summary dashboard with bunkering speeds and ETA (expected finish time)
- Trends — tank fill and grade speed charts over monitoring time
- Excel export (workbook **v1.9**: Summary, Bunker Info, Plan, Sound/Ullage, Bunker Survey, Changelog)
- Saved operations, database backup/restore
- macOS desktop launcher (standalone browser window)

## Setup

```bash
cd ~/Projects/gaschem-bunkering
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt   # exact pins for reproducible installs
python scripts/import_workbook.py "/path/to/Bunkering_Monitoring_Final_macr.xlsm"
flask --app run.py run --debug
```

Open http://127.0.0.1:5000

### Retrieve saved data in the app

Open **Data** in the navigation bar:

- **Saved operations** — list all bunkering jobs; **Open**, **Set active**, rename, or delete
- **Download backup** — copy `bunkering.db` to your Mac
- **Restore from backup** — replace the database from a `.db` file (validated SQLite + integrity check; confirms first; saves a safety copy under `data/backups/`; Quit/restart the app after)

Optional: set `BUNKERING_SECRET_KEY` (or `FLASK_SECRET_KEY`) in the environment. If unset, a key is created once under `~/Library/Application Support/Bunkering Monitor/secret_key` on macOS.

POST forms and AJAX include a CSRF token. Schema changes use **Alembic** (`migrations/`); the app runs `alembic upgrade head` on startup.

### Desktop shortcut (macOS)

One-time setup:

```bash
bash scripts/create-desktop-shortcut.sh
```

This creates **`~/Desktop/Start Bunkering Monitor.app`**.

| Concern | Behaviour |
|--------|-----------|
| Looks like an app | macOS `.app` bundle + browser `--app` window |
| Open | Start Flask on **5001** (falls back to **5050** / **5000**) if needed → open standalone window |
| Re-open | If server is already up, focuses the existing window (or opens one) |
| Quit | Nav **Quit** stops the Flask server and closes the window |
| Close window | Heartbeats stop; server exits after ~12s idle |
| Code updates | Re-launch restarts the server when app Python mtime changes |
| Force stop | `lsof -ti:5001 \| xargs kill` — check log for which port was used |

**Double-click flow**

1. `curl` checks `/api/identify` for `"app":"gaschem-bunkering"` on **5001**, then 5050, then 5000
2. If up → `scripts/open-app-window.sh` (Chrome `--app`, Edge fallback)
3. If down → `nohup python run.py` in background, poll until ready, then open window

**Logs:** `~/Library/Logs/Bunkering Monitor.log`  
**PID file:** `~/Library/Application Support/Bunkering Monitor/server.pid`

**Dev alternative** (open browser when Flask starts):

```bash
BROWSER=./scripts/flask-open.sh flask --app run.py run
```

Legacy script names `install_desktop_shortcut.sh` and `start_app.sh` still work.

### Excel export

From the active operation, use **Export** in the nav bar. Downloads `bunkering_v1.9_<id>.xlsx` with styled report sheets and a narrow left margin column on each page for printing.

## Tests

```bash
pytest tests/ -v
```

## Project layout

- `app/` — Flask routes, models, templates, Excel/sound-report orchestration
- `core/` — Pure calculation engine (no `app` imports)
- `migrations/` — Alembic schema revisions (applied on startup)
- `scripts/create-desktop-shortcut.sh` — macOS `.app` on Desktop
- `scripts/launch-desktop-app.sh` — idempotent server + window open
- `scripts/open-app-window.sh` — browser `--app` window
- `scripts/import_workbook.py` — Seed database from Excel
- `data/bunkering.db` — SQLite database (created on first run)
