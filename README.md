# J.A.R.V.I.S. / E.D.I.T.H. — Personal AI Voice & Automation Assistant

> AI Agent Assistance — Project Work by Dr. Gyasi

A full-stack personal AI voice & desktop automation assistant inspired by Iron Man's **J.A.R.V.I.S. / E.D.I.T.H.** and **Siri**, built for **Windows (PowerShell)** with a sleek React optical HUD and a modular Python FastAPI agent backend.

## Features

- **Hands-Free Voice & Push-to-Talk HUD (`AvatarView`):** Click the interactive holographic orb, press `Space`, or toggle **Wake Word Mode** (*"Hey Jarvis"* / *"Hey Edith"*).
- **Flexible AI Brain (Multi-Provider + Zero-Key Local Mode):**
  - Works **immediately out of the box** in Local Command Mode (no API key required for core commands).
  - Add a **Gemini** (`GEMINI_API_KEY`), **OpenAI** (`OPENAI_API_KEY`), or **Anthropic Claude** (`ANTHROPIC_API_KEY`) key in `.env` for full conversational reasoning, multi-step planning, and **Vision**.
- **Flexible Voice Output:** Free instant **Browser Speech**, free neural **Microsoft Edge TTS** (`en-GB-RyanNeural` / `en-US-AriaNeural`), or optional **ElevenLabs**.
- **20+ Built-In Desktop & Web Automation Tools:**
  - **Apps, Websites & Media:** Launch Windows apps (`Chrome`, `VS Code`, `Spotify`, `Notepad`, `Calculator`, `Settings`, etc.), open websites, play music/videos on YouTube & Spotify, and search the web.
  - **System Controls:** Live CPU/RAM/Battery telemetry, volume control (`set`, `up`, `down`, `mute`), display brightness, and desktop screenshots.
  - **Files & Commands:** List/search files, create folders & files, read files, and run safety-guarded PowerShell commands.
  - **Time, Weather & Reminders:** Current time/date, live weather (no API key needed), and real-time background reminders/alarms with voice & HUD alerts.
  - **Optical Vision:** Capture your webcam or desktop screen and ask the assistant what it sees.

## Project Structure

```text
JARVIS/
├── frontend/                   # React + TypeScript + Vite holographic voice HUD
│   ├── src/
│   │   ├── components/
│   │   │   ├── AvatarView.tsx  # Interactive holographic voice orb
│   │   │   └── VisionModal.tsx # Webcam capture modal
│   │   ├── hooks/useVoice.ts   # Web Speech push-to-talk, wake word & TTS
│   │   ├── App.tsx
│   │   └── index.css
│   └── package.json
├── backend/                    # Python FastAPI + WebSocket AI agent
│   ├── main.py                 # FastAPI server + WebSocket + SPA host
│   ├── agent.py                # Gemini / OpenAI / Claude tool-calling + Local Router
│   ├── config.py               # .env configuration loader
│   ├── tts.py                  # Edge TTS & ElevenLabs speech synthesis
│   ├── tools/
│   │   ├── apps_and_web.py     # Windows app launcher, websites, YouTube/Spotify, search
│   │   ├── system_control.py   # Telemetry, volume, brightness, screenshots
│   │   ├── files_and_shell.py  # File/folder tools + guarded PowerShell runner
│   │   ├── time_and_weather.py # Time, live weather, async reminders
│   │   ├── vision.py           # Screen & webcam multimodal analysis
│   │   └── registry.py         # Unified tool schemas & dispatcher
│   ├── tests/test_agent.py
│   └── requirements.txt
├── start_jarvis.bat            # Double-click Windows launcher
├── start_jarvis.ps1            # PowerShell setup & launch script
├── .env.example                # API key & voice configuration template
└── README.md
```

## Quick Start on Windows

### Prerequisites
- **Python 3.11+** (`python --version`)
- **Node.js 18+** (`node --version`)
- **Chrome or Microsoft Edge** (recommended for built-in microphone voice recognition)

### One-Click Launch
1. Double-click **`start_jarvis.bat`** (or run `.\start_jarvis.ps1` in PowerShell).
2. It will automatically create `.env`, set up `.venv`, install dependencies, build the frontend, and open **http://127.0.0.1:8000** in your browser.

### Optional: Enable Full Conversational AI & Vision
1. Open the generated `.env` file in the project root.
2. Paste any **one** API key (Google Gemini offers a generous free tier):
   ```env
   GEMINI_API_KEY=your_key_here
   # or OPENAI_API_KEY=your_key_here
   # or ANTHROPIC_API_KEY=your_key_here
   ```
3. Restart `start_jarvis.bat`.

## Example Voice Commands
- *"Hey Jarvis, open YouTube"*
- *"Play Afrobeats on YouTube"*
- *"Set volume to 50"* / *"Mute"* / *"Set brightness to 80"*
- *"Check battery and CPU"*
- *"What's the weather in Accra?"*
- *"Remind me in 5 minutes to take a break"*
- *"Create a folder called Projects"*
- *"Take a screenshot"* / *"What's on my screen right now?"*
