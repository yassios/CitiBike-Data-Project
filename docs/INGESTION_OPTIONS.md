# Fabric Ingestion Assessment

> Scope update (2026-11-13): NYC-only history is accepted; exclude `JC-` archives from future downloads and processing, while retaining existing JC files. The notebook currently still selects all ZIPs; implementing and verifying this filter is the next step. See [ADR-004](ARCHITECTURE.md).

Reviewed: 2026-11-13. Status: notebook-led ingestion with pipeline orchestration is accepted in ADR-003 and authored; Eventstream remains accepted; no Fabric execution. See ADR-001/002 in [Architecture](ARCHITECTURE.md) for the accepted scope and remaining conditions.

## Review update — 2026-11-13

The user accepted notebook-led acquisition for the all-ZIP scope and requested its implementation. The ingestion notebook is authored; a small pipeline will run ingestion and transformation notebooks. See accepted [ADR-003](ARCHITECTURE.md) and [README](../README.md). The earlier Copy-based approach below is retained as the superseded comparison baseline.

## Workload and evidence

Historical Citi Bike trips are downloadable compressed CSV archives, with multiple CSVs possible in one month and a legacy schema generation. The GBFS discovery response confirms JSON feeds and version 2.3. Actual archive contents and station records remain unverified; see [Data Sources](DATA_SOURCES.md). Monthly file ingestion and continuously polled station observations need separate paths. Historical trip files are not a live trip stream.

The assignment requires repeatable batch ingestion, a Lakehouse, Spark transformations persisted as Delta, and continuous Eventstream → Eventhouse ingestion. Choosing ingestion does not resolve the business focus, historical scope, or whether CSV and JSON from the same publisher satisfy the heterogeneous-source requirement.

## Options and assessment

These assessments are project-specific judgments, not measured performance comparisons.

| Option | Fit | Main trade-off / judgment |
| --- | --- | --- |
| Fabric pipeline with HTTP Copy activities | Preferred for historical trips | Parameterized archive URLs, explicit dependencies, retries, extraction, then Spark. More configuration than a standalone Copy job. |
| Fabric Copy job | Viable simpler alternative | Current HTTP connector lists full-load support. Native incremental capabilities vary by connector; HTTP full load does not supply monthly archive discovery or change tracking. Validate archive handling and chaining to Spark in the tenant. |
| Fabric notebook downloads, orchestrated by a pipeline | Fallback for unusual archive layouts | Full Python control over requests, ZIP handling, and manifests; team owns retry/recovery logic. Avoid downloading entire archives into driver memory. Spark startup/compute is part of the trade-off. |
| Dataflow Gen2 via Web / Power Query | Useful for small reference data | Visual preparation, but archive handling needs proof and Spark remains mandatory. Not the preferred main trip path. |
| OneLake shortcuts | Useful when suitable external storage already exists | References external files; does not itself unzip or clean data. Native S3 shortcut documentation requires IAM credentials/permissions; a public download URL alone is not proof it works. |
| Azure Data Factory or external code → ADLS Gen2 → Fabric | Viable if independent Azure landing is required | Adds resource ownership, storage, access control, monitoring, and cleanup. No current requirement justifies this extra layer. |
| Manual Lakehouse upload | Small smoke test only | Does not by itself meet repeatable automated pipeline requirements. |
| Mirroring | Poor fit for these sources | Database replication does not solve public ZIP acquisition; building an intermediary database would add unnecessary work. |
| Eventstream HTTP source (preview) | Preferred first feasibility test for GBFS | Native JSON API polling; preview and no HTTP-source Git/deployment-pipeline support are material limitations. |
| Custom poller → Eventstream custom endpoint | Streaming fallback | Greater control over flattening, observation metadata, deduplication, and retries, but code and hosting need operation. A separate Azure Event Hubs resource is optional, not inherently required. |

Microsoft's current decision guide generally recommends Copy job for raw ingestion and pipelines for orchestration. The pipeline recommendation here is driven by the archive-preservation → extraction → validation → required Spark dependency chain, not by an assumption that Copy job lacks HTTP support.

## Superseded Copy-based historical approach

