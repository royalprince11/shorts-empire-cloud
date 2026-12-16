import { V24ThreeDScene } from "./scenes/V24ThreeDScene";
import { TierScaleScene, ConceptVsScene, AiSearchHighlightScene, DonutBreakdownScene, HorizontalBarVsScene, RankedTableZoomScene, ReportBarsZoomScene, HandDateCircleScene } from "./scenes/FactTechzScenePack";
import { WorldClockScene, CalendarBlocksScene, RadarCrossSectionScene, NationNodesScene, TrueChartScene, EditorialHighlightScene, ScenePoint } from "./scenes/MotionScenePack";
import React from "react";
import { WORLD_COUNTRY_PATHS, INDIA_OFFICIAL_PATH } from "./data/worldMapPaths";
import {
  AbsoluteFill,
  Img,
  OffthreadVideo, Video,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

export interface V2CompareBar {
  label: string;
  pct: number;
  value?: string;
}

export interface V2BrandLogo {
  name: string;
  url: string;
}

export interface V2TimelineItem {
  year: string;
  label: string;
}

export interface V2SpecItem {
  label: string;
  value: string;
}

export interface V2EditProfile {
  architecture: "vox_editorial" | "apple_bento" | "newsroom_split" | "noir_dossier" | "fullbleed_kinetic" | "modern_creator";
  palette: "gold_obsidian" | "vox_crimson" | "cyan_indigo" | "saffron_emerald" | "lime_cobalt" | "amber_ruby" | "warm_terracotta" | "violet_cyber" | "emerald_vault" | "parchment_bronze" | string;
  topic_mood?: string;
  bgm_track?: string;
  caption_engine: "clean_stroke" | "karaoke_bar" | "floating_pill" | "editorial_ribbon";
  motion_pack: "editorial_snap" | "documentary_drift" | "cyber_pulse" | "brutalist_cut";
  header_style: "minimal_bar" | "newsroom_ticker" | "dossier_tab" | "none_clean";
  is_light_surface?: boolean;
  combo_id?: string;
}

export interface V2Beat {
  beat_id: number;
  role: string;
  archetype:
    | "real_video"
    | "real_photo"
    | "news_collage"
    | "web_evidence"
    | "brand_collage"
    | "map_zoom"
    | "stat_card"
    | "proof_card"
    | "split_compare"
    | "spec_grid"
    | "timeline_reveal"
    | "headline_cutout"
    | "cinematic_scene"
    | "trajectory_sim"
    | "speedometer_gauge"
    | "flow_blueprint"
    | "spotlight_anatomy"
    | "world_clock"
    | "calendar_blocks"
    | "radar_sim"
    | "nation_nodes"
    | "true_chart"
    | "editorial_highlight" | "tier_scale" | "concept_vs" | "ai_search_highlight" | "donut_breakdown" | "horizontal_bar_vs" | "ranked_table_zoom" | "report_bars_zoom" | "hand_date_circle" | "three_d_globe" | "three_d_explainer" | "ai_3d_video" | "blender_3d_scene" | "manim_explainer";
  stance?: "support" | "oppose" | "neutral" | string;
  caption_text: string;
  image_url: string;
  video_url?: string;
  is_real_photo?: boolean;
  is_landscape?: boolean;
  is_fallback_backdrop?: boolean;
  image_aspect?: number;
  image_width?: number;
  image_height?: number;
  source_badge?: string;
  source_credit?: string;
  kinetic_callout?: string;
  photo_caption?: string;
  brand_names?: string[];
  brand_logos?: V2BrandLogo[];
  map_from?: string;
  map_to?: string;
  motion?: "zoom_in" | "zoom_out" | "pan_left" | "pan_right" | "whip_zoom";
  start_frame: number;
  end_frame: number;
  duration_frames: number;
  stat_value?: string;
  stat_label?: string;
  eyebrow?: string;
  compare_bars?: V2CompareBar[];
  publisher?: string;
  card_headline?: string;
  quote?: string;
  highlight_phrase?: string;
  split_left_title?: string;
  split_left_val?: string;
  split_right_title?: string;
  split_right_val?: string;
  timeline_items?: V2TimelineItem[];
  spec_items?: V2SpecItem[];
  evidence_screenshot_url?: string;
  article_url?: string;
  article_domain?: string;
  article_date?: string;
  article_author?: string;
  favicon_url?: string;
  sim_mode?: string;
  sim_label?: string;
  gauge_value?: number;
  gauge_max?: number;
  gauge_unit?: string;
  gauge_benchmark?: string;
  flow_steps?: Array<{ title: string; detail?: string }>;
  chart_points?: ScenePoint[];
}

export interface V2CaptionWord {
  text: string;
  startFrame: number;
  endFrame: number;
}

export interface V2CaptionSegment {
  startFrame: number;
  endFrame: number;
  words: V2CaptionWord[];
}

export interface V2SceneSpec {
  title: string;
  style?: string;
  hook_top: string;
  hook_yellow: string;
  edit_profile?: V2EditProfile;
  fps: number;
  total_frames: number;
  beats: V2Beat[];
  captions: V2CaptionSegment[];
}

const FONT_DISPLAY = '"Anton", "Poppins", sans-serif';
const FONT_UI = '"Poppins", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';

interface ResolvedTheme {
  accent: string;
  accentSoft: string;
  secondary: string;
  bgBase: string;
  cardBg: string;
  cardBorder: string;
  ink: string;
  inkMuted: string;
  isLight: boolean;
  arch: V2EditProfile["architecture"];
  captionEngine: V2EditProfile["caption_engine"];
  motionPack: V2EditProfile["motion_pack"];
  topicMood: string;
  headerStyle: V2EditProfile["header_style"];
}

const PALETTE_COLORS: Record<string, { accent: string; accentSoft: string; secondary: string; darkBg: string }> = {
  gold_obsidian: { accent: "#FACC15", accentSoft: "rgba(250, 204, 21, 0.30)", secondary: "#10B981", darkBg: "#070A12" },
  vox_crimson: { accent: "#EF4444", accentSoft: "rgba(239, 68, 68, 0.28)", secondary: "#FACC15", darkBg: "#110E0E" },
  cyan_indigo: { accent: "#38BDF8", accentSoft: "rgba(56, 189, 248, 0.30)", secondary: "#818CF8", darkBg: "#040814" },
  saffron_emerald: { accent: "#F97316", accentSoft: "rgba(249, 115, 22, 0.30)", secondary: "#22C55E", darkBg: "#0B0D12" },
  lime_cobalt: { accent: "#A3E635", accentSoft: "rgba(163, 230, 53, 0.30)", secondary: "#3B82F6", darkBg: "#050915" },
  amber_ruby: { accent: "#F59E0B", accentSoft: "rgba(245, 158, 11, 0.30)", secondary: "#E11D48", darkBg: "#0A080D" },
};

const buildTheme = (spec: V2SceneSpec): ResolvedTheme => {
  const ep = spec.edit_profile;
  const legacyStyle = spec.style || "aevy_doc";
  const arch: V2EditProfile["architecture"] =
    ep?.architecture ||
    (legacyStyle === "tech_glass"
      ? "apple_bento"
      : legacyStyle === "mystery_dark"
        ? "noir_dossier"
        : legacyStyle === "viral_fast"
          ? "fullbleed_kinetic"
          : legacyStyle === "finance_pro"
            ? "modern_creator"
            : "vox_editorial");
  const palKey =
    ep?.palette ||
    (legacyStyle === "tech_glass"
      ? "cyan_indigo"
      : legacyStyle === "mystery_dark"
        ? "amber_ruby"
        : legacyStyle === "viral_fast"
          ? "lime_cobalt"
          : "gold_obsidian");
  const pal = PALETTE_COLORS[palKey] || PALETTE_COLORS.gold_obsidian;
  const isLight = arch === "vox_editorial";

  return {
    accent: isLight && palKey === "gold_obsidian" ? "#EAB308" : pal.accent,
    accentSoft: pal.accentSoft,
    secondary: pal.secondary,
    bgBase: isLight ? "#F3EFE6" : pal.darkBg,
    cardBg: isLight ? "rgba(255, 253, 248, 0.96)" : "rgba(11, 16, 28, 0.92)",
    cardBorder: isLight ? "rgba(15, 23, 42, 0.22)" : "rgba(255, 255, 255, 0.16)",
    ink: isLight ? "#0F172A" : "#F8FAFC",
    inkMuted: isLight ? "#475569" : "#94A3B8",
    isLight,
    arch,
    captionEngine: ep?.caption_engine || "clean_stroke",
    motionPack: ep?.motion_pack || "editorial_snap",
    topicMood: ep?.topic_mood || "",
    headerStyle: ep?.header_style || "minimal_bar",
  };
};

const resolveMedia = (rel?: string): string => {
  if (!rel) return "";
  if (rel.startsWith("http://") || rel.startsWith("https://") || rel.startsWith("data:")) return rel;
  return staticFile(rel.replace(/^\/+/, ""));
};

/* Architecture-Specific Background Texture */
const SurfaceTextureOverlay: React.FC<{ theme: ResolvedTheme }> = ({ theme }) => {
  if (theme.arch === "vox_editorial") {
    return (
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          opacity: 0.24,
          backgroundImage:
            "radial-gradient(rgba(15,23,42,0.22) 1px, transparent 0), linear-gradient(rgba(15,23,42,0.05) 1px, transparent 1px), linear-gradient(90deg, rgba(15,23,42,0.05) 1px, transparent 1px)",
          backgroundSize: "18px 18px, 64px 64px, 64px 64px",
        }}
      />
    );
  }
  if (theme.arch === "apple_bento") {
    return (
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          opacity: 0.14,
          backgroundImage: `linear-gradient(${theme.accentSoft} 1px, transparent 1px), linear-gradient(90deg, ${theme.accentSoft} 1px, transparent 1px)`,
          backgroundSize: "56px 56px",
        }}
      />
    );
  }
  if (theme.arch === "noir_dossier") {
    return (
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          opacity: 0.16,
          backgroundImage: "repeating-linear-gradient(0deg, rgba(0,0,0,0.6) 0px, rgba(0,0,0,0.6) 2px, transparent 2px, transparent 6px)",
        }}
      />
    );
  }
  return null;
};

/* 4 Distinct Header Styles (Prevents repetitive top bar!) */
const DynamicTopHeader: React.FC<{ kicker: string; beatIdx: number; totalBeats: number; theme: ResolvedTheme }> = ({
  kicker,
  beatIdx,
  totalBeats,
  theme,
}) => {
  if (beatIdx === 0 || theme.headerStyle === "none_clean" || theme.headerStyle === "minimal_bar") return null;

  if (theme.headerStyle === "dossier_tab") {
    return (
      <div style={{ position: "absolute", top: 76, left: 44, right: 44, display: "flex", justifyContent: "space-between", alignItems: "center", pointerEvents: "none" }}>
        <div style={{ padding: "8px 18px", borderRadius: 8, backgroundColor: theme.isLight ? "#0F172A" : theme.accent, color: theme.isLight ? "#F8FAFC" : "#09090B", fontFamily: FONT_UI, fontSize: 19, fontWeight: 900, letterSpacing: "0.10em", textTransform: "uppercase" }}>
          FILE // {kicker.slice(0, 20)}
        </div>
        <div style={{ padding: "8px 16px", borderRadius: 8, backgroundColor: theme.isLight ? "rgba(15,23,42,0.10)" : "rgba(255,255,255,0.10)", color: theme.ink, fontFamily: FONT_UI, fontSize: 19, fontWeight: 800 }}>
          {String(beatIdx + 1).padStart(2, "0")} / {String(totalBeats).padStart(2, "0")}
        </div>
      </div>
    );
  }

  return (
    <div
      style={{
        position: "absolute",
        top: 76,
        left: 44,
        right: 44,
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        padding: "11px 20px",
        borderRadius: theme.arch === "modern_creator" ? 10 : 18,
        backgroundColor: theme.isLight ? "rgba(255,255,255,0.92)" : "rgba(8, 12, 22, 0.80)",
        border: `1.5px solid ${theme.cardBorder}`,
        boxShadow: "0 10px 28px rgba(0,0,0,0.32)",
        pointerEvents: "none",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
        <span style={{ width: 10, height: 10, borderRadius: 99, backgroundColor: "#EF4444" }} />
        <span style={{ fontFamily: FONT_UI, fontSize: 20, fontWeight: 800, color: theme.ink, letterSpacing: "0.06em", textTransform: "uppercase" }}>
          {kicker}
        </span>
      </div>
      <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
        {Array.from({ length: Math.min(11, totalBeats) }).map((_, i) => (
          <span key={i} style={{ width: i === beatIdx ? 22 : 7, height: 7, borderRadius: 99, backgroundColor: i === beatIdx ? theme.accent : i < beatIdx ? theme.secondary : theme.isLight ? "rgba(15,23,42,0.18)" : "rgba(255,255,255,0.22)" }} />
        ))}
      </div>
    </div>
  );
};

/* Stance Tag (Paksh vs Vipaksh clarity on political/debate beats) */
const StanceBadge: React.FC<{ stance?: string; topicTitle?: string }> = ({ stance, topicTitle }) => {
  const s = String(stance || "").toLowerCase();
  if (s !== "support" && s !== "oppose") return null;
  const isPoliticalVote = /\b(bill|parliament|lok\s*sabha|rajya\s*sabha|delimitation|election|polls|voting|reservation|constitution|bjp|congress|dmk|opposition|siyasat)\b/i.test(String(topicTitle || ""));
  if (!isPoliticalVote) return null;
  const isSup = s === "support";
  return (
    <div
      style={{
        position: "absolute",
        top: 162,
        left: 46,
        padding: "7px 18px",
        borderRadius: 999,
        backgroundColor: isSup ? "rgba(16, 185, 129, 0.94)" : "rgba(220, 38, 38, 0.94)",
        color: "#FFFFFF",
        fontFamily: FONT_UI,
        fontSize: 19,
        fontWeight: 900,
        letterSpacing: "0.09em",
        textTransform: "uppercase",
        boxShadow: "0 10px 26px rgba(0,0,0,0.45)",
        pointerEvents: "none",
      }}
    >
      {isSup ? "✓ IN FAVOUR / SUPPORT" : "✕ OPPOSITION / AGAINST"}
    </div>
  );
};

/* Lower-Third Source Attribution Ribbon */
const SourceAttributionRibbon: React.FC<{ beat: V2Beat; theme: ResolvedTheme }> = () => null;

/* Kinetic Impact Stamp Overlay */
const KineticCalloutStamp: React.FC<{ text: string; theme: ResolvedTheme; isHook: boolean }> = ({ text, theme, isHook }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!text) return null;
  const slam = spring({ frame: Math.max(0, frame - 4), fps, config: { damping: 12, stiffness: 260, mass: 0.55 } });
  const op = Math.min(1, Math.max(0, (frame - 2) / 4));
  const topY = isHook ? 426 : 184;

  if (theme.arch === "apple_bento") {
    return (
      <div style={{ position: "absolute", top: topY, right: 42, transform: `translateX(${(1 - slam) * 44}px)`, opacity: op, pointerEvents: "none" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12, padding: "11px 24px", borderRadius: 999, backgroundColor: "rgba(9, 16, 32, 0.88)", border: `2px solid ${theme.accent}`, boxShadow: `0 12px 34px rgba(0,0,0,0.55), 0 0 24px ${theme.accentSoft}`, backdropFilter: "blur(14px)" }}>
          <span style={{ width: 12, height: 12, borderRadius: 99, backgroundColor: theme.accent }} />
          <span style={{ color: "#FFFFFF", fontFamily: FONT_UI, fontSize: 28, fontWeight: 900, letterSpacing: "0.06em", textTransform: "uppercase" }}>{text}</span>
        </div>
      </div>
    );
  }
  if (theme.arch === "noir_dossier") {
    return (
      <div style={{ position: "absolute", top: topY, right: 42, transform: `scale(${1.22 - 0.22 * slam}) rotate(-2.2deg)`, opacity: op, pointerEvents: "none" }}>
        <div style={{ padding: "10px 22px", borderRadius: 4, backgroundColor: "rgba(12, 10, 14, 0.92)", color: theme.accent, fontFamily: FONT_DISPLAY, fontSize: 36, letterSpacing: "0.08em", textTransform: "uppercase", border: `3px double ${theme.accent}`, boxShadow: "0 14px 36px rgba(0,0,0,0.72)" }}>
          // {text}
        </div>
      </div>
    );
  }
  if (theme.arch === "newsroom_split") {
    return (
      <div style={{ position: "absolute", top: topY, right: 36, transform: `translateX(${(1 - slam) * 56}px)`, opacity: op, pointerEvents: "none" }}>
        <div style={{ padding: "10px 24px", borderLeft: `8px solid ${theme.accent}`, backgroundColor: "rgba(15, 23, 42, 0.95)", color: "#FFFFFF", fontFamily: FONT_DISPLAY, fontSize: 36, letterSpacing: "0.05em", textTransform: "uppercase", boxShadow: "0 12px 32px rgba(0,0,0,0.62)" }}>
          {text}
        </div>
      </div>
    );
  }
  if (theme.arch === "vox_editorial") {
    return (
      <div style={{ position: "absolute", top: topY, right: 44, transform: `translateY(${(1 - slam) * -18}px) rotate(-1.2deg)`, opacity: op, pointerEvents: "none" }}>
        <div style={{ padding: "10px 24px", backgroundColor: "#FDE047", color: "#09090B", fontFamily: FONT_DISPLAY, fontSize: 36, letterSpacing: "0.04em", textTransform: "uppercase", border: "3px solid #09090B", boxShadow: "6px 6px 0px #09090B" }}>
          {text}
        </div>
      </div>
    );
  }
  return (
    <div style={{ position: "absolute", top: topY, right: 44, transform: `scale(${1.26 - 0.26 * slam}) rotate(${interpolate(slam, [0, 1], [6, 2.0])}deg)`, opacity: op, pointerEvents: "none" }}>
      <div style={{ padding: "11px 22px", borderRadius: theme.arch === "modern_creator" ? 8 : 14, backgroundColor: theme.accent, color: "#09090B", fontFamily: FONT_DISPLAY, fontSize: 38, letterSpacing: "0.03em", textTransform: "uppercase", boxShadow: theme.arch === "modern_creator" ? "7px 7px 0px #09090B" : `0 14px 36px rgba(0,0,0,0.68)`, border: "2.5px solid #FFFFFF" }}>
        {text}
      </div>
    </div>
  );
};


/* 4 Distinct Motion-Pack Beat Transitions */
const TransitionFXOverlay: React.FC<{ beatIdx: number; theme: ResolvedTheme }> = ({ beatIdx, theme }) => {
  const frame = useCurrentFrame();
  if (beatIdx === 0 || frame > 10) return null;

  if (theme.motionPack === "documentary_drift") {
    const op = interpolate(frame, [0, 3, 10], [0, 0.36, 0], { extrapolateRight: "clamp" });
    const shift = interpolate(frame, [0, 10], [-200, 240], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ pointerEvents: "none", opacity: op, mixBlendMode: theme.isLight ? "multiply" : "screen" }}>
        <div style={{ position: "absolute", inset: -120, transform: `translateX(${shift}px) rotate(-14deg)`, background: `radial-gradient(ellipse 42% 72% at 50% 45%, ${theme.accent} 0%, ${theme.secondary} 36%, transparent 72%)` }} />
      </AbsoluteFill>
    );
  }
  if (theme.motionPack === "cyber_pulse") {
    const sweepY = interpolate(frame, [0, 9], [-180, 1920], { extrapolateRight: "clamp" });
    const op = interpolate(frame, [0, 2, 9], [0, 0.50, 0], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ pointerEvents: "none", opacity: op }}>
        <div style={{ position: "absolute", left: 0, right: 0, top: sweepY, height: 150, background: `linear-gradient(180deg, transparent 0%, ${theme.accentSoft} 45%, ${theme.accent} 50%, ${theme.accentSoft} 55%, transparent 100%)` }} />
      </AbsoluteFill>
    );
  }
  if (theme.motionPack === "brutalist_cut") {
    const wX = interpolate(frame, [0, 7], [1080, -1080], { extrapolateRight: "clamp" });
    const op = interpolate(frame, [0, 2, 7], [0, 0.52, 0], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ pointerEvents: "none", opacity: op }}>
        <div style={{ position: "absolute", top: 0, bottom: 0, left: wX, width: 380, transform: "skewX(-18deg)", backgroundColor: theme.accent }} />
      </AbsoluteFill>
    );
  }
  // editorial_snap: subtle clean shutter flash
  const op = interpolate(frame, [0, 5], [0.22, 0], { extrapolateRight: "clamp" });
  return <AbsoluteFill style={{ pointerEvents: "none", opacity: op, backgroundColor: theme.isLight ? "#0F172A" : "#FFFFFF" }} />;
};

