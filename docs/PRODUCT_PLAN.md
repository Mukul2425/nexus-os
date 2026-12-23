# Nexus OS | Product assessment and proposed release plan

Reviewed at `dbdf918` on `feature/api-identity`. This proposal leaves the v1.0 milestone history intact. The durations and targets below are planning estimates for one developer.

## The product to ship

**Help a developer return to a project, see which roadmap commitments the code supports, and decide what to build next.** Start with people maintaining one or more repositories who lose time reconstructing context between work sessions. Use Nexus itself as the first project.

The first visit should save time reading code and documents. The second visit should be better because Nexus remembers decisions, shows what changed and retires completed work. That second visit is the best test of the value of persistent memory.

### What the user does

1. Sign in, create a private project, choose one repository and branch, and upload a Markdown or text roadmap. Confirm the milestones Nexus extracted. Save an optional decision such as “Keep GitHub access read-only until the pilot ends.”
2. Click **Review progress**. Nexus records the commit, roadmap version, selected decisions and coverage. It compares each milestone with implementation and test evidence. A user can ask follow-up questions about the same snapshot.
3. Inspect a saved report. Open the exact cited lines or document passage, correct a finding, accept or dismiss suggested work and export a short Markdown sprint plan.
4. Return after a merge. Run again and see what changed, which decisions still apply, what remains uncertain and the next three tasks with acceptance tests. Each correction stays attributable to the user and can be revised.

**Example from this review**

