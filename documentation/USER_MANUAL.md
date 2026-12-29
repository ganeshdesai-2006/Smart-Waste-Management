# User Manual

## 1. Overview
EcoRoute is a Flask + SQLite web application that simulates campus waste-bin monitoring and collection planning. It provides a dashboard, Leaflet/OpenStreetMap map, ML-based simulated forecasts, GA-based route suggestion, analytics charts, and collection-history reporting.

## 2. Implementation notices
- **Software-only simulation:** no physical IoT sensors or hardware integration.
- Sensor readings are **SIMULATED DATA** (`database.simulate_next_reading()`).
- Coordinates are **fixed provisional campus points** (`database.BIN_MARKERS`, `database.DEPOT_MARKER`), not survey-verified GPS.
- Route distances are **Haversine straight-line estimates**, not road distances.
- `collection_history` records are created only when a user explicitly marks a bin as collected.

## 3. Requirements
- Python 3.10+ (Windows/Linux/macOS)
- Dependencies: `Flask>=3.0`, `scikit-learn>=1.4`
- SQLite (bundled with Python)
- Modern browser; internet access for CDN assets and OpenStreetMap tiles

## 4. Installation and environment setup

### Using the existing workspace virtual environment (Windows PowerShell)
```powershell
cd C:\Users\desai\Smart_Waste_Management
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Creating a fresh virtual environment
```powershell
cd C:\Users\desai\Smart_Waste_Management
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

On Linux/macOS, use `python3 -m venv venv` and `source venv/bin/activate`.

## 5. Starting the application
```powershell
python app.py
```
Open `http://127.0.0.1:5000/` in a browser. On startup, `database.create_database()` ensures the SQLite tables, 10 fixed-coordinate bins, and simulated history exist. Existing data is preserved.

## 6. Using every implemented page

### 6.1 Dashboard (`/`)
- View summary cards (total bins, average fill, bins needing collection, odor alerts, model status) and bin status cards/table.
- Click **Update Sensor Readings** to generate a new simulated tick immediately.
- Live refresh polls `/api/live-data` every 15 seconds and updates displayed values.

### 6.2 Campus Map (`/map`)
- View the depot marker and 10 fixed bin markers on Leaflet/OpenStreetMap.
- Click markers/list items to inspect a bin's current simulated status.
- Use map controls/refresh actions; coordinates remain fixed across updates.

### 6.3 Route Optimization (`/optimize-route`)
- View selected bins (current/forecast threshold or High priority), their reasons, and the priority baseline vs GA-optimized route.
- View estimated round-trip Haversine distances and the simulated-distance disclaimer.
- Click **Recalculate Route** to recompute using current readings and predictions.

### 6.4 Analytics & Reports (`/analytics`)
- View average fill trend, fill distribution, recent activity, and prediction/priority table.
- Use **Refresh Analytics** to reload data from the APIs.

### 6.5 Collection History (`/collection-history`)
- Click **Mark as Collected** on a bin to explicitly record a completed collection; the bin is reset to simulated residual fill `8` and odor `19`.
- Search records, filter by bin name and date range, sort columns, and paginate.
- Export the currently filtered records to CSV (all matching records, not just the current page).
- View summary statistics (total collections, average fill/odor at collection, distinct bins, route-linked records, total estimated distance).

### 6.6 Settings (`/settings`)
- Read-only overview of active thresholds, GA parameters, simulated-data notices, and fixed coordinates.

## 7. JSON API endpoints
| Endpoint | Method | Purpose |
|---|---|---|
| `/api/live-data` | POST | Generate/return one simulated update tick |
| `/api/map-data` | GET | Depot and 10 bins with fixed coordinates |
| `/api/predictions` | GET | 1h/6h predictions, priority, model metadata |
| `/api/optimize-route` | GET | Selected bins, baseline/optimized route, distances |
| `/api/analytics` | GET | Combined analytics payload |
| `/api/analytics/summary` | GET | Summary statistics |
| `/api/analytics/history` | GET | Chart/history data |
| `/api/collection-history` | GET | Paginated, filtered collection records + stats |
| `/api/collection-history/export` | GET | CSV export of matching collection records |
| `/api/collections/mark` | POST | Explicitly mark a bin as collected (JSON) |
| `/update-readings` | POST | Manual simulated update (form/AJAX) |
| `/mark-collected` | POST | Form fallback for marking a bin collected |

## 8. Running the automated tests
```powershell
python -m unittest tests.test_collection_history -v
python -m unittest tests.test_app_end_to_end -v
```

## 9. Troubleshooting
- **`ModuleNotFoundError`**: activate `venv` and run `pip install -r requirements.txt`.
- **Port 5000 in use**: stop the other process or edit the port in `app.py`.
- **Map tiles/charts not loading**: check internet access to OpenStreetMap/CDNs.
- **Database questions**: tables are created/migrated automatically; avoid deleting `waste_management.db` unless starting fresh is intended.
