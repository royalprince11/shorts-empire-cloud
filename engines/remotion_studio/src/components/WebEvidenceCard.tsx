import React from "react";
import { Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_BODY, FONT_DISPLAY } from "../styles/typography";

export interface WebEvidenceCardProps {
  mediaUrl?: string;
  bgMediaUrl?: string;
  publisherName?: string;
  sourceUrl?: string;
  headline?: string;
  evidenceQuote?: string;
  highlightPhrase?: string;
  yearBadge?: string;
  captureMode?: "live_screenshot" | "verified_article";
  accentColor?: string;
}

const resolveSrc = (url?: string): string | undefined => {
  if (!url) return undefined;
  const trimmed = url.trim();
  if (!trimmed) return undefined;
  if (trimmed.startsWith("http://") || trimmed.startsWith("https://") || trimmed.startsWith("data:")) {
    return trimmed;
  }
  return staticFile(trimmed.replace(/^\/+/, ""));
};

const cleanDomain = (url?: string, fallback?: string): string => {
  if (url) {
    try {
      const u = new URL(url);
      return u.hostname.replace(/^www\./, "");
    } catch {
      // ignore invalid URL
    }
  }
  return (fallback || "verified-source.org").toLowerCase().replace(/\s+/g, "");
};

export const WebEvidenceCard: React.FC<WebEvidenceCardProps> = ({
  mediaUrl,
  bgMediaUrl,
  publisherName = "VERIFIED SOURCE",
  sourceUrl = "",
  headline = "VERIFIED EVIDENCE",
  evidenceQuote = "",
  highlightPhrase = "",
  yearBadge = "",
  captureMode = "verified_article",
  accentColor = "#A3E635",
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const enter = spring({
    frame,
    fps,
    config: { damping: 18, stiffness: 120, mass: 0.75 },
  });

  // Smooth neon-green highlighter sweep synced right after card lands
  const highlightSweep = interpolate(frame, [10, 34], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Subtle 3D editorial push-in across beat
  const driftScale = interpolate(frame, [0, Math.max(1, durationInFrames - 1)], [1.0, 1.045], {
    extrapolateRight: "clamp",
  });
  const tiltY = interpolate(frame, [0, Math.max(1, durationInFrames - 1)], [-1.6, 1.2], {
    extrapolateRight: "clamp",
  });

  const shotSrc = resolveSrc(mediaUrl);
  const bgSrc = resolveSrc(bgMediaUrl);
  const isScreenshot = captureMode === "live_screenshot" && Boolean(shotSrc);
  const domain = cleanDomain(sourceUrl, publisherName);

  // Split evidenceQuote to highlight the exact key phrase with animated neon marker
  const renderHighlightedQuote = () => {
    const quote = (evidenceQuote || headline || "").trim();
    const key = (highlightPhrase || "").trim();
    if (!key || key.length < 2) {
      return (
        <span
          style={{
            background: `linear-gradient(90deg, rgba(163, 230, 53, 0.34) ${highlightSweep}%, transparent ${highlightSweep}%)`,
            padding: "2px 6px",
            borderRadius: 6,
          }}
        >
          {quote}
        </span>
      );
    }
    const idx = quote.toLowerCase().indexOf(key.toLowerCase());
    if (idx === -1) {
      return (
        <>
          <span>{quote}</span>
          <div
            style={{
              marginTop: 18,
              display: "inline-block",
              position: "relative",
              padding: "6px 14px",
              borderRadius: 8,
              background: `linear-gradient(90deg, ${accentColor} ${highlightSweep}%, rgba(163, 230, 53, 0.12) ${highlightSweep}%)`,
              color: "#0A1326",
              fontWeight: 800,
              fontSize: 30,
              letterSpacing: "0.02em",
            }}
          >
            {key}
          </div>
        </>
      );
    }
    const before = quote.slice(0, idx);
    const match = quote.slice(idx, idx + key.length);
    const after = quote.slice(idx + key.length);
    return (
      <>
        {before}
        <span
          style={{
            background: `linear-gradient(90deg, ${accentColor} ${highlightSweep}%, rgba(163, 230, 53, 0.14) ${highlightSweep}%)`,
            color: "#09111F",
            fontWeight: 800,
            padding: "2px 8px",
            borderRadius: 7,
            boxDecorationBreak: "clone",
          }}
        >
          {match}
        </span>
        {after}
      </>
    );
  };

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        overflow: "hidden",
        backgroundColor: "#0A1326",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        padding: "130px 56px 360px 56px",
        boxSizing: "border-box",
      }}
    >
      {/* Contextual Dimmed Real Photo Backdrop (eliminates sterile empty black void) */}
      {bgSrc && (
        <Img
          src={bgSrc}
          style={{
            position: "absolute",
            inset: 0,
            width: "100%",
            height: "100%",
            objectFit: "cover",
            opacity: 0.24,
            filter: "blur(10px) saturate(1.1)",
            transform: `scale(${1.08 + (driftScale - 1) * 0.6})`,
          }}
        />
      )}

      {/* Editorial Dot-Grid + Soft Vignette */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage: "radial-gradient(rgba(148, 163, 184, 0.24) 1.5px, transparent 1.5px)",
          backgroundSize: "28px 28px",
          opacity: 0.55,
        }}
      />
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "radial-gradient(circle at 50% 42%, rgba(15, 31, 61, 0.35) 0%, rgba(6, 11, 22, 0.90) 85%)",
        }}
      />

      {/* Top Evidence Pill */}
      <div
        style={{
          position: "relative",
          zIndex: 3,
          display: "flex",
          alignItems: "center",
          gap: 12,
          padding: "10px 24px",
          borderRadius: 999,
          backgroundColor: "rgba(15, 23, 42, 0.92)",
          border: `1.5px solid rgba(163, 230, 53, 0.55)`,
          marginBottom: 28,
          opacity: 0.88 + 0.12 * enter,
          transform: `translateY(${(1 - enter) * -14}px)`,
        }}
      >
        <div
          style={{
            width: 12,
            height: 12,
            borderRadius: "50%",
            backgroundColor: accentColor,
            boxShadow: `0 0 12px ${accentColor}`,
          }}
        />
        <span
          style={{
            fontFamily: FONT_BODY,
            fontSize: 22,
            fontWeight: 800,
            letterSpacing: "0.10em",
            color: "#F8FAFC",
            textTransform: "uppercase",
          }}
        >
          {isScreenshot ? `LIVE SOURCE • ${publisherName}` : `VERIFIED REPORT • ${publisherName}`}
        </span>
        {yearBadge ? (
          <span
            style={{
              fontFamily: FONT_BODY,
              fontSize: 20,
              fontWeight: 800,
              color: "#09111F",
              backgroundColor: accentColor,
              padding: "2px 12px",
              borderRadius: 999,
            }}
          >
            {yearBadge}
          </span>
        ) : null}
      </div>

      {/* Main Browser Evidence Card (3D Editorial Perspective) */}
      <div
        style={{
          position: "relative",
          zIndex: 3,
          width: "100%",
          borderRadius: 28,
          overflow: "hidden",
          backgroundColor: "#F8FAFC",
          border: "2px solid rgba(255, 255, 255, 0.22)",
          boxShadow: "0 32px 80px rgba(0, 0, 0, 0.62), 0 0 0 1px rgba(163, 230, 53, 0.18)",
          opacity: 0.86 + 0.14 * enter,
          transform: `perspective(1200px) rotateY(${tiltY}deg) scale(${(0.95 + 0.05 * enter) * driftScale})`,
        }}
      >
        {/* Crisp Browser Window Chrome */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "16px 24px",
            backgroundColor: "#0F172A",
            borderBottom: "1px solid rgba(148, 163, 184, 0.22)",
          }}
        >
          <div style={{ display: "flex", gap: 9 }}>
            <div style={{ width: 13, height: 13, borderRadius: "50%", backgroundColor: "#EF4444" }} />
            <div style={{ width: 13, height: 13, borderRadius: "50%", backgroundColor: "#F59E0B" }} />
            <div style={{ width: 13, height: 13, borderRadius: "50%", backgroundColor: "#22C55E" }} />
          </div>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 8,
              backgroundColor: "rgba(30, 41, 59, 0.95)",
              padding: "6px 18px",
              borderRadius: 999,
              border: "1px solid rgba(148, 163, 184, 0.25)",
              maxWidth: "70%",
            }}
          >
            <span style={{ color: "#4ADE80", fontSize: 18, fontWeight: 800 }}>●</span>
            <span
              style={{
                fontFamily: FONT_BODY,
                fontSize: 20,
                fontWeight: 600,
                color: "#E2E8F0",
                whiteSpace: "nowrap",
                overflow: "hidden",
                textOverflow: "ellipsis",
              }}
            >
              https://{domain}
            </span>
          </div>
          <div style={{ width: 42 }} />
        </div>

        {/* Mode A: Real Playwright Webpage Screenshot + Animated Neon Highlighter Band */}
        {isScreenshot && shotSrc ? (
          <div style={{ position: "relative", backgroundColor: "#FFFFFF" }}>
            <div style={{ position: "relative", width: "100%", height: 610, overflow: "hidden" }}>
              <Img
                src={shotSrc}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  objectPosition: "50% 10%",
                  transform: `scale(${1.02 + (driftScale - 1) * 0.9})`,
                }}
              />
              {/* Animated Neon-Green Editorial Marker Sweep Across Key Article Zone */}
              <div
                style={{
                  position: "absolute",
                  left: 34,
                  right: 34,
                  top: "44%",
                  height: 76,
                  borderRadius: 10,
                  background: `linear-gradient(90deg, rgba(163, 230, 53, 0.36) ${highlightSweep}%, transparent ${highlightSweep}%)`,
                  borderLeft: highlightSweep > 5 ? `6px solid ${accentColor}` : "none",
                  mixBlendMode: "multiply",
                  pointerEvents: "none",
                }}
              />
            </div>

            {/* Verified Highlighted Fact Takeaway Strip */}
            <div
              style={{
                padding: "28px 34px 32px 34px",
                backgroundColor: "#0F172A",
                borderTop: `4px solid ${accentColor}`,
              }}
            >
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 34,
                  color: "#F8FAFC",
                  letterSpacing: "0.03em",
                  marginBottom: 12,
                  lineHeight: 1.15,
                }}
              >
                {publisherName}
              </div>
              <div
                style={{
                  fontFamily: FONT_BODY,
                  fontSize: 27,
                  lineHeight: 1.42,
                  color: "#E2E8F0",
                  fontWeight: 600,
                }}
              >
                {renderHighlightedQuote()}
              </div>
            </div>
          </div>
        ) : (
          /* Mode B: Authentic Editorial Source Article Card (when live site blocks headless bots) */
          <div
            style={{
              padding: "42px 42px 46px 42px",
              backgroundColor: "#F8FAFC",
              color: "#0F172A",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                marginBottom: 20,
                paddingBottom: 16,
                borderBottom: "2px solid #E2E8F0",
              }}
            >
              <span
                style={{
                  fontFamily: FONT_BODY,
                  fontSize: 22,
                  fontWeight: 800,
                  color: "#1D4ED8",
                  textTransform: "uppercase",
                  letterSpacing: "0.06em",
                }}
              >
                {publisherName}
              </span>
              <span
                style={{
                  fontFamily: FONT_BODY,
                  fontSize: 20,
                  fontWeight: 700,
                  color: "#475569",
                }}
              >
                VERIFIED FACT DOSSIER
              </span>
            </div>

            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 52,
                lineHeight: 1.12,
                color: "#0F172A",
                marginBottom: 26,
                letterSpacing: "0.02em",
              }}
            >
              {headline}
            </div>

            <div
              style={{
                fontFamily: FONT_BODY,
                fontSize: 33,
                lineHeight: 1.48,
                color: "#1E293B",
                fontWeight: 600,
              }}
            >
              {renderHighlightedQuote()}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
