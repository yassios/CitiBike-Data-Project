"""Build Silver trips with Spark and publish the only registered history table."""

from collections import defaultdict
from functools import reduce

from pyspark import StorageLevel
from pyspark.sql import functions as F
from pyspark.sql.types import StringType, StructField, StructType

TIMESTAMPS = ("started_at", "ended_at")
COORDINATES = ("start_lat", "start_lng", "end_lat", "end_lng")
REPORTING_COLUMNS = ("ride_date", "ride_month", "start_hour", "weekday_number",
                     "weekday_name", "is_weekend", "duration_minutes")


def read_extracted_csvs(spark, files, extraction, spark_files_root="Files"):
    groups = defaultdict(list)
    seen = set()
    for record in extraction["files"]:
        relative = record["path"]
        path = contained(files, relative)
        if relative in seen or not path.is_file() or path.stat().st_size != record["bytes"]:
            raise ValueError(f"Repeated, missing, or changed extracted CSV: {relative}")
        seen.add(relative)
        with path.open("rb") as stream:
            header = read_csv_header(stream)
        if header != record["columns"] or not header_columns(header):
            raise ValueError(f"CSV header changed or is invalid: {relative}")
        groups[tuple(header)].append(f"{spark_files_root}/{relative}")

    frames = []
    for header, paths in groups.items():
        schema = StructType([StructField(name, StringType(), True) for name in header])
        frame = (spark.read.schema(schema).option("header", True)
                 .option("enforceSchema", False).option("mode", "FAILFAST")
                 .option("multiLine", True).option("quote", '"').option("escape", '"')
                 .csv(paths))
        frames.append(frame.toDF(*header_columns(header)).select(*MODERN_COLUMNS))
    if not frames:
        raise ValueError("Extraction manifest contains no input files")
    return reduce(lambda left, right: left.unionByName(right), frames)


def normalize_trips(rows):
    return rows.select(*[
        F.when(F.length(F.trim(name)) > 0, F.trim(name)).alias(name)
        for name in MODERN_COLUMNS
    ])


def deduplicate_trips(complete):
    other_columns = [name for name in MODERN_COLUMNS if name != "ride_id"]
    return (complete.groupBy("ride_id")
            .agg(F.min(F.struct(*other_columns)).alias("trip"))
            .select("ride_id", "trip.*").select(*MODERN_COLUMNS))


def type_trips(unique):
    return unique.select(*[
        F.date_trunc("SECOND", F.col(name).cast("timestamp")).alias(name)
        if name in TIMESTAMPS else F.col(name).cast("double").alias(name)
        if name in COORDINATES else F.col(name)
        for name in MODERN_COLUMNS
    ])


def add_reporting_fields(trips):
    return (trips
            .withColumn("ride_date", F.to_date("started_at"))
            .withColumn("ride_month", F.to_date(F.date_trunc("MONTH", "started_at")))
            .withColumn("start_hour", F.hour("started_at"))
            .withColumn("weekday_number", ((F.dayofweek("started_at") + 5) % 7) + 1)
            .withColumn("weekday_name", F.date_format("started_at", "EEEE"))
            .withColumn("is_weekend", F.col("weekday_number") >= 6)
            .withColumn("duration_minutes",
                        (F.col("ended_at").cast("long") - F.col("started_at").cast("long")) / 60.0))


def duration_eligible(limit):
    return (F.col("duration_minutes") <= limit) | F.col("duration_minutes").isNull()


def gold_metrics(gold):
    return gold.agg(
        F.count("*").alias("output_rows"),
        F.count("ride_id").alias("rows_with_ride_id"),
        F.min("ride_date").cast("string").alias("earliest_ride_date"),
        F.max("ride_date").cast("string").alias("latest_ride_date"),
        F.count(F.when(F.col("duration_minutes").isNull(), 1)).alias("null_durations"),
        F.count(F.when(F.col("duration_minutes") < 0, 1)).alias("negative_durations"),
        F.count(F.when(F.col("start_lat").isNull() | F.col("start_lng").isNull()
                       | F.col("end_lat").isNull() | F.col("end_lng").isNull(), 1)).alias("null_coordinates"),
    ).first().asDict()


def validate_gold_schema(gold):
    expected = {name: "string" for name in MODERN_COLUMNS}
    expected.update(dict.fromkeys(TIMESTAMPS, "timestamp"))
    expected.update(dict.fromkeys(COORDINATES, "double"))
    expected.update(ride_date="date", ride_month="date", start_hour="int", weekday_number="int",
                    weekday_name="string", is_weekend="boolean", duration_minutes="double")
    if dict(gold.dtypes) != expected or gold.columns != list(MODERN_COLUMNS + REPORTING_COLUMNS):
        raise ValueError(f"Unexpected Gold schema: {gold.dtypes}")


