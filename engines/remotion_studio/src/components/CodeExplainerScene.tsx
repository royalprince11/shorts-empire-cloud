import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export interface CodeExplainerProps {
  headline?: string;
  subHeadline?: string;
  badgeText?: string;
  explainerVariant?: "flowchart" | "stat_ring" | "vs_split" | "system_nodes";
  steps?: string[];
  metricNumber?: string;
  metricSuffix?: string;
  metricLabel?: string;
  leftTitle?: string;
  leftSubtitle?: string;
  rightTitle?: string;
  rightSubtitle?: string;
  centerLabel?: string;
  primaryColor?: string;
  secondaryColor?: string;
  skinBg?: string;
}

const cleanShort = (s?: string, maxChars = 46): string => {
  const t = (s || "").replace(/\s+/g, " ").trim();
  if (!t) return "";
  return t.length <= maxChars ? t : t.slice(0, maxChars - 1).trimEnd() + "…";
};

export const CodeExplainerScene: React.FC<CodeExplainerProps> = ({
  headline = "HOW IT WORKS",
  subHeadline = "",
  badgeText = "EXPLAINER",
  explainerVariant = "flowchart",
  steps = [],
  metricNumber = "75",
  metricSuffix = "%",
  metricLabel = "KEY METRIC",
  leftTitle = "OLD MODEL",
  leftSubtitle = "Traditional approach",
  rightTitle = "NEW SHIFT",
  rightSubtitle = "Modern disruption",
  centerLabel = "CORE SYSTEM",
  primaryColor = "#38BDF8",
  secondaryColor = "#FACC15",
  skinBg = "#060B18",
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const accent = primaryColor && primaryColor.startsWith("#") ? primaryColor : "#38BDF8";
  const gold = secondaryColor && secondaryColor.startsWith("#") ? secondaryColor : "#FACC15";
  const bg = skinBg && /^#(?:0|1|2)/i.test(skinBg.trim()) ? skinBg : "#060B18";

  const headSpring = spring({ frame, fps, config: { damping: 16, stiffness: 140 } });
  const headY = interpolate(headSpring, [0, 1], [-28, 0]);
  const headOp = interpolate(frame, [0, 10], [0, 1], { extrapolateRight: "clamp" });

  // Subtle animated ambient glow drift
  const glowShift = Math.sin(frame * 0.04) * 35;
  const gridShift = (frame * 0.6) % 48;

  const safeSteps = (steps && steps.length >= 2 ? steps : [
    cleanShort(headline, 34) || "Core Trigger",
    cleanShort(subHeadline, 42) || "Key Mechanism Shift",
    "Direct Real-World Impact",
  ]).slice(0, 3);
  while (safeSteps.length < 3) {
    safeSteps.push(safeSteps.length === 1 ? (cleanShort(subHeadline, 38) || "Key Turning Point") : "Real-World Outcome");
  }

  // Metric parsing for stat_ring
  const cleanNumRaw = (metricNumber || "").replace(/[^0-9.]/g, "");
  const targetVal = parseFloat(cleanNumRaw) || 75;
  const decimals = cleanNumRaw.includes(".") ? Math.min(2, cleanNumRaw.split(".")[1].length) : 0;
  const countProg = Math.min(1, frame / 22);
  const easedCount = 1 - Math.pow(1 - countProg, 3);
  const currentVal = targetVal * easedCount;
  const displayVal = decimals > 0 ? currentVal.toFixed(decimals) : String(Math.round(currentVal));

  // Ring progress (0..1)
  const pctNorm = (metricSuffix || "").includes("%")
    ? Math.max(0.14, Math.min(0.96, targetVal / 100))
    : 0.78;
  const ringR = 172;
  const ringC = 2 * Math.PI * ringR;
  const ringOffset = ringC * (1 - pctNorm * easedCount);

  return (
    <AbsoluteFill style={{ backgroundColor: bg, overflow: "hidden", fontFamily: "'Poppins', 'Inter', sans-serif" }}>
      {/* 1. Ambient Claude/Linear-style Radial Glows */}
      <div
        style={{
          position: "absolute",
          top: 120 + glowShift,
          left: 140,
          width: 800,
          height: 800,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${accent}24 0%, transparent 68%)`,
          filter: "blur(30px)",
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: 340 - glowShift,
          right: -120,
          width: 680,
          height: 680,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${gold}18 0%, transparent 66%)`,
          filter: "blur(32px)",
        }}
      />

      {/* 2. Subtle Precision Dot-Grid Background */}
      <svg width="1080" height="1920" style={{ position: "absolute", inset: 0, opacity: 0.22 }}>
        <defs>
          <pattern id="ceDotGrid" x={gridShift} y={gridShift} width="48" height="48" patternUnits="userSpaceOnUse">
            <circle cx="2" cy="2" r="1.5" fill="rgba(148,163,184,0.65)" />
          </pattern>
        </defs>
        <rect width="1080" height="1920" fill="url(#ceDotGrid)" />
      </svg>

      {/* 3. Top Header Zone (y=130..340) */}
      <div
        style={{
          position: "absolute",
          top: 132,
          left: 64,
          right: 64,
          textAlign: "center",
          transform: `translateY(${headY}px)`,
          opacity: headOp,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 10,
            padding: "8px 22px",
            borderRadius: 999,
            background: `${accent}1E`,
            border: `1.5px solid ${accent}88`,
            marginBottom: 18,
          }}
        >
          <div style={{ width: 9, height: 9, borderRadius: "50%", background: accent, boxShadow: `0 0 12px ${accent}` }} />
          <span style={{ color: accent, fontSize: 20, fontWeight: 800, letterSpacing: 2.6, textTransform: "uppercase" }}>
            {cleanShort(badgeText, 24) || "BREAKDOWN"}
          </span>
        </div>

        <div
          style={{
            fontFamily: "'Anton', 'Poppins', sans-serif",
            fontSize: 64,
            lineHeight: 1.06,
            letterSpacing: 1.4,
            color: "#F8FAFC",
            textTransform: "uppercase",
            textShadow: "0 8px 28px rgba(0,0,0,0.65)",
          }}
        >
          {cleanShort(headline, 36)}
        </div>

        {subHeadline ? (
          <div
            style={{
              marginTop: 14,
              fontSize: 27,
              fontWeight: 600,
              color: "#CBD5E1",
              lineHeight: 1.3,
              padding: "0 20px",
            }}
          >
            {cleanShort(subHeadline, 72)}
          </div>
        ) : null}
      </div>

      {/* 4. MAIN INTERACTIVE MOTION STAGE (Strictly y=420..1330 — 100% above bottom subtitles!) */}
      <div
        style={{
          position: "absolute",
          top: 420,
          left: 56,
          right: 56,
          height: 910,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          alignItems: "center",
        }}
      >
        {/* === VARIANT A: FLOWCHART (3-Step Animated Glowing Vertical Pipeline) === */}
        {explainerVariant === "flowchart" && (
          <div style={{ position: "relative", width: "100%", height: 780 }}>
            {/* Animated Vertical Connector Spine + Travelling Glowing Pulses */}
            <svg width="968" height="780" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
              {[180, 445].map((yStart, idx) => {
                const drawP = interpolate(frame, [10 + idx * 14, 24 + idx * 14], [0, 1], {
                  extrapolateLeft: "clamp",
                  extrapolateRight: "clamp",
                });
                const len = 82;
                const pulseY = yStart + ((frame * 3.2 + idx * 40) % len);
                return (
                  <g key={idx}>
                    <line
                      x1="126"
                      y1={yStart}
                      x2="126"
                      y2={yStart + len}
                      stroke="rgba(148,163,184,0.22)"
                      strokeWidth="4"
                      strokeLinecap="round"
                    />
                    <line
                      x1="126"
                      y1={yStart}
                      x2="126"
                      y2={yStart + len * drawP}
                      stroke={accent}
                      strokeWidth="4.5"
                      strokeLinecap="round"
                    />
                    {drawP > 0.8 && (
                      <circle cx="126" cy={pulseY} r="7" fill={gold} opacity={0.95} />
                    )}
                  </g>
                );
              })}
            </svg>

            {safeSteps.map((stepText, idx) => {
              const delay = 4 + idx * 13;
              const s = spring({ frame: Math.max(0, frame - delay), fps, config: { damping: 15, stiffness: 150 } });
              const tx = interpolate(s, [0, 1], [60, 0]);
              const op = interpolate(frame, [delay, delay + 9], [0, 1], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp",
              });
              const isHighlighted = idx === Math.min(2, Math.floor((frame / Math.max(1, durationInFrames)) * 3));
              const stepCol = idx === 2 ? gold : accent;
              return (
                <div
                  key={idx}
                  style={{
                    position: "absolute",
                    top: 16 + idx * 265,
                    left: 16,
                    right: 16,
                    height: 176,
                    borderRadius: 28,
                    background: isHighlighted
                      ? `linear-gradient(135deg, rgba(15,23,42,0.92), ${stepCol}22)`
                      : "rgba(15, 23, 42, 0.78)",
                    border: `2px solid ${isHighlighted ? stepCol : "rgba(148,163,184,0.24)"}`,
                    boxShadow: isHighlighted
                      ? `0 22px 54px rgba(0,0,0,0.58), 0 0 32px ${stepCol}30`
                      : "0 16px 38px rgba(0,0,0,0.45)",
                    display: "flex",
                    alignItems: "center",
                    padding: "0 34px",
                    gap: 28,
                    transform: `translateX(${tx}px) scale(${isHighlighted ? 1.015 : 1})`,
                    opacity: op,
                  }}
                >
                  <div
                    style={{
                      width: 84,
                      height: 84,
                      borderRadius: 22,
                      flexShrink: 0,
                      background: `${stepCol}20`,
                      border: `2px solid ${stepCol}`,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      fontSize: 34,
                      fontWeight: 900,
                      color: stepCol,
                      boxShadow: `0 0 22px ${stepCol}38`,
                    }}
                  >
                    0{idx + 1}
                  </div>
                  <div style={{ flex: 1 }}>
                    <div
                      style={{
                        fontSize: 18,
                        fontWeight: 800,
                        letterSpacing: 2.2,
                        color: stepCol,
                        textTransform: "uppercase",
                        marginBottom: 6,
                      }}
                    >
                      {idx === 0 ? "STAGE 01 • TRIGGER" : idx === 1 ? "STAGE 02 • MECHANISM" : "STAGE 03 • IMPACT"}
                    </div>
                    <div style={{ fontSize: 33, fontWeight: 800, color: "#F8FAFC", lineHeight: 1.2 }}>
                      {cleanShort(stepText, 48)}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* === VARIANT B: STAT RING (Animated Circular SVG Gauge + Odometer Counter) === */}
        {explainerVariant === "stat_ring" && (
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", width: "100%" }}>
            <div style={{ position: "relative", width: 460, height: 460, display: "flex", alignItems: "center", justifyContent: "center" }}>
              <svg width="460" height="460" style={{ position: "absolute", inset: 0 }}>
                {/* Rotating Outer Telemetry Ring */}
                <circle
                  cx="230"
                  cy="230"
                  r="212"
                  fill="none"
                  stroke={`${accent}35`}
                  strokeWidth="2.5"
                  strokeDasharray="10 14"
                  transform={`rotate(${(frame * 0.9) % 360} 230 230)`}
                />
                {/* Track */}
                <circle cx="230" cy="230" r={ringR} fill="rgba(15,23,42,0.72)" stroke="rgba(148,163,184,0.18)" strokeWidth="26" />
                {/* Animated Progress Arc */}
                <circle
                  cx="230"
                  cy="230"
                  r={ringR}
                  fill="none"
                  stroke={accent}
                  strokeWidth="26"
                  strokeLinecap="round"
                  strokeDasharray={ringC}
                  strokeDashoffset={ringOffset}
                  transform="rotate(-90 230 230)"
                />
              </svg>
              <div style={{ textAlign: "center", zIndex: 2 }}>
                <div
                  style={{
                    fontFamily: "'Anton', 'Poppins', sans-serif",
                    fontSize: 108,
                    lineHeight: 1.0,
                    color: "#FFFFFF",
                    textShadow: `0 0 36px ${accent}88`,
                  }}
                >
                  {displayVal}
                  <span style={{ color: gold, fontSize: 74 }}>{metricSuffix}</span>
                </div>
                <div
                  style={{
                    marginTop: 12,
                    fontSize: 22,
                    fontWeight: 800,
                    letterSpacing: 2.4,
                    color: accent,
                    textTransform: "uppercase",
                  }}
                >
                  {cleanShort(metricLabel, 24) || "VERIFIED METRIC"}
                </div>
              </div>
            </div>

            {/* Bottom Insight Bar Card */}
            <div
              style={{
                marginTop: 44,
                width: "94%",
                padding: "28px 34px",
                borderRadius: 26,
                background: "rgba(15, 23, 42, 0.84)",
                border: `1.5px solid ${accent}55`,
                boxShadow: "0 20px 50px rgba(0,0,0,0.5)",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
                <span style={{ fontSize: 24, fontWeight: 700, color: "#E2E8F0" }}>
                  {cleanShort(safeSteps[0], 34)}
                </span>
                <span style={{ fontSize: 26, fontWeight: 900, color: gold }}>
                  {displayVal}{metricSuffix}
                </span>
              </div>
              <div style={{ width: "100%", height: 18, borderRadius: 999, background: "rgba(255,255,255,0.1)", overflow: "hidden" }}>
                <div
                  style={{
                    width: `${Math.round(pctNorm * easedCount * 100)}%`,
                    height: "100%",
                    borderRadius: 999,
                    background: `linear-gradient(90deg, ${accent}, ${gold})`,
                  }}
                />
              </div>
            </div>
          </div>
        )}

        {/* === VARIANT C: VS SPLIT (Apple-Glass Contrast Shift Cards) === */}
        {explainerVariant === "vs_split" && (() => {
          const leftS = spring({ frame: Math.max(0, frame - 3), fps, config: { damping: 16, stiffness: 150 } });
          const rightS = spring({ frame: Math.max(0, frame - 14), fps, config: { damping: 16, stiffness: 150 } });
          const vsPop = spring({ frame: Math.max(0, frame - 9), fps, config: { damping: 12, stiffness: 180 } });
          return (
            <div style={{ position: "relative", width: "96%", height: 740, display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
              {/* Top Card: Contrast A */}
              <div
                style={{
                  height: 315,
                  borderRadius: 30,
                  background: "linear-gradient(135deg, rgba(30,41,59,0.88), rgba(239,68,68,0.14))",
                  border: "2px solid rgba(248,113,113,0.52)",
                  padding: "36px 40px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                  transform: `translateX(${interpolate(leftS, [0, 1], [-80, 0])}px)`,
                  opacity: interpolate(frame, [2, 12], [0, 1], { extrapolateRight: "clamp" }),
                  boxShadow: "0 20px 50px rgba(0,0,0,0.48)",
                }}
              >
                <div style={{ fontSize: 20, fontWeight: 800, letterSpacing: 2.5, color: "#FCA5A5", marginBottom: 12 }}>
                  SIDE A • CONVENTIONAL
                </div>
                <div style={{ fontSize: 44, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.12 }}>
                  {cleanShort(leftTitle, 32)}
                </div>
                <div style={{ marginTop: 14, fontSize: 27, fontWeight: 600, color: "#CBD5E1", lineHeight: 1.3 }}>
                  {cleanShort(leftSubtitle, 62)}
                </div>
              </div>

              {/* Center Glowing VS Badge */}
              <div
                style={{
                  position: "absolute",
                  top: "50%",
                  left: "50%",
                  width: 112,
                  height: 112,
                  marginLeft: -56,
                  marginTop: -56,
                  borderRadius: "50%",
                  background: `linear-gradient(135deg, ${accent}, ${gold})`,
                  color: "#020617",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontFamily: "'Anton', sans-serif",
                  fontSize: 42,
                  letterSpacing: 2,
                  border: "5px solid #060B18",
                  boxShadow: `0 0 42px ${accent}88`,
                  transform: `scale(${vsPop})`,
                  zIndex: 5,
                }}
              >
                VS
              </div>

              {/* Bottom Card: Contrast B */}
              <div
                style={{
                  height: 315,
                  borderRadius: 30,
                  background: `linear-gradient(135deg, rgba(15,23,42,0.92), ${accent}26)`,
                  border: `2.5px solid ${accent}`,
                  padding: "36px 40px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                  transform: `translateX(${interpolate(rightS, [0, 1], [80, 0])}px)`,
                  opacity: interpolate(frame, [12, 22], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
                  boxShadow: `0 24px 60px rgba(0,0,0,0.56), 0 0 38px ${accent}28`,
                }}
              >
                <div style={{ fontSize: 20, fontWeight: 800, letterSpacing: 2.5, color: accent, marginBottom: 12 }}>
                  SIDE B • REALITY SHIFT
                </div>
                <div style={{ fontSize: 44, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.12 }}>
                  {cleanShort(rightTitle, 32)}
                </div>
                <div style={{ marginTop: 14, fontSize: 27, fontWeight: 600, color: "#E2E8F0", lineHeight: 1.3 }}>
                  {cleanShort(rightSubtitle, 62)}
                </div>
              </div>
            </div>
          );
        })()}

        {/* === VARIANT D: SYSTEM NODES (Claude-Style Animated Hub & Spoke Architecture) === */}
        {explainerVariant === "system_nodes" && (() => {
          const hubS = spring({ frame, fps, config: { damping: 14, stiffness: 150 } });
          const packetT = (frame % 36) / 36;
          return (
            <div style={{ position: "relative", width: 960, height: 820 }}>
              <svg width="960" height="820" style={{ position: "absolute", inset: 0 }}>
                {/* Hub-to-3-Node Curved Data Lines */}
                {[
                  { x1: 480, y1: 230, x2: 220, y2: 530 },
                  { x1: 480, y1: 230, x2: 740, y2: 530 },
                  { x1: 480, y1: 230, x2: 480, y2: 675 },
                ].map((ln, idx) => {
                  const drawP = interpolate(frame, [8 + idx * 7, 24 + idx * 7], [0, 1], {
                    extrapolateLeft: "clamp",
                    extrapolateRight: "clamp",
                  });
                  const curX = ln.x1 + (ln.x2 - ln.x1) * drawP;
                  const curY = ln.y1 + (ln.y2 - ln.y1) * drawP;
                  const px = ln.x1 + (ln.x2 - ln.x1) * packetT;
                  const py = ln.y1 + (ln.y2 - ln.y1) * packetT;
                  return (
                    <g key={idx}>
                      <line
                        x1={ln.x1}
                        y1={ln.y1}
                        x2={curX}
                        y2={curY}
                        stroke={idx === 2 ? gold : accent}
                        strokeWidth="4"
                        strokeDasharray="10 8"
                        opacity={0.78}
                      />
                      {drawP > 0.9 && (
                        <circle cx={px} cy={py} r="8" fill={idx === 2 ? gold : "#FFFFFF"} />
                      )}
                    </g>
                  );
                })}
                {/* Rotating Concentric Hub Rings */}
                <circle
                  cx="480"
                  cy="210"
                  r="142"
                  fill="none"
                  stroke={`${accent}55`}
                  strokeWidth="3"
                  strokeDasharray="14 12"
                  transform={`rotate(${(frame * 1.1) % 360} 480 210)`}
                />
              </svg>

              {/* Central Pulsing Core Engine Hub */}
              <div
                style={{
                  position: "absolute",
                  top: 90,
                  left: 360,
                  width: 240,
                  height: 240,
                  borderRadius: "50%",
                  background: `radial-gradient(circle, ${accent}38 0%, rgba(15,23,42,0.96) 72%)`,
                  border: `3px solid ${accent}`,
                  boxShadow: `0 0 55px ${accent}50`,
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  justifyContent: "center",
                  textAlign: "center",
                  padding: 20,
                  transform: `scale(${hubS})`,
                }}
              >
                <div style={{ fontSize: 17, fontWeight: 800, letterSpacing: 2.4, color: gold, marginBottom: 6 }}>
                  CORE ENGINE
                </div>
                <div style={{ fontSize: 28, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.15 }}>
                  {cleanShort(centerLabel, 22)}
                </div>
              </div>

              {/* 3 Satellite Glass Concept Nodes */}
              {[
                { top: 455, left: 20, w: 420, tag: "NODE 01", text: safeSteps[0], col: accent, delay: 10 },
                { top: 455, left: 520, w: 420, tag: "NODE 02", text: safeSteps[1], col: accent, delay: 18 },
                { top: 640, left: 160, w: 640, tag: "OUTCOME", text: safeSteps[2], col: gold, delay: 26 },
              ].map((nd, idx) => {
                const ns = spring({ frame: Math.max(0, frame - nd.delay), fps, config: { damping: 15, stiffness: 150 } });
                return (
                  <div
                    key={idx}
                    style={{
                      position: "absolute",
                      top: nd.top,
                      left: nd.left,
                      width: nd.w,
                      minHeight: 148,
                      borderRadius: 24,
                      background: "rgba(15, 23, 42, 0.88)",
                      border: `2px solid ${nd.col}99`,
                      boxShadow: `0 18px 44px rgba(0,0,0,0.52), 0 0 24px ${nd.col}22`,
                      padding: "20px 26px",
                      display: "flex",
                      flexDirection: "column",
                      justifyContent: "center",
                      transform: `scale(${ns})`,
                      opacity: interpolate(frame, [nd.delay, nd.delay + 8], [0, 1], {
                        extrapolateLeft: "clamp",
                        extrapolateRight: "clamp",
                      }),
                    }}
                  >
                    <div style={{ fontSize: 16, fontWeight: 800, letterSpacing: 2.2, color: nd.col, marginBottom: 6 }}>
                      {nd.tag}
                    </div>
                    <div style={{ fontSize: 27, fontWeight: 800, color: "#F8FAFC", lineHeight: 1.22 }}>
                      {cleanShort(nd.text, 40)}
                    </div>
                  </div>
                );
              })}
            </div>
          );
        })()}
      </div>
    </AbsoluteFill>
  );
};
