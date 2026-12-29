# Project Report

## EcoRoute: IoT-Inspired Smart Waste Management System (Software Simulation)

**Student Name:** [Student Name]
**Roll Number:** [Roll Number]
**Guide Name:** [Guide Name]
**College Name:** [College Name]
**Academic Year:** [Academic Year]
**Submission Date:** [Submission Date]

---

## 1. Project Title
**EcoRoute: IoT-Inspired Smart Waste Management System (Software Simulation)**

## 2. Abstract
This project implements a software-only smart waste management web application for monitoring simulated campus waste bins, predicting near-future fill levels, prioritizing bins for collection, and generating an optimized collection route. The system is built with Flask, SQLite, Jinja2 templates, and JavaScript. Bin sensor readings are simulated in software (no physical IoT hardware), stored in SQLite, and displayed on a dashboard and a Leaflet/OpenStreetMap campus map. Two scikit-learn `RandomForestRegressor` models are trained on simulated historical readings (`bin_history`) to predict fill-level deltas 1 hour and 6 hours ahead. A rule-based priority module selects bins, and a Genetic Algorithm computes an improved visiting order using Haversine straight-line distance estimates. The application also provides analytics views and collection-history management with CSV export. Automated unit and integration tests were written and executed for core database, Flask route/API, prediction, and route-optimization behavior.

## 3. Introduction
Urban and campus waste collection often suffers from fixed schedules, overflowing bins, and limited visibility into bin status. A smart waste management system can support planning by reporting bin status, identifying bins needing attention, and suggesting an efficient visiting order.

This project presents a practical software prototype of such a system. It focuses on the complete application workflow—simulated monitoring, data storage, prediction, prioritization, route optimization, analytics, and reporting—without depending on physical sensors. All simulated data and estimates are explicitly labelled in the interface and documentation.

## 4. Problem Statement
Manual waste collection planning can lead to delayed collection of full bins, unnecessary visits to nearly empty bins, poor prioritization when several bins need service, and limited digital records of completed collections.

The problem addressed here is the design and implementation of a web-based software prototype that simulates bin monitoring and supports collection planning through near-future fill prediction, priority-based bin selection, route optimization, analytics, and collection history management.

## 5. Objectives
1. Build a Flask-based dashboard for simulated bin status monitoring.
2. Simulate IoT-like fill and odor readings in software and persist them in SQLite.
3. Display 10 fixed campus bin markers and a depot marker on a Leaflet/OpenStreetMap map.
4. Predict fill levels 1 hour and 6 hours ahead using trained machine learning models.
5. Compute collection priority using threshold, forecast, and odor rules.
6. Generate an optimized collection route using a Genetic Algorithm.
7. Provide analytics charts, summary statistics, and API endpoints.
8. Record and export collection history only when a user explicitly marks a bin as collected.
9. Verify core modules through automated tests and document actual results.

## 6. Project Scope

### In scope (implemented)
- Six web pages: Dashboard, Map, Route Optimization, Analytics, Collection History, Settings
- Simulated sensor update logic with periodic client-side refresh (15 seconds)
- SQLite persistence for current bin state, simulated history, and collection records
- ML-based 1-hour and 6-hour fill prediction with a heuristic fallback
- Rule-based priority calculation and selection of bins for collection
- Genetic Algorithm route ordering with Haversine distance estimation
- Analytics charts and JSON API endpoints
- Collection history search/filter/sort/pagination, statistics, and CSV export
- Automated backend test suites

### Out of scope (not implemented)
- Physical IoT sensors, microcontrollers, GPS devices, or real sensor ingestion
- Road-network routing and traffic-aware travel-time estimation
- Authentication and role-based access control
- Production deployment hardening
- Validation against real-world measurements

## 7. Existing System and Proposed System

### Existing system (typical manual approach)
- Fixed collection schedules independent of bin fill level
- Manual visual inspection of bins
- No predictive planning or priority ranking
- Limited digital history of collection events

