import React, { useMemo } from "react";
import { Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import rough from "roughjs";

export interface PaperCollageShotProps {
  headline?: string;
  subHeadline?: string;
  badgeText?: string;
  highlightToken?: string;
  highlightMode?: "circle" | "underline" | "both";
  paperTheme?: "light_paper" | "dark_navy";
  mediaUrl?: string;
  cutoutUrl?: string;
  isCutoutPng?: boolean;
  primaryColor?: string;
  secondaryColor?: string;
  creditText?: string;
  layoutVariant?: "cutout_left" | "cutout_right" | "torn_poster" | "split_sheet" | string;
  skinBg?: string;
  fontStyle?: string;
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

export const PaperCollageShot: React.FC<PaperCollageShotProps> = ({
  headline = "DOCUMENTARY EVIDENCE BRIEF",
  subHeadline = "Verified archival breakdown and investigative field notes.",
  badgeText = "EDITORIAL DOSSIER",
  highlightToken = "",
  highlightMode = "both",
  paperTheme = "light_paper",
  mediaUrl,
  cutoutUrl,
  isCutoutPng = false,
  primaryColor = "#dc2626",
  secondaryColor = "#f59e0b",
  creditText = "",
  layoutVariant = "cutout_left",
  skinBg,
  fontStyle = "serif_editorial",
  objectPosition = "50% 30%",
  mediaWidth = 0,
  mediaHeight = 0,
  isLandscape = false,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const skinIsDark = Boolean(skinBg && /^#(?:0|1|2)/i.test(skinBg.trim()));
  const isDark = paperTheme === "dark_navy" || layoutVariant === "split_sheet" || skinIsDark;
  const isRightSpine = layoutVariant === "cutout_right" || layoutVariant === "split_sheet";
  const isTornPoster = layoutVariant === "torn_poster";
  const bgColor = isDark ? (skinBg || "#0b111e") : (isTornPoster ? "#ede6d6" : "#e8e6e1");
  const inkColor = isDark ? "#f8fafc" : "#111827";
  const mutedInk = isDark ? "#cbd5e1" : "#374151";
  const gridStroke = isDark ? "rgba(56, 189, 248, 0.10)" : "rgba(30, 41, 59, 0.08)";
  const redInk = primaryColor || "#dc2626";
  const headlineFont =
    fontStyle === "hud_mono"
      ? "'Courier New', monospace"
      : fontStyle === "brutalist_sans"
        ? "'Impact', 'Arial Black', sans-serif"
        : "Georgia, 'Times New Roman', serif";

  // Smooth calm paper animations (no jarring bounce/jitter)
  const enterSpring = spring({
    frame,
    fps,
    config: { damping: 20, stiffness: 120, mass: 0.8 },
  });

  const cutoutSpring = spring({
    frame: Math.max(0, frame - 2),
    fps,
    config: { damping: 20, stiffness: 115, mass: 0.8 },
  });

  const cutoutY = interpolate(cutoutSpring, [0, 1], [26, 0]);
  const cutoutRotate = interpolate(cutoutSpring, [0, 1], [-1.5, -0.5]);
  const cutoutScale = interpolate(cutoutSpring, [0, 1], [0.96, 1.0]);

  // Progressive reveal (0 -> 1) for hand-drawn RoughJS strokes
  const markerDrawProgress = interpolate(frame, [6, 26], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const dividerDrawProgress = interpolate(frame, [2, 18], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Deterministic RoughJS SVG paths (zero canvas race conditions inside Remotion)
  const roughPaths = useMemo(() => {
    const gen = rough.generator();

    // Vertical brushstroke-like multi-pass rough divider
    const dividerMain = gen.line(0, 0, 0, 1080, {
      roughness: 3.4,
      bowing: 2.2,
      strokeWidth: 9,
      stroke: redInk,
      seed: 42,
    });
    const dividerAccent = gen.line(6, 20, -4, 1040, {
      roughness: 4.1,
      bowing: 3.0,
      strokeWidth: 4,
      stroke: redInk,
      seed: 77,
    });

    // Animated hand-drawn red marker underline under headline
    const underline = gen.line(18, 22, 680, 16, {
      roughness: 2.6,
      bowing: 1.8,
      strokeWidth: 6,
      stroke: redInk,
      seed: 108,
    });
    const underlineSecond = gen.line(24, 32, 640, 27, {
      roughness: 2.2,
      bowing: 1.5,
      strokeWidth: 3.5,
      stroke: redInk,
      seed: 215,
    });

    // Hand-drawn oval marker circle around highlight token / stat badge (no fill property -> clean ring outline only)
    const circleMarker = gen.ellipse(190, 56, 355, 86, {
      roughness: 2.8,
      bowing: 2.1,
      strokeWidth: 5.5,
      stroke: redInk,
      curveStepCount: 18,
      seed: 314,
    });

    // Subtle paper cutout corner tape ticks
    const bracketTop = gen.rectangle(8, 8, 520, 620, {
      roughness: 1.9,
      bowing: 1.4,
      strokeWidth: 2.5,
      stroke: isDark ? "rgba(248, 250, 252, 0.35)" : "rgba(17, 24, 39, 0.25)",
      seed: 512,
    });

    return {
      divider: [...gen.toPaths(dividerMain), ...gen.toPaths(dividerAccent)],
      underline: [...gen.toPaths(underline), ...gen.toPaths(underlineSecond)],
      circle: gen.toPaths(circleMarker),
      frameBox: gen.toPaths(bracketTop),
    };
  }, [redInk, isDark]);

  const effectiveMedia = resolveMediaSrc(cutoutUrl || mediaUrl);
  const usingRembgCutout = Boolean(cutoutUrl || isCutoutPng);
  const landscapeFrame = Boolean(
    !usingRembgCutout && (isLandscape || (mediaWidth > 0 && mediaHeight > 0 && mediaWidth / mediaHeight > 1.15))
  );
  const polaroidW = landscapeFrame ? 780 : 620;
  const polaroidH = landscapeFrame
    ? (mediaWidth > 0 && mediaHeight > 0 ? Math.max(390, Math.min(480, Math.round(780 * (mediaHeight / mediaWidth)))) : 440)
    : 590;

  // Extract highlight token from prop or numeric/capitalized phrase in headline
  const derivedToken = useMemo(() => {
    if (highlightToken && highlightToken.trim()) return highlightToken.trim();
    const numMatch = headline.match(/(?:₹\s*[\d,]+|\$[\d,]+|[\d,]+(?:\.\d+)?%|\b\d{4}\b|\b\d+[\d,]*(?:\.\d+)?[KkMmBb]?\b)/);
    if (numMatch) return numMatch[0];
    return badgeText || "KEY FACT";
  }, [highlightToken, headline, badgeText]);

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        overflow: "hidden",
        backgroundColor: bgColor,
      }}
    >
      {/* 1. Engineering Graph Paper Grid */}
      <svg
        aria-hidden="true"
        width="1080"
        height="1920"
        style={{ position: "absolute", inset: 0, pointerEvents: "none" }}
      >
        <defs>
          <pattern id="editorialGraphGrid" width="40" height="40" patternUnits="userSpaceOnUse">
            <path d="M 40 0 L 0 0 0 40" fill="none" stroke={gridStroke} strokeWidth="1.2" />
          </pattern>
        </defs>
        <rect width="1080" height="1920" fill="url(#editorialGraphGrid)" />
      </svg>

      {/* Subtle Paper Torn / Editorial Edge Vignette */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: isDark
            ? "radial-gradient(circle at 50% 44%, transparent 48%, rgba(2, 6, 23, 0.72) 100%)"
            : "radial-gradient(circle at 50% 44%, transparent 54%, rgba(120, 113, 108, 0.24) 100%)",
          pointerEvents: "none",
        }}
      />

      {/* 2. Vertical Red Brushstroke Divider (Mirrors left/right by layoutVariant) */}
      <div
        style={{
          position: "absolute",
          top: 220,
          left: isRightSpine ? undefined : 112,
          right: isRightSpine ? 112 : undefined,
          width: 48,
          height: 1120,
          pointerEvents: "none",
          zIndex: 6,
          opacity: 0.92,
        }}
      >
        <svg width="48" height="1120" viewBox="-20 -10 48 1120" style={{ overflow: "visible" }}>
          {roughPaths.divider.map((p, idx) => (
            <path
              key={idx}
              d={p.d}
              fill="none"
              stroke={p.stroke}
              strokeWidth={p.strokeWidth}
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeDasharray="1300"
              strokeDashoffset={1300 * (1 - dividerDrawProgress)}
            />
          ))}
        </svg>
      </div>

      {/* 3. Main Content Column (Opposite Vertical Red Spine, Safe Within y=220..1430) */}
      <div
        style={{
          position: "absolute",
          top: 220,
          left: isRightSpine ? 68 : 155,
          right: isRightSpine ? 155 : 68,
          bottom: 460,
          display: "flex",
          flexDirection: isTornPoster ? "column-reverse" : "column",
          justifyContent: "space-between",
          gap: 14,
          border: layoutVariant === "split_sheet" ? `2px solid ${isDark ? "rgba(248,250,252,0.16)" : "rgba(17,24,39,0.22)"}` : undefined,
          padding: layoutVariant === "split_sheet" ? "18px 20px" : undefined,
          zIndex: 10,
        }}
      >
        {/* Top Dossier Masthead + RoughJS Marker Badge */}
        <div
          style={{
            opacity: enterSpring,
            transform: `translateY(${(1 - enterSpring) * -18}px)`,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 18 }}>
            <span
              style={{
                backgroundColor: isDark ? "#dc2626" : "#111827",
                color: "#ffffff",
                fontFamily: "'Courier New', monospace",
                fontSize: 18,
                fontWeight: 900,
                letterSpacing: "0.14em",
                padding: "7px 16px",
                textTransform: "uppercase",
                boxShadow: "4px 4px 0px rgba(220, 38, 38, 0.85)",
              }}
            >
              {badgeText || "INVESTIGATIVE FILE"}
            </span>

            {/* Highlighted Token with Animated RoughJS Red Marker Circle */}
            {(highlightMode === "circle" || highlightMode === "both") && derivedToken && (
              <div
                style={{
                  position: "relative",
                  display: "inline-flex",
                  alignItems: "center",
                  justifyContent: "center",
                  padding: "10px 28px",
                }}
              >
                <svg
                  width="380"
                  height="112"
                  viewBox="0 0 380 112"
                  style={{
                    position: "absolute",
                    left: "50%",
                    top: "50%",
                    transform: "translate(-50%, -50%)",
                    pointerEvents: "none",
                    overflow: "visible",
                  }}
                >
                  {roughPaths.circle.map((p, idx) => (
                    <path
                      key={idx}
                      d={p.d}
                      fill="none"
                      stroke={redInk}
                      strokeWidth={p.strokeWidth}
                      strokeLinecap="round"
                      strokeDasharray="1100"
                      strokeDashoffset={1100 * (1 - markerDrawProgress)}
                    />
                  ))}
                </svg>
                <span
                  style={{
                    fontFamily: "Georgia, 'Times New Roman', serif",
                    fontSize: 28,
                    fontWeight: 900,
                    color: isDark ? "#fde047" : "#991b1b",
                    letterSpacing: "0.04em",
                    textTransform: "uppercase",
                    whiteSpace: "nowrap",
                  }}
                >
                  {derivedToken}
                </span>
              </div>
            )}
          </div>

          {/* Editorial Serif Headline */}
          <h1
            style={{
              fontFamily: headlineFont,
              fontSize: 54,
              fontWeight: 900,
              color: inkColor,
              lineHeight: 1.12,
              margin: 0,
              letterSpacing: "-0.015em",
              textTransform: "uppercase",
            }}
          >
            {headline}
          </h1>

          {/* RoughJS Hand-Drawn Red Marker Underline */}
          {(highlightMode === "underline" || highlightMode === "both") && (
            <svg width="720" height="40" viewBox="0 0 720 40" style={{ display: "block", marginTop: 4 }}>
              {roughPaths.underline.map((p, idx) => (
                <path
                  key={idx}
                  d={p.d}
                  fill="none"
                  stroke={redInk}
                  strokeWidth={p.strokeWidth}
                  strokeLinecap="round"
                  strokeDasharray="900"
                  strokeDashoffset={900 * (1 - markerDrawProgress)}
                />
              ))}
            </svg>
          )}

          {/* Crisp Subheadline Annotation */}
          {subHeadline && (
            <p
              style={{
                fontFamily: "system-ui, -apple-system, sans-serif",
                fontSize: 25,
                fontWeight: 700,
                color: mutedInk,
                lineHeight: 1.35,
                margin: "12px 0 0 0",
                backgroundColor: isDark ? "rgba(15, 23, 42, 0.7)" : "rgba(255, 255, 255, 0.55)",
                borderLeft: `4px solid ${secondaryColor}`,
                padding: "10px 16px",
              }}
            >
              {subHeadline}
            </p>
          )}
        </div>

        {/* Center Hero Subject Cutout with 6px White Paper-Sticker Outline & Drop Shadow */}
        <div
          style={{
            position: "relative",
            width: "100%",
            height: 670,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            marginTop: 14,
            transform: `translateY(${cutoutY}px) rotate(${cutoutRotate}deg) scale(${cutoutScale})`,
            opacity: cutoutSpring,
          }}
        >
          {/* Decorative rough blueprint outline box behind subject */}
          <svg
            width="540"
            height="640"
            viewBox="0 0 540 640"
            style={{
              position: "absolute",
              pointerEvents: "none",
              opacity: 0.7,
            }}
          >
            {roughPaths.frameBox.map((p, idx) => (
              <path
                key={idx}
                d={p.d}
                fill="none"
                stroke={p.stroke}
                strokeWidth={p.strokeWidth}
              />
            ))}
          </svg>

          {effectiveMedia ? (
            <div
              style={{
                position: "relative",
                maxWidth: 820,
                maxHeight: 640,
                padding: usingRembgCutout ? 0 : 12,
                backgroundColor: usingRembgCutout ? "transparent" : "#ffffff",
                boxShadow: usingRembgCutout
                  ? "none"
                  : "0 20px 42px rgba(0, 0, 0, 0.42), 6px 6px 0px rgba(220, 38, 38, 0.9)",
                borderRadius: usingRembgCutout ? 0 : 4,
              }}
            >
              {/* Yellow Masking Tape accents for physical paper collage feel */}
              {!usingRembgCutout && (
                <>
                  <div
                    style={{
                      position: "absolute",
                      top: -16,
                      left: "22%",
                      width: 110,
                      height: 30,
                      backgroundColor: "rgba(251, 191, 36, 0.78)",
                      transform: "rotate(-6deg)",
                      zIndex: 12,
                      boxShadow: "0 2px 6px rgba(0,0,0,0.2)",
                    }}
                  />
                  <div
                    style={{
                      position: "absolute",
                      top: -14,
                      right: "20%",
                      width: 100,
                      height: 28,
                      backgroundColor: "rgba(251, 191, 36, 0.78)",
                      transform: "rotate(7deg)",
                      zIndex: 12,
                      boxShadow: "0 2px 6px rgba(0,0,0,0.2)",
                    }}
                  />
                </>
              )}

              <Img
                src={effectiveMedia}
                style={{
                  width: usingRembgCutout ? undefined : polaroidW,
                  height: usingRembgCutout ? undefined : polaroidH,
                  maxWidth: 780,
                  maxHeight: 610,
                  objectFit: (usingRembgCutout || landscapeFrame) ? "contain" : "cover",
                  backgroundColor: landscapeFrame ? "#0f172a" : undefined,
                  objectPosition: objectPosition || "50% 30%",
                  filter: usingRembgCutout
                    ? "grayscale(40%) contrast(1.12)"
                    : "grayscale(25%) contrast(1.08)",
                  display: "block",
                }}
              />
            </div>
          ) : (
            <div
              style={{
                width: 520,
                height: 460,
                backgroundColor: isDark ? "#1e293b" : "#ffffff",
                border: `4px solid ${inkColor}`,
                boxShadow: "10px 10px 0px #dc2626",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                padding: 36,
                textAlign: "center",
              }}
            >
              <span
                style={{
                  fontFamily: "'Courier New', monospace",
                  fontSize: 18,
                  fontWeight: 900,
                  color: redInk,
                  letterSpacing: "0.14em",
                  marginBottom: 14,
                }}
              >
                ARCHIVE RECORD
              </span>
              <span
                style={{
                  fontFamily: "Georgia, 'Times New Roman', serif",
                  fontSize: 40,
                  fontWeight: 900,
                  color: inkColor,
                  lineHeight: 1.2,
                }}
              >
                {derivedToken}
              </span>
            </div>
          )}
        </div>
      </div>

      {/* 4. Bottom Editorial Credit Strip (Safe above subtitle area at y=1480) */}
      {creditText && (
        <div
          style={{
            position: "absolute",
            bottom: 435,
            left: isRightSpine ? 68 : 155,
            zIndex: 11,
            opacity: enterSpring,
          }}
        >
          <span
            style={{
              fontFamily: "'Courier New', monospace",
              fontSize: 14,
              fontWeight: 700,
              color: isDark ? "#e2e8f0" : "#1f2937",
              backgroundColor: isDark ? "rgba(15, 23, 42, 0.85)" : "rgba(255, 255, 255, 0.82)",
              border: isDark ? "1px solid rgba(255,255,255,0.16)" : "1px solid rgba(17,24,39,0.22)",
              padding: "5px 12px",
              borderRadius: 4,
            }}
          >
            {creditText}
          </span>
        </div>
      )}
    </div>
  );
};
