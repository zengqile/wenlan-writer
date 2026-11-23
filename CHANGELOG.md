# Changelog

All notable changes to WenLan are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.9.0] — 2026-12-02

### Added
- Three-node LangGraph pipeline: framework → materials → validation.
- Hybrid retrieval (BM25 + character TF-IDF + keyword coverage) scoped by tenant.
- Python rule engine plus model rule self-test with one-shot targeted revision.
- React writing studio, conversation workspace, source library, and history.
- SSE stage events, Markdown/plain-text export, three demo tenants with 24 source documents.
- CI, Docker Compose, one-command start scripts, and architecture/API docs.

### Changed
- Replaced the early single-prompt generator with genre-specific structures and constraints.
- Tightened tenant filters on conversations, runs, documents, and retrieval.

### Known limitations
- Demo tenant selection uses an `X-Tenant-Id` header; production needs an authenticated gateway.
- Local retrieval is designed for small and medium corpora, not millions of chunks.

## [0.6.0] — 2026-10-18

### Added
- Multi-tenant schema and request dependency.
- Evidence panel with citation jump-back.
- Source library ingestion with automatic chunking.

## [0.4.0] — 2026-09-12

### Added
- First working LangGraph pipeline.
- Genre taxonomy for notices, reports, speeches, summaries, plans, requests, research, and press releases.
- Deterministic local composer so the app runs without an API key.

## [0.2.0] — 2026-08-22

### Added
- FastAPI skeleton, SQLite schema, seed data.
- Initial writing prompt and document model.

## [0.1.0] — 2026-08-14

### Added
- Repository bootstrap, product note, and technical spike.
