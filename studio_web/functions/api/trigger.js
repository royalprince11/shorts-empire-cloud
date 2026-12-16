import {
  PIPELINE_PHASES,
  STYLE_LIST,
  VOICE_LIST,
  getGhConfig,
  getSbConfig,
  ghFetch,
  istNow,
  jsonResp,
  loadLiveTelemetry,
  loadStudioSettings,
  normalizeChoiceInputs,
  requirePin,
  resolveEffectiveSettings,
  sbRest,
  sbStoragePutJson,
  slugifyCategory,
} from "../../_lib/backend.js";

function normalizeTopicKey(topic) {
  return String(topic || "")
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

async function checkRecentDuplicate(env, niche, topic, windowDays = 30) {
  const key = normalizeTopicKey(topic);
  if (!key) return null;
  const cutoffIso = new Date(Date.now() - windowDays * 86400000).toISOString();

  const [pvRes, svRes] = await Promise.all([
    sbRest(env, `produced_videos?select=id,niche,topic,topic_key,created_at&order=id.desc&limit=50`),
    sbRest(env, `studio_videos?select=id,content_mode,topic,created_at&created_at=gte.${encodeURIComponent(cutoffIso)}&limit=30`),
  ]);

  const keyTokens = new Set(key.split(" ").filter((w) => w.length > 2));
  const checkMatch = (candTopic) => {
    const ck = normalizeTopicKey(candTopic);
    if (!ck) return false;
    if (ck === key) return true;
    const cTokens = new Set(ck.split(" ").filter((w) => w.length > 2));
    if (keyTokens.size >= 3 && cTokens.size >= 3) {
      let overlap = 0;
      for (const w of keyTokens) if (cTokens.has(w)) overlap++;
      if (overlap / Math.max(keyTokens.size, cTokens.size) >= 0.72) return true;
    }
    return false;
  };

  if (pvRes.ok && Array.isArray(pvRes.data)) {
    for (const r of pvRes.data) {
      if (checkMatch(r.topic || r.topic_key)) {
        return { source: "produced_videos", topic: r.topic, created_at: r.created_at, niche: r.niche };
      }
    }
  }
  if (svRes.ok && Array.isArray(svRes.data)) {
    for (const r of svRes.data) {
      if (checkMatch(r.topic)) {
        return { source: "studio_videos", topic: r.topic, created_at: r.created_at, niche: r.content_mode };
      }
    }
  }
  return null;
}

export async function onRequestPost({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const body = await request.json().catch(() => ({}));
    const validActions = ["auto_render", "daily_scan", "publish_due", "force_sync"];
    const action = validActions.includes(body.action) ? body.action : "auto_render";

    const rawCategory = String(body.niche || body.category || body.content_mode || "tech_ai").trim();
    const niche = slugifyCategory(rawCategory);
    const topic = String(body.topic || "").trim();
    const forceDuplicate = Boolean(body.force_duplicate);

    const { settings } = await loadStudioSettings(env);
    const eff = resolveEffectiveSettings(settings, niche, {
      style: body.style,
      speaker: body.speaker || body.voice,
      pace: body.pace,
      platforms: body.platforms,
      approval_mode: body.approval_mode,
      yt_privacy: body.yt_privacy,
    });

    const style = STYLE_LIST.includes(body.style) ? body.style : (STYLE_LIST.includes(eff.style) ? eff.style : "aevy_doc");
    const speaker = VOICE_LIST.includes(body.speaker || body.voice) ? (body.speaker || body.voice) : eff.speaker;
    const yt_privacy = ["unlisted", "private", "public"].includes(body.yt_privacy)
      ? body.yt_privacy
      : eff.yt_privacy;
    const channel_id = String(body.channel_id || niche).trim();

    const ghCfg = getGhConfig(env);
    if (!ghCfg.configured) {
      return jsonResp(
        { ok: false, error: "Missing GITHUB_PAT in Cloudflare Pages Environment Variables" },
        500
      );
    }

    const sbCfg = getSbConfig(env);
    if (sbCfg.configured && action === "auto_render" && topic && !forceDuplicate) {
      const dup = await checkRecentDuplicate(env, niche, topic, eff.duplicate_guard_days);
      if (dup) {
        return jsonResp(
          {
            ok: false,
            duplicate: true,
            existing: dup,
            error: `Duplicate guard: "${dup.topic}" was recently rendered (${dup.source}). Send force_duplicate=true to render anyway.`,
          },
          409
        );
      }
    }

    let jobId = "";
    const runConfigObj = {
      trigger_source: "web_ui",
      category: niche,
      speaker,
      pace: eff.pace,
      platforms: eff.platforms,
      approval_mode: eff.approval_mode,
      yt_privacy,
      schedule_for_ist: String(body.schedule_for_ist || "").trim(),
      publish_immediately: Boolean(body.publish_immediately),
      draft_id: Number(body.draft_id || 0) || 0,
      user_feedback: String(body.user_feedback || "").trim(),
    };

    if (sbCfg.configured) {
      const ins = await sbRest(env, "studio_jobs", {
        method: "POST",
        prefer: "return=representation",
        body: {
          topic: topic || (action === "daily_scan" ? "[Radar & Playbooks Scan]" : `[Auto Viral Radar: ${eff.category_label}]`),
          content_mode: niche,
          channel_id,
          yt_privacy,
          status: "queued",
        },
      });
      if (ins.ok && Array.isArray(ins.data) && ins.data[0]?.id) {
        jobId = String(ins.data[0].id);
      }

      const nowIst = istNow();
      const prevTel = await loadLiveTelemetry(env);
      const phasesInit = {};
      for (const p of PIPELINE_PHASES) {
        phasesInit[p.key] = {
          label: p.label,
          status: "pending",
          detail: "",
          at_ist: "",
        };
      }
      const queuedRun = {
        run_id: `web_${jobId || Date.now()}`,
        action,
        niche,
        category_label: eff.category_label,
        topic: topic || "(Auto-selecting top viral outlier)",
        style,
        speaker,
        trigger_source: "web_ui",
        job_id: jobId,
        github_run_id: "",
        status: "queued",
        current_phase: "radar_scan",
        current_step: `Dispatched to GitHub Actions (${ghCfg.workflow}) — waiting for runner pickup...`,
        phases: phasesInit,
        fallbacks_used: [],
        logs: [
          `[${nowIst.display}] Dispatched ${action} | niche=${niche} | style=${style} | speaker=${speaker} | pace=${eff.pace} | approval=${eff.approval_mode}`,
        ],
        outputs: {},
        error_message: "",
        started_at_ist: nowIst.iso,
        updated_at_ist: nowIst.iso,
        finished_at_ist: "",
      };
      const prevRuns = Array.isArray(prevTel.runs_history) ? prevTel.runs_history : [];
      await sbStoragePutJson(env, "_state/live_telemetry.json", {
        updated_at_ist: nowIst.iso,
        active_run: queuedRun,
        latest_run: queuedRun,
        credentials: prevTel.credentials || null,
        runs: [queuedRun, ...prevRuns].slice(0, 25),
      });
    }

    const ghRes = await ghFetch(
      env,
      `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/dispatches`,
      {
        method: "POST",
        body: {
          ref: "main",
          inputs: normalizeChoiceInputs({
            action,
            niche,
            topic,
            style,
            channel_id,
            content_mode: niche,
            yt_privacy,
            job_id: jobId,
            runConfigObj,
          }),
        },
      }
    );

    if (!ghRes.ok) {
      if (jobId && sbCfg.configured) {
        await sbRest(env, `studio_jobs?id=eq.${jobId}`, {
          method: "PATCH",
          prefer: "return=minimal",
          body: { status: "failed", error_message: ghRes.error },
        });
      }
      return jsonResp({ ok: false, job_id: jobId, error: ghRes.error }, 502);
    }

    return jsonResp({
      ok: true,
      job_id: jobId,
      action,
      niche,
      style,
      speaker,
      effective: eff,
      dispatched_at_ist: istNow().display,
      message:
        action === "daily_scan"
          ? "Spy Radar + Playbook training workflow queued on GitHub Actions!"
          : action === "publish_due"
            ? "Publish-due workflow dispatched to GitHub Actions!"
            : `Cloud render (${eff.category_label} | ${style} | ${speaker}) dispatched! Track every phase in Live Telemetry.`,
    });
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
