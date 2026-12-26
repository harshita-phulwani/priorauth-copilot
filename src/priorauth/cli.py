from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .decide import Outcome, Result, review
from .policy import load_policies
from .report import appeal, html

SAMPLE = """Seen for follow-up. Patient reports low back pain for 9 weeks, worse when sitting.
Completed 8 weeks of physical therapy without relief. Tried naproxen, stopped after stomach upset.
Denies saddle anesthesia or urinary retention. Mother has rheumatoid arthritis."""


def _print(r: Result, depth: int = 0) -> None:
    mark = {"met": "[x]", "not met": "[ ]", "unknown": "[?]"}[r.status]
    print(f"{'  ' * depth}{mark} {r.text}" + (f" ({r.why})" if r.why else ""))
    for f in r.facts[:1]:
        print(f'{"  " * depth}      "{f.quote}" at {f.start}-{f.end}')
    for c in r.children:
        _print(c, depth + 1)


def _json(o: Outcome) -> dict:
    return {"policy": o.policy, "decision": o.decision, "missing": o.missing,
            "criteria": [{"id": l.id, "status": l.status, "why": l.why,
                          "evidence": [{"quote": f.quote, "start": f.start, "end": f.end} for f in l.facts]} for l in o.result.leaves()]}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="priorauth-copilot", description="Check notes against payer policy, with citations.")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("policies", help="list policies")
    p.add_argument("--policies")
    p = sub.add_parser("review", help="review a note")
    p.add_argument("note", help="text file")
    p.add_argument("--policy", required=True)
    p.add_argument("--policies", help="your own policies file")
    p.add_argument("--json", action="store_true")
    p.add_argument("--html", help="write a review page")
    p.add_argument("--appeal", help="write a draft appeal letter")
    sub.add_parser("demo", help="review a synthetic note")
    args = parser.parse_args(argv)
    try:
        policies = load_policies(getattr(args, "policies", None))
        if args.command == "policies":
            for name, policy in policies.items():
                print(f"{name:14} {policy['title']}")
            return 0
        name = "lumbar-mri" if args.command == "demo" else args.policy
        if name not in policies:
            raise ValueError(f"unknown policy {name!r}; try: {', '.join(policies)}")
        note = SAMPLE if args.command == "demo" else Path(args.note).read_text(encoding="utf-8")
        outcome = review(note, name, policies[name])
        if getattr(args, "json", False):
            print(json.dumps(_json(outcome), indent=2))
        else:
            print(f"{outcome.title}: {outcome.decision.upper()}\n")
            _print(outcome.result)
        if getattr(args, "html", None):
            Path(args.html).write_text(html(note, outcome), encoding="utf-8")
        if getattr(args, "appeal", None):
            Path(args.appeal).write_text(appeal(outcome), encoding="utf-8")
        return 0
    except (OSError, ValueError, KeyError) as exc:
        print(f"priorauth-copilot: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
