import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export interface PhoneMockupProps {
  headline?: string;
  subHeadline?: string;
  senderName?: string;
  messageText?: string;
  notificationTitle?: string;
  actionText?: string;
  badgeText?: string;
  primaryColor?: string;
  secondaryColor?: string;
  footerStatusLabel?: string;
  footerStatusValue?: string;
  layoutVariant?: string;
}

export const PhoneMockup: React.FC<PhoneMockupProps> = ({
  headline = "JOIN THE DEBATE",
  subHeadline = "Share your view in the comments",
  senderName = "Community Thread",
  messageText = "Do institutions shape human behavior faster than personal values?",
  notificationTitle = "AUDIENCE POLL",
  actionText = "COMMENT BELOW",
  badgeText = "YOUR VERDICT?",
  primaryColor = "#ef4444",
  secondaryColor = "#38bdf8",
  footerStatusLabel = "Discussion Open",
  footerStatusValue = "Drop Your Take",
  layoutVariant = "comment_poll",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Entrance spring animation for the phone
  const phoneSpring = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 80 },
  });

  const phoneScale = interpolate(phoneSpring, [0, 1], [0.85, 1.0]);
  const phoneY = interpolate(phoneSpring, [0, 1], [150, 0]);

  // Cursor tap animation (taps button around frame 35)
  const cursorProgress = interpolate(frame, [25, 40, 50], [0, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const cursorOpacity = interpolate(frame, [20, 30, 55, 65], [0, 1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const rippleScale = interpolate(frame, [38, 55], [0.8, 2.2], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const rippleOpacity = interpolate(frame, [38, 55], [0.8, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Message typing progress
  const charsCount = Math.floor(
    interpolate(frame, [15, 45], [0, messageText.length], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    })
  );
  const displayedMessage = messageText.slice(0, charsCount);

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
      {/* Top Header Callout */}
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
            maxWidth: 900,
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

      {/* Realistic Smartphone Frame */}
      <div
        style={{
          width: 700,
          height: 1200,
          borderRadius: 56,
          background: "#030712",
          border: "12px solid #1e293b",
          boxShadow: `0 30px 80px rgba(0,0,0,0.9), 0 0 40px ${secondaryColor}22`,
          position: "relative",
          overflow: "hidden",
          transform: `translateY(${phoneY}px) scale(${phoneScale})`,
          display: "flex",
          flexDirection: "column",
        }}
      >
        {/* Dynamic Island / Notch */}
        <div
          style={{
            width: 170,
            height: 34,
            background: "#000000",
            borderRadius: 20,
            margin: "14px auto 10px auto",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "0 14px",
            boxSizing: "border-box",
            border: "1px solid #111827",
          }}
        >
          <div
            style={{
              width: 10,
              height: 10,
              borderRadius: "50%",
              background: "#0284c7",
            }}
          />
          <div
            style={{
              width: 10,
              height: 10,
              borderRadius: "50%",
              background: "#10b981",
              boxShadow: "0 0 8px #10b981",
            }}
          />
        </div>

        {/* Screen Status Bar */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            padding: "0 34px",
            color: "#94a3b8",
            fontSize: 16,
            fontWeight: 700,
            marginBottom: 24,
          }}
        >
          <span>09:41</span>
          <span style={{ letterSpacing: 2 }}>5G 100%</span>
        </div>

        {/* App Notification Card */}
        <div
          style={{
            margin: "0 24px",
            padding: "24px 22px",
            borderRadius: 28,
            background: "linear-gradient(145deg, #0f172a 0%, #1e1b4b 100%)",
            border: `1.5px solid ${primaryColor}88`,
            boxShadow: `0 12px 30px rgba(0,0,0,0.6)`,
            position: "relative",
          }}
        >
          <div
            style={{
              display: "flex",
              alignItems: "center",
              marginBottom: 12,
            }}
          >
            <div
              style={{
                width: 38,
                height: 38,
                borderRadius: 10,
                background: primaryColor,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                color: "#ffffff",
                fontWeight: 900,
                fontSize: 20,
                marginRight: 14,
              }}
            >
              !
            </div>
            <div>
              <div
                style={{
                  color: "#f87171",
                  fontSize: 15,
                  fontWeight: 800,
                  letterSpacing: 1,
                }}
              >
                {notificationTitle}
              </div>
              <div
                style={{
                  color: "#e2e8f0",
                  fontSize: 18,
                  fontWeight: 700,
                }}
              >
                {senderName}
              </div>
            </div>
          </div>

          <div
            style={{
              color: "#cbd5e1",
              fontSize: 21,
              lineHeight: 1.45,
              fontWeight: 500,
              minHeight: 80,
            }}
          >
            {displayedMessage}
            <span
              style={{
                opacity: frame % 15 > 7 ? 1 : 0,
                color: secondaryColor,
                fontWeight: 800,
              }}
            >
              |
            </span>
          </div>

          {/* Action Button */}
          <div
            style={{
              marginTop: 20,
              padding: "16px 0",
              borderRadius: 16,
              background: `linear-gradient(90deg, ${primaryColor} 0%, #dc2626 100%)`,
              color: "#ffffff",
              textAlign: "center",
              fontSize: 19,
              fontWeight: 800,
              letterSpacing: 1.5,
              position: "relative",
              overflow: "hidden",
              boxShadow: `0 4px 20px ${primaryColor}66`,
            }}
          >
            {actionText}

            {/* Tap Ripple */}
            {frame >= 38 && (
              <div
                style={{
                  position: "absolute",
                  left: "50%",
                  top: "50%",
                  width: 80,
                  height: 80,
                  marginLeft: -40,
                  marginTop: -40,
                  borderRadius: "50%",
                  background: "rgba(255,255,255,0.4)",
                  transform: `scale(${rippleScale})`,
                  opacity: rippleOpacity,
                  pointerEvents: "none",
                }}
              />
            )}
          </div>
        </div>

        {/* Ambient App Activity Simulation */}
        <div
          style={{
            margin: "24px 24px 0 24px",
            padding: "20px",
            borderRadius: 24,
            background: "rgba(15, 23, 42, 0.6)",
            border: "1px solid rgba(255, 255, 255, 0.08)",
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: 16,
            }}
          >
            <span style={{ color: "#94a3b8", fontSize: 16, fontWeight: 600 }}>
              {footerStatusLabel}
            </span>
            <span style={{ color: "#34d399", fontSize: 16, fontWeight: 700 }}>
              {footerStatusValue}
            </span>
          </div>
          <div
            style={{
              width: "100%",
              height: 8,
              borderRadius: 4,
              background: "#1e293b",
              overflow: "hidden",
            }}
          >
            <div
              style={{
                width: `${Math.min(100, frame * 2)}%`,
                height: "100%",
                background: `linear-gradient(90deg, ${secondaryColor}, #10b981)`,
              }}
            />
          </div>
        </div>

        {/* Animated Hand Cursor Pointer */}
        <div
          style={{
            position: "absolute",
            left: 350 + cursorProgress * 30,
            top: 480 - cursorProgress * 20,
            opacity: cursorOpacity,
            pointerEvents: "none",
            transform: `scale(${1 - cursorProgress * 0.15})`,
          }}
        >
          <svg
            width="48"
            height="48"
            viewBox="0 0 24 24"
            fill="none"
            stroke="#ffffff"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M3 3l7.07 16.97 2.51-7.39 7.39-2.51L3 3z" fill="#ffffff" />
          </svg>
        </div>
      </div>
    </div>
  );
};
