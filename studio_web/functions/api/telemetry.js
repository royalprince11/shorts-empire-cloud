import {
  PIPELINE_PHASES,
  evalPlatformReadiness,
  getGhConfig,
  getSbConfig,
  ghFetch,
  istNow,
  jsonResp,
  loadChannelCredentials,
  loadLiveTelemetry,
  loadStudioSettings,
  normalizeChoiceInputs,
  requirePin,
  sbRest,
  sbStorageGetJson,
} from "../../_lib/backend.js";

function matchTelemetryForGhRun(ghRun, runsHistory) {
  if (!ghRun || !Array.isArray(runsHistory) || !runsHistory.length) return null;
  const gid = String(ghRun.id || "");
  const gnum = String(ghRun.run_number || "");

  // 1. Exact ID or Run Number match
  const exact = runsHistory.find(
    (r) =>
      (gid && String(r.github_run_id || "") === gid) ||
      (gnum && (String(r.github_run_number || "") === gnum || String(r.github_run_id || "") === gnum))
  );
  if (exact) return exact;

  // 2. Closest start timestamp within 4 minutes (bridges older runs before github_run_number was added)
  const ghMs = Date.parse(ghRun.created_at || "") || 0;
  if (!ghMs) return null;
  let best = null;
  let bestDiff = 4 * 60 * 1000;
  for (const r of runsHistory) {
    const rMs = Date.parse(r.started_at_ist || r.updated_at_ist || "") || 0;
    if (!rMs) continue;
    const diff = Math.abs(rMs - ghMs);
    if (diff < bestDiff) {
      bestDiff = diff;
      best = r;
    }
  }
  return best;
}

function buildSynthesizedTelemetry(ghRun, ghSteps) {
  const isRunning = ghRun?.status === "in_progress" || ghRun?.status === "queued";
  const isOk = ghRun?.conclusion === "success";
  const activeStep = (ghSteps || []).find((s) => s.status === "in_progress") ||
    [...(ghSteps || [])].reverse().find((s) => s.status === "completed");
  return {
    run_id: `gh_${ghRun?.id || "idle"}`,
    github_run_id: String(ghRun?.id || ""),
    github_run_number: String(ghRun?.run_number || ""),
    niche: "",
    topic: ghRun ? `GitHub Run #${ghRun.run_number} (${ghRun.event})` : "",
    style: "",
    status: isRunning ? "running" : isOk ? "completed" : ghRun?.conclusion ? "failed" : "idle",
    current_phase: "",
    current_step: isRunning
      ? (activeStep ? `Cloud Runner Step: ${activeStep.name}` : `GitHub Actions Run #${ghRun.run_number} is starting...`)
      : ghRun
        ? `Run #${ghRun.run_number} finished (${ghRun.conclusion || ghRun.status})`
        : "No active run right now. Dispatch a render or scan to stream live phase telemetry.",
    phases: Object.fromEntries(
      PIPELINE_PHASES.map((p) => [
        p.key,
        { label: p.label, status: isOk ? "completed" : "pending", detail: isRunning ? "Waiting for runner to reach Python pipeline..." : "", at_ist: "" },
      ])
    ),
    fallbacks_used: [],
    logs: (ghSteps || []).map((st) => `[GH Runner] ${st.name} -> ${st.conclusion || st.status}`),
    outputs: {},
    error_message: "",
    synthesized_from_github: true,
  };
}

