# Remaining Work — Financial Compliance Auditor

Status as of 2026-07-01: core pipeline complete, 8/8 tests passing, runs offline.
This document lists what is left, in priority order, with acceptance criteria.

---

## P0 — Correctness (do these first)

### 1. Decide & fix the audit ↔ RAG wiring — DONE (2026-07-01)
**Was:** `retrieve_policy_chunks` was never used by `run_compliance_audit`; the audit
pulled rules straight from `store.rules_for_category()`, so retrieval was decorative.
**Resolution:** Chose option (a). Added `rag.scope_rules_by_retrieval()`, which narrows
each category's candidate rules to those whose `source_chunk_id` is among the chunks RAG
retrieves for that category. Wired into both `orchestrator._run_compliance_audit` and
`cli.cmd_audit`. Safe fallbacks: passthrough when there is no chunk index (the offline
JSON-rules flow) and per-category fallback when retrieval surfaces no backing chunk, so
the audit never loses policy coverage. Covered by `tests/test_rag.py`.

### 2. Per-day / per-trip aggregation
**Problem:** Per-day limits are checked per-line. Two $40 meals on one day both pass a
`$75/day` cap. (Honestly documented in `rules_engine.py:11`, but it's the main feature gap.)
**Action:** Add a grouping pass (by `employee + date` for per-day, `employee + trip_id`
for per-trip) that sums base-currency amounts before comparison; attribute the violation
to the line that crosses the threshold.
**Files:** `compliance_auditor/rules_engine.py` (+ new helper), `models.py` if a day-total
entity is needed.
**Acceptance:** New tests: two lines summing over a per-day cap → violation; under → pass.

---

## P1 — Test coverage

### 3. Backfill unit tests for untested modules
Currently only `rules_engine` is tested.
  - `currency.py` — known rate, unknown currency → None.
  - `category_classify.py` — single match, multi-signal priority ("Uber to client
    dinner" → meals), no match → None.
  - `csv_parse.py` — well-formed row, missing/garbage fields.
  - `rag.py` — heading match preferred, TF-IDF fallback, empty index.
  - `qa.py` — "why was X flagged" returns the stored reason/citation.
  - `orchestrator.py` — tool dispatch + agent loop with the Anthropic client **mocked**
    (no live API calls in tests).
**Acceptance:** `pytest -q` covers every module; CI-able without an API key.

---

## P2 — Hygiene & reproducibility

### 4. Resource & repo hygiene
  - Close `Store` in every CLI command (context manager or explicit `.close()`).
  - Add `.gitignore` (`__pycache__/`, `*.pyc`, `.pytest_cache/`, `compliance.db`,
    `compliance_report.pdf`).
  - Pin versions in `requirements.txt`.
  - Add a minimal CI workflow (lint + `pytest`) if this goes to a git remote.
**Acceptance:** Clean `git status` on generated artifacts; `pytest` green in CI.

---

## P3 — Polish / stretch

### 5. Outputs & history
  - Machine-readable findings export (JSON/CSV) alongside the PDF report.
  - Store audit-run metadata (timestamp, source filenames) to enable
    run-over-run comparison.
  - Optional: severity-weighted summary / dashboard view in the report.

---

## Suggested execution order
1 → 4 (quick, low-risk) → 2 (main feature) → 3 (lock it in with tests) → 5 (as time allows).