1. Maintain a manifest of explicitly selected geography, month, source URL, expected archive name, and ingestion state. Do not infer the latest available file or assume naming is uniform across years.
2. Use a Fabric pipeline HTTP connection with anonymous authentication to GET each archive. Binary source and destination with compression **None** preserve the ZIP unchanged in Lakehouse Files, under a source/month/run-specific path.
3. Use a second Copy activity from the landed archive to extracted Files, with Binary source compression **ZipDeflate**, Binary destination compression **None**, and archive-folder preservation enabled. Inspect actual archives first: nested ZIPs or unexpected member paths need additional handling, potentially a notebook.
4. Run a parameterized Fabric Spark notebook against every intended CSV member. Preserve station IDs as strings, validate schema/timestamps/missingness/duplicates, quarantine invalid records, and persist curated Delta tables. Record input/output/rejected counts and read outputs back.
5. Mark the manifest successful only after validation. Keep URL, retrieval time, size, checksum, CSV inventory, row counts, and pipeline run ID. Use source/version-aware replacement or merge semantics so retries do not duplicate trips; never blindly append a repeated month.

Scope update, 2026-11-13: the user selected all available ZIP archives. Discover the full inventory and copy through a manifest-driven loop; a single-archive check is only an optional diagnostic. Schedule new-file checks according to publication frequency; treat a not-yet-published month as pending. File-level incremental selection is our manifest logic, not HTTP CDC. A reissued archive must be detected and deliberately reprocessed.

Preserving both ZIP and extracted CSV improves reproducibility but consumes additional storage. After verified Delta output, extracted CSVs can have a shorter documented retention than source archives.

## Proposed streaming feasibility test

If GBFS is selected, test its discovered station-status URL using Eventstream's HTTP source with anonymous GET and Eventhouse destination. Inspect the payload before configuring array expansion and types. Verify source timestamps survive parsing, attach observation/ingestion time, distinguish repeated snapshots from changes, and confirm station identity before joining to trip history. Begin by evaluating a 60-second interval; adjust to the actual status feed TTL, usage policy, and analytical latency needs. Discovery TTL alone is insufficient.

The HTTP source is documented as **preview**, JSON-only, with configurable polling and retries; its Git integration/deployment-pipeline limitation means a recreation guide and configuration evidence are needed. If unavailable or unsuitable, use a small hosted poller publishing to an Eventstream custom endpoint. Choose Azure hosting only after capacity, credentials, cost, and ownership are established.

## Cost, security, and validation gates

- Confirm workspace capacity/trial, permissions, network access, connector availability, and region before implementation. Public source authentication does not make the destination public.
- Restrict Lakehouse/Eventhouse access by persona. Keep any fallback producer credentials outside notebooks/repository. Preserve TLS certificate validation and the publisher's data-use restrictions.
- Measure Copy, orchestration, Spark, storage, and streaming consumption in the selected capacity. No price or cheapest-option claim is justified yet. Start with limited history/concurrency; disable schedules and stop streaming when the demonstration window ends, following the resource cleanup plan.
- Demonstrate successful ingestion, retry behavior, an unchanged rerun without duplicate output, complete CSV-member coverage, Spark Delta readback, and continuous Eventhouse arrival before marking verified.

## Official references

All accessed 2026-11-13; dates below are page update dates where observed.

- [Citi Bike system data](https://citibikenyc.com/system-data) and [GBFS discovery JSON](https://gbfs.citibikenyc.com/gbfs/2.3/gbfs.json).
- [Fabric data movement decision guide](https://learn.microsoft.com/en-us/fabric/data-factory/decision-guide-data-movement), updated 2026-04-22.
- [HTTP capabilities, including Copy job full load](https://learn.microsoft.com/en-us/fabric/data-factory/connector-http-overview). Its summary shows Basic authentication; the [connection setup page](https://learn.microsoft.com/en-us/fabric/data-factory/connector-http) also documents Anonymous. Validate the tenant UI.
- [HTTP Copy activity](https://learn.microsoft.com/en-us/fabric/data-factory/connector-http-copy-activity).
- [Binary / ZipDeflate configuration](https://learn.microsoft.com/en-us/fabric/data-factory/format-binary), updated 2026-04-24.
- [Pipeline Notebook activity](https://learn.microsoft.com/en-us/fabric/data-factory/notebook-activity).
- [Dataflow Gen2 Web connector](https://learn.microsoft.com/en-us/fabric/data-factory/connector-web-overview).
- [S3 shortcuts and IAM requirements](https://learn.microsoft.com/en-us/fabric/onelake/create-s3-shortcut).
- [Eventstream HTTP source, preview](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/event-streams/add-source-http), updated 2026-04-07.
- [Eventstream custom endpoint](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/event-streams/add-source-custom-app).
- [Pipeline capacity consumption](https://learn.microsoft.com/en-us/fabric/data-factory/pricing-pipelines), updated 2026-06-25; notebook consumption is additional.
