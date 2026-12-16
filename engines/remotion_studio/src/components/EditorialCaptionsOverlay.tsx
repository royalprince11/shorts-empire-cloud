import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_BODY } from "../styles/typography";

export interface NativeCaptionWord {
  text: string;
  startFrame: number;
  endFrame: number;
}

export interface NativeCaptionSegment {
  startFrame: number;
  endFrame: number;
  words: NativeCaptionWord[];
}

export interface EditorialCaptionsOverlayProps {
  segments?: NativeCaptionSegment[];
  styleVariant?: string;
}

export const EditorialCaptionsOverlay: React.FC<EditorialCaptionsOverlayProps> = ({
  segments,
  styleVariant = "royal_blue_pill",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  if (!segments || segments.length === 0) return null;

  const activeSeg = segments.find((s) => frame >= s.startFrame && frame <= s.endFrame);
  if (!activeSeg || !activeSeg.words || activeSeg.words.length === 0) return null;

  const segEnter = spring({
    frame: Math.max(0, frame - activeSeg.startFrame),
    fps,
    config: { damping: 18, stiffness: 210, mass: 0.55 },
  });

  const isDarkGlass = styleVariant === "dark_glass";

  return (
    <div
      style={{
        position: "absolute",
        left: 60,
        right: 60,
        bottom: 285,
        zIndex: 25,
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          display: "inline-flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          gap: "10px 22px",
          maxWidth: 920,
          padding: "16px 30px",
          borderRadius: 22,
          backgroundColor: isDarkGlass ? "rgba(9, 14, 28, 0.90)" : "rgba(29, 78, 216, 0.95)",
          border: isDarkGlass
            ? "2px solid rgba(148, 163, 184, 0.34)"
            : "2px solid rgba(147, 197, 253, 0.55)",
          boxShadow: "0 18px 42px rgba(0, 0, 0, 0.52), inset 0 1px 0 rgba(255, 255, 255, 0.24)",
          transform: `scale(${0.92 + 0.08 * segEnter}) translateY(${(1 - segEnter) * 10}px)`,
        }}
      >
        {activeSeg.words.map((w, idx) => {
          const isActive = frame >= w.startFrame && frame <= w.endFrame;
          const wordPop = isActive
            ? spring({
                frame: Math.max(0, frame - w.startFrame),
                fps,
                config: { damping: 14, stiffness: 260, mass: 0.45 },
              })
            : 0;
          return (
            <span
              key={`${idx}_${w.text}`}
              style={{
                fontFamily: FONT_BODY,
                fontSize: 44,
                fontWeight: 900,
                lineHeight: 1.16,
                letterSpacing: "0.02em",
                textTransform: "uppercase",
                color: isActive ? "#FACC15" : "#FFFFFF",
                textShadow: isActive
                  ? "0 3px 14px rgba(0, 0, 0, 0.72)"
                  : "0 2px 6px rgba(0, 0, 0, 0.50)",
                transform: isActive ? `scale(${1 + 0.05 * wordPop})` : "scale(1)",
                padding: "0 4px",
                whiteSpace: "nowrap",
                display: "inline-block",
              }}
            >
              {w.text}
            </span>
          );
        })}
      </div>
    </div>
  );
};
