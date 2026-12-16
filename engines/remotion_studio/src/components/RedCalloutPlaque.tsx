import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_BODY, FONT_DISPLAY } from "../styles/typography";

export interface OpeningHookBannerProps {
  headline: string;
  topLine?: string;
  yellowLine?: string;
}

/** Word-level overlap + prefix check to block redundant captions/plaques (>60% match). */
export function isDuplicateText(a?: string, b?: string): boolean {
  const norm = (s?: string) =>
    (s || "")
      .toLowerCase()
      .replace(/[^a-z0-9\s]/g, " ")
      .trim()
      .split(/\s+/)
      .filter(Boolean);
  const wa = norm(a);
  const wb = norm(b);
  if (wa.length === 0 || wb.length === 0) return false;
  const sa = wa.join(" ");
  const sb = wb.join(" ");
  if (sa === sb || (sa.length >= 4 && sb.includes(sa)) || (sb.length >= 4 && sa.includes(sb))) {
    return true;
  }
  const setA = new Set(wa);
  const setB = new Set(wb);
  let overlap = 0;
  setA.forEach((w) => {
    if (setB.has(w)) overlap += 1;
  });
  const ratio = overlap / Math.max(1, Math.min(setA.size, setB.size));
  return ratio > 0.6;
}

/** Auto-fits Anton display font size so any line/longest word never overflows or clips horizontally. */
export function computeAutoFitFontSize(
  text: string,
  minPx: number,
  maxPx: number,
  maxBoxWidth: number
): number {
  const clean = (text || "").trim();
  if (!clean) return maxPx;
  const chars = clean.length;
  const longestWord = clean.split(/\s+/).reduce((acc, w) => Math.max(acc, w.length), 1);
  // Anton condensed glyph factor ~0.50em average, ~0.56em for widest single uppercase token
  const byLine = Math.floor(maxBoxWidth / Math.max(1, chars * 0.51));
  const byLongest = Math.floor((maxBoxWidth * 0.92) / Math.max(1, longestWord * 0.56));
  return Math.max(minPx, Math.min(maxPx, byLine, byLongest));
}

/** Balances arbitrary hook words across 2 punchy lines (max 2-4 words per line, never slicing mid-word). */
function splitHookLines(headline: string, topLine?: string, yellowLine?: string): [string, string] {
  if (topLine && yellowLine && topLine.trim() && yellowLine.trim()) {
    return [topLine.trim().toUpperCase(), yellowLine.trim().toUpperCase()];
  }
  const words = (headline || "WATCH THIS NOW").trim().split(/\s+/).filter(Boolean);
  if (words.length <= 1) {
    return ["THE HIDDEN SHIFT", (words[0] || "EXPLAINED").toUpperCase()];
  }
  if (words.length === 2) {
    return [words[0].toUpperCase(), words[1].toUpperCase()];
  }
  const splitAt = Math.ceil(words.length / 2);
  return [
    words.slice(0, splitAt).join(" ").toUpperCase(),
    words.slice(splitAt).join(" ").toUpperCase(),
  ];
}

export const OpeningHookBanner: React.FC<OpeningHookBannerProps> = ({
  headline,
  topLine,
  yellowLine,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 170, mass: 0.75 },
  });
  const [line1, line2] = splitHookLines(headline, topLine, yellowLine);
  const f1 = computeAutoFitFontSize(line1, 38, 70, 920);
  const f2 = computeAutoFitFontSize(line2, 36, 68, 860);

  return (
    <div
      style={{
        position: "absolute",
        top: 185,
        left: 64,
        right: 64,
        zIndex: 14,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        textAlign: "center",
        boxSizing: "border-box",
        opacity: pop,
        transform: `translateY(${(1 - pop) * -18}px) scale(${0.94 + 0.06 * pop})`,
        pointerEvents: "none",
      }}
    >
      {/* Line 1: Bold uppercase crisp white text auto-fit within safe width */}
      <div
        style={{
          fontFamily: FONT_DISPLAY,
          fontSize: f1,
          fontWeight: 400,
          lineHeight: 1.04,
          color: "#FFFFFF",
          letterSpacing: "0.02em",
          textTransform: "uppercase",
          WebkitTextStroke: "2px rgba(0, 0, 0, 0.92)",
          paintOrder: "stroke fill",
          textShadow: "0 6px 26px rgba(0, 0, 0, 0.96), 0 2px 6px rgba(0, 0, 0, 0.95)",
          marginBottom: 12,
          maxWidth: 940,
          overflowWrap: "break-word",
          wordBreak: "normal",
        }}
      >
        {line1}
      </div>

      {/* Line 2: Solid Bright Yellow Highlight Bar (#FFE600) auto-fit with zero horizontal clipping */}
      <div
        style={{
          display: "inline-block",
          maxWidth: 920,
          backgroundColor: "#FFE600",
          padding: "9px 26px",
          borderRadius: 8,
          boxShadow: "0 14px 34px rgba(0, 0, 0, 0.72), 0 4px 0 #C49B00",
          transform: `scaleX(${interpolate(pop, [0, 1], [0.88, 1])})`,
          boxSizing: "border-box",
        }}
      >
        <span
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: f2,
            fontWeight: 400,
            lineHeight: 1.05,
            color: "#000000",
            letterSpacing: "0.018em",
            textTransform: "uppercase",
            display: "block",
            overflowWrap: "break-word",
            wordBreak: "normal",
          }}
        >
          {line2}
        </span>
      </div>
    </div>
  );
};