/* Animated Full-Bleed Backdrop (Face-Safe 50% 20% + Light-Paper Support!) */
const AnimatedBackdrop: React.FC<{
  imageUrl: string;
  durationFrames: number;
  motion?: string;
  blurred?: boolean;
  theme: ResolvedTheme;
}> = ({ imageUrl, durationFrames, motion = "zoom_in", blurred = false, theme }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(15, durationFrames);

  // Vox Editorial Light Paper keeps a clean warm editorial desk behind cards/cutaways!
  if (blurred && theme.isLight) {
    return (
      <AbsoluteFill style={{ backgroundColor: "#F3EFE6" }}>
        {imageUrl ? (
          <Img src={resolveMedia(imageUrl)} style={{ width: "100%", height: "100%", objectFit: "cover", opacity: 0.10, filter: "grayscale(65%) blur(18px)" }} />
        ) : null}
      </AbsoluteFill>
    );
  }

  let scale = 1.05;
  let tx = 0;
  let ty = 0;
  if (theme.motionPack === "editorial_snap" || motion === "whip_zoom") {
    const punch = interpolate(frame, [0, 6], [1.18, 1.04], { extrapolateRight: "clamp" });
    const drift = interpolate(frame, [6, dur], [1.04, 1.11], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    scale = frame < 6 ? punch : drift;
  } else if (motion === "zoom_out") {
    scale = interpolate(frame, [0, dur], [1.14, 1.02], { extrapolateRight: "clamp" });
  } else if (motion === "pan_left") {
    scale = 1.12;
    tx = interpolate(frame, [0, dur], [26, -26], { extrapolateRight: "clamp" });
  } else if (motion === "pan_right") {
    scale = 1.12;
    tx = interpolate(frame, [0, dur], [-26, 26], { extrapolateRight: "clamp" });
  } else {
    scale = interpolate(frame, [0, dur], [1.02, 1.12], { extrapolateRight: "clamp" });
  }

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: theme.bgBase }}>
      {imageUrl ? (
        <Img
          src={resolveMedia(imageUrl)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            objectPosition: "50% 22%",
            transform: `scale(${scale}) translate(${tx}px, ${ty}px)`,
            filter: blurred ? "blur(26px) brightness(0.24) saturate(1.18)" : "contrast(1.06) saturate(1.08)",
          }}
        />
      ) : null}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(5,7,14,0.72) 0%, rgba(5,7,14,0.08) 24%, rgba(5,7,14,0.14) 64%, rgba(5,7,14,0.92) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};

/* V6 ZERO-CLIP WEB EVIDENCE OVERLAY (Full Readable Width + Zero Blind Ad-Bar Highlight!) */
const WebEvidenceOverlay: React.FC<{ beat: V2Beat; theme: ResolvedTheme }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(20, beat.duration_frames);
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 205, mass: 0.62 } });
  const sweep = interpolate(frame, [8, 28], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  // Gentle 1.0 -> 1.03 breathe ONLY (never crops left/right headline letters!)
  const gentleScale = interpolate(frame, [0, dur], [1.0, 1.03], { extrapolateRight: "clamp" });

  const hasLiveShot = Boolean(beat.evidence_screenshot_url);
  const domain = beat.article_domain || (beat.publisher ? `${beat.publisher.toLowerCase().replace(/\s+/g, "")}.com` : "verified-report");
  const quote = beat.quote || beat.card_headline || beat.caption_text;
  const hl = beat.highlight_phrase || "";
  let before = quote, match = "", after = "";
  if (hl) {
    const idx = quote.toLowerCase().indexOf(hl.toLowerCase());
    if (idx !== -1) {
      before = quote.slice(0, idx);
      match = quote.slice(idx, idx + hl.length);
      after = quote.slice(idx + hl.length);
    }
  }

  return (
    <div style={{ position: "absolute", top: 190, bottom: 415, left: 36, right: 36, display: "flex", flexDirection: "column", justifyContent: "center", gap: 16, transform: `translateY(${(1 - enter) * 30}px) scale(${0.95 + 0.05 * enter})`, opacity: Math.min(1, frame / 4) }}>
      <div
        style={{
          borderRadius: theme.arch === "modern_creator" ? 14 : 22,
          overflow: "hidden",
          backgroundColor: "#FFFFFF",
          border: theme.isLight ? "3px solid #0F172A" : `2.5px solid ${theme.accent}`,
          boxShadow: theme.arch === "modern_creator" ? `10px 10px 0px ${theme.accent}` : "0 30px 84px rgba(0, 0, 0, 0.56)",
        }}
      >
        {/* Architecture-Adaptive Evidence Header */}
        <div style={{ display: "flex", alignItems: "center", gap: 12, padding: "13px 18px", backgroundColor: theme.arch === "newsroom_split" ? "#B91C1C" : theme.arch === "vox_editorial" ? "#1E293B" : theme.arch === "noir_dossier" ? "#18181B" : theme.arch === "apple_bento" ? "#0B1528" : "#0F172A", borderBottom: `3px solid ${theme.accent}` }}>
          <div style={{ display: "flex", gap: 7 }}>
            <span style={{ width: 11, height: 11, borderRadius: 99, backgroundColor: "#EF4444" }} />
            <span style={{ width: 11, height: 11, borderRadius: 99, backgroundColor: "#F59E0B" }} />
            <span style={{ width: 11, height: 11, borderRadius: 99, backgroundColor: "#10B981" }} />
          </div>
          <div style={{ flex: 1, display: "flex", alignItems: "center", gap: 9, padding: "6px 14px", borderRadius: 999, backgroundColor: "rgba(255,255,255,0.10)", color: "#F1F5F9", fontFamily: FONT_UI, fontSize: 18, fontWeight: 700, overflow: "hidden", whiteSpace: "nowrap" }}>
            {beat.favicon_url ? <Img src={resolveMedia(beat.favicon_url)} style={{ width: 19, height: 19, borderRadius: 4 }} /> : <span style={{ color: "#10B981" }}>🔒</span>}
            <span>{domain}</span>
          </div>
          <span style={{ padding: "4px 10px", borderRadius: 7, backgroundColor: "#DC2626", color: "#fff", fontFamily: FONT_UI, fontSize: 14, fontWeight: 800 }}>
            {hasLiveShot ? "LIVE ARTICLE" : "REPORT"}
          </span>
        </div>

        {/* Body: Full-Width Uncropped Screenshot OR Clean Reader Card */}
        {hasLiveShot ? (
          <div style={{ width: "100%", height: 610, overflow: "hidden", backgroundColor: "#FFFFFF", padding: 10 }}>
            <Img
              src={resolveMedia(beat.evidence_screenshot_url)}
              style={{ width: "100%", height: "100%", objectFit: "contain", objectPosition: "top center", transform: `scale(${gentleScale})`, transformOrigin: "50% 0%" }}
            />
          </div>
        ) : (
          <div style={{ padding: "24px 28px 28px", backgroundColor: "#FAF9F5", color: "#0F172A" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingBottom: 12, marginBottom: 14, borderBottom: "2.5px solid #0F172A" }}>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 32, letterSpacing: "0.06em", color: "#B91C1C", textTransform: "uppercase" }}>
                {beat.publisher || domain}
              </div>
              <div style={{ fontFamily: FONT_UI, fontSize: 17, fontWeight: 700, color: "#475569" }}>
                {beat.article_author ? `By ${beat.article_author}` : (beat.article_date || "VERIFIED DISPATCH")}
              </div>
            </div>
            {beat.card_headline ? (
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 46, lineHeight: 1.08, color: "#09090B", textTransform: "uppercase", marginBottom: 16 }}>
                {beat.card_headline}
              </div>
            ) : null}
            {beat.image_url && !beat.is_fallback_backdrop ? (
              <div style={{ width: "100%", height: 430, borderRadius: 12, overflow: "hidden", marginBottom: 16, border: "1px solid #CBD5E1", backgroundColor: "#0F172A" }}>
                <Img src={resolveMedia(beat.image_url)} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 20%" }} />
              </div>
            ) : null}
            <div style={{ fontFamily: FONT_UI, fontSize: 27, fontWeight: 600, color: "#1E293B", lineHeight: 1.42 }}>
              {before}
              {match ? <span style={{ backgroundImage: `linear-gradient(90deg, #FDE047 ${sweep}%, transparent ${sweep}%)`, padding: "2px 8px", borderRadius: 5, fontWeight: 900, color: "#09090B" }}>{match}</span> : null}
              {after}
            </div>
          </div>
        )}
      </div>

      {/* Highlighted Key Takeaway Card Below Live Screenshot (Highlighter lands on EXACT text, never on blank ads!) */}
      {hasLiveShot && quote ? (
        <div
          style={{
            padding: "20px 24px",
            borderRadius: theme.arch === "modern_creator" ? 12 : 18,
            backgroundColor: theme.isLight ? "#0F172A" : "rgba(10, 15, 26, 0.94)",
            borderLeft: `6px solid ${theme.accent}`,
            boxShadow: "0 18px 46px rgba(0,0,0,0.48)",
            fontFamily: FONT_UI,
            fontSize: 26,
            fontWeight: 700,
            color: "#F8FAFC",
            lineHeight: 1.38,
          }}
        >
          “{before}
          {match ? <span style={{ backgroundImage: `linear-gradient(90deg, #FDE047 ${sweep}%, transparent ${sweep}%)`, color: "#09090B", padding: "1px 8px", borderRadius: 5, fontWeight: 900 }}>{match}</span> : null}
          {after}”
        </div>
      ) : null}
    </div>
  );
};

/* V6.2 ZERO-CROP ASPECT-RATIO ADAPTIVE PHOTO FRAME (4 Distinct Pro Templates — Zero Cut-Off Faces/Planes!) */
const getBeatAspect = (beat: V2Beat): number => {
  if (typeof beat.image_aspect === "number" && beat.image_aspect > 0.35 && beat.image_aspect < 3.5) {
    return beat.image_aspect;
  }
  return beat.is_landscape ? 1.72 : 0.5625;
};

