# Notebook Conventions & Inventory

> Scope update (2026-11-13): NYC-only history is accepted; exclude `JC-` archives from future downloads and processing, while retaining existing JC files. The notebook currently still selects all ZIPs; implementing and verifying this filter is the next step. See [ADR-004](ARCHITECTURE.md).

## Current Inventory

[01_ingest_trip_archives.ipynb](../notebooks/01_ingest_trip_archives.ipynb) implements all-ZIP discovery, downloads, receipts, and reruns. It is self-contained for import; Python standard library only, executed on the Fabric driver with a default Lakehouse attachment. Thirteen offline simulated tests pass. User-reported Fabric execution reached 178 reused archives and one 404; corrected run and output visibility checks are pending. See [README](../README.md) for import, pipeline linkage, parameters, output layout, and exact test command.

[02_prepare_trip_csvs.ipynb](../notebooks/02_prepare_trip_csvs.ipynb) extracts all selected NYC CSVs into `Files/bronze/oldschema/` (no RideID) or `Files/bronze/newschema/` (RideID present). Header matching accepts case/space/underscore variations. It preserves every duplicate copy, suffixes repeated filenames, supports nested ZIPs, and writes per-schema metadata. Six offline fixture tests pass; this layout's Fabric execution is pending. [03_load_newschema_delta.ipynb](../notebooks/03_load_newschema_delta.ipynb) now combines the current new-schema extraction into one Delta table, removes any null/blank rows, and deterministically deduplicates ride IDs. It keeps all fields as strings and performs persisted count/null/uniqueness checks. The user reports successful Fabric readback of 241,200,218 rows; independent verification and rerun evidence remain pending. At least one Fabric Spark notebook must persist a curated Delta table; raw acquisition and local validation do not satisfy this requirement.

[04_cast_trip_types.ipynb](../notebooks/04_cast_trip_types.ipynb) reads notebook 03's table, casts timestamps (truncated to whole seconds) and coordinates (double), and overwrites a separate typed Delta table. Other fields stay unchanged strings. It also adds seven user-approved reporting fields: `ride_date`, `ride_month`, `start_hour`, `weekday_number`, `weekday_name`, `is_weekend`, and `duration_minutes`. It uses existing Spark session settings, excludes trips above the configurable `max_duration_minutes` (default 1,440), and replaces the destination schema to include these columns. JSON/compilation checks pass; Fabric execution is pending.

## Naming and Organization

Use `notebooks/` and numbered descriptive filenames such as `01_profile_trips.ipynb`. This example is not an approved scope. Use four-space Python indentation and `snake_case` names. Extract reusable transformations into `src/` when appropriate and document how Fabric obtains those modules.

## Required Sections

1. **Objective:** question and requirement addressed.
2. **Runtime/prerequisites:** environment, dependencies, Lakehouse attachment, permissions, preceding artifacts.
3. **Parameters:** inputs, dates, destinations, sample/full mode; secrets remain outside cells.
4. **Inputs:** provenance, expected schema, grain, assumptions.
5. **Processing:** transformations, joins, quality rules, invalid-record handling.
6. **Validation:** schemas, counts, missingness, duplicates, relevant domain checks.
7. **Outputs:** destinations, grain/schema, partitioning if used, write behavior, persisted-result readback.
8. **Interpretation:** findings, business relevance, limitations, next steps.

## Reproducibility

- Execute top to bottom in a fresh session without hidden state.
- Parameterize paths/time ranges; avoid personal absolute paths and unbounded collection to driver memory.
- Define replacement, append, and deduplication behavior before writes. Prevent accidental duplicate ingestion or destructive overwrite.
- Preserve raw inputs; explain samples and filters.
- Fix seeds when randomness matters and record source/runtime/library versions.
- Use distributed transformations for large-scale Spark requirements and bounded samples for inspection.

## Validation and Evidence

Check notebook structure and code, then validate actual inputs and persisted outputs in the intended runtime. Add focused tests for reusable transformations when introduced. No testing framework or coverage threshold exists yet.

Record execution date, notebook, runtime, input scope, checks, output location, and limitations in [Progress](PROGRESS.md), linking durable evidence from [Requirements](REQUIREMENTS.md). Mark unexecuted notebooks explicitly. Keep concise useful outputs; remove secrets and excessive row dumps. Never fabricate metrics, charts, execution counts, or cloud success.
