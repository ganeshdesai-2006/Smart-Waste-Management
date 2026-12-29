import sqlite3
from datetime import datetime

from flask import Flask, Response, jsonify, render_template, redirect, request, url_for
from database import (
    BIN_MARKERS,
    CAMPUS_BOUNDS,
    CAMPUS_CENTER,
    DEPOT_MARKER,
    SIMULATED_BIN_COORDINATES,
    create_database,
    export_collection_history_csv,
    get_all_bins,
    get_collection_history,
    get_collection_stats,
    mark_bin_collected,
    update_sensor_readings,
)
from optimization.route_optimizer import (
    calculate_route_distance,
    haversine_meters,
    optimize_route,
    order_by_priority,
)
from optimization.fill_predictor import (
    get_prediction_metadata,
    predict_fill_levels,
    select_collection_bins,
    train_models,
)
from analytics_data import build_analytics_payload

# Create Flask application first
app = Flask(__name__)

# Initialize database
create_database()

# Thresholds for scheduling garbage collection and odor warnings
COLLECTION_THRESHOLD = 80
ODOR_ALERT_THRESHOLD = 70

# Collection depot (fixed provisional campus coordinate).
DEPOT_NAME = DEPOT_MARKER["location"]
DEPOT_LATLNG = (DEPOT_MARKER["latitude"], DEPOT_MARKER["longitude"])

# Legacy name kept for template compatibility.
SIMULATED_LOCATIONS = SIMULATED_BIN_COORDINATES


DISTANCE_NOTE = (
    "SIMULATED ESTIMATE: straight-line (Haversine) distances between fixed "
    "provisional campus coordinates; NOT actual road distances."
)


def _attach_predictions(bins, predictions):
    """Add simulated forecast and priority fields to bin dictionaries in place."""
    for bin_data in bins:
        pred = predictions.get(bin_data["bin_name"], {})
        bin_data["predicted_fill_1h"] = pred.get("predicted_fill_1h")
        bin_data["predicted_fill_6h"] = pred.get("predicted_fill_6h")
        bin_data["priority"] = pred.get("priority", "Low")
        bin_data["priority_key"] = pred.get("priority_key", "low")
        bin_data["priority_score"] = pred.get("priority_score")
        bin_data["prediction_method"] = pred.get("prediction_method", "heuristic_fallback")
    return bins


def _priority_counts(predictions):
    counts = {"High": 0, "Medium": 0, "Low": 0}
    for pred in predictions.values():
        label = pred.get("priority")
        if label in counts:
            counts[label] += 1
    return counts


def _build_nav_alerts(bins):
    """Build notification and sidebar-badge data from current readings."""
    alert_bins = []
    collection_count = 0

    for bin in bins:
        is_full = bin["fill_level"] >= COLLECTION_THRESHOLD
        is_odor = bin["odor_level"] >= ODOR_ALERT_THRESHOLD
        if is_full:
            collection_count += 1
        if is_full or is_odor:
            alert_bins.append({
                "bin_name": bin["bin_name"],
                "location": bin["location"],
                "fill_level": bin["fill_level"],
                "odor_level": bin["odor_level"],
                "is_full": is_full,
                "is_odor": is_odor,
            })

    return alert_bins, collection_count


@app.context_processor
def inject_navigation_context():
    alert_bins, collection_count = _build_nav_alerts(get_all_bins())

    return {
        "nav_alert_bins": alert_bins,
        "nav_alert_count": len(alert_bins),
        "nav_collection_count": collection_count,
        "nav_threshold": COLLECTION_THRESHOLD,
        "nav_odor_threshold": ODOR_ALERT_THRESHOLD,
    }