def verify_saved(saved, expected, limit):
    validate_gold_schema(saved)
    if gold_metrics(saved) != expected:
        raise ValueError("Persisted Gold metrics differ from the validated Spark output")
    if (saved.groupBy("ride_id").count().where("count > 1").limit(1).count()
            or saved.where(~duration_eligible(limit)).limit(1).count()):
        raise ValueError("Persisted Gold contains duplicate IDs or trips above the duration limit")


def curate_and_publish(spark, source, state, run, landing, summary):
    contract = landing["contract"]
    table = contract["table"]
    limit = contract["max_duration_minutes"]
    normalized = normalize_trips(source).persist(StorageLevel.DISK_ONLY)
    gold = None
    try:
        input_count = normalized.count()
        complete = normalized.na.drop(how="any", subset=MODERN_COLUMNS)
        complete_count = complete.count()
        enriched = add_reporting_fields(type_trips(deduplicate_trips(complete)))
        gold = enriched.persist(StorageLevel.DISK_ONLY)
        unique_count = gold.count()
        eligible = gold.where(duration_eligible(limit))
        validate_gold_schema(eligible)
        metrics = gold_metrics(eligible)
        output_count = metrics["output_rows"]
        summary.update(input_rows=input_count, null_or_blank_rows_removed=input_count - complete_count,
                       duplicate_ride_rows_removed=complete_count - unique_count,
                       long_duration_rows_removed=unique_count - output_count, **metrics)
        if output_count == 0 or output_count != metrics["rows_with_ride_id"]:
            raise ValueError("No eligible rides or missing ride IDs; refusing to replace Gold")
        if delta_snapshot(spark, table) != landing["base_delta"]:
            raise RuntimeError("Gold changed after discovery; start a new pipeline run")

        writer = (eligible.write.format("delta").mode("overwrite")
                  .option("overwriteSchema", "true").option("userMetadata", landing["run_id"]))
        writer.saveAsTable(table)
        snapshot = delta_snapshot(spark, table)
        if snapshot is None:
            raise RuntimeError("Gold commit is missing after write")
        latest = spark.sql(f"DESCRIBE HISTORY `{table}` LIMIT 1").first()
        if latest["version"] != snapshot["version"] or latest["userMetadata"] != landing["run_id"]:
            raise RuntimeError("Latest Gold version does not belong to this run")
        summary["delta"] = snapshot
        spark.catalog.refreshTable(table)
        saved = spark.read.format("delta").option("versionAsOf", snapshot["version"]).load(
            spark.sql(f"DESCRIBE DETAIL `{table}`").first()["location"])
        verify_saved(saved, metrics, limit)
        if delta_snapshot(spark, table) != snapshot:
            raise RuntimeError("Gold changed during validation")
        write_record(publication_dir(state, table) / f"{run.name}.json", {
            "run_id": run.name, "published_at": timestamp(), "delta": snapshot,
            "fingerprint": landing["fingerprint"], "versions": landing["versions"],
            "archive_changes": landing["archive_changes"], "contract": contract, "metrics": summary,
        })
    finally:
        if gold is not None:
            gold.unpersist()
        normalized.unpersist()


def publish_run(spark, files, state, run):
    summary = {"run_id": run.name, "spark": spark.version}
    try:
        landing = read_record(run / "landing.json")
        extraction = read_record(run / "extraction.json")
        contract = landing["contract"]
        actual = config_contract(spark, contract["sample_month"], contract["max_duration_minutes"],
                                 contract["source_base_url"])
        if actual != contract:
            raise ValueError("Discovery and curation must use matching Spark settings and code versions")
        if (landing["run_id"] != run.name or extraction["run_id"] != run.name
                or extraction["fingerprint"] != landing["fingerprint"]
                or {file["source_key"] for file in extraction["files"]} != set(landing["versions"])):
            raise ValueError("Extraction does not cover the source inventory selected for this run")
        summary.update(table=contract["table"], archive_changes=landing["archive_changes"])
        spark.conf.set("spark.sql.csv.parser.columnPruning.enabled", "false")
        source = read_extracted_csvs(spark, files, extraction)
        curate_and_publish(spark, source, state, run, landing, summary)
        summary["status"] = "published"
    except Exception as error:
        summary.update(status="failed", error=str(error))
        raise
    finally:
        write_record(run / "publication_summary.json", {**summary, "finished_at": timestamp()})
        print(json.dumps(summary, indent=2))
