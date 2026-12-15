"""Optional server-side neural TTS (free Microsoft Edge TTS or ElevenLabs)."""

from __future__ import annotations

import io
import httpx

from config import settings


async def synthesize_speech(
    text: str,
    provider: str | None = None,
    voice: str | None = None,
) -> tuple[bytes, str]:
    """Generate MP3 audio bytes using Edge TTS (free) or ElevenLabs."""
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Empty text for TTS.")

    selected = (provider or settings.tts_provider or "edge").strip().lower()

    if selected == "elevenlabs":
        if not settings.elevenlabs_api_key:
            raise RuntimeError("ELEVENLABS_API_KEY is not set in .env.")
        voice_id = (voice or settings.elevenlabs_voice_id).strip()
        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = await client.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
                headers={
                    "xi-api-key": settings.elevenlabs_api_key,
                    "Accept": "audio/mpeg",
                    "Content-Type": "application/json",
                },
                json={
                    "text": cleaned,
                    "model_id": "eleven_turbo_v2_5",
                },
            )
            resp.raise_for_status()
            return resp.content, "audio/mpeg"

    # Default neural server-side voice: free Microsoft Edge TTS
    import edge_tts

    selected_voice = (voice or settings.edge_tts_voice or "en-GB-RyanNeural").strip()
    communicator = edge_tts.Communicate(cleaned, selected_voice)
    buf = io.BytesIO()
    async for chunk in communicator.stream():
        if chunk["type"] == "audio":
            buf.write(chunk["data"])
    return buf.getvalue(), "audio/mpeg"
