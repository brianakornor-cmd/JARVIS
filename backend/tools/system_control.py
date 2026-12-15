"""System controls: telemetry, volume, brightness, and screenshots (Windows-first)."""

from __future__ import annotations

import base64
import io
import platform
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

import psutil

from config import CAPTURES_DIR

IS_WINDOWS = platform.system().lower() == "windows"


def get_system_status() -> dict[str, Any]:
    """Return live CPU, RAM, disk, battery, and OS telemetry."""
    cpu_percent = psutil.cpu_percent(interval=0.1)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage(str(Path.home().anchor or "/"))
    battery = psutil.sensors_battery()

    battery_info: dict[str, Any] | None = None
    if battery is not None:
        battery_info = {
            "percent": round(battery.percent),
            "plugged_in": bool(battery.power_plugged),
            "secs_left": battery.secsleft if battery.secsleft not in (-1, -2) else None,
        }

    return {
        "ok": True,
        "os": f"{platform.system()} {platform.release()}",
        "cpu_percent": round(cpu_percent, 1),
        "memory_percent": round(mem.percent, 1),
        "memory_used_gb": round(mem.used / (1024**3), 2),
        "memory_total_gb": round(mem.total / (1024**3), 2),
        "disk_percent": round(disk.percent, 1),
        "battery": battery_info,
    }


def control_volume(action: str = "set", level: int | None = None) -> dict[str, Any]:
    """Adjust system volume on Windows (up, down, mute, unmute, or set 0-100)."""
    act = action.strip().lower()
    if level is not None:
        level = max(0, min(100, int(level)))

    if not IS_WINDOWS:
        return {
            "ok": True,
            "action": act,
            "level": level,
            "note": f"Volume control simulated on {platform.system()}; runs natively on Windows.",
        }

    try:
        if act in {"mute", "unmute"}:
            ps = "(New-Object -ComObject WScript.Shell).SendKeys([char]173)"
        elif act == "up":
            steps = max(1, (level or 10) // 2)
            ps = (
                "$w = New-Object -ComObject WScript.Shell; "
                f"1..{steps} | ForEach-Object {{ $w.SendKeys([char]175) }}"
            )
        elif act == "down":
            steps = max(1, (level or 10) // 2)
            ps = (
                "$w = New-Object -ComObject WScript.Shell; "
                f"1..{steps} | ForEach-Object {{ $w.SendKeys([char]174) }}"
            )
        elif act == "set" and level is not None:
            # Reset to 0 then step up to approximate percentage (2% per key press)
            steps = level // 2
            ps = (
                "$w = New-Object -ComObject WScript.Shell; "
                "1..50 | ForEach-Object { $w.SendKeys([char]174) }; "
                f"if ({steps} -gt 0) {{ 1..{steps} | ForEach-Object {{ $w.SendKeys([char]175) }} }}"
            )
        else:
            return {"ok": False, "error": f"Unsupported volume action '{act}'."}

        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, timeout=10)
        return {"ok": True, "action": act, "level": level}
    except Exception as exc:
        return {"ok": False, "error": f"Failed to adjust volume: {exc}"}


def set_brightness(level: int) -> dict[str, Any]:
    """Set display brightness (0-100) using Windows WMI."""
    clamped = max(0, min(100, int(level)))

    if not IS_WINDOWS:
        return {
            "ok": True,
            "brightness": clamped,
            "note": f"Brightness control simulated on {platform.system()}; runs natively on Windows.",
        }

    try:
        ps = (
            "(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods)"
            f".WmiSetBrightness(1, {clamped})"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, timeout=8)
        return {"ok": True, "brightness": clamped}
    except Exception as exc:
        return {"ok": False, "error": f"Could not set brightness (external monitors may not support WMI): {exc}"}


def take_screenshot(filename: str | None = None, include_base64: bool = False) -> dict[str, Any]:
    """Capture the current screen and save it under backend/captures/."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = (filename or f"screenshot_{stamp}.png").strip()
    if not safe_name.lower().endswith(".png"):
        safe_name += ".png"
    safe_name = Path(safe_name).name
    out_path = CAPTURES_DIR / safe_name

    try:
        from PIL import ImageGrab

        img = ImageGrab.grab()
        img.save(out_path, format="PNG")
        result: dict[str, Any] = {
            "ok": True,
            "path": str(out_path),
            "filename": safe_name,
            "size": {"width": img.width, "height": img.height},
        }
        if include_base64:
            buf = io.BytesIO()
            img.thumbnail((1280, 720))
            img.save(buf, format="JPEG", quality=80)
            result["image_base64"] = base64.b64encode(buf.getvalue()).decode("ascii")
        return result
    except Exception as exc:
        return {
            "ok": False,
            "error": f"Screenshot unavailable in this display environment: {exc}",
        }
