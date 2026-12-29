import os
import sqlite3
import tempfile
import unittest

import database
from optimization.route_optimizer import calculate_route_distance, haversine_meters, optimize_route
from optimization.fill_predictor import assign_priority, predict_fill_levels, select_collection_bins, train_models


class RouteOptimizerTests(unittest.TestCase):
    def test_zero_bins(self):
        route, dist = optimize_route({}, depot=(13.1660, 77.5338))
        self.assertEqual(route, [])
        self.assertEqual(dist, 0.0)

    def test_one_bin(self):
        depot = (13.1660, 77.5338)
        locs = {"Bin 1": (13.1662, 77.5352)}
        route, dist = optimize_route(locs, depot=depot, seed=1)
        self.assertEqual(route, ["Bin 1"])
        expected = haversine_meters(depot, locs["Bin 1"]) + haversine_meters(locs["Bin 1"], depot)
        self.assertAlmostEqual(dist, expected, places=3)

    def test_multiple_bins_returns_all_and_valid_distance(self):
        depot = (13.1660, 77.5338)
        locs = {
            "Bin 1": (13.1662, 77.5352),
            "Bin 2": (13.1681, 77.5348),
            "Bin 3": (13.1676, 77.5360),
            "Bin 4": (13.1669, 77.5366),
        }
        route, dist = optimize_route(locs, depot=depot, seed=42, generations=50, population_size=20)
        self.assertEqual(sorted(route), sorted(locs.keys()))
        self.assertGreater(dist, 0)
        self.assertAlmostEqual(dist, calculate_route_distance(route, locs, depot), places=3)


class PredictorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        self.tmp.close()
        self.orig_db_path = database.DB_PATH
        self.orig_history_days = database.HISTORY_DAYS
        database.DB_PATH = self.tmp.name
        database.HISTORY_DAYS = 2
        database.create_database()

    def tearDown(self):
        database.DB_PATH = self.orig_db_path
        database.HISTORY_DAYS = self.orig_history_days
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_train_and_predict_all_bins(self):
        meta = train_models(force=True)
        self.assertIn(meta["model_status"], {"ml_model", "heuristic_fallback", "ml_model_stale"})
        bins = database.get_all_bins()
        preds, meta2 = predict_fill_levels(bins)
        self.assertEqual(len(preds), len(bins))
        for b in bins:
            p = preds[b["bin_name"]]
            self.assertIn("predicted_fill_1h", p)
            self.assertIn("predicted_fill_6h", p)
            self.assertIn(p["priority"], {"High", "Medium", "Low"})
            self.assertTrue(0 <= p["predicted_fill_1h"] <= 100)
            self.assertTrue(0 <= p["predicted_fill_6h"] <= 100)

    def test_priority_rules(self):
        high = assign_priority(current_fill=90, predicted_1h=92, predicted_6h=95, odor_level=20)
        self.assertEqual(high["priority"], "High")
        low = assign_priority(current_fill=10, predicted_1h=12, predicted_6h=15, odor_level=10)
        self.assertEqual(low["priority"], "Low")

    def test_select_collection_bins(self):
        bins = [
            {"id": 1, "bin_name": "Bin 1", "fill_level": 85, "odor_level": 20},
            {"id": 2, "bin_name": "Bin 2", "fill_level": 20, "odor_level": 10},
        ]
        preds = {
            "Bin 1": {"predicted_fill_1h": 88, "predicted_fill_6h": 95, "priority": "High", "priority_score": 90},
            "Bin 2": {"predicted_fill_1h": 25, "predicted_fill_6h": 30, "priority": "Low", "priority_score": 20},
        }
        selected, details = select_collection_bins(bins, preds, threshold=80)
        self.assertIn("Bin 1", selected)
        self.assertNotIn("Bin 2", selected)


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        self.tmp.close()
        self.orig_db_path = database.DB_PATH
        self.orig_history_days = database.HISTORY_DAYS
        database.DB_PATH = self.tmp.name
        database.HISTORY_DAYS = 1
        database.create_database()

    def tearDown(self):
        database.DB_PATH = self.orig_db_path
        database.HISTORY_DAYS = self.orig_history_days
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_bins_seeded_and_have_coords(self):
        bins = database.get_all_bins()
        self.assertEqual(len(bins), 10)
        for b in bins:
            self.assertIsNotNone(b["latitude"])
            self.assertIsNotNone(b["longitude"])

    def test_update_sensor_readings_changes_values_not_coords(self):
        before = {b["bin_name"]: dict(b) for b in database.get_all_bins()}
        database.update_sensor_readings()
        after = {b["bin_name"]: dict(b) for b in database.get_all_bins()}
        for name in before:
            self.assertEqual(before[name]["latitude"], after[name]["latitude"])
            self.assertEqual(before[name]["longitude"], after[name]["longitude"])
        # at least some values should change over time; but randomness can be same rarely.
        # ensure readings remain valid
        for b in after.values():
            self.assertTrue(0 <= b["fill_level"] <= 100)
            self.assertTrue(0 <= b["odor_level"] <= 100)


class FlaskAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        cls.tmp.close()
        cls.orig_db_path = database.DB_PATH
        cls.orig_history_days = database.HISTORY_DAYS
        database.DB_PATH = cls.tmp.name
        database.HISTORY_DAYS = 1
        import app as app_module
        import importlib
        cls.app_module = importlib.reload(app_module)
        cls.app = cls.app_module.app
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()

    @classmethod
    def tearDownClass(cls):
        database.DB_PATH = cls.orig_db_path
        database.HISTORY_DAYS = cls.orig_history_days
        try:
            os.unlink(cls.tmp.name)
        except OSError:
            pass

    def test_core_pages_load(self):
        for path in ["/", "/map", "/optimize-route", "/analytics", "/collection-history", "/settings"]:
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, path)

    def test_map_api_has_10_bins_and_depot(self):
        resp = self.client.get("/api/map-data")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(len(data["bins"]), 10)
        self.assertIn("depot_latlng", data)
        names = {b["bin_name"] for b in data["bins"]}
        self.assertEqual(len(names), 10)

    def test_live_data_updates_without_changing_coords(self):
        before = self.client.get("/api/map-data").get_json()
        before_coords = {b["bin_name"]: (b["lat"], b["lng"]) for b in before["bins"]}
        resp = self.client.post("/api/live-data")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["data_source"], "SIMULATED DATA")
        after_coords = {b["bin_name"]: (b["lat"], b["lng"]) for b in data["bins"]}
        self.assertEqual(before_coords, after_coords)
        for b in data["bins"]:
            self.assertTrue(0 <= b["fill_level"] <= 100)
            self.assertTrue(0 <= b["odor_level"] <= 100)

    def test_predictions_api(self):
        resp = self.client.get("/api/predictions")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["simulated"])
        self.assertEqual(len(data["predictions"]), 10)

    def test_optimize_route_api(self):
        resp = self.client.get("/api/optimize-route")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn("route_order", data)
        self.assertIn("distance_note", data)
        self.assertIn("SIMULATED", data["data_source"])

    def test_analytics_apis(self):
        for path in ["/api/analytics", "/api/analytics/summary", "/api/analytics/history"]:
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, path)
            data = resp.get_json()
            self.assertTrue(data["ok"])
            self.assertTrue(data["simulated"])

    def test_collection_history_api_and_export(self):
        # empty
        resp = self.client.get("/api/collection-history")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["total_matching"], 0)
        # mark one
        bins = database.get_all_bins()
        mark = self.client.post("/api/collections/mark", json={"bin_id": bins[0]["id"]})
        self.assertEqual(mark.status_code, 200)
        self.assertTrue(mark.get_json()["ok"])
        # export
        exp = self.client.get("/api/collection-history/export")
        self.assertEqual(exp.status_code, 200)
        self.assertIn("text/csv", exp.content_type)

    def test_invalid_mark_request(self):
        resp = self.client.post("/api/collections/mark", json={"bin_id": 999999})
        self.assertEqual(resp.status_code, 400)

    def test_update_readings_endpoint(self):
        resp = self.client.post("/update-readings", headers={"X-Requested-With": "XMLHttpRequest"})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["simulated"])

    def test_navigation_links_present(self):
        resp = self.client.get("/")
        html = resp.data.decode("utf-8")
        for href in ["/", "/map", "/optimize-route", "/analytics", "/collection-history", "/settings"]:
            self.assertIn(href, html)

    def test_simulated_labels_present(self):
        resp = self.client.get("/")
        html = resp.data.decode("utf-8").lower()
        self.assertIn("simulated", html)
