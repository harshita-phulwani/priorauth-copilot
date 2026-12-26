"""Find clinical facts in notes, with exact positions.

Rules rather than a model: every fact can be traced to the characters that
support it, and nothing can be made up.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

CONCEPTS = {
    "back_pain": r"(?:low(?:er)? back|lumbar) pain|lumbago|LBP",
    "physical_therapy": r"physical therapy|physiotherapy|\bPT\b",
    "nsaid": r"ibuprofen|naproxen|diclofenac|meloxicam|NSAIDs?",
    "red_flag": r"saddle anesthesia|cauda equina|foot drop|progressive (?:leg )?weakness|urinary retention",
    "rheumatoid_arthritis": r"rheumatoid arthritis|\bRA\b",
    "methotrexate": r"methotrexate|\bMTX\b",
    "tb_negative": r"(?:quantiferon|TB (?:test|screen(?:ing)?)|tuberculosis screen(?:ing)?|PPD)(?: gold)?(?: was| is|:)? negative|negative (?:quantiferon|TB test|PPD)",
    "active_infection": r"active infection|cellulitis|pneumonia|sepsis",
    "sleep_study": r"sleep study|polysomnogra(?:m|phy)",
    "apnea_comorbidity": r"hypertension|\bHTN\b|daytime sleepiness",
}
MEASURES = {"ahi": r"(?:\bAHI\b|apnea[- ]hypopnea index)(?: score)?(?: was| is| of|:|=)*\s*(?P<value>\d+(?:\.\d+)?)"}
_CONCEPTS = {k: re.compile(v, 0 if k == "none" else re.I) for k, v in CONCEPTS.items()}
_MEASURES = {k: re.compile(v, re.I) for k, v in MEASURES.items()}

_NEGATED_BEFORE = re.compile(r"\b(?:no|not|denies|denied|without|never|negative for|ruled out|declined|refused|rather than)\b", re.I)
_NEGATED_AFTER = re.compile(r"^\W*(?:was |were |is |has been |have been )?(?:not (?:tried|started|taken|done|completed|present|tolerated yet)|never|ruled out|declined|refused|denied|absent)\b", re.I)
_PLANNED_BEFORE = re.compile(r"\b(?:will (?:start|begin|try|refer|order)|plan(?:s|ned)? (?:to|for)|consider(?:ing)?|recommend(?:ed)?|refer(?:red)? (?:to|for)|scheduled|discussed|if)\b", re.I)
_PLANNED_AFTER = re.compile(r"^\W*(?:was |is |has been )?(?:scheduled|planned|ordered|pending|recommended|to be)\b", re.I)
_OTHER_PERSON = re.compile(r"\b(?:mother|father|brother|sister|wife|husband|family history|FHx|aunt|uncle)\b", re.I)
_DOUBT = re.compile(r"\b(?:possible|possibly|probable|suspected|unclear|questionable|may have|might have|reportedly)\b|\?", re.I)
_BREAK = re.compile(r"\bbut\b|\bhowever\b|\balthough\b|;|\bthen\b|, (?:tried|completed|took|has|had|reports)\b", re.I)
_SENTENCE = re.compile(r"[^.!?\n]+(?:\.(?=\d)[^.!?\n]+)*[.!?]?")
_NUMBER = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
_DURATION = re.compile(r"(?P<n>\d+(?:\.\d+)?|" + "|".join(_NUMBER) + r"|an?)(?:\s*(?:-|to)\s*\d+)?[\s-]*(?P<unit>day|week|wk|month|mo|year|yr)s?\b", re.I)
_WEEKS = {"day": 1 / 7, "week": 1, "wk": 1, "month": 4.345, "mo": 4.345, "year": 52.18, "yr": 52.18}
_AGO = re.compile(r"^\s*(?:ago|old|earlier|prior|before|follow)", re.I)


@dataclass(frozen=True)
class Fact:
    concept: str
    status: str              # present, absent, planned, unsure
    start: int
    end: int
    quote: str
    weeks: float | None = None
    value: float | None = None


def _clause(sentence: str, at: int) -> tuple[int, int]:
    """The part of the sentence around ``at``, split at words like 'but'."""
    left, right = 0, len(sentence)
    for m in _BREAK.finditer(sentence):
        if m.end() <= at:
            left = m.start()
        elif m.start() > at:
            right = m.start()
            break
    return left, right


def _status(sentence: str, start: int, end: int) -> str:
    left, right = _clause(sentence, start)
    before, after = sentence[left:start], sentence[end:right]
    if _OTHER_PERSON.search(before):
        return "other"
    if _NEGATED_BEFORE.search(before) or _NEGATED_AFTER.search(after):
        return "absent"
    if _PLANNED_BEFORE.search(before) or _PLANNED_AFTER.search(after):
        return "planned"
    if _DOUBT.search(before) or _DOUBT.search(after[:20]):
        return "unsure"
    return "present"


def _duration(sentence: str, start: int, end: int, others: list[tuple[int, int]]) -> float | None:
    """The nearest duration in the same clause that no other concept sits closer to."""
    left, right = _clause(sentence, start)
    best = None
    for m in _DURATION.finditer(sentence, left, right):
        if _AGO.match(sentence[m.end():]):
            continue
        gap = lambda a, b: max(a - m.end(), m.start() - b, 0)
        distance = gap(start, end)
        # In "pain for 10 weeks and therapy for 2 weeks" both gaps tie, so the
        # concept that comes before the duration wins.
        if any(gap(a, b) < distance or gap(a, b) == distance and b <= m.start() < start for a, b in others):
            continue
        n = m.group("n").lower()
        number = 1 if n in ("a", "an") else _NUMBER.get(n)
        number = float(n) if number is None else number
        weeks = number * _WEEKS[m.group("unit").lower()]
        if best is None or distance < best[0]:
            best = (distance, weeks)
    return best[1] if best else None


def extract(note: str) -> list[Fact]:
    facts = []
    for s in _SENTENCE.finditer(note):
        sentence, offset = s.group(), s.start()
        hits = [(name, m.start(), m.end()) for name, rx in _CONCEPTS.items() for m in rx.finditer(sentence)]
        for name, start, end in hits:
            status = _status(sentence, start, end)
            if status == "other":
                continue
            others = [(a, b) for n, a, b in hits if n != name]
            facts.append(Fact(name, status, offset + start, offset + end, sentence.strip(), _duration(sentence, start, end, others)))
        for name, rx in _MEASURES.items():
            for m in rx.finditer(sentence):
                if (status := _status(sentence, m.start(), m.end())) != "other":
                    facts.append(Fact(name, status, offset + m.start(), offset + m.end(), sentence.strip(), value=float(m.group("value"))))
    return facts
