"""Policies are criteria trees: ``all`` and ``any`` nodes over checkable leaves."""
from __future__ import annotations

import json
from importlib.resources import files
from pathlib import Path

from .extract import CONCEPTS, MEASURES

_LEAF_KEYS = {"concept", "absent", "measure"}


def validate(node: dict, path: str = "policy") -> None:
    kinds = [k for k in ("all", "any", *_LEAF_KEYS) if k in node]
    if len(kinds) != 1:
        raise ValueError(f"{path}: needs exactly one of all, any, concept, absent, measure")
    kind = kinds[0]
    if kind in ("all", "any"):
        if not node[kind]:
            raise ValueError(f"{path}: {kind!r} is empty")
        for child in node[kind]:
            validate(child, f"{path}/{child.get('id', '?')}")
        return
    known = MEASURES if kind == "measure" else CONCEPTS
    if node[kind] not in known:
        raise ValueError(f"{path}: unknown {kind} {node[kind]!r}")
    if kind == "measure" and "min" not in node:
        raise ValueError(f"{path}: a measure needs 'min'")
    if not node.get("text"):
        raise ValueError(f"{path}: a criterion needs 'text'")


def load_policies(path: str | Path | None = None) -> dict[str, dict]:
    text = Path(path).read_text(encoding="utf-8") if path else files("priorauth").joinpath("data/policies.json").read_text(encoding="utf-8")
    policies = json.loads(text)["policies"]
    for name, policy in policies.items():
        validate(policy, name)
    return policies
