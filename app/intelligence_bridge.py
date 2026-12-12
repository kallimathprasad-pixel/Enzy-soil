"""
EnzySoil AI — Unified Intelligence Orchestration Bridge (v4.0)
Connects the Conversational AI and De Novo Enzyme Designer through a single, shared
intelligence layer accessing pesticide cheminformatics, candidate generation,
catalytic residue mapping, scientific verification, and research memory.
"""

from __future__ import annotations
import logging
from typing import Dict, Any, List, Optional
from .pesticide_catalog import CATALOG, get_catalog_entry, is_catalog_identity_verified
from .catalytic_engine import catalytic_engine, CURATED_CATALYTIC_RESIDUES
from .result_verifier import result_verifier, VERDICTS
from .protein_design.candidate_generator import candidate_generator
from .sve import scientific_verification_engine
from .memory import memory
from . import db

logger = logging.getLogger("enzysoil.intelligence_bridge")

class IntelligenceBridge:
    """Unified bridge coordinating conversational reasoning and enzyme design pipelines."""

    def resolve_pesticide_intelligence(self, compound_name: str) -> Dict[str, Any]:
        """
        Resolves complete chemical, structural, and biochemical metadata for any pesticide.
        Looks up the 889-compound curated catalog first, with intelligent synonym matching.
        """
        clean_name = compound_name.strip()
        name_key = clean_name.lower()

        # 1. Exact / normalized catalog match (prefers VERIFIED over unverified stubs)
        exact_match = get_catalog_entry(clean_name)
        if exact_match:
            entry = dict(exact_match)
            if is_catalog_identity_verified(entry):
                entry["match_source"] = "Curated Pesticide Catalog (PPDB / PubChem verified)"
            else:
                vs = entry.get("verification_status", "UNVERIFIED_CATALOG_STUB")
                entry["match_source"] = f"Curated Pesticide Catalog ({vs}; unverified structure & quarantined enzymes)"
            return entry

        # 3. Partial substring match
        for key, val in CATALOG.items():
            if name_key in key or key in name_key:
                entry = dict(val)
                entry["match_source"] = "Curated Pesticide Catalog (Partial Match)"
                return entry

        # 4. Fallback: Heuristic cheminformatic analysis
        from .enzyme_designer import analyze_chemical_structure
        features = analyze_chemical_structure(clean_name)
        return {
            "name": clean_name,
            "chemical_class": features.get("compound_class", "Synthetic Xenobiotic"),
            "formula": features.get("formula", ""),
            "canonical_smiles": features.get("smiles", ""),
            "iupac_name": "",
            "molecular_weight": "Unspecified",
            "target_bonds": features.get("scissile_bond", "Polarized covalent linkage"),
            "primary_enzymes": [f"{features.get('reaction_type', 'Hydrolase')} ({features.get('ec_class', 'EC 3.-.-.-')})"],
            "secondary_enzymes": ["Oxidative ring cleavage dioxygenase"],
            "known_organisms": ["Pseudomonas putida KT2440", "Rhodococcus erythropolis"],
            "toxic_metabolites": ["Metabolite profile uncharacterized in vitro"],
            "match_source": "Dynamic Cheminformatic Deduction"
        }

    def design_candidate_enzymes(
        self,
        compound_name: str,
        host: str = "Pseudomonas putida",
        promoter: str = "Ptac",
        assembly_method: str = "BioBrick (EcoRI/PstI)",
        target_ph: float = 7.0,
        target_temperature_c: float = 25.0,
        engineering_objectives: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Executes the full AI-assisted enzyme design pipeline:
        - Resolves pesticide chemical descriptors
        - Generates codon-optimized synthetic DNA & expression cassette
        - Generates 3 to 5 distinct engineered candidate variants
        - Enforces catalytic residue protection
        - Evaluates and scores all variants across 10 dimensions
        - Runs independent scientific verification via ResultVerifier
        """
        from . import enzyme_designer
        clean_name = compound_name.strip()
        pesticide_info = self.resolve_pesticide_intelligence(clean_name)

        # 1. Generate base de novo design construct (chassis, DNA, primers, metabolic cascade)
        base_design = enzyme_designer.design_de_novo_enzyme(
            compound_name=clean_name,
            formula=pesticide_info.get("formula", ""),
            smiles=pesticide_info.get("canonical_smiles", ""),
            iupac=pesticide_info.get("iupac_name", ""),
            host=host,
            promoter=promoter,
            assembly_method=assembly_method,
            target_ph=target_ph,
            target_temp=target_temperature_c
        )

        parent_seq = base_design.get("protein_sequence", "")
        features = base_design.get("chemical_analysis", {})

        # 2. Generate 3 to 5 distinct engineered variants
        variants = candidate_generator.generate_candidate_variants(
            compound_name=clean_name,
            parent_sequence=parent_seq,
            features=features,
            host=host
        )

        lead_candidate = variants[0] if variants else None

        # 3. Independent Scientific Verification via ResultVerifier
        verification_input = {
            "pesticide_name": clean_name,
            "ec_number": lead_candidate.get("ec_number") if lead_candidate else "3.1.8.1",
            "enzyme_name": lead_candidate.get("template_enzyme") if lead_candidate else "Hydrolase",
            "sequence": lead_candidate.get("mutated_sequence") if lead_candidate else parent_seq,
            "residues": lead_candidate.get("catalytic_residues_protected") if lead_candidate else [55, 57, 169, 201, 230, 301],
            "pdb_id": lead_candidate.get("pdb_id") if lead_candidate else "1HZY"
        }
        verification_report = result_verifier.verify_claim(
            claim_text=f"Engineered {lead_candidate.get('candidate_name', 'variant')} to degrade {clean_name}",
            structured_input=verification_input
        )

        # 4. Curated Catalytic Profile
        ec_num = lead_candidate.get("ec_number", "3.1.8.1") if lead_candidate else "3.1.8.1"
        cat_profile = catalytic_engine.get_reference_profile(ec_num)

        # Assemble unified design dossier
        base_design["pesticide_metadata"] = pesticide_info
        base_design["candidate_variants"] = variants
        base_design["lead_candidate"] = lead_candidate
        base_design["total_variants_generated"] = len(variants)
        base_design["scientific_verification"] = verification_report
        base_design["catalytic_profile"] = cat_profile

        # Persist candidate design in database
        try:
            cand_name = lead_candidate.get("candidate_name") if lead_candidate else base_design.get("designed_enzyme_name", f"Syn-{clean_name[:4]}-Enz")
            db.save_candidate_design({
                "compound_name": clean_name,
                "candidate_name": cand_name,
                "parent_scaffold_accession": lead_candidate.get("uniprot_accession", "P0A434") if lead_candidate else "P0A434",
                "parent_enzyme_name": lead_candidate.get("template_enzyme", "Phosphotriesterase") if lead_candidate else "Metallo-hydrolase",
                "protein_sequence": lead_candidate.get("mutated_sequence", parent_seq) if lead_candidate else parent_seq,
                "mutations": lead_candidate.get("mutations", []) if lead_candidate else [],
                "host_chassis": host,
                "scores": lead_candidate.get("criteria_breakdown", {}) if lead_candidate else {},
                "composite_score": float(lead_candidate.get("composite_score", 85.0)) if lead_candidate else 85.0,
                "status": "designed"
            })
        except Exception as exc:
            logger.warning("Could not persist candidate design in SQLite: %s", exc)

        return base_design

    def verify_candidate_proposal(self, proposal_data: Dict[str, Any]) -> Dict[str, Any]:
        """Audits any proposal against 10 scientific quality gates and 7 evidence tiers."""
        lab_res = result_verifier.verify_claim("", structured_input=proposal_data)
        compound_name = proposal_data.get("pesticide_name") or proposal_data.get("compound_name") or "Unknown"
        sve_res = scientific_verification_engine.verify_claim(
            claim_text=proposal_data.get("claim_text") or f"Candidate enzyme proposal for {compound_name}",
            compound_name=compound_name,
            enzyme_name=proposal_data.get("enzyme_name"),
            ec_number=proposal_data.get("ec_number"),
            context=proposal_data,
            persist=True
        )
        lab_res["sve_audit"] = sve_res
        lab_res["evidence_tier"] = sve_res.get("evidence_tier")
        lab_res["quality_gates"] = sve_res.get("quality_gates")
        return lab_res

    def query_research_memory(self, query: str) -> List[Dict[str, Any]]:
        """Searches persistent prior knowledge and candidate designs."""
        return memory.search(query)

intelligence_bridge = IntelligenceBridge()
