"""Multi-provider AI agent with native tool-calling (Gemini, OpenAI, Claude) + Local Command Router."""

from __future__ import annotations

import json
import re
from typing import Any, Awaitable, Callable

import httpx

from config import settings
from tools.apps_and_web import WEBSITES, WINDOWS_APPS
from tools.registry import TOOL_DEFINITIONS, execute_tool
from tools.vision import analyze_image_with_llm

EventCallback = Callable[[dict[str, Any]], Awaitable[None]]


def _build_system_prompt(persona: str | None = None) -> str:
    name = (persona or settings.assistant_name or "J.A.R.V.I.S.").strip()
    return (
        f"You are {name}, an intelligent, calm, and capable personal AI voice assistant "
        "inspired by Iron Man's J.A.R.V.I.S. / E.D.I.T.H. and Siri. "
        "You can execute real actions on the user's computer using your tools: opening apps and websites, "
        "playing music/videos, controlling volume and brightness, checking battery/CPU/RAM, taking screenshots, "
        "managing files and folders, running safe commands, searching the web, checking live weather, "
        "setting reminders/alarms, and analyzing the user's screen or camera. "
        "Always use a tool whenever the user asks you to perform an action or check live info. "
        "Keep spoken responses concise, crisp, and natural (1-3 sentences unless the user asks for detail), "
        "avoid markdown clutter like asterisks or bullet lists when a short spoken sentence works better."
    )


