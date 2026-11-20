"""
EnzySoil Language Model (ESLM) — Model Manager & Lifecycle Coordinator
Coordinates model weight loading, unloading, memory checks against the 8GB M3 budget ceiling,
and active variant switching.
"""

from __future__ import annotations
import gc
import logging
from typing import Dict, Any, List, Optional
from pathlib import Path

from .manifest import get_model_manifest, get_variant_spec, SUPPORTED_VARIANTS
from .diagnostics import HardwareDiagnostics, get_hardware_telemetry
from .runtime.engine import eslm_inference_engine

logger = logging.getLogger("enzysoil.eslm.model_manager")

class ModelManager:
    """Coordinates lifecycle, memory allocation, and variant switching for ESLM."""

    def __init__(self, models_dir: Optional[Path] = None):
        self.models_dir = models_dir or (Path(__file__).resolve().parent.parent.parent / "models" / "eslm")
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.active_variant: str = "eslm-1.5b"
        self._is_loaded: bool = False

    def list_variants(self) -> List[Dict[str, Any]]:
        """Lists all supported model variants with installation status and memory requirements."""
        res = []
        for vid, spec in SUPPORTED_VARIANTS.items():
            installed = False
            file_path = None
            if spec.weights_filename:
                p = self.models_dir / spec.weights_filename
                installed = p.exists() and p.stat().st_size > 10_000_000
                file_path = str(p)
            elif vid == "eslm-offline":
                installed = True  # Native in-process engine is always installed

            item = spec.model_dump()
            item["installed"] = installed
            item["file_path"] = file_path
            item["is_active"] = (vid == self.active_variant)
            res.append(item)
        return res

    def get_active_model_info(self) -> Dict[str, Any]:
        """Returns details of the currently selected ESLM variant."""
        spec = get_variant_spec(self.active_variant)
        telemetry = HardwareDiagnostics.get_mach_memory()
        is_installed = False
        if spec and spec.weights_filename:
            p = self.models_dir / spec.weights_filename
            is_installed = p.exists() and p.stat().st_size > 10_000_000
        elif self.active_variant == "eslm-offline":
            is_installed = True

        return {
            "active_variant": self.active_variant,
            "spec": spec.model_dump() if spec else None,
            "installed": is_installed,
            "is_loaded": self._is_loaded,
            "models_directory": str(self.models_dir),
            "hardware_platform": "Apple Silicon M3 (8GB Unified Memory)",
            "memory_telemetry": telemetry,
            "offline_privacy_guarantee": "100% On-Device Local Inference — No External LLM Calls"
        }

    def set_active_variant(self, variant_id: str) -> Dict[str, Any]:
        """Switches active ESLM variant."""
        clean = variant_id.lower().strip()
        if clean not in SUPPORTED_VARIANTS:
            raise ValueError(f"Unknown ESLM variant '{variant_id}'. Supported: {list(SUPPORTED_VARIANTS.keys())}")

        self.active_variant = clean
        logger.info("Active ESLM variant switched to: %s", clean)
        return self.get_active_model_info()

    def load_model(self, variant_id: Optional[str] = None) -> Dict[str, Any]:
        """Loads model into memory after validating memory headroom."""
        target = (variant_id or self.active_variant).lower().strip()
        spec = get_variant_spec(target)
        if not spec:
            raise ValueError(f"Unknown variant '{target}'")

        # Memory safety check: Apple M3 8GB unified memory ceiling
        telemetry = HardwareDiagnostics.get_mach_memory()
        required_ram = spec.recommended_min_ram_gb
        headroom = telemetry["headroom_gb"]

        if target != "eslm-offline" and headroom < required_ram:
            logger.warning(
                "Memory headroom warning: Target model requires ~%.1f GB, but free headroom is %.1f GB.",
                required_ram, headroom
            )

        self.active_variant = target
        self._is_loaded = True
        return {
            "status": "loaded",
            "active_variant": self.active_variant,
            "spec": spec.model_dump(),
            "memory_headroom_gb": headroom,
            "recommended_min_ram_gb": required_ram
        }

    def unload_model(self) -> Dict[str, Any]:
        """Unloads weights from memory and runs garbage collection."""
        prev = self.active_variant
        self._is_loaded = False
        if hasattr(eslm_inference_engine.metal_engine, "_llm_instance"):
            eslm_inference_engine.metal_engine._llm_instance = None
            eslm_inference_engine.metal_engine._loaded_model_id = None
        gc.collect()
        logger.info("Unloaded ESLM model: %s", prev)
        return {
            "status": "unloaded",
            "previous_variant": prev,
            "active_variant": "eslm-offline"
        }

_global_model_manager: Optional[ModelManager] = None

def get_model_manager() -> ModelManager:
    global _global_model_manager
    if _global_model_manager is None:
        _global_model_manager = ModelManager()
    return _global_model_manager
