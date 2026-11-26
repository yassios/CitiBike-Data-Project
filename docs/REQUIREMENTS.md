# Requirements & Deliverables

Last updated: 2026-11-25

Source: the assignment identified in [Project Context](PROJECT_CONTEXT.md), especially pages 3–8 and 14–15. This tracker records obligations, not proof of implementation.

## Status and Evidence

Use **pending**, **in progress**, **implemented**, **verified**, or **blocked**. Implemented means an artifact exists; verified requires recorded checks or demonstration evidence. Add relative artifact links and execution dates as work progresses.

## Mandatory Components

| Requirement | Planned artifact / acceptance evidence | Status |
| --- | --- | --- |
| Problem, users, decisions; ≥2 heterogeneous sources | Proposal, source dictionary, sensitivity classification | Pending |
| ≥1 repeatable batch ingestion pipeline | [Pipeline definition, notebook activities, and schedule settings](HISTORICAL_PIPELINE.md); [cloud execution status](PROGRESS.md#historical-pipeline--2026-11-25) | In progress |
| Appropriate storage and ≥1 Fabric Lakehouse | Workload-based operational/analytical storage rationale, raw/curated organization, resource evidence | Pending |
| Fabric Apache Spark at scale | [Silver and Gold notebook](../notebooks/07_curate_and_publish_history.ipynb) and [execution evidence](PROGRESS.md#historical-pipeline--2026-11-25). Full backfill evidence pending. | In progress |
| Machine learning | Train and evaluate a model against a baseline on held-out data, track experiments where feasible, persist predictions in Delta and compare observed and predicted outcomes in Power BI. See [proposed scope](ARCHITECTURE.md#machine-learning-scope). | Pending |
| Continuous Eventstream → Eventhouse ingestion | [Pilot ingestion and persisted query evidence](PROGRESS.md#streaming-validation--2026-11-23) | Verified |
| ≥2 useful KQL queries | [Latest shortages and 15-minute aggregation results](PROGRESS.md#streaming-validation--2026-11-23) | Verified |
| Business-facing Power BI report | ≥4 meaningful visuals, ≥2 KPIs, ≥1 interactive filter/slicer; explicit business interpretation. [Map and KPI progress](PROGRESS.md#streaming-validation--2026-11-23) | In progress |
| ≥3 security/governance controls discussed; ≥1 demonstrated | Design plus practical control evidence | Pending |
| ≥3 access personas and ≥1 governance policy | Least-privilege matrix and policy design; distinguish designed from enforced controls | Pending |
| Engineering quality | Naming/resource conventions, reproducibility, cost controls, cleanup plan | Pending |

Governance design must address identity/access, secrets, sensitive-data classification, policy/location, encryption/networking, monitoring/audit, and cost/cleanup. Key Vault, Purview, and Azure Policy are relevant options; do not claim they are deployed without evidence.

Bronze/Silver/Gold organization is recommended, not an independently mandatory three-layer implementation.

## Required Deliverables

| Deliverable | Acceptance criteria | Status |
| --- | --- | --- |
| Proposal | 2–3 pages/form before implementation; team, problem, sources, architecture, risks, ≥3 BI questions | Pending |
| Architecture diagram | PNG/PDF included in report; readable flows and security/governance boundaries | Pending |
| Source repository and README | Notebooks/scripts, queries, configuration examples, reproducibility and contribution evidence | Pending |
| Technical report | PDF: design, implementation, results, governance, costs, limitations, screenshots, cleanup. See the [interim advancement report source](../latex-reports/README.md) for the current status summary. | Pending |
| Power BI artifact | PBIX or Fabric report with demo/screenshots | Pending |
| 10–15 minute demo | Live batch → Spark/Delta → streaming/KQL → BI journey; answer ≥2 business questions, demonstrate a control, explain a trade-off; fallback evidence | Pending |
| Resource inventory | Resources, regions, SKU/capacity, and final paused/deleted status | Pending |

Static screenshots alone do not satisfy the live demo. Documentation setup does not complete the source-repository deliverable.

## Machine Learning and Optional Extensions

The team includes ML in the project scope following the user's confirmation on 2026-11-23. Pages 3–4 of the assignment list ML among component expectations, while pages 2, 6, and 14 describe it as optional or conditional.

Define the target and baseline, avoid leakage, justify metrics, track experiments where possible, persist predictions for BI, and document limitations. MLOps, CI/CD, an application/API, advanced monitoring, and advanced governance are optional extensions.
