"""The one place backends are chosen.

Swap local Qwen <-> hosted by changing base_url + api_key + model IDs here (or via
env); no pipeline code changes. `.env` is loaded here so it works like the docs
imply. A frozen dataclass keeps CONFIG immutable and cheap to import.
"""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

from .models import GuardrailPolicy

load_dotenv()


@dataclass(frozen=True)
class Config:
    # Ollama's OpenAI-compatible endpoint by default.
    base_url: str = os.environ.get("OPENAI_BASE_URL", "http://localhost:11434/v1")
    # Ignored locally, but the openai client requires a non-empty string.
    api_key: str = os.environ.get("OPENAI_API_KEY", "local")

    # Generator: the stronger model (writing a good attributed summary is harder).
    generator_model: str = os.environ.get("GENERATOR_MODEL", "qwen3")
    # Verifier: a cheaper/smaller model; grounding checks are cheap work. Kept a
    # SEPARATE setting on purpose — the strong-generates / cheap-verifies split is
    # a design point, even when both default to the same local model.
    verifier_model: str = os.environ.get("VERIFIER_MODEL", "qwen3")
    # Embeddings for --rag retrieval. `ollama pull nomic-embed-text` locally.
    embedding_model: str = os.environ.get("EMBEDDING_MODEL", "nomic-embed-text")
    # How many sources --rag keeps after ranking.
    retrieval_k: int = 5

    # Default failure policy. "strip" keeps prose but drops failed citations;
    # --tamper forces "flag" so the guardrail catch stays visible in that demo.
    guardrail_policy: GuardrailPolicy = "strip"


CONFIG = Config()
