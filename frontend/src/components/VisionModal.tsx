import React, { useEffect, useRef, useState } from "react";
import { Camera, X } from "lucide-react";

interface VisionModalProps {
  open: boolean;
  onClose: () => void;
  onCapture: (imageBase64: string, prompt: string) => void;
}

export const VisionModal: React.FC<VisionModalProps> = ({ open, onClose, onCapture }) => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [prompt, setPrompt] = useState("What do you see here?");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    let stream: MediaStream | null = null;
    setError("");

    navigator.mediaDevices
      ?.getUserMedia({ video: { facingMode: "user", width: 640, height: 400 } })
      .then((s) => {
        stream = s;
        if (videoRef.current) {
          videoRef.current.srcObject = s;
        }
      })
      .catch(() => {
        setError("Camera access was denied or no webcam was detected.");
      });

    return () => {
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, [open]);

  if (!open) return null;

  const handleSnap = () => {
    const video = videoRef.current;
    if (!video || !video.videoWidth) return;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0);
    const dataUrl = canvas.toDataURL("image/jpeg", 0.82);
    onCapture(dataUrl, prompt.trim() || "Describe what you see.");
    onClose();
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>Optical Vision Capture</h3>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close vision modal">
            <X size={16} />
          </button>
        </div>

        {error ? (
          <p style={{ color: "var(--accent-rose)", fontSize: "0.9rem" }}>{error}</p>
        ) : (
          <video ref={videoRef} autoPlay playsInline muted className="camera-preview" />
        )}

        <div className="field-group">
          <label className="field-label" htmlFor="vision-prompt-input">
            Ask about this frame
          </label>
          <input
            id="vision-prompt-input"
            className="field-input"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="What am I holding?"
          />
        </div>

        <button
          id="capture-vision-btn"
          type="button"
          className="send-btn"
          onClick={handleSnap}
          disabled={Boolean(error)}
        >
          <Camera size={16} />
          Capture & Analyze
        </button>
      </div>
    </div>
  );
};