const EditorialPhotoFrame: React.FC<{ beat: V2Beat; theme: ResolvedTheme; isHook: boolean }> = ({ beat, theme, isHook }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(15, beat.duration_frames);
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 205, mass: 0.62 } });
  // Gentle 1.00 -> 1.035 breathe ONLY so subjects near photo edges NEVER get pushed outside the frame!
  const innerZoom = interpolate(frame, [0, dur], [1.01, 1.09], { extrapolateRight: "clamp" });

  const aspect = getBeatAspect(beat);
  const clampedRatio = Math.max(1.0, Math.min(1.92, aspect));
  const isCinemaStrip = theme.arch === "fullbleed_kinetic" || theme.arch === "newsroom_split";
  const isVox = theme.arch === "vox_editorial";
  const isBrutal = theme.arch === "modern_creator";
  const isGlassViewport = false;

  const sidePad = isCinemaStrip ? 0 : 24;
  const innerW = 1080 - sidePad * 2 - (isVox ? 32 : 0);
  // Exact aspect-matched height -> 16:9 gets ~564px (0% horizontal loss!), 4:3 gets ~735px, 1:1 gets ~760px!
  const rawPhotoH = Math.round(innerW / clampedRatio);
  const maxPhotoH = isHook ? 760 : 880;
  const photoH = Math.max(620, Math.min(maxPhotoH, rawPhotoH));
  const hasCap = !isHook && Boolean(beat.photo_caption);
  const totalH = photoH + (isGlassViewport ? 48 : 0) + (hasCap ? 74 : 0);

  // Vertically balance inside safe visual stage [210..1330] so zero awkward voids & zero caption overlap!
  const frameTop = isHook ? 305 : Math.max(225, Math.round(215 + (1110 - totalH) * 0.42));
  const frameRot = isVox ? -1.1 : isBrutal ? 0.9 : 0;
  const fitMode: "contain" | "cover" = aspect > 1.95 ? "contain" : "cover";

  const ambientZoom = interpolate(frame, [0, dur], [1.14, 1.24], { extrapolateRight: "clamp" });
  const flashOp = interpolate(frame, [0, 4], [0.18, 0], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill data-fx="v147-editorial-ambient">
      <AbsoluteFill style={{ overflow: "hidden" }}>
        <Img src={resolveMedia(beat.image_url)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "blur(22px) brightness(0.64) saturate(1.26)", transform: `scale(${ambientZoom})` }} />
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(5,7,14,0.42) 0%, rgba(5,7,14,0.08) 38%, rgba(5,7,14,0.12) 66%, rgba(5,7,14,0.64) 100%)" }} />
      </AbsoluteFill>
    <div
      style={{
        position: "absolute",
        top: frameTop,
        left: sidePad,
        right: sidePad,
        display: "flex",
        flexDirection: "column",
        gap: 14,
        transform: `perspective(1150px) translateX(${(1 - enter) * (((beat.beat_id || 1) % 2 === 0 ? 1 : -1) * 95)}px) translateY(${(1 - enter) * 26 + Math.sin(frame / 16) * 4}px) rotateY(${(1 - enter) * (((beat.beat_id || 1) % 2 === 0 ? -1 : 1) * 7)}deg) rotate(${frameRot + Math.sin(frame / 28) * 0.35}deg) scale(${0.93 + 0.07 * enter})`,
        opacity: Math.min(1, frame / 4),
      }}
    >
      {/* Vox Editorial Masking Tape */}
      {isVox && !isHook ? (
        <div style={{ position: "absolute", top: -16, left: "50%", marginLeft: -82, width: 164, height: 32, backgroundColor: "rgba(253, 224, 71, 0.82)", transform: "rotate(-2.2deg)", zIndex: 6, boxShadow: "0 4px 10px rgba(0,0,0,0.16)" }} />
      ) : null}

      {/* Frame Container */}
      <div
        style={{
          width: "100%",
          borderRadius: isCinemaStrip ? 0 : isVox ? 8 : isBrutal ? 14 : 24,
          overflow: "hidden",
          padding: isVox ? 16 : 0,
          backgroundColor: isVox ? "#FFFFFF" : "#080C16",
          border: isCinemaStrip ? "none" : isVox ? "3px solid #0F172A" : isBrutal ? `3px solid ${theme.accent}` : `2px solid ${theme.cardBorder}`,
          borderTop: isCinemaStrip ? `4px solid ${theme.accent}` : undefined,
          borderBottom: isCinemaStrip ? `4px solid ${theme.secondary}` : undefined,
          boxShadow: isBrutal ? `11px 11px 0px ${theme.secondary}` : "0 28px 80px rgba(0, 0, 0, 0.56)",
          position: "relative",
        }}
      >
        {/* Apple Bento / Noir Dossier Viewport Top Strip */}
        {isGlassViewport ? (
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "11px 18px", backgroundColor: "rgba(15, 23, 42, 0.96)", borderBottom: `1px solid ${theme.cardBorder}` }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <span style={{ width: 9, height: 9, borderRadius: 99, backgroundColor: theme.accent }} />
              <span style={{ fontFamily: FONT_UI, fontSize: 16, fontWeight: 800, color: "#E2E8F0", letterSpacing: "0.08em", textTransform: "uppercase" }}>
                {(beat.source_badge && !beat.source_badge.includes("WEB ARCHIVE") ? beat.source_badge : "VISUAL ARCHIVE")}
              </span>
            </div>
            <span style={{ fontFamily: FONT_UI, fontSize: 15, fontWeight: 700, color: "#94A3B8" }}>HD ARCHIVE</span>
          </div>
        ) : null}

        {/* Exact Aspect-Matched Image Viewport */}
        <div style={{ width: "100%", height: photoH, overflow: "hidden", position: "relative", backgroundColor: "#060912" }}>
          <Img
            src={resolveMedia(beat.image_url)}
            style={{
              width: "100%",
              height: "100%",
              objectFit: fitMode,
              objectPosition: "50% 24%",
              transform: `scale(${innerZoom})`,
            }}
          />
          {beat.archetype === "spotlight_anatomy" ? (
            <svg
              data-fx="v160-spotlight-reticle"
              viewBox="0 0 800 500"
              style={{ position: "absolute", inset: 0, width: "100%", height: "100%", pointerEvents: "none" }}
            >
              <g transform={`translate(400, 225) rotate(${frame * 1.4})`}>
                <circle r={72 + Math.sin(frame / 7) * 5} fill="none" stroke={theme.accent} strokeWidth="3.5" strokeDasharray="16 10" opacity="0.92" />
                <circle r="44" fill="none" stroke="#FFFFFF" strokeWidth="2" opacity="0.65" />
              </g>
              <line x1="315" y1="225" x2="352" y2="225" stroke={theme.accent} strokeWidth="3" />
              <line x1="448" y1="225" x2="485" y2="225" stroke={theme.accent} strokeWidth="3" />
              <line x1="400" y1="140" x2="400" y2="177" stroke={theme.accent} strokeWidth="3" />
              <line x1="400" y1="273" x2="400" y2="310" stroke={theme.accent} strokeWidth="3" />
              <line x1="458" y1="172" x2="555" y2="108" stroke={theme.accent} strokeWidth="3" />
              <rect x="555" y="76" width="218" height="44" rx="10" fill="rgba(6,10,20,0.88)" stroke={theme.accent} strokeWidth="2.5" />
              <text x="664" y="104" textAnchor="middle" fill="#FFFFFF" fontSize="18" fontWeight="900" fontFamily={FONT_UI}>
                {(beat.sim_label || beat.kinetic_callout || "KEY FOCUS").slice(0, 18).toUpperCase()}
              </text>
            </svg>
          ) : null}
          {!isGlassViewport && beat.source_badge && !beat.source_badge.includes("WEB ARCHIVE") && !/\.(com|co\.uk|net|org|in|info)\b/i.test(beat.source_badge) ? (
            <div style={{ position: "absolute", top: 14, left: 16, padding: "6px 14px", borderRadius: isBrutal ? 6 : 999, backgroundColor: "rgba(9, 11, 18, 0.86)", border: `1.5px solid ${theme.accent}`, color: "#F8FAFC", fontFamily: FONT_UI, fontSize: 16, fontWeight: 800, letterSpacing: "0.07em" }}>
              {beat.source_badge}
            </div>
          ) : null}
        </div>
      </div>

      {/* Balanced Caption / Context Plaque Below Frame */}
      {hasCap ? (
        <div style={{ alignSelf: "center", padding: "10px 24px", borderRadius: isVox || isBrutal ? 8 : 999, backgroundColor: isVox ? "#0F172A" : theme.cardBg, border: `1.5px solid ${theme.cardBorder}`, color: isVox ? "#FFFFFF" : theme.ink, fontFamily: FONT_UI, fontSize: 22, fontWeight: 800, letterSpacing: "0.06em", textTransform: "uppercase", boxShadow: "0 10px 28px rgba(0,0,0,0.34)" }}>
          {beat.photo_caption}
        </div>
      ) : null}
    </div>
      <AbsoluteFill style={{ backgroundColor: "#FFFFFF", pointerEvents: "none", opacity: flashOp }} />
    </AbsoluteFill>
  );
};

