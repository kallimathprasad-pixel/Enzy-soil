"""
EnzySoil AI — Research Intelligence Engine API Router
Connects the bounded AI research orchestrator, real scientific database connectors,
protein sequence validation, tool status registry, and de novo enzyme-design workflow.
"""

from __future__ import annotations
import asyncio
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Body
from pydantic import BaseModel, Field

from enzysoil_intelligence.models import (
    ResearchRequest as IntResearchRequest,
    ResearchResult as IntResearchResult,
    EvidenceRecord,
    EvidenceType,
    ProteinCandidate
)
from enzysoil_intelligence.orchestrator import ResearchOrchestrator
from enzysoil_intelligence.providers import provider_from_environment
from enzysoil_intelligence.sequence import validate_protein_sequence, parse_fasta
from enzysoil_intelligence.tool_registry import inspect_tools
from enzysoil_intelligence.design import DesignJob, EnzymeDesignWorkflow, UnconfiguredDesignBackend

from .cloud_guard import (
    CloudServiceUnavailableError,
    LocalComputeBlockedError,
    cloud_unavailable_http_exception,
    forward_to_remote_worker,
    get_remote_worker_url,
    guard_or_proxy_endpoint,
    is_cloud_worker_runtime,
)

from .connectors.ppdb import ppdb
from .connectors.chemspider import chemspider
from .connectors.kegg import kegg
from .connectors.brenda import brenda
from .connectors.mcsa import mcsa
from .connectors.rcsb_pdb import rcsb_pdb
from .connectors.alphafold import alphafold
from .connectors.ddbj import ddbj
from .pesticide_catalog import CATALOG, get_catalog_entry, is_catalog_identity_verified
from . import db

router = APIRouter(prefix="/api/intelligence", tags=["intelligence"])

# --- Request / Response Models ---

class IntelligenceRunRequest(BaseModel):
    target_name: str = Field(min_length=2, max_length=150, json_schema_extra={"example": "Atrazine"})
    research_goal: Optional[str] = Field(
        default="Investigate evidence-supported biodegradation enzymes, catalytic mechanisms and metabolic pathways",
        max_length=300
    )
    target_smiles: Optional[str] = None
    target_cas: Optional[str] = None
    organism_context: Optional[str] = None
    constraints: Optional[List[str]] = Field(default_factory=list)
    max_reasoning_cycles: Optional[int] = Field(default=2, ge=1, le=5)
    max_model_calls: Optional[int] = Field(default=12, ge=1, le=18)

class SequenceValidationRequest(BaseModel):
    sequence: str = Field(min_length=1)
    is_fasta: Optional[bool] = False

class DesignProposalRequest(BaseModel):
    target_name: str = Field(min_length=2, max_length=150)
    design_strategy: Optional[str] = Field(default="scaffold_based", max_length=60)
    scaffold_accession: Optional[str] = None
    scaffold_sequence: Optional[str] = None
    structure_id: Optional[str] = None
    catalytic_residues: Optional[List[int]] = None
    constraints: Optional[List[str]] = None

# --- Helpers to Bridge Real Connectors into EvidenceRecords ---

