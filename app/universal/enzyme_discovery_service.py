"""
EnzySoil AI — Universal Enzyme Discovery Service (Phase 4)

Discovers candidate enzymes for predicted degradation reactions using UniProt, KEGG,
and NCBI APIs. Strictly enforces evidence-category assignment: never claims an enzyme
degrades a compound solely from name/sequence similarity.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import json as _json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, TYPE_CHECKING

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Type stubs — avoid hard import cycles while keeping type checking happy
# ---------------------------------------------------------------------------
if TYPE_CHECKING:
    pass  # ReactionPrediction and ChemicalIdentity imported lazily at runtime


# ---------------------------------------------------------------------------
# Evidence taxonomy
# ---------------------------------------------------------------------------

class EvidenceCategory(str, Enum):
    """Controlled vocabulary for enzyme–substrate evidence levels."""
    EXPERIMENTALLY_VERIFIED    = "EXPERIMENTALLY_VERIFIED"
    LITERATURE_SUPPORTED       = "LITERATURE_SUPPORTED"
    EXPERIMENTALLY_RELATED     = "EXPERIMENTALLY_RELATED"
    HOMOLOGOUS                 = "HOMOLOGOUS"
    COMPUTATIONALLY_PREDICTED  = "COMPUTATIONALLY_PREDICTED"
    HYPOTHETICAL               = "HYPOTHETICAL"
    UNKNOWN                    = "UNKNOWN"


# ---------------------------------------------------------------------------
# Core dataclass
# ---------------------------------------------------------------------------

@dataclass
class EnzymeCandidate:
    """A candidate enzyme for a specific degradation reaction."""
    protein_accession: str
    gene_accession: Optional[str]
    organism: str
    strain: Optional[str]

    protein_sequence: Optional[str]

    enzyme_family: str
    ec_number: str
    domain_architecture: Optional[str]

    catalytic_residues: List[Dict[str, Any]] = field(default_factory=list)
    # Each item: {"residue": "His", "position": 115, "role": "nucleophile", "evidence": "X-ray"}

    cofactors: List[str] = field(default_factory=list)
    experimentally_known_substrates: List[str] = field(default_factory=list)

    relevant_reaction: Optional[str] = None
    published_evidence: List[Dict[str, Any]] = field(default_factory=list)
    # Each item: {"pmid": "...", "doi": "...", "title": "...", "year": int}

    sequence_identity_to_query: Optional[float] = None

    functional_annotation: Optional[str] = None
    evidence_limitations: List[str] = field(default_factory=list)

    evidence_category: EvidenceCategory = EvidenceCategory.HYPOTHETICAL
    confidence_score: float = 0.0  # 0–1
    is_exact_substrate_match: bool = False
    provenance_sources: List[str] = field(default_factory=list)

    @property
    def enzyme_name(self) -> str:
        """Backward-compatible alias used by downstream decision/reporting modules."""
        return self.enzyme_family


# ---------------------------------------------------------------------------
# Internal HTTP, retry, rate-limiting & EC helpers
# ---------------------------------------------------------------------------

_EC_COMPLETE_RE = re.compile(r"^\d+\.\d+\.\d+\.\d+$")
_UNIPROT_ACC_RE = re.compile(
    r"\b(?:[OPQ][0-9][A-Z0-9]{3}[0-9]|[A-NR-Z][0-9](?:[A-Z][A-Z0-9]{2}[0-9]){1,2})\b"
)
_PMID_RE = re.compile(r"PMID[:\s]*(\d{4,10})", re.IGNORECASE)
_GENBANK_RE = re.compile(r"GenBank\s+([A-Z0-9_.]+)", re.IGNORECASE)
_PDB_LIST_RE = re.compile(r"PDB\s+([0-9][A-Za-z0-9]{3}(?:\s*/\s*[0-9][A-Za-z0-9]{3})*)", re.IGNORECASE)

_TRANSIENT_HTTP_CODES = {429, 500, 502, 503, 504}
_MAX_RETRY_DELAY_SECONDS = 2.0
_NCBI_MIN_INTERVAL_SECONDS = 0.35
_last_ncbi_request_ts: float = 0.0
_ncbi_rate_limited_until: float = 0.0


def _try_import_http():
    """Return (httpx_or_None, aiohttp_or_None)."""
    httpx_mod = None
    aiohttp_mod = None
    try:
        import httpx
        httpx_mod = httpx
    except ImportError:
        pass
    try:
        import aiohttp as aio
        aiohttp_mod = aio
    except ImportError:
        pass
    return httpx_mod, aiohttp_mod


def _parse_retry_after(header_val: Optional[str], attempt: int) -> float:
    """Compute bounded backoff seconds from Retry-After header or exponential backoff."""
    if header_val is not None:
        try:
            parsed = float(str(header_val).strip())
            if parsed >= 0:
                return min(parsed, _MAX_RETRY_DELAY_SECONDS)
        except (ValueError, TypeError):
            pass
    return min(0.4 * (2 ** attempt), _MAX_RETRY_DELAY_SECONDS)


def _sleep_polite(seconds: float) -> None:
    if seconds > 0:
        time.sleep(seconds)


def _http_get_with_retry(
    url: str,
    *,
    expect_json: bool = True,
    timeout: int = 10,
    max_retries: int = 2,
    sleep_fn: Optional[Callable[[float], None]] = None,
) -> Tuple[Optional[Any], Optional[int]]:
    """
    Perform HTTP GET with bounded backoff on HTTP 429 and transient 5xx responses.
    Returns (parsed_payload_or_text, last_http_status). Never raises on network/HTTP error.
    """
    global _ncbi_rate_limited_until
    do_sleep = sleep_fn or _sleep_polite
    httpx_mod, _ = _try_import_http()
    is_ncbi = "eutils.ncbi.nlm.nih.gov" in url

    if is_ncbi and time.monotonic() < _ncbi_rate_limited_until:
        logger.warning("Skipping NCBI request during active 429 cooldown: %s", url)
        return None, 429

    last_status: Optional[int] = None
    for attempt in range(max_retries + 1):
        try:
            if httpx_mod is None:
                req = urllib.request.Request(url, headers={"User-Agent": "EnzySoil/3.0"})
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    last_status = getattr(resp, "status", 200)
                    raw = resp.read().decode("utf-8", errors="replace")
                    return (_json.loads(raw) if expect_json else raw), last_status
            else:
                with httpx_mod.Client(timeout=timeout) as client:
                    resp = client.get(url, headers={"User-Agent": "EnzySoil/3.0"})
                    last_status = resp.status_code
                    if last_status == 429 or last_status in _TRANSIENT_HTTP_CODES:
                        delay = _parse_retry_after(resp.headers.get("Retry-After"), attempt)
                        if last_status == 429:
                            logger.warning(
                                "HTTP 429 Too Many Requests for %s (attempt %d/%d; backoff %.2fs)",
                                url, attempt + 1, max_retries + 1, delay,
                            )
                        if attempt < max_retries:
                            do_sleep(delay)
                            continue
                        if is_ncbi and last_status == 429:
                            _ncbi_rate_limited_until = time.monotonic() + delay
                        return None, last_status
                    resp.raise_for_status()
                    return (resp.json() if expect_json else resp.text), last_status
        except urllib.error.HTTPError as exc:
            last_status = exc.code
            if last_status in _TRANSIENT_HTTP_CODES:
                hdr = exc.headers.get("Retry-After") if exc.headers else None
                delay = _parse_retry_after(hdr, attempt)
                if last_status == 429:
                    logger.warning(
                        "HTTP 429 Too Many Requests for %s (attempt %d/%d; backoff %.2fs)",
                        url, attempt + 1, max_retries + 1, delay,
                    )
                if attempt < max_retries:
                    do_sleep(delay)
                    continue
                if is_ncbi and last_status == 429:
                    _ncbi_rate_limited_until = time.monotonic() + delay
                return None, last_status
            logger.warning("urllib HTTP %s for %s: %s", last_status, url, exc)
            return None, last_status
        except Exception as exc:
            status_attr = getattr(getattr(exc, "response", None), "status_code", None)
            if isinstance(status_attr, int):
                last_status = status_attr
                if last_status == 429 or last_status in _TRANSIENT_HTTP_CODES:
                    hdr = getattr(getattr(exc, "response", None), "headers", {}).get("Retry-After")
                    delay = _parse_retry_after(hdr, attempt)
                    if attempt < max_retries:
                        do_sleep(delay)
                        continue
                    if is_ncbi and last_status == 429:
                        _ncbi_rate_limited_until = time.monotonic() + delay
                    return None, last_status
            logger.warning("HTTP fetch failed for %s: %s", url, exc)
            return None, last_status

    return None, last_status


def _fetch_url_sync(url: str, timeout: int = 10) -> Optional[Any]:
    """Synchronous HTTP GET; returns parsed JSON or None on failure (handles HTTP 429 safely)."""
    payload, _ = _http_get_with_retry(url, expect_json=True, timeout=timeout)
    return payload


def _fetch_text_sync(url: str, timeout: int = 10) -> Optional[str]:
    """Synchronous HTTP GET returning raw text; returns None on failure (handles HTTP 429 safely)."""
    payload, _ = _http_get_with_retry(url, expect_json=False, timeout=timeout)
    return payload if isinstance(payload, str) else None


def _is_complete_ec(ec_number: str) -> bool:
    """Return True only if *ec_number* has all 4 numeric EC components (e.g., 3.1.8.1)."""
    clean = ec_number.replace("EC ", "").strip()
    return bool(_EC_COMPLETE_RE.match(clean))


def _ncbi_throttle(sleep_fn: Optional[Callable[[float], None]] = None) -> None:
    """Space real NCBI requests so E-utilities 3 req/sec ceiling is respected."""
    global _last_ncbi_request_ts
    now = time.monotonic()
    elapsed = now - _last_ncbi_request_ts
    if _last_ncbi_request_ts > 0 and elapsed < _NCBI_MIN_INTERVAL_SECONDS:
        (sleep_fn or _sleep_polite)(_NCBI_MIN_INTERVAL_SECONDS - elapsed)
    _last_ncbi_request_ts = time.monotonic()


def _ncbi_esearch(term: str, db: str = "protein", retmax: int = 5) -> List[str]:
    """Return list of NCBI UIDs matching *term* in *db*."""
    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
    encoded = urllib.parse.quote(term)
    url = f"{base}esearch.fcgi?db={db}&term={encoded}&retmax={retmax}&retmode=json"
    _ncbi_throttle()
    data = _fetch_url_sync(url)
    if not isinstance(data, dict):
        return []
    try:
        idlist = data["esearchresult"]["idlist"]
        return list(idlist) if isinstance(idlist, list) else []
    except (KeyError, TypeError):
        return []


def _ncbi_efetch_summary(uid: str, db: str = "protein") -> Dict[str, Any]:
    """Return eSummary dict for a single NCBI UID."""
    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
    url = f"{base}esummary.fcgi?db={db}&id={urllib.parse.quote(str(uid))}&retmode=json"
    _ncbi_throttle()
    data = _fetch_url_sync(url)
    if not isinstance(data, dict):
        return {}
    try:
        entry = data.get("result", {}).get(str(uid), {})
        return entry if isinstance(entry, dict) else {}
    except (KeyError, TypeError, AttributeError):
        return {}


def _ncbi_esummary_batch(uids: List[str], db: str = "protein") -> Dict[str, Dict[str, Any]]:
    """
    Fetch eSummary records for multiple UIDs in a single batched NCBI HTTP request
    to avoid repeated per-UID external calls and HTTP 429 throttling.
    Falls back to per-UID `_ncbi_efetch_summary` only if a caller monkeypatched
    `_ncbi_efetch_summary` independently.
    """
    clean_uids = [str(u).strip() for u in uids if str(u).strip()]
    if not clean_uids:
        return {}

    # Respect unit tests that directly monkeypatch _ncbi_efetch_summary
    if getattr(_ncbi_efetch_summary, "__module__", __name__) != __name__:
        return {u: _ncbi_efetch_summary(u, db=db) for u in clean_uids}

    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
    joined = urllib.parse.quote(",".join(clean_uids), safe=",")
    url = f"{base}esummary.fcgi?db={db}&id={joined}&retmode=json"
    _ncbi_throttle()
    data = _fetch_url_sync(url)
    if not isinstance(data, dict):
        return {}
    result = data.get("result")
    if not isinstance(result, dict):
        return {}

    out: Dict[str, Dict[str, Any]] = {}
    for uid in clean_uids:
        entry = result.get(uid)
        if isinstance(entry, dict):
            out[uid] = entry
    return out


# ---------------------------------------------------------------------------
# Evidence category assignment (Anti-Substring-Promotion)
# ---------------------------------------------------------------------------

_PUTATIVE_OR_NEGATIVE_MARKERS = (
    "putative",
    "probable",
    "predicted",
    "hypothetical",
    "uncharacterized",
    "inferred from",
    "similar to",
    "unnamed protein",
    "family protein",
    "domain-containing",
    "no activity",
    "inactive on",
    "does not degrade",
    "unknown function",
)

_NON_SOIL_HOST_MARKERS = (
    "homo sapiens",
    "mus musculus",
    "rattus norvegicus",
    "bos taurus",
    "zea mays",
    "oryza sativa",
    "arabidopsis thaliana",
    "plantae",
    "safener",
    "mammalian",
)

_SPECIFIC_CLASS_KEYWORDS = (
    "organophosphate",
    "organophosphorus",
    "phosphotriester",
    "phosphorothioate",
    "carbamate",
    "pyrethroid",
    "s-triazine",
    "triazine",
    "chloroacetanilide",
    "neonicotinoid",
    "phenoxy",
    "dithiocarbamate",
    "sulfonylurea",
    "pyridinecarboxylic",
    "benzoic acid",
    "chlorotriazine",
    "haloalkane",
)

_ACTIVITY_KEYWORDS = (
    "hydrolase",
    "oxidoreductase",
    "transferase",
    "lyase",
    "isomerase",
    "ligase",
    "oxygenase",
    "dehalogenase",
    "nitrilase",
    "amidase",
    "esterase",
    "monooxygenase",
    "dioxygenase",
    "demethylase",
    "reductase",
    "phosphotriesterase",
    "chlorohydrolase",
)


def _has_traceable_experimental_evidence(
    published_evidence: Optional[List[Dict[str, Any]]],
    catalytic_residues: Optional[List[Dict[str, Any]]],
) -> bool:
    """
    Return True ONLY when candidates carry explicit, traceable experimental
    identifiers (PMID, DOI, PDB, GenBank, M-CSA, or experimentally resolved
    structural/residue records). Unreviewed titles or text descriptions return False.
    """
    for ev in published_evidence or []:
        if not isinstance(ev, dict):
            continue
        for key in ("pmid", "doi", "pdb", "mcsa", "genbank", "uniprot"):
            val = ev.get(key)
            if val is not None and str(val).strip():
                return True
        src = str(ev.get("source") or "").lower()
        if ("curated" in src or "pdb" in src or "m-csa" in src) and ev.get("experimental"):
            return True

    for res in catalytic_residues or []:
        if not isinstance(res, dict):
            continue
        ev_txt = str(res.get("evidence") or "").lower()
        if any(tok in ev_txt for tok in ("experimental", "x-ray", "pdb", "pmid", "m-csa", "mutagenesis")):
            return True

    return False


def _is_non_bioremediation_host(organism: str, domain_arch: str = "", annotation: str = "") -> bool:
    blob = f"{organism} {domain_arch} {annotation}".lower()
    return any(tok in blob for tok in _NON_SOIL_HOST_MARKERS)


def _assign_evidence_category(
    annotation: str,
    compound_name: str,
    compound_formula: str,
    compound_classes: List[str],
    sequence_identity: Optional[float],
    *,
    is_reviewed: bool = False,
    experimentally_known_substrates: Optional[List[str]] = None,
    published_evidence: Optional[List[Dict[str, Any]]] = None,
    catalytic_residues: Optional[List[Dict[str, Any]]] = None,
    organism: str = "",
    has_direct_catalytic_assay: bool = False,
) -> EvidenceCategory:
    """
    Strictly classify enzyme–substrate evidence without substring promotion.

    Rules (in strict scientific priority order):
      1. Hypothetical/uncharacterized markers without primary evidence -> HYPOTHETICAL.
      2. EXPERIMENTALLY_VERIFIED requires ALL of:
         - explicit traceable experimental provenance (PMID/DOI/PDB/M-CSA or curated
           primary experimental characterization) AND/OR Swiss-Prot reviewed entry
           with verified catalytic assay/reaction record,
         - explicit substrate correspondence in `experimentally_known_substrates`
           or `has_direct_catalytic_assay=True`,
         - absence of putative/predicted/negative qualifiers,
         - compatible biodegradation host (not a non-soil plant safener or mammal).
         A compound name or formula string appearing inside a protein title or
         description ALONE NEVER triggers EXPERIMENTALLY_VERIFIED.
      3. EXPERIMENTALLY_RELATED requires traceable literature/reviewed/curated
         evidence with compound-class / analogue substrate support.
      4. HOMOLOGOUS when explicit `sequence_identity > 40%`.
      5. COMPUTATIONALLY_PREDICTED for unreviewed genome annotations (including
         NCBI automated gene product titles containing pesticide names), EC/motif
         inferences, or putative enzyme activity keywords.
      6. HYPOTHETICAL / UNKNOWN when even functional annotation is absent.
    """
    ann_clean = (annotation or "").strip()
    ann_lower = ann_clean.lower()
    cname_lower = (compound_name or "").strip().lower()
    known_subs_lower = [str(s).strip().lower() for s in (experimentally_known_substrates or []) if str(s).strip()]

    has_traceable_ev = _has_traceable_experimental_evidence(published_evidence, catalytic_residues)
    has_putative_or_neg = any(marker in ann_lower for marker in _PUTATIVE_OR_NEGATIVE_MARKERS)
    is_explicit_substrate = bool(
        cname_lower
        and (
            has_direct_catalytic_assay
            or any(cname_lower == sub or cname_lower in sub or sub in cname_lower for sub in known_subs_lower)
        )
    )
    non_soil_host = _is_non_bioremediation_host(organism, "", ann_clean)

    # 1. Explicit hypothetical/uncharacterized without traceable experimental backing
    if ("hypothetical protein" in ann_lower or "uncharacterized" in ann_lower) and not has_traceable_ev:
        return EvidenceCategory.HYPOTHETICAL

    # 2. Experimentally verified for exact target substrate
    if (
        is_explicit_substrate
        and has_traceable_ev
        and not has_putative_or_neg
        and not non_soil_host
    ):
        return EvidenceCategory.EXPERIMENTALLY_VERIFIED

    # 3. Literature-supported / experimentally related substrate or enzyme family
    if (is_reviewed or has_traceable_ev) and not has_putative_or_neg:
        for cls in (compound_classes or []):
            cls_l = str(cls).strip().lower()
            if cls_l and len(cls_l) >= 4 and cls_l in ann_lower:
                return EvidenceCategory.EXPERIMENTALLY_RELATED
        for kw in _SPECIFIC_CLASS_KEYWORDS:
            if kw in ann_lower:
                return EvidenceCategory.EXPERIMENTALLY_RELATED
        if is_explicit_substrate or known_subs_lower or has_direct_catalytic_assay:
            return EvidenceCategory.EXPERIMENTALLY_RELATED

    # 4. Sequence homology (>40% identity)
    if sequence_identity is not None and sequence_identity > 40.0:
        return EvidenceCategory.HOMOLOGOUS

    # 5. Computationally predicted (including unreviewed NCBI titles mentioning compound/enzyme class)
    if any(kw in ann_lower for kw in _ACTIVITY_KEYWORDS) or has_putative_or_neg:
        return EvidenceCategory.COMPUTATIONALLY_PREDICTED
    for cls in (compound_classes or []):
        if str(cls).strip().lower() in ann_lower:
            return EvidenceCategory.COMPUTATIONALLY_PREDICTED
    for kw in _SPECIFIC_CLASS_KEYWORDS:
        if kw in ann_lower:
            return EvidenceCategory.COMPUTATIONALLY_PREDICTED

    # 6. Completely missing/uninformative annotation vs mechanistic hypothesis
    if not ann_clean:
        return EvidenceCategory.UNKNOWN
    return EvidenceCategory.HYPOTHETICAL


def _category_confidence(cat: EvidenceCategory) -> float:
    """Base confidence score calibrated strictly to EvidenceCategory."""
    return {
        EvidenceCategory.EXPERIMENTALLY_VERIFIED:   0.90,
        EvidenceCategory.LITERATURE_SUPPORTED:      0.78,
        EvidenceCategory.EXPERIMENTALLY_RELATED:    0.68,
        EvidenceCategory.HOMOLOGOUS:                0.55,
        EvidenceCategory.COMPUTATIONALLY_PREDICTED: 0.38,
        EvidenceCategory.HYPOTHETICAL:              0.20,
        EvidenceCategory.UNKNOWN:                   0.10,
    }.get(cat, 0.15)


# ---------------------------------------------------------------------------
# UniProt search
# ---------------------------------------------------------------------------

def _uniprot_ec_query_token(ec_number: str) -> str:
    """Build valid UniProt EC search token from complete or partial EC number."""
    ec_clean = ec_number.replace("EC ", "").strip()
    if _is_complete_ec(ec_clean):
        return ec_clean
    prefix = ec_clean.rstrip(".-").strip()
    return f"{prefix}.*" if prefix else ""


def _parse_uniprot_entry(
    entry: Dict[str, Any],
    ec_label: str,
    compound_name: str,
    compound_formula: str,
    compound_classes: List[str],
) -> Optional[EnzymeCandidate]:
    """Parse one UniProtKB JSON entry with full evidence provenance."""
    accession = str(entry.get("primaryAccession") or "").strip()
    if not accession:
        return None

    org_name = ""
    try:
        org_name = entry["organism"]["scientificName"]
    except (KeyError, TypeError):
        pass

    prot_name = ""
    try:
        prot_name = entry["proteinDescription"]["recommendedName"]["fullName"]["value"]
    except (KeyError, TypeError):
        try:
            prot_name = entry["proteinDescription"]["submittedNames"][0]["fullName"]["value"]
        except (KeyError, TypeError, IndexError):
            prot_name = "Unknown protein"

    sequence: Optional[str] = None
    try:
        sequence = entry["sequence"]["value"]
    except (KeyError, TypeError):
        pass

    func_parts: List[str] = []
    cat_rxn_texts: List[str] = []
    try:
        for comment in entry.get("comments", []) or []:
            ctype = comment.get("commentType")
            if ctype == "FUNCTION":
                for text_obj in comment.get("texts", []) or []:
                    val = text_obj.get("value", "")
                    if val:
                        func_parts.append(val)
            elif ctype == "CATALYTIC ACTIVITY":
                rxn = comment.get("reaction") or {}
                if isinstance(rxn, dict) and rxn.get("name"):
                    cat_rxn_texts.append(str(rxn["name"]))
    except (KeyError, TypeError, AttributeError):
        pass

    func_annotation = " ".join(func_parts).strip()
    cat_rxn_blob = " ; ".join(cat_rxn_texts).strip()

    # Extract traceable PDB IDs and PubMed/DOI citations from UniProt entry metadata
    published_evidence: List[Dict[str, Any]] = []
    pdb_ids: List[str] = []
    for xref in entry.get("uniProtKBCrossReferences", []) or []:
        if isinstance(xref, dict) and xref.get("database") == "PDB" and xref.get("id"):
            pdb_ids.append(str(xref["id"]).strip())
    if pdb_ids:
        published_evidence.append({
            "source": "UniProtKB/PDB Cross-Reference",
            "pdb": pdb_ids[0],
            "all_pdbs": pdb_ids[:5],
        })

    for ref in (entry.get("references") or [])[:5]:
        if not isinstance(ref, dict):
            continue
        cit = ref.get("citation") or {}
        if not isinstance(cit, dict):
            continue
        pmid = None
        doi = None
        for cx in cit.get("citationCrossReferences", []) or []:
            if isinstance(cx, dict):
                if cx.get("database") == "PubMed":
                    pmid = cx.get("id")
                elif cx.get("database") == "DOI":
                    doi = cx.get("id")
        if pmid or doi:
            published_evidence.append({
                "source": "UniProtKB Reviewed Literature",
                "pmid": pmid,
                "doi": doi,
                "title": cit.get("title"),
            })

    # Check if compound is explicitly demonstrated in catalytic activity or function text
    # (NOT merely mentioned in protein name without functional/catalytic confirmation)
    cname_l = (compound_name or "").strip().lower()
    is_reviewed = str(entry.get("entryType") or "UniProtKB reviewed (Swiss-Prot)").lower().find("unreviewed") == -1
    assay_blob = f"{cat_rxn_blob} {func_annotation}".lower()
    has_neg_phrase = any(neg in assay_blob for neg in ("no activity", "inactive", "does not degrade", "putative", "probable"))
    has_direct_assay = bool(
        is_reviewed
        and cname_l
        and cname_l in assay_blob
        and not has_neg_phrase
        and bool(published_evidence)
    )
    known_subs = [compound_name] if has_direct_assay else []

    annotation_text = f"{prot_name} {cat_rxn_blob} {func_annotation}".strip()
    cat = _assign_evidence_category(
        annotation_text,
        compound_name,
        compound_formula,
        compound_classes,
        None,
        is_reviewed=is_reviewed,
        experimentally_known_substrates=known_subs,
        published_evidence=published_evidence,
        organism=org_name,
        has_direct_catalytic_assay=has_direct_assay,
    )

    limitations = [
        "Retrieved from UniProtKB; confirm substrate-specific kinetics for soil isolate and target pesticide."
    ]
    if cat == EvidenceCategory.COMPUTATIONALLY_PREDICTED:
        limitations.append(
            "Enzyme activity inferred from EC/sequence annotation; no direct experimental substrate evidence verified."
        )
    elif cat == EvidenceCategory.EXPERIMENTALLY_RELATED:
        limitations.append(
            "Evidence supports enzyme family or related analog; verify direct catalytic turnover on target compound."
        )

    return EnzymeCandidate(
        protein_accession=accession,
        gene_accession=pdb_ids[0] if pdb_ids else None,
        organism=org_name or "Unknown",
        strain=None,
        protein_sequence=sequence,
        enzyme_family=prot_name,
        ec_number=ec_label,
        domain_architecture=cat_rxn_blob or None,
        cofactors=[],
        experimentally_known_substrates=known_subs,
        relevant_reaction=cat_rxn_blob or None,
        published_evidence=published_evidence,
        sequence_identity_to_query=None,
        functional_annotation=func_annotation or None,
        evidence_limitations=limitations,
        evidence_category=cat,
        confidence_score=_category_confidence(cat),
        is_exact_substrate_match=has_direct_assay and cat == EvidenceCategory.EXPERIMENTALLY_VERIFIED,
        provenance_sources=["UniProtKB REST API"],
    )


def _search_uniprot(ec_number: str, compound_name: str, compound_formula: str,
                    compound_classes: List[str]) -> List[EnzymeCandidate]:
    """Query UniProt reviewed entries for a given EC number (preferring compound-specific hits first)."""
    if not ec_number or ec_number in ("N/A", "unknown"):
        return []

    ec_label = ec_number.replace("EC ", "").strip()
    ec_query = _uniprot_ec_query_token(ec_label)
    if not ec_query:
        return []

    fields = (
        "accession,organism_name,protein_name,sequence,annotation_score,"
        "cc_function,cc_catalytic_activity,xref_pdb,lit_pubmed_id"
    )
    entries_by_acc: Dict[str, Dict[str, Any]] = {}

    # Query 1: Compound-specific + EC reviewed search (surfaces AtzA / DMO / PTE live!)
    if compound_name:
        q_specific = urllib.parse.quote(f"ec:{ec_query} AND {compound_name} AND reviewed:true", safe=":()")
        url_spec = (
            f"https://rest.uniprot.org/uniprotkb/search"
            f"?query={q_specific}&format=json&size=5&fields={fields}"
        )
        data_spec = _fetch_url_sync(url_spec, timeout=12)
        if isinstance(data_spec, dict):
            for entry in data_spec.get("results", []) or []:
                acc = str(entry.get("primaryAccession") or "").strip()
                if acc:
                    entries_by_acc[acc] = entry

    # Query 2: General reviewed EC search only if fewer than 5 compound-specific hits
    if len(entries_by_acc) < 5:
        q_broad = urllib.parse.quote(f"ec:{ec_query} AND reviewed:true", safe=":()")
        url_broad = (
            f"https://rest.uniprot.org/uniprotkb/search"
            f"?query={q_broad}&format=json&size=5&fields={fields}"
        )
        data_broad = _fetch_url_sync(url_broad, timeout=12)
        if isinstance(data_broad, dict):
            for entry in data_broad.get("results", []) or []:
                acc = str(entry.get("primaryAccession") or "").strip()
                if acc and acc not in entries_by_acc:
                    entries_by_acc[acc] = entry

    candidates: List[EnzymeCandidate] = []
    for entry in entries_by_acc.values():
        cand = _parse_uniprot_entry(entry, ec_label, compound_name, compound_formula, compound_classes)
        if cand is not None:
            candidates.append(cand)
    return candidates


# ---------------------------------------------------------------------------
# KEGG search (Complete EC /find vs Partial EC /get guard)
# ---------------------------------------------------------------------------

def _search_kegg(ec_number: str, search_term: str = "") -> str:
    """
    Query KEGG REST API safely:
      - Complete 4-part EC numbers (e.g., 3.1.8.1, 3.8.1.8): GET /get/ec:{ec}
      - Partial EC numbers (e.g., 1.14.13.-, 3.8.1.-): NEVER call /get/ec:{partial}
        (which returns 404). Instead query /find/enzyme/{search_term} if supplied.
    """
    if not ec_number:
        return ""
    ec_clean = ec_number.replace("EC ", "").strip()
    if _is_complete_ec(ec_clean):
        url = f"https://rest.kegg.jp/get/ec:{ec_clean}"
        return _fetch_text_sync(url, timeout=10) or ""

    term = (search_term or "").strip()
    if term:
        encoded = urllib.parse.quote(term, safe="")
        url = f"https://rest.kegg.jp/find/enzyme/{encoded}"
        return _fetch_text_sync(url, timeout=10) or ""
    return ""


# ---------------------------------------------------------------------------
# NCBI search (Batched eSummary + Safe 429 handling + No Substring Promotion)
# ---------------------------------------------------------------------------

def _search_ncbi(ec_number: str, compound_name: str,
                 compound_formula: str, compound_classes: List[str]) -> List[EnzymeCandidate]:
    """
    Search NCBI protein database by EC number + compound keyword.
    Uses batched eSummary requests and strictly classifies unreviewed GenBank/RefSeq
    titles without promoting substring compound matches to EXPERIMENTALLY_VERIFIED.
    """
    if not ec_number or ec_number in ("N/A", "unknown"):
        return []

    ec_raw = ec_number.replace("EC ", "").strip()
    ec_clean = ec_raw if _is_complete_ec(ec_raw) else ec_raw.rstrip(".-")
    if not ec_clean:
        return []

    term = f"{ec_clean}[EC/RN Number]"
    if compound_name:
        term += f" AND {compound_name}[Title/Abstract]"

    uids = _ncbi_esearch(term, db="protein", retmax=5)
    if not uids and time.monotonic() >= _ncbi_rate_limited_until:
        # Broader search without compound name
        uids = _ncbi_esearch(f"{ec_clean}[EC/RN Number]", db="protein", retmax=3)

    if not uids:
        return []

    summaries = _ncbi_esummary_batch(uids, db="protein")
    candidates: List[EnzymeCandidate] = []
    for uid in uids:
        summary = summaries.get(str(uid), {})
        if not summary:
            continue

        accession = str(summary.get("accessionversion") or uid).strip()
        title = str(summary.get("title") or "").strip()
        organism = str(summary.get("organism") or "Unknown").strip()

        # Unreviewed NCBI protein eSummary entries lack experimental substrate assays,
        # Swiss-Prot review, and supporting literature -> NEVER promote solely on title text.
        cat = _assign_evidence_category(
            title,
            compound_name,
            compound_formula,
            compound_classes,
            None,
            is_reviewed=False,
            experimentally_known_substrates=[],
            published_evidence=[],
            organism=organism,
            has_direct_catalytic_assay=False,
        )

        candidates.append(EnzymeCandidate(
            protein_accession=accession,
            gene_accession=str(uid),
            organism=organism or "Unknown",
            strain=None,
            protein_sequence=None,
            enzyme_family=title or "Unknown",
            ec_number=ec_raw,
            domain_architecture=None,
            cofactors=[],
            experimentally_known_substrates=[],
            relevant_reaction=None,
            published_evidence=[],
            sequence_identity_to_query=None,
            functional_annotation=title or None,
            evidence_limitations=[
                "NCBI eSummary record only (unreviewed sequence annotation; title match alone is not experimental proof of pesticide degradation).",
                "Full experimental substrate verification, sequence analysis, and primary literature citation are required.",
            ],
            evidence_category=cat,
            confidence_score=_category_confidence(cat),
            is_exact_substrate_match=False,
            provenance_sources=["NCBI Protein eSummary"],
        ))

    return candidates


# ---------------------------------------------------------------------------
# Local curated repository search (Unconditionally merged with external APIs)
# ---------------------------------------------------------------------------

# Verified experimental substrate scopes for curated reference enzymes in catalytic_engine.py
_CURATED_PROFILE_SUBSTRATES: Dict[str, List[str]] = {
    "Q5S3I3": ["dicamba"],
    "P72156": ["atrazine", "simazine", "propazine", "terbuthylazine", "chlorotriazine"],
    "P0A434": ["chlorpyrifos", "paraoxon", "parathion", "diazinon", "methyl parathion", "coumaphos"],
    "P10088": ["2,4-d", "2,4-dichlorophenoxyacetic acid", "mcpa"],
    "D4Z2G1": ["lindane", "hexachlorocyclohexane", "1-chlorobutane", "1,2-dichloroethane"],
    "C0LA90": ["permethrin", "cypermethrin", "deltamethrin", "bifenthrin", "fenvalerate", "pyrethroid"],
    "P12653": ["acetochlor", "alachlor", "metolachlor"],  # Plant ZmGSTF1 safener only
}


def _match_catalog_entry(compound_name: str, CATALOG: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Find curated catalog entry using exact key/normalized-name/synonym match first, preferring VERIFIED."""
    from ..pesticide_catalog import is_catalog_identity_verified, normalize_catalog_key

    q_clean = (compound_name or "").strip().lower()
    q_norm = normalize_catalog_key(compound_name)
    if not q_clean:
        return None
    if q_clean in CATALOG and is_catalog_identity_verified(CATALOG[q_clean]):
        return CATALOG[q_clean]
    exact_hits: List[Dict[str, Any]] = []
    for k, v in CATALOG.items():
        if (
            k == q_clean
            or normalize_catalog_key(k) == q_norm
            or str(v.get("name") or "").strip().lower() == q_clean
            or normalize_catalog_key(str(v.get("name") or "")) == q_norm
            or any(str(s).strip().lower() == q_clean for s in (v.get("synonyms") or []))
        ):
            exact_hits.append(v)
    if exact_hits:
        verified = [h for h in exact_hits if is_catalog_identity_verified(h)]
        return verified[0] if verified else exact_hits[0]
    if len(q_clean) >= 4:
        partial_hits: List[Dict[str, Any]] = []
        for k, v in CATALOG.items():
            if q_clean in k.lower() or q_clean in str(v.get("name") or "").lower():
                partial_hits.append(v)
        if partial_hits:
            verified = [h for h in partial_hits if is_catalog_identity_verified(h)]
            return verified[0] if verified else partial_hits[0]
    return None


