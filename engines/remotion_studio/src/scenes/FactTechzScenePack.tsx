import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

const CLAMP = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
const FONT = "'Montserrat', 'Inter', system-ui, sans-serif";
const SERIF = "'Georgia', 'Times New Roman', serif";

const BANNED_PHRASES = /\b(key metric|timeless past|cultural root|prev|avg|placeholder|verified visual|editorial fact)\b/i;
function cleanLabel(s?: string, fallback = ""): string {
  const t = String(s || "").trim();
  if (!t || BANNED_PHRASES.test(t)) return fallback;
  return t;
}

const MatteStage: React.FC<{ light?: boolean; children: React.ReactNode }> = ({ light = false, children }) => (
  <AbsoluteFill
    style={{
      background: light
        ? "linear-gradient(180deg, #F8FAFC 0%, #EFF2F7 100%)"
        : "radial-gradient(circle at 50% 35%, #1D2129 0%, #0E1015 100%)",
      fontFamily: FONT,
      overflow: "hidden",
      justifyContent: "center",
      alignItems: "center",
      padding: "175px 52px 475px 52px",
    }}
  >
    {/* Subtle technical grid */}
    <div
      style={{
        position: "absolute",
        inset: 0,
        opacity: light ? 0.055 : 0.04,
        backgroundImage: light
          ? "linear-gradient(#0F172A 1px, transparent 1px), linear-gradient(90deg, #0F172A 1px, transparent 1px)"
          : "linear-gradient(#FFFFFF 1px, transparent 1px), linear-gradient(90deg, #FFFFFF 1px, transparent 1px)",
        backgroundSize: "52px 52px",
        pointerEvents: "none",
      }}
    />
    {children}
  </AbsoluteFill>
);

