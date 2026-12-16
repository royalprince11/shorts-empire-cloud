import {
  APPROVAL_MODES,
  computeNextSlotIst,
  evalPlatformReadiness,
  loadChannelCredentials,
  getGhConfig,
  getSbConfig,
  ghFetch,
  istNow,
  jsonResp,
  loadLiveTelemetry,
  loadPublishQueue,
  loadStudioSettings,
  normalizeChoiceInputs,
  persistPublishQueueRow,
  requirePin,
  resolveEffectiveSettings,
  slugifyCategory,
} from "../../_lib/backend.js";

function parseJsonSafe(raw, fallback) {
  if (raw && typeof raw === "object") return raw;
  if (typeof raw === "string") {
    try { return JSON.parse(raw); } catch { return fallback; }
  }
  return fallback;
}

function decorateRow(row) {
  const sp = parseJsonSafe(row.script_plan_json, {});
  const pm = sp._publish_meta && typeof sp._publish_meta === "object" ? sp._publish_meta : {};
  const feedback = parseJsonSafe(row.feedback_log_json, []);
  const videoUrl = String(pm.video_url || (String(row.video_path || "").startsWith("http") ? row.video_path : ""));
  return {
    id: row.id,
    niche: row.niche,
    topic: row.topic,
    style: row.style,
    mode: row.mode || "scheduled",
    scheduled_for_ist: row.scheduled_for_ist || "",
    video_path: row.video_path || "",
    video_url: videoUrl,
    thumbnail_url: String(pm.thumbnail_url || ""),
    title: String(sp.title || row.topic || ""),
    hook: String(sp.hook_top || sp.hook || ""),
    status: row.status || "pending_approval",
    version: Number(row.version || 1),
    feedback_log: Array.isArray(feedback) ? feedback : [],
    publish_meta: pm,
    created_at: row.created_at,
    updated_at: row.updated_at,
  };
}