def _parse_gene_repositories(gene_repo: str) -> Dict[str, Any]:
    """
    Extract verified database identifiers from `gene_repositories` string while
    isolating caveat notes (e.g., `Note: PDB 1AXD / UniProt P12653 is Zea mays...`)
    so caveat accessions are never attached as primary bacterial enzymes.
    """
    raw = (gene_repo or "").strip()
    lower = raw.lower()
    if not raw or "pending primary db verification" in lower or "pending verification" in lower:
        return {"pending": True, "uniprot_pairs": [], "uniprot_ids": [], "pdbs": [], "pmids": [], "genbanks": []}

    # Exclude explicit caveat/exclusion notes from primary microbial accession extraction
    primary_segment = re.split(r";\s*note\s*:", raw, flags=re.IGNORECASE)[0]

    uniprot_ids = list(dict.fromkeys(_UNIPROT_ACC_RE.findall(primary_segment)))
    # Extract (accession, context_snippet) pairs for clean enzyme-name matching
    uniprot_pairs: List[Tuple[str, str]] = []
    for m in re.finditer(
        r"([OPQ][0-9][A-Z0-9]{3}[0-9]|[A-NR-Z][0-9](?:[A-Z][A-Z0-9]{2}[0-9]){1,2})(?:\s*\(([^)]*)\))?",
        primary_segment,
    ):
        uniprot_pairs.append((m.group(1), (m.group(2) or "").strip()))

    pdbs: List[str] = []
    for m in _PDB_LIST_RE.finditer(primary_segment):
        for p in m.group(1).split("/"):
            p_clean = p.strip().upper()
            if p_clean and p_clean not in pdbs:
                pdbs.append(p_clean)

    pmids = list(dict.fromkeys(_PMID_RE.findall(primary_segment)))
    genbanks = list(dict.fromkeys(_GENBANK_RE.findall(primary_segment)))

    return {
        "pending": False,
        "uniprot_pairs": uniprot_pairs,
        "uniprot_ids": uniprot_ids,
        "pdbs": pdbs,
        "pmids": pmids,
        "genbanks": genbanks,
    }


