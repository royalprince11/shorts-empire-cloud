/**
 * Shared Cloudflare Pages backend library for Shorts Empire Studio.
 * Schema & defaults stay 1:1 aligned with brain/studio_config.py & .github/workflows/daily_shorts_autopilot.yml.
 * Zero-fake-status rule: every sync, telemetry, and publish status reflects real API responses.
 */

export const NICHE_ALIASES = {
  facttechz: "science_mystery",
  ai_hacks: "tech_ai",
  news: "breaking_news",
  science_space: "science_mystery",
  history_mystery: "history_untold",
  world_geopolitics: "india_geopolitics",
  geopolitics: "india_geopolitics",
  cricket: "cricket_sports",
  finance: "finance_business",
  ai: "tech_ai",
};

export const BUILTIN_NICHES = [
  "finance_business",
  "tech_ai",
  "india_geopolitics",
  "breaking_news",
  "cricket_sports",
  "science_mystery",
  "history_untold",
];

export const STYLE_LIST = ["auto", "finance_pro", "tech_glass", "aevy_doc", "mystery_dark", "viral_fast"];
export const VOICE_LIST = ["shubh", "aditya", "rahul", "ritu", "priya"];
export const PACE_LIST = [0.95, 1.0, 1.06, 1.12, 1.18];
export const APPROVAL_MODES = ["approval_required", "auto_publish", "draft_only"];

export const DEFAULT_CATEGORIES = {
  finance_business: {
    label: "Finance & Business",
    emoji: "💹",
    enabled: true,
    custom: false,
    style: "finance_pro",
    speaker: "shubh",
    approval_mode: "approval_required",
    schedule_slots_ist: ["09:00", "19:30"],
    max_posts_per_day: 2,
    auto_breaking: false,
    yt_channel_label: "Finance & Business Shorts",
    yt_channel_handle: "",
    yt_channel_id: "",
    yt_category_id: "25",
    yt_privacy: "unlisted",
    yt_hashtags: ["#Shorts", "#FinanceIndia", "#BusinessCaseStudy"],
    ig_account_handle: "",
    ig_account_id: "",
    ig_caption_preset: "#FinanceIndia #BusinessShorts #ReelsIndia",
    ig_enabled: true,
    yt_enabled: true,
    keywords: "India economy, RBI, startups, corporate strategy, valuation",
  },
  tech_ai: {
    label: "Tech & AI",
    emoji: "🤖",
    enabled: true,
    custom: false,
    style: "tech_glass",
    speaker: "aditya",
    approval_mode: "approval_required",
    schedule_slots_ist: ["12:30", "21:00"],
    max_posts_per_day: 2,
    auto_breaking: false,
    yt_channel_label: "Tech & AI Studio",
    yt_channel_handle: "",
    yt_channel_id: "",
    yt_category_id: "28",
    yt_privacy: "unlisted",
    yt_hashtags: ["#Shorts", "#AI", "#TechIndia"],
    ig_account_handle: "",
    ig_account_id: "",
    ig_caption_preset: "#AI #TechReels #ShortsIndia",
    ig_enabled: true,
    yt_enabled: true,
    keywords: "OpenAI, Gemini, semiconductors, robotics, AI breakthroughs",
  },
  india_geopolitics: {
    label: "India & Geopolitics",
    emoji: "🌍",
    enabled: true,
    custom: false,
    style: "aevy_doc",
    speaker: "shubh",
    approval_mode: "approval_required",
    schedule_slots_ist: ["18:30"],
    max_posts_per_day: 1,
    auto_breaking: false,
    yt_channel_label: "India Geopolitics Desk",
    yt_channel_handle: "",
    yt_channel_id: "",
    yt_category_id: "25",
    yt_privacy: "unlisted",
    yt_hashtags: ["#Shorts", "#Geopolitics", "#India"],
    ig_account_handle: "",
    ig_account_id: "",
    ig_caption_preset: "#Geopolitics #India #CurrentAffairs",
    ig_enabled: true,
    yt_enabled: true,
    keywords: "India diplomacy, defense deals, corridors, trade routes",
  },
  breaking_news: {
    label: "Breaking News",
    emoji: "🚨",
    enabled: true,
    custom: false,
    style: "aevy_doc",
    speaker: "aditya",
    approval_mode: "approval_required",
    schedule_slots_ist: ["08:30", "17:30"],
    max_posts_per_day: 2,
    auto_breaking: true,
    yt_channel_label: "Breaking News Desk",
    yt_channel_handle: "",
    yt_channel_id: "",
    yt_category_id: "25",
    yt_privacy: "unlisted",
    yt_hashtags: ["#Shorts", "#BreakingNews", "#IndiaNews"],
    ig_account_handle: "",
    ig_account_id: "",
    ig_caption_preset: "#BreakingNews #IndiaNews #Reels",
    ig_enabled: true,
    yt_enabled: true,
    keywords: "Major policy shifts, breaking India updates, big announcements",
  },
  cricket_sports: {
    label: "Cricket & Sports",
    emoji: "🏏",
    enabled: true,
    custom: false,
    style: "viral_fast",
    speaker: "rahul",
    approval_mode: "approval_required",
    schedule_slots_ist: ["16:00", "20:00"],
    max_posts_per_day: 2,
    auto_breaking: false,
    yt_channel_label: "Cricket Tactical Studio",
    yt_channel_handle: "",
    yt_channel_id: "",
    yt_category_id: "17",
    yt_privacy: "unlisted",
    yt_hashtags: ["#Shorts", "#Cricket", "#IPL"],
    ig_account_handle: "",
    ig_account_id: "",
    ig_caption_preset: "#Cricket #IPL #CricketReels",
    ig_enabled: true,
    yt_enabled: true,
    keywords: "BCCI, IPL, Indian Cricket Team, records, tactical moments",
  },
  science_mystery: {
    label: "Science & Mystery",
    emoji: "🚀",
    enabled: true,
    custom: false,
    style: "mystery_dark",
    speaker: "shubh",
    approval_mode: "approval_required",
    schedule_slots_ist: ["11:00", "20:30"],
    max_posts_per_day: 1,
    auto_breaking: false,
    yt_channel_label: "Science & Space Studio",
    yt_channel_handle: "",
    yt_channel_id: "",
    yt_category_id: "28",
    yt_privacy: "unlisted",
    yt_hashtags: ["#Shorts", "#ScienceFacts", "#Space"],
    ig_account_handle: "",
    ig_account_id: "",
    ig_caption_preset: "#Space #ScienceFacts #ISRO",
    ig_enabled: true,
    yt_enabled: true,
    keywords: "ISRO, NASA, space anomalies, physics mysteries, deep sea",
  },
  history_untold: {
    label: "History Untold",
    emoji: "🏛️",
    enabled: true,
    custom: false,
    style: "mystery_dark",
    speaker: "shubh",
    approval_mode: "approval_required",
    schedule_slots_ist: ["14:00"],
    max_posts_per_day: 1,
    auto_breaking: false,
    yt_channel_label: "Untold History India",
    yt_channel_handle: "",
    yt_channel_id: "",
    yt_category_id: "27",
    yt_privacy: "unlisted",
    yt_hashtags: ["#Shorts", "#IndianHistory", "#UntoldHistory"],
    ig_account_handle: "",
    ig_account_id: "",
    ig_caption_preset: "#IndianHistory #UntoldHistory #Reels",
    ig_enabled: true,
    yt_enabled: true,
    keywords: "Archaeology, ancient Indian kingdoms, forgotten inventions",
  },
};

