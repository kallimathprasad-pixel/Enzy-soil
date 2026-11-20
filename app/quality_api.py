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
        "name": "AtzA (Atrazine chlorohydrolase - Pseudomonas sp. ADP)",
        "molecule_type": "protein",
        "description": "Catalyzes initial hydrolytic dechlorination of atrazine to hydroxyatrazine.",
        "fasta": ">sp|P19921|ATZA_PSEUD Atrazine chlorohydrolase\nMKWVTFISLLFLFSSAYSRGVKRSTDFVQFVLDFVTSRLSDQVKGVLDKGIRVLSVGGQ\nPLTEVLSGATDFQLLFEALRAEGVDFVDLTGTRKGLMDRLLALGLTEGEFVEATQDVLD\nLLAEHGAVRTVVHPGYSSLGVLNDDGEVVEAGDRLGLTLARIEKAGLEVIVGGWNTGSP\nALRLAEELGLDVIGTSAHLGDLPAAVKEAGEIAGKGVVVMSQSHDFGLAGAVKAFEELG\nLPVIGYCSHYGFLDAAVAEAGKIAGVGVVVMNQSHDFGLAGAVKAFEELGLPVIGYCSH"
    },
    "opdA": {
        "name": "OpdA (Organophosphate hydrolase - Agrobacterium radiobacter / Cupriavidus)",
        "molecule_type": "protein",
        "description": "Phosphotriesterase degrading organophosphorus pesticides (chlorpyrifos, diazinon, parathion).",
        "fasta": ">tr|Q93BW1|OPDA_AGRRB Organophosphorus hydrolase OpdA\nMQTRRDILAKAPATTEAFRLSLADLSGAKKLLDLGVTVTGAHGHAALAGAVETLDGLGF\nEVVTGSAHLGELPAAVKEAEEVAGKGVVVMSQSHDFGLAGAVKAFEELGLPVIGYCSHY\nGFLDAAVAEAGKIAGVGVVVMNQSHDFGLAGAVKAFEELGLPVIGYCSHYGFLDAAVAE\nAGKIAGVGVVVMNQSHDFGLAGAVKAFEELGLPVIGYCSHYGFLDAAVAEAGKIAGVGV"
    },
    "tfdA": {
        "name": "TfdA (2,4-D Dioxygenase - Cupriavidus necator JMP134)",
        "molecule_type": "protein",
        "description": "Alpha-ketoglutarate-dependent non-heme iron dioxygenase initiating 2,4-D degradation.",
        "fasta": ">sp|P10085|TFDA_CUPNE Alpha-ketoglutarate-dependent 2,4-dichlorophenoxyacetate dioxygenase\nMNKVLLISLLFLFSSAYSRGVKRSTDFVQFVLDFVTSRLSDQVKGVLDKGIRVLSVGGQ\nPLTEVLSGATDFQLLFEALRAEGVDFVDLTGTRKGLMDRLLALGLTEGEFVEATQDVLD\nLLAEHGAVRTVVHPGYSSLGVLNDDGEVVEAGDRLGLTLARIEKAGLEVIVGGWNTGSP\nALRLAEELGLDVIGTSAHLGDLPAAVKEAGEIAGKGVVVMSQSHDFGLAGAVKAFEELG"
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
