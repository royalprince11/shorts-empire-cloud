import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export interface TerminalBrowserProps {
  headline?: string;
  subHeadline?: string;
  urlPath?: string;
  commandText?: string;
  outputLines?: string[];
  badgeText?: string;
  primaryColor?: string;
  secondaryColor?: string;
  layoutVariant?: string;
}

export const TerminalBrowserMockup: React.FC<TerminalBrowserProps> = ({
  headline = "SYSTEM ANALYSIS TERMINAL",
  subHeadline = "Live Investigative Telemetry Log",
  urlPath = "https://archive.internal/v2/case-audit",
  commandText = "audit --verify --trace-evidence",
  outputLines = [
    "[OK] Tracing primary evidentiary record",
    "[OK] Cross-checking institutional disclosures",
    "[DONE] Pattern verification complete",
  ],
  badgeText = "SYSTEM LOG",
  primaryColor = "#06b6d4",
  secondaryColor = "#3b82f6",
  layoutVariant = "intel_console",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Entrance spring
  const winSpring = spring({
    frame,
    fps,
    config: { damping: 15, stiffness: 85 },
  });
  const winScale = interpolate(winSpring, [0, 1], [0.88, 1.0]);
  const winY = interpolate(winSpring, [0, 1], [120, 0]);

  // Command typing
  const cmdLen = Math.floor(
    interpolate(frame, [10, 35], [0, commandText.length], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    })
  );
  const displayedCommand = commandText.slice(0, cmdLen);

  // Line by line reveal
  const visibleLines = outputLines.filter((_, idx) => frame >= 38 + idx * 8);

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "flex-start",
        paddingTop: 180,
        boxSizing: "border-box",
        position: "relative",
      }}
    >
      {/* Top Header */}
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          marginBottom: 35,
          zIndex: 10,
        }}
      >
        <div
          style={{
            padding: "8px 24px",
            borderRadius: 20,
            background: "rgba(15, 23, 42, 0.85)",
            border: `2px solid ${primaryColor}`,
            color: "#ffffff",
            fontSize: 22,
            fontWeight: 800,
            letterSpacing: "1.5px",
            marginBottom: 12,
            boxShadow: `0 0 25px ${primaryColor}44`,
          }}
        >
          • {badgeText} •
        </div>
        <div
          style={{
            color: "#ffffff",
            fontSize: 44,
            fontWeight: 900,
            textAlign: "center",
            textTransform: "uppercase",
            letterSpacing: "1px",
            maxWidth: 920,
            textShadow: "0 4px 20px rgba(0,0,0,0.8)",
          }}
        >
          {headline}
        </div>
        <div
          style={{
            color: "#94a3b8",
            fontSize: 26,
            fontWeight: 600,
            marginTop: 6,
          }}
        >
          {subHeadline}
        </div>
      </div>

      {/* Browser / Terminal Window Frame */}
      <div
        style={{
          width: 920,
          height: 1100,
          borderRadius: 28,
          background: "#090d16",
          border: "2px solid #1e293b",
          boxShadow: `0 35px 80px rgba(0,0,0,0.95), 0 0 50px ${primaryColor}22`,
          position: "relative",
          overflow: "hidden",
          transform: `translateY(${winY}px) scale(${winScale})`,
          display: "flex",
          flexDirection: "column",
        }}
      >
        {/* macOS Style Window Bar */}
        <div
          style={{
            height: 52,
            background: "#0f172a",
            borderBottom: "1px solid #1e293b",
            display: "flex",
            alignItems: "center",
            padding: "0 20px",
            justifyContent: "space-between",
          }}
        >
          {/* Traffic Lights */}
          <div style={{ display: "flex", gap: 9 }}>
            <div
              style={{
                width: 14,
                height: 14,
                borderRadius: "50%",
                background: "#ef4444",
              }}
            />
            <div
              style={{
                width: 14,
                height: 14,
                borderRadius: "50%",
                background: "#eab308",
              }}
            />
            <div
              style={{
                width: 14,
                height: 14,
                borderRadius: "50%",
                background: "#22c55e",
              }}
            />
          </div>

          <div
            style={{
              color: "#64748b",
              fontSize: 16,
              fontWeight: 700,
              letterSpacing: 0.5,
            }}
          >
            bash — 1080x1920
          </div>

          <div style={{ width: 50 }} />
        </div>

        {/* URL Bar */}
        <div
          style={{
            height: 48,
            background: "#0a0f1d",
            borderBottom: "1px solid #1e293b",
            display: "flex",
            alignItems: "center",
            padding: "0 18px",
          }}
        >
          <div
            style={{
              width: "100%",
              height: 32,
              borderRadius: 8,
              background: "#111827",
              border: "1px solid #1e293b",
              display: "flex",
              alignItems: "center",
              padding: "0 12px",
              color: "#94a3b8",
              fontSize: 14,
              fontFamily: "monospace",
            }}
          >
            <span style={{ color: "#22c55e", marginRight: 8 }}>🔒</span>
            <span style={{ color: "#38bdf8" }}>{urlPath}</span>
          </div>
        </div>

        {/* Terminal Body */}
        <div
          style={{
            flex: 1,
            padding: "24px 26px",
            fontFamily: "monospace",
            fontSize: 19,
            color: "#f1f5f9",
            lineHeight: 1.6,
            display: "flex",
            flexDirection: "column",
            gap: 12,
            background: "#040711",
          }}
        >
          {/* Active Command Line */}
          <div style={{ display: "flex", alignItems: "center" }}>
            <span style={{ color: "#10b981", fontWeight: 800, marginRight: 10 }}>
              ➜
            </span>
            <span style={{ color: "#38bdf8", marginRight: 10 }}>engine-host</span>
            <span style={{ color: "#64748b", marginRight: 10 }}>git:(main)</span>
            <span style={{ color: "#f8fafc" }}>{displayedCommand}</span>
            <span
              style={{
                display: "inline-block",
                width: 10,
                height: 22,
                background: primaryColor,
                marginLeft: 4,
                opacity: frame % 12 > 5 ? 1 : 0,
              }}
            />
          </div>

          {/* Rendered Log Lines */}
          <div style={{ marginTop: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            {visibleLines.map((line, idx) => {
              const isSuccess = line.includes("[✓]");
              const isLightning = line.includes("[⚡]");
              const isStatus = line.includes("[STATUS");

              let textColor = "#cbd5e1";
              if (isSuccess) textColor = "#4ade80";
              if (isLightning) textColor = "#38bdf8";
              if (isStatus) textColor = "#fbbf24";

              return (
                <div
                  key={idx}
                  style={{
                    color: textColor,
                    background: isStatus ? "rgba(251, 191, 36, 0.08)" : "transparent",
                    padding: isStatus ? "8px 12px" : "2px 0",
                    borderRadius: 6,
                    borderLeft: isStatus ? `3px solid #fbbf24` : "none",
                  }}
                >
                  {line}
                </div>
              );
            })}
          </div>

          {/* Live Progress Bar at Bottom of Terminal */}
          {frame >= 60 && (
            <div
              style={{
                marginTop: "auto",
                padding: "16px",
                borderRadius: 14,
                background: "rgba(15, 23, 42, 0.8)",
                border: "1px solid #1e293b",
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  fontSize: 15,
                  marginBottom: 8,
                }}
              >
                <span style={{ color: "#94a3b8" }}>CUDA Memory Allocation</span>
                <span style={{ color: "#38bdf8", fontWeight: 700 }}>
                  {Math.min(100, Math.floor((frame - 60) * 2.5))}%
                </span>
              </div>
              <div
                style={{
                  width: "100%",
                  height: 10,
                  borderRadius: 5,
                  background: "#1e293b",
                  overflow: "hidden",
                }}
              >
                <div
                  style={{
                    width: `${Math.min(100, (frame - 60) * 2.5)}%`,
                    height: "100%",
                    background: `linear-gradient(90deg, ${primaryColor}, #10b981)`,
                    boxShadow: `0 0 12px ${primaryColor}`,
                  }}
                />
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
