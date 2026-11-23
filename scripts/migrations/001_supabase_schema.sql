-- ==============================================================================
-- EnzySoil AI — Supabase PostgreSQL Database Migration Script (v3.0)
-- Free-tier compatible schema with Row-Level Security (RLS) & pgvector support
-- ==============================================================================

-- 1. Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
-- Enable vector extension if pgvector is available
DO $$ 
BEGIN 
    CREATE EXTENSION IF NOT EXISTS "vector";
EXCEPTION WHEN OTHERS THEN 
    RAISE NOTICE 'pgvector extension not available on this cluster, skipping...';
END $$;

-- 2. Pesticides & Chemical Structures
CREATE TABLE IF NOT EXISTS pesticides (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    compound_name TEXT NOT NULL UNIQUE,
    molecular_formula TEXT NOT NULL,
    smiles TEXT NOT NULL,
    inchi TEXT,
    inchikey TEXT UNIQUE,
    iupac_name TEXT,
    molecular_weight NUMERIC(10, 4),
    chemical_family TEXT NOT NULL,
    sub_family TEXT,
    mode_of_action TEXT,
    half_life_days NUMERIC(10, 2),
    log_kow NUMERIC(6, 2),
    solubility_mg_l NUMERIC(12, 2),
    regulatory_status TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS scissile_bonds (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    pesticide_id UUID REFERENCES pesticides(id) ON DELETE CASCADE,
    bond_name TEXT NOT NULL,
    atoms TEXT NOT NULL,
    cleavage_type TEXT NOT NULL,
    vulnerability TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 3. Enzymes & Natural Biocatalysts
CREATE TABLE IF NOT EXISTS natural_enzymes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    enzyme_name TEXT NOT NULL,
    organism TEXT NOT NULL,
    taxonomy_domain TEXT DEFAULT 'Bacteria',
    uniprot_accession TEXT,
    pdb_id TEXT,
    ec_number TEXT,
    demonstrated_substrate TEXT NOT NULL,
    is_exact_substrate_match BOOLEAN DEFAULT FALSE,
    reaction_catalyzed TEXT,
    wild_type_sequence TEXT,
    sequence_length INT,
    km_umol NUMERIC(12, 4),
    kcat_s_inv NUMERIC(12, 4),
    experimental_evidence_level TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS catalytic_residues (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    enzyme_id UUID REFERENCES natural_enzymes(id) ON DELETE CASCADE,
    residue TEXT NOT NULL,
    role TEXT NOT NULL,
    is_experimentally_proven BOOLEAN DEFAULT FALSE
);

-- 4. Evidence Records & Provenance Tracking
CREATE TABLE IF NOT EXISTS evidence_records (
    claim_id TEXT PRIMARY KEY,
    claim_type TEXT NOT NULL,
    claim_description TEXT NOT NULL,
    supporting_source TEXT NOT NULL,
    source_url TEXT,
    doi_or_accession TEXT,
    evidence_type TEXT NOT NULL,
    retrieval_date DATE NOT NULL,
    relevant_passage TEXT,
    source_provenance TEXT NOT NULL,
    independent_corroboration_status TEXT DEFAULT 'SINGLE_SOURCE',
    confidence_score NUMERIC(4, 3) NOT NULL,
    challenger_verdict TEXT DEFAULT 'PENDING',
    limitations TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS scientific_sources (
    doi TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    authors TEXT[],
    journal TEXT,
    year INT,
    abstract TEXT,
    is_primary_source BOOLEAN DEFAULT TRUE,
    verified_online BOOLEAN DEFAULT FALSE,
    citation_validity_note TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS rejected_claims (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    claim_id TEXT,
    rejection_reason TEXT NOT NULL,
    challenger_audit_id TEXT NOT NULL,
    timestamp TIMESTAMPTZ DEFAULT NOW()
);

-- 5. Enzyme Engineering & De Novo Designs
CREATE TABLE IF NOT EXISTS engineered_proposals (
    design_id TEXT PRIMARY KEY,
    parent_accession TEXT NOT NULL,
    parent_organism TEXT NOT NULL,
    mutations_proposed TEXT[] NOT NULL,
    structural_rationale TEXT NOT NULL,
    predicted_delta_delta_g NUMERIC(8, 4),
    active_site_volume_change_a3 NUMERIC(8, 2),
    target_soil_ph NUMERIC(4, 2),
    status TEXT DEFAULT 'COMPUTATIONALLY_EVALUATED',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS de_novo_designs (
    design_id TEXT PRIMARY KEY,
    target_transformation TEXT NOT NULL,
    scissile_bond TEXT NOT NULL,
    scaffold_family TEXT NOT NULL,
    protein_sequence TEXT NOT NULL,
    sequence_length INT NOT NULL,
    host_chassis TEXT NOT NULL,
    optimized_dna_sequence TEXT NOT NULL,
    cai_score NUMERIC(4, 3),
    gc_content_pct NUMERIC(5, 2),
    cloning_primers JSONB,
    status TEXT DEFAULT 'DE_NOVO_HYPOTHESIS',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 6. Research Sessions & Challenger Audits
CREATE TABLE IF NOT EXISTS research_sessions (
    task_id TEXT PRIMARY KEY,
    compound_name TEXT NOT NULL,
    pesticide_id UUID REFERENCES pesticides(id) ON DELETE SET NULL,
    confidence_tier TEXT NOT NULL,
    challenger_certification TEXT NOT NULL,
    execution_time_seconds NUMERIC(8, 3),
    full_report_json JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS challenger_audits (
    audit_id TEXT PRIMARY KEY,
    task_id TEXT REFERENCES research_sessions(task_id) ON DELETE CASCADE,
    claims_evaluated_count INT DEFAULT 0,
    claims_approved_count INT DEFAULT 0,
    claims_warned_count INT DEFAULT 0,
    claims_rejected_count INT DEFAULT 0,
    fabricated_citations_detected TEXT[],
    invalid_accessions_detected TEXT[],
    chemical_inconsistencies TEXT[],
    contradictions_detected TEXT[],
    final_certification TEXT NOT NULL,
    certification_notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 7. Row-Level Security (RLS) Configuration
ALTER TABLE pesticides ENABLE ROW LEVEL SECURITY;
ALTER TABLE natural_enzymes ENABLE ROW LEVEL SECURITY;
ALTER TABLE evidence_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE scientific_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE de_novo_designs ENABLE ROW LEVEL SECURITY;
ALTER TABLE research_sessions ENABLE ROW LEVEL SECURITY;

-- Anonymous public read access for catalog & public research
CREATE POLICY "Public read pesticides" ON pesticides FOR SELECT USING (true);
CREATE POLICY "Public read natural_enzymes" ON natural_enzymes FOR SELECT USING (true);
CREATE POLICY "Public read scientific_sources" ON scientific_sources FOR SELECT USING (true);
CREATE POLICY "Public read research_sessions" ON research_sessions FOR SELECT USING (true);

-- Authenticated write policies (Service Role / Backend Agent)
CREATE POLICY "Service write pesticides" ON pesticides FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service write evidence" ON evidence_records FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service write sessions" ON research_sessions FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service write de_novo" ON de_novo_designs FOR ALL USING (auth.role() = 'service_role');