async def collect_real_evidence(target_name: str) -> tuple[List[EvidenceRecord], List[ProteinCandidate]]:
    evidence: List[EvidenceRecord] = []
    candidates: List[ProteinCandidate] = []
    
    # 1. PPDB Ingestion
    try:
        ppdb_res = ppdb.search_pesticide(target_name)
        if ppdb_res.get("found") and ppdb_res.get("data"):
            pdata = ppdb_res["data"]
            summary = (
                f"PPDB Record for {target_name}: Class={pdata.get('chemical_class', 'N/A')}, "
                f"DT50 Field Half-life={pdata.get('field_half_life_dt50_days', 'N/A')} days, "
                f"Water Solubility={pdata.get('water_solubility_mg_l', 'N/A')} mg/L, "
                f"Soil Sorption Koc={pdata.get('soil_sorption_koc_ml_g', 'N/A')} mL/g, "
                f"Metabolites: {', '.join(pdata.get('metabolites', [])) or 'None reported'}."
            )
            evidence.append(EvidenceRecord(
                title=f"PPDB Environmental Fate Profile: {target_name}",
                source="PPDB (Pesticide Properties DataBase)",
                evidence_type=EvidenceType.DATABASE_ANNOTATION,
                summary=summary,
                source_id=pdata.get("ppdb_id"),
                url="https://sitem.herts.ac.uk/aeru/ppdb/en/index.htm",
                substrate=target_name,
                limitations=["PPDB aggregates regulatory summary data; experimental soil conditions may vary."]
            ))
    except Exception as e:
        evidence.append(EvidenceRecord(
            title="PPDB Retrieval Error",
            source="PPDB",
            evidence_type=EvidenceType.COMPUTATIONAL,
            summary=f"Connector retrieval warning: {str(e)}",
            limitations=["Connection interrupted."]
        ))

    # 2. ChemSpider Ingestion
    try:
        cs_res = await chemspider.search_compound(target_name)
        if cs_res.get("found"):
            summary = (
                f"ChemSpider Compound {target_name}: ChemSpider ID={cs_res.get('chemspider_id')}, "
                f"Formula={cs_res.get('formula')}, MW={cs_res.get('molecular_weight')}, "
                f"SMILES={cs_res.get('smiles')}, InChIKey={cs_res.get('inchikey')}."
            )
            evidence.append(EvidenceRecord(
                title=f"ChemSpider Chemical Structure: {target_name}",
                source="ChemSpider (Royal Society of Chemistry)",
                evidence_type=EvidenceType.DATABASE_ANNOTATION,
                summary=summary,
                source_id=str(cs_res.get("chemspider_id")),
                url=f"https://www.chemspider.com/Chemical-Structure.{cs_res.get('chemspider_id')}.html" if cs_res.get("chemspider_id") else None,
                substrate=target_name,
                metadata=cs_res
            ))
    except Exception:
        pass

    # 3. KEGG Pathway Ingestion
    try:
        kegg_res = await kegg.get_pathway(target_name)
        if kegg_res.get("found"):
            pw_names = [p.get("name", "") for p in kegg_res.get("pathways", [])]
            enz_names = [e.get("name", "") for e in kegg_res.get("enzymes", [])]
            summary = (
                f"KEGG Biodegradation Pathways for {target_name}: Linked Pathways: {', '.join(pw_names) or 'None'}. "
                f"Associated EC/Enzymes: {', '.join(enz_names) or 'None'}."
            )
            evidence.append(EvidenceRecord(
                title=f"KEGG Metabolic Pathway Map: {target_name}",
                source="KEGG (Kyoto Encyclopedia of Genes and Genomes)",
                evidence_type=EvidenceType.DATABASE_ANNOTATION,
                summary=summary,
                source_id=kegg_res.get("compound_id"),
                url=f"https://www.kegg.jp/entry/{kegg_res.get('compound_id')}" if kegg_res.get("compound_id") else None,
                substrate=target_name,
                reaction="Microbial metabolic degradation cascade"
            ))
    except Exception:
        pass

    # 4. DDBJ Nucleotide Sequence Ingestion
    try:
        ddbj_hits = await ddbj.search_entries(target_name, limit=2)
        for dhit in ddbj_hits:
            acc = dhit.get("accession")
            evidence.append(EvidenceRecord(
                title=f"DDBJ INSDC Nucleotide Entry: {acc}",
                source="DDBJ (DNA Data Bank of Japan)",
                evidence_type=EvidenceType.DATABASE_ANNOTATION,
                summary=f"DDBJ record {acc}: {dhit.get('title')} ({dhit.get('organism', 'Microbial strain')}).",
                source_id=acc,
                url=dhit.get("url"),
                substrate=target_name,
                organism=dhit.get("organism")
            ))
    except Exception:
        pass

    # 4. Ingest Existing Curated Catalog / Database Candidates (VERIFIED entries only)
    cat_entry = get_catalog_entry(target_name)
    if cat_entry and is_catalog_identity_verified(cat_entry):
        summary = (
            f"Curated Pesticide Profile: Class={cat_entry.get('chemical_class')}, "
            f"SMILES={cat_entry.get('smiles')}, CAS={cat_entry.get('cas_number')}. "
            f"Scissile bond targets: {cat_entry.get('scissile_bond_description', 'N/A')}. "
            f"Reported Biodegrading Strains: {', '.join(cat_entry.get('known_degrading_strains', []))}."
        )
        evidence.append(EvidenceRecord(
            title=f"EnzySoil Curated Soil Biodegradation Dossier: {target_name}",
            source="EnzySoil Curated Biodegradation Library",
            evidence_type=EvidenceType.EXPERIMENTAL,
            summary=summary,
            source_id=cat_entry.get("id"),
            substrate=target_name
        ))

        for strain in cat_entry.get("known_degrading_strains", []):
            evidence.append(EvidenceRecord(
                title=f"Microbial Biodegradation Strain: {strain}",
                source="Literature / Culture Collections",
                evidence_type=EvidenceType.LITERATURE,
                summary=f"Reported degradation organism {strain} active against {target_name}.",
                organism=strain,
                substrate=target_name
            ))

        # Build real protein candidates
        enz_name = cat_entry.get("primary_enzyme_class", "Hydrolase")
        candidates.append(ProteinCandidate(
            name=f"{enz_name} ({target_name} active candidate)",
            ec_number=cat_entry.get("ec_number"),
            organism=cat_entry.get("known_degrading_strains", [None])[0] if cat_entry.get("known_degrading_strains") else None,
            reported_substrates=[target_name],
            evidence_level="database_annotation",
            limitations=["Experimental confirmation required before physical synthesis."]
        ))

    # Also inspect database enzymes
    db_enzymes = db.list_enzymes(limit=10)
    for e in db_enzymes:
        if e.get("name"):
            candidates.append(ProteinCandidate(
                name=e["name"],
                accession=e.get("uniprot_accession"),
                ec_number=e.get("ec_number"),
                organism=e.get("organism"),
                reported_substrates=[e.get("substrate")] if e.get("substrate") else [],
                evidence_level=e.get("evidence_tier", "database_annotation"),
                limitations=[e.get("limitations")] if e.get("limitations") else []
            ))

    return evidence, candidates

