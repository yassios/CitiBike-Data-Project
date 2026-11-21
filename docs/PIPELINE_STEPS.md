# Batch Pipeline Walkthrough

Updated: 2026-11-13. The Copy-based walkthrough below is superseded by notebook-led ingestion in [ADR-003](ARCHITECTURE.md). Current instructions: [import the notebook and reference it from a pipeline Notebook activity](../README.md). Retained for historical rationale; do not follow the old Copy/ForEach steps for the new implementation.

## Step 1 — Copy the original archive into Lakehouse Files

Use a **Copy data activity inside a Data pipeline**. Fabric also has a distinct **Copy job** item; the accepted design uses pipeline Copy activities.

Purpose: preserve every available Citi Bike ZIP byte-for-byte in OneLake. Each loop iteration copies one archive; the overall scope is all archives.

Prerequisites: a capacity-backed Fabric workspace, permission to create/run a pipeline and write to a Lakehouse, and a confirmed archive URL. The selected scope is all ZIP archives with no date/geography filter. Screenshots show `LakeHouse` and pipeline `Ingest_Historical_data`; a complete source inventory and successful run remain pending.

1. Create or select the Lakehouse and create a Data pipeline. Use the existing `LakeHouse` and `Ingest_Historical_data` shown in the screenshots.
2. Add a Copy data activity named `copy_trip_archive`.
3. Configure the HTTP source using the settings below. Use the direct archive URL, not the bucket's HTML index page.
4. Configure the Lakehouse destination under Files. Place this activity inside the ForEach described below to cover all archives.

| Setting | Initial configuration |
| --- | --- |
| Source connection | HTTP; base URL `https://s3.amazonaws.com/tripdata/` |
| Authentication | Anonymous; retain TLS certificate validation |
| Relative URL | Exact confirmed archive object key, supplied through a string parameter `archive_key` |
| Request method | GET |
| Source format / compression | Binary / None |
| Destination connection | Selected Fabric Lakehouse |
| Destination root | Files |
| Directory beneath Files | `raw/citibike/trips/<geography>/<year>/<month>/<pipeline_run_id>/` |
| Filename | Original archive filename, supplied through `archive_name` |
| Destination format / compression | Binary / None |
| Column mapping | Not applicable to Binary copy |

Example dynamic expressions: source relative URL `@pipeline().parameters.archive_key`; destination filename `@pipeline().parameters.archive_name`; run identifier `@pipeline().RunId`. Geography/year/month and the directory expression must be configured for the selected scope. Angle-bracket path components above are placeholders, not literal folder names. With Files selected as root, do not add a second `Files/` prefix to the relative directory.

Compression None means copy the existing bytes unchanged. Setting source compression to ZipDeflate would extract the archive; that belongs to step 2. Setting destination compression would add compression rather than simply preserve the downloaded ZIP.

## Full-history discovery and loop

Scope accepted 2026-11-13: all available ZIP objects, with no month or geography filter. The single-file settings above explain one transfer; use the following loop bindings for full history. Do not put `*.zip` in HTTP Relative URL: this connector requests a resource URL and does not enumerate a bucket.

Proposed orchestration: discovery notebook → Lookup manifest batch → ForEach → existing HTTP Copy activity. The notebook only builds the inventory; file transfer stays in Copy activities. This configuration is not implemented yet.

- List `https://s3.amazonaws.com/tripdata/?list-type=2&max-keys=1000`, parse XML, and keep nonempty objects with keys ending in `.zip` (case-insensitive). Do not use a delimiter or date prefix. Anonymous listing access still needs testing in Fabric.
- Follow `NextContinuationToken` whenever `IsTruncated` is true, URL-encoding tokens correctly. S3 returns at most 1,000 objects per request; incomplete pagination must fail discovery rather than publish an apparently complete manifest.
- Persist the inventory with original key, URL-encoded relative URL, size, ETag, last-modified time, discovery timestamp, target directory/filename, and copy/validation state. Do not assume ETag is an MD5 checksum. Sum sizes and count keys to establish the full acquisition volume.
- Preserve source key hierarchy under `raw/citibike/trips/<run_id>/` to avoid filename collisions. Generate manifest fields `relative_url`, `destination_directory`, and `file_name` accordingly. Do not force year/month parsing for annual or unusual archive names.
- Use Lookup named `lookup_archives` with First row only disabled. Feed `@activity('lookup_archives').output.value` into ForEach Items. Lookup is limited to 5,000 rows and 4 MB; validate inventory size and use bounded manifest batches when necessary, processing every batch before declaring completion.
- Inside ForEach, source Relative URL is `@item().relative_url`, destination directory is `@item().destination_directory`, and filename is `@item().file_name`. Retain Binary/None on both ends. Begin with batch count 2 as a tuning choice, not a platform requirement.
- A rerun should select missing/failed/changed objects using the manifest and reuse validated landed objects. Reconcile every listed ZIP against successful, validated copies; never silently skip failures. Newly published files enter on the next discovery run. Record the listing window because the bucket may change during enumeration.
- Copy all requested archives, but inspect overlap and old/new schemas before combining CSV records: all archives does not necessarily mean disjoint trip rows.

References: [S3 ListObjectsV2 pagination](https://docs.aws.amazon.com/AmazonS3/latest/API/API_ListObjectsV2.html), [Fabric ForEach](https://learn.microsoft.com/en-us/fabric/data-factory/foreach-activity), [Lookup limits](https://learn.microsoft.com/en-us/fabric/data-factory/lookup-activity). Native Fabric S3 connection currently documents Access Key authentication; the existing anonymous HTTP connection avoids adding AWS credentials solely for these public files.

## Completion checks and retry semantics

- Inspect the activity run status and written-file/byte metrics; confirm the ZIP exists in the expected Lakehouse Files directory and is nonempty.
- Validate archive integrity and inventory its members before extraction is considered ready. Compare source length/checksum when available; do not assume an S3 ETag is an MD5 checksum.
- Record the source URL, archive key, run ID, landed path, retrieval time, size, and checksum in the ingestion manifest. Copy activity alone does not implement this manifest or calculate all validation evidence.
- A run-specific folder isolates a failed or repeated run. Retry the same activity against the same run path, then validate the finished file. A new pipeline run creates a new raw copy; downstream processing must consume only the validated manifest entry, never glob all run folders and append them blindly.
- Do not mark the entire ingestion successful after download: extraction, Spark checks, and Delta readback still have to pass.

Next stages: Copy activity to extract ZIP contents → Spark notebook to validate/transform → persisted Delta readback and final manifest status. Their detailed configuration is pending.

## Official references

- [HTTP Copy activity](https://learn.microsoft.com/en-us/fabric/data-factory/connector-http-copy-activity)
- [HTTP connection and anonymous authentication](https://learn.microsoft.com/en-us/fabric/data-factory/connector-http)
- [Binary format and compression behavior](https://learn.microsoft.com/en-us/fabric/data-factory/format-binary)
- [Lakehouse Copy destination](https://learn.microsoft.com/en-us/fabric/data-factory/connector-lakehouse-copy-activity)
