"""
EnzySoil AI — Test Suite for EnzySoil Language Model (ESLM) Infrastructure
Validates model manifests, on-device Metal hardware diagnostics, offline RAG retrieval,
in-process streaming inference, model manager lifecycle, and REST/SSE API endpoints.
"""

import pytest
import asyncio
from fastapi.testclient import TestClient

from app.main import app
from app.eslm.manifest import get_model_manifest, get_variant_spec, SUPPORTED_VARIANTS
from app.eslm.diagnostics import HardwareDiagnostics, get_hardware_telemetry, speed_tracker
from app.eslm.knowledge.store import get_knowledge_store
from app.eslm.model_manager import get_model_manager
from app.eslm.runtime.engine import eslm_inference_engine, DeterministicScientificEngine

client = TestClient(app)

def test_eslm_manifest_and_lineages():
    manifest = get_model_manifest()
    assert manifest.model_name == "EnzySoil Language Model (ESLM)"
    assert "eslm-1.5b" in manifest.supported_variants
    assert "eslm-3b" in manifest.supported_variants
    assert "eslm-offline" in manifest.supported_variants

    v15 = manifest.supported_variants["eslm-1.5b"]
    assert "Qwen2.5-1.5B" in v15.base_lineage
    assert v15.parameter_count == "1.54B"
    assert v15.supports_metal_acceleration is True
    assert v15.zero_fabrication_policy is True
    assert "Alibaba Qwen" in v15.attribution_notes

    v3 = manifest.supported_variants["eslm-3b"]
    assert "Llama-3.2-3B" in v3.base_lineage
    assert v3.supports_metal_acceleration is True
    assert "Meta AI" in v3.attribution_notes

    v_off = manifest.supported_variants["eslm-offline"]
    assert v_off.expected_size_gb == 0.0

def test_hardware_diagnostics_telemetry():
    telemetry = get_hardware_telemetry()
    assert telemetry["total_ram_gb"] > 0
    assert telemetry["used_ram_gb"] > 0
    assert telemetry["free_ram_gb"] >= 0
    assert "macOS" in telemetry["platform"]
    assert "Apple" in telemetry["metal_device"]
    assert telemetry["metal_acceleration_active"] is True
    assert "100% On-Device" in telemetry["privacy_status"]
    assert telemetry["process_rss_mb"] > 0

def test_scientific_knowledge_store():
    store = get_knowledge_store()

    # Compound lookup
    fen = store.lookup_compound("fenthion")
    assert fen is not None
    assert fen["name"] == "Fenthion"
    assert "Organophosphate" in fen.get("chemical_class", "")

    # Catalytic profile lookup
    prof = store.lookup_catalytic_profile("3.1.8.1")
    assert prof is not None
    assert "Phosphotriesterase" in prof.get("enzyme_name", "")
    assert len(prof.get("residues", [])) >= 3

    # RAG prompt context retrieval
    ctx = store.retrieve_context_for_prompt("How does phosphotriesterase degrade fenthion?")
    assert "Fenthion" in ctx
    assert "Verified Catalytic Site Profile" in ctx

def test_model_manager_lifecycle():
    mm = get_model_manager()
    variants = mm.list_variants()
    assert len(variants) >= 3

    # Active model info
    info = mm.get_active_model_info()
    assert "active_variant" in info
    assert info["hardware_platform"] == "Apple Silicon M3 (8GB Unified Memory)"

    # Switch variant
    switched = mm.set_active_variant("eslm-offline")
    assert switched["active_variant"] == "eslm-offline"

    # Load model
    loaded = mm.load_model("eslm-offline")
    assert loaded["status"] == "loaded"

    # Unload model
    unloaded = mm.unload_model()
    assert unloaded["status"] == "unloaded"

def test_eslm_inference_engine_streaming():
    async def _run():
        engine = eslm_inference_engine
        messages = [
            {"role": "user", "content": "Analyze the degradation of fenthion and specify invariant catalytic residues."}
        ]
        chunks = []
        async for chunk in engine.stream_chat(
            messages=messages,
            system_prompt="You are ESLM.",
            variant_id="eslm-offline"
        ):
            chunks.append(chunk)

        full_text = "".join(chunks)
        assert len(chunks) > 5
        assert "Fenthion" in full_text
        assert "EnzySoil Language Model (ESLM)" in full_text
        assert "Catalytic Triad" in full_text or "Active-Site" in full_text

    asyncio.run(_run())

def test_api_eslm_model_info():
    resp = client.get("/api/eslm/model/info")
    assert resp.status_code == 200
    data = resp.json()
    assert "active_variant" in data
    assert "spec" in data
    assert "memory_telemetry" in data

def test_api_eslm_variants():
    resp = client.get("/api/eslm/variants")
    assert resp.status_code == 200
    data = resp.json()
    assert "manifest" in data
    assert "variants" in data
    assert len(data["variants"]) >= 3

def test_api_eslm_diagnostics():
    resp = client.get("/api/eslm/diagnostics")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_ram_gb" in data
    assert "metal_device" in data
    assert data["safe_to_load_model"] in (True, False)

def test_api_eslm_model_load_and_unload():
    resp_load = client.post("/api/eslm/model/load", json={"variant_id": "eslm-offline"})
    assert resp_load.status_code == 200
    assert resp_load.json()["status"] == "loaded"

    resp_unload = client.post("/api/eslm/model/unload")
    assert resp_unload.status_code == 200
    assert resp_unload.json()["status"] == "unloaded"

def test_api_eslm_training_prepare():
    resp = client.post("/api/eslm/training/prepare", json={"limit": 5})
    assert resp.status_code == 200
    data = resp.json()
    assert "dataset" in data
    assert data["dataset"]["total_examples"] >= 5
    assert "training_plan" in data
    assert "config" in data["training_plan"]
