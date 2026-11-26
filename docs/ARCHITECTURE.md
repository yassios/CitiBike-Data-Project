# Architecture & Decision Log

Last updated: 2026-11-13

## Current State and Constraints

The user accepted notebook-led batch ingestion with pipeline orchestration (ADR-003), superseding Copy-based ADR-001, and Eventstream → Eventhouse for streaming on 2026-11-13. Initial batch configuration is visible in user screenshots. The [streaming pilot](PROGRESS.md#streaming-validation--2026-11-23) verified delivery to Eventhouse. Azure and Fabric access are user-confirmed; resources, permissions, and capacity remain unverified. Geographic scope is now NYC-only (ADR-004); business focus remains undecided.

The assignment requires heterogeneous sources, repeatable batch ingestion, analytical Lakehouse storage, Fabric Spark producing Delta tables, continuous Eventstream → Eventhouse ingestion with KQL, and Power BI. Security/governance, cost controls, reproducibility, and cleanup span the design. See [Requirements](REQUIREMENTS.md).

These are capabilities to implement, not existing infrastructure. Select operational stores according to workload; do not add Azure SQL, Cosmos DB, or other services merely to expand the service list.

## Choices to Resolve

| Choice | Evidence needed |
| --- | --- |
| Business problem and consumers | Decisions, BI questions, success criteria |
| Second source and streaming scenario | Heterogeneity, usefulness, update semantics, course fit |
| Historical scope and storage layout | Volume, schema compatibility, access patterns, cost |
| Batch pipeline configuration | Notebook-led ingestion accepted; configure Notebook activity, runtime identity, triggers, and recovery evidence |
| Streaming producer | Feed semantics, authentication, cadence, retries, latency needs |
| BI model | Grain, joins, aggregations, KPI definitions, refresh expectations |
| Security and operations | Personas, secrets, policy, retention, monitoring, budget, ownership |
| ML | Target, user decision, training coverage, and chronological evaluation |

## Decision Records

Use stable IDs such as `ADR-001`. Record date, status, context, decision, alternatives, rationale, consequences, and evidence/follow-up. Statuses: **proposed**, **accepted**, **implemented**, **verified**, **superseded**. Accepted decisions can remain unimplemented. Preserve superseded records and link replacements.

### ADR-001 — Ingest historical archives with a Fabric pipeline

- **Date / status:** 2026-11-13 / **superseded** by ADR-003. Previously accepted; initial UI configuration only, with no verified transfer.
- **Context:** Public trip archives need complete CSV-member coverage, raw preservation, repeatable batch ingestion, and downstream Spark/Delta processing.
- **Decision:** Fabric Data Factory pipeline → anonymous HTTP Binary Copy to Lakehouse Files → ZipDeflate extraction → parameterized Spark notebook → curated Delta. Use a manifest for file selection, provenance, recovery, and duplicate-safe reruns.
- **Alternatives:** Copy job, notebook-led ingestion, Dataflow Gen2, shortcuts, external Azure landing, and manual upload were compared in [Ingestion assessment](INGESTION_OPTIONS.md). Copy job is a viable alternative with documented HTTP full-load support; the dependency chain favors a pipeline.
- **Consequences:** Additional orchestration configuration and temporary storage for ZIP plus extracted CSV; explicit audit/recovery behavior and a clear assignment demonstration path. Costs and performance remain unmeasured.
- **Configuration walkthrough:** [First Copy activity](PIPELINE_STEPS.md). The selected pipeline uses Copy activities; a standalone Fabric Copy job is a distinct alternative.
- **Scope clarification (2026-11-13):** User requests all available ZIP archives, not a one-month acquisition. Discover every ZIP object with paginated bucket listing and drive HTTP Copy through a ForEach loop. A one-file check is only a diagnostic, not the selected scope.
- **Follow-up:** Build the complete archive manifest; inspect actual archives; verify capacity and anonymous HTTP access; test extraction, all-member coverage, notebook execution, and idempotent reruns.

### ADR-002 — Use Eventstream for streaming ingestion

- **Date / status:** 2026-11-13 / **accepted** by the user for Eventstream → Eventhouse. GBFS over the HTTP preview connector was implemented and pilot delivery verified on 2026-11-23. See [streaming validation](PROGRESS.md#streaming-validation--2026-11-23).
- **Decision:** Use Eventstream → Eventhouse. If GBFS is selected, test GBFS station-status JSON → Eventstream HTTP source (preview) → Eventhouse. Fall back to a hosted poller → Eventstream custom endpoint if preview availability, payload mapping, or deployment limitations are unacceptable.
- **Rationale / consequences:** Native polling could remove custom producer hosting, but HTTP-source Git/deployment-pipeline support is absent in the reviewed documentation. Station snapshots require explicit observation timestamps and duplicate semantics.
- **Follow-up:** Inspect station payloads and TTL; verify source timestamp preservation, station ID compatibility, course acceptance, tenant availability, cadence, retention, and costs. See [Ingestion assessment](INGESTION_OPTIONS.md) for alternatives and official evidence.

### ADR-003 — Notebook-led historical ingestion

- **Date / status:** 2026-11-13 / **accepted**, superseding ADR-001 when the user requested implementation. Notebook artifact **implemented**; local simulated tests passed; User-reported Fabric execution found 178 reused archives and one 404; complete success and pipeline wiring remain pending. No cloud configuration was changed by the assistant.
- **Context:** Full-bucket ZIP discovery requires pagination, archive metadata, recovery state, and overlap handling. The previous design already added a notebook for discovery, then passed its output through Lookup/ForEach/Copy. Keeping acquisition logic together can reduce configuration and make the workflow easier for the team to explain and reproduce.
- **Decision:** A parameterized ingestion notebook discovers every ZIP, downloads missing/changed archives to Lakehouse Files, validates each completed download, and persists a resumable manifest. A separate Spark notebook extracts/profiles/transforms the archives into Delta. Retain a small Fabric pipeline containing Notebook activities for scheduling, dependencies, and visible batch-run evidence. Eventstream remains accepted for streaming.
- **Alternatives:** Retain managed Copy activities for transfer, or schedule the notebook directly. Managed Copy remains attractive if measured transfer throughput or operational maintenance favors it. Direct notebook scheduling is technically supported, but a thin pipeline provides clearer evidence for the assignment's repeatable batch-pipeline requirement.
- **Consequences:** Less pipeline configuration; more Python responsibility for timeouts, bounded retries/backoff, concurrency, partial-download cleanup, validation, and restart behavior. Ordinary Python HTTP downloads execute on the driver, not distributed Spark workers; Spark startup and idle executors may add cost. No claim of faster or cheaper ingestion is supported by a benchmark yet.
- **Implementation requirements:** Paginate the complete inventory; preserve keys and archive versions; stream bytes in chunks rather than loading ZIPs into RAM; bound concurrency and temporary disk usage; use temporary destinations and mark success only after persisted-file validation. Keep durable status outside notebook memory and report any failed/pending archives explicitly. Treat publisher revisions and overlapping archives separately from identical reruns. Do not concurrently append from download threads into a shared manifest without a coordinated writer.
- **Artifact / checks:** [Ingestion notebook](../notebooks/01_ingest_trip_archives.ipynb), [offline tests](../tests/test_ingestion_notebook.py), and [import/run guide](../README.md). Thirteen simulated tests pass, including fresh-session execution, reruns, and filename encoding cases.
- **Follow-up:** Import and attach the notebook, configure its pipeline activity, validate the full source listing and Fabric persisted outputs, run twice, and record actual capacity consumption. CSV extraction/inspection is implemented in notebook 02 with offline fixture checks; Fabric verification and Spark/Delta processing remain pending.
- **Evidence:** [Fabric notebooks support ingestion](https://learn.microsoft.com/en-us/fabric/data-engineering/how-to-use-notebook), [NotebookUtils filesystem support](https://learn.microsoft.com/en-us/fabric/data-engineering/notebook-utilities), [pipeline Notebook activity](https://learn.microsoft.com/en-us/fabric/data-factory/notebook-activity), reviewed 2026-11-13.

### ADR-004 — Exclude Jersey City archives from project scope

- **Date / status:** 2026-11-13 / **accepted** by explicit user instruction. The geography decision continues in ADR-005, which implements the filter and changes historical coverage to modern archives dated 2020 onward.
- **Decision:** Analyze NYC Citi Bike trip history across all available dates. Exclude archive basenames beginning with `JC-` (case-insensitive) from future downloads and downstream processing/reporting. This removes the Jersey City/Hoboken archive group. Preserve already downloaded JC artifacts for now; no deletion is requested or performed.
- **Rationale:** A clearer geographic focus and simpler regional analysis. This supersedes the all-geography scope previously recorded in ADR-001/003; notebook-led ingestion and Eventstream decisions remain in force.
- **Alternatives:** Retain both regions and distinguish them with a source-region column, or filter only reports while continuing to acquire both. The accepted scope excludes JC from acquisition and processing.
- **Consequences:** Previous all-bucket counts are historical evidence, not NYC-only completeness evidence. The known `JC-201708+citibike-tripdata.csv.zip` 404 is outside the new scope, but the original failed run must remain recorded as failed. Do not relabel the 178 reused files as 178 NYC archives.
- **Follow-up:** Implement the exclusion before download selection and when selecting persisted archives for processing; preserve an exclusion count/list separately from genuine failures. Reconcile a new NYC-only inventory and run summary; verify the correct Lakehouse and pipeline execution. Validate geographic coverage from station data during profiling. The second heterogeneous source requirement remains open.

### ADR-005 — Automate modern NYC history through one Gold table

- **Date / status:** 2026-11-25 / **implemented** in the repository following user approval. Fabric deployment and full validation are pending.
- **Decision:** A Fabric pipeline checks the source monthly. Bronze retains versioned NYC ZIPs dated 2020 onward and validated RideID CSVs. Silver cleans and deduplicates in Spark. Gold publishes the detailed `citibike_nyc_trips` Delta table with reporting fields. The 2020–2023 exact annual keys can be acquired before nested header validation. Jersey City exclusion from ADR-004 still applies.
- **Alternatives:** A persisted Silver Delta table would add a second large table and a second Delta write. Incremental publication would require archive-removal, revision, and overlapping RideID semantics. A full rebuild on changed snapshots preserves deterministic cleaning and applies revisions without a separate merge policy.
- **Consequences:** Changed source snapshots require a full Gold recomputation. Unchanged snapshots skip extraction and publication. Existing ZIP receipts and versioned extraction can be reused. Schedule and capacity depend on the Fabric workspace.
- **Evidence and follow-up:** [Deployment and validation](HISTORICAL_PIPELINE.md) and [progress](PROGRESS.md#historical-pipeline--2026-11-25). The plan supersedes the all-date scope in ADR-004 and the intermediate historical table chain in the prior implementation.

## Operational Documentation

Once resources are selected, maintain an inventory containing service/resource, purpose, region, SKU/capacity, owner, cost driver, stop/delete procedure, and cleanup status. Separate proposed settings from actual configuration; never record credentials.

Add a diagram after source/workload decisions. Show ingestion, storage, processing, consumption, and security boundaries. Export the required PNG/PDF when preparing deliverables.

## Machine Learning Scope

ML is accepted in project scope. The following forecasting design is proposed and awaits confirmation.

- Forecast next-day NYC trip volume to help operations teams anticipate high-demand days. Compare with a station-level target, which would be more actionable for rebalancing and would require stable station identifiers and reliable per-station coverage.
- After cutover, aggregate eligible trips from `citibike_nyc_trips` by `ride_date`. Inspect coverage and flag incomplete or missing days before training. Describe the target as trip volume within the curated source and its filters.
- Compare a Spark regression model using calendar features and previously observed volumes against a seasonal baseline that predicts the volume from seven days earlier. Split dates chronologically into training, validation, and test periods. Use only data available as of each forecast cutoff.
- Report MAE in rides per day and RMSE to highlight large misses. Track runs with MLflow where available, publish actuals and predictions with dates and model identifiers to a separate Delta table, and visualize held-out results in Power BI.

### CSV preparation implementation — 2026-11-13

The user superseded the earlier month-based output and extraction deduplication with two schema folders: `Files/bronze/oldschema/` for CSVs without RideID and `Files/bronze/newschema/` for CSVs with RideID. [Notebook 02](../notebooks/02_prepare_trip_csvs.ipynb) accepts case/space/underscore header variations, preserves original CSV bytes and all duplicate copies, suffixes repeated filenames, and writes per-schema column/size/source metadata. Dates are not inferred; annual and monthly files use the same extraction. Deduplication will happen during table loading. Acquisition receipts still recover the source names of UUID-named ZIPs; the latest completed download per key is selected, and JC is excluded. Source ZIPs and previous output layouts are retained. Local checks pass; this revised layout's Fabric execution and Spark/Delta processing remain pending.

Superseded approaches: version/hash output directories with extraction receipts; then month folders with byte-identical file suppression. These were simplified at the user's request to preserve all CSVs and defer deduplication to table loading.

### New-schema Delta loading — 2026-11-14

Implemented at the user's request in [notebook 03](../notebooks/03_load_newschema_delta.ipynb): combine current extraction metadata's new-schema CSVs, remove rows with any null/blank value, and deduplicate by ride ID before writing one Delta table. Full replacement is the implemented rerun policy; append/MERGE would need input revision semantics and is deferred. All fields remain strings to preserve original identifiers and time representations; typed curation is deferred. Conflicting complete copies retain the lexicographically smallest remaining-field tuple for reproducibility, not recency. Header layouts are read separately then combined by name. Persisted count/null/uniqueness checks are authored; Spark/Fabric execution remains unverified.

### Typed Delta copy — 2026-11-14

Current implementation: [notebook 04](../notebooks/04_cast_trip_types.ipynb) reads `citibike_trips_newschema`, casts timestamps and coordinates, and overwrites `citibike_trips_typed`. Timestamp values are truncated to whole seconds. Station IDs and descriptive fields stay unchanged strings. Ordinary Spark casts use existing session settings. Local JSON/compilation checks pass; Fabric execution is pending.

Superseded: the initial approved plan and implementation included explicit New York timezone configuration, pinned source versions, conversion diagnostics, quality guards, caching, persisted readback checks, and optional Spark/Delta fixtures. The user explicitly requested only type changes and saving, with no daylight-saving handling or extra processing; these additions and their fixtures were removed. The earlier microsecond-preserving behavior was separately superseded by whole-second truncation.

### Reporting fields on the detailed trips table — 2026-11-14

The user chose to report directly from `citibike_trips_typed`, deferring aggregation tables until visualization requirements and performance justify them. After a user-reported memory-governance failure creating a Power BI calculated column (201 MB consumed, 200 MB limit, 3,012 MB model size before the operation), the user approved seven derived columns in notebook 04: `ride_date`, `ride_month` (the approved rename of `month_start`), `start_hour`, `weekday_number`, `weekday_name`, `is_weekend`, and `duration_minutes`. Calendar fields derive from start time; duration is end minus start in seconds divided by 60. Existing Spark session settings apply, with no row filters or aggregation. Delta overwrite now replaces the destination schema to add the fields. This supersedes the earlier restriction to casting alone for these approved additions; other removed processing remains omitted. Spark/Fabric execution remains pending.

### Long-duration exclusion — 2026-11-14

At the user's request, notebook 04 now excludes trips longer than a configurable `max_duration_minutes` before saving `citibike_trips_typed`. Default: 1,440 minutes (24 hours), an implementation assumption for unusually long rides, not a statistically estimated threshold. Exactly 24 hours, negative durations, and null durations are retained by this upper-bound filter. This supersedes retention of all long durations in the previous implementation. The source table is preserved; no date/year filtering is introduced. The supplied screenshot shows both normal year-crossing rides and multi-month durations in the original string table, so conversion alone does not explain the anomalies. Corrected typed output and report averages remain unverified until rerun.