export const DEFAULT_SETTINGS = {
  version: 2,
  updated_at: "",
  universal: {
    default_style: "aevy_doc",
    default_speaker: "shubh",
    default_pace: 1.06,
    target_duration_sec: 52,
    resolution: "1080x1920",
    fps: 30,
    research_freshness: "week",
    approval_mode: "approval_required",
    duplicate_guard_days: 30,
    vision_gate_strict: true,
    bgm_mix_gain: 0.85,
    default_platforms: ["youtube", "instagram"],
    fallback_policy: "Sarvam 402 -> Gemini Flash / Gemini Neural TTS -> Cloudflare Llama / FLUX",
  },
  platforms: {
    youtube: {
      enabled: true,
      default_channel_label: "Universal YouTube Fallback",
      default_channel_handle: "",
      default_privacy: "unlisted",
      default_language: "hi",
      self_declared_made_for_kids: false,
      auto_upload_on_approved: true,
    },
    instagram: {
      enabled: true,
      default_account_handle: "",
      share_to_feed: true,
      auto_upload_on_approved: true,
    },
  },
  categories: DEFAULT_CATEGORIES,
};

export const PIPELINE_PHASES = [
  { key: "radar_scan", label: "1. Radar Scan" },
  { key: "playbook_training", label: "2. Playbook Training" },
  { key: "research", label: "3. Deep Research" },
  { key: "script_critic", label: "4. Script & Critic" },
  { key: "voice_tts", label: "5. Voice TTS" },
  { key: "visuals_gate", label: "6. Visuals & VisionGate" },
  { key: "remotion_render", label: "7. Remotion 9:16 Render" },
  { key: "supabase_sync", label: "8. Supabase Sync" },
  { key: "schedule_publish", label: "9. Approval / Publish" },
];

export function jsonResp(data, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
      ...extraHeaders,
    },
  });
}

export function requirePin(request, env) {
  const expected = String(env.STUDIO_PIN || "").trim();
  if (!expected) return null;
  const got = String(request.headers.get("x-studio-pin") || "").trim();
  if (got !== expected) {
    return jsonResp({ ok: false, pin_required: true, error: "Invalid Studio PIN" }, 401);
  }
  return null;
}

export function slugifyCategory(raw) {
  const s = String(raw || "")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
  if (NICHE_ALIASES[s]) return NICHE_ALIASES[s];
  return (s || "breaking_news").slice(0, 48);
}

