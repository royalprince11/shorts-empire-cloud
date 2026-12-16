import React from "react";
import { V2StudioComposition } from "./V2StudioComposition";
import { V3StudioComposition, DEFAULT_V3_SPEC } from "./v3/V3StudioComposition";
import type { V3SceneSpec } from "./v3/types";
import { Composition, Sequence, Freeze, useCurrentFrame } from "remotion";
import "@fontsource/anton/400.css";
import "@fontsource/poppins/600.css";
import "@fontsource/poppins/700.css";
import "@fontsource/poppins/800.css";
import "@fontsource/poppins/900.css";
import { SceneSpec, ShotSpec, VisualTheme } from "./types";
import { PhoneMockup } from "./components/PhoneMockup";
import { TerminalBrowserMockup } from "./components/TerminalBrowserMockup";
import { NodeNetworkFlow } from "./components/NodeNetworkFlow";
import { ComparisonSplit } from "./components/ComparisonSplit";
import { KineticCallout } from "./components/KineticCallout";
import { GeoMapScene } from "./components/GeoMapScene";
import { MediaCutaway } from "./components/MediaCutaway";
import { StatBarChart } from "./components/StatBarChart";
import { TimelineReveal } from "./components/TimelineReveal";
import { FullBleedBroll } from "./components/FullBleedBroll";
import { HeadlineCutout } from "./components/HeadlineCutout";
import { RapidStatBurst } from "./components/RapidStatBurst";
import { PaperCollageShot } from "./components/PaperCollageShot";
import { GeoVectorMap } from "./components/GeoVectorMap";
import { ThreeDExplainerShot } from "./components/ThreeDExplainerShot";
import { TacticalMapShot } from "./components/TacticalMapShot";
import { CodeExplainerScene } from "./components/CodeExplainerScene";
import {
  EditorialHighlightCard,
  EditorialBenchmarkChart,
  EditorialSpecGrid,
  EditorialSpeedMeter,
} from "./components/EditorialProCards";
import { WebEvidenceCard } from "./components/WebEvidenceCard";
import { EditorialCaptionsOverlay } from "./components/EditorialCaptionsOverlay";
import { ViralEffectsLayer, resolveShotEffect } from "./components/effects/ViralEffectsLayer";
import { sanitizeDocColors } from "./styles/typography";
import {
  AnimatedMapZoom,
  NewsHighlightCutout,
  AnimatedStatComparison,
  KineticImpactText,
} from "./components/DocuVisuals";

// Theme styling configurations matching app/core/video_standards.py
const THEME_STYLES: Record<VisualTheme, { bgColor: string; topScrim: string; bottomScrim: string }> = {
  editorial_doc: {
    bgColor: "#141312",
    topScrim: "linear-gradient(180deg, rgba(20, 19, 18, 0.50) 0%, rgba(20, 19, 18, 0) 100%)",
    bottomScrim: "linear-gradient(0deg, rgba(20, 19, 18, 0.52) 0%, rgba(20, 19, 18, 0.18) 50%, rgba(20, 19, 18, 0) 100%)",
  },
  sports_broadcast: {
    bgColor: "#030c1e",
    topScrim: "linear-gradient(180deg, rgba(3, 12, 30, 0.50) 0%, rgba(3, 12, 30, 0) 100%)",
    bottomScrim: "linear-gradient(0deg, rgba(3, 12, 30, 0.52) 0%, rgba(3, 12, 30, 0.18) 50%, rgba(3, 12, 30, 0) 100%)",
  },
  kinetic_mythbuster: {
    bgColor: "#09090b",
    topScrim: "linear-gradient(180deg, rgba(9, 9, 11, 0.50) 0%, rgba(9, 9, 11, 0) 100%)",
    bottomScrim: "linear-gradient(0deg, rgba(9, 9, 11, 0.52) 0%, rgba(9, 9, 11, 0.18) 50%, rgba(9, 9, 11, 0) 100%)",
  },
  case_study_essay: {
    bgColor: "#0a0f1d",
    topScrim: "linear-gradient(180deg, rgba(10, 15, 29, 0.50) 0%, rgba(10, 15, 29, 0) 100%)",
    bottomScrim: "linear-gradient(0deg, rgba(10, 15, 29, 0.52) 0%, rgba(10, 15, 29, 0.18) 50%, rgba(10, 15, 29, 0) 100%)",
  },
  cyber_explainer: {
    bgColor: "#020817",
    topScrim: "linear-gradient(180deg, rgba(2, 8, 23, 0.50) 0%, rgba(2, 8, 23, 0) 100%)",
    bottomScrim: "linear-gradient(0deg, rgba(2, 8, 23, 0.52) 0%, rgba(2, 8, 23, 0.18) 50%, rgba(2, 8, 23, 0) 100%)",
  },
  geo_cosmic_doc: {
    bgColor: "#060B18",
    topScrim: "linear-gradient(180deg, rgba(6, 11, 24, 0.55) 0%, rgba(6, 11, 24, 0) 100%)",
    bottomScrim: "linear-gradient(0deg, rgba(6, 11, 24, 0.62) 0%, rgba(6, 11, 24, 0.22) 50%, rgba(6, 11, 24, 0) 100%)",
  },
};

