"""SIMULATED DATA fill-level forecasting and collection prioritization.

Trains scikit-learn regression models on the SQLite ``bin_history`` table
(which contains clearly labelled simulated readings) to estimate each waste
bin's approximate fill level 1 hour and 6 hours ahead.

IMPORTANT: All readings and predictions are SIMULATED DATA. The model has only
been evaluated on simulated trajectories and is NOT validated for real-world
accuracy. If scikit-learn is unavailable or training fails, a simple
heuristic fallback keeps the dashboard and API working.
"""

import bisect
import math
import random
from datetime import datetime

from database import (
    HISTORY_DATA_SOURCE,
    SIMULATED_FILL_RATES,
    get_bin_history,
    get_history_count,
)

HORIZONS = (1, 6)
RETRAIN_ROWS_THRESHOLD = 200
MIN_SAMPLES_PER_HORIZON = 60
COLLECTION_THRESHOLD = 80
ODOR_ALERT_THRESHOLD = 70
PREDICTION_DISCLAIMER = (
    "SIMULATED DATA ONLY: readings and forecasts are generated from a simulated "
    "process and have not been validated against real-world measurements."
)

try:
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.metrics import mean_absolute_error
    SKLEARN_AVAILABLE = True
    SKLEARN_IMPORT_ERROR = None
except Exception as exc:  # pragma: no cover - depends on environment
    RandomForestRegressor = None
    mean_absolute_error = None
    SKLEARN_AVAILABLE = False
    SKLEARN_IMPORT_ERROR = str(exc)


_model_state = {
    "models": {},
    "trained_at": None,
    "trained_history_count": 0,
    "latest_timestamp": None,
    "history_rows": 0,
    "validation_mae": {},
    "status": "untrained",
    "error": None,
    "model_name": "RandomForestRegressor (scikit-learn, SIMULATED DATA)" if SKLEARN_AVAILABLE else "heuristic_fallback",
}