# --- Endpoints ---

@router.post("/research/run")
async def run_intelligence_research(payload: IntelligenceRunRequest):
    """
    Executes an evidence-grounded research workflow strictly inside a remote cloud worker
    using Cloud AI APIs (no local compute or rule-based fallback).
    """
    remote = await guard_or_proxy_endpoint(
        "POST",
        "/api/intelligence/research/run",
        operation="intelligence_research_run",
        json_payload=payload.model_dump(),
        timeout=180.0,
    )
    if remote is not None:
        return remote

    evidence, candidates = await collect_real_evidence(payload.target_name)
    
    req = IntResearchRequest(
        target_name=payload.target_name,
        research_goal=payload.research_goal or "Biodegradation enzyme deduction",
        target_smiles=payload.target_smiles,
        target_cas=payload.target_cas,
        organism_context=payload.organism_context,
        constraints=payload.constraints or [],
        max_reasoning_cycles=payload.max_reasoning_cycles or 2,
        max_model_calls=payload.max_model_calls or 12
    )

    try:
        provider = provider_from_environment()
        orchestrator = ResearchOrchestrator(provider=provider, max_model_calls=req.max_model_calls)
        result = orchestrator.run(req, evidence=evidence, candidates=candidates)
    except (CloudServiceUnavailableError, LocalComputeBlockedError) as exc:
        raise cloud_unavailable_http_exception("intelligence_research_run", str(exc)) from exc

    res_dict = result.to_dict()

    run_id = db.save_intelligence_run(
        target_name=payload.target_name,
        model_mode=res_dict.get("model_mode", "cloud_llm"),
        status=res_dict.get("status", "completed"),
        request_data=payload.model_dump(),
        result_data=res_dict
    )
    res_dict["run_id"] = run_id

    db.log_audit("IntelligenceEngine", "RESEARCH_RUN_COMPLETED", {
        "run_id": run_id,
        "target": payload.target_name,
        "evidence_count": len(evidence),
        "candidate_count": len(candidates)
    })

    return res_dict

