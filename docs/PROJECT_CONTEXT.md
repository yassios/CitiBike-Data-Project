# Project Context

Last updated: 2026-11-14

## Purpose

Build an end-to-end cloud data solution for the Design of Cloud Data-Driven Applications group project, academic year 2026/2027, taught by Pr. Ibrahim RAHHAL. The required journey is Collect → Ingest → Store → Process → Analyze → Visualize → Secure & Govern.

The assistant supports architectural decisions, creates notebooks as implementation progresses, and maintains context for future sessions. The team must be able to explain its implementation and trade-offs.

## Confirmed Context

| Item | State |
| --- | --- |
| Dataset | NYC-only Citi Bike trip history across all available dates; exclude JC-prefixed archives (ADR-004) |
| Azure and Fabric | Access reported available by the user; capacity and permissions unverified |
| Business focus and target users | Undecided |
| Repository | Documentation, four notebooks (ingestion, CSV preparation, new-schema Delta loading, typed Delta copying), and standard-library offline tests; no Git metadata |
| Current scope | Notebook-led ingestion accepted and authored (ADR-003); GBFS streaming pilot verified in Eventhouse; user reports a Fabric run with 178 reused archives and one 404; discovery fix authored; JC exclusion implemented in CSV preparation but pending in acquisition; full success, Lakehouse file visibility, and pipeline wiring pending |
| Typed-table progress | Notebook 03 user reports successful readback of 241,200,218 rides; notebook 04 adds types and seven approved reporting columns; report directly from the detailed table, defer aggregations pending performance; Spark/Fabric verification pending |
| Documentation language | English |

## References

- Assignment: `LAb 7 - Project_CDDA_2026-2027_Guidelines.pdf`, supplied at `/Users/gkstore/Downloads/LAb 7 - Project_CDDA_2026-2027_Guidelines.pdf`. This external local reference is not a portable repository dependency.
- [Official Citi Bike system data](https://citibikenyc.com/system-data).
- [Requirements](REQUIREMENTS.md) captures assignment obligations and ambiguities. Distinguish mandatory requirements from illustrative technologies and recommendations.

## Open Decisions

- Define the problem, users, decisions supported, and at least three Power BI questions.
- Complete the GBFS station-availability pilot follow-up and Power BI report. See [streaming validation](PROGRESS.md#streaming-validation--2026-11-23).
- Historical scope is accepted as NYC-only across all dates; implement JC exclusion, measure the retained inventory, and define refresh cadence and sensitivity treatment.
- Confirm workspace/capacity, subscription permissions, region, budget, and resource ownership.
- Confirm team members, responsibilities, deadlines, and proposal approval status.
- ML is in scope. Confirm the prediction objective and intended user decision. See [proposed ML scope](ARCHITECTURE.md#machine-learning-scope).

## Context Ownership

[Data Sources](DATA_SOURCES.md) owns source facts and profiling assumptions. [Architecture](ARCHITECTURE.md) owns decisions. [Notebook Conventions](NOTEBOOKS.md) owns implementation expectations. [Progress](PROGRESS.md) owns status and next actions. Link these documents instead of maintaining competing copies.
