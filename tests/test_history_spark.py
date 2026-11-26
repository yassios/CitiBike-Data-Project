import csv
import os
import tempfile
import unittest
from pathlib import Path

from test_history_pipeline import load_definitions


@unittest.skipUnless(os.environ.get("CITIBIKE_TEST_SPARK") == "1", "Opt-in Spark/Delta integration fixture")
class HistorySparkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pyspark.sql import SparkSession

        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.root = Path(temporary.name)
        cls.spark = (SparkSession.builder.master("local[2]").appName("citibike-history-fixture")
                     .config("spark.sql.warehouse.dir", (cls.root / "warehouse").as_uri())
                     .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
                     .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
                     .config("spark.ui.enabled", "false").config("spark.sql.shuffle.partitions", "2")
                     .config("spark.sql.session.timeZone", "UTC")
                     .config("spark.sql.ansi.enabled", "false").getOrCreate())
        cls.addClassCleanup(cls.spark.stop)
        cls.functions = load_definitions(7, 1)

    def csv_fixture(self):
        fields = self.functions["MODERN_COLUMNS"]
        header = ["RideID" if name == "ride_id" else name for name in fields]
        base = dict(zip(fields, [
            " ride-1 ", "classic_bike", "2024-01-06 11:00:00.999", "2024-01-06 11:30:01.001",
            "Start", "5329.03", "End", "123.01", "40.7", "-74.0", "40.8", "-74.1", "member",
        ]))
        rows = [base,
                dict(base, rideable_type="electric_bike"),
                dict(base, ride_id="boundary", ended_at="2024-01-07 11:00:00.100"),
                dict(base, ride_id="long", ended_at="2024-01-07 11:00:01"),
                dict(base, ride_id="negative", ended_at="2024-01-06 10:59:59"),
                dict(base, ride_id="blank", end_station_id=" "),
                dict(base, ride_id="null-duration", ended_at="invalid")]
        files = []
        for index, (ordered, values) in enumerate([(fields, rows[:1]), (fields[::-1], rows[1:])]):
            path = self.root / f"input-{index}.csv"
            columns = header if not index else header[::-1]
            with path.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(columns)
                writer.writerows([row[name] for name in ordered] for row in values)
            files.append({"path": path.name, "bytes": path.stat().st_size, "columns": columns})
        return {"files": files}

    def test_csv_curation_and_verified_delta_replacement(self):
        f = self.functions
        table = f["SAMPLE_TABLE"]
        extraction = self.csv_fixture()
        source = f["read_extracted_csvs"](self.spark, self.root, extraction, self.root.as_uri())
        self.spark.conf.set("spark.sql.csv.parser.columnPruning.enabled", "false")
        state = self.root / "history"
        run = state / "runs" / "first"
        landing = {"run_id": run.name, "base_delta": None, "fingerprint": "first", "versions": {},
                   "archive_changes": {}, "contract": {"table": table, "max_duration_minutes": 1440}}
        summary = {}
        f["curate_and_publish"](self.spark, source, state, run, landing, summary)
        first = summary["delta"]
        self.assertEqual(summary["input_rows"], 7)
        self.assertEqual(summary["null_or_blank_rows_removed"], 1)
        self.assertEqual(summary["duplicate_ride_rows_removed"], 1)
        self.assertEqual(summary["long_duration_rows_removed"], 1)
        self.assertEqual(summary["output_rows"], 4)
        self.assertEqual(summary["negative_durations"], 1)
        self.assertEqual(summary["null_durations"], 1)
        rows = {row.ride_id: row for row in self.spark.table(table).collect()}
        ride = rows["ride-1"]
        self.assertEqual(ride.rideable_type, "classic_bike")
        self.assertEqual(ride.start_station_id, "5329.03")
        self.assertEqual(ride.started_at.microsecond, 0)
        self.assertEqual(ride.start_hour, 11)
        self.assertEqual(ride.weekday_number, 6)
        self.assertTrue(ride.is_weekend)
        self.assertEqual(rows["boundary"].duration_minutes, 1440)

        second_run = state / "runs" / "second"
        second_landing = dict(landing, run_id=second_run.name, base_delta=first, fingerprint="second")
        second_summary = {}
        f["curate_and_publish"](self.spark, source, state, second_run, second_landing, second_summary)
        self.assertEqual(second_summary["delta"]["id"], first["id"])
        self.assertEqual(second_summary["delta"]["version"], first["version"] + 1)

        failed = state / "runs" / "empty"
        failed_landing = dict(landing, run_id=failed.name, base_delta=second_summary["delta"])
        with self.assertRaisesRegex(ValueError, "No eligible rides"):
            f["curate_and_publish"](self.spark, source.limit(0), state, failed, failed_landing, {})
        self.assertEqual(f["delta_snapshot"](self.spark, table), second_summary["delta"])
