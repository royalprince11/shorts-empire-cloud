import {
  getGhConfig,
  istNow,
  jsonResp,
  sbRest,
  sbStorageGetJson,
  sbStoragePutJson,
} from "../../_lib/backend.js";

const ALL_NICHES = [
  "tech_ai",
  "finance_business",
  "cricket_sports",
  "india_geopolitics",
  "science_mystery",
  "history_untold",
  "breaking_news",
];

function unwrapSb(res) {
  if (res && typeof res === "object" && "ok" in res && "data" in res) {
    return res.ok ? res.data : null;
  }
  return res || null;
}

function getGhDetails(env) {
  const ghCfg = typeof getGhConfig === "function" ? getGhConfig(env) || {} : {};
  return {
    token: String(ghCfg.token || ghCfg.pat || env.GH_PAT || env.GITHUB_TOKEN || env.GH_TOKEN || "").trim(),
    repo: String(ghCfg.repo || env.GITHUB_REPO || "royalprince11/Social-Media-Automation").trim(),
    workflow: String(ghCfg.workflow || env.GITHUB_WORKFLOW || "daily_shorts_autopilot.yml").trim(),
  };
}

export async function onRequestGet({ env }) {
  try {
    const brainPromises = ALL_NICHES.map((nk) => sbStorageGetJson(env, `_niche_brains/${nk}.json`).then(unwrapSb).catch(() => null));
    const packPromises = ALL_NICHES.map((nk) => sbStorageGetJson(env, `_story_packs/${nk}.json`).then(unwrapSb).catch(() => null));
    const vaultPromises = ALL_NICHES.map((nk) => sbStorageGetJson(env, `_vault_index/${nk}.json`).then(unwrapSb).catch(() => null));

    const [brainsRaw, packsRaw, vaultsRaw, growthRaw, healthRaw, vaultCfg, batchQueue, credsRes, agentFeedRaw, weeklyPlanRaw, intelFeedRaw, recentVidsRes] = await Promise.all([
      Promise.all(brainPromises),
      Promise.all(packPromises),
      Promise.all(vaultPromises),
      sbStorageGetJson(env, "_state/growth_analytics.json").then(unwrapSb).catch(() => null),
      sbStorageGetJson(env, "_state/connector_health.json").then(unwrapSb).catch(() => null),
      sbStorageGetJson(env, "_state/tg_vault_config.json").then(unwrapSb).catch(() => null),
      sbStorageGetJson(env, "_state/tg_batch_queue.json").then(unwrapSb).catch(() => null),
      sbRest(env, "channel_credentials?select=key,platform,niche,account_handle,updated_at&limit=30").catch(() => ({ ok: false, data: [] })),
      sbStorageGetJson(env, "_state/agent_activity_feed.json").then(unwrapSb).catch(() => null),
      sbStorageGetJson(env, "_state/weekly_plan.json").then(unwrapSb).catch(() => null),
      sbStorageGetJson(env, "_state/intel_feed.json").then(unwrapSb).catch(() => null),
      sbStorageGetJson(env, "_state/master_video_archive.json").then(unwrapSb).catch(() => null),
    ]);

    const niches = ALL_NICHES.map((nk, i) => {
      const b = brainsRaw[i] || {};
      const pkObj = packsRaw[i] || {};
      const vObj = vaultsRaw[i] || {};
      const packs = Array.isArray(pkObj.packs) ? pkObj.packs : [];
      const readyPacks = packs.filter((p) => p && p.status === "ready");
      const vItems = Array.isArray(vObj.items) ? vObj.items : [];
      return {
        niche: nk,
        agents_count: Array.isArray(b.agents_active) ? b.agents_active.length : 12,
        avg_qa_score: Number(b.avg_qa_score || 0),
        learned_rules: Array.isArray(b.learned_rules) ? b.learned_rules.slice(-5) : [],
        winning_dna: Array.isArray(b.winning_dna) ? b.winning_dna.slice(-4) : [],
        vault_total: vItems.length,
        vault_clips: vItems.filter((x) => x.media_type === "video").length,
        vault_photos: vItems.filter((x) => x.media_type !== "video").length,
        ready_packs_count: readyPacks.length,
        updated_at: b.updated_at || pkObj.updated_at || "",
      };
    });

    const allPacks = [];
    for (let i = 0; i < ALL_NICHES.length; i++) {
      const pkObj = packsRaw[i] || {};
      const list = Array.isArray(pkObj.packs) ? pkObj.packs : [];
      for (const p of list) {
        if (p && p.pack_id && p.status !== "dropped") {
          allPacks.push({ ...p, niche: p.niche || ALL_NICHES[i] });
        }
      }
    }
    allPacks.sort((a, b) => {
      const sa = a.status === "ready" ? 1 : 0;
      const sb = b.status === "ready" ? 1 : 0;
      if (sb !== sa) return sb - sa;
      return Number(b.trend_score || 0) - Number(a.trend_score || 0);
    });

    return jsonResp({
      ok: true,
      version: "v14.2_newsroom_war_room",
      time_ist: istNow().display,
      vault_channel: vaultCfg || null,
      batch_queue_count: Array.isArray(batchQueue?.items) ? batchQueue.items.length : 0,
      niches,
      story_packs: allPacks.slice(0, 45),
      growth: growthRaw || { total_synced: 0, total_views: 0, avg_engagement_rate: 0, leaderboard: [], agent12_insights: [], part2_auto_queued: [] },
      health: healthRaw || { connectors: [] },
      agent_feed: agentFeedRaw || { agents: {}, by_niche: {}, events: [], last_hourly_cycle_ist: '', active_render: null },
      weekly_plan: weeklyPlanRaw || { generated_ist: '', total_slots: 0, days: [] },
      intel_stories: Array.isArray(intelFeedRaw?.stories) ? intelFeedRaw.stories.slice(0, 40) : (Array.isArray(intelFeedRaw?.clusters) ? intelFeedRaw.clusters.slice(0, 40) : []),
      recent_videos: (Array.isArray(recentVidsRes?.videos) ? recentVidsRes.videos.slice(0, 24) : []).map((v) => ({ ...v, video_url: v.video_url || (v.tg_file_id ? `/api/tg-media?file_id=${encodeURIComponent(v.tg_file_id)}` : ""), tg_stream_url: v.tg_file_id ? `/api/tg-media?file_id=${encodeURIComponent(v.tg_file_id)}` : "" })),
      connected_channels: credsRes?.ok && Array.isArray(credsRes.data) ? credsRes.data : [],
    });
  } catch (err) {
    return jsonResp({ ok: false, error: String(err?.message || err) }, 500);
  }
}

