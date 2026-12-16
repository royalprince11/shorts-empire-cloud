import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export interface ComparisonSplitProps {
  headline?: string;
  subHeadline?: string;
  badgeText?: string;
  leftTitle?: string;
  leftValue?: string;
  leftMetric?: string;
  leftPoints?: string[];
  rightTitle?: string;
  rightValue?: string;
  rightMetric?: string;
  rightPoints?: string[];
  primaryColor?: string;
  secondaryColor?: string;
}

export const ComparisonSplit: React.FC<ComparisonSplitProps> = ({
  headline = "BEFORE VS AFTER",
  subHeadline = "",
  badgeText = "KEY CONTRAST",
  leftTitle = "EXPECTATION",
  leftValue = "",
  leftMetric = "",
  leftPoints = [],
  rightTitle = "REALITY",
  rightValue = "",
  rightMetric = "",
  rightPoints = [],
  primaryColor = "#ef4444",
  secondaryColor = "#10b981",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Entrance spring
  const splitSpring = spring({
    frame,
    fps,
    config: { damping: 15, stiffness: 85 },
  });

  // Animated comparative bars
  const leftBar = interpolate(frame, [15, 45], [0, 25], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const rightBar = interpolate(frame, [15, 45], [0, 95], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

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
            border: `2px solid ${secondaryColor}`,
            color: "#ffffff",
            fontSize: 22,
            fontWeight: 800,
            letterSpacing: "1.5px",
            marginBottom: 12,
            boxShadow: `0 0 25px ${secondaryColor}44`,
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

      {/* Split Comparison Container */}
      <div
        style={{
          width: 940,
          height: 920,
          borderRadius: 32,
          background: "#080c17",
          border: "2px solid #1e293b",
          boxShadow: "0 35px 80px rgba(0,0,0,0.95)",
          position: "relative",
          overflow: "hidden",
          display: "flex",
          transform: `scale(${splitSpring})`,
        }}
      >
        {/* Left Side (Traditional) */}
        <div
          style={{
            flex: 1,
            background: "linear-gradient(180deg, rgba(239, 68, 68, 0.08) 0%, rgba(15, 23, 42, 0.6) 100%)",
            borderRight: "1px solid #1e293b",
            padding: "36px 28px",
            display: "flex",
            flexDirection: "column",
          }}
        >
          <div
            style={{
              padding: "6px 16px",
              borderRadius: 12,
              background: "rgba(239, 68, 68, 0.2)",
              border: `1.5px solid ${primaryColor}`,
              color: "#f87171",
              fontSize: 16,
              fontWeight: 800,
              width: "fit-content",
              marginBottom: 16,
            }}
          >
            {leftTitle}
          </div>

          <div
            style={{
              color: "#ffffff",
              fontSize: 34,
              fontWeight: 900,
              lineHeight: 1.18,
              wordBreak: "break-word",
              marginBottom: 8,
            }}
          >
            {leftValue}
          </div>

          <div
            style={{
              color: "#94a3b8",
              fontSize: 18,
              fontWeight: 600,
              marginBottom: 24,
            }}
          >
            {leftMetric}
          </div>

          {/* Bar */}
          <div
            style={{
              width: "100%",
              height: 12,
              borderRadius: 6,
              background: "#1e293b",
              overflow: "hidden",
              marginBottom: 32,
            }}
          >
            <div
              style={{
                width: `${leftBar}%`,
                height: "100%",
                background: primaryColor,
              }}
            />
          </div>

          {/* Bullet Points */}
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            {leftPoints.map((pt, idx) => (
              <div key={idx} style={{ display: "flex", alignItems: "flex-start", gap: 12 }}>
                <span style={{ color: "#ef4444", fontSize: 20, fontWeight: 900 }}>✕</span>
                <span style={{ color: "#cbd5e1", fontSize: 18, lineHeight: 1.4 }}>{pt}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Center Divider Diamond */}
        <div
          style={{
            position: "absolute",
            left: "50%",
            top: 60,
            transform: "translateX(-50%)",
            width: 44,
            height: 44,
            borderRadius: 12,
            background: "#0f172a",
            border: "2px solid #38bdf8",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            color: "#38bdf8",
            fontWeight: 900,
            fontSize: 18,
            boxShadow: "0 0 20px #38bdf866",
            zIndex: 5,
          }}
        >
          VS
        </div>

        {/* Right Side (Neural Evolution) */}
        <div
          style={{
            flex: 1,
            background: "linear-gradient(180deg, rgba(16, 185, 129, 0.1) 0%, rgba(15, 23, 42, 0.6) 100%)",
            padding: "36px 28px",
            display: "flex",
            flexDirection: "column",
          }}
        >
          <div
            style={{
              padding: "6px 16px",
              borderRadius: 12,
              background: "rgba(16, 185, 129, 0.2)",
              border: `1.5px solid ${secondaryColor}`,
              color: "#34d399",
              fontSize: 16,
              fontWeight: 800,
              width: "fit-content",
              marginBottom: 16,
            }}
          >
            {rightTitle}
          </div>

          <div
            style={{
              color: "#ffffff",
              fontSize: 34,
              fontWeight: 900,
              lineHeight: 1.18,
              wordBreak: "break-word",
              marginBottom: 8,
            }}
          >
            {rightValue}
          </div>

          <div
            style={{
              color: "#94a3b8",
              fontSize: 18,
              fontWeight: 600,
              marginBottom: 24,
            }}
          >
            {rightMetric}
          </div>

          {/* Bar */}
          <div
            style={{
              width: "100%",
              height: 12,
              borderRadius: 6,
              background: "#1e293b",
              overflow: "hidden",
              marginBottom: 32,
            }}
          >
            <div
              style={{
                width: `${rightBar}%`,
                height: "100%",
                background: secondaryColor,
                boxShadow: `0 0 16px ${secondaryColor}`,
              }}
            />
          </div>

          {/* Bullet Points */}
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            {rightPoints.map((pt, idx) => (
              <div key={idx} style={{ display: "flex", alignItems: "flex-start", gap: 12 }}>
                <span style={{ color: "#10b981", fontSize: 20, fontWeight: 900 }}>✓</span>
                <span style={{ color: "#ffffff", fontSize: 18, lineHeight: 1.4, fontWeight: 600 }}>
                  {pt}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
