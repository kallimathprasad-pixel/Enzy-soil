from fastapi import APIRouter
from pydantic import BaseModel, Field
from typing import Optional
from .quality import validate_sequence

router = APIRouter(prefix="/api/quality", tags=["quality"])

class SequenceCheck(BaseModel):
    sequence: str = Field(min_length=1, max_length=200000)
    molecule_type: str = Field(default="protein", pattern="^(protein|dna|rna)$")
    target_ph: Optional[float] = Field(default=7.0, ge=0.0, le=14.0)

SAMPLE_SEQUENCES = {
    "atzA": {
        "name": "AtzA (Atrazine chlorohydrolase — Pseudomonas sp. strain ADP, UniProt P72156)",
        "molecule_type": "protein",
        "description": "Authentic N-terminal sequence from UniProt P72156 catalyzing initial hydrolytic dechlorination of atrazine.",
        "fasta": ">sp|P72156|ATZA_PSEUD Atrazine chlorohydrolase (N-term 120 aa)\nMQTLSIQHGTLVTMDQYRRVLGDSWVHVQDGRIVALGVHAESVPPPADRVIDARGKVVLPG\nFINAHTHVNQILLRGGPSHGRQFYDWLFNVVYPGQKAMRPEDVAVAVRLYCAEAVRSGI"
    },
    "opdA": {
        "name": "Opd / PTE (Parathion hydrolase — Brevundimonas diminuta, UniProt P0A434)",
        "molecule_type": "protein",
        "description": "Authentic N-terminal sequence from UniProt P0A434 phosphotriesterase hydrolyzing organophosphates.",
        "fasta": ">sp|P0A434|OPH_BREDI Parathion hydrolase (N-term 120 aa)\nMQTRRVVLKSAAAAGTLLGGLAGCASVAGSIGTGDRINTVRGPITISEAGFTLTHEHICGS\nSAGFLRAWPEFFGSRKALAEKAVRGLRRARAAGVRTIVDVSTFDIGRDVSLLAEVSRAA"
    },
    "tfdA": {
        "name": "TfdA (2,4-D Dioxygenase — Cupriavidus pinatubonensis JMP134, UniProt P10088)",
        "molecule_type": "protein",
        "description": "Authentic N-terminal sequence from UniProt P10088 Fe(II)/alpha-ketoglutarate-dependent 2,4-D dioxygenase.",
        "fasta": ">sp|P10088|TFDA_CUPPJ Alpha-ketoglutarate-dependent 2,4-dichlorophenoxyacetate dioxygenase (N-term 120 aa)\nMSVVANPLHPLFAAGVEDIDLREALGSTEVREIERLMDEKSVLVFRGQPLSQDQQIAFARN\nFGPLEGGFIKVNQRPSRFKYAELADISNVSLDGKVAQRDAREVVGNFANQLWHSDSSFQ"
    }
}

@router.post("/sequence")
def check_sequence(payload: SequenceCheck):
    return validate_sequence(
        payload.sequence,
        payload.molecule_type,
        target_ph=payload.target_ph or 7.0
    )

@router.get("/samples")
def get_sample_sequences():
    return SAMPLE_SEQUENCES