export async function onRequestPost({ request, env }) {
  try {
    const body = await request.json().catch(() => ({}));
    const action = String(body.action || "").trim();
    const niche = String(body.niche || "tech_ai").trim().toLowerCase();
    const packId = String(body.pack_id || "").trim();

    if (action === "render_topic") {
      const topic = String(body.topic || "").trim();
      if (!topic) return jsonResp({ ok: false, error: "Topic is required" }, 400);
      const { token, repo, workflow } = getGhDetails(env);
      if (!token) return jsonResp({ ok: false, error: "GH_PAT missing in Cloudflare env" }, 500);
      const url = `https://api.github.com/repos/${repo}/actions/workflows/${workflow}/dispatches`;
      const ghRes = await fetch(url, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "application/vnd.github+json",
          "User-Agent": "ShortsEmpire-Studio",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          ref: "main",
          inputs: { action: "auto_render", niche, topic, style: "auto" },
        }),
      });
      if (!ghRes.ok) {
        const errTxt = await ghRes.text().catch(() => "");
        return jsonResp({ ok: false, error: `GitHub dispatch HTTP ${ghRes.status}: ${errTxt.slice(0, 140)}` }, 502);
      }
      return jsonResp({ ok: true, action: "render_topic", niche, topic, dispatched_at: istNow().display });
    }

    if (action === "run_agents_now") {
      const { token, repo } = getGhDetails(env);
      if (!token) return jsonResp({ ok: false, error: "GH_PAT missing in Cloudflare env" }, 500);
      const url = `https://api.github.com/repos/${repo}/actions/workflows/hourly_intel_scout.yml/dispatches`;
      const ghRes = await fetch(url, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "application/vnd.github+json",
          "User-Agent": "ShortsEmpire-Studio",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ ref: "main" }),
      });
      if (!ghRes.ok) {
        const errTxt = await ghRes.text().catch(() => "");
        return jsonResp({ ok: false, error: `GitHub dispatch HTTP ${ghRes.status}: ${errTxt.slice(0, 140)}` }, 502);
      }
      return jsonResp({ ok: true, action: "run_agents_now", dispatched_at: istNow().display });
    }

    if (action === "drop_pack" && packId) {
      const path = `_story_packs/${niche}.json`;
      const data = unwrapSb(await sbStorageGetJson(env, path).catch(() => null)) || { packs: [] };
      const packs = Array.isArray(data.packs) ? data.packs : [];
      for (const p of packs) {
        if (p && p.pack_id === packId) p.status = "dropped";
      }
      await sbStoragePutJson(env, path, { ...data, packs, updated_at: istNow().display });
      return jsonResp({ ok: true, action: "drop_pack", pack_id: packId });
    }

    if (action === "render_pack" && packId) {
      const topic = String(body.topic || "").trim();
      const { token, repo, workflow } = getGhDetails(env);
      if (!token) return jsonResp({ ok: false, error: "GH_PAT missing in Cloudflare env" }, 500);
      const inputs = {
        action: "auto_render",
        niche,
        topic,
        style: "auto",
        run_config_json: JSON.stringify({
          topic,
          pack_id: packId,
          approval_mode: "approval_required",
          force_duplicate: true,
          trigger_source: "newsroom_war_room_ui",
        }),
      };
      const r = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/${workflow}/dispatches`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "application/vnd.github+json",
          "Content-Type": "application/json",
          "User-Agent": "ShortsEmpire-V14",
        },
        body: JSON.stringify({ ref: "main", inputs }),
      });
      if (!r.ok) {
        const txt = await r.text().catch(() => "");
        return jsonResp({ ok: false, error: `GH ${r.status}: ${txt.slice(0, 120)}` }, 502);
      }
      return jsonResp({ ok: true, action: "render_pack", pack_id: packId, niche, topic });
    }

    return jsonResp({ ok: false, error: "Unsupported action" }, 400);
  } catch (err) {
    return jsonResp({ ok: false, error: String(err?.message || err) }, 500);
  }
}