/* Real Moving Video Clip Layer */
const RealVideoClipLayer: React.FC<{ beat: V2Beat; theme: ResolvedTheme; isHook: boolean }> = ({ beat, theme, isHook }) => {
  const frame = useCurrentFrame();
  const src = resolveMedia(beat.video_url);
  if (!src) return null;

  const isCodedStudio = beat.archetype === "manim_explainer" || beat.archetype === "blender_3d_scene";
  if (isCodedStudio) {
    // Crisp 1:1 uncropped playback for Manim CE & Blender 5.3.1 studio MP4s (zero zoom crop, zero dark crush!)
    return (
      <AbsoluteFill style={{ backgroundColor: "#071122" }}>
        <Video src={src} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(5,7,14,0.0) 0%, rgba(5,7,14,0.0) 76%, rgba(5,7,14,0.72) 100%)", pointerEvents: "none" }} />
      </AbsoluteFill>
    );
  }

  // Full-bleed 9:16 documentary B-roll (zero tacky yellow border box on blurry backdrop!)
  const zScale = isHook
    ? interpolate(frame, [0, 16], [1.10, 1.02], { extrapolateRight: "clamp" })
    : interpolate(frame, [0, 140], [1.02, 1.08], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill>
      <Video src={src} muted style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zScale})`, filter: "contrast(1.06) saturate(1.08)" }} />
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(5,7,14,0.60) 0%, rgba(5,7,14,0.08) 24%, rgba(5,7,14,0.12) 70%, rgba(5,7,14,0.88) 100%)", pointerEvents: "none" }} />
    </AbsoluteFill>
  );
};

/* 3D Magazine Real-Photo Collage */
const NewsCollageOverlay: React.FC<{ beat: V2Beat; theme: ResolvedTheme; isHook: boolean }> = ({ beat, theme, isHook }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(20, beat.duration_frames);
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 205, mass: 0.62 } });
  const innerScale = interpolate(frame, [0, dur], [1.02, 1.11], { extrapolateRight: "clamp" });

  const ambientScale = interpolate(frame, [0, dur], [1.14, 1.24], { extrapolateRight: "clamp" });
  const flashOp = interpolate(frame, [0, 4], [0.20, 0], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill data-fx="v146-ambient-backdrop">
      <AbsoluteFill style={{ overflow: "hidden" }}>
        <Img src={resolveMedia(beat.image_url)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "blur(22px) brightness(0.62) saturate(1.26)", transform: `scale(${ambientScale})` }} />
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(5,7,14,0.68) 0%, rgba(5,7,14,0.18) 38%, rgba(5,7,14,0.22) 66%, rgba(5,7,14,0.88) 100%)" }} />
      </AbsoluteFill>
    <div style={{ position: "absolute", top: isHook ? 295 : 195, left: 26, right: 26, transform: `rotate(${interpolate(enter, [0, 1], [-2.8, -0.7])}deg) scale(${0.93 + 0.07 * enter})`, opacity: Math.min(1, frame / 4) }}>
      <div style={{ position: "absolute", inset: 8, transform: "translate(12px, 14px) rotate(1.6deg)", borderRadius: 20, backgroundColor: theme.accent, opacity: theme.isLight ? 0.85 : 0.45 }} />
      <div style={{ position: "relative", borderRadius: 20, overflow: "hidden", backgroundColor: "#0B0F1A", border: theme.isLight ? "3px solid #0F172A" : "3px solid rgba(255,255,255,0.88)", boxShadow: "0 30px 84px rgba(0,0,0,0.52)" }}>
        <div style={{ width: "100%", height: Math.max(760, Math.min(920, Math.round(994 / Math.max(1.15, Math.min(1.9, getBeatAspect(beat)))))), overflow: "hidden", position: "relative" }}>
          <Img src={resolveMedia(beat.image_url)} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 20%", transform: `scale(${innerScale})` }} />
          {beat.source_badge && !beat.source_badge.includes("WEB ARCHIVE") ? (
            <div style={{ position: "absolute", top: 18, left: 18, padding: "8px 16px", borderRadius: 999, backgroundColor: "rgba(9,11,18,0.88)", border: `1.5px solid ${theme.accent}`, color: "#FFFFFF", fontFamily: FONT_UI, fontSize: 18, fontWeight: 800, letterSpacing: "0.08em" }}>
              {beat.source_badge}
            </div>
          ) : null}
          {beat.brand_logos && beat.brand_logos.length > 0 ? (
            <div style={{ position: "absolute", bottom: 18, right: 18, padding: "10px 16px", borderRadius: 16, backgroundColor: "rgba(248,250,252,0.96)", display: "flex", alignItems: "center", gap: 12, boxShadow: "0 12px 28px rgba(0,0,0,0.45)" }}>
              {beat.brand_logos.slice(0, 2).map((lg, i) => (
                <Img key={i} src={resolveMedia(lg.url)} style={{ height: 32, maxWidth: 94, objectFit: "contain" }} />
              ))}
            </div>
          ) : null}
        </div>
        {beat.photo_caption ? (
          <div style={{ padding: "16px 24px", backgroundColor: theme.isLight ? "#0F172A" : theme.cardBg, borderTop: `3px solid ${theme.accent}`, fontFamily: FONT_DISPLAY, fontSize: 34, color: "#FFFFFF", letterSpacing: "0.03em", textTransform: "uppercase", textAlign: "center" }}>
            {beat.photo_caption}
          </div>
        ) : null}
      </div>
    </div>
      <AbsoluteFill style={{ backgroundColor: "#FFFFFF", pointerEvents: "none", opacity: flashOp }} />
    </AbsoluteFill>
  );
};

/* Balanced Spec Grid (ZERO empty 4th tile! Handles 2, 3, or 4 items cleanly!) */
const SpecGridOverlay: React.FC<{ beat: V2Beat; theme: ResolvedTheme }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const items = (beat.spec_items || []).slice(0, 4);

  return (
    <div style={{ position: "absolute", top: 195, bottom: 420, left: 46, right: 46, display: "flex", flexDirection: "column", justifyContent: "center", gap: 22 }}>
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
        <div style={{ padding: "7px 20px", borderRadius: 999, backgroundColor: theme.isLight ? "#0F172A" : theme.accentSoft, border: `1.5px solid ${theme.accent}`, color: theme.isLight ? "#FFFFFF" : theme.accent, fontFamily: FONT_UI, fontSize: 20, fontWeight: 800, letterSpacing: "0.1em", textTransform: "uppercase" }}>
          {beat.eyebrow || "KEY BREAKDOWN"}
        </div>
        {beat.card_headline ? (
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 56, color: theme.ink, textAlign: "center", textTransform: "uppercase", lineHeight: 1.05 }}>
            {beat.card_headline}
          </div>
        ) : null}
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 18 }}>
        {items.map((it, idx) => {
          const pop = spring({ frame: Math.max(0, frame - idx * 5), fps, config: { damping: 14, stiffness: 210, mass: 0.6 } });
          const spanFull = items.length === 3 && idx === 0;
          return (
            <div
              key={idx}
              style={{
                gridColumn: spanFull ? "1 / -1" : undefined,
                padding: "32px 24px",
                borderRadius: theme.arch === "modern_creator" ? 14 : 24,
                backgroundColor: theme.cardBg,
                border: idx === 0 ? `2.5px solid ${theme.accent}` : `1.5px solid ${theme.cardBorder}`,
                boxShadow: theme.arch === "modern_creator" ? `7px 7px 0px ${theme.accent}` : "0 20px 56px rgba(0,0,0,0.34)",
                transform: `translateY(${(1 - pop) * 30}px) scale(${0.92 + 0.08 * pop})`,
                opacity: Math.min(1, Math.max(0, (frame - idx * 4) / 5)),
                display: "flex",
                flexDirection: "column",
                gap: 10,
              }}
            >
              <div style={{ fontFamily: FONT_UI, fontSize: 21, fontWeight: 800, color: theme.inkMuted, letterSpacing: "0.08em", textTransform: "uppercase" }}>{it.label}</div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 54, color: idx % 2 === 0 ? (theme.isLight ? "#B91C1C" : theme.accent) : theme.ink, lineHeight: 1.05 }}>{it.value}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

/* Chronological Timeline Cascade */
const TimelineRevealOverlay: React.FC<{ beat: V2Beat; theme: ResolvedTheme }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const items = (beat.timeline_items || []).slice(0, 4);
  const lineH = interpolate(frame, [4, 30], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <div style={{ position: "absolute", top: 195, bottom: 420, left: 42, right: 42, display: "flex", flexDirection: "column", justifyContent: "center" }}>
      <div style={{ padding: "38px 34px", borderRadius: theme.arch === "modern_creator" ? 14 : 26, backgroundColor: theme.cardBg, border: `2.5px solid ${theme.cardBorder}`, boxShadow: "0 28px 80px rgba(0, 0, 0, 0.45)", display: "flex", flexDirection: "column", gap: 22 }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ padding: "7px 18px", borderRadius: 999, backgroundColor: theme.isLight ? "#0F172A" : theme.accentSoft, color: theme.isLight ? "#FFFFFF" : theme.accent, fontFamily: FONT_UI, fontSize: 19, fontWeight: 900, letterSpacing: "0.10em", textTransform: "uppercase" }}>
            {beat.eyebrow || "THE PLAYBOOK"}
          </div>
          <div style={{ fontFamily: FONT_UI, fontSize: 17, fontWeight: 800, color: theme.inkMuted, letterSpacing: "0.08em" }}>STEP BY STEP</div>
        </div>
        {beat.card_headline ? <div style={{ fontFamily: FONT_DISPLAY, fontSize: 52, color: theme.ink, lineHeight: 1.05, textTransform: "uppercase" }}>{beat.card_headline}</div> : null}
        <div style={{ position: "relative", display: "flex", flexDirection: "column", gap: 18, paddingLeft: 44 }}>
          <div style={{ position: "absolute", left: 16, top: 20, width: 5, height: `${lineH}%`, maxHeight: "calc(100% - 40px)", borderRadius: 99, background: `linear-gradient(180deg, ${theme.accent}, ${theme.secondary})` }} />
          {items.map((it, idx) => {
            const pop = spring({ frame: Math.max(0, frame - idx * 9), fps, config: { damping: 14, stiffness: 205, mass: 0.62 } });
            const stepNum = String(idx + 1).padStart(2, "0");
            return (
              <div key={idx} style={{ position: "relative", padding: "18px 22px", borderRadius: 18, backgroundColor: theme.isLight ? "rgba(15,23,42,0.05)" : "rgba(255,255,255,0.06)", border: idx === items.length - 1 ? `2px solid ${theme.accent}` : `1.5px solid ${theme.cardBorder}`, transform: `translateX(${(1 - pop) * 36}px)`, opacity: Math.min(1, Math.max(0, (frame - idx * 8) / 5)) }}>
                <div style={{ position: "absolute", left: -44, top: "50%", marginTop: -18, width: 36, height: 36, borderRadius: 999, backgroundColor: idx === items.length - 1 ? theme.accent : theme.secondary, color: "#09090B", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_DISPLAY, fontSize: 20, boxShadow: "0 4px 14px rgba(0,0,0,0.35)" }}>{stepNum}</div>
                <div style={{ fontFamily: FONT_UI, fontSize: 19, fontWeight: 900, color: theme.accent, letterSpacing: "0.08em", textTransform: "uppercase" }}>{it.year}</div>
                <div style={{ fontFamily: FONT_DISPLAY, fontSize: 36, color: theme.ink, lineHeight: 1.12, marginTop: 2, textTransform: "uppercase" }}>{it.label}</div>
                
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};

/* Press Newspaper Headline Cutout */
const HeadlineCutoutOverlay: React.FC<{ beat: V2Beat; theme: ResolvedTheme }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 210, mass: 0.62 } });
  const sweep = interpolate(frame, [9, 28], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  const hasPhoto = Boolean(beat.image_url && !beat.is_fallback_backdrop);
  const hlText = (beat.card_headline || beat.quote || "BREAKING REPORT").trim();
  const rawDeck = (beat.quote || beat.caption_text || "").trim();
  const hlNorm = hlText.toLowerCase().replace(/[^a-z0-9\s]/g, "").trim();
  const deckNorm = rawDeck.toLowerCase().replace(/[^a-z0-9\s]/g, "").trim();
  const isDupDeck = hlNorm.length >= 12 && (deckNorm.startsWith(hlNorm.slice(0, Math.min(22, hlNorm.length))) || hlNorm.startsWith(deckNorm.slice(0, Math.min(22, deckNorm.length))));
  const deckText = rawDeck && !isDupDeck ? rawDeck : "";

  const phrase = beat.highlight_phrase || "";
  let before = hlText, match = "", after = "";
  if (phrase) {
    const idx = hlText.toLowerCase().indexOf(phrase.toLowerCase());
    if (idx !== -1) {
      before = hlText.slice(0, idx);
      match = hlText.slice(idx, idx + phrase.length);
      after = hlText.slice(idx + phrase.length);
    }
  }

  const isGlass = theme.arch === "apple_bento";
  const isNoir = theme.arch === "noir_dossier";
  const isNewsroom = theme.arch === "newsroom_split";
  const isArena = theme.arch === "fullbleed_kinetic";
  const isBrutal = theme.arch === "modern_creator";

  // Distinct visual skin per architecture (ZERO repetitive cream newspaper!)
  const cardBg = isGlass
    ? "rgba(9, 16, 32, 0.90)"
    : isNoir
      ? "rgba(11, 11, 16, 0.95)"
      : isNewsroom
        ? "rgba(12, 17, 29, 0.95)"
        : isArena
          ? "linear-gradient(145deg, rgba(9,16,34,0.96) 0%, rgba(16,24,48,0.94) 100%)"
          : isBrutal
            ? "#0F172A"
            : "#FBF8F1";
  const isDarkCard = isGlass || isNoir || isNewsroom || isArena || isBrutal;
  const inkMain = isDarkCard ? "#F8FAFC" : "#09090B";
  const inkDeck = isDarkCard ? "#CBD5E1" : "#1F2937";
  const pubColor = isDarkCard ? theme.accent : "#B91C1C";
  const borderRule = isGlass
    ? `2px solid ${theme.accentSoft}`
    : isNoir
      ? `2px solid ${theme.accent}`
      : isBrutal
        ? `3px solid ${theme.accent}`
        : isDarkCard
          ? `2px solid rgba(255,255,255,0.18)`
          : "2.5px solid #111827";
  const cardRadius = isGlass ? 28 : isBrutal ? 10 : isArena ? 20 : isNewsroom ? 8 : 16;
  const cardShadow = isBrutal
    ? `12px 12px 0px ${theme.accent}`
    : isGlass
      ? `0 28px 90px rgba(0,0,0,0.58), 0 0 38px ${theme.accentSoft}`
      : "0 28px 80px rgba(0,0,0,0.52)";
  const badgeLabel = isNoir
    ? (beat.article_date || "CASE FILE")
    : isGlass
      ? (beat.article_date || "TECH BRIEF")
      : isNewsroom
        ? (beat.article_date || "LIVE DESK")
        : isArena
          ? (beat.article_date || (theme.topicMood === "sports_arena" ? "MATCH REPORT" : "DEEP DIVE"))
          : (beat.article_date || "DISPATCH");
  const rotDeg = isGlass || isNewsroom ? 0 : isNoir ? 0 : isBrutal ? 0.6 : interpolate(enter, [0, 1], [-3.0, hasPhoto ? -0.6 : -0.4]);

  return (
    <div style={{ position: "absolute", top: 195, bottom: 420, left: 42, right: 42, display: "flex", flexDirection: "column", justifyContent: "center" }}>
      <div style={{ transform: `translateY(${(1 - enter) * 36}px) rotate(${rotDeg}deg) scale(${0.93 + 0.07 * enter})`, opacity: Math.min(1, frame / 4) }}>
        <div style={{ padding: hasPhoto ? "30px 32px 32px" : "44px 38px 46px", borderRadius: cardRadius, background: cardBg, color: inkMain, border: borderRule, borderTop: isGlass ? `5px solid ${theme.accent}` : isNewsroom ? `14px solid #DC2626` : `12px solid ${theme.secondary}`, boxShadow: cardShadow, backdropFilter: isGlass ? "blur(18px)" : undefined }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingBottom: 14, marginBottom: 20, borderBottom: isDarkCard ? `1.5px solid ${theme.cardBorder}` : "3px double #1F2937" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              {beat.favicon_url ? <Img src={resolveMedia(beat.favicon_url)} style={{ width: 26, height: 26, borderRadius: 6 }} /> : null}
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 30, letterSpacing: "0.08em", color: pubColor }}>{(beat.publisher || "SPECIAL BRIEF").toUpperCase()}</div>
            </div>
            <div style={{ padding: "6px 14px", borderRadius: isGlass ? 999 : 6, backgroundColor: isNewsroom ? "#DC2626" : isDarkCard ? theme.accent : "#111827", color: isNewsroom ? "#FFFFFF" : isDarkCard ? "#09090B" : "#FEF08A", fontFamily: FONT_UI, fontSize: 16, fontWeight: 900, letterSpacing: "0.06em" }}>{badgeLabel}</div>
          </div>
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: hasPhoto ? 52 : 64, lineHeight: 1.09, textTransform: "uppercase", color: inkMain }}>
            {before}
            {match ? <span style={{ backgroundImage: isDarkCard ? `linear-gradient(90deg, ${theme.accentSoft} ${sweep}%, transparent ${sweep}%)` : `linear-gradient(90deg, #FDE047 ${sweep}%, transparent ${sweep}%)`, color: isDarkCard ? theme.accent : "#09090B", padding: "0 8px", borderRadius: 4 }}>{match}</span> : null}
            {after}
          </div>
          {hasPhoto ? (
            <div style={{ marginTop: 22, width: "100%", height: 470, borderRadius: isGlass ? 18 : 12, overflow: "hidden", border: isDarkCard ? `1.5px solid ${theme.cardBorder}` : "1.5px solid #CBD5E1", backgroundColor: "#0F172A" }}>
              <Img src={resolveMedia(beat.image_url)} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 20%" }} />
            </div>
          ) : deckText ? (
            <div style={{ marginTop: 26, paddingLeft: 20, borderLeft: `6px solid ${theme.accent}`, fontFamily: FONT_UI, fontSize: 31, fontWeight: 700, lineHeight: 1.38, color: inkDeck }}>
              {deckText}
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
};

/* Dual-Brand VS Showcase */
const BrandCollageOverlay: React.FC<{ beat: V2Beat; theme: ResolvedTheme }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 205, mass: 0.62 } });
  const stampPop = spring({ frame: Math.max(0, frame - 12), fps, config: { damping: 11, stiffness: 250, mass: 0.55 } });
  const logos = beat.brand_logos || [];
  const names = beat.brand_names || ["BRAND A", "BRAND B"];
  const rawItems = logos.length >= 2 ? logos : names.map((n) => ({ name: n, url: "" }));
  const items = rawItems.slice(0, 4);
  const cols = items.length === 3 ? "1fr 1fr 1fr" : "1fr 1fr";
  const cardH = items.length >= 3 ? 280 : 340;
  const isGlass = theme.arch === "apple_bento" || theme.arch === "noir_dossier";

  return (
    <div style={{ position: "absolute", top: 195, bottom: 420, left: 42, right: 42, display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center", gap: 26 }}>
      {beat.eyebrow ? (
        <div style={{ padding: "7px 20px", borderRadius: 999, backgroundColor: theme.isLight ? "#0F172A" : theme.accentSoft, color: theme.isLight ? "#FFFFFF" : theme.accent, fontFamily: FONT_UI, fontSize: 20, fontWeight: 900, letterSpacing: "0.1em", textTransform: "uppercase", opacity: Math.min(1, frame / 4) }}>
          {beat.eyebrow}
        </div>
      ) : null}
      {beat.card_headline ? (
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 58, color: theme.ink, textAlign: "center", lineHeight: 1.04, textTransform: "uppercase", transform: `translateY(${(1 - enter) * 24}px)`, opacity: Math.min(1, frame / 5) }}>
          {beat.card_headline}
        </div>
      ) : null}
      <div style={{ display: "grid", gridTemplateColumns: cols, gap: 18, width: "100%" }}>
        {items.map((item, idx) => {
          const pop = spring({ frame: Math.max(0, frame - idx * 5), fps, config: { damping: 13, stiffness: 215, mass: 0.6 } });
          return (
            <div
              key={idx}
              style={{
                height: cardH,
                borderRadius: theme.arch === "modern_creator" ? 14 : 24,
                backgroundColor: "#FFFFFF",
                border: `3px solid ${idx === 0 ? theme.accent : idx === 1 ? theme.secondary : "#CBD5E1"}`,
                boxShadow: isGlass ? `0 22px 58px rgba(0,0,0,0.48), 0 0 22px ${theme.accentSoft}` : "0 20px 52px rgba(0,0,0,0.34)",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                gap: 16,
                padding: 20,
                transform: `translateY(${(1 - pop) * 38}px) scale(${0.88 + 0.12 * pop})`,
                opacity: Math.min(1, Math.max(0, (frame - idx * 3) / 5)),
              }}
            >
              {item.url ? (
                <Img src={resolveMedia(item.url)} style={{ maxWidth: items.length === 3 ? 170 : 230, maxHeight: 120, objectFit: "contain" }} />
              ) : (
                <div style={{ fontFamily: FONT_DISPLAY, fontSize: items.length === 3 ? 42 : 54, color: "#0F172A", textAlign: "center", lineHeight: 1.02 }}>{item.name.toUpperCase()}</div>
              )}
              <div style={{ fontFamily: FONT_UI, fontSize: items.length === 3 ? 20 : 23, fontWeight: 900, color: "#334155", textTransform: "uppercase", textAlign: "center" }}>{item.name}</div>
            </div>
          );
        })}
      </div>
      {beat.kinetic_callout ? (
        <div style={{ marginTop: 4, padding: "12px 30px", borderRadius: 12, backgroundColor: theme.accent, color: "#09090B", fontFamily: FONT_DISPLAY, fontSize: 42, letterSpacing: "0.05em", textTransform: "uppercase", border: "3px solid #09090B", boxShadow: "0 14px 36px rgba(0,0,0,0.42)", transform: `scale(${1.28 - 0.28 * stampPop}) rotate(-2deg)`, opacity: Math.min(1, Math.max(0, (frame - 10) / 5)) }}>
          {beat.kinetic_callout}
        </div>
      ) : null}
    </div>
  );
};

/* Vector World Map */
const projectMiller = (lon: number, lat: number): [number, number] => {
  const x = ((lon + 170) / 350) * 900;
  const latC = Math.max(-56, Math.min(78, lat));
  const rad = (latC * Math.PI) / 180;
  const my = 1.25 * Math.log(Math.tan(Math.PI / 4 + 0.4 * rad));
  const myMax = 1.25 * Math.log(Math.tan(Math.PI / 4 + 0.4 * ((78 * Math.PI) / 180)));
  const myMin = 1.25 * Math.log(Math.tan(Math.PI / 4 + 0.4 * ((-56 * Math.PI) / 180)));
  const y = ((myMax - my) / (myMax - myMin)) * 480;
  return [x, y];
};
const GEO_HUBS: Record<string, [number, number]> = {
  INDIA: [78.9, 22.5], MUMBAI: [72.87, 19.07], DELHI: [77.2, 28.6], GUJARAT: [71.2, 22.3],
  LADAKH: [77.6, 34.15], BENGALURU: [77.59, 12.97], TAIWAN: [121.0, 23.7], CHINA: [104.2, 35.8],
  JAPAN: [138.2, 36.2], KOREA: [127.8, 36.5], SINGAPORE: [103.8, 1.35], DUBAI: [55.27, 25.2],
  UAE: [54.3, 24.4], SAUDI: [45.0, 24.0], ISRAEL: [34.8, 31.5], RUSSIA: [95.0, 60.0],
  EUROPE: [12.0, 49.0], GERMANY: [10.4, 51.1], FRANCE: [2.2, 46.2], UK: [-1.5, 52.5],
  USA: [-98.5, 39.5], AMERICA: [-98.5, 39.5], AUSTRALIA: [133.7, -25.2], GLOBAL: [25.0, 24.0],
};
const pickLatLon = (label: string, fallback: [number, number]): [number, number] => {
  const up = String(label || "").toUpperCase();
  for (const k of Object.keys(GEO_HUBS)) { if (up.includes(k)) return GEO_HUBS[k]; }
  return fallback;
};

