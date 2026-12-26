"""Accuracy on synthetic notes with known answers.

The baseline approves when each required term appears somewhere in the note,
which is how simple keyword checklists work.
The synthetic notes and the rules share an author, so that score is a ceiling.
challenge.json holds 40 harder phrasings, written after the rules were done and
never used to tune them. That score is the honest one.

Run: python benchmarks/run.py [--quick]
"""
import argparse
import json
import random
import re
from pathlib import Path

from priorauth import load_policies, review
from priorauth.extract import CONCEPTS, MEASURES, extract
from priorauth.synth import make

parser = argparse.ArgumentParser()
parser.add_argument("--quick", action="store_true", help="fewer notes, and do not save results")
quick = parser.parse_args().quick
PER_POLICY = 200 if quick else 3000
policies = load_policies()


def keywords(node, note):
    if "all" in node:
        return all(keywords(c, note) for c in node["all"])
    if "any" in node:
        return any(keywords(c, note) for c in node["any"])
    if "absent" in node:
        return True
    return bool(re.search(CONCEPTS.get(node.get("concept")) or MEASURES[node["measure"]], note, re.I))


rng = random.Random(2027)
rows = []
for name, policy in policies.items():
    for _ in range(PER_POLICY):
        note, truth = make(rng, name)
        outcome = review(note, name, policy)
        cited = all(note[f.start:f.end] and f.quote in note for f in outcome.citations)
        rows.append({"policy": name, "truth": truth, "copilot": outcome.decision == "approve", "status": outcome.result.status,
                     "keyword": keywords(policy, note), "cited": cited})

share = lambda items, key: round(sum(map(key, items)) / len(items), 4)
should, should_not = [r for r in rows if r["truth"]], [r for r in rows if not r["truth"]]
label = {True: "met", False: "not met", None: "unknown"}
results = {
    "notes": len(rows), "share_that_should_be_approved": share(rows, lambda r: bool(r["truth"])),
    **{who: {"accuracy": share(rows, lambda r: r[who] == bool(r["truth"])),
             "wrongly_approved": share(should_not, lambda r: r[who]),
             "approvals_found": share(should, lambda r: r[who])} for who in ("copilot", "keyword")},
    "three_way_accuracy": share(rows, lambda r: r["status"] == label[r["truth"]]),
    "citations_that_match_the_note": share(rows, lambda r: r["cited"]),
}


def read(sentence, concept):
    found = {f.status for f in extract(sentence) if f.concept == concept}
    return "none" if not found else found.pop() if len(found) == 1 else "unsure"


challenge = json.loads((Path(__file__).parent / "challenge.json").read_text(encoding="utf-8"))
graded = [(s, want, read(s, c)) for s, c, want in challenge]
results["challenge"] = {
    "phrases": len(graded), "right": sum(w == g for _, w, g in graded),
    # The dangerous kind of mistake: reading support into a note that has none.
    "false_support": [s for s, w, g in graded if g == "present" and w != "present"],
    "missed_support": [s for s, w, g in graded if w == "present" and g != "present"],
    "other_mistakes": [s for s, w, g in graded if w != g and "present" not in (w, g)]}
print(json.dumps(results, indent=2))
if not quick:
    (Path(__file__).parent / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
assert results["copilot"]["wrongly_approved"] <= 0.02
assert results["citations_that_match_the_note"] == 1
