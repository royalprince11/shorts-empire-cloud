import {
  computeNextSlotIst,
  evalPlatformReadiness,
  getGhConfig,
  getSbConfig,
  ghFetch,
  istNow,
  jsonResp,
  loadBrainSnapshot,
  loadChannelCredentials,
  loadLiveTelemetry,
  loadPublishQueue,
  loadStudioSettings,
  normalizeChoiceInputs,
  persistPublishQueueRow,
  requirePin,
  resolveEffectiveSettings,
  saveStudioSettings,
  sbRest,
  slugifyCategory,
} from "../../_lib/backend.js";

function parseJsonSafe(raw, fb) {
  if (raw && typeof raw === "object") return raw;
  if (typeof raw === "string") {
    try { return JSON.parse(raw); } catch { return fb; }
  }
  return fb;
}

function getGeminiKeys(env) {
  const raw = [
    env.GEMINI_API_KEY,
    env.GEMINI_API_KEYS,
    env.GEMINI_API_KEY_2,
    env.GEMINI_API_KEY_3,
  ].filter(Boolean).join(",");
  const seen = new Set();
  const out = [];
  for (const tok of raw.split(/[\s,;]+/)) {
    const k = tok.trim().replace(/^["']|["']$/g, "");
    if (k.length >= 16 && !seen.has(k)) {
      seen.add(k);
      out.push(k);
    }
  }
  return out;
}

function extractAgentJson(rawText) {
  const s = String(rawText || "")
    .replace(/<think>[\s\S]*?<\/think>/gi, "")
    .replace(/^```(?:json)?\s*/i, "")
    .replace(/\s*```$/i, "")
    .trim();
  if (!s) return null;
  const a = s.indexOf("{");
  const b = s.lastIndexOf("}");
  if (a !== -1 && b > a) {
    try {
      const obj = JSON.parse(s.slice(a, b + 1));
      if (obj && typeof obj === "object" && typeof obj.reply === "string" && obj.reply.trim()) {
        return obj;
      }
    } catch {}
  }
  // Recover truncated JSON reply string cleanly if model stopped early
  const mRep = s.match(/"reply"\s*:\s*"((?:[^"\\]|\\.)*)/);
  if (mRep && mRep[1]) {
    try {
      const recovered = JSON.parse(`"${mRep[1]}"`);
      if (recovered.trim()) return { reply: recovered.trim(), tool_call: null };
    } catch {
      return { reply: mRep[1].replace(/\\n/g, "\n").replace(/\\"/g, '"').trim(), tool_call: null };
    }
  }
  if (!s.startsWith("{")) return { reply: s, tool_call: null };
  return null;
}

const sleepMs = (ms) => new Promise((res) => setTimeout(res, ms));

async function callAgentLlm(env, systemPrompt, historyMsgs, userMessage) {
  const safeHist = Array.isArray(historyMsgs)
    ? historyMsgs
        .filter((m) => m && (m.role === "user" || m.role === "assistant") && String(m.text || "").trim())
        .slice(-8)
    : [];

  const gemKeys = getGeminiKeys(env);
  const cfAcc = String(env.CLOUDFLARE_ACCOUNT_ID || "").trim();
  const cfTok = String(env.CLOUDFLARE_API_TOKEN || "").trim();
  const nvKey = String(env.NVIDIA_API_KEY || "").trim();
  const groqKey = String(env.GROQ_API_KEY || "").trim();
  const sarvamKey = String(env.SARVAM_API_KEY || "").trim();
  const hasAnyKey = Boolean(gemKeys.length || (cfAcc && cfTok) || nvKey || groqKey || sarvamKey);
  const errors = [];

  // 1. Gemini Multi-Key + High-Quota Fast Models First (thinkingBudget=0 prevents empty responses!)
  const gemModels = [
    "gemini-3.8-flash-lite",
    "gemini-flash-latest",
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
  ];

  for (let pass = 0; pass < 2; pass++) {
    let saw429 = false;
    for (let ki = 0; ki < gemKeys.length; ki++) {
      const key = gemKeys[ki];
      const contents = [
        ...safeHist.map((m) => ({
          role: m.role === "assistant" ? "model" : "user",
          parts: [{ text: String(m.text).slice(0, 800) }],
        })),
        { role: "user", parts: [{ text: userMessage }] },
      ];
      for (const model of gemModels) {
        for (const disableThinking of [true, false]) {
          const genCfg = {
            temperature: 0.35,
            maxOutputTokens: 2048,
            responseMimeType: "application/json",
          };
          if (disableThinking) {
            genCfg.thinkingConfig = { thinkingBudget: 0 };
          }
          try {
            const r = await fetch(
              `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${encodeURIComponent(key)}`,
              {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                  systemInstruction: { parts: [{ text: systemPrompt }] },
                  contents,
                  generationConfig: genCfg,
                }),
              }
            );
            if (r.ok) {
              const d = await r.json();
              const parts = d?.candidates?.[0]?.content?.parts || [];
              const txt = parts.filter((p) => !p.thought).map((p) => p.text || "").join("").trim();
              const parsed = extractAgentJson(txt);
              if (parsed?.reply) {
                return {
                  ok: true,
                  hasAnyKey,
                  provider: gemKeys.length > 1 ? `gemini:${model}#k${ki + 1}` : `gemini:${model}`,
                  ...parsed,
                };
              }
              errors.push(`${model}:empty_output`);
              break;
            }
            if (r.status === 400 && disableThinking) {
              continue; // retry same model without thinkingConfig
            }
            if (r.status === 429) {
              saw429 = true;
              errors.push(`${model}:HTTP_429`);
              break;
            }
            errors.push(`${model}:HTTP_${r.status}`);
            break;
          } catch (e) {
            errors.push(`${model}:net_err`);
            break;
          }
        }
      }
    }
    if (!saw429 || pass === 1) break;
    await sleepMs(1500); // short breather on transient RPM 429 when a video run is active
  }

  const oaMsgs = [
    { role: "system", content: systemPrompt },
    ...safeHist.map((m) => ({ role: m.role, content: String(m.text).slice(0, 800) })),
    { role: "user", content: userMessage },
  ];

  // 2. Cloudflare Workers AI Llama 3.3 70B
  if (cfAcc && cfTok) {
    try {
      const r = await fetch(
        `https://api.cloudflare.com/client/v4/accounts/${cfAcc}/ai/run/@cf/meta/llama-3.3-70b-instruct-fp8-fast`,
        {
          method: "POST",
          headers: { Authorization: `Bearer ${cfTok}`, "Content-Type": "application/json" },
          body: JSON.stringify({ messages: oaMsgs, temperature: 0.35, max_tokens: 1200 }),
        }
      );
      if (r.ok) {
        const d = await r.json();
        const raw = d?.result?.response;
        const parsed = typeof raw === "object" && raw?.reply ? raw : extractAgentJson(String(raw || ""));
        if (parsed?.reply) return { ok: true, hasAnyKey, provider: "cloudflare:llama-3.3-70b", ...parsed };
      } else {
        errors.push(`cf:HTTP_${r.status}`);
      }
    } catch { errors.push("cf:net_err"); }
  }

  // 3. NVIDIA NIM Free Tier
  if (nvKey) {
    for (const model of ["meta/llama-4-maverick-17b-128e-instruct", "meta/llama-3.3-70b-instruct"]) {
      try {
        const r = await fetch("https://integrate.api.nvidia.com/v1/chat/completions", {
          method: "POST",
          headers: { Authorization: `Bearer ${nvKey}`, "Content-Type": "application/json" },
          body: JSON.stringify({ model, messages: oaMsgs, temperature: 0.35, max_tokens: 1200 }),
        });
        if (r.ok) {
          const d = await r.json();
          const parsed = extractAgentJson(d?.choices?.[0]?.message?.content || "");
          if (parsed?.reply) return { ok: true, hasAnyKey, provider: `nvidia:${model.split("/").pop()}`, ...parsed };
        } else {
          errors.push(`nvidia:HTTP_${r.status}`);
        }
      } catch { errors.push("nvidia:net_err"); }
    }
  }

  // 4. Groq Free Tier
  if (groqKey) {
    try {
      const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
        method: "POST",
        headers: { Authorization: `Bearer ${groqKey}`, "Content-Type": "application/json" },
        body: JSON.stringify({
          model: "llama-3.3-70b-versatile",
          messages: oaMsgs,
          temperature: 0.35,
          max_tokens: 1200,
          response_format: { type: "json_object" },
        }),
      });
      if (r.ok) {
        const d = await r.json();
        const parsed = extractAgentJson(d?.choices?.[0]?.message?.content || "");
        if (parsed?.reply) return { ok: true, hasAnyKey, provider: "groq:llama-3.3-70b", ...parsed };
      } else {
        errors.push(`groq:HTTP_${r.status}`);
      }
    } catch { errors.push("groq:net_err"); }
  }

  // 5. Sarvam Fallback
  if (sarvamKey) {
    try {
      const r = await fetch("https://api.sarvam.ai/v1/chat/completions", {
        method: "POST",
        headers: { "Content-Type": "application/json", "api-subscription-key": sarvamKey },
        body: JSON.stringify({ model: "sarvam-105b-conversations", messages: oaMsgs, temperature: 0.35, max_tokens: 1000 }),
      });
      if (r.ok) {
        const d = await r.json();
        const parsed = extractAgentJson(d?.choices?.[0]?.message?.content || "");
        if (parsed?.reply) return { ok: true, hasAnyKey, provider: "sarvam-105b", ...parsed };
      } else {
        errors.push(`sarvam:HTTP_${r.status}`);
      }
    } catch { errors.push("sarvam:net_err"); }
  }

  return { ok: false, hasAnyKey, errors: errors.slice(0, 6), provider: "offline_guard", reply: "" };
}


