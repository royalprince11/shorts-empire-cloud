import {
  evalPlatformReadiness,
  getChannelSecret,
  getYoutubeOAuthApp,
  loadChannelCredentials,
  getGhConfig,
  ghFetch,
  istNow,
  jsonResp,
  loadLiveTelemetry,
  loadPublishQueue,
  loadStudioSettings,
  persistPublishQueueRow,
  pickNicheEnv,
  requirePin,
  resolveEffectiveSettings,
} from "../../_lib/backend.js";

function parseJsonSafe(raw, fb) {
  if (raw && typeof raw === "object") return raw;
  if (typeof raw === "string") {
    try { return JSON.parse(raw); } catch { return fb; }
  }
  return fb;
}

async function publishDirectInstagram(env, videoUrl, caption, shareToFeed = true, niche = "") {
  const dbIg = await getChannelSecret(env, "instagram", niche);
  const igUserRes = pickNicheEnv(env, "IG_USER_ID", niche);
  const igTokRes = pickNicheEnv(env, "IG_ACCESS_TOKEN", niche);
  const igUser = (dbIg?.account_id || "").trim() || igUserRes.value;
  const igToken = (dbIg?.access_token || "").trim() || igTokRes.value;
  if (!igUser || !igToken) {
    const missing = [];
    if (!igUser) missing.push(igUserRes.env_key);
    if (!igToken) missing.push(igTokRes.env_key);
    return {
      ok: false,
      platform: "instagram",
      status: "Token/Setup Needed",
      missing,
      error: `Instagram Graph API credentials missing (${missing.join(", ")}).`,
    };
  }
  if (!videoUrl || !videoUrl.startsWith("http")) {
    return {
      ok: false,
      platform: "instagram",
      status: "Failed",
      error: "Public HTTPS video_url required for Instagram Reels Graph API.",
    };
  }

  try {
    const createParams = new URLSearchParams({
      media_type: "REELS",
      video_url: videoUrl,
      caption: String(caption || "").slice(0, 2100),
      share_to_feed: shareToFeed ? "true" : "false",
      access_token: igToken,
    });
    const cRes = await fetch(`https://graph.facebook.com/v21.0/${igUser}/media`, {
      method: "POST",
      body: createParams,
    });
    const cData = await cRes.json().catch(() => ({}));
    if (!cRes.ok || !cData.id) {
      return {
        ok: false,
        platform: "instagram",
        status: "Failed",
        error: `IG container error HTTP ${cRes.status}: ${JSON.stringify(cData).slice(0, 220)}`,
      };
    }

    const containerId = cData.id;
    let statusCode = "IN_PROGRESS";
    for (let i = 0; i < 6; i++) {
      await new Promise((r) => setTimeout(r, 2500));
      const pRes = await fetch(
        `https://graph.facebook.com/v21.0/${containerId}?fields=status_code,status&access_token=${encodeURIComponent(igToken)}`
      );
      const pData = await pRes.json().catch(() => ({}));
      statusCode = String(pData.status_code || "");
      if (statusCode === "FINISHED" || statusCode === "PUBLISHED") break;
      if (statusCode === "ERROR" || statusCode === "EXPIRED") {
        return {
          ok: false,
          platform: "instagram",
          status: "Failed",
          error: `IG transcoding failed (${statusCode}): ${JSON.stringify(pData)}`,
        };
      }
    }

    if (statusCode !== "FINISHED" && statusCode !== "PUBLISHED") {
      return {
        ok: false,
        platform: "instagram",
        status: "Queued",
        container_id: containerId,
        error: `Instagram container ${containerId} still processing (${statusCode}). Complete via CI publish_due or retry in 60s.`,
      };
    }

    const pubParams = new URLSearchParams({
      creation_id: containerId,
      access_token: igToken,
    });
    const pubRes = await fetch(`https://graph.facebook.com/v21.0/${igUser}/media_publish`, {
      method: "POST",
      body: pubParams,
    });
    const pubData = await pubRes.json().catch(() => ({}));
    if (!pubRes.ok || !pubData.id) {
      return {
        ok: false,
        platform: "instagram",
        status: "Failed",
        error: `IG media_publish failed: ${JSON.stringify(pubData).slice(0, 220)}`,
      };
    }

    return {
      ok: true,
      platform: "instagram",
      status: "Published",
      media_id: pubData.id,
      url: `https://www.instagram.com/reel/${pubData.id}/`,
      error: "",
    };
  } catch (err) {
    return { ok: false, platform: "instagram", status: "Failed", error: String(err) };
  }
}

