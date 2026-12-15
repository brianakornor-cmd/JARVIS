"""Time, live weather (no API key required), and async reminders/alarms."""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from typing import Any, Awaitable, Callable

import httpx

from config import settings


@dataclass
class Reminder:
    id: str
    message: str
    created_at: str
    trigger_at: str
    delay_seconds: int
    fired: bool = False


class ReminderManager:
    """In-memory async reminder scheduler with WebSocket broadcast callback."""

    def __init__(self) -> None:
        self._reminders: dict[str, Reminder] = {}
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._on_fire: Callable[[dict[str, Any]], Awaitable[None]] | None = None

    def set_callback(self, callback: Callable[[dict[str, Any]], Awaitable[None]]) -> None:
        self._on_fire = callback

    def schedule(self, message: str, delay_seconds: int) -> dict[str, Any]:
        delay = max(1, int(delay_seconds))
        now = datetime.now()
        trigger_dt = now + timedelta(seconds=delay)
        rid = uuid.uuid4().hex[:8]
        reminder = Reminder(
            id=rid,
            message=message.strip() or "Reminder",
            created_at=now.isoformat(timespec="seconds"),
            trigger_at=trigger_dt.isoformat(timespec="seconds"),
            delay_seconds=delay,
        )
        self._reminders[rid] = reminder

        try:
            loop = asyncio.get_running_loop()
            self._tasks[rid] = loop.create_task(self._wait_and_fire(rid, delay))
        except RuntimeError:
            # Outside an active event loop (e.g., unit tests calling synchronously)
            pass

        return {"ok": True, "reminder": asdict(reminder)}

    async def _wait_and_fire(self, rid: str, delay: int) -> None:
        try:
            await asyncio.sleep(delay)
            reminder = self._reminders.get(rid)
            if reminder and not reminder.fired:
                reminder.fired = True
                if self._on_fire:
                    await self._on_fire(asdict(reminder))
        except asyncio.CancelledError:
            return

    def list_active(self) -> list[dict[str, Any]]:
        return [asdict(r) for r in self._reminders.values() if not r.fired]

    def cancel(self, reminder_id: str) -> dict[str, Any]:
        rid = reminder_id.strip()
        if rid not in self._reminders:
            return {"ok": False, "error": f"Reminder '{rid}' not found."}
        task = self._tasks.pop(rid, None)
        if task:
            task.cancel()
        self._reminders.pop(rid, None)
        return {"ok": True, "cancelled": rid}


reminder_manager = ReminderManager()


def get_current_time() -> dict[str, Any]:
    """Return current local date, day of week, and time."""
    now = datetime.now()
    return {
        "ok": True,
        "time": now.strftime("%I:%M %p").lstrip("0"),
        "date": now.strftime("%A, %B %d, %Y"),
        "iso": now.isoformat(timespec="seconds"),
    }


async def get_weather(city: str | None = None) -> dict[str, Any]:
    """Fetch current weather for a city using wttr.in (free, no API key needed)."""
    target_city = (city or settings.default_city or "Accra").strip()
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                f"https://wttr.in/{target_city}",
                params={"format": "j1"},
                headers={"User-Agent": "JARVIS-Assistant/1.0"},
            )
            if resp.status_code != 200:
                return {"ok": False, "error": f"Weather service returned HTTP {resp.status_code}."}
            data = resp.json()
            current = data["current_condition"][0]
            area = data.get("nearest_area", [{}])[0]
            resolved_city = (area.get("areaName", [{}])[0].get("value") or target_city)
            country = area.get("country", [{}])[0].get("value", "")
            desc = current.get("weatherDesc", [{}])[0].get("value", "Unknown")
            return {
                "ok": True,
                "city": resolved_city,
                "country": country,
                "temperature_c": current.get("temp_C"),
                "feels_like_c": current.get("FeelsLikeC"),
                "humidity": current.get("humidity"),
                "wind_kmph": current.get("windspeedKmph"),
                "condition": desc,
            }
    except Exception as exc:
        return {"ok": False, "error": f"Could not fetch weather for '{target_city}': {exc}"}


def set_reminder(message: str, delay_seconds: int) -> dict[str, Any]:
    """Schedule a reminder or alarm after delay_seconds."""
    return reminder_manager.schedule(message=message, delay_seconds=delay_seconds)


def list_reminders() -> dict[str, Any]:
    """List all active upcoming reminders."""
    active = reminder_manager.list_active()
    return {"ok": True, "count": len(active), "reminders": active}


def cancel_reminder(reminder_id: str) -> dict[str, Any]:
    """Cancel an active reminder by ID."""
    return reminder_manager.cancel(reminder_id)
