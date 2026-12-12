"""
Verification suite for EnzySoil AI Cloud-Only Architecture & Local Compute Removal.
Proves with execution checks and mocked remote responses that:
1. Local GGUF / Apple Metal / Ollama / deterministic LLM fallbacks are permanently blocked.
2. Cloud-to-local and rule-based fallbacks never fire when cloud keys or workers are missing.
3. Async job submission queues safely without executing heavy workloads on the local workstation.
4. Heavy HTTP compute endpoints proxy cleanly to configured remote Cloud Run workers or fail closed (HTTP 503).
5. Lightweight thin-client UI serving, health, catalog lookup, and historical DB inspection remain intact.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import httpx
import pytest
from fastapi.testclient import TestClient

from app.agent import optional_ai_synthesis
from app.cloud_guard import (
    CloudServiceUnavailableError,
    LocalComputeBlockedError,
    get_cloud_posture,
    is_cloud_worker_runtime,
    reject_local_model_identifier,
    validate_remote_url,
)
from app.cloud_inference import CloudInferenceClient
from app.eaie.tools.registry import tool_registry
from app.eslm.diagnostics import get_hardware_telemetry
from app.eslm.model_manager import get_model_manager
from app.eslm.runtime.engine import (
    DeterministicScientificEngine,
    LocalMetalEngine,
    eslm_inference_engine,
)
from app.eslm.training.train_lora import run_lora_training
from app.jobs import JobManager
from app.main import app
from app.protein_design.tool_adapters import tool_registry as protein_tool_registry
from app.reasoning import optional_ai_review
from app.staging_ai_engine.database.persistence_manager import StagingPersistenceManager
from app.staging_ai_engine.provider import StagingAIProvider
from enzysoil_intelligence.models import ResearchRequest as IntResearchRequest
from enzysoil_intelligence.orchestrator import ResearchOrchestrator
from enzysoil_intelligence.providers import RuleBasedProvider, provider_from_environment
from enzysoil_intelligence.tool_registry import inspect_tools

client = TestClient(app)


def test_local_llm_and_metal_runtimes_blocked():
    with pytest.raises(LocalComputeBlockedError):
        asyncio.run(LocalMetalEngine().generate_response([{"role": "user", "content": "hi"}], "sys", "eslm-1.5b"))

    with pytest.raises(LocalComputeBlockedError):
        asyncio.run(DeterministicScientificEngine().generate_response([{"role": "user", "content": "hi"}], "sys", "eslm-offline"))

    with pytest.raises(LocalComputeBlockedError):
        asyncio.run(eslm_inference_engine.generate_response([{"role": "user", "content": "hi"}], "sys", "eslm-1.5b"))

    mm = get_model_manager()
    with pytest.raises(LocalComputeBlockedError):
        mm.load_model("eslm-1.5b")
    with pytest.raises(LocalComputeBlockedError):
        mm.set_active_variant("eslm-offline")

    with pytest.raises(LocalComputeBlockedError):
        run_lora_training(dry_run=False)


def test_local_model_identifiers_and_ollama_urls_rejected():
    for bad_model in ("eslm-1.5b", "eslm-3b", "eslm-offline", "ollama:llama3", "local/qwen", "weights.gguf"):
        with pytest.raises(LocalComputeBlockedError):
            reject_local_model_identifier(bad_model)

    for bad_url in ("http://127.0.0.1:11434/v1", "http://localhost:8000", "http://0.0.0.0:11434", "http://mybox.local:8080"):
        with pytest.raises(LocalComputeBlockedError):
            validate_remote_url(bad_url, label="test_url")

    assert validate_remote_url("https://enzysoil-worker.example.run.app/", require_https=True) == "https://enzysoil-worker.example.run.app"


def test_zero_cloud_to_local_fallback_when_keys_missing(monkeypatch: pytest.MonkeyPatch):
    for key in ("OPENAI_API_KEY", "GEMINI_API_KEY", "VERTEX_AI_PROJECT", "GOOGLE_CLOUD_PROJECT", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(key, raising=False)

    staging_provider = StagingAIProvider()
    meta = staging_provider.get_provider_metadata()
    assert meta["llm_available"] is False
    assert meta["provider_type"] == "cloud_unavailable"
    assert meta["is_rule_based_fallback"] is False
    assert meta["local_fallback_disabled"] is True

    fallback_called = False

    def _should_never_run():
        nonlocal fallback_called
        fallback_called = True
        return {"bad": True}

    with pytest.raises(CloudServiceUnavailableError):
        staging_provider.generate_json_reasoning("sys", "user", fallback_data_generator=_should_never_run)
    assert fallback_called is False

    with pytest.raises(CloudServiceUnavailableError):
        provider_from_environment()

    with pytest.raises(LocalComputeBlockedError):
        RuleBasedProvider().generate_json(system_prompt="sys", user_payload={"target_name": "Atrazine"})

    with pytest.raises(CloudServiceUnavailableError):
        ResearchOrchestrator().run(IntResearchRequest(target_name="Atrazine", research_goal="Test"))

    review = asyncio.run(optional_ai_review({"compound_name": "Atrazine"}))
    assert review["enabled"] is False
    assert review["status"] == "cloud_unavailable"

    synth = asyncio.run(optional_ai_synthesis({"pesticide": "Atrazine"}, {"soil_type": "loam"}, {}, [], []))
    assert synth["enabled"] is False
    assert synth["status"] == "cloud_unavailable"


def test_cloud_llm_failure_does_not_fall_back_locally(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-invalid")
    monkeypatch.setenv("ENZYSOIL_CLOUD_MODEL", "gpt-4.1-mini")

    async def _fail_call(*args, **kwargs):
        raise CloudServiceUnavailableError("Simulated cloud API 503 outage")

    monkeypatch.setattr(CloudInferenceClient, "complete_text", _fail_call)

    synth = asyncio.run(optional_ai_synthesis({"pesticide": "Dicamba"}, {}, {}, [], []))
    assert synth["enabled"] is False
    assert synth["source"] == "cloud_unavailable"
    assert "503 outage" in synth["message"]


def test_hardware_diagnostics_no_longer_probes_local_metal_or_macos():
    telemetry = get_hardware_telemetry()
    assert telemetry["local_compute_disabled"] is True
    assert telemetry["metal_acceleration_active"] is False
    assert telemetry["safe_to_load_model"] is False
    assert telemetry["total_ram_gb"] == 0.0
    assert telemetry["used_ram_gb"] == 0.0

    for path, method in (
        ("/api/eslm/model/load", "post"),
        ("/api/eslm/chat/stream", "post"),
        ("/api/eslm/training/prepare", "post"),
    ):
        resp = getattr(client, method)(path, json={"variant_id": "eslm-1.5b", "message": "test"})
        assert resp.status_code == 410
        assert resp.json()["detail"]["local_compute_disabled"] is True or resp.json()["detail"]["error"] == "local_compute_disabled"


def test_tool_registries_report_local_execution_disabled(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("ENZYSOIL_REMOTE_WORKER_URL", raising=False)
    for key in ("K_SERVICE", "CLOUD_RUN_JOB", "CLOUD_BATCH_JOB_ID", "GAE_SERVICE", "ENZYSOIL_RUNTIME_ROLE"):
        monkeypatch.delenv(key, raising=False)

    statuses = protein_tool_registry.get_tool_statuses()
    assert len(statuses) >= 9
    for st in statuses:
        assert st["operational"] is False
        assert st["local_execution_blocked"] is True
        assert st["fallback_available"] is False

    intel_tools = inspect_tools()
    for t in intel_tools:
        assert t["available"] is False
        assert t["path"] is None
        assert "disabled" in t["note"].lower()

    eaie_res = asyncio.run(tool_registry.execute_tool("de_novo_enzyme_designer", {"compound_name": "Atrazine"}))
    assert eaie_res["status"] == "error"
    assert eaie_res["error_code"] == "LOCAL_COMPUTE_DISABLED"


def test_async_jobs_queue_without_executing_on_local_host(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("ENZYSOIL_REMOTE_WORKER_URL", raising=False)
    for key in ("K_SERVICE", "CLOUD_RUN_JOB", "CLOUD_BATCH_JOB_ID", "GAE_SERVICE", "ENZYSOIL_RUNTIME_ROLE"):
        monkeypatch.delenv(key, raising=False)

    jm = JobManager()
    executed_locally = False

    async def _heavy_coro():
        nonlocal executed_locally
        executed_locally = True
        return {"ok": True}

    job_id = asyncio.run(jm.submit_job("de_novo_design", "Chlorpyrifos", coro_func=_heavy_coro))
    job = jm.get_job(job_id)
    assert job is not None
    assert job["status"] == "queued_cloud_unavailable"
    assert job["executed_locally"] is False
    assert executed_locally is False

    resp = client.post(
        "/api/engine/jobs/submit",
        json={"job_type": "de_novo_design", "target_name": "Chlorpyrifos", "parameters": {}},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "queued_cloud_unavailable"
    assert body["executed_locally"] is False


def test_heavy_endpoints_fail_closed_locally_and_proxy_to_remote_worker(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("ENZYSOIL_REMOTE_WORKER_URL", raising=False)
    for key in ("K_SERVICE", "CLOUD_RUN_JOB", "CLOUD_BATCH_JOB_ID", "GAE_SERVICE", "ENZYSOIL_RUNTIME_ROLE"):
        monkeypatch.delenv(key, raising=False)

    # 1. Fails closed with HTTP 503 when unconfigured
    for method, path, payload in (
        ("post", "/api/denovo/design", {"compound_name": "Atrazine"}),
        ("post", "/api/research", {"pesticide": "Atrazine"}),
        ("post", "/api/engine/orchestrator/run", {"pesticide_name": "Atrazine"}),
        ("post", "/api/engine/multiagent/research", {"compound_name": "Atrazine"}),
        ("post", "/api/intelligence/research/run", {"target_name": "Atrazine"}),
        ("get", "/api/pathways/reference", None),
    ):
        resp = getattr(client, method)(path, json=payload) if payload is not None else getattr(client, method)(path)
        assert resp.status_code == 503, f"Expected 503 for {path}, got {resp.status_code}"
        detail = resp.json()["detail"]
        assert detail["error"] == "cloud_compute_unavailable"
        assert detail["executed_locally"] is False

    # EAIE rejects local model IDs and fails closed when unconfigured
    bad_eaie = client.post("/api/eaie/chat/stream", json={"conversation_id": "c1", "message": "hi", "model": "eslm-1.5b"})
    assert bad_eaie.status_code == 410

    no_cloud_eaie = client.post("/api/eaie/chat/stream", json={"conversation_id": "c1", "message": "hi", "model": "gemini-2.5-flash"})
    assert no_cloud_eaie.status_code == 200
    assert "CLOUD_UNAVAILABLE" in no_cloud_eaie.text

    # 2. Forwards to configured remote Cloud Run worker without local execution
    monkeypatch.setenv("ENZYSOIL_REMOTE_WORKER_URL", "https://enzysoil-worker.example.run.app")
    called = []

    class _FakeResp:
        status_code = 200
        text = "{}"

        def json(self):
            return {"status": "completed_remote", "remote": True}

    async def _fake_request(self, method, url, json=None, params=None, headers=None):
        called.append((method, url))
        return _FakeResp()

    monkeypatch.setattr(httpx.AsyncClient, "request", _fake_request)
    proxy_resp = client.post("/api/denovo/design", json={"compound_name": "Atrazine"})
    assert proxy_resp.status_code == 200
    proxy_data = proxy_resp.json()
    assert proxy_data["status"] == "completed_remote"
    assert proxy_data["executed_locally"] is False
    assert called == [("POST", "https://enzysoil-worker.example.run.app/api/denovo/design")]


def test_persistence_manager_refuses_silent_local_sqlite_writes(monkeypatch: pytest.MonkeyPatch):
    for key in ("CLOUD_SQL_DSN", "DATABASE_URL", "SUPABASE_URL", "SUPABASE_KEY"):
        monkeypatch.delenv(key, raising=False)

    pm = StagingPersistenceManager()
    st = pm.get_database_status()
    assert st["cloud_database_configured"] is False
    assert st["persistence_ready"] is False
    assert st["local_write_fallback_disabled"] is True

    with pytest.raises(CloudServiceUnavailableError):
        pm.save_research_run({"task_id": "test_123"})


def test_lightweight_thin_client_routes_and_frontend_hygiene():
    health = client.get("/api/health")
    assert health.status_code == 200
    hdata = health.json()
    assert hdata["local_compute_disabled"] is True
    assert hdata["cloud_posture"]["local_fallback_disabled"] is True

    home = client.get("/")
    assert home.status_code == 200
    assert "100% On-Device Local" not in home.text
    assert "Apple M3 (8 Cores)" not in home.text
    assert 'id="tab-studio"' in home.text
    assert 'id="tab-settings"' in home.text
    assert 'id="studioNaturalDiscoverySection"' in home.text

    js_path = Path(__file__).resolve().parent.parent / "app" / "static" / "app.js"
    js_text = js_path.read_text(encoding="utf-8")
    assert "http://127.0.0.1:8000" not in js_text
    assert "eslmRefreshDiagnostics" not in js_text
    assert "refreshCloudStatus" in js_text


def test_resource_usage_and_darwin_lock_proof(monkeypatch: pytest.MonkeyPatch):
    import resource
    import subprocess
    import sys

    # Force darwin check even if ENZYSOIL_RUNTIME_ROLE=cloud_worker is set
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setenv("ENZYSOIL_RUNTIME_ROLE", "cloud_worker")
    assert is_cloud_worker_runtime() is False

    # Prove diagnostics never executes local sysctl/vm_stat/ps subprocesses
    def _fail_subprocess(*args, **kwargs):
        raise AssertionError("Subprocess OS probe must not run in Cloud-Only mode")

    monkeypatch.setattr(subprocess, "check_output", _fail_subprocess)
    telemetry = get_hardware_telemetry()
    assert telemetry["local_compute_disabled"] is True

    # Measure memory footprint before and after queued job + blocked heavy calls
    monkeypatch.delenv("ENZYSOIL_REMOTE_WORKER_URL", raising=False)
    rss_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    for _ in range(5):
        r1 = client.post("/api/denovo/design", json={"compound_name": "Atrazine"})
        assert r1.status_code == 503
        r2 = client.post("/api/engine/jobs/submit", json={"job_type": "de_novo_design", "target_name": "Atrazine"})
        assert r2.status_code == 200
        assert r2.json()["status"] == "queued_cloud_unavailable"
        assert r2.json()["executed_locally"] is False
    rss_after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

    # macOS reports ru_maxrss in bytes, Linux in KB; keep overhead check platform-safe (< 20 MB)
    rss_delta_bytes = (rss_after - rss_before) * (1024 if sys.platform.startswith("linux") else 1)
    assert rss_delta_bytes < 20 * 1024 * 1024

    for forbidden_mod in ("llama_cpp", "mlx", "mlx_lm", "torch", "esm", "ollama"):
        assert forbidden_mod not in sys.modules

