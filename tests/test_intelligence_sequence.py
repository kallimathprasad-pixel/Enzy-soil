import unittest
from enzysoil_intelligence.sequence import validate_protein_sequence, parse_fasta

class SequenceTests(unittest.TestCase):
    def test_valid_sequence(self):
        result = validate_protein_sequence("MKWVTFISLL")
        self.assertTrue(result["valid"])

    def test_invalid_symbol(self):
        result = validate_protein_sequence("MKWV*TF!")
        self.assertFalse(result["valid"])
        self.assertIn("!", result["invalid_symbols"])

    def test_fasta_parser(self):
        records = parse_fasta(">p1 test\nMKWVTFIS\n>p2\nACDEFGHIK")
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["header"], "p1 test")

if __name__ == "__main__":
    unittest.main()