def _build_collection_plan(bins, predictions):
    """Select bins by intelligent priority, then optimize the GA visiting order.

    All distances are consistent Haversine straight-line estimates in meters
    between fixed provisional campus coordinates (starting/ending at depot).
    """
    selected_names, selection_details = select_collection_bins(
        bins, predictions, threshold=COLLECTION_THRESHOLD
    )
    bin_map = {b["bin_name"]: b for b in bins}

    locations = {}
    unmapped_bins = []
    for name in selected_names:
        row = bin_map.get(name)
        lat = row["latitude"] if row else None
        lng = row["longitude"] if row else None
        if lat is not None and lng is not None:
            locations[name] = (float(lat), float(lng))
        else:
            unmapped_bins.append(name)

    scores = {name: info["priority_score"] for name, info in selection_details.items()}
    original_order = order_by_priority(list(locations.keys()), scores)
    original_distance = calculate_route_distance(original_order, locations, DEPOT_LATLNG)

    route, optimized_distance = optimize_route(
        locations, depot=DEPOT_LATLNG, seed=42, initial_routes=[original_order]
    )

    route_details = []
    current_point = DEPOT_LATLNG
    total_distance = 0.0
    for step, bin_name in enumerate(route, start=1):
        coords = locations[bin_name]
        leg_distance = haversine_meters(current_point, coords)
        total_distance += leg_distance
        row = bin_map[bin_name]
        detail = selection_details.get(bin_name, {})
        route_details.append({
            "step": step,
            "bin_name": bin_name,
            "location": row["location"],
            "fill_level": row["fill_level"],
            "odor_level": row["odor_level"],
            "predicted_fill_1h": detail.get("predicted_fill_1h"),
            "predicted_fill_6h": detail.get("predicted_fill_6h"),
            "priority": detail.get("priority", "Low"),
            "selection_reasons": detail.get("selection_reasons", []),
            "coordinates": (round(coords[0], 6), round(coords[1], 6)),
            "leg_distance": round(leg_distance, 1),
        })
        current_point = coords

    return_distance = haversine_meters(current_point, DEPOT_LATLNG)
    total_distance += return_distance

    def route_points_for(order):
        if not order:
            return []
        pts = [[DEPOT_LATLNG[0], DEPOT_LATLNG[1]]]
        for name in order:
            pt = locations[name]
            pts.append([pt[0], pt[1]])
        pts.append([DEPOT_LATLNG[0], DEPOT_LATLNG[1]])
        return pts

    optimized_distance_rounded = round(optimized_distance, 1)
    original_distance_rounded = round(original_distance, 1)
    savings_m = round(original_distance_rounded - optimized_distance_rounded, 1)
    savings_pct = (
        round(100.0 * savings_m / original_distance_rounded, 1)
        if original_distance_rounded > 0 else 0.0
    )

    selected_bins = []
    for name in original_order:
        row = bin_map[name]
        info = selection_details.get(name, {})
        selected_bins.append({
            "bin_name": name,
            "location": row["location"],
            "fill_level": row["fill_level"],
            "odor_level": row["odor_level"],
            "predicted_fill_1h": info.get("predicted_fill_1h"),
            "predicted_fill_6h": info.get("predicted_fill_6h"),
            "priority": info.get("priority", "Low"),
            "selection_reasons": info.get("selection_reasons", []),
            "coordinates": [locations[name][0], locations[name][1]],
        })

    return {
        "selected_bins": selected_bins,
        "route_order": route,
        "route_details": route_details,
        "route_points": route_points_for(route),
        "route_distance": optimized_distance_rounded,
        "return_distance": round(return_distance, 1),
        "original_order": original_order,
        "original_route_points": route_points_for(original_order),
        "original_distance": original_distance_rounded,
        "savings_m": savings_m,
        "savings_pct": savings_pct,
        "unmapped_bins": unmapped_bins,
        "distance_note": DISTANCE_NOTE,
        "depot_name": DEPOT_NAME,
        "depot_latlng": [DEPOT_LATLNG[0], DEPOT_LATLNG[1]],
        "total_bins": len(route),
    }


@app.route("/optimize-route")
def optimize_collection_route():
    bins = get_all_bins()
    predictions, _ = predict_fill_levels(bins)
    plan = _build_collection_plan(bins, predictions)

    return render_template(
        "route.html",
        route=plan["route_order"],
        route_details=plan["route_details"],
        distance=plan["route_distance"],
        return_distance=plan["return_distance"],
        total_bins=plan["total_bins"],
        depot_name=DEPOT_NAME,
        depot=DEPOT_LATLNG,
        threshold=COLLECTION_THRESHOLD,
        unmapped_bins=plan["unmapped_bins"],
        selected_bins=plan["selected_bins"],
        original_order=plan["original_order"],
        original_distance=plan["original_distance"],
        savings_m=plan["savings_m"],
        savings_pct=plan["savings_pct"],
        distance_note=plan["distance_note"],
        route_points=plan["route_points"],
        original_route_points=plan["original_route_points"],
    )


