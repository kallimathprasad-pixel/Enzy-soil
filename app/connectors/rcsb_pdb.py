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
    "1hzy": {
        "pdb_id": "1HZY",
        "title": "HIGH RESOLUTION STRUCTURE OF THE ZINC-CONTAINING PHOSPHOTRIESTERASE FROM PSEUDOMONAS DIMINUTA",
        "experimental_method": "X-RAY DIFFRACTION",
        "resolution_angstrom": 1.30,
        "organism": "Brevundimonas diminuta",
        "primary_citation": "Benning et al., Biochemistry (2001)",
        "catalytic_residues": "His55, His57, Lys169 (carbamylated), His201, His230, Asp301",
        "bound_ligands": ["ZN (Binuclear Zinc Center)"],
        "enzyme_name": "Phosphotriesterase (PTE / Opd)",
        "ec_number": "3.1.8.1",
        "chains": ["A", "B"]
    },
    "4v1x": {
        "pdb_id": "4V1X",
        "title": "The structure of the hexameric atrazine chlorohydrolase, AtzA",
        "experimental_method": "X-RAY DIFFRACTION",
        "resolution_angstrom": 2.20,
        "organism": "Pseudomonas sp. strain ADP",
        "primary_citation": "Peat et al., Appl Environ Microbiol (2015, PMID 25760618)",
        "catalytic_residues": "His66, His68, His276, Asp327 (mononuclear Fe(II)); Phe84, Asn328, Ser331",
        "bound_ligands": ["FE (Iron(II) catalytic center)"],
        "enzyme_name": "Atrazine chlorohydrolase (AtzA)",
        "ec_number": "3.8.1.8",
        "chains": ["A", "B", "C", "D", "E", "F"]
    },
    "3gl2": {
        "pdb_id": "3GL2",
        "title": "Crystal structure of dicamba monooxygenase bound to dicamba",
        "experimental_method": "X-RAY DIFFRACTION",
        "resolution_angstrom": 1.75,
        "organism": "Stenotrophomonas maltophilia DI-6",
        "primary_citation": "D'Ordine et al. / Dumitru et al. (2009)",
        "catalytic_residues": "His159, His164, Asp293 (mononuclear Fe(II)); Cys48, His50, Cys67, His70 ([2Fe-2S])",
        "bound_ligands": ["FE", "FES", "Dicamba"],
        "enzyme_name": "Dicamba O-demethylase oxygenase (DdmC)",
        "ec_number": "1.14.15.-",
        "chains": ["A", "B", "C"]
    },
    "1cv2": {
        "pdb_id": "1CV2",
        "title": "Hydrolytic haloalkane dehalogenase linb from sphingomonas paucimobilis UT26 AT 1.6 A resolution",
        "experimental_method": "X-RAY DIFFRACTION",
        "resolution_angstrom": 1.60,
        "organism": "Sphingobium indicum UT26",
        "primary_citation": "Marek et al. (2000), PDB 1CV2",
        "catalytic_residues": "Asp108 (nucleophile), Glu132, His272 (catalytic triad); Asn38, Trp109",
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