class JarvisAgent:
    """Stateful conversational voice & automation agent."""

    def __init__(self) -> None:
        self.history: list[dict[str, str]] = []
        self.max_history = 20

    def clear_history(self) -> None:
        self.history.clear()

    def _remember(self, role: str, content: str) -> None:
        self.history.append({"role": role, "content": content})
        if len(self.history) > self.max_history:
            self.history = self.history[-self.max_history :]

    async def process(
        self,
        user_text: str,
        *,
        image_base64: str | None = None,
        persona: str | None = None,
        on_event: EventCallback | None = None,
    ) -> dict[str, Any]:
        """Process a user voice/text turn, execute tools as needed, and return reply + tool logs."""
        cleaned = user_text.strip()
        if not cleaned and not image_base64:
            return {"reply": "I'm listening. What can I do for you?", "tool_calls": [], "provider": "local"}

        tool_logs: list[dict[str, Any]] = []

        # Direct webcam/image vision path
        if image_base64:
            prompt = cleaned or "Describe what you see in this image concisely."
            if on_event:
                await on_event({"type": "tool_call", "name": "vision_analysis", "arguments": {"prompt": prompt}})
            vis_res = await analyze_image_with_llm(image_base64, prompt)
            tool_logs.append({"name": "vision_analysis", "arguments": {"prompt": prompt}, "result": vis_res})
            if on_event:
                await on_event({"type": "tool_result", "name": "vision_analysis", "result": vis_res})
            reply = vis_res.get("analysis") if vis_res.get("ok") else vis_res.get("error", "Vision analysis failed.")
            self._remember("user", f"[Image attached] {prompt}")
            self._remember("assistant", reply)
            return {
                "reply": reply,
                "tool_calls": tool_logs,
                "provider": vis_res.get("provider", settings.resolve_ai_provider()),
            }

        provider = settings.resolve_ai_provider()
        system_prompt = _build_system_prompt(persona)

        try:
            if provider == "gemini":
                reply = await self._run_gemini(cleaned, system_prompt, tool_logs, on_event)
            elif provider == "openai":
                reply = await self._run_openai(cleaned, system_prompt, tool_logs, on_event)
            elif provider == "anthropic":
                reply = await self._run_anthropic(cleaned, system_prompt, tool_logs, on_event)
            else:
                reply = await self._run_local_router(cleaned, tool_logs, on_event)
        except Exception as exc:
            # Graceful fallback to local router if external API errors
            fallback_reply = await self._run_local_router(cleaned, tool_logs, on_event)
            reply = f"{fallback_reply} (Note: {provider} API error: {exc})"

        self._remember("user", cleaned)
        self._remember("assistant", reply)
        return {"reply": reply, "tool_calls": tool_logs, "provider": provider}

    async def _invoke_tool(
        self,
        name: str,
        arguments: dict[str, Any],
        tool_logs: list[dict[str, Any]],
        on_event: EventCallback | None,
    ) -> dict[str, Any]:
        if on_event:
            await on_event({"type": "tool_call", "name": name, "arguments": arguments})
        result = await execute_tool(name, arguments)
        tool_logs.append({"name": name, "arguments": arguments, "result": result})
        if on_event:
            await on_event({"type": "tool_result", "name": name, "result": result})
        return result

    # ------------------------------------------------------------------
    # Provider 1: Google Gemini (REST with function calling)
    # ------------------------------------------------------------------
    async def _run_gemini(
        self,
        user_text: str,
        system_prompt: str,
        tool_logs: list[dict[str, Any]],
        on_event: EventCallback | None,
    ) -> str:
        url = settings.gemini_generate_url()
        declarations = [
            {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["parameters"],
            }
            for t in TOOL_DEFINITIONS
        ]

        contents: list[dict[str, Any]] = []
        for msg in self.history[-10:]:
            contents.append(
                {
                    "role": "model" if msg["role"] == "assistant" else "user",
                    "parts": [{"text": msg["content"]}],
                }
            )
        contents.append({"role": "user", "parts": [{"text": user_text}]})

        async with httpx.AsyncClient(timeout=30.0) as client:
            for _ in range(5):
                payload = {
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": contents,
                    "tools": [{"function_declarations": declarations}],
                }
                resp = await client.post(url, params={"key": settings.gemini_api_key}, json=payload)
                resp.raise_for_status()
                data = resp.json()
                parts = data["candidates"][0]["content"].get("parts", [])
                contents.append({"role": "model", "parts": parts})

                fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]
                if not fn_calls:
                    text = "".join(p.get("text", "") for p in parts).strip()
                    return text or "Done."

                fn_responses = []
                for call in fn_calls:
                    name = call["name"]
                    args = call.get("args", {}) or {}
                    result = await self._invoke_tool(name, args, tool_logs, on_event)
                    fn_responses.append(
                        {"functionResponse": {"name": name, "response": {"result": result}}}
                    )
                contents.append({"role": "user", "parts": fn_responses})

        return "Completed the requested actions."

    # ------------------------------------------------------------------
    # Provider 2: OpenAI (Chat Completions with tools)
    # ------------------------------------------------------------------
    async def _run_openai(
        self,
        user_text: str,
        system_prompt: str,
        tool_logs: list[dict[str, Any]],
        on_event: EventCallback | None,
    ) -> str:
        tools = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in TOOL_DEFINITIONS
        ]
        messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        messages.extend(self.history[-10:])
        messages.append({"role": "user", "content": user_text})

        async with httpx.AsyncClient(timeout=30.0) as client:
            for _ in range(5):
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    json={"model": settings.openai_model, "messages": messages, "tools": tools},
                )
                resp.raise_for_status()
                msg = resp.json()["choices"][0]["message"]
                messages.append(msg)

                tool_calls = msg.get("tool_calls") or []
                if not tool_calls:
                    return (msg.get("content") or "Done.").strip()

                for tc in tool_calls:
                    name = tc["function"]["name"]
                    try:
                        args = json.loads(tc["function"].get("arguments") or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    result = await self._invoke_tool(name, args, tool_logs, on_event)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc["id"],
                            "content": json.dumps(result),
                        }
                    )

        return "Completed the requested actions."

    # ------------------------------------------------------------------
    # Provider 3: Anthropic Claude (Messages API with tools)
    # ------------------------------------------------------------------
    async def _run_anthropic(
        self,
        user_text: str,
        system_prompt: str,
        tool_logs: list[dict[str, Any]],
        on_event: EventCallback | None,
    ) -> str:
        tools = [
            {
                "name": t["name"],
                "description": t["description"],
                "input_schema": t["parameters"],
            }
            for t in TOOL_DEFINITIONS
        ]
        messages: list[dict[str, Any]] = list(self.history[-10:])
        messages.append({"role": "user", "content": user_text})

        async with httpx.AsyncClient(timeout=30.0) as client:
            for _ in range(5):
                resp = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": settings.anthropic_api_key,
                        "anthropic-version": "2023-06-01",
                    },
                    json={
                        "model": settings.anthropic_model,
                        "max_tokens": 700,
                        "system": system_prompt,
                        "messages": messages,
                        "tools": tools,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                content = data.get("content", [])
                messages.append({"role": "assistant", "content": content})

                tool_uses = [b for b in content if b.get("type") == "tool_use"]
                if not tool_uses:
                    text = "".join(b.get("text", "") for b in content if b.get("type") == "text").strip()
                    return text or "Done."

                tool_results = []
                for tu in tool_uses:
                    result = await self._invoke_tool(tu["name"], tu.get("input", {}), tool_logs, on_event)
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": tu["id"],
                            "content": json.dumps(result),
                        }
                    )
                messages.append({"role": "user", "content": tool_results})

        return "Completed the requested actions."

    # ------------------------------------------------------------------
    # Zero-Key Local Command Router (works immediately out of the box!)
    # ------------------------------------------------------------------
    async def _run_local_router(
        self,
        user_text: str,
        tool_logs: list[dict[str, Any]],
        on_event: EventCallback | None,
    ) -> str:
        low = user_text.lower().strip()

        # Strip leading wake word if spoken
        for wake in ("hey jarvis", "hey edith", "jarvis", "edith"):
            if low.startswith(wake):
                low = low[len(wake) :].lstrip(" ,.!?")
                user_text = user_text[len(wake) :].lstrip(" ,.!?")
                break

        # 1. Time / Date
        if any(k in low for k in ("what time", "current time", "what's the time", "what date", "today's date")):
            res = await self._invoke_tool("get_current_time", {}, tool_logs, on_event)
            return f"It is {res['time']} on {res['date']}."

        # 2. Weather
        m_weather = re.search(r"weather(?:\s+in\s+([a-zA-Z\s]+))?", low)
        if m_weather:
            city = m_weather.group(1).strip() if m_weather.group(1) else None
            res = await self._invoke_tool("get_weather", {"city": city} if city else {}, tool_logs, on_event)
            if res.get("ok"):
                return (
                    f"In {res['city']}, it's currently {res['temperature_c']}°C "
                    f"and {res['condition'].lower()}, with {res['humidity']}% humidity."
                )
            return res.get("error", "I couldn't fetch the weather right now.")

        # 3. Battery / System status
        if any(k in low for k in ("battery", "system status", "cpu", "ram", "memory", "diagnostics")):
            res = await self._invoke_tool("get_system_status", {}, tool_logs, on_event)
            bat = res.get("battery")
            bat_str = (
                f"Battery is at {bat['percent']}% ({'charging' if bat['plugged_in'] else 'on battery'}). "
                if bat
                else ""
            )
            return (
                f"{bat_str}CPU is at {res['cpu_percent']}%, RAM at {res['memory_percent']}% "
                f"({res['memory_used_gb']} of {res['memory_total_gb']} GB)."
            )

        # 4. Volume controls
        if "mute" in low and "unmute" not in low:
            await self._invoke_tool("control_volume", {"action": "mute"}, tool_logs, on_event)
            return "Audio muted."
        if "unmute" in low:
            await self._invoke_tool("control_volume", {"action": "unmute"}, tool_logs, on_event)
            return "Audio unmuted."
        m_vol = re.search(r"volume\s+(?:to\s+)?(\d+)", low)
        if m_vol:
            lvl = int(m_vol.group(1))
            await self._invoke_tool("control_volume", {"action": "set", "level": lvl}, tool_logs, on_event)
            return f"Volume set to {max(0, min(100, lvl))}%."
        if "volume up" in low or "turn up" in low or "increase volume" in low:
            await self._invoke_tool("control_volume", {"action": "up", "level": 10}, tool_logs, on_event)
            return "Turning the volume up."
        if "volume down" in low or "turn down" in low or "decrease volume" in low:
            await self._invoke_tool("control_volume", {"action": "down", "level": 10}, tool_logs, on_event)
            return "Turning the volume down."

        # 5. Brightness
        m_bright = re.search(r"brightness\s+(?:to\s+)?(\d+)", low)
        if m_bright:
            lvl = int(m_bright.group(1))
            res = await self._invoke_tool("set_brightness", {"level": lvl}, tool_logs, on_event)
            return f"Display brightness set to {res.get('brightness', lvl)}%." if res.get("ok") else res.get("error", "")

        # 6. Screenshot / Screen Vision
        if "what's on my screen" in low or "analyze screen" in low or "look at my screen" in low:
            res = await self._invoke_tool("analyze_screen", {"question": user_text}, tool_logs, on_event)
            return res.get("analysis") if res.get("ok") else res.get("error", "Could not analyze screen.")
        if "screenshot" in low or "capture screen" in low:
            res = await self._invoke_tool("take_screenshot", {}, tool_logs, on_event)
            return f"Screenshot saved to {res['filename']}." if res.get("ok") else res.get("error", "")

        # 7. Reminders & Alarms
        m_rem = re.search(
            r"(?:remind me|set (?:a |an )?(?:reminder|alarm|timer))\s+(?:in\s+)?(\d+)\s*(second|sec|minute|min|hour|hr)s?(?:\s+(?:to|for)\s+(.+))?",
            low,
        )
        if m_rem:
            amount = int(m_rem.group(1))
            unit = m_rem.group(2)
            msg = (m_rem.group(3) or "Time's up!").strip()
            mult = 3600 if unit.startswith("h") else (60 if unit.startswith("m") else 1)
            res = await self._invoke_tool(
                "set_reminder", {"message": msg, "delay_seconds": amount * mult}, tool_logs, on_event
            )
            return f"Reminder set for {amount} {unit}(s) from now: {msg}."
        if "list reminders" in low or "my reminders" in low:
            res = await self._invoke_tool("list_reminders", {}, tool_logs, on_event)
            if not res["count"]:
                return "You have no active reminders."
            summary = "; ".join(f"{r['message']} (at {r['trigger_at'].split('T')[-1]})" for r in res["reminders"])
            return f"Active reminders: {summary}."

        # 8. Play music / YouTube
        m_play = re.match(r"play\s+(.+?)(?:\s+on\s+(youtube|spotify))?$", low)
        if m_play:
            query = m_play.group(1).strip()
            plat = m_play.group(2) or "youtube"
            res = await self._invoke_tool(
                "play_music_or_video", {"query": query, "platform_name": plat}, tool_logs, on_event
            )
            return f"Playing {query} on {plat.title()}."

        # 9. Create folder / file
        m_folder = re.search(r"(?:create|make)\s+(?:a\s+)?folder\s+(?:named\s+|called\s+)?(.+)", user_text, re.I)
        if m_folder:
            folder = m_folder.group(1).strip().strip("'\"")
            res = await self._invoke_tool("create_folder", {"path": folder}, tool_logs, on_event)
            return f"Folder created at {res['path']}." if res.get("ok") else res.get("error", "")

        # 10. Open website or application
        m_open = re.match(r"(?:open|launch|start)\s+(.+)", low)
        if m_open:
            target = m_open.group(1).strip()
            if target in WEBSITES or "." in target or target.startswith("http"):
                res = await self._invoke_tool("open_website", {"site": target}, tool_logs, on_event)
                return f"Opening {res['url']}."
            if target in WINDOWS_APPS:
                res = await self._invoke_tool("open_application", {"app_name": target}, tool_logs, on_event)
                return f"Launching {target}." if res.get("ok") else res.get("error", "")
            # Default: try application first if single word, else website
            res = await self._invoke_tool("open_application", {"app_name": target}, tool_logs, on_event)
            return f"Opening {target}." if res.get("ok") else res.get("error", "")

        # 11. Web search
        m_search = re.match(r"(?:search(?:\s+for)?|google|look up)\s+(.+)", low)
        if m_search:
            q = m_search.group(1).strip()
            res = await self._invoke_tool("web_search", {"query": q, "open_in_browser": True}, tool_logs, on_event)
            return res.get("summary") or f"Opened search results for {q}."

        # 12. Greetings / Help
        if low in {"hi", "hello", "hey", "good morning", "good afternoon", "good evening", "are you there"}:
            return f"At your service. All systems are online—just tell me what you need."

        return (
            "I'm running in Local Command Mode (no AI API key configured yet). "
            "Try commands like 'open YouTube', 'play Afrobeats', 'set volume to 50', "
            "'check battery', 'weather in Accra', 'remind me in 1 minute to stretch', "
            "or add a Gemini, OpenAI, or Claude key in .env for full conversational intelligence."
        )


agent = JarvisAgent()
