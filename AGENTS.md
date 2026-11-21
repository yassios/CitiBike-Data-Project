# Repository Guidelines

## Purpose & Structure

This repository supports the 2026/2027 Design of Cloud Data-Driven Applications group project using Citi Bike data. Azure and Fabric access are reported available; business focus and detailed architecture remain undecided. Currently, only documentation exists.

Keep living context in `docs/`. Add `notebooks/`, reusable Python modules in `src/`, checks in `tests/`, and KQL in `queries/` when implementation requires them.

## Read Before Working

Start with [Project Context](docs/PROJECT_CONTEXT.md) and [Progress](docs/PROGRESS.md). Consult [Requirements](docs/REQUIREMENTS.md), [Data Sources](docs/DATA_SOURCES.md), [Architecture](docs/ARCHITECTURE.md), and [Notebook Conventions](docs/NOTEBOOKS.md) for affected work.

Help the team compare architectural choices and create explainable, reproducible notebooks. Evaluate services against workload, latency, security, cost, and assignment requirements. Record alternatives and assumptions before treating recommendations as accepted decisions.

## Development & Notebook Conventions

No installation, build, or test commands are configured. Document exact commands and runtime dependencies when introduced; do not imply an unconfigured command works.

Use four-space Python indentation, `snake_case` identifiers, and descriptive numbered notebook names such as `01_profile_trips.ipynb`. No formatter or linter is configured yet. Parameterize inputs and destinations, avoid personal absolute paths, and extract reusable transformations into modules when appropriate.

## Validation & Evidence

Validate schemas, missing values, duplicates, timestamps, and persisted outputs as relevant. Run notebooks from a fresh session in their documented runtime. Record execution context, checks, and limitations; never invent results or claim cloud execution from local validation alone. No coverage threshold or testing framework is established.

## Context Maintenance

Update relevant context files after substantive work. Distinguish proposed, accepted, implemented, and verified states. Preserve superseded decisions and their rationale. Track blockers and next actions in Progress; link evidence from Requirements instead of duplicating results.

## Contributions & Configuration

No Git history exists yet. Use focused commits with imperative subjects, such as `Add trip profiling notebook`. Pull requests should explain purpose, relevant requirements, validation, and limitations; include screenshots for dashboard changes.

Keep secrets, raw datasets, and local artifacts out of version control. Use configuration placeholders, follow the source data-use policy, and document cloud cost and cleanup implications.