export function normalizeChoiceInputs({ action = "auto_render", niche = "tech_ai", style = "auto", topic = "", channel_id = "", content_mode = "", yt_privacy = "unlisted", job_id = "", runConfigObj = {} }) {
  const targetSlug = slugifyCategory(niche);
  const safeNicheChoice = BUILTIN_NICHES.includes(targetSlug) ? targetSlug : "breaking_news";
  const safeStyleChoice = STYLE_LIST.includes(style) ? style : "auto";
  const safeAction = ["auto_render", "daily_scan", "publish_due", "force_sync"].includes(action) ? action : "auto_render";
  const safePrivacy = ["public", "unlisted", "private"].includes(yt_privacy) ? yt_privacy : "unlisted";
  return {
    action: safeAction,
    niche: safeNicheChoice,
    topic: String(topic || ""),
    style: safeStyleChoice,
    channel_id: String(channel_id || targetSlug),
    content_mode: String(content_mode || targetSlug),
    yt_privacy: safePrivacy,
    job_id: String(job_id || ""),
    custom_category: targetSlug,
    run_config_json: JSON.stringify(runConfigObj || {}).slice(0, 950),
  };
}

export function istNow(date = new Date()) {
  const ms = date.getTime() + 19800000;
  const d = new Date(ms);
  const pad = (n) => String(n).padStart(2, "0");
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const iso = `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}T${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())}+05:30`;
  const display = `${pad(d.getUTCDate())} ${months[d.getUTCMonth()]} ${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())} IST`;
  return { iso, display, dateObj: d, ms };
}

export function computeNextSlotIst(slots = ["09:00", "19:30"], customIst = "") {
  if (customIst && String(customIst).trim()) return String(customIst).trim();
  const { dateObj } = istNow();
  const validSlots = (Array.isArray(slots) && slots.length ? slots : ["09:00", "19:30"])
    .map((s) => String(s).trim())
    .filter((s) => /^\d{1,2}:\d{2}$/.test(s))
    .sort();
  if (!validSlots.length) return istNow(new Date(Date.now() + 7200000)).iso;

  const curMins = dateObj.getUTCHours() * 60 + dateObj.getUTCMinutes();
  const pad = (n) => String(n).padStart(2, "0");
  for (const s of validSlots) {
    const [hh, mm] = s.split(":").map(Number);
    if (hh * 60 + mm >= curMins + 30) {
      return `${dateObj.getUTCFullYear()}-${pad(dateObj.getUTCMonth() + 1)}-${pad(dateObj.getUTCDate())}T${pad(hh)}:${pad(mm)}:00+05:30`;
    }
  }
  const tmrw = new Date(dateObj.getTime() + 86400000);
  const [hh, mm] = validSlots[0].split(":").map(Number);
  return `${tmrw.getUTCFullYear()}-${pad(tmrw.getUTCMonth() + 1)}-${pad(tmrw.getUTCDate())}T${pad(hh)}:${pad(mm)}:00+05:30`;
}

export function getGhConfig(env) {
  const token = String(env.GITHUB_PAT || env.GH_TOKEN || "").trim();
  const repo = String(env.GITHUB_REPO || "royalprince11/Social-Media-Automation").trim();
  const workflow = String(env.GITHUB_WORKFLOW || "daily_shorts_autopilot.yml").trim();
  return { token, repo, workflow, configured: Boolean(token && repo) };
}

