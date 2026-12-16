import React from "react";
import { Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

export interface MediaCutawayProps {
  headline?: string;
  subHeadline?: string;
  mediaUrl?: string;
  captionLabel?: string;
  sourceCitation?: string;
  badgeText?: string;
  primaryColor?: string;
  secondaryColor?: string;
  aspectRatio?: "square" | "portrait" | "landscape";
  objectPosition?: string;
  mediaWidth?: number;
  mediaHeight?: number;
  isLandscape?: boolean;
}

const resolveMediaSrc = (url?: string) => {
  if (!url) return undefined;
  if (url.startsWith("http://") || url.startsWith("https://") || url.startsWith("data:")) {
    return url;
  }
  return staticFile(url.replace(/^\/+/, ""));
};

export const MediaCutaway: React.FC<MediaCutawayProps> = ({
  headline = "ARCHIVAL EVIDENCE DOSSIER",
  subHeadline = "Verified Field Telemetry & Visual Documentation",
  mediaUrl,
  captionLabel = "PRIMARY SPECIMEN ANALYSIS",
  sourceCitation = "OFFICIAL REGULATORY ARCHIVE",
  badgeText = "FIELD EVIDENCE",
  primaryColor = "#06b6d4",
  secondaryColor = "#3b82f6",
  aspectRatio = "portrait",
  objectPosition = "50% 34%",
  mediaWidth = 0,
  mediaHeight = 0,
  isLandscape = false,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const isWide = Boolean(isLandscape || aspectRatio === "landscape" || (mediaWidth > 0 && mediaHeight > 0 && mediaWidth / mediaHeight > 1.15));
  const winW = 920;
  const winH = isWide
    ? (mediaWidth > 0 && mediaHeight > 0 ? Math.max(460, Math.min(620, Math.round(winW * (mediaHeight / mediaWidth)))) : 520)
    : aspectRatio === "square" ? 760 : 760;

  // Calm entrance spring animation
  const enterSpring = spring({
    frame,
    fps,
    config: { damping: 20, stiffness: 110, mass: 0.8 },
  });

  // Subtle Ken Burns push-in (no jarring jitter)
  const scale = interpolate(frame, [0, 150], [1.0, 1.06], {
    extrapolateRight: "clamp",
  });
  const panX = isWide ? 0 : interpolate(frame, [0, 150], [0, -14], {
    extrapolateRight: "clamp",
  });
  const panY = isWide ? 0 : interpolate(frame, [0, 150], [0, 8], {
    extrapolateRight: "clamp",
  });

  // Crosshair pulse
  const crosshairOpacity = interpolate(frame, [0, 20], [0, 0.7], {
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
          marginBottom: 30,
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

      {/* Media Window Container */}
      <div
        style={{
          width: winW,
          height: winH,
          borderRadius: 28,
          overflow: "hidden",
          position: "relative",
          background: "linear-gradient(145deg, #0f172a 0%, #030712 100%)",
          border: "2px solid rgba(255, 255, 255, 0.16)",
          boxShadow: `0 20px 60px rgba(0, 0, 0, 0.8), 0 0 40px ${primaryColor}22`,
          transform: `scale(${0.96 + enterSpring * 0.04})`,
          opacity: enterSpring,
        }}
      >
        {/* Media or Procedural Visual */}
        <div
          style={{
            width: "100%",
            height: "100%",
            transform: `scale(${scale}) translate(${panX}px, ${panY}px)`,
            transformOrigin: "center center",
            position: "relative",
          }}
        >
          {mediaUrl && resolveMediaSrc(mediaUrl) ? (
            <Img
              src={resolveMediaSrc(mediaUrl)!}
              style={{
                width: "100%",
                height: "100%",
                objectFit: isWide ? "contain" : "cover",
                backgroundColor: isWide ? "#050914" : undefined,
                objectPosition: isWide ? "center center" : (objectPosition || "50% 34%"),
              }}
            />
          ) : (
            <div
              style={{
                width: "100%",
                height: "100%",
                background: `radial-gradient(circle at 50% 40%, ${primaryColor}33 0%, #0b0f19 80%)`,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              {/* Geometric High-Tech Grid Pattern */}
              <svg width="100%" height="100%" style={{ position: "absolute", top: 0, left: 0, opacity: 0.15 }}>
                <defs>
                  <pattern id="gridPattern" width="40" height="40" patternUnits="userSpaceOnUse">
                    <path d="M 40 0 L 0 0 0 40" fill="none" stroke="#ffffff" strokeWidth="1" />
                  </pattern>
                </defs>
                <rect width="100%" height="100%" fill="url(#gridPattern)" />
              </svg>

              <div
                style={{
                  width: 140,
                  height: 140,
                  borderRadius: "50%",
                  border: `3px solid ${primaryColor}`,
                  boxShadow: `0 0 30px ${primaryColor}66`,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  marginBottom: 20,
                  position: "relative",
                }}
              >
                <div
                  style={{
                    width: 70,
                    height: 70,
                    borderRadius: "50%",
                    background: `linear-gradient(135deg, ${primaryColor}, ${secondaryColor})`,
                    boxShadow: `0 0 20px ${secondaryColor}`,
                  }}
                />
              </div>

              <div
                style={{
                  color: "#ffffff",
                  fontSize: 28,
                  fontWeight: 800,
                  letterSpacing: "2px",
                  textTransform: "uppercase",
                }}
              >
                {captionLabel}
              </div>
              <div
                style={{
                  color: "#64748b",
                  fontSize: 18,
                  fontWeight: 600,
                  letterSpacing: "1px",
                  marginTop: 8,
                }}
              >
                HIGH-RESOLUTION TELEMETRY FEED
              </div>
            </div>
          )}
        </div>

        {/* Cinematic Vignette Overlay */}
        <div
          style={{
            position: "absolute",
            inset: 0,
            background: "radial-gradient(circle at 50% 50%, transparent 45%, rgba(3, 7, 18, 0.75) 100%)",
            pointerEvents: "none",
          }}
        />

        {/* Viewfinder Crosshairs & Frame Corner Accents */}
        <div
          style={{
            position: "absolute",
            inset: 20,
            pointerEvents: "none",
            opacity: crosshairOpacity,
          }}
        >
          {/* Top-left corner */}
          <div style={{ position: "absolute", top: 0, left: 0, width: 24, height: 2, background: primaryColor }} />
          <div style={{ position: "absolute", top: 0, left: 0, width: 2, height: 24, background: primaryColor }} />
          {/* Top-right corner */}
          <div style={{ position: "absolute", top: 0, right: 0, width: 24, height: 2, background: primaryColor }} />
          <div style={{ position: "absolute", top: 0, right: 0, width: 2, height: 24, background: primaryColor }} />
          {/* Bottom-left corner */}
          <div style={{ position: "absolute", bottom: 0, left: 0, width: 24, height: 2, background: primaryColor }} />
          <div style={{ position: "absolute", bottom: 0, left: 0, width: 2, height: 24, background: primaryColor }} />
          {/* Bottom-right corner */}
          <div style={{ position: "absolute", bottom: 0, right: 0, width: 24, height: 2, background: primaryColor }} />
          <div style={{ position: "absolute", bottom: 0, right: 0, width: 2, height: 24, background: primaryColor }} />

          {/* Center Crosshair */}
          <div
            style={{
              position: "absolute",
              top: "50%",
              left: "50%",
              transform: "translate(-50%, -50%)",
              width: 30,
              height: 30,
            }}
          >
            <div style={{ position: "absolute", top: 14, left: 0, width: 30, height: 2, background: "rgba(255,255,255,0.4)" }} />
            <div style={{ position: "absolute", top: 0, left: 14, width: 2, height: 30, background: "rgba(255,255,255,0.4)" }} />
          </div>
        </div>

        {/* Bottom Glass Tag inside Frame */}
        <div
          style={{
            position: "absolute",
            bottom: 24,
            left: 24,
            right: 24,
            padding: "16px 24px",
            borderRadius: 16,
            background: "rgba(15, 23, 42, 0.94)",
            border: "1px solid rgba(255, 255, 255, 0.15)",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <div>
            <div style={{ color: "#38bdf8", fontSize: 16, fontWeight: 700, letterSpacing: "1px" }}>
              ARCHIVAL DOCUMENTARY FRAME
            </div>
            <div style={{ color: "#ffffff", fontSize: 22, fontWeight: 800, marginTop: 2 }}>
              {captionLabel}
            </div>
          </div>
          <div
            style={{
              padding: "6px 14px",
              borderRadius: 8,
              background: "rgba(34, 197, 94, 0.2)",
              border: "1px solid #22c55e",
              color: "#86efac",
              fontSize: 14,
              fontWeight: 800,
              letterSpacing: "1px",
            }}
          >
            • VERIFIED
          </div>
        </div>
      </div>

      {/* Source Citation Footer */}
      <div
        style={{
          marginTop: 20,
          color: "#64748b",
          fontSize: 18,
          fontWeight: 600,
          letterSpacing: "1px",
          textAlign: "center",
          maxWidth: 860,
          textTransform: "uppercase",
        }}
      >
        SOURCE: {sourceCitation}
      </div>
    </div>
  );
};
