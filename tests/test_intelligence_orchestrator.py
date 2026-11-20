import unittest
from enzysoil_intelligence.models import ResearchRequest
from enzysoil_intelligence.orchestrator import ResearchOrchestrator
from enzysoil_intelligence.providers import RuleBasedProvider

class OrchestratorTests(unittest.TestCase):
    def test_runs_without_external_keys(self):
        result = ResearchOrchestrator(RuleBasedProvider()).run(
            ResearchRequest(target_name="Test compound", research_goal="Find evidence")
        )
        self.assertTrue(result.research_plan)
        self.assertTrue(result.hypotheses)
        self.assertTrue(result.critique)
        self.assertTrue(result.warnings)
        self.assertLessEqual(len(result.critique), 5)

if __name__ == "__main__":
    unittest.main()
