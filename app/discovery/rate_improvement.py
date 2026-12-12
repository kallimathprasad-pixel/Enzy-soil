"""
EnzySoil AI v3 — Scientific Reaction-Rate Improvement Engine (Part 3)

Automatically evaluates ALL 14 kinetic, environmental, formulation, and
protein-engineering factors (A-N) grounded in Michaelis-Menten enzymology:
    v = (Vmax * [S]) / (Km + [S])
    Vmax = kcat * [E]_total
    Catalytic efficiency = kcat / Km

Zero fabricated percentage gains or invented kinetic constants.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from .evidence_models import (
    NaturalEnzyme15FieldCard,
    KineticMeasurement,
    ProvenanceLabel,
    RateFactorRecommendation,
    RateImprovementAnalysis,
)


def _detect_enzyme_traits(card: Optional[NaturalEnzyme15FieldCard], compound_name: str) -> Dict[str, Any]:
    name = (card.enzyme_name if card else "").lower()
    ec = (card.ec_number if card else "").lower()
    cof = " ".join(card.cofactors_and_metal_ions).lower() if card else ""
    products = " ".join(card.products).lower() if card else ""
    c_low = (compound_name or "").lower()

    needs_redox = any(k in name + cof + ec for k in ("nadh", "nadph", "oxygenase", "1.14.", "rieske", "alpha-ketoglutarate", "fad"))
    needs_metal = any(k in cof + ec for k in ("fe(", "zn(", "zn2", "mn(", "metal", "3.1.8", "3.8.1.8", "1.14."))
    inhibitory_product = None
    if "3,6-dcsa" in products or "formaldehyde" in products:
        inhibitory_product = "3,6-DCSA and cytotoxic formaldehyde"
    elif "tcp" in products or "trichloro-2-pyridinol" in products:
        inhibitory_product = "3,5,6-trichloro-2-pyridinol (TCP, antimicrobial phenolic product)"
    elif "2,4-dichlorophenol" in products:
        inhibitory_product = "2,4-dichlorophenol (chlorophenolic intermediate)"
    elif "naphthol" in products:
        inhibitory_product = "1-naphthol (reactive phenolic product)"
    elif "methanethiol" in products:
        inhibitory_product = "methanethiol (thiol nucleophile / metal ligand inhibitor)"

    low_solubility = any(k in c_low for k in ("chlorpyrifos", "aldrin", "ddt", "lindane", "permethrin", "pendimethalin", "endosulfan", "bifenthrin"))
    return {
        "needs_redox": needs_redox,
        "needs_metal": needs_metal,
        "inhibitory_product": inhibitory_product,
        "low_solubility": low_solubility,
        "has_pdb": bool(card and card.pdb_structure),
    }


def analyze_reaction_rate_improvements(
    target_compound: str,
    candidate: Optional[NaturalEnzyme15FieldCard] = None,
    measured_kinetics: Optional[KineticMeasurement] = None,
    soil_env: Optional[Dict[str, Any]] = None,
) -> RateImprovementAnalysis:
    """
    Produces a structured, non-fabricated 14-factor (A through N) analysis of how
    to increase reaction velocity (v) and operational pesticide degradation rate.
    """
    env = soil_env or {}
    soil_ph = env.get("ph", 6.8)
    soil_temp = env.get("temperature_c", 25.0)
    soil_om = env.get("organic_matter_percent", 3.0)
    substrate_conc = env.get("concentration")

    km_obj = measured_kinetics or (candidate.published_kinetic_measurements if candidate else None)
    km_val = km_obj.km_value if km_obj else None
    kcat_val = km_obj.kcat_value if km_obj else None
    has_measured = km_val is not None or kcat_val is not None

    enzyme_label = candidate.enzyme_name if candidate else f"Candidate biocatalyst for {target_compound}"
    traits = _detect_enzyme_traits(candidate, target_compound)

    mm_equations = [
        "v = (Vmax * [S]) / (Km + [S])",
        "Vmax = kcat * [E]_total",
        "First-order diffusion/substrate-limited regime ([S] << Km): v ≈ (kcat / Km) * [E]_total * [S]",
        "Zero-order catalyst-saturated regime ([S] >> Km): v ≈ kcat * [E]_total = Vmax",
    ]

    if km_val is not None and isinstance(substrate_conc, (int, float)):
        regime_note = (
            f"Measured Km = {km_val} {km_obj.km_units}; compare dissolved bioavailable [S] (after soil sorption) against Km. "
            "At typical residual soil concentrations below Km, reaction rate scales jointly with (kcat/Km), [E]_total, and dissolved [S]."
        )
    elif has_measured:
        regime_note = (
            f"Partial experimental kinetic measurements exist for {enzyme_label}; dissolved substrate [S] in soil porewater "
            "must be determined analytically to establish exact [S]/Km saturation ratio."
        )
    else:
        regime_note = (
            f"Measured steady-state Km and kcat values are NOT available in retrieved verified records for {enzyme_label} on {target_compound}. "
            "Qualitative Michaelis-Menten sensitivity levers below identify whether rate limits arise from [E]_total, kcat/Km, cofactor supply, or bioavailability."
        )

    factors: List[RateFactorRecommendation] = [
        RateFactorRecommendation(
            factor_code="A",
            factor_name="Enzyme Concentration ([E]_total) & Active Catalyst Loading",
            biochemical_lever="Increases Vmax linearly (Vmax = kcat * [E]_total) without altering intrinsic Km or kcat.",
            scientific_rationale=(
                "Under both substrate-limited ([S] << Km) and saturated ([S] >> Km) regimes, initial velocity v is directly proportional to active catalyst concentration [E]_total, provided mass transfer and cofactors are non-limiting."
            ),
            supporting_evidence="Fundamental Michaelis-Menten rate law (Briggs-Haldane / steady-state kinetics).",
            expected_benefit="Proportional increase in bulk substrate depletion velocity until cofactor supply, oxygen, or mass transfer becomes rate-limiting.",
            potential_disadvantages="High protein dosing raises production cost; risk of host metabolic burden, inclusion body misfolding, or rapid soil protease turnover if unstabilized.",
            evidence_status="EXPERIMENTALLY_ESTABLISHED",
            provenance_label=ProvenanceLabel.EXPERIMENTAL_EVIDENCE.value,
            suggested_experiment="Measure initial rate v across 4-5 serial dilutions of quantified purified enzyme at fixed [S] to confirm linear v vs [E]_total response.",
        ),
        RateFactorRecommendation(
            factor_code="B",
            factor_name="Substrate Concentration vs Km ([S] / Km Saturation Regime)",
            biochemical_lever="Shifts reaction position along the rectangular hyperbola v = Vmax*[S]/(Km+[S]).",
            scientific_rationale=(
                "When environmental dissolved [S] << Km, most active sites sit unoccupied; rate depends linearly on bioavailable [S] and kcat/Km rather than Vmax alone. Lowering effective Km via pocket affinity engineering or boosting dissolved [S] improves turnover in trace contamination."
            ),
            supporting_evidence="Michaelis-Menten saturation kinetics.",
            expected_benefit="Clarifies whether engineering should prioritize decreasing Km (trace residual cleanup) vs raising kcat (concentrated waste remediation).",
            potential_disadvantages="Exceeding high [S] solubility limits or inducing substrate inhibition can reduce net catalytic velocity.",
            evidence_status="EXPERIMENTALLY_ESTABLISHED",
            provenance_label=ProvenanceLabel.EXPERIMENTAL_EVIDENCE.value,
            suggested_experiment=f"Steady-state initial velocity assay varying [{target_compound}] across 0.1x to 10x estimated Km under buffered co-solvent control.",
        ),
        RateFactorRecommendation(
            factor_code="C",
            factor_name="Temperature & Thermal Stability Balance",
            biochemical_lever="Balances exponential Arrhenius barrier crossing (kcat) against thermal unfolding (Tm / k_inact).",
            scientific_rationale=(
                f"Configured soil temperature ({soil_temp} °C) often sits below typical mesophilic enzyme T_opt (~30–40 °C), reducing kcat, whereas elevated temperatures accelerate irreversible unfolding. Disulfide/salt-bridge stabilization preserves active fraction over multi-day soil runs."
            ),
            supporting_evidence="Eyring/Arrhenius catalysis vs two-state thermal denaturation kinetics.",
            expected_benefit="Higher sustained catalytic turnover across diurnal soil temperature fluctuations.",
            potential_disadvantages="Rigidifying thermostable mutations can sometimes damp conformational loop dynamics and decrease low-temperature kcat.",
            evidence_status="EXPERIMENTALLY_ESTABLISHED",
            provenance_label=ProvenanceLabel.EXPERIMENTAL_EVIDENCE.value,
            suggested_experiment="Differential scanning fluorimetry (DSF Tm) plus Arrhenius activity profiling from 10 °C to 50 °C.",
        ),
        RateFactorRecommendation(
            factor_code="D",
            factor_name="Soil pH & Active-Site Ionizable Residue Protonation",
            biochemical_lever="Maintains active protonation states of general acid/base and metal-coordinating residues (kcat and Km sensitivity).",
            scientific_rationale=(
                f"Target medium pH ({soil_ph}) directly controls protonation equilibria (e.g., His ~6.0-6.5, Asp/Glu ~3.9-4.3 in microenvironment, metal-bound H2O pKa). Soil acidification or high alkalinity deactivates metallo-hydrolases or disrupts triad charge relay."
            ),
            supporting_evidence="Bell-shaped pH-rate profiles observed across microbial hydrolases and oxygenases.",
            expected_benefit="Maintains maximal fraction of enzyme in catalytically competent protonation microstate.",
            potential_disadvantages="Aggressive agricultural lime/acid buffering at field scale is costly and alters soil microbiome diversity.",
            evidence_status="EXPERIMENTALLY_ESTABLISHED",
            provenance_label=ProvenanceLabel.EXPERIMENTAL_EVIDENCE.value,
            suggested_experiment="Measure kcat/Km vs pH across pH 4.5–9.0 in constant-ionic-strength overlapping buffers (MES/HEPES/CHES).",
        ),
        RateFactorRecommendation(
            factor_code="E",
            factor_name="Cofactor, Metal Ion & Electron-Transfer Partner Availability",
            biochemical_lever="Prevents stoichiometric depletion of essential cofactors/redox partners so intrinsic kcat is realized.",
            scientific_rationale=(
                "Rieske oxygenases (e.g., DdmABC, CndABC) and 2OG dioxygenases (TfdA) stall completely if NADH, Fe(II), alpha-ketoglutarate, O2, or reductase/ferredoxin subunits are limiting. Binuclear metallo-hydrolases (PTE/AtzA) lose activity upon metal leaching without trace Zn2+/Fe(II)/Mn2+."
                if (traits["needs_redox"] or traits["needs_metal"])
                else "Ensure trace catalytic cofactors are maintained in active oxidation/coordination states."
            ),
            supporting_evidence="Biochemical reconstitution requirements for metalloenzymes and multi-component oxygenases.",
            expected_benefit="Eliminates silent apo-enzyme fraction or redox-stalled catalytic cycles.",
            potential_disadvantages="Cell-free exogenous NADH addition is economically prohibitive outside whole-cell chassis or cofactor-recycling systems (FDH/GDH).",
            evidence_status="EXPERIMENTALLY_ESTABLISHED",
            provenance_label=ProvenanceLabel.EXPERIMENTAL_EVIDENCE.value,
            suggested_experiment="Assay activity with/without divalent metal supplementation (ZnSO4/FeSO4 + ascorbate) or coupled NADH-regeneration control.",
        ),
        RateFactorRecommendation(
            factor_code="F",
            factor_name="Substrate Aqueous Solubility & Soil Sorption Bioavailability",
            biochemical_lever="Controls dissolved porewater [S] accessible to the active site.",
            scientific_rationale=(
                f"With soil organic matter at {soil_om}%{' and low aqueous pesticide solubility' if traits['low_solubility'] else ''}, hydrophobic partitioning (Koc) sequesters pesticide on soil colloids, keeping aqueous [S]_free << [S]_total and starving even fast enzymes."
            ),
            supporting_evidence="Sorption-desorption mass transfer limitation models in contaminated soil bioremediation.",
            expected_benefit="Increases effective dissolved substrate concentration [S]_free encountered by the catalyst.",
            potential_disadvantages="Synthetic surfactants can denature proteins, inhibit hydrolases, or mobilize pesticide into groundwater leaching plumes.",
            evidence_status="EXPERIMENTALLY_ESTABLISHED",
            provenance_label=ProvenanceLabel.EXPERIMENTAL_EVIDENCE.value,
            suggested_experiment="Compare aqueous buffered degradation rate vs soil-slurry degradation with biocompatible cyclodextrin or biosurfactant (rhamnolipid) controls.",
        ),
        RateFactorRecommendation(
            factor_code="G",
            factor_name="Mass Transfer & Diffusion Limitations",
            biochemical_lever="Reduces external boundary-layer and internal intraparticle diffusion resistance.",
            scientific_rationale=(
                "In low-moisture or clay-rich matrices, substrate diffusion and enzyme dispersion are orders of magnitude slower than intrinsic catalysis, capping the observable macro-rate well below homogenous solution Vmax."
            ),
            supporting_evidence="Damkohler / Thiele modulus reaction-diffusion transport physics.",
            expected_benefit="Aligns bulk slurry/field reaction rate closer to intrinsic enzyme kinetics.",
            potential_disadvantages="Mechanical mixing or high hydraulic irrigation increases operational energy use and soil structural disruption.",
            evidence_status="EXPERIMENTALLY_ESTABLISHED",
            provenance_label=ProvenanceLabel.EXPERIMENTAL_EVIDENCE.value,
            suggested_experiment="Compare initial rate across varied agitation speeds / slurry water-to-solid ratios to identify diffusion plateau.",
        ),
        RateFactorRecommendation(
            factor_code="H",
            factor_name="Product Inhibition & Downstream Metabolite Accumulation",
            biochemical_lever="Prevents competitive active-site product re-binding (Ki_product) or toxic intermediate accumulation.",
            scientific_rationale=(
                f"Accumulation of primary cleavage product ({traits['inhibitory_product'] or 'substituted phenolic / halo-acid / leaving group intermediate'}) can competitively inhibit the enzyme or kill host cells unless coupled to downstream pathway enzymes."
            ),
            supporting_evidence="Single-step hydrolase/oxygenase accumulation kinetics when downstream pathway enzymes are absent.",
            expected_benefit="Sustains initial-rate progress over multi-turnover conversions without stalling at equilibrium or inhibition.",
            potential_disadvantages="Co-expressing multi-enzyme pathways increases plasmid instability and metabolic burden.",
            evidence_status="EXPERIMENTALLY_ESTABLISHED" if traits["inhibitory_product"] else "ENGINEERING_HYPOTHESIS",
            provenance_label=ProvenanceLabel.CURATED_DATABASE_EVIDENCE.value if traits["inhibitory_product"] else ProvenanceLabel.ENGINEERING_HYPOTHESIS.value,
            suggested_experiment="Spike reaction with equimolar purified leaving-group product (0.1–2 mM) to measure Ki inhibition constant.",
        ),
        RateFactorRecommendation(
            factor_code="I",
            factor_name="Competitive Inhibition & Environmental Metal/Humic Chelation",
            biochemical_lever="Preserves free functional active site ([E]_free) and native metal coordination.",
            scientific_rationale=(
                "Humic substances, heavy metals (Cu2+, Hg2+, Cd2+), and co-applied agrochemical mixtures compete at active sites or strip catalytic Fe(II)/Zn(II) or react with cysteines."
            ),
            supporting_evidence="Soil enzymology inactivation studies with humic fractions and metal chelators.",
            expected_benefit="Prevents premature catalytic poisoning under realistic agricultural field chemistry.",
            potential_disadvantages="Adding chelator antagonists or protective buffers may destabilize soil cation balance.",
            evidence_status="EXPERIMENTALLY_ESTABLISHED",
            provenance_label=ProvenanceLabel.EXPERIMENTAL_EVIDENCE.value,
            suggested_experiment="Screen enzyme residual activity in sterile soil extract filtrate vs clean buffer control (IC50 check).",
        ),
        RateFactorRecommendation(
            factor_code="J",
            factor_name="Operational Enzyme Stability & Soil Protease Deactivation",
            biochemical_lever="Extends operational catalyst half-life (t_1/2), maximizing total turnovers per mg enzyme.",
            scientific_rationale=(
                "Free extracellular enzymes in non-sterile soil experience microbial proteolysis, irreversible sorption unfolding on clay surfaces, and oxidative Fe(II)->Fe(III) loss over hours to days."
            ),
            supporting_evidence="Extracellular soil enzyme decay kinetics.",
            expected_benefit="Maintains active [E]_total across realistic pesticide half-life remediation timescales (days).",
            potential_disadvantages="Protease-resistant surface mutagenesis may alter solubility or net surface charge.",
            evidence_status="EXPERIMENTALLY_ESTABLISHED",
            provenance_label=ProvenanceLabel.EXPERIMENTAL_EVIDENCE.value,
            suggested_experiment="Time-course residual activity assay at 0, 4, 24, 72 h in sterile vs non-sterile soil filtrate.",
        ),
        RateFactorRecommendation(
            factor_code="K",
            factor_name="Enzyme Immobilisation & Solid Carrier Formulation",
            biochemical_lever="Increases active catalyst operational lifetime and local substrate partitioning on carrier.",
            scientific_rationale=(
                "Covalent or entrapment immobilisation onto biochar, mesoporous silica, or alginate shields enzymes from proteases and clay unfolding while co-adsorbing hydrophobic pesticides."
            ),
            supporting_evidence="Industrial and environmental biocatalyst immobilisation literature.",
            expected_benefit="Enhances operational stability, storage lifetime, and recovery/reusability.",
            potential_disadvantages="Often lowers apparent initial kcat due to pore diffusion limitations and possible active-site steric occlusion during attachment.",
            evidence_status="ENGINEERING_HYPOTHESIS",
            provenance_label=ProvenanceLabel.ENGINEERING_HYPOTHESIS.value,
            suggested_experiment="Benchmark specific activity (U/mg) and 7-day soil stability of free enzyme vs biochar- or silica-immobilized conjugate.",
        ),
        RateFactorRecommendation(
            factor_code="L",
            factor_name="Rational Protein Engineering (Active-Site & Tunnel Reshaping)",
            biochemical_lever="Targets direct improvement of intrinsic kcat and/or decrease of Km for non-native pesticide steric bulk.",
            scientific_rationale=(
                f"{'Experimental crystal coordinates exist for rational pocket-wall and tunnel design while holding catalytic core rigid.' if traits['has_pdb'] else 'Absence of experimental crystal structure increases structural uncertainty; AlphaFold/homology model must be experimentally corroborated prior to rational design.'}"
            ),
            supporting_evidence="Structure-guided mutagenesis literature in AtzA/PTE/DdmC families.",
            expected_benefit="Can tune substrate selectivity toward bulky substituted agrochemicals without perturbing catalysis.",
            potential_disadvantages="Single pocket mutations frequently introduce stability-activity tradeoffs (lower Tm or soluble expression); epistasis limits prediction accuracy.",
            evidence_status="ENGINEERING_HYPOTHESIS",
            provenance_label=ProvenanceLabel.ENGINEERING_HYPOTHESIS.value,
            suggested_experiment="Site-saturation mutagenesis (NNK/22c-trick) at 2–4 non-catalytic second-shell substrate pocket positions followed by HPLC/LC-MS kcat/Km assay.",
        ),
        RateFactorRecommendation(
            factor_code="M",
            factor_name="Directed Evolution & Whole-Cell Chassis Screening",
            biochemical_lever="Simultaneously optimizes kcat, Km, soluble expression, and soil tolerance without full structural precision.",
            scientific_rationale=(
                "When binding-mode or conformational dynamics governing catalysis are unknown (especially for cofactor-coupled multi-component systems or uncharacterized enzymes), iterative random/targeted library screening outperforms purely rational guesses."
            ),
            supporting_evidence="Directed evolution workflows for PTE, AtzA/TriA, and haloalkane dehalogenases.",
            expected_benefit="Discovers unexpected distal allosteric and stability-enhancing mutations.",
            potential_disadvantages="Requires high-throughput assay (>10^3–10^4 variants/round) linked genuinely to authentic substrate cleavage rather than surrogate chromogenic bias.",
            evidence_status="EXPERIMENTALLY_ESTABLISHED",
            provenance_label=ProvenanceLabel.EXPERIMENTAL_EVIDENCE.value,
            suggested_experiment="Construct ~1,000-clone error-prone/focused library in Pseudomonas putida or E. coli; screen directly using authentic target substrate LC-MS or coupled colorimetric leaving-group readout.",
        ),
        RateFactorRecommendation(
            factor_code="N",
            factor_name="Soil Medium, Redox / Aeration & Whole-Cell Augmentation Tuning",
            biochemical_lever="Optimizes environmental electron donors, dissolved O2, moisture, and microbial persistence.",
            scientific_rationale=(
                f"Whole-cell augmentation in Pseudomonas putida KT2440 naturally supplies intracellular NADH and Fe/Zn homeostasis {'critically needed by oxygenases' if traits['needs_redox'] else 'and enables downstream mineralisation'} compared to naked enzyme dosing, while aerated moisture (40–60% WHC) keeps diffusion and O2 balanced."
            ),
            supporting_evidence="Bioaugmentation & biostimulation environmental engineering studies.",
            expected_benefit="Sustains intracellular cofactor flux and multi-step mineralisation pathway completion.",
            potential_disadvantages="Bioaugmented strains face native microbiome competition, nutrient limitation, and regulatory scrutiny on recombinant release.",
            evidence_status="EXPERIMENTALLY_ESTABLISHED",
            provenance_label=ProvenanceLabel.EXPERIMENTAL_EVIDENCE.value,
            suggested_experiment="Microcosm comparison: free purified enzyme vs live/permeabilized whole-cell chassis across aerated vs anoxic soil moisture controls.",
        ),
    ]

    return RateImprovementAnalysis(
        enzyme_name=enzyme_label,
        target_compound=target_compound,
        michaelis_menten_equations=mm_equations,
        measured_kinetics_available=has_measured,
        kinetic_regime_assessment=regime_note,
        factors=factors,
        assumptions_and_limitations=[
            "No quantitative percentage fold-improvement is predicted without experimental assays on the target construct.",
            "Steady-state Michaelis-Menten behavior assumes well-mixed conditions; soil heterogeneity imposes sorption and diffusion corrections.",
        ],
    )