export async function onRequestGet({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const url = new URL(request.url);
    const reqGhId = String(url.searchParams.get("gh_run_id") || "").trim();
    const reqRunId = String(url.searchParams.get("run_id") || "").trim();

    const sbCfg = getSbConfig(env);
    const ghCfg = getGhConfig(env);

    const [telLoaded, settingsLoaded, credsLoaded, jobsRes, runsRes] = await Promise.all([
      loadLiveTelemetry(env),
      loadStudioSettings(env),
      loadChannelCredentials(env),
      sbCfg.configured
        ? sbRest(env, "studio_jobs?select=*&order=created_at.desc&limit=10")
        : Promise.resolve({ ok: false, data: [] }),
      ghCfg.configured
        ? ghFetch(env, `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/runs?per_page=10`)
        : Promise.resolve({ ok: false, data: null }),
    ]);

    const rawRuns = runsRes.ok ? (runsRes.data?.workflow_runs || []) : [];
    const runsHistory = telLoaded.runs_history || [];

    // Annotate each GitHub run with matched telemetry metadata (topic, niche, phase, run_id)
    const enrichedRuns = rawRuns.map((r) => {
      const matched = matchTelemetryForGhRun(r, runsHistory);
      return {
        id: r.id,
        run_number: r.run_number,
        status: r.status,
        conclusion: r.conclusion,
        created_at: r.created_at,
        updated_at: r.updated_at,
        html_url: r.html_url,
        event: r.event,
        matched_run_id: matched?.run_id || "",
        niche: matched?.niche || "",
        topic: matched?.topic || "",
        current_phase: matched?.current_phase || "",
        current_step: matched?.current_step || "",
      };
    });

    const activeGhRuns = enrichedRuns.filter((r) => r.status === "in_progress" || r.status === "queued");

    // Pick which run to display:
    // 1) Explicit ?gh_run_id= or ?run_id= selected by user
    // 2) Otherwise prioritize any currently IN_PROGRESS GitHub run so running jobs are NEVER hidden behind finished ones!
    // 3) Otherwise latest run
    let selectedGhRun = null;
    if (reqGhId) {
      selectedGhRun = enrichedRuns.find((r) => String(r.id) === reqGhId) || null;
    } else if (!reqRunId && activeGhRuns.length > 0) {
      selectedGhRun = activeGhRuns[0];
    } else if (!reqRunId && enrichedRuns.length > 0) {
      selectedGhRun = enrichedRuns[0];
    }

    let selectedTelemetry = null;
    if (reqRunId) {
      selectedTelemetry = runsHistory.find((r) => String(r.run_id) === reqRunId) || null;
      if (!selectedTelemetry) {
        const safeRid = reqRunId.replace(/[^a-zA-Z0-9_-]/g, "_").slice(0, 64);
        const oneRes = await sbStorageGetJson(env, `_state/runs/${safeRid}.json`);
        if (oneRes.ok && oneRes.data) selectedTelemetry = oneRes.data;
      }
      if (!selectedGhRun && selectedTelemetry) {
        selectedGhRun = enrichedRuns.find(
          (r) =>
            String(r.id) === String(selectedTelemetry.github_run_id || "") ||
            String(r.run_number) === String(selectedTelemetry.github_run_number || "")
        ) || null;
      }
    } else if (selectedGhRun) {
      selectedTelemetry = matchTelemetryForGhRun(selectedGhRun, runsHistory);
      if (selectedTelemetry?.run_id) {
        const safeRid = String(selectedTelemetry.run_id).replace(/[^a-zA-Z0-9_-]/g, "_").slice(0, 64);
        const freshOne = await sbStorageGetJson(env, `_state/runs/${safeRid}.json`);
        if (freshOne.ok && freshOne.data) selectedTelemetry = freshOne.data;
      }
    } else {
      selectedTelemetry = telLoaded.telemetry;
    }

    // Fetch live GitHub Actions runner steps for the selected run
    let latestRunSteps = [];
    const targetGhId = selectedGhRun?.id ? String(selectedGhRun.id) : "";
    if (ghCfg.configured && targetGhId) {
      const stepRes = await ghFetch(env, `/repos/${ghCfg.repo}/actions/runs/${targetGhId}/jobs`);
      if (stepRes.ok && Array.isArray(stepRes.data?.jobs) && stepRes.data.jobs[0]) {
        const ghJob = stepRes.data.jobs[0];
        latestRunSteps = (ghJob.steps || []).map((st) => ({
          name: st.name,
          status: st.status,
          conclusion: st.conclusion,
          started_at: st.started_at,
          completed_at: st.completed_at,
        }));
      }
    }

    let telemetry = selectedTelemetry || buildSynthesizedTelemetry(selectedGhRun, latestRunSteps);

    // V14.3 Live Reconciliation: NEVER show stale "running" if GitHub Actions already cancelled/failed/finished!
    if (selectedGhRun && telemetry) {
      const ghDone = selectedGhRun.status === "completed";
      const ghConc = String(selectedGhRun.conclusion || "").toLowerCase();
      if (ghDone && (telemetry.status === "running" || telemetry.status === "queued")) {
        const mappedStatus = ghConc === "success" ? "completed" : (ghConc === "cancelled" ? "cancelled" : "failed");
        const fixedPhases = {};
        for (const [k, v] of Object.entries(telemetry.phases || {})) {
          if (v && v.status === "running") {
            fixedPhases[k] = {
              ...v,
              status: mappedStatus === "completed" ? "completed" : "failed",
              detail: mappedStatus === "cancelled" ? "Stopped — GitHub run was cancelled" : (v.detail || `Run ${mappedStatus}`),
            };
          } else {
            fixedPhases[k] = v;
          }
        }
        telemetry = {
          ...telemetry,
          status: mappedStatus,
          current_step: `Run #${selectedGhRun.run_number} ${mappedStatus} on GitHub Actions`,
          phases: fixedPhases,
          reconciled_with_github: true,
        };
      }
    }

    return jsonResp({
      ok: true,
      polled_at_ist: istNow().display,
      source: telLoaded.source,
      table_missing: telLoaded.table_missing,
      storage_error: telLoaded.storage_error,
      selected_gh_run_id: targetGhId,
      selected_run_id: telemetry?.run_id || "",
      active_runs_count: activeGhRuns.length,
      telemetry,
      recent_jobs: jobsRes.ok && Array.isArray(jobsRes.data) ? jobsRes.data : [],
      recent_runs: enrichedRuns,
      github_steps: latestRunSteps,
      runs_history: runsHistory,
      platform_readiness: evalPlatformReadiness(env, telLoaded.telemetry, settingsLoaded.settings, credsLoaded.map),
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
    const ghRunId = String(body.gh_run_id || "").trim();
    const ghCfg = getGhConfig(env);
    if (!ghCfg.configured) return jsonResp({ ok: false, error: "Missing GITHUB_PAT" }, 500);
    if (!ghRunId) return jsonResp({ ok: false, error: "gh_run_id required" }, 400);

    if (action === "cancel_run") {
      const r = await ghFetch(env, `/repos/${ghCfg.repo}/actions/runs/${encodeURIComponent(ghRunId)}/cancel`, { method: "POST" });
      return jsonResp({ ok: r.ok, message: r.ok ? `Cancel requested for Run #${ghRunId}` : r.error, error: r.error }, r.ok ? 200 : 502);
    }
    if (action === "rerun") {
      // ALWAYS dispatch fresh workflow_dispatch on `main` so Retry runs LATEST fixed code (NOT old failing commit!)
      let niche = String(body.niche || "").trim();
      let topic = String(body.topic || "").trim();
      let style = String(body.style || "auto").trim() || "auto";
      let runAction = "auto_render";

      if (!niche || !topic) {
        const telLoaded = await loadLiveTelemetry(env);
        const match = (telLoaded.runs_history || []).find(
          (r) => String(r.github_run_id || "") === ghRunId || String(r.github_run_number || "") === ghRunId
        );
        if (match) {
          niche = niche || String(match.niche || "");
          topic = topic || String(match.topic || "");
          style = style !== "auto" ? style : String(match.style || "auto");
          if (match.action === "daily_scan") runAction = "daily_scan";
        }
      }

      if (niche.includes(",")) {
        niche = niche.split(",")[0].trim();
        if (!topic) runAction = "daily_scan";
      }

      if (niche || topic) {
        const inputs = normalizeChoiceInputs({
          action: runAction,
          niche: niche || "breaking_news",
          topic,
          style,
          runConfigObj: { retried_from_gh_run: ghRunId, retry_latest_main: true },
        });
        const disp = await ghFetch(env, `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/dispatches`, {
          method: "POST",
          body: { ref: "main", inputs },
        });
        return jsonResp(
          {
            ok: disp.ok,
            mode: "latest_main_dispatch",
            message: disp.ok
              ? `Fresh Retry dispatched on LATEST main code (${inputs.niche}${topic ? ` • ${topic.slice(0, 36)}` : ""})!`
              : disp.error,
            error: disp.error,
          },
          disp.ok ? 200 : 502
        );
      }

      const r = await ghFetch(env, `/repos/${ghCfg.repo}/actions/runs/${encodeURIComponent(ghRunId)}/rerun`, { method: "POST" });
      return jsonResp({ ok: r.ok, message: r.ok ? `Re-run queued for Run #${ghRunId}` : r.error, error: r.error }, r.ok ? 200 : 502);
    }
    return jsonResp({ ok: false, error: `Unknown telemetry action: ${action}` }, 400);
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
