import React from "react";
import { Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

export interface HeadlineCutoutProps {
  headline?: string;
  subHeadline?: string;
  publication?: string;
  dateStamp?: string;
  highlightText?: string;
  mediaUrl?: string;
  sourceCitation?: string;
  primaryColor?: string;
  secondaryColor?: string;
  stampText?: string;
  layoutVariant?: string;
  skinBg?: string;
}

const resolveMediaSrc = (url?: string) => {
  if (!url) return undefined;
  if (url.startsWith("http://") || url.startsWith("https://") || url.startsWith("data:")) {
    return url;
  }
  return staticFile(url.replace(/^\/+/, ""));
};

export const HeadlineCutout: React.FC<HeadlineCutoutProps> = ({
  headline = "INVESTIGATIVE RECORD",
  subHeadline = "Verified findings confirm key developments",
  publication = "EDITORIAL DISPATCH",
  dateStamp = "VERIFIED RECORD",
  highlightText,
  mediaUrl,
  sourceCitation = "OFFICIAL ARCHIVE",
  primaryColor = "#e11d48",
  secondaryColor = "#fbbf24",
  stampText = "CONFIRMED",
  layoutVariant = "broadsheet_serif",
  skinBg = "#06090e",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const isManila = layoutVariant === "classified_memo";
  const isTabloid = layoutVariant === "breaking_tabloid";
  const cardBg = isManila ? "#efe7d6" : "#f8fafc";
  const cardBorder = isTabloid ? "3px solid #dc2626" : "2px solid #cbd5e1";

  // Entrance spring with slight paper-drop overshoot
  const dropSpring = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 120 },
  });

  const cardY = interpolate(dropSpring, [0, 1], [-80, 0]);
  const cardRotate = interpolate(frame, [0, 120], [isTabloid ? 1.1 : -1.2, isTabloid ? -0.6 : 0.8], { extrapolateRight: "clamp" });
  const cardScale = interpolate(dropSpring, [0, 1], [0.92, 1]);

  // Marker highlight sweep
  const highlightWidth = interpolate(frame, [12, 42], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Stamp slam at frame 25
  const stampSpring = spring({
    frame: frame - 25,
    fps,
    config: { damping: 10, stiffness: 180 },
  });
  const stampScale = interpolate(stampSpring, [0, 1], [2.2, 1]);
  const stampOpacity = interpolate(stampSpring, [0, 0.2, 1], [0, 1, 1]);

  const mediaSrc = resolveMediaSrc(mediaUrl);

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
        backgroundColor: skinBg,
        fontFamily: isManila ? "'Courier New', monospace" : "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
      }}
    >
      {/* Background ambient texture / subtle image */}
      {mediaSrc ? (
        <div
          style={{
            position: "absolute",
            inset: 0,
            opacity: 0.18,
            filter: "grayscale(100%) blur(4px)",
            transform: "scale(1.08)",
          }}
        >
          <Img src={mediaSrc} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </div>
      ) : (
        <div
          style={{
            position: "absolute",
            inset: 0,
            background: "radial-gradient(circle at 50% 30%, rgba(255,255,255,0.04) 0%, rgba(0,0,0,0.85) 100%)",
          }}
        />
      )}

      {/* Subtle halftone/grid overlay */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "linear-gradient(rgba(255,255,255,0.03) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.03) 1px, transparent 1px)",
          backgroundSize: "40px 40px",
          pointerEvents: "none",
        }}
      />

      {/* Main Editorial Card */}
      <div
        style={{
          width: 960,
          backgroundColor: cardBg,
          color: "#0f172a",
          borderRadius: isTabloid ? 8 : 20,
          padding: "48px 52px",
          boxShadow: "0 30px 80px rgba(0,0,0,0.85), 0 0 0 1px rgba(255,255,255,0.15)",
          transform: `translateY(${cardY}px) rotate(${cardRotate}deg) scale(${cardScale})`,
          position: "relative",
          zIndex: 10,
          overflow: "hidden",
          border: cardBorder,
        }}
      >
        {/* Paper tape clip at top */}
        <div
          style={{
            position: "absolute",
            top: -12,
            left: "50%",
            transform: "translateX(-50%)",
            width: 140,
            height: 28,
            backgroundColor: "rgba(251, 191, 36, 0.65)",
            borderRadius: 4,
            boxShadow: "0 2px 6px rgba(0,0,0,0.2)",
            border: "1px dashed rgba(217, 119, 6, 0.6)",
          }}
        />

        {/* Header Masthead */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            borderBottom: "3px double #0f172a",
            paddingBottom: 20,
            marginBottom: 36,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            <div
              style={{
                width: 14,
                height: 14,
                borderRadius: "50%",
                backgroundColor: primaryColor,
              }}
            />
            <span
              style={{
                fontSize: 24,
                fontWeight: 900,
                letterSpacing: "0.22em",
                textTransform: "uppercase",
                color: "#0f172a",
              }}
            >
              {publication}
            </span>
          </div>
          <span
            style={{
              fontSize: 18,
              fontWeight: 700,
              letterSpacing: "0.15em",
              color: "#64748b",
              textTransform: "uppercase",
            }}
          >
            {dateStamp}
          </span>
        </div>

        {/* Big Editorial Headline */}
        <div style={{ position: "relative", margin: "24px 0 32px 0" }}>
          {/* Yellow marker sweep behind headline */}
          <div
            style={{
              position: "absolute",
              left: -8,
              bottom: 8,
              width: `${highlightWidth}%`,
              height: 48,
              backgroundColor: "rgba(254, 240, 138, 0.75)",
              borderRadius: 6,
              zIndex: 1,
              transform: "skewX(-6deg)",
            }}
          />
          <h1
            style={{
              position: "relative",
              zIndex: 2,
              fontSize: 58,
              fontWeight: 900,
              lineHeight: 1.15,
              letterSpacing: "-0.02em",
              color: "#090d16",
              textTransform: "uppercase",
              wordBreak: "break-word",
              margin: 0,
            }}
          >
            {headline}
          </h1>
        </div>

        {/* Sub-headline / Context */}
        {subHeadline && (
          <p
            style={{
              fontSize: 28,
              lineHeight: 1.45,
              fontWeight: 500,
              color: "#334155",
              margin: "0 0 36px 0",
              borderLeft: `4px solid ${primaryColor}`,
              paddingLeft: 20,
              wordBreak: "break-word",
            }}
          >
            {subHeadline}
          </p>
        )}

        {/* Optional Embedded Cutout Media */}
        {mediaSrc && (
          <div
            style={{
              width: "100%",
              height: 380,
              borderRadius: 12,
              overflow: "hidden",
              marginBottom: 28,
              border: "1px solid #e2e8f0",
              boxShadow: "inset 0 2px 8px rgba(0,0,0,0.15)",
            }}
          >
            <Img
              src={mediaSrc}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
              }}
            />
          </div>
        )}

        {/* Footer Meta */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            borderTop: "1px solid #e2e8f0",
            paddingTop: 20,
          }}
        >
          <span
            style={{
              fontSize: 16,
              fontWeight: 800,
              letterSpacing: "0.12em",
              color: "#94a3b8",
              textTransform: "uppercase",
            }}
          >
            SRC: {sourceCitation}
          </span>
          <span
            style={{
              fontSize: 16,
              fontWeight: 700,
              color: "#64748b",
            }}
          >
            RESTRICTED RELEASE • EDITORIAL CUT
          </span>
        </div>

        {/* Slam Stamp Badge */}
        {stampText && frame >= 25 && (
          <div
            style={{
              position: "absolute",
              right: 40,
              bottom: 40,
              transform: `scale(${stampScale}) rotate(-14deg)`,
              opacity: stampOpacity,
              border: `5px solid ${primaryColor}`,
              borderRadius: 12,
              padding: "10px 24px",
              color: primaryColor,
              fontWeight: 900,
              fontSize: 34,
              letterSpacing: "0.18em",
              textTransform: "uppercase",
              backgroundColor: "rgba(255, 255, 255, 0.9)",
              boxShadow: "0 8px 24px rgba(0,0,0,0.3)",
              zIndex: 30,
            }}
          >
            {stampText}
          </div>
        )}
      </div>
    </div>
  );
};
