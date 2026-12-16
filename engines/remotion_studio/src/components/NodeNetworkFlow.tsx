import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export interface NodeNetworkProps {
  headline?: string;
  subHeadline?: string;
  badgeText?: string;
  primaryColor?: string;
  secondaryColor?: string;
  nodes?: Array<{ id: string; label: string; sub: string; x: number; y: number }>;
  footerLeftLabel?: string;
  footerLeftValue?: string;
  footerRightLabel?: string;
  footerRightValue?: string;
}

export const NodeNetworkFlow: React.FC<NodeNetworkProps> = ({
  headline = "CAUSE & EFFECT CHAIN",
  subHeadline = "",
  badgeText = "SYSTEMIC BREAKDOWN",
  primaryColor = "#38bdf8",
  secondaryColor = "#818cf8",
  nodes = [],
  footerLeftLabel = "PRIMARY DRIVER",
  footerLeftValue,
  footerRightLabel = "RESULT",
  footerRightValue,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Entrance spring
  const introSpring = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 80 },
  });

  // Animated packet progress along paths (repeats every 40 frames)
  const packetCycle = (frame % 45) / 45;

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

      {/* Network Canvas Container */}
      <div
        style={{
          width: 940,
          height: 920,
          borderRadius: 32,
          background: "linear-gradient(180deg, #070b16 0%, #0c1427 100%)",
          border: "2px solid #1e293b",
          boxShadow: `0 30px 80px rgba(0,0,0,0.9), 0 0 40px ${primaryColor}22`,
          position: "relative",
          overflow: "hidden",
        }}
      >
        {/* SVG Connector Paths & Glowing Data Packets */}
        <svg
          style={{
            position: "absolute",
            left: 0,
            top: 0,
            width: "100%",
            height: "100%",
            pointerEvents: "none",
          }}
        >
          <defs>
            <linearGradient id="pathGrad" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor={primaryColor} stopOpacity="0.8" />
              <stop offset="100%" stopColor={secondaryColor} stopOpacity="0.8" />
            </linearGradient>
            <filter id="glow">
              <feGaussianBlur stdDeviation="4" result="coloredBlur" />
              <feMerge>
                <feMergeNode in="coloredBlur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>

          {/* Connection lines */}
          <path
            d="M 460 230 C 460 330, 200 330, 200 440"
            fill="none"
            stroke="url(#pathGrad)"
            strokeWidth="3"
            strokeDasharray="6 6"
          />
          <path
            d="M 460 230 C 460 330, 720 330, 720 440"
            fill="none"
            stroke="url(#pathGrad)"
            strokeWidth="3"
            strokeDasharray="6 6"
          />
          <path
            d="M 200 500 C 200 620, 300 620, 300 720"
            fill="none"
            stroke="url(#pathGrad)"
            strokeWidth="3"
            strokeDasharray="6 6"
          />
          <path
            d="M 720 500 C 720 620, 620 620, 620 720"
            fill="none"
            stroke="url(#pathGrad)"
            strokeWidth="3"
            strokeDasharray="6 6"
          />
          <path
            d="M 300 750 L 620 750"
            fill="none"
            stroke="#10b981"
            strokeWidth="2.5"
            strokeDasharray="4 4"
          />

          {/* Animated Glowing Packets along Bezier */}
          {/* Packet 1: Input to Encoder */}
          <circle
            cx={460 + (200 - 460) * packetCycle}
            cy={230 + (440 - 230) * packetCycle}
            r="8"
            fill="#38bdf8"
            filter="url(#glow)"
          />
          {/* Packet 2: Input to Policy */}
          <circle
            cx={460 + (720 - 460) * packetCycle}
            cy={230 + (440 - 230) * packetCycle}
            r="8"
            fill="#a855f7"
            filter="url(#glow)"
          />
          {/* Packet 3: Encoder to Fusion */}
          <circle
            cx={200 + (300 - 200) * packetCycle}
            cy={500 + (720 - 500) * packetCycle}
            r="7"
            fill="#10b981"
            filter="url(#glow)"
          />
        </svg>

        {/* Nodes */}
        {nodes.map((n, idx) => {
          const nodeDelay = idx * 8;
          const nodeSpring = spring({
            frame: Math.max(0, frame - nodeDelay),
            fps,
            config: { damping: 12, stiffness: 90 },
          });
          const isFocal = idx === 0 || idx === 3;

          return (
            <div
              key={n.id}
              style={{
                position: "absolute",
                left: n.x - 110,
                top: n.y - 30,
                width: 220,
                padding: "16px 14px",
                borderRadius: 20,
                background: isFocal ? "#0f172a" : "#090d16",
                border: `2px solid ${isFocal ? primaryColor : "#334155"}`,
                boxShadow: isFocal
                  ? `0 0 25px ${primaryColor}55, 0 10px 30px rgba(0,0,0,0.8)`
                  : "0 8px 24px rgba(0,0,0,0.6)",
                transform: `scale(${nodeSpring})`,
                textAlign: "center",
                zIndex: 2,
              }}
            >
              <div
                style={{
                  color: isFocal ? "#38bdf8" : "#f1f5f9",
                  fontSize: 17,
                  fontWeight: 800,
                  letterSpacing: 0.8,
                  marginBottom: 4,
                }}
              >
                {n.label}
              </div>
              <div
                style={{
                  color: "#94a3b8",
                  fontSize: 13,
                  fontWeight: 600,
                }}
              >
                {n.sub}
              </div>
            </div>
          );
        })}

        {/* Dynamic Telemetry Card at Bottom */}
        <div
          style={{
            position: "absolute",
            bottom: 30,
            left: 40,
            right: 40,
            padding: "18px 24px",
            borderRadius: 18,
            background: "rgba(15, 23, 42, 0.9)",
            border: "1px solid #1e293b",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <div>
            <div style={{ color: "#64748b", fontSize: 13, fontWeight: 700, letterSpacing: 1 }}>
              {footerLeftLabel}
            </div>
            <div style={{ color: "#22c55e", fontSize: 22, fontWeight: 900 }}>
              {footerLeftValue || "ACTIVE FACTOR"}
            </div>
          </div>
          <div style={{ textAlign: "right" }}>
            <div style={{ color: "#64748b", fontSize: 13, fontWeight: 700, letterSpacing: 1 }}>
              {footerRightLabel}
            </div>
            <div style={{ color: "#38bdf8", fontSize: 22, fontWeight: 900 }}>
              {footerRightValue || "DOCUMENTED"}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
