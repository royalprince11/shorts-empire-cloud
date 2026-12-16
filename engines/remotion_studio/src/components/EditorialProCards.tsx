import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

const EditorialCanvas: React.FC<{
  badge?: string;
  accent?: string;
  children: React.ReactNode;
}> = ({ badge = "DEEP DIVE", accent = "#4ADE80", children }) => {
  const frame = useCurrentFrame();
  const driftX = interpolate(frame, [0, 300], [0, -28], { extrapolateRight: "extend" });
  const driftY = interpolate(frame, [0, 300], [0, -18], { extrapolateRight: "extend" });
  const pulse = 0.22 + 0.08 * Math.sin(frame / 22);

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        overflow: "hidden",
        backgroundColor: "#0A1326",
        fontFamily: "'Poppins', sans-serif",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        paddingTop: 145,
        paddingLeft: 56,
        paddingRight: 56,
        boxSizing: "border-box",
      }}
    >
      {/* Subtle moving dot-grid background */}
      <div
        style={{
          position: "absolute",
          inset: -60,
          backgroundImage:
            "radial-gradient(rgba(148, 163, 184, 0.28) 1.6px, transparent 1.6px)",
          backgroundSize: "30px 30px",
          transform: `translate(${driftX}px, ${driftY}px)`,
        }}
      />
      {/* Top & bottom ambient studio glow */}
      <div
        style={{
          position: "absolute",
          top: -180,
          left: "50%",
          width: 860,
          height: 620,
          marginLeft: -430,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${accent}38 0%, rgba(6,11,22,0) 70%)`,
          opacity: pulse + 0.65,
          pointerEvents: "none",
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: -220,
          left: "50%",
          width: 900,
          height: 540,
          marginLeft: -450,
          borderRadius: "50%",
          background: "radial-gradient(circle, rgba(37,99,235,0.28) 0%, rgba(6,11,22,0) 72%)",
          pointerEvents: "none",
        }}
      />

      {/* Top minimal live studio pill */}
      {badge ? (
        <div
          style={{
            position: "relative",
            zIndex: 10,
            display: "inline-flex",
            alignItems: "center",
            gap: 12,
            padding: "10px 26px",
            borderRadius: 999,
            backgroundColor: "rgba(15, 23, 42, 0.88)",
            border: `1.5px solid ${accent}66`,
            boxShadow: `0 8px 30px rgba(0,0,0,0.45), 0 0 24px ${accent}22`,
            marginBottom: 42,
          }}
        >
          <span
            style={{
              width: 11,
              height: 11,
              borderRadius: "50%",
              backgroundColor: accent,
              boxShadow: `0 0 14px ${accent}`,
              display: "inline-block",
            }}
          />
          <span
            style={{
              color: "#E2E8F0",
              fontSize: 22,
              fontWeight: 700,
              letterSpacing: "2px",
              textTransform: "uppercase",
            }}
          >
            {badge}
          </span>
        </div>
      ) : null}

      <div style={{ position: "relative", zIndex: 10, width: "100%" }}>{children}</div>
    </div>
  );
};

// =========================================================================
// 1. EDITORIAL HIGHLIGHT CARD (Animated Neon-Green Marker Sweep)
// =========================================================================
export interface EditorialHighlightCardProps {
  badgeText?: string;
  sourceTag?: string;
  headline?: string;
  bodyLines?: string[];
  highlights?: string[];
  footerStat?: string;
  accentColor?: string;
  cardTheme?: "light" | "dark";
}

const renderHighlightedLine = (
  line: string,
  highlights: string[],
  lineIndex: number,
  frame: number,
  fps: number,
  accent: string,
  isLight: boolean
) => {
  const cleanHighlights = highlights.filter((h) => h && line.toLowerCase().includes(h.toLowerCase()));
  if (!cleanHighlights.length) {
    return <span>{line}</span>;
  }

  const target = cleanHighlights[0];
  const idx = line.toLowerCase().indexOf(target.toLowerCase());
  const before = line.slice(0, idx);
  const match = line.slice(idx, idx + target.length);
  const after = line.slice(idx + target.length);

  const startFrame = Math.round((0.35 + lineIndex * 0.65) * fps);
  const sweep = interpolate(frame, [startFrame, startFrame + Math.round(0.45 * fps)], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <>
      <span>{before}</span>
      <span
        style={{
          position: "relative",
          display: "inline",
          padding: "2px 10px",
          borderRadius: 8,
          fontWeight: 800,
          color: sweep > 45 ? "#041309" : isLight ? "#0F172A" : "#F8FAFC",
          backgroundImage: `linear-gradient(90deg, ${accent} 0%, #A3FF12 100%)`,
          backgroundRepeat: "no-repeat",
          backgroundSize: `${sweep}% 100%`,
          boxDecorationBreak: "clone",
          WebkitBoxDecorationBreak: "clone",
        }}
      >
        {match}
      </span>
      <span>{after}</span>
    </>
  );
};

