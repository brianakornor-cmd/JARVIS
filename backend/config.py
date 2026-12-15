"""Configuration loader for the J.A.R.V.I.S. / E.D.I.T.H. backend."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
CAPTURES_DIR = BACKEND_DIR / "captures"
CAPTURES_DIR.mkdir(parents=True, exist_ok=True)

# Load .env from project root if present
load_dotenv(ROOT_DIR / ".env")


@dataclass
class Settings:
    ai_provider: str = field(default_factory=lambda: os.getenv("AI_PROVIDER", "auto").strip().lower())
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", "").strip())
    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", "").strip())

    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip())
    openai_model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip())
    anthropic_model: str = field(default_factory=lambda: os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514").strip())

    assistant_name: str = field(default_factory=lambda: os.getenv("ASSISTANT_NAME", "J.A.R.V.I.S.").strip())
    wake_words: list[str] = field(
        default_factory=lambda: [
            w.strip().lower()
            for w in os.getenv("WAKE_WORDS", "jarvis,edith,hey jarvis,hey edith").split(",")
            if w.strip()
        ]
    )
    default_city: str = field(default_factory=lambda: os.getenv("DEFAULT_CITY", "Accra").strip())

    tts_provider: str = field(default_factory=lambda: os.getenv("TTS_PROVIDER", "browser").strip().lower())
    edge_tts_voice: str = field(default_factory=lambda: os.getenv("EDGE_TTS_VOICE", "en-GB-RyanNeural").strip())
    elevenlabs_api_key: str = field(default_factory=lambda: os.getenv("ELEVENLABS_API_KEY", "").strip())
    elevenlabs_voice_id: str = field(
        default_factory=lambda: os.getenv("ELEVENLABS_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb").strip()
    )

    host: str = field(default_factory=lambda: os.getenv("HOST", "127.0.0.1").strip())
    port: int = field(default_factory=lambda: int(os.getenv("PORT", "8000")))

    def resolve_ai_provider(self) -> str:
        """Resolve which AI provider to use based on config and available API keys."""
        if self.ai_provider in {"gemini", "openai", "anthropic", "local"}:
            if self.ai_provider == "gemini" and self.gemini_api_key:
                return "gemini"
            if self.ai_provider == "openai" and self.openai_api_key:
                return "openai"
            if self.ai_provider == "anthropic" and self.anthropic_api_key:
                return "anthropic"
            if self.ai_provider == "local":
                return "local"

        # Auto-detect first configured key
        if self.gemini_api_key:
            return "gemini"
        if self.openai_api_key:
            return "openai"
        if self.anthropic_api_key:
            return "anthropic"
        return "local"

    def gemini_generate_url(self) -> str:
        """Return the right Gemini REST endpoint for Vertex AI Express (AQ.*) or AI Studio (AIza*) keys."""
        if self.gemini_api_key.startswith("AQ."):
            return (
                f"https://aiplatform.googleapis.com/v1/publishers/google/models/"
                f"{self.gemini_model}:generateContent"
            )
        return (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.gemini_model}:generateContent"
        )


settings = Settings()