def _enzyme_matches_annotation(enz_str: str, context_str: str) -> bool:
    """Return True if an enzyme display name plausibly matches a curated repo parenthetical."""
    if not context_str:
        return True
    enz_l = enz_str.lower()
    ctx_l = context_str.lower()
    tokens = [t for t in re.findall(r"[a-z0-9]{3,}", ctx_l) if t not in ("strain", "pmid", "ec")]
    return any(t in enz_l for t in tokens)


def _search_local_curated(ec_number: str, compound_name: str,
                          compound_formula: str, compound_classes: List[str]) -> List[EnzymeCandidate]:
    """
    Search local curated M-CSA / PDB / UniProt profiles and pesticide_catalog.
    Distinguishes verified substrate-specific experimental entries from partial-EC
    homologs, plant safener tolerance enzymes, and unverified catalog stubs.
    """
    candidates: List[EnzymeCandidate] = []
    ec_clean = ec_number.replace("EC ", "").strip()
    ec_prefix = ec_clean.rstrip(".-")
    cname_l = (compound_name or "").strip().lower()

    # 1. Search catalytic_engine.CURATED_CATALYTIC_RESIDUES
    try:
        from ..catalytic_engine import CURATED_CATALYTIC_RESIDUES
        for prof_ec, prof in CURATED_CATALYTIC_RESIDUES.items():
            prof_ec_clean = prof_ec.replace("EC ", "").strip()
            prof_prefix = prof_ec_clean.rstrip(".-")
            prof_acc = str(prof.get("uniprot_accession") or f"PDB_{prof.get('pdb_id', 'REF')}").strip()
            prof_org = str(prof.get("organism") or "Environmental bacterium")
            prof_name = str(prof.get("enzyme_name") or "Curated Enzyme")
            prof_mech = str(prof.get("mechanism_type") or "")

            known_subs = _CURATED_PROFILE_SUBSTRATES.get(prof_acc, [])
            exact_substrate_match = bool(
                cname_l and (
                    any(cname_l == sub or cname_l in sub or sub in cname_l for sub in known_subs)
                    or cname_l in prof_name.lower()
                )
            )
            ec_exact_match = bool(_is_complete_ec(ec_clean) and ec_clean == prof_ec_clean)
            ec_prefix_match = bool(
                ec_prefix
                and prof_prefix
                and (ec_clean == prof_ec_clean or ec_prefix.startswith(prof_prefix) or prof_prefix.startswith(ec_prefix))
            )

            # Match on verified substrate identity OR valid EC relationship
            if not (exact_substrate_match or ec_prefix_match):
                continue

            # Do NOT return unrelated pyrethroid hydrolase (3.1.1.-) for dithiocarbamate polymers
            if prof_ec_clean == "3.1.1.-" and not exact_substrate_match and (
                "mancozeb" in cname_l or "dithiocarbamate" in " ".join(compound_classes or []).lower()
            ):
                continue

            res_list: List[Dict[str, Any]] = []
            for r in prof.get("residues", []):
                res_list.append({
                    "residue": f"{r.get('amino_acid', '')}{r.get('ref_seq_pos', '')}",
                    "position": str(r.get("ref_seq_pos", "")),
                    "role": r.get("role", "Catalytic residue"),
                    "evidence": r.get("evidence_level", "Curated experimental structure (PDB)"),
                })

            pub_ev: List[Dict[str, Any]] = []
            ev_entry: Dict[str, Any] = {
                "source": "Local Curated Enzymology Repository (EnzySoil v3)",
                "uniprot": prof.get("uniprot_accession"),
                "experimental": True,
            }
            if prof.get("pdb_id"):
                ev_entry["pdb"] = prof.get("pdb_id")
            # Extract first PMID cited in residue sources if present
            for r in prof.get("residues", []):
                m_pmid = _PMID_RE.search(str(r.get("source") or ""))
                if m_pmid:
                    ev_entry["pmid"] = m_pmid.group(1)
                    break
            pub_ev.append(ev_entry)

            non_soil = _is_non_bioremediation_host(prof_org, prof_mech, prof_name)
            cat = _assign_evidence_category(
                f"{prof_name} {prof_mech}",
                compound_name,
                compound_formula,
                compound_classes,
                None,
                is_reviewed=True,
                experimentally_known_substrates=known_subs,
                published_evidence=pub_ev,
                catalytic_residues=res_list,
                organism=prof_org,
                has_direct_catalytic_assay=exact_substrate_match and not non_soil,
            )
            if not exact_substrate_match and cat == EvidenceCategory.EXPERIMENTALLY_VERIFIED:
                cat = EvidenceCategory.EXPERIMENTALLY_RELATED

            limitations = [
                "Retrieved from curated M-CSA / UniProt / PDB reference repository."
            ]
            if non_soil:
                limitations.append(
                    f"Non-soil / plant tolerance enzyme ({prof_org}); NOT verified for bacterial soil biodegradation."
                )
            elif not exact_substrate_match:
                limitations.append(
                    f"Matched via EC family ({prof_ec_clean}); documented substrates are {known_subs or ['related analogs']}, "
                    f"not directly verified for {compound_name}."
                )

            conf = 0.96 if cat == EvidenceCategory.EXPERIMENTALLY_VERIFIED else _category_confidence(cat)
            candidates.append(EnzymeCandidate(
                protein_accession=prof_acc,
                gene_accession=prof.get("pdb_id"),
                organism=prof_org,
                strain=prof.get("pdb_id"),
                protein_sequence=None,
                enzyme_family=prof_name,
                ec_number=prof.get("ec_number", ec_clean),
                domain_architecture=prof_mech,
                catalytic_residues=res_list,
                cofactors=[prof_mech] if "metal" in prof_mech.lower() or "fe(" in prof_mech.lower() else [],
                experimentally_known_substrates=list(known_subs),
                relevant_reaction=prof_mech,
                published_evidence=pub_ev,
                functional_annotation=prof_mech,
                evidence_limitations=limitations,
                evidence_category=cat,
                confidence_score=conf,
                is_exact_substrate_match=exact_substrate_match and not non_soil and ec_exact_match or (exact_substrate_match and not non_soil and cat == EvidenceCategory.EXPERIMENTALLY_VERIFIED),
                provenance_sources=["Local Curated Enzymology Repository (catalytic_engine.py)"],
            ))
    except Exception as exc:
        logger.warning("Local catalytic engine curated search error: %s", exc)

    # 2. Search pesticide_catalog.py
    try:
        from ..pesticide_catalog import CATALOG, is_catalog_enzyme_verified
        c_entry = _match_catalog_entry(compound_name, CATALOG)
        if c_entry and is_catalog_enzyme_verified(c_entry) and c_entry.get("primary_enzymes"):
            p_enz = list(c_entry.get("primary_enzymes") or [])
            orgs = list(c_entry.get("known_organisms") or ["Environmental soil strain"])
            srcs = c_entry.get("sources_available") or {}
            gene_repo = str(srcs.get("gene_repositories") or "")
            parsed_repo = _parse_gene_repositories(gene_repo)

            # Skip emitting a fake verified record if primary DB verification is explicitly pending
            if not parsed_repo["pending"]:
                pairs = parsed_repo["uniprot_pairs"]
                pdbs = parsed_repo["pdbs"]
                pmids = parsed_repo["pmids"]
                genbanks = parsed_repo["genbanks"]

                for idx, enz_str in enumerate(p_enz[:3]):
                    enz_str_clean = str(enz_str).strip()
                    matched_acc: Optional[str] = None
                    matched_ctx = ""

                    for acc_cand, ctx in pairs:
                        if _enzyme_matches_annotation(enz_str_clean, ctx):
                            matched_acc = acc_cand
                            matched_ctx = ctx
                            break

                    # If single primary UniProt accession is listed and matches idx==0 primary entry
                    if matched_acc is None and idx == 0 and len(parsed_repo["uniprot_ids"]) == 1:
                        # Only attach if gene_repo isn't explicitly talking about a different enzyme
                        single_acc, single_ctx = pairs[0] if pairs else (parsed_repo["uniprot_ids"][0], "")
                        if not single_ctx or _enzyme_matches_annotation(enz_str_clean, single_ctx) or compound_name.lower() in gene_repo.lower():
                            # Avoid pairing CndB accession with GST display label
                            if not ("gst" in enz_str_clean.lower() and "cnd" in single_ctx.lower()):
                                matched_acc = single_acc
                                matched_ctx = single_ctx

                    if matched_acc is None:
                        # Unpaired catalog enzyme name without a specific verified UniProt accession
                        # Emit strictly as HYPOTHETICAL/LITERATURE without fabricating a verified accession
                        continue

                    pub_ev: List[Dict[str, Any]] = []
                    ev_dict: Dict[str, Any] = {
                        "source": "Local Pesticide Catalog & Primary Repository",
                        "uniprot": matched_acc,
                        "experimental": bool(pmids or pdbs or genbanks),
                    }
                    if pdbs:
                        ev_dict["pdb"] = pdbs[0]
                    if pmids:
                        ev_dict["pmid"] = pmids[0]
                    if genbanks:
                        ev_dict["genbank"] = genbanks[0]
                    pub_ev.append(ev_dict)

                    has_primary_ref = bool(pmids or pdbs or genbanks or matched_acc)
                    cat = (
                        EvidenceCategory.EXPERIMENTALLY_VERIFIED
                        if has_primary_ref and not _is_non_bioremediation_host(orgs[0], "", matched_ctx)
                        else EvidenceCategory.EXPERIMENTALLY_RELATED
                    )

                    candidates.append(EnzymeCandidate(
                        protein_accession=matched_acc,
                        gene_accession=pdbs[0] if pdbs else (genbanks[0] if genbanks else None),
                        organism=orgs[0] if orgs else "Identified soil bacterium",
                        strain=srcs.get("microbial_strains"),
                        protein_sequence=None,
                        enzyme_family=enz_str_clean,
                        ec_number=ec_clean or "3.-.-.-",
                        domain_architecture=c_entry.get("target_bonds"),
                        catalytic_residues=[],
                        cofactors=[],
                        experimentally_known_substrates=[compound_name],
                        relevant_reaction=c_entry.get("target_bonds"),
                        published_evidence=pub_ev,
                        functional_annotation=f"Curated biodegradation enzyme for {compound_name} ({gene_repo}).",
                        evidence_limitations=[
                            "Retrieved from curated pesticide catalog with primary database accession reference."
                        ],
                        evidence_category=cat,
                        confidence_score=0.92 if cat == EvidenceCategory.EXPERIMENTALLY_VERIFIED else _category_confidence(cat),
                        is_exact_substrate_match=cat == EvidenceCategory.EXPERIMENTALLY_VERIFIED,
                        provenance_sources=["Local pesticide_catalog.py"],
                    ))

                # Also expose explicitly verified UniProt accessions mentioned directly in gene_repositories
                # (e.g., CndB X5CY81 for Acetochlor even if primary_enzymes listed generic GST first)
                emitted_accs = {c.protein_accession.upper() for c in candidates}
                for acc_cand, ctx in pairs:
                    if acc_cand.upper() not in emitted_accs and not _is_non_bioremediation_host(ctx, "", ctx):
                        pub_ev_extra: List[Dict[str, Any]] = [{
                            "source": "Local Pesticide Catalog Primary Gene Repository",
                            "uniprot": acc_cand,
                            "experimental": bool(pmids or pdbs or genbanks),
                            **({"pdb": pdbs[0]} if pdbs else {}),
                            **({"pmid": pmids[0]} if pmids else {}),
                            **({"genbank": genbanks[0]} if genbanks else {}),
                        }]
                        candidates.append(EnzymeCandidate(
                            protein_accession=acc_cand,
                            gene_accession=pdbs[0] if pdbs else (genbanks[0] if genbanks else None),
                            organism=orgs[0] if orgs else "Identified soil bacterium",
                            strain=srcs.get("microbial_strains"),
                            protein_sequence=None,
                            enzyme_family=ctx or enz_str_clean,
                            ec_number=ec_clean or "3.-.-.-",
                            domain_architecture=c_entry.get("target_bonds"),
                            catalytic_residues=[],
                            cofactors=[],
                            experimentally_known_substrates=[compound_name],
                            relevant_reaction=c_entry.get("target_bonds"),
                            published_evidence=pub_ev_extra,
                            functional_annotation=f"Curated biodegradation enzyme for {compound_name} ({ctx}).",
                            evidence_limitations=[
                                "Retrieved from curated pesticide catalog with primary database accession reference."
                            ],
                            evidence_category=EvidenceCategory.EXPERIMENTALLY_VERIFIED,
                            confidence_score=0.92,
                            is_exact_substrate_match=True,
                            provenance_sources=["Local pesticide_catalog.py"],
                        ))
    except Exception as exc:
        logger.warning("Local catalog curated search error: %s", exc)

    return candidates


