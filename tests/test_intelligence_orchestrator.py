import sys
import unittest
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.cloud_guard import CloudServiceUnavailableError, LocalComputeBlockedError
from enzysoil_intelligence.models import ResearchRequest
from enzysoil_intelligence.orchestrator import ResearchOrchestrator
from enzysoil_intelligence.providers import RuleBasedProvider


class _MockCloudProvider:
    mode = "mock_cloud_llm"

    def generate_json(self, *, system_prompt: str, user_payload: dict[str, Any]) -> dict[str, Any]:
        task = user_payload.get("task", "analysis")
        target = user_payload.get("target_name", "target")
        if task == "plan":
            return {"steps": [{"step": "verify_identity", "reason": f"Verify {target}"}]}
        if task == "hypotheses":
            return {"hypotheses": [{"statement": f"Cloud hypothesis for {target}", "evidence_level": "ai_generated_hypothesis"}]}
        if task == "critique":
            return {"issues": []}
        if task == "decision":
            return {"summary": "Needs experimental kinetics", "recommended_next_actions": []}
        return {"status": "completed"}


class OrchestratorTests(unittest.TestCase):
    def test_runs_with_cloud_provider_only(self):
        result = ResearchOrchestrator(_MockCloudProvider()).run(
            ResearchRequest(target_name="Test compound", research_goal="Find evidence")
        )
        self.assertTrue(result.research_plan)
        self.assertTrue(result.hypotheses)
        self.assertEqual(result.model_mode, "mock_cloud_llm")
        self.assertTrue(result.warnings)

    def test_blocks_rule_based_fallback_and_unconfigured_cloud(self):
        with self.assertRaises(LocalComputeBlockedError):
            RuleBasedProvider().generate_json(
                system_prompt="sys", user_payload={"target_name": "Atrazine"}
            )
        with self.assertRaises(LocalComputeBlockedError):
            ResearchOrchestrator(RuleBasedProvider()).run(
                ResearchRequest(target_name="Atrazine", research_goal="Test")
            )


if __name__ == "__main__":
    unittest.main()
