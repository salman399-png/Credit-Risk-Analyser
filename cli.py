"""Command-line entrypoint for the financial compliance auditor.

Subcommands map onto the pipeline steps in the build plan:
  load-rules-json   load a hand-authored rules JSON (offline, no LLM/API key needed)
  ingest-policy     extract PolicyRule objects from a policy PDF (needs ANTHROPIC_API_KEY)
  ingest-expenses   parse a CSV/PDF expense report into the store
  audit             run the deterministic rule engine over stored expenses
  report            generate the PDF compliance report from stored findings
  ask               answer a follow-up question from the existing Finding store
  agent             interactive chat with the single orchestrator agent (needs API key)
"""
from __future__ import annotations

import argparse
import json
import sys

from compliance_auditor import csv_parse, pdf_extract, qa, rag, report, rules_engine
from compliance_auditor.models import Category, PolicyRule
from compliance_auditor.rag import PolicyIndex
from compliance_auditor.storage import Store


def cmd_load_rules_json(args):
    store = Store(args.db)
    with open(args.rules_json) as f:
        raw_rules = json.load(f)
    for r in raw_rules:
        store.add_rule(PolicyRule.from_dict(r))
    print(f"Loaded {len(raw_rules)} rules into {args.db}")


def cmd_ingest_policy(args):
    from compliance_auditor import llm_extract  # imported lazily: needs ANTHROPIC_API_KEY

    store = Store(args.db)
    chunks = pdf_extract.chunk_policy_pdf(args.pdf_path)
    for c in chunks:
        store.add_chunk(c)
    rule_count = 0
    for c in chunks:
        for r in llm_extract.extract_policy_rules(c):
            store.add_rule(r)
            rule_count += 1
    print(f"Extracted {len(chunks)} chunks, {rule_count} rules into {args.db}")


def cmd_ingest_expenses(args):
    store = Store(args.db)
    if args.file_type == "csv":
        expenses = csv_parse.parse_expense_csv(args.path)
    else:
        from compliance_auditor import llm_extract

        raw_rows = pdf_extract.extract_expense_table_from_pdf(args.path)
        expenses = llm_extract.extract_expense_rows(raw_rows)
    for e in expenses:
        store.add_expense(e)
    print(f"Ingested {len(expenses)} expense lines into {args.db}")


def cmd_audit(args):
    store = Store(args.db)
    expenses = store.all_expenses()
    rules_by_category = {cat.value: store.rules_for_category(cat.value) for cat in Category}
    index = PolicyIndex(store.all_chunks())
    rules_by_category = rag.scope_rules_by_retrieval(index, rules_by_category)
    findings = rules_engine.run_audit(expenses, rules_by_category)
    for f in findings:
        store.add_finding(f)
    counts: dict[str, int] = {}
    for f in findings:
        counts[f.status.value] = counts.get(f.status.value, 0) + 1
    print(f"Audited {len(findings)} expenses: {counts}")
    for f in findings:
        print(f"  {f.expense_id}: {f.status.value} - {f.reason}")


def cmd_report(args):
    store = Store(args.db)
    expenses = store.all_expenses()
    findings = store.all_findings()
    if not findings:
        print("No findings in store - run `audit` first.", file=sys.stderr)
        sys.exit(1)
    path = report.generate_report(expenses, findings, args.output)
    print(f"Report written to {path}")


def cmd_ask(args):
    store = Store(args.db)
    print(qa.answer(store, args.question))


def cmd_agent(args):
    from compliance_auditor.orchestrator import Orchestrator

    orch = Orchestrator(args.db)
    print("Compliance auditor agent ready. Type 'exit' to quit.")
    try:
        while True:
            user_input = input("> ").strip()
            if user_input.lower() in ("exit", "quit"):
                break
            if not user_input:
                continue
            print(orch.send(user_input))
    finally:
        orch.close()


def main():
    parser = argparse.ArgumentParser(description="Financial Compliance Auditor")
    parser.add_argument("--db", default="compliance.db")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("load-rules-json")
    p.add_argument("rules_json")
    p.set_defaults(func=cmd_load_rules_json)

    p = sub.add_parser("ingest-policy")
    p.add_argument("pdf_path")
    p.set_defaults(func=cmd_ingest_policy)

    p = sub.add_parser("ingest-expenses")
    p.add_argument("path")
    p.add_argument("--file-type", dest="file_type", choices=["csv", "pdf"], default="csv")
    p.set_defaults(func=cmd_ingest_expenses)

    p = sub.add_parser("audit")
    p.set_defaults(func=cmd_audit)

    p = sub.add_parser("report")
    p.add_argument("--output", default="compliance_report.pdf")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("ask")
    p.add_argument("question")
    p.set_defaults(func=cmd_ask)

    p = sub.add_parser("agent")
    p.set_defaults(func=cmd_agent)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
