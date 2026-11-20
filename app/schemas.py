from __future__ import annotations
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Union

class ResearchRequest(BaseModel):
    pesticide: Optional[str] = Field(default=None, max_length=250)
    pesticides: Optional[List[str]] = Field(default=None)
    analysis_mode: str = Field(default="auto", pattern="^(single|cocktail|auto)$")
    soil_type: str = Field(default="unknown", max_length=60)
    ph: float = Field(default=7.0, ge=0, le=14)
    temperature_c: float = Field(default=25.0, ge=-10, le=80)
    moisture_percent: float = Field(default=20.0, ge=0, le=100)
    organic_matter_percent: Optional[float] = Field(default=None, ge=0, le=100)
    concentration: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, max_length=1500)

    @field_validator("soil_type")
    @classmethod
    def strip_soil_type(cls, value: str) -> str:
        return value.strip() if value else "unknown"

    def get_pesticide_list(self) -> List[str]:
        """Normalize pesticide input into a clean list of pesticide names."""
        items: List[str] = []
        if self.pesticides:
            items = [p.strip() for p in self.pesticides if p.strip()]
        elif self.pesticide:
            # Handle comma, semicolon, slash, or 'and' separated pesticides
            raw = self.pesticide.replace(" and ", ",").replace("&", ",").replace(";", ",")
            items = [p.strip() for p in raw.split(",") if p.strip()]
        return items if items else ["Atrazine"]

class EnzymeDesignRequest(BaseModel):
    compound_name: str = Field(min_length=2, max_length=150)
    formula: Optional[str] = Field(default="", max_length=80)
    smiles: Optional[str] = Field(default="", max_length=300)
    iupac: Optional[str] = Field(default="", max_length=300)
    host_organism: Optional[str] = Field(default="Pseudomonas putida", max_length=100)
    promoter: Optional[str] = Field(default="Ptac", max_length=50)
    assembly_method: Optional[str] = Field(default="BioBrick (EcoRI/PstI)", max_length=80)
    target_ph: Optional[float] = Field(default=7.0, ge=0.0, le=14.0)
    target_temperature_c: Optional[float] = Field(default=25.0, ge=-10.0, le=80.0)

class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=180)
    limit: int = Field(default=5, ge=1, le=20)

class SequenceFilterRequest(BaseModel):
    sequence: str = Field(min_length=1, max_length=200000)
    sequence_type: str = Field(default="protein", pattern="^(protein|dna|rna)$")
    min_length: int = Field(default=30, ge=1, le=200000)
    max_ambiguous_percent: float = Field(default=2.0, ge=0, le=100)
