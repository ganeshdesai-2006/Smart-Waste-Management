"""SIMULATED DATA analytics aggregation from SQLite for the Analytics page.

All readings, trends, forecasts and collection events are derived from the
clearly labelled ``bin_history`` simulated dataset and ML predictions. Nothing
here represents validated real-world sensor measurements or road travel.
"""

from collections import defaultdict
from datetime import datetime, timedelta

from database import (
    HISTORY_DATA_SOURCE,
    get_all_bins,
    get_history_bounds,
    get_history_window,
)
from optimization.fill_predictor import (
    COLLECTION_THRESHOLD,
    ODOR_ALERT_THRESHOLD,
    PREDICTION_DISCLAIMER,
    predict_fill_levels,
)

ANALYTICS_DISCLAIMER = (
    "SIMULATED DATA ONLY: all readings, historical trends, ML forecasts and "
    "collection events are generated from a simulated process in SQLite and "
    "have NOT been validated against real-world measurements."
)
VALID_DAYS = (1, 3, 7)
MAX_ACTIVITY_DAYS = 31


def _parse_ts(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return None


def _bucket_start(ts, bucket_minutes):
    if bucket_minutes >= 240:
        hour = (ts.hour // 4) * 4
        return ts.replace(hour=hour, minute=0, second=0, microsecond=0)
    return ts.replace(minute=0, second=0, microsecond=0)


def resolve_window(args, available_start, available_end):
    """Resolve date/day/bin filters against the available SQLite history."""
    raw_date = (args.get("date") or "").strip()
    requested_date = None
    if raw_date:
        try:
            requested_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            requested_date = None

    raw_days = (args.get("days") or "7").strip().lower()
    if raw_days == "all":
        days = "all"
    else:
        try:
            days = int(raw_days)
        except ValueError:
            days = 7
        if days not in VALID_DAYS:
            days = 7

    raw_bin = (args.get("bin_id") or "all").strip()
    bin_filter = None if raw_bin.lower() in ("", "all", "none") else raw_bin

    end_dt = _parse_ts(available_end)
    if requested_date is not None:
        start = requested_date.strftime("%Y-%m-%d 00:00:00")
        end = requested_date.strftime("%Y-%m-%d 23:59:59")
        label = "Date: " + requested_date.strftime("%Y-%m-%d")
    elif days == "all" or end_dt is None:
        start = None
        end = None
        label = "All available SIMULATED history"
    else:
        end = available_end
        start = (end_dt - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        label = "Last %d day%s (SIMULATED)" % (days, "" if days == 1 else "s")

    return {
        "start": start,
        "end": end,
        "days": str(days),
        "date": requested_date.strftime("%Y-%m-%d") if requested_date else "",
        "bin_id": bin_filter or "all",
        "label": label,
        "available_start": available_start,
        "available_end": available_end,
    }


def _build_history_trends(rows, bin_names, bin_id_filter):
    """Aggregate historical fill/odor averages into readable time buckets."""
    start_ts = _parse_ts(rows[0]["timestamp"]) if rows else None
    end_ts = _parse_ts(rows[-1]["timestamp"]) if rows else None
    span_hours = (end_ts - start_ts).total_seconds() / 3600.0 if (start_ts and end_ts) else 0
    bucket_minutes = 60 if span_hours <= 26 else 240

    buckets = defaultdict(lambda: {"fill": [], "odor": []})
    for row in rows:
        ts = _parse_ts(row["timestamp"])
        if ts is None:
            continue
        key = _bucket_start(ts, bucket_minutes)
        buckets[key]["fill"].append(int(row["fill_level"]))
        buckets[key]["odor"].append(int(row["odor_level"]))

    labels = []
    fill = []
    odor = []
    counts = []
    for key in sorted(buckets):
        vals = buckets[key]
        labels.append(key.strftime("%m-%d %H:%M"))
        fill.append(round(sum(vals["fill"]) / len(vals["fill"]), 1))
        odor.append(round(sum(vals["odor"]) / len(vals["odor"]), 1))
        counts.append(len(vals["fill"]))

    return {
        "labels": labels,
        "fill": fill,
        "odor": odor,
        "counts": counts,
        "granularity": "hourly" if bucket_minutes == 60 else "4-hourly",
        "bin_filter": bin_id_filter or "All bins (average)",
        "reading_count": len(rows),
        "bin_names": bin_names,
    }


def _build_collection_activity(rows, bin_id_to_name, start, end):
    """Count simulated collection resets and odor alerts from history.

    A SIMULATED collection event is a sharp fill drop (>= 35 percentage points)
    from a fairly full bin (>= 55%) down to a nearly empty level (<= 35%),
    matching the reset behaviour of ``simulate_next_reading``.
    """
    by_bin = defaultdict(list)
    for row in rows:
        by_bin[int(row["bin_id"])].append(row)

    events_by_day = defaultdict(int)
    odor_by_day = defaultdict(int)
    threshold_by_day = defaultdict(int)
    event_details = []

    for bin_id, points in by_bin.items():
        points.sort(key=lambda r: (r["timestamp"], r["id"]))
        for idx, row in enumerate(points):
            day = row["timestamp"][:10]
            fill = int(row["fill_level"])
            odor = int(row["odor_level"])
            if odor >= ODOR_ALERT_THRESHOLD:
                odor_by_day[day] += 1
            if fill >= COLLECTION_THRESHOLD:
                threshold_by_day[day] += 1
            if idx > 0:
                prev_fill = int(points[idx - 1]["fill_level"])
                if prev_fill - fill >= 35 and prev_fill >= 55 and fill <= 35:
                    events_by_day[day] += 1
                    event_details.append({
                        "bin_name": bin_id_to_name.get(bin_id, "Bin " + str(bin_id)),
                        "timestamp": row["timestamp"],
                        "from_fill": prev_fill,
                        "to_fill": fill,
                    })

    start_dt = _parse_ts(start) if start else None
    end_dt = _parse_ts(end) if end else None
    if not start_dt and rows:
        start_dt = _parse_ts(rows[0]["timestamp"])
    if not end_dt and rows:
        end_dt = _parse_ts(rows[-1]["timestamp"])

    labels = []
    if start_dt and end_dt:
        cur = start_dt.date()
        last = end_dt.date()
        while cur <= last and len(labels) <= MAX_ACTIVITY_DAYS:
            labels.append(cur.strftime("%Y-%m-%d"))
            cur += timedelta(days=1)
    for day in sorted(set(events_by_day) | set(odor_by_day) | set(threshold_by_day)):
        if day not in labels:
            labels.append(day)
    labels.sort()

    collections = [events_by_day.get(d, 0) for d in labels]
    odor_alerts = [odor_by_day.get(d, 0) for d in labels]
    threshold_readings = [threshold_by_day.get(d, 0) for d in labels]

    return {
        "labels": labels,
        "collections": collections,
        "odor_alerts": odor_alerts,
        "threshold_readings": threshold_readings,
        "total_collections": sum(collections),
        "total_odor_alerts": sum(odor_alerts),
        "total_threshold_readings": sum(threshold_readings),
        "recent_events": sorted(event_details, key=lambda e: e["timestamp"], reverse=True)[:10],
    }


def build_analytics_payload(args=None, predictions=None, prediction_meta=None,
                            include_history=True):
    """Return the full SIMULATED DATA analytics payload from SQLite."""
    args = args or {}
    bins = get_all_bins()
    bin_names = [b["bin_name"] for b in bins]
    bin_id_to_name = {int(b["id"]): b["bin_name"] for b in bins}
    name_to_id = {b["bin_name"]: int(b["id"]) for b in bins}

    if predictions is None or prediction_meta is None:
        predictions, prediction_meta = predict_fill_levels(bins)

    available_start, available_end, history_rows = get_history_bounds()
    filters = resolve_window(args, available_start, available_end)

    selected_bin_id = name_to_id.get(filters["bin_id"])
    if filters["bin_id"] != "all" and selected_bin_id is None:
        # Unknown bin filter: keep valid window but return no history rows.
        selected_bin_id = -1

    current_bins = []
    priority_counts = {"High": 0, "Medium": 0, "Low": 0}
    for b in bins:
        pred = predictions.get(b["bin_name"], {})
        priority = pred.get("priority", "Low")
        if priority in priority_counts:
            priority_counts[priority] += 1
        current_bins.append({
            "bin_name": b["bin_name"],
            "location": b["location"],
            "fill_level": int(b["fill_level"]),
            "odor_level": int(b["odor_level"]),
            "predicted_fill_1h": pred.get("predicted_fill_1h"),
            "predicted_fill_6h": pred.get("predicted_fill_6h"),
            "priority": priority,
            "priority_key": pred.get("priority_key", "low"),
            "prediction_method": pred.get("prediction_method", "heuristic_fallback"),
        })

    history_trend = {"labels": [], "fill": [], "odor": [], "counts": [],
                     "granularity": "hourly", "bin_filter": filters["bin_id"],
                     "reading_count": 0, "bin_names": bin_names}
    activity = {"labels": [], "collections": [], "odor_alerts": [],
                "threshold_readings": [], "total_collections": 0,
                "total_odor_alerts": 0, "total_threshold_readings": 0,
                "recent_events": []}

    if include_history and history_rows:
        rows = get_history_window(
            start=filters["start"], end=filters["end"], bin_id=selected_bin_id
        )
        history_trend = _build_history_trends(rows, bin_names, filters["bin_id"])
        activity = _build_collection_activity(
            rows, bin_id_to_name, filters["start"], filters["end"]
        )

    summary = {
        "total_bins": len(current_bins),
        "average_fill": round(
            sum(b["fill_level"] for b in current_bins) / len(current_bins), 1
        ) if current_bins else 0,
        "critical_bins": sum(1 for b in current_bins if b["fill_level"] >= COLLECTION_THRESHOLD),
        "high_priority_bins": priority_counts["High"],
        "total_collections": activity["total_collections"],
        "odor_alerts_now": sum(1 for b in current_bins if b["odor_level"] >= ODOR_ALERT_THRESHOLD),
        "priority_counts": priority_counts,
        "history_rows": history_rows,
        "window_readings": history_trend["reading_count"],
        "model_status": prediction_meta.get("model_status") if prediction_meta else "untrained",
        "model_error": prediction_meta.get("model_error") if prediction_meta else None,
        "validation_mae_1h": prediction_meta.get("validation_mae_1h") if prediction_meta else None,
        "validation_mae_6h": prediction_meta.get("validation_mae_6h") if prediction_meta else None,
    }

    return {
        "ok": True,
        "simulated": True,
        "data_source": HISTORY_DATA_SOURCE,
        "disclaimer": ANALYTICS_DISCLAIMER,
        "prediction_disclaimer": PREDICTION_DISCLAIMER,
        "threshold": COLLECTION_THRESHOLD,
        "odor_threshold": ODOR_ALERT_THRESHOLD,
        "filters": filters,
        "summary": summary,
        "current_bins": current_bins,
        "history_trend": history_trend,
        "collection_activity": activity,
        "prediction_meta": prediction_meta,
    }
