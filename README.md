# Financial Compliance Auditor

Implements the build plan in `financial-compliance-auditor-plan.md`: a single
orchestrator agent calling five tools (PDF extract, CSV parse, policy RAG,
deterministic rule engine, report generation). The LLM extracts structure and
narrates; it never does the arithmetic or pass/fail judgment — `compliance_auditor/rules_engine.py`
does that in plain code.

## Setup

```
pip install -r requirements.txt
set ANTHROPIC_API_KEY=sk-...   # only needed for LLM-backed steps (PDF policy ingestion,
                                # PDF expense table mapping, and the chat agent)
```

## Try it without an API key (deterministic core only)

```
python cli.py load-rules-json sample_data/sample_rules.json
python cli.py ingest-expenses sample_data/sample_expenses.csv --file-type csv
python cli.py audit
python cli.py report
python cli.py ask "why was e2 flagged"
python cli.py ask "show all meals violations"
python cli.py ask "what needs review"
```

This runs the full pipeline end-to-end on `sample_data/`, including the
boundary cases from the plan: exact-limit pass ($75.00), one-cent-over
violation ($75.01), missing receipt above threshold, multi-currency
conversion before comparison, unrecognized currency -> needs_review, and
policy-gap category -> needs_review.

## With an API key (full pipeline incl. PDF policy ingestion)

```
python cli.py ingest-policy path/to/policy.pdf
python cli.py ingest-expenses path/to/expenses.csv --file-type csv
python cli.py audit
python cli.py report --output compliance_report.pdf
python cli.py agent      # interactive chat with the orchestrator agent
```

## Tests

```
python -m pytest tests/ -q
```

Covers the boundary conditions called out in the plan section 5 (exact
limit, off-by-a-cent, missing receipt, unrecognized currency, policy gap,
multi-currency conversion, citation presence).

## Layout

- `compliance_auditor/models.py` — PolicyRule / ExpenseLine / Finding schema (plan section 2)
- `compliance_auditor/storage.py` — SQLite session store
- `compliance_auditor/currency.py` — fixed-rate normalization, decided once
- `compliance_auditor/category_classify.py` — ambiguous-category tie-break rule
- `compliance_auditor/pdf_extract.py` — heading-based policy chunking + PDF table extraction
- `compliance_auditor/csv_parse.py` — CSV -> ExpenseLine
- `compliance_auditor/llm_extract.py` — constrained (forced tool-call) structured extraction
- `compliance_auditor/rag.py` — TF-IDF retrieval scoped by category
- `compliance_auditor/rules_engine.py` — the deterministic credibility layer
- `compliance_auditor/report.py` — PDF report artifact
- `compliance_auditor/qa.py` — lookup-based follow-up Q&A over the Finding store
- `compliance_auditor/orchestrator.py` — single tool-calling agent wiring it all together
- `cli.py` — command-line entrypoint
