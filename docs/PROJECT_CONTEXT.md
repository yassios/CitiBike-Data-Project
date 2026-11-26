# Project Context

Last updated: 2026-11-25

## Purpose

Build an end-to-end cloud data solution for the Design of Cloud Data-Driven Applications group project, academic year 2026/2027, taught by Pr. Ibrahim RAHHAL. The required journey is Collect → Ingest → Store → Process → Analyze → Visualize → Secure & Govern.

The assistant supports architectural decisions, creates notebooks as implementation progresses, and maintains context for future sessions. The team must be able to explain its implementation and trade-offs.

## Confirmed Context

| Item | State |
| --- | --- |
| Dataset | NYC Citi Bike RideID archives dated 2020 onward (ADR-005). Jersey City exclusion remains in effect (ADR-004). |
| Azure and Fabric | Access reported available by the user; capacity and permissions unverified |
| Business focus and target users | Undecided |
| Repository | Documentation, the historical Fabric pipeline definition and self-contained notebooks, KQL dashboard queries, and local checks |
| Current scope | Automated historical workflow implemented in the repository (ADR-005); Fabric deployment, backfill, and schedule pending. GBFS streaming pilot verified in Eventhouse. |
| Historical serving | `citibike_nyc_trips` is the new serving table. Previous tables are retained for cutover comparisons. See [historical pipeline](HISTORICAL_PIPELINE.md). |
| Documentation language | English |

## References

- Assignment: `LAb 7 - Project_CDDA_2026-2027_Guidelines.pdf`, supplied at `/Users/gkstore/Downloads/LAb 7 - Project_CDDA_2026-2027_Guidelines.pdf`. This external local reference is not a portable repository dependency.
- [Official Citi Bike system data](https://citibikenyc.com/system-data).
- [Requirements](REQUIREMENTS.md) captures assignment obligations and ambiguities. Distinguish mandatory requirements from illustrative technologies and recommendations.

## Open Decisions

- Define the problem, users, decisions supported, and at least three Power BI questions.
- Complete the GBFS station-availability pilot follow-up and Power BI report. See [streaming validation](PROGRESS.md#streaming-validation--2026-11-23).
- Verify the published NYC historical scope, monthly refresh, and Power BI cutover in Fabric.
- Confirm workspace/capacity, subscription permissions, region, budget, and resource ownership.
- Confirm team members, responsibilities, deadlines, and proposal approval status.
- ML is in scope. Confirm the prediction objective and intended user decision. See [proposed ML scope](ARCHITECTURE.md#machine-learning-scope).

## Context Ownership

[Data Sources](DATA_SOURCES.md) owns source facts and profiling assumptions. [Architecture](ARCHITECTURE.md) owns decisions. [Notebook Conventions](NOTEBOOKS.md) owns implementation expectations. [Progress](PROGRESS.md) owns status and next actions. Link these documents instead of maintaining competing copies.
