"""
ES-SVE Gate 10: Final Scientific Audit & Evidence Tier Synthesizer
Synthesizes the outputs of Gates 1 through 9, assigns the official 7-tier
evidence classification, and generates transparency disclaimers.
"""

from __future__ import annotations
from typing import Dict, Any, List
from ..constants import (
    GATE_10_FINAL_AUDIT,
    EVIDENCE_VERIFIED_EXPERIMENTAL,
    EVIDENCE_PUBLISHED_BIOCHEMICAL,
    EVIDENCE_COMPUTATIONALLY_SUPPORTED,
    EVIDENCE_LITERATURE_HYPOTHESIS,
    EVIDENCE_AI_HYPOTHESIS,
    EVIDENCE_UNVERIFIED,
    EVIDENCE_CONTRADICTED,
    STATUS_PASSED,
    STATUS_DOWNGRADED,
    STATUS_REJECTED
)

class FinalScientificAuditGate:
    """Gate 10: Evaluates full Quality Gate cascade and determines final evidence tier."""

    def synthesize_audit(
        self,
        claim_text: str,
        compound_name: str,
        gate_results: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Synthesizes Gate 1 through Gate 9 findings and establishes the formal scientific verdict.
        """
        critical_failures = []
        warnings = []
        tiers = []

        for gate_name, res in gate_results.items():
            status = res.get("status", "PASS")
            tier = res.get("evidence_tier")
            if tier:
                tiers.append(tier)

            if status == "FAIL":
                critical_failures.append(f"{gate_name}: {res.get('error', 'Critical check failed')}")
            elif status == "WARN":
                warnings.append(f"{gate_name}: {res.get('notes', 'Advisory warning')}")

        # Determine overall status and evidence tier
        if critical_failures:
            overall_status = STATUS_REJECTED
            final_tier = EVIDENCE_CONTRADICTED
            verdict_summary = "CONTRADICTED BY SCIENTIFIC EVIDENCE: Critical physical or chemical contradictions detected."
        elif EVIDENCE_CONTRADICTED in tiers:
            overall_status = STATUS_REJECTED
            final_tier = EVIDENCE_CONTRADICTED
            verdict_summary = "CONTRADICTED: Contains elements conflicting with verified scientific knowledge."
        elif all(t == EVIDENCE_VERIFIED_EXPERIMENTAL for t in tiers if t):
            overall_status = STATUS_PASSED
            final_tier = EVIDENCE_VERIFIED_EXPERIMENTAL
            verdict_summary = "VERIFIED EXPERIMENTAL: Direct wet-lab or authoritative database records substantiate this claim."
        elif any(t == EVIDENCE_PUBLISHED_BIOCHEMICAL for t in tiers):
            overall_status = STATUS_PASSED
            final_tier = EVIDENCE_PUBLISHED_BIOCHEMICAL
            verdict_summary = "PUBLISHED BIOCHEMICAL EVIDENCE: Supported by peer-reviewed studies on homologous or related systems."
        elif any(t == EVIDENCE_COMPUTATIONALLY_SUPPORTED for t in tiers):
            overall_status = STATUS_PASSED
            final_tier = EVIDENCE_COMPUTATIONALLY_SUPPORTED
            verdict_summary = "COMPUTATIONALLY SUPPORTED: Validated by in silico design pipelines; wet-lab function remains unproven."
        elif any(t == EVIDENCE_LITERATURE_HYPOTHESIS for t in tiers):
            overall_status = STATUS_DOWNGRADED
            final_tier = EVIDENCE_LITERATURE_HYPOTHESIS
            verdict_summary = "LITERATURE-SUPPORTED HYPOTHESIS: Consistent with literature principles, but unverified for target reaction."
        elif any(t == EVIDENCE_AI_HYPOTHESIS for t in tiers):
            overall_status = STATUS_DOWNGRADED
            final_tier = EVIDENCE_AI_HYPOTHESIS
            verdict_summary = "AI-GENERATED HYPOTHESIS: Theoretical proposal requiring independent experimental verification."
        else:
            overall_status = STATUS_DOWNGRADED
            final_tier = EVIDENCE_UNVERIFIED
            verdict_summary = "UNVERIFIED: Insufficient experimental or database evidence available."

        # Required disclaimer based on tier
        if final_tier in [EVIDENCE_COMPUTATIONALLY_SUPPORTED, EVIDENCE_AI_HYPOTHESIS, EVIDENCE_LITERATURE_HYPOTHESIS]:
            disclaimer = (
                "Notice: Computational enzyme designs and predicted metabolic steps represent theoretical models. "
                "Experimental expression, enzymatic kinetic assays (Km, kcat), and soil microcosm testing are required before field application."
            )
        elif final_tier == EVIDENCE_CONTRADICTED:
            disclaimer = "Notice: This proposal failed critical scientific gates and must not be used as a design basis."
        else:
            disclaimer = "Notice: Verified against authoritative databases (PPDB / M-CSA / UniProt / PDB)."

        return {
            "gate": GATE_10_FINAL_AUDIT,
            "overall_status": overall_status,
            "evidence_tier": final_tier,
            "verdict_summary": verdict_summary,
            "critical_failures": critical_failures,
            "advisory_warnings": warnings,
            "disclaimer": disclaimer,
            "quality_gates_count": len(gate_results)
        }

final_audit_gate = FinalScientificAuditGate()
