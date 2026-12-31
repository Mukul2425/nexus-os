# Connected workspace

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

The following paths start a separate workspace. Keep both settings on every restart. To upgrade an existing workspace, first follow the [backup and migration notes](../docs/V1.6.0.md#upgrade-and-recovery).

```bash
mkdir -p workspace
export DATABASE_URL=sqlite:///./workspace/nexus.db
export CHROMA_PATH=./workspace/chroma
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
