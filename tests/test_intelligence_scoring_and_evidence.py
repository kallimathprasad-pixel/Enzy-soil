import unittest
from enzysoil_intelligence.models import EvidenceRecord, EvidenceType
from enzysoil_intelligence.evidence import deduplicate_evidence
from enzysoil_intelligence.scoring import score_candidate

class EvidenceAndScoringTests(unittest.TestCase):
    def test_deduplicates_same_record(self):
        a = EvidenceRecord("Title", "BRENDA", EvidenceType.DATABASE_ANNOTATION, "Summary", source_id="1")
        b = EvidenceRecord("Title", "BRENDA", EvidenceType.DATABASE_ANNOTATION, "Summary", source_id="1")
        self.assertEqual(len(deduplicate_evidence([a, b])), 1)

    def test_score_is_not_probability(self):
        score = score_candidate("candidate", {"direct_substrate_evidence": 20, "mechanism_support": 50})
        self.assertTrue(any("not a probability" in x for x in score.warnings))

if __name__ == "__main__":
    unittest.main()
