"""Evaluate a policy with three answers: met, not met, and unknown.

Unknown never turns into a denial. The tool can recommend approval or ask a
person; it cannot refuse care.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .extract import Fact, extract

MET, NOT_MET, UNKNOWN = "met", "not met", "unknown"


@dataclass
class Result:
    id: str
    text: str
    status: str
    why: str = ""
    facts: list[Fact] = field(default_factory=list)
    children: list["Result"] = field(default_factory=list)

    def leaves(self) -> list["Result"]:
        return [leaf for c in self.children for leaf in c.leaves()] if self.children else [self]


@dataclass
class Outcome:
    policy: str
    title: str
    decision: str  # "approve" or "needs review"
    result: Result
    missing: list[str]

    @property
    def citations(self) -> list[Fact]:
        return [f for leaf in self.result.leaves() for f in leaf.facts]


def _leaf(node: dict, facts: list[Fact]) -> tuple[str, str, list[Fact]]:
    if "measure" in node:
        found = [f for f in facts if f.concept == node["measure"] and f.status == "present"]
        if not found:
            return UNKNOWN, "no value in the note", []
        verdicts = {f.value >= node["min"] for f in found}
        if len(verdicts) > 1:
            return UNKNOWN, "the note gives conflicting values", found
        return (MET if verdicts.pop() else NOT_MET), f"value is {found[-1].value:g}", found
    name = node.get("concept") or node["absent"]
    mine = [f for f in facts if f.concept == name]
    by = {s: [f for f in mine if f.status == s] for s in ("present", "absent", "planned", "unsure")}
    if "absent" in node:
        if by["present"] or by["unsure"]:
            return (UNKNOWN, "the note mentions it, check whether it is current", by["present"] + by["unsure"])
        return (MET, "the note rules it out", by["absent"]) if by["absent"] else (UNKNOWN, "the note does not say", [])
    if by["present"] and by["absent"]:
        return UNKNOWN, "the note contradicts itself", by["present"] + by["absent"]
    if by["present"]:
        need = node.get("min_weeks")
        if need is None:
            return MET, "documented", by["present"]
        timed = [f for f in by["present"] if f.weeks is not None]
        if not timed:
            return UNKNOWN, "documented, but no duration is given", by["present"]
        best = max(timed, key=lambda f: f.weeks)
        return (MET if best.weeks >= need - 0.05 else NOT_MET), f"about {best.weeks:.0f} weeks, needs {need}", [best]
    if by["unsure"]:
        return UNKNOWN, "the note is not certain", by["unsure"]
    if by["absent"]:
        return NOT_MET, "the note says no", by["absent"]
    if by["planned"]:
        return NOT_MET, "only planned so far", by["planned"]
    return UNKNOWN, "not mentioned", []


def _evaluate(node: dict, facts: list[Fact]) -> Result:
    for kind in ("all", "any"):
        if kind in node:
            children = [_evaluate(c, facts) for c in node[kind]]
            got = {c.status for c in children}
            decisive, fallback = (NOT_MET, MET) if kind == "all" else (MET, NOT_MET)
            status = decisive if decisive in got else UNKNOWN if UNKNOWN in got else fallback
            return Result(node.get("id", kind), node.get("text", node.get("title", kind)), status, children=children)
    status, why, support = _leaf(node, facts)
    return Result(node["id"], node["text"], status, why, support)


def review(note: str, name: str, policy: dict) -> Outcome:
    facts = extract(note)
    for f in facts:  # a citation that does not match the note is a bug, never a warning
        if f.quote not in note or not note[f.start:f.end]:
            raise AssertionError(f"bad citation for {f.concept}")
    result = _evaluate(policy, facts)
    missing = [f"{leaf.text}: {leaf.why}" for leaf in result.leaves() if leaf.status != MET] if result.status != MET else []
    return Outcome(name, policy["title"], "approve" if result.status == MET else "needs review", result, missing)
