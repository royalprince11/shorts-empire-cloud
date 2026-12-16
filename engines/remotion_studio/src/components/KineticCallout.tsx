import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export interface KineticCalloutProps {
  headline?: string;
  subHeadline?: string;
  metricNumber?: string;
  metricLabel?: string;
  citationBadge?: string;
  badgeText?: string;
  primaryColor?: string;
  secondaryColor?: string;
  layoutVariant?: string;
}

export const KineticCallout: React.FC<KineticCalloutProps> = ({
  headline = "THE CORE QUESTION",
  subHeadline = "Examine the evidence behind this story",
  metricNumber = "",
  metricLabel = "",
  citationBadge = "DOCUMENTARY BRIEF",
  badgeText = "KEY TAKEAWAY",
  primaryColor = "#f59e0b",
  secondaryColor = "#38bdf8",
  layoutVariant = "poll_prompt",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Entrance spring
  const mainSpring = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 85 },
  });

  const scale = interpolate(mainSpring, [0, 1], [0.85, 1.0]);
  const pulse = Math.sin((frame / 30) * Math.PI * 2) * 0.04 + 1.0;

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
      {/* Top Badge */}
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
          marginBottom: 35,
          boxShadow: `0 0 25px ${primaryColor}44`,
          zIndex: 10,
        }}
      >
        • {badgeText} •
      </div>

      {/* Main Frosted Kinetic Container */}
      <div
        style={{
          width: 920,
          height: 1050,
          borderRadius: 36,
          background: "linear-gradient(180deg, #090e1c 0%, #030712 100%)",
          border: `2px solid ${primaryColor}88`,
          boxShadow: `0 35px 90px rgba(0,0,0,0.95), 0 0 60px ${primaryColor}33`,
          position: "relative",
          overflow: "hidden",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          padding: "40px",
          boxSizing: "border-box",
          transform: `scale(${scale})`,
        }}
      >
        {/* Subtle Background Geometric Rings */}
        <div
          style={{
            position: "absolute",
            width: 700,
            height: 700,
            borderRadius: "50%",
            border: `1.5px dashed ${primaryColor}33`,
            transform: `scale(${pulse})`,
            pointerEvents: "none",
          }}
        />
        <div
          style={{
            position: "absolute",
            width: 480,
            height: 480,
            borderRadius: "50%",
            border: `1.5px solid ${secondaryColor}22`,
            pointerEvents: "none",
          }}
        />

        {/* Big Giant Metric (optional — omitted on editorial/poll CTA layouts) */}
        {metricNumber ? (
          <div
            style={{
              fontSize: 130,
              fontWeight: 950,
              letterSpacing: "-2px",
              background: `linear-gradient(135deg, #ffffff 0%, ${primaryColor} 70%, #d97706 100%)`,
              WebkitBackgroundClip: "text",
              WebkitTextFillColor: "transparent",
              textAlign: "center",
              lineHeight: 1.0,
              marginBottom: 16,
            }}
          >
            {metricNumber}
          </div>
        ) : null}

        {/* Metric Sub-label (optional) */}
        {metricLabel ? (
          <div
            style={{
              color: secondaryColor,
              fontSize: 22,
              fontWeight: 800,
              letterSpacing: 2,
              textTransform: "uppercase",
              marginBottom: 36,
              textAlign: "center",
            }}
          >
            {metricLabel}
          </div>
        ) : null}

        {/* Core Headline Statement */}
        <div
          style={{
            color: "#ffffff",
            fontSize: metricNumber ? 40 : 50,
            fontWeight: 900,
            textAlign: "center",
            textTransform: "uppercase",
            lineHeight: 1.26,
            maxWidth: 780,
            marginBottom: 24,
            letterSpacing: "0.5px",
          }}
        >
          {headline}
        </div>

        {/* Sub-Headline Description */}
        <div
          style={{
            color: "#cbd5e1",
            fontSize: 26,
            fontWeight: 500,
            textAlign: "center",
            maxWidth: 740,
            lineHeight: 1.48,
            marginBottom: 40,
          }}
        >
          {subHeadline}
        </div>

        {/* Bottom Prompt / Verification Badge */}
        {citationBadge ? (
          <div
            style={{
              padding: "12px 28px",
              borderRadius: 14,
              background: "rgba(15, 23, 42, 0.85)",
              border: `1px solid ${primaryColor}66`,
              color: "#e2e8f0",
              fontSize: 19,
              fontWeight: 800,
              letterSpacing: 1.2,
              display: "flex",
              alignItems: "center",
              gap: 10,
            }}
          >
            <span style={{ color: secondaryColor }}>•</span>
            <span>{layoutVariant === "poll_prompt" ? citationBadge : `Source: ${citationBadge}`}</span>
            <span style={{ color: secondaryColor }}>•</span>
          </div>
        ) : null}
      </div>
    </div>
  );
};
