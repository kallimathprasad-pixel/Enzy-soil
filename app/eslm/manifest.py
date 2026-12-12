"""
EnzySoil Language Model (ESLM) — Manifest & Provenance Registry
Defines model metadata, upstream base lineage, quantization specs,
and honest attribution without false foundation-model training claims.
"""

from __future__ import annotations
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

class ModelVariantSpec(BaseModel):
    variant_id: str
    display_name: str
    version: str = "v1.0.0-metal"
    base_lineage: str
    upstream_creator: str
    upstream_license: str
    parameter_count: str
    quantization_format: str
    context_window_tokens: int
    weights_filename: Optional[str] = None
    expected_size_gb: float
    recommended_min_ram_gb: float
    target_hardware: str = "DISABLED ON LOCAL HARDWARE (Cloud Inference Required)"
    supports_metal_acceleration: bool = False
    enzysoil_adapter_version: str = "enzysoil-chem-v1"
    description: str
    zero_fabrication_policy: bool = True
    local_execution_blocked: bool = True
    attribution_notes: str

SUPPORTED_VARIANTS: Dict[str, ModelVariantSpec] = {
    "eslm-1.5b": ModelVariantSpec(
        variant_id="eslm-1.5b",
        display_name="ESLM-1.5B (Local Metal • Fast)",
        version="v1.0.0-metal",
        base_lineage="Qwen/Qwen2.5-1.5B-Instruct",
        upstream_creator="Alibaba Qwen Team",
        upstream_license="Apache-2.0",
        parameter_count="1.54B",
        quantization_format="GGUF Q4_K_M",
        context_window_tokens=4096,
        weights_filename="eslm-1.5b-q4_k_m.gguf",
        expected_size_gb=1.08,
        recommended_min_ram_gb=2.0,
        target_hardware="DISABLED (Remote Cloud LLM Required)",
        supports_metal_acceleration=False,
        enzysoil_adapter_version="enzysoil-biocatalysis-lora-v1",
        description="Fast local biochemical reasoning engine with native Apple Metal acceleration, optimized for real-time tool calling and low-latency interaction.",
        zero_fabrication_policy=True,
        attribution_notes=(
            "Honest Lineage Notice: ESLM-1.5B is built on the open-weight Qwen2.5-1.5B-Instruct base architecture. "
            "EnzySoil AI authored the domain fine-tuning dataset, biochemical tool-calling adapters, and ES-SVE "
            "scientific verification gates. Upstream foundation weights are property of Alibaba Qwen."
        )
    ),
    "eslm-3b": ModelVariantSpec(
        variant_id="eslm-3b",
        display_name="ESLM-3B (Local Metal • Deep Reasoning)",
        version="v1.0.0-metal",
        base_lineage="meta-llama/Llama-3.2-3B-Instruct",
        upstream_creator="Meta AI",
        upstream_license="Llama 3.2 Community License",
        parameter_count="3.21B",
        quantization_format="GGUF Q4_K_M",
        context_window_tokens=8192,
        weights_filename="eslm-3b-q4_k_m.gguf",
        expected_size_gb=1.98,
        recommended_min_ram_gb=3.5,
        target_hardware="DISABLED (Remote Cloud LLM Required)",
        supports_metal_acceleration=False,
        enzysoil_adapter_version="enzysoil-biocatalysis-lora-v1",
        description="Deep biological synthesis and multi-step pathway reasoning engine with native Apple Metal acceleration.",
        zero_fabrication_policy=True,
        attribution_notes=(
            "Honest Lineage Notice: ESLM-3B is built on the open-weight Llama-3.2-3B-Instruct base architecture. "
            "EnzySoil AI authored the domain fine-tuning dataset, catalytic residue invariant protections, "
            "and ES-SVE verification gates. Upstream foundation weights are property of Meta AI."
        )
    ),
    "eslm-offline": ModelVariantSpec(
        variant_id="eslm-offline",
        display_name="ESLM-Offline (Deterministic Scientific Synthesis)",
        version="v1.0.0-offline",
        base_lineage="EnzySoil Scientific Verification Engine (ES-SVE)",
        upstream_creator="EnzySoil AI",
        upstream_license="Proprietary / Built-in",
        parameter_count="Symbolic & Deterministic Biochemical Rules",
        quantization_format="In-Process Native",
        context_window_tokens=16384,
        weights_filename=None,
        expected_size_gb=0.0,
        recommended_min_ram_gb=0.2,
        target_hardware="Any CPU / Apple Silicon",
        supports_metal_acceleration=False,
        enzysoil_adapter_version="es-sve-core",
        description="Zero-dependency, 100% offline deterministic scientific synthesis engine. Produces verifiable biochemical reasoning without downloading external model weights.",
        zero_fabrication_policy=True,
        attribution_notes=(
            "EnzySoil Native Engine: Pure offline deterministic reasoning pipeline executing verified "
            "enzymatic and chemical transformations with 10 mandatory ES-SVE quality gates."
        )
    )
}

class ESLMManifest(BaseModel):
    model_name: str = "EnzySoil Language Model (ESLM — Local Runtime Disabled)"
    system_version: str = "cloud-only-v1"
    default_variant: str = "disabled"
    supported_variants: Dict[str, ModelVariantSpec] = SUPPORTED_VARIANTS
    policy: str = "Cloud-First Only — Local Metal/GGUF/Fallback Inference Disabled"
    hardware_ceiling: str = "N/A (Remote Cloud Infrastructure)"
    offline_privacy_guarantee: str = "Local Inference Disabled — Remote Cloud APIs Required"

def get_model_manifest() -> ESLMManifest:
    """Returns the platform-wide ESLM manifest."""
    return ESLMManifest()

def get_variant_spec(variant_id: str) -> Optional[ModelVariantSpec]:
    """Retrieves spec for a specific ESLM variant."""
    clean_id = variant_id.lower().strip()
    return SUPPORTED_VARIANTS.get(clean_id)
