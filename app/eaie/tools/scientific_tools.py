"""
EnzySoil Autonomous Intelligence Engine (EAIE) — Declarative Scientific Tools
Encapsulates all 16 biological, cheminformatic, and enzyme design tools
with strict schemas, risk tiers, and zero fabricated execution.
"""

from __future__ import annotations
import logging
from typing import Dict, Any, List, Optional

from .registry import ToolDefinition, tool_registry
from ...intelligence_bridge import intelligence_bridge
from ...connectors.ppdb import ppdb
from ...connectors.rcsb_pdb import rcsb_pdb
from ...connectors.brenda import brenda
from ...connectors.kegg import kegg
from ...connectors.mcsa import mcsa
from ...connectors.expasy import expasy
from ...connectors.alphafold import alphafold
from ...connectors.ddbj import ddbj
from ...catalytic_engine import catalytic_engine
from ...result_verifier import result_verifier
from ...sve import scientific_verification_engine
from ...protein_design.mutation_engine import MutationEngine
from ...protein_design.reports import ScientificReportGenerator
from ...memory import memory
from ... import science
from ... import enzyme_designer
from ... import db

logger = logging.getLogger("enzysoil.eaie.tools.scientific")

mutation_engine_instance = MutationEngine()
report_generator_instance = ScientificReportGenerator()

# ---------------------------------------------------------------------------
# Tool 1: pesticide_lookup
# ---------------------------------------------------------------------------
def _pesticide_lookup(compound_name: str) -> Dict[str, Any]:
    info = intelligence_bridge.resolve_pesticide_intelligence(compound_name)
    ppdb_data = ppdb.search_pesticide(compound_name)
    return {
        "compound_name": compound_name,
        "standard_name": info.get("name", compound_name),
        "chemical_class": info.get("chemical_class", "Unspecified"),
        "formula": info.get("formula", ""),
        "canonical_smiles": info.get("canonical_smiles", ""),
        "iupac_name": info.get("iupac_name", ""),
        "target_bonds": info.get("target_bonds", ""),
        "primary_enzymes": info.get("primary_enzymes", []),
        "known_organisms": info.get("known_organisms", []),
        "ppdb_record": ppdb_data if (ppdb_data and ppdb_data.get("status") == "found") else None,
        "match_source": info.get("match_source", "Curated Catalog")
    }

