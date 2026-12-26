"""Synthetic notes with known answers. No real patient data is used anywhere."""
from __future__ import annotations

import random

# Each builder returns (sentences, answer). The answer is True, False or None (the note leaves it open).
Fact3 = tuple[list[str], bool | None]


def _pick(rng: random.Random, options: list[tuple[str, bool | None]]) -> Fact3:
    text, answer = rng.choice(options)
    return ([text] if text else []), answer


def _pain(rng):
    n = rng.randint(7, 20)
    return _pick(rng, [(f"Patient reports low back pain for {n} weeks.", True), (f"{n}-week history of lumbar pain.", True),
                       ("LBP x 3 months.", True), ("Lower back pain started, now lasting two weeks.", False),
                       ("Low back pain, worse when sitting.", None)])


def _therapy(rng):
    n = rng.randint(6, 12)
    return _pick(rng, [(f"Completed {n} weeks of physical therapy without relief.", True), (f"Did PT for {n} weeks.", True),
                       ("Attended physiotherapy for two months.", True), ("Completed 2 weeks of physical therapy.", False),
                       ("Will start physical therapy next week.", False), ("Patient declined physical therapy.", False),
                       ("Has been to physical therapy.", None), ("", None), ("Her husband did physical therapy for 8 weeks.", None)])


def _nsaid(rng):
    return _pick(rng, [("Tried ibuprofen with little effect.", True), ("Took naproxen 500 mg twice daily.", True),
                       ("Not tolerating stairs but took meloxicam daily.", True), ("Has not taken any NSAIDs.", False),
                       ("Consider naproxen.", False), ("", None), ("Possibly took ibuprofen at some point.", None)])


def _flag(rng):
    return _pick(rng, [("Denies saddle anesthesia or urinary retention.", False)] * 5 + [("New foot drop on the left.", True), ("", None)])


def _ra(rng):
    return _pick(rng, [("Established rheumatoid arthritis.", True), ("Seropositive RA with morning stiffness.", True),
                       ("Known rheumatoid arthritis, erosive.", True), ("Suspected rheumatoid arthritis.", None),
                       ("Mother has rheumatoid arthritis.", None)])


def _mtx(rng):
    n = rng.randint(12, 30)
    return _pick(rng, [(f"On methotrexate for {n} weeks with persistent synovitis.", True), ("MTX 20 mg weekly for 6 months, inadequate response.", True),
                       ("Methotrexate for 4 weeks so far.", False), ("Plan to start methotrexate.", False), ("Taking methotrexate.", None)])


def _tb(rng):
    return _pick(rng, [("Quantiferon negative.", True), ("TB test was negative.", True), ("Negative PPD.", True), ("TB screening pending.", None), ("", None)])


def _infection(rng):
    return _pick(rng, [("No active infection.", True)] * 4 + [("Denies cellulitis or pneumonia.", True), ("Being treated for cellulitis.", None), ("", None)])


def _study(rng):
    return _pick(rng, [("Home sleep study completed.", True), ("Polysomnography was performed.", True), ("Sleep study scheduled for May.", False),
                       ("Scheduled for a sleep study.", False), ("", None)])


def _three(kind: str, answers: list[bool | None]) -> bool | None:
    decisive = kind == "any"
    if decisive in answers:
        return decisive
    return None if None in answers else not decisive


def make(rng: random.Random, policy: str) -> tuple[str, bool | None]:
    """A note and whether the policy is met: True, False, or None for 'cannot tell'."""
    if policy == "lumbar-mri":
        parts = [_pain(rng), _therapy(rng), _nsaid(rng), _flag(rng)]
        answer = _three("any", [parts[3][1], _three("all", [p[1] for p in parts[:3]])])
    elif policy == "biologic-ra":
        parts = [_ra(rng), _mtx(rng), _tb(rng), _infection(rng)]
        answer = _three("all", [p[1] for p in parts])
    else:
        ahi = rng.choice([None, 2, 3, 7.5, 9, 12, 16, 22, 31.4])
        text = "" if ahi is None else rng.choice([f"AHI {ahi}.", f"AHI was {ahi} events per hour.", f"Apnea-hypopnea index of {ahi}."])
        comorbid, has = rng.choice([("History of hypertension.", True), ("Reports daytime sleepiness.", True), ("Denies hypertension.", False), ("", None)])
        study = _study(rng)
        at = lambda limit: None if ahi is None else ahi >= limit
        severity = _three("any", [at(15), _three("all", [at(5), has])])
        parts = [study, ([text] if text else [], None), ([comorbid] if comorbid else [], None)]
        answer = _three("all", [study[1], severity])
    filler = ["Vital signs are stable.", "Works as a teacher.", "Allergic to penicillin.", "Seen for follow-up.", "Sleeps poorly."]
    sentences = [s for p in parts for s in p[0]] + rng.sample(filler, 2)
    rng.shuffle(sentences)
    return " ".join(sentences), answer
