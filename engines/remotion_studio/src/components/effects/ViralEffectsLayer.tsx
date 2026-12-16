import React, { createContext, useContext } from "react";

export const CameraMotionContext = createContext<{ mediaTransform: string; mediaFilter: string }>({
  mediaTransform: "none",
  mediaFilter: "none",
});
export const useCameraMotion = () => useContext(CameraMotionContext);
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { ShotSpec } from "../../types";

interface ViralEffectsLayerProps {
  shot: ShotSpec;
  children: React.ReactNode;
}

const glassCard: React.CSSProperties = {
  background: "rgba(10, 15, 28, 0.78)",
  border: "1px solid rgba(255, 255, 255, 0.16)",
  borderRadius: 20,
  boxShadow: "0 18px 48px rgba(0, 0, 0, 0.48)",
  backdropFilter: "blur(14px)",
  WebkitBackdropFilter: "blur(14px)",
  color: "#F8FAFC",
  fontFamily: "Poppins, Inter, system-ui, sans-serif",
};

function cleanWords(text: string, maxWords = 5): string {
  const words = (text || "").replace(/\s+/g, " ").trim().split(" ").filter(Boolean);
  return words.slice(0, maxWords).join(" ") || "KEY FACT";
}

const GENERIC_HEADLINE_RE = /^(?:debate\s+question|final\s+takeaway|key\s+(?:insight|fact|detail|takeaway)|your\s+(?:take|verdict)|breaking\s+update|the\s+truth|watch\s+this)$/i;

function smartHeadline(shot: ShotSpec, maxWords = 5): string {
  const cands = [
    shot.headline,
    shot.props?.headline,
    shot.sub_headline,
    shot.props?.subHeadline,
    shot.props?.caption,
  ];
  for (const c of cands) {
    const t = (c || "").replace(/\s+/g, " ").trim();
    if (t.length >= 3 && !GENERIC_HEADLINE_RE.test(t)) {
      return cleanWords(t, maxWords);
    }
  }
  return cleanWords(shot.sub_headline || shot.headline || "INSIDE THE STORY", maxWords);
}

