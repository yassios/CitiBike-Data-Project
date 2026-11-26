"""Shared contract for the self-contained Fabric history notebooks."""

import csv
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

MODERN_COLUMNS = (
    "ride_id", "rideable_type", "started_at", "ended_at",
    "start_station_name", "start_station_id", "end_station_name", "end_station_id",
    "start_lat", "start_lng", "end_lat", "end_lng", "member_casual",
)
TRANSFORM_VERSION = 1
SCREEN_VERSION = 1
EXTRACTION_VERSION = 1
PRODUCTION_TABLE = "citibike_nyc_trips"
SAMPLE_TABLE = "citibike_nyc_trips_sample"


def json_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def read_record(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_record(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
        if read_record(temporary) != value:
            raise IOError(f"Metadata readback failed: {temporary}")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def contained(root, relative):
    path = root / relative
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Path escapes Lakehouse directory: {relative}")
    return path


def run_context(files_root, run_id):
    files = Path(files_root).resolve()
    if not files.is_dir():
        raise RuntimeError("Attach the intended default Lakehouse and restart the notebook")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", run_id):
        raise ValueError("Supply a valid Fabric pipeline run ID or a unique interactive run ID")
    state = contained(files, "history/citibike")
    return files, state, state / "runs" / run_id


def header_columns(header):
    known = {re.sub(r"[^a-z0-9]", "", name): name for name in MODERN_COLUMNS}
    keys = [re.sub(r"[^a-z0-9]", "", name.lower()) for name in header]
    if len(keys) == len(known) and set(keys) == set(known):
        return [known[key] for key in keys]
    return None


def read_csv_header(stream):
    header = stream.readline(65_537)
    if not header or len(header) > 65_536:
        raise ValueError("Missing or oversized CSV header")
    columns = next(csv.reader([header.decode("utf-8-sig")], strict=True))
    if not columns or not all(column.strip() for column in columns):
        raise ValueError("Empty CSV header or column name")
    return columns


def delta_snapshot(spark, table):
    if table not in (PRODUCTION_TABLE, SAMPLE_TABLE):
        raise ValueError(f"Unexpected target table: {table}")
    if not spark.catalog.tableExists(table):
        return None
    detail = spark.sql(f"DESCRIBE DETAIL `{table}`").first()
    if detail["format"].lower() != "delta":
        raise ValueError(f"Expected a Delta table: {table}")
    version = spark.sql(f"DESCRIBE HISTORY `{table}` LIMIT 1").first()["version"]
    return {"id": detail["id"], "version": version}


def publication_dir(state, table):
    return state / "publications" / table


def last_publication(state, table, snapshot):
    records = [read_record(path) for path in publication_dir(state, table).glob("*.json")]
    current = next((record for record in records if record["delta"] == snapshot), None)
    last = max(records, key=lambda record: record["published_at"], default=None)
    return current, last


def config_contract(spark, sample_month, max_duration_minutes, source_base_url):
    monthly_date = r"20(?:2[4-9]|[3-9][0-9])(?:0[1-9]|1[0-2])"
    if not isinstance(sample_month, str) or (sample_month and not re.fullmatch(monthly_date, sample_month)):
        raise ValueError("sample_month must be blank or a monthly archive date from 2024 onward (YYYYMM)")
    if type(max_duration_minutes) is not int or max_duration_minutes < 1:
        raise ValueError("max_duration_minutes must be a positive integer")
    return {
        "table": SAMPLE_TABLE if sample_month else PRODUCTION_TABLE,
        "sample_month": sample_month,
        "max_duration_minutes": max_duration_minutes,
        "source_base_url": source_base_url,
        "transform_version": TRANSFORM_VERSION,
        "screen_version": SCREEN_VERSION,
        "extraction_version": EXTRACTION_VERSION,
        "spark_version": spark.version,
        "timezone": spark.conf.get("spark.sql.session.timeZone"),
        "ansi_enabled": spark.conf.get("spark.sql.ansi.enabled"),
        "timestamp_type": spark.conf.get("spark.sql.timestampType"),
        "legacy_time_parser_policy": spark.conf.get("spark.sql.legacy.timeParserPolicy"),
    }


def classify_header(header):
    if header_columns(header):
        return "modern"
    keys = {re.sub(r"[^a-z0-9]", "", name.lower()) for name in header}
    legacy = {"tripduration", "starttime", "stoptime", "bikeid"}
    if "rideid" not in keys and legacy.issubset(keys):
        return "legacy"
    raise ValueError(f"Unrecognized trip CSV header: {header!r}")
