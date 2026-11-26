# Data Sources

Last reviewed: 2026-11-25. The public trip archive listing and selected CSV headers were checked with bounded reads. See [source validation](PROGRESS.md#historical-pipeline--2026-11-25) for coverage and limits.

## Source Register

| Source | Format and use | Decision |
| --- | --- | --- |
| [Citi Bike trip histories](https://citibikenyc.com/system-data) | Compressed CSV files for batch analysis | NYC archive series dated 2020 onward with modern headers, per ADR-005. Excludes JC. Persisted coverage pending. |
| Citi Bike GBFS feed, linked from the official system-data page | JSON system/station information; candidate for continuous polling and event ingestion | Selected and verified during the Fabric pilot with GBFS 1.1. See [pilot source details](#gbfs-streaming-pilot). |

CSV histories plus JSON station data are a candidate heterogeneous-source combination; confirm course acceptance. Historical replay must be labeled simulation rather than a live trip feed.

## Published Trip Dictionary

These semantic fields are listed by the publisher. Source header checks are recorded in Progress. Row-level profiling and full Fabric verification are pending.

| Fields | Meaning / checks to establish |
| --- | --- |
| Ride ID | Ride identifier; profile missingness and uniqueness |
| Rideable type | Bike category; inspect actual values |
| Started at, ended at | Timestamps; confirm parsing and timezone semantics before deriving duration |
| Start/end station ID and name | Station references; preserve identifier representation and inspect missingness |
| Start/end latitude and longitude | Endpoints; validate coordinates and assess location sensitivity |
| Member or casual ride | Membership category; inspect actual values |

The publisher also documents an older format with duration, bike ID, user type, gender, and birth year. The [historical pipeline](HISTORICAL_PIPELINE.md) selects NYC archives dated 2020 or later and verifies RideID headers.

Months exceeding one million trips may contain multiple CSVs within an archive; include all relevant CSVs when computing totals. The publisher describes removing service/test trips and trips below 60 seconds. Verify distributions rather than assuming those filters guarantee local data quality.

## Acquisition and Profiling

### Inspection evidence — 2026-11-13

- The publisher still links historical downloads to `https://s3.amazonaws.com/tripdata/index.html` and explicitly describes multiple CSVs per compressed month above one million trips. This is publisher documentation, not an inspected archive inventory.
- The [official GBFS discovery endpoint](https://gbfs.citibikenyc.com/gbfs/2.3/gbfs.json) returned JSON with `version: "2.3"`, `ttl: 60`, and `last_updated: 1794578681`. Its English feed list points to `https://gbfs.lyft.com/gbfs/2.3/bkn/en/station_information.json` and `https://gbfs.lyft.com/gbfs/2.3/bkn/en/station_status.json`. Discovery TTL does not establish the station-status refresh interval.
- The web reader could not retrieve station payloads or S3 object listings. A local Python standard-library HTTPS request to the S3 listing failed DNS resolution in the restricted environment. No archive sizes, headers, row counts, station counts, or quality metrics were verified. No raw data was saved.
- Before implementing, inspect a selected month's complete archive and both station payloads. Check nested archive structure, all CSV members, GBFS update metadata, and whether trip station IDs match live station identifiers; do not assume join compatibility.
- Ingestion options and current Fabric evidence are recorded in [Ingestion assessment](INGESTION_OPTIONS.md).

The [ingestion notebook](../notebooks/01_ingest_trip_archives.ipynb) now implements listing, per-object source metadata, SHA-256, ZIP member inventories, and durable success receipts. Actual archive/row evidence remains pending execution in Fabric.

User-reported run on 2026-11-13 discovered 179 ZIPs totaling 33,082,505,172 bytes, with 178 reused and one 404; see [Progress](PROGRESS.md). These are historical all-geography inventory/archive checks, not NYC-only totals or trip-row profiling. The user subsequently accepted exclusion of JC archives; the filter is not yet implemented. Already downloaded JC archives are retained but must be excluded from processing.

### Required profiling

- Record URLs, retrieval dates, archive/file names, date coverage, sizes, checksums, and row counts.
- Enumerate ZIP object keys, then exclude basenames beginning with `JC-` (case-insensitive) for NYC-only acquisition and processing. Preserve source keys and record excluded archives separately. Determine retained date/geographic coverage and check overlapping/repackaged archives before combining records.
- Inspect headers, types, missingness, duplicates, categories, durations, and coordinates before defining transformations.
- Preserve raw inputs; record filtering/quarantine rules and reconcile counts through processing.
- Inspect GBFS version, payloads, update metadata, station identifiers, and availability fields before designing joins/events. Availability snapshots are observations, not individual trips.
- Document cadence, retention, limitations, and field-level sensitivity decisions.

## Data Use

Consult the [official data-use policy](https://citibikenyc.com/data-sharing-policy) before distribution. It restricts redistribution as a standalone dataset and attempts to identify riders. Keep raw downloads out of version control; share acquisition instructions and appropriate analytical outputs. Assess granular location/time data and legacy demographic fields in the governance design. Do not claim anonymization guarantees without evidence.

### CSV preparation artifact — 2026-11-13

[Notebook 02](../notebooks/02_prepare_trip_csvs.ipynb) extracts completed NYC downloads into `bronze/oldschema/` or `bronze/newschema/`, based solely on absence/presence of a RideID column (case/space/underscore variations accepted). Original bytes, columns, and every duplicate copy are retained; repeated filenames receive numeric suffixes. Each folder's `_metadata.json` records columns, sizes, extraction time, and provenance. No dates, data types, or row counts are inferred. Deduplication is deferred to table loading by explicit user choice. Local fixtures do not establish real historical schemas or quality results; corrected Fabric execution remains pending.

## Typed-table conversion — 2026-11-14

Notebook 04 preserves station IDs as unchanged strings, including `5329.03`. Timestamps become Spark timestamps truncated to whole seconds; coordinates become doubles. Ordinary casts use existing Spark session settings. This simplified step changes types and saves a separate table; interpretation and domain validation remain future analytical work. See Progress for execution status.

Notebook 04's upper-duration rule excludes trips above 1,440 minutes by default (`max_duration_minutes`). This configurable working cutoff does not establish that every retained trip is valid. Source records are preserved. A user-supplied query screenshot shows 2019 start dates and 2020 end dates in `citibike_trips_newschema`, including multi-month durations; historical completeness and source-file origin remain unverified.

## GBFS streaming pilot

On 2026-11-23 the user-provided station status sample reported GBFS 1.1, a TTL of 60 seconds, a feed-level `last_updated`, and per-station `last_reported`. Each raw Eventhouse row contains a station array. A locally imported station-information snapshot supplies station names, coordinates, and region IDs. The metadata refresh is manual in the pilot. See [GBFS discovery](https://gbfs.citibikenyc.com/gbfs/gbfs.json).

The metadata query returned 2,401 stations in region 71 (NYC District), 78 in region 70 (JC District), 28 in region 311 (Hoboken District), and 12 without a region ID. The analytics include IDs 71 and 185 (Bronx), with no 185 rows in this snapshot. The 12 unclassified stations are excluded pending a coordinate check against NYC boundaries. See the [GBFS region feed](https://gbfs.lyft.com/gbfs/1.1/bkn/en/system_regions.json).