const MapZoomOverlay: React.FC<{ beat: V2Beat; theme: ResolvedTheme }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(24, beat.duration_frames);
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 160, mass: 0.7 } });
  const arcProgress = interpolate(frame, [6, Math.min(48, dur - 6)], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  const V24_CITY_COORDS: Record<string, [number, number]> = {
    "NEW DELHI": [77.21, 28.61], "DELHI": [77.21, 28.61], "INDIA": [78.96, 21.5],
    "MUMBAI": [72.88, 19.08], "BENGALURU": [77.59, 12.97], "TOKYO": [139.69, 35.69],
    "JAPAN": [138.25, 36.2], "ISLAMABAD": [73.05, 33.68], "PAKISTAN": [69.35, 30.37],
    "BEIJING": [116.4, 39.9], "CHINA": [104.2, 35.86], "WASHINGTON": [-77.03, 38.9],
    "USA": [-95.7, 37.1], "UNITED STATES": [-95.7, 37.1], "INDO-PACIFIC": [115.0, 14.0],
    "SINGAPORE": [103.82, 1.35], "ASIA": [100.6, 28.0], "TAIWAN": [121.0, 23.7],
    "MOSCOW": [37.62, 55.75], "RUSSIA": [105.3, 61.5], "DUBAI": [55.27, 25.2],
    "LONDON": [-0.12, 51.5], "EUROPE": [15.2, 50.1], "AUSTRALIA": [133.7, -25.2],
  };
  const fromLbl = String(beat.map_from || "NEW DELHI").trim().toUpperCase();
  const toLbl = String(beat.map_to || "INDO-PACIFIC").trim().toUpperCase();
  const resolveLL = (name: string, fb: [number, number]): [number, number] => {
    for (const [k, v] of Object.entries(V24_CITY_COORDS)) {
      if (name === k || name.includes(k)) return v;
    }
    return pickLatLon(name, fb);
  };
  const ll1 = resolveLL(fromLbl, [77.21, 28.61]);
  const ll2 = resolveLL(toLbl, [138.25, 36.2]);
  const [x1, y1] = projectMiller(ll1[0], ll1[1]);
  const [x2, y2] = projectMiller(ll2[0], ll2[1]);
  const midX = (x1 + x2) / 2, midY = (y1 + y2) / 2;
  const span = Math.max(Math.abs(x2 - x1), Math.abs(y2 - y1) * 1.45, 115);
  const targetScale = Math.max(1.45, Math.min(3.1, 590 / span));
  const curScale = interpolate(frame, [0, dur], [Math.max(1.15, targetScale * 0.80), targetScale], { extrapolateRight: "clamp" });
  const camTx = 450 - midX * curScale, camTy = 265 - midY * curScale;
  const cx = (x1 + x2) / 2, cy = Math.min(y1, y2) - Math.min(115, span * 0.38);
  const approxLen = Math.hypot(x2 - x1, y2 - y1) * 1.45 + 80;

  // Flying electric spark orb along quadratic Bezier arc
  const t = arcProgress;
  const sparkX = (1 - t) * (1 - t) * x1 + 2 * (1 - t) * t * cx + t * t * x2;
  const sparkY = (1 - t) * (1 - t) * y1 + 2 * (1 - t) * t * cy + t * t * y2;
  const pulse1 = (frame % 26) / 26;
  const pulse2 = ((frame + 13) % 26) / 26;
  const scanY = ((frame * 9) % 540);
  const indiaActive = /INDIA|MUMBAI|DELHI|GUJARAT|LADAKH|BENGALURU/i.test(`${fromLbl} ${toLbl}`);

  return (
    <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 42%, #0A1E3D 0%, #040B18 65%, #02050D 100%)", padding: "175px 40px 465px 40px", justifyContent: "center", alignItems: "center" }}>
      <div style={{ width: "100%", display: "flex", flexDirection: "column", alignItems: "center", gap: 18, transform: `scale(${0.96 + 0.04 * enter})` }}>
        <div style={{ padding: "7px 20px", borderRadius: 999, background: "rgba(56, 189, 248, 0.16)", border: "1.5px solid #38BDF8", color: "#BAE6FD", fontFamily: FONT_UI, fontSize: 19, fontWeight: 900, letterSpacing: "0.14em", textTransform: "uppercase" }}>
          {beat.eyebrow || "LIVE TACTICAL GEO-LINK"}
        </div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 48, color: "#FFFFFF", textAlign: "center", textTransform: "uppercase", lineHeight: 1.12, textShadow: "0 6px 26px rgba(56,189,248,0.45)" }}>
          {beat.card_headline || `${fromLbl} → ${toLbl}`}
        </div>

        {/* 3D Tilted Glowing Lightning Map Frame */}
        <div
          style={{
            width: "100%",
            height: 770,
            borderRadius: 28,
            overflow: "hidden",
            position: "relative",
            background: "radial-gradient(circle at 50% 45%, #0E294D 0%, #050E1E 82%, #02060E 100%)",
            border: "2.5px solid rgba(56, 189, 248, 0.72)",
            boxShadow: "0 0 55px rgba(56, 189, 248, 0.28), 0 32px 84px rgba(0,0,0,0.75)",
            transform: "perspective(1200px) rotateX(8deg)",
          }}
        >
          <svg viewBox="0 0 900 540" preserveAspectRatio="xMidYMid slice" style={{ width: "100%", height: "100%" }}>
            <defs>
              <filter id="v24-lightning-glow" x="-40%" y="-40%" width="180%" height="180%">
                <feGaussianBlur stdDeviation="5.5" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
              <filter id="v24-pin-glow" x="-50%" y="-50%" width="200%" height="200%">
                <feGaussianBlur stdDeviation="3.2" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
              <linearGradient id="v24-arc-grad" x1="0%" y1="0%" x2="100%" y2="0%">
                <stop offset="0%" stopColor="#FACC15" />
                <stop offset="50%" stopColor="#FFFFFF" />
                <stop offset="100%" stopColor="#38BDF8" />
              </linearGradient>
              <pattern id="v24-tac-grid" width="36" height="36" patternUnits="userSpaceOnUse">
                <path d="M 36 0 L 0 0 0 36" fill="none" stroke="rgba(56, 189, 248, 0.14)" strokeWidth="1" />
              </pattern>
            </defs>

            {/* Neon Grid + Scanning Radar Line */}
            <rect width="900" height="540" fill="url(#v24-tac-grid)" />
            <line x1="0" y1={scanY} x2="900" y2={scanY} stroke="rgba(56, 189, 248, 0.35)" strokeWidth="3" />

            <g transform={`translate(${camTx}, ${camTy}) scale(${curScale})`}>
              {(Array.isArray(WORLD_COUNTRY_PATHS) ? WORLD_COUNTRY_PATHS : []).map((c, idx) => (
                <path key={c?.id || idx} d={c?.d || ""} fill="#0F2340" stroke="#28588F" strokeWidth={0.95 / curScale} strokeLinejoin="round" />
              ))}
              {INDIA_OFFICIAL_PATH ? (
                <path
                  d={INDIA_OFFICIAL_PATH}
                  fill={indiaActive ? "rgba(250, 204, 21, 0.38)" : "#16355C"}
                  stroke={indiaActive ? "#FACC15" : "#38BDF8"}
                  strokeWidth={(indiaActive ? 2.6 : 1.4) / curScale}
                  strokeLinejoin="round"
                  filter={indiaActive ? "url(#v24-pin-glow)" : undefined}
                />
              ) : null}

              {/* Glowing Lightning Outer Halo + White-Gold Electric Core Arc */}
              <path
                d={`M ${x1} ${y1} Q ${cx} ${cy} ${x2} ${y2}`}
                fill="none"
                stroke="#38BDF8"
                strokeWidth={9.5 / curScale}
                strokeLinecap="round"
                opacity={0.48}
                strokeDasharray={approxLen}
                strokeDashoffset={approxLen * (1 - arcProgress)}
                filter="url(#v24-lightning-glow)"
              />
              <path
                d={`M ${x1} ${y1} Q ${cx} ${cy} ${x2} ${y2}`}
                fill="none"
                stroke="url(#v24-arc-grad)"
                strokeWidth={4.2 / curScale}
                strokeLinecap="round"
                strokeDasharray={approxLen}
                strokeDashoffset={approxLen * (1 - arcProgress)}
                filter="url(#v24-pin-glow)"
              />

              {/* Flying Electric Spark Orb */}
              <circle cx={sparkX} cy={sparkY} r={8.5 / curScale} fill="#FFFFFF" filter="url(#v24-lightning-glow)" />
              <circle cx={sparkX} cy={sparkY} r={4.2 / curScale} fill="#FACC15" />

              {/* Dual Concentric Pulsing Radar Rings at Origin */}
              <circle cx={x1} cy={y1} r={(8 + 26 * pulse1) / curScale} fill="none" stroke="#FACC15" strokeWidth={2.4 / curScale} opacity={0.9 * (1 - pulse1)} />
              <circle cx={x1} cy={y1} r={(8 + 26 * pulse2) / curScale} fill="none" stroke="#38BDF8" strokeWidth={2.0 / curScale} opacity={0.75 * (1 - pulse2)} />
              <circle cx={x1} cy={y1} r={7.5 / curScale} fill="#FACC15" filter="url(#v24-pin-glow)" />
              <circle cx={x1} cy={y1} r={3.2 / curScale} fill="#FFFFFF" />
              <text x={x1} y={y1 + 24 / curScale} fill="#FACC15" fontSize={19 / curScale} fontWeight={900} textAnchor="middle" fontFamily={FONT_UI} stroke="#040B18" strokeWidth={4 / curScale} paintOrder="stroke">
                {fromLbl}
              </text>

              {/* Destination Glowing Beacon */}
              <circle cx={x2} cy={y2} r={(6 + 20 * pulse2) / curScale} fill="none" stroke="#38BDF8" strokeWidth={2.0 / curScale} opacity={Math.max(0, arcProgress) * (1 - pulse2)} />
              <circle cx={x2} cy={y2} r={7.0 / curScale} fill="#38BDF8" opacity={Math.max(0.45, arcProgress)} filter="url(#v24-pin-glow)" />
              <circle cx={x2} cy={y2} r={3.0 / curScale} fill="#FFFFFF" opacity={Math.max(0.45, arcProgress)} />
              <text x={x2} y={y2 - 16 / curScale} fill="#7DD3FC" fontSize={19 / curScale} fontWeight={900} textAnchor="middle" fontFamily={FONT_UI} stroke="#040B18" strokeWidth={4 / curScale} paintOrder="stroke">
                {toLbl}
              </text>
            </g>
          </svg>

          {/* Tactical Bottom Coordinates HUD */}
          <div style={{ position: "absolute", bottom: 18, left: 22, right: 22, display: "flex", justifyContent: "space-between", alignItems: "center", padding: "10px 18px", borderRadius: 12, background: "rgba(4, 11, 24, 0.82)", border: "1px solid rgba(56, 189, 248, 0.35)" }}>
            <span style={{ fontFamily: FONT_UI, fontSize: 18, fontWeight: 800, color: "#7DD3FC", letterSpacing: "0.08em" }}>
              {`${Math.abs(ll1[1]).toFixed(1)}°N ${Math.abs(ll1[0]).toFixed(1)}°E  ⚡  ${fromLbl} — ${toLbl}`}
            </span>
            <span style={{ fontFamily: FONT_UI, fontSize: 18, fontWeight: 900, color: "#FACC15" }}>
              {beat.stat_value || "LIVE LINK"}
            </span>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* Architecture-Specific Hook Banners */
const HookBanner: React.FC<{ topLine: string; yellowLine: string; theme: ResolvedTheme }> = ({ topLine, yellowLine, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 13, stiffness: 215, mass: 0.62 } });

  if (theme.arch === "vox_editorial") {
    return (
      <div style={{ position: "absolute", top: 82, left: 46, right: 46, display: "flex", flexDirection: "column", alignItems: "center", gap: 10, transform: `scale(${0.92 + 0.08 * pop}) rotate(-1deg)`, opacity: Math.min(1, frame / 5) }}>
        <div style={{ padding: "6px 20px", backgroundColor: "#0F172A", color: "#FFFFFF", fontFamily: FONT_UI, fontSize: 28, fontWeight: 900, letterSpacing: "0.08em", textTransform: "uppercase" }}>{topLine}</div>
        <div style={{ padding: "10px 28px", backgroundColor: "#FDE047", color: "#0F172A", border: "3px solid #0F172A", fontFamily: FONT_DISPLAY, fontSize: 64, lineHeight: 1.04, textTransform: "uppercase", boxShadow: "8px 8px 0px #0F172A" }}>{yellowLine}</div>
      </div>
    );
  }
  if (theme.arch === "newsroom_split") {
    return (
      <div style={{ position: "absolute", top: 82, left: 0, right: 0, display: "flex", flexDirection: "column", alignItems: "center", gap: 0, transform: `translateY(${(1 - pop) * -32}px)`, opacity: Math.min(1, frame / 4) }}>
        <div style={{ width: "100%", padding: "10px 36px", backgroundColor: "#DC2626", color: "#FFFFFF", fontFamily: FONT_UI, fontSize: 24, fontWeight: 900, letterSpacing: "0.14em", textTransform: "uppercase", textAlign: "center" }}>● BREAKING • {topLine}</div>
        <div style={{ width: "100%", padding: "16px 36px", backgroundColor: "rgba(9, 13, 24, 0.94)", borderBottom: `5px solid ${theme.accent}`, fontFamily: FONT_DISPLAY, fontSize: 64, color: "#FFFFFF", textAlign: "center", lineHeight: 1.04, textTransform: "uppercase" }}>{yellowLine}</div>
      </div>
    );
  }
  if (theme.arch === "fullbleed_kinetic") {
    return (
      <div style={{ position: "absolute", top: 90, left: 44, right: 44, display: "flex", flexDirection: "column", alignItems: "center", gap: 6, transform: `scale(${1.15 - 0.15 * pop})`, opacity: Math.min(1, frame / 4) }}>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 78, color: "#FFFFFF", textAlign: "center", lineHeight: 0.98, textTransform: "uppercase", WebkitTextStroke: "3px #09090B", textShadow: "0 10px 34px rgba(0,0,0,0.95)" }}>{topLine}</div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 82, color: theme.accent, textAlign: "center", lineHeight: 0.98, textTransform: "uppercase", WebkitTextStroke: "3px #09090B", textShadow: "0 10px 34px rgba(0,0,0,0.95)" }}>{yellowLine}</div>
      </div>
    );
  }
  return (
    <div style={{ position: "absolute", top: 90, left: 48, right: 48, display: "flex", flexDirection: "column", alignItems: "center", gap: 12, transform: `translateY(${(1 - pop) * -28}px) scale(${0.92 + 0.08 * pop})`, opacity: Math.min(1, frame / 5) }}>
      <div style={{ fontFamily: FONT_DISPLAY, fontSize: 66, color: "#FFFFFF", textAlign: "center", lineHeight: 1.03, textTransform: "uppercase", textShadow: "0 8px 30px rgba(0,0,0,0.92)" }}>{topLine}</div>
      <div style={{ padding: "10px 28px", borderRadius: theme.arch === "modern_creator" ? 8 : 14, backgroundColor: theme.accent, color: "#09090B", fontFamily: FONT_DISPLAY, fontSize: 56, textAlign: "center", lineHeight: 1.05, textTransform: "uppercase", boxShadow: theme.arch === "modern_creator" ? "8px 8px 0px #FFFFFF" : `0 14px 38px ${theme.accentSoft}` }}>{yellowLine}</div>
    </div>
  );
};