// Default fallback SceneSpec if rendered without props
const DEFAULT_SCENE_SPEC: SceneSpec = {
  video_id: "demo_remotion_spec",
  title: "AI & SIMULATION PARADIGM SHIFT",
  topic: "How Robots Learn Without Code",
  niche: "AI, Future Tech & Gadgets",
  format_blueprint: "cyber_explainer",
  visual_theme: "cyber_explainer",
  fps: 30,
  width: 1080,
  height: 1920,
  total_duration_seconds: 45,
  total_frames: 1350,
  shots: [{
    shot_id: 1, beat_type: "HOOK_CONTRAST", archetype: "kinetic_callout",
    duration_in_frames: 1350, start_frame: 0,
    headline: "Studio preview", sub_headline: "Your directed shots appear here",
    props: {headline: "Studio preview", subHeadline: "Your directed shots appear here",
      metricNumber: "", metricLabel: "", citationBadge: "", badgeText: ""},
  }],
};

const ShotDispatcher: React.FC<{ shot: ShotSpec }> = ({ shot }) => {
  const arch = shot.archetype as string;
  const { usesTopOverlay } = resolveShotEffect(shot);
  const cleanProps = usesTopOverlay
    ? { ...shot.props, showOverlay: false, isHookBanner: false, calloutLabel: undefined, creditText: "", sourceCitation: "" }
    : shot.props;
  switch (arch) {
    case "paper_collage":
      return <PaperCollageShot {...shot.props} />;
    case "geo_vector_map":
    case "animated_map_zoom":
    case "geo_map":
      return <GeoVectorMap {...shot.props} />;
    case "news_highlight_cutout":
      return <NewsHighlightCutout {...shot.props} />;
    case "headline_cutout":
      return <HeadlineCutout {...shot.props} />;
    case "timeline_reveal":
      return <TimelineReveal {...shot.props} />;
    case "node_network":
      return <NodeNetworkFlow {...shot.props} />;
    case "comparison_split":
      return <ComparisonSplit {...shot.props} />;
    case "media_cutaway":
      return <MediaCutaway {...shot.props} />;
    case "stat_bar_chart":
      return <StatBarChart {...shot.props} />;
    case "rapid_stat_burst":
      return <RapidStatBurst {...shot.props} />;
    case "animated_stat_comparison":
      return <AnimatedStatComparison {...shot.props} />;
    case "kinetic_callout":
      return <KineticCallout {...shot.props} />;
    case "phone_mockup":
      return <PhoneMockup {...shot.props} />;
    case "terminal_browser":
      return <TerminalBrowserMockup {...shot.props} />;
    case "photo":
    case "full_bleed_broll":
      return <FullBleedBroll {...cleanProps} />;
    case "kinetic_impact_text":
      return <KineticImpactText {...shot.props} />;
    case "tactical_map":
      return <TacticalMapShot {...shot.props} />;
    case "code_explainer":
      return <CodeExplainerScene {...shot.props} />;
    case "editorial_highlight_card":
      return <EditorialHighlightCard {...shot.props} />;
    case "editorial_benchmark_chart":
      return <EditorialBenchmarkChart {...shot.props} />;
    case "editorial_spec_grid":
      return <EditorialSpecGrid {...shot.props} />;
    case "editorial_speed_meter":
      return <EditorialSpeedMeter {...shot.props} />;
    case "web_evidence_card":
      return <WebEvidenceCard {...shot.props} />;
    case "three_d_explainer":
      return <ThreeDExplainerShot mode="three_d_explainer" {...cleanProps} />;
    case "four_d_depth_scene":
      return <ThreeDExplainerShot mode="four_d_depth_scene" {...shot.props} />;
    case "three_d_globe":
      return <ThreeDExplainerShot mode="three_d_globe" {...shot.props} />;
    default:
      return <FullBleedBroll {...cleanProps} />;
  }
};