@app.route("/")
def home():

    bins = get_all_bins()

    total_bins = len(bins)

    if total_bins > 0:
        average_fill = round(
            sum(bin["fill_level"] for bin in bins) / total_bins
        )
    else:
        average_fill = 0

    collection_needed = sum(
        1 for bin in bins if bin["fill_level"] >= COLLECTION_THRESHOLD
    )

    odor_alerts = sum(
        1 for bin in bins if bin["odor_level"] >= ODOR_ALERT_THRESHOLD
    )

    predictions, prediction_meta = predict_fill_levels(bins)
    priority_counts = _priority_counts(predictions)

    return render_template(
        "index.html",
        bins=bins,
        total_bins=total_bins,
        average_fill=average_fill,
        collection_needed=collection_needed,
        odor_alerts=odor_alerts,
        predictions=predictions,
        prediction_meta=prediction_meta,
        priority_counts=priority_counts,
    )


def _build_map_payload():
    bins = get_all_bins()
    predictions, prediction_meta = predict_fill_levels(bins)
    plan = _build_collection_plan(bins, predictions)

    map_bins = []
    unmapped_bins = []
    normal_count = 0
    warning_count = 0
    critical_count = 0

    label_lookup = {m["bin_name"]: m["marker_label"] for m in BIN_MARKERS}
    note_lookup = {m["bin_name"]: m.get("coord_note", "") for m in BIN_MARKERS}

    for bin in bins:
        bin_name = bin["bin_name"]
        fill = bin["fill_level"]

        if fill < 50:
            status = "Normal"
            status_key = "normal"
            normal_count += 1
        elif fill < COLLECTION_THRESHOLD:
            status = "Warning"
            status_key = "warning"
            warning_count += 1
        else:
            status = "Critical"
            status_key = "critical"
            critical_count += 1

        lat = bin["latitude"]
        lng = bin["longitude"]
        if lat is not None and lng is not None:
            map_bins.append({
                "bin_name": bin_name,
                "marker_label": label_lookup.get(bin_name, bin_name.replace("Bin ", "")),
                "location": bin["location"],
                "fill_level": fill,
                "odor_level": bin["odor_level"],
                "status": status,
                "status_key": status_key,
                "collection_required": fill >= COLLECTION_THRESHOLD,
                "lat": float(lat),
                "lng": float(lng),
                "coord_note": note_lookup.get(bin_name, "Provisional (simulated)"),
            })
        else:
            unmapped_bins.append(bin_name)

    order_index = {m["bin_name"]: i for i, m in enumerate(BIN_MARKERS)}
    map_bins.sort(key=lambda b: order_index.get(b["bin_name"], 999))

    return {
        "map_bins": map_bins,
        "selected_locations_count": len(plan["selected_bins"]),
        "unmapped_bins": plan["unmapped_bins"] + unmapped_bins,
        "route_order": plan["route_order"],
        "route_points": plan["route_points"],
        "route_distance": plan["route_distance"],
        "return_distance": plan["return_distance"],
        "selected_bins": plan["selected_bins"],
        "original_order": plan["original_order"],
        "original_route_points": plan["original_route_points"],
        "original_distance": plan["original_distance"],
        "savings_m": plan["savings_m"],
        "savings_pct": plan["savings_pct"],
        "distance_note": plan["distance_note"],
        "predictions": predictions,
        "prediction_meta": prediction_meta,
        "normal_count": normal_count,
        "warning_count": warning_count,
        "critical_count": critical_count,
        "total_bins": len(map_bins),
    }


@app.route("/map")
def bin_map():
    data = _build_map_payload()
    return render_template(
        "map.html",
        map_bins=data["map_bins"],
        depot_name=DEPOT_NAME,
        depot_latlng=[DEPOT_LATLNG[0], DEPOT_LATLNG[1]],
        depot_marker=DEPOT_MARKER,
        campus_center=list(CAMPUS_CENTER),
        campus_bounds=CAMPUS_BOUNDS,
        route_order=data["route_order"],
        route_points=data["route_points"],
        route_distance=data["route_distance"],
        original_route_points=data["original_route_points"],
        original_order=data["original_order"],
        original_distance=data["original_distance"],
        savings_m=data["savings_m"],
        savings_pct=data["savings_pct"],
        distance_note=data["distance_note"],
        selected_bins=data["selected_bins"],
        threshold=COLLECTION_THRESHOLD,
        odor_threshold=ODOR_ALERT_THRESHOLD,
        normal_count=data["normal_count"],
        warning_count=data["warning_count"],
        critical_count=data["critical_count"],
        total_bins=data["total_bins"],
        unmapped_bins=data["unmapped_bins"],
        prediction_meta=get_prediction_metadata(),
    )


