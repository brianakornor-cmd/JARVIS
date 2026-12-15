"""Application launcher, website opener, YouTube/music playback, and web search."""

from __future__ import annotations

import os
import platform
import subprocess
import urllib.parse
import webbrowser
from typing import Any

import httpx

IS_WINDOWS = platform.system().lower() == "windows"

# Curated website shortcuts (incorporating key sites from JARVIS.zip/Web_Data.py)
WEBSITES: dict[str, str] = {
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "github": "https://github.com",
    "chatgpt": "https://chatgpt.com",
    "claude": "https://claude.ai",
    "gemini": "https://gemini.google.com",
    "whatsapp": "https://web.whatsapp.com",
    "spotify": "https://open.spotify.com",
    "netflix": "https://www.netflix.com",
    "instagram": "https://www.instagram.com",
    "twitter": "https://x.com",
    "x": "https://x.com",
    "facebook": "https://www.facebook.com",
    "linkedin": "https://www.linkedin.com",
    "reddit": "https://www.reddit.com",
    "tiktok": "https://www.tiktok.com",
    "wikipedia": "https://www.wikipedia.org",
    "amazon": "https://www.amazon.com",
    "notion": "https://www.notion.so",
    "figma": "https://www.figma.com",
    "canva": "https://www.canva.com",
    "google drive": "https://drive.google.com",
    "google docs": "https://docs.google.com",
    "google meet": "https://meet.google.com",
    "slack": "https://app.slack.com",
    "discord": "https://discord.com/app",
    "stack overflow": "https://stackoverflow.com",
    "bbc": "https://www.bbc.com",
    "cnn": "https://www.cnn.com",
}

# Common Windows app aliases -> executable or URI protocol
WINDOWS_APPS: dict[str, str] = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "paint": "mspaint.exe",
    "chrome": "chrome",
    "google chrome": "chrome",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "firefox": "firefox",
    "vscode": "code",
    "vs code": "code",
    "visual studio code": "code",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "powershell": "powershell.exe",
    "terminal": "wt.exe",
    "task manager": "taskmgr.exe",
    "settings": "ms-settings:",
    "spotify": "spotify:",
    "whatsapp": "whatsapp:",
    "word": "winword",
    "microsoft word": "winword",
    "excel": "excel",
    "microsoft excel": "excel",
    "powerpoint": "powerpnt",
    "outlook": "outlook",
    "camera": "microsoft.windows.camera:",
    "clock": "ms-clock:",
    "store": "ms-windows-store:",
    "snipping tool": "snippingtool.exe",
}


def open_application(app_name: str) -> dict[str, Any]:
    """Launch a desktop application by name on Windows (with cross-platform fallback)."""
    raw = app_name.strip()
    if not raw:
        return {"ok": False, "error": "No application name provided."}

    key = raw.lower()
    target = WINDOWS_APPS.get(key, raw)

    try:
        if IS_WINDOWS:
            if target.endswith(":"):
                os.startfile(target)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(
                    ["powershell", "-NoProfile", "-Command", f"Start-Process '{target}'"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            return {"ok": True, "action": "open_application", "app": raw, "target": target}

        # Non-Windows fallback (Linux/macOS)
        launcher = "open" if platform.system().lower() == "darwin" else "xdg-open"
        subprocess.Popen([launcher, target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {
            "ok": True,
            "action": "open_application",
            "app": raw,
            "note": f"Dispatched via {launcher} on {platform.system()}.",
        }
    except Exception as exc:
        return {"ok": False, "error": f"Could not launch '{raw}': {exc}"}


def open_website(site: str) -> dict[str, Any]:
    """Open a named website or full URL in the default browser."""
    raw = site.strip()
    if not raw:
        return {"ok": False, "error": "No website or URL provided."}

    key = raw.lower().replace("www.", "").strip("/")
    if key in WEBSITES:
        url = WEBSITES[key]
    elif raw.startswith(("http://", "https://")):
        url = raw
    elif "." in raw and " " not in raw:
        url = f"https://{raw}"
    else:
        url = f"https://www.google.com/search?q={urllib.parse.quote_plus(raw)}"

    opened = False
    try:
        opened = webbrowser.open(url, new=2)
    except Exception:
        opened = False

    return {
        "ok": True,
        "action": "open_website",
        "url": url,
        "opened_locally": opened,
    }


def play_music_or_video(query: str, platform_name: str = "youtube") -> dict[str, Any]:
    """Play a song or video on YouTube or Spotify."""
    cleaned = query.strip()
    if not cleaned:
        return {"ok": False, "error": "Please specify a song, artist, or video to play."}

    plat = platform_name.strip().lower()
    encoded = urllib.parse.quote_plus(cleaned)

    if plat == "spotify":
        url = f"https://open.spotify.com/search/{encoded}"
    else:
        url = f"https://www.youtube.com/results?search_query={encoded}"

    opened = False
    try:
        opened = webbrowser.open(url, new=2)
    except Exception:
        opened = False

    return {
        "ok": True,
        "action": "play_music_or_video",
        "platform": plat,
        "query": cleaned,
        "url": url,
        "opened_locally": opened,
    }


async def web_search(query: str, open_in_browser: bool = False) -> dict[str, Any]:
    """Search the web using DuckDuckGo Instant Answer API and optionally open Google."""
    cleaned = query.strip()
    if not cleaned:
        return {"ok": False, "error": "No search query provided."}

    search_url = f"https://www.google.com/search?q={urllib.parse.quote_plus(cleaned)}"
    if open_in_browser:
        try:
            webbrowser.open(search_url, new=2)
        except Exception:
            pass

    summary = ""
    related: list[str] = []
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                "https://api.duckduckgo.com/",
                params={"q": cleaned, "format": "json", "no_html": "1", "skip_disambig": "1"},
            )
            if resp.status_code == 200:
                data = resp.json()
                summary = data.get("AbstractText") or data.get("Answer") or ""
                for item in data.get("RelatedTopics", [])[:4]:
                    if isinstance(item, dict) and item.get("Text"):
                        related.append(item["Text"])
    except Exception as exc:
        return {
            "ok": True,
            "query": cleaned,
            "search_url": search_url,
            "summary": "",
            "note": f"Instant search unavailable ({exc}); use search_url.",
        }

    return {
        "ok": True,
        "query": cleaned,
        "summary": summary or (related[0] if related else "No instant summary found."),
        "related": related,
        "search_url": search_url,
    }