export async function onRequestGet({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const sbCfg = getSbConfig(env);
    if (!sbCfg.configured) {
      return jsonResp({ ok: false, error: "Supabase not configured", items: [], counts: {} }, 200);
    }

    const [qLoaded, settingsLoaded, telLoaded] = await Promise.all([
      loadPublishQueue(env),
      loadStudioSettings(env),
      loadLiveTelemetry(env),
    ]);

    const items = qLoaded.items.map(decorateRow);
    const counts = {
      total: items.length,
      pending_approval: items.filter((i) => i.status === "pending_approval").length,
      approved: items.filter((i) => i.status === "approved").length,
      draft: items.filter((i) => i.status === "draft").length,
      published: items.filter((i) => i.status === "published").length,
      setup_needed: items.filter((i) => i.status === "setup_needed").length,
      failed: items.filter((i) => i.status === "failed").length,
      cancelled: items.filter((i) => i.status === "cancelled").length,
    };

    return jsonResp({
      ok: true,
      polled_at_ist: istNow().display,
      items,
      counts,
      categories: settingsLoaded.settings.categories,
      platform_readiness: evalPlatformReadiness(env, telLoaded.telemetry, settingsLoaded.settings, (await loadChannelCredentials(env)).map),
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
    const action = String(body.action || "").trim().toLowerCase();
    const sbCfg = getSbConfig(env);
    if (!sbCfg.configured) {
      return jsonResp({ ok: false, error: "Supabase URL/Key not configured" }, 500);
    }

    const [qLoaded, settingsLoaded, telLoaded] = await Promise.all([
      loadPublishQueue(env),
      loadStudioSettings(env),
      loadLiveTelemetry(env),
    ]);
    const readiness = evalPlatformReadiness(env, telLoaded.telemetry, settingsLoaded.settings, (await loadChannelCredentials(env)).map);

    if (action === "create_draft") {
      const niche = slugifyCategory(body.niche || body.category || "tech_ai");
      const eff = resolveEffectiveSettings(settingsLoaded.settings, niche, body);
      const catRd = readiness.by_category?.[niche] || readiness;
      const videoUrl = String(body.video_url || body.video_path || "").trim();
      const topic = String(body.topic || body.title || "Untitled Short").trim();
      const plats = Array.isArray(body.platforms) && body.platforms.length ? body.platforms : eff.platforms;
      const appMode = APPROVAL_MODES.includes(body.approval_mode) ? body.approval_mode : eff.approval_mode;
      const slotIst = computeNextSlotIst(eff.schedule_slots_ist, String(body.scheduled_for_ist || ""));
      const newId = Math.floor(Date.now() / 1000);
      const status =
        appMode === "draft_only"
          ? "draft"
          : appMode === "auto_publish"
            ? "approved"
            : "pending_approval";

      const sp = {
        title: String(body.title || topic),
        hook_top: String(body.hook || ""),
        _publish_meta: {
          video_url: videoUrl.startsWith("http") ? videoUrl : "",
          thumbnail_url: String(body.thumbnail_url || ""),
          approval_mode: appMode,
          platforms: plats,
          yt_privacy: body.yt_privacy || eff.yt_privacy,
          yt_hashtags: Array.isArray(body.yt_hashtags) ? body.yt_hashtags : eff.yt_hashtags,
          ig_hashtags: Array.isArray(body.ig_hashtags) ? body.ig_hashtags : eff.ig_hashtags,
          yt_status: !plats.includes("youtube")
            ? "Disabled"
            : appMode === "approval_required"
              ? "Pending Approval"
              : appMode === "draft_only"
                ? "Draft Only"
                : catRd.youtube.configured
                  ? "Scheduled"
                  : "Token/Setup Needed",
          ig_status: !plats.includes("instagram")
            ? "Disabled"
            : appMode === "approval_required"
              ? "Pending Approval"
              : appMode === "draft_only"
                ? "Draft Only"
                : catRd.instagram.configured
                  ? "Queued"
                  : "Token/Setup Needed",
          trigger_source: "web_schedule",
          category_label: eff.category_label,
        },
      };

      const saved = await persistPublishQueueRow(
        env,
        {
          id: newId,
          niche,
          topic,
          style: String(body.style || eff.style),
          mode: String(body.mode || "scheduled"),
          scheduled_for_ist: slotIst,
          video_path: videoUrl,
          script_plan: sp,
          status,
          version: 1,
          feedback_log: [],
        },
        qLoaded.items
      );

      return jsonResp({
        ok: saved.ok,
        item: decorateRow(saved.row),
        message: `Queue Draft #${newId} created for ${slotIst}`,
      });
    }

    const draftId = Number(body.draft_id || body.id || 0);
    const existing = qLoaded.items.find((r) => Number(r.id) === draftId);
    if (!existing) {
      return jsonResp({ ok: false, error: `Draft #${draftId} not found in queue` }, 404);
    }

    const sp = parseJsonSafe(existing.script_plan_json, {});
    const pm = sp._publish_meta && typeof sp._publish_meta === "object" ? { ...sp._publish_meta } : {};

    if (action === "approve") {
      const plats = Array.isArray(body.platforms) && body.platforms.length
        ? body.platforms
        : Array.isArray(pm.platforms) && pm.platforms.length
          ? pm.platforms
          : ["youtube"];
      const sched = String(body.scheduled_for_ist || existing.scheduled_for_ist || "").trim() ||
        computeNextSlotIst(["09:00", "20:00"]);
      const catRd = readiness.by_category?.[existing.niche] || readiness;
      pm.platforms = plats;
      if (body.yt_privacy) pm.yt_privacy = body.yt_privacy;
      pm.yt_status = !plats.includes("youtube")
        ? "Disabled"
        : catRd.youtube.configured
          ? "Scheduled"
          : "Token/Setup Needed";
      pm.ig_status = !plats.includes("instagram")
        ? "Disabled"
        : catRd.instagram.configured
          ? "Queued"
          : "Token/Setup Needed";
      pm.approved_at_ist = istNow().display;
      sp._publish_meta = pm;

      const saved = await persistPublishQueueRow(
        env,
        { ...existing, scheduled_for_ist: sched, status: "approved", script_plan: sp },
        qLoaded.items
      );
      return jsonResp({
        ok: saved.ok,
        item: decorateRow(saved.row),
        message: `Draft #${draftId} approved for ${sched}!`,
      });
    }

    if (action === "cancel" || action === "drop") {
      pm.yt_status = "Cancelled";
      pm.ig_status = "Cancelled";
      sp._publish_meta = pm;
      const saved = await persistPublishQueueRow(
        env,
        { ...existing, status: "cancelled", script_plan: sp },
        qLoaded.items
      );
      return jsonResp({ ok: saved.ok, item: decorateRow(saved.row), message: `Draft #${draftId} cancelled.` });
    }

    if (action === "reschedule") {
      const sched = String(body.scheduled_for_ist || "").trim();
      if (!sched) return jsonResp({ ok: false, error: "scheduled_for_ist is required" }, 400);
      const saved = await persistPublishQueueRow(
        env,
        { ...existing, scheduled_for_ist: sched, script_plan: sp },
        qLoaded.items
      );
      return jsonResp({ ok: saved.ok, item: decorateRow(saved.row), message: `Rescheduled #${draftId} -> ${sched}` });
    }

    if (action === "update_meta") {
      if (body.title) sp.title = String(body.title).trim();
      if (Array.isArray(body.platforms)) pm.platforms = body.platforms;
      if (body.yt_privacy) pm.yt_privacy = body.yt_privacy;
      if (Array.isArray(body.yt_hashtags)) pm.yt_hashtags = body.yt_hashtags;
      if (Array.isArray(body.ig_hashtags)) pm.ig_hashtags = body.ig_hashtags;
      if (APPROVAL_MODES.includes(body.approval_mode)) pm.approval_mode = body.approval_mode;
      sp._publish_meta = pm;
      const saved = await persistPublishQueueRow(
        env,
        {
          ...existing,
          scheduled_for_ist: body.scheduled_for_ist || existing.scheduled_for_ist,
          script_plan: sp,
        },
        qLoaded.items
      );
      return jsonResp({ ok: saved.ok, item: decorateRow(saved.row), message: `Draft #${draftId} metadata updated.` });
    }

    if (action === "revise" || action === "new_idea") {
      const ghCfg = getGhConfig(env);
      if (!ghCfg.configured) {
        return jsonResp({ ok: false, error: "Missing GITHUB_PAT for CI revision render" }, 500);
      }
      const feedback = String(body.feedback || body.user_feedback || "").trim();
      if (action === "revise" && !feedback) {
        return jsonResp({ ok: false, error: "feedback text required for revise" }, 400);
      }
      if (action === "new_idea") {
        pm.yt_status = "Replaced";
        sp._publish_meta = pm;
        await persistPublishQueueRow(env, { ...existing, status: "cancelled", script_plan: sp }, qLoaded.items);
      } else {
        const logs = parseJsonSafe(existing.feedback_log_json, []);
        logs.push({ version: Number(existing.version || 1) + 1, feedback, at: istNow().iso });
        await persistPublishQueueRow(
          env,
          { ...existing, status: "revising", feedback_log: logs },
          qLoaded.items
        );
      }

      const disp = await ghFetch(
        env,
        `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/dispatches`,
        {
          method: "POST",
          body: {
            ref: "main",
            inputs: normalizeChoiceInputs({
              action: "auto_render",
              niche: existing.niche,
              topic: action === "revise" ? existing.topic : "",
              style: existing.style || "auto",
              channel_id: existing.niche,
              content_mode: existing.niche,
              yt_privacy: pm.yt_privacy || "unlisted",
              job_id: "",
              runConfigObj: {
                trigger_source: `web_${action}`,
                draft_id: action === "revise" ? draftId : 0,
                user_feedback: feedback,
              },
            }),
          },
        }
      );
      return jsonResp({
        ok: disp.ok,
        error: disp.error,
        message: disp.ok
          ? action === "revise"
            ? `Revision render dispatched for Draft #${draftId}!`
            : `Dropped #${draftId} and dispatched fresh viral topic render!`
          : disp.error,
      }, disp.ok ? 200 : 502);
    }

    return jsonResp({ ok: false, error: `Unknown schedule action: ${action}` }, 400);
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