function extractNumber(text: string): { num: number; decimals: number; prefix: string; suffix: string; raw: string } {
  const cleaned = (text || "").replace(/\b(?:19|20)\d{2}\b/g, "");
  const m = cleaned.match(/([₹$€]?)\s*(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*(%|(?:[Mm][Mm]|[Cc][Mm]|[Kk][Mm]|[Mm][Ll]|[Kk][Gg]|°[CF]|[Dd]egrees?|[Cc]rore|[Cc]r|[Ll]akh|[Mm]illion|[Bb]illion|[Tt]rillion)(?![A-Za-z])|[KMBTxX](?![A-Za-z]))?/);
  if (!m) return { num: 0, decimals: 0, prefix: "", suffix: "", raw: "" };
  const prefix = m[1] || "";
  const numStr = m[2] || "0";
  const plainNum = numStr.replace(/,/g, "");
  const decimals = plainNum.includes(".") ? Math.min(2, plainNum.split(".")[1].length) : 0;
  const n = parseFloat(plainNum) || 0;
  const suffix = (m[3] || "").trim();
  const raw = `${prefix}${numStr}${suffix ? (suffix.length > 1 ? " " + suffix : suffix) : ""}`.trim();
  return { num: n, decimals, prefix, suffix, raw };
}

function buildItems(shot: ShotSpec): string[] {
  const parts = [shot.headline, shot.sub_headline]
    .filter(Boolean)
    .join(" • ")
    .split(/[,•|—–\-]+/)
    .map((s) => s.trim())
    .filter((s) => s.length > 3);
  const uniq: string[] = [];
  for (const p of parts) {
    if (!uniq.some((u) => u.toLowerCase() === p.toLowerCase())) uniq.push(cleanWords(p, 5));
    if (uniq.length >= 3) break;
  }
  return uniq.length > 0 ? uniq : [smartHeadline(shot, 5)];
}

// ===========================================================================
// ENGINE 1: CAMERA MOTION & TRANSITIONS (30 Effects)
// ===========================================================================
const CameraMotionWrapper: React.FC<{
  effectId: string;
  headline: string;
  accent: string;
  children: React.ReactNode;
}> = ({ effectId, headline, accent, children }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const prog = Math.min(1, frame / Math.max(1, durationInFrames));
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 150 } });

  let transform = "none";
  let filter = "none";
  let clipPath = "none";
  let overlay: React.ReactNode = null;

  switch (effectId) {
    case "sk_lean_in": {
      const s = interpolate(frame, [0, 8, 18], [1.0, 1.16, 1.11], { extrapolateRight: "clamp" });
      transform = `scale(${s.toFixed(4)})`;
      break;
    }
    case "sk_slow_push": {
      const s = interpolate(prog, [0, 1], [1.0, 1.13]);
      transform = `scale(${s.toFixed(4)})`;
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            background: "radial-gradient(circle at 50% 42%, transparent 45%, rgba(2,6,18,0.68) 100%)",
          }}
        />
      );
      break;
    }
    case "sk_rabbit_hole": {
      const rot = interpolate(frame, [0, 18], [-14, 0], { extrapolateRight: "clamp" });
      const s = interpolate(frame, [0, 18], [1.34, 1.0], { extrapolateRight: "clamp" });
      transform = `scale(${s.toFixed(4)}) rotate(${rot.toFixed(2)}deg)`;
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none", justifyContent: "center", alignItems: "center" }}>
          {[0.92, 0.78, 0.64].map((sc, idx) => (
            <div
              key={idx}
              style={{
                position: "absolute",
                width: `${sc * 92}%`,
                height: `${sc * 88}%`,
                border: `2px solid rgba(255,255,255,${(0.22 - idx * 0.05) * (1 - Math.min(1, frame / 28))})`,
                borderRadius: 24,
                transform: `rotate(${(frame * (idx + 1) * 0.7) % 360}deg)`,
              }}
            />
          ))}
        </AbsoluteFill>
      );
      break;
    }
    case "sk_orbit": {
      const ang = (frame / 18) * Math.PI * 0.6;
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          {[0, 1, 2].map((i) => {
            const a = ang + (i * Math.PI * 2) / 3;
            const x = 540 + Math.cos(a) * 320;
            const y = 330 + Math.sin(a) * 95;
            const sc = 0.8 + (Math.sin(a) + 1) * 0.16;
            const op = 0.55 + (Math.sin(a) + 1) * 0.22;
            return (
              <div
                key={i}
                style={{
                  ...glassCard,
                  position: "absolute",
                  left: x - 70,
                  top: y - 42,
                  width: 140,
                  height: 84,
                  transform: `scale(${sc.toFixed(3)})`,
                  opacity: op,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: 20,
                  fontWeight: 800,
                  borderColor: accent,
                }}
              >
                CLIP 0{i + 1}
              </div>
            );
          })}
        </AbsoluteFill>
      );
      break;
    }
    case "sk_locked_on": {
      const jx = Math.sin(frame * 0.22) * 8;
      const jy = Math.cos(frame * 0.18) * 6;
      const boxScale = interpolate(enter, [0, 1], [1.45, 1.0]);
      transform = `scale(1.06) translate(${(-jx * 0.4).toFixed(1)}px, ${(-jy * 0.4).toFixed(1)}px)`;
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none", justifyContent: "center", alignItems: "center" }}>
          <div
            style={{
              width: 520,
              height: 520,
              transform: `translate(${jx.toFixed(1)}px, ${(jy - 110).toFixed(1)}px) scale(${boxScale.toFixed(3)})`,
              position: "relative",
            }}
          >
            {[
              { top: 0, left: 0, borderTop: `5px solid ${accent}`, borderLeft: `5px solid ${accent}` },
              { top: 0, right: 0, borderTop: `5px solid ${accent}`, borderRight: `5px solid ${accent}` },
              { bottom: 0, left: 0, borderBottom: `5px solid ${accent}`, borderLeft: `5px solid ${accent}` },
              { bottom: 0, right: 0, borderBottom: `5px solid ${accent}`, borderRight: `5px solid ${accent}` },
            ].map((st, idx) => (
              <div key={idx} style={{ position: "absolute", width: 54, height: 54, ...st }} />
            ))}
            <div
              style={{
                position: "absolute",
                top: -42,
                left: 0,
                background: accent,
                color: "#020617",
                fontWeight: 900,
                fontSize: 20,
                padding: "4px 14px",
                borderRadius: 8,
                letterSpacing: 1.5,
              }}
            >
              {cleanWords(headline, 3).toUpperCase()}
            </div>
          </div>
        </AbsoluteFill>
      );
      break;
    }
    case "sk_pause_and_point": {
      const draw = interpolate(frame, [4, 22], [180, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          <svg width="1080" height="1920" style={{ position: "absolute", inset: 0 }}>
            <path
              d="M 220 340 Q 430 270 520 490"
              fill="none"
              stroke="#FACC15"
              strokeWidth="10"
              strokeLinecap="round"
              strokeDasharray="180"
              strokeDashoffset={draw}
            />
            <path
              d="M 488 468 L 524 495 L 542 452"
              fill="none"
              stroke="#FACC15"
              strokeWidth="10"
              strokeLinecap="round"
              strokeLinejoin="round"
              opacity={frame > 16 ? 1 : 0}
            />
          </svg>
          <div
            style={{
              position: "absolute",
              top: 255,
              left: 110,
              background: "#FACC15",
              color: "#090D16",
              fontWeight: 900,
              fontSize: 28,
              padding: "8px 20px",
              borderRadius: 12,
              transform: `rotate(-3deg) scale(${enter.toFixed(3)})`,
            }}
          >
            LOOK HERE → {cleanWords(headline, 3)}
          </div>
        </AbsoluteFill>
      );
      break;
    }
    case "sk_before_after_swipe": {
      const splitPct = interpolate(frame, [6, Math.max(24, durationInFrames - 8)], [18, 82], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          <div
            style={{
              position: "absolute",
              top: 0,
              bottom: 0,
              left: 0,
              width: `${splitPct}%`,
              backdropFilter: "grayscale(0.95) contrast(1.1)",
              WebkitBackdropFilter: "grayscale(0.95) contrast(1.1)",
              borderRight: `4px solid ${accent}`,
            }}
          />
          <div
            style={{
              position: "absolute",
              top: 150,
              left: 48,
              ...glassCard,
              padding: "8px 18px",
              fontSize: 22,
              fontWeight: 800,
            }}
          >
            BEFORE
          </div>
          <div
            style={{
              position: "absolute",
              top: 150,
              right: 48,
              ...glassCard,
              padding: "8px 18px",
              fontSize: 22,
              fontWeight: 800,
              borderColor: accent,
              color: accent,
            }}
          >
            AFTER
          </div>
        </AbsoluteFill>
      );
      break;
    }
    case "tr_magnifying_loupe": {
      const lx = interpolate(prog, [0, 1], [340, 740]);
      const ly = 520 + Math.sin(prog * Math.PI * 2) * 80;
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          <div
            style={{
              position: "absolute",
              left: lx - 135,
              top: ly - 135,
              width: 270,
              height: 270,
              borderRadius: "50%",
              border: `6px solid ${accent}`,
              boxShadow: "0 0 0 10px rgba(0,0,0,0.35), inset 0 0 36px rgba(255,255,255,0.22)",
              background: "radial-gradient(circle at 30% 30%, rgba(255,255,255,0.16), transparent 65%)",
            }}
          />
        </AbsoluteFill>
      );
      break;
    }
    case "tr_paper_rip_transition": {
      const x = interpolate(frame, [0, 12], [-10, 110], { extrapolateRight: "clamp" });
      if (frame < 14) {
        overlay = (
          <AbsoluteFill style={{ pointerEvents: "none" }}>
            <div
              style={{
                position: "absolute",
                top: 0,
                bottom: 0,
                left: `${x}%`,
                width: 90,
                background: "linear-gradient(90deg, rgba(245,240,225,0.95), rgba(220,210,190,0.4), transparent)",
                transform: "skewX(-6deg)",
              }}
            />
          </AbsoluteFill>
        );
      }
      break;
    }
    case "tr_map_flight_arc": {
      const dash = interpolate(frame, [0, 28], [420, 0], { extrapolateRight: "clamp" });
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          <svg width="1080" height="1920">
            <path
              d="M 190 540 Q 540 240 890 480"
              fill="none"
              stroke="#38BDF8"
              strokeWidth="6"
              strokeDasharray="14 10"
              strokeDashoffset={dash}
            />
            <circle cx="190" cy="540" r="12" fill="#F97316" />
            <circle cx="890" cy="480" r="12" fill="#22C55E" />
          </svg>
        </AbsoluteFill>
      );
      break;
    }
    case "tr_map_border_pulse": {
      const op = 0.35 + Math.abs(Math.sin(frame * 0.2)) * 0.55;
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            border: `6px solid rgba(56,189,248,${op.toFixed(2)})`,
            margin: 26,
            borderRadius: 24,
          }}
        />
      );
      break;
    }
    case "tr_map_satellite_zoom": {
      const s = interpolate(frame, [0, 16], [1.38, 1.0], { extrapolateRight: "clamp" });
      transform = `scale(${s.toFixed(4)})`;
      break;
    }
    case "tr_whip_pan_blur": {
      const tx = interpolate(frame, [0, 8], [260, 0], { extrapolateRight: "clamp" });
      const b = interpolate(frame, [0, 7], [8, 0], { extrapolateRight: "clamp" });
      transform = `translateX(${tx.toFixed(1)}px) scale(1.06)`;
      if (b > 0.2) filter = `blur(${b.toFixed(1)}px)`;
      break;
    }
    case "tr_crash_zoom_impact": {
      const s = interpolate(frame, [0, 7], [1.32, 1.0], { extrapolateRight: "clamp" });
      transform = `scale(${s.toFixed(4)})`;
      break;
    }
    case "tr_dolly_zoom_vertigo": {
      const s = interpolate(prog, [0, 1], [1.02, 1.18]);
      const r = interpolate(prog, [0, 1], [0, 1.8]);
      transform = `scale(${s.toFixed(4)}) rotate(${r.toFixed(2)}deg)`;
      break;
    }
    case "tr_dutch_tilt_tension": {
      transform = "rotate(-3.5deg) scale(1.11)";
      break;
    }
    case "tr_handheld_micro_shake": {
      const x = Math.sin(frame * 0.31) * 7 + Math.cos(frame * 0.17) * 4;
      const y = Math.cos(frame * 0.27) * 6;
      transform = `scale(1.05) translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
      break;
    }
    case "tr_3d_parallax_depth": {
      const ry = interpolate(prog, [0, 1], [-4, 4]);
      transform = `perspective(1200px) rotateY(${ry.toFixed(2)}deg) scale(1.08)`;
      break;
    }
    case "tr_film_burn_flash": {
      const op = interpolate(frame, [0, 5, 14], [0.75, 0.55, 0], { extrapolateRight: "clamp" });
      if (op > 0.01) {
        overlay = (
          <AbsoluteFill
            style={{
              pointerEvents: "none",
              background: "radial-gradient(circle at 75% 30%, rgba(251,146,60,0.95), rgba(239,68,68,0.65), transparent 72%)",
              opacity: op,
              mixBlendMode: "screen",
            }}
          />
        );
      }
      break;
    }
    case "tr_light_leak_wipe": {
      const x = interpolate(frame, [0, 18], [-40, 120], { extrapolateRight: "clamp" });
      const op = interpolate(frame, [0, 8, 18], [0, 0.72, 0], { extrapolateRight: "clamp" });
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            background: `linear-gradient(115deg, transparent ${x - 20}%, rgba(253,224,71,0.75) ${x}%, rgba(249,115,22,0.5) ${x + 12}%, transparent ${x + 28}%)`,
            opacity: op,
            mixBlendMode: "screen",
          }}
        />
      );
      break;
    }
    case "tr_iris_circle_reveal": {
      const r = interpolate(frame, [0, 14], [12, 115], { extrapolateRight: "clamp" });
      clipPath = `circle(${r.toFixed(1)}% at 50% 45%)`;
      break;
    }
    case "tr_diagonal_slice_wipe": {
      const p = interpolate(frame, [0, 12], [0, 140], { extrapolateRight: "clamp" });
      clipPath = `polygon(0 0, ${p}% 0, ${Math.max(0, p - 35)}% 100%, 0 100%)`;
      break;
    }
    case "tr_shutter_blink_cut": {
      const op = frame < 3 ? 0.85 : frame < 6 ? 0.3 : 0;
      if (op > 0) {
        overlay = (
          <AbsoluteFill style={{ pointerEvents: "none", background: frame < 3 ? "#000" : "#FFF", opacity: op }} />
        );
      }
      break;
    }
    case "tr_spin_whirl_transition": {
      const rot = interpolate(enter, [0, 1], [-12, 0]);
      const s = interpolate(enter, [0, 1], [1.22, 1.0]);
      transform = `scale(${s.toFixed(4)}) rotate(${rot.toFixed(2)}deg)`;
      break;
    }
    case "tr_grid_mosaic_zoom": {
      const s = interpolate(frame, [0, 14], [1.18, 1.0], { extrapolateRight: "clamp" });
      const op = interpolate(frame, [0, 16], [0.55, 0], { extrapolateRight: "clamp" });
      transform = `scale(${s.toFixed(4)})`;
      if (op > 0.02) {
        overlay = (
          <AbsoluteFill
            style={{
              pointerEvents: "none",
              opacity: op,
              backgroundImage:
                "linear-gradient(to right, rgba(255,255,255,0.4) 2px, transparent 2px), linear-gradient(to bottom, rgba(255,255,255,0.4) 2px, transparent 2px)",
              backgroundSize: "360px 640px",
            }}
          />
        );
      }
      break;
    }
    case "tr_freeze_frame_cutout": {
      const s = interpolate(enter, [0, 1], [0.94, 1.0]);
      transform = `scale(${s.toFixed(4)})`;
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            border: "10px solid rgba(255,255,255,0.92)",
            margin: 34,
            borderRadius: 28,
            boxShadow: "0 0 40px rgba(255,255,255,0.22)",
          }}
        />
      );
      break;
    }
    case "tr_speed_ramp_pulse": {
      const pulse = 1 + Math.exp(-frame / 6) * 0.18;
      transform = `scale(${pulse.toFixed(4)})`;
      break;
    }
    case "tr_card_flip_3d_y": {
      const ry = interpolate(enter, [0, 1], [65, 0]);
      transform = `perspective(1200px) rotateY(${ry.toFixed(2)}deg)`;
      break;
    }
    case "tr_cube_rotate_3d": {
      const rx = interpolate(enter, [0, 1], [-32, 0]);
      transform = `perspective(1200px) rotateX(${rx.toFixed(2)}deg)`;
      break;
    }
    case "tr_page_curl_turn": {
      const x = interpolate(frame, [0, 14], [100, -20], { extrapolateRight: "clamp" });
      if (frame < 16) {
        overlay = (
          <AbsoluteFill
            style={{
              pointerEvents: "none",
              background: `linear-gradient(125deg, transparent ${x}%, rgba(0,0,0,0.55) ${x + 8}%, rgba(255,255,255,0.3) ${x + 14}%, transparent ${x + 22}%)`,
            }}
          />
        );
      }
      break;
    }
    default:
      break;
  }

  return (
    <CameraMotionContext.Provider value={{ mediaTransform: transform, mediaFilter: filter }}>
      <AbsoluteFill style={{ overflow: "hidden" }}>
        <AbsoluteFill style={{ clipPath }}>
          {children}
        </AbsoluteFill>
        {overlay}
      </AbsoluteFill>
    </CameraMotionContext.Provider>
  );
};

// ===========================================================================
// ENGINE 2: COLOR GRADES, VFX & AUDIO (25 Effects)
// ===========================================================================
const GradeAndVfxWrapper: React.FC<{
  effectId: string;
  headline: string;
  accent: string;
  children: React.ReactNode;
}> = ({ effectId, headline, accent, children }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const prog = Math.min(1, frame / Math.max(1, durationInFrames));

  let filter = "none";
  let overlay: React.ReactNode = null;

  switch (effectId) {
    case "sk_uninstall_glitch": {
      const pct = Math.min(99, Math.round(prog * 100));
      const jitter = frame % 7 === 0 ? 5 : 0;
      filter = jitter ? "hue-rotate(25deg) contrast(1.2)" : "contrast(1.08)";
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          <div
            style={{
              ...glassCard,
              position: "absolute",
              top: 150,
              left: 140 + jitter,
              right: 140 - jitter,
              padding: "22px 28px",
              borderColor: "#EF4444",
            }}
          >
            <div style={{ fontSize: 22, fontWeight: 800, color: "#FCA5A5", letterSpacing: 1 }}>
              UNINSTALLING: {cleanWords(headline, 3).toUpperCase()}... {pct}%
            </div>
            <div style={{ marginTop: 12, height: 14, background: "rgba(255,255,255,0.14)", borderRadius: 8, overflow: "hidden" }}>
              <div style={{ width: `${pct}%`, height: "100%", background: "linear-gradient(90deg,#EF4444,#F97316)" }} />
            </div>
          </div>
        </AbsoluteFill>
      );
      break;
    }
    case "sk_moody_grade":
      filter = "contrast(1.12) saturate(0.86) brightness(0.92)";
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            background: "radial-gradient(circle at 50% 40%, rgba(13,148,136,0.14), rgba(2,6,23,0.52))",
          }}
        />
      );
      break;
    case "sk_dot_reveal": {
      const op = interpolate(frame, [0, 18], [0.85, 0], { extrapolateRight: "clamp" });
      if (op > 0.02) {
        overlay = (
          <AbsoluteFill
            style={{
              pointerEvents: "none",
              opacity: op,
              backgroundImage: `radial-gradient(${accent} 3px, transparent 3px)`,
              backgroundSize: "24px 24px",
              backgroundColor: "rgba(2,6,23,0.55)",
            }}
          />
        );
      }
      break;
    }
    case "sk_wave_trim":
    case "tr_audio_waveform_visualizer": {
      const isTrim = effectId === "sk_wave_trim";
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          <div
            style={{
              ...glassCard,
              position: "absolute",
              top: 140,
              left: 90,
              right: 90,
              padding: "16px 22px",
              display: "flex",
              alignItems: "center",
              gap: 8,
              justifyContent: "center",
            }}
          >
            {Array.from({ length: 24 }).map((_, i) => {
              const silent = isTrim && (i % 7 === 0 || i % 7 === 1);
              const h = silent ? 10 : 18 + Math.abs(Math.sin(frame * 0.35 + i * 0.6)) * 46;
              return (
                <div
                  key={i}
                  style={{
                    width: 14,
                    height: h,
                    borderRadius: 6,
                    background: silent ? "rgba(239,68,68,0.45)" : accent,
                    opacity: silent ? Math.max(0.15, 1 - prog * 1.4) : 0.95,
                  }}
                />
              );
            })}
          </div>
        </AbsoluteFill>
      );
      break;
    }
    case "tr_archival_microfiche":
      filter = "sepia(0.28) contrast(1.12)";
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none", border: "3px solid rgba(56,189,248,0.45)", margin: 28 }}>
          <div style={{ position: "absolute", top: 20, left: 26, fontFamily: "monospace", color: "#7DD3FC", fontSize: 22 }}>
            ARCHIVE ROLL #048 // FRAME {String(frame).padStart(4, "0")}
          </div>
        </AbsoluteFill>
      );
      break;
    case "tr_map_radar_sweep": {
      const rot = (frame * 5) % 360;
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none", justifyContent: "center", alignItems: "center" }}>
          <div
            style={{
              width: 720,
              height: 720,
              borderRadius: "50%",
              border: "2px solid rgba(34,197,94,0.38)",
              background: `conic-gradient(from ${rot}deg, rgba(34,197,94,0.28), transparent 65deg)`,
            }}
          />
        </AbsoluteFill>
      );
      break;
    }
    case "tr_witness_blurred_card":
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          <div
            style={{
              ...glassCard,
              position: "absolute",
              top: 145,
              left: 110,
              padding: "14px 24px",
              display: "flex",
              alignItems: "center",
              gap: 14,
            }}
          >
            <div style={{ width: 14, height: 14, borderRadius: "50%", background: "#EF4444" }} />
            <span style={{ fontSize: 22, fontWeight: 800, letterSpacing: 1 }}>INSIDER REPORT</span>
          </div>
        </AbsoluteFill>
      );
      break;
    case "tr_vhs_90s_tracking":
      filter = "contrast(1.1) saturate(1.15)";
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            backgroundImage: "repeating-linear-gradient(0deg, rgba(0,0,0,0.16) 0px, rgba(0,0,0,0.16) 2px, transparent 2px, transparent 5px)",
          }}
        >
          <div style={{ position: "absolute", top: 115, left: 64, fontFamily: "monospace", fontSize: 28, fontWeight: 900, color: "#EF4444" }}>
            {frame % 20 < 12 ? "● REC" : "  REC"}
          </div>
          <div style={{ position: "absolute", top: 115, right: 64, fontFamily: "monospace", fontSize: 26, color: "#E2E8F0" }}>
            PLAY ▸ SP
          </div>
        </AbsoluteFill>
      );
      break;
    case "tr_crt_scanlines_glow":
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            backgroundImage: "repeating-linear-gradient(0deg, rgba(56,189,248,0.08) 0px, rgba(0,0,0,0.22) 2px, transparent 4px)",
            boxShadow: "inset 0 0 110px rgba(0,0,0,0.65)",
          }}
        />
      );
      break;
    case "tr_rgb_chromatic_split":
      filter = frame % 12 < 3 ? "contrast(1.2) saturate(1.35)" : "contrast(1.06)";
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            boxShadow: "inset 6px 0 0 rgba(34,211,238,0.28), inset -6px 0 0 rgba(244,63,94,0.28)",
          }}
        />
      );
      break;
    case "tr_halftone_comic_dots":
      filter = "contrast(1.16) saturate(1.18)";
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            backgroundImage: "radial-gradient(rgba(0,0,0,0.24) 1.5px, transparent 1.5px)",
            backgroundSize: "10px 10px",
          }}
        />
      );
      break;
    case "tr_film_grain_35mm":
      filter = "contrast(1.08) saturate(0.95)";
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 68, background: "#03050B" }} />
          <div style={{ position: "absolute", bottom: 0, left: 0, right: 0, height: 68, background: "#03050B" }} />
        </AbsoluteFill>
      );
      break;
    case "tr_halation_red_bloom":
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            background: "radial-gradient(circle at 50% 35%, rgba(239,68,68,0.18), transparent 68%)",
            mixBlendMode: "screen",
          }}
        />
      );
      break;
    case "tr_duotone_cyberpunk":
      filter = "contrast(1.15) saturate(1.25)";
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            background: "linear-gradient(135deg, rgba(6,182,212,0.24), rgba(217,70,239,0.22))",
            mixBlendMode: "color",
          }}
        />
      );
      break;
    case "tr_teal_orange_cinema":
      filter = "contrast(1.12) saturate(1.12)";
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            background: "linear-gradient(180deg, rgba(14,116,144,0.16), rgba(234,88,12,0.14))",
            mixBlendMode: "overlay",
          }}
        />
      );
      break;
    case "tr_noir_high_contrast_bw":
      filter = "grayscale(1) contrast(1.28) brightness(0.95)";
      break;
    case "tr_sepia_archive_grade":
      filter = "sepia(0.58) contrast(1.08)";
      break;
    case "tr_matrix_code_rain":
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none", overflow: "hidden", opacity: 0.24 }}>
          {Array.from({ length: 12 }).map((_, i) => (
            <div
              key={i}
              style={{
                position: "absolute",
                left: i * 92 + 12,
                top: ((frame * (7 + (i % 4) * 3) + i * 190) % 1920) - 300,
                fontFamily: "monospace",
                fontSize: 22,
                color: "#22C55E",
                lineHeight: 1.3,
              }}
            >
              {"01A9F4C2E7".split("").map((ch, idx) => (
                <div key={idx}>{ch}</div>
              ))}
            </div>
          ))}
        </AbsoluteFill>
      );
      break;
    case "tr_pixelate_censor_bar": {
      const w = interpolate(frame, [6, 22], [520, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      if (w > 4) {
        overlay = (
          <AbsoluteFill style={{ pointerEvents: "none", alignItems: "center" }}>
            <div
              style={{
                marginTop: 220,
                width: w,
                height: 64,
                background: "repeating-linear-gradient(90deg, #111827 0 16px, #374151 16px 32px)",
                border: "2px solid rgba(255,255,255,0.25)",
              }}
            />
          </AbsoluteFill>
        );
      }
      break;
    }
    case "tr_night_vision_green":
      filter = "grayscale(1) sepia(1) hue-rotate(70deg) saturate(2.2) contrast(1.15)";
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          <div style={{ position: "absolute", top: 115, left: 60, fontFamily: "monospace", fontSize: 22, color: "#4ADE80", fontWeight: 700 }}>
            NVG-OPTICS // ACTIVE
          </div>
        </AbsoluteFill>
      );
      break;
    case "tr_thermal_infrared_cam":
      filter = "contrast(1.3) saturate(2.1) hue-rotate(190deg)";
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          <div style={{ position: "absolute", top: 115, right: 60, fontFamily: "monospace", fontSize: 22, color: "#FB923C", fontWeight: 800 }}>
            FLIR THERMAL 38.4°C
          </div>
        </AbsoluteFill>
      );
      break;
    case "tr_anamorphic_lens_flare": {
      const x = interpolate(prog, [0, 1], [-20, 110]);
      overlay = (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          <div
            style={{
              position: "absolute",
              top: 260,
              left: `${x - 45}%`,
              width: "90%",
              height: 16,
              background: "linear-gradient(90deg, transparent, rgba(56,189,248,0.85), #FFFFFF, rgba(56,189,248,0.85), transparent)",
              filter: "blur(6px)",
              mixBlendMode: "screen",
            }}
          />
        </AbsoluteFill>
      );
      break;
    }
    case "tr_vignette_heartbeat": {
      const p = 0.35 + Math.abs(Math.sin(frame * 0.28)) * 0.35;
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            background: `radial-gradient(circle, transparent 48%, rgba(0,0,0,${p.toFixed(2)}) 100%)`,
          }}
        />
      );
      break;
    }
    case "tr_paper_wrinkle_overlay":
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            opacity: 0.14,
            backgroundImage: "repeating-linear-gradient(45deg, rgba(255,255,255,0.2) 0 1px, transparent 1px 14px)",
          }}
        />
      );
      break;
    case "tr_glass_prism_refraction":
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            margin: 22,
            borderRadius: 30,
            border: "2px solid rgba(255,255,255,0.28)",
            boxShadow: "inset 0 0 36px rgba(56,189,248,0.22), inset 0 0 60px rgba(244,114,182,0.16)",
          }}
        />
      );
      break;
    default:
      break;
  }

  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ filter }}>{children}</AbsoluteFill>
      {overlay}
    </AbsoluteFill>
  );
};

// ===========================================================================
// ENGINE 3: SOCIAL & CREATOR UI OVERLAYS (17 Effects)
// ===========================================================================
const SocialOverlay: React.FC<{ effectId: string; shot: ShotSpec; accent: string }> = ({
  effectId,
  shot,
  accent,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 150 } });
  const text = smartHeadline(shot, 6);
  const typedLen = Math.min(text.length, Math.floor(frame * 1.4));
  const typed = text.slice(0, typedLen);

  switch (effectId) {
    case "sk_comment_box":
      return (
        <div
          style={{
            ...glassCard,
            position: "absolute",
            top: 135,
            left: 85,
            right: 85,
            padding: "18px 24px",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            transform: `translateY(${(1 - pop) * -40}px) scale(${0.92 + pop * 0.08})`,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            <div style={{ width: 42, height: 42, borderRadius: "50%", background: "linear-gradient(45deg,#F97316,#EC4899)" }} />
            <div style={{ fontSize: 24, fontWeight: 600 }}>{typed || "..."}</div>
          </div>
          <div style={{ background: "#3B82F6", padding: "8px 18px", borderRadius: 999, fontWeight: 800, fontSize: 20 }}>
            Post
          </div>
        </div>
      );
    case "sk_profile_wall": {
      const count = 100 + Math.min(980, frame * 18);
      return (
        <div style={{ ...glassCard, position: "absolute", top: 125, right: 60, padding: "16px 24px", transform: `scale(${pop})` }}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 28px)", gap: 6, marginBottom: 10 }}>
            {Array.from({ length: 9 }).map((_, i) => (
              <div key={i} style={{ width: 28, height: 28, borderRadius: 6, background: i === 4 ? accent : "rgba(255,255,255,0.2)" }} />
            ))}
          </div>
          <div style={{ fontSize: 26, fontWeight: 900, color: accent }}>{count.toLocaleString()}K+</div>
        </div>
      );
    }
    case "sk_lineup":
      return (
        <div style={{ position: "absolute", top: 125, left: 0, right: 0, display: "flex", justifyContent: "center", gap: 16 }}>
          {[1, 2, 3, 4, 5].map((n, i) => {
            const p = spring({ frame: Math.max(0, frame - i * 3), fps, config: { damping: 14 } });
            const arcY = Math.abs(i - 2) * 18;
            return (
              <div
                key={n}
                style={{
                  ...glassCard,
                  width: 82,
                  height: 82,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: 32,
                  fontWeight: 900,
                  borderColor: i === 2 ? accent : "rgba(255,255,255,0.2)",
                  transform: `translateY(${arcY + (1 - p) * 30}px) scale(${p})`,
                }}
              >
                #{n}
              </div>
            );
          })}
        </div>
      );
    case "tr_ios_notification_stack":
      return (
        <div style={{ position: "absolute", top: 115, left: 75, right: 75, display: "flex", flexDirection: "column", gap: 12 }}>
          {[text, cleanWords(shot.sub_headline || "Verified Alert • Just Now", 6)].map((line, i) => {
            const p = spring({ frame: Math.max(0, frame - i * 7), fps, config: { damping: 15 } });
            return (
              <div
                key={i}
                style={{
                  ...glassCard,
                  padding: "16px 22px",
                  transform: `translateY(${(1 - p) * -50}px)`,
                  opacity: p,
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <div>
                  <div style={{ fontSize: 16, fontWeight: 700, color: accent }}>BREAKING ALERT</div>
                  <div style={{ fontSize: 23, fontWeight: 700 }}>{line}</div>
                </div>
                <div style={{ fontSize: 16, opacity: 0.65 }}>now</div>
              </div>
            );
          })}
        </div>
      );
    case "tr_imessage_bubble_chat":
      return (
        <div style={{ position: "absolute", top: 130, left: 75, right: 75, display: "flex", flexDirection: "column", gap: 12 }}>
          <div style={{ alignSelf: "flex-start", background: "#1E293B", color: "#FFF", padding: "14px 22px", borderRadius: "22px 22px 22px 6px", fontSize: 23, fontWeight: 600, transform: `scale(${pop})` }}>
            {cleanWords(shot.headline, 5)}
          </div>
          <div style={{ alignSelf: "flex-end", background: "#2563EB", color: "#FFF", padding: "14px 22px", borderRadius: "22px 22px 6px 22px", fontSize: 23, fontWeight: 700, opacity: frame > 10 ? 1 : 0 }}>
            {cleanWords(shot.sub_headline || "100% Confirmed", 5)}
          </div>
        </div>
      );
    case "tr_google_search_bar_type":
      return (
        <div style={{ ...glassCard, position: "absolute", top: 135, left: 85, right: 85, padding: "18px 28px", borderRadius: 999, display: "flex", alignItems: "center", gap: 16, transform: `scale(${pop})` }}>
          <span style={{ fontSize: 26 }}>🔍</span>
          <span style={{ fontSize: 25, fontWeight: 700 }}>{typed}</span>
          <span style={{ width: 3, height: 28, background: accent, opacity: frame % 16 < 8 ? 1 : 0 }} />
        </div>
      );
    case "tr_tweet_x_post_pop":
    case "tr_reddit_thread_card": {
      const isReddit = effectId === "tr_reddit_thread_card";
      return (
        <div style={{ ...glassCard, position: "absolute", top: 125, left: 85, right: 85, padding: "20px 26px", transform: `scale(${pop})`, borderColor: isReddit ? "#F97316" : "rgba(56,189,248,0.5)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 18, opacity: 0.8, marginBottom: 8 }}>
            <span style={{ fontWeight: 800, color: isReddit ? "#FB923C" : "#38BDF8" }}>{isReddit ? "r/TrendingFacts" : "@VerifiedDesk ✓"}</span>
            <span>{isReddit ? "▲ 14.2k" : "♥ 28.4K"}</span>
          </div>
          <div style={{ fontSize: 24, fontWeight: 700, lineHeight: 1.28 }}>{text}</div>
        </div>
      );
    }
    case "tr_youtube_sub_bell_bar": {
      const clicked = frame > 18;
      return (
        <div style={{ ...glassCard, position: "absolute", top: 135, left: "50%", transform: `translateX(-50%) scale(${pop})`, padding: "14px 28px", borderRadius: 999, display: "flex", alignItems: "center", gap: 18 }}>
          <div style={{ background: clicked ? "#22C55E" : "#EF4444", color: "#FFF", padding: "8px 22px", borderRadius: 999, fontWeight: 900, fontSize: 22 }}>
            {clicked ? "✓ SUBSCRIBED" : "SUBSCRIBE"}
          </div>
          <span style={{ fontSize: 28, transform: clicked ? `rotate(${Math.sin(frame * 0.9) * 16}deg)` : "none" }}>🔔</span>
        </div>
      );
    }
    case "tr_spotify_audio_card":
      return (
        <div style={{ ...glassCard, position: "absolute", top: 135, left: 95, right: 95, padding: "16px 24px", transform: `scale(${pop})` }}>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 22, fontWeight: 800 }}>
            <span>♫ {cleanWords(text, 4)}</span>
            <span style={{ color: "#22C55E" }}>LIVE</span>
          </div>
          <div style={{ marginTop: 10, height: 6, background: "rgba(255,255,255,0.2)", borderRadius: 4 }}>
            <div style={{ width: `${Math.min(100, frame * 2)}%`, height: "100%", background: "#22C55E", borderRadius: 4 }} />
          </div>
        </div>
      );
    case "tr_floating_emoji_burst":
      return (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          {["🔥", "⚡", "📈", "🎯"].map((em, i) => (
            <div
              key={i}
              style={{
                position: "absolute",
                left: 160 + i * 220,
                top: 340 - frame * (2.6 + i * 0.4),
                fontSize: 54,
                opacity: interpolate(frame, [0, 8, 42], [0, 1, 0], { extrapolateRight: "clamp" }),
              }}
            >
              {em}
            </div>
          ))}
        </AbsoluteFill>
      );
    case "tr_dm_inbox_flood":
      return (
        <div style={{ ...glassCard, position: "absolute", top: 130, right: 65, padding: "14px 24px", borderColor: "#22C55E", transform: `scale(${pop})` }}>
          <span style={{ fontSize: 24, fontWeight: 900, color: "#4ADE80" }}>+{Math.min(99, 12 + frame * 2)} NEW MESSAGES</span>
        </div>
      );
    case "tr_live_stream_chat_scroll":
      return (
        <div style={{ position: "absolute", top: 140, left: 55, display: "flex", flexDirection: "column", gap: 8, opacity: 0.9 }}>
          {["LIVE: " + cleanWords(text, 3), "Viewer: Unreal stat!", "Chat: Wait for the twist 🔥"].map((m, i) => (
            <div key={i} style={{ background: "rgba(0,0,0,0.62)", color: "#FFF", padding: "8px 16px", borderRadius: 12, fontSize: 20, fontWeight: 600, opacity: frame > i * 6 ? 1 : 0 }}>
              {m}
            </div>
          ))}
        </div>
      );
    case "tr_verified_badge_stamp":
      return (
        <div style={{ ...glassCard, position: "absolute", top: 130, right: 65, padding: "12px 24px", borderRadius: 999, borderColor: "#38BDF8", transform: `scale(${pop})`, display: "flex", alignItems: "center", gap: 10 }}>
          <span style={{ background: "#38BDF8", color: "#020617", borderRadius: "50%", width: 32, height: 32, display: "inline-flex", alignItems: "center", justifyContent: "center", fontWeight: 900 }}>✓</span>
          <span style={{ fontSize: 22, fontWeight: 800 }}>VERIFIED FACT</span>
        </div>
      );
    default:
      return null;
  }
};

// ===========================================================================
// ENGINE 4: KINETIC TYPOGRAPHY & HEADLINES (32 Effects)
// ===========================================================================
const KineticTypeOverlay: React.FC<{ effectId: string; shot: ShotSpec; accent: string }> = ({
  effectId,
  shot,
  accent,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 13, stiffness: 165 } });
  const title = smartHeadline(shot, 4).toUpperCase();
  const sub = cleanWords(shot.sub_headline || "VERIFIED REPORT", 5);

  switch (effectId) {
    case "sk_reject_stamp":
    case "tr_stamp_approved_green": {
      const isApprove = effectId === "tr_stamp_approved_green";
      const col = isApprove ? "#22C55E" : "#EF4444";
      const sc = interpolate(pop, [0, 1], [2.4, 1.0]);
      return (
        <div
          style={{
            position: "absolute",
            top: 175,
            left: "50%",
            transform: `translateX(-50%) rotate(-8deg) scale(${sc.toFixed(3)})`,
            border: `8px solid ${col}`,
            color: col,
            padding: "12px 38px",
            borderRadius: 16,
            fontSize: 54,
            fontWeight: 900,
            letterSpacing: 6,
            background: "rgba(2,6,23,0.55)",
            textShadow: `0 0 24px ${col}`,
          }}
        >
          {isApprove ? "APPROVED ✓" : "REJECTED ✕"}
        </div>
      );
    }
    case "sk_led_sign":
    case "tr_neon_flicker_sign": {
      const flick = frame < 10 && frame % 3 === 0 ? 0.35 : 1;
      const shown = effectId === "sk_led_sign" ? title.slice(0, Math.max(1, Math.floor(frame * 1.2))) : title;
      return (
        <div
          style={{
            position: "absolute",
            top: 135,
            left: 70,
            right: 70,
            textAlign: "center",
            padding: "16px 24px",
            background: "rgba(2, 6, 23, 0.82)",
            border: `2px solid ${accent}`,
            borderRadius: 18,
            color: accent,
            fontFamily: "monospace",
            fontSize: 42,
            fontWeight: 900,
            letterSpacing: 4,
            opacity: flick,
            textShadow: `0 0 22px ${accent}`,
          }}
        >
          {shown}
        </div>
      );
    }
    case "sk_backdrop_word":
    case "sk_states_cities_big_words":
    case "tr_3d_extruded_title":
    case "tr_kinetic_echo_trail":
    case "tr_word_slam_shake": {
      const slam = effectId === "tr_word_slam_shake" ? interpolate(pop, [0, 1], [2.1, 1.0]) : 0.92 + pop * 0.08;
      const shake = effectId === "tr_word_slam_shake" && frame < 10 ? Math.sin(frame * 2.5) * 10 : 0;
      return (
        <div
          style={{
            position: "absolute",
            top: 120,
            left: 50,
            right: 50,
            textAlign: "center",
            fontSize: 64,
            fontWeight: 900,
            letterSpacing: 3,
            color: "#FFFFFF",
            transform: `translateX(${shake}px) scale(${slam.toFixed(3)})`,
            textShadow:
              effectId === "tr_3d_extruded_title"
                ? `4px 4px 0 ${accent}, 8px 8px 0 rgba(0,0,0,0.85)`
                : "0 10px 30px rgba(0,0,0,0.85)",
          }}
        >
          {title}
        </div>
      );
    }
    case "sk_red_collage":
      return (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          <div style={{ position: "absolute", top: 125, left: 60, right: 60, background: "#DC2626", color: "#FFF", padding: "14px 26px", fontSize: 44, fontWeight: 900, letterSpacing: 2, transform: `rotate(-1.5deg) scale(${pop})` }}>
            {title}
          </div>
        </AbsoluteFill>
      );
    case "sk_cover_star":
      return (
        <div style={{ position: "absolute", top: 96, left: 60, right: 60, textAlign: "center", transform: `scale(${pop})` }}>
          <div style={{ fontSize: 74, fontWeight: 900, letterSpacing: 14, color: "#F8FAFC", borderBottom: "4px solid #FACC15", paddingBottom: 4 }}>
            EMPIRE
          </div>
          <div style={{ marginTop: 6, fontSize: 20, fontWeight: 700, color: "#FACC15", letterSpacing: 4 }}>
            SPECIAL EDITION • {title}
          </div>
        </div>
      );
    case "sk_pastel_word":
      return (
        <div style={{ position: "absolute", top: 130, left: 80, right: 80, textAlign: "center", background: "rgba(221,214,254,0.92)", color: "#3B0764", padding: "16px 26px", borderRadius: 20, fontSize: 38, fontWeight: 900, transform: `scale(${pop})` }}>
          {title}
        </div>
      );
    case "sk_split_headline":
    case "sk_headline_box":
    case "tr_split_color_contrast":
      return (
        <div style={{ position: "absolute", top: 125, left: 75, right: 75, transform: `translateY(${(1 - pop) * -45}px)` }}>
          <div style={{ background: "#0F172A", color: "#F8FAFC", padding: "14px 24px", fontSize: 30, fontWeight: 800, borderRadius: "16px 16px 0 0" }}>
            {title}
          </div>
          <div style={{ background: "#FFFFFF", color: "#0F172A", padding: "12px 24px", fontSize: 26, fontWeight: 900, borderRadius: "0 0 16px 16px" }}>
            {sub}
          </div>
        </div>
      );
    case "sk_crayon_write":
    case "tr_highlighter_underline":
    case "tr_handwritten_marker_circle": {
      const w = interpolate(frame, [2, 18], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      const col = effectId === "sk_crayon_write" ? "#EF4444" : "#FACC15";
      return (
        <div style={{ position: "absolute", top: 135, left: 85, right: 85, textAlign: "center" }}>
          <div style={{ display: "inline-block", position: "relative", fontSize: 42, fontWeight: 900, color: "#FFF", textShadow: "0 4px 18px rgba(0,0,0,0.85)" }}>
            {title}
            <div style={{ marginTop: 6, height: 10, width: `${w}%`, background: col, borderRadius: 999 }} />
          </div>
        </div>
      );
    }
    case "sk_headline_wall":
    case "sk_match_cut":
      return (
        <div style={{ position: "absolute", top: 120, left: 70, right: 70, display: "flex", flexDirection: "column", gap: 8 }}>
          {[title, sub.toUpperCase(), "VERIFIED ARCHIVE REPORT"].map((h, i) => (
            <div
              key={i}
              style={{
                background: i === 0 ? "#FACC15" : "rgba(248,250,252,0.92)",
                color: "#090D16",
                padding: "10px 20px",
                fontSize: 24,
                fontWeight: 900,
                borderRadius: 10,
                opacity: frame >= i * 4 ? 1 : 0,
                transform: `rotate(${i === 1 ? 1.2 : -1}deg)`,
              }}
            >
              {h}
            </div>
          ))}
        </div>
      );
    case "tr_redacted_classified": {
      const slide = interpolate(frame, [6, 22], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      return (
        <div style={{ position: "absolute", top: 135, left: 85, right: 85, background: "#090D16", padding: "16px 24px", borderRadius: 12, border: "1px solid rgba(255,255,255,0.22)", overflow: "hidden" }}>
          <div style={{ fontFamily: "monospace", fontSize: 30, fontWeight: 900, color: "#FACC15", position: "relative" }}>
            {title}
            <div style={{ position: "absolute", inset: 0, background: "#000", transform: `translateX(${slide}%)` }} />
          </div>
        </div>
      );
    }
    case "tr_breaking_news_ticker":
      return (
        <div style={{ position: "absolute", top: 120, left: 0, right: 0, background: "#DC2626", color: "#FFF", padding: "12px 24px", display: "flex", alignItems: "center", gap: 16, fontWeight: 900, fontSize: 24 }}>
          <span style={{ background: "#FFF", color: "#DC2626", padding: "3px 12px", borderRadius: 6 }}>LIVE</span>
          <span>{title} • {sub.toUpperCase()}</span>
        </div>
      );
    case "tr_curved_badge_text":
      return (
        <div style={{ position: "absolute", top: 115, right: 55, transform: `rotate(${(frame * 2) % 360}deg)` }}>
          <svg width="160" height="160" viewBox="0 0 160 160">
            <circle cx="80" cy="80" r="66" fill="rgba(15,23,42,0.8)" stroke={accent} strokeWidth="4" strokeDasharray="10 6" />
            <text x="80" y="86" textAnchor="middle" fill="#FFF" fontSize="18" fontWeight="900">VERIFIED</text>
          </svg>
        </div>
      );
    case "tr_scrolling_marquee_bg": {
      const tx = -((frame * 8) % 600);
      return (
        <div style={{ position: "absolute", top: 120, left: 0, right: 0, overflow: "hidden", opacity: 0.78 }}>
          <div style={{ whiteSpace: "nowrap", transform: `translateX(${tx}px)`, fontSize: 34, fontWeight: 900, color: accent, letterSpacing: 6 }}>
            {`${title}  •  `.repeat(6)}
          </div>
        </div>
      );
    }
    case "sk_spotlight":
    case "tr_quote_call_out_card":
    case "tr_hormozi_karaoke_pop":
    case "tr_glitch_cyber_title":
    case "tr_typewriter_terminal":
    case "tr_mask_reveal_riser":
    case "tr_quote_serif_cinematic":
    case "tr_inverted_blend_title": {
      const isMono = effectId === "tr_typewriter_terminal";
      const isHormozi = effectId === "tr_hormozi_karaoke_pop";
      const isInvert = effectId === "tr_inverted_blend_title";
      return (
        <div
          style={{
            ...glassCard,
            position: "absolute",
            top: 130,
            left: 80,
            right: 80,
            padding: "16px 26px",
            textAlign: "center",
            transform: `translateY(${(1 - pop) * 24}px) scale(${pop})`,
            mixBlendMode: isInvert ? "difference" : "normal",
            borderColor: isHormozi ? "#FACC15" : accent,
          }}
        >
          <div
            style={{
              fontFamily: isMono ? "monospace" : "Poppins, sans-serif",
              fontSize: isHormozi ? 42 : 34,
              fontWeight: 900,
              color: isHormozi ? "#FACC15" : isMono ? "#4ADE80" : "#FFFFFF",
              letterSpacing: effectId === "tr_quote_serif_cinematic" ? 4 : 1,
            }}
          >
            {isMono ? `> ${title.slice(0, Math.max(1, Math.floor(frame * 1.3)))}_` : title}
          </div>
        </div>
      );
    }
    default:
      return null;
  }
};

// ===========================================================================
// ENGINE 5: DATA, LISTS, STATS & FINANCE HUDs (23 Effects)
// ===========================================================================
const DataHudOverlay: React.FC<{ effectId: string; shot: ShotSpec; accent: string }> = ({
  effectId,
  shot,
  accent,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 150 } });
  const stat = extractNumber(`${shot.headline} ${shot.sub_headline || ""}`);
  const _valCur = stat.num * Math.min(1, frame / 14);
  const liveNum = stat.decimals > 0 ? `${stat.prefix}${_valCur.toFixed(stat.decimals)}` : `${stat.prefix}${Math.round(_valCur)}`;
  const items = buildItems(shot);

  switch (effectId) {
    case "sk_growth_graph":
    case "tr_candlestick_stock_chart": {
      const isCandle = effectId === "tr_candlestick_stock_chart";
      const draw = interpolate(frame, [0, 26], [360, 0], { extrapolateRight: "clamp" });
      return (
        <div style={{ ...glassCard, position: "absolute", top: 120, left: 85, right: 85, padding: "18px 24px", transform: `scale(${pop})` }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 8 }}>
            <span style={{ fontSize: 20, fontWeight: 700, opacity: 0.8 }}>{cleanWords(shot.headline, 3)}</span>
            <span style={{ fontSize: 38, fontWeight: 900, color: "#4ADE80" }}>{liveNum}{stat.suffix} ↑</span>
          </div>
          {isCandle ? (
            <div style={{ display: "flex", alignItems: "flex-end", gap: 14, height: 90 }}>
              {[36, 52, 42, 68, 60, 84, 78, 90].map((h, i) => (
                <div key={i} style={{ flex: 1, height: `${Math.min(h, frame * 4)}%`, background: i % 3 === 2 ? "#EF4444" : "#22C55E", borderRadius: 4 }} />
              ))}
            </div>
          ) : (
            <svg width="100%" height="90" viewBox="0 0 400 90">
              <path d="M 10 80 L 90 65 L 170 70 L 250 38 L 320 26 L 390 8" fill="none" stroke="#4ADE80" strokeWidth="6" strokeLinecap="round" strokeDasharray="360" strokeDashoffset={draw} />
            </svg>
          )}
        </div>
      );
    }
    case "sk_checklist":
    case "sk_task_list":
    case "sk_todo":
    case "tr_notion_page_block":
      return (
        <div style={{ ...glassCard, position: "absolute", top: 120, left: 85, right: 85, padding: "18px 24px", transform: `scale(${pop})` }}>
          {items.map((it, i) => {
            const done = frame > i * 9 + 6;
            return (
              <div key={i} style={{ display: "flex", alignItems: "center", gap: 14, padding: "7px 0", fontSize: 23, fontWeight: 700 }}>
                <span style={{ width: 30, height: 30, borderRadius: 8, background: done ? "#22C55E" : "rgba(255,255,255,0.14)", display: "inline-flex", alignItems: "center", justifyContent: "center", color: "#020617", fontWeight: 900 }}>
                  {done ? "✓" : "•"}
                </span>
                <span style={{ opacity: done ? 1 : 0.72 }}>{it}</span>
              </div>
            );
          })}
        </div>
      );
    case "sk_settings_toggles":
      return (
        <div style={{ ...glassCard, position: "absolute", top: 120, left: 85, right: 85, padding: "18px 24px", transform: `scale(${pop})` }}>
          {items.map((it, i) => {
            const on = frame > i * 9 + 5;
            return (
              <div key={i} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "7px 0", fontSize: 22, fontWeight: 700 }}>
                <span>{it}</span>
                <div style={{ width: 58, height: 32, borderRadius: 999, background: on ? "#22C55E" : "#334155", padding: 4, display: "flex", justifyContent: on ? "flex-end" : "flex-start" }}>
                  <div style={{ width: 24, height: 24, borderRadius: "50%", background: "#FFF" }} />
                </div>
              </div>
            );
          })}
        </div>
      );
    case "tr_animated_bar_race":
    case "tr_leaderboard_rank_slide":
    case "tr_funnel_conversion_drop":
      return (
        <div style={{ ...glassCard, position: "absolute", top: 120, left: 85, right: 85, padding: "18px 24px", transform: `scale(${pop})` }}>
          {items.map((it, i) => {
            const target = 92 - i * 22;
            const w = interpolate(frame, [0, 22], [12, target], { extrapolateRight: "clamp" });
            return (
              <div key={i} style={{ marginBottom: 10 }}>
                <div style={{ fontSize: 19, fontWeight: 700, marginBottom: 4 }}>#{i + 1} {it}</div>
                <div style={{ height: 14, background: "rgba(255,255,255,0.12)", borderRadius: 8, overflow: "hidden" }}>
                  <div style={{ width: `${w}%`, height: "100%", background: i === 0 ? accent : "#64748B" }} />
                </div>
              </div>
            );
          })}
        </div>
      );
    case "tr_donut_pie_breakdown":
    case "tr_speedometer_gauge":
    case "tr_radar_spider_stats": {
      const pct = Math.min(94, Math.max(25, Math.round(stat.num > 100 ? 78 : stat.num)));
      const dash = 251 - (251 * (pct * Math.min(1, frame / 22))) / 100;
      return (
        <div style={{ ...glassCard, position: "absolute", top: 120, right: 56, maxWidth: 500, padding: "16px 22px", display: "flex", alignItems: "center", gap: 16, transform: `scale(${pop})` }}>
          <svg width="88" height="88" viewBox="0 0 100 100" style={{ flexShrink: 0 }}>
            <circle cx="50" cy="50" r="40" fill="none" stroke="rgba(255,255,255,0.16)" strokeWidth="10" />
            <circle cx="50" cy="50" r="40" fill="none" stroke={accent} strokeWidth="10" strokeDasharray="251" strokeDashoffset={dash} transform="rotate(-90 50 50)" strokeLinecap="round" />
          </svg>
          <div style={{ minWidth: 0, overflow: "hidden" }}>
            <div style={{ fontSize: String(`${stat.prefix}${liveNum}${stat.suffix}`).length > 7 ? 30 : 36, fontWeight: 900, color: accent, lineHeight: 1.05, whiteSpace: "nowrap" }}>
              {stat.prefix}{liveNum}{stat.suffix}
            </div>
            <div style={{ fontSize: 17, fontWeight: 700, opacity: 0.86, lineHeight: 1.2, marginTop: 4, overflowWrap: "break-word" }}>
              {cleanWords(shot.headline, 3)}
            </div>
          </div>
        </div>
      );
    }
    case "tr_vs_split_battle_card":
      return (
        <div style={{ position: "absolute", top: 125, left: 70, right: 70, display: "flex", alignItems: "center", gap: 14, transform: `scale(${pop})` }}>
          <div style={{ ...glassCard, flex: 1, padding: "14px 18px", textAlign: "center", fontSize: 22, fontWeight: 800, borderColor: "#38BDF8" }}>{items[0]}</div>
          <div style={{ background: "#FACC15", color: "#020617", width: 56, height: 56, borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center", fontWeight: 900, fontSize: 24 }}>VS</div>
          <div style={{ ...glassCard, flex: 1, padding: "14px 18px", textAlign: "center", fontSize: 22, fontWeight: 800, borderColor: "#F97316" }}>{items[1]}</div>
        </div>
      );
    case "tr_timeline_horizontal_scrub":
    case "tr_calendar_date_flip":
      return (
        <div style={{ ...glassCard, position: "absolute", top: 125, left: 95, right: 95, padding: "16px 24px", textAlign: "center", transform: `scale(${pop})` }}>
          <div style={{ fontSize: 18, fontWeight: 700, color: accent, letterSpacing: 2 }}>TIMELINE MILESTONE</div>
          <div style={{ fontSize: 42, fontWeight: 900 }}>{stat.raw || smartHeadline(shot, 3).toUpperCase()}</div>
        </div>
      );
    case "tr_kpi_odometer_counter":
    case "tr_money_stack_counter":
    case "tr_roi_multiplier_badge":
    case "tr_price_tag_slash":
    case "tr_progress_pill_bar":
    case "tr_heat_meter_scale":
    case "tr_percentage_fill_bottle":
      return (
        <div style={{ ...glassCard, position: "absolute", top: 125, left: 100, right: 100, padding: "18px 26px", transform: `scale(${pop})`, borderColor: accent }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span style={{ fontSize: 22, fontWeight: 800 }}>{cleanWords(shot.headline, 3)}</span>
            <span style={{ fontSize: 40, fontWeight: 900, color: effectId === "tr_money_stack_counter" ? "#4ADE80" : accent }}>
              {effectId === "tr_roi_multiplier_badge" && /\d+\s*x\b/i.test(stat.raw) ? `${Math.max(2, Math.round(_valCur))}X` : `${liveNum}${stat.suffix}`}
            </span>
          </div>
          <div style={{ marginTop: 10, height: 12, borderRadius: 999, background: "rgba(255,255,255,0.14)", overflow: "hidden" }}>
            <div
              style={{
                width: `${Math.min(100, frame * 4)}%`,
                height: "100%",
                background:
                  effectId === "tr_heat_meter_scale"
                    ? "linear-gradient(90deg,#22C55E,#FACC15,#EF4444)"
                    : accent,
              }}
            />
          </div>
        </div>
      );
    default:
      return null;
  }
};

// ===========================================================================
// ENGINE 6: CREATIVE B-ROLL & ASSEMBLY COLLAGES (26 Effects)
// ===========================================================================
const CreativeCollageOverlay: React.FC<{ effectId: string; shot: ShotSpec; accent: string }> = ({
  effectId,
  shot,
  accent,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 155 } });
  const title = smartHeadline(shot, 4);
  const items = buildItems(shot);

  switch (effectId) {
    case "sk_glass_widgets":
      return (
        <div style={{ position: "absolute", top: 125, left: 65, right: 65, display: "flex", justifyContent: "space-between", gap: 16 }}>
          {items.slice(0, 2).map((it, i) => (
            <div key={i} style={{ ...glassCard, flex: 1, padding: "16px 20px", transform: `translateY(${Math.sin(frame * 0.1 + i) * 6}px) scale(${pop})` }}>
              <div style={{ fontSize: 15, fontWeight: 800, color: accent }}>WIDGET 0{i + 1}</div>
              <div style={{ fontSize: 22, fontWeight: 800, marginTop: 4 }}>{it}</div>
            </div>
          ))}
        </div>
      );
    case "sk_fan_build":
    case "sk_phone_fan":
    case "sk_pile_up":
      return (
        <div style={{ position: "absolute", top: 120, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          {[-14, 0, 14].map((deg, i) => (
            <div
              key={i}
              style={{
                ...glassCard,
                width: 150,
                height: 110,
                marginLeft: i === 0 ? 0 : -45,
                transform: `rotate(${deg}deg) scale(${spring({ frame: Math.max(0, frame - i * 4), fps })})`,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontWeight: 900,
                fontSize: 20,
                borderColor: i === 1 ? accent : "rgba(255,255,255,0.22)",
              }}
            >
              {effectId === "sk_phone_fan" ? `📱 0${i + 1}` : `#0${i + 1}`}
            </div>
          ))}
        </div>
      );
    case "sk_shortcut_rain":
      return (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          {["⌘", "K", "AI", "⇧", "↵"].map((k, i) => (
            <div
              key={i}
              style={{
                ...glassCard,
                position: "absolute",
                left: 110 + i * 195,
                top: 90 + ((frame * (4 + i)) % 260),
                width: 68,
                height: 68,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontSize: 28,
                fontWeight: 900,
                opacity: 0.78,
              }}
            >
              {k}
            </div>
          ))}
        </AbsoluteFill>
      );
    case "sk_select_and_resize":
    case "tr_cursor_click_ripple": {
      const sc = interpolate(frame, [4, 24], [0.85, 1.08], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      return (
        <div style={{ position: "absolute", top: 130, left: "50%", transform: `translateX(-50%) scale(${sc.toFixed(3)})`, border: "3px dashed #38BDF8", background: "rgba(56,189,248,0.14)", padding: "14px 32px", borderRadius: 12, color: "#FFF", fontSize: 32, fontWeight: 900 }}>
          {title} ↖
        </div>
      );
    }
    case "sk_edit_timeline": {
      const head = interpolate(frame, [0, Math.max(1, durationInFrames)], [0, 100]);
      return (
        <div style={{ ...glassCard, position: "absolute", top: 125, left: 75, right: 75, padding: "14px 20px" }}>
          <div style={{ display: "flex", gap: 6, height: 34, position: "relative" }}>
            <div style={{ flex: 2, background: "#3B82F6", borderRadius: 6 }} />
            <div style={{ flex: 3, background: "#8B5CF6", borderRadius: 6 }} />
            <div style={{ flex: 2, background: "#10B981", borderRadius: 6 }} />
            <div style={{ position: "absolute", top: -6, bottom: -6, left: `${head}%`, width: 4, background: "#FACC15" }} />
          </div>
        </div>
      );
    }
    case "sk_tier_list":
      return (
        <div style={{ ...glassCard, position: "absolute", top: 120, left: 85, right: 85, padding: 14, transform: `scale(${pop})` }}>
          {[
            { t: "S", c: "#EF4444", v: title },
            { t: "A", c: "#F59E0B", v: items[1] },
          ].map((row, i) => (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 14, marginBottom: i === 0 ? 8 : 0 }}>
              <div style={{ width: 44, height: 44, borderRadius: 8, background: row.c, color: "#020617", fontWeight: 900, fontSize: 24, display: "flex", alignItems: "center", justifyContent: "center" }}>{row.t}</div>
              <div style={{ fontSize: 22, fontWeight: 800 }}>{row.v}</div>
            </div>
          ))}
        </div>
      );
    case "sk_broll_split":
    case "sk_tape_label":
      return (
        <div style={{ position: "absolute", top: 140, left: 85, right: 85, background: "#FACC15", color: "#090D16", padding: "14px 26px", fontSize: 30, fontWeight: 900, textAlign: "center", transform: `rotate(-2deg) scale(${pop})`, boxShadow: "0 14px 30px rgba(0,0,0,0.45)" }}>
          {title.toUpperCase()}
        </div>
      );
    case "sk_check_pills":
      return (
        <div style={{ position: "absolute", top: 130, left: 65, right: 65, display: "flex", gap: 10, flexWrap: "wrap", justifyContent: "center" }}>
          {items.map((it, i) => {
            const active = frame > i * 8 + 4;
            return (
              <div key={i} style={{ background: active ? "#2563EB" : "rgba(15,23,42,0.8)", color: "#FFF", padding: "10px 20px", borderRadius: 999, fontSize: 20, fontWeight: 800, border: "1px solid rgba(255,255,255,0.22)" }}>
                {active ? "✓ " : ""}{it}
              </div>
            );
          })}
        </div>
      );
    case "sk_place_in_grid":
    case "sk_reel_frame":
    case "tr_facecam_rounded_pip":
    case "tr_polaroid_evidence_drop":
      return (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            margin: 34,
            borderRadius: 32,
            border: `4px solid ${accent}`,
            boxShadow: "0 0 0 18px rgba(2,6,23,0.42)",
          }}
        />
      );
    case "sk_scribble":
    case "tr_ipad_whiteboard_sketch":
    case "tr_corkboard_red_string": {
      const col = effectId === "tr_corkboard_red_string" ? "#EF4444" : "#FACC15";
      const dash = interpolate(frame, [0, 22], [320, 0], { extrapolateRight: "clamp" });
      return (
        <svg width="1080" height="420" style={{ position: "absolute", top: 80, left: 0, pointerEvents: "none" }}>
          <path d="M 120 180 C 320 90, 740 240, 950 130" fill="none" stroke={col} strokeWidth="7" strokeDasharray="320" strokeDashoffset={dash} strokeLinecap="round" />
        </svg>
      );
    }
    case "sk_the_bill":
      return (
        <div style={{ position: "absolute", top: 120, right: 65, width: 340, background: "#F8FAFC", color: "#0F172A", padding: "18px 22px", borderRadius: 8, fontFamily: "monospace", transform: `translateY(${(1 - pop) * -40}px)`, boxShadow: "0 18px 40px rgba(0,0,0,0.45)" }}>
          <div style={{ fontWeight: 900, fontSize: 22, borderBottom: "2px dashed #94A3B8", paddingBottom: 6 }}>RECEIPT // FACT</div>
          <div style={{ marginTop: 8, fontSize: 18, fontWeight: 700 }}>{title}</div>
        </div>
      );
    case "sk_countdown_flip": {
      const digit = frame < 14 ? 3 : frame < 28 ? 2 : 1;
      return (
        <div style={{ ...glassCard, position: "absolute", top: 120, left: "50%", transform: "translateX(-50%)", width: 112, height: 118, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 70, fontWeight: 900, color: accent }}>
          {digit}
        </div>
      );
    }
    case "tr_newspaper_highlighter":
    case "tr_folder_case_file":
    case "tr_sticky_note_pop":
    case "tr_vintage_tv_news_frame":
    case "tr_browser_tab_zoom":
    case "tr_wikipedia_fact_card":
    case "tr_macos_window_reveal": {
      const isSticky = effectId === "tr_sticky_note_pop";
      const isMac = effectId === "tr_macos_window_reveal" || effectId === "tr_browser_tab_zoom";
      return (
        <div
          style={{
            ...(isSticky
              ? { background: "#FEF08A", color: "#1E293B", borderRadius: 8, boxShadow: "0 16px 36px rgba(0,0,0,0.4)" }
              : glassCard),
            position: "absolute",
            top: 120,
            left: isSticky ? undefined : 80,
            right: 65,
            width: isSticky ? 340 : undefined,
            padding: "14px 22px",
            transform: `rotate(${isSticky ? 3 : 0}deg) scale(${pop})`,
          }}
        >
          {isMac && (
            <div style={{ display: "flex", gap: 8, marginBottom: 8 }}>
              <span style={{ width: 12, height: 12, borderRadius: "50%", background: "#EF4444" }} />
              <span style={{ width: 12, height: 12, borderRadius: "50%", background: "#FACC15" }} />
              <span style={{ width: 12, height: 12, borderRadius: "50%", background: "#22C55E" }} />
            </div>
          )}
          <div style={{ fontSize: 23, fontWeight: 800 }}>{title}</div>
        </div>
      );
    }
    default:
      return null;
  }
};

