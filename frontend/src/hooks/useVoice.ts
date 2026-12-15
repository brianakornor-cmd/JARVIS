import { useCallback, useEffect, useRef, useState } from "react";
import type { TTSMode } from "../types";

interface UseVoiceOptions {
  wakeWords: string[];
  wakeWordEnabled: boolean;
  ttsMode: TTSMode;
  persona: string;
  onFinalTranscript: (transcript: string) => void;
  onSpeakingChange?: (speaking: boolean) => void;
}

type SpeechRecognitionCtor = new () => SpeechRecognitionInstance;

interface SpeechRecognitionInstance {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: ArrayLike<{
    isFinal: boolean;
    0: { transcript: string };
  }>;
}

function getSpeechRecognitionCtor(): SpeechRecognitionCtor | null {
  const w = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor;
    webkitSpeechRecognition?: SpeechRecognitionCtor;
  };
  return w.SpeechRecognition || w.webkitSpeechRecognition || null;
}

export function useVoice({
  wakeWords,
  wakeWordEnabled,
  ttsMode,
  persona,
  onFinalTranscript,
  onSpeakingChange,
}: UseVoiceOptions) {
  const [isListening, setIsListening] = useState(false);
  const [interimText, setInterimText] = useState("");
  const [audioLevel, setAudioLevel] = useState(0);
  const [supported] = useState(() => Boolean(getSpeechRecognitionCtor()));

  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
  const wakeModeRef = useRef(wakeWordEnabled);
  const manualActiveRef = useRef(false);
  const audioElRef = useRef<HTMLAudioElement | null>(null);
  const onFinalRef = useRef(onFinalTranscript);

  useEffect(() => {
    wakeModeRef.current = wakeWordEnabled;
  }, [wakeWordEnabled]);

  useEffect(() => {
    onFinalRef.current = onFinalTranscript;
  }, [onFinalTranscript]);

  // Subtle reactive pulse while listening
  useEffect(() => {
    if (!isListening) {
      setAudioLevel(0);
      return;
    }
    const id = window.setInterval(() => {
      setAudioLevel(0.25 + Math.random() * 0.65);
    }, 110);
    return () => window.clearInterval(id);
  }, [isListening]);

  const stopListening = useCallback(() => {
    manualActiveRef.current = false;
    try {
      recognitionRef.current?.stop();
    } catch {
      // ignore
    }
    setIsListening(false);
    setInterimText("");
  }, []);

  const startListening = useCallback(
    (manual = true) => {
      const Ctor = getSpeechRecognitionCtor();
      if (!Ctor) return;

      if (manual) {
        manualActiveRef.current = true;
      }

      try {
        recognitionRef.current?.stop();
      } catch {
        // ignore
      }

      const rec = new Ctor();
      rec.continuous = wakeModeRef.current;
      rec.interimResults = true;
      rec.lang = "en-US";

      rec.onresult = (event) => {
        let interim = "";
        let finalTranscript = "";
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const chunk = event.results[i][0].transcript;
          if (event.results[i].isFinal) {
            finalTranscript += chunk;
          } else {
            interim += chunk;
          }
        }
        if (interim) {
          setInterimText(interim.trim());
        }
        if (finalTranscript.trim()) {
          const cleaned = finalTranscript.trim();
          setInterimText("");

          if (manualActiveRef.current || !wakeModeRef.current) {
            manualActiveRef.current = false;
            onFinalRef.current(cleaned);
            if (!wakeModeRef.current) {
              try {
                rec.stop();
              } catch {
                // ignore
              }
            }
          } else {
            // Wake-word mode: only trigger when a wake word is spoken
            const lower = cleaned.toLowerCase();
            const matched = wakeWords.find((w) => lower.includes(w));
            if (matched) {
              onFinalRef.current(cleaned);
            }
          }
        }
      };

      rec.onerror = () => {
        setIsListening(false);
      };

      rec.onend = () => {
        if (wakeModeRef.current) {
          // Keep wake-word listener alive
          window.setTimeout(() => {
            if (wakeModeRef.current) {
              try {
                rec.start();
                setIsListening(true);
              } catch {
                setIsListening(false);
              }
            }
          }, 350);
        } else {
          setIsListening(false);
        }
      };

      recognitionRef.current = rec;
      try {
        rec.start();
        setIsListening(true);
      } catch {
        setIsListening(false);
      }
    },
    [wakeWords]
  );

  // Automatically start/stop background listener when wakeWordEnabled toggles
  useEffect(() => {
    if (wakeWordEnabled) {
      startListening(false);
    } else if (!manualActiveRef.current) {
      stopListening();
    }
  }, [wakeWordEnabled, startListening, stopListening]);

  const stopSpeaking = useCallback(() => {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    if (audioElRef.current) {
      audioElRef.current.pause();
      audioElRef.current = null;
    }
    onSpeakingChange?.(false);
  }, [onSpeakingChange]);

  const speak = useCallback(
    async (text: string) => {
      const cleaned = text.trim();
      if (!cleaned) return;
      stopSpeaking();
      onSpeakingChange?.(true);

      if (ttsMode === "edge" || ttsMode === "elevenlabs") {
        try {
          const voice =
            ttsMode === "edge"
              ? persona.toLowerCase().includes("edith")
                ? "en-US-AriaNeural"
                : "en-GB-RyanNeural"
              : undefined;
          const resp = await fetch("/api/tts", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: cleaned, provider: ttsMode, voice }),
          });
          if (resp.ok) {
            const blob = await resp.blob();
            const url = URL.createObjectURL(blob);
            const audio = new Audio(url);
            audioElRef.current = audio;
            audio.onended = () => {
              URL.revokeObjectURL(url);
              onSpeakingChange?.(false);
            };
            audio.onerror = () => {
              URL.revokeObjectURL(url);
              onSpeakingChange?.(false);
            };
            await audio.play();
            return;
          }
        } catch {
          // Fall back to browser speech synthesis if server TTS unavailable
        }
      }

      if ("speechSynthesis" in window) {
        const utterance = new SpeechSynthesisUtterance(cleaned);
        utterance.rate = 1.03;
        utterance.pitch = persona.toLowerCase().includes("edith") ? 1.08 : 0.95;
        utterance.onend = () => onSpeakingChange?.(false);
        utterance.onerror = () => onSpeakingChange?.(false);
        window.speechSynthesis.speak(utterance);
      } else {
        onSpeakingChange?.(false);
      }
    },
    [ttsMode, persona, onSpeakingChange, stopSpeaking]
  );

  return {
    supported,
    isListening,
    interimText,
    audioLevel,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
  };
}