// =========================================================================
// 1. TIER SCALE SCENE (HDI Reference 00:18 - 00:30, 00:52)
//    Progressive horizontal blocks: Low -> Medium -> High -> Very High + sliding badge
// =========================================================================
export const TierScaleScene: React.FC<{
  title?: string;
  eyebrow?: string;
  tiers?: { label: string; range?: string; color?: string }[];
  activeIndex?: number;
  badgeText?: string;
  subValue?: string;
  accent?: string;
  durationFrames?: number;
}> = ({ title, eyebrow, tiers, activeIndex = 2, badgeText = "INDIA", subValue = "", accent = "#22C55E" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const safeTiers =
    Array.isArray(tiers) && tiers.length >= 3
      ? tiers.slice(0, 4)
      : [
          { label: "LOW", range: "< 0.55", color: "#EF4444" },
          { label: "MEDIUM", range: "0.55–0.70", color: "#F59E0B" },
          { label: "HIGH", range: "0.70–0.80", color: "#22C55E" },
          { label: "VERY HIGH", range: "0.80+", color: "#38BDF8" },
        ];
  const idx = Math.max(0, Math.min(safeTiers.length - 1, Number(activeIndex) || 2));
  const slideProg = spring({ frame: frame - 14, fps, config: { damping: 14, stiffness: 105 } });
  const startPct = 12;
  const endPct = ((idx + 0.5) / safeTiers.length) * 100;
  const curPct = interpolate(slideProg, [0, 1], [startPct, endPct], CLAMP);

  return (
    <MatteStage>
      <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: 36, position: "relative", zIndex: 2 }}>
        <div style={{ textAlign: "center" }}>
          {cleanLabel(eyebrow) && (
            <div style={{ fontSize: 22, fontWeight: 800, letterSpacing: 4, color: "#94A3B8", textTransform: "uppercase", marginBottom: 10 }}>
              {cleanLabel(eyebrow)}
            </div>
          )}
          <div style={{ fontSize: 48, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.15 }}>
            {cleanLabel(title, "GLOBAL TIER SCALE")}
          </div>
        </div>

        {/* Sliding Marker */}
        <div style={{ position: "relative", height: 145, width: "100%" }}>
          <div
            style={{
              position: "absolute",
              left: `${curPct}%`,
              transform: "translateX(-50%)",
              top: 0,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
            }}
          >
            <div
              style={{
                background: "#FFFFFF",
                color: "#0F172A",
                padding: "14px 28px",
                borderRadius: 999,
                fontWeight: 900,
                fontSize: 30,
                boxShadow: "0 14px 36px rgba(0,0,0,0.45)",
                border: `4px solid ${safeTiers[idx]?.color || accent}`,
                whiteSpace: "nowrap",
              }}
            >
              {cleanLabel(badgeText, "TARGET")}
            </div>
            {cleanLabel(subValue) && (
              <div style={{ marginTop: 8, fontSize: 26, fontWeight: 800, color: safeTiers[idx]?.color || accent }}>
                {cleanLabel(subValue)}
              </div>
            )}
            <div style={{ width: 4, height: 26, background: safeTiers[idx]?.color || accent, marginTop: 6, borderRadius: 2 }} />
          </div>
        </div>

        {/* Progressive Tier Blocks */}
        <div style={{ display: "flex", gap: 12, width: "100%" }}>
          {safeTiers.map((t, i) => {
            const p = spring({ frame: frame - i * 5, fps, config: { damping: 14, stiffness: 140 } });
            const isActive = i === idx;
            const c = t.color || ["#EF4444", "#F59E0B", "#22C55E", "#38BDF8"][i % 4];
            return (
              <div
                key={i}
                style={{
                  flex: 1,
                  transform: `scale(${interpolate(p, [0, 1], [0.82, 1], CLAMP)})`,
                  opacity: interpolate(p, [0, 1], [0, isActive ? 1 : 0.55], CLAMP),
                  background: isActive ? c : "#1E222B",
                  border: `3px solid ${c}`,
                  borderRadius: 20,
                  padding: "28px 12px",
                  textAlign: "center",
                  boxShadow: isActive ? `0 18px 42px ${c}44` : "none",
                }}
              >
                <div style={{ fontSize: 23, fontWeight: 900, color: isActive ? "#0B0D11" : "#FFFFFF", letterSpacing: 1 }}>
                  {t.label}
                </div>
                {t.range && (
                  <div style={{ marginTop: 8, fontSize: 19, fontWeight: 700, color: isActive ? "#0F172A" : "#94A3B8" }}>
                    {t.range}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </MatteStage>
  );
};

// =========================================================================
// 2. CONCEPT VS SCENE (HDI Reference 00:40 - 00:42: GDP vs HDI)
//    Two matte dark cards with animated spotlight & sweeping magnifying glass
// =========================================================================
export const ConceptVsScene: React.FC<{
  leftTitle?: string;
  leftSub?: string;
  rightTitle?: string;
  rightSub?: string;
  headline?: string;
  durationFrames?: number;
}> = ({ leftTitle = "METRIC A", leftSub = "", rightTitle = "METRIC B", rightSub = "", headline = "" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enterL = spring({ frame: frame - 3, fps, config: { damping: 14, stiffness: 130 } });
  const enterR = spring({ frame: frame - 11, fps, config: { damping: 14, stiffness: 130 } });
  const sweep = interpolate(frame, [16, 48], [0, 1], CLAMP);

  return (
    <MatteStage>
      <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: 32, zIndex: 2 }}>
        {cleanLabel(headline) && (
          <div style={{ textAlign: "center", fontSize: 42, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.15 }}>
            {cleanLabel(headline)}
          </div>
        )}
        <div style={{ display: "flex", gap: 24, width: "100%" }}>
          {/* LEFT CARD (Dimmed / Money / Old) */}
          <div
            style={{
              flex: 1,
              background: "#171A21",
              border: "2px solid rgba(255,255,255,0.12)",
              borderRadius: 28,
              padding: "36px 26px",
              transform: `translateY(${interpolate(enterL, [0, 1], [40, 0], CLAMP)}px)`,
              opacity: interpolate(sweep, [0, 1], [1, 0.58], CLAMP),
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 20,
            }}
          >
            <div style={{ fontSize: 44, fontWeight: 900, color: "#F59E0B", letterSpacing: 1 }}>
              {cleanLabel(leftTitle, "BEFORE")}
            </div>
            {/* Symbolic Gold Bars */}
            <svg width="210" height="140" viewBox="0 0 210 140">
              <rect x="25" y="70" width="38" height="58" rx="6" fill="#F59E0B" opacity="0.85" />
              <rect x="82" y="45" width="38" height="83" rx="6" fill="#FBBF24" />
              <rect x="139" y="20" width="38" height="108" rx="6" fill="#F59E0B" opacity="0.9" />
            </svg>
            <div style={{ fontSize: 26, fontWeight: 700, color: "#CBD5E1", textAlign: "center", lineHeight: 1.3 }}>
              {cleanLabel(leftSub, "Surface Number Only")}
            </div>
          </div>

          {/* RIGHT CARD (Illuminated Winner / Reality) */}
          <div
            style={{
              flex: 1,
              background: "linear-gradient(160deg, #1E293B 0%, #111827 100%)",
              border: "3px solid #38BDF8",
              borderRadius: 28,
              padding: "36px 26px",
              transform: `translateY(${interpolate(enterR, [0, 1], [40, 0], CLAMP)}px) scale(${interpolate(sweep, [0, 1], [0.97, 1.03], CLAMP)})`,
              boxShadow: "0 20px 55px rgba(56,189,248,0.22)",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 20,
              position: "relative",
            }}
          >
            <div style={{ fontSize: 44, fontWeight: 900, color: "#38BDF8", letterSpacing: 1 }}>
              {cleanLabel(rightTitle, "REALITY")}
            </div>
            {/* Illuminated People / Nodes Grid + Magnifying Glass */}
            <svg width="220" height="140" viewBox="0 0 220 140">
              {[0, 1, 2, 3, 4].map((c) =>
                [0, 1].map((r) => (
                  <g key={`${c}-${r}`} transform={`translate(${24 + c * 40}, ${28 + r * 54})`}>
                    <circle cx="0" cy="0" r="10" fill="#38BDF8" opacity={0.45 + 0.55 * sweep} />
                    <path d="M-12 24 C-12 13, 12 13, 12 24" fill="#38BDF8" opacity={0.45 + 0.55 * sweep} />
                  </g>
                ))
              )}
              {/* Magnifying Glass */}
              <g transform={`translate(${interpolate(sweep, [0, 1], [65, 140], CLAMP)}, 58)`}>
                <circle cx="0" cy="0" r="32" fill="rgba(56,189,248,0.16)" stroke="#FFFFFF" strokeWidth="5" />
                <line x1="23" y1="23" x2="46" y2="46" stroke="#FFFFFF" strokeWidth="7" strokeLinecap="round" />
              </g>
            </svg>
            <div style={{ fontSize: 26, fontWeight: 800, color: "#FFFFFF", textAlign: "center", lineHeight: 1.3 }}>
              {cleanLabel(rightSub, "Real Impact & Proof")}
            </div>
          </div>
        </div>
      </div>
    </MatteStage>
  );
};

// =========================================================================
// 3. AI SEARCH HIGHLIGHT SCENE (Tirupati 00:23 & ATT Bus 00:37 & HDI 00:36)
//    Dark-mode Google AI Overview / Verified Source + Animated Blue Text Selection Sweep!
//    Permanently replaces ugly fake Chrome tavily.com browser boxes!
// =========================================================================
export const AiSearchHighlightScene: React.FC<{
  domain?: string;
  headline?: string;
  quote?: string;
  highlightPhrase?: string;
  statValue?: string;
  durationFrames?: number;
}> = ({ domain = "VERIFIED REPORT", headline = "", quote = "", highlightPhrase = "", statValue = "" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 120 } });
  const sweepW = interpolate(frame, [10, 34], [0, 100], CLAMP);

  const mainText = cleanLabel(quote) || cleanLabel(headline, "Verified official report confirms key figures.");
  const hiPhrase = cleanLabel(highlightPhrase) || cleanLabel(statValue) || mainText.split(" ").slice(0, 5).join(" ");
  const idx = mainText.toLowerCase().indexOf(hiPhrase.toLowerCase());
  const before = idx >= 0 ? mainText.slice(0, idx) : "";
  const match = idx >= 0 ? mainText.slice(idx, idx + hiPhrase.length) : hiPhrase;
  const after = idx >= 0 ? mainText.slice(idx + hiPhrase.length) : mainText === hiPhrase ? "" : ` — ${mainText}`;

  return (
    <MatteStage>
      <div
        style={{
          width: "100%",
          background: "#161920",
          border: "1.5px solid rgba(255,255,255,0.12)",
          borderRadius: 30,
          padding: "46px 44px",
          boxShadow: "0 28px 70px rgba(0,0,0,0.55)",
          transform: `translateY(${interpolate(enter, [0, 1], [32, 0], CLAMP)}px)`,
          display: "flex",
          flexDirection: "column",
          gap: 28,
          zIndex: 2,
        }}
      >
        {/* Minimal Dark AI Overview / Source Header */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div style={{ width: 14, height: 14, borderRadius: 99, background: "#3B82F6", boxShadow: "0 0 16px #3B82F6" }} />
            <span style={{ fontSize: 22, fontWeight: 800, color: "#93C5FD", letterSpacing: 1.5, textTransform: "uppercase" }}>
              {cleanLabel(domain, "OFFICIAL SOURCE").replace(/^https?:\/\//, "").slice(0, 32)}
            </span>
          </div>
          {cleanLabel(statValue) && (
            <div style={{ background: "rgba(59,130,246,0.18)", border: "1.5px solid #3B82F6", borderRadius: 12, padding: "8px 18px", fontSize: 24, fontWeight: 900, color: "#FFFFFF" }}>
              {cleanLabel(statValue)}
            </div>
          )}
        </div>

        {/* Crisp Readable Text with Animated Blue Selection Highlight Sweep */}
        <div style={{ fontSize: 40, lineHeight: 1.48, color: "#E2E8F0", fontFamily: SERIF, fontWeight: 400 }}>
          <span>{before}</span>
          <span
            style={{
              position: "relative",
              display: "inline",
              color: "#FFFFFF",
              fontWeight: 700,
              padding: "3px 8px",
              borderRadius: 8,
              backgroundImage: "linear-gradient(90deg, rgba(59,130,246,0.55) 0%, rgba(37,99,235,0.68) 100%)",
              backgroundRepeat: "no-repeat",
              backgroundSize: `${sweepW}% 100%`,
            }}
          >
            {match}
          </span>
          <span>{after}</span>
        </div>

        {cleanLabel(headline) && cleanLabel(headline) !== mainText && (
          <div style={{ borderTop: "1px solid rgba(255,255,255,0.1)", paddingTop: 22, fontSize: 30, fontWeight: 900, color: "#FFFFFF", fontFamily: FONT }}>
            {cleanLabel(headline)}
          </div>
        )}
      </div>
    </MatteStage>
  );
};

// =========================================================================
// 4. DONUT BREAKDOWN SCENE (Vaibhav Cricket 00:25 - 00:32)
//    Animated segmented SVG donut ring + center hero stat + red-circled outlier
// =========================================================================
export const DonutBreakdownScene: React.FC<{
  centerValue?: string;
  centerLabel?: string;
  segments?: { label: string; value: number; color?: string; highlight?: boolean }[];
  title?: string;
}> = ({ centerValue = "100%", centerLabel = "TOTAL", segments, title }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const draw = spring({ frame: frame - 4, fps, config: { damping: 16, stiffness: 90 } });

  const safeSegs =
    Array.isArray(segments) && segments.length >= 2
      ? segments.slice(0, 4)
      : [
          { label: "PRIMARY", value: 78, color: "#38BDF8" },
          { label: "SECONDARY", value: 18, color: "#F59E0B" },
          { label: "OUTLIER", value: 4, color: "#EF4444", highlight: true },
        ];
  const total = safeSegs.reduce((a, b) => a + Math.max(1, Number(b.value) || 1), 0);
  const r = 165;
  const circ = 2 * Math.PI * r;
  let offset = 0;

  return (
    <MatteStage>
      <div style={{ width: "100%", display: "flex", flexDirection: "column", alignItems: "center", gap: 34, zIndex: 2 }}>
        {cleanLabel(title) && (
          <div style={{ fontSize: 42, fontWeight: 900, color: "#FFFFFF", textAlign: "center" }}>{cleanLabel(title)}</div>
        )}
        <div style={{ position: "relative", width: 420, height: 420, display: "flex", justifyContent: "center", alignItems: "center" }}>
          <svg width="420" height="420" viewBox="0 0 420 420" style={{ transform: "rotate(-90deg)" }}>
            <circle cx="210" cy="210" r={r} fill="none" stroke="#1E293B" strokeWidth="46" />
            {safeSegs.map((seg, i) => {
              const frac = Math.max(0.03, (Number(seg.value) || 1) / total);
              const segLen = circ * frac * draw;
              const dashOffset = -offset * draw;
              offset += circ * frac;
              const color = seg.color || ["#38BDF8", "#F59E0B", "#EF4444", "#22C55E"][i % 4];
              return (
                <circle
                  key={i}
                  cx="210"
                  cy="210"
                  r={r}
                  fill="none"
                  stroke={color}
                  strokeWidth="46"
                  strokeDasharray={`${Math.max(4, segLen - 6)} ${circ}`}
                  strokeDashoffset={dashOffset}
                />
              );
            })}
          </svg>
          <div style={{ position: "absolute", textAlign: "center" }}>
            <div style={{ fontSize: 64, fontWeight: 900, color: "#FFFFFF", lineHeight: 1 }}>{cleanLabel(centerValue, "TOTAL")}</div>
            <div style={{ fontSize: 22, fontWeight: 800, color: "#94A3B8", marginTop: 8, letterSpacing: 2 }}>{cleanLabel(centerLabel)}</div>
          </div>
        </div>

        {/* Crisp Breakdown Pills */}
        <div style={{ display: "flex", flexWrap: "wrap", gap: 16, justifyContent: "center", width: "100%" }}>
          {safeSegs.map((seg, i) => {
            const color = seg.color || ["#38BDF8", "#F59E0B", "#EF4444", "#22C55E"][i % 4];
            const isOutlier = seg.highlight || i === safeSegs.length - 1;
            return (
              <div
                key={i}
                style={{
                  background: "#181C24",
                  border: isOutlier ? "3px solid #EF4444" : `2px solid ${color}`,
                  borderRadius: 18,
                  padding: "16px 26px",
                  display: "flex",
                  alignItems: "center",
                  gap: 12,
                  boxShadow: isOutlier ? "0 0 24px rgba(239,68,68,0.35)" : "none",
                }}
              >
                <div style={{ width: 16, height: 16, borderRadius: 99, background: color }} />
                <span style={{ fontSize: 26, fontWeight: 800, color: "#FFFFFF" }}>
                  {seg.label}: <span style={{ color }}>{seg.value}</span>
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </MatteStage>
  );
};

// =========================================================================
// 5. HORIZONTAL BAR VS SCENE (ATT Armoured Bus 00:20: BMW X1 vs ATT 10x)
//    Matte #0B0D11 + circular badges + growing horizontal bars + multiplier callout
// =========================================================================
export const HorizontalBarVsScene: React.FC<{
  title?: string;
  items?: { label: string; value: number; unit?: string; color?: string }[];
  multiplier?: string;
}> = ({ title, items, multiplier = "" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const safeItems =
    Array.isArray(items) && items.length >= 2
      ? items.slice(0, 4)
      : [
          { label: "STANDARD", value: 1, unit: "x", color: "#64748B" },
          { label: "UPGRADED", value: 10, unit: "x", color: "#F59E0B" },
        ];
  const maxVal = Math.max(...safeItems.map((x) => Math.abs(Number(x.value) || 1)), 1);

  return (
    <MatteStage>
      <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: 36, zIndex: 2 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 16 }}>
          <div style={{ fontSize: 44, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.15 }}>
            {cleanLabel(title, "DIRECT COMPARISON")}
          </div>
          {cleanLabel(multiplier) && (
            <div style={{ background: "#EF4444", color: "#FFFFFF", fontSize: 34, fontWeight: 900, padding: "10px 22px", borderRadius: 16, whiteSpace: "nowrap" }}>
              {cleanLabel(multiplier)}
            </div>
          )}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 32 }}>
          {safeItems.map((it, i) => {
            const p = spring({ frame: frame - i * 8, fps, config: { damping: 15, stiffness: 100 } });
            const pct = Math.max(12, (Math.abs(Number(it.value) || 1) / maxVal) * 100);
            const c = it.color || (i === safeItems.length - 1 ? "#F59E0B" : "#475569");
            const isTop = Number(it.value) === maxVal;
            return (
              <div key={i} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                  <span style={{ fontSize: 30, fontWeight: 800, color: isTop ? "#FFFFFF" : "#CBD5E1" }}>{it.label}</span>
                  <span style={{ fontSize: 36, fontWeight: 900, color: isTop ? c : "#94A3B8" }}>
                    {Number(it.value).toLocaleString()} {it.unit || ""}
                  </span>
                </div>
                <div style={{ width: "100%", height: 52, background: "#1A1E26", borderRadius: 16, overflow: "hidden", border: "1.5px solid rgba(255,255,255,0.08)" }}>
                  <div
                    style={{
                      width: `${pct * p}%`,
                      height: "100%",
                      background: isTop ? `linear-gradient(90deg, ${c}, #FBBF24)` : c,
                      borderRadius: 16,
                      boxShadow: isTop ? `0 0 30px ${c}66` : "none",
                    }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </MatteStage>
  );
};

// =========================================================================
// 6. RANKED TABLE ZOOM SCENE (Asia Power Index 00:10 & HDI 00:48)
//    Clean editorial white ranking table + yellow row highlight + animated pointer cursor
// =========================================================================
export const RankedTableZoomScene: React.FC<{
  title?: string;
  subtitle?: string;
  rows?: { rank: string | number; name: string; score: string | number; delta?: string; highlight?: boolean }[];
}> = ({ title = "GLOBAL RANKINGS", subtitle = "", rows }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const safeRows =
    Array.isArray(rows) && rows.length >= 2
      ? rows.slice(0, 6)
      : [
          { rank: 1, name: "UNITED STATES", score: "78.9" },
          { rank: 2, name: "CHINA", score: "73.6" },
          { rank: 3, name: "INDIA", score: "40.5", delta: "+1.4", highlight: true },
          { rank: 4, name: "JAPAN", score: "38.9" },
        ];
  const hiIdx = Math.max(0, safeRows.findIndex((r) => r.highlight));
  const zoom = spring({ frame: frame - 8, fps, config: { damping: 16, stiffness: 95 } });
  const cursorY = interpolate(zoom, [0, 1], [60, 120 + hiIdx * 92], CLAMP);

  return (
    <MatteStage light>
      <div
        style={{
          width: "100%",
          background: "#FFFFFF",
          borderRadius: 28,
          padding: "36px 34px",
          boxShadow: "0 24px 64px rgba(15,23,42,0.16)",
          border: "1.5px solid #E2E8F0",
          transform: `scale(${interpolate(zoom, [0, 1], [0.95, 1.02], CLAMP)})`,
          position: "relative",
          zIndex: 2,
        }}
      >
        <div style={{ marginBottom: 22 }}>
          <div style={{ fontSize: 38, fontWeight: 900, color: "#0F172A" }}>{cleanLabel(title, "RANKINGS")}</div>
          {cleanLabel(subtitle) && <div style={{ fontSize: 22, fontWeight: 600, color: "#64748B", marginTop: 4 }}>{cleanLabel(subtitle)}</div>}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {safeRows.map((row, i) => {
            const isHi = i === hiIdx;
            return (
              <div
                key={i}
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  padding: "20px 22px",
                  borderRadius: 16,
                  background: isHi ? "#FEF08A" : i % 2 === 0 ? "#F8FAFC" : "#FFFFFF",
                  border: isHi ? "3px solid #EAB308" : "1px solid #E2E8F0",
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
                  <span style={{ fontSize: 30, fontWeight: 900, color: isHi ? "#0F172A" : "#64748B", minWidth: 46 }}>#{row.rank}</span>
                  <span style={{ fontSize: 30, fontWeight: isHi ? 900 : 700, color: "#0F172A" }}>{row.name}</span>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
                  <span style={{ fontSize: 32, fontWeight: 900, color: "#0F172A" }}>{row.score}</span>
                  {row.delta && (
                    <span style={{ fontSize: 22, fontWeight: 800, color: String(row.delta).startsWith("-") ? "#DC2626" : "#16A34A" }}>
                      {row.delta}
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {/* Animated Pointer Cursor */}
        <svg
          width="48"
          height="48"
          viewBox="0 0 36 36"
          style={{ position: "absolute", right: 56, top: cursorY, filter: "drop-shadow(0 6px 10px rgba(0,0,0,0.3))" }}
        >
          <path d="M6 4 L28 18 L18 20 L23 31 L18 33 L13 22 L6 28 Z" fill="#0F172A" stroke="#FFFFFF" strokeWidth="2.5" />
        </svg>
      </div>
    </MatteStage>
  );
};

// =========================================================================
// 7. REPORT BARS ZOOM SCENE (Asia Power Index 00:36 - 00:43)
//    Clean editorial vertical bars + animated red hand-drawn circle on target metric
// =========================================================================
export const ReportBarsZoomScene: React.FC<{
  title?: string;
  points?: { label: string; value: number }[];
  unit?: string;
}> = ({ title = "KEY CHANGES", points, unit = "" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const safePts =
    Array.isArray(points) && points.length >= 2
      ? points.slice(0, 5)
      : [
          { label: "CULTURAL", value: 2.3 },
          { label: "DEFENCE", value: 1.8 },
          { label: "DIPLOMACY", value: 1.1 },
          { label: "ECONOMIC", value: -0.7 },
        ];
  const maxAbs = Math.max(...safePts.map((p) => Math.abs(Number(p.value) || 0.1)), 1);
  const circleProg = interpolate(frame, [18, 36], [340, 0], CLAMP);

  return (
    <MatteStage light>
      <div
        style={{
          width: "100%",
          background: "#FFFFFF",
          borderRadius: 28,
          padding: "40px 34px",
          boxShadow: "0 24px 64px rgba(15,23,42,0.14)",
          border: "1.5px solid #E2E8F0",
          display: "flex",
          flexDirection: "column",
          gap: 32,
          zIndex: 2,
        }}
      >
        <div style={{ fontSize: 38, fontWeight: 900, color: "#0F172A", textAlign: "center" }}>
          {cleanLabel(title, "PERFORMANCE BREAKDOWN")}
        </div>
        <div style={{ display: "flex", alignItems: "flex-end", justifyContent: "space-around", height: 420, paddingTop: 30, borderBottom: "3px solid #CBD5E1" }}>
          {safePts.map((pt, i) => {
            const p = spring({ frame: frame - i * 5, fps, config: { damping: 14, stiffness: 120 } });
            const val = Number(pt.value) || 0;
            const isNeg = val < 0;
            const h = Math.max(48, (Math.abs(val) / maxAbs) * 290 * p);
            const isFocus = i === 0 || isNeg;
            return (
              <div key={i} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 14, position: "relative", flex: 1 }}>
                <div style={{ position: "relative", padding: "8px 14px" }}>
                  <span style={{ fontSize: 28, fontWeight: 900, color: isNeg ? "#DC2626" : "#16A34A" }}>
                    {val > 0 ? `+${val}` : val}{unit}
                  </span>
                  {isFocus && (
                    <svg width="120" height="56" viewBox="0 0 120 56" style={{ position: "absolute", left: "50%", top: "50%", transform: "translate(-50%,-50%)", pointerEvents: "none" }}>
                      <ellipse cx="60" cy="28" rx="52" ry="22" fill="none" stroke="#EF4444" strokeWidth="4.5" strokeDasharray="340" strokeDashoffset={circleProg} />
                    </svg>
                  )}
                </div>
                <div style={{ width: 88, height: h, background: isNeg ? "#EF4444" : "#2563EB", borderRadius: "14px 14px 4px 4px" }} />
                <div style={{ fontSize: 20, fontWeight: 800, color: "#334155", textAlign: "center", maxWidth: 150, paddingBottom: 8 }}>
                  {pt.label}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </MatteStage>
  );
};

// =========================================================================
// 8. HAND DATE CIRCLE SCENE (Tirupati Gold 00:10)
//    Bold date/milestone with animated hand-drawn ink circle stroke
// =========================================================================
export const HandDateCircleScene: React.FC<{
  dateText?: string;
  eyebrow?: string;
  subtitle?: string;
}> = ({ dateText = "2026", eyebrow = "MARK THE DATE", subtitle = "" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 130 } });
  const strokeOff = interpolate(frame, [8, 28], [1600, 0], CLAMP);

  return (
    <MatteStage light>
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 28, zIndex: 2, transform: `scale(${interpolate(pop, [0, 1], [0.88, 1], CLAMP)})` }}>
        <div style={{ fontSize: 26, fontWeight: 800, letterSpacing: 4, color: "#475569", textTransform: "uppercase" }}>
          {cleanLabel(eyebrow, "KEY MILESTONE")}
        </div>
        <div style={{ position: "relative", padding: "48px 72px" }}>
          <div style={{ fontSize: 74, fontWeight: 900, color: "#0F172A", textAlign: "center", lineHeight: 1.1 }}>
            {cleanLabel(dateText, "2026")}
          </div>
          <svg width="100%" height="100%" viewBox="0 0 760 220" preserveAspectRatio="none" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
            <path
              d="M 95,45 C 260,8 560,12 685,62 C 745,92 730,175 615,196 C 430,224 140,212 62,158 C 12,120 35,58 135,34"
              fill="none"
              stroke="#0F172A"
              strokeWidth="10"
              strokeLinecap="round"
              strokeDasharray="1600"
              strokeDashoffset={strokeOff}
            />
          </svg>
        </div>
        {cleanLabel(subtitle) && (
          <div style={{ fontSize: 34, fontWeight: 800, color: "#DC2626", textAlign: "center", maxWidth: 820 }}>
            {cleanLabel(subtitle)}
          </div>
        )}
      </div>
    </MatteStage>
  );
};
