"""Vision module: analyze desktop screenshots or browser webcam frames using Gemini, OpenAI, or Claude."""

from __future__ import annotations

from typing import Any

import httpx

from config import settings
from tools.system_control import take_screenshot


async def analyze_image_with_llm(image_base64: str, prompt: str) -> dict[str, Any]:
    """Send a base64 JPEG/PNG image to the active vision-capable LLM provider."""
    provider = settings.resolve_ai_provider()
    # Strip data URL prefix if present
    clean_b64 = image_base64.split(",", 1)[-1].strip()
    mime = "image/png" if image_base64.startswith("data:image/png") else "image/jpeg"

    if provider == "local":
        return {
            "ok": False,
            "error": (
                "Vision analysis requires a Gemini, OpenAI, or Anthropic API key in .env. "
                "Add GEMINI_API_KEY (free tier available), OPENAI_API_KEY, or ANTHROPIC_API_KEY."
            ),
        }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            if provider == "gemini":
                url = settings.gemini_generate_url()
                payload = {
                    "contents": [
                        {
                            "parts": [
                                {"text": prompt},
                                {"inline_data": {"mime_type": mime, "data": clean_b64}},
                            ]
                        }
                    ]
                }
                resp = await client.post(url, params={"key": settings.gemini_api_key}, json=payload)
                resp.raise_for_status()
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return {"ok": True, "provider": "gemini", "analysis": text}

            if provider == "openai":
                payload = {
                    "model": settings.openai_model,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": f"data:{mime};base64,{clean_b64}"},
                                },
                            ],
                        }
                    ],
                    "max_tokens": 500,
                }
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    json=payload,
                )
                resp.raise_for_status()
                text = resp.json()["choices"][0]["message"]["content"]
                return {"ok": True, "provider": "openai", "analysis": text}

            if provider == "anthropic":
                payload = {
                    "model": settings.anthropic_model,
                    "max_tokens": 500,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "image",
                                    "source": {
                                        "type": "base64",
                                        "media_type": mime,
                                        "data": clean_b64,
                                    },
                                },
                                {"type": "text", "text": prompt},
                            ],
                        }
                    ],
                }
                resp = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": settings.anthropic_api_key,
                        "anthropic-version": "2023-06-01",
                    },
                    json=payload,
                )
                resp.raise_for_status()
                blocks = resp.json().get("content", [])
                text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
                return {"ok": True, "provider": "anthropic", "analysis": text}

    except Exception as exc:
        return {"ok": False, "error": f"Vision analysis failed ({provider}): {exc}"}

    return {"ok": False, "error": "No supported vision provider configured."}


async def analyze_screen(question: str = "Describe what is currently on my screen.") -> dict[str, Any]:
    """Capture the current desktop screen and analyze it with the vision LLM."""
    shot = take_screenshot(include_base64=True)
    if not shot.get("ok") or not shot.get("image_base64"):
        return shot
    analysis = await analyze_image_with_llm(shot["image_base64"], question)
    analysis["screenshot_path"] = shot.get("path")
    return analysis
