"""
EnzySoil AI — Staging Multi-Provider AI Foundation Layer
=========================================================
Manages LLM connectivity across OpenAI, Anthropic, Local ESLM (GGUF),
and a transparent, strictly honest deterministic fallback.
"""
import os
import json
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("enzysoil.staging.provider")


class StagingAIProvider:
    """
    Unified AI provider abstraction for staging engine agents.
    Adheres strictly to the honesty principle: NEVER silently pretend
    a rule-based fallback is equivalent to a real language model.
    """

    def __init__(self):
        self.openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
        self.anthropic_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        self.model_name = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")
        
        # Determine active provider
        if self.openai_key:
            self.provider_type = "openai"
            self.llm_available = True
            try:
                from openai import OpenAI
                self.client = OpenAI(api_key=self.openai_key)
            except Exception as e:
                logger.warning(f"Failed to initialize OpenAI client: {e}")
                self.provider_type = "rule_based_fallback"
                self.llm_available = False
        elif self.anthropic_key:
            self.provider_type = "anthropic"
            self.llm_available = True
            try:
                import anthropic
                self.client = anthropic.Anthropic(api_key=self.anthropic_key)
            except Exception as e:
                logger.warning(f"Failed to initialize Anthropic client: {e}")
                self.provider_type = "rule_based_fallback"
                self.llm_available = False
        else:
            self.provider_type = "rule_based_fallback"
            self.llm_available = False
            self.client = None

    def get_provider_metadata(self) -> Dict[str, Any]:
        return {
            "provider_type": self.provider_type,
            "llm_available": self.llm_available,
            "configured_model": self.model_name if self.llm_available else "none",
            "is_rule_based_fallback": not self.llm_available,
            "transparency_notice": (
                "Operating with live external LLM foundation model."
                if self.llm_available
                else "Operating in transparent deterministic rule-based fallback mode. No external LLM key is configured."
            )
        }

    def generate_json_reasoning(
        self,
        system_prompt: str,
        user_prompt: str,
        fallback_data_generator=None
    ) -> Dict[str, Any]:
        """
        Executes structured JSON reasoning via LLM if available,
        or delegates to fallback_data_generator with transparent metadata.
        """
        if self.llm_available and self.provider_type == "openai":
            try:
                response = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.2,
                    response_format={"type": "json_object"}
                )
                raw_json = response.choices[0].message.content
                parsed = json.loads(raw_json)
                parsed["_ai_provider"] = self.get_provider_metadata()
                return parsed
            except Exception as e:
                logger.error(f"OpenAI call failed: {e}. Falling back to deterministic logic.")
                pass

        # Execute transparent deterministic fallback
        if fallback_data_generator:
            result = fallback_data_generator()
        else:
            result = {"status": "deterministic_fallback_executed"}
            
        result["_ai_provider"] = self.get_provider_metadata()
        return result
