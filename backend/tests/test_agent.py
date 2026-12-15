"""Unit & API tests for the J.A.R.V.I.S. / E.D.I.T.H. backend."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from main import app  # noqa: E402
from tools.files_and_shell import create_file, create_folder, read_file, run_shell_command  # noqa: E402
from tools.registry import TOOL_DEFINITIONS, TOOL_HANDLERS  # noqa: E402

client = TestClient(app)


def test_tool_registry_integrity() -> None:
    schema_names = {t["name"] for t in TOOL_DEFINITIONS}
    handler_names = set(TOOL_HANDLERS.keys())
    assert schema_names == handler_names
    assert len(schema_names) >= 18


def test_health_and_telemetry_endpoints() -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["tools_count"] >= 18

    tel = client.get("/api/telemetry")
    assert tel.status_code == 200
    assert "cpu_percent" in tel.json()
    assert "memory_percent" in tel.json()


def test_local_router_time_and_system_status() -> None:
    r_time = client.post("/api/chat", json={"message": "Hey Jarvis, what time is it?"})
    assert r_time.status_code == 200
    data = r_time.json()
    assert data["tool_calls"][0]["name"] == "get_current_time"
    assert "It is" in data["reply"]

    r_sys = client.post("/api/chat", json={"message": "check battery and cpu"})
    assert r_sys.status_code == 200
    assert r_sys.json()["tool_calls"][0]["name"] == "get_system_status"


def test_reminder_lifecycle() -> None:
    res = client.post("/api/chat", json={"message": "remind me in 5 minutes to drink water"})
    assert res.status_code == 200
    calls = res.json()["tool_calls"]
    assert calls[0]["name"] == "set_reminder"
    rid = calls[0]["result"]["reminder"]["id"]

    listed = client.get("/api/reminders").json()
    assert any(r["id"] == rid for r in listed["reminders"])

    deleted = client.delete(f"/api/reminders/{rid}")
    assert deleted.status_code == 200


def test_file_tools_and_shell_safety(tmp_path: Path) -> None:
    folder = tmp_path / "jarvis_demo"
    assert create_folder(str(folder))["ok"] is True
    assert folder.is_dir()

    file_path = folder / "note.txt"
    assert create_file(str(file_path), "Hello Stark")["ok"] is True
    read_res = read_file(str(file_path))
    assert read_res["ok"] is True
    assert read_res["content"] == "Hello Stark"

    blocked = run_shell_command("rm -rf /")
    assert blocked["ok"] is False
    assert blocked.get("blocked") is True
