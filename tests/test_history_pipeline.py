import io
import json
import re
import tempfile
import unittest
import zipfile
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
SOURCE = "https://s3.amazonaws.com/tripdata/"
ANNUAL = "2020-citibike-tripdata.zip"
MONTHLY = "202610-citibike-tripdata.zip"
LEGACY = "202609-citibike-tripdata.zip"
LEGACY_CSV = "tripduration,starttime,stoptime,bikeid\n10,a,b,1\n"
CONFIG = {
    "source_base_url": SOURCE, "request_timeout_seconds": 1, "max_attempts": 1,
    "backoff_seconds": 0, "verify_zip_crc": True, "verify_existing_sha256": False,
    "chunk_bytes": 4096,
}


def load_definitions(number, skip_tail):
    path, = (REPO / "notebooks").glob(f"{number:02d}_*.ipynb")
    notebook = json.loads(path.read_text(encoding="utf-8"))
    namespace = {}
    for cell in notebook["cells"][:-skip_tail]:
        if cell["cell_type"] == "code":
            exec(compile("".join(cell["source"]), str(path), "exec"), namespace)
    return namespace


def make_zip(members):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buffer.getvalue()


class StubResponse(io.BytesIO):
    def __init__(self, body, status, headers):
        super().__init__(body)
        self.status = status
        self.headers = headers


