"""An HTML review page with highlighted evidence, and a draft appeal letter."""
from __future__ import annotations

from html import escape

from .decide import MET, Outcome, Result

_CSS = """
:root{color-scheme:light dark;--bg:light-dark(#fff,#0b1726);--ink:light-dark(#10223a,#e8f1f8);--soft:light-dark(#e6f4fc,#15304a);--line:light-dark(#c9dce8,#28445e);--mark:light-dark(#ffe0c4,#6b3a12)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}
header{background:var(--soft);padding:32px max(5vw,16px)}h1{margin:0 0 8px;font-size:34px;line-height:1.1}header p{margin:0}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:32px;padding:32px max(5vw,16px)}
ul{list-style:none;margin:0;padding:0}ul ul{padding-left:20px;border-left:2px solid var(--line)}li{padding:6px 0}
small{display:block;opacity:.8;font-size:14px}pre{white-space:pre-wrap;font:inherit;margin:0}mark{background:var(--mark);color:inherit;padding:1px 3px;border-radius:3px}
"""
_ICON = {"met": "✓ Met", "not met": "✕ Not met", "unknown": "? Unknown"}


def _tree(r: Result) -> str:
    inner = "<ul>" + "".join(_tree(c) for c in r.children) + "</ul>" if r.children else ""
    why = f"<small>{escape(r.why)}</small>" if r.why else ""
    return f"<li><strong>{_ICON[r.status]}</strong> {escape(r.text)}{why}{inner}</li>"


def highlight(note: str, outcome: Outcome) -> str:
    out, last = [], 0
    for start, end in sorted({(f.start, f.end) for f in outcome.citations}):
        if start < last:
            continue
        out += [escape(note[last:start]), "<mark>", escape(note[start:end]), "</mark>"]
        last = end
    return "".join(out) + escape(note[last:])


def html(note: str, outcome: Outcome) -> str:
    verdict = "Recommend approval" if outcome.decision == "approve" else "Needs a human review"
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f"<title>{escape(outcome.title)}</title><style>{_CSS}</style><header><h1>{verdict}</h1><p>{escape(outcome.title)}</p></header>"
            f"<main><section><h2>Criteria</h2><ul>{_tree(outcome.result)}</ul></section>"
            f"<section><h2>Note</h2><pre>{highlight(note, outcome)}</pre></section></main></html>")


def appeal(outcome: Outcome) -> str:
    """A draft built only from quotes in the note. Gaps are listed, never filled in."""
    met = [leaf for leaf in outcome.result.leaves() if leaf.status == MET and leaf.facts]
    lines = [f"DRAFT. A clinician must review this before it is sent.", "", f"Re: {outcome.title}", "",
             "To the reviewer,", "", "I am writing to ask you to reconsider this request. The record shows:", ""]
    lines += [f'- {leaf.text}. The note states: "{leaf.facts[0].quote}"' for leaf in met] or ["- [no supporting evidence was found in the note]"]
    if outcome.missing:
        lines += ["", "TO ADD BEFORE SENDING:"] + [f"- {m}" for m in outcome.missing]
    return "\n".join(lines + ["", "Sincerely,", "[clinician name and credentials]"]) + "\n"