def _parse_timestamp(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").timestamp()
    except (TypeError, ValueError):
        return None


def _features(bin_id, fill, odor, epoch_seconds):
    dt = datetime.fromtimestamp(epoch_seconds)
    hour_angle = 2.0 * math.pi * dt.hour / 24.0
    return [
        float(bin_id),
        float(fill),
        float(odor),
        math.sin(hour_angle),
        math.cos(hour_angle),
    ]


def _build_training_samples(rows):
    """Pair each history point with the nearest later reading at +1h and +6h."""
    by_bin = {}
    for row in rows:
        try:
            ts = _parse_timestamp(row["timestamp"])
            fill = int(row["fill_level"])
            odor = int(row["odor_level"])
            bin_id = int(row["bin_id"])
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if ts is None or not (0 <= fill <= 100) or not (0 <= odor <= 100):
            continue
        by_bin.setdefault(bin_id, []).append((ts, fill, odor, row["timestamp"]))

    datasets = {h: {"X": [], "y": []} for h in HORIZONS}
    for bin_id, points in by_bin.items():
        points.sort(key=lambda item: item[0])
        times = [p[0] for p in points]
        for idx, (ts, fill, odor, _) in enumerate(points):
            X = _features(bin_id, fill, odor, ts)
            for horizon in HORIZONS:
                target_ts = ts + horizon * 3600.0
                tolerance = 1200.0 if horizon == 1 else 1800.0
                pos = bisect.bisect_left(times, target_ts)
                candidates = [p for p in (pos - 1, pos) if 0 <= p < len(points)]
                if not candidates:
                    continue
                match = min(candidates, key=lambda p: abs(times[p] - target_ts))
                if abs(times[match] - target_ts) > tolerance or match <= idx:
                    continue
                future_fill = points[match][1]
                datasets[horizon]["X"].append(X)
                datasets[horizon]["y"].append(future_fill - fill)

    return datasets


def train_models(force=False):
    """Train/evaluate the simulated-data models if new history is available.

    Returns a metadata dictionary describing the current model state. Never
    raises: errors are recorded and the caller falls back to heuristics.
    """
    try:
        history_count = get_history_count()
    except Exception as exc:
        _model_state["status"] = "heuristic_fallback"
        _model_state["error"] = "History unavailable: " + str(exc)
        return get_prediction_metadata()

    if history_count == 0:
        _model_state["models"] = {}
        _model_state["status"] = "heuristic_fallback"
        _model_state["error"] = "No historical readings available; using heuristic fallback."
        return get_prediction_metadata()

    rows = get_bin_history() if (force or not _model_state["models"] or
                                 history_count - _model_state["trained_history_count"] >= RETRAIN_ROWS_THRESHOLD) else []
    latest_timestamp = rows[-1]["timestamp"] if rows else _model_state["latest_timestamp"]
    _model_state["history_rows"] = history_count

    if not force and _model_state["models"] and (history_count - _model_state["trained_history_count"] < RETRAIN_ROWS_THRESHOLD):
        _model_state["status"] = "ml_model" if SKLEARN_AVAILABLE else "heuristic_fallback"
        return get_prediction_metadata()

    if not SKLEARN_AVAILABLE:
        _model_state["status"] = "heuristic_fallback"
        _model_state["error"] = "scikit-learn unavailable: " + str(SKLEARN_IMPORT_ERROR)
        return get_prediction_metadata()

    try:
        datasets = _build_training_samples(rows)
        if any(len(datasets[h]["y"]) < MIN_SAMPLES_PER_HORIZON for h in HORIZONS):
            raise ValueError("insufficient paired historical samples for training")

        trained = {}
        mae_scores = {}
        for horizon in HORIZONS:
            X = datasets[horizon]["X"]
            y = datasets[horizon]["y"]
            split = max(1, int(len(X) * 0.9))
            model = RandomForestRegressor(
                n_estimators=40,
                max_depth=8,
                min_samples_leaf=3,
                random_state=42 + horizon,
                n_jobs=1,
            )
            model.fit(X[:split], y[:split])
            predictions = model.predict(X[split:])
            mae_scores["1h" if horizon == 1 else "6h"] = round(
                float(mean_absolute_error(y[split:], predictions)), 2
            )
            trained[horizon] = model

        _model_state["models"] = trained
        _model_state["trained_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        _model_state["trained_history_count"] = history_count
        _model_state["latest_timestamp"] = latest_timestamp
        _model_state["validation_mae"] = mae_scores
        _model_state["status"] = "ml_model"
        _model_state["error"] = None
    except Exception as exc:
        _model_state["status"] = "heuristic_fallback" if not _model_state["models"] else "ml_model_stale"
        _model_state["error"] = "Model training failed: " + str(exc)

    return get_prediction_metadata()


def get_prediction_metadata():
    return {
        "simulated": True,
        "data_source": HISTORY_DATA_SOURCE,
        "model_name": _model_state["model_name"],
        "model_status": _model_state["status"],
        "trained_at": _model_state["trained_at"],
        "history_rows": _model_state["history_rows"],
        "validation_mae_1h": _model_state["validation_mae"].get("1h"),
        "validation_mae_6h": _model_state["validation_mae"].get("6h"),
        "validation_note": "MAE computed on held-out SIMULATED DATA only; not real-world accuracy.",
        "model_error": _model_state["error"],
        "disclaimer": PREDICTION_DISCLAIMER,
        "horizons_hours": list(HORIZONS),
    }


def _heuristic_delta(bin_id, fill, odor, horizon_hours):
    rate = SIMULATED_FILL_RATES.get(bin_id, 5.0)
    odor_factor = 1.0 + max(0.0, odor - 60) / 200.0
    # Saturation near full: a simulated collection reset is likely.
    if fill >= 90 and horizon_hours >= 6:
        return -(fill - random.uniform(8, 16))
    saturation = max(0.15, 1.0 - (fill / 115.0))
    return rate * horizon_hours * saturation * odor_factor


def assign_priority(current_fill, predicted_1h, predicted_6h, odor_level,
                    threshold=COLLECTION_THRESHOLD, odor_threshold=ODOR_ALERT_THRESHOLD):
    """Assign High/Medium/Low collection priority using current, forecast and urgency."""
    fill = float(current_fill)
    p1 = float(predicted_1h)
    p6 = float(predicted_6h)
    odor = float(odor_level)

    score = 0.45 * fill + 0.35 * p1 + 0.20 * p6
    reasons = []
    if fill >= threshold:
        score += 15.0
        reasons.append("Current fill >= %d%%" % threshold)
    if p1 >= threshold:
        score += 10.0
        reasons.append("Predicted +1h >= %d%%" % threshold)
    if p6 >= threshold and p1 < threshold:
        reasons.append("Predicted +6h >= %d%%" % threshold)
    if odor >= odor_threshold:
        score += 8.0
        reasons.append("SIMULATED odor alert (>= %d)" % odor_threshold)
    if p1 > fill + 5:
        reasons.append("Rising fill trend")

    if fill >= threshold or p1 >= threshold or score >= 80.0:
        priority, key = "High", "high"
    elif p6 >= 65.0 or score >= 58.0 or odor >= odor_threshold:
        priority, key = "Medium", "medium"
    else:
        priority, key = "Low", "low"

    return {
        "priority": priority,
        "priority_key": key,
        "priority_score": round(score, 1),
        "priority_reasons": reasons,
    }


def select_collection_bins(bins, predictions, threshold=COLLECTION_THRESHOLD):
    """Select bins for collection using current fill, forecasts and priority.

    A bin is selected when its current fill or either simulated forecast
    (+1h / +6h) reaches ``threshold`` (80%), or when it has High simulated
    priority. Returns (selected_bin_names, selection_details).
    """
    selected = []
    details = {}
    for row in bins:
        try:
            name = str(row["bin_name"])
            current = int(row["fill_level"])
        except (KeyError, TypeError, ValueError):
            continue
        pred = predictions.get(name, {}) or {}
        p1 = pred.get("predicted_fill_1h")
        p6 = pred.get("predicted_fill_6h")
        priority = pred.get("priority", "Low")
        priority_score = float(pred.get("priority_score", current))

        reasons = []
        if current >= threshold:
            reasons.append("Current fill >= %d%%" % threshold)
        if p1 is not None and int(p1) >= threshold:
            reasons.append("Predicted +1h >= %d%%" % threshold)
        if p6 is not None and int(p6) >= threshold:
            reasons.append("Predicted +6h >= %d%%" % threshold)
        if priority == "High" and not reasons:
            reasons.append("High SIMULATED priority")
        if not reasons:
            continue

        selected.append(name)
        details[name] = {
            "bin_name": name,
            "current_fill": current,
            "predicted_fill_1h": p1,
            "predicted_fill_6h": p6,
            "priority": priority,
            "priority_score": priority_score,
            "selection_reasons": reasons,
        }
    return selected, details


def predict_fill_levels(bins, retrain=False):
    """Return predicted fill levels (1h, 6h) and priority for each bin.

    ``bins`` may be SQLite rows or dicts with id/bin_name/fill_level/odor_level.
    Always returns a complete result for every input bin, even on model errors.
    """
    meta = train_models(force=retrain)
    models = _model_state["models"]
    now_epoch = datetime.utcnow().timestamp()
    results = {}

    for bin_row in bins:
        try:
            bin_id = int(bin_row["id"])
            bin_name = str(bin_row["bin_name"])
            fill = float(bin_row["fill_level"])
            odor = float(bin_row["odor_level"])
        except (KeyError, TypeError, ValueError):
            continue

        method = "ml_model" if (1 in models and 6 in models) else "heuristic_fallback"
        try:
            X_now = [_features(bin_id, fill, odor, now_epoch)]
            if method == "ml_model":
                d1 = float(models[1].predict(X_now)[0])
                d6 = float(models[6].predict(X_now)[0])
            else:
                d1 = _heuristic_delta(bin_row["bin_name"], fill, odor, 1)
                d6 = _heuristic_delta(bin_row["bin_name"], fill, odor, 6)
            p1 = max(0.0, min(100.0, fill + d1))
            p6 = max(0.0, min(100.0, fill + d6))
        except Exception as exc:
            method = "heuristic_fallback"
            _model_state["error"] = "Prediction failed: " + str(exc)
            p1 = max(0.0, min(100.0, fill + _heuristic_delta(bin_row["bin_name"], fill, odor, 1)))
            p6 = max(0.0, min(100.0, fill + _heuristic_delta(bin_row["bin_name"], fill, odor, 6)))

        p1_int = int(round(p1))
        p6_int = int(round(p6))
        priority_info = assign_priority(fill, p1_int, p6_int, odor)
        results[bin_name] = {
            "bin_name": bin_name,
            "current_fill": int(round(fill)),
            "predicted_fill_1h": p1_int,
            "predicted_fill_6h": p6_int,
            "prediction_method": method,
            "simulated": True,
            **priority_info,
        }

    return results, meta