### Proposed system (implemented prototype)
- Web dashboard showing simulated real-time bin status and summary metrics
- Simulated sensor updates (every 15 seconds on the client) with historical logging
- ML-based 1-hour and 6-hour fill forecasts plus rule-based priority
- Selection of high-priority bins and GA-suggested visiting order
- Collection history page with explicit mark-as-collected and CSV export
- Map and analytics views backed by Flask APIs

## 8. Software and Hardware Requirements

### Software requirements
- Python 3.10 or later (the project includes a local `venv` in the workspace)
- `Flask>=3.0`
- `scikit-learn>=1.4`
- SQLite (bundled with Python's standard library)
- A modern web browser (Chrome, Edge, or Firefox)
- Internet access for CDN assets (Bootstrap, Bootstrap Icons, Leaflet, Chart.js) and OpenStreetMap tiles

### Hardware requirements
- A standard desktop or laptop capable of running Python and a web browser
- **No physical sensor hardware, microcontroller, or GPS device is required**

### Hardware integration statement
This implementation is **software-only**. It does **not** include physical IoT sensor integration, embedded firmware, or real-time device ingestion. All "sensor" readings are generated by `database.simulate_next_reading()`.

## 9. System Architecture
The system follows a layered web application architecture:
- **Presentation layer:** Jinja2 templates, CSS, JavaScript, Leaflet.js map, Chart.js charts
- **Application layer:** Flask page routes and JSON APIs (`app.py`)
- **Domain logic:** `database.py`, `analytics_data.py`, `optimization/fill_predictor.py`, `optimization/route_optimizer.py`
- **Data layer:** SQLite database `waste_management.db` (`bins`, `bin_history`, `collection_history`)

A full Mermaid architecture diagram is provided in `SYSTEM_ARCHITECTURE.md`.

## 10. Module Descriptions

### 10.1 Dashboard (`/`)
Displays total bins, average fill, bins needing collection, odor alerts, model status, and per-bin status cards/table. Includes a manual **Update Sensor Readings** form and automatic live refresh.

### 10.2 Simulated sensor updates (`database.py`, `/api/live-data`, `/update-readings`)
`update_sensor_readings()` advances each bin by 15 simulated minutes per live tick, updates `fill_level` and `odor_level` in `bins`, and appends a labelled `SIMULATED DATA` row to `bin_history`. Coordinates are never modified.

### 10.3 Campus map (`/map`, `/api/map-data`)
Renders the depot and 10 fixed provisional bin coordinates using Leaflet.js and OpenStreetMap tiles. Marker status reflects current simulated fill/odor levels.

### 10.4 Fill prediction and priority (`optimization/fill_predictor.py`)
Trains two separate `RandomForestRegressor` models (one per horizon: 1h, 6h) on `bin_history` to predict fill-level **deltas**, then computes priority labels, scores, and human-readable reasons using `assign_priority()`.

### 10.5 Route optimization (`optimization/route_optimizer.py`, `/optimize-route`)
`select_collection_bins()` selects bins by thresholds or High priority. `order_by_priority()` produces a baseline order, and `optimize_route()` evolves a permutation-based GA population seeded with that baseline. Total round-trip distance uses `haversine_meters()`.

### 10.6 Analytics (`analytics_data.py`, `/analytics`, `/api/analytics*`)
Builds average fill trend data, distribution data, recent activity, prediction/priority tables, and summary statistics from SQLite data.

### 10.7 Collection history (`/collection-history`, `/api/collection-history*`, `/api/collections/mark`, `/mark-collected`)
Displays collection statistics and records with search, bin/date filters, sorting, and pagination. CSV export includes all matching records. Records are inserted only on explicit user mark-as-collected actions.

### 10.8 Settings (`/settings`)
Read-only overview of active thresholds, GA parameters, simulated-data notices, and fixed coordinates.

## 11. Database Design and SQLite Tables
The SQLite database `waste_management.db` contains three tables:

| Table | Purpose | Indexes |
|---|---|---|
| `bins` | Current simulated bin state and fixed provisional coordinates | Primary key on `id` |
| `bin_history` | Timestamped simulated readings for ML training and analytics | `idx_bin_history_bin_time` on `(bin_id, timestamp)` |
| `collection_history` | Completed collections created only by explicit user action | `idx_collection_history_time` on `(collected_at, id)`; `idx_collection_history_bin` on `(bin_name, collected_at)` |

### `bins`
Current simulated state and fixed coordinates.
- `id` (INTEGER PRIMARY KEY), `bin_name` (TEXT), `location` (TEXT), `fill_level` (INTEGER), `odor_level` (INTEGER), `latitude` (REAL), `longitude` (REAL)
- `database.create_database()` performs a non-destructive migration adding `latitude`/`longitude` if absent and ensures 10 configured bins exist with fixed coordinates.

### `bin_history`
Timestamped simulated readings used for training and analytics.
- `id` (INTEGER PRIMARY KEY), `bin_id` (INTEGER), `timestamp` (TEXT), `fill_level` (INTEGER), `odor_level` (INTEGER), `data_source` (TEXT, default `'SIMULATED DATA'`)
- Index: `idx_bin_history_bin_time` on `(bin_id, timestamp)`

### `collection_history`
Completed collection records created **only** by explicit user action.
- `id` (INTEGER PRIMARY KEY), `bin_id` (INTEGER), `bin_name` (TEXT), `fill_level` (INTEGER), `odor_level` (INTEGER), `collected_at` (TEXT), `route_id` (TEXT), `route_details` (TEXT), `estimated_route_distance` (REAL), `data_source` (TEXT, default `'SIMULATED DATA (user-marked collection)'`)
- Indexes: `idx_collection_history_time` on `(collected_at, id)` and `idx_collection_history_bin` on `(bin_name, collected_at)`

Full column descriptions and an ER diagram are in `DATABASE_SCHEMA.md`.

## 12. Machine Learning Methodology
- **Data source:** `bin_history`, labelled `SIMULATED DATA` only.
- **Problem formulation:** For each history point, the target is `future_fill - current_fill` (a fill-level delta), paired with the nearest later reading at +1 hour (tolerance 1200 s) or +6 hours (tolerance 1800 s).
- **Features:** `[bin_id, current_fill, current_odor, sin(hour_angle), cos(hour_angle)]`, where `hour_angle = 2π * hour / 24`.
- **Models:** Two independent `RandomForestRegressor` estimators (`n_estimators=40`, `max_depth=8`, `min_samples_leaf=3`, `random_state=42 + horizon`, `n_jobs=1`), one for each horizon.
- **Validation:** Chronological 90%/10% split; Mean Absolute Error (MAE) computed on the held-out simulated portion only.
- **Training controls:** Minimum 60 paired samples per horizon; retraining triggered when forced or after 200 new history rows.
- **Fallback:** A heuristic estimator (`_heuristic_delta`) is used when scikit-learn is unavailable, training fails, or insufficient samples exist.

**Observed local-state model metadata (verified training run on 2026-12-27 17:31:44 UTC):**
- Model status: `ml_model` (`RandomForestRegressor (scikit-learn, SIMULATED DATA)`)
- History rows present: `7830`
- Validation MAE (1h, simulated holdout): `6.76`
- Validation MAE (6h, simulated holdout): `19.11`

These MAE values are computed on held-out **SIMULATED DATA** only and are **not** evidence of real-world prediction accuracy.

## 13. Genetic Algorithm Methodology
- **Inputs:** selected bins and fixed coordinates, depot coordinate, baseline priority order.
- **Distance:** `haversine_meters()` (Earth radius 6,371,000 m), summed for `Depot -> stops -> Depot`; straight-line estimate, not road distance.
- **Chromosome:** permutation of selected bin names.
- **Edge cases:** 0 bins returns `([], 0.0)`; 1 bin returns the direct depot-bin-depot distance.
- **Initialization:** population of `50` permutations, seeded first with `initial_routes` (the priority baseline) when valid.
- **Evolution:** `100` generations; elite size `max(2, population_size // 5)`; parent chosen from the top slice of the sorted population; mutation is segment reversal with probability `0.25`, otherwise a two-position swap. No separate crossover operator is implemented.
- **App call:** `optimize_route(locations, depot=DEPOT_LATLNG, seed=42, initial_routes=[original_order])`.

## 14. System Implementation
- **Backend:** `app.py` defines all page and API routes, binds configuration (`COLLECTION_THRESHOLD=80`, `ODOR_ALERT_THRESHOLD=70`, `COLLECTION_PAGE_SIZE=10`), validates inputs, and handles SQLite errors gracefully.
- **Database access:** `database.py` encapsulates schema creation, simulated reading generation, collection recording/reset, filtered querying, statistics, and CSV export.
- **Frontend:** Jinja2 templates extend `base.html`. `static/js/app.js` schedules 15-second live refresh (`LIVE_REFRESH_MS = 15000`), `static/js/analytics.js` renders charts, and `static/js/collection_history.js` implements filtering/sorting/pagination/export/mark actions.
- **Simulated data and coordinates:** Fixed provisional coordinates are defined in `database.BIN_MARKERS` and `database.DEPOT_MARKER`; they are not survey-verified GPS positions.

## 15. Testing and Actual Test Results

### Tests executed (actual)
1. **Compile/syntax check:** `python -m compileall app.py database.py analytics_data.py optimization/fill_predictor.py optimization/route_optimizer.py tests` — **PASS**
2. **Collection history suite:** `python -m unittest tests.test_collection_history -v` — **PASS** (11 tests, 0 failures, 0 errors, 0 skipped)
3. **End-to-end/module suite:** `python -m unittest tests.test_app_end_to_end -v` — **PASS** (19 tests, 0 failures, 0 errors, 0 skipped)

### Coverage
- Collection-history table creation and empty-by-default behavior (on temporary DBs)
- Mark-as-collected record creation, bin reset, and invalid-input handling
- Filters, search, sorting, pagination, statistics, and CSV export
- Page routes, navigation links, and simulated-data labels
- Map API (10 bins + depot) and coordinate stability across live updates
- Prediction API and priority/selection logic
- GA route optimization for 0, 1, and multiple bins
- Analytics API responses

### Browser verification and remaining gaps
- Headless Microsoft Edge screenshots of all six pages (desktop, 1440×900) and two mobile widths (390×844) were captured from the locally running application using a temporary copy of the database; these are included in the `FINAL_SUBMISSION/Screenshots` folder. All values shown are simulated.
- Interactive browser checks (manual clicking, JavaScript console inspection, live 15-second polling observed over time in a user-driven session, and physical-device testing) were not performed during the automated test passes.
- No performance benchmarking or real-world accuracy evaluation was performed.

## 16. Limitations and Future Enhancements

### Limitations
- No physical IoT sensor integration (software simulation only)
- Predictions are trained and evaluated only on simulated data
- Bin and depot coordinates are fixed provisional values
- Route distances are straight-line Haversine estimates, not road distances
- No authentication or role-based access control
- No real-time push transport (polling-based updates)
- Limited browser-level automated UI testing

### Future enhancements
- Integrate real fill/odor sensors and calibrated GPS positions
- Use a road-network routing service for realistic travel distances
- Add authentication, logging, and role-based access
- Add road-network route polylines and automated collection alerts (straight-line route polylines are already displayed on the map)
- Validate ML models on real-world data and tune GA operators

## 17. Conclusion
The project implements a software-only smart waste management prototype spanning simulated monitoring, prediction, prioritization, route optimization, analytics, and collection reporting. It demonstrates the complete decision-support workflow without requiring physical hardware. Automated backend tests were executed and passed. Browser-level visual/runtime verification and real-world validation remain future work.

## 18. References
1. Flask Documentation — https://flask.palletsprojects.com/
2. SQLite Documentation — https://www.sqlite.org/docs.html
3. scikit-learn Documentation — https://scikit-learn.org/stable/
4. Leaflet.js Documentation — https://leafletjs.com/
5. OpenStreetMap — https://www.openstreetmap.org/
6. Chart.js Documentation — https://www.chartjs.org/docs/
7. Bootstrap Documentation — https://getbootstrap.com/docs/
8. Haversine formula — https://en.wikipedia.org/wiki/Haversine_formula
9. Genetic algorithm overview — https://en.wikipedia.org/wiki/Genetic_algorithm
