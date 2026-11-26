"""
LLM factory for the agent. Central, provider-agnostic entry point: nodes call
get_llm(tier) and receive something with .invoke(). Gemini is primary; on a
Gemini failure (rate limit / transient error) it transparently falls back to Groq.
"""
from __future__ import annotations

import logging

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

from mcp_server.config import settings

logger = logging.getLogger(__name__)

# Tiers by job: FAST for high-volume nodes (decompose, label), SMART for
# quality-critical nodes (draft, critique). Same free models today; the seam
# lets you upgrade SMART independently later.

GEMINI_FAST = "gemini-flash-latest"
GEMINI_SMART = "gemini-flash-latest"

GROQ_FAST = "llama-3.1-8b-instant"
GROQ_SMART = "llama-3.3-70b-versatile"



def _gemini(model: str, temperature: float) -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=model,
        google_api_key=settings.gemini_api_key,
        temperature=temperature,
        max_retries=0,
    )


def _groq(model: str, temperature: float) -> ChatGroq:
    return ChatGroq(
        model=model, api_key=settings.groq_api_key, temperature=temperature
    )


class FailoverLLM(BaseChatModel):
    """Tries Gemini first; on any error, retries once on Groq. Presents the same
    .invoke() interface as a normal chat model, so nodes are unaware of failover."""

    primary: BaseChatModel
    fallback: BaseChatModel

    def _generate(self, messages: list[BaseMessage], stop=None, run_manager=None, **kwargs):
        try:
            return self.primary._generate(
                messages, stop=stop, run_manager=run_manager, **kwargs
            )
        except Exception as exc:
            logger.warning("Primary LLM failed (%s); falling back to Groq.", exc)
            return self.fallback._generate(
                messages, stop=stop, run_manager=run_manager, **kwargs
            )

    @property
    def _llm_type(self) -> str:
        return "failover"


def get_llm(tier: str = "fast", temperature: float = 0.3) -> FailoverLLM:
    """Return a failover chat model for the given tier ('fast' or 'smart')."""
    if tier == "smart":
        primary, fallback = _groq(GROQ_SMART, temperature), _gemini(GEMINI_SMART, temperature)
    else:
        primary, fallback = _groq(GROQ_FAST, temperature), _gemini(GEMINI_FAST, temperature)
    return FailoverLLM(primary=primary, fallback=fallback)
