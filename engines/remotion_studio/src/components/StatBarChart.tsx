import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export interface StatBarItem {
  label: string;
  value: number; // 0 to 100 relative
  formattedValue: string; // e.g. "₹42,000 Cr", "94.2%", "1.4 Billion"
  subText?: string;
  color?: string;
  highlighted?: boolean;
}

export interface StatBarChartProps {
  headline?: string;
  subHeadline?: string;
  badgeText?: string;
  primaryColor?: string;
  secondaryColor?: string;
  bars?: StatBarItem[];
  footerNote?: string;
}

export const StatBarChart: React.FC<StatBarChartProps> = ({
  headline = "COMPARATIVE METRIC VELOCITY",
  subHeadline = "Empirical Telemetry & Volume Trajectory",
  badgeText = "DATA BENCHMARK",
  primaryColor = "#06b6d4",
  secondaryColor = "#3b82f6",
  bars = [
    { label: "BASELINE PHASE", value: 28, formattedValue: "28%", subText: "Initial observed condition", color: "#64748b" },
    { label: "TRANSITION SHIFT", value: 58, formattedValue: "58%", subText: "Measured escalation trend", color: "#f59e0b" },
    { label: "PEAK OUTCOME", value: 94, formattedValue: "94%", subText: "Documented empirical peak", color: "#10b981", highlighted: true },
  ],
  footerNote = "SOURCE: VERIFIED DOCUMENTARY ARCHIVE",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Master entrance spring
  const enterSpring = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 90 },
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
        paddingTop: 160,
        boxSizing: "border-box",
        position: "relative",
      }}
    >
      {/* Top Header Badge & Headline */}
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          marginBottom: 35,
          zIndex: 10,
          transform: `translateY(${(1 - enterSpring) * -30}px)`,
          opacity: enterSpring,
        }}
      >
        <div
          style={{
            padding: "8px 24px",
            borderRadius: 20,
            background: "rgba(15, 23, 42, 0.9)",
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
        {subHeadline && (
          <div
            style={{
              color: "#94a3b8",
              fontSize: 24,
              fontWeight: 500,
              marginTop: 6,
              textAlign: "center",
              maxWidth: 860,
            }}
          >
            {subHeadline}
          </div>
        )}
      </div>

      {/* Main Glass Card Container */}
      <div
        style={{
          width: 920,
          padding: "40px 36px",
          borderRadius: 28,
          background: "linear-gradient(145deg, rgba(15, 23, 42, 0.94) 0%, rgba(3, 7, 18, 0.97) 100%)",
          border: "2px solid rgba(255, 255, 255, 0.12)",
          boxShadow: `0 24px 60px rgba(0, 0, 0, 0.8), 0 0 40px ${primaryColor}18`,
          display: "flex",
          flexDirection: "column",
          gap: 32,
          transform: `scale(${0.92 + enterSpring * 0.08})`,
          opacity: enterSpring,
        }}
      >
        {bars.map((bar, idx) => {
          // Staggered bar animation
          const barDelay = 12 + idx * 8;
          const barProgress = spring({
            frame: frame - barDelay,
            fps,
            config: { damping: 16, stiffness: 85 },
          });

          const currentBarWidth = Math.max(0, Math.min(100, bar.value * Math.max(0, barProgress)));
          const isHighlighted = !!bar.highlighted;
          const barColor = bar.color || (isHighlighted ? "#10b981" : "#38bdf8");

          return (
            <div
              key={idx}
              style={{
                display: "flex",
                flexDirection: "column",
                gap: 10,
                padding: isHighlighted ? "18px 20px" : "12px 14px",
                borderRadius: 20,
                background: isHighlighted ? "rgba(16, 185, 129, 0.1)" : "rgba(255, 255, 255, 0.02)",
                border: isHighlighted ? `2px solid ${barColor}88` : "1px solid rgba(255, 255, 255, 0.06)",
                boxShadow: isHighlighted ? `0 0 30px ${barColor}33` : "none",
                transform: `translateX(${(1 - Math.max(0, barProgress)) * 40}px)`,
                opacity: Math.max(0, Math.min(1, barProgress * 1.5)),
              }}
            >
              {/* Row: Label and Formatted Value */}
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "baseline",
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  {isHighlighted && (
                    <div
                      style={{
                        width: 10,
                        height: 10,
                        borderRadius: "50%",
                        background: barColor,
                        boxShadow: `0 0 10px ${barColor}`,
                      }}
                    />
                  )}
                  <span
                    style={{
                      color: isHighlighted ? "#ffffff" : "#cbd5e1",
                      fontSize: isHighlighted ? 26 : 22,
                      fontWeight: 800,
                      letterSpacing: "0.5px",
                    }}
                  >
                    {bar.label}
                  </span>
                </div>
                <span
                  style={{
                    color: isHighlighted ? "#a7f3d0" : "#ffffff",
                    fontSize: isHighlighted ? 32 : 26,
                    fontWeight: 900,
                    letterSpacing: "0.5px",
                  }}
                >
                  {bar.formattedValue}
                </span>
              </div>

              {/* Progress Bar Track */}
              <div
                style={{
                  width: "100%",
                  height: isHighlighted ? 22 : 16,
                  borderRadius: 12,
                  background: "rgba(15, 23, 42, 0.8)",
                  border: "1px solid rgba(255, 255, 255, 0.08)",
                  overflow: "hidden",
                  position: "relative",
                }}
              >
                <div
                  style={{
                    width: `${currentBarWidth}%`,
                    height: "100%",
                    borderRadius: 12,
                    background: isHighlighted
                      ? `linear-gradient(90deg, #059669 0%, #10b981 70%, #34d399 100%)`
                      : `linear-gradient(90deg, ${barColor}aa 0%, ${barColor} 100%)`,
                    boxShadow: isHighlighted ? `0 0 20px #10b981aa` : `0 0 10px ${barColor}66`,
                    transition: "width 0.05s ease-out",
                  }}
                />
              </div>

              {/* Optional SubText */}
              {bar.subText && (
                <div
                  style={{
                    color: isHighlighted ? "#6ee7b7" : "#64748b",
                    fontSize: 16,
                    fontWeight: 600,
                    marginTop: 2,
                  }}
                >
                  {bar.subText}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Footer Note */}
      <div
        style={{
          marginTop: 24,
          color: "#64748b",
          fontSize: 18,
          fontWeight: 600,
          letterSpacing: "1px",
          textAlign: "center",
          maxWidth: 860,
          textTransform: "uppercase",
        }}
      >
        {footerNote}
      </div>
    </div>
  );
};