@app.route("/api/map-data")
def api_map_data():
    data = _build_map_payload()
    return jsonify({
        "simulated": True,
        "data_source": "SIMULATED DATA",
        "depot_name": DEPOT_NAME,
        "depot_latlng": [DEPOT_LATLNG[0], DEPOT_LATLNG[1]],
        "depot_note": DEPOT_MARKER.get("coord_note", "Provisional (simulated)"),
        "campus_center": list(CAMPUS_CENTER),
        "campus_bounds": CAMPUS_BOUNDS,
        "odor_threshold": ODOR_ALERT_THRESHOLD,
        "threshold": COLLECTION_THRESHOLD,
        "route_points": data["route_points"],
        "route_order": data["route_order"],
        "route_distance": data["route_distance"],
        "original_order": data["original_order"],
        "original_route_points": data["original_route_points"],
        "original_distance": data["original_distance"],
        "savings_m": data["savings_m"],
        "savings_pct": data["savings_pct"],
        "distance_note": data["distance_note"],
        "selected_bins": data["selected_bins"],
        "predictions": data["predictions"],
        "prediction_meta": data["prediction_meta"],
        "bins": _attach_predictions(data["map_bins"], data["predictions"]),
        "normal_count": data["normal_count"],
        "warning_count": data["warning_count"],
        "critical_count": data["critical_count"],
        "total_bins": data["total_bins"],
        "unmapped_bins": data["unmapped_bins"],
    })


@app.route("/api/live-data", methods=["POST"])
def api_live_data():
    """Generate a new SIMULATED DATA tick and return dashboard + map payloads.

    Uses the existing SQLite update function and map payload builder so that
    dashboard cards, table, map markers and optimized route stay in sync.
    Coordinates are never modified by simulated reading updates.
    """
    update_sensor_readings()
    data = _build_map_payload()
    predictions = data["predictions"]
    prediction_meta = data["prediction_meta"]

    bins = _attach_predictions(data["map_bins"], predictions)
    total_bins = len(bins)
    average_fill = round(sum(b["fill_level"] for b in bins) / total_bins) if total_bins else 0
    collection_needed = sum(1 for b in bins if b["fill_level"] >= COLLECTION_THRESHOLD)
    odor_alerts = sum(1 for b in bins if b["odor_level"] >= ODOR_ALERT_THRESHOLD)
    alert_bins, collection_count = _build_nav_alerts(bins)

    return jsonify({
        "ok": True,
        "simulated": True,
        "data_source": "SIMULATED DATA",
        "interval_seconds": 15,
        "message": "SIMULATED DATA: readings and ML predictions refreshed.",
        "predictions": list(predictions.values()),
        "prediction_meta": prediction_meta,
        "priority_counts": _priority_counts(predictions),
        "bins": bins,
        "total_bins": total_bins,
        "average_fill": average_fill,
        "collection_needed": collection_needed,
        "odor_alerts": odor_alerts,
        "normal_count": data["normal_count"],
        "warning_count": data["warning_count"],
        "critical_count": data["critical_count"],
        "threshold": COLLECTION_THRESHOLD,
        "odor_threshold": ODOR_ALERT_THRESHOLD,
        "depot_name": DEPOT_NAME,
        "depot_latlng": [DEPOT_LATLNG[0], DEPOT_LATLNG[1]],
        "depot_note": DEPOT_MARKER.get("coord_note", "Provisional (simulated)"),
        "campus_center": list(CAMPUS_CENTER),
        "campus_bounds": CAMPUS_BOUNDS,
        "route_order": data["route_order"],
        "route_points": data["route_points"],
        "route_distance": data["route_distance"],
        "original_order": data["original_order"],
        "original_route_points": data["original_route_points"],
        "original_distance": data["original_distance"],
        "savings_m": data["savings_m"],
        "savings_pct": data["savings_pct"],
        "distance_note": data["distance_note"],
        "selected_bins": data["selected_bins"],
        "unmapped_bins": data["unmapped_bins"],
        "nav_alert_bins": alert_bins,
        "nav_alert_count": len(alert_bins),
        "nav_collection_count": collection_count,
    })


