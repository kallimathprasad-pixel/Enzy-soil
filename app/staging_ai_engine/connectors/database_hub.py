"""
EnzySoil AI — Staging Database Connectors & Validation Hub
===========================================================
Official API connectors for Crossref (DOI validation), UniProtKB,
RCSB PDB, and PubChem PUG REST.
"""
import urllib.request
import urllib.parse
import json
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("enzysoil.staging.connectors")


class StagingDatabaseHub:
    """
    Connectors to authoritative external scientific registries.
    Adheres strictly to the rule: NEVER fabricate data when an API fails.
    """

    @staticmethod
    def verify_doi_online(doi: str) -> Dict[str, Any]:
        """
        Validates a DOI against the official Crossref REST API.
        Returns existence status, real publication title, authors, and journal.
        """
        clean_doi = doi.strip().lower()
        if clean_doi.startswith("https://doi.org/"):
            clean_doi = clean_doi.replace("https://doi.org/", "")
        elif clean_doi.startswith("http://doi.org/"):
            clean_doi = clean_doi.replace("http://doi.org/", "")
        elif clean_doi.startswith("doi:"):
            clean_doi = clean_doi.replace("doi:", "")

        encoded_doi = urllib.parse.quote(clean_doi)
        url = f"https://api.crossref.org/works/{encoded_doi}"
        headers = {"User-Agent": "EnzySoilAI-ScientificValidator/3.0 (mailto:validator@enzysoil.ai)"}

        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=8) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    message = data.get("message", {})
                    titles = message.get("title", [])
                    title = titles[0] if titles else "Untitled"
                    authors_raw = message.get("author", [])
                    authors = [f"{a.get('given', '')} {a.get('family', '')}".strip() for a in authors_raw]
                    container = message.get("container-title", [])
                    journal = container[0] if container else ""
                    year = message.get("created", {}).get("date-parts", [[None]])[0][0]

                    return {
                        "exists": True,
                        "doi": clean_doi,
                        "title": title,
                        "authors": authors,
                        "journal": journal,
                        "year": year,
                        "status": "VERIFIED_ONLINE"
                    }
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {
                    "exists": False,
                    "doi": clean_doi,
                    "status": "FABRICATED_OR_INVALID_DOI",
                    "error": "DOI not found in Crossref registry"
                }
            return {
                "exists": False,
                "doi": clean_doi,
                "status": "LOOKUP_ERROR",
                "error": f"HTTP {e.code}"
            }
        except Exception as e:
            return {
                "exists": False,
                "doi": clean_doi,
                "status": "NETWORK_UNAVAILABLE",
                "error": str(e)
            }

    @staticmethod
    def verify_uniprot_accession(accession: str) -> Dict[str, Any]:
        """
        Validates a UniProtKB accession against the UniProt REST API.
        """
        clean_acc = accession.strip().upper()
        url = f"https://rest.uniprot.org/uniprotkb/{clean_acc}.json"

        try:
            req = urllib.request.Request(url, headers={"User-Agent": "EnzySoilAI/3.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    entry_name = data.get("entryAudit", {}).get("entryVersion", 0)
                    organism = data.get("organism", {}).get("scientificName", "")
                    rec_name = data.get("proteinDescription", {}).get("recommendedName", {}).get("fullName", {}).get("value", "")
                    seq = data.get("sequence", {}).get("value", "")

                    return {
                        "exists": True,
                        "accession": clean_acc,
                        "organism": organism,
                        "protein_name": rec_name,
                        "sequence_length": len(seq),
                        "status": "VERIFIED_UNIPROT"
                    }
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {
                    "exists": False,
                    "accession": clean_acc,
                    "status": "INVALID_ACCESSION",
                    "error": "Accession not found in UniProtKB"
                }
            return {"exists": False, "accession": clean_acc, "status": "LOOKUP_ERROR", "error": f"HTTP {e.code}"}
        except Exception as e:
            return {"exists": False, "accession": clean_acc, "status": "NETWORK_UNAVAILABLE", "error": str(e)}

    @staticmethod
    def verify_pdb_id(pdb_id: str) -> Dict[str, Any]:
        """
        Validates a PDB identifier against the RCSB PDB REST API.
        """
        clean_pdb = pdb_id.strip().upper()
        if len(clean_pdb) != 4:
            return {"exists": False, "pdb_id": clean_pdb, "status": "MALFORMED_PDB_ID"}

        url = f"https://data.rcsb.org/rest/v1/core/entry/{clean_pdb}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "EnzySoilAI/3.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    title = data.get("struct", {}).get("title", "")
                    organism = data.get("rcsb_entry_info", {}).get("polymer_composition", "")
                    resolution = data.get("rcsb_entry_info", {}).get("resolution_combined", [None])[0]

                    return {
                        "exists": True,
                        "pdb_id": clean_pdb,
                        "title": title,
                        "resolution_angstrom": resolution,
                        "status": "VERIFIED_RCSB_PDB"
                    }
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {"exists": False, "pdb_id": clean_pdb, "status": "INVALID_PDB_ID"}
            return {"exists": False, "pdb_id": clean_pdb, "status": "LOOKUP_ERROR", "error": f"HTTP {e.code}"}
        except Exception as e:
            return {"exists": False, "pdb_id": clean_pdb, "status": "NETWORK_UNAVAILABLE", "error": str(e)}

    @staticmethod
    def resolve_pubchem_compound(compound_name: str) -> Dict[str, Any]:
        """
        Resolves a compound to SMILES, formula, and InChIKey via PubChem PUG REST.
        """
        clean_name = urllib.parse.quote(compound_name.strip())
        url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{clean_name}/property/CanonicalSMILES,MolecularFormula,MolecularWeight,IUPACName,InChIKey/JSON"

        try:
            req = urllib.request.Request(url, headers={"User-Agent": "EnzySoilAI/3.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    props = data.get("PropertyTable", {}).get("Properties", [{}])[0]
                    return {
                        "exists": True,
                        "compound_name": compound_name,
                        "smiles": props.get("CanonicalSMILES", ""),
                        "molecular_formula": props.get("MolecularFormula", ""),
                        "molecular_weight": float(props.get("MolecularWeight", 0.0)),
                        "iupac_name": props.get("IUPACName", ""),
                        "inchikey": props.get("InChIKey", ""),
                        "status": "VERIFIED_PUBCHEM"
                    }
        except Exception as e:
            return {"exists": False, "compound_name": compound_name, "status": "PUBCHEM_UNAVAILABLE", "error": str(e)}
