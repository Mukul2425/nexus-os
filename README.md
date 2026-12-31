# Nexus OS

**Turn a roadmap and a GitHub revision into a development plan you can verify.**

[![Backend](https://github.com/Mukul2425/nexus-os/actions/workflows/backend.yml/badge.svg?branch=main)](https://github.com/Mukul2425/nexus-os/actions/workflows/backend.yml)
[![Web workspace](https://github.com/Mukul2425/nexus-os/actions/workflows/workspace.yml/badge.svg?branch=main)](https://github.com/Mukul2425/nexus-os/actions/workflows/workspace.yml)
[![Private pilot](https://github.com/Mukul2425/nexus-os/actions/workflows/pilot.yml/badge.svg?branch=main)](https://github.com/Mukul2425/nexus-os/actions/workflows/pilot.yml)
[![License](https://img.shields.io/badge/license-MIT-29695f)](LICENSE)

Nexus OS is a local AI workspace for developers returning to a project. Compare planned work with selected source files, open the exact lines behind a finding, and decide what to build next. Come back after a push to see which decisions, dependencies and milestones need another look.

[Try the demo](#try-the-guided-demo) · [Connect a repository](#run-v1100-locally) · [Private beta](docs/V1.10.0.md) · [Roadmap](ROADMAP.md) · [Contribute](CONTRIBUTING.md)

![Trail Notes sample project with two implemented milestones, one ready task and one waiting task](docs/screenshots/health.png)

## Try the guided demo

**The local demo runs offline after installation.** The demo needs Python 3 and Docker Compose. No Gemini key or GitHub sign-in is required. Run these commands from a terminal with Docker running.

```bash
git clone https://github.com/Mukul2425/nexus-os.git
cd nexus-os
python3 scripts/demo.py
```

1. Open [the demo](http://127.0.0.1:3018). Create an account with the invitation printed in the terminal.
2. Select **Explore demo** → **Open review**. Compare the two versions of the sample offline travel app.
3. Open **Implementation plan**. See why conflict detection comes before offline sync, then draft the next task.
4. Return to **Overview** → **Weekly report** to download the changes and outstanding risks.

Run `python3 scripts/demo.py stop` to stop the demo. The Docker volume retains accounts and projects. A new invitation is for new registrations. Existing users can sign in again. Demo mode disables external integrations.

## From evidence to action

| Question | What Nexus shows |
|---|---|
| What works today? | Each selected milestone is classified as implemented, partial, missing or unknown. Inspect cited lines at the pinned commit. |
| What did we decide? | Keep project decisions, versioned documents and memories together. Select context for a review and flag potentially conflicting choices. |
| What changed? | Compare saved reviews, check file revisions and inspect branch history on demand. |
| What comes next? | Inspect prerequisites, evidence gaps and possible regressions. Export a plan as Markdown or JSON, or edit a task before running it. |

## Find evidence before a review

Choose **Guided review** to search up to 16 files locally, inspect matching lines and trace imports. Nexus proposes excerpts for up to eight roadmap lines. Check what it found and what it missed before sending anything from those files to Gemini.

![Guided review showing a source match and the four proposed lines in a sample file](docs/screenshots/guided.png)

[See the walkthrough and limits](docs/V1.9.0.md). Full-file mode still accepts six files totaling 36,000 bytes. File suggestions and dependency hints can miss relevant code. An implementation finding alone cannot establish that tests passed or that a feature is deployed. Check the evidence before relying on it.

## Invite a tester

Run an [invitation-only HTTPS beta](docs/V1.10.0.md) from one Mac or Linux host. Testers can explore public GitHub repositories, download matching evidence and try the sample reviews. Each tester creates a separate beta account. The beta uses its own storage and disables model calls. The host must stay online.

<a id="run-v180-locally"></a>
<a id="run-v190-locally"></a>

## Run v1.10.0 locally

**Returning from a preview?** [Copy your existing workspace](backend/README.md#backup-and-upgrade) before first launch to keep your account and history.

For live GitHub and AI reviews, follow the [connected workspace setup](backend/README.md). Use Python 3.14 and Node.js 24. The web app connects to a single local API. The Docker demo and connected app have separate accounts.

To review Nexus itself, upload the [example roadmap](frontend/public/example-roadmap.md). In **GitHub**, choose **Try Mukul2425/nexus-os**, connect without a token and browse `main`. Select `backend/app/api/auth.py` and `backend/app/api/conversation.py`, then choose **Guided review**. Select the first two roadmap lines and click **Index and preview**. Check the proposed excerpts before choosing **Review these excerpts**.

**Data and cost.** GitHub access is read-only. Checking for changes and generating weekly reports do not call Gemini. Document indexing, connected AI reviews and reassessments send selected material to the provider and may incur charges. Full-file reassessment sends all selected files at the new revision and the affected roadmap lines. Only use material you have permission to share.

## Architecture

```mermaid
flowchart LR
  Browser --> Web["Next.js workspace"]
  Web --> API["FastAPI · private projects"]
  API --> DB[("SQLite · accounts and history")]
  API --> Index[("Chroma · document and memory vectors")]
  API --> Review["Review and task services"]
  Review --> MCP["Read-only MCP tools"]
  MCP --> GitHub
  Review --> Gemini
```

The application keeps the database and vector index together. Back up both before an upgrade. The beta targets one host and one API worker. [Independent user validation](ROADMAP.md) is the next milestone.

## Engineering and evaluation

Nexus began as a hands-on AI engineering project. The [learning roadmap](docs/LEARNING_ROADMAP.md) records the original goals, and the [engine history](docs/FOUNDATION.md) traces the implementation through v1.0.

- [Beta verification](docs/V1.10.0.md#verification) covers secure sessions, isolation, restarts and restoration.
- [Verification and benchmarks](docs/V1.9.0.md#verification) cover API tests, browser flows, public GitHub checks and recovery drills.
- [Pilot protocol](docs/V1.6.0.md#participant-protocol) describes how to measure accuracy, time saved and repeat use.
- [Changelog](CHANGELOG.md) tracks milestones. [MIT license](LICENSE) © Mukul Kumar.
