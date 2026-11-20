"""
EnzySoil Language Model (ESLM) — Core Package
Independent, self-hosted, scientifically verified language model infrastructure
optimized for Apple Silicon Metal unified memory.
"""

from .manifest import ESLMManifest, get_model_manifest, SUPPORTED_VARIANTS
from .diagnostics import HardwareDiagnostics, get_hardware_telemetry
from .model_manager import ModelManager, get_model_manager

__all__ = [
    "ESLMManifest",
    "get_model_manifest",
    "SUPPORTED_VARIANTS",
    "HardwareDiagnostics",
    "get_hardware_telemetry",
    "ModelManager",
    "get_model_manager",
]