const AnimatedShotWrapper: React.FC<{ shot: ShotSpec; bgColor?: string }> = ({ shot, bgColor = "#060B18" }) => {
  const frame = useCurrentFrame();
  const progress = Math.min(1, frame / Math.max(1, shot.duration_in_frames - 1));
  const rawEnter = Math.min(1, frame / 7);
  const enter = 1 - Math.pow(1 - rawEnter, 3);
  const transition = String(shot.transition_type || "cut");
  const selfAnimated = [
    "photo",
    "full_bleed_broll",
    "media_cutaway",
    "paper_collage",
    "headline_cutout",
    "news_highlight_cutout",
    "three_d_explainer",
    "four_d_depth_scene",
    "three_d_globe",
    "tactical_map",
  ].includes(shot.archetype as string);
  // Avoid stacking double zoom/pan transforms on components that animate their own camera motion
  const scale = selfAnimated ? 1 : 1 + 0.015 * progress;
  return (
    <div style={{
      position: "absolute", inset: 0, overflow: "hidden",
      backgroundColor: bgColor,
      clipPath: transition === "slide_wipe" ? `inset(0 ${100 * (1 - enter)}% 0 0)` : undefined,
      opacity: transition === "crossfade" ? enter : 1,
    }}>
      <div style={{ position: "absolute", inset: 0, transform: scale !== 1 ? `scale(${scale})` : undefined }}>
        <ViralEffectsLayer shot={shot}><ShotDispatcher shot={shot} /></ViralEffectsLayer>
      </div>
      {transition === "flash_cut" && frame < 3 && (
        <div style={{ position: "absolute", inset: 0, background: "#fff5dd", opacity: 0.16 * (1 - frame / 3), pointerEvents: "none" }} />
      )}
    </div>
  );
};


