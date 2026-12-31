# Contributing to Nexus OS

Start with the [local setup](backend/README.md). For a product change, branch from `develop` and open a pull request against `develop`. Use `feature/` for new work and `fix/` for bug fixes. Release work goes through a `release/` branch into `main`.

## Verify a change

With Python 3.14, Node.js 24 and Chrome installed, run from the repository root.

```bash
(cd backend && .venv/bin/python -m pip check && .venv/bin/python -m pytest -q)
(cd frontend && npm ci && npm run check && npm run build && npm test)
backend/.venv/bin/python scripts/check_recovery.py
```

The default tests use disposable storage and simulated inference. The recovery drill needs free local ports 3515 and 8515. Keep live provider evaluations separate and document their cost and inputs.

## Pull requests

- Describe the user-facing change, tests run and remaining limitations. Include screenshots for visible changes.
- Add regression coverage for defects. For storage changes, explain how existing workspaces are upgraded and restored.
- Keep private workspaces, provider credentials, access tokens, backups and participant feedback out of commits and screenshots.
- Use synthetic fixtures when reporting bugs. Report sensitive issues privately to the maintainer.