class HistoryPipelineTests(unittest.TestCase):
    def setUp(self):
        redirect = redirect_stdout(io.StringIO())
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)
        self.discover = load_definitions(5, 2)
        self.extract = load_definitions(6, 1)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.files = Path(temp.name)
        self.state = self.files / "history" / "citibike"
        self.revision = 1
        self.modern_csv = ",".join(self.discover["MODERN_COLUMNS"]) + "\n" + ",".join(["data"] * 13) + "\n"
        self.objects = {
            ANNUAL: make_zip({"01.zip": make_zip({"a.csv": self.modern_csv})}),
            MONTHLY: make_zip({"a.csv": self.modern_csv, "b.csv": self.modern_csv}),
            LEGACY: make_zip({"old.csv": LEGACY_CSV}),
        }
        self.requests = Counter()

    def record(self, key):
        return {"key": key, "size": len(self.objects.get(key, b"")),
                "etag": f'"{key}-{self.revision}"', "last_modified": str(self.revision)}

    def opener(self, request, timeout):
        key = request.full_url.removeprefix(SOURCE)
        data = self.objects[key]
        headers = {"ETag": self.record(key)["etag"]}
        self.assertEqual(request.get_header("If-match"), headers["ETag"])
        interval = request.get_header("Range")
        self.requests[(key, "range" if interval else "full")] += 1
        if interval:
            start, end = (int(value) for value in re.fullmatch(r"bytes=(\d+)-(\d+)", interval).groups())
            headers["Content-Range"] = f"bytes {start}-{end}/{len(data)}"
            return StubResponse(data[start:end + 1], 206, headers)
        return StubResponse(data, 200, headers)

    def run_discovery(self, run, keys, snapshot, sample=""):
        contract = {"table": self.discover["SAMPLE_TABLE"] if sample else self.discover["PRODUCTION_TABLE"],
                    "sample_month": sample, "max_duration_minutes": 1440}
        with self.mock_discovery(keys, snapshot):
            return self.discover["discover_and_land"](SimpleNamespace(), self.files, self.state, run,
                                                       contract, CONFIG, 2)

    def mock_discovery(self, keys, snapshot):
        original_screen = self.discover["screen_inventory"]
        original_land = self.discover["land_inventory"]
        return patch.dict(self.discover, {
            "discover_archives": lambda *args: {"archives": [self.record(key) for key in keys]},
            "delta_snapshot": lambda *args: snapshot,
            "screen_inventory": lambda *args: original_screen(*args, opener=self.opener),
            "land_inventory": lambda *args: original_land(*args, opener=self.opener),
        })

    def test_exclusions_receipt_reuse_and_no_delta_republish(self):
        keys = ["JC-202610-citibike-tripdata.csv.zip", "2019-citibike-tripdata.zip", ANNUAL, MONTHLY, LEGACY]
        first = self.state / "runs" / "first"
        self.assertEqual(self.run_discovery(first, keys, None), "rebuild")
        for key in keys[:2]:
            self.assertEqual(self.requests[(key, "range")] + self.requests[(key, "full")], 0)
        self.assertEqual(self.requests[(ANNUAL, "range")], 0)
        self.assertEqual(self.requests[(ANNUAL, "full")], 1)
        self.assertGreater(self.requests[(LEGACY, "range")], 0)
        self.assertEqual(self.requests[(LEGACY, "full")], 0)
        self.extract["extract_run"](self.files, self.state, first)
        files = self.extract["read_record"](first / "extraction.json")["files"]
        self.assertEqual(len(files), 3)
        self.assertEqual(files[0]["members"], ["01.zip", "a.csv"])
        self.assertTrue(all((self.files / item["path"]).read_text() == self.modern_csv for item in files))

        snapshot = {"id": "gold", "version": 0}
        table = self.discover["PRODUCTION_TABLE"]
        manifest = self.discover["read_record"](first / "landing.json")
        self.discover["write_record"](self.discover["publication_dir"](self.state, table) / "first.json", {
            "delta": snapshot, "fingerprint": manifest["fingerprint"], "versions": manifest["versions"],
            "published_at": "2026-11-25T00:00:00Z",
        })
        before = self.requests.copy()
        second = self.state / "runs" / "second"
        self.assertEqual(self.run_discovery(second, keys, snapshot), "no_change")
        self.assertFalse((second / "landing.json").exists())
        self.assertEqual(self.requests, before)

        third = self.state / "runs" / "third"
        self.assertEqual(self.run_discovery(third, keys, {"id": "other_table", "version": 0}), "rebuild")
        self.assertEqual(self.requests, before)
        self.extract["extract_run"](self.files, self.state, third)
        self.assertEqual(self.extract["read_record"](third / "extraction_summary.json")["reused_archives"], 2)

    def test_source_revision_replaces_manifest_selection(self):
        first = self.state / "runs" / "first"
        self.run_discovery(first, [MONTHLY], None, sample="202610")
        self.extract["extract_run"](self.files, self.state, first)
        self.revision += 1
        self.objects[MONTHLY] = make_zip({"new.csv": self.modern_csv})
        second = self.state / "runs" / "second"
        self.run_discovery(second, [MONTHLY], None, sample="202610")
        self.extract["extract_run"](self.files, self.state, second)
        read = self.extract["read_record"]
        self.assertNotEqual(read(first / "landing.json")["versions"], read(second / "landing.json")["versions"])
        self.assertEqual([row["members"] for row in read(second / "extraction.json")["files"]], [["new.csv"]])
        self.assertEqual(self.requests[(MONTHLY, "full")], 2)

    def test_mixed_monthly_schema_blocks_before_full_download(self):
        self.objects[MONTHLY] = make_zip({"modern.csv": self.modern_csv, "legacy.csv": LEGACY_CSV})
        run = self.state / "runs" / "mixed"
        with self.assertRaisesRegex(ValueError, MONTHLY):
            self.run_discovery(run, [MONTHLY], None)
        self.assertEqual(self.requests[(MONTHLY, "full")], 0)
        self.assertEqual(self.extract["read_record"](run / "discovery_summary.json")["status"], "failed")

    def test_nested_bad_header_blocks_extraction_manifest(self):
        self.objects[ANNUAL] = make_zip({"months/01.zip": make_zip({
            "modern.csv": self.modern_csv, "legacy.csv": LEGACY_CSV,
        })})
        run = self.state / "runs" / "annual"
        self.run_discovery(run, [ANNUAL], None)
        with self.assertRaisesRegex(ValueError, "2020.*01.zip.*legacy.csv"):
            self.extract["extract_run"](self.files, self.state, run)
        self.assertFalse((run / "extraction.json").exists())
        self.assertEqual(self.extract["read_record"](run / "extraction_summary.json")["status"], "failed")

    def test_non_partial_response_is_rejected_before_reading(self):
        class UnexpectedResponse(StubResponse):
            def read(self, *args):
                raise AssertionError("Full response must not be read")

        with self.assertRaisesRegex(ValueError, "206"):
            self.discover["screen_monthly"](self.record(MONTHLY), CONFIG,
                                            lambda *a, **k: UnexpectedResponse(b"", 200, {}))

    def test_pipeline_template_passes_run_id_and_only_rebuilds_on_change(self):
        path = REPO / "fabric" / "Ingest_CitiBike_History" / "pipeline-content.json"
        discover, condition = json.loads(path.read_text())["properties"]["activities"]
        extract, publish = condition["typeProperties"]["ifTrueActivities"]
        self.assertEqual(condition["typeProperties"]["ifFalseActivities"], [])
        self.assertIn("exitValue, 'rebuild'", condition["typeProperties"]["expression"]["value"])
        self.assertEqual(condition["dependsOn"], [{"activity": discover["name"], "dependencyConditions": ["Succeeded"]}])
        self.assertEqual(publish["dependsOn"], [{"activity": extract["name"], "dependencyConditions": ["Succeeded"]}])
        for activity in (discover, extract, publish):
            self.assertEqual(activity["type"], "TridentNotebook")
            self.assertEqual(activity["typeProperties"]["parameters"]["run_id"]["value"]["value"], "@pipeline().RunId")
