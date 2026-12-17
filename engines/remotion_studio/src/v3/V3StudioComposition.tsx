import { R3F3DStage, pickR3FSceneKind } from "./R3F3DStage";
import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  Easing,
  Img,
  Sequence,
  Video,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { geoMercator, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import { WORLD_ATLAS_110M } from "./worldAtlasData";
import { FONT_DISPLAY, FONT_UI, SAFE_ZONES, V3Palette, resolvePalette } from "./theme";
import { V3Beat, V3CaptionSegment, V3SceneSpec } from "./types";

const resolveMediaSrc = (raw?: string): string => {
  const s = (raw || "").trim();
  if (!s) return "";
  if (/^(https?:|data:|blob:)/i.test(s)) return s;
  return staticFile(s.replace(/^\/+/, ""));
};

const GEO_COORDS: Record<string, [number, number]> = {
  INDIA: [78.96, 21.5], "NEW DELHI": [77.21, 28.61], MUMBAI: [72.88, 19.08],
  BENGALURU: [77.59, 12.97], JAPAN: [138.25, 36.2], TOKYO: [139.69, 35.69],
  CHINA: [104.2, 35.86], BEIJING: [116.4, 39.9], TAIWAN: [121.0, 23.7],
  PAKISTAN: [69.35, 30.37], SINGAPORE: [103.82, 1.35], "SOUTH KOREA": [127.77, 35.91],
  USA: [-95.7, 37.1], WASHINGTON: [-77.03, 38.9], "SILICON VALLEY": [-122.08, 37.38],
  UK: [-2.0, 54.0], EUROPE: [10.2, 50.1], RUSSIA: [90.0, 61.5],
  IRAN: [53.69, 32.43], HORMUZ: [56.25, 26.56], "STRAIT OF HORMUZ": [56.25, 26.56],
  UAE: [53.85, 23.42], "SAUDI ARABIA": [45.08, 23.88], ISRAEL: [34.85, 31.05],
  AUSTRALIA: [133.77, -25.27], "INDO-PACIFIC": [112.0, 14.0], GLOBAL: [20.0, 20.0],
};

const lookupLonLat = (name?: string, fallback: [number, number] = [78.96, 21.5]): [number, number] => {
  const k = (name || "").trim().toUpperCase();
  if (GEO_COORDS[k]) return GEO_COORDS[k];
  for (const [key, val] of Object.entries(GEO_COORDS)) {
    if (k.includes(key) || key.includes(k)) return val;
  }
  return fallback;
};

// ---------------------------------------------------------------------------
// ALIVE ATMOSPHERIC BACKDROP (Moving Blurred B-Roll + Parallax Grid + Keylight Drift)
// ---------------------------------------------------------------------------
const ObsidianBackdrop: React.FC<{ palette: V3Palette; bgVideoUrl?: string; bgImageUrl?: string }> = ({
  palette,
  bgVideoUrl,
  bgImageUrl,
}) => {
  const frame = useCurrentFrame();
  const vSrc = resolveMediaSrc(bgVideoUrl);
  const iSrc = resolveMediaSrc(bgImageUrl);
  const gridShift = (frame * 0.45) % 64;
  const lightX = 50 + Math.sin(frame / 36) * 16;
  const lightY = 34 + Math.cos(frame / 44) * 8;

  return (
    <AbsoluteFill style={{ backgroundColor: palette.bgDeep }}>
      {/* Real Atmospheric Moving Video or Photo behind Glass Cards */}
      {vSrc ? (
        <Video
          src={vSrc}
          muted
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            opacity: 0.28,
            filter: "blur(9px) saturate(1.25) brightness(0.75)",
            transform: "scale(1.08)",
          }}
        />
      ) : iSrc ? (
        <Img
          src={iSrc}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            opacity: 0.24,
            filter: "blur(10px) saturate(1.2) brightness(0.7)",
            transform: `scale(${1.06 + frame * 0.0005})`,
          }}
        />
      ) : null}

      {/* Slowly Drifting Studio Keylight */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at ${lightX}% ${lightY}%, ${palette.accentSoft} 0%, rgba(6,11,20,0.45) 58%, rgba(4,7,14,0.88) 100%)`,
        }}
      />

      {/* Slowly Drifting Architectural Blueprint Grid */}
      <AbsoluteFill
        style={{
          backgroundImage:
            "linear-gradient(rgba(255,255,255,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.04) 1px, transparent 1px)",
          backgroundSize: "64px 64px",
          backgroundPosition: `${gridShift}px ${gridShift * 0.5}px`,
        }}
      />
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// CINEMATIC BEAT CUT WRAPPER (Crisp 7-frame Motion Punch + Subtle Light Flash)
// ---------------------------------------------------------------------------
const BeatMotionFrame: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const frame = useCurrentFrame();
  const settle = interpolate(frame, [0, 8], [1.045, 1.0], {
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  const fadeIn = interpolate(frame, [0, 5], [0.55, 1.0], { extrapolateRight: "clamp" });
  const flashOp = interpolate(frame, [0, 6], [0.14, 0], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ opacity: fadeIn, transform: `scale(${settle})` }}>
      {children}
      <AbsoluteFill style={{ backgroundColor: "#FFFFFF", opacity: flashOp, pointerEvents: "none" }} />
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// MODULE 1: REAL MEDIA STAGE (Moving HD Footage + Dual-Shot Mid-Beat Sub-Cut!)
// ---------------------------------------------------------------------------
const RealMediaStage: React.FC<{ beat: V3Beat; palette: V3Palette; isHook: boolean }> = ({
  beat,
  palette,
  isHook,
}) => {
  const frame = useCurrentFrame();
  const dur = Math.max(20, beat.duration_frames || 90);
  const vidA = resolveMediaSrc(beat.video_url);
  const imgA = resolveMediaSrc(beat.image_url);
  const vidB = resolveMediaSrc(beat.secondary_video_url);
  const imgB = resolveMediaSrc(beat.secondary_image_url);

  const hasSubCut = dur >= 105 && Boolean(vidB || imgB);
  const cutFrame = Math.floor(dur * 0.50);
  const subOpacity = hasSubCut
    ? interpolate(frame, [cutFrame - 2, cutFrame + 2], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })
    : 0;

  // Dynamic Ken Burns + Directional Pan (Noticeably Alive, Never Static Slideshow!)
  const dirSign = beat.beat_id % 2 === 0 ? 1 : -1;
  const scaleA = isHook
    ? interpolate(frame, [0, dur], [1.14, 1.03], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) })
    : interpolate(frame, [0, dur], [1.03, 1.15], { extrapolateRight: "clamp" });
  const panXA = interpolate(frame, [0, dur], [-16 * dirSign, 16 * dirSign], { extrapolateRight: "clamp" });

  const relB = Math.max(0, frame - cutFrame);
  const scaleB = interpolate(relB, [0, Math.max(20, dur - cutFrame)], [1.12, 1.03], { extrapolateRight: "clamp" });
  const panXB = interpolate(relB, [0, Math.max(20, dur - cutFrame)], [14 * dirSign, -14 * dirSign], { extrapolateRight: "clamp" });

  const renderMedia = (v: string, im: string, sc: number, px: number) => {
    if (v) {
      return (
        <Video
          src={v}
          muted
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${sc > 1.08 ? 1.06 : sc})`,
            filter: "contrast(1.07) saturate(1.08)",
          }}
        />
      );
    }
    if (im) {
      return (
        <Img
          src={im}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `translate3d(${px.toFixed(2)}px, 0px, 0px) scale(${sc.toFixed(4)})`,
            willChange: "transform",
            backfaceVisibility: "hidden",
            filter: "contrast(1.07) saturate(1.08)",
          }}
        />
      );
    }
    return <ObsidianBackdrop palette={palette} />;
  };

  return (
    <AbsoluteFill style={{ backgroundColor: palette.bgDeep }}>
      {/* Shot A */}
      <AbsoluteFill>{renderMedia(vidA, imgA, scaleA, panXA)}</AbsoluteFill>

      {/* Shot B (Rhythmic Mid-Beat Cut for Top 0.01% Retention!) */}
      {hasSubCut && subOpacity > 0.01 && (
        <AbsoluteFill style={{ opacity: subOpacity }}>
          {renderMedia(vidB, imgB, scaleB, panXB)}
        </AbsoluteFill>
      )}

      {/* Subtle Cinematic Scrim */}
      <AbsoluteFill
        style={{
          background: isHook
            ? "linear-gradient(180deg, rgba(4,7,14,0.82) 0%, rgba(4,7,14,0.14) 28%, rgba(4,7,14,0.10) 64%, rgba(4,7,14,0.92) 100%)"
            : "linear-gradient(180deg, rgba(4,7,14,0.48) 0%, rgba(4,7,14,0.04) 24%, rgba(4,7,14,0.08) 64%, rgba(4,7,14,0.92) 100%)",
        }}
      />

      {/* Minimalist Lower-Third Tag + Source Credit */}
      {(beat.lower_third_tag || beat.source_credit) && (
        <div
          style={{
            position: "absolute",
            left: SAFE_ZONES.SIDE_PAD,
            top: SAFE_ZONES.LOWER_THIRD_Y,
            display: "flex",
            alignItems: "center",
            gap: 14,
            opacity: interpolate(frame, [4, 14], [0, 1], { extrapolateRight: "clamp" }),
            transform: `translateY(${interpolate(frame, [4, 14], [14, 0], { extrapolateRight: "clamp" })}px)`,
          }}
        >
          {beat.lower_third_tag && (
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 10,
                backgroundColor: "rgba(8, 13, 24, 0.86)",
                border: `1.5px solid ${palette.glassBorder}`,
                borderLeft: `5px solid ${palette.accent}`,
                borderRadius: 10,
                padding: "10px 18px",
                boxShadow: "0 12px 32px rgba(0,0,0,0.55)",
              }}
            >
              <span style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: 22, letterSpacing: 1.4, color: palette.inkPrimary, textTransform: "uppercase" }}>
                {beat.lower_third_tag}
              </span>
            </div>
          )}
          {beat.source_credit && (
            <span style={{ fontFamily: FONT_UI, fontWeight: 600, fontSize: 19, letterSpacing: 0.8, color: "rgba(226, 232, 240, 0.80)", textTransform: "uppercase", textShadow: "0 2px 10px rgba(0,0,0,0.85)" }}>
              SOURCE: {beat.source_credit}
            </span>
          )}
        </div>
      )}
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// MODULE 2: BROADCAST DATA GRAPHIC (3D Camera Float + Live Counter + Moving Backdrop)
// ---------------------------------------------------------------------------
const DataGraphicStage: React.FC<{ beat: V3Beat; palette: V3Palette }> = ({ beat, palette }) => {
  const vidSrc = resolveMediaSrc(beat.video_url);
  if (vidSrc) {
    return (
      <AbsoluteFill style={{ backgroundColor: "#000000" }}>
        <Video src={vidSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      </AbsoluteFill>
    );
  }
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(30, beat.duration_frames || 120);
  const dg = beat.data_graphic || {};
  const ctype = dg.chart_type || ((dg.points || []).length >= 2 ? "bar_compare" : "stat_focus");
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 160, mass: 0.7 } });
  const title = (dg.title || "VERIFIED DATA").toUpperCase();
  const eyebrow = (dg.eyebrow || beat.source_credit || "DATA INTELLIGENCE").toUpperCase();
  const points = (dg.points || []).slice(0, 5);

  // Continuous 3D studio dolly & perspective sway so card NEVER looks frozen!
  const dolly = interpolate(frame, [0, dur], [0.98, 1.045], { extrapolateRight: "clamp" });
  const rotY = interpolate(frame, [0, dur], [-3.2, 3.2], { extrapolateRight: "clamp" });
  const rotX = interpolate(frame, [0, dur], [1.8, -1.2], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill>
      <ObsidianBackdrop palette={palette} bgVideoUrl={beat.bg_video_url} bgImageUrl={beat.bg_image_url} />
      <div
        style={{
          position: "absolute",
          top: SAFE_ZONES.STAGE_TOP,
          bottom: 1920 - SAFE_ZONES.STAGE_BOTTOM,
          left: SAFE_ZONES.SIDE_PAD,
          right: SAFE_ZONES.SIDE_PAD,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          transform: `perspective(1400px) translateY(${(1 - enter) * 34}px) rotateY(${rotY}deg) rotateX(${rotX}deg) scale(${dolly})`,
          opacity: enter,
        }}
      >
        <div style={{ marginBottom: 32, textAlign: ctype === "stat_focus" ? "center" : "left" }}>
          <div style={{ display: "inline-flex", alignItems: "center", gap: 10, padding: "8px 18px", borderRadius: 999, backgroundColor: palette.accentSoft, border: `1.5px solid ${palette.glassBorder}`, marginBottom: 16 }}>
            <div style={{ width: 9, height: 9, borderRadius: 99, backgroundColor: palette.accent }} />
            <span style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: 20, letterSpacing: 2, color: palette.accent }}>{eyebrow}</span>
          </div>
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 64, lineHeight: 1.05, letterSpacing: 1.2, color: palette.inkPrimary }}>{title}</div>
        </div>

        {/* STAT FOCUS WITH LIVE ANIMATED COUNTER + ROTATING TELEMETRY RING */}
        {ctype === "stat_focus" && (
          <div
            style={{
              backgroundColor: palette.glassFill,
              border: `1.5px solid ${palette.glassBorder}`,
              borderRadius: 34,
              padding: "56px 42px",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              boxShadow: `0 28px 80px rgba(0,0,0,0.68), inset 0 1px 0 rgba(255,255,255,0.10)`,
            }}
          >
            {(() => {
              const pStr = String(dg.primary_value || "14.04%");
              const numM = pStr.match(/^([^0-9.-]*)([0-9]+(?:\.[0-9]+)?)(.*)$/);
              const countProg = interpolate(frame, [4, 40], [0, 1], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp",
                easing: Easing.out(Easing.cubic),
              });
              let displayVal = pStr;
              if (numM) {
                const targetN = parseFloat(numM[2]);
                const decs = numM[2].includes(".") ? numM[2].split(".")[1].length : 0;
                displayVal = `${numM[1]}${(targetN * countProg).toFixed(decs)}${numM[3]}`;
              }
              const pctM = pStr.match(/(\d+(?:\.\d+)?)\s*%/);
              const arcFrac = pctM ? Math.max(0.18, Math.min(0.92, parseFloat(pctM[1]) / 100)) : 0.72;
              const circ = 1345;
              const targetOff = Math.round(circ * (1 - arcFrac));
              const fSize = pStr.length >= 7 ? 78 : pStr.length >= 5 ? 92 : 114;
              const pulse = 0.85 + Math.sin(frame / 10) * 0.15;

              return (
                <div style={{ position: "relative", width: 490, height: 490, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  {/* Slowly Rotating Outer Telemetry Ring */}
                  <svg width={490} height={490} style={{ position: "absolute", top: 0, left: 0, transform: `rotate(${frame * 0.65}deg)`, opacity: 0.45 }}>
                    <circle cx={245} cy={245} r={236} fill="none" stroke={palette.accent} strokeWidth={2.5} strokeDasharray="14 18" />
                  </svg>
                  {/* Primary Animated Gauge Ring */}
                  <svg width={490} height={490} style={{ position: "absolute", top: 0, left: 0, transform: "rotate(-90deg)" }}>
                    <circle cx={245} cy={245} r={212} fill="none" stroke="rgba(255,255,255,0.09)" strokeWidth={16} />
                    <circle
                      cx={245}
                      cy={245}
                      r={212}
                      fill="none"
                      stroke={palette.accent}
                      strokeWidth={16}
                      strokeLinecap="round"
                      strokeDasharray={circ}
                      strokeDashoffset={interpolate(frame, [4, 40], [circ, targetOff], {
                        extrapolateLeft: "clamp",
                        extrapolateRight: "clamp",
                        easing: Easing.out(Easing.cubic),
                      })}
                    />
                  </svg>
                  <div style={{ textAlign: "center", padding: "0 52px" }}>
                    <div
                      style={{
                        fontFamily: FONT_DISPLAY,
                        fontSize: fSize,
                        lineHeight: 1,
                        color: palette.inkPrimary,
                        textShadow: `0 0 ${Math.round(38 * pulse)}px ${palette.accentGlow}`,
                      }}
                    >
                      {displayVal}
                    </div>
                    <div style={{ marginTop: 14, fontFamily: FONT_UI, fontWeight: 700, fontSize: 19, lineHeight: 1.24, letterSpacing: 1.2, color: palette.accent, textTransform: "uppercase" }}>
                      {(dg.primary_label || "VERIFIED STAKE").slice(0, 38)}
                    </div>
                  </div>
                </div>
              );
            })()}
            {dg.sub_badge && (
              <div
                style={{
                  marginTop: 28,
                  padding: "14px 30px",
                  borderRadius: 16,
                  backgroundColor: "rgba(255,255,255,0.07)",
                  border: "1px solid rgba(255,255,255,0.16)",
                  fontFamily: FONT_UI,
                  fontWeight: 800,
                  fontSize: 26,
                  letterSpacing: 1.2,
                  color: palette.secondary,
                  opacity: interpolate(frame, [20, 34], [0, 1], { extrapolateRight: "clamp" }),
                  transform: `translateY(${interpolate(frame, [20, 34], [14, 0], { extrapolateRight: "clamp" })}px)`,
                }}
              >
                {dg.sub_badge}
              </div>
            )}
          </div>
        )}

        {(ctype === "leaderboard" || ctype === "bar_compare") && points.length > 0 && (
          <div style={{ backgroundColor: palette.glassFill, border: `1.5px solid ${palette.glassBorder}`, borderRadius: 30, padding: "38px 36px", display: "flex", flexDirection: "column", gap: 28, boxShadow: "0 28px 80px rgba(0,0,0,0.68)" }}>
            {(() => {
              const maxVal = Math.max(...points.map((p) => Math.abs(Number(p.value) || 0)), 1);
              return points.map((pt, idx) => {
                const rowSpring = spring({ frame: Math.max(0, frame - idx * 8), fps, config: { damping: 16, stiffness: 135, mass: 0.7 } });
                const pct = Math.max(10, (Math.abs(Number(pt.value) || 0) / maxVal) * 100) * rowSpring;
                const isHi = Boolean(pt.highlight) || idx === 0;
                return (
                  <div key={idx} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                      <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
                        {ctype === "leaderboard" && (
                          <span style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: 24, color: isHi ? palette.accent : palette.inkMuted, minWidth: 42 }}>#{idx + 1}</span>
                        )}
                        <span style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: 30, color: isHi ? palette.inkPrimary : "#CBD5E1", letterSpacing: 0.6 }}>{pt.label.toUpperCase()}</span>
                      </div>
                      <span style={{ fontFamily: FONT_DISPLAY, fontSize: 40, color: isHi ? palette.accent : palette.inkPrimary, letterSpacing: 1 }}>
                        {pt.display || `${pt.value}${dg.unit || ""}`}
                      </span>
                    </div>
                    <div style={{ width: "100%", height: 22, borderRadius: 12, backgroundColor: "rgba(255,255,255,0.07)", overflow: "hidden" }}>
                      <div style={{ width: `${pct}%`, height: "100%", borderRadius: 12, background: isHi ? `linear-gradient(90deg, ${palette.accent} 0%, ${palette.secondary} 100%)` : "rgba(148,163,184,0.55)", boxShadow: isHi ? `0 0 22px ${palette.accentGlow}` : "none" }} />
                    </div>
                  </div>
                );
              });
            })()}
          </div>
        )}

        {ctype === "trend_line" && points.length >= 2 && (
          <div style={{ backgroundColor: palette.glassFill, border: `1.5px solid ${palette.glassBorder}`, borderRadius: 30, padding: "42px 32px 34px", boxShadow: "0 28px 80px rgba(0,0,0,0.68)" }}>
            {(() => {
              const W = 890, H = 460, padX = 72, padY = 64;
              const vals = points.map((p) => Number(p.value) || 0);
              const minV = Math.min(...vals) * 0.85;
              const maxV = Math.max(...vals, minV + 1);
              const coords = points.map((p, i) => ({
                x: padX + ((W - padX * 2) * i) / Math.max(1, points.length - 1),
                y: H - padY - ((Number(p.value) - minV) / (maxV - minV)) * (H - padY * 2),
                p,
              }));
              const lineD = coords.map((c, i) => `${i === 0 ? "M" : "L"} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(" ");
              const areaD = `${lineD} L ${coords[coords.length - 1].x.toFixed(1)} ${H - padY} L ${coords[0].x.toFixed(1)} ${H - padY} Z`;
              const drawProg = interpolate(frame, [4, Math.min(55, dur * 0.55)], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

              return (
                <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: "auto" }}>
                  <defs>
                    <linearGradient id="v3AreaGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor={palette.accent} stopOpacity="0.40" />
                      <stop offset="100%" stopColor={palette.accent} stopOpacity="0.0" />
                    </linearGradient>
                  </defs>
                  {[0.25, 0.5, 0.75, 1].map((g, gi) => (
                    <line key={gi} x1={padX} y1={padY + (H - padY * 2) * g} x2={W - padX} y2={padY + (H - padY * 2) * g} stroke="rgba(255,255,255,0.08)" strokeWidth={1.5} />
                  ))}
                  <path d={areaD} fill="url(#v3AreaGrad)" opacity={drawProg} />
                  <path d={lineD} fill="none" stroke={palette.accent} strokeWidth={7} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={1800} strokeDashoffset={1800 * (1 - drawProg)} />
                  {coords.map((c, ci) => (
                    <g key={ci} opacity={interpolate(frame, [8 + ci * 8, 18 + ci * 8], [0, 1], { extrapolateRight: "clamp" })}>
                      <circle cx={c.x} cy={c.y} r={12} fill={ci === coords.length - 1 ? palette.secondary : palette.accent} stroke={palette.bgDeep} strokeWidth={4} />
                      <text x={c.x} y={c.y - 24} textAnchor="middle" fill={palette.inkPrimary} fontFamily={FONT_UI} fontWeight={800} fontSize={26}>{c.p.display || `${c.p.value}${dg.unit || ""}`}</text>
                      <text x={c.x} y={H - 18} textAnchor="middle" fill={palette.inkMuted} fontFamily={FONT_UI} fontWeight={700} fontSize={24}>{c.p.label}</text>
                    </g>
                  ))}
                </svg>
              );
            })()}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// MODULE 3: MECHANISM DIAGRAM (VOICE-SYNCED PROGRESSIVE REVEAL ACROSS FULL BEAT!)
// ---------------------------------------------------------------------------
const MechanismStage: React.FC<{ beat: V3Beat; palette: V3Palette }> = ({ beat, palette }) => {
  const customAnimSrc = resolveMediaSrc(beat.video_url);
  if (customAnimSrc) {
    return (
      <AbsoluteFill style={{ backgroundColor: palette.bgDeep }}>
        <Video src={customAnimSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      </AbsoluteFill>
    );
  }
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(45, beat.duration_frames || 180);
  const vidSrc = resolveMediaSrc(beat.video_url);

  if (vidSrc) {
    return (
      <AbsoluteFill style={{ backgroundColor: palette.bgDeep }}>
        <Video src={vidSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(6,11,20,0) 74%, rgba(6,11,20,0.82) 100%)", pointerEvents: "none" }} />
      </AbsoluteFill>
    );
  }

  const md = beat.mechanism_diagram || {};
  const steps = (md.steps || []).slice(0, 3);
  const title = (md.title || "HOW IT WORKS").toUpperCase();
  const eyebrow = (md.eyebrow || "SYSTEM MECHANISM").toUpperCase();
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 165, mass: 0.7 } });

  // Stagger steps dynamically across the beat (0%, 30%, 60%) so narration & animation stay synced!
  const stepTriggers = [4, Math.round(dur * 0.28), Math.round(dur * 0.56)];
  const activeStep = frame >= stepTriggers[2] ? 2 : frame >= stepTriggers[1] ? 1 : 0;
  const dolly = interpolate(frame, [0, dur], [0.98, 1.045], { extrapolateRight: "clamp" });
  const rotY = interpolate(frame, [0, dur], [2.4, -2.4], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill>
      <ObsidianBackdrop palette={palette} bgVideoUrl={beat.bg_video_url} bgImageUrl={beat.bg_image_url} />
      <div
        style={{
          position: "absolute",
          top: SAFE_ZONES.STAGE_TOP,
          bottom: 1920 - SAFE_ZONES.STAGE_BOTTOM,
          left: SAFE_ZONES.SIDE_PAD,
          right: SAFE_ZONES.SIDE_PAD,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          opacity: enter,
          transform: `perspective(1400px) rotateY(${rotY}deg) scale(${dolly})`,
        }}
      >
        <div style={{ marginBottom: 42 }}>
          <div style={{ display: "inline-flex", alignItems: "center", gap: 10, padding: "8px 18px", borderRadius: 999, backgroundColor: palette.accentSoft, border: `1.5px solid ${palette.glassBorder}`, marginBottom: 16 }}>
            <span style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: 20, letterSpacing: 2, color: palette.accent }}>{eyebrow}</span>
          </div>
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 64, lineHeight: 1.05, color: palette.inkPrimary }}>{title}</div>
        </div>

        <div style={{ display: "flex", flexDirection: "column", alignItems: "stretch" }}>
          {steps.map((st, idx) => {
            const trig = stepTriggers[idx] ?? idx * 24;
            const stSpring = spring({ frame: Math.max(0, frame - trig), fps, config: { damping: 15, stiffness: 150, mass: 0.7 } });
            const isRevealed = frame >= trig;
            const isActive = idx === activeStep;
            const isLast = idx === steps.length - 1;
            const edgeCol = isLast ? palette.secondary : palette.accent;
            const pulseY = ((frame - trig) * 3) % 44;

            return (
              <React.Fragment key={idx}>
                <div
                  style={{
                    backgroundColor: isActive ? "rgba(18, 32, 56, 0.94)" : palette.glassFill,
                    border: `2px solid ${isActive ? edgeCol : palette.glassBorder}`,
                    borderLeft: `8px solid ${edgeCol}`,
                    borderRadius: 24,
                    padding: "30px 32px",
                    display: "flex",
                    alignItems: "center",
                    gap: 26,
                    opacity: isRevealed ? Math.max(0.25, stSpring) : 0.16,
                    transform: `translateY(${isRevealed ? (1 - stSpring) * 28 : 28}px) scale(${isActive ? 1.025 : 0.985})`,
                    boxShadow: isActive ? `0 22px 60px rgba(0,0,0,0.62), 0 0 32px ${palette.accentGlow}` : "0 16px 40px rgba(0,0,0,0.45)",
                  }}
                >
                  <div
                    style={{
                      width: 68,
                      height: 68,
                      borderRadius: 18,
                      backgroundColor: isActive ? edgeCol : palette.accentSoft,
                      border: `1.5px solid ${edgeCol}`,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      fontFamily: FONT_DISPLAY,
                      fontSize: 34,
                      color: isActive ? palette.inkBadge : edgeCol,
                      flexShrink: 0,
                    }}
                  >
                    0{idx + 1}
                  </div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    <span style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: 19, letterSpacing: 1.8, color: edgeCol, textTransform: "uppercase" }}>
                      {st.tag}
                    </span>
                    <span style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: 34, color: palette.inkPrimary, lineHeight: 1.15 }}>
                      {st.text}
                    </span>
                  </div>
                </div>
                {idx < steps.length - 1 && (
                  <div style={{ height: 48, display: "flex", justifyContent: "center", alignItems: "center", position: "relative" }}>
                    <div style={{ width: 4, height: 38, background: "rgba(255,255,255,0.14)", borderRadius: 4, overflow: "hidden", position: "relative" }}>
                      {isRevealed && (
                        <div style={{ position: "absolute", top: pulseY - 12, left: 0, width: 4, height: 18, backgroundColor: edgeCol, boxShadow: `0 0 12px ${edgeCol}` }} />
                      )}
                    </div>
                  </div>
                )}
              </React.Fragment>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// MODULE 4: GLOWING TACTICAL GEO MAP
// ---------------------------------------------------------------------------
const GeoMapStage: React.FC<{ beat: V3Beat; palette: V3Palette }> = ({ beat, palette }) => {
  const vidSrc = resolveMediaSrc(beat.video_url);
  if (vidSrc) {
    return (
      <AbsoluteFill style={{ backgroundColor: palette.bgDeep }}>
        <Video src={vidSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      </AbsoluteFill>
    );
  }
  const frame = useCurrentFrame();
  const fromName = (beat.map_from || "INDIA").toUpperCase();
  const toName = (beat.map_to || "HORMUZ").toUpperCase();
  const p1 = lookupLonLat(fromName, [78.96, 21.5]);
  const p2 = lookupLonLat(toName, [56.25, 26.56]);

  const mapData = useMemo(() => {
    const topo = WORLD_ATLAS_110M as unknown as Parameters<typeof feature>[0];
    const objs = (WORLD_ATLAS_110M as { objects: Record<string, Parameters<typeof feature>[1]> }).objects;
    const fc = feature(topo, objs.countries) as unknown as { features: Array<{ id?: string | number; geometry: unknown }> };
    const midLon = (p1[0] + p2[0]) / 2;
    const midLat = Math.max(-35, Math.min(55, (p1[1] + p2[1]) / 2));
    const span = Math.max(Math.abs(p1[0] - p2[0]), Math.abs(p1[1] - p2[1]), 18);
    const scale = Math.max(320, Math.min(1350, 21500 / (span + 14)));
    const proj = geoMercator().center([midLon, midLat]).scale(scale).translate([540, 880]);
    const pathGen = geoPath().projection(proj);
    const paths = (fc.features || []).map((f, idx) => ({
      id: String(f.id ?? idx),
      d: pathGen(f as unknown as Parameters<typeof pathGen>[0]) || "",
    }));
    return { paths, xy1: proj(p1) || [400, 880], xy2: proj(p2) || [680, 820] };
  }, [fromName, toName]);

  const arcProg = interpolate(frame, [6, 44], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  const zoom = interpolate(frame, [0, 120], [1.0, 1.12], { extrapolateRight: "clamp" });

  const [x1, y1] = mapData.xy1;
  const [x2, y2] = mapData.xy2;
  const cx = (x1 + x2) / 2;
  const cy = Math.min(y1, y2) - Math.max(95, Math.abs(x2 - x1) * 0.28);
  const arcD = `M ${x1} ${y1} Q ${cx} ${cy} ${x2} ${y2}`;

  return (
    <AbsoluteFill style={{ backgroundColor: "#040812" }}>
      <svg width={1080} height={1920} style={{ transform: `scale(${zoom})`, transformOrigin: "540px 880px" }}>
        {mapData.paths.map((c) => (
          <path key={c.id} d={c.d} fill="#172844" stroke="#315282" strokeWidth={1.4} />
        ))}
        <path d={arcD} fill="none" stroke={palette.accent} strokeWidth={12} opacity={0.28} strokeDasharray={1400} strokeDashoffset={1400 * (1 - arcProg)} />
        <path d={arcD} fill="none" stroke={palette.accent} strokeWidth={4.5} strokeLinecap="round" strokeDasharray={1400} strokeDashoffset={1400 * (1 - arcProg)} />
        {[
          { xy: [x1, y1], lbl: fromName, col: palette.accent },
          { xy: [x2, y2], lbl: toName, col: palette.secondary },
        ].map((pt, idx) => (
          <g key={idx}>
            <circle cx={pt.xy[0]} cy={pt.xy[1]} r={24 + (frame % 24) * 0.65} fill="none" stroke={pt.col} strokeWidth={2} opacity={0.55 - (frame % 24) * 0.02} />
            <circle cx={pt.xy[0]} cy={pt.xy[1]} r={10} fill={pt.col} stroke="#040812" strokeWidth={3} />
            <rect x={pt.xy[0] - 86} y={idx === 0 ? pt.xy[1] + 24 : pt.xy[1] - 64} width={172} height={38} rx={10} fill="rgba(6,11,20,0.92)" stroke={pt.col} strokeWidth={1.5} />
            <text x={pt.xy[0]} y={idx === 0 ? pt.xy[1] + 50 : pt.xy[1] - 38} textAnchor="middle" fill="#F8FAFC" fontFamily={FONT_UI} fontWeight={800} fontSize={20}>
              {pt.lbl.slice(0, 12)}
            </text>
          </g>
        ))}
      </svg>
      <div style={{ position: "absolute", top: SAFE_ZONES.STAGE_TOP, left: SAFE_ZONES.SIDE_PAD, right: SAFE_ZONES.SIDE_PAD, backgroundColor: palette.glassFill, border: `1.5px solid ${palette.glassBorder}`, borderRadius: 20, padding: "20px 28px" }}>
        <div style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: 18, letterSpacing: 2, color: palette.accent }}>GEOPOLITICAL CORRIDOR</div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 44, color: palette.inkPrimary, letterSpacing: 1 }}>{beat.map_label || `${fromName} → ${toName}`}</div>
      </div>
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(4,8,18,0.65) 0%, rgba(4,8,18,0) 20%, rgba(4,8,18,0) 74%, rgba(4,8,18,0.92) 100%)", pointerEvents: "none" }} />
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// MODULE 5: PURPOSEFUL HERO 3D
// ---------------------------------------------------------------------------
const Hero3DStage: React.FC<{ beat: V3Beat; palette: V3Palette; isHook?: boolean }> = ({ beat, palette, isHook = false }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const vidSrc = resolveMediaSrc(beat.video_url);
  if (!vidSrc) {
    const _b: any = beat;
    const kind = pickR3FSceneKind(
      `${_b.lower_third_tag || ""} ${_b.caption_text || ""} ${_b.title || ""} ${_b.visual_rationale || ""}`,
      String(_b.r3f_scene || _b.hero_3d_template || ""),
      Number(_b.beat_id || _b.id || 0)
    );
    return (
      <R3F3DStage
        glbUrl={String(_b.glb_url || "")}
        sceneKind={kind}
        accent={String(_b.theme_accent || palette.accent)}
        secondary={String(_b.theme_secondary || (palette as any).secondary || "#A855F7")}
        bgDeep={String(_b.theme_bg || palette.bgDeep)}
        eyebrow={String(_b.eyebrow || (_b.glb_url ? "3D MODEL CUTAWAY" : "3D SIMULATION")).slice(0, 26)}
        title={String(_b.title || _b.lower_third_tag || "").slice(0, 34)}
        isHook={isHook}
        durationFrames={beat.duration_frames}
      />
    );
  }
  if (!vidSrc) return <RealMediaStage beat={beat} palette={palette} isHook={false} />;
  if (beat.native_labels) {
    const nScale = interpolate(frame, [0, 7], [1.06, 1.0], { extrapolateRight: "clamp" });
    const nFlash = interpolate(frame, [0, 2, 4], [0.18, 0.06, 0], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ backgroundColor: palette.bgDeep, overflow: "hidden" }}>
        <AbsoluteFill style={{ transform: `scale(${nScale})` }}>
          <Video src={vidSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </AbsoluteFill>
        {nFlash > 0.01 ? <AbsoluteFill style={{ backgroundColor: "#FFFFFF", opacity: nFlash, pointerEvents: "none" }} /> : null}
      </AbsoluteFill>
    );
  }
  const ex = beat.explainer_3d;
  const headerIn = spring({ frame, fps, config: { damping: 18, stiffness: 130 } });
  const callouts = (ex?.callouts || []).slice(0, 3);
  const activeIdx = callouts.length > 0 ? Math.min(callouts.length - 1, Math.floor((frame / Math.max(1, beat.duration_frames)) * callouts.length)) : -1;
  const activeCallout = activeIdx >= 0 ? callouts[activeIdx] : null;

  const whipScale = interpolate(frame, [0, 8, Math.max(12, beat.duration_frames)], [1.13, 1.02, 1.08], { extrapolateRight: "clamp" });
  const cutFlash = interpolate(frame, [0, 2, 5], [0.24, 0.08, 0], { extrapolateRight: "clamp" });
  const embers = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];

  return (
    <AbsoluteFill style={{ backgroundColor: palette.bgDeep, overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: `scale(${whipScale})` }}>
        <Video src={vidSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      </AbsoluteFill>
      {/* Live atmospheric embers/particles for continuous kinetic depth */}
      <AbsoluteFill style={{ pointerEvents: "none" }}>
        {embers.map((idx) => {
          const px = ((idx * 97 + frame * (0.9 + (idx % 3) * 0.4)) % 1080);
          const py = 1920 - (((idx * 173 + frame * (2.4 + (idx % 4) * 0.9)) % 1920));
          const sz = 4 + (idx % 4) * 2.2;
          return (
            <div
              key={idx}
              style={{
                position: "absolute",
                left: px,
                top: py,
                width: sz,
                height: sz,
                borderRadius: 99,
                backgroundColor: idx % 2 === 0 ? palette.accent : "#FFFFFF",
                opacity: 0.28 + (idx % 3) * 0.12,
                boxShadow: `0 0 12px ${palette.accent}`,
              }}
            />
          );
        })}
      </AbsoluteFill>
      {cutFlash > 0.01 ? (
        <AbsoluteFill style={{ backgroundColor: "#FFFFFF", opacity: cutFlash, pointerEvents: "none" }} />
      ) : null}
      {/* Subtle top & bottom gradient scrim so 3D action in the center stays 100% crisp and unobstructed */}
      <AbsoluteFill
        style={{
          background: "linear-gradient(180deg, rgba(4,7,14,0.80) 0%, rgba(4,7,14,0.04) 24%, rgba(4,7,14,0.0) 68%, rgba(4,7,14,0.88) 100%)",
          pointerEvents: "none",
        }}
      />
      {ex?.title ? (
        <div
          style={{
            position: "absolute",
            top: isHook ? 236 : 102,
            left: 56,
            right: 56,
            opacity: headerIn,
            transform: `translateY(${(1 - headerIn) * 18}px)`,
            pointerEvents: "none",
          }}
        >
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 10,
              padding: "6px 16px",
              borderRadius: 999,
              backgroundColor: "rgba(6,11,22,0.82)",
              border: `1.5px solid ${palette.accent}66`,
              marginBottom: 10,
            }}
          >
            <span style={{ width: 8, height: 8, borderRadius: 99, backgroundColor: palette.accent }} />
            <span style={{ fontSize: 18, fontWeight: 700, letterSpacing: 2, color: palette.accent, textTransform: "uppercase" }}>
              {ex.eyebrow || "3D VISUALIZATION"}
            </span>
          </div>
          <div
            style={{
              fontSize: 48,
              fontWeight: 900,
              lineHeight: 1.06,
              color: "#F8FAFC",
              textTransform: "uppercase",
              textShadow: "0 6px 24px rgba(0,0,0,0.92)",
            }}
          >
            {ex.title}
          </div>
          {activeCallout && (activeCallout.label || activeCallout.tag) ? (
            <div
              style={{
                marginTop: 14,
                display: "inline-flex",
                alignItems: "center",
                gap: 12,
                padding: "9px 18px",
                borderRadius: 12,
                backgroundColor: "rgba(6,11,22,0.84)",
                borderLeft: `4px solid ${palette.accent}`,
              }}
            >
              <span style={{ fontSize: 16, fontWeight: 800, color: palette.accent, letterSpacing: 1.4, textTransform: "uppercase" }}>
                {String(activeCallout.tag || "").replace(/^0?\d+\s*[-:.]?\s*/, "")}
              </span>
              <span style={{ fontSize: 22, fontWeight: 800, color: "#F8FAFC", textTransform: "uppercase" }}>
                {activeCallout.label}
              </span>
            </div>
          ) : null}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

const EditorialQuoteStage: React.FC<{ beat: V3Beat; palette: V3Palette }> = ({ beat, palette }) => {
  const eqFrame = useCurrentFrame();
  const eqDrift = 1 + (eqFrame / Math.max(1, beat.duration_frames)) * 0.055;
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(40, beat.duration_frames || 150);
  const eq = beat.editorial_quote || {};
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 155, mass: 0.72 } });
  const publisher = (eq.publisher || beat.source_credit || "VERIFIED REPORT").toUpperCase();
  const headline = eq.headline || beat.caption_text;
  const highlight = (eq.highlight_phrase || "").trim();
  const hlSweep = interpolate(frame, [12, 46], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });

  const dolly = interpolate(frame, [0, dur], [0.97, 1.05], { extrapolateRight: "clamp" });
  const rotY = interpolate(frame, [0, dur], [-3.0, 2.8], { extrapolateRight: "clamp" });
  const sheenX = interpolate(frame, [0, dur], [-120, 220], { extrapolateRight: "clamp" });

  const renderHeadline = () => {
    if (!highlight) return headline;
    const idx = headline.toLowerCase().indexOf(highlight.toLowerCase());
    if (idx < 0) return headline;
    const hlWords = headline.slice(idx, idx + highlight.length).split(/(\s+)/);
    const wordOnlyCount = Math.max(1, hlWords.filter((w) => w.trim()).length);
    let wCursor = 0;
    return (
      <>
        {headline.slice(0, idx)}
        {hlWords.map((tok, ti) => {
          if (!tok.trim()) return <span key={ti}>{tok}</span>;
          const myThreshold = (wCursor / wordOnlyCount) * 85;
          wCursor += 1;
          const lit = hlSweep >= myThreshold;
          return (
            <span
              key={ti}
              style={{
                display: "inline-block",
                color: lit ? palette.inkBadge : palette.inkPrimary,
                backgroundColor: lit ? palette.accent : "rgba(255,255,255,0.06)",
                padding: "1px 8px",
                margin: "0 2px",
                borderRadius: 8,
              }}
            >
              {tok}
            </span>
          );
        })}
        {headline.slice(idx + highlight.length)}
      </>
    );
  };

  return (
    <AbsoluteFill>
      <ObsidianBackdrop palette={palette} bgVideoUrl={beat.bg_video_url} bgImageUrl={beat.bg_image_url} />
      <div
        style={{
          position: "absolute",
          top: SAFE_ZONES.STAGE_TOP,
          bottom: 1920 - SAFE_ZONES.STAGE_BOTTOM,
          left: SAFE_ZONES.SIDE_PAD,
          right: SAFE_ZONES.SIDE_PAD,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          opacity: enter,
          transform: `perspective(1400px) translateY(${(1 - enter) * 28}px) rotateY(${rotY}deg) scale(${dolly})`,
        }}
      >
        <div
          style={{
            position: "relative",
            overflow: "hidden",
            backgroundColor: palette.glassFill,
            border: `1.5px solid ${palette.glassBorder}`,
            borderTop: `6px solid ${palette.accent}`,
            borderRadius: 30,
            padding: "52px 46px",
            boxShadow: `0 34px 96px rgba(0,0,0,0.72), 0 0 42px ${palette.accentSoft}`,
          }}
        >
          {/* Subtle Gliding Glass Light Reflection */}
          <div
            style={{
              position: "absolute",
              top: 0,
              bottom: 0,
              left: `${sheenX}%`,
              width: "35%",
              background: "linear-gradient(90deg, transparent 0%, rgba(255,255,255,0.06) 50%, transparent 100%)",
              transform: "skewX(-18deg)",
              pointerEvents: "none",
            }}
          />
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 34, paddingBottom: 22, borderBottom: "1px solid rgba(255,255,255,0.10)" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
              <div style={{ width: 12, height: 12, borderRadius: 99, backgroundColor: palette.accent, boxShadow: `0 0 14px ${palette.accent}` }} />
              <span style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: 26, letterSpacing: 2.5, color: palette.accent }}>{publisher}</span>
            </div>
            <span style={{ fontFamily: FONT_UI, fontWeight: 600, fontSize: 20, color: palette.inkMuted, letterSpacing: 1 }}>
              {eq.date_label || "VERIFIED REPORT"}
            </span>
          </div>
          <div style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: 48, lineHeight: 1.28, color: palette.inkPrimary, letterSpacing: -0.3 }}>
            “{renderHeadline()}”
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// TOP HOOK BANNER & BOTTOM KINETIC CAPTIONS
// ---------------------------------------------------------------------------
const HookBanner: React.FC<{ topText: string; accentText: string; palette: V3Palette }> = ({ topText, accentText, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 210, mass: 0.6 } });
  return (
    <div style={{ position: "absolute", top: SAFE_ZONES.HOOK_TOP_Y, left: SAFE_ZONES.SIDE_PAD, right: SAFE_ZONES.SIDE_PAD, display: "flex", flexDirection: "column", alignItems: "center", gap: 10, transform: `scale(${0.88 + 0.12 * pop}) translateY(${(1 - pop) * -18}px)`, opacity: pop, pointerEvents: "none" }}>
      <div style={{ fontFamily: FONT_DISPLAY, fontSize: 64, lineHeight: 1, letterSpacing: 1.8, color: "#FFFFFF", textTransform: "uppercase", textShadow: "0 6px 26px rgba(0,0,0,0.88)" }}>{topText}</div>
      <div style={{ backgroundColor: palette.accent, color: palette.inkBadge, fontFamily: FONT_DISPLAY, fontSize: 56, lineHeight: 1, letterSpacing: 1.5, padding: "10px 26px", borderRadius: 14, textTransform: "uppercase", boxShadow: `0 12px 34px ${palette.accentGlow}` }}>{accentText}</div>
    </div>
  );
};

const KineticCaptionBar: React.FC<{ captions: V3CaptionSegment[]; palette: V3Palette }> = ({ captions, palette }) => {
  const frame = useCurrentFrame();
  const active = captions.find((c) => frame >= c.start_frame && frame < c.end_frame);
  if (!active || !active.text) return null;
  const words = active.text.trim().split(/\s+/);
  const segDur = Math.max(1, active.end_frame - active.start_frame);
  const rel = Math.max(0, frame - active.start_frame);
  const activeWordIdx = Math.min(words.length - 1, Math.floor((rel / segDur) * words.length));

  return (
    <div style={{ position: "absolute", top: SAFE_ZONES.CAPTION_Y, left: 44, right: 44, display: "flex", justifyContent: "center", pointerEvents: "none" }}>
      <div style={{ display: "inline-flex", flexWrap: "wrap", justifyContent: "center", alignItems: "center", gap: "8px 14px", padding: "14px 28px", borderRadius: 20, backgroundColor: "rgba(5, 9, 18, 0.86)", border: "1px solid rgba(255,255,255,0.14)", boxShadow: "0 18px 46px rgba(0,0,0,0.75)" }}>
        {words.map((w, wi) => {
          const isCur = wi === activeWordIdx;
          return (
            <span key={wi} style={{ fontFamily: FONT_UI, fontWeight: 900, fontSize: 44, lineHeight: 1.15, textTransform: "uppercase", letterSpacing: 0.6, color: isCur ? palette.inkBadge : "#FFFFFF", backgroundColor: isCur ? palette.accent : "transparent", padding: isCur ? "2px 12px" : "2px 2px", borderRadius: isCur ? 10 : 0 }}>
              {w}
            </span>
          );
        })}
      </div>
    </div>
  );
};

export const DEFAULT_V3_SPEC: V3SceneSpec = {
  title: "V3 Studio Preview",
  domain: "tech_ai",
  hook_top: "NVIDIA'S $24M",
  hook_accent: "INDIA AI BET",
  accent_mood: "cyan_tech",
  fps: 30,
  total_frames: 240,
  beats: [{ beat_id: 1, role: "hook", caption_text: "Nvidia ne India ke L&T AI unit mein seedha $24M laga diye!", visual_need: "real_media", start_frame: 0, end_frame: 240, duration_frames: 240, lower_third_tag: "NVIDIA × L&T DEAL", source_credit: "REUTERS" }],
  captions: [{ text: "NVIDIA NE SEEDHA $24M", start_frame: 0, end_frame: 240 }],
};

export const V3StudioComposition: React.FC<{ spec?: V3SceneSpec }> = ({ spec }) => {
  const safeSpec = spec || DEFAULT_V3_SPEC;
  const palette = resolvePalette(safeSpec.accent_mood);
  const frame = useCurrentFrame();
  const total = Math.max(1, safeSpec.total_frames || 300);
  const progressPct = Math.min(100, (frame / total) * 100);
  const audioSrc = resolveMediaSrc(safeSpec.audio_url);

  return (
    <AbsoluteFill style={{ backgroundColor: palette.bgDeep, overflow: "hidden" }}>
      {audioSrc ? <Audio src={audioSrc} /> : null}
      {(safeSpec.beats || []).map((beat, idx) => {
        const start = Math.max(0, Math.round(beat.start_frame || 0));
        const dur = Math.max(15, Math.round(beat.duration_frames || (beat.end_frame - beat.start_frame) || 90));
        const isHook = idx === 0;
        return (
          <Sequence key={beat.beat_id || idx} from={start} durationInFrames={dur}>
            <BeatMotionFrame>
              {beat.visual_need === "data_graphic" ? (
                <DataGraphicStage beat={beat} palette={palette} />
              ) : beat.visual_need === "mechanism_diagram" ? (
                <MechanismStage beat={beat} palette={palette} />
              ) : beat.visual_need === "geo_map" ? (
                <GeoMapStage beat={beat} palette={palette} />
              ) : beat.visual_need === "hero_3d" ? (
                <Hero3DStage beat={beat} palette={palette} isHook={isHook} />
              ) : beat.visual_need === "editorial_quote" ? (
                <AbsoluteFill style={{ transform: "scale(1.03)" }}><EditorialQuoteStage beat={beat} palette={palette} /></AbsoluteFill>
              ) : (
                <RealMediaStage beat={beat} palette={palette} isHook={isHook} />
              )}
            </BeatMotionFrame>
            {isHook && <HookBanner topText={safeSpec.hook_top || "BREAKING SHIFT"} accentText={safeSpec.hook_accent || "INSIDE THE DEAL"} palette={palette} />}
          </Sequence>
        );
      })}
      <KineticCaptionBar captions={safeSpec.captions || []} palette={palette} />
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 6, backgroundColor: "rgba(255,255,255,0.08)" }}>
        <div style={{ width: `${progressPct}%`, height: "100%", backgroundColor: palette.accent }} />
      </div>
    </AbsoluteFill>
  );
};
