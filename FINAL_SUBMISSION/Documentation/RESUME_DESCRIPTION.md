# Resume Description

## Project title
**EcoRoute: IoT-Inspired Smart Waste Management System (Software Simulation)**

## Resume-ready summary
- Developed a Flask + SQLite smart waste-management web application that simulates bin fill/odor monitoring for 10 campus bins and provides dashboard, Leaflet/OpenStreetMap map, analytics, and collection-history pages.
- Implemented two scikit-learn `RandomForestRegressor` models trained on simulated history to predict 1-hour and 6-hour fill deltas, plus rule-based collection priority and selection.
- Implemented a Genetic Algorithm route optimizer using Haversine straight-line distance estimates, seeded with a priority-order baseline.
- Added explicit user-marked collection history with filtering, pagination, statistics, and CSV export; wrote and executed automated `unittest` coverage for database, API, prediction, and routing logic.

## Technologies used
- **Language:** Python
- **Backend/Web:** Flask, Jinja2
- **Database:** SQLite (`sqlite3`)
- **Machine Learning:** scikit-learn (`RandomForestRegressor`, `mean_absolute_error`)
- **Frontend:** HTML, CSS, JavaScript, Bootstrap 5
- **Maps/Charts:** Leaflet.js, OpenStreetMap, Chart.js
- **Testing:** Python `unittest`, Flask test client

## Truthful achievement statements
- Built an end-to-end software workflow from simulated sensor ticks to dashboard, map, analytics, route suggestion, and CSV reporting.
- Implemented and executed 30 automated unit/integration tests covering collection history, Flask routes/APIs, ML prediction/priority, and GA routing edge cases (0, 1, and multiple bins).
- Explicitly documented all data as simulated and avoided hardware or real-world accuracy claims.

## Interview note
Do **not** claim physical IoT deployment, real-world prediction accuracy, or measured fuel/time savings. This is a software simulation prototype.
