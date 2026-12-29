# Algorithm Explanation (Actual Implementation)

All algorithms below are documented from the project source code. No real-world sensor calibration or field validation is claimed.

## 1. Simulated data generation

**Source:** `database.py` (`HISTORY_STEP_MINUTES = 15`, `HISTORY_DAYS = 7`, `SIMULATED_FILL_RATES`)

- `simulate_next_reading(current_fill, bin_id, hours_elapsed, rng=None)` advances a bin by one simulated step. Here the `bin_id` parameter receives the bin name string (for example, `"Bin 1"`), which is used as the key into `SIMULATED_FILL_RATES`:
  - `rate = SIMULATED_FILL_RATES.get(bin_id, 5.0)` (% fill per simulated hour)
  - `drift = rate * hours_elapsed`
  - `noise ~ Gaussian(0, 3.0 * sqrt(max(hours_elapsed, 0.05)))`
  - `fill = current_fill + drift + noise`
  - A simulated collection reset occurs if `fill >= 95` or with probability `0.002 * max(1.0, hours_elapsed * 4.0)`, setting fill uniformly to `4..18`.
  - `odor = 14.0 + 0.62 * fill + Gaussian(0, 6.0)`
  - Both values are clamped to `[0, 100]` and rounded to integers.
- `update_sensor_readings()` runs one tick for all 10 bins, updates `bins.fill_level`/`bins.odor_level`, and appends one `SIMULATED DATA` row per bin to `bin_history`. Each 15-second live tick represents 15 simulated minutes; coordinates are unchanged.
- `_seed_simulated_history()` seeds 7 days of 15-minute readings once when `bin_history` is empty.

## 2. Fill-level prediction model (Machine Learning)

**Source:** `optimization/fill_predictor.py`

### 2.1 Objective
Predict each bin's fill-level **delta** for the next 1 hour and 6 hours, then derive predicted fill percentages clamped to `0..100`.

### 2.2 Training data construction (`_build_training_samples`)
- History rows (all labelled `SIMULATED DATA`) are grouped by `bin_id` and sorted by timestamp.
- For each history point at time `ts` with fill `F`, the algorithm finds the nearest later reading at `ts + 1h` (tolerance 1200 s) or `ts + 6h` (tolerance 1800 s) using `bisect_left`.
- Targets are **deltas**: `future_fill - F`, not absolute fill values.
- Minimum paired samples per horizon: `MIN_SAMPLES_PER_HORIZON = 60`.

### 2.3 Features (`_features`)
For each sample: `[float(bin_id), fill, odor, sin(hour_angle), cos(hour_angle)]`, where `hour_angle = 2π * hour / 24` in UTC.

### 2.4 Model and validation (`train_models`)
- **Two separate models**, one per horizon: `RandomForestRegressor(n_estimators=40, max_depth=8, min_samples_leaf=3, random_state=42 + horizon, n_jobs=1)`.
- Chronological split: first 90% for training, last 10% for validation.
- Metric: `mean_absolute_error` on the held-out simulated samples (`validation_mae_1h`, `validation_mae_6h`).
- Retraining occurs on `force=True` or when history grows by at least `RETRAIN_ROWS_THRESHOLD = 200` rows since last training.
- Verified metadata from the local simulated database (2026-12-27 17:31:44 UTC, 7830 rows): MAE 6.76 (1h), 19.11 (6h). **These values are computed on held-out SIMULATED DATA only; they are not real-world accuracy.**

### 2.5 Fallback
If scikit-learn is unavailable, history is missing, or training fails, `_heuristic_delta()` estimates a fill delta from the bin's simulated accumulation rate scaled by a saturation factor and an odor factor (with a simulated collection reset for nearly full bins at the 6-hour horizon). The reported status becomes `heuristic_fallback`, or `ml_model_stale` if a previously trained model is retained.

## 3. Collection priority calculation

**Source:** `optimization/fill_predictor.py` (`assign_priority`, `select_collection_bins`)

Constants: `COLLECTION_THRESHOLD = 80` and `ODOR_ALERT_THRESHOLD = 70` are defined independently with matching values in both `app.py` and `optimization/fill_predictor.py`.

### 3.1 Priority score and label (`assign_priority`)
```
score = 0.45 * current_fill + 0.35 * predicted_1h + 0.20 * predicted_6h
if current_fill >= 80: score += 15
if predicted_1h  >= 80: score += 10
if odor_level    >= 70: score += 8
```
Reasons are recorded for `current_fill >= 80`, `predicted_1h >= 80`, `predicted_6h >= 80` (without extra score), simulated odor alert, and rising trend (`predicted_1h > current_fill + 5`).

Label rules:
- **High** if `current_fill >= 80` OR `predicted_1h >= 80` OR `score >= 80`
- **Medium** if `predicted_6h >= 65` OR `score >= 58` OR `odor_level >= 70`
- **Low** otherwise

### 3.2 Bin selection (`select_collection_bins`)
A bin is selected if `current_fill >= 80`, `predicted_1h >= 80`, `predicted_6h >= 80`, or priority is `High`. Selection reasons are returned for display on the route page.

## 4. Genetic Algorithm (route optimization)

**Source:** `optimization.route_optimizer.py` and `app.py` (`_build_route_payload`)

### 4.1 Problem
Minimize total straight-line round-trip distance `Depot -> selected bins -> Depot` over a permutation of selected bin names.

### 4.2 Distance (`haversine_meters`, `calculate_route_distance`)
- Great-circle Haversine distance using Earth radius `6,371,000` meters.
- `calculate_route_distance(route, locations, depot)` sums depot→first stop, consecutive stops, and last stop→depot.
- This is a **simulated straight-line estimate**, not a road distance or travel time.

### 4.3 GA implementation (`optimize_route`)
Signature: `optimize_route(locations, depot=(0, 0), generations=100, population_size=50, seed=None, initial_routes=None)`

- **0 bins:** returns `([], 0.0)`.
- **1 bin:** returns `([bin], calculate_route_distance(...))` deterministically.
- **2+ bins:**
  - `elite_size = max(2, population_size // 5)` (20% of 50 = 10 elites).
  - Population starts with valid `initial_routes` (the priority-order baseline from `app.py`), then random shuffles of the bin list up to `population_size`.
  - Each generation sorts the population by ascending distance, updates the global best, copies `elite_size` elites, and fills the rest by selecting a parent uniformly from `population[:max(elite_size, min(20, population_size))]` and mutating a copy:
    - With probability `0.25`: reverse a random contiguous segment (2-opt style).
    - Otherwise: swap two randomly chosen positions.
  - **There is no separate crossover operator** and no tournament selection; selection is from the top-sorted slice.
  - Because the baseline priority route is seeded into the initial population, the returned route is never worse than that baseline.
- **App invocation:** `optimize_route(locations, depot=DEPOT_LATLNG, seed=42, initial_routes=[original_order])`.

## 5. Limitations of the implemented algorithms
- ML training/evaluation uses simulated data only; no real-world accuracy claim.
- Priority labels are heuristic and threshold-based.
- Haversine distance ignores roads, traffic, and vehicle constraints.
- GA uses fixed parameters and simple mutation operators; no formal parameter tuning study was performed.
