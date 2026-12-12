"""
EnzySoil AI — AlphaFold Protein Structure Database Connector (EMBL-EBI / DeepMind)
Retrieves AI-predicted 3D macromolecular structures, per-residue pLDDT confidence scores,
and Predicted Aligned Error (PAE) matrices for protein sequences.
"""

from __future__ import annotations
import httpx
import logging
from typing import Optional, Dict, Any
from .base import BaseConnector
from ..config import REQUEST_TIMEOUT_SECONDS

logger = logging.getLogger("enzysoil.connectors.alphafold")

ALPHAFOLD_API_BASE = "https://alphafold.ebi.ac.uk/api/prediction"

ALPHAFOLD_OFFLINE_BENCHMARKS = {
    "p72156": {
        "uniprot_accession": "P72156",
        "protein_name": "Atrazine chlorohydrolase (AtzA)",
        "organism": "Pseudomonas sp. strain ADP",
        "global_plddt": None,
        "confidence_category": "Experimental structure available (PDB 4V1X, 4V1Y); AlphaFold model verify via live API",
        "model_source": "AlphaFold Protein Structure Database (live query required for pLDDT)",
        "pdb_url": "https://alphafold.ebi.ac.uk/files/AF-P72156-F1-model_v4.pdb",
        "cif_url": "https://alphafold.ebi.ac.uk/files/AF-P72156-F1-model_v4.cif",
        "active_site_confidence": "His66, His68, His276, Asp327 catalytic ligands (verify via live AlphaFold/PDB API)",
        "disordered_regions": "Verify via per-residue pLDDT from live AlphaFold DB API"
    },
    "p0a434": {
        "uniprot_accession": "P0A434",
        "protein_name": "Parathion hydrolase / Phosphotriesterase (PTE)",
        "organism": "Brevundimonas diminuta",
        "global_plddt": None,
        "confidence_category": "Experimental structures available (PDB 1HZY, 1PTA, 1I0D)",
        "model_source": "AlphaFold Protein Structure Database (live query required for pLDDT)",
        "pdb_url": "https://alphafold.ebi.ac.uk/files/AF-P0A434-F1-model_v4.pdb",
        "cif_url": "https://alphafold.ebi.ac.uk/files/AF-P0A434-F1-model_v4.cif",
        "active_site_confidence": "His55, His57, Lys169, His201, His230, Asp301 (verify via live PDB/AlphaFold API)",
        "disordered_regions": "N-terminal signal peptide 1-29 cleaved in mature enzyme"
    },
    "p10088": {
        "uniprot_accession": "P10088",
        "protein_name": "2,4-D Dioxygenase (TfdA)",
        "organism": "Cupriavidus pinatubonensis (strain JMP134)",
        "global_plddt": None,
        "confidence_category": "Predicted model (no experimental crystal structure for P10088 in RCSB PDB)",
        "model_source": "AlphaFold Protein Structure Database (live query required for pLDDT)",
        "pdb_url": "https://alphafold.ebi.ac.uk/files/AF-P10088-F1-model_v4.pdb",
        "cif_url": "https://alphafold.ebi.ac.uk/files/AF-P10088-F1-model_v4.cif",
        "active_site_confidence": "Fe(II)/alpha-KG facial triad His114, Asp116, His263 (verify via live AlphaFold API)",
        "disordered_regions": "Verify via per-residue pLDDT from live AlphaFold DB API"
    }
}

class AlphaFoldDBConnector(BaseConnector):
    name = "AlphaFold Protein Structure Database"

    def __init__(self, timeout: float = REQUEST_TIMEOUT_SECONDS):
        super().__init__(timeout)

    async def check_status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": "online",
            "api_endpoint": ALPHAFOLD_API_BASE,
            "benchmark_structures_count": len(ALPHAFOLD_OFFLINE_BENCHMARKS),
            "methodology": "AI / Deep Learning Structure Prediction (pLDDT confidence assessment)"
        }

    async def get_prediction(self, uniprot_accession: str) -> Optional[Dict[str, Any]]:
        acc = uniprot_accession.strip().lower()

        # Check offline benchmarks first
        if acc in ALPHAFOLD_OFFLINE_BENCHMARKS:
            rec = dict(ALPHAFOLD_OFFLINE_BENCHMARKS[acc])
            rec["provenance"] = self.get_provenance(rec["uniprot_accession"], tier="computational_prediction")
            return rec

        # Live AlphaFold DB query
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                res = await client.get(f"{ALPHAFOLD_API_BASE}/{acc.upper()}")
                if res.status_code == 200:
                    data = res.json()
                    if isinstance(data, list) and data:
                        entry = data[0]
                        plddt = entry.get("globalMetricValue")
                        return {
                            "uniprot_accession": acc.upper(),
                            "protein_name": entry.get("uniprotDescription", f"Predicted {acc.upper()}"),
                            "organism": entry.get("organismScientificName", "Unknown"),
                            "global_plddt": plddt,
                            "confidence_category": "VERY HIGH" if (plddt and plddt >= 90) else ("CONFIDENT" if (plddt and plddt >= 70) else "LOW CONFIDENCE"),
                            "pdb_url": entry.get("pdbUrl"),
                            "cif_url": entry.get("cifUrl"),
                            "provenance": self.get_provenance(acc.upper(), tier="computational_prediction")
                        }
        except Exception as exc:
            logger.warning(f"AlphaFold DB query failed for {uniprot_accession}: {exc}")

        return None

alphafold = AlphaFoldDBConnector()