@app.route("/api/predictions")
def api_predictions():
    """Return SIMULATED DATA 1h/6h fill predictions and collection priorities."""
    retrain = request.args.get("retrain") in ("1", "true", "yes")
    if retrain:
        train_models(force=True)
    bins = get_all_bins()
    predictions, meta = predict_fill_levels(bins)
    return jsonify({
        "ok": True,
        "simulated": True,
        "data_source": "SIMULATED DATA",
        "predictions": list(predictions.values()),
        "priority_counts": _priority_counts(predictions),
        "threshold": COLLECTION_THRESHOLD,
        "odor_threshold": ODOR_ALERT_THRESHOLD,
        "prediction_meta": meta,
        "disclaimer": meta["disclaimer"],
    })


@app.route("/api/optimize-route")
def api_optimize_route():
    """Return the intelligent-priority GA route and baseline comparison (SIMULATED DATA)."""
    data = _build_map_payload()
    return jsonify({
        "simulated": True,
        "data_source": "SIMULATED DATA",
        "route_order": data["route_order"],
        "route_points": data["route_points"],
        "route_distance": data["route_distance"],
        "return_distance": data["return_distance"],
        "original_order": data["original_order"],
        "original_route_points": data["original_route_points"],
        "original_distance": data["original_distance"],
        "savings_m": data["savings_m"],
        "savings_pct": data["savings_pct"],
        "distance_note": data["distance_note"],
        "selected_bins": data["selected_bins"],
        "total_selected": len(data["route_order"]),
        "threshold": COLLECTION_THRESHOLD,
        "depot_name": DEPOT_NAME,
        "depot_latlng": [DEPOT_LATLNG[0], DEPOT_LATLNG[1]],
    })


@app.route("/analytics")
def analytics():
    """Analytics page with Chart.js charts fed by SQLite API endpoints."""
    payload = build_analytics_payload(request.args)
    return render_template(
        "analytics.html",
        analytics=payload,
        summary=payload["summary"],
        filters=payload["filters"],
    )


@app.route("/api/analytics")
def api_analytics():
    """Full SIMULATED DATA analytics payload (summary, trends, forecasts, activity)."""
    return jsonify(build_analytics_payload(request.args))


@app.route("/api/analytics/summary")
def api_analytics_summary():
    """Lightweight summary + current bin/priority snapshot (SIMULATED DATA)."""
    payload = build_analytics_payload(request.args)
    return jsonify({
        "ok": True,
        "simulated": payload["simulated"],
        "data_source": payload["data_source"],
        "disclaimer": payload["disclaimer"],
        "filters": payload["filters"],
        "summary": payload["summary"],
        "current_bins": payload["current_bins"],
        "prediction_meta": payload["prediction_meta"],
    })


@app.route("/api/analytics/history")
def api_analytics_history():
    """Historical fill/odor trends and collection activity (SIMULATED DATA)."""
    payload = build_analytics_payload(request.args)
    return jsonify({
        "ok": True,
        "simulated": payload["simulated"],
        "data_source": payload["data_source"],
        "disclaimer": payload["disclaimer"],
        "filters": payload["filters"],
        "history_trend": payload["history_trend"],
        "collection_activity": payload["collection_activity"],
        "summary": payload["summary"],
    })


COLLECTION_PAGE_SIZE = 10
COLLECTION_DISCLAIMER = (
    "SIMULATED DATA ONLY: collection records are created ONLY when a user explicitly "
    "clicks 'Mark as Collected'. No hardware or automated crew events are recorded. "
    "Reset fill/odor levels and any attached route distances are simulated estimates."
)


def _collection_filters_from_args(args):
    """Extract whitelisted collection-history filter/sort/page options."""
    raw_per_page = (args.get("per_page") or "").strip()
    try:
        per_page = int(raw_per_page) if raw_per_page else COLLECTION_PAGE_SIZE
    except ValueError:
        per_page = COLLECTION_PAGE_SIZE
    return {
        "search": (args.get("search") or "").strip()[:100],
        "bin_name": (args.get("bin_name") or "all").strip()[:80],
        "date_from": (args.get("date_from") or "").strip()[:10],
        "date_to": (args.get("date_to") or "").strip()[:10],
        "sort_by": (args.get("sort_by") or "collected_at").strip()[:40],
        "sort_dir": (args.get("sort_dir") or "desc").strip()[:4].lower(),
        "page": (args.get("page") or "1").strip(),
        "per_page": per_page,
    }


