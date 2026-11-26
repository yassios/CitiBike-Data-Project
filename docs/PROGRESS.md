# Progress & Handoff

Last updated: 2026-11-25

## Current Status

The historical pipeline and three self-contained notebooks are implemented in the repository. The approved scope is NYC RideID history from archives dated 2020 onward. The project Lakehouse deployment, sample, backfill, unchanged rerun, and Power BI cutover remain pending. Earlier Fabric observations remain in the dated session updates.

## Historical pipeline — 2026-11-25

- Implemented the three-stage workflow and [Fabric definition](../fabric/Ingest_CitiBike_History/pipeline-content.json). The first activity filters archive keys and validates monthly headers. The second validates and extracts CSVs from the exact landed versions. The third performs Silver curation and publishes the single Gold table `citibike_nyc_trips` after pre-write checks, with persisted verification recorded per Delta version.
- The live public listing contained 7 pre-2020 archives, 134 JC archives, 4 eligible annual bundles, and 34 eligible monthly ZIPs. Bounded HTTP range probes passed every trip header in the 34 monthly ZIPs. A separate spot-check verified the first trip CSV header in each of the 48 nested monthly ZIPs in the annual bundles. The public-source checks used no full archive downloads. Full annual member checks are part of the Fabric backfill.
- All 25 standard-library tests passed. The three generated notebooks passed nbformat validation and code compilation. A local Spark 4.1.0 and Delta Lake 4.1.0 fixture on Java 21 verified reordered CSVs, deterministic deduplication, station IDs and timestamps, the duration boundary, persisted Delta readback, identity-preserving overwrite, and preservation of the prior Delta version on an empty result.
- The account available through Azure CLI received Fabric `UserNotLicensed` when listing workspaces. Fabric deployment, runtime and OneLake behavior, output counts, and capacity usage require verification by a licensed project identity. Follow the [deployment and validation runbook](HISTORICAL_PIPELINE.md).

## Completed Milestones

| Date | Work | Evidence |
| --- | --- | --- |
| 2026-11-13 | Reviewed assignment; recorded requirements and ML ambiguity | [Requirements](REQUIREMENTS.md) |
| 2026-11-13 | Recorded dataset choice and official source characteristics | [Data Sources](DATA_SOURCES.md) |
| 2026-11-13 | Captured user-confirmed context and unresolved intent | [Project Context](PROJECT_CONTEXT.md) |
| 2026-11-13 | Established contributor, decision, and notebook conventions | [AGENTS.md](../AGENTS.md), [Architecture](ARCHITECTURE.md), [Notebooks](NOTEBOOKS.md) |

## Next Actions

Historical next step: deploy in the licensed project workspace, run the sample and backfill, then verify an unchanged rerun before Power BI cutover and scheduling. Follow the [historical pipeline runbook](HISTORICAL_PIPELINE.md).

