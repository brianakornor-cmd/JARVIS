export type AssistantState = "idle" | "listening" | "thinking" | "executing" | "speaking";

export type TTSMode = "browser" | "edge" | "elevenlabs";

export interface ToolCallLog {
  name: string;
  arguments: Record<string, unknown>;
  result: Record<string, unknown>;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  toolCalls?: ToolCallLog[];
  imagePreview?: string;
  provider?: string;
}

export interface TelemetryData {
  cpu_percent: number;
  memory_percent: number;
  disk_percent: number;
  os: string;
  battery: {
    percent: number;
    plugged_in: boolean;
  } | null;
  active_reminders: ReminderItem[];
}

export interface ReminderItem {
  id: string;
  message: string;
  trigger_at: string;
  delay_seconds: number;
}

export interface HealthInfo {
  ok: boolean;
  assistant_name: string;
  ai_provider: string;
  tts_provider: string;
  elevenlabs_configured: boolean;
  wake_words: string[];
  os: string;
  tools_count: number;
}
