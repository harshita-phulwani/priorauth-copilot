import json
import tempfile
import unittest
from pathlib import Path

from priorauth import load_policies, review
from priorauth.cli import SAMPLE, main
from priorauth.extract import extract
from priorauth.policy import validate
from priorauth.report import appeal, highlight, html

P = load_policies()


def fact(note, concept):
    return next(f for f in extract(note) if f.concept == concept)


class Extraction(unittest.TestCase):
    def test_status(self):
        for note, concept, status in [
            ("Tried ibuprofen.", "nsaid", "present"),
            ("Denies any foot drop.", "red_flag", "absent"),
            ("Physical therapy was not tried.", "physical_therapy", "absent"),
            ("Will start methotrexate.", "methotrexate", "planned"),
            ("Sleep study scheduled for May.", "sleep_study", "planned"),
            ("Possible rheumatoid arthritis.", "rheumatoid_arthritis", "unsure"),
            ("Could not sleep but took naproxen.", "nsaid", "present"),
            ("Quantiferon was negative.", "tb_negative", "present"),
        ]:
            self.assertEqual(fact(note, concept).status, status, note)

    def test_facts_about_relatives_are_dropped(self):
        self.assertEqual(extract("Mother has rheumatoid arthritis."), [])

    def test_durations_go_to_the_right_fact(self):
        note = "Low back pain for 10 weeks and physical therapy for 2 weeks."
        self.assertEqual(fact(note, "back_pain").weeks, 10)
        self.assertEqual(fact(note, "physical_therapy").weeks, 2)

    def test_units_words_and_dates_in_the_past(self):
        self.assertAlmostEqual(fact("PT for two months.", "physical_therapy").weeks, 8.69, 2)
        self.assertIsNone(fact("Started physical therapy 8 weeks ago.", "physical_therapy").weeks)

    def test_decimals_do_not_split_sentences(self):
        self.assertEqual(fact("AHI was 14.9 per hour.", "ahi").value, 14.9)

    def test_positions_point_at_the_words(self):
        note = "Hello.\n  Took naproxen."
        f = fact(note, "nsaid")
        self.assertEqual(note[f.start:f.end], "naproxen")


class Decisions(unittest.TestCase):
    def test_sample_is_approved_with_citations(self):
        outcome = review(SAMPLE, "lumbar-mri", P["lumbar-mri"])
        self.assertEqual(outcome.decision, "approve")
        self.assertGreaterEqual(len(outcome.citations), 3)

    def test_silence_and_contradiction_go_to_a_person(self):
        self.assertEqual(review("Feels well.", "cpap", P["cpap"]).result.status, "unknown")
        note = "Sleep study done. AHI 22. On review AHI 4."
        self.assertEqual(review(note, "cpap", P["cpap"]).result.status, "unknown")

    def test_active_infection_blocks_a_biologic(self):
        base = "Rheumatoid arthritis. Methotrexate for 20 weeks. Quantiferon negative. "
        self.assertEqual(review(base + "No active infection.", "b", P["biologic-ra"]).decision, "approve")
        self.assertEqual(review(base + "Has cellulitis.", "b", P["biologic-ra"]).decision, "needs review")

    def test_the_word_deny_is_never_an_outcome(self):
        outcome = review("Declined physical therapy. Low back pain for 2 weeks. No NSAIDs. No foot drop.", "m", P["lumbar-mri"])
        self.assertEqual((outcome.result.status, outcome.decision), ("not met", "needs review"))

    def test_bad_policies_are_rejected(self):
        for bad in ({}, {"all": []}, {"concept": "typo", "text": "x"}, {"measure": "ahi", "text": "x"}, {"all": [], "any": []}):
            with self.assertRaises(ValueError):
                validate(bad)


class Output(unittest.TestCase):
    def test_html_is_escaped(self):
        note = "<script>alert(1)</script> Took naproxen."
        page = html(note, review(note, "lumbar-mri", P["lumbar-mri"]))
        self.assertNotIn("<script>", page)
        self.assertIn("<mark>naproxen</mark>", highlight(note, review(note, "lumbar-mri", P["lumbar-mri"])))

    def test_appeal_quotes_the_note_and_lists_gaps(self):
        letter = appeal(review("Took naproxen.", "lumbar-mri", P["lumbar-mri"]))
        self.assertIn('"Took naproxen."', letter)
        self.assertIn("TO ADD BEFORE SENDING", letter)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            note = Path(d) / "note.txt"
            note.write_text(SAMPLE, encoding="utf-8")
            self.assertEqual(main(["review", str(note), "--policy", "lumbar-mri", "--html", str(Path(d) / "r.html")]), 0)
            self.assertEqual(main(["review", str(note), "--policy", "nope"]), 2)
            self.assertEqual(main(["demo"]), 0)


if __name__ == "__main__":
    unittest.main()
