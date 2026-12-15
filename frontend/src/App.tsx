import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Battery,
  Bell,
  Camera,
  Cpu,
  Ear,
  Monitor,
  Send,
  Settings,
  Trash2,
  Volume2,
  VolumeX,
  Wrench,
  X,
} from "lucide-react";
import { AvatarView } from "./components/AvatarView";
import { VisionModal } from "./components/VisionModal";
import { useVoice } from "./hooks/useVoice";
import type {
  AssistantState,
  ChatMessage,
  HealthInfo,
  ReminderItem,
  TTSMode,
  TelemetryData,
  ToolCallLog,
} from "./types";

const QUICK_COMMANDS = [
  "What time is it?",
  "Check battery and CPU",
  "Weather in Accra",
  "Open YouTube",
  "Play Afrobeats on YouTube",
  "Remind me in 1 minute to stretch",
];

function nowLabel(): string {
  return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export const App: React.FC = () => {
  const [connected, setConnected] = useState(false);
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [telemetry, setTelemetry] = useState<TelemetryData | null>(null);

  const [persona, setPersona] = useState<"J.A.R.V.I.S." | "E.D.I.T.H.">("J.A.R.V.I.S.");
  const [ttsMode, setTtsMode] = useState<TTSMode>("browser");
  const [voiceOutputEnabled, setVoiceOutputEnabled] = useState(true);
  const [wakeWordEnabled, setWakeWordEnabled] = useState(false);

  const [assistantState, setAssistantState] = useState<AssistantState>("idle");
  const [activeToolName, setActiveToolName] = useState<string>("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputText, setInputText] = useState("");
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [visionOpen, setVisionOpen] = useState(false);
  const [firedReminder, setFiredReminder] = useState<ReminderItem | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const feedEndRef = useRef<HTMLDivElement | null>(null);
  const voiceOutputRef = useRef(voiceOutputEnabled);
  const speakRef = useRef<(t: string) => void>(() => {});

  useEffect(() => {
    voiceOutputRef.current = voiceOutputEnabled;
  }, [voiceOutputEnabled]);

  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, activeToolName]);

  // Fetch initial health & poll telemetry every 12s
  useEffect(() => {
    const loadHealth = async () => {
      try {
        const res = await fetch("/api/health");
        if (res.ok) {
          const data: HealthInfo = await res.json();
          setHealth(data);
          if (
            data.tts_provider === "browser" ||
            data.tts_provider === "edge" ||
            (data.tts_provider === "elevenlabs" && data.elevenlabs_configured)
          ) {
            setTtsMode(data.tts_provider);
          }
        }
      } catch {
        // backend may still be starting
      }
    };

    const loadTelemetry = async () => {
      try {
        const res = await fetch("/api/telemetry");
        if (res.ok) {
          setTelemetry(await res.json());
        }
      } catch {
        // ignore
      }
    };

    loadHealth();
    loadTelemetry();
    const timer = window.setInterval(loadTelemetry, 12000);
    return () => window.clearInterval(timer);
  }, []);

  // Persistent WebSocket connection for real-time tool events & reminders
  useEffect(() => {
    let closed = false;
    let reconnectTimer: number | undefined;

    const connect = () => {
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      const ws = new WebSocket(`${proto}://${window.location.host}/ws`);
      wsRef.current = ws;

      ws.onopen = () => setConnected(true);

      ws.onmessage = (ev) => {
        try {
          const data = JSON.parse(ev.data);
          if (data.type === "state") {
            setAssistantState(data.state);
          } else if (data.type === "tool_call") {
            setAssistantState("executing");
            setActiveToolName(data.name || "");
          } else if (data.type === "response") {
            setActiveToolName("");
            setAssistantState("idle");
            const replyText: string = data.reply || "Done.";
            setMessages((prev) => [
              ...prev,
              {
                id: crypto.randomUUID(),
                role: "assistant",
                content: replyText,
                timestamp: nowLabel(),
                toolCalls: (data.tool_calls || []) as ToolCallLog[],
                provider: data.provider,
              },
            ]);
            if (voiceOutputRef.current) {
              speakRef.current(replyText);
            }
          } else if (data.type === "reminder_fired" && data.reminder) {
            setFiredReminder(data.reminder);
            const alertText = `Reminder: ${data.reminder.message}`;
            setMessages((prev) => [
              ...prev,
              {
                id: crypto.randomUUID(),
                role: "assistant",
                content: alertText,
                timestamp: nowLabel(),
              },
            ]);
            if (voiceOutputRef.current) {
              speakRef.current(alertText);
            }
          }
        } catch {
          // ignore malformed frames
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (!closed) {
          reconnectTimer = window.setTimeout(connect, 2500);
        }
      };
    };

    connect();
    return () => {
      closed = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      wsRef.current?.close();
    };
  }, []);

  const sendCommand = useCallback(
    async (text: string, imageBase64?: string) => {
      const cleaned = text.trim();
      if (!cleaned && !imageBase64) return;

      setMessages((prev) => [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: "user",
          content: cleaned || "Analyze this image.",
          timestamp: nowLabel(),
          imagePreview: imageBase64,
        },
      ]);

      const ws = wsRef.current;
      if (ws && ws.readyState === WebSocket.OPEN) {
        setAssistantState("thinking");
        ws.send(
          JSON.stringify({
            type: "chat",
            message: cleaned,
            image_base64: imageBase64 ?? null,
            persona,
          })
        );
        return;
      }

      // HTTP fallback if WebSocket is reconnecting
      setAssistantState("thinking");
      try {
        const res = await fetch("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message: cleaned,
            image_base64: imageBase64 ?? null,
            persona,
          }),
        });
        const data = await res.json();
        setAssistantState("idle");
        setMessages((prev) => [
          ...prev,
          {
            id: crypto.randomUUID(),
            role: "assistant",
            content: data.reply || "Done.",
            timestamp: nowLabel(),
            toolCalls: data.tool_calls || [],
            provider: data.provider,
          },
        ]);
        if (voiceOutputRef.current && data.reply) {
          speakRef.current(data.reply);
        }
      } catch {
        setAssistantState("idle");
        setMessages((prev) => [
          ...prev,
          {
            id: crypto.randomUUID(),
            role: "assistant",
            content: "Cannot reach the Python backend. Make sure the backend server is running on port 8000.",
            timestamp: nowLabel(),
          },
        ]);
      }
    },
    [persona]
  );

  const voice = useVoice({
    wakeWords: health?.wake_words || ["jarvis", "edith", "hey jarvis", "hey edith"],
    wakeWordEnabled,
    ttsMode,
    persona,
    onFinalTranscript: (transcript) => sendCommand(transcript),
    onSpeakingChange: (speaking) => {
      setAssistantState((prev) => (speaking ? "speaking" : prev === "speaking" ? "idle" : prev));
    },
  });

  useEffect(() => {
    speakRef.current = voice.speak;
  }, [voice.speak]);

  const effectiveState: AssistantState =
    assistantState === "thinking" || assistantState === "executing" || assistantState === "speaking"
      ? assistantState
      : voice.isListening
        ? "listening"
        : "idle";

  const handleToggleListen = useCallback(() => {
    if (effectiveState === "speaking") {
      voice.stopSpeaking();
      return;
    }
    if (voice.isListening) {
      voice.stopListening();
    } else {
      voice.startListening(true);
    }
  }, [effectiveState, voice]);

  // Spacebar shortcut for push-to-talk (when not typing in an input)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (e.code === "Space" && !e.repeat) {
        e.preventDefault();
        handleToggleListen();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [handleToggleListen]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputText.trim()) return;
    sendCommand(inputText);
    setInputText("");
  };

  const handleClear = () => {
    setMessages([]);
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "clear" }));
    } else {
      fetch("/api/clear", { method: "POST" }).catch(() => {});
    }
  };

  return (
    <div className="app-shell">
      {/* Top Bar */}
      <header className="top-bar">
        <div className="brand-group">
          <span className={`status-dot ${connected ? "" : "offline"}`} />
          <div>
            <h1 className="brand-title">{persona}</h1>
            <div className="brand-sub">
              {connected ? `ONLINE · ${(health?.ai_provider || "local").toUpperCase()} CORE` : "RECONNECTING..."}
            </div>
          </div>
        </div>

        <div className="telemetry-strip" aria-label="System telemetry">
          {telemetry && (
            <>
              <span className="telemetry-item">
                <Cpu size={13} />
                CPU {telemetry.cpu_percent}% · RAM {telemetry.memory_percent}%
              </span>
              {telemetry.battery && (
                <span className="telemetry-item">
                  <Battery size={13} />
                  {telemetry.battery.percent}%{telemetry.battery.plugged_in ? " ⚡" : ""}
                </span>
              )}
              {telemetry.active_reminders.length > 0 && (
                <span className="telemetry-item">
                  <Bell size={13} />
                  {telemetry.active_reminders.length}
                </span>
              )}
            </>
          )}
        </div>

        <div className="top-actions">
          <button
            id="persona-toggle-btn"
            type="button"
            className="icon-btn"
            onClick={() => setPersona((p) => (p === "J.A.R.V.I.S." ? "E.D.I.T.H." : "J.A.R.V.I.S."))}
            title="Switch persona"
          >
            {persona === "J.A.R.V.I.S." ? "Switch to E.D.I.T.H." : "Switch to J.A.R.V.I.S."}
          </button>
          <button
            id="mute-voice-btn"
            type="button"
            className={`icon-btn ${voiceOutputEnabled ? "active" : ""}`}
            onClick={() => {
              if (voiceOutputEnabled) voice.stopSpeaking();
              setVoiceOutputEnabled((v) => !v);
            }}
            title="Toggle voice replies"
          >
            {voiceOutputEnabled ? <Volume2 size={16} /> : <VolumeX size={16} />}
          </button>
          <button
            id="settings-btn"
            type="button"
            className="icon-btn"
            onClick={() => setSettingsOpen(true)}
            title="Voice & AI settings"
          >
            <Settings size={16} />
          </button>
        </div>
      </header>

      {/* Main Split Stage */}
      <main className="main-stage">
        {/* Left: Interactive Voice Core */}
        <section className="orb-panel" aria-label="Voice interface">
          <div className="orb-stage">
            <AvatarView
              state={effectiveState}
              audioLevel={voice.audioLevel}
              persona={persona}
              onToggleListen={handleToggleListen}
            />

            <div className="interim-caption">
              {voice.interimText
                ? `"${voice.interimText}"`
                : activeToolName
                  ? `Running ${activeToolName.replace(/_/g, " ")}...`
                  : wakeWordEnabled
                    ? `Hands-free active — say "Hey ${persona === "E.D.I.T.H." ? "Edith" : "Jarvis"}"`
                    : voice.supported
                      ? "Click the core or press Space to speak"
                      : "Voice input requires Chrome or Edge — type commands below"}
            </div>
          </div>

          <div className="orb-controls">
            <button
              id="wake-word-btn"
              type="button"
              className={`icon-btn ${wakeWordEnabled ? "active" : ""}`}
              onClick={() => setWakeWordEnabled((w) => !w)}
              disabled={!voice.supported}
              title="Keep microphone listening for Hey Jarvis / Hey Edith"
            >
              <Ear size={15} />
              Wake Word {wakeWordEnabled ? "ON" : "OFF"}
            </button>
            <button
              id="webcam-vision-btn"
              type="button"
              className="icon-btn"
              onClick={() => setVisionOpen(true)}
              title="Show webcam to assistant"
            >
              <Camera size={15} />
              Camera
            </button>
            <button
              id="screen-vision-btn"
              type="button"
              className="icon-btn"
              onClick={() => sendCommand("What's on my screen right now?")}
              title="Capture and analyze desktop screen"
            >
              <Monitor size={15} />
              See Screen
            </button>
          </div>
        </section>

        {/* Right: Conversation & Action Log */}
        <section className="feed-panel" aria-label="Conversation feed">
          <div className="feed-header">
            <span className="feed-title">Command & Action Stream</span>
            {messages.length > 0 && (
              <button
                id="clear-chat-btn"
                type="button"
                className="icon-btn"
                onClick={handleClear}
                title="Clear conversation"
              >
                <Trash2 size={14} />
                Clear
              </button>
            )}
          </div>

          <div className="messages-scroll">
            {messages.length === 0 ? (
              <div className="empty-state">
                <h2>Ready when you are.</h2>
                <p>
                  Talk to {persona} to launch apps, play music, adjust volume or brightness,
                  manage files, check weather, set reminders, or inspect your screen.
                </p>
                <div className="quick-chips">
                  {QUICK_COMMANDS.map((cmd) => (
                    <button
                      key={cmd}
                      type="button"
                      className="chip-btn"
                      onClick={() => sendCommand(cmd)}
                    >
                      {cmd}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg) => (
                <div key={msg.id} className={`msg-row ${msg.role}`}>
                  {msg.imagePreview && (
                    <img src={msg.imagePreview} alt="Captured frame" className="msg-image-thumb" />
                  )}
                  {msg.toolCalls && msg.toolCalls.length > 0 && (
                    <div className="tool-pills">
                      {msg.toolCalls.map((tc, idx) => {
                        const failed = tc.result?.ok === false;
                        return (
                          <span key={idx} className={`tool-pill ${failed ? "error" : ""}`}>
                            <Wrench size={11} />
                            {tc.name}
                          </span>
                        );
                      })}
                    </div>
                  )}
                  <div className="msg-bubble">{msg.content}</div>
                  <span className="msg-meta">
                    {msg.role === "user" ? "YOU" : persona} · {msg.timestamp}
                  </span>
                </div>
              ))
            )}
            <div ref={feedEndRef} />
          </div>
        </section>
      </main>

      {/* Bottom Text Composer */}
      <form className="composer-bar" onSubmit={handleSubmit}>
        <input
          id="command-input"
          className="composer-input"
          type="text"
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          placeholder={`Ask ${persona} to do anything (e.g. "Open Spotify", "Set volume to 40", "Remind me in 5 minutes...")`}
        />
        <button
          id="send-command-btn"
          type="submit"
          className="send-btn"
          disabled={!inputText.trim() || assistantState === "thinking"}
        >
          <Send size={15} />
          Send
        </button>
      </form>

      {/* Reminder Alert Toast */}
      {firedReminder && (
        <div className="reminder-toast" role="alert">
          <Bell size={20} color="#f59e0b" />
          <div style={{ flex: 1 }}>
            <div style={{ fontWeight: 600, fontSize: "0.9rem" }}>Reminder Triggered</div>
            <div style={{ color: "var(--text-secondary)", fontSize: "0.84rem" }}>
              {firedReminder.message}
            </div>
          </div>
          <button
            type="button"
            className="icon-btn"
            onClick={() => setFiredReminder(null)}
            aria-label="Dismiss reminder"
          >
            <X size={14} />
          </button>
        </div>
      )}

      {/* Webcam Vision Modal */}
      <VisionModal
        open={visionOpen}
        onClose={() => setVisionOpen(false)}
        onCapture={(img, prompt) => sendCommand(prompt, img)}
      />

      {/* Settings Modal */}
      {settingsOpen && (
        <div className="modal-backdrop" onClick={() => setSettingsOpen(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>Voice & System Settings</h3>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setSettingsOpen(false)}
                aria-label="Close settings"
              >
                <X size={16} />
              </button>
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="tts-mode-select">
                Voice Output Engine
              </label>
              <select
                id="tts-mode-select"
                className="field-select"
                value={ttsMode}
                onChange={(e) => setTtsMode(e.target.value as TTSMode)}
              >
                <option value="browser">Browser Speech (Instant & Free)</option>
                <option value="edge">Microsoft Edge Neural TTS (Free Natural Voice)</option>
                <option value="elevenlabs" disabled={!health?.elevenlabs_configured}>
                  ElevenLabs {health?.elevenlabs_configured ? "(Configured)" : "(Add key in .env)"}
                </option>
              </select>
            </div>

            <div className="field-group">
              <span className="field-label">Active AI Core</span>
              <div className="field-input" style={{ color: "var(--text-secondary)" }}>
                {(health?.ai_provider || "local").toUpperCase()} · {health?.tools_count ?? 20} automation tools loaded
              </div>
              <span style={{ fontSize: "0.78rem", color: "var(--text-muted)", lineHeight: 1.45 }}>
                To unlock full conversational reasoning and Vision, copy <code>.env.example</code> to{" "}
                <code>.env</code> and add a <code>GEMINI_API_KEY</code>, <code>OPENAI_API_KEY</code>, or{" "}
                <code>ANTHROPIC_API_KEY</code>.
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default App;
