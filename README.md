# Gaschem Bunkering Monitor

Flask web application replicating the **Bunkering_Monitoring_Final_macr.xlsm** workbook for MV Gaschem Europe.

## Features

- Vessel defaults and tank capacity master data
- Sounding table calibration with trim interpolation
- Bunker info, auto-calculated bunker plan, hourly tank monitoring
- Summary dashboard with bunkering speeds and ETA
- Excel export

## Setup

```bash
cd ~/Projects/gaschem-bunkering
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/import_workbook.py "/path/to/Bunkering_Monitoring_Final_macr.xlsm"
flask --app run.py run --debug
```

Open http://127.0.0.1:5000

### Retrieve saved data in the app

Open **Data** in the navigation bar:

- **Saved operations** — list all bunkering jobs; **Open**, **Set active**, rename, or delete
- **Download backup** — copy `bunkering.db` to your Mac
- **Restore from backup** — replace the database from a `.db` file (restart the app after)

### Desktop shortcut (macOS)

```bash
./scripts/install_desktop_shortcut.sh
```

This adds **Start Bunkering Monitor** to your Desktop (`.app` and `.command`). Double-click to start the server, open the app in a **separate Google Chrome window**, and stop automatically when you close that window (Terminal closes too).

## Tests

```bash
pytest tests/ -v
```

## Project layout

- `app/` — Flask routes, models, templates
- `core/` — Calculation engine (sounding, VCF, bunker plan, monitoring, summary)
- `scripts/import_workbook.py` — Seed database from Excel
- `data/bunkering.db` — SQLite database (created on first run)