@router.get("/research/runs")
def list_intelligence_research_runs(limit: int = Query(default=30, ge=1, le=100)):
    """Returns historical intelligence research runs."""
    return db.list_intelligence_runs(limit=limit)

@router.get("/research/run/{run_id}")
def get_intelligence_research_run(run_id: int):
    """Retrieves an intelligence research run by ID."""
    run = db.get_intelligence_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Intelligence research run not found")
    return run

@router.post("/sequence/validate")
def validate_sequence_api(payload: SequenceValidationRequest):
    """
    Validates protein sequence alphabet, length, stop codons, and homopolymer repeats.
    Supports FASTA format parsing.
    """
    cleaned = payload.sequence.strip()
    if payload.is_fasta or cleaned.startswith(">"):
        try:
            records = parse_fasta(cleaned)
            return {"format": "fasta", "records": records, "valid": all(r["qc"]["valid"] for r in records)}
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))
    
    qc = validate_protein_sequence(cleaned)
    return {"format": "raw_sequence", "qc": qc, "valid": qc.get("valid", False)}

@router.get("/tools/status")
async def get_tools_status():
    """Reports remote cloud worker binary availability; local execution is disabled on workstations."""
    if not is_cloud_worker_runtime():
        try:
            if get_remote_worker_url():
                return await forward_to_remote_worker("GET", "/api/intelligence/tools/status", timeout=20.0)
        except Exception:
            pass
    return {"tools": inspect_tools()}

@router.post("/design/propose")
def propose_enzyme_design(payload: DesignProposalRequest):
    """
    Orchestrates de novo / scaffold-based enzyme design proposals through a verified backend.
    If external backend is unconfigured, truthfully reports unavailable status and instructions.
    Never fabricates fake protein sequences.
    """
    job = DesignJob(
        target_name=payload.target_name,
        design_strategy=payload.design_strategy or "scaffold_based",
        scaffold_accession=payload.scaffold_accession,
        scaffold_sequence=payload.scaffold_sequence,
        structure_id=payload.structure_id,
        catalytic_residues=payload.catalytic_residues,
        constraints=payload.constraints
    )

    workflow = EnzymeDesignWorkflow(backend=UnconfiguredDesignBackend())
    proposal = workflow.propose(job)
    prop_dict = {
        "status": proposal.status,
        "target_name": proposal.target_name,
        "strategy": proposal.strategy,
        "parent_accession": proposal.parent_accession,
        "sequence": proposal.sequence,
        "mutations": proposal.mutations,
        "rationale": proposal.rationale,
        "provenance": proposal.provenance,
        "validation": proposal.validation,
        "warnings": proposal.warnings
    }

    # Persist in SQLite
    prop_id = db.save_intelligence_proposal(prop_dict)
    prop_dict["proposal_id"] = prop_id

    db.log_audit("IntelligenceEngine", "DESIGN_PROPOSAL_REQUESTED", {
        "proposal_id": prop_id,
        "target": payload.target_name,
        "status": proposal.status
    })

    return prop_dict

@router.get("/design/proposals")
def list_enzyme_design_proposals(limit: int = Query(default=30, ge=1, le=100)):
    """Returns saved de novo enzyme design proposals."""
    return db.list_intelligence_proposals(limit=limit)