export async function ghFetch(env, path, opts = {}) {
  const cfg = getGhConfig(env);
  if (!cfg.configured) {
    return { ok: false, status: 0, data: null, error: "Missing GITHUB_PAT in Cloudflare Pages env" };
  }
  const url = path.startsWith("http") ? path : `https://api.github.com${path}`;
  try {
    const res = await fetch(url, {
      method: opts.method || "GET",
      headers: {
        Authorization: `Bearer ${cfg.token}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "Shorts-Empire-Studio",
        ...(opts.body ? { "Content-Type": "application/json" } : {}),
      },
      body: opts.body ? (typeof opts.body === "string" ? opts.body : JSON.stringify(opts.body)) : undefined,
    });
    const text = await res.text();
    let data = null;
    try {
      data = text ? JSON.parse(text) : null;
    } catch {
      data = text;
    }
    return {
      ok: res.ok,
      status: res.status,
      data,
      error: res.ok ? "" : `GitHub HTTP ${res.status}: ${String(text).slice(0, 240)}`,
    };
  } catch (err) {
    return { ok: false, status: 0, data: null, error: String(err) };
  }
}

export function getSbConfig(env) {
  const rawUrl = String(env.SUPABASE_URL || "").trim();
  let url = "";
  try {
    url = rawUrl ? new URL(rawUrl).origin : "";
  } catch {
    url = rawUrl.replace(/\/+$/, "");
  }
  const key = String(env.SUPABASE_SERVICE_ROLE_KEY || env.SUPABASE_KEY || env.SUPABASE_SECRET_KEY || "").trim();
  return { url, key, configured: Boolean(url && key) };
}

export function sbRestHeaders(sbKey, extra = {}) {
  const h = { apikey: sbKey, ...extra };
  if (sbKey.startsWith("eyJ")) {
    h.Authorization = `Bearer ${sbKey}`;
  }
  return h;
}

export function sbStorageHeaders(sbKey, extra = {}) {
  return {
    apikey: sbKey,
    Authorization: `Bearer ${sbKey}`,
    ...extra,
  };
}

export async function sbRest(env, pathWithQuery, opts = {}) {
  const cfg = getSbConfig(env);
  if (!cfg.configured) {
    return { ok: false, status: 0, data: null, error: "Supabase URL/Key not configured", missingTable: false };
  }
  const headers = sbRestHeaders(cfg.key, {
    ...(opts.body ? { "Content-Type": "application/json" } : {}),
    ...(opts.prefer ? { Prefer: opts.prefer } : {}),
    ...(opts.headers || {}),
  });
  try {
    const res = await fetch(`${cfg.url}/rest/v1/${pathWithQuery.replace(/^\/+/, "")}`, {
      method: opts.method || "GET",
      headers,
      body: opts.body ? (typeof opts.body === "string" ? opts.body : JSON.stringify(opts.body)) : undefined,
    });
    const text = await res.text();
    let data = null;
    try {
      data = text ? JSON.parse(text) : null;
    } catch {
      data = text;
    }
    const errStr = res.ok ? "" : `HTTP ${res.status}: ${String(text).slice(0, 240)}`;
    const missingTable = !res.ok && (res.status === 404 || errStr.includes("PGRST205"));
    return { ok: res.ok, status: res.status, data, error: errStr, missingTable };
  } catch (err) {
    return { ok: false, status: 0, data: null, error: String(err), missingTable: false };
  }
}

export async function sbStorageGetJson(env, objectPath) {
  const cfg = getSbConfig(env);
  if (!cfg.configured) {
    return { ok: false, status: 0, data: null, error: "Supabase not configured", notFound: false };
  }
  const clean = String(objectPath || "").replace(/^\/+/, "");
  try {
    const res = await fetch(`${cfg.url}/storage/v1/object/shorts-vault/${clean}?t=${Date.now()}`, {
      method: "GET",
      headers: sbStorageHeaders(cfg.key, { "Cache-Control": "no-cache" }),
    });
    if (res.status === 404 || res.status === 400) {
      const txt = await res.text().catch(() => "");
      const isMissing = res.status === 404 || txt.includes("not_found") || txt.includes("Object not found");
      if (isMissing) return { ok: false, status: res.status, data: null, error: "Object not found", notFound: true };
      return { ok: false, status: res.status, data: null, error: txt.slice(0, 200), notFound: false };
    }
    if (!res.ok) {
      const txt = await res.text().catch(() => "");
      return { ok: false, status: res.status, data: null, error: `Storage HTTP ${res.status}: ${txt.slice(0, 200)}`, notFound: false };
    }
    const data = await res.json();
    return { ok: true, status: res.status, data, error: "", notFound: false };
  } catch (err) {
    return { ok: false, status: 0, data: null, error: String(err), notFound: false };
  }
}

export async function sbStoragePutJson(env, objectPath, payload) {
  const cfg = getSbConfig(env);
  if (!cfg.configured) {
    return { ok: false, status: 0, error: "Supabase not configured" };
  }
  const clean = String(objectPath || "").replace(/^\/+/, "");
  const body = JSON.stringify(payload, null, 2);
  for (const method of ["PUT", "POST"]) {
    try {
      const res = await fetch(`${cfg.url}/storage/v1/object/shorts-vault/${clean}`, {
        method,
        headers: sbStorageHeaders(cfg.key, {
          "Content-Type": "application/json",
          "x-upsert": "true",
        }),
        body,
      });
      if (res.ok) return { ok: true, status: res.status, error: "" };
      if (method === "PUT" && res.status === 404) continue;
      const txt = await res.text().catch(() => "");
      return { ok: false, status: res.status, error: `Storage HTTP ${res.status}: ${txt.slice(0, 200)}` };
    } catch (err) {
      return { ok: false, status: 0, error: String(err) };
    }
  }
  return { ok: false, status: 500, error: "Storage PUT/POST failed" };
}

export function ensureSettingsShape(raw) {
  const base = structuredClone(DEFAULT_SETTINGS);
  if (!raw || typeof raw !== "object") return base;

  if (raw.universal && typeof raw.universal === "object") {
    Object.assign(base.universal, raw.universal);
  }
  if (raw.platforms && typeof raw.platforms === "object") {
    for (const p of ["youtube", "instagram"]) {
      if (raw.platforms[p] && typeof raw.platforms[p] === "object") {
        Object.assign(base.platforms[p], raw.platforms[p]);
      }
    }
  }
  const rawCats = raw.categories && typeof raw.categories === "object" ? raw.categories : {};
  for (const [k, v] of Object.entries(rawCats)) {
    const slug = slugifyCategory(k);
    if (!v || typeof v !== "object") continue;
    const prev = base.categories[slug]
      ? structuredClone(base.categories[slug])
      : {
          label: String(v.label || slug.replace(/_/g, " ")),
          emoji: String(v.emoji || "📌"),
          enabled: true,
          custom: true,
          style: "aevy_doc",
          speaker: "shubh",
          approval_mode: "approval_required",
          schedule_slots_ist: ["19:00"],
          max_posts_per_day: 1,
          auto_breaking: false,
          yt_channel_label: String(v.label || slug),
          yt_category_id: "25",
          yt_privacy: "unlisted",
          yt_hashtags: ["#Shorts"],
          ig_account_handle: "",
          ig_enabled: true,
          yt_enabled: true,
          keywords: "",
        };
    Object.assign(prev, v);
    prev.custom = !BUILTIN_NICHES.includes(slug);
    if (Array.isArray(prev.keywords)) prev.keywords = prev.keywords.join(", ");
    base.categories[slug] = prev;
  }
  base.updated_at = raw.updated_at || "";
  return base;
}

export function resolveEffectiveSettings(settings, niche, runOverrides = null) {
  const s = ensureSettingsShape(settings);
  const uni = s.universal;
  const plat = s.platforms;
  const slug = slugifyCategory(niche);
  const cat = s.categories[slug] || {
    label: slug.replace(/_/g, " "),
    emoji: "📌",
    enabled: true,
    custom: true,
    style: uni.default_style,
    speaker: uni.default_speaker,
    approval_mode: uni.approval_mode,
    yt_enabled: true,
    ig_enabled: true,
    yt_privacy: plat.youtube.default_privacy,
    yt_category_id: "25",
    yt_hashtags: ["#Shorts"],
    schedule_slots_ist: ["18:30"],
    keywords: "",
  };

  const ov = runOverrides && typeof runOverrides === "object" ? runOverrides : {};
  let style = String(ov.style || "");
  if (!style || style === "auto") style = String(cat.style || uni.default_style || "aevy_doc");
  const speaker = String(ov.speaker || ov.voice || cat.speaker || uni.default_speaker || "shubh");

  const approval_mode = APPROVAL_MODES.includes(ov.approval_mode)
    ? ov.approval_mode
    : APPROVAL_MODES.includes(cat.approval_mode)
      ? cat.approval_mode
      : uni.approval_mode;

  const yt_privacy = ["public", "unlisted", "private"].includes(ov.yt_privacy)
    ? ov.yt_privacy
    : (cat.yt_privacy || plat.youtube.default_privacy || "unlisted");

  let plats = Array.isArray(ov.platforms) && ov.platforms.length ? [...ov.platforms] : null;
  if (!plats) {
    plats = [];
    if (plat.youtube.enabled !== false && cat.yt_enabled !== false) plats.push("youtube");
    if (plat.instagram.enabled !== false && cat.ig_enabled !== false) plats.push("instagram");
  }

  const paceVal = Number(ov.pace || uni.default_pace || 1.06);
  const safePace = Number.isFinite(paceVal) && paceVal >= 0.7 && paceVal <= 1.5 ? paceVal : 1.06;

  return {
    category: slug,
    category_label: cat.label || slug,
    style,
    speaker,
    pace: safePace,
    target_duration_sec: Number(ov.target_duration_sec || uni.target_duration_sec || 52),
    approval_mode,
    platforms: plats,
    yt_privacy,
    yt_channel_label: String(cat.yt_channel_label || plat.youtube.default_channel_label || cat.label || slug),
    yt_channel_handle: String(cat.yt_channel_handle || plat.youtube.default_channel_handle || ""),
    yt_channel_id: String(cat.yt_channel_id || ""),
    yt_category_id: String(cat.yt_category_id || "25"),
    yt_hashtags: Array.isArray(cat.yt_hashtags) ? cat.yt_hashtags : ["#Shorts"],
    ig_account_handle: String(cat.ig_account_handle || plat.instagram.default_account_handle || ""),
    ig_account_id: String(cat.ig_account_id || ""),
    ig_caption_preset: String(cat.ig_caption_preset || "#Reels #Shorts #India"),
    ig_hashtags: Array.isArray(cat.yt_hashtags) && cat.yt_hashtags.length ? cat.yt_hashtags : ["#reels", "#shorts", "#india"],
    schedule_slots_ist: Array.isArray(cat.schedule_slots_ist) && cat.schedule_slots_ist.length ? cat.schedule_slots_ist : ["18:30"],
    duplicate_guard_days: Number(uni.duplicate_guard_days || 30),
    keywords: String(cat.keywords || ""),
  };
}

export async function loadStudioSettings(env) {
  let raw = null;
  let source = "default";
  let syncError = "";

  const tbl = await sbRest(env, "studio_settings?select=*&id=eq.default&limit=1");
  if (tbl.ok && Array.isArray(tbl.data) && tbl.data[0]?.settings_json) {
    raw = tbl.data[0].settings_json;
    source = "supabase_table";
  } else {
    const stg = await sbStorageGetJson(env, "_state/studio_settings.json");
    if (stg.ok && stg.data && typeof stg.data === "object") {
      raw = stg.data;
      source = "supabase_storage";
    } else if (!stg.notFound && stg.error) {
      syncError = stg.error;
    }
  }
  return {
    settings: ensureSettingsShape(raw),
    source,
    sync_error: syncError,
    table_missing: Boolean(tbl.missingTable),
  };
}

export async function saveStudioSettings(env, rawSettings) {
  const cleaned = ensureSettingsShape(rawSettings);
  cleaned.updated_at = istNow().iso;

  const stgRes = await sbStoragePutJson(env, "_state/studio_settings.json", cleaned);
  const tblRes = await sbRest(env, "studio_settings?on_conflict=id", {
    method: "POST",
    prefer: "resolution=merge-duplicates,return=minimal",
    body: {
      id: "default",
      settings_json: cleaned,
      updated_at: cleaned.updated_at,
    },
  });

  const ok = stgRes.ok || tblRes.ok;
  return {
    ok,
    settings: cleaned,
    storage_ok: stgRes.ok,
    storage_error: stgRes.error,
    table_ok: tblRes.ok,
    table_error: tblRes.missingTable ? "studio_settings table not migrated yet (using Storage Vault)" : tblRes.error,
  };
}

export function pickNicheEnv(env, baseName, niche = "") {
  const sfx = String(niche || "").trim().toUpperCase().replace(/[^A-Z0-9]+/g, "_").replace(/^_+|_+$/g, "");
  if (sfx) {
    const specific = String(env[`${baseName}_${sfx}`] || "").trim();
    if (specific) return { value: specific, scope: "category", env_key: `${baseName}_${sfx}` };
  }
  const uni = String(env[baseName] || "").trim();
  if (uni) return { value: uni, scope: "universal", env_key: baseName };
  return { value: "", scope: "none", env_key: sfx ? `${baseName}_${sfx} (or ${baseName})` : baseName };
}

export async function loadBrainSnapshot(env) {
  const res = await sbStorageGetJson(env, "_state/brain_snapshot.json");
  return res.ok && res.data && typeof res.data === "object" ? res.data : null;
}

export function evalPlatformReadiness(env, telemetryData = null, settings = null, dbCredsMap = null) {
  const cMap = dbCredsMap && typeof dbCredsMap === "object" ? dbCredsMap : {};
  const evalOneCategory = (nicheSlug = "") => {
    const sfx = String(nicheSlug || "").trim().toUpperCase().replace(/[^A-Z0-9]+/g, "_").replace(/^_+|_+$/g, "");
    const dbYtApp = cMap["youtube_app:global"] || null;
    const cid = String(env.YT_CLIENT_ID || dbYtApp?.account_id || "").trim();
    const csec = String(env.YT_CLIENT_SECRET || (dbYtApp?.account_id ? "db_saved" : "")).trim();
    const yTok = pickNicheEnv(env, "YT_REFRESH_TOKEN", nicheSlug);
    const dbYtCat = nicheSlug ? cMap[`youtube:${nicheSlug}`] : null;
    const dbYtUni = cMap["youtube:universal"] || null;
    const dbYt = dbYtCat || dbYtUni;

    const cfYtMissing = [];
    if (!cid) cfYtMissing.push("YT_CLIENT_ID");
    if (!csec) cfYtMissing.push("YT_CLIENT_SECRET");
    if (!yTok.value && !dbYt) cfYtMissing.push(yTok.env_key);

    const igUid = pickNicheEnv(env, "IG_USER_ID", nicheSlug);
    const igTok = pickNicheEnv(env, "IG_ACCESS_TOKEN", nicheSlug);
    const dbIgCat = nicheSlug ? cMap[`instagram:${nicheSlug}`] : null;
    const dbIgUni = cMap["instagram:universal"] || null;
    const dbIg = dbIgCat || dbIgUni;

    const cfIgMissing = [];
    if (!dbIg) {
      if (!igUid.value) cfIgMissing.push(igUid.env_key);
      if (!igTok.value) cfIgMissing.push(igTok.env_key);
    }

    const ciCatCreds = nicheSlug ? (telemetryData?.credentials_by_category?.[nicheSlug] || null) : null;
    const ciCreds = ciCatCreds || telemetryData?.credentials || null;
    const ciYtOk = Boolean(ciCreds?.youtube?.configured);
    const ciIgOk = Boolean(ciCreds?.instagram?.configured);

    const ytDirectOk = cfYtMissing.length === 0;
    const igDirectOk = cfIgMissing.length === 0;
    const ytConfigured = ytDirectOk || ciYtOk;
    const igConfigured = igDirectOk || ciIgOk;

    const ytScope = dbYtCat ? "category" : dbYtUni ? "universal" : (ytDirectOk ? yTok.scope : (ciCreds?.youtube?.scope || "none"));
    const igScope = dbIgCat ? "category" : dbIgUni ? "universal" : (igDirectOk ? (igUid.scope === "category" && igTok.scope === "category" ? "category" : "universal") : (ciCreds?.instagram?.scope || "none"));
    const ytAccount = dbYt ? (dbYt.account_handle || dbYt.account_name || "") : "";
    const igAccount = dbIg ? (dbIg.account_handle || dbIg.account_name || "") : "";

    return {
      youtube: {
        configured: ytConfigured,
        oauth_app_ready: Boolean(cid && csec),
        cf_direct_configured: ytDirectOk,
        ci_runner_configured: ciYtOk,
        scope: ytScope,
        connected_account: ytAccount,
        status: ytDirectOk
          ? (ytAccount ? `Connected (${ytAccount})` : (ytScope === "category" ? "Connected (Category)" : "Connected (Universal)"))
          : ciYtOk
            ? "Ready in CI Runner"
            : "Token/Setup Needed",
        missing_cf_vars: cfYtMissing,
        token_hint: sfx ? `YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN_${sfx}` : "YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN",
        reason: ytConfigured ? "" : (!cid || !csec ? "Click Connect YouTube in Channels tab to connect your Google Account directly inside Studio." : "Click Connect YouTube Channel in Channels tab."),
      },
      instagram: {
        configured: igConfigured,
        cf_direct_configured: igDirectOk,
        ci_runner_configured: ciIgOk,
        scope: igScope,
        connected_account: igAccount,
        status: igDirectOk
          ? (igAccount ? `Connected (${igAccount})` : (igScope === "category" ? "Connected (Category)" : "Connected (Universal)"))
          : ciIgOk
            ? "Ready in CI Runner"
            : "Token/Setup Needed",
        missing_cf_vars: cfIgMissing,
        token_hint: sfx ? `IG_USER_ID_${sfx} + IG_ACCESS_TOKEN_${sfx}` : "IG_USER_ID + IG_ACCESS_TOKEN",
        reason: igConfigured ? "" : "Click Connect Instagram in Channels tab (or add IG_USER_ID & IG_ACCESS_TOKEN).",
      },
    };
  };

  const base = evalOneCategory("");
  const cats = ensureSettingsShape(settings).categories || DEFAULT_CATEGORIES;
  const by_category = {};
  for (const slug of Object.keys(cats)) {
    by_category[slug] = evalOneCategory(slug);
  }
  return { ...base, by_category };
}


export async function loadPublishQueue(env) {
  const merged = new Map();
  let tableStatus = { ok: false, error: "" };
  let storageStatus = { ok: false, error: "" };

  const tbl = await sbRest(env, "scheduled_posts?select=*&order=id.desc&limit=80");
  if (tbl.ok && Array.isArray(tbl.data)) {
    tableStatus = { ok: true, error: "" };
    for (const row of tbl.data) {
      merged.set(Number(row.id), row);
    }
  } else {
    tableStatus = { ok: false, error: tbl.error };
  }

  const stg = await sbStorageGetJson(env, "_state/publish_queue.json");
  const stgRows = stg.ok ? (Array.isArray(stg.data) ? stg.data : (Array.isArray(stg.data?.posts) ? stg.data.posts : null)) : null;
  if (stg.ok && Array.isArray(stgRows)) {
    storageStatus = { ok: true, error: "" };
    for (const row of stgRows) {
      const id = Number(row.id);
      if (!merged.has(id) || Number(row.version || 1) > Number(merged.get(id)?.version || 1)) {
        merged.set(id, row);
      }
    }
  } else if (!stg.notFound) {
    storageStatus = { ok: false, error: stg.error };
  } else {
    storageStatus = { ok: true, error: "" };
  }

  const items = Array.from(merged.values()).sort((a, b) => Number(b.id || 0) - Number(a.id || 0));
  return { items, tableStatus, storageStatus };
}

export async function persistPublishQueueRow(env, row, allItems = null) {
  const cleanRow = {
    id: row.id,
    niche: row.niche,
    topic: row.topic,
    style: row.style,
    mode: row.mode || "scheduled",
    scheduled_for_ist: row.scheduled_for_ist,
    video_path: row.video_path || "",
    script_plan_json: typeof row.script_plan_json === "string"
      ? row.script_plan_json
      : JSON.stringify(row.script_plan || {}),
    status: row.status || "pending_approval",
    version: Number(row.version || 1),
    feedback_log_json: typeof row.feedback_log_json === "string"
      ? row.feedback_log_json
      : JSON.stringify(row.feedback_log || []),
    reminder_sent: Number(row.reminder_sent || 0),
    created_at: row.created_at || istNow().iso,
    updated_at: istNow().iso,
  };

  const tblRes = await sbRest(env, "scheduled_posts?on_conflict=id", {
    method: "POST",
    prefer: "resolution=merge-duplicates,return=minimal",
    body: cleanRow,
  });

  let queue = Array.isArray(allItems) ? [...allItems] : (await loadPublishQueue(env)).items;
  const idx = queue.findIndex((r) => Number(r.id) === Number(cleanRow.id));
  if (idx >= 0) queue[idx] = cleanRow;
  else queue.unshift(cleanRow);
  queue = queue.slice(0, 80);

  const stgRes = await sbStoragePutJson(env, "_state/publish_queue.json", queue);
  return { ok: tblRes.ok || stgRes.ok, table_ok: tblRes.ok, table_error: tblRes.error, storage_ok: stgRes.ok, storage_error: stgRes.error, row: cleanRow, queue };
}

export async function loadLiveTelemetry(env) {
  const [stg, tbl] = await Promise.all([
    sbStorageGetJson(env, "_state/live_telemetry.json"),
    sbRest(env, "pipeline_runs?select=*&order=updated_at.desc&limit=15"),
  ]);

  const byId = new Map();
  let credentials = null;
  let source = "none";

  if (stg.ok && stg.data && typeof stg.data === "object") {
    const bundle = stg.data;
    credentials = bundle.credentials || bundle.latest_run?.credentials || null;
    const list = [
      ...(Array.isArray(bundle.active_runs) ? bundle.active_runs : []),
      ...(bundle.active_run ? [bundle.active_run] : []),
      ...(bundle.latest_run ? [bundle.latest_run] : []),
      ...(Array.isArray(bundle.runs) ? bundle.runs : []),
    ];
    for (const r of list) {
      if (r && typeof r === "object" && r.run_id) {
        const prev = byId.get(r.run_id);
        const rUp = String(r.updated_at_ist || r.started_at_ist || "");
        const pUp = String(prev?.updated_at_ist || prev?.started_at_ist || "");
        if (!prev || rUp >= pUp) byId.set(r.run_id, r);
      }
    }
    source = "supabase_storage";
  }

  if (tbl.ok && Array.isArray(tbl.data)) {
    for (const row of tbl.data) {
      if (!row?.payload_json) continue;
      let p = null;
      try { p = typeof row.payload_json === "string" ? JSON.parse(row.payload_json) : row.payload_json; } catch {}
      if (p && typeof p === "object" && p.run_id) {
        const prev = byId.get(p.run_id);
        const pUp = String(p.updated_at_ist || row.updated_at || "");
        const prevUp = String(prev?.updated_at_ist || "");
        if (!prev || pUp >= prevUp) {
          byId.set(p.run_id, p);
          if (p.credentials) credentials = p.credentials;
          source = "pipeline_runs_table";
        }
      }
    }
  }

  const runsHistory = Array.from(byId.values())
    .sort((a, b) => String(b.updated_at_ist || b.started_at_ist || "").localeCompare(String(a.updated_at_ist || a.started_at_ist || "")))
    .slice(0, 25);

  const cutoffMs = Date.now() - 35 * 60 * 1000;
  const activeRuns = runsHistory.filter((r) => {
    if (r.status !== "running") return false;
    const ms = Date.parse(r.updated_at_ist || r.started_at_ist || "") || 0;
    return ms === 0 || ms >= cutoffMs;
  });

  let data = activeRuns[0] || runsHistory[0] || null;
  if (data && credentials && !data.credentials) {
    data = { ...data, credentials };
  }

  return {
    telemetry: data,
    credentials,
    active_runs: activeRuns,
    runs_history: runsHistory,
    source,
    storage_error: stg.notFound ? "" : stg.error,
    table_missing: Boolean(tbl.missingTable),
  };
}


export async function loadChannelCredentials(env) {
  const res = await sbRest(env, "channel_credentials?select=key,platform,niche,account_name,account_handle,account_id,updated_at&limit=100");
  if (!res.ok) {
    return { map: {}, table_missing: Boolean(res.missingTable), error: res.error };
  }
  const map = {};
  for (const row of (Array.isArray(res.data) ? res.data : [])) {
    if (row?.key) map[String(row.key).toLowerCase()] = row;
  }
  return { map, table_missing: false, error: "" };
}

export async function getChannelSecret(env, platform, niche = "") {
  const plat = String(platform || "").toLowerCase();
  const slug = niche ? slugifyCategory(niche) : "";
  const keys = slug ? [`${plat}:${slug}`, `${plat}:universal`] : [`${plat}:universal`];
  for (const k of keys) {
    const res = await sbRest(env, `channel_credentials?select=*&key=eq.${encodeURIComponent(k)}&limit=1`);
    if (res.ok && Array.isArray(res.data) && res.data[0]) {
      const row = res.data[0];
      if (row.refresh_token || row.access_token) {
        return { ...row, scope: k.endsWith(":universal") ? "universal" : "category" };
      }
    }
  }
  return null;
}

export async function upsertChannelCredential(env, row) {
  return sbRest(env, "channel_credentials?on_conflict=key", {
    method: "POST",
    prefer: "resolution=merge-duplicates,return=minimal",
    body: {
      ...row,
      updated_at: new Date().toISOString(),
    },
  });
}

export async function deleteChannelCredential(env, key) {
  return sbRest(env, `channel_credentials?key=eq.${encodeURIComponent(key)}`, {
    method: "DELETE",
    prefer: "return=minimal",
  });
}

export async function getYoutubeOAuthApp(env) {
  const envCid = String(env.YT_CLIENT_ID || "").trim();
  const envCsec = String(env.YT_CLIENT_SECRET || "").trim();
  if (envCid && envCsec) {
    return { client_id: envCid, client_secret: envCsec, source: "env", configured: true };
  }
  const res = await sbRest(env, "channel_credentials?select=account_id,access_token,updated_at&key=eq.youtube_app%3Aglobal&limit=1");
  if (res.ok && Array.isArray(res.data) && res.data[0]?.account_id && res.data[0]?.access_token) {
    return {
      client_id: String(res.data[0].account_id).trim(),
      client_secret: String(res.data[0].access_token).trim(),
      source: "db",
      configured: true,
    };
  }
  return { client_id: "", client_secret: "", source: "none", configured: false };
}
