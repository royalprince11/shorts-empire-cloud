import { V3Mood } from "./types";

export const FONT_DISPLAY = '"Anton", "Poppins", sans-serif';
export const FONT_UI = '"Poppins", -apple-system, BlinkMacSystemFont, sans-serif';

export interface V3Palette {
  bgDeep: string;
  bgElevated: string;
  glassFill: string;
  glassBorder: string;
  accent: string;
  accentSoft: string;
  accentGlow: string;
  secondary: string;
  inkPrimary: string;
  inkMuted: string;
  inkBadge: string;
}

export const V3_PALETTES: Record<V3Mood, V3Palette> = {
  cyan_tech: {
    bgDeep: "#060B14",
    bgElevated: "#0C1526",
    glassFill: "rgba(13, 22, 39, 0.84)",
    glassBorder: "rgba(56, 189, 248, 0.28)",
    accent: "#38BDF8",
    accentSoft: "rgba(56, 189, 248, 0.16)",
    accentGlow: "rgba(56, 189, 248, 0.38)",
    secondary: "#FACC15",
    inkPrimary: "#F8FAFC",
    inkMuted: "#94A3B8",
    inkBadge: "#04101E",
  },
  gold_geo: {
    bgDeep: "#080A11",
    bgElevated: "#131722",
    glassFill: "rgba(18, 22, 34, 0.86)",
    glassBorder: "rgba(245, 158, 11, 0.30)",
    accent: "#F59E0B",
    accentSoft: "rgba(245, 158, 11, 0.16)",
    accentGlow: "rgba(245, 158, 11, 0.38)",
    secondary: "#38BDF8",
    inkPrimary: "#FAF8F5",
    inkMuted: "#A1A1AA",
    inkBadge: "#140D02",
  },
  emerald_finance: {
    bgDeep: "#050C0F",
    bgElevated: "#0A191E",
    glassFill: "rgba(10, 24, 29, 0.86)",
    glassBorder: "rgba(16, 185, 129, 0.30)",
    accent: "#10B981",
    accentSoft: "rgba(16, 185, 129, 0.16)",
    accentGlow: "rgba(16, 185, 129, 0.38)",
    secondary: "#FACC15",
    inkPrimary: "#F8FAFC",
    inkMuted: "#94A3B8",
    inkBadge: "#031A12",
  },
  amber_story: {
    bgDeep: "#0A090D",
    bgElevated: "#16141C",
    glassFill: "rgba(22, 19, 29, 0.86)",
    glassBorder: "rgba(251, 146, 60, 0.30)",
    accent: "#FB923C",
    accentSoft: "rgba(251, 146, 60, 0.16)",
    accentGlow: "rgba(251, 146, 60, 0.38)",
    secondary: "#FDE047",
    inkPrimary: "#FAF7F2",
    inkMuted: "#A8A29E",
    inkBadge: "#1A0C02",
  },
};

export function resolvePalette(mood?: string): V3Palette {
  if (mood && mood in V3_PALETTES) {
    return V3_PALETTES[mood as V3Mood];
  }
  return V3_PALETTES.cyan_tech;
}

// Strict 1080x1920 Safe-Zone Coordinates (Zero Overlap Guarantee)
export const SAFE_ZONES = {
  TOP_PILL_Y: 96,
  HOOK_TOP_Y: 112,
  STAGE_TOP: 340,
  STAGE_BOTTOM: 1410,
  LOWER_THIRD_Y: 1425,
  CAPTION_Y: 1555,
  SIDE_PAD: 60,
} as const;
