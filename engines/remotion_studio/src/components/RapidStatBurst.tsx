import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export interface RapidStatBurstProps {
  statNumber?: string;
  statUnit?: string;
  headline?: string;
  subHeadline?: string;
  comparisonBadge?: string;
  primaryColor?: string;
  secondaryColor?: string;
  glowColor?: string;
}

export const RapidStatBurst: React.FC<RapidStatBurstProps> = ({
  statNumber = "94%",
  statUnit = "INDEX",
  headline = "KEY EMPIRICAL METRIC",
  subHeadline = "Verified measurement captured in primary archival records",
  comparisonBadge = "DOCUMENTED PEAK",
  primaryColor = "#3b82f6",
  secondaryColor = "#f59e0b",
  glowColor = "rgba(59, 130, 246, 0.4)",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Violent slam entrance for the number
  const slamSpring = spring({
    frame,
    fps,
    config: { damping: 9, stiffness: 220, mass: 0.8 },
  });

  const numberScale = interpolate(slamSpring, [0, 1], [3.2, 1]);
  const numberOpacity = interpolate(slamSpring, [0, 0.3, 1], [0, 1, 1]);

  // Expanding shockwave pulse
  const shockwaveScale = interpolate(frame, [4, 32], [0.6, 2.4], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const shockwaveOpacity = interpolate(frame, [4, 12, 32], [0, 0.75, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Second micro-burst ring
  const shockwave2Scale = interpolate(frame, [12, 40], [0.5, 2.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const shockwave2Opacity = interpolate(frame, [12, 20, 40], [0, 0.5, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Badge pop entrance
  const badgeSpring = spring({
    frame: frame - 14,
    fps,
    config: { damping: 12, stiffness: 140 },
  });
  const badgeScale = interpolate(badgeSpring, [0, 1], [0.6, 1]);
  const badgeOpacity = interpolate(badgeSpring, [0, 0.2, 1], [0, 1, 1]);

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        padding: "60px 48px",
        overflow: "hidden",
        backgroundColor: "#05070d",
        fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
      }}
    >
      {/* Background Radial Glow */}
      <div
        style={{
          position: "absolute",
          width: 900,
          height: 900,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${glowColor} 0%, rgba(5,7,13,0) 70%)`,
          pointerEvents: "none",
        }}
      />

      {/* Cybernetic telemetry grid */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "linear-gradient(rgba(255,255,255,0.025) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.025) 1px, transparent 1px)",
          backgroundSize: "60px 60px",
          pointerEvents: "none",
        }}
      />

      {/* Shockwave Rings */}
      <div
        style={{
          position: "absolute",
          width: 500,
          height: 500,
          borderRadius: "50%",
          border: `4px solid ${primaryColor}`,
          transform: `scale(${shockwaveScale})`,
          opacity: shockwaveOpacity,
          pointerEvents: "none",
        }}
      />
      <div
        style={{
          position: "absolute",
          width: 500,
          height: 500,
          borderRadius: "50%",
          border: `2px dashed ${secondaryColor}`,
          transform: `scale(${shockwave2Scale})`,
          opacity: shockwave2Opacity,
          pointerEvents: "none",
        }}
      />

      {/* Comparison Pill Tag */}
      {comparisonBadge && (
        <div
          style={{
            transform: `scale(${badgeScale})`,
            opacity: badgeOpacity,
            display: "inline-flex",
            alignItems: "center",
            gap: 12,
            padding: "12px 28px",
            borderRadius: 999,
            backgroundColor: "rgba(15, 23, 42, 0.88)",
            border: `1px solid ${secondaryColor}66`,
            marginBottom: 36,
            zIndex: 10,
          }}
        >
          <div
            style={{
              width: 10,
              height: 10,
              borderRadius: "50%",
              backgroundColor: secondaryColor,
              boxShadow: `0 0 10px ${secondaryColor}`,
            }}
          />
          <span
            style={{
              color: "#ffffff",
              fontSize: 22,
              fontWeight: 800,
              letterSpacing: "0.14em",
              textTransform: "uppercase",
            }}
          >
            {comparisonBadge}
          </span>
        </div>
      )}

      {/* Giant Kinetic Stat Centerpiece */}
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          transform: `scale(${numberScale})`,
          opacity: numberOpacity,
          zIndex: 10,
          marginBottom: 32,
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "baseline",
            justifyContent: "center",
            gap: 20,
          }}
        >
          <span
            style={{
              fontSize: 168,
              fontWeight: 900,
              lineHeight: 0.95,
              letterSpacing: "-0.04em",
              color: "#ffffff",
              textShadow: `0 0 40px ${glowColor}, 0 12px 36px rgba(0,0,0,0.8)`,
              fontVariantNumeric: "tabular-nums",
            }}
          >
            {statNumber}
          </span>
          {statUnit && (
            <span
              style={{
                fontSize: 54,
                fontWeight: 900,
                color: secondaryColor,
                letterSpacing: "0.08em",
                textTransform: "uppercase",
                textShadow: `0 0 20px ${secondaryColor}66`,
              }}
            >
              {statUnit}
            </span>
          )}
        </div>
      </div>

      {/* Main Headline */}
      <div
        style={{
          width: 900,
          textAlign: "center",
          zIndex: 10,
        }}
      >
        <h2
          style={{
            fontSize: 54,
            fontWeight: 900,
            color: "#ffffff",
            textTransform: "uppercase",
            letterSpacing: "-0.01em",
            lineHeight: 1.2,
            margin: "0 0 16px 0",
            wordBreak: "break-word",
          }}
        >
          {headline}
        </h2>
        {subHeadline && (
          <p
            style={{
              fontSize: 26,
              fontWeight: 500,
              color: "#94a3b8",
              lineHeight: 1.45,
              maxWidth: 820,
              margin: "0 auto",
              wordBreak: "break-word",
            }}
          >
            {subHeadline}
          </p>
        )}
      </div>

      {/* Precision Telemetry Ticker at Bottom */}
      <div
        style={{
          position: "absolute",
          bottom: 120,
          display: "flex",
          gap: 36,
          padding: "16px 36px",
          borderRadius: 16,
          backgroundColor: "rgba(255,255,255,0.03)",
          border: "1px solid rgba(255,255,255,0.08)",
        }}
      >
        <div style={{ textAlign: "center" }}>
          <div style={{ fontSize: 13, color: "#64748b", fontWeight: 700, letterSpacing: "0.15em" }}>BURST TYPE</div>
          <div style={{ fontSize: 18, color: "#e2e8f0", fontWeight: 800 }}>EMPIRICAL RADAR</div>
        </div>
        <div style={{ width: 1, backgroundColor: "rgba(255,255,255,0.1)" }} />
        <div style={{ textAlign: "center" }}>
          <div style={{ fontSize: 13, color: "#64748b", fontWeight: 700, letterSpacing: "0.15em" }}>CALIBRATION</div>
          <div style={{ fontSize: 18, color: "#e2e8f0", fontWeight: 800 }}>ISO 9001 / ACCU</div>
        </div>
      </div>
    </div>
  );
};