/* Upgraded Stat Card */
const _detectProjectile = (beat: V2Beat): "missile" | "jet" | "ball" => {
  const b = `${beat.sim_mode || ""} ${beat.card_headline || ""} ${beat.stat_label || ""} ${beat.caption_text || ""}`.toLowerCase();
  if (/\b(yorker|pitch|stumps|bowl|bumrah|cricket|wicket|bouncer|swing|seam|ball)\b/.test(b)) return "ball";
  if (/\b(fighter|jet|rafale|tejas|aircraft|plane|stealth|drone)\b/.test(b)) return "jet";
  return "missile";
};

const _extractPoints = (beat: V2Beat): ScenePoint[] => {
  if (Array.isArray(beat.chart_points) && beat.chart_points.length >= 2) {
    return beat.chart_points.map((pt) => ({ label: String(pt.label || "").slice(0, 14), value: Number(pt.value) || 0 }));
  }
  if (Array.isArray(beat.compare_bars) && beat.compare_bars.length >= 2) {
    return beat.compare_bars.slice(0, 6).map((b) => {
      const nm = String(b.value || "").match(/-?\d+(?:\.\d+)?/);
      return { label: String(b.label || "").slice(0, 14), value: nm ? parseFloat(nm[0]) : Number(b.pct || 50) };
    });
  }
  const nm = String(beat.stat_value || "").match(/-?\d+(?:\.\d+)?/);
  const v = nm ? parseFloat(nm[0]) : 85;
  return [
    { label: (beat.eyebrow || "KEY FACT").slice(0, 14), value: Number(v.toFixed(1)) }
  ];
};

const StatCardOverlay: React.FC<{ beat: V2Beat; theme: ResolvedTheme }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const accentHex = theme.isLight ? "#E5484D" : (theme.accent || "#FACC15");
  const secHex = theme.secondary || "#38BDF8";
  const rawVal = String(beat.stat_value || "").trim();
  const titleTxt = String(beat.stat_label || beat.card_headline || "KEY DATA").trim();
  const ctxBlob = `${rawVal} ${titleTxt} ${beat.eyebrow || ""} ${beat.caption_text || ""}`.toLowerCase();
  const cleanSub = (beat.quote && beat.quote.toLowerCase() !== (beat.caption_text || "").toLowerCase()) ? beat.quote.slice(0, 78) : "";

  const shared = {
    title: titleTxt,
    eyebrow: beat.eyebrow || "VERIFIED DATA",
    metricValue: rawVal,
    metricUnit: beat.gauge_unit || "",
    subtitle: cleanSub,
    accent: accentHex,
    secondary: secHex,
    isLight: theme.isLight,
    durationFrames: beat.duration_frames || 75,
    highlightPhrase: beat.highlight_phrase || rawVal,
  };

  if (/\b(hour|hours|hr|hrs|ist|est|timezone|23\/5|24\/7|clock|timing)\b/.test(ctxBlob) && !/(\$|₹|%|gdp|crore|billion|score|rank)/.test(ctxBlob)) {
    return <WorldClockScene {...shared} metricUnit="hrs" />;
  }
  if (/\b(day|days|din|week|weeks|month|months|saal)\b/.test(ctxBlob) && !/(\$|₹|%|gdp|growth|profit|revenue|score|rank)/.test(ctxBlob)) {
    return <CalendarBlocksScene {...shared} metricUnit={/month/i.test(ctxBlob) ? "months" : "days"} />;
  }
  if (/\b(mach|km\/h|kmph|mph|speed|velocity|pace|yorker|radar|missile)\b/.test(ctxBlob)) {
    return <RadarCrossSectionScene {...shared} isLight={false} projectile={_detectProjectile(beat)} />;
  }

  const pts = _extractPoints(beat);
  if (pts.length >= 2) {
    const chartMode = pts.length === 2 ? "vs_split" : (pts.length >= 4 ? "line" : "bar");
    return <TrueChartScene {...shared} mode={chartMode} points={pts} />;
  }

  // V24.0 Sleek Big Stat Hero Card (NEVER hijacks US score into "79 nations" or a 1-bar red chart!)
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 130 } });
  return (
    <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 38%, #162238 0%, #090E1A 100%)", justifyContent: "center", alignItems: "center", padding: "180px 56px 475px 56px" }}>
      <div style={{ width: "100%", borderRadius: 32, padding: "54px 44px", background: "rgba(15, 23, 42, 0.90)", border: `2.5px solid ${accentHex}`, boxShadow: "0 28px 80px rgba(0,0,0,0.65)", display: "flex", flexDirection: "column", alignItems: "center", gap: 22, transform: `scale(${0.92 + 0.08 * pop})` }}>
        <div style={{ padding: "8px 22px", borderRadius: 999, background: `${accentHex}22`, border: `1.5px solid ${accentHex}`, color: accentHex, fontFamily: FONT_UI, fontSize: 21, fontWeight: 900, letterSpacing: "0.14em", textTransform: "uppercase" }}>
          {beat.eyebrow || "KEY METRIC"}
        </div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 126, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.0, textShadow: `0 0 42px ${accentHex}66`, textAlign: "center" }}>
          {rawVal || "TOP"}
        </div>
        <div style={{ fontFamily: FONT_UI, fontSize: 36, fontWeight: 900, color: "#E2E8F0", textAlign: "center", textTransform: "uppercase", lineHeight: 1.2 }}>
          {titleTxt}
        </div>
        {cleanSub ? (
          <div style={{ fontFamily: FONT_UI, fontSize: 25, fontWeight: 600, color: "#94A3B8", textAlign: "center", lineHeight: 1.35 }}>
            {cleanSub}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

/* Split Compare (Paksh vs Vipaksh / Side A vs Side B) */
const SplitCompareOverlay: React.FC<{ beat: V2Beat; theme: ResolvedTheme }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enterL = spring({ frame, fps, config: { damping: 16, stiffness: 190, mass: 0.7 } });
  const enterR = spring({ frame: Math.max(0, frame - 6), fps, config: { damping: 16, stiffness: 190, mass: 0.7 } });
  const topTitle = beat.split_left_title || "SIDE A", topVal = beat.split_left_val || "";
  const botTitle = beat.split_right_title || "SIDE B", botVal = beat.split_right_val || "";
  const hasPhoto = Boolean(beat.image_url && !beat.is_fallback_backdrop);

  return (
    <div style={{ position: "absolute", top: 195, bottom: 420, left: 48, right: 48, display: "flex", flexDirection: "column", justifyContent: "center", gap: 22 }}>
      <div style={{ padding: hasPhoto ? "32px 32px" : "44px 36px", borderRadius: 24, backgroundColor: "rgba(30, 14, 22, 0.94)", border: "2.5px solid rgba(248, 113, 113, 0.65)", boxShadow: "0 22px 54px rgba(0,0,0,0.48)", transform: `translateX(${(1 - enterL) * -52}px)`, opacity: Math.min(1, frame / 5) }}>
        <div style={{ fontFamily: FONT_UI, fontSize: 22, fontWeight: 800, color: "#FCA5A5", letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 10 }}>{topTitle}</div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 54, color: "#FFFFFF", lineHeight: 1.08, textTransform: "uppercase" }}>{topVal}</div>
      </div>
      <div style={{ display: "flex", justifyContent: "center", margin: "-12px 0" }}>
        <div style={{ width: 76, height: 76, borderRadius: 999, backgroundColor: theme.accent, color: "#09090B", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_DISPLAY, fontSize: 36, boxShadow: "0 10px 28px rgba(0,0,0,0.45)" }}>VS</div>
      </div>
      <div style={{ padding: hasPhoto ? "32px 32px" : "44px 36px", borderRadius: 24, backgroundColor: "rgba(10, 26, 22, 0.94)", border: `2.5px solid ${theme.secondary}`, boxShadow: "0 22px 54px rgba(0,0,0,0.48)", transform: `translateX(${(1 - enterR) * 52}px)`, opacity: Math.min(1, Math.max(0, (frame - 4) / 6)) }}>
        <div style={{ fontFamily: FONT_UI, fontSize: 22, fontWeight: 800, color: "#6EE7B7", letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 10 }}>{botTitle}</div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 54, color: "#FFFFFF", lineHeight: 1.08, textTransform: "uppercase" }}>{botVal}</div>
      </div>
      {hasPhoto ? (
        <div style={{ width: "100%", height: 280, borderRadius: 20, overflow: "hidden", border: `2px solid ${theme.cardBorder}`, boxShadow: "0 18px 46px rgba(0,0,0,0.45)", backgroundColor: "#0F172A", marginTop: 4 }}>
          <Img src={resolveMedia(beat.image_url)} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 22%" }} />
        </div>
      ) : null}
    </div>
  );
};

