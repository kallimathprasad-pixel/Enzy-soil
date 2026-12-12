"""
EnzySoil Language Model (ESLM) — Disabled Local Model Lifecycle Manager
=======================================================================
Local GGUF weight loading, Metal acceleration, and Apple M3 memory allocation are
permanently disabled. This module reports Cloud-Only status safely.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..cloud_guard import block_local_model_runtime, get_cloud_posture
from .manifest import SUPPORTED_VARIANTS, get_variant_spec

logger = logging.getLogger("enzysoil.eslm.model_manager")


class ModelManager:
    """Reports disabled local model status; refuses any local GGUF loading."""

    def __init__(self, models_dir: Optional[Path] = None):
        self.models_dir = models_dir or (Path(__file__).resolve().parent.parent.parent.parent / "models" / "eslm")
        self.active_variant: str = "disabled"
        self._is_loaded: bool = False

    def list_variants(self) -> List[Dict[str, Any]]:
        res = []
        for vid, spec in SUPPORTED_VARIANTS.items():
            item = spec.model_dump()
            item["installed"] = False
            item["file_path"] = None
            item["is_active"] = False
            item["local_execution_blocked"] = True
            res.append(item)
        return res

    def get_active_model_info(self) -> Dict[str, Any]:
        return {
            "active_variant": "disabled",
            "spec": None,
            "installed": False,
            "is_loaded": False,
            "local_compute_disabled": True,
            "hardware_platform": "Cloud-Only Architecture (Local MacBook Compute Disabled)",
            "memory_telemetry": {"total_gb": 0.0, "used_gb": 0.0, "free_gb": 0.0, "headroom_gb": 0.0},
            "cloud_posture": get_cloud_posture(),
            "offline_privacy_guarantee": "Local On-Device Inference Disabled — Cloud AI APIs Required",
        }

    def set_active_variant(self, variant_id: str) -> Dict[str, Any]:
        block_local_model_runtime(f"ESLM local variant '{variant_id}'")

    def load_model(self, variant_id: Optional[str] = None) -> Dict[str, Any]:
        block_local_model_runtime(f"ESLM load_model({variant_id})")

    def unload_model(self) -> Dict[str, Any]:
        self._is_loaded = False
        self.active_variant = "disabled"
        return {
            "status": "disabled",
            "previous_variant": "disabled",
            "active_variant": "disabled",
            "local_compute_disabled": True,
        }


_global_model_manager: Optional[ModelManager] = None


def get_model_manager() -> ModelManager:
    global _global_model_manager
    if _global_model_manager is None:
        _global_model_manager = ModelManager()
    return _global_model_manager