async function executeStudioTool(toolCall, ctx) {
  const { env, ghCfg, settings, readiness, queue, activeDraft, ghRuns, runsHistory } = ctx;
  const name = String(toolCall?.name || "").trim().toLowerCase();
  const args = (toolCall?.args && typeof toolCall.args === "object") ? toolCall.args : {};
  if (!name || name === "none") return null;

  const pickDraft = (idArg) => {
    const idNum = Number(idArg || 0);
    if (idNum > 0) return queue.find((x) => Number(x.id) === idNum) || activeDraft;
    return activeDraft;
  };

  if (name === "make_video") {
    if (!ghCfg.configured) return { ok: false, note: "Missing GITHUB_PAT in Cloudflare Pages env.", refresh: [] };
    const niche = slugifyCategory(args.niche || "breaking_news");
    const topic = String(args.topic || "").trim();
    const eff = resolveEffectiveSettings(settings, niche, { style: args.style || "auto" });
    const disp = await ghFetch(env, `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/dispatches`, {
      method: "POST",
      body: {
        ref: "main",
        inputs: normalizeChoiceInputs({
          action: "auto_render",
          niche,
          topic,
          style: eff.style,
          channel_id: niche,
          content_mode: niche,
          yt_privacy: eff.yt_privacy,
          runConfigObj: { trigger_source: "copilot_make_video", speaker: eff.speaker, pace: eff.pace },
        }),
      },
    });
    return {
      ok: disp.ok,
      tool: "make_video",
      note: disp.ok
        ? `🎬 Dispatched on LATEST main (${eff.category_label}${topic ? ` • "${topic}"` : " • auto top idea"}).`
        : `❌ Dispatch failed: ${disp.error}`,
      refresh: ["telemetry", "queue"],
    };
  }

  if (name === "revise_draft") {
    if (!ghCfg.configured) return { ok: false, note: "Missing GITHUB_PAT in Cloudflare Pages env.", refresh: [] };
    const d = pickDraft(args.draft_id);
    if (!d) return { ok: false, tool: "revise_draft", note: "Koi active draft nahi mila revise karne ke liye.", refresh: [] };
    const feedback = String(args.feedback || args.instructions || "").trim();
    if (!feedback) return { ok: false, tool: "revise_draft", note: "Revision instructions missing.", refresh: [] };
    const niche = slugifyCategory(d.niche || "breaking_news");
    const eff = resolveEffectiveSettings(settings, niche);
    const disp = await ghFetch(env, `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/dispatches`, {
      method: "POST",
      body: {
        ref: "main",
        inputs: normalizeChoiceInputs({
          action: "auto_render",
          niche,
          topic: d.topic,
          style: d.style || eff.style,
          channel_id: niche,
          content_mode: niche,
          yt_privacy: eff.yt_privacy,
          runConfigObj: {
            trigger_source: "copilot_revise_draft",
            speaker: eff.speaker,
            pace: eff.pace,
            draft_id: Number(d.id),
            user_feedback: feedback,
            feedback,
          },
        }),
      },
    });
    return {
      ok: disp.ok,
      tool: "revise_draft",
      note: disp.ok
        ? `🔄 Revision dispatched for Draft #${d.id} ("${d.topic}") -> "${feedback.slice(0, 100)}"`
        : `❌ Revision dispatch failed: ${disp.error}`,
      refresh: ["telemetry", "queue"],
    };
  }

  if (name === "retry_run") {
    if (!ghCfg.configured) return { ok: false, note: "Missing GITHUB_PAT.", refresh: [] };
    const reqNum = String(args.run_number || args.gh_run_id || "").replace(/^#/, "").trim();
    const targetGh = reqNum
      ? ghRuns.find((r) => String(r.run_number) === reqNum || String(r.id) === reqNum)
      : ghRuns.find((r) => r.conclusion === "failure") || ghRuns[0];
    const targetTel = runsHistory.find(
      (r) =>
        (reqNum && (String(r.github_run_number || "") === reqNum || String(r.github_run_id || "") === reqNum)) ||
        (targetGh && (String(r.github_run_id || "") === String(targetGh.id) || String(r.github_run_number || "") === String(targetGh.run_number)))
    );
    const niche = slugifyCategory(args.niche || targetTel?.niche || "breaking_news");
    const topic = String(args.topic || targetTel?.topic || "").trim();
    const style = String(targetTel?.style || "auto");
    const runAction = targetTel?.action === "daily_scan" ? "daily_scan" : "auto_render";
    const disp = await ghFetch(env, `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/dispatches`, {
      method: "POST",
      body: {
        ref: "main",
        inputs: normalizeChoiceInputs({
          action: runAction,
          niche,
          topic,
          style,
          runConfigObj: { trigger_source: "copilot_retry_latest", retried_from_run: reqNum || targetGh?.run_number || "" },
        }),
      },
    });
    return {
      ok: disp.ok,
      tool: "retry_run",
      note: disp.ok
        ? `↻ Fresh Retry dispatched on LATEST main code (${niche}${topic ? ` • "${topic}"` : ""})!`
        : `❌ Retry failed: ${disp.error}`,
      refresh: ["telemetry"],
    };
  }

  if (name === "approve_draft") {
    const d = pickDraft(args.draft_id);
    if (!d) return { ok: false, tool: "approve_draft", note: "Koi pending draft nahi mila.", refresh: [] };
    const sp = parseJsonSafe(d.script_plan_json, {});
    const pm = sp._publish_meta || {};
    const catRd = readiness.by_category?.[d.niche] || readiness;
    pm.yt_status = catRd.youtube.configured ? "Scheduled" : "Token/Setup Needed";
    pm.ig_status = catRd.instagram.configured ? "Queued" : "Token/Setup Needed";
    sp._publish_meta = pm;
    await persistPublishQueueRow(env, { ...d, status: "approved", script_plan: sp }, queue);
    return {
      ok: true,
      tool: "approve_draft",
      note: `✅ Draft #${d.id} ("${d.topic}") APPROVED for ${d.scheduled_for_ist}.`,
      refresh: ["queue"],
    };
  }

  if (name === "cancel_draft") {
    const d = pickDraft(args.draft_id);
    if (!d) return { ok: false, tool: "cancel_draft", note: "Koi draft nahi mila.", refresh: [] };
    await persistPublishQueueRow(env, { ...d, status: "cancelled" }, queue);
    return { ok: true, tool: "cancel_draft", note: `🗑️ Draft #${d.id} cancelled.`, refresh: ["queue"] };
  }

  if (name === "reschedule_draft") {
    const d = pickDraft(args.draft_id);
    if (!d) return { ok: false, tool: "reschedule_draft", note: "Koi draft nahi mila.", refresh: [] };
    const slot = String(args.scheduled_for_ist || "").trim() || computeNextSlotIst();
    await persistPublishQueueRow(env, { ...d, scheduled_for_ist: slot }, queue);
    return { ok: true, tool: "reschedule_draft", note: `🕒 Draft #${d.id} rescheduled -> ${slot}`, refresh: ["queue"] };
  }

  if (name === "run_spy_scan") {
    if (!ghCfg.configured) return { ok: false, note: "Missing GITHUB_PAT.", refresh: [] };
    const rawN = String(args.niche || "").trim().toLowerCase();
    const isAll = !rawN || rawN === "all";
    const targetNiche = isAll ? "tech_ai" : slugifyCategory(rawN);
    const inputs = normalizeChoiceInputs({
      action: "daily_scan",
      niche: targetNiche,
      style: "auto",
      channel_id: targetNiche,
      content_mode: targetNiche,
      runConfigObj: { trigger_source: "copilot_spy_scan" },
    });
    inputs.custom_category = isAll ? "" : targetNiche;
    const disp = await ghFetch(env, `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/dispatches`, {
      method: "POST",
      body: { ref: "main", inputs },
    });
    return {
      ok: disp.ok,
      tool: "run_spy_scan",
      note: disp.ok ? `📡 Spy Radar + Playbooks Scan (${isAll ? "ALL niches" : targetNiche}) started!` : `❌ Scan failed: ${disp.error}`,
      refresh: ["telemetry"],
    };
  }

  if (name === "update_channel") {
    const slug = slugifyCategory(args.niche || "tech_ai");
    const plat = String(args.platform || "youtube").toLowerCase().includes("ig") || String(args.platform || "").toLowerCase().includes("insta") ? "instagram" : "youtube";
    const handle = String(args.handle || "").trim();
    if (!handle || !settings.categories?.[slug]) return { ok: false, tool: "update_channel", note: "Invalid niche or handle.", refresh: [] };
    const next = structuredClone(settings);
    if (plat === "instagram") next.categories[slug].ig_account_handle = handle;
    else next.categories[slug].yt_channel_handle = handle;
    const saved = await saveStudioSettings(env, next);
    return {
      ok: saved.ok,
      tool: "update_channel",
      note: saved.ok ? `✅ Updated ${slug} ${plat.toUpperCase()} handle -> ${handle}` : `❌ Save failed: ${saved.storage_error}`,
      refresh: ["settings"],
    };
  }

  if (name === "send_telegram_brief") {
    const tok = String(env.TELEGRAM_BOT_TOKEN || "").trim();
    const cid = String(env.TELEGRAM_CHAT_ID || "").trim();
    if (!tok || !cid) return { ok: false, tool: "send_telegram_brief", note: "Telegram credentials missing in Cloudflare env.", refresh: [] };
    const msg = String(args.message || `📊 Shorts Empire Status (${istNow().display})\nQueue: ${queue.length} items | Latest run: ${runsHistory[0]?.status || "idle"}`).slice(0, 3800);
    const r = await fetch(`https://api.telegram.org/bot${tok}/sendMessage`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: cid, text: msg }),
    });
    return { ok: r.ok, tool: "send_telegram_brief", note: r.ok ? "📨 Message sent to Telegram HQ!" : "Telegram send failed.", refresh: [] };
  }

  return null;
}

