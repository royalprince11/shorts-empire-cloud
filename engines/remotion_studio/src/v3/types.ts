export type V3Mood = "cyan_tech" | "gold_geo" | "emerald_finance" | "amber_story";

export type V3VisualNeed =
  | "real_media"
  | "data_graphic"
  | "mechanism_diagram"
  | "geo_map"
  | "hero_3d"
  | "editorial_quote";

export interface V3DataPoint {
  label: string;
  value: number;
  display?: string;
  highlight?: boolean;
  delta?: string;
}

export interface V3DataGraphic {
  chart_type?: "stat_focus" | "leaderboard" | "bar_compare" | "trend_line";
  title?: string;
  eyebrow?: string;
  unit?: string;
  primary_value?: string;
  primary_label?: string;
  sub_badge?: string;
  points?: V3DataPoint[];
}

export interface V3MechanismStep {
  tag: string;
  text: string;
}

export interface V3MechanismDiagram {
  title?: string;
  eyebrow?: string;
  steps?: V3MechanismStep[];
}

export interface V3Explainer3DCallout {
  tag: string;
  label: string;
}

export interface V3Explainer3D {
  eyebrow?: string;
  title?: string;
  callouts?: V3Explainer3DCallout[];
}

export interface V3EditorialQuote {
  publisher?: string;
  headline?: string;
  highlight_phrase?: string;
  date_label?: string;
}

export interface V3Beat {
  beat_id: number;
  role?: string;
  caption_text: string;
  visual_need: V3VisualNeed;
  start_frame: number;
  end_frame: number;
  duration_frames: number;
  image_url?: string;
  video_url?: string;
  secondary_image_url?: string;
  secondary_video_url?: string;
  bg_image_url?: string;
  bg_video_url?: string;
  native_labels?: boolean;
  lower_third_tag?: string;
  source_credit?: string;
  hero_3d_template?: string;
  map_from?: string;
  map_to?: string;
  map_label?: string;
  data_graphic?: V3DataGraphic;
  mechanism_diagram?: V3MechanismDiagram;
  editorial_quote?: V3EditorialQuote;
  explainer_3d?: V3Explainer3D;
}

export interface V3CaptionWord {
  word: string;
  start_frame?: number;
  end_frame?: number;
}

export interface V3CaptionSegment {
  text: string;
  start_frame: number;
  end_frame: number;
  words?: V3CaptionWord[];
}

export interface V3SceneSpec {
  title: string;
  domain?: string;
  hook_top: string;
  hook_accent: string;
  accent_mood: V3Mood;
  fps: number;
  total_frames: number;
  audio_url?: string;
  beats: V3Beat[];
  captions: V3CaptionSegment[];
}
