# Final Submission — EcoRoute: IoT-Inspired Smart Waste Management System (Software Simulation)

This folder contains the complete submission package for the EcoRoute capstone prototype.

**Important scope notice:** This implementation is **software-only**. All sensor readings and forecasts are **SIMULATED DATA**, all map coordinates are **fixed provisional campus placements** (not survey-verified GPS), and all route distances are **Haversine straight-line estimates** (not road distances). No physical IoT sensor integration, microcontroller firmware, or real-world validation is claimed.

## Submission files

| File / Folder | Contents |
|---|---|
| `EcoRoute_Presentation.pptx` | Editable 15-slide PowerPoint presentation (widescreen 16:9): title with placeholders, problem statement, objectives, scope, architecture, technology stack, database design, implemented pages, ML methodology, simulated ML validation results, priority rules, GA routing, test results, limitations/future work, and conclusion. Contains the exported architecture/ER diagrams and one real dashboard screenshot. |
| `EcoRoute_Project_Report.pdf` | Polished PDF project report (18 sections, cover page with placeholders, formatted tables, numbered/bulleted lists, exported Mermaid diagrams, and three real application screenshots), with running header and page-numbered footer. |
| `EcoRoute_Project_Report.docx` | Editable DOCX version of the same 18-section report with matching headings, tables, figures, header/footer, and placeholders. |
| `Documentation/` | Nine corrected Markdown source documents: `PROJECT_REPORT.md`, `SYSTEM_ARCHITECTURE.md`, `DATA_FLOW_DIAGRAM.md`, `DATABASE_SCHEMA.md`, `ALGORITHM_EXPLANATION.md`, `USER_MANUAL.md`, `VIVA_QUESTIONS.md` (40 questions), `RESUME_DESCRIPTION.md`, and `PRESENTATION_OUTLINE.md` (15 slides). These mirror the top-level `documentation/` folder after review. |
| `Diagrams/` | Mermaid architecture and data-flow diagrams exported as both **SVG** and **PNG**: `system_architecture`, `dfd_level_0` (Level 0 context), `dfd_level_1` (Level 1 DFD), and `database_schema` (ER diagram). |
| `Screenshots/` | Eight **real** screenshots of the locally running Flask application (no fabricated images): six desktop views (1440 × 900) plus two mobile-width views (390 × 844). All displayed values are simulated. |
| `README.md` | This file. |

### Exported diagrams
- `Diagrams/system_architecture.{png,svg}` — layered architecture from `SYSTEM_ARCHITECTURE.md`
- `Diagrams/dfd_level_0.{png,svg}` — Level 0 context diagram from `DATA_FLOW_DIAGRAM.md`
- `Diagrams/dfd_level_1.{png,svg}` — Level 1 data-flow diagram from `DATA_FLOW_DIAGRAM.md`
- `Diagrams/database_schema.{png,svg}` — entity-relationship diagram from `DATABASE_SCHEMA.md`

### Screenshot list
- `01_dashboard_desktop.png` — Dashboard (`/`)
- `02_map_desktop.png` — Leaflet/OpenStreetMap campus map (`/map`)
- `03_route_optimization_desktop.png` — Route Optimization (`/optimize-route`)
- `04_analytics_desktop.png` — Analytics & Reports (`/analytics`)
- `05_collection_history_desktop.png` — Collection History (`/collection-history`)
- `06_settings_desktop.png` — Settings (`/settings`)
- `07_dashboard_mobile.png` — Dashboard at mobile width (390 × 844)
- `08_collection_history_mobile.png` — Collection History at mobile width (390 × 844)

Screenshots were captured from the actual Flask application running locally on `127.0.0.1:5077` using a **temporary copy** of `waste_management.db`. The application source code and project database were not modified during capture.

## Placeholders to complete before submission

Replace the following placeholders in the PPTX cover slide, PDF/DOCX cover pages, and `Documentation/PROJECT_REPORT.md` / `PRESENTATION_OUTLINE.md`. No personal details were invented:

- `[Student Name]`
- `[Roll Number]`
- `[Guide Name]`
- `[College Name]`
- `[Academic Year]`
- `[Submission Date]`

## Verification performed on 2026-12-27

- `python -m compileall app.py database.py analytics_data.py optimization/fill_predictor.py optimization/route_optimizer.py tests` — **PASS**
- `python -m unittest tests.test_collection_history -v` — **PASS** (11 tests, 0 failures, 0 errors)
- `python -m unittest tests.test_app_end_to_end -v` — **PASS** (19 tests, 0 failures, 0 errors)
- Local SQLite state: `bins` = 10 rows, `bin_history` = 7,830 rows, `collection_history` = 10 rows, plus the 3 documented indexes.
- Simulated ML metadata (`train_models(force=True)`, read-only with respect to SQLite): status `ml_model`, `RandomForestRegressor`, 7,830 simulated rows, held-out **simulated** MAE = **6.76** (+1 h) and **19.11** (+6 h), checked at 2026-12-27 17:31:44 UTC. These are **not** real-world accuracy values.
- All four diagrams were regenerated from the corrected Mermaid sources in both SVG and PNG.
- All PPTX, PDF, DOCX, PNG, and SVG files in this folder were opened and parsed successfully.

## Missing information and known limitations

- **Personal/academic details** are intentionally left as placeholders (see above).
- **No physical hardware integration** or real sensor measurements exist; readings come from `database.simulate_next_reading()`.
- **Coordinates are provisional simulated campus placements**, not field-surveyed GPS positions.
- **No real-world ML validation or performance benchmarking** was performed; MAE values are from held-out simulated data only, and route distances are straight-line estimates rather than measured road travel.
- **Interactive browser testing was not performed** in automated passes (manual click-throughs, JavaScript console inspection, and physical-device testing). Static screenshots of all six pages were captured separately.
- **Minor application issue:** the browser's request for `/favicon.ico` returns HTTP 404 because no favicon file is included; this does not affect application functionality.
- **Internet access is required at runtime** for CDN assets (Bootstrap, Bootstrap Icons, Leaflet, Chart.js) and OpenStreetMap tiles.
