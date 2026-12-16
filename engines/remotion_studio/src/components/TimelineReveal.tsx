import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export interface TimelineMilestone {
  stepNumber: string; // e.g. "01", "2016", "PHASE 1"
  title: string;
  detail: string;
  status?: string;
  isCurrent?: boolean;
}

export interface TimelineRevealProps {
  headline?: string;
  subHeadline?: string;
  badgeText?: string;
  primaryColor?: string;
  secondaryColor?: string;
  milestones?: TimelineMilestone[];
  footerNote?: string;
}

export const TimelineReveal: React.FC<TimelineRevealProps> = ({
  headline = "CHRONOLOGY OF EVENTS",
  subHeadline = "",
  badgeText = "CASE TIMELINE",
  primaryColor = "#06b6d4",
  secondaryColor = "#3b82f6",
  milestones = [],
  footerNote = "DOCUMENTARY RECORD",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Entrance animation
  const enterSpring = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 90 },
  });

  // Vertical line growth
  const lineHeightProgress = interpolate(frame, [15, 60], [0, 100], {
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
        paddingTop: 155,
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
          marginBottom: 24,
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

      {/* Main Timeline Container */}
      <div
        style={{
          width: 920,
          position: "relative",
          display: "flex",
          flexDirection: "column",
          gap: 20,
          paddingLeft: 40,
          boxSizing: "border-box",
        }}
      >
        {/* Continuous Connecting Line */}
        <div
          style={{
            position: "absolute",
            left: 58,
            top: 20,
            bottom: 20,
            width: 4,
            background: "rgba(255, 255, 255, 0.1)",
            borderRadius: 2,
          }}
        >
          <div
            style={{
              width: "100%",
              height: `${lineHeightProgress}%`,
              background: `linear-gradient(180deg, ${primaryColor} 0%, ${secondaryColor} 100%)`,
              boxShadow: `0 0 15px ${primaryColor}`,
            }}
          />
        </div>

        {milestones.map((milestone, idx) => {
          const itemDelay = 15 + idx * 12;
          const itemSpring = spring({
            frame: frame - itemDelay,
            fps,
            config: { damping: 15, stiffness: 90 },
          });

          const isCurrent = !!milestone.isCurrent;
          const nodeColor = isCurrent ? "#10b981" : primaryColor;

          return (
            <div
              key={idx}
              style={{
                display: "flex",
                alignItems: "flex-start",
                gap: 28,
                transform: `translateX(${(1 - Math.max(0, itemSpring)) * 40}px)`,
                opacity: Math.max(0, Math.min(1, itemSpring * 1.4)),
                position: "relative",
                zIndex: 2,
              }}
            >
              {/* Timeline Node Icon/Dot */}
              <div
                style={{
                  width: 40,
                  height: 40,
                  borderRadius: "50%",
                  background: isCurrent ? "#059669" : "#0f172a",
                  border: `3px solid ${nodeColor}`,
                  boxShadow: `0 0 20px ${nodeColor}88`,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  flexShrink: 0,
                  marginTop: 8,
                }}
              >
                <div
                  style={{
                    width: 14,
                    height: 14,
                    borderRadius: "50%",
                    background: "#ffffff",
                  }}
                />
              </div>

              {/* Milestone Card */}
              <div
                style={{
                  flex: 1,
                  padding: "18px 24px",
                  borderRadius: 20,
                  background: isCurrent
                    ? "linear-gradient(145deg, rgba(16, 185, 129, 0.18) 0%, rgba(15, 23, 42, 0.95) 100%)"
                    : "linear-gradient(145deg, rgba(15, 23, 42, 0.93) 0%, rgba(3, 7, 18, 0.96) 100%)",
                  border: isCurrent ? `2px solid ${nodeColor}aa` : "1px solid rgba(255, 255, 255, 0.1)",
                  boxShadow: isCurrent
                    ? `0 16px 40px rgba(0, 0, 0, 0.6), 0 0 30px ${nodeColor}33`
                    : "0 10px 30px rgba(0, 0, 0, 0.5)",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    marginBottom: 10,
                  }}
                >
                  <span
                    style={{
                      color: nodeColor,
                      fontSize: 18,
                      fontWeight: 800,
                      letterSpacing: "1.5px",
                    }}
                  >
                    {milestone.stepNumber}
                  </span>
                  {milestone.status && (
                    <span
                      style={{
                        padding: "4px 12px",
                        borderRadius: 8,
                        background: isCurrent ? "rgba(16, 185, 129, 0.25)" : "rgba(255, 255, 255, 0.08)",
                        color: isCurrent ? "#86efac" : "#94a3b8",
                        fontSize: 13,
                        fontWeight: 800,
                        letterSpacing: "1px",
                      }}
                    >
                      {milestone.status}
                    </span>
                  )}
                </div>

                <div
                  style={{
                    color: "#ffffff",
                    fontSize: 24,
                    fontWeight: 800,
                    marginBottom: 6,
                    letterSpacing: "0.4px",
                  }}
                >
                  {milestone.title}
                </div>

                <div
                  style={{
                    color: "#cbd5e1",
                    fontSize: 18,
                    fontWeight: 500,
                    lineHeight: 1.38,
                  }}
                >
                  {milestone.detail}
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Footer Note */}
      <div
        style={{
          marginTop: 20,
          color: "#64748b",
          fontSize: 16,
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
