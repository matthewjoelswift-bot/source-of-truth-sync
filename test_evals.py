"""Evaluation suite. Run with:  python -m unittest -v

The matcher cases encode the rule that matters most: an automated filing
must never go to the wrong person. Ambiguous cases must come back as REVIEW.
"""
import unittest

from sync import plan, apply, audit, orphans, load, DATA
from matcher import match

PEOPLE = [
    {"id": "S-0101", "given_name": "Testa", "family_name": "Alpha", "birth_date": "2004-03-02", "record_no": "N0000000101", "email": "t.alpha1@example.org"},
    {"id": "S-0102", "given_name": "Testa", "family_name": "Alpha", "birth_date": "2003-11-19", "record_no": "N0000000102", "email": "t.alpha2@example.org"},
    {"id": "S-0103", "given_name": "Sámple", "family_name": "Bétatest", "birth_date": "2005-07-30", "record_no": "N0000000103", "email": "s.beta@example.org"},
    {"id": "S-0104", "given_name": "Demo", "family_name": "Gammaperson", "birth_date": "2004-01-15", "record_no": None, "email": "demo.g@example.org"},
]


class MatcherEvals(unittest.TestCase):
    def test_record_number_and_birth_date_files_automatically(self):
        r = match({"record_no": "N0000000101", "family_name": "Alpha", "birth_date": "2004-03-02"}, PEOPLE)
        self.assertEqual((r.decision, r.record_id), ("MATCH", "S-0101"))

    def test_same_name_twins_go_to_review_without_more_evidence(self):
        r = match({"given_name": "Testa", "family_name": "Alpha"}, PEOPLE)
        self.assertEqual(r.decision, "REVIEW")

    def test_birth_date_and_sender_separate_same_name_people(self):
        r = match({"given_name": "Testa", "family_name": "Alpha", "birth_date": "2003-11-19", "sender": "T.Alpha2@Example.org"}, PEOPLE)
        self.assertEqual((r.decision, r.record_id), ("MATCH", "S-0102"))

    def test_accents_case_and_spacing_do_not_break_matching(self):
        r = match({"record_no": "N0000000103", "family_name": "BETATEST", "given_name": "sample"}, PEOPLE)
        self.assertEqual((r.decision, r.record_id), ("MATCH", "S-0103"))

    def test_unknown_person_returns_none(self):
        self.assertEqual(match({"family_name": "Nobody"}, PEOPLE).decision, "NONE")

    def test_conflicting_evidence_never_auto_files(self):
        # record number says S-0101, birth date says S-0102: a person must decide
        r = match({"record_no": "N0000000101", "birth_date": "2003-11-19", "family_name": "Alpha"}, PEOPLE)
        self.assertEqual(r.decision, "REVIEW")
        self.assertIn("birth_date disagrees", r.evidence)

    def test_zero_wrong_matches_across_the_suite(self):
        cases = [
            ({"record_no": "N0000000102", "birth_date": "2003-11-19"}, "S-0102"),
            ({"family_name": "Gammaperson", "given_name": "Demo", "birth_date": "2004-01-15", "sender": "demo.g@example.org"}, "S-0104"),
            ({"record_no": "N0000000103"}, "S-0103"),
            ({"family_name": "Alpha"}, None),
            ({"record_no": "N0000000101", "birth_date": "2003-11-19"}, None),
        ]
        for doc, expected in cases:
            r = match(doc, PEOPLE)
            if expected is None:
                self.assertNotEqual(r.decision, "MATCH", f"should not auto-file {doc}")
            else:
                self.assertEqual((r.decision, r.record_id), ("MATCH", expected), f"for {doc}")


class SyncEvals(unittest.TestCase):
    def setUp(self):
        self.source = load(DATA / "source.json")
        self.tracker = load(DATA / "tracker.json")

    def test_plan_never_touches_may_differ_fields(self):
        self.assertTrue(all(c.field not in ("notes", "owner", "last_contacted") for c in plan(self.source, self.tracker)))

    def test_apply_then_plan_is_empty(self):
        fixed = apply(self.tracker, plan(self.source, self.tracker))
        self.assertEqual(plan(self.source, fixed), [])

    def test_orphans_are_reported_not_deleted(self):
        fixed = apply(self.tracker, plan(self.source, self.tracker))
        for rid in orphans(self.source, self.tracker):
            self.assertIn(rid, fixed)

    def test_blank_and_missing_are_treated_the_same(self):
        src = {"S-1": {"status": "Enrolled", "program": None, "start_term": "", "visa_record_no": None}}
        trk = {"S-1": {"status": "Enrolled", "program": "", "start_term": None, "visa_record_no": "  "}}
        self.assertEqual(plan(src, trk), [])

    def test_audit_counts(self):
        a = audit(self.source, self.tracker)
        self.assertEqual(a["rows_checked"], len(self.source))
        self.assertGreater(a["field_repairs"], 0)
        self.assertGreater(a["missing_from_tracker"], 0)


if __name__ == "__main__":
    unittest.main()
