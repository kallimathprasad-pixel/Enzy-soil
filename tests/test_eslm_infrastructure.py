"""
EnzySoil AI — Test Suite Confirming Local ESLM / Apple Metal Decommissioning
Validates that local Apple Metal diagnostics, local GGUF loading, on-device
inference streaming, and local LoRA preparation are disabled in favor of
remote Cloud AI services.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.cloud_guard import LocalComputeBlockedError
from app.eslm.diagnostics import get_hardware_telemetry
from app.eslm.knowledge.store import get_knowledge_store
from app.eslm.manifest import get_model_manifest
from app.eslm.model_manager import get_model_manager
from app.eslm.runtime.engine import (
    DeterministicScientificEngine,
    LocalMetalEngine,
    eslm_inference_engine,
)
from app.main import app

client = TestClient(app)


def test_eslm_manifest_marked_disabled_locally():
    manifest = get_model_manifest()
    assert manifest.default_variant == "disabled"
    assert "eslm-1.5b" in manifest.supported_variants
    for spec in manifest.supported_variants.values():
        assert spec.supports_metal_acceleration is False
        assert spec.local_execution_blocked is True


def test_hardware_diagnostics_local_probing_disabled():
    telemetry = get_hardware_telemetry()
    assert telemetry["total_ram_gb"] == 0.0
    assert telemetry["used_ram_gb"] == 0.0
    assert telemetry["free_ram_gb"] == 0.0
    assert telemetry["metal_acceleration_active"] is False
    assert telemetry["safe_to_load_model"] is False
    assert telemetry["local_compute_disabled"] is True
    assert "Local" in telemetry["privacy_status"]


def test_scientific_knowledge_store_readonly_catalog():
    store = get_knowledge_store()
    fen = store.lookup_compound("fenthion")
    assert fen is not None
    assert fen["name"] == "Fenthion"

    prof = store.lookup_catalytic_profile("3.1.8.1")
    assert prof is not None
    assert "Phosphotriesterase" in prof.get("enzyme_name", "")


def test_model_manager_blocks_local_loading():
    mm = get_model_manager()
    variants = mm.list_variants()
    assert len(variants) >= 3
    for v in variants:
        assert v["installed"] is False
        assert v["local_execution_blocked"] is True

    info = mm.get_active_model_info()
    assert info["active_variant"] == "disabled"
    assert info["local_compute_disabled"] is True

    with pytest.raises(LocalComputeBlockedError):
        mm.set_active_variant("eslm-offline")
    with pytest.raises(LocalComputeBlockedError):
        mm.load_model("eslm-1.5b")

    unloaded = mm.unload_model()
    assert unloaded["status"] == "disabled"


def test_eslm_inference_engines_fail_closed():
    async def _run(engine_obj, variant):
        return await engine_obj.generate_response(
            messages=[{"role": "user", "content": "Analyze fenthion"}],
            system_prompt="sys",
            variant_id=variant,
        )

    for eng, var in (
        (eslm_inference_engine, "eslm-offline"),
        (eslm_inference_engine, "eslm-1.5b"),
        (LocalMetalEngine(), "eslm-1.5b"),
        (DeterministicScientificEngine(), "eslm-offline"),
    ):
        with pytest.raises(LocalComputeBlockedError):
            asyncio.run(_run(eng, var))


def test_api_eslm_routes_report_disabled_and_block_compute():
    resp_info = client.get("/api/eslm/model/info")
    assert resp_info.status_code == 200
    assert resp_info.json()["local_compute_disabled"] is True

    resp_vars = client.get("/api/eslm/variants")
    assert resp_vars.status_code == 200
    assert resp_vars.json()["local_compute_disabled"] is True

    resp_diag = client.get("/api/eslm/diagnostics")
    assert resp_diag.status_code == 200
    diag = resp_diag.json()
    assert diag["local_compute_disabled"] is True
    assert diag["metal_acceleration_active"] is False

    resp_load = client.post("/api/eslm/model/load", json={"variant_id": "eslm-offline"})
    assert resp_load.status_code == 410

    resp_stream = client.post("/api/eslm/chat/stream", json={"message": "Analyze atrazine"})
    assert resp_stream.status_code == 410

    resp_prep = client.post("/api/eslm/training/prepare", json={"limit": 5})
    assert resp_prep.status_code == 410