// ===========================================================================
// MASTER DISPATCHER: ROUTES ANY OF THE 153 EFFECT IDs CLEANLY
// ===========================================================================
const PRO_CAMERA_FALLBACKS: Array<[string, string]> = [
  ["tr_crash_zoom_impact", "CameraMotionEngine"],
  ["sk_lean_in", "CameraMotionEngine"],
  ["tr_whip_pan_blur", "CameraMotionEngine"],
  ["sk_slow_push", "CameraMotionEngine"],
  ["tr_3d_parallax_depth", "CameraMotionEngine"],
  ["tr_light_leak_wipe", "CameraMotionEngine"],
  ["tr_dolly_zoom_vertigo", "CameraMotionEngine"],
  ["sk_moody_grade", "GradeAndVfxEngine"],
  ["tr_teal_orange_cinema", "GradeAndVfxEngine"],
  ["tr_anamorphic_lens_flare", "GradeAndVfxEngine"],
];

const BLOCKED_CLUTTER_EFFECTS = new Set<string>([
  "sk_tier_list", "sk_shortcut_rain", "sk_glass_widgets", "sk_orbit",
  "sk_pause_and_point", "sk_pile_up", "sk_fan_build", "sk_phone_fan",
  "sk_lineup", "tr_floating_emoji_burst", "tr_map_flight_arc",
  "tr_dm_inbox_flood", "tr_live_stream_chat_scroll", "tr_matrix_code_rain",
  "tr_thermal_infrared_cam", "tr_night_vision_green", "sk_uninstall_glitch",
  "sk_pastel_word", "sk_countdown_flip", "sk_select_and_resize", "sk_the_bill",
  "tr_noir_high_contrast_bw", "tr_sepia_archive_grade", "tr_calendar_date_flip",
  "tr_timeline_horizontal_scrub", "tr_cursor_click_ripple", "tr_curved_badge_text",
  "sk_before_after_swipe", "tr_before_after_wipe", "sk_red_collage", "sk_cover_star",
  "tr_sticky_note_pop", "sk_checklist", "tr_bullet_list_stagger", "sk_spotlight",
  "tr_target_lock_zoom", "tr_target_reticle", "tr_sniper_scope", "tr_breaking_news_ticker",
  "sk_comment_box", "sk_profile_wall", "tr_scrolling_marquee_bg",
]);

