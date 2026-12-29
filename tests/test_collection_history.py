import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta

import database


class CollectionHistoryDbTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        self.tmp.close()
        self.orig_db_path = database.DB_PATH
        self.orig_history_days = database.HISTORY_DAYS
        database.DB_PATH = self.tmp.name
        database.HISTORY_DAYS = 1  # keep tests fast
        database.create_database()

    def tearDown(self):
        database.DB_PATH = self.orig_db_path
        database.HISTORY_DAYS = self.orig_history_days
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def _bin(self, name="Bin 1"):
        return next(b for b in database.get_all_bins() if b["bin_name"] == name)

    def test_collection_history_table_exists_and_empty_by_default(self):
        con = sqlite3.connect(database.DB_PATH)
        try:
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertIn("collection_history", tables)
            count = con.execute("SELECT COUNT(*) FROM collection_history").fetchone()[0]
            self.assertEqual(count, 0)
        finally:
            con.close()

    def test_mark_bin_collected_records_and_resets_bin(self):
        bin_row = self._bin("Bin 1")
        original_fill = bin_row["fill_level"]
        original_odor = bin_row["odor_level"]

        record = database.mark_bin_collected(
            bin_id=bin_row["id"],
            route_id="ROUTE-TEST-1",
            route_details="Depot -> Bin 1 -> Depot",
            estimated_route_distance=321.5,
        )

        self.assertEqual(record["bin_id"], bin_row["id"])
        self.assertEqual(record["bin_name"], "Bin 1")
        self.assertEqual(record["fill_level"], original_fill)
        self.assertEqual(record["odor_level"], original_odor)
        self.assertEqual(record["route_id"], "ROUTE-TEST-1")
        self.assertEqual(record["route_details"], "Depot -> Bin 1 -> Depot")
        self.assertEqual(record["estimated_route_distance"], 321.5)
        self.assertTrue(record["collected_at"])
        self.assertEqual(record["data_source"], database.COLLECTION_DATA_SOURCE)

        updated = self._bin("Bin 1")
        self.assertEqual(updated["fill_level"], database.COLLECTION_RESET_FILL)
        self.assertEqual(updated["odor_level"], database.COLLECTION_RESET_ODOR)

        records, total = database.get_collection_history()
        self.assertEqual(total, 1)
        self.assertEqual(records[0]["bin_name"], "Bin 1")
        self.assertEqual(records[0]["fill_level"], original_fill)

    def test_mark_bin_collected_rejects_invalid_input(self):
        with self.assertRaises(ValueError):
            database.mark_bin_collected(bin_id=999999)
        with self.assertRaises(ValueError):
            database.mark_bin_collected(bin_id="abc")
        with self.assertRaises(ValueError):
            database.mark_bin_collected(bin_id=1, estimated_route_distance="nope")
        with self.assertRaises(ValueError):
            database.mark_bin_collected(bin_id=1, estimated_route_distance=-1)

    def test_collection_filters_search_sort_and_pagination(self):
        bins = {b["bin_name"]: b for b in database.get_all_bins()}
        now = datetime.utcnow()
        con = sqlite3.connect(database.DB_PATH)
        try:
            rows = [
                (bins["Bin 1"]["id"], "Bin 1", 70, 30, (now - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S"), "R1", "Depot -> Bin 1", 100.0, database.COLLECTION_DATA_SOURCE),
                (bins["Bin 2"]["id"], "Bin 2", 90, 60, (now - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"), "R2", "Depot -> Bin 2", 200.0, database.COLLECTION_DATA_SOURCE),
                (bins["Bin 3"]["id"], "Bin 3", 55, 25, now.strftime("%Y-%m-%d %H:%M:%S"), None, None, None, database.COLLECTION_DATA_SOURCE),
            ]
            con.executemany(
                """INSERT INTO collection_history
                   (bin_id, bin_name, fill_level, odor_level, collected_at, route_id, route_details, estimated_route_distance, data_source)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                rows,
            )
            con.commit()
        finally:
            con.close()

        records, total = database.get_collection_history({"bin_name": "Bin 2"})
        self.assertEqual(total, 1)
        self.assertEqual(records[0]["bin_name"], "Bin 2")

        records, total = database.get_collection_history({"search": "R1"})
        self.assertEqual(total, 1)
        self.assertEqual(records[0]["route_id"], "R1")

        today = now.strftime("%Y-%m-%d")
        records, total = database.get_collection_history({"date_from": today, "date_to": today})
        self.assertEqual(total, 1)
        self.assertEqual(records[0]["bin_name"], "Bin 3")

        records, total = database.get_collection_history({"sort_by": "fill_level", "sort_dir": "desc", "per_page": 10})
        self.assertEqual([r["bin_name"] for r in records], ["Bin 2", "Bin 1", "Bin 3"])

        records, total = database.get_collection_history({"sort_by": "collected_at", "sort_dir": "asc", "page": 2, "per_page": 2})
        self.assertEqual(total, 3)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["bin_name"], "Bin 3")

    def test_collection_stats_respect_filters(self):
        bins = {b["bin_name"]: b for b in database.get_all_bins()}
        database.mark_bin_collected(bin_id=bins["Bin 1"]["id"])
        database.mark_bin_collected(bin_id=bins["Bin 2"]["id"], route_id="R2", route_details="Depot->Bin 2", estimated_route_distance=150)

        stats_all = database.get_collection_stats()
        self.assertEqual(stats_all["total_collections"], 2)
        self.assertEqual(stats_all["distinct_bins"], 2)
        self.assertEqual(stats_all["records_with_route"], 1)

        stats_bin1 = database.get_collection_stats({"bin_name": "Bin 1"})
        self.assertEqual(stats_bin1["total_collections"], 1)
        self.assertEqual(stats_bin1["distinct_bins"], 1)

    def test_export_collection_history_csv(self):
        bins = {b["bin_name"]: b for b in database.get_all_bins()}
        database.mark_bin_collected(bin_id=bins["Bin 4"]["id"], route_id="ROUTE-9", route_details="Depot -> Bin 4 -> Depot", estimated_route_distance=88.2)

        csv_text = database.export_collection_history_csv({"bin_name": "Bin 4"})
        rows = list(csv.reader(io.StringIO(csv_text)))
        self.assertEqual(rows[0][0], "Collection ID")
        self.assertEqual(rows[0][2], "Bin Name")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][2], "Bin 4")
        self.assertEqual(rows[1][6], "ROUTE-9")
        self.assertEqual(rows[1][8], "88.2")
        self.assertIn("SIMULATED", rows[1][9])


class CollectionApiTests(unittest.TestCase):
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
        cls.app_module.app.config["TESTING"] = True
        cls.client = cls.app_module.app.test_client()

    @classmethod
    def tearDownClass(cls):
        database.DB_PATH = cls.orig_db_path
        database.HISTORY_DAYS = cls.orig_history_days
        try:
            os.unlink(cls.tmp.name)
        except OSError:
            pass

    def setUp(self):
        database.create_database()
        con = sqlite3.connect(database.DB_PATH)
        try:
            con.execute("DELETE FROM collection_history")
            con.commit()
        finally:
            con.close()

    def test_collection_history_page_loads(self):
        resp = self.client.get("/collection-history")
        self.assertEqual(resp.status_code, 200)
        body = resp.data.decode("utf-8")
        self.assertIn("Collection History", body)
        self.assertIn("Mark as Collected", body)

    def test_api_collection_history_empty(self):
        resp = self.client.get("/api/collection-history")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["total_matching"], 0)
        self.assertEqual(data["records"], [])

    def test_mark_collected_api_and_csv_export(self):
        bins = {b["bin_name"]: b for b in database.get_all_bins()}
        target = bins["Bin 5"]

        resp = self.client.post("/api/collections/mark", json={"bin_id": target["id"], "attach_route": False})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["record"]["bin_name"], "Bin 5")
        self.assertIn("reset_fill_level", data["record"])

        resp2 = self.client.get("/api/collection-history?bin_name=Bin%205")
        data2 = resp2.get_json()
        self.assertEqual(data2["total_matching"], 1)
        self.assertEqual(data2["records"][0]["bin_name"], "Bin 5")

        resp3 = self.client.get("/api/collection-history/export?bin_name=Bin%205")
        self.assertEqual(resp3.status_code, 200)
        self.assertIn("text/csv", resp3.content_type)
        self.assertIn("Bin 5", resp3.data.decode("utf-8"))

    def test_mark_collected_invalid_request(self):
        resp = self.client.post("/api/collections/mark", json={"bin_id": 999999})
        self.assertEqual(resp.status_code, 400)
        data = resp.get_json()
        self.assertFalse(data["ok"])
        self.assertIn("not found", data["error"].lower())

    def test_mark_collected_form_redirects(self):
        bins = {b["bin_name"]: b for b in database.get_all_bins()}
        resp = self.client.post("/mark-collected", data={"bin_id": str(bins["Bin 2"]["id"])})
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/collection-history", resp.headers.get("Location", ""))
        _, total = database.get_collection_history({"bin_name": "Bin 2"})
        self.assertEqual(total, 1)


if __name__ == "__main__":
    unittest.main()
