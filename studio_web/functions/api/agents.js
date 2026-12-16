import {
  getGhConfig,
  ghFetch,
  istNow,
  jsonResp,
  loadStudioSettings,
  normalizeChoiceInputs,
  requirePin,
  resolveEffectiveSettings,
  sbStorageGetJson,
  slugifyCategory,
} from "../../_lib/backend.js";

export async function onRequestGet({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const [agRes, intelRes] = await Promise.all([
      sbStorageGetJson(env, "_state/agents_state.json"),
      sbStorageGetJson(env, "_state/intel_feed.json"),
    ]);

    const agentsObj = (agRes.ok && agRes.data?.agents && typeof agRes.data.agents === "object")
      ? agRes.data.agents
      : {};
    const intelItems = (intelRes.ok && Array.isArray(intelRes.data?.items))
      ? intelRes.data.items
      : [];

    return jsonResp({
      ok: true,
      checked_at_ist: istNow().display,
      agents_updated_at: agRes.ok ? (agRes.data?.updated_at_ist || "") : "",
      agents: agentsObj,
      intel_updated_at: intelRes.ok ? (intelRes.data?.updated_at_ist || "") : "",
      intel_stats: intelRes.ok ? (intelRes.data?.stats || {}) : {},
      intel_items: intelItems.slice(0, 120),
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
    const ghCfg = getGhConfig(env);
    if (!ghCfg.configured) {
      return jsonResp({ ok: false, error: "Missing GITHUB_PAT in Cloudflare Pages env" }, 500);
    }

    if (action === "run_scout") {
      const disp = await ghFetch(
        env,
        `/repos/${ghCfg.repo}/actions/workflows/hourly_intel_scout.yml/dispatches`,
        { method: "POST", body: { ref: "main" } }
      );
      return jsonResp({
        ok: disp.ok,
        error: disp.error,
        message: disp.ok
          ? "Hourly Multi-Source Intel Scout + 7-Agent Planning started on GitHub Actions (~35s)!"
          : disp.error,
      }, disp.ok ? 200 : 502);
    }

    if (action === "execute_agent") {
      const niche = slugifyCategory(body.niche || "tech_ai");
      const { settings } = await loadStudioSettings(env);
      const eff = resolveEffectiveSettings(settings, niche);
      const topic = String(body.topic || "").trim();
      const style = String(body.style || eff.style || "auto").trim();
      const speaker = String(body.speaker || eff.speaker || "shubh").trim();

      const disp = await ghFetch(
        env,
        `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/dispatches`,
        {
          method: "POST",
          body: {
            ref: "main",
            inputs: normalizeChoiceInputs({
              action: "auto_render",
              niche,
              topic,
              style,
              channel_id: niche,
              content_mode: niche,
              yt_privacy: eff.yt_privacy,
              job_id: "",
              runConfigObj: {
                trigger_source: `agent_ui_${niche}`,
                speaker,
                pace: eff.pace,
                approval_mode: eff.approval_mode,
                platforms: eff.platforms,
              },
            }),
          },
        }
      );
      return jsonResp({
        ok: disp.ok,
        error: disp.error,
        message: disp.ok
          ? `Specialist Agent (${niche}) dispatched to produce: "${topic || "Top Planned Topic"}"!`
          : disp.error,
      }, disp.ok ? 200 : 502);
    }

    return jsonResp({ ok: false, error: `Unknown agents action: ${action}` }, 400);
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