1. Define the problem, target users, decisions supported, and at least three BI questions.
2. Select a second heterogeneous source and continuous streaming scenario.
3. Confirm team responsibilities, deadlines, and proposal approval. Validate the [proposed ML objective](ARCHITECTURE.md#machine-learning-scope) and check available historical coverage before training.
4. Verify Fabric/Azure capacity, permissions, region, budget, and ownership.
5. Inventory the accepted NYC-only historical scope; define success criteria and remaining architecture details.
6. Prepare the proposal before implementation, then plan data inspection and the first notebooks.

## Open Issues

| Issue | Impact | Resolution |
| --- | --- | --- |
| Historical Fabric deployment pending | Local checks cover NYC scope and source screening. Fabric returned `UserNotLicensed` for the available CLI identity. | Deploy with the licensed project identity and capture sample, backfill, and unchanged-run evidence |
| Business focus undecided | KPIs and architecture remain open | User/team decision |
| ML objective pending | Model, inputs, and evaluation still to be finalized | Validate use case and historical coverage |
| Second source unselected | Heterogeneous-source requirement unresolved | Select and validate source |
| Cloud settings unverified | Feasibility/cost unknown | Inspect workspace/subscription settings |
| Dates, owners, proposal status unknown | Delivery planning incomplete | Team confirmation |

## Streaming validation — 2026-11-23

- User screenshots show the anonymous HTTP GBFS station-status source in `Eventstream-citibike` and a successful direct-ingestion connection to the `eventhouse-citybike` KQL database. A persisted query returned three raw rows with the same feed timestamp and 2,519 stations each. This verifies delivery during the session. Extended-run reliability, refresh and ingestion lag are still pending.
- The team imported one `station_information.json` snapshot into `gbfs_station_information_raw` and joined it to `gbfs_station_status_raw` by string `station_id`. Screenshots show 452 result rows for the latest shortage snapshot at 17:52:37 UTC, and 1,717 station-by-window rows with at least one shortage in the rolling-hour query run at 17:55 UTC. The latter deduplicates by station ID and feed timestamp before 15-minute aggregation. These are point-in-time counts.
- The saved Power BI report **Disponibilité des stations Citi Bike - NYC** is in the user’s personal workspace. The map and station tooltip were demonstrated. A separate count card was added. Its distinct count and stockout filters have yet to be confirmed.
- The two pilot queries are versioned in [queries/](../queries/) and linked from the [README setup](../README.md#stream-gbfs-station-availability). The repository copies reproduce the screenshot queries and have not been rerun in Fabric.
- Next: finish the two KPI cards, table and station slicer, then verify report refresh and team access. Verify the 12 stations without region IDs, add stale-data handling, and capture sustained ingestion and governance evidence. See [Data Sources](DATA_SOURCES.md#gbfs-streaming-pilot) for scope and source details.

## Session Updates

- 2026-11-25: Expanded the [advancement report](../latex-reports/README.md) with the modern CSV and Gold schemas, the batch and live data flows, and the planned monthly schedule. Recorded open Power BI questions about bike type and the top departure station in the last complete month, plus live shortage and forecasting questions. Verified that the rebuilt PDF renders in two pages.

- 2026-11-25: Created the editable [two-page LaTeX advancement report](../latex-reports/README.md). Rebuilt it with Tectonic 0.16.9, checked both pages and their citations in the rendered PDF, and confirmed that a failed build preserves the last successful PDF.

- 2026-11-24: Added a separate [station availability gauge](REALTIME_DASHBOARD.md#station-availability-gauge) using the lowest bike or dock count across eligible stations, with optional station selection. The existing KPI 5 still counts stations in each band. Fabric rendering remains pending.

- 2026-11-24: Added [KPI 5](REALTIME_DASHBOARD.md#kpi-5--station-availability), which counts fresh NYC stations open for rentals and returns across the approved green, yellow, and red bike/dock thresholds. Fabric tile verification remains pending.

- 2026-11-24: Added a [single-value live critical stations query](../queries/09_dashboard_live_critical_stations.kql) that counts a station once if it has either shortage. The screenshot shows both shortage trend series and a live Stat that displays 167. The corrected card still needs verification in Fabric.

- 2026-11-24: Removed the reporting coverage series from the [five-minute trend](../queries/06_dashboard_shortage_trend.kql) and updated the dashboard walkthrough.

- 2026-11-24: Added [the dashboard shortage map setup](REALTIME_DASHBOARD.md#map-stations-that-need-attention). It reuses the current shortage query, filters invalid coordinates, and labels pins with station name and shortage type. Fabric rendering remains pending.

- 2026-11-24: Implemented [Real-Time Dashboard queries and walkthrough](REALTIME_DASHBOARD.md) for live shortage KPIs, the station table, a five-minute trend with reporting coverage, recurring shortages, and feed freshness. The screenshot shows both source tables in the tile editor. Microsoft Kusto Language 12.4.1 reported zero syntax or schema diagnostics for all six queries against modeled schemas with UTC datetime and dynamic or string JSON. Tile checks substituted the dashboard base query with an equivalent KQL function. All 19 existing offline notebook tests passed. Next, add the base query and tiles in Fabric, compare results with a raw snapshot, and verify the stale-feed display and refresh. Dashboard execution and visualization remain pending.

- 2026-11-23: User confirmed that the project must include ML. Recorded the requirement and proposed a next-day trip-volume forecast. Implementation, evaluation, and Fabric validation are pending.

- 2026-11-13: User explicitly accepted and requested recording NYC-only scope, excluding JC data. Recorded ADR-004; updated context and source scope. Existing JC files are retained, with exclusion from future acquisition and downstream processing required. This turn changes documentation only: notebook filtering is not implemented and no new cloud run, deletion, or pipeline execution is claimed. The last supplied summary remains 179 discovered / 178 reused / 1 JC 404 / 0 missing outcomes, with file visibility unresolved. NYC-only counts are unknown.

- 2026-11-13: User supplied Fabric run summary `20261113T162318Z-b931b55cbdb0`, finished `2026-11-13T16:24:29.745940+00:00`: 179 archives / 33,082,505,172 source bytes, 0 downloaded, 178 reused, 1 failed, 0 missing outcomes. Failure: `JC-201708+citibike-tripdata.csv.zip`, 727,994 bytes, HTTP 404 at `2026-11-13T16:24:23.720273+00:00`. User also reports difficulty finding files in the Lakehouse UI; persisted OneLake presence has not been independently checked. These are user-reported outputs, not assistant-observed cloud execution.
- 2026-11-13: Addressed suspected plus/space ambiguity by requesting original XML object keys without `encoding-type=url` and encoding only at download. No hardcoded filename substitution or archive exclusion. Added regression coverage for spaces, literal plus, percent sequences, and XML entities. All 13 offline tests pass; corrected Fabric run pending. Available web reader could not fetch the object or prefix listing, so live root cause is not confirmed.

- 2026-11-13: User accepted notebook-led ingestion by requesting implementation. Authored [01_ingest_trip_archives.ipynb](../notebooks/01_ingest_trip_archives.ipynb), [README](../README.md), and [12 behavioral tests](../tests/test_ingestion_notebook.py). Local Python 3.13.2; command `python3 -B -m unittest discover -s tests -v` passed all 12 tests using simulated HTTP and temporary storage. Tests cover pagination, URL encoding, repeated tokens, download readback, corrupt output, source revisions, failed downloads, fresh-session reruns, and inventory-only mode. Code cells compile and notebook JSON parses; optional nbformat schema validator is not installed. No live archive acquisition or Fabric execution is claimed. ADR-003 accepted; ADR-001 superseded.

- 2026-11-13: User reopened the ingestion decision and suggested notebook-led downloads for all ZIPs. Recorded ADR-003 as proposed, comparing notebook-led acquisition, managed Copy transfer, and a thin pipeline for scheduling. No notebook implemented or benchmark run.

- 2026-11-13: User requested all months/all ZIP archives. Updated acquisition scope and documented paginated inventory → Lookup → ForEach → HTTP Copy. Reviewed `../screenshots/Screenshot 2026-11-13 at 15.30.23.png` and `../screenshots/Screenshot 2026-11-13 at 15.30.32.png`: `Ingest_Historical_data` contains Copy data with `citibike` HTTP/Binary source and `LakeHouse` Files/Binary destination; relative URL and destination path remain blank. No successful run is shown.

- 2026-11-13: User accepted pipelines and Eventstream. Updated ADR-001/002 to accepted with outstanding source/configuration checks preserved. Added a first-Copy-activity walkthrough; no Fabric resources changed or runs performed.

- 2026-11-13: Compared ingestion options against source characteristics and assignment requirements. Recorded [assessment and official references](INGESTION_OPTIONS.md) and proposed [ADR-001/002](ARCHITECTURE.md). Verified GBFS discovery version/URLs only. Archive listing and station payload retrieval failed through available access paths; local HTTPS failed DNS resolution. These limitations are recorded in [Data Sources](DATA_SOURCES.md). No cloud execution or benchmark evidence.

After substantive work, update status, milestones, next actions, and affected issues. Record actual artifacts and checks; do not present intentions as accomplishments. Link evidence to its owning document.

For future execution evidence, record date, artifact, environment, input scope, outcome, and limitations. User-reported Fabric summary/error evidence is recorded above; independent OneLake inspection and a fully successful run remain pending.

- 2026-11-13: Implemented [02_prepare_trip_csvs.ipynb](../notebooks/02_prepare_trip_csvs.ipynb) and eleven [offline fixture tests](../tests/test_preparation_notebook.py). Reads receipt-authorized Lakehouse ZIPs without a run ID, independently excludes JC, validates source checksums, extracts nested CSVs, and persists inspection manifests and resumable receipts. Original CSVs are preserved; no cleaning or Delta table is claimed. Python 3.13.2: `python3 -B -m unittest discover -s tests -v` passed all 24 tests; notebook JSON and code compilation passed. Fabric execution, actual schemas/counts, historical compatibility, storage/capacity usage, and repeat-run output visibility remain pending. Next: import notebook 02, attach the intended Lakehouse, run and rerun, inspect persisted manifests, then design Spark profiling/curation. Notebook 01's JC acquisition filter remains pending.

- 2026-11-13: User requested simpler extraction, superseding notebook 02's original output/receipt design. Reworked it to write `Files/bronze/YYYY-MM/<original-name>.csv` and monthly `_metadata.json` containing columns, sizes, extraction time, and source details. Removed extraction receipts, hashes, run manifests, and row profiling. Matching outputs are replaced on reruns; source ZIPs remain untouched. Six preparation fixture tests plus thirteen ingestion tests pass with `python3 -B -m unittest discover -s tests -v` (19 total); JSON/code compilation passes. Fabric execution is still pending. Next: import the simplified notebook, attach the Lakehouse, run, and inspect month folders and metadata. Prior output directories are retained; no cloud cleanup was performed.

- 2026-11-13: User reports notebook 02 printed successful extraction for yearly 2013–2017 archives, then failed at duplicate destination `2018-04/201804-citibike-tripdata_1.csv`. This is partial user-reported Fabric execution, not a completed extraction. Updated collision handling to compare persisted bytes, skip identical copies while retaining duplicate source details, and preserve differing copies with `__2`, `__3` filename suffixes. Regression fixture covers repeated members, overlapping archives, differing contents, and reruns. All 19 offline tests pass; notebook JSON/code compilation passes. Exact source of the real collision and corrected Fabric execution remain unverified. Next: update notebook 02 in Fabric and rerun all cells; inspect month metadata before downstream use.

- 2026-11-13: User replaced month-based extraction with `bronze/oldschema` (no RideID) and `bronze/newschema` (RideID present), explicitly deferring deduplication to table loading. Notebook 02 now routes by header, preserves all duplicate copies under numeric filename suffixes, and writes per-schema metadata. Removed month detection and byte comparisons. All 19 offline tests pass; fixtures cover annual CSVs, nested ZIPs, header variations, duplicate retention, and reruns. Notebook JSON and code compilation pass. This revised layout has not been executed in Fabric. Next: update notebook 02 in Fabric, run all cells, inspect both schema folders and metadata, then load tables with explicit type conversion/deduplication. Old month folders are retained and should not be included in table inputs.

- 2026-11-14: Created [03_load_newschema_delta.ipynb](../notebooks/03_load_newschema_delta.ipynb) to combine notebook 02's metadata-selected new-schema CSVs into `citibike_trips_newschema`. Removes rows with any null/blank field before deduplicating `ride_id`; conflicting complete copies use a deterministic lexicographic tie-break. All fields remain strings; full refresh overwrites the destination, with empty-output protection and persisted count/null/uniqueness checks. Updated README, inventory, architecture, context, and requirement links. Local checks: notebook JSON parsed, all code cells compiled, header variations/reordering and invalid schemas checked; `python3 -B -m unittest discover -s tests -v` passed all 19 existing tests. PySpark is unavailable locally: no transformation execution, Delta write, or cloud verification claimed. Next: import notebook 03 in Fabric, attach the same Lakehouse, complete notebook 02, run notebook 03 from a fresh session and rerun; record input/removal/output counts and persisted table checks. Review missing-station row loss before business use.

- 2026-11-14: User supplied notebook 03's Fabric output for `citibike_trips_newschema`: `readback_checks_passed`, 241,944,437 input rows, 743,738 null/blank rows removed, 481 duplicate ride rows removed, 241,200,218 output rows. All 13 fields were strings with nullable schema flags. This is user-reported execution/readback evidence, not independent inspection; runtime version, exact run time, source coverage, and fresh-session rerun evidence were not supplied.

- 2026-11-14: Implemented [04_cast_trip_types.ipynb](../notebooks/04_cast_trip_types.ipynb) after user approved the plan. Reads a pinned source Delta version; converts timestamps to timestamp and coordinates to double; keeps station/ride IDs and other descriptive fields as exact strings. Assumes New York local source times, documents DST limitations and microsecond precision, and restores session settings. Null/blank values, conversion failures, nonfinite coordinates, empty input, aliases of the source, and incompatible target schemas prevent writing. Full refresh to a separate Delta table with persisted schema/count/null/finite/uniqueness checks and cache cleanup. Added [fixture checks](../tests/test_typed_notebook.py) and import/runtime/setup instructions. Python 3.13.2: `python3 -B -m unittest discover -s tests -v` passes 21 tests, with four opt-in Spark/Delta tests skipped because the configured runtime is unavailable. Notebook JSON and code compilation pass. No typed Spark result, Delta write, actual row counts, or Fabric execution is claimed. Next: execute notebook 04 in Fabric, inspect invalid counts, and record the source version, runtime, timezone, output schema/count, and fresh-session rerun result. Keep downstream date/hour calculations consistent with the documented timestamp interpretation.

- 2026-11-14: User no longer needs microsecond precision. Updated notebook 04 to parse fractional timestamp input and truncate both timestamp columns to whole seconds with `date_trunc("SECOND", ...)`, without rounding. The timestamp storage type remains unchanged; prewrite and persisted quality checks reject fractional values. Updated the Spark fixture expectations (including `.999999` truncation) and current documentation; this supersedes the earlier precision-preservation behavior. `python3 -B -m unittest discover -s tests -v`: 21 passed, four Spark/Delta fixtures skipped; code compilation passed. Actual timestamp conversion and Fabric execution remain pending. Next: update notebook 04 in Fabric and rerun all cells to replace the typed table with whole-second values.

- 2026-11-14: User explicitly requested only type changes and saving, with no daylight-saving handling or extra processing. Simplified notebook 04 to parameters plus ordinary Spark timestamp/double casts, whole-second truncation, and Delta overwrite. Removed timezone/session configuration, source snapshot pinning, diagnostics/quality guards, caching, readback checks, and the associated optional typed-notebook test suite. Updated current documentation; superseded implementation history is retained above. Local notebook JSON/compilation validation passed. Fabric execution of this simplified version remains pending. Next: update notebook 04 in Fabric and run all cells.

- 2026-11-14: User approved seven reporting columns in notebook 04, with `month_start` renamed to `ride_month`. Added `ride_date` (date), `ride_month` (month-start date), `start_hour` (integer), `weekday_number` (Monday=1 to Sunday=7), `weekday_name` (English), `is_weekend` (boolean), and `duration_minutes` (double). Calendar fields use start time; durations retain negative and unusual values. Enabled destination schema replacement so reruns include these additions. The user chose a single detailed table for reporting, deferring aggregation tables pending performance; their Power BI calculated-column memory error prompted preparing grouping fields in Spark. Notebook JSON and code compilation passed locally; no Spark execution or persisted result claimed. Next: update notebook 04 in Fabric, run all cells, expose new columns in the semantic model, chart `[Total Rides]` by `ride_month`, and sort weekday labels by `weekday_number`.

- 2026-11-14: User requested removal of unusually long trips in notebook 04 after showing source-table records with multi-month durations and abnormal 2019 report averages. Added `max_duration_minutes = 1440` as an explicit configurable working default; filter excludes only durations above this upper bound, retaining exact-boundary, negative, and null durations. Source table is unchanged. Updated run instructions and context; no year cutoff or lower-duration rule introduced. Notebook JSON and code compilation passed locally. No Spark execution, removal counts, persisted output, or corrected Power BI average claimed. Next: rerun notebook 04 in Fabric, refresh the semantic model, and inspect remaining duration distribution and report values. Source coverage for 2019 is still unknown.
