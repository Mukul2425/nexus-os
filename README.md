# Nexus OS

Nexus OS helps you check a roadmap against a selected GitHub revision or an uploaded snapshot. Compare saved reviews, inspect source lines, record engineering decisions and turn the next actions into editable tasks. Each private project also has streaming chat, versioned documents, memories and bounded agent tasks.

[v1.8.0 project intelligence](docs/V1.8.0.md) · [v1.7.0 repository planning and evaluation](docs/V1.7.0.md) · [v1.6.0 pilot guide](docs/V1.6.0.md) · [v1.5.0 release candidate](docs/V1.5.0.md) · [Continuity](docs/V1.4.0.md) · [Connected beta](docs/V1.3.0.md) · [Previous workspace release](docs/V1.2.0.md) · [Product plan](docs/PRODUCT_PLAN.md) · [API and identity](docs/V1.1.0.md) · [Reliability baseline](docs/V1.0.1.md)

![Nexus OS progress dashboard with sample findings](docs/screenshots/health.png)

## Try the guided demo

With Docker Compose and Python 3 installed, run `python3 scripts/demo.py` from the repository root. Open [the local demo](http://127.0.0.1:3018), create an account with the printed invitation and select **Explore demo**. No Gemini key or GitHub login is needed. The first build downloads dependencies. **Open review** shows how two sample snapshots differ. **Draft task** lets you edit a suggested change. External operations are disabled in this mode.

Run `python3 scripts/demo.py stop` to stop the demo. Its separate Docker volume retains accounts and projects. Each launch creates a fresh invitation for registration.

## Check what changed

In **Overview**, inspect **Project health** and open **Weekly report** for a local text download. Both work with saved reviews and the guided demo.

In a saved GitHub review, choose **Check for changes** while connected to the same repository. See which selected files and milestones may be affected. **Show commit summary** reads branch history. Neither action calls Gemini. **Reassess affected lines** sends all previously selected files at the checked revision and just the affected roadmap lines to Gemini, consumes quota and saves another review.

## Turn a review into a plan

Open a saved review and choose **Implementation plan**. See which tasks are ready, which need earlier work and which have unresolved dependencies. The demo includes two linked tasks. Choose **Draft task** to edit the next step or export the sequence as Markdown or JSON.

For GitHub reviews, browse a pinned branch, select roadmap lines and inspect the suggested files. Confirm the selection before running the review. To declare dependencies, give a prerequisite an ID like `[AUTH] Register an account` and reference it in a later line like `[HOME] Display a private dashboard [depends: AUTH]`. See the [planning guide](docs/V1.7.0.md) for scope and limitations.

## Evaluate a review

Open a saved report and choose **Evaluate review**. Check the cited code, judge how useful selected decisions were and optionally record comparative times. **Pilot** shows project totals and exports counts without notes, project names or source code. You can practice on the guided sample. Its two built-in reviews are excluded from results.

With both apps installed and the web app built, run `backend/.venv/bin/python scripts/pilot.py` from the repository root for the invitation-only local demo without Docker. Use [the pilot guide](docs/V1.6.0.md) for a connected trial, reporting and recovery.

## Run v1.8.0 locally

Use Python 3.14 and Node.js 24. Start each terminal in the repository root. The pilot uses one API process and one Next.js process on loopback.

### Terminal 1 · API

```bash
cd backend
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

If `backend/.env` is absent, copy `backend/.env.example` to it. Set `GEMINI_API_KEY` in the backend only. Indexing and generation send data to Gemini and may consume quota. Use material you have permission to share.

The following paths start a separate workspace. Keep both settings on every restart. To upgrade an existing workspace, first follow the [backup and migration notes](docs/V1.6.0.md#upgrade-and-recovery).

```bash
mkdir -p workspace_v180
export DATABASE_URL=sqlite:///./workspace_v180/nexus.db
export CHROMA_PATH=./workspace_v180/chroma
python -m alembic upgrade head
python -m alembic check
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Terminal 2 · Web workspace

```bash
cd frontend
npm ci
npm run build
npm start
```

Open [Nexus OS](http://127.0.0.1:3000) and select **Create account**. Use a 3–64 character username with ASCII letters, numbers, periods, hyphens or underscores and a password of 15–256 characters.

1. Choose **New project**, name it and select **Create project**.
2. Open **GitHub** → **Try Mukul2425/nexus-os** → **Connect repository**. Leave the token blank. Choose **develop**, click **Browse files** and select `backend/app/api/auth.py` and `backend/app/api/conversation.py`.
3. Upload [the example roadmap](frontend/public/example-roadmap.md) or choose an existing document. Select milestones, check the pinned revision and click **Run review**. Document indexing and live AI reviews consume provider quota.
4. Open the cited GitHub lines, record your assessment and export Markdown. Reopen the saved report from **Reviews** even after disconnecting. You can still use two uploaded documents through **New review**.

5. After a commit, select **Check for changes**. To change the scope, select **Review branch again** and **Browse files**. Open **Overview** to see progress and draft the next task.

See the [return visit walkthrough](docs/V1.4.0.md#try-a-return-visit) for comparisons, saved discussions and decisions. The [connected beta guide](docs/V1.3.0.md) covers read-only access, private invitations, limits, [Docker Compose](docs/V1.3.0.md#run-the-packaged-beta), recovery and [testing without model charges](docs/V1.4.0.md#evaluation). The pilot runs locally. The API is available at [interactive docs](http://127.0.0.1:8000/docs) during direct startup.

---

# Nexus OS Roadmap

## Vision

Nexus OS is evolving from a simple LLM backend into a modular AI application platform.

```text
Chat
  ↓
Conversation
  ↓
Observability
  ↓
Production Hardening
  ↓
Provider Abstraction
  ↓
RAG
  ↓
RAG Evaluation
  ↓
Tool Calling
  ↓
Memory
  ↓
Agentic Orchestration
```

---

# Completed Milestones

## v0.1 — Backend Foundation

**Status: ✅ Complete**

* FastAPI backend
* Gemini integration
* Chat API
* Multi-turn interaction
* Streaming responses
* Initial project architecture

---

## v0.2 — Session Management

**Status: ✅ Complete**

* SQLite
* SQLAlchemy
* Conversation model
* Message model
* Conversation repositories
* Message repositories
* Conversation service
* Persistent conversation history

---

## v0.3 — Logging & Observability

**Status: ✅ Complete**

* Centralized logging
* Request IDs
* Request middleware
* Latency logging
* LLM operation logging
* Streaming observability
* Correlated request logging

---

## v0.4 — Production Hardening

**Status: ✅ Complete**

* Pydantic Settings
* Environment configuration
* `.env` support
* Centralized exceptions
* Standardized API errors
* Provider failure handling
* Test infrastructure

---

## v0.5 — LLM Provider Abstraction

**Status: ✅ Complete**

* `LLMProvider`
* Gemini provider
* Provider factory
* Provider-neutral errors
* Normal generation
* Streaming generation
* Provider tests

---

## v0.6 — RAG Foundation

**Status: ✅ Complete**

* Document ingestion
* Text chunking
* Embeddings
* ChromaDB
* Semantic retrieval
* Context assembly
* Source attribution
* RAG observability

---

## v0.7 — RAG Evaluation

**Status: ✅ Complete**

* Evaluation dataset
* Retrieval evaluation
* Hit@K
* Top-K experiments
* Chunk-size experiments
* Generation evaluation
* Groundedness evaluation
* Failure analysis
* Evaluation observability

---

## v0.8 — Tool Calling

**Status: ✅ Complete**

* Tool definitions
* Tool calls
* Tool results
* Tool registry
* Tool executor
* Calculator tool
* Time tool
* Tool error handling
* Gemini function calling
* Tool execution loop
* Maximum tool-call protection
* RAG + tools compatibility

Tool-aware streaming was intentionally deferred because the existing streaming abstraction currently produces plain text events.

---

## v0.9 — Memory Foundation

**Status: ✅ Complete**

### Memory

* SQLAlchemy memory model
* UUID memory IDs
* Semantic and episodic memory
* Importance scoring
* Memory timestamps
* Indexed database records

### CRUD

* Create
* Read
* List
* Update
* Delete
* Pagination
* Validation
* Error handling

### Extraction

* Memory candidate schema
* LLM extraction
* Confidence scoring
* Importance scoring
* Memory classification
* Malformed-output handling

### Eligibility

* Confidence filtering
* Blank-content rejection
* Invalid-type rejection
* Question filtering
* Temporary-request filtering
* Small-talk filtering
* Inference rejection

### Deduplication

* Content normalization
* Whitespace normalization
* Punctuation normalization
* Duplicate detection
* Duplicate persistence prevention

### Vector Memory

* ChromaDB memory collection
* Existing embedding infrastructure
* Memory embeddings
* Metadata linking
* Vector update
* Vector deletion
* Semantic search
* Distance thresholding

### Conflict Detection

* Related-memory retrieval
* Semantic conflict detection
* LLM conflict classification
* Failure-safe behavior

Automatic conflict resolution is intentionally deferred.

### Retrieval

* Semantic memory retrieval
* Configurable top-K
* Distance filtering
* Stale-vector handling
* SQLite source-of-truth lookup
* Retrieval observability

### Chat Integration

* Memory retrieval in `/chat`
* Memory retrieval in `/chat/stream`
* Post-generation memory extraction
* RAG compatibility
* Tool compatibility
* Failure isolation

### Testing

108 tests passed at v0.9. See the [current validation results](docs/V1.8.0.md#verification).

---

# Current Architecture

```text
                         ┌─────────────┐
                         │    User     │
                         └──────┬──────┘
                                │
                                ▼
                         ┌─────────────┐
                         │   FastAPI   │
                         └──────┬──────┘
                                │
                                ▼
                    ┌──────────────────────┐
                    │ ConversationService │
                    └───────┬─────┬────────┘
                            │     │
             ┌──────────────┘     └──────────────┐
             ▼                                   ▼
      ┌─────────────┐                     ┌─────────────┐
      │ Conversation│                     │    Memory   │
      │   History   │                     │   System    │
      └──────┬──────┘                     └──────┬──────┘
             │                                   │
             ▼                                   ▼
         SQLite                              SQLite
                                                 │
                                                 ▼
                                            ChromaDB

                    ┌─────────────┐
                    │     RAG     │
                    └──────┬──────┘
                           │
                           ▼
                       ChromaDB

                            │
                            ▼
                    ┌─────────────┐
                    │   Context   │
                    │   Builder   │
                    └──────┬──────┘
                           │
                           ▼
                    ┌─────────────┐
                    │ LLM Provider│
                    └──────┬──────┘
                           │
                           ▼
                    ┌─────────────┐
                    │    Tools    │
                    └─────────────┘
```

---

# v1.0 — Agentic Orchestration

**Status: Completed**

The next major milestone will focus on orchestrating the capabilities already built.

Potential areas:

* Agent state
* Planning
* Tool selection
* Multi-step execution
* Task decomposition
* Agent execution loop
* Memory usage during execution
* RAG usage during execution
* Tool usage during execution
* Agent failure recovery
* Execution limits
* Agent evaluation

The goal is not to create a complex autonomous system immediately.

The goal is to build a **controlled, observable, testable agent execution loop**.

---

# Deferred / Future Work

The following are intentionally not part of the current roadmap milestones unless justified by future requirements:

* Automatic memory conflict resolution
* Graph-based memory
* Multi-agent memory
* Cognitive memory simulation
* Reinforcement-learning memory
* Multiple vector databases
* Enterprise privacy platform
* Complex autonomous behavior
* Frontend before the core AI architecture is mature

Future features should be driven by actual system requirements and evaluation results rather than complexity for its own sake.


## V- 1.0.0
### Architecture

```text
                         ┌──────────────┐
                         │     User     │
                         └──────┬───────┘
                                │
                                ▼
                         ┌──────────────┐
                         │   FastAPI    │
                         └──────┬───────┘
                                │
                                ▼
                    ┌────────────────────────┐
                    │      AgentService      │
                    │                        │
                    │   Agent State          │
                    │   Planner              │
                    │   Execution Loop       │
                    │   Safety Limits        │
                    └───────────┬────────────┘
                                │
              ┌─────────────────┼─────────────────┐
              │                 │                 │
              ▼                 ▼                 ▼
        ┌──────────┐      ┌──────────┐      ┌──────────┐
        │  Memory  │      │   RAG    │      │  Tools   │
        └────┬─────┘      └────┬─────┘      └────┬─────┘
             │                 │                 │
             └─────────────────┼─────────────────┘
                               │
                               ▼
                       ┌──────────────┐
                       │ LLM Provider │
                       └──────┬───────┘
                              │
                              ▼
                       ┌──────────────┐
                       │ Agent Result │
                       └──────────────┘
```