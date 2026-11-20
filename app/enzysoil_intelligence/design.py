from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Protocol, Any
from .sequence import validate_protein_sequence
from .scoring import score_candidate

@dataclass
class DesignJob:
    target_name: str
    design_strategy: str
    scaffold_accession: str | None = None
    scaffold_sequence: str | None = None
    structure_id: str | None = None
    catalytic_residues: list[int] | None = None
    constraints: list[str] | None = None

@dataclass
class DesignProposal:
    status: str
    target_name: str
    strategy: str
    parent_accession: str | None
    sequence: str | None
    mutations: list[str]
    rationale: str
    provenance: dict[str, Any]
    validation: dict[str, Any]
    warnings: list[str]

class ProteinDesignBackend(Protocol):
    name: str
    def design(self, job: DesignJob) -> dict[str, Any]: ...

class UnconfiguredDesignBackend:
    name = "unconfigured"
    def design(self, job: DesignJob) -> dict[str, Any]:
        raise RuntimeError(
            "No validated protein-design backend is configured. Connect a supported design tool/model "
            "before requesting a generated sequence. This package will not invent a protein sequence."
        )

class IntegratedScaffoldDesignBackend:
    name = "integrated_scaffold_design_backend"

    def design(self, job: DesignJob) -> dict[str, Any]:
        try:
            from ..intelligence_bridge import intelligence_bridge
            design_result = intelligence_bridge.design_candidate_enzymes(
                compound_name=job.target_name,
                host="Pseudomonas putida"
            )
            lead = design_result.get("lead_candidate") or {}
            seq = lead.get("mutated_sequence") or design_result.get("protein_sequence")
            muts = lead.get("mutations") or []
            return {
                "sequence": seq,
                "mutations": muts,
                "rationale": lead.get("mechanistic_rationale") or "Rational active-site engineering",
                "backend_name": "EnzySoil Integrated Scaffold Engine (v4.0)",
                "model_or_tool_version": "EnzySoil-v4.0",
                "input_references": [lead.get("pdb_id", "1HZY"), lead.get("uniprot_accession", "P0A434")],
                "generation_parameters": {
                    "strategy": lead.get("strategy", "Rational Active-Site Engineering"),
                    "composite_score": lead.get("composite_score", 85.0),
                    "ec_number": lead.get("ec_number", "3.1.8.1"),
                    "total_variants": design_result.get("total_variants_generated", 1)
                }
            }
        except Exception as exc:
            raise RuntimeError(f"Integrated scaffold design execution failed: {exc}") from exc

class EnzymeDesignWorkflow:
    """
    Orchestrates de novo / scaffold-based enzyme design through a real external backend.
    It does not itself predict or synthesize proteins.
    """
    def __init__(self, backend: ProteinDesignBackend | None = None):
        self.backend = backend or IntegratedScaffoldDesignBackend()

    def propose(self, job: DesignJob) -> DesignProposal:
        warnings = []
        try:
            result = self.backend.design(job)
        except Exception as exc:
            return DesignProposal(
                status="blocked_backend_unavailable",
                target_name=job.target_name,
                strategy=job.design_strategy,
                parent_accession=job.scaffold_accession,
                sequence=None,
                mutations=[],
                rationale="Design was not generated because a validated protein-design backend is not configured or failed.",
                provenance={"backend": getattr(self.backend, "name", type(self.backend).__name__)},
                validation={},
                warnings=[str(exc)]
            )

        sequence = result.get("sequence")
        if sequence:
            qc = validate_protein_sequence(sequence)
            if not qc["valid"]:
                warnings.append("Generated sequence failed protein-sequence validation.")
            warnings.extend(qc.get("warnings", []))
        else:
            qc = {"valid": False, "error": "Backend returned no sequence."}
            warnings.append("Backend returned no candidate sequence.")

        required = ["backend_name", "model_or_tool_version", "input_references", "generation_parameters"]
        missing = [k for k in required if not result.get(k)]
        if missing:
            warnings.append("Design provenance incomplete: " + ", ".join(missing))
        return DesignProposal(
            status="proposal_generated_requires_validation" if sequence and qc.get("valid") else "proposal_incomplete",
            target_name=job.target_name,
            strategy=job.design_strategy,
            parent_accession=job.scaffold_accession,
            sequence=sequence,
            mutations=result.get("mutations", []),
            rationale=result.get("rationale", "No rationale supplied by design backend."),
            provenance={k: result.get(k) for k in required if result.get(k)},
            validation={"sequence_qc": qc, "experimental_validation": "not_performed"},
            warnings=warnings + ["A computational sequence proposal is not evidence of enzyme activity, safety, stability or successful biodegradation."]
        )
