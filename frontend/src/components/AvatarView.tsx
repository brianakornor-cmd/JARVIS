import React from "react";
import { Mic, MicOff, Volume2 } from "lucide-react";
import type { AssistantState } from "../types";

interface AvatarViewProps {
  state: AssistantState;
  audioLevel: number;
  persona: string;
  onToggleListen: () => void;
}

const STATE_LABELS: Record<AssistantState, string> = {
  idle: "TAP OR SPACE",
  listening: "LISTENING",
  thinking: "REASONING",
  executing: "EXECUTING",
  speaking: "SPEAKING",
};

export const AvatarView: React.FC<AvatarViewProps> = ({
  state,
  audioLevel,
  persona,
  onToggleListen,
}) => {
  const isAmber = state === "thinking" || state === "executing";
  const isEmerald = state === "speaking";
  const ringColor = isAmber ? "#f59e0b" : isEmerald ? "#34d399" : "#38bdf8";
  const scale = state === "listening" ? 1 + audioLevel * 0.14 : state === "speaking" ? 1.06 : 1;

  return (
    <button
      id="voice-orb-button"
      type="button"
      className="avatar-button"
      data-state={state}
      onClick={onToggleListen}
      aria-label={`Activate ${persona} voice interface`}
      title="Click or press Space to talk"
    >
      <svg className="avatar-svg" viewBox="0 0 240 240" aria-hidden="true">
        <defs>
          <radialGradient id="orbGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor={ringColor} stopOpacity="0.32" />
            <stop offset="60%" stopColor={ringColor} stopOpacity="0.08" />
            <stop offset="100%" stopColor={ringColor} stopOpacity="0" />
          </radialGradient>
        </defs>

        {/* Ambient optical core glow */}
        <circle cx="120" cy="120" r="108" fill="url(#orbGlow)" />

        {/* Outer segmented HUD ring */}
        <g className="orb-ring-outer">
          <circle
            cx="120"
            cy="120"
            r="98"
            fill="none"
            stroke={ringColor}
            strokeOpacity="0.32"
            strokeWidth="1.5"
            strokeDasharray="28 14 8 14"
          />
        </g>

        {/* Middle counter-rotating telemetry ring */}
        <g className="orb-ring-mid">
          <circle
            cx="120"
            cy="120"
            r="79"
            fill="none"
            stroke={ringColor}
            strokeOpacity="0.6"
            strokeWidth="2.2"
            strokeDasharray="62 24 18 24"
          />
        </g>

        {/* Reactive inner core */}
        <g
          className="orb-ring-inner"
          style={{ transform: `scale(${scale})`, transformOrigin: "120px 120px" }}
        >
          <circle
            cx="120"
            cy="120"
            r="56"
            fill="rgba(11, 18, 29, 0.88)"
            stroke={ringColor}
            strokeWidth="2"
            strokeOpacity="0.85"
          />
          <circle
            cx="120"
            cy="120"
            r="46"
            fill="none"
            stroke={ringColor}
            strokeWidth="1"
            strokeOpacity="0.35"
          />
        </g>
      </svg>

      <div className="orb-center-label">
        {state === "speaking" ? (
          <Volume2 size={26} color={ringColor} />
        ) : state === "listening" ? (
          <Mic size={26} color={ringColor} />
        ) : (
          <MicOff size={24} color={ringColor} opacity={0.85} />
        )}
        <span
          className={`orb-state-text ${isAmber ? "amber" : isEmerald ? "emerald" : ""}`}
        >
          {STATE_LABELS[state]}
        </span>
      </div>
    </button>
  );
};