export const OVERLAY_EFFECT_ENGINES = new Set<string>([
  "SocialOverlayEngine",
  "KineticTypeEngine",
  "DataHudEngine",
  "CreativeCollageEngine",
]);

export function resolveShotEffect(shot: ShotSpec): { effectId: string; effectEngine: string; usesTopOverlay: boolean } {
  const arch = String(shot.archetype || "");
  const isMap = arch === "tactical_map" || arch === "geo_vector_map" || arch === "animated_map_zoom" || arch === "geo_map" || arch === "code_explainer";
  const headline = shot.headline || shot.props?.headline || "";
  const sub = shot.sub_headline || shot.props?.subHeadline || "";
  const _metricText = `${headline} ${sub}`.replace(/\b(?:19|20)\d{2}\b/g, "");
  const hasRealNumber = /(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\s*(?:%|(?:x|cr|crore|lakh|k|m|b|t)(?![a-z]))|[₹$€]\s*\d)/i.test(_metricText);

  if (isMap) {
    return { effectId: "sk_slow_push", effectEngine: "CameraMotionEngine", usesTopOverlay: false };
  }

  let effectId = String(shot.effect_id || shot.props?.effect_id || "");
  let effectEngine = String(shot.effect_engine || shot.props?.effect_engine || "");

  // Templates with built-in framed cards or Shot 1 opening hook banner use pure camera/grade motion so text NEVER overlaps
  const hasBuiltInFrame = [
    "paper_collage", "headline_cutout", "news_highlight_cutout",
    "comparison_split", "stat_bar_chart", "timeline_reveal", "media_cutaway",
    "animated_stat_comparison", "rapid_stat_burst",
  ].includes(arch);
  const isHookShot = Number(shot.shot_id || 0) === 1 || Boolean(shot.props?.isHookBanner);

  const invalidOverlay =
    !effectId ||
    BLOCKED_CLUTTER_EFFECTS.has(effectId) ||
    (effectEngine === "DataHudEngine" && !hasRealNumber) ||
    ((hasBuiltInFrame || isHookShot) && OVERLAY_EFFECT_ENGINES.has(effectEngine));

  if (invalidOverlay) {
    const idx = Math.abs(Number(shot.shot_id || 0)) % PRO_CAMERA_FALLBACKS.length;
    [effectId, effectEngine] = PRO_CAMERA_FALLBACKS[idx];
  }

  return {
    effectId,
    effectEngine,
    usesTopOverlay: OVERLAY_EFFECT_ENGINES.has(effectEngine),
  };
}

