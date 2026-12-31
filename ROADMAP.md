# Nexus OS roadmap

Nexus helps a developer return to a repository, check commitments against source evidence and choose the next task. The engineering goal is to learn how retrieval, memory, tools and evaluation work together in a deployable system.

## Current release

[v1.8.0 · Continuous project intelligence](docs/V1.8.0.md) is a local beta. Developers can review selected files, compare revisions, check decisions and export weekly reports.

## Release candidate

[v1.10.0 · Hosted private beta](docs/V1.10.0.md) runs on one operator-managed host with an HTTPS tunnel, dedicated data, invitation controls and a recovery drill. The host must remain online. The beta supports public code previews and saved sample reviews. Live AI review quality still needs separate evaluation in the connected workspace.

## On develop

[v1.9.0 · Repository intelligence](docs/V1.9.0.md) adds local search, cross-file tracing and an approval step before sharing excerpts. The offline checks cover 24 labeled lookups and examples of weak evidence. Independent developers still need to judge real review accuracy and missed files.

## Proposed stages

| Stage | Deliverable | How we will judge it |
|---|---|---|
| v2.0 · Product validation | A stable release informed by real projects | Measure factual support, planning time and return visits with developers using their own repositories. |

See the [proposed acceptance thresholds](docs/PRODUCT_PLAN.md#release-decision). They are pilot goals. Automated test counts do not establish product usefulness.

## Milestone history

| Release | Focus |
|---|---|
| [1.8.0](docs/V1.8.0.md) | Change detection, reassessment, project health and risk reports |
| [1.7.0](docs/V1.7.0.md) | Repository discovery and dependency-aware plans |
| [1.6.0](docs/V1.6.0.md) | Private pilot tools, evaluation and recovery |
| [1.5.0](docs/V1.5.0.md) | Review accuracy benchmark and guided demo |
| [1.4.0](docs/V1.4.0.md) | Decisions, review history and return visits |
| [1.3.0](docs/V1.3.0.md) | Read-only GitHub integration and containerization |
| [1.2.0](docs/V1.2.0.md) | Web workspace and saved reviews |
| [1.1.0](docs/V1.1.0.md) | Private projects, identity and isolation |
| [1.0.1](docs/V1.0.1.md) | Reliability and evaluation |
| [0.1–1.0](docs/FOUNDATION.md) | Backend, knowledge retrieval, memory, tools and bounded agents |

The [original learning roadmap](docs/LEARNING_ROADMAP.md) includes exploratory topics beyond the product milestones.

## Branches

Use `feature/vX.Y.Z-description` for milestone work. Merge tested milestones into `develop` and prepare releases on `release/vX.Y.Z`. Promote reviewed releases to `main` and synchronize `develop`.
