import {
  APPROVAL_MODES,
  BUILTIN_NICHES,
  PACE_LIST,
  STYLE_LIST,
  VOICE_LIST,
  evalPlatformReadiness,
  loadChannelCredentials,
  jsonResp,
  loadLiveTelemetry,
  loadStudioSettings,
  requirePin,
  saveStudioSettings,
  slugifyCategory,
} from "../../_lib/backend.js";

export async function onRequestGet({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const [loaded, telLoaded] = await Promise.all([
      loadStudioSettings(env),
      loadLiveTelemetry(env),
    ]);
    return jsonResp({
      ok: true,
      settings: loaded.settings,
      sync_source: loaded.source,
      table_missing: loaded.table_missing,
      sync_error: loaded.sync_error,
      options: {
        styles: STYLE_LIST,
        voices: VOICE_LIST,
        paces: PACE_LIST,
        approval_modes: APPROVAL_MODES,
      },
      platform_readiness: evalPlatformReadiness(env, telLoaded.telemetry, loaded.settings, (await loadChannelCredentials(env)).map),
    });
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}

export async function onRequestPost({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const body = await request.json().catch(() => ({}));
    const action = String(body.action || "save_all").trim().toLowerCase();
    const loaded = await loadStudioSettings(env);
    let next = structuredClone(loaded.settings);

    if (action === "upsert_category" || action === "upsert_channel") {
      const cat = body.category && typeof body.category === "object" ? body.category : body;
      const slug = slugifyCategory(cat.slug || cat.niche || cat.key || cat.label || "custom_category");
      const existing = next.categories[slug] || {};
      const parseCsv = (v) =>
        Array.isArray(v)
          ? v.map((x) => String(x).trim()).filter(Boolean)
          : String(v || "")
              .split(",")
              .map((x) => x.trim())
              .filter(Boolean);

      const plats = Array.isArray(cat.platforms) ? cat.platforms : null;
      next.categories[slug] = {
        label: String(cat.label || existing.label || slug.replace(/_/g, " ")).trim(),
        emoji: String(cat.emoji || existing.emoji || "📌").trim(),
        enabled: cat.enabled !== undefined ? Boolean(cat.enabled) : (existing.enabled !== false),
        custom: !BUILTIN_NICHES.includes(slug),
        style: STYLE_LIST.includes(cat.style) ? cat.style : (existing.style || "aevy_doc"),
        speaker: VOICE_LIST.includes(cat.speaker) ? cat.speaker : (existing.speaker || "shubh"),
        approval_mode: APPROVAL_MODES.includes(cat.approval_mode) ? cat.approval_mode : (existing.approval_mode || "approval_required"),
        schedule_slots_ist: parseCsv(cat.schedule_slots_ist ?? existing.schedule_slots_ist ?? ["19:00"]),
        max_posts_per_day: Number(cat.max_posts_per_day || existing.max_posts_per_day || 1),
        auto_breaking: Boolean(cat.auto_breaking ?? existing.auto_breaking ?? false),
        yt_channel_label: String(cat.yt_channel_label ?? existing.yt_channel_label ?? (cat.label || slug)),
        yt_channel_handle: String(cat.yt_channel_handle ?? existing.yt_channel_handle ?? ""),
        yt_channel_id: String(cat.yt_channel_id ?? existing.yt_channel_id ?? ""),
        yt_category_id: String(cat.yt_category_id || existing.yt_category_id || "25"),
        yt_privacy: ["public", "unlisted", "private"].includes(cat.yt_privacy) ? cat.yt_privacy : (existing.yt_privacy || "unlisted"),
        yt_hashtags: parseCsv(cat.yt_hashtags ?? existing.yt_hashtags ?? ["#Shorts"]),
        ig_account_handle: String(cat.ig_account_handle ?? existing.ig_account_handle ?? ""),
        ig_account_id: String(cat.ig_account_id ?? existing.ig_account_id ?? ""),
        ig_caption_preset: String(cat.ig_caption_preset ?? existing.ig_caption_preset ?? "#Reels #Shorts"),
        yt_enabled: plats ? plats.includes("youtube") : (cat.yt_enabled !== undefined ? Boolean(cat.yt_enabled) : (existing.yt_enabled !== false)),
        ig_enabled: plats ? plats.includes("instagram") : (cat.ig_enabled !== undefined ? Boolean(cat.ig_enabled) : (existing.ig_enabled !== false)),
        keywords: Array.isArray(cat.keywords)
          ? cat.keywords.join(", ")
          : String(cat.keywords ?? existing.keywords ?? (cat.label || slug.replace(/_/g, " "))),
      };
    } else if (action === "delete_category") {
      const slug = slugifyCategory(body.slug || body.key || "");
      if (BUILTIN_NICHES.includes(slug)) {
        return jsonResp({ ok: false, error: `Built-in category '${slug}' cannot be deleted (you can disable it).` }, 400);
      }
      delete next.categories[slug];
    } else {
      next = body.settings && typeof body.settings === "object" ? body.settings : body;
    }

    const res = await saveStudioSettings(env, next);
    const telLoaded = await loadLiveTelemetry(env);
    return jsonResp({
      ok: res.ok,
      settings: res.settings,
      storage_ok: res.storage_ok,
      storage_error: res.storage_error,
      table_ok: res.table_ok,
      table_error: res.table_error,
      platform_readiness: evalPlatformReadiness(env, telLoaded.telemetry, res.settings, (await loadChannelCredentials(env)).map),
    }, res.ok ? 200 : 502);
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
