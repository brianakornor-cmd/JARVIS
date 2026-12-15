"""Unified tool registry and JSON schema definitions for multi-provider tool calling."""

from __future__ import annotations

import inspect
from typing import Any, Callable

from tools.apps_and_web import open_application, open_website, play_music_or_video, web_search
from tools.files_and_shell import (
    create_file,
    create_folder,
    list_directory,
    read_file,
    run_shell_command,
    search_files,
)
from tools.system_control import control_volume, get_system_status, set_brightness, take_screenshot
from tools.time_and_weather import (
    cancel_reminder,
    get_current_time,
    get_weather,
    list_reminders,
    set_reminder,
)
from tools.vision import analyze_screen

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "open_application",
        "description": "Launch a desktop application on the user's computer (e.g. Chrome, Notepad, Calculator, VS Code, Spotify, Settings, File Explorer).",
        "parameters": {
            "type": "object",
            "properties": {
                "app_name": {"type": "string", "description": "Name of the application to open."}
            },
            "required": ["app_name"],
        },
    },
    {
        "name": "open_website",
        "description": "Open a website or URL in the default browser (e.g. youtube, github, gmail, whatsapp, or https://example.com).",
        "parameters": {
            "type": "object",
            "properties": {
                "site": {"type": "string", "description": "Website name or full URL."}
            },
            "required": ["site"],
        },
    },
    {
        "name": "play_music_or_video",
        "description": "Play a song, artist, or video on YouTube or Spotify.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Song name, artist, or video title."},
                "platform_name": {
                    "type": "string",
                    "enum": ["youtube", "spotify"],
                    "description": "Streaming platform to open.",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "web_search",
        "description": "Search the web for facts, definitions, or live information.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query."},
                "open_in_browser": {
                    "type": "boolean",
                    "description": "Whether to also open the search results in the browser.",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_system_status",
        "description": "Check battery percentage, charging status, CPU usage, RAM usage, and disk space.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "control_volume",
        "description": "Adjust system speaker volume: set (0-100), up, down, mute, or unmute.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["set", "up", "down", "mute", "unmute"],
                },
                "level": {
                    "type": "integer",
                    "description": "Volume percentage 0-100 (for set) or step size (for up/down).",
                },
            },
            "required": ["action"],
        },
    },
    {
        "name": "set_brightness",
        "description": "Set the screen brightness percentage from 0 to 100.",
        "parameters": {
            "type": "object",
            "properties": {
                "level": {"type": "integer", "description": "Brightness percentage (0-100)."}
            },
            "required": ["level"],
        },
    },
    {
        "name": "take_screenshot",
        "description": "Take a screenshot of the current desktop screen and save it.",
        "parameters": {
            "type": "object",
            "properties": {
                "filename": {"type": "string", "description": "Optional output PNG filename."}
            },
        },
    },
    {
        "name": "list_directory",
        "description": "List files and folders inside a directory.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory path (defaults to user home)."}
            },
        },
    },
    {
        "name": "create_folder",
        "description": "Create a new folder at the specified path.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Folder path to create."}
            },
            "required": ["path"],
        },
    },
    {
        "name": "create_file",
        "description": "Create or write a text file at the specified path.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path to write."},
                "content": {"type": "string", "description": "Text content to write into the file."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "read_file",
        "description": "Read the contents of a text file.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the file to read."}
            },
            "required": ["path"],
        },
    },
    {
        "name": "search_files",
        "description": "Search for files matching a wildcard pattern inside a folder.",
        "parameters": {
            "type": "object",
            "properties": {
                "directory": {"type": "string", "description": "Directory to search in."},
                "pattern": {"type": "string", "description": "Glob pattern like '*.pdf' or '*report*'."},
            },
            "required": ["pattern"],
        },
    },
    {
        "name": "run_shell_command",
        "description": "Run a safe PowerShell (Windows) or bash command to inspect or automate system tasks.",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Shell command to execute."}
            },
            "required": ["command"],
        },
    },
    {
        "name": "get_current_time",
        "description": "Get the current local time and date.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "get_weather",
        "description": "Get live weather conditions and temperature for a city.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "City name (optional, defaults to configured city)."}
            },
        },
    },
    {
        "name": "set_reminder",
        "description": "Set an alarm or reminder that triggers after a delay in seconds.",
        "parameters": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "What to remind the user about."},
                "delay_seconds": {"type": "integer", "description": "Number of seconds from now to fire the reminder."},
            },
            "required": ["message", "delay_seconds"],
        },
    },
    {
        "name": "list_reminders",
        "description": "List all active upcoming reminders and alarms.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "cancel_reminder",
        "description": "Cancel an active reminder by its ID.",
        "parameters": {
            "type": "object",
            "properties": {
                "reminder_id": {"type": "string", "description": "Reminder ID to cancel."}
            },
            "required": ["reminder_id"],
        },
    },
    {
        "name": "analyze_screen",
        "description": "Capture the user's current screen and visually analyze it to answer a question.",
        "parameters": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "Question about what is on the screen."}
            },
        },
    },
]

TOOL_HANDLERS: dict[str, Callable[..., Any]] = {
    "open_application": open_application,
    "open_website": open_website,
    "play_music_or_video": play_music_or_video,
    "web_search": web_search,
    "get_system_status": get_system_status,
    "control_volume": control_volume,
    "set_brightness": set_brightness,
    "take_screenshot": take_screenshot,
    "list_directory": list_directory,
    "create_folder": create_folder,
    "create_file": create_file,
    "read_file": read_file,
    "search_files": search_files,
    "run_shell_command": run_shell_command,
    "get_current_time": get_current_time,
    "get_weather": get_weather,
    "set_reminder": set_reminder,
    "list_reminders": list_reminders,
    "cancel_reminder": cancel_reminder,
    "analyze_screen": analyze_screen,
}


async def execute_tool(name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    """Execute a registered tool by name (supports both sync and async tools)."""
    handler = TOOL_HANDLERS.get(name)
    if not handler:
        return {"ok": False, "error": f"Unknown tool: {name}"}
    args = arguments or {}
    try:
        result = handler(**args)
        if inspect.isawaitable(result):
            result = await result
        return result
    except TypeError as exc:
        return {"ok": False, "error": f"Invalid arguments for {name}: {exc}"}
    except Exception as exc:
        return {"ok": False, "error": f"Tool '{name}' failed: {exc}"}
