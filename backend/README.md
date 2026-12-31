# Connected workspace

Run a single local API and Next.js web app. Use Python 3.14 and Node.js 24. Start each terminal in the repository root. For an offline sample, use the [Docker demo](../README.md#try-the-guided-demo).

## Install

```bash
cd backend
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
test -f .env || cp .env.example .env
```

Set `GEMINI_API_KEY` in `backend/.env`. Only use data you have permission to share. Indexing and generation can consume provider quota.

## Choose your workspace once

**Upgrading from an earlier preview?** Skip initialization. Use [the paired upgrade procedure](#backup-and-upgrade) to copy your existing account and projects. If you already have `backend/workspace`, back it up, then restart normally.

For a **fresh installation only**, run this once from the repository root.

```bash
backend/.venv/bin/python backend/workspace.py --init --check
```

## Start or restart

In the API terminal run the same command on every release.

```bash
backend/.venv/bin/python backend/workspace.py
```

In another terminal, install and build the web app once per upgrade. On later restarts use `npm start` from `frontend`.

```bash
cd frontend
npm ci
npm run build
npm start
```

Open [Nexus OS](http://127.0.0.1:3000). Sign in with the username and password for this workspace. New users can **Create account** with a 3–64 character username and a 15–256 character password. [API documentation](http://127.0.0.1:8000/docs) is available locally.

## Where accounts live

The launcher pins both storage paths to this checkout, independent of the terminal directory, version number and any inherited `DATABASE_URL` or `CHROMA_PATH`. It checks for both SQLite files before migrations. A missing file stops startup. Direct `uvicorn` and Alembic commands can use different environment settings and bypass these checks.

| Mode | Web port | Local data |
|---|---|---|
| Connected app | 3000 | `backend/workspace/nexus.db` and `backend/workspace/chroma/` |
| Native invitation demo | 3616 | `backend/demo/` |
| Native connected pilot | 3616 | `backend/pilot/` |
| Guided Docker demo | 3018 | Named Docker volume `nexus-demo-180_store` |

Each store has separate accounts. A username can exist in multiple stores with different passwords or projects. Sessions expire after 12 hours. A restore clears sessions and preserves passwords. If sign-in fails, confirm the port, launch command and checkout before creating another account. Never post a password, database or backup in an issue.

## Backup and upgrade

Stop the API before copying. The SQLite database holds accounts, conversations and project history. Chroma holds the paired vectors. Keep them together. Store backups outside the checkout and protect them as private data.

For example, to move a v1.7 preview to this release, run the following from the repository root. Substitute the correct **source** directory for your installation. Use a fresh backup path and an unused destination. The commands refuse to overwrite existing directories.

```bash
mkdir -p "$HOME/nexus-backups"
backend/.venv/bin/python backend/storage.py backup backend/workspace_v170 "$HOME/nexus-backups/before-upgrade"
backend/.venv/bin/python backend/storage.py restore "$HOME/nexus-backups/before-upgrade" backend/workspace
backend/.venv/bin/python backend/workspace.py --check
```

For later backups, use `backend/workspace` as the source. To restore an existing backup, keep the stopped original directory elsewhere before restoring to a fresh destination. The native pilot uses the same procedure with `backend/pilot` or `backend/demo` as the destination. Never merge account tables from different installations.

The supported single-instance beta uses Alembic revision `160`. Do not run the launcher on a pre-identity database without an ownership migration. See the [pilot recovery notes](../docs/V1.6.0.md#upgrade-and-recovery) for older formats.