/* 4 Distinct Caption Engines (Breaks repetitive bottom pill fingerprint!) */
const ModularCaptions: React.FC<{ segments: V2CaptionSegment[]; theme: ResolvedTheme }> = ({ segments, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const seg = segments.find((s) => frame >= s.startFrame && frame <= s.endFrame);
  if (!seg || !seg.words?.length) return null;

  const segPop = spring({ frame: Math.max(0, frame - seg.startFrame), fps, config: { damping: 12, stiffness: 290, mass: 0.52 } });
  const accentCol = theme.accent || "#FACC15";
  const isCleanStroke = theme.captionEngine === "clean_stroke";
  const isRibbon = theme.captionEngine === "editorial_ribbon";

  return (
    <div
      data-fx="v150-bouncy-captions"
      style={{
        position: "absolute",
        left: 72,
        right: 72,
        bottom: 350,
        display: "flex",
        justifyContent: "center",
        pointerEvents: "none",
        zIndex: 95,
      }}
    >
      <div
        style={{
          display: "inline-flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          gap: "8px 14px",
          padding: isCleanStroke ? "6px 12px" : "14px 24px",
          borderRadius: isRibbon ? 14 : 22,
          backgroundColor: isCleanStroke ? "transparent" : "rgba(6, 9, 18, 0.76)",
          border: isCleanStroke ? "none" : "1.5px solid rgba(255, 255, 255, 0.14)",
          boxShadow: isCleanStroke ? "none" : "0 18px 46px rgba(0, 0, 0, 0.55)",
          transform: `translateY(${(1 - segPop) * 20}px) scale(${0.88 + 0.12 * segPop})`,
          opacity: Math.min(1, (frame - seg.startFrame + 1) / 3),
        }}
      >
        {seg.words.map((w, idx) => {
          const active = frame >= w.startFrame && frame <= w.endFrame;
          const spoken = frame > w.endFrame;
          const wPop = active
            ? spring({ frame: Math.max(0, frame - w.startFrame), fps, config: { damping: 10, stiffness: 330, mass: 0.42 } })
            : 0;
          const scaleVal = active ? 1.0 + 0.14 * wPop : 1.0;
          const liftY = active ? -6 * wPop : 0;

          return (
            <span
              key={`${idx}_${w.text}`}
              style={{
                display: "inline-block",
                fontFamily: isCleanStroke ? FONT_DISPLAY : FONT_UI,
                fontSize: isCleanStroke ? 60 : 45,
                fontWeight: 900,
                letterSpacing: isCleanStroke ? "0.02em" : "0.01em",
                lineHeight: 1.08,
                textTransform: "uppercase",
                padding: active && !isCleanStroke ? "4px 12px" : "2px 4px",
                borderRadius: 12,
                backgroundColor: active && !isCleanStroke ? accentCol : "transparent",
                color: active
                  ? (isCleanStroke ? accentCol : "#090D18")
                  : spoken
                    ? "#FFFFFF"
                    : "rgba(255, 255, 255, 0.86)",
                textShadow: active && !isCleanStroke
                  ? "none"
                  : "0 4px 16px rgba(0, 0, 0, 0.95), 0 0 3px rgba(0, 0, 0, 1)",
                WebkitTextStroke: isCleanStroke ? "2.5px rgba(0,0,0,0.92)" : undefined,
                boxShadow: active && !isCleanStroke ? `0 8px 24px ${accentCol}70` : "none",
                transform: `translateY(${liftY}px) scale(${scaleVal})`,
              }}
            >
              {w.text}
            </span>
          );
        })}
      </div>
    </div>
  );
};


/* ==================== V16.0 UNIVERSAL MOTION-GRAPHICS LIBRARY ==================== */
const TrajectorySimOverlay: React.FC<{ beat: V2Beat; theme: ResolvedTheme }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 210, mass: 0.62 } });
  const dur = Math.max(24, beat.duration_frames || 75);
  const t = interpolate(frame, [6, Math.min(46, Math.round(dur * 0.68))], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const eased = 1 - Math.pow(1 - t, 2.4);
  const accent = theme.isLight ? "#DC2626" : (theme.accent || "#FACC15");
  const sec = theme.secondary || "#38BDF8";

  const blob = `${beat.sim_mode || ""} ${beat.caption_text || ""} ${beat.stat_label || ""} ${beat.card_headline || ""}`.toLowerCase();
  const mode = beat.sim_mode === "cricket_pitch" || /\b(yorker|pitch|stumps|bowl|bumrah|cricket|wicket|bouncer|swing|seam|pace)\b/.test(blob)
    ? "cricket_pitch"
    : (beat.sim_mode === "radar_intercept" || /\b(missile|rocket|orbit|mach|radar|space|isro|nasa|drone|jet|fighter|hypersonic|launch|moon)\b/.test(blob)
      ? "radar_intercept"
      : "market_breakout");

  // Quadratic Bezier point calculator for live moving projectile
  const qPt = (p0: [number, number], p1: [number, number], p2: [number, number], u: number): [number, number] => [
    (1 - u) * (1 - u) * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0],
    (1 - u) * (1 - u) * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1],
  ];

  const title = (beat.card_headline || beat.stat_label || beat.kinetic_callout || "LIVE PHYSICS SIMULATION").slice(0, 44).toUpperCase();
  const metricTag = (beat.stat_value || beat.sim_label || (mode === "cricket_pitch" ? "145 KM/H" : mode === "radar_intercept" ? "MACH 3+" : "BREAKOUT")).slice(0, 18).toUpperCase();
  const impactRing = t > 0.9 ? interpolate((frame % 22), [0, 22], [10, 58]) : 0;
  const impactOp = t > 0.9 ? interpolate((frame % 22), [0, 22], [0.9, 0]) : 0;

  // Coordinates per mode
  const [bx, by] = mode === "cricket_pitch"
    ? qPt([120, 170], [490, 295], [748, 358], eased)
    : mode === "radar_intercept"
      ? qPt([82, 370], [420, 42], [770, 165], eased)
      : qPt([76, 360], [380, 285], [776, 86], eased);

  const pathD = mode === "cricket_pitch"
    ? "M 120 170 Q 490 295 748 358"
    : mode === "radar_intercept"
      ? "M 82 370 Q 420 42 770 165"
      : "M 76 360 Q 380 285 776 86";

  const pathLen = 920;

  return (
    <div
      data-fx="v160-trajectory-sim"
      style={{
        position: "absolute", top: 185, bottom: 400, left: 36, right: 36,
        display: "flex", flexDirection: "column", justifyContent: "center",
        transform: `perspective(1200px) translateY(${(1 - enter) * 36}px) scale(${0.93 + 0.07 * enter})`,
        opacity: Math.min(1, frame / 4),
      }}
    >
      <div style={{
        padding: "28px 26px", borderRadius: 28,
        background: "linear-gradient(165deg, rgba(10, 17, 30, 0.95) 0%, rgba(5, 10, 20, 0.98) 100%)",
        border: `2px solid ${accent}55`, boxShadow: "0 30px 90px rgba(0,0,0,0.62)",
        display: "flex", flexDirection: "column", gap: 16,
      }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span style={{ padding: "7px 16px", borderRadius: 999, backgroundColor: `${accent}22`, border: `1px solid ${accent}66`, color: accent, fontFamily: FONT_UI, fontSize: 18, fontWeight: 900, letterSpacing: "0.12em" }}>
            {beat.eyebrow || (mode === "cricket_pitch" ? "BIOMECHANICS TRACKER" : mode === "radar_intercept" ? "TACTICAL TRAJECTORY" : "TREND TRAJECTORY")}
          </span>
          <span style={{ padding: "7px 18px", borderRadius: 12, backgroundColor: accent, color: "#090D18", fontFamily: FONT_DISPLAY, fontSize: 28, letterSpacing: "0.04em" }}>
            {metricTag}
          </span>
        </div>

        <div style={{ fontFamily: FONT_UI, fontSize: 30, fontWeight: 900, color: "#F8FAFC", lineHeight: 1.18 }}>
          {title}
        </div>

        <div style={{ borderRadius: 22, overflow: "hidden", border: "1.5px solid rgba(255,255,255,0.14)", backgroundColor: mode === "cricket_pitch" ? "#072518" : "#060E1F" }}>
          <svg viewBox="0 0 860 440" style={{ width: "100%", height: 470, display: "block" }}>
            <defs>
              <linearGradient id="simTrailGrad" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0%" stopColor={sec} />
                <stop offset="100%" stopColor={accent} />
              </linearGradient>
              <radialGradient id="radarGlow" cx="50%" cy="50%" r="50%">
                <stop offset="0%" stopColor={sec} stopOpacity="0.22" />
                <stop offset="100%" stopColor={sec} stopOpacity="0" />
              </radialGradient>
            </defs>

            {mode === "cricket_pitch" ? (
              <g>
                {/* Perspective Emerald Outfield + 22-Yard Pitch Strip */}
                <rect x="0" y="0" width="860" height="440" fill="#0A3622" />
                {[0, 1, 2, 3, 4, 5, 6].map((i) => (
                  <rect key={i} x={i * 124} y="0" width="62" height="440" fill="rgba(255,255,255,0.03)" />
                ))}
                <polygon points="85,295 795,295 845,420 35,420" fill="#C4A478" opacity="0.88" />
                <line x1="150" y1="295" x2="115" y2="420" stroke="#FFFFFF" strokeWidth="4" opacity="0.85" />
                <line x1="720" y1="295" x2="758" y2="420" stroke="#FFFFFF" strokeWidth="4" opacity="0.85" />
                <text x="430" y="405" textAnchor="middle" fill="#1E293B" fontSize="19" fontWeight="900" fontFamily={FONT_UI}>22 YARDS • FULL LENGTH IMPACT ZONE</text>
                {/* Glowing 3 Stumps at Batter End */}
                <g transform="translate(755, 232)">
                  <rect x="0" y="0" width="8" height="132" rx="3" fill="#FACC15" />
                  <rect x="15" y="0" width="8" height="132" rx="3" fill="#FACC15" />
                  <rect x="30" y="0" width="8" height="132" rx="3" fill="#FACC15" />
                  <rect x="0" y="-7" width="38" height="7" rx="2" fill="#EF4444" />
                </g>
                {/* Release Point Marker */}
                <circle cx="120" cy="170" r="10" fill={sec} />
                <text x="120" y="138" textAnchor="middle" fill="#E2E8F0" fontSize="17" fontWeight="800" fontFamily={FONT_UI}>RELEASE POINT</text>
              </g>
            ) : mode === "radar_intercept" ? (
              <g>
                <circle cx="430" cy="240" r="240" fill="url(#radarGlow)" />
                {[80, 150, 220, 300].map((r) => (
                  <circle key={r} cx="430" cy="240" r={r} fill="none" stroke="rgba(56,189,248,0.18)" strokeWidth="2" strokeDasharray="6 8" />
                ))}
                {[90, 180, 270, 360].map((y) => (
                  <line key={y} x1="20" y1={y} x2="840" y2={y} stroke="rgba(148,163,184,0.12)" strokeWidth="1.5" />
                ))}
                <line x1="430" y1="240" x2={430 + Math.cos(frame * 0.08) * 260} y2={240 + Math.sin(frame * 0.08) * 260} stroke={sec} strokeWidth="3" opacity="0.55" />
                <text x="82" y="405" textAnchor="middle" fill="#94A3B8" fontSize="17" fontWeight="800" fontFamily={FONT_UI}>LAUNCH</text>
                <text x="770" y="130" textAnchor="middle" fill={accent} fontSize="18" fontWeight="900" fontFamily={FONT_UI}>TARGET LOCK</text>
              </g>
            ) : (
              <g>
                {[75, 155, 235, 315, 395].map((y) => (
                  <line key={y} x1="30" y1={y} x2="830" y2={y} stroke="rgba(255,255,255,0.10)" strokeDasharray="6 8" strokeWidth="2" />
                ))}
                <line x1="30" y1="210" x2="830" y2="210" stroke={accent} strokeDasharray="10 8" strokeWidth="2.5" opacity="0.55" />
                <text x="720" y="198" fill={accent} fontSize="16" fontWeight="900" fontFamily={FONT_UI}>BREAKOUT LINE</text>
              </g>
            )}

            {/* Animated Trajectory Arc */}
            <path d={pathD} fill="none" stroke="url(#simTrailGrad)" strokeWidth="10" strokeLinecap="round" strokeDasharray={pathLen} strokeDashoffset={pathLen * (1 - eased)} />
            {/* Moving Glowing Projectile */}
            <circle cx={bx} cy={by} r="22" fill={accent} opacity="0.28" />
            <circle cx={bx} cy={by} r="12" fill={mode === "cricket_pitch" ? "#EF4444" : accent} stroke="#FFFFFF" strokeWidth="4" />
            {t > 0.9 ? (
              <circle cx={bx} cy={by} r={impactRing} fill="none" stroke={accent} strokeWidth="4" opacity={impactOp} />
            ) : null}
          </svg>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 10 }}>
          {[
            { k: "PHASE 01", v: mode === "cricket_pitch" ? "HIGH RELEASE" : mode === "radar_intercept" ? "IGNITION" : "BUILD-UP" },
            { k: "VELOCITY", v: metricTag },
            { k: "OUTCOME", v: mode === "cricket_pitch" ? "ZERO REACTION" : mode === "radar_intercept" ? "PRECISION HIT" : "SURGE PEAK" },
          ].map((c, idx) => (
            <div key={idx} style={{ padding: "12px 14px", borderRadius: 14, backgroundColor: "rgba(255,255,255,0.05)", border: "1px solid rgba(255,255,255,0.10)", textAlign: "center" }}>
              <div style={{ fontFamily: FONT_UI, fontSize: 14, fontWeight: 800, color: "#94A3B8", letterSpacing: "0.08em" }}>{c.k}</div>
              <div style={{ fontFamily: FONT_UI, fontSize: 20, fontWeight: 900, color: idx === 1 ? accent : "#F8FAFC", marginTop: 3 }}>{c.v}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

const SpeedometerGaugeOverlay: React.FC<{ beat: V2Beat; theme: ResolvedTheme }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 13, stiffness: 200, mass: 0.6 } });
  const sweep = spring({ frame: Math.max(0, frame - 4), fps, config: { damping: 14, stiffness: 120, mass: 0.8 } });

  const rawStat = String(beat.stat_value || "").trim();
  const parsed = rawStat.match(/(-?\d+(?:\.\d+)?)/);
  const targetVal = Number(beat.gauge_value || (parsed ? parseFloat(parsed[1]) : 92));
  const maxVal = Math.max(targetVal * 1.15, Number(beat.gauge_max || (targetVal > 100 ? 160 : 100)));
  const ratio = Math.max(0.12, Math.min(0.96, targetVal / Math.max(1, maxVal)));
  const curVal = targetVal * sweep;
  const displayNum = targetVal % 1 !== 0 ? curVal.toFixed(1) : String(Math.round(curVal));
  const unit = (beat.gauge_unit || (rawStat ? rawStat.replace(/[-0-9.,\s]+/, "").trim() : "%") || "%").slice(0, 12).toUpperCase();
  const needleDeg = -110 + ratio * 220 * sweep;
  const accent = theme.isLight ? "#DC2626" : (theme.accent || "#FACC15");

  return (
    <div
      data-fx="v160-speedometer-gauge"
      style={{
        position: "absolute", top: 185, bottom: 400, left: 36, right: 36,
        display: "flex", flexDirection: "column", justifyContent: "center",
        transform: `perspective(1200px) translateY(${(1 - enter) * 38}px) scale(${0.92 + 0.08 * enter})`,
        opacity: Math.min(1, frame / 4),
      }}
    >
      <div style={{
        padding: "32px 28px", borderRadius: 28,
        background: "linear-gradient(165deg, rgba(11, 17, 32, 0.96) 0%, rgba(6, 10, 20, 0.98) 100%)",
        border: `2px solid ${accent}55`, boxShadow: "0 30px 90px rgba(0,0,0,0.62)",
        display: "flex", flexDirection: "column", alignItems: "center", gap: 14,
      }}>
        <div style={{ padding: "7px 18px", borderRadius: 999, backgroundColor: `${accent}22`, color: accent, fontFamily: FONT_UI, fontSize: 19, fontWeight: 900, letterSpacing: "0.14em" }}>
          {beat.eyebrow || "LIVE TELEMETRY"}
        </div>

        <svg viewBox="0 0 560 350" style={{ width: "100%", maxWidth: 620, height: 370, overflow: "visible" }}>
          <defs>
            <linearGradient id="gaugeArcGrad" x1="0" y1="1" x2="1" y2="0">
              <stop offset="0%" stopColor="#10B981" />
              <stop offset="55%" stopColor="#FACC15" />
              <stop offset="100%" stopColor="#EF4444" />
            </linearGradient>
          </defs>
          {/* Outer Track */}
          <path d="M 85 285 A 210 210 0 1 1 475 285" fill="none" stroke="rgba(255,255,255,0.12)" strokeWidth="28" strokeLinecap="round" />
          {/* Active Glow Arc */}
          <path
            d="M 85 285 A 210 210 0 1 1 475 285"
            fill="none"
            stroke="url(#gaugeArcGrad)"
            strokeWidth="28"
            strokeLinecap="round"
            strokeDasharray="815"
            strokeDashoffset={815 * (1 - ratio * sweep)}
          />
          {/* Animated Needle */}
          <g transform={`translate(280, 225) rotate(${needleDeg})`}>
            <polygon points="-7,16 7,16 2,-165 -2,-165" fill="#FFFFFF" />
            <circle r="20" fill={accent} stroke="#FFFFFF" strokeWidth="5" />
          </g>
          <text x="280" y="315" textAnchor="middle" fill={accent} fontSize="82" fontWeight="900" fontFamily={FONT_DISPLAY}>
            {displayNum} {unit}
          </text>
        </svg>

        <div style={{ fontFamily: FONT_UI, fontSize: 30, fontWeight: 900, color: "#F8FAFC", textAlign: "center", lineHeight: 1.2 }}>
          {(beat.stat_label || beat.card_headline || "PEAK PERFORMANCE METRIC").slice(0, 56)}
        </div>

        {beat.gauge_benchmark ? (
          <div style={{ padding: "10px 22px", borderRadius: 14, backgroundColor: "rgba(255,255,255,0.07)", border: "1px solid rgba(255,255,255,0.14)", fontFamily: FONT_UI, fontSize: 22, fontWeight: 800, color: "#CBD5E1" }}>
            {beat.gauge_benchmark.slice(0, 58)}
          </div>
        ) : null}
      </div>
    </div>
  );
};

