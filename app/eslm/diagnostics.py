"""
EnzySoil Cloud Infrastructure Diagnostics
=======================================
Local macOS sysctl/vm_stat/Metal GPU probing has been permanently disabled so the
MacBook developer machine is never treated as a compute or inference server.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict
from pydantic import BaseModel, Field

from ..cloud_guard import get_cloud_posture

logger = logging.getLogger("enzysoil.eslm.diagnostics")


class HardwareTelemetry(BaseModel):
    timestamp: float = Field(default_factory=time.time)
    platform: str = "Cloud-First Architecture (Local MacBook Compute Disabled)"
    total_ram_gb: float = 0.0
    used_ram_gb: float = 0.0
    free_ram_gb: float = 0.0
    ram_usage_percent: float = 0.0
    process_rss_mb: float = 0.0
    cpu_percent: float = 0.0
    metal_device: str = "Disabled (Zero Local GPU/Metal Execution)"
    metal_acceleration_active: bool = False
    memory_headroom_gb: float = 0.0
    safe_to_load_model: bool = False
    local_compute_disabled: bool = True
    active_model_variant: str = "cloud_only"
    inference_stats: Dict[str, Any] = Field(default_factory=dict)
    privacy_status: str = "Cloud Inference Only — Local Compute & Silent Fallbacks Disabled"
    cloud_posture: Dict[str, Any] = Field(default_factory=dict)


class InferenceSpeedTracker:
    """No-op cloud latency tracker kept for import compatibility."""

    def __init__(self):
        self._total_tokens_generated: int = 0
        self._total_generation_seconds: float = 0.0
        self._recent_tok_per_sec: float = 0.0
        self._recent_ttft_ms: float = 0.0

    def record_turn(self, num_tokens: int, duration_seconds: float, ttft_ms: float = 0.0):
        if duration_seconds > 0 and num_tokens > 0:
            self._recent_tok_per_sec = round(num_tokens / duration_seconds, 1)
            self._total_tokens_generated += num_tokens
            self._total_generation_seconds += duration_seconds
        if ttft_ms > 0:
            self._recent_ttft_ms = round(ttft_ms, 1)

    def get_stats(self) -> Dict[str, Any]:
        avg_speed = 0.0
        if self._total_generation_seconds > 0 and self._total_tokens_generated > 0:
            avg_speed = round(self._total_tokens_generated / self._total_generation_seconds, 1)
        return {
            "recent_tok_per_sec": self._recent_tok_per_sec,
            "avg_tok_per_sec": avg_speed,
            "recent_ttft_ms": self._recent_ttft_ms,
            "total_tokens_generated": self._total_tokens_generated,
            "total_generation_time_sec": round(self._total_generation_seconds, 2),
        }


speed_tracker = InferenceSpeedTracker()


class HardwareDiagnostics:
    """Safe cloud-posture reporter (local Mach kernel / sysctl / vm_stat probing removed)."""

    @classmethod
    def get_mach_memory(cls) -> Dict[str, float]:
        """Local workstation RAM probing is disabled in Cloud-Only mode."""
        return {
            "total_gb": 0.0,
            "used_gb": 0.0,
            "free_gb": 0.0,
            "percent": 0.0,
            "headroom_gb": 0.0,
        }

    @classmethod
    def get_process_rss(cls) -> float:
        return 0.0

    @classmethod
    def get_telemetry(cls, active_variant: str = "cloud_only") -> HardwareTelemetry:
        posture = get_cloud_posture()
        return HardwareTelemetry(
            timestamp=time.time(),
            active_model_variant=active_variant,
            inference_stats=speed_tracker.get_stats(),
            cloud_posture=posture,
        )


def get_hardware_telemetry(active_variant: str = "cloud_only") -> Dict[str, Any]:
    return HardwareDiagnostics.get_telemetry(active_variant).model_dump()