export interface RedCalloutPlaqueProps {
  label: string;
  sub?: string;
  headline?: string;
  showPin?: boolean;
  top?: number;
  align?: "left" | "center" | "right";
}

/**
 * 3D Glossy Crimson-Red Beveled Callout Plaque (#E01E1E) for short distinct stats/years/entities (1-3 words).
 * Never duplicates headline, never draws pointless arrows into empty space, locked inside safe UI zone.
 */
export const RedCalloutPlaque: React.FC<RedCalloutPlaqueProps> = ({
  label,
  sub,
  headline,
  showPin = false,
  top = 460,
  align = "right",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const words = (label || "").trim().split(/\s+/).filter(Boolean).slice(0, 6);
  const cleanLabel = words.join(" ").toUpperCase();
  if (!cleanLabel || isDuplicateText(cleanLabel, headline)) {
    return null;
  }

  let plaqueLines: string[] = [cleanLabel];
  if (words.length >= 3 && cleanLabel.length > 15) {
    const splitAt = Math.ceil(words.length / 2);
    plaqueLines = [words.slice(0, splitAt).join(" ").toUpperCase(), words.slice(splitAt).join(" ").toUpperCase()];
  }
  const longestPlaqueLine = plaqueLines.reduce((acc, ln) => (ln.length > acc.length ? ln : acc), "");

  const pop = spring({
    frame: Math.max(0, frame - 4),
    fps,
    config: { damping: 10, stiffness: 210, mass: 0.72 },
  });
  const pinLen = interpolate(pop, [0, 1], [0, 56], { extrapolateRight: "clamp" });
  const scale = interpolate(pop, [0, 1], [0.76, 1.0]);
  const fontSize = computeAutoFitFontSize(longestPlaqueLine, 20, 42, 490);

  // Clamp top into strict safe band (200..1080) above lower-third captions (1320+)
  const safeTop = Math.max(190, Math.min(1060, top));

  const posStyle: React.CSSProperties =
    align === "right"
      ? { right: 54, alignItems: "flex-end" }
      : align === "center"
        ? { left: 54, right: 54, alignItems: "center" }
        : { left: 54, alignItems: "flex-start" };

  return (
    <div
      style={{
        position: "absolute",
        top: safeTop,
        zIndex: 13,
        display: "flex",
        flexDirection: "column",
        ...posStyle,
        maxWidth: 620,
        opacity: Math.min(1, pop * 1.4),
        transform: `scale(${scale})`,
        transformOrigin: align === "right" ? "top right" : align === "center" ? "top center" : "top left",
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          position: "relative",
          padding: "12px 24px",
          borderRadius: 14,
          background: "linear-gradient(180deg, #F83B3B 0%, #E01E1E 54%, #AE0E0E 100%)",
          border: "3px solid #FFFFFF",
          boxShadow:
            "0 7px 0 #6D0606, 0 18px 40px rgba(0, 0, 0, 0.78), inset 0 2px 3px rgba(255, 255, 255, 0.55)",
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize,
            fontWeight: 400,
            lineHeight: 1.04,
            color: "#FFFFFF",
            letterSpacing: "0.025em",
            textTransform: "uppercase",
            textShadow: "0 3px 10px rgba(0, 0, 0, 0.55)",
            overflowWrap: "break-word",
            whiteSpace: "normal",
            textAlign: align === "center" ? "center" : align === "right" ? "right" : "left",
          }}
        >
          {plaqueLines.map((ln, idx) => (
            <div key={idx}>{ln}</div>
          ))}
        </div>
        {sub && !isDuplicateText(sub, cleanLabel) && !isDuplicateText(sub, headline) ? (
          <div
            style={{
              marginTop: 4,
              fontFamily: FONT_BODY,
              fontSize: 15,
              fontWeight: 800,
              color: "#FFE600",
              letterSpacing: "0.08em",
              textTransform: "uppercase",
            }}
          >
            {sub}
          </div>
        ) : null}
      </div>

      {showPin && (
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            marginLeft: align === "left" ? 36 : 0,
            marginRight: align === "right" ? 36 : 0,
          }}
        >
          <div
            style={{
              width: 3,
              height: pinLen,
              backgroundColor: "#FFFFFF",
              boxShadow: "0 0 10px rgba(0, 0, 0, 0.8)",
            }}
          />
          <div
            style={{
              width: 14,
              height: 14,
              borderRadius: "50%",
              backgroundColor: "#E01E1E",
              border: "3px solid #FFFFFF",
              boxShadow: "0 0 16px rgba(255, 255, 255, 0.9)",
            }}
          />
        </div>
      )}
    </div>
  );
};
