# Citi Bike cloud data project

See [Project Context](docs/PROJECT_CONTEXT.md) and [Progress](docs/PROGRESS.md) for decisions, requirements, and actual execution evidence.

The [two-page LaTeX advancement report](latex-reports/README.md) summarizes the current evidence and can be rebuilt after editing the source.

The [machine learning forecast](#machine-learning-next-day-trip-forecast) and the [security and governance controls](#security-and-governance) are documented below.

## Automate historical trips in Fabric

[Deploy the historical pipeline](docs/HISTORICAL_PIPELINE.md) to screen NYC ZIPs dated 2020 or later, curate modern RideID files in Spark, and publish the single managed Delta table `citibike_nyc_trips`. The pipeline checks the source monthly and skips rebuilding when the eligible archive versions and publication settings match the current verified table.

## Stream GBFS station availability

The pilot uses GBFS 1.1 station-status snapshots in Fabric Eventstream and Eventhouse. Each raw row represents one feed response with a nested array of stations.

1. In a Fabric workspace with capacity and permissions to edit Eventstream and Eventhouse, open or create `Eventstream-citibike` and the KQL database in `eventhouse-citybike`.
2. Configure an anonymous HTTP source using the [station-status URL](https://gbfs.citibikenyc.com/gbfs/en/station_status.json), a GET request, and a 60-second request interval. Leave pagination off. Check that the event payload contains `data.stations` and `last_updated`.
3. Publish the stream with an Eventhouse destination in direct-ingestion mode. In live view, configure its KQL data connection and create the JSON table `gbfs_station_status_raw`. The connection can also be configured from the target KQL database with **Get data** and the existing Eventstream. Use one data connection. Preserve the top-level `data` object and confirm that `last_updated` is mapped to UTC `datetime`.
4. Download [station_information.json](https://gbfs.lyft.com/gbfs/1.1/bkn/en/station_information.json) and load it with **Get data → Local file** into `gbfs_station_information_raw`. In the JSON inspector, keep nested levels at 1 and preserve `data.stations` and `last_updated`. This is a one-time metadata import for the pilot.
5. In the KQL Queryset, run the following check. Positive station counts confirm that snapshots were persisted with their station arrays.

```kusto
gbfs_station_status_raw
| top 3 by last_updated desc
| project last_updated,
          nombre_stations = array_length(parse_json(tostring(data)).stations)
```

Run each file separately in the same KQL database:

- [Latest station shortages](queries/01_latest_station_shortages.kql) lists stations without bikes or docks when the relevant service is open. Its output includes coordinates for the Power BI map.
- [Shortages by 15-minute window](queries/02_station_shortages_by_15_minute.kql) counts shortage observations per station in the last hour. An empty result can mean there are no matching shortages or no recent snapshots. The counts describe observations, and the current window can be partial.

Both queries use the GBFS region codes for NYC District and Bronx. Stations without a region code are excluded pending a coordinate check. The latest-snapshot query reports the last available snapshot regardless of age. See [pilot evidence and Power BI status](docs/PROGRESS.md#streaming-validation--2026-11-23).

For the live KPI cards, shortage trends, and station table, follow the [Fabric Real-Time Dashboard walkthrough](docs/REALTIME_DASHBOARD.md).

## Machine learning: next-day trip forecast

**Goal.** Predict the total number of NYC Citi Bike trips started on day D using only data available up to D-1.

**Data.** Public monthly archives `YYYYMM-citibike-tripdata.zip` (January to November 2026), read by the notebook from `https://s3.amazonaws.com/tripdata`. Trips are deduplicated by `ride_id` and counted per start date.

| Item | Value |
|---|---|
| Days with data | 333 (from 2026-01-01 to 2026-11-30), 1 day missing |
| Trips per day | min 3,053, mean 132,016, max 212,404 |
| Split (chronological) | 190 train, 60 validation, 60 test |
| Features | trips at D-1, D-7, D-14, 7-day and 28-day rolling means, weekday, day-of-year (sin/cos) |
| Models | Ridge, Random Forest, compared with a baseline (same weekday last week) |
| Metrics | MAE and RMSE, in trips per day |

**Results.** The model is chosen on the validation window, refitted on train plus validation, then evaluated once on the test window.

| Window | Baseline (D-7) MAE | Ridge MAE | Random Forest MAE |
|---|---|---|---|
| Validation | **24,019** | 39,075 | 28,212 |
| Test | 30,271 | not run | **24,471** |

Test RMSE: baseline 45,156, Random Forest 31,377. The Random Forest beats the baseline on the test window (about 19% lower MAE), but the baseline was better on the validation window. The gain is therefore not yet confirmed. Forecast for 2026-12-01: 114,234 trips.

**Tracking.** Each run is logged with MLflow (experiment `citibike-daily-forecast`). On the Azure ML compute the tracking store is local to the machine (`sqlite:////tmp/mlflow.db`), so runs are not shown in the workspace Jobs page. Predictions are exported to `ml_results/predictions_citibike_v2.csv` and used in the Power BI report "Prevision trajets Citi Bike" (MAE cards, observed vs predicted vs baseline curve, table, date slicer).

**Where it ran.** Google Colab and an Azure ML compute instance (`ci-citibike-ml`, Standard_DS11_v2, region Spain Central), with the same results on both.

**Limitations.** Less than one year of data, no weather or holiday features, and a test window covering only October and November. The model is a daily demand forecast; station-level stock-out prediction needs continuous GBFS history and is future work.

**Reproduce.** Open `notebooks/08_forecast_daily_trips.ipynb` and run the cells in order.
- Colab: add a first cell `!pip install -q mlflow`.
- Azure ML: do not reinstall MLflow. If `format="mixed"` fails in `pd.to_datetime`, use `pd.to_datetime(trips["started_at"].str[:10], format="%Y-%m-%d")`. Set the MLflow tracking URI to `sqlite:////tmp/mlflow.db` before `mlflow.set_experiment`.
- Parameters: `SOURCE = "public"`, `FIRST_MONTH`, `LAST_MONTH`. The `delta` option reads a Fabric Lakehouse table and was not run.

## Security and governance

Full details and evidence are in the security mini report (owner: Zakaria Lemrani). All Azure resources are in `rg-citibike-demo` (Spain Central, Azure for Students).

| Control | Status |
|---|---|
| RBAC with least privilege on the `features` container (Storage Blob Data Contributor and Reader) | Implemented |
| Write refused for a reader-only account (upload blocked) | Demonstrated |
| Key Vault secret `demo-api-key` (placeholder value, no secret in code) | Implemented |
| Azure Policy allowed-locations on the resource group | Implemented |
| Budget with an alert at 80% | Implemented |
| Storage settings: TLS 1.2 minimum, anonymous access off, key access off, soft delete 7 days | Verified |
| Data classification (Purview) | Documented only, not run |
| Monitoring and audit (Activity log, diagnostic logs) | Documented |

**Known limits.** Secure transfer showed as Disabled at capture time, public network access is enabled with no private endpoint, there is no data-level audit logging, and the code-based access test was not completed.

**Cleanup.** After the demo and once the evidence is saved, delete `rg-citibike-demo` and stop the Azure ML compute after every session.

## Previous four-notebook workflow

Retained as a record of the original implementation and for cutover comparisons. Use the [historical pipeline](docs/HISTORICAL_PIPELINE.md) for new ingestion.

### Ingest all historical ZIP archives

The [ingestion notebook](notebooks/01_ingest_trip_archives.ipynb) discovers all ZIPs in the public Citi Bike bucket, streams them to Lakehouse Files, validates persisted files, and records durable receipts. It defaults to all history and all geographies, with two download workers. This is raw acquisition; extraction and Spark/Delta transformation remain separate work.

### Import and run in Fabric

1. In workspace **Project-Citi-Bike**, import `notebooks/01_ingest_trip_archives.ipynb` using the workspace notebook import option. This creates a separate Notebook item.
2. Open it and add the existing **LakeHouse** as its default Lakehouse. Restart the session if the default attachment changes.
3. Use a **PySpark (Python)** runtime. No additional packages or local source modules need uploading: the notebook is self-contained and uses Python's standard library. Helpers remain in the notebook to support one-file import; extract reusable transformations into modules when processing is implemented.
4. Check the parameter cell. Defaults ingest **all ZIP archives**; `inventory_only=True` is an optional inventory-only mode. The notebook requires network access to the public source and write access to the attached Lakehouse. It uses anonymous HTTPS directly, not the previously created Fabric HTTP connection.
5. Run all cells from a fresh session. Inspect the final summary and persisted run records. A failed download causes a failed notebook after per-file outcomes are recorded; rerun to reuse validated archives and retry incomplete ones.
6. For automation, add a **Notebook activity** to `Ingest_Historical_data` and select this notebook. Replace the old Copy activity path when configuring the accepted design. The pipeline references the notebook; it does not contain its code. Mark the notebook's parameters cell in Fabric if needed and pass overrides through base parameters. Run only one ingestion instance at a time.

The Lakehouse's “use notebook” entry opens or creates a workspace notebook with a Lakehouse association. The code lives in the Notebook item, the files in the Lakehouse, and scheduling/dependencies in the Pipeline item.

### Files and resume behavior

Outputs are below `LakeHouse / Files / raw/citibike/trips/`:

- `objects/<source-key>/<source-version>/`: ZIP attempt files and success receipts. A directory may itself have a `.zip` suffix because it preserves the original object key.
- `runs/<run-id>/inventory.json`: complete discovered archive inventory and source metadata.
- `runs/<run-id>/results/`: one result per archive, pointing to its validated ZIP and receipt.
- `runs/<run-id>/summary.json`: counts and overall status (`success`, `failed`, or `inventory_only`).

Download filenames are unique attempt IDs. The original archive key/name and source URL are retained in the receipt and directory hierarchy. This avoids depending on atomic rename behavior on the Lakehouse mount. No ZIP is considered committed before its success receipt is persisted and read back. Consumers must use successful run records, not glob all ZIPs: historical revisions and interrupted artifacts can coexist.

Reruns compare source metadata and rehash existing committed files by default. Changed source metadata creates a separate version. Partial files restart from byte zero; HTTP range resume is not implemented. Interrupted runs may leave unreferenced files. Clean those only after inspecting receipts and confirming no run is active. No automatic source deletion, old-version deletion, or retention purge occurs.

Full ZIP CRC validation and SHA-256 readback add I/O and CPU. Python downloading runs on the driver, not Spark executors. Measure actual storage/capacity consumption, disable unused schedules, and stop interactive sessions after use. Do not commit raw archives or derived local datasets to this repository.

## Local validation

Dependencies: Python 3 standard library (tested locally with the version recorded in Progress). No package installation is required.

```sh
python3 -B -m unittest discover -s tests -v
```

The checks load the actual notebook code and run simulated source responses against temporary local storage, including fresh-session full runs. They do not contact Citi Bike, emulate Fabric storage semantics, or prove Fabric permissions, runtime compatibility, throughput, or cloud ingestion success. The notebook's code cells compile; formal `nbformat` schema validation was not run because that optional package is unavailable locally.

User-reported execution reached 178 reused archives and one 404; see Progress. The notebook now requests original XML filenames to avoid plus/space ambiguity. Reimport the updated notebook or update its discovery helper, then rerun all cells. Cloud validation still required: verify the corrected run, intended Lakehouse attachment, archive receipts and UI visibility, and full recovery. CSV extraction is implemented below; Notebook 03 implements the new-schema Delta load described below; Fabric execution is pending.

### Extract NYC CSVs by schema

Import [02_prepare_trip_csvs.ipynb](notebooks/02_prepare_trip_csvs.ipynb) into Fabric, select **PySpark (Python)**, and attach the same default Lakehouse as notebook 01. Run all cells; no packages need installing.

Parameters: `lakehouse_files_root`, `input_directory` (default `raw/citibike/trips`), and `output_directory` (default `bronze`). Acquisition receipts recover original ZIP names; use the latest completed download per source key and skip JC archives.

Outputs:

```text
Files/bronze/
  oldschema/     # CSV header has no RideID column
  newschema/     # CSV header includes RideID
```

Header matching accepts `RideID`, `ride_id`, and `Ride ID`, ignoring case. All CSVs in selected archives, including nested ZIPs, are extracted unchanged. Yearly files require no special date handling. Keep all duplicate files and rows; deduplication belongs to table loading. Repeated filenames within a schema receive `__2`, `__3`, etc. Each schema folder includes `_metadata.json` with column names, file sizes, source details, and extraction time. No data types are inferred.

Run one instance at a time. Reruns with the same inputs replace the same outputs. Source ZIPs, unrelated files, and prior month folders are retained. Load only the two schema folders, not the whole Bronze tree. If extraction fails, fix the issue and rerun all cells before consuming outputs. Nested ZIPs use temporary driver disk; allow storage for all extracted copies and stop idle sessions.

All 19 offline tests pass; this schema layout has not yet been verified in Fabric. New-schema table loading and deduplication are implemented in notebook 03 below; type conversion is implemented in notebook 04 below; Fabric verification remains pending.

### Load new-schema trips into Delta

Import [03_load_newschema_delta.ipynb](notebooks/03_load_newschema_delta.ipynb), attach the same default Lakehouse, select **PySpark (Python)**, and run all cells after notebook 02 completes successfully. No additional packages are required. Parameters select `bronze/newschema` and destination table `citibike_trips_newschema` by default.

The notebook selects CSVs listed in the extraction metadata, validates their headers, combines them by column name, trims fields, removes rows with any null/blank field, and retains one row per `ride_id`. Conflicting complete copies use the lexicographically smallest remaining-field tuple. All 13 columns stay strings, preserving IDs and source time representations; type/domain validation is deferred.

Each run replaces the destination table with the full cleaned input. Do not point it at a shared table or run concurrent writers/extraction. An empty cleaned input fails before writing. Inspect removal counts and persisted row-count/null/uniqueness checks. The user reports a successful Fabric run with 241,200,218 saved rows and passed readback checks; see Progress. Independent verification and rerun evidence remain pending.

### Create the typed trips table

Import [04_cast_trip_types.ipynb](notebooks/04_cast_trip_types.ipynb) into Fabric, select **PySpark (Python)**, attach the same default Lakehouse, and run all cells after notebook 03 completes. No additional packages are required.

Parameters default to source `citibike_trips_newschema` and destination `citibike_trips_typed`. Cast `started_at` and `ended_at` to timestamp and truncate to whole seconds. Cast the four latitude/longitude columns to double. All other columns, including station IDs such as `5329.03`, remain unchanged strings. Reruns overwrite the destination data and schema, including the approved derived columns.

The notebook uses ordinary Spark casts with the existing session settings. This simplified version has local JSON/compilation checks only; Fabric execution remains pending.

Notebook 04 also adds `ride_date` (date), `ride_month` (month-start date), `start_hour` (0–23), `weekday_number` (Monday=1 through Sunday=7), `weekday_name`, `is_weekend`, and `duration_minutes` (double). Calendar fields use `started_at`; duration is the timestamp difference in seconds divided by 60. Notebook 04 excludes durations above `max_duration_minutes`, defaulting to 1,440 minutes (24 hours). Exactly 24 hours, negative durations, and null durations are retained by this upper-bound rule. The cutoff is configurable and is a working assumption, not a fitted statistical threshold. Rerun notebook 04 and refresh the semantic model to apply the filter; source records remain available. Update the semantic model's schema/table selection after running to expose these fields. For monthly charts use `ride_month`; sort `weekday_name` by `weekday_number`. All visuals continue to use the detailed trips table, with aggregation tables deferred pending performance evaluation.
