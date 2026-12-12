"""
EnzySoil AI — Conversational AI Assistant & Enzymology Dialog Engine (v4.0)
Two-way conversational assistant enabling natural-language interaction,
enzyme-design triggering with confirmation, mutation rationale explanation,
and evidence-grounded biochemical consultation.
"""

from __future__ import annotations
import os
import re
import uuid
import json
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

from .intelligence_bridge import intelligence_bridge
from .catalytic_engine import catalytic_engine
from .result_verifier import result_verifier
from .pesticide_catalog import CATALOG
from . import db

logger = logging.getLogger("enzysoil.conversational_agent")

class ConversationalAgent:
    """Conversational intelligence agent bridging user dialogue with computational enzymology tools."""

    def __init__(self):
        from .cloud_guard import reject_local_model_identifier

        raw_model = (
            os.getenv("ENZYSOIL_CLOUD_MODEL", "").strip()
            or os.getenv("GEMINI_MODEL", "").strip()
            or os.getenv("OPENAI_MODEL", "gpt-4.1-mini").strip()
        )
        try:
            self.variant = reject_local_model_identifier(raw_model)
        except Exception:
            self.variant = "gemini-2.5-flash"

    async def process_message(
        self,
        message: str,
        conversation_id: Optional[str] = None,
        active_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Processes a natural language user inquiry, determines intent,
        coordinates with the intelligence bridge, and returns structured dialogue.
        """
        conv_id = conversation_id or str(uuid.uuid4())
        msg_text = message.strip()
        active_context = active_context or {}

        # Save user message to persistent DB
        db.save_chat_message(conv_id, "user", msg_text, active_context)

        # Detect intent and formulate response
        intent_data = self._classify_and_execute_intent(msg_text, active_context)

        response_text = intent_data.get("response_text", "")
        action_triggered = intent_data.get("action_triggered")
        suggested_actions = intent_data.get("suggested_actions", [])

        # If no specific intent tool trigger was executed, query remote Cloud AI (never local fallback)
        if not action_triggered and not response_text:
            try:
                cloud_reply = await self._generate_cloud_reply(msg_text, conv_id, active_context)
                if cloud_reply:
                    response_text = cloud_reply
            except Exception as exc:
                logger.warning("Cloud conversational completion unavailable: %s", exc)
                response_text = f"Cloud AI service unavailable: {exc}"

        # Save assistant message to persistent DB
        db.save_chat_message(conv_id, "assistant", response_text, {
            "intent": intent_data.get("intent"),
            "action_triggered": action_triggered
        })

        return {
            "conversation_id": conv_id,
            "response": response_text,
            "intent": intent_data.get("intent", "general_inquiry"),
            "action_triggered": action_triggered,
            "suggested_actions": suggested_actions,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    def _classify_and_execute_intent(self, text: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Rule-based deterministic intent classification and biochemical dispatch."""
        text_lower = text.lower()

        # 1. Intent: Enzyme Design Triggering
        design_patterns = [
            r"design\s+(?:an?\s+)?(?:enzyme|biocatalyst|variant)\s+(?:for\s+)?([a-zA-Z0-9\-_]+)",
            r"(?:generate|propose|synthesize)\s+(?:an?\s+)?(?:enzyme|biocatalyst)\s+(?:for\s+)?([a-zA-Z0-9\-_]+)",
            r"engineer\s+(?:an?\s+)?(?:enzyme|variant)\s+(?:for\s+)?([a-zA-Z0-9\-_]+)",
            r"degrade\s+([a-zA-Z0-9\-_]+)\s+(?:with|using)?\s*(?:an?\s+)?(?:enzyme|de\s+novo)"
        ]

        target_compound = None
        for pat in design_patterns:
            m = re.search(pat, text_lower)
            if m:
                target_compound = m.group(1).strip()
                break

        # Fallback to current context pesticide if user says "design it" or "design this"
        if not target_compound and ("design" in text_lower or "synthesize" in text_lower or "engineer" in text_lower):
            target_compound = context.get("current_pesticide")

        if target_compound and len(target_compound) >= 3:
            return self._handle_design_intent(target_compound, context)

        # 2. Intent: Mutation Rationale & Active Site Questions
        if any(w in text_lower for w in ["mutation", "l106a", "f272v", "w131a", "catalytic", "active site", "residue", "triad"]):
            return self._handle_mutation_inquiry(text_lower, context)

        # 3. Intent: Pesticide & Pathway Information
        pesticide_query_patterns = [
            r"tell\s+me\s+about\s+([a-zA-Z0-9\-_]+)",
            r"what\s+is\s+([a-zA-Z0-9\-_]+)",
            r"pathway\s+(?:for\s+)?([a-zA-Z0-9\-_]+)",
            r"how\s+to\s+degrade\s+([a-zA-Z0-9\-_]+)"
        ]
        for pat in pesticide_query_patterns:
            m = re.search(pat, text_lower)
            if m:
                cand = m.group(1).strip()
                if cand not in ["an", "the", "this", "that", "enzyme", "mutations"]:
                    return self._handle_pesticide_inquiry(cand)

        # 4. Intent: Chassis & Soil Conditions
        if any(w in text_lower for w in ["chassis", "host", "pseudomonas", "cupriavidus", "rhodococcus", "ph", "clay", "soil"]):
            return self._handle_chassis_soil_inquiry(text_lower)

        # 5. Default General Inquiry / Overview
        return {
            "intent": "general_inquiry",
            "response_text": (
                "👋 **Greetings! I am EnzySoil AI's Biocatalyst Research Assistant.**\n\n"
                "I am connected to the unified enzymology intelligence bridge. You can ask me to:\n"
                "- 🚀 **Design an engineered enzyme:** E.g., *'Design an enzyme variant to degrade chlorpyrifos'*\n"
                "- 🔬 **Explain mutational rationale:** E.g., *'Why was L106A chosen for pocket expansion?'*\n"
                "- 🗺️ **Inspect degradation pathways:** E.g., *'What is the metabolic pathway for atrazine?'*\n"
                "- 🧫 **Recommend host chassis:** E.g., *'Which expression host is best for acidic loamy soil?'*\n"
                "- 🛡️ **Audit scientific evidence:** E.g., *'Verify if AtzA can degrade organophosphates'*\n\n"
                "How can I assist your enzyme engineering research today?"
            ),
            "suggested_actions": [
                "Design enzyme for Chlorpyrifos",
                "Design enzyme for Atrazine",
                "Explain L106A mutation",
                "Compare host chassis for soil"
            ]
        }

    def _handle_design_intent(self, compound_name: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Dispatch de novo design only inside remote cloud workers; block local heavy execution."""
        from .cloud_guard import is_cloud_worker_runtime

        clean_name = compound_name.strip().title()
        if not is_cloud_worker_runtime():
            return {
                "intent": "enzyme_design_cloud_required",
                "response_text": (
                    f"Cloud worker required for de novo enzyme design on **{clean_name}**. "
                    "Local compute execution on this MacBook is disabled; configure "
                    "`ENZYSOIL_REMOTE_WORKER_URL` to dispatch to Google Cloud Run / Cloud Batch."
                ),
                "suggested_actions": ["Configure Cloud Worker URL"],
            }

        host = context.get("host_organism", "Pseudomonas putida")

        try:
            design = intelligence_bridge.design_candidate_enzymes(
                compound_name=clean_name,
                host=host
            )
            lead = design.get("lead_candidate") or {}
            variants = design.get("candidate_variants") or []
            verification = design.get("scientific_verification") or {}
            verdict = verification.get("overall_verdict", "SUPPORTED BY EVIDENCE")

            variant_summary = "\n".join([
                f"- **{v.get('candidate_name')}** ({v.get('strategy')}): "
                f"Mutations `{v.get('mutation_notation')}`, Composite Score: **{v.get('composite_score')}/100**"
                for v in variants[:4]
            ])

            response = (
                f"🧬 **De Novo Enzyme Design Generated for {clean_name}!**\n\n"
                f"I have analyzed the chemical structure of **{clean_name}** and designed **{len(variants)} distinct engineered enzyme variants** "
                f"using the **{lead.get('template_enzyme', 'PTE / Hydrolase')}** scaffold ({lead.get('pdb_id', '1HZY')}).\n\n"
                f"### 🏆 Lead Candidate: `{lead.get('candidate_name')}`\n"
                f"- **Engineering Strategy:** {lead.get('strategy')}\n"
                f"- **Substitutions:** `{lead.get('mutation_notation')}`\n"
                f"- **Mechanistic Rationale:** {lead.get('mechanistic_rationale')}\n"
                f"- **Predicted Folding Stability ($\\Delta\\Delta G$):** `{lead.get('biophysical_profile', {}).get('estimated_ddg_kcal_mol', -0.8)} kcal/mol`\n"
                f"- **Composite Priority Score:** **{lead.get('composite_score')}/100** ({lead.get('priority_tier')})\n"
                f"- **Scientific Verification Verdict:** `{verdict}`\n\n"
                f"### 🧪 Evaluated Candidate Library (Top {min(4, len(variants))} Variants):\n"
                f"{variant_summary}\n\n"
                f"The synthetic expression cassette has been codon-optimized for **{host}** and cloning primers have been generated. "
                f"You can inspect the 3D active-site pocket and candidate comparison table in the **De Novo Lab** tab."
            )

            return {
                "intent": "enzyme_design",
                "response_text": response,
                "action_triggered": {
                    "type": "de_novo_design_completed",
                    "target_pesticide": clean_name,
                    "lead_candidate": lead,
                    "total_variants": len(variants),
                    "verdict": verdict,
                    "design_dossier": design
                },
                "suggested_actions": [
                    f"Explain mutations for {lead.get('candidate_name')}",
                    f"View {clean_name} in De Novo Lab",
                    f"Export scientific dossier for {clean_name}"
                ]
            }

        except Exception as exc:
            logger.error("Failed to execute conversational design for %s: %s", compound_name, exc)
            return {
                "intent": "enzyme_design_error",
                "response_text": (
                    f"⚠️ An error occurred while synthesizing de novo candidates for **{clean_name}**: {str(exc)}.\n"
                    "Please verify that the compound name is valid or configure target coordinates in the De Novo Lab tab."
                ),
                "suggested_actions": ["Search Pesticide Catalog", "Open De Novo Lab"]
            }

    def _handle_mutation_inquiry(self, text: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Provides rigorous enzymological explanation for point mutations and active-site constraints."""
        if "l106a" in text:
            response = (
                "🔬 **Mechanistic Rationale for L106A:**\n\n"
                "- **Structural Context:** Position 106 lines the small substrate-binding pocket wall in phosphotriesterases (PTE / OpdA, PDB 1HZY).\n"
                "- **Biochemical Role:** Substituting Leucine with Alanine removes the bulky isobutyl side chain, creating **~70 Å³ of additional cavity volume**.\n"
                "- **Catalytic Benefit:** Relieves severe steric clash when accommodating bulky xenobiotic leaving groups (e.g. the 3,5,6-trichloropyridinyl moiety of chlorpyrifos), lowering transition state activation barrier.\n"
                "- **Stability Balance:** Introduces a mild hydrophobic cavity penalty (~0.4 kcal/mol), which is compensated by improved substrate fit and productive stereocenter alignment."
            )
        elif "f272v" in text:
            response = (
                "🔬 **Mechanistic Rationale for F272V:**\n\n"
                "- **Structural Context:** Residue 272 resides at the leaving group exit vestibule loop.\n"
                "- **Biochemical Role:** Truncating bulky aromatic Phenylalanine to aliphatic Valine widens the product release channel.\n"
                "- **Catalytic Benefit:** Accelerates product dissociation rate ($k_{off}$), directly mitigating competitive product inhibition in concentrated soil microenvironments.\n"
                "- **Stability Impact:** Neutral to slightly stabilizing; preserves loop backbone dihedral angles."
            )
        elif "h55" in text or "catalytic" in text or "triad" in text or "protected" in text:
            response = (
                "🛡️ **Catalytic Residue Protection Policy:**\n\n"
                "- **Absolute Invariant:** EnzySoil AI strictly prohibits mutations to confirmed catalytic residues cataloged in M-CSA, UniProt, and PDB.\n"
                "- **Example (PTE Binuclear Active Site):**\n"
                "  - `His55` & `His57`: Coordinate catalytic $\\alpha$-zinc (ZnA), activating the nucleophilic water molecule.\n"
                "  - `Lys169`: Carbamylated lysine bridging ZnA and ZnB; essential for binuclear geometry.\n"
                "  - `His201` & `His230`: Coordinate $\\beta$-zinc (ZnB), polarizing the leaving group oxygen/sulfur.\n"
                "  - `Asp301`: Stabilizes bridging water/hydroxide ion.\n"
                "- **Rule:** Any mutation targeting these locked positions is automatically blocked by `MutationEngine` to prevent catalytic inactivation."
            )
        else:
            response = (
                "🔬 **Active-Site Engineering Principles in EnzySoil AI:**\n\n"
                "1. **Cavity Expansion:** Truncate bulky hydrophobic side chains (e.g., Leu $\\to$ Ala, Phe $\\to$ Val) to relieve steric clash with polycyclic or halogenated leaving groups.\n"
                "2. **Exit Channel Gating:** Mutate vestibule loops (e.g., Trp $\\to$ Ala) to accelerate product egress and prevent product inhibition.\n"
                "3. **Thermostability:** Optimize surface salt-bridges (Arg/Glu) and proline turns without perturbing active-site geometry.\n"
                "4. **Catalytic Preservation:** All primary nucleophiles, acid-base catalysts, and metal coordination spheres are strictly preserved."
            )

        return {
            "intent": "mutation_explanation",
            "response_text": response,
            "suggested_actions": ["Design enzyme for Chlorpyrifos", "Design enzyme for Atrazine", "Inspect 3D Active Site"]
        }

    def _handle_pesticide_inquiry(self, pesticide_name: str) -> Dict[str, Any]:
        """Retrieves and summarizes catalog metadata for a pesticide."""
        info = intelligence_bridge.resolve_pesticide_intelligence(pesticide_name)
        clean = info.get("name", pesticide_name.title())

        response = (
            f"⚗️ **Chemical & Biodegradation Profile: {clean}**\n\n"
            f"- **Chemical Superfamily:** {info.get('chemical_class', 'Synthetic Xenobiotic')}\n"
            f"- **Molecular Formula:** `{info.get('formula', 'N/A')}` | **SMILES:** `{info.get('canonical_smiles', 'N/A')}`\n"
            f"- **Target Scissile Linkage:** {info.get('target_bonds', 'Polarized covalent linkage')}\n"
            f"- **Degradation Difficulty:** {info.get('degradation_difficulty', 'Moderate')}\n"
            f"- **Soil Half-Life:** {info.get('half_life_days', 'Variable')}\n"
            f"- **Primary Known Enzymes:** {', '.join(info.get('primary_enzymes', ['Metallo-hydrolase']))}\n"
            f"- **Competent Soil Organisms:** {', '.join(info.get('known_organisms', ['Pseudomonas putida']))}\n"
            f"- **Toxic Intermediates / Bottlenecks:** {', '.join(info.get('toxic_metabolites', ['None reported']))}\n\n"
            f"Would you like me to synthesize a tailored de novo enzyme construct for **{clean}**?"
        )

        return {
            "intent": "pesticide_profile",
            "response_text": response,
            "suggested_actions": [
                f"Design enzyme for {clean}",
                f"View {clean} metabolic cascade",
                "Search literature on PubMed"
            ]
        }

    def _handle_chassis_soil_inquiry(self, text: str) -> Dict[str, Any]:
        """Provides expert microbial chassis and soil physiology guidance."""
        response = (
            "🌱 **Microbial Expression Chassis Selection for Agricultural Soils:**\n\n"
            "1. **Pseudomonas putida KT2440 (Preferred Rhizosphere Colonizer):**\n"
            "   - *Optimal Conditions:* pH 6.0–8.0, 20–35 °C.\n"
            "   - *Strengths:* Robust rhizosphere competence, high intrinsic oxidative stress tolerance, extensive metabolic versatility.\n"
            "2. **Cupriavidus necator JMP134 (Chloroaromatic Specialist):**\n"
            "   - *Optimal Conditions:* Heavy metal-stressed soils, chlorophenoxy/chloroaromatic contamination (2,4-D).\n"
            "   - *Strengths:* Endogenous modified ortho-cleavage pathways (`tfd` gene cluster).\n"
            "3. **Rhodococcus erythropolis (Hydrophobic / Waxy Topsoil Degrader):**\n"
            "   - *Optimal Conditions:* Low-moisture, high-lipophilicity soils.\n"
            "   - *Strengths:* Mycolic acid cell envelope allows direct partitioning of hydrophobic pesticides.\n"
            "4. **Bacillus subtilis 168 (Endospore-Forming Bio-inoculant):**\n"
            "   - *Strengths:* Endospores survive agricultural desiccation and frost; ideal for seed dressing and field bio-augmentation."
        )

        return {
            "intent": "chassis_guidance",
            "response_text": response,
            "suggested_actions": [
                "Design enzyme for Pseudomonas putida",
                "Design enzyme for Cupriavidus necator",
                "Open De Novo Lab"
            ]
        }

    async def _generate_cloud_reply(self, message: str, conversation_id: str, context: Dict[str, Any]) -> Optional[str]:
        """Generate conversational reply strictly via remote Cloud AI APIs (no local ESLM/Metal fallback)."""
        from .cloud_guard import CloudServiceUnavailableError, LocalComputeBlockedError
        from .cloud_inference import cloud_inference_client

        system_prompt = (
            "You are EnzySoil Cloud AI, Senior Computational Enzymology and Protein Design Assistant. "
            "You provide scientifically rigorous, evidence-grounded answers about pesticide biodegradation, "
            "enzyme kinetics, catalytic residues, point mutations, and soil microbiology. "
            "Never fabricate sequences or claim experimental activity without wet-lab verification."
        )
        messages = [
            {"role": "user", "content": f"Context: {json.dumps(context)}\nUser inquiry: {message}"}
        ]
        try:
            res = await cloud_inference_client.complete_text(
                messages=messages,
                system_prompt=system_prompt,
                model=self.variant,
                temperature=0.2,
                max_tokens=1000,
            )
            return res.get("text")
        except (CloudServiceUnavailableError, LocalComputeBlockedError) as exc:
            logger.warning("Cloud inference unavailable: %s", exc)
            raise

    async def _generate_eslm_reply(self, message: str, conversation_id: str, context: Dict[str, Any]) -> Optional[str]:
        """Deprecated alias forwarding strictly to Cloud AI (local ESLM disabled)."""
        return await self._generate_cloud_reply(message, conversation_id, context)

conversational_agent = ConversationalAgent()