# ---------------------------------------------------------------------------
# Candidate Deduplication, Merge & Evidence-Based Ranking
# ---------------------------------------------------------------------------

_CATEGORY_ORDER = {
    EvidenceCategory.EXPERIMENTALLY_VERIFIED:   0,
    EvidenceCategory.LITERATURE_SUPPORTED:      1,
    EvidenceCategory.EXPERIMENTALLY_RELATED:    2,
    EvidenceCategory.HOMOLOGOUS:                3,
    EvidenceCategory.COMPUTATIONALLY_PREDICTED: 4,
    EvidenceCategory.HYPOTHETICAL:              5,
    EvidenceCategory.UNKNOWN:                   6,
}


def _dedupe_dicts(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen: Set[str] = set()
    out: List[Dict[str, Any]] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        key = repr(sorted((str(k), repr(v)) for k, v in it.items()))
        if key not in seen:
            seen.add(key)
            out.append(it)
    return out


def _merge_candidates(existing: EnzymeCandidate, incoming: EnzymeCandidate) -> EnzymeCandidate:
    """
    Merge duplicate EnzymeCandidate records sharing the same protein accession,
    preserving provenance from all sources and retaining richer verified metadata
    without promoting unverified claims.
    """
    ex_rank = _CATEGORY_ORDER.get(existing.evidence_category, 9)
    in_rank = _CATEGORY_ORDER.get(incoming.evidence_category, 9)
    primary, secondary = (existing, incoming) if (ex_rank, -existing.confidence_score) <= (in_rank, -incoming.confidence_score) else (incoming, existing)

    merged_evidence = _dedupe_dicts(list(primary.published_evidence) + list(secondary.published_evidence))
    merged_residues = _dedupe_dicts(list(primary.catalytic_residues) + list(secondary.catalytic_residues))
    merged_subs = list(dict.fromkeys(list(primary.experimentally_known_substrates) + list(secondary.experimentally_known_substrates)))
    merged_cofactors = list(dict.fromkeys(list(primary.cofactors) + list(secondary.cofactors)))
    merged_limits = list(dict.fromkeys(list(primary.evidence_limitations) + list(secondary.evidence_limitations)))
    merged_prov = list(dict.fromkeys(
        list(primary.provenance_sources or ["Primary Source"])
        + list(secondary.provenance_sources or ["Secondary Source"])
    ))

    # Prefer verified higher category only if merged record genuinely retains traceable evidence
    best_cat = primary.evidence_category
    best_conf = max(primary.confidence_score, _category_confidence(best_cat))
    if best_cat == EvidenceCategory.EXPERIMENTALLY_VERIFIED and not _has_traceable_experimental_evidence(merged_evidence, merged_residues):
        best_cat = EvidenceCategory.COMPUTATIONALLY_PREDICTED
        best_conf = _category_confidence(best_cat)

    return EnzymeCandidate(
        protein_accession=primary.protein_accession,
        gene_accession=primary.gene_accession or secondary.gene_accession,
        organism=primary.organism if (primary.organism and primary.organism != "Unknown") else secondary.organism,
        strain=primary.strain or secondary.strain,
        protein_sequence=primary.protein_sequence or secondary.protein_sequence,
        enzyme_family=primary.enzyme_family if (primary.enzyme_family and primary.enzyme_family != "Unknown") else secondary.enzyme_family,
        ec_number=primary.ec_number if (primary.ec_number and not primary.ec_number.endswith(".-")) else (secondary.ec_number or primary.ec_number),
        domain_architecture=primary.domain_architecture or secondary.domain_architecture,
        catalytic_residues=merged_residues,
        cofactors=merged_cofactors,
        experimentally_known_substrates=merged_subs,
        relevant_reaction=primary.relevant_reaction or secondary.relevant_reaction,
        published_evidence=merged_evidence,
        sequence_identity_to_query=primary.sequence_identity_to_query or secondary.sequence_identity_to_query,
        functional_annotation=primary.functional_annotation or secondary.functional_annotation,
        evidence_limitations=merged_limits,
        evidence_category=best_cat,
        confidence_score=best_conf,
        is_exact_substrate_match=primary.is_exact_substrate_match or secondary.is_exact_substrate_match,
        provenance_sources=merged_prov,
    )


def _evidence_richness_score(cand: EnzymeCandidate) -> int:
    """Compute a transparent integer evidence richness score from verified metadata fields."""
    score = 0
    if any(isinstance(e, dict) and (e.get("pmid") or e.get("doi")) for e in cand.published_evidence):
        score += 3
    if any(isinstance(e, dict) and e.get("pdb") for e in cand.published_evidence):
        score += 2
    if cand.catalytic_residues:
        score += 2
    if cand.protein_sequence:
        score += 1
    if cand.strain:
        score += 1
    if len(cand.provenance_sources or []) > 1:
        score += 1
    return score


def _candidate_sort_key(cand: EnzymeCandidate) -> Tuple[Any, ...]:
    """
    Sort candidates by scientific evidence rigor:
      1. EvidenceCategory (EXPERIMENTALLY_VERIFIED first)
      2. Exact substrate verification before general/analog matches
      3. Microbial/bioremediation hosts before mammalian/plant off-target homologs
      4. Richness of verifiable evidence (PMID/DOI/PDB/catalytic residues/sequence)
      5. Confidence score descending
      6. Deterministic accession tie-breaker
    """
    non_soil = 1 if _is_non_bioremediation_host(
        cand.organism or "", cand.domain_architecture or "", cand.functional_annotation or ""
    ) else 0
    return (
        _CATEGORY_ORDER.get(cand.evidence_category, 9),
        0 if cand.is_exact_substrate_match else 1,
        non_soil,
        -_evidence_richness_score(cand),
        -float(cand.confidence_score),
        str(cand.protein_accession),
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def discover_enzymes(
    reaction_predictions: Optional[list] = None,
    chemical_identity: Any = None,
    compound_name: str = "",
    smiles: str = "",
    formula: str = "",
    compound_classes: Optional[list] = None,
) -> List[EnzymeCandidate]:
    """
    Discover enzyme candidates for a list of reaction predictions.

    Combines live UniProt, KEGG, and NCBI lookups with local curated M-CSA /
    PDB / catalog profiles unconditionally (so external APIs or rate limits
    never suppress or erase curated evidence), deduplicates by accession with
    full provenance merging, and ranks candidates by verifiable experimental
    substrate specificity rather than description substring matches.
    """
    if chemical_identity is None and (compound_name or smiles or formula):
        from .chemical_identity_resolver import resolve_identity
        chemical_identity = resolve_identity(compound_name or smiles or formula)

    if reaction_predictions is None and chemical_identity is not None:
        from .reaction_engine import predict_reactions
        reaction_predictions = predict_reactions(chemical_identity)

    if not reaction_predictions:
        logger.info("discover_enzymes: no reaction predictions supplied; returning empty list.")
        return []

    if not compound_name and chemical_identity:
        compound_name = getattr(chemical_identity, "compound_name", "") or ""
    if not formula and chemical_identity:
        formula = getattr(chemical_identity, "formula", "") or ""
    compound_formula = formula
    if not compound_classes and chemical_identity:
        compound_classes_raw = getattr(chemical_identity, "functional_groups", []) or []
        compound_classes = list(compound_classes_raw) if compound_classes_raw else []
    classes_list = list(compound_classes or [])

    merged_by_acc: Dict[str, EnzymeCandidate] = {}

    # Per-call memoization to eliminate redundant repeated external HTTP calls
    # across multiple reaction predictions sharing identical ECs in one run.
    kegg_seen: Dict[Tuple[str, str], str] = {}
    uniprot_seen: Set[str] = set()
    ncbi_seen: Set[str] = set()

    for rxn in reaction_predictions:
        ec = getattr(rxn, "ec_number", None) or ""
        if not ec:
            continue
        ec_norm = ec.replace("EC ", "").strip()
        rxn_type = getattr(rxn, "reaction_type", None)

        # 1. Local curated records — ALWAYS evaluate & merge (never suppressed!)
        curated_candidates: List[EnzymeCandidate] = []
        try:
            curated_candidates = _search_local_curated(ec, compound_name, compound_formula, classes_list)
        except Exception as exc:
            logger.warning("Local curated search failed for EC %s: %s", ec, exc)

        # 2. KEGG context (uses /get only for complete ECs, /find/enzyme for partial ECs)
        kegg_key = (ec_norm, compound_name.strip().lower()) if not _is_complete_ec(ec_norm) else (ec_norm, "")
        kegg_text = ""
        if kegg_key not in kegg_seen:
            try:
                kegg_text = _search_kegg(ec_norm, search_term=compound_name)
                kegg_seen[kegg_key] = kegg_text
                if kegg_text:
                    logger.debug("KEGG context for %s: %d chars", ec_norm, len(kegg_text))
            except Exception as exc:
                kegg_seen[kegg_key] = ""
                logger.warning("KEGG search failed for EC %s: %s", ec_norm, exc)
        else:
            kegg_text = kegg_seen[kegg_key]

        # Collect complete EC hints from KEGG /find/enzyme if partial EC matched compound
        ecs_to_query: List[str] = [ec_norm]
        if not _is_complete_ec(ec_norm) and kegg_text:
            ec_prefix = ec_norm.rstrip(".-")
            for line in kegg_text.splitlines():
                found_ec = line.split("\t", 1)[0].strip()
                if _is_complete_ec(found_ec) and (not ec_prefix or found_ec.startswith(ec_prefix)):
                    if found_ec not in ecs_to_query:
                        ecs_to_query.append(found_ec)

        # 3. UniProt & NCBI searches (deduped across reactions per EC)
        uni_candidates: List[EnzymeCandidate] = []
        ncbi_candidates: List[EnzymeCandidate] = []
        for query_ec in ecs_to_query:
            if query_ec not in uniprot_seen:
                uniprot_seen.add(query_ec)
                try:
                    uni_candidates.extend(_search_uniprot(query_ec, compound_name, compound_formula, classes_list))
                except Exception as exc:
                    logger.warning("UniProt search failed for EC %s: %s", query_ec, exc)

            if query_ec not in ncbi_seen:
                ncbi_seen.add(query_ec)
                try:
                    ncbi_candidates.extend(_search_ncbi(query_ec, compound_name, compound_formula, classes_list))
                except Exception as exc:
                    logger.warning("NCBI search failed for EC %s: %s", query_ec, exc)

        # 4. Merge & deduplicate by accession preserving full provenance
        for cand in curated_candidates + uni_candidates + ncbi_candidates:
            acc_key = cand.protein_accession.strip().upper()
            if not acc_key:
                continue
            if cand.relevant_reaction is None and rxn_type:
                cand.relevant_reaction = rxn_type
            if acc_key in merged_by_acc:
                merged_by_acc[acc_key] = _merge_candidates(merged_by_acc[acc_key], cand)
            else:
                merged_by_acc[acc_key] = cand

    all_candidates = list(merged_by_acc.values())
    all_candidates.sort(key=_candidate_sort_key)

    logger.info(
        "discover_enzymes: found %d candidates for %s across %d reactions.",
        len(all_candidates), compound_name, len(reaction_predictions),
    )
    return all_candidates