tool_registry.register(ToolDefinition(
    name="pesticide_lookup",
    description="Resolves chemical identity, SMILES, IUPAC, target bonds, and degradation enzyme classes for any target pesticide from the curated catalog and PPDB.",
    parameters_schema={
        "type": "object",
        "properties": {
            "compound_name": {"type": "string", "description": "Common name or trade name of the target pesticide (e.g., 'Chlorpyrifos', 'Atrazine', 'Glyphosate')"}
        },
        "required": ["compound_name"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=10.0,
    handler=_pesticide_lookup
))

# ---------------------------------------------------------------------------
# Tool 2: pubmed_literature_search
# ---------------------------------------------------------------------------
def _pubmed_literature_search(query: str, max_results: int = 5) -> Dict[str, Any]:
    articles = science.pubmed_search(query, max_results=min(max(1, max_results), 10))
    return {
        "query": query,
        "total_retrieved": len(articles),
        "articles": articles
    }

tool_registry.register(ToolDefinition(
    name="pubmed_literature_search",
    description="Queries NCBI PubMed for peer-reviewed scientific literature regarding biodegradation, enzyme discovery, and metabolic pathways.",
    parameters_schema={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Biomedical search terms (e.g., 'Chlorpyrifos biodegradation phosphotriesterase')"},
            "max_results": {"type": "integer", "description": "Maximum number of citations to retrieve (1-10)", "default": 5}
        },
        "required": ["query"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=15.0,
    handler=_pubmed_literature_search
))

# ---------------------------------------------------------------------------
# Tool 3: uniprot_enzyme_search
# ---------------------------------------------------------------------------
def _uniprot_enzyme_search(query: str, max_results: int = 5) -> Dict[str, Any]:
    records = science.uniprot_search(query, max_results=min(max(1, max_results), 10))
    return {
        "query": query,
        "total_retrieved": len(records),
        "records": records
    }

tool_registry.register(ToolDefinition(
    name="uniprot_enzyme_search",
    description="Searches UniProtKB for enzyme entries, accession IDs, organism sources, EC numbers, and wild-type amino acid sequences.",
    parameters_schema={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Enzyme name, accession, or EC number (e.g., 'phosphotriesterase Pseudomonas')"},
            "max_results": {"type": "integer", "description": "Max results to return (1-10)", "default": 5}
        },
        "required": ["query"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=15.0,
    handler=_uniprot_enzyme_search
))

# ---------------------------------------------------------------------------
# Tool 4: rcsb_pdb_structure_query
# ---------------------------------------------------------------------------
async def _rcsb_pdb_structure_query(pdb_id: str) -> Dict[str, Any]:
    clean_id = pdb_id.strip().upper()
    summary = await rcsb_pdb.get_entry_summary(clean_id)
    return {
        "pdb_id": clean_id,
        "structure_summary": summary
    }

tool_registry.register(ToolDefinition(
    name="rcsb_pdb_structure_query",
    description="Retrieves crystallographic resolution, experimental method, polymer entities, and active ligands from RCSB Protein Data Bank for a given PDB ID.",
    parameters_schema={
        "type": "object",
        "properties": {
            "pdb_id": {"type": "string", "description": "4-character PDB code (e.g., '3GL2', '4V1X', '1HZY')"}
        },
        "required": ["pdb_id"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=15.0,
    handler=_rcsb_pdb_structure_query
))

# ---------------------------------------------------------------------------
# Tool 5: catalytic_residue_analysis
# ---------------------------------------------------------------------------
def _catalytic_residue_analysis(ec_or_enzyme: str) -> Dict[str, Any]:
    profile = catalytic_engine.get_reference_profile(ec_or_enzyme)
    report = catalytic_engine.generate_catalytic_report(ec_or_enzyme)
    # Extract list of mature sequence positions for convenient consumer access
    residue_positions = [r.get("mature_seq_pos") for r in profile.get("residues", []) if "mature_seq_pos" in r]
    return {
        "identifier": ec_or_enzyme,
        "reference_profile": profile,
        "catalytic_residues": residue_positions,
        "catalytic_report": report
    }

tool_registry.register(ToolDefinition(
    name="catalytic_residue_analysis",
    description="Inspects essential catalytic residues, catalytic mechanisms (M-CSA), active-site geometries, and coordination spheres for an enzyme or EC class.",
    parameters_schema={
        "type": "object",
        "properties": {
            "ec_or_enzyme": {"type": "string", "description": "EC number (e.g., '3.1.8.1', '3.8.1.5') or enzyme name (e.g., 'Phosphotriesterase')"}
        },
        "required": ["ec_or_enzyme"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=10.0,
    handler=_catalytic_residue_analysis
))

# ---------------------------------------------------------------------------
# Tool 6: brenda_kinetics_query
# ---------------------------------------------------------------------------
async def _brenda_kinetics_query(ec_number: str) -> Dict[str, Any]:
    return await brenda.get_kinetics(ec_number)

tool_registry.register(ToolDefinition(
    name="brenda_kinetics_query",
    description="Queries BRENDA enzyme database for reported kinetic constants (Km, kcat, specific activity), optimum pH, and optimum temperature.",
    parameters_schema={
        "type": "object",
        "properties": {
            "ec_number": {"type": "string", "description": "EC classification (e.g., '3.1.8.1', '3.8.1.5')"}
        },
        "required": ["ec_number"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=15.0,
    handler=_brenda_kinetics_query
))

# ---------------------------------------------------------------------------
# Tool 7: kegg_pathway_query
# ---------------------------------------------------------------------------
async def _kegg_pathway_query(compound_name: str) -> Dict[str, Any]:
    return await kegg.get_pathway(compound_name)

tool_registry.register(ToolDefinition(
    name="kegg_pathway_query",
    description="Retrieves KEGG biodegradation pathways, metabolic cascades, intermediate metabolites, and reaction steps for a compound.",
    parameters_schema={
        "type": "object",
        "properties": {
            "compound_name": {"type": "string", "description": "Pesticide or chemical name (e.g., 'Atrazine', 'Chlorpyrifos')"}
        },
        "required": ["compound_name"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=15.0,
    handler=_kegg_pathway_query
))

# ---------------------------------------------------------------------------
# Tool 8: expasy_enzyme_query
# ---------------------------------------------------------------------------
async def _expasy_enzyme_query(ec_number: str) -> Dict[str, Any]:
    return await expasy.get_record(ec_number)

tool_registry.register(ToolDefinition(
    name="expasy_enzyme_query",
    description="Retrieves official ExPASy enzyme nomenclature, systematic names, catalyzed chemical equations, and Swiss-Prot cross references.",
    parameters_schema={
        "type": "object",
        "properties": {
            "ec_number": {"type": "string", "description": "EC number (e.g., '3.1.8.1')"}
        },
        "required": ["ec_number"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=15.0,
    handler=_expasy_enzyme_query
))

# ---------------------------------------------------------------------------
# Tool 9: alphafold_structure_query
# ---------------------------------------------------------------------------
async def _alphafold_structure_query(uniprot_id: str) -> Dict[str, Any]:
    return await alphafold.get_predicted_structure(uniprot_id)

tool_registry.register(ToolDefinition(
    name="alphafold_structure_query",
    description="Queries AlphaFold Protein Structure Database for predicted tertiary structure coordinates and pLDDT per-residue confidence scores.",
    parameters_schema={
        "type": "object",
        "properties": {
            "uniprot_id": {"type": "string", "description": "UniProt accession ID (e.g., 'P0A434', 'P72156', 'Q5S3I3')"}
        },
        "required": ["uniprot_id"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=15.0,
    handler=_alphafold_structure_query
))

# ---------------------------------------------------------------------------
# Tool 10: ddbj_sequence_query
# ---------------------------------------------------------------------------
async def _ddbj_sequence_query(query: str, limit: int = 3) -> Dict[str, Any]:
    return await ddbj.search_entries(query, limit=min(max(1, limit), 5))

tool_registry.register(ToolDefinition(
    name="ddbj_sequence_query",
    description="Searches DNA Data Bank of Japan (DDBJ) for nucleotide and protein sequence records.",
    parameters_schema={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Gene or enzyme keyword query (e.g., 'phosphotriesterase opd')"},
            "limit": {"type": "integer", "description": "Maximum records to return (1-5)", "default": 3}
        },
        "required": ["query"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=15.0,
    handler=_ddbj_sequence_query
))

# ---------------------------------------------------------------------------
# Tool 11: de_novo_enzyme_designer
# ---------------------------------------------------------------------------
def _de_novo_enzyme_designer(
    compound_name: str,
    host: str = "Pseudomonas putida",
    promoter: str = "Ptac",
    assembly_method: str = "BioBrick (EcoRI/PstI)",
    target_ph: float = 7.0,
    target_temperature_c: float = 25.0,
    engineering_objectives: Optional[List[str]] = None
) -> Dict[str, Any]:
    return intelligence_bridge.design_candidate_enzymes(
        compound_name=compound_name,
        host=host,
        promoter=promoter,
        assembly_method=assembly_method,
        target_ph=target_ph,
        target_temperature_c=target_temperature_c,
        engineering_objectives=engineering_objectives
    )

tool_registry.register(ToolDefinition(
    name="de_novo_enzyme_designer",
    description="Executes the full computational De Novo Enzyme Design engine: creates codon-optimized synthetic construct and generates 4 distinct rational engineered variants with catalytic protection and multi-criteria scoring.",
    parameters_schema={
        "type": "object",
        "properties": {
            "compound_name": {"type": "string", "description": "Target pesticide (e.g., 'Chlorpyrifos', 'Atrazine')"},
            "host": {"type": "string", "description": "Microbial expression chassis (default: 'Pseudomonas putida')", "default": "Pseudomonas putida"},
            "promoter": {"type": "string", "description": "Synthetic promoter (default: 'Ptac')", "default": "Ptac"},
            "assembly_method": {"type": "string", "description": "DNA assembly method", "default": "BioBrick (EcoRI/PstI)"},
            "target_ph": {"type": "number", "description": "Soil pH target (default: 7.0)", "default": 7.0},
            "target_temperature_c": {"type": "number", "description": "Target temperature in Celsius (default: 25.0)", "default": 25.0},
            "engineering_objectives": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of engineering goals (e.g. ['Pocket Expansion', 'Thermostability'])"
            }
        },
        "required": ["compound_name"]
    },
    output_schema={"type": "object"},
    risk_level="MEDIUM",
    timeout_seconds=30.0,
    requires_approval=False,
    handler=_de_novo_enzyme_designer
))

# ---------------------------------------------------------------------------
# Tool 12: evaluate_point_mutations
# ---------------------------------------------------------------------------
def _evaluate_point_mutations(
    parent_sequence: str,
    mutation_notation: str,
    ec_number: str = "3.1.8.1"
) -> Dict[str, Any]:
    profile = catalytic_engine.get_reference_profile(ec_number)
    cat_residues = profile.get("catalytic_residues", [])

    # Apply mutations and compute stability shifts
    mut_res = mutation_engine_instance.apply_mutation(
        parent_sequence=parent_sequence,
        mutation_notation=mutation_notation,
        catalytic_residues=cat_residues
    )

    # Check catalytic residue clash
    cat_check = catalytic_engine.validate_mutations_against_catalytic_site(
        ec_number=ec_number,
        mutations=mut_res.get("applied_mutations", [])
    )

    return {
        "mutation_notation": mutation_notation,
        "applied_mutations": mut_res.get("applied_mutations", []),
        "biophysical_profile": mut_res.get("biophysical_profile", {}),
        "catalytic_site_check": cat_check,
        "is_catalytically_safe": cat_check.get("is_valid", False),
        "errors": mut_res.get("errors", [])
    }

tool_registry.register(ToolDefinition(
    name="evaluate_point_mutations",
    description="Evaluates in silico point mutations on a protein sequence, computing folding stability shift (ddG), isoelectric point, hydropathy, and verifying that essential catalytic residues are protected.",
    parameters_schema={
        "type": "object",
        "properties": {
            "parent_sequence": {"type": "string", "description": "Wild-type single-letter amino acid sequence"},
            "mutation_notation": {"type": "string", "description": "Mutation string in standard notation (e.g., 'L106A, F272V')"},
            "ec_number": {"type": "string", "description": "EC class to check active-site catalytic protection (default: '3.1.8.1')", "default": "3.1.8.1"}
        },
        "required": ["parent_sequence", "mutation_notation"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=10.0,
    handler=_evaluate_point_mutations
))

# ---------------------------------------------------------------------------
# Tool 13: scientific_claim_verifier
# ---------------------------------------------------------------------------
def _scientific_claim_verifier(
    claim_text: str,
    pesticide_name: str,
    ec_number: str,
    sequence: str,
    pdb_id: Optional[str] = None
) -> Dict[str, Any]:
    structured_input = {
        "pesticide_name": pesticide_name,
        "ec_number": ec_number,
        "sequence": sequence,
        "pdb_id": pdb_id or "1HZY"
    }
    lab_result = result_verifier.verify_claim(claim_text=claim_text, structured_input=structured_input)
    sve_audit = scientific_verification_engine.verify_claim(
        claim_text=claim_text,
        compound_name=pesticide_name,
        ec_number=ec_number,
        context={
            "protein_sequence": sequence,
            "pdb_id": pdb_id or "1HZY"
        },
        persist=True
    )
    lab_result["sve_audit"] = sve_audit
    lab_result["evidence_tier"] = sve_audit.get("evidence_tier")
    lab_result["quality_gates"] = sve_audit.get("quality_gates")
    return lab_result

tool_registry.register(ToolDefinition(
    name="scientific_claim_verifier",
    description="Audits an enzyme design proposal against 8 scientific dimensions and outputs 1 of 4 formal verdicts: SUPPORTED BY EVIDENCE, PLAUSIBLE BUT UNVERIFIED, CONTRADICTED BY EVIDENCE, or INCONCLUSIVE / INSUFFICIENT EVIDENCE.",
    parameters_schema={
        "type": "object",
        "properties": {
            "claim_text": {"type": "string", "description": "Assertion to verify"},
            "pesticide_name": {"type": "string", "description": "Target compound name"},
            "ec_number": {"type": "string", "description": "Enzyme EC number"},
            "sequence": {"type": "string", "description": "Engineered amino acid sequence"},
            "pdb_id": {"type": "string", "description": "Reference PDB coordinate code"}
        },
        "required": ["claim_text", "pesticide_name", "ec_number", "sequence"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=15.0,
    handler=_scientific_claim_verifier
))

# ---------------------------------------------------------------------------
# Tool 14: research_memory_query
# ---------------------------------------------------------------------------
def _research_memory_query(query: str) -> Dict[str, Any]:
    mem_results = memory.search(query)
    scientific_db_mems = db.search_eaie_scientific_memories(query, limit=5)
    return {
        "query": query,
        "historical_runs": mem_results[:5],
        "stored_scientific_findings": scientific_db_mems
    }

tool_registry.register(ToolDefinition(
    name="research_memory_query",
    description="Searches historical research runs, prior candidate designs, hypothesis logs, and persistent scientific memory in SQLite.",
    parameters_schema={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Keyword or compound name (e.g., 'Chlorpyrifos', 'Organophosphate')"}
        },
        "required": ["query"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=5.0,
    handler=_research_memory_query
))

# ---------------------------------------------------------------------------
# Tool 15: codon_optimize_gene
# ---------------------------------------------------------------------------
def _codon_optimize_gene(protein_sequence: str, host: str = "Pseudomonas putida") -> Dict[str, Any]:
    cai, gc_content, dna_seq = enzyme_designer.optimize_codons(protein_sequence, host)
    return {
        "host": host,
        "protein_length": len(protein_sequence),
        "cai": cai,
        "gc_content_pct": gc_content,
        "optimized_dna_sequence": dna_seq,
        "dna_length_bp": len(dna_seq)
    }

tool_registry.register(ToolDefinition(
    name="codon_optimize_gene",
    description="Translates an engineered protein sequence into a codon-optimized synthetic DNA coding cassette tailored to the GC bias and tRNA pools of the expression host.",
    parameters_schema={
        "type": "object",
        "properties": {
            "protein_sequence": {"type": "string", "description": "Single-letter amino acid sequence"},
            "host": {"type": "string", "description": "Host organism (e.g., 'Pseudomonas putida', 'Escherichia coli')", "default": "Pseudomonas putida"}
        },
        "required": ["protein_sequence"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=10.0,
    handler=_codon_optimize_gene
))

# ---------------------------------------------------------------------------
# Tool 16: export_scientific_dossier
# ---------------------------------------------------------------------------
def _export_scientific_dossier(candidate_data: Dict[str, Any]) -> Dict[str, Any]:
    md = report_generator_instance.generate_markdown(candidate_data)
    return {
        "format": "markdown",
        "dossier_content": md
    }

tool_registry.register(ToolDefinition(
    name="export_scientific_dossier",
    description="Compiles complete computational enzyme design data, biophysical scores, and scientific verification findings into an audit-ready scientific Markdown dossier.",
    parameters_schema={
        "type": "object",
        "properties": {
            "candidate_data": {"type": "object", "description": "Candidate design payload or investigation data"}
        },
        "required": ["candidate_data"]
    },
    output_schema={"type": "object"},
    risk_level="SAFE",
    timeout_seconds=10.0,
    handler=_export_scientific_dossier
))
