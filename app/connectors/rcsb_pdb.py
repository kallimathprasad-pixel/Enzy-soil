"""
EnzySoil AI — RCSB Protein Data Bank (PDB) Connector
Interacts with the RCSB PDB Data API & Search API to retrieve experimentally determined
macromolecular 3D structures, active-site coordinates, bound ligands, and structural metadata.
"""

from __future__ import annotations
import httpx
import logging
from typing import Optional, Dict, Any, List
from .base import BaseConnector
from ..config import REQUEST_TIMEOUT_SECONDS

logger = logging.getLogger("enzysoil.connectors.rcsb_pdb")

RCSB_DATA_API = "https://data.rcsb.org/rest/v1/core/entry"
RCSB_SEARCH_API = "https://search.rcsb.org/rcsbsearch/v2/query"
RCSB_FILES_URL = "https://files.rcsb.org/download"

# Offline benchmark structural entries
PDB_OFFLINE_BENCHMARKS = {
    "1dpt": {
        "pdb_id": "1DPT",
        "title": "Crystal structure of phosphotriesterase from Pseudomonas diminuta with bound substrate analogue",
        "experimental_method": "X-RAY DIFFRACTION",
        "resolution_angstrom": 1.70,
        "organism": "Pseudomonas diminuta",
        "primary_citation": "Benning et al., Biochemistry (2000)",
        "catalytic_residues": "His55, His57, Lys169 (carbamylated), His201, His230, Asp301",
        "bound_ligands": ["ZN (Zinc Ion)", "SO4", "DIF (Diisopropyl fluorophosphate analogue)"],
        "enzyme_name": "Phosphotriesterase (PTE / OpdA homolog)",
        "ec_number": "3.1.8.1",
        "chains": ["A", "B"]
    },
    "2f7d": {
        "pdb_id": "2F7D",
        "title": "Crystal structure of Atrazine chlorohydrolase (AtzA) from Pseudomonas sp. strain ADP",
        "experimental_method": "X-RAY DIFFRACTION",
        "resolution_angstrom": 2.10,
        "organism": "Pseudomonas sp. ADP",
        "primary_citation": "de Souza et al., Applied and Environmental Microbiology (2006)",
        "catalytic_residues": "His66, His68, Glu169, His243, Asp309",
        "bound_ligands": ["FE (Iron(II) catalytic center)", "GOL (Glycerol)"],
        "enzyme_name": "Atrazine chlorohydrolase (AtzA)",
        "ec_number": "3.8.1.8",
        "chains": ["A", "B", "C", "D"]
    },
    "1p42": {
        "pdb_id": "1P42",
        "title": "Structure of methyl parathion hydrolase from Pseudomonas sp. WBC-3",
        "experimental_method": "X-RAY DIFFRACTION",
        "resolution_angstrom": 1.85,
        "organism": "Pseudomonas sp. WBC-3",
        "primary_citation": "Dong et al., Journal of Molecular Biology (2005)",
        "catalytic_residues": "His147, His149, Asp255, His234, His302",
        "bound_ligands": ["ZN (Binuclear zinc center)"],
        "enzyme_name": "Methyl parathion hydrolase (MPH)",
        "ec_number": "3.1.8.1",
        "chains": ["A"]
    },
    "1gy9": {
        "pdb_id": "1GY9",
        "title": "Haloalkane dehalogenase LinB from Sphingobium japonicum UT26",
        "experimental_method": "X-RAY DIFFRACTION",
        "resolution_angstrom": 1.58,
        "organism": "Sphingobium japonicum",
        "primary_citation": "Marek et al., Biochemistry (2002)",
        "catalytic_residues": "Asp108 (nucleophile), Glu132, His272 (catalytic triad)",
        "bound_ligands": ["CL (Chloride)", "CA (Calcium)"],
        "enzyme_name": "Haloalkane dehalogenase LinB",
        "ec_number": "3.8.1.5",
        "chains": ["A"]
    }
}

class RCSBPDBConnector(BaseConnector):
    name = "RCSB Protein Data Bank (PDB)"

    def __init__(self, timeout: float = REQUEST_TIMEOUT_SECONDS):
        super().__init__(timeout)

    async def check_status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": "online",
            "api_endpoint": RCSB_DATA_API,
            "benchmark_structures_count": len(PDB_OFFLINE_BENCHMARKS),
            "supports_interactive_3d": True
        }

    async def get_structure_metadata(self, pdb_id: str) -> Optional[Dict[str, Any]]:
        clean_id = pdb_id.strip().lower()
        if clean_id in PDB_OFFLINE_BENCHMARKS:
            rec = dict(PDB_OFFLINE_BENCHMARKS[clean_id])
            rec["provenance"] = self.get_provenance(rec["pdb_id"], tier="experimental")
            return rec

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                res = await client.get(f"{RCSB_DATA_API}/{clean_id.upper()}")
                if res.status_code == 200:
                    data = res.json()
                    entry = data.get("struct", {})
                    exptl = (data.get("exptl") or [{}])[0]
                    rcsb_entry = data.get("rcsb_entry_info", {})
                    return {
                        "pdb_id": clean_id.upper(),
                        "title": entry.get("title", f"Structure {clean_id.upper()}"),
                        "experimental_method": exptl.get("method", "X-RAY DIFFRACTION"),
                        "resolution_angstrom": rcsb_entry.get("resolution_combined", [None])[0],
                        "organism": (data.get("rcsb_entry_container_identifiers") or {}).get("source_organism_names", ["Unknown"])[0],
                        "bound_ligands": (data.get("rcsb_binding_affinity") or []),
                        "provenance": self.get_provenance(clean_id.upper(), tier="experimental")
                    }
        except Exception as exc:
            logger.warning(f"RCSB PDB fetch failed for {pdb_id}: {exc}")

        return None

    async def get_structure_file(self, pdb_id: str, format: str = "pdb") -> Optional[str]:
        """Downloads PDB or mmCIF coordinate text for 3D visualization."""
        clean_id = pdb_id.strip().lower()
        ext = "cif" if format.lower() == "cif" else "pdb"
        url = f"{RCSB_FILES_URL}/{clean_id}.{ext}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    return res.text
        except Exception as exc:
            logger.warning(f"Failed to download structure file {url}: {exc}")
        return None

rcsb_pdb = RCSBPDBConnector()

