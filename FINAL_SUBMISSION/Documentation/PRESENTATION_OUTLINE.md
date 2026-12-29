# Presentation Outline (15 Slides)

**Cover placeholders:** [Student Name] | [Roll Number] | [Guide Name] | [College Name] | [Academic Year]

## Slide 1 - Title
- EcoRoute: IoT-Inspired Smart Waste Management System (Software Simulation)
- Student details placeholders: name, roll number, guide, college, academic year

## Slide 2 - Problem Statement
- Fixed collection schedules and overflowing bins
- Limited visibility into bin status
- Need for prioritization and collection reporting

## Slide 3 - Objectives
- Simulate bin monitoring in software
- Store current/historical readings in SQLite
- Predict 1h/6h fill deltas
- Prioritize bins and suggest optimized route
- Maintain collection history and CSV reports

## Slide 4 - Scope (Implemented)
- Six Flask pages + JSON APIs
- 10 fixed campus bins + depot on Leaflet map
- ML prediction, rule-based priority, GA route
- Analytics charts and collection history
- Explicitly **software-only; no hardware**

## Slide 5 - Existing vs Proposed System
- Existing/manual: fixed schedules, reactive inspection, limited records
- Proposed: simulated live status, forecasts, priority, route suggestion, reports

## Slide 6 - System Architecture
- Browser ↔ Flask ↔ SQLite
- Modules: prediction, GA routing, analytics
- Client-side Leaflet/OSM and Chart.js

## Slide 7 - Technology Stack
- Python, Flask, Jinja2, SQLite
- scikit-learn
- HTML/CSS/JavaScript, Bootstrap
- Leaflet.js, OpenStreetMap, Chart.js

## Slide 8 - Database Design
- `bins`: current state + fixed coordinates
- `bin_history`: SIMULATED readings
- `collection_history`: user-marked collections only
- ER diagram from `DATABASE_SCHEMA.md`

## Slide 9 - Module Walkthrough
- Dashboard + 15-second simulated refresh
- Campus map (10 bins + depot)
- Route optimization page
- Analytics page
- Collection history page

## Slide 10 - Machine Learning Methodology
- Simulated `bin_history` data
- Two `RandomForestRegressor` models (1h, 6h deltas)
- Features: bin ID, fill, odor, sin/cos hour
- Holdout MAE on simulated data (verified 2026-12-27 17:31:44 UTC): 6.76 (1h), 19.11 (6h) — not real-world accuracy

## Slide 11 - Priority & Bin Selection
- Score = 0.45·fill + 0.35·p1 + 0.20·p6 + threshold bonuses
- High / Medium / Low rules
- Selection at ≥80% current or forecast, or High priority

## Slide 12 - Genetic Algorithm Methodology
- Haversine straight-line distance estimate
- Permutation chromosome, 100 generations, population 50
- Elitism + top-slice parent + swap/segment-reversal mutation
- Baseline priority route seeded; result never worse than baseline

## Slide 13 - Testing and Actual Results
- `compileall` check: PASS
- `tests.test_collection_history`: 11 passed
- `tests.test_app_end_to_end`: 19 passed
- Browser visual/responsive checks not executed in automated passes

## Slide 14 - Limitations & Future Enhancements
- Limitations: simulated data, provisional coordinates, straight-line distance, no hardware/auth
- Future: real sensors, road-network routing and polylines, authentication, real-world validation

## Slide 15 - Conclusion
- Integrated software prototype for monitoring, prediction, routing, and reporting
- Clearly labelled simulation; honest test evidence
- Pathway to a hardware-backed deployment