async function publishDirectYoutubeFromUrl(env, { videoUrl, title, description, tags, privacy = "unlisted", categoryId = "25", publishAt = "", niche = "" }) {
  const clientId = String(env.YT_CLIENT_ID || "").trim();
  const clientSecret = String(env.YT_CLIENT_SECRET || "").trim();
  const dbYt = await getChannelSecret(env, "youtube", niche);
  const tokRes = pickNicheEnv(env, "YT_REFRESH_TOKEN", niche);
  const refreshToken = (dbYt?.refresh_token || "").trim() || tokRes.value;
  if (!clientId || !clientSecret || !refreshToken) {
    const missing = [];
    if (!clientId) missing.push("YT_CLIENT_ID");
    if (!clientSecret) missing.push("YT_CLIENT_SECRET");
    if (!refreshToken) missing.push(tokRes.env_key);
    return {
      ok: false,
      platform: "youtube",
      status: "Token/Setup Needed",
      missing,
      error: `YouTube OAuth credentials missing (${missing.join(", ")}).`,
    };
  }
  if (!videoUrl || !videoUrl.startsWith("http")) {
    return {
      ok: false,
      platform: "youtube",
      status: "Failed",
      error: "Public video_url required to upload to YouTube.",
    };
  }

  try {
    const tokRes = await fetch("https://oauth2.googleapis.com/token", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        client_id: clientId,
        client_secret: clientSecret,
        refresh_token: refreshToken,
        grant_type: "refresh_token",
      }),
    });
    const tokData = await tokRes.json().catch(() => ({}));
    if (!tokRes.ok || !tokData.access_token) {
      return {
        ok: false,
        platform: "youtube",
        status: "Token/Setup Needed",
        error: `YouTube OAuth token refresh failed: ${JSON.stringify(tokData).slice(0, 220)}`,
      };
    }

    const vidFetch = await fetch(videoUrl);
    if (!vidFetch.ok) {
      return { ok: false, platform: "youtube", status: "Failed", error: `Failed to download Vault MP4 (HTTP ${vidFetch.status})` };
    }
    const mp4Buf = await vidFetch.arrayBuffer();

    const statusObj = {
      privacyStatus: publishAt ? "private" : (["public", "unlisted", "private"].includes(privacy) ? privacy : "unlisted"),
      selfDeclaredMadeForKids: false,
    };
    if (publishAt) statusObj.publishAt = publishAt;

    const meta = {
      snippet: {
        title: String(title || "Short").slice(0, 95),
        description: `${String(description || "")}\n\n#Shorts`.trim(),
        tags: Array.isArray(tags) ? tags.map((t) => String(t).replace(/^#/, "")).slice(0, 12) : ["Shorts"],
        categoryId: String(categoryId || "25"),
      },
      status: statusObj,
    };

    const initRes = await fetch(
      "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${tokData.access_token}`,
          "Content-Type": "application/json; charset=UTF-8",
          "X-Upload-Content-Length": String(mp4Buf.byteLength),
          "X-Upload-Content-Type": "video/mp4",
        },
        body: JSON.stringify(meta),
      }
    );
    const uploadUrl = initRes.headers.get("location");
    if (!initRes.ok || !uploadUrl) {
      const errTxt = await initRes.text().catch(() => "");
      return {
        ok: false,
        platform: "youtube",
        status: "Failed",
        error: `YouTube resumable init failed (HTTP ${initRes.status}): ${errTxt.slice(0, 220)}`,
      };
    }

    const upRes = await fetch(uploadUrl, {
      method: "PUT",
      headers: {
        "Content-Type": "video/mp4",
        "Content-Length": String(mp4Buf.byteLength),
      },
      body: mp4Buf,
    });
    const upData = await upRes.json().catch(() => ({}));
    if (!upRes.ok || !upData.id) {
      return {
        ok: false,
        platform: "youtube",
        status: "Failed",
        error: `YouTube video PUT failed (HTTP ${upRes.status}): ${JSON.stringify(upData).slice(0, 220)}`,
      };
    }

    return {
      ok: true,
      platform: "youtube",
      status: publishAt ? "Scheduled" : "Published",
      video_id: upData.id,
      url: `https://youtube.com/shorts/${upData.id}`,
      error: "",
    };
  } catch (err) {
    return { ok: false, platform: "youtube", status: "Failed", error: String(err) };
  }
}