export const RemotionStudioMain: React.FC<SceneSpec> = (props) => {
  const spec = props.shots && props.shots.length > 0 ? props : DEFAULT_SCENE_SPEC;
  const anySpec = spec as SceneSpec & Record<string, any>;
  const themeTokens = anySpec.theme_tokens || anySpec.themeTokens || undefined;
  const currentTheme = spec.visual_theme && THEME_STYLES[spec.visual_theme]
    ? THEME_STYLES[spec.visual_theme]
    : THEME_STYLES.cyber_explainer;
  const { skinBg: activeBg } = sanitizeDocColors(
    undefined,
    undefined,
    themeTokens?.colors?.bg || spec.bg_color || currentTheme.bgColor
  );
  const surfaceMode = String(themeTokens?.surfaceMode || spec.surface_mode || "paper_grain");

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        backgroundColor: activeBg,
        position: "relative",
        overflow: "hidden",
      }}
    >
      {/* Background Gradient Scrims for Top Platform UI and Bottom ASS Subtitles */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 180,
          background: currentTheme.topScrim,
          zIndex: 4,
          pointerEvents: "none",
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          right: 0,
          height: 440,
          background: currentTheme.bottomScrim,
          zIndex: 4,
          pointerEvents: "none",
        }}
      />

      <div style={{position: "absolute", inset: 0, zIndex: 3, pointerEvents: "none",
        background: "radial-gradient(ellipse at 50% 44%, transparent 50%, rgba(0,0,0,0.28) 100%)"}} />
      {surfaceMode === "grid_hud" && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            zIndex: 3,
            pointerEvents: "none",
            opacity: 0.14,
            backgroundImage:
              "linear-gradient(rgba(148,163,184,0.22) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.22) 1px, transparent 1px)",
            backgroundSize: "52px 52px",
          }}
        />
      )}
      {surfaceMode === "halftone_press" && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            zIndex: 3,
            pointerEvents: "none",
            opacity: 0.16,
            backgroundImage: "radial-gradient(rgba(255,255,255,0.24) 1.5px, transparent 1.5px)",
            backgroundSize: "24px 24px",
          }}
        />
      )}
      {surfaceMode === "scanline_noir" && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            zIndex: 3,
            pointerEvents: "none",
            opacity: 0.12,
            backgroundImage: "repeating-linear-gradient(0deg, rgba(0,0,0,0.45) 0px, rgba(0,0,0,0.45) 2px, transparent 2px, transparent 6px)",
          }}
        />
      )}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          inset: 0,
          pointerEvents: "none",
          zIndex: 3,
          opacity: surfaceMode === "paper_grain" ? 0.045 : 0.02,
          backgroundImage: "radial-gradient(rgba(255,255,255,0.45) 1px, transparent 0)",
          backgroundSize: "18px 18px",
        }}
      />
      {spec.shots.map((shot, index) => (
        <Sequence
          key={shot.shot_id}
          from={shot.start_frame}
          durationInFrames={shot.duration_in_frames}
        >
          {index > 0 &&
            ["crossfade", "slide_wipe"].includes(String(shot.transition_type)) &&
            !spec.shots[index - 1]?.props?.isVideo &&
            !spec.shots[index - 1]?.props?.videoUrl && (
              <Sequence durationInFrames={Math.min(6, shot.duration_in_frames)}>
                <Freeze frame={Math.max(0, spec.shots[index - 1].duration_in_frames - 1)}>
                  <AnimatedShotWrapper shot={spec.shots[index - 1]} bgColor={activeBg} />
                </Freeze>
              </Sequence>
            )}
          <AnimatedShotWrapper shot={shot} bgColor={activeBg} />
        </Sequence>
      ))}
      {/* Subtle radial dark caption shadow (capshade) over bottom subtitle zone for gold active-word legibility */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          bottom: 0,
          height: 520,
          background:
            "radial-gradient(ellipse 92% 70% at 50% 66%, rgba(2, 6, 16, 0.86) 0%, rgba(2, 6, 16, 0.56) 46%, rgba(2, 6, 16, 0.08) 78%, transparent 100%)",
          pointerEvents: "none",
          zIndex: 6,
        }}
      />
      {anySpec.use_native_captions && Array.isArray(anySpec.native_captions) && anySpec.native_captions.length > 0 && (
        <EditorialCaptionsOverlay
          segments={anySpec.native_captions}
          styleVariant={String(anySpec.caption_style || "royal_blue_pill")}
        />
      )}
    </div>
  );
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition<any, any>
        id="RemotionStudioMain"
        component={RemotionStudioMain}
        calculateMetadata={({ props }) => {
          return {
            durationInFrames: Number(props?.total_frames) || 1350,
            fps: Number(props?.fps) || 30,
            width: Number(props?.width) || 1080,
            height: Number(props?.height) || 1920,
          };
        }}
        durationInFrames={1350}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={DEFAULT_SCENE_SPEC}
      />
      <Composition
        id="PhoneMockupComp"
        component={PhoneMockup}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="TerminalComp"
        component={TerminalBrowserMockup}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="NodeNetworkComp"
        component={NodeNetworkFlow}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="ComparisonComp"
        component={ComparisonSplit}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="KineticComp"
        component={KineticCallout}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="GeoMapComp"
        component={GeoMapScene}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="MediaCutawayComp"
        component={MediaCutaway}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="StatBarChartComp"
        component={StatBarChart}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="TimelineRevealComp"
        component={TimelineReveal}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="FullBleedBrollComp"
        component={FullBleedBroll}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="HeadlineCutoutComp"
        component={HeadlineCutout}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="RapidStatBurstComp"
        component={RapidStatBurst}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="AnimatedMapZoomComp"
        component={AnimatedMapZoom}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="NewsHighlightCutoutComp"
        component={NewsHighlightCutout}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="AnimatedStatComparisonComp"
        component={AnimatedStatComparison}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="KineticImpactTextComp"
        component={KineticImpactText}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="PaperCollageComp"
        component={PaperCollageShot}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="GeoVectorMapComp"
        component={GeoVectorMap}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition<any, any>
        id="ThreeDExplainerTestComp"
        component={ThreeDExplainerShot}
        durationInFrames={90}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{
          mode: "three_d_explainer",
          headline: "HOW SYSTEMS SCALE FAST",
          isHookBanner: true,
          hookTopLine: "HOW GLOBAL SYSTEMS",
          hookYellowLine: "SCALE 100X FASTER",
          calloutLabel: "169.29 CR",
          calloutSub: "VERIFIED SCALE",
          showPointerPin: false,
        }}
      />
      <Composition<any, any>
        id="ThreeDGlobeTestComp"
        component={ThreeDExplainerShot}
        durationInFrames={90}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{
          mode: "three_d_globe",
          headline: "GLOBAL CORRIDOR VIEW",
          subHeadline: "Dynamic latitude and longitude spherical camera pan",
          badgeText: "3D GLOBE",
          destCoords: [35.0, 105.0],
        }}
      />
    
      <Composition
        id="V2ShortStudio"
        component={V2StudioComposition as any}
        durationInFrames={1350}
        fps={30}
        width={1080}
        height={1920}
        calculateMetadata={({ props }: any) => {
          const total = Number(props?.spec?.total_frames || 1350);
          return {
            durationInFrames: Math.max(90, Math.min(2400, total)),
            fps: Number(props?.spec?.fps || 30),
            width: 1080,
            height: 1920,
          };
        }}
        defaultProps={{ spec: undefined as any }}
      />
          <Composition
        id="V3ShortStudio"
        component={V3StudioComposition}
        durationInFrames={300}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{ spec: DEFAULT_V3_SPEC }}
        calculateMetadata={({ props }: { props: { spec?: V3SceneSpec } }) => {
          const sp = props?.spec;
          return {
            durationInFrames: Math.max(60, Math.min(3600, Math.round(sp?.total_frames || 300))),
            fps: sp?.fps || 30,
          };
        }}
      />
</>
  );
};