| Commitment | Finding | Evidence | Next action |
|---|---|---|---|
| Use prior decisions and project docs together | Partial | [Agent observations](https://github.com/Mukul2425/nexus-os/blob/dbdf918a953aeb407ae4977abe82cf24902202a4/backend/app/services/agent/service.py#L1191) become system messages. [Gemini conversion](https://github.com/Mukul2425/nexus-os/blob/dbdf918a953aeb407ae4977abe82cf24902202a4/backend/app/services/llm/gemini.py#L68) retains only the last one. | Preserve both inputs and test both retrieval orders at the provider boundary. |
| Use the latest roadmap | Partial | [Document indexing](https://github.com/Mukul2425/nexus-os/blob/dbdf918a953aeb407ae4977abe82cf24902202a4/backend/app/services/rag/vector_store.py#L15) keys chunks by filename and position. A second upload returned success while the original text remained. | Version uploads and switch to the new version only after indexing succeeds. |
| Users can sign in to a deployed app | Unverified | The [application entry point](https://github.com/Mukul2425/nexus-os/blob/dbdf918a953aeb407ae4977abe82cf24902202a4/backend/app/main.py) registers no sign-in flow. This review had no running deployment to inspect. | Demonstrate two isolated accounts on a staging URL. |

A report must distinguish **implemented**, **partial**, **missing** and **unknown**. Define evidence requirements per milestone. A source file can establish that code exists. A green test requires a test result. A live feature requires runtime evidence. Only mark something missing within a clearly defined, inspected scope. Use unknown when coverage or access is insufficient. Show the branch prominently. In this repo choosing the default branch would change the entire assessment.

## What exists today

| Area | Verified in this revision | Gap to close |
|---|---|---|
| Backend | FastAPI, SQLAlchemy, SQLite, request correlation, Gemini provider, chat and text streaming. The OpenAPI schema exposes ten operations. | Creation is the only conversation management endpoint. Add list, history and deletion. Streaming omits the tool loop and structured sources. |
| Knowledge | UTF-8 Markdown and text ingestion, chunking, embeddings, Chroma search and document/chunk identifiers. | No document catalog, version history, deletion or reliable replacement. Upload reads the entire file and embeds each chunk separately. |
| Memory | SQL CRUD, extraction, filtering, deduplication and semantic lookup. SQL rechecks the existence of vector hits. | Index updates can fail after a successful save. Add retry and reconciliation. Separate approved project decisions from inferred preferences. |
| Agent | Bounded sequential loop, calculator, time, memory, retrieval, step and tool limits, logging and execution IDs. | [Planner](https://github.com/Mukul2425/nexus-os/blob/dbdf918a953aeb407ae4977abe82cf24902202a4/backend/app/services/agent/planner.py) splits phrasing. Progress advances with actions. [Run](https://github.com/Mukul2425/nexus-os/blob/dbdf918a953aeb407ae4977abe82cf24902202a4/backend/app/services/agent/service.py#L124) starts with the task alone and does not load the conversation or persist the run. A completed step does not prove a milestone was verified. |
| Identity and delivery | The local identity branch and remote develop point to the same commit. | No user or project owner on stored data. No frontend, MCP client, tracked CI workflow, migrations or deployment configuration found. |
| Project visibility | GitHub's default branch was main at `c195d4c`. Its tree contains documentation and metadata only. | Visitors miss the backend. Reconcile main and develop through a reviewed release PR, preserving main-only files. Give the README a runnable quickstart, demo, limitations and evaluation results. |

### Checks and their limits

Tests ran on an isolated export of the committed backend with Python 3.14.2, the existing virtual environment, temporary data stores and a dummy API key. No live model quality run was performed.

| Check | Observed result | Interpretation |
|---|---|---|
| Unmodified pytest suite offline | 165 passed, 6 failed. All six reached the Google embedding call. | Five chat/tool tests and one generation runner test depend on network access. |
| Temporary stub for the Google embedding call | 171 passed, 23 calls intercepted. | The suite can run locally with a test fixture. This does not validate retrieval accuracy. |
| Agent observations passed through Gemini request conversion | Memory then document lost memory. Reversing the order lost the document. | Fix the request representation before adding a third source. |
| FastAPI test client with real local Chroma and stub embeddings | Uploading changed content under the same name twice returned 200 twice. Chroma retained the first text. Empty text and unsupported PDF each returned 500. | A user can unknowingly get a plan based on obsolete evidence. The [document API test file](https://github.com/Mukul2425/nexus-os/blob/dbdf918a953aeb407ae4977abe82cf24902202a4/backend/tests/integration/test_document_api.py) is empty. |
| [Saved agent report](https://github.com/Mukul2425/nexus-os/blob/dbdf918a953aeb407ae4977abe82cf24902202a4/backend/evaluation/agent/report.json) | 9/10 passed. The memory task returned no memories. | The runner uses application storage. Seed a known decision and check its ID and use before diagnosing retrieval quality. |
| Synthetic negative control | An unrelated document and the answer “The moon is made of cheese” passed all three RAG-required cases with the expected action sequence. | [Scoring](https://github.com/Mukul2425/nexus-os/blob/dbdf918a953aeb407ae4977abe82cf24902202a4/backend/evaluation/agent/evaluator.py#L283) rewards nonempty answers without required keywords and the presence of any retrieved document. The [mixed case](https://github.com/Mukul2425/nexus-os/blob/dbdf918a953aeb407ae4977abe82cf24902202a4/backend/evaluation/agent/tasks.json#L131) requires only retrieval and an answer. |

The [older RAG baseline](https://github.com/Mukul2425/nexus-os/blob/dbdf918a953aeb407ae4977abe82cf24902202a4/backend/evaluation/BASELINE.md) reports 100% Hit@3 on a small corpus and 60% deterministic groundedness on five prepared examples. It recommends 512/100 chunking and top 3. The application uses 1000/200 and top 5. Compare both against real project questions with the same filters before changing defaults. Keep retrieval hit rate, factual support and task completion separate.

## Implementation sequence

Keep the current FastAPI application and provider abstraction. Bring a small GitHub integration forward so the first pilot can test the reason to return. Start with a local fixture so GitHub setup cannot delay testing the report. Durations assume roughly 12–15 focused hours per week, a managed sign-in service, a simple web client and one deployment. Re-estimate after the first usable report.

| Milestone | Time | Deliverable and exit test |
|---|---|---|
| **v1.0.1 — Reliable baseline** | 1 week | Fix combined context, offline tests and upload errors. Reject ambiguous repeat uploads until versioning ships. Run a clean install in CI. The unrelated-answer control fails and both evidence orders pass. |
| **v1.1 — Private projects** | 2–3 weeks | Add migrations, sign-in, project ownership, scoped SQL and vectors, versioned documents and conversation history. Two accounts and two projects with identical filenames return only their own data through every API and retrieval path. |
| **v1.2 — First review** | 2 weeks | Implement a project page, upload and decision controls, saved review, evidence links, corrections and Markdown export. Start with a small curated repo snapshot and roadmap. A developer can review Nexus, reload the page and reopen the same result. |
| **v1.3 — Connected private beta** | 2–3 weeks | Connect one selected GitHub repo read-only through MCP. Deploy behind sign-in with quotas, monitoring, backup and restore. Review a pinned revision, then revoke access and verify the next run stops cleanly. |
| **v1.4 — Return visits** | 2 weeks | Compare runs by stable milestone ID, show changes and unresolved decisions, support follow-up chat and measure usefulness. Five developers try their own projects over two weeks. |
| **v1.5 — Release candidate** | 1–2 weeks | Fix the most frequent observed failures, repeat evaluation and restore drills, publish a working demo and setup guide, and decide whether usage justifies expansion. |

**Allow 10–13 weeks for a tightly scoped pilot.** The largest uncertainties are GitHub authorization, evidence quality on unfamiliar repositories and the time needed to recruit testers. If time runs short, limit repository size and use a user-selected set of files. Preserve the complete workflow, isolation and evidence checks. The first usable demo is v1.2. The first test of recurring value is v1.4.

### First five pull requests

1. **Reproducible tests.** Declare `python-multipart` in [requirements](https://github.com/Mukul2425/nexus-os/blob/dbdf918a953aeb407ae4977abe82cf24902202a4/backend/requirements.txt). It is installed locally but missing from the file. Configure temporary SQL and Chroma paths before imports, fake embeddings by default and split live evaluations into an opt-in command with seeded data. Run the default suite without credentials or network dependencies.
2. **Preserve evidence.** Keep one trusted instruction and represent observations as ordered, labeled data. Validate the actual provider payload for memory → document, document → memory, repeated retrieval and a tool result. Add a fixture where the correct recommendation depends on both a roadmap and a prior decision. Reject unsupported answers even when the tool order is correct.
3. **Document contract.** Limit bytes and chunks before embedding. Return actionable 4xx errors for empty, unsupported, invalid or oversized input. Test re-upload, identical content and indexing failure. Initially return a conflict on ambiguous replacement. Add durable versioning with project ownership.
4. **Identity and migrations.** Introduce Alembic and a verified identity dependency. Create private projects, attach conversations, documents, memories and runs to projects and scope every repository method. Back up existing data and require explicit ownership mapping for legacy rows. Keep unassigned records and old vectors inaccessible and rebuild indexes from verified sources.
5. **Enforce isolation end to end.** Check access before chat, stream and agent execution. Filter vectors by project before ranking, verify source ownership and current version in SQL, and scope memory deduplication. Test list, fetch, edit, delete, identical names, stale vectors and attempted access from another account. Assert foreign content never enters the outgoing model request. Follow [OWASP authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### How to build the review

- **Storage.** Keep SQL as the authority for projects, source versions, confirmed decisions, runs, findings and evidence. Retain original uploads privately for reindexing. Use opaque version and chunk IDs. Index a replacement fully before activating it. Preserve links to historical versions until deletion. On deletion remove derived content or redact linked reports. Keep Chroma for the single-instance pilot. Consider PostgreSQL with pgvector if operating two stores or multiple replicas becomes a measured problem.
- **Execution.** Add a review service with explicit stages for scope, collection, comparison, evidence checks and saving. Use the existing agent for bounded lookups. The application owns access, budgets, required stages and final status. Persist the run before work begins. Record progress, failures and retries. Start with polling. On restart, mark interrupted work and allow an idempotent retry.
- **Evidence.** Save the commit SHA, file path and line range, document version and chunk, or approved decision ID. Ask the model to cite only supplied IDs. Validate that each ID exists and belongs to the snapshot. Check the substance of claims separately through labeled examples and human review. Show unavailable sources and incomplete coverage in the report.
- **GitHub.** Start with a branch picker, tree listing, selected files and relevant tests, with explicit file and token budgets. Use the [official GitHub MCP server](https://github.com/github/github-mcp-server#read-only-mode) in read-only mode with a small tool allowlist and repository-scoped authorization. Bind each connection to its owner. Keep credentials outside prompts and logs. Treat repository content as untrusted data. No issue creation, pushes or execution of downloaded code in this release.
- **Operations.** Deploy one web client and one API with durable storage. Add health checks, request and run IDs, redacted errors, per-user quotas, explicit provider deadlines and token/cost accounting. Return safe progress summaries to the UI in place of raw agent observations. Measure time and spend per completed review. Test a restore before inviting users.

## Release decision

These are proposed targets to test with a small pilot. None are claimed as achieved.

| Question | Proposed evidence |
|---|---|
| Can people trust the report? | Build 30 labeled milestone cases across at least three repositories. Require at least 27 correct status labels, no unsupported “implemented” labels and at least 95% of factual claims supported by their cited passages on human review. Include missing access, stale documents and contradictory evidence. |
| Does memory improve the next review? | Run paired examples with and without a confirmed decision. At least 9 of 10 applicable decisions influence the recommendation correctly. Deleted and unrelated decisions never appear in the test set outputs. |
| Can users delegate the task safely? | Pass the isolation suite, revoked-access test, upload deletion test, timeout and recovery tests, and backup restore. Verify a saved report remains accessible only to its owner. |
| Does it save work? | Measure the time from opening a project to accepting a next task, including verification and correction. Compare with each developer’s usual process on a comparable milestone. Aim for a 30% median reduction. |
| Is it worth returning to? | At least three of five pilot users independently run a second review within 14 days and act on one suggested task. Record why others stopped. Treat this as an early signal, not market validation. |

If reports are accurate but users do not return, observe their next planning session before adding more capabilities. If they return but cannot trust statuses, improve source coverage and evidence checks. Defer additional providers, team permissions, generic MCP browsing, autonomous writes and multi-agent orchestration until a specific repeated need emerges.