export async function onRequestPost({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const body = await request.json().catch(() => ({}));
    const draftId = Number(body.draft_id || body.id || 0);
    const useCi = Boolean(body.use_ci);

    const [qLoaded, settingsLoaded, telLoaded, credsLoaded] = await Promise.all([
      loadPublishQueue(env),
      loadStudioSettings(env),
      loadLiveTelemetry(env),
      loadChannelCredentials(env),
    ]);
    const readiness = evalPlatformReadiness(env, telLoaded.telemetry, settingsLoaded.settings, credsLoaded.map);

    if (useCi) {
      const ghCfg = getGhConfig(env);
      if (!ghCfg.configured) {
        return jsonResp({ ok: false, error: "Missing GITHUB_PAT for CI publish dispatch" }, 500);
      }
      const disp = await ghFetch(
        env,
        `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/dispatches`,
        {
          method: "POST",
          body: {
            ref: "main",
            inputs: {
              action: "publish_due",
              niche: "tech_ai",
              topic: "",
              style: "auto",
              channel_id: "tech_ai",
              content_mode: "tech_ai",
              yt_privacy: "unlisted",
              job_id: "",
              custom_category: "",
              run_config_json: JSON.stringify({ trigger_source: "web_publish_due", draft_id: draftId }),
            },
          },
        }
      );
      return jsonResp({
        ok: disp.ok,
        mode: "ci_dispatch",
        error: disp.error,
        message: disp.ok
          ? "Dispatched publish_due to GitHub Actions runner!"
          : disp.error,
      }, disp.ok ? 200 : 502);
    }

    const draft = qLoaded.items.find((r) => Number(r.id) === draftId);
    if (!draft) {
      return jsonResp({ ok: false, error: `Draft #${draftId} not found in queue` }, 404);
    }
    const catReadiness = readiness.by_category?.[draft.niche] || readiness;
    if (draft.status === "pending_approval") {
      return jsonResp({
        ok: false,
        error: `Draft #${draftId} is pending approval. Approve it before publishing.`,
      }, 409);
    }

    const sp = parseJsonSafe(draft.script_plan_json, {});
    const pm = sp._publish_meta && typeof sp._publish_meta === "object" ? { ...sp._publish_meta } : {};
    const eff = resolveEffectiveSettings(settingsLoaded.settings, draft.niche);
    const plats = Array.isArray(body.platforms) && body.platforms.length
      ? body.platforms
      : Array.isArray(pm.platforms) && pm.platforms.length
        ? pm.platforms
        : eff.platforms;

    const videoUrl = String(body.video_url || pm.video_url || (String(draft.video_path || "").startsWith("http") ? draft.video_path : "")).trim();
    const title = String(sp.title || draft.topic || "Short");
    const hook = String(sp.hook_top || sp.hook || draft.topic || "");
    const ytTags = Array.isArray(pm.yt_hashtags) ? pm.yt_hashtags : eff.yt_hashtags;
    const igTags = Array.isArray(pm.ig_hashtags) ? pm.ig_hashtags : eff.ig_hashtags;

    const results = {};
    if (plats.includes("youtube")) {
      if (!catReadiness.youtube.cf_direct_configured && catReadiness.youtube.ci_runner_configured) {
        results.youtube = {
          ok: false,
          platform: "youtube",
          status: "CI Runner Only",
          error: "YouTube OAuth secrets are only in GitHub Secrets. Click 'Publish via CI Runner'.",
        };
      } else {
        results.youtube = await publishDirectYoutubeFromUrl(env, {
          videoUrl,
          title,
          description: `${hook}\n\n${ytTags.join(" ")}`.trim(),
          tags: ytTags,
          privacy: pm.yt_privacy || eff.yt_privacy,
          categoryId: eff.yt_category_id,
          niche: draft.niche,
        });
      }
      pm.yt_status = results.youtube.status;
      if (results.youtube.url) pm.yt_url = results.youtube.url;
      if (results.youtube.error) pm.yt_error = results.youtube.error;
    }

    if (plats.includes("instagram")) {
      if (!catReadiness.instagram.cf_direct_configured && catReadiness.instagram.ci_runner_configured) {
        results.instagram = {
          ok: false,
          platform: "instagram",
          status: "CI Runner Only",
          error: "Instagram tokens are only in GitHub Secrets. Click 'Publish via CI Runner'.",
        };
      } else {
        results.instagram = await publishDirectInstagram(
          env,
          videoUrl,
          `${title}\n\n${hook}\n\n${eff.ig_caption_preset || igTags.join(" ")}`.trim(),
          settingsLoaded.settings.platforms.instagram.share_to_feed !== false,
          draft.niche
        );
      }
      pm.ig_status = results.instagram.status;
      if (results.instagram.url) pm.ig_url = results.instagram.url;
      if (results.instagram.error) pm.ig_error = results.instagram.error;
    }

    pm.last_publish_attempt_ist = istNow().display;
    sp._publish_meta = pm;

    const vals = Object.values(results);
    const anyOk = vals.some((v) => v.ok);
    const anySetup = vals.some((v) => v.status === "Token/Setup Needed");
    const anyFail = vals.some((v) => v.status === "Failed");
    const nextStatus =
      anyOk && !anyFail
        ? "published"
        : anySetup && !anyFail
          ? "setup_needed"
          : anyFail
            ? "failed"
            : draft.status;

    await persistPublishQueueRow(env, { ...draft, status: nextStatus, script_plan: sp }, qLoaded.items);

    return jsonResp({
      ok: anyOk && !anyFail,
      draft_id: draftId,
      status: nextStatus,
      results,
      readiness,
    });
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