export const ViralEffectsLayer: React.FC<ViralEffectsLayerProps> = ({ shot, children }) => {
  const accent = shot.theme?.primary_color || "#38BDF8";
  const headline = shot.headline || shot.props?.headline || "";
  const { effectId, effectEngine } = resolveShotEffect(shot);

  if (effectEngine === "CameraMotionEngine") {
    return (
      <CameraMotionWrapper effectId={effectId} headline={headline} accent={accent}>
        {children}
      </CameraMotionWrapper>
    );
  }
  if (effectEngine === "GradeAndVfxEngine") {
    return (
      <GradeAndVfxWrapper effectId={effectId} headline={headline} accent={accent}>
        {children}
      </GradeAndVfxWrapper>
    );
  }

  return (
    <AbsoluteFill>
      {children}
      <AbsoluteFill style={{ pointerEvents: "none", zIndex: 15 }}>
        <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 390, background: "linear-gradient(180deg, rgba(4,8,20,0.82) 0%, rgba(4,8,20,0.35) 65%, transparent 100%)" }} />
        {effectEngine === "SocialOverlayEngine" && (
          <SocialOverlay effectId={effectId} shot={shot} accent={accent} />
        )}
        {effectEngine === "KineticTypeEngine" && (
          <KineticTypeOverlay effectId={effectId} shot={shot} accent={accent} />
        )}
        {effectEngine === "DataHudEngine" && (
          <DataHudOverlay effectId={effectId} shot={shot} accent={accent} />
        )}
        {effectEngine === "CreativeCollageEngine" && (
          <CreativeCollageOverlay effectId={effectId} shot={shot} accent={accent} />
        )}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
