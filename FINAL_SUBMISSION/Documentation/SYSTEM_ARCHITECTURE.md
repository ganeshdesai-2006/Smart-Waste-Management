# System Architecture

## Scope note
This document describes the **actual implemented software system**. It is a **software-only simulation**:
- Bin sensor readings are **SIMULATED DATA** generated in Python/SQLite; no physical sensors are connected.
- Map coordinates are **fixed provisional campus coordinates**, not survey-verified GPS.
- Route distances are **Haversine straight-line estimates**, not road-network distances.

## High-level architecture (Mermaid)

```mermaid
flowchart TB
    U[User / Administrator<br/>Browser] -->|HTTP requests| F[Flask Web Application<br/>app.py]

    subgraph Presentation[Presentation Layer - Jinja2 Templates + Static Assets]
      T[Templates<br/>base / index / map / route / analytics /<br/>collection_history / settings]
      JS[JavaScript<br/>app.js / analytics.js / collection_history.js]
      CSS[CSS<br/>style.css + Bootstrap/Icons CDN]
      L[Leaflet.js + OpenStreetMap tiles<br/>map page]
      C[Chart.js<br/>analytics page]
    end

    F --> T
    T --> JS
    T --> CSS
    JS -->|AJAX / JSON| API[Flask Page Routes & JSON APIs]

    subgraph App[Application Layer]
      API --> DASH[Dashboard & Bin Status]
      API --> LIVE[Simulated Live Update<br/>POST /api/live-data]
      API --> HIST[Collection History<br/>Filter / Export / Mark]
      API --> PREDAPI[Prediction & Priority API]
      API --> ROUTEAPI[Route Optimization API]
      API --> ANALYTICSAPI[Analytics APIs]
    end

    subgraph Domain[Domain / Analytics Modules]
      DBMOD[database.py<br/>create_database / update_sensor_readings /<br/>mark_bin_collected / query / CSV export]
      PRED[optimization.fill_predictor.py<br/>RandomForestRegressor per horizon<br/>1h & 6h delta prediction / priority]
      GA[optimization.route_optimizer.py<br/>Genetic Algorithm + Haversine distance]
      ANA[analytics_data.py<br/>chart & summary payloads]
    end

    DASH --> DBMOD
    LIVE --> DBMOD
    HIST --> DBMOD
    PREDAPI --> PRED
    PRED --> DBMOD
    ROUTEAPI --> PRED
    ROUTEAPI --> GA
    ANALYTICSAPI --> ANA
    ANA --> DBMOD

    subgraph Data[Data Layer - SQLite: waste_management.db]
      BINS[(bins<br/>current bin state + fixed coords)]
      BH[(bin_history<br/>SIMULATED readings)]
      CH[(collection_history<br/>user-marked collections only)]
    end

    DBMOD --- BINS
    DBMOD --- BH
    DBMOD --- CH

    NOTE1[No physical sensors or hardware integration]
    NOTE2[No external routing engine; distances are simulated estimates]
    NOTE1 -.-> LIVE
    NOTE2 -.-> GA
```

## Component summary

| Component | Implementation | Responsibility |
|---|---|---|
| Web framework | Flask (`app.py`) | Page rendering, JSON APIs, validation, error responses |
| Templates/UI | Jinja2 files in `templates/` | Dashboard, map, route, analytics, collection history, settings |
| Client behavior | `static/js/app.js`, `analytics.js`, `collection_history.js` | 15-second live refresh, map updates, charts, history actions |
| Styling | `static/css/style.css` + Bootstrap CDN | Responsive dashboard styling |
| Database layer | `database.py` | Schema creation/migration, simulated updates, collection CRUD/export |
| ML prediction | `optimization/fill_predictor.py` | Two `RandomForestRegressor` models, priority rules, heuristic fallback |
| Route optimizer | `optimization/route_optimizer.py` | GA route ordering over selected bins, Haversine distance |
| Analytics aggregation | `analytics_data.py` | Trend/distribution/activity/summary payloads |
| Map | Leaflet.js + OpenStreetMap tiles | Fixed depot and 10 bin markers |

## Runtime workflow (implemented)
1. `app.py` calls `database.create_database()` at startup to ensure tables, 10 fixed-coordinate bins, and simulated history exist.
2. Pages read current bin state from SQLite and prepare dashboard/route/analytics/collection payloads.
3. `static/js/app.js` polls `POST /api/live-data` every 15 seconds; each tick generates 15 simulated minutes of readings without changing coordinates.
4. `optimization/fill_predictor.py` trains/uses simulated-data models and returns 1h/6h predicted fill deltas and priorities.
5. `/optimize-route` selects eligible bins, builds a priority baseline order, and applies the GA to reduce straight-line round-trip distance.
6. Clicking **Mark as Collected** explicitly inserts a `collection_history` row and resets the bin to simulated residual fill/odor (`8`, `19`).
