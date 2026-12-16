export type BeatType = 
  | "HOOK_CONTRAST"
  | "CONTEXT_SETUP"
  | "MECHANISM_BREAKDOWN"
  | "SCALE_EVIDENCE"
  | "PAYOFF_LOOP";

export type EngineType = 
  | "remotion_ui"
  | "remotion_geo"
  | "blender_3d"
  | "hybrid_kaggle_ai";

export type ComponentArchetype = 
  | "terminal_browser"
  | "phone_mockup"
  | "node_network"
  | "comparison_split"
  | "kinetic_callout"
  | "geo_map"
  | "media_cutaway"
  | "stat_bar_chart"
  | "timeline_reveal"
  | "full_bleed_broll"
  | "headline_cutout"
  | "rapid_stat_burst"
  | "paper_collage"
  | "geo_vector_map"
  | "animated_map_zoom"
  | "news_highlight_cutout"
  | "animated_stat_comparison"
  | "kinetic_impact_text"
  | "three_d_explainer"
  | "four_d_depth_scene"
  | "three_d_globe"
  | "tactical_map"
  | "code_explainer"
  | "editorial_highlight_card"
  | "editorial_benchmark_chart"
  | "editorial_spec_grid"
  | "editorial_speed_meter"
  | "web_evidence_card";

export type VisualTheme = 
  | "editorial_doc"
  | "sports_broadcast"
  | "kinetic_mythbuster"
  | "case_study_essay"
  | "cyber_explainer"
  | "geo_cosmic_doc";

export type VisualStyleOption =
  | "AUTO"
  | "auto_director"
  | "three_d_explainer"
  | "paper_documentary"
  | "geo_map_explainer"
  | "3d_ai_broll";

export interface ShotSpec {
  shot_id: number;
  beat_type: BeatType;
  archetype: ComponentArchetype;
  duration_in_frames: number;
  start_frame: number;
  headline: string;
  sub_headline?: string;
  layout_variant?: string;
  surface_mode?: string;
  font_style?: string;
  transition_type?: "zoom_punch" | "slide_wipe" | "crossfade" | "cut";
  theme?: {
    primary_color: string;
    secondary_color: string;
    bg_gradient_start: string;
    bg_gradient_end: string;
  };
  effect_id?: string;
  effect_name?: string;
  effect_engine?: string;
  effect_pack?: string;
  props: Record<string, any>;
}

export interface SceneSpec {
  video_id: string;
  title: string;
  topic: string;
  niche: string;
  format_blueprint?: string;
  visual_theme?: VisualTheme;
  visual_style?: VisualStyleOption;
  skin_id?: string;
  bg_color?: string;
  surface_mode?: string;
  font_style?: string;
  transition_style?: "zoom_punch" | "slide_wipe" | "crossfade" | "cut";
  fps: number;
  width: number;
  height: number;
  total_duration_seconds: number;
  total_frames: number;
  shots: ShotSpec[];
  use_native_captions?: boolean;
  caption_style?: string;
  native_captions?: Array<{
    startFrame: number;
    endFrame: number;
    words: Array<{ text: string; startFrame: number; endFrame: number }>;
  }>;
}