const FlowBlueprintOverlay: React.FC<{ beat: V2Beat; theme: ResolvedTheme }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 205, mass: 0.62 } });
  const accent = theme.isLight ? "#DC2626" : (theme.accent || "#FACC15");
  const sec = theme.secondary || "#38BDF8";

  const rawSteps = Array.isArray(beat.flow_steps) && beat.flow_steps.length >= 2
    ? beat.flow_steps.slice(0, 3)
    : (Array.isArray(beat.timeline_items) && beat.timeline_items.length >= 2
      ? beat.timeline_items.slice(0, 3).map((t: any) => ({ title: String(t.year || t.title || t.label || "STEP"), detail: String(t.event || t.text || t.label || t.desc || "") }))
      : [
          { title: (beat.eyebrow || "TRIGGER").slice(0, 26), detail: (beat.card_headline || "Key Catalyst").slice(0, 52) },
          { title: "MECHANISM", detail: (beat.kinetic_callout || "Core Shift In Action").slice(0, 52) },
          { title: "IMPACT", detail: (beat.stat_label || beat.stat_value || "Game-Changing Result").slice(0, 52) },
        ]);

  return (
    <div
      data-fx="v160-flow-blueprint"
      style={{
        position: "absolute", top: 185, bottom: 400, left: 38, right: 38,
        display: "flex", flexDirection: "column", justifyContent: "center",
        transform: `translateY(${(1 - enter) * 30}px)`,
        opacity: Math.min(1, frame / 4),
      }}
    >
      <div style={{
        padding: "30px 28px", borderRadius: 28,
        background: "linear-gradient(165deg, rgba(11, 17, 32, 0.95) 0%, rgba(6, 10, 20, 0.98) 100%)",
        border: `2px solid ${sec}55`, boxShadow: "0 30px 90px rgba(0,0,0,0.6)",
        display: "flex", flexDirection: "column", gap: 14,
      }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
          <span style={{ padding: "7px 18px", borderRadius: 999, backgroundColor: `${sec}24`, color: sec, fontFamily: FONT_UI, fontSize: 18, fontWeight: 900, letterSpacing: "0.14em" }}>
            {beat.eyebrow || "HOW IT WORKS"}
          </span>
          <span style={{ fontFamily: FONT_UI, fontSize: 18, fontWeight: 800, color: "#94A3B8" }}>3-STEP BREAKDOWN</span>
        </div>

        {rawSteps.map((st, idx) => {
          const sPop = spring({ frame: Math.max(0, frame - idx * 8), fps, config: { damping: 13, stiffness: 220, mass: 0.58 } });
          const isLast = idx === rawSteps.length - 1;
          return (
            <React.Fragment key={idx}>
              <div style={{
                padding: "20px 22px", borderRadius: 20,
                backgroundColor: isLast ? `${accent}1A` : "rgba(255,255,255,0.05)",
                border: `2px solid ${isLast ? accent : "rgba(255,255,255,0.14)"}`,
                display: "flex", alignItems: "center", gap: 18,
                transform: `translateX(${(1 - sPop) * (idx % 2 === 0 ? -55 : 55)}px) scale(${0.92 + 0.08 * sPop})`,
                opacity: Math.min(1, Math.max(0, frame - idx * 8) / 4),
              }}>
                <div style={{
                  width: 56, height: 56, borderRadius: 16, flexShrink: 0,
                  backgroundColor: isLast ? accent : sec, color: "#090D18",
                  display: "flex", alignItems: "center", justifyContent: "center",
                  fontFamily: FONT_DISPLAY, fontSize: 32,
                }}>
                  0{idx + 1}
                </div>
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontFamily: FONT_UI, fontSize: 25, fontWeight: 900, color: isLast ? accent : "#FFFFFF", textTransform: "uppercase", lineHeight: 1.15 }}>
                    {String(st.title || "").slice(0, 38)}
                  </div>
                  {st.detail ? (
                    <div style={{ fontFamily: FONT_UI, fontSize: 21, fontWeight: 600, color: "#CBD5E1", marginTop: 4, lineHeight: 1.25 }}>
                      {String(st.detail).slice(0, 62)}
                    </div>
                  ) : null}
                </div>
              </div>
              {!isLast ? (
                <div style={{ display: "flex", justifyContent: "center", margin: "-6px 0" }}>
                  <svg width="36" height="34" viewBox="0 0 36 34">
                    <line x1="18" y1="0" x2="18" y2={24 * sPop} stroke={sec} strokeWidth="4" strokeLinecap="round" />
                    <polygon points="10,20 26,20 18,32" fill={accent} opacity={sPop} />
                  </svg>
                </div>
              ) : null}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
};

export const V2StudioComposition: React.FC<{ spec?: V2SceneSpec }> = ({ spec }) => {
  const frame = useCurrentFrame();
  if (!spec || !Array.isArray(spec.beats) || spec.beats.length === 0) {
    return (
      <AbsoluteFill style={{ backgroundColor: "#06080F", justifyContent: "center", alignItems: "center", color: "#fff", fontFamily: FONT_UI }}>
        V6 Anti-Copycat Modular Documentary Engine Ready
      </AbsoluteFill>
    );
  }

  const theme = buildTheme(spec);
  const progressPct = Math.min(100, (frame / Math.max(1, spec.total_frames)) * 100);
  const mastKicker = (spec.hook_top || spec.title || "LIVE REPORT").slice(0, 28);

  return (
    <AbsoluteFill style={{ backgroundColor: theme.bgBase }}>
      {spec.beats.map((beat, idx) => {
        const hasRealVideo = Boolean(beat.video_url);
        // V6.2 ZERO-CROP GOLDEN RULE: ANY non-vertical photo (aspect > 0.88) ALWAYS uses an exact aspect-matched frame template!
        // True vertical 9:16 photos (aspect <= 0.88) render full-bleed edge-to-edge with zero cutoff!
        const beatAspect = getBeatAspect(beat);
        const useEditorialFrame = false; // V23.0: Raw full-bleed real photos (zero taped polaroid frames or stickers)
        const isEvidenceCard = false; // V20.0: Fake Chrome tavily.com browser permanently disabled -> routed to AiSearchHighlightScene
        const blurredBg =
          useEditorialFrame ||
          isEvidenceCard ||
          beat.archetype === "stat_card" ||
          beat.archetype === "split_compare" ||
          beat.archetype === "brand_collage" ||
          beat.archetype === "map_zoom" ||
          beat.archetype === "news_collage" ||
          beat.archetype === "spec_grid" ||
          beat.archetype === "timeline_reveal" ||
          beat.archetype === "headline_cutout" ||
          beat.archetype === "trajectory_sim" ||
          beat.archetype === "speedometer_gauge" ||
          beat.archetype === "flow_blueprint" ||
          beat.archetype === "world_clock" ||
          beat.archetype === "calendar_blocks" ||
          beat.archetype === "radar_sim" ||
          beat.archetype === "nation_nodes" ||
          beat.archetype === "true_chart" ||
          beat.archetype === "editorial_highlight" ||
          beat.archetype === "web_evidence" ||
          beat.archetype === "proof_card" ||
          beat.archetype === "tier_scale" ||
          beat.archetype === "concept_vs" ||
          beat.archetype === "ai_search_highlight" ||
          beat.archetype === "donut_breakdown" ||
          beat.archetype === "horizontal_bar_vs" ||
          beat.archetype === "ranked_table_zoom" ||
          beat.archetype === "report_bars_zoom" ||
          beat.archetype === "hand_date_circle" ||
          beat.archetype === "three_d_globe" ||
          beat.archetype === "three_d_explainer";

        return (
          <Sequence key={beat.beat_id} from={beat.start_frame} durationInFrames={beat.duration_frames}>
            {hasRealVideo ? (
              <RealVideoClipLayer beat={beat} theme={theme} isHook={idx === 0} />
            ) : (
              <AnimatedBackdrop imageUrl={beat.image_url} durationFrames={beat.duration_frames} motion={beat.motion} blurred={blurredBg} theme={theme} />
            )}

            <SurfaceTextureOverlay theme={theme} />
            <TransitionFXOverlay beatIdx={idx} theme={theme} />
            <DynamicTopHeader kicker={mastKicker} beatIdx={idx} totalBeats={spec.beats.length} theme={theme} />
            <StanceBadge stance={beat.stance} topicTitle={`${spec.title || ''} ${spec.hook_top || ''}`} />

            {idx === 0 && <HookBanner topLine={spec.hook_top} yellowLine={spec.hook_yellow} theme={theme} />}
            {useEditorialFrame && <EditorialPhotoFrame beat={beat} theme={theme} isHook={idx === 0} />}

            {isEvidenceCard && <WebEvidenceOverlay beat={beat} theme={theme} />}
            {beat.archetype === "brand_collage" && <BrandCollageOverlay beat={beat} theme={theme} />}
            {beat.archetype === "map_zoom" && <MapZoomOverlay beat={beat} theme={theme} />}
            {beat.archetype === "stat_card" && <StatCardOverlay beat={beat} theme={theme} />}
            {beat.archetype === "split_compare" && <SplitCompareOverlay beat={beat} theme={theme} />}
            {beat.archetype === "timeline_reveal" && <TimelineRevealOverlay beat={beat} theme={theme} />}
            {beat.archetype === "headline_cutout" && <EditorialHighlightScene title={beat.card_headline || beat.stat_label || "KEY DISPATCH"} eyebrow={beat.publisher || beat.eyebrow || "REPORT"} highlightPhrase={beat.highlight_phrase || beat.kinetic_callout || beat.card_headline} subtitle={beat.quote && beat.quote.length <= 95 ? beat.quote : ""} metricValue={beat.stat_value} accent={theme.isLight ? "#E5484D" : theme.accent} secondary={theme.secondary || "#FF7A59"} isLight={theme.isLight} durationFrames={beat.duration_frames} />}
            {beat.archetype === "news_collage" && <NewsCollageOverlay beat={beat} theme={theme} isHook={idx === 0} />}
            {beat.archetype === "spec_grid" && <SpecGridOverlay beat={beat} theme={theme} />}
            {beat.archetype === "trajectory_sim" && <RadarCrossSectionScene title={beat.card_headline || beat.stat_label || "PHYSICS SIMULATION"} eyebrow={beat.eyebrow || "TRAJECTORY"} metricValue={beat.stat_value || beat.sim_label} accent={theme.isLight ? "#E5484D" : theme.accent} secondary={theme.secondary || "#FF7A59"} isLight={false} projectile={_detectProjectile(beat)} durationFrames={beat.duration_frames} />}
            {beat.archetype === "speedometer_gauge" && <SpeedometerGaugeOverlay beat={beat} theme={theme} />}
                        {beat.archetype === "flow_blueprint" && <FlowBlueprintOverlay beat={beat} theme={theme} />}
            {beat.archetype === "world_clock" && <WorldClockScene title={beat.stat_label || beat.card_headline || "GLOBAL TIME WINDOW"} eyebrow={beat.eyebrow} metricValue={beat.stat_value || beat.sim_label} metricUnit="hrs" subtitle={beat.quote} accent={theme.isLight ? "#E5484D" : theme.accent} secondary={theme.secondary || "#FF7A59"} isLight={theme.isLight} durationFrames={beat.duration_frames} />}
            {beat.archetype === "calendar_blocks" && <CalendarBlocksScene title={beat.stat_label || beat.card_headline || "TIMELINE"} eyebrow={beat.eyebrow} metricValue={beat.stat_value || beat.sim_label} metricUnit={beat.gauge_unit || "days"} subtitle={beat.quote} accent={theme.isLight ? "#E5484D" : theme.accent} secondary={theme.secondary || "#FF7A59"} isLight={theme.isLight} durationFrames={beat.duration_frames} />}
            {beat.archetype === "radar_sim" && <RadarCrossSectionScene title={beat.card_headline || beat.stat_label || "TACTICAL TRAJECTORY"} eyebrow={beat.eyebrow || "SIMULATION"} metricValue={beat.stat_value || beat.sim_label} subtitle={beat.quote} accent={theme.isLight ? "#E5484D" : theme.accent} secondary={theme.secondary || "#FF7A59"} isLight={false} projectile={_detectProjectile(beat)} durationFrames={beat.duration_frames} />}
            {beat.archetype === "nation_nodes" && <NationNodesScene title={beat.stat_label || beat.card_headline || "GLOBAL NETWORK"} eyebrow={beat.eyebrow} metricValue={beat.stat_value || beat.sim_label} metricUnit={beat.gauge_unit || "nations"} subtitle={beat.quote} accent={theme.isLight ? "#E5484D" : theme.accent} secondary={theme.secondary || "#FF7A59"} isLight={theme.isLight} durationFrames={beat.duration_frames} />}
            {beat.archetype === "true_chart" && <TrueChartScene title={beat.stat_label || beat.card_headline || "DATA BREAKDOWN"} eyebrow={beat.eyebrow} metricValue={beat.stat_value} metricUnit={beat.gauge_unit || ""} points={_extractPoints(beat)} mode={_extractPoints(beat).length === 2 ? "vs_split" : (_extractPoints(beat).length >= 4 ? "line" : "bar")} accent={theme.isLight ? "#E5484D" : theme.accent} secondary={theme.secondary || "#FF7A59"} isLight={theme.isLight} durationFrames={beat.duration_frames} />}
            {beat.archetype === "editorial_highlight" && <EditorialHighlightScene title={beat.card_headline || beat.stat_label || "KEY TAKEAWAY"} eyebrow={beat.eyebrow || "VERIFIED REPORT"} highlightPhrase={beat.highlight_phrase || beat.kinetic_callout || beat.card_headline} subtitle={beat.quote} metricValue={beat.stat_value} accent={theme.isLight ? "#E5484D" : theme.accent} secondary={theme.secondary || "#FF7A59"} isLight={theme.isLight} durationFrames={beat.duration_frames} />}
            {(beat.archetype === "web_evidence" || beat.archetype === "proof_card" || beat.archetype === "ai_search_highlight") && (
              <AiSearchHighlightScene
                domain={(beat as any).publisher || (beat as any).domain_label || beat.eyebrow || "OFFICIAL SOURCE"}
                headline={beat.card_headline || beat.stat_label || ""}
                quote={beat.quote || beat.caption_text || ""}
                highlightPhrase={(beat as any).highlight_phrase || beat.kinetic_callout || beat.stat_value || ""}
                statValue={beat.stat_value || ""}
                durationFrames={beat.duration_frames}
              />
            )}
            {beat.archetype === "tier_scale" && (
              <TierScaleScene
                title={beat.card_headline || beat.stat_label || ""}
                eyebrow={beat.eyebrow || ""}
                tiers={(beat as any).tier_items}
                activeIndex={Number((beat as any).active_tier_index ?? 2)}
                badgeText={beat.kinetic_callout || (beat as any).subject_name || "TARGET"}
                subValue={beat.stat_value || ""}
                durationFrames={beat.duration_frames}
              />
            )}
            {beat.archetype === "concept_vs" && (
              <ConceptVsScene
                headline={beat.card_headline || beat.stat_label || ""}
                leftTitle={(beat as any).compare_items?.[0]?.label || (beat as any).vs_items?.[0]?.label || "SURFACE VIEW"}
                leftSub={(beat as any).compare_items?.[0]?.value || (beat as any).vs_items?.[0]?.sub || ""}
                rightTitle={(beat as any).compare_items?.[1]?.label || (beat as any).vs_items?.[1]?.label || "REALITY"}
                rightSub={(beat as any).compare_items?.[1]?.value || (beat as any).vs_items?.[1]?.sub || ""}
                durationFrames={beat.duration_frames}
              />
            )}
            {beat.archetype === "donut_breakdown" && (
              <DonutBreakdownScene
                title={beat.card_headline || ""}
                centerValue={beat.stat_value || "100%"}
                centerLabel={beat.stat_label || "BREAKDOWN"}
                segments={(beat as any).donut_segments || (beat as any).chart_points}
              />
            )}
            {beat.archetype === "horizontal_bar_vs" && (
              <HorizontalBarVsScene
                title={beat.card_headline || beat.stat_label || ""}
                items={(beat as any).chart_points}
                multiplier={beat.kinetic_callout || beat.stat_value || ""}
              />
            )}
            {beat.archetype === "ranked_table_zoom" && (
              <RankedTableZoomScene
                title={beat.card_headline || beat.stat_label || "GLOBAL RANKINGS"}
                subtitle={beat.eyebrow || ""}
                rows={(beat as any).table_rows}
              />
            )}
            {beat.archetype === "report_bars_zoom" && (
              <ReportBarsZoomScene
                title={beat.card_headline || beat.stat_label || "KEY SHIFTS"}
                points={(beat as any).chart_points}
                unit={(beat as any).gauge_unit || ""}
              />
            )}
            {beat.archetype === "hand_date_circle" && (
              <HandDateCircleScene
                dateText={beat.stat_value || beat.kinetic_callout || beat.card_headline || "2026"}
                eyebrow={beat.eyebrow || "KEY DATE"}
                subtitle={beat.stat_label || ""}
              />
            )}
            {beat.archetype === "three_d_globe" && (
              <V24ThreeDScene
                mode="three_d_globe"
                headline={beat.card_headline || beat.stat_label || spec.title}
                eyebrow={beat.eyebrow || "3D GLOBAL POWER MODEL"}
                metricValue={beat.stat_value || beat.kinetic_callout || ""}
                metricLabel={beat.stat_label || ""}
                locationName={(beat as any).location_name || beat.map_from || "NEW DELHI"}
                regionLabel={(beat as any).region_label || beat.map_to || "INDO-PACIFIC"}
                accent={theme.isLight ? "#F59E0B" : (theme.accent || "#FACC15")}
                secondary={theme.secondary || "#38BDF8"}
                durationFrames={beat.duration_frames}
              />
            )}
            {beat.archetype === "three_d_explainer" && (
              <V24ThreeDScene
                mode="three_d_explainer"
                headline={beat.card_headline || beat.stat_label || spec.title}
                eyebrow={beat.eyebrow || "3D DATA MODEL"}
                metricValue={beat.stat_value || beat.kinetic_callout || ""}
                metricLabel={beat.stat_label || ""}
                points={(beat as any).chart_points}
                accent={theme.isLight ? "#F59E0B" : (theme.accent || "#FACC15")}
                secondary={theme.secondary || "#38BDF8"}
                durationFrames={beat.duration_frames}
              />
            )}

            {beat.kinetic_callout && (beat.archetype === "real_photo" || beat.archetype === "cinematic_scene" || beat.archetype === "news_collage") ? (
              <KineticCalloutStamp text={beat.kinetic_callout} theme={theme} isHook={idx === 0} />
            ) : null}

            <SourceAttributionRibbon beat={beat} theme={theme} />
          </Sequence>
        );
      })}

      {/* Retention Top Progress Bar */}
      {/* V14.1 Cinema Finishing Pass: Subtle Film Grain + Vignette */}
      <div style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 90, background: "radial-gradient(ellipse at center, rgba(0,0,0,0) 62%, rgba(0,0,0,0.34) 100%)" }} />
      {/* V23.0: Removed heavy per-frame SVG feTurbulence filter for 2x faster Remotion CPU renders */}
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 6, backgroundColor: theme.isLight ? "rgba(15,23,42,0.12)" : "rgba(255,255,255,0.10)" }}>
        <div style={{ width: `${progressPct}%`, height: "100%", background: `linear-gradient(90deg, ${theme.secondary}, ${theme.accent})` }} />
      </div>

      {/* Modular Anti-Copycat Captions */}
      <ModularCaptions segments={spec.captions || []} theme={theme} />
    </AbsoluteFill>
  );
};
