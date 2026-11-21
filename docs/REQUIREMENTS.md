# Requirements & Deliverables

Last updated: 2026-11-13

Source: the assignment identified in [Project Context](PROJECT_CONTEXT.md), especially pages 3–8 and 14–15. This tracker records obligations, not proof of implementation.

## Status and Evidence

Use **pending**, **in progress**, **implemented**, **verified**, or **blocked**. Implemented means an artifact exists; verified requires recorded checks or demonstration evidence. Add relative artifact links and execution dates as work progresses.

## Mandatory Components

| Requirement | Planned artifact / acceptance evidence | Status |
| --- | --- | --- |
| Problem, users, decisions; ≥2 heterogeneous sources | Proposal, source dictionary, sensitivity classification | Pending |
| ≥1 repeatable batch ingestion pipeline | [Notebook and local checks](PROGRESS.md); Fabric Notebook activity, schedule, and cloud repeat-run evidence pending | In progress |
| Appropriate storage and ≥1 Fabric Lakehouse | Workload-based operational/analytical storage rationale, raw/curated organization, resource evidence | Pending |
| Fabric Apache Spark at scale | [Notebook 03](../notebooks/03_load_newschema_delta.ipynb): user-reported Fabric readback of 241,200,218 rides; [evidence and limits](PROGRESS.md). Notebook 04 typed copy implemented; cloud execution pending | In progress |
| Continuous Eventstream → Eventhouse ingestion | Producer configuration and evidence of arriving events | Pending |
| ≥2 useful KQL queries | Executed queries including ≥1 time-window aggregation | Pending |
| Business-facing Power BI report | ≥4 meaningful visuals, ≥2 KPIs, ≥1 interactive filter/slicer; explicit business interpretation | Pending |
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
| Technical report | PDF: design, implementation, results, governance, costs, limitations, screenshots, cleanup | Pending |
| Power BI artifact | PBIX or Fabric report with demo/screenshots | Pending |
| 10–15 minute demo | Live batch → Spark/Delta → streaming/KQL → BI journey; answer ≥2 business questions, demonstrate a control, explain a trade-off; fallback evidence | Pending |
| Resource inventory | Resources, regions, SKU/capacity, and final paused/deleted status | Pending |

Static screenshots alone do not satisfy the live demo. Documentation setup does not complete the source-repository deliverable.

## ML Ambiguity and Optional Extensions

Pages 3–4 list ML among architectural/components expectations; component I requests a relevant model, evaluation, and tracking where feasible. Pages 2, 6, and 14 describe ML as optional or conditional; the minimum measurable list omits it. **Instructor clarification is pending. Do not silently classify ML as waived or mandatory.**

If included, define the target and baseline, avoid leakage, justify metrics, track experiments where possible, persist predictions for BI, and document limitations. MLOps, CI/CD, an application/API, advanced monitoring, and advanced governance are optional extensions.