export const EditorialHighlightCard: React.FC<EditorialHighlightCardProps> = ({
  badgeText = "KEY EVIDENCE",
  sourceTag = "VERIFIED BRIEF",
  headline = "HOW THE SYSTEM ACTUALLY WORKS",
  bodyLines = [
    "Surface maps distort true curved trajectories by over 1,500 km.",
    "Safety protocols require emergency diversion airports within strict limits.",
  ],
  highlights = ["1,500 km", "emergency diversion airports"],
  footerStat = "",
  accentColor = "#4ADE80",
  cardTheme = "light",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const isLight = cardTheme === "light";

  const cardPop = spring({ frame, fps, config: { damping: 14, stiffness: 110 } });
  const microZoom = interpolate(frame, [0, 180], [0.99, 1.035], { extrapolateRight: "clamp" });

  return (
    <EditorialCanvas badge={badgeText} accent={accentColor}>
      <div
        style={{
          position: "relative",
          width: "100%",
          marginTop: 24,
          transform: `translateY(${(1 - cardPop) * 55}px) scale(${(0.94 + 0.06 * cardPop) * microZoom})`,
          opacity: 0.85 + 0.15 * cardPop,
        }}
      >
        {/* Stacked depth shadow card behind */}
        <div
          style={{
            position: "absolute",
            top: -22,
            left: 26,
            right: 26,
            height: 90,
            borderRadius: 28,
            backgroundColor: isLight ? "rgba(226, 232, 240, 0.22)" : "rgba(30, 41, 59, 0.55)",
            border: "1px solid rgba(148,163,184,0.22)",
          }}
        />

        {/* Main crisp editorial card */}
        <div
          style={{
            position: "relative",
            borderRadius: 32,
            backgroundColor: isLight ? "#F8FAFC" : "#15233D",
            border: isLight ? "1px solid rgba(15,23,42,0.10)" : "1.5px solid rgba(148,163,184,0.22)",
            boxShadow: "0 34px 90px rgba(0, 0, 0, 0.65)",
            padding: "46px 46px 50px 46px",
          }}
        >
          {/* Card top metadata strip */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              marginBottom: 28,
              paddingBottom: 20,
              borderBottom: isLight ? "2px solid #E2E8F0" : "1.5px solid rgba(148,163,184,0.18)",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <span style={{ width: 13, height: 13, borderRadius: "50%", backgroundColor: "#EF4444" }} />
              <span style={{ width: 13, height: 13, borderRadius: "50%", backgroundColor: "#F59E0B" }} />
              <span style={{ width: 13, height: 13, borderRadius: "50%", backgroundColor: "#22C55E" }} />
            </div>
            <span
              style={{
                fontSize: 20,
                fontWeight: 700,
                letterSpacing: "1.6px",
                textTransform: "uppercase",
                color: isLight ? "#475569" : "#94A3B8",
              }}
            >
              {sourceTag}
            </span>
          </div>

          {/* Headline */}
          <div
            style={{
              fontSize: 44,
              fontWeight: 900,
              lineHeight: 1.18,
              color: isLight ? "#0F172A" : "#FFFFFF",
              marginBottom: 34,
              letterSpacing: "-0.5px",
            }}
          >
            {headline}
          </div>

          {/* Highlighted body lines */}
          <div style={{ display: "flex", flexDirection: "column", gap: 26 }}>
            {bodyLines.slice(0, 4).map((line, i) => {
              const lineEnter = spring({
                frame: Math.max(0, frame - i * 6),
                fps,
                config: { damping: 16, stiffness: 120 },
              });
              return (
                <div
                  key={i}
                  style={{
                    fontSize: 33,
                    fontWeight: 600,
                    lineHeight: 1.48,
                    color: isLight ? "#1E293B" : "#E2E8F0",
                    opacity: lineEnter,
                    transform: `translateY(${(1 - lineEnter) * 18}px)`,
                  }}
                >
                  {renderHighlightedLine(line, highlights, i, frame, fps, accentColor, isLight)}
                </div>
              );
            })}
          </div>

          {/* Optional bottom verified callout pill */}
          {footerStat ? (
            <div
              style={{
                marginTop: 38,
                padding: "18px 26px",
                borderRadius: 18,
                backgroundColor: isLight ? "#0F172A" : "rgba(74, 222, 128, 0.12)",
                border: `1.5px solid ${accentColor}88`,
                color: isLight ? "#A3FF12" : "#A3FF12",
                fontSize: 26,
                fontWeight: 800,
                letterSpacing: "0.5px",
              }}
            >
              ▸ {footerStat}
            </div>
          ) : null}
        </div>
      </div>
    </EditorialCanvas>
  );
};

// =========================================================================
// 2. EDITORIAL BENCHMARK CHART (Animated Bars + Mid-Shot 3D Winner Popout)
// =========================================================================
export interface BenchmarkRow {
  label: string;
  value: number; // 0-100 width scale
  displayValue: string;
  tag?: string;
  highlighted?: boolean;
}

export interface EditorialBenchmarkChartProps {
  badgeText?: string;
  rankBadge?: string;
  headline?: string;
  subHeadline?: string;
  rows?: BenchmarkRow[];
  accentColor?: string;
}

export const EditorialBenchmarkChart: React.FC<EditorialBenchmarkChartProps> = ({
  badgeText = "BENCHMARK DATA",
  rankBadge = "#1 VERIFIED",
  headline = "REAL-WORLD COMPARISON",
  subHeadline = "Measured performance across key thresholds",
  rows = [
    { label: "Standard Route", value: 92, displayValue: "11,200 km", highlighted: true, tag: "FASTEST" },
    { label: "Flat Map Illusion", value: 68, displayValue: "12,750 km" },
    { label: "Max Diversion Cap", value: 54, displayValue: "330 min" },
  ],
  accentColor = "#22C55E",
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const cardSpring = spring({ frame, fps, config: { damping: 14, stiffness: 105 } });
  // Mid-shot 3D focus pop on highlighted row (like 0:10 in reference reel)
  const focusStart = Math.round(durationInFrames * 0.42);
  const focusAmt = spring({
    frame: Math.max(0, frame - focusStart),
    fps,
    config: { damping: 14, stiffness: 95 },
  });

  return (
    <EditorialCanvas badge={badgeText} accent={accentColor}>
      <div
        style={{
          width: "100%",
          borderRadius: 34,
          backgroundColor: "#F8FAFC",
          padding: "46px 42px 50px 42px",
          boxShadow: "0 36px 90px rgba(0,0,0,0.65)",
          transform: `translateY(${(1 - cardSpring) * 50}px) scale(${0.95 + 0.05 * cardSpring})`,
          opacity: 0.85 + 0.15 * cardSpring,
          marginTop: 18,
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            marginBottom: 16,
          }}
        >
          <span
            style={{
              padding: "8px 20px",
              borderRadius: 12,
              backgroundColor: "#0F172A",
              color: "#A3FF12",
              fontSize: 22,
              fontWeight: 800,
              letterSpacing: "1px",
            }}
          >
            {rankBadge}
          </span>
          <span style={{ color: "#64748B", fontSize: 20, fontWeight: 700 }}>LIVE SCALE</span>
        </div>

        <div
          style={{
            fontSize: 42,
            fontWeight: 900,
            color: "#0F172A",
            lineHeight: 1.15,
            marginBottom: 8,
          }}
        >
          {headline}
        </div>
        {subHeadline ? (
          <div style={{ fontSize: 24, fontWeight: 500, color: "#475569", marginBottom: 38 }}>
            {subHeadline}
          </div>
        ) : null}

        <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
          {rows.slice(0, 5).map((row, idx) => {
            const barSpring = spring({
              frame: Math.max(0, frame - 8 - idx * 6),
              fps,
              config: { damping: 15, stiffness: 85 },
            });
            const pct = Math.max(8, Math.min(100, row.value)) * barSpring;
            const isWin = Boolean(row.highlighted);
            const rowScale = isWin ? 1 + 0.045 * focusAmt : 1 - 0.015 * focusAmt;
            const rowOpacity = isWin ? 1 : 1 - 0.35 * focusAmt;

            return (
              <div
                key={idx}
                style={{
                  padding: "22px 24px",
                  borderRadius: 22,
                  backgroundColor: isWin ? "#0F172A" : "#FFFFFF",
                  border: isWin ? `2.5px solid ${accentColor}` : "1.5px solid #E2E8F0",
                  boxShadow: isWin
                    ? `0 18px 40px rgba(34, 197, 94, ${0.22 + 0.25 * focusAmt})`
                    : "0 4px 14px rgba(15,23,42,0.05)",
                  transform: `scale(${rowScale})`,
                  opacity: rowOpacity,
                }}
              >
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    marginBottom: 14,
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                    <span
                      style={{
                        fontSize: 27,
                        fontWeight: 800,
                        color: isWin ? "#FFFFFF" : "#0F172A",
                      }}
                    >
                      {row.label}
                    </span>
                    {row.tag ? (
                      <span
                        style={{
                          padding: "4px 12px",
                          borderRadius: 8,
                          backgroundColor: "#A3FF12",
                          color: "#052E16",
                          fontSize: 17,
                          fontWeight: 800,
                        }}
                      >
                        {row.tag}
                      </span>
                    ) : null}
                  </div>
                  <span
                    style={{
                      fontSize: 30,
                      fontWeight: 900,
                      fontVariantNumeric: "tabular-nums",
                      color: isWin ? "#A3FF12" : "#1E293B",
                    }}
                  >
                    {row.displayValue}
                  </span>
                </div>

                {/* Progress Bar Track */}
                <div
                  style={{
                    width: "100%",
                    height: 18,
                    borderRadius: 999,
                    backgroundColor: isWin ? "rgba(255,255,255,0.14)" : "#E2E8F0",
                    overflow: "hidden",
                  }}
                >
                  <div
                    style={{
                      width: `${pct}%`,
                      height: "100%",
                      borderRadius: 999,
                      background: isWin
                        ? "linear-gradient(90deg, #22C55E 0%, #A3FF12 100%)"
                        : "linear-gradient(90deg, #64748B 0%, #94A3B8 100%)",
                    }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </EditorialCanvas>
  );
};

// =========================================================================
// 3. EDITORIAL 2x2 SPEC GRID (Sequential Spotlight Tiles like 1.1T / 55B)
// =========================================================================
export interface SpecTile {
  value: string;
  label: string;
  subText?: string;
}

export interface EditorialSpecGridProps {
  badgeText?: string;
  headline?: string;
  tiles?: SpecTile[];
  accentColor?: string;
}

export const EditorialSpecGrid: React.FC<EditorialSpecGridProps> = ({
  badgeText = "CORE NUMBERS",
  headline = "THE EXACT BREAKDOWN",
  tiles = [
    { value: "6,371", label: "EARTH RADIUS", subText: "Kilometers curvature" },
    { value: "330m", label: "ETOPS LIMIT", subText: "Single-engine safety" },
    { value: "1,500", label: "KM SAVED", subText: "Via curved arc" },
    { value: "10.6k", label: "METERS ALT", subText: "Jet stream cruise" },
  ],
  accentColor = "#4ADE80",
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const headerSpring = spring({ frame, fps, config: { damping: 14, stiffness: 110 } });
  const visibleTiles = tiles.slice(0, 4);
  const perTileFrames = Math.max(18, Math.floor(durationInFrames / Math.max(1, visibleTiles.length)));
  const activeIdx = Math.min(visibleTiles.length - 1, Math.floor(frame / perTileFrames));

  return (
    <EditorialCanvas badge={badgeText} accent={accentColor}>
      <div
        style={{
          textAlign: "center",
          fontSize: 48,
          fontWeight: 900,
          color: "#FFFFFF",
          lineHeight: 1.15,
          marginBottom: 42,
          transform: `translateY(${(1 - headerSpring) * -24}px)`,
          opacity: 0.88 + 0.12 * headerSpring,
        }}
      >
        {headline}
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "1fr 1fr",
          gap: 24,
          width: "100%",
        }}
      >
        {visibleTiles.map((tile, i) => {
          const tilePop = spring({
            frame: Math.max(0, frame - i * 5),
            fps,
            config: { damping: 14, stiffness: 110 },
          });
          const isActive = i === activeIdx;

          return (
            <div
              key={i}
              style={{
                borderRadius: 28,
                padding: "42px 28px",
                backgroundColor: isActive ? "#132E24" : "rgba(21, 35, 61, 0.95)",
                border: isActive
                  ? `2.5px solid #A3FF12`
                  : "1.5px solid rgba(148, 163, 184, 0.22)",
                boxShadow: isActive
                  ? "0 22px 55px rgba(74, 222, 128, 0.28)"
                  : "0 14px 35px rgba(0, 0, 0, 0.45)",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                textAlign: "center",
                transform: `translateY(${(1 - tilePop) * 35 + (isActive ? -8 : 0)}px) scale(${
                  (0.92 + 0.08 * tilePop) * (isActive ? 1.03 : 1)
                })`,
                opacity: 0.82 + 0.18 * tilePop,
              }}
            >
              <div
                style={{
                  fontSize: tile.value.length > 6 ? 56 : 74,
                  fontWeight: 900,
                  fontVariantNumeric: "tabular-nums",
                  color: isActive ? "#A3FF12" : "#FFFFFF",
                  lineHeight: 1.05,
                  marginBottom: 16,
                  textShadow: isActive ? "0 0 28px rgba(163,255,18,0.4)" : "none",
                }}
              >
                {tile.value}
              </div>
              <div
                style={{
                  fontSize: 23,
                  fontWeight: 800,
                  letterSpacing: "1.4px",
                  color: "#E2E8F0",
                  textTransform: "uppercase",
                  marginBottom: 8,
                }}
              >
                {tile.label}
              </div>
              {tile.subText ? (
                <div style={{ fontSize: 20, fontWeight: 500, color: "#94A3B8" }}>
                  {tile.subText}
                </div>
              ) : null}
            </div>
          );
        })}
      </div>
    </EditorialCanvas>
  );
};

// =========================================================================
// 4. EDITORIAL SPEED / IMPACT METER (Segmented Equalizer Bar like 400 tok/s)
// =========================================================================
export interface EditorialSpeedMeterProps {
  badgeText?: string;
  headline?: string;
  metricValue?: string;
  metricUnit?: string;
  fillPercent?: number;
  takeawayText?: string;
  accentColor?: string;
}

export const EditorialSpeedMeter: React.FC<EditorialSpeedMeterProps> = ({
  badgeText = "LIVE TELEMETRY",
  headline = "SAFETY & EFFICIENCY GAIN",
  metricValue = "330",
  metricUnit = "MIN ETOPS WINDOW",
  fillPercent = 88,
  takeawayText = "Engineered to reach a safe runway even on a single engine.",
  accentColor = "#4ADE80",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 105 } });
  const totalSegs = 22;
  const targetSegs = Math.max(4, Math.min(totalSegs, Math.round((fillPercent / 100) * totalSegs)));
  const litSegs = Math.round(
    interpolate(frame, [8, Math.round(1.6 * fps)], [0, targetSegs], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    })
  );

  return (
    <EditorialCanvas badge={badgeText} accent={accentColor}>
      <div
        style={{
          width: "100%",
          borderRadius: 34,
          backgroundColor: "rgba(21, 35, 61, 0.96)",
          border: "1.5px solid rgba(148,163,184,0.24)",
          padding: "56px 44px",
          boxShadow: "0 36px 90px rgba(0,0,0,0.65)",
          marginTop: 48,
          transform: `translateY(${(1 - enter) * 45}px) scale(${0.95 + 0.05 * enter})`,
          opacity: 0.85 + 0.15 * enter,
          textAlign: "center",
        }}
      >
        <div
          style={{
            fontSize: 28,
            fontWeight: 700,
            letterSpacing: "1.8px",
            color: "#94A3B8",
            textTransform: "uppercase",
            marginBottom: 20,
          }}
        >
          {headline}
        </div>

        <div
          style={{
            display: "flex",
            alignItems: "baseline",
            justifyContent: "center",
            gap: 16,
            marginBottom: 42,
          }}
        >
          <span
            style={{
              fontSize: 118,
              fontWeight: 900,
              color: "#A3FF12",
              lineHeight: 1,
              fontVariantNumeric: "tabular-nums",
              textShadow: "0 0 42px rgba(163,255,18,0.35)",
            }}
          >
            {metricValue}
          </span>
          <span style={{ fontSize: 32, fontWeight: 800, color: "#E2E8F0" }}>
            {metricUnit}
          </span>
        </div>

        {/* 22 Segmented Equalizer Bars */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 10,
            height: 86,
            marginBottom: 44,
          }}
        >
          {Array.from({ length: totalSegs }).map((_, idx) => {
            const isLit = idx < litSegs;
            const isTip = idx === litSegs - 1;
            return (
              <div
                key={idx}
                style={{
                  flex: 1,
                  height: isTip ? 84 : isLit ? 72 : 52,
                  borderRadius: 8,
                  background: isLit
                    ? idx > totalSegs * 0.65
                      ? "#A3FF12"
                      : "#22C55E"
                    : "rgba(148, 163, 184, 0.16)",
                  boxShadow: isTip ? "0 0 22px #A3FF12" : "none",
                }}
              />
            );
          })}
        </div>

        <div
          style={{
            fontSize: 30,
            fontWeight: 600,
            lineHeight: 1.45,
            color: "#E2E8F0",
            padding: "20px 24px",
            borderRadius: 20,
            backgroundColor: "rgba(255,255,255,0.04)",
            border: "1px solid rgba(148,163,184,0.16)",
          }}
        >
          {takeawayText}
        </div>
      </div>
    </EditorialCanvas>
  );
};