export async function onRequestPost({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const body = await request.json().catch(() => ({}));
    const message = String(body.message || "").trim();
    const history = Array.isArray(body.history) ? body.history : [];
    const targetDraftId = Number(body.draft_id || 0);
    if (!message) return jsonResp({ ok: false, error: "Empty chat message" }, 400);

    const sbCfg = getSbConfig(env);
    const ghCfg = getGhConfig(env);

    const [
      qLoaded,
      settingsLoaded,
      telLoaded,
      brainSnapshot,
      pbRes,
      wlRes,
      outRes,
      svRes,
      runsRes,
      credsLoaded,
    ] = await Promise.all([
      loadPublishQueue(env),
      loadStudioSettings(env),
      loadLiveTelemetry(env),
      loadBrainSnapshot(env),
      sbCfg.configured ? sbRest(env, "niche_playbooks?select=niche,recommended_style,top_ideas_json,updated_at&order=updated_at.desc&limit=10") : { ok: false, data: [] },
      sbCfg.configured ? sbRest(env, "watchlist_channels?select=niche,handle,median_views&order=median_views.desc&limit=35") : { ok: false, data: [] },
      sbCfg.configured ? sbRest(env, "viral_outliers?select=niche,channel_handle,title,outlier_score,views&order=outlier_score.desc&limit=15") : { ok: false, data: [] },
      sbCfg.configured ? sbRest(env, "studio_videos?select=content_mode,topic,title,created_at,duration_sec,file_size_mb&order=created_at.desc&limit=10") : { ok: false, data: [] },
      ghCfg.configured ? ghFetch(env, `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/runs?per_page=8`) : { ok: false, data: null },
      loadChannelCredentials(env),
    ]);

    const settings = settingsLoaded.settings;
    const readiness = evalPlatformReadiness(env, telLoaded.telemetry, settings, credsLoaded?.map);
    const queue = qLoaded.items || [];
    const pendingDrafts = queue.filter((i) => ["pending_approval", "draft", "revising"].includes(i.status));
    const approvedUpcoming = queue.filter((i) => i.status === "approved");
    const activeDraft = targetDraftId
      ? queue.find((i) => Number(i.id) === targetDraftId)
      : pendingDrafts[0] || queue[0] || null;

    const playbooks = pbRes.ok && Array.isArray(pbRes.data) ? pbRes.data : [];
    const watchlist = wlRes.ok && Array.isArray(wlRes.data) ? wlRes.data : [];
    const outliers = outRes.ok && Array.isArray(outRes.data) ? outRes.data : [];
    const pastVideos = svRes.ok && Array.isArray(svRes.data) ? svRes.data : [];
    const ghRuns = runsRes.ok ? (runsRes.data?.workflow_runs || []) : [];
    const runsHistory = telLoaded.runs_history || [];

    // Fast slash-command shortcuts still work instantaneously
    const low = message.toLowerCase();
    if (low === "/scan") {
      const tr = await executeStudioTool({ name: "run_spy_scan", args: { niche: "all" } }, { env, ghCfg, settings, readiness, queue, activeDraft, ghRuns, runsHistory });
      return jsonResp({ ok: true, intent: "TOOL", provider: "command", tool_used: "run_spy_scan", reply: tr?.note || "Scan triggered.", refresh: tr?.refresh || [] });
    }

    // Build rich, compact live studio state for the Super-Agent Co-Pilot
    const activeDraftSp = activeDraft ? parseJsonSafe(activeDraft.script_plan_json, {}) : {};
    const liveStudioContext = {
      now_ist: istNow().display,
      active_runs: (telLoaded.active_runs || []).map((r) => ({
        gh_run: r.github_run_number || r.github_run_id,
        niche: r.niche,
        topic: r.topic,
        phase: r.current_phase,
        step: r.current_step,
      })),
      recent_cloud_runs: ghRuns.slice(0, 7).map((g) => {
        const tm = runsHistory.find((r) => String(r.github_run_id || "") === String(g.id) || String(r.github_run_number || "") === String(g.run_number));
        return {
          run_number: g.run_number,
          gh_status: g.conclusion || g.status,
          niche: tm?.niche || "",
          topic: tm?.topic || "",
          phase: tm?.current_phase || "",
          error: tm?.error_message ? String(tm.error_message).slice(0, 160) : "",
          fallbacks: tm?.fallbacks_used || [],
          last_logs: Array.isArray(tm?.logs) ? tm.logs.slice(-4) : [],
        };
      }),
      recent_vault_videos: pastVideos.slice(0, 6).map((v) => ({
        niche: v.content_mode,
        topic: v.topic || v.title,
        dur_s: v.duration_sec,
        mb: v.file_size_mb,
      })),
      drafts_queue: queue.slice(0, 6).map((d) => {
        const sp = parseJsonSafe(d.script_plan_json, {});
        return {
          id: d.id,
          niche: d.niche,
          topic: d.topic,
          status: d.status,
          version: d.version,
          slot_ist: d.scheduled_for_ist,
          qa_report: sp.qa_report || null,
        };
      }),
      active_draft_beats: activeDraft
        ? {
            draft_id: activeDraft.id,
            topic: activeDraft.topic,
            qa_report: activeDraftSp.qa_report || null,
            beats: (activeDraftSp.beats || []).slice(0, 12).map((b) => ({
              beat_id: b.beat_id,
              archetype: b.archetype,
              caption: String(b.caption_text || "").slice(0, 80),
            })),
          }
        : null,
      channels_auth: {
        youtube_default: readiness.youtube.status,
        instagram_default: readiness.instagram.status,
        categories: Object.entries(settings.categories || {}).map(([slug, c]) => ({
          slug,
          label: c.label,
          yt: readiness.by_category?.[slug]?.youtube?.status || readiness.youtube.status,
          ig: readiness.by_category?.[slug]?.instagram?.status || readiness.instagram.status,
        })),
      },
      brain_memory: {
        watched_creators: watchlist.length,
        outliers_tracked: outliers.length,
        playbooks_trained: playbooks.map((p) => ({
          niche: p.niche,
          top_idea: (parseJsonSafe(p.top_ideas_json, [])[0] || {}).topic || "",
        })),
        snapshot_updated: brainSnapshot?.updated_at || "",
      },
    };

    const systemPrompt = `You are the Chief Super-Agent AI Co-Pilot of "Shorts Empire Studio" — an elite, friendly, sharp Indian producer & technical partner.
Talk naturally in conversational Hinglish (or English if the user writes in pure English), just like a smart human co-founder.
NEVER give robotic menu templates when the user says "Hi", "Hello", or asks a normal question! Respond warmly, concisely, and directly.

LIVE STUDIO TELEMETRY & MEMORY (100% REAL GROUND TRUTH — NEVER INVENT FACTS OR FAKE CONNECTED STATUS):
${JSON.stringify(liveStudioContext)}

AVAILABLE EXECUTABLE TOOLS (set "tool_call" ONLY when the user explicitly asks you to perform an action, create/edit/retry/approve/cancel/scan):
1. {"name": "make_video", "args": {"niche": "tech_ai|finance_business|breaking_news|india_geopolitics|cricket_sports|science_mystery|history_untold", "topic": "exact topic or empty for auto #1 idea", "style": "auto"}}
2. {"name": "revise_draft", "args": {"draft_id": 1, "feedback": "exact beat/visual/script/hook revision instruction"}}
3. {"name": "retry_run", "args": {"run_number": "44", "niche": "", "topic": ""}}  (Retries on LATEST main code!)
4. {"name": "approve_draft", "args": {"draft_id": 1}}
5. {"name": "cancel_draft", "args": {"draft_id": 1}}
6. {"name": "reschedule_draft", "args": {"draft_id": 1, "scheduled_for_ist": "2026-12-06T09:00:00+05:30"}}
7. {"name": "run_spy_scan", "args": {"niche": "all"}}
8. {"name": "update_channel", "args": {"niche": "tech_ai", "platform": "youtube|instagram", "handle": "@handle"}}
9. {"name": "send_telegram_brief", "args": {"message": "short status update"}}

RULES:
- If the user asks why a run failed (e.g. "Run #44 kyun fail hua?"), inspect recent_cloud_runs error & last_logs and explain clearly in plain Hinglish, and offer to retry it on latest code.
- If the user asks to edit a video/beat (e.g. "beat 8 mein blank tha, Tejashwi ki photo lagao"), call "revise_draft" immediately with clear, specific feedback.
- Return STRICT JSON ONLY:
{"reply": "your natural helpful reply in markdown", "tool_call": null | {"name": "...", "args": {...}}}`;

    const llmRes = await callAgentLlm(env, systemPrompt, history, message);

    if (llmRes?.ok && llmRes.reply) {
      let finalReply = llmRes.reply;
      let toolResult = null;
      if (llmRes.tool_call && llmRes.tool_call.name && llmRes.tool_call.name !== "none") {
        toolResult = await executeStudioTool(llmRes.tool_call, {
          env, ghCfg, settings, readiness, queue, activeDraft, ghRuns, runsHistory,
        });
        if (toolResult?.note) {
          finalReply = `${finalReply}\n\n${toolResult.note}`;
        }
      }
      return jsonResp({
        ok: true,
        intent: toolResult?.tool ? `TOOL:${toolResult.tool}` : "AI_CHAT",
        provider: llmRes.provider,
        tool_used: toolResult?.tool || "",
        reply: finalReply,
        refresh: toolResult?.refresh || [],
      });
    }

    // Honest Smart Fallback: NEVER falsely claim "API key missing" when GEMINI_API_KEY IS configured!
    const isGreeting = /^(hi+|hello+|hey+|hlo|namaste|yo|sup|kaise ho|kya haal)[!?. ]*$/i.test(message);
    const isChannelQ = /\b(channel|connect|youtube|instagram|oauth|token|link|jod)\b/i.test(message);
    const isErrQ = /\b(fail|error|kyun|issue|problem|status|run)\b/i.test(message);
    const errSummary = (llmRes?.errors || []).join(", ") || "temporary_timeout";
    const activeRunNote = (telLoaded.active_runs || []).length
      ? ` (Run #${telLoaded.active_runs[0].github_run_number || telLoaded.active_runs[0].github_run_id} abhi background mein chal raha hai)`
      : "";

    let fallbackReply = "";
    if (!llmRes?.hasAnyKey) {
      fallbackReply = `⚠️ Cloudflare Pages Env mein abhi koi LLM key (\`GEMINI_API_KEY\`) configure nahi hui hai. Add karke redeploy karo.`;
    } else if (isChannelQ) {
      fallbackReply =
        `**YouTube & Instagram Channel Connect Guide (100% In-UI):**\n` +
        `1. Left sidebar mein **Channels & Queue** tab kholo.\n` +
        `2. **YouTube:** Kisi bhi category card (ya Universal Default) par **Connect YouTube** click karo → popup mein Google Cloud ka **OAuth Client ID & Client Secret** daal kar **Save & Continue with Google** dabao (ya Direct Refresh Token paste kar do).\n` +
        `3. **Instagram:** **Connect Instagram** click karo → apna **IG Business Account ID** aur **Meta Access Token** daal kar Verify & Connect karo.\n\n` +
        `• Current Status: YT **${readiness.youtube.status}** | IG **${readiness.instagram.status}**\n` +
        `*(Gemini temporarily busy${activeRunNote}: \`${errSummary}\` — 10 sec baad dobara puch sakte ho)*`;
    } else if (isErrQ) {
      const latestGh = ghRuns[0];
      const latestTel = runsHistory[0];
      fallbackReply =
        `**Live Studio Status (${istNow().display}):**\n` +
        `• Latest Cloud Run: **#${latestGh?.run_number || "-"}** (${latestGh?.conclusion || latestGh?.status || "idle"})\n` +
        `• Current/Last Step: ${latestTel?.current_step || "Idle"}\n` +
        (latestTel?.error_message ? `• Last Error: \`${String(latestTel.error_message).slice(0, 180)}\`\n` : "") +
        `• Vault: **${pastVideos.length} videos** | Pending Drafts: **${pendingDrafts.length}**\n\n` +
        `*(Gemini temporarily rate-limited${activeRunNote}: \`${errSummary}\` — extra keys \`GEMINI_API_KEYS\` mein add karne par zero busy error aayega)*`;
    } else if (isGreeting) {
      fallbackReply =
        `Hey! 👋 Studio active hai — **${pastVideos.length} videos** Vault mein aur **${pendingDrafts.length} drafts** queue mein hain.${activeRunNote}\n` +
        `*(Gemini abhi busy tha: \`${errSummary}\` — 5-10 sec mein normal smart mode wapas aa jayega!)*`;
    } else {
      fallbackReply =
        `⏳ **Gemini API abhi temporarily busy / rate-limited hai**${activeRunNote} (\`${errSummary}\`).\n\n` +
        `Tumhari \`GEMINI_API_KEY\` connected hai, bas active video run ke saath free-tier RPM clash hua hai. 10 second baad wahi message dobara bhejo — ya Cloudflare Pages Env mein \`GEMINI_API_KEYS\` (2–3 extra free keys) add kar do taaki kabhi busy na ho!`;
    }

    return jsonResp({
      ok: true,
      intent: llmRes?.hasAnyKey ? "TEMP_BUSY_FALLBACK" : "FALLBACK_NO_KEY",
      provider: llmRes?.hasAnyKey ? "gemini_busy_guard" : "offline_guard",
      reply: fallbackReply,
    });
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
