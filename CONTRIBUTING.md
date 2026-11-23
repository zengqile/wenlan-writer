# Contributing

Thanks for taking a look at WenLan. This is a small, opinionated project; the following keeps changes easy to review.

## Development

```bash
# backend
python -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd backend && ../.venv/bin/python -m pytest -q

# frontend
cd frontend
npm install
npm run build
```

For UI work, run the API on `:8000` and Vite on `:5173`; the proxy is already configured.

## Pull requests

- Keep the three-node graph linear unless a new node has a clear, testable responsibility.
- Any query that touches tenant data must include `tenant_id`; add a test for cross-tenant access when touching routes or repositories.
- Add or update a rule test when changing validation behaviour.
- Run `python -m pytest -q` and `npm run build` before opening a PR.

## Commit style

Use conventional prefixes such as `feat:`, `fix:`, `docs:`, `test:`, `chore:`. Chinese or English bodies are both fine.

## Security

Please do not open a public issue for a vulnerability. See [SECURITY.md](SECURITY.md).
