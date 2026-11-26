# Fabric historical trips pipeline

`Ingest_CitiBike_History` serves one production Delta table, `citibike_nyc_trips`. Its grain is one row per Citi Bike RideID. The raw source is the NYC archive series dated 2020 onward. Archive dates choose files. The pipeline preserves each selected trip's source timestamps even when a trip crosses a month or year.

| Layer | Activity | Output |
| --- | --- | --- |
| Bronze | [05 Discover and land](../notebooks/05_discover_and_land_history.ipynb) | Versioned ZIPs in `Files/raw/citibike/trips/objects/` and the run's exact landing manifest |
| Bronze | [06 Extract and validate](../notebooks/06_extract_history_csvs.ipynb) | Unchanged CSVs and validated receipts in `Files/history/citibike/bronze/` |
| Silver | [07 Curate and publish](../notebooks/07_curate_and_publish_history.ipynb) | Spark DataFrame with canonical columns, cleaned strings, one row per RideID, and typed coordinates and timestamps |
| Gold | Same notebook | Managed Delta table with reporting fields and the duration limit applied |

## Deploy in Fabric

1. In the capacity-backed project workspace, import notebooks 05, 06, and 07. Pin the same existing project Lakehouse as default in all three. Use the same Fabric Spark environment, including time zone and casting settings, and restart any open sessions after pinning.
2. Check the tagged parameters cell in each imported notebook. If the tag did not import as Fabric's **Parameters** marker, enable it using **Toggle parameter cell**. Keep the public source URL and the default Files mount.
3. Create the Data pipeline `Ingest_CitiBike_History`. Add these pipeline parameters.

   | Parameter | Fabric type | Default |
   | --- | --- | --- |
   | `sample_month` | String | Empty string |
   | `max_duration_minutes` | Int | `1440` |

4. Add the three Notebook activities as shown below. Set `run_id` as a String base parameter using dynamic content `@pipeline().RunId` in every Notebook activity. Use a 12-hour timeout and no activity retries. Acquisition already retries transient HTTP failures. Run the whole pipeline again after diagnosing a failed activity so it creates a new, consistent set of manifests.

   | Activity | Notebook | Additional base parameters |
   | --- | --- | --- |
   | `Discover and land archives` | 05 | `sample_month` (String) = `@pipeline().parameters.sample_month`, `max_duration_minutes` (Int) = `@pipeline().parameters.max_duration_minutes`, `return_to_pipeline` (Bool) = `true` |
   | `Extract and validate CSVs` | 06 | Run ID only |
   | `Curate and publish trips` | 07 | Run ID only |

