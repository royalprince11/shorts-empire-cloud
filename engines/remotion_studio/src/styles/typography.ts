export const FONT_DISPLAY = "'Anton', 'Impact', 'Arial Black', sans-serif";
export const FONT_BODY = "'Poppins', system-ui, -apple-system, 'Segoe UI', sans-serif";

export const DOC_PALETTE = {
  obsidian: "#060B18",
  obsidianDeep: "#030712",
  gold: "#F5B93C",
  crimson: "#FF4A2A",
  ice: "#F8FAFC",
  slateSub: "#CBD5E1",
  seaSteel: "#38BDF8",
} as const;

const PURPLE_HEX_RE = /^#?(?:6[3-9a-f]|7[0-9a-f]|8[0-9a-f]|9[0-9a-f]|a[0-9a-f]|b[0-9a-f]|c[0-9a-f]|d[0-9a-f])[0-9a-f]{2}(?:d[0-9a-f]|e[0-9a-f]|f[0-9a-f])$/i;

function isNeonPurple(hex?: string): boolean {
  const c = (hex || "").trim().toLowerCase();
  if (!c) return false;
  if (
    [
      "#8b5cf6",
      "#a855f7",
      "#6366f1",
      "#d946ef",
      "#c084fc",
      "#9333ea",
      "#7c3aed",
      "#ec4899",
      "#818cf8",
      "#050212",
      "#050214",
      "#0c0724",
    ].includes(c)
  ) {
    return true;
  }
  const m = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(c);
  if (!m) return PURPLE_HEX_RE.test(c);
  const r = parseInt(m[1], 16);
  const g = parseInt(m[2], 16);
  const b = parseInt(m[3], 16);
  // High blue + significant red with depressed green => magenta/purple/violet
  return b > 140 && r > 80 && g < Math.min(r, b) * 0.72;
}

export function sanitizeDocColors(
  primary?: string,
  secondary?: string,
  skinBg?: string
): { primary: string; secondary: string; skinBg: string } {
  return {
    primary: !primary || isNeonPurple(primary) ? DOC_PALETTE.crimson : primary,
    secondary: !secondary || isNeonPurple(secondary) ? DOC_PALETTE.gold : secondary,
    skinBg: !skinBg || isNeonPurple(skinBg) ? DOC_PALETTE.obsidian : skinBg,
  };
}
