# JARVIS
AI AGENT ASSISTANCE. PRJECT WORK BY DR.GYASI

# J.A.R.V.I.S. — Personal AI Voice & Automation Assistant

A full-stack personal AI assistant combining a real-time conversational avatar interface with a Python desktop automation backend.

## Features

- **Bidirectional Voice & Avatar Interface:** Real-time speech-to-speech interaction powered by ElevenLabs AI Agents and React (`AvatarView`).
- **Intelligent Reasoning:** Powered by Anthropic's Claude API for multi-step reasoning, context retention, and natural responses.
- **System & Desktop Automation:** Local Python backend capable of executing OS-level tasks (creating folders, launching apps, managing files) and browser automation.
- **Modular Architecture:** Decoupled frontend and backend so voice, reasoning, and automation tools can be upgraded independently.

## Tech Stack

- **Frontend:** React, TypeScript, Vite, `@elevenlabs/react`
- **Backend:** Python 3.12+, Anthropic Claude API, ElevenLabs SDK
- **Environment:** Windows / PowerShell

## Project Structure

```text
jarvis-assistant/
├── frontend/               # React + TypeScript + Vite UI
│   ├── src/
│   │   └── AvatarView.tsx  # Interactive holographic/avatar voice view
│   └── package.json
├── backend/                # Python automation & reasoning engine
│   ├── main.py             # Entry point & assistant loop
│   ├── automation.py       # OS and browser automation tools
│   └── requirements.txt
├── .env                    # API keys (ignored by Git)
├── .gitignore
└── README.md