5. Connect discovery's **Upon success** output to an **If Condition** named `Rebuild when eligible history changed`. Use this expression. Inside **True**, connect extraction's **Upon success** output to curation. Leave **False** empty.

   ```text
   @equals(activity('Discover and land archives').output.result.exitValue, 'rebuild')
   ```

   For REST deployment, substitute the workspace and three imported notebook GUIDs in the [pipeline definition](../fabric/Ingest_CitiBike_History/pipeline-content.json). Base64-encode the resulting JSON as the `pipeline-content.json` definition part with `payloadType` set to `InlineBase64`. Create the item with display name `Ingest_CitiBike_History`. For a workspace with an existing pipeline of that name, use its update-definition operation. Schedule and identity are workspace settings. [Fabric pipeline definition](https://learn.microsoft.com/rest/api/fabric/articles/item-management/definitions/datapipeline-definition) · [Create Data Pipeline](https://learn.microsoft.com/rest/api/fabric/datapipeline/items/create-data-pipeline)

## Validate and schedule

1. Run with `sample_month=202610` in a test Lakehouse. Sample mode selects exactly one monthly archive and writes `citibike_nyc_trips_sample` with its own publication state. Inspect every activity result. For an interactive diagnostic, set the same unique `run_id` in each notebook, leave `return_to_pipeline=False`, and run 06 and 07 only after 05 reports `rebuild`.
2. Run in the project Lakehouse with `sample_month` empty. Inspect the run's files under `Files/history/citibike/runs/<run_id>/`. Check that acquisition resolves every eligible archive, extraction covers those exact versions, and the Gold summary reconciles input rows minus blank/null, duplicate, and long-duration rows to the persisted count. Review date coverage, null and negative durations, and any added, revised, or removed source keys. Confirm the Delta table is visible to Spark and its SQL analytics endpoint.
3. Run again with the same inputs. Verify that discovery reports `no_change`, the condition skips both downstream notebooks, and the latest Delta version is unchanged. In the test Lakehouse, exercise the schema failure path with a fixture containing a mismatched CSV header and verify Gold stays at its previous version.
4. Compare monthly counts and reporting values with `citibike_trips_typed` over the same archives and reporting rules. Switch Power BI to `citibike_nyc_trips` and verify relationships, measures, visuals, and semantic model refresh. Keep the previous tables and old pipeline artifacts available during cutover. Disable any historical ingestion schedule for the previous workflow once the new pipeline is verified.
5. In the pipeline's **Schedule → Add schedule**, configure a fixed monthly schedule on day **10** at **06:00 UTC**, with the default parameters. Set the start date after validation and an end date far enough out to cover the intended operation. Fabric requires both dates. Use the monitoring view for failures, duration, and capacity use. Coordinate manual runs with the schedule so only this pipeline writes the Gold table. [Fabric pipeline schedules](https://learn.microsoft.com/en-us/fabric/data-factory/pipeline-runs)

## Reruns and operations

- Discovery filters out JC and pre-2020 ZIPs from listing metadata. For direct-CSV monthly archives it validates each header with bounded, ETag-conditional HTTP range reads and caches the decision per exact archive version. A legacy-only monthly ZIP is skipped. A mixed, unreadable, or unsupported schema fails the activity before the full monthly transfer. The four exact 2020–2023 annual keys can be reused or downloaded before nested CSV header validation, because the inner ZIPs are compressed. A failed annual schema check blocks Gold publication.
- Bronze stores approved ZIP versions and original CSV bytes. Matching ZIP receipts are checked for presence, size, and prior CRC verification. Discovery's `verify_existing_sha256` can be set to `True` to rehash reused ZIPs. Extraction receipts authorize reuse of existing CSVs with matching sizes. Curation also rechecks the headers. The original public name and nested member path are retained in metadata.
- Each refresh uses a snapshot of eligible keys and versions from a completed source listing. A source revision replaces that key's contribution, and a removed key's contribution leaves Gold unless supplied by another eligible archive. Changed snapshots trigger a full Gold rebuild and one Delta overwrite. The calculation retains the prior runtime-based timestamp casting, the whole-second precision, and the handling of negative and null durations. Invalid casts fail the run when Spark ANSI mode is enabled.
- A publication receipt is written only after checking the committed Delta version. If a job fails during readback after a Delta commit, inspect `publication_summary.json` and Delta history. Start a fresh full pipeline run after diagnosing the failure. An unverified version cannot trigger the no-change branch. Keep earlier Delta versions available through cutover.
- Backfill uses OneLake storage for ZIPs, CSVs, and Delta. Driver-local disk holds nested ZIPs while they are inspected and extracted. Spark caches intermediate data on worker disk during rebuild and performs distributed deduplication and readback. Capture duration and capacity usage from the first full run. Review versioned Bronze data and Delta history before any cleanup. Keep raw files and run evidence needed for reproduction.

## Local maintenance and checks

The three Fabric notebooks are self-contained. Change their source cells under `src/history/` and regenerate the imports. When the screening, extraction, or transformation contract changes, bump its version in `src/history/common.py` so a previous receipt or table version cannot hide the change.

```sh
python3 -B scripts/build_history_notebooks.py
python3 -B scripts/build_history_notebooks.py --check
python3 -B -m unittest discover -s tests -v
```

The default tests use Python's standard library and temporary files. The opt-in integration fixture uses PySpark 4.1.0, Delta Lake 4.1.0, and Java 21. In a Python environment with PySpark 4.1.0 installed, run the following command with `JAVA_HOME` pointing to Java 21. Spark resolves the Delta jars from Maven.

```sh
SPARK_LOCAL_IP=127.0.0.1 \
PYSPARK_SUBMIT_ARGS='--packages io.delta:delta-spark_2.13:4.1.0 pyspark-shell' \
CITIBIKE_TEST_SPARK=1 python3 -B -m unittest discover -s tests -p test_history_spark.py -v
```