def _collection_payload(args):
    filters = _collection_filters_from_args(args)
    records, total = get_collection_history(filters)
    stats = get_collection_stats(filters)
    try:
        page = max(1, int(filters["page"]))
    except (TypeError, ValueError):
        page = 1
    per_page = max(1, min(100, filters["per_page"]))
    total_pages = max(1, (total + per_page - 1) // per_page)
    if page > total_pages:
        page = total_pages
        filters["page"] = str(page)
        records, _ = get_collection_history(filters)
    return {
        "ok": True,
        "simulated": True,
        "data_source": "SIMULATED DATA",
        "disclaimer": COLLECTION_DISCLAIMER,
        "filters": filters,
        "current_bins": [
            {
                "id": b["id"],
                "bin_name": b["bin_name"],
                "location": b["location"],
                "fill_level": b["fill_level"],
                "odor_level": b["odor_level"],
            }
            for b in get_all_bins()
        ],
        "records": records,
        "total_matching": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
        "stats": stats,
        "distance_note": DISTANCE_NOTE,
    }


def _resolve_route_context(bin_name):
    """Optionally attach the current simulated optimized route context."""
    try:
        bins = get_all_bins()
        predictions, _ = predict_fill_levels(bins)
        plan = _build_collection_plan(bins, predictions)
    except Exception:
        return None, None, None
    if bin_name not in plan["route_order"]:
        return None, None, None
    route_id = "SIM-GA-" + datetime.utcnow().strftime("%Y%m%d-%H%M")
    route_details = "Depot -> " + " -> ".join(plan["route_order"]) + " -> Depot"
    return route_id, route_details, plan["route_distance"]


def _perform_mark_collected(data):
    """Validate input, optionally attach route context and record one collection."""
    bin_id = data.get("bin_id")
    bin_name = data.get("bin_name")
    if not bin_id and bin_name:
        match = next((b for b in get_all_bins() if b["bin_name"] == bin_name), None)
        if match is not None:
            bin_id = match["id"]
    if not bin_id:
        raise ValueError("A bin must be selected.")

    attach_route = str(data.get("attach_route") or "").lower() in ("1", "true", "yes", "on")
    route_id = data.get("route_id")
    route_details = data.get("route_details")
    estimated_route_distance = data.get("estimated_route_distance")

    if attach_route:
        target_name = next((b["bin_name"] for b in get_all_bins()
                            if str(b["id"]) == str(bin_id)), None)
        auto_id, auto_details, auto_dist = _resolve_route_context(target_name)
        route_id = route_id or auto_id
        route_details = route_details or auto_details
        estimated_route_distance = estimated_route_distance if estimated_route_distance not in (None, "") else auto_dist

    record = mark_bin_collected(
        bin_id=bin_id,
        route_id=route_id,
        route_details=route_details,
        estimated_route_distance=estimated_route_distance,
    )
    return record


def _empty_collection_payload(filters):
    """Fallback payload used if SQLite is temporarily unavailable."""
    return {
        "ok": True,
        "simulated": True,
        "data_source": "SIMULATED DATA",
        "disclaimer": COLLECTION_DISCLAIMER,
        "filters": filters,
        "current_bins": [],
        "records": [],
        "total_matching": 0,
        "page": 1,
        "per_page": filters["per_page"],
        "total_pages": 1,
        "stats": {
            "total_collections": 0, "collections_today": 0, "total_fill_collected": 0,
            "avg_fill_at_collection": 0, "avg_odor_at_collection": 0,
            "distinct_bins": 0, "latest_collection": None, "records_with_route": 0,
            "total_estimated_distance": 0,
        },
        "distance_note": DISTANCE_NOTE,
    }


@app.route("/collection-history")
def collection_history():
    """Collection History & Report Management page (SIMULATED DATA)."""
    filters = _collection_filters_from_args(request.args)
    db_error = ""
    try:
        payload = _collection_payload(request.args)
    except sqlite3.Error as exc:
        payload = _empty_collection_payload(filters)
        db_error = "Database error: " + str(exc)
    try:
        bin_options = [b["bin_name"] for b in get_all_bins()]
    except sqlite3.Error:
        bin_options = []
    marked = request.args.get("marked", "").strip()
    return render_template(
        "collection_history.html",
        payload=payload,
        stats=payload["stats"],
        filters=payload["filters"],
        bin_options=bin_options,
        disclaimer=COLLECTION_DISCLAIMER,
        distance_note=DISTANCE_NOTE,
        marked_id=marked if marked.isdigit() else "",
        db_error=db_error,
    )


@app.route("/api/collection-history")
def api_collection_history():
    """Searchable, sortable, paginated collection records + stats (JSON)."""
    try:
        return jsonify(_collection_payload(request.args))
    except sqlite3.Error as exc:
        return jsonify({"ok": False, "error": "Database error: " + str(exc)}), 500


@app.route("/api/collection-history/export")
def api_collection_history_export():
    """Export matching collection records as CSV."""
    try:
        filters = _collection_filters_from_args(request.args)
        csv_text = export_collection_history_csv(filters)
    except sqlite3.Error as exc:
        return jsonify({"ok": False, "error": "Database error: " + str(exc)}), 500
    except Exception as exc:
        return jsonify({"ok": False, "error": "Could not export CSV: " + str(exc)}), 500
    return Response(
        csv_text,
        mimetype="text/csv",
        headers={"Content-Disposition": 'attachment; filename="collection_history.csv"'},
    )


@app.route("/api/collections/mark", methods=["POST"])
def api_mark_collected():
    """Explicitly mark one bin as collected and record it in SQLite."""
    data = request.get_json(silent=True) or request.form
    try:
        record = _perform_mark_collected(data or {})
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    except sqlite3.Error as exc:
        return jsonify({"ok": False, "error": "Database error: " + str(exc)}), 500
    except Exception as exc:
        return jsonify({"ok": False, "error": "Could not record collection: " + str(exc)}), 500
    return jsonify({
        "ok": True,
        "simulated": True,
        "message": "SIMULATED DATA: " + record["bin_name"] + " marked as collected.",
        "record": record,
        "disclaimer": COLLECTION_DISCLAIMER,
    })


@app.route("/mark-collected", methods=["POST"])
def mark_collected_form():
    """Standard form action for 'Mark as Collected' with redirect back to history."""
    try:
        record = _perform_mark_collected(request.form)
    except Exception as exc:
        return redirect(url_for("collection_history", error=str(exc)[:120]))
    return redirect(url_for("collection_history", marked=record["id"]))


@app.route("/settings")
def settings():

    bins = get_all_bins()
    bin_fill_map = {bin["bin_name"]: bin["fill_level"] for bin in bins}

    return render_template(
        "settings.html",
        threshold=COLLECTION_THRESHOLD,
        odor_threshold=ODOR_ALERT_THRESHOLD,
        depot_name=DEPOT_NAME,
        depot=DEPOT_LATLNG,
        simulated_locations=SIMULATED_LOCATIONS,
        total_bins=len(bins),
        bin_fill_map=bin_fill_map,
        prediction_meta=get_prediction_metadata(),
    )


@app.route("/update-readings", methods=["POST"])
def update_readings():

    update_sensor_readings()

    # AJAX/JSON support so the map can refresh without a full page reload.
    wants_json = (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or request.accept_mimetypes.best == "application/json"
        or request.is_json
    )
    if wants_json:
        data = _build_map_payload()
        return jsonify({
            "ok": True,
            "simulated": True,
            "data_source": "SIMULATED DATA",
            "message": "SIMULATED DATA: readings updated.",
            "total_bins": data["total_bins"],
            "normal_count": data["normal_count"],
            "warning_count": data["warning_count"],
            "critical_count": data["critical_count"],
            "route_order": data["route_order"],
            "route_distance": data["route_distance"],
            "original_order": data["original_order"],
            "original_distance": data["original_distance"],
            "distance_note": data["distance_note"],
        })

    next_page = request.form.get("next", "")
    if next_page == "/map":
        return redirect(url_for("bin_map"))
    if next_page == "/optimize-route":
        return redirect(url_for("optimize_collection_route"))
    if next_page == "/analytics":
        return redirect(url_for("analytics"))
    if next_page == "/collection-history":
        return redirect(url_for("collection_history"))
    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=True)
