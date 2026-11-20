"""
EnzySoil AI — Royal Society of Chemistry ChemSpider API Connector
Interacts with the RSC ChemSpider developer API to resolve chemical names,
retrieve canonical SMILES, InChI, InChIKey, formulas, molecular weights, and 2D chemical structures.
"""

from __future__ import annotations
import httpx
import logging
from typing import Optional, Dict, Any
from .base import BaseConnector
from ..config import CHEMSPIDER_API_KEY, REQUEST_TIMEOUT_SECONDS

logger = logging.getLogger("enzysoil.connectors.chemspider")

CHEMSPIDER_BASE_URL = "https://api.rsc.org/compounds/v1"

# Curated reference cache for offline operation and when API key is not supplied
CHEMSPIDER_OFFLINE_CACHE = {
    "atrazine": {
        "chemspider_id": 2169,
        "name": "Atrazine",
        "formula": "C8H14ClN5",
        "smiles": "CCNC1=NC(=NC(=N1)Cl)NC(C)C",
        "inchi": "InChI=1S/C8H14ClN5/c1-4-10-7-12-6(9)13-8(14-7)11-5(2)3/h5H,4H2,1-3H3,(H2,10,11,12,13,14)",
        "inchikey": "MXWJVTOOROXGIU-UHFFFAOYSA-N",
        "molecular_weight": 215.68,
        "source": "ChemSpider / Royal Society of Chemistry (Cached Reference)"
    },
    "chlorpyrifos": {
        "chemspider_id": 2634,
        "name": "Chlorpyrifos",
        "formula": "C9H11Cl3NO3PS",
        "smiles": "CCOP(=S)(OCC)Oc1c(Cl)cc(Cl)c(Cl)n1",
        "inchi": "InChI=1S/C9H11Cl3NO3PS/c1-3-15-17(18,16-4-2)14-9-7(11)5-6(10)8(12)13-9/h5H,3-4H2,1-2H3",
        "inchikey": "SBPBAQFWLVIOKP-UHFFFAOYSA-N",
        "molecular_weight": 350.59,
        "source": "ChemSpider / Royal Society of Chemistry (Cached Reference)"
    },
    "2,4-d": {
        "chemspider_id": 1445,
        "name": "2,4-Dichlorophenoxyacetic acid",
        "formula": "C8H6Cl2O3",
        "smiles": "C1=CC(=C(C=C1Cl)Cl)OCC(=O)O",
        "inchi": "InChI=1S/C8H6Cl2O3/c9-6-1-2-7(8(10)3-6)13-4-5(11)12/h1-3H,4H2,(H,11,12)",
        "inchikey": "OVSKIKFHRZPJSS-UHFFFAOYSA-N",
        "molecular_weight": 221.04,
        "source": "ChemSpider / Royal Society of Chemistry (Cached Reference)"
    },
    "glyphosate": {
        "chemspider_id": 3373,
        "name": "Glyphosate",
        "formula": "C3H8NO5P",
        "smiles": "C(C(=O)O)NCP(=O)(O)O",
        "inchi": "InChI=1S/C3H8NO5P/c5-3(6)1-4-2-10(7,8)9/h4H,1-2H2,(H,5,6)(H2,7,8,9)",
        "inchikey": "XDDAORKBJWWYJS-UHFFFAOYSA-N",
        "molecular_weight": 169.07,
        "source": "ChemSpider / Royal Society of Chemistry (Cached Reference)"
    }
}

class ChemSpiderConnector(BaseConnector):
    name = "RSC ChemSpider"
    requires_auth = True

    def __init__(self, timeout: float = REQUEST_TIMEOUT_SECONDS):
        super().__init__(timeout)
        self.api_key = CHEMSPIDER_API_KEY

    async def check_status(self) -> Dict[str, Any]:
        has_key = bool(self.api_key)
        return {
            "name": self.name,
            "status": "online" if has_key else "unconfigured",
            "api_key_configured": has_key,
            "cached_compounds_available": len(CHEMSPIDER_OFFLINE_CACHE),
            "instructions": "Set CHEMSPIDER_API_KEY in .env to enable direct Royal Society of Chemistry API queries (free developer accounts at https://developer.rsc.org/)." if not has_key else "API key active."
        }

    async def search_compound(self, name_or_query: str) -> Optional[Dict[str, Any]]:
        q = name_or_query.strip().lower()

        # 1. Check live API if key is configured
        if self.api_key:
            try:
                headers = {"apikey": self.api_key, "Content-Type": "application/json"}
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    # Name filter search
                    search_res = await client.post(
                        f"{CHEMSPIDER_BASE_URL}/filter/name",
                        json={"name": name_or_query, "orderBy": "recordId", "orderDirection": "ascending"},
                        headers=headers
                    )
                    if search_res.status_code == 200:
                        query_id = search_res.json().get("queryId")
                        # Get results query
                        status_res = await client.get(
                            f"{CHEMSPIDER_BASE_URL}/filter/{query_id}/results",
                            headers=headers
                        )
                        if status_res.status_code == 200:
                            results = status_res.json().get("results", [])
                            if results:
                                csid = results[0]
                                record_res = await client.get(
                                    f"{CHEMSPIDER_BASE_URL}/records/{csid}/details",
                                    headers=headers
                                )
                                if record_res.status_code == 200:
                                    data = record_res.json()
                                    return {
                                        "chemspider_id": csid,
                                        "name": name_or_query,
                                        "formula": data.get("formula"),
                                        "smiles": data.get("smiles"),
                                        "inchi": data.get("inchi"),
                                        "inchikey": data.get("inchikey"),
                                        "molecular_weight": data.get("averageMass"),
                                        "provenance": self.get_provenance(str(csid), tier="database_annotation")
                                    }
            except Exception as exc:
                logger.warning(f"ChemSpider live API query failed: {exc}")

        # 2. Offline reference cache lookup
        if q in CHEMSPIDER_OFFLINE_CACHE:
            rec = dict(CHEMSPIDER_OFFLINE_CACHE[q])
            rec["provenance"] = self.get_provenance(str(rec["chemspider_id"]), tier="database_annotation")
            return rec

        for k, v in CHEMSPIDER_OFFLINE_CACHE.items():
            if q in k or q in v["name"].lower():
                rec = dict(v)
                rec["provenance"] = self.get_provenance(str(rec["chemspider_id"]), tier="database_annotation")
                return rec

        return None

chemspider = ChemSpiderConnector()

