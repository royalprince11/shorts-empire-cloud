import {
  BUILTIN_NICHES,
  deleteChannelCredential,
  evalPlatformReadiness,
  getYoutubeOAuthApp,
  jsonResp,
  loadChannelCredentials,
  loadLiveTelemetry,
  loadStudioSettings,
  requirePin,
  saveStudioSettings,
  slugifyCategory,
  upsertChannelCredential,
} from "../../_lib/backend.js";

export async function onRequestGet({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const url = new URL(request.url);
    const [settingsLoaded, telLoaded, credsLoaded, ytApp] = await Promise.all([
      loadStudioSettings(env),
      loadLiveTelemetry(env),
      loadChannelCredentials(env),
      getYoutubeOAuthApp(env),
    ]);
    const readiness = evalPlatformReadiness(env, telLoaded.telemetry, settingsLoaded.settings, credsLoaded.map);
    const ytOAuthAppReady = ytApp.configured;

    return jsonResp({
      ok: true,
      redirect_uri: `${url.origin}/api/oauth/youtube`,
      yt_oauth_app_ready: ytOAuthAppReady,
      yt_oauth_app_source: ytApp.source,
      yt_client_id_preview: ytApp.client_id ? (ytApp.client_id.slice(0, 14) + "..." + ytApp.client_id.slice(-18)) : "",
      credentials_table_missing: credsLoaded.table_missing,
      connected_rows: credsLoaded.map,
      readiness,
      categories: settingsLoaded.settings.categories,
      platforms: settingsLoaded.settings.platforms,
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
    const rawNiche = String(body.niche || "universal").trim().toLowerCase();
    const niche = rawNiche === "universal" ? "universal" : slugifyCategory(rawNiche);

    // 1. Live-Verify & Connect Instagram Business Account via Meta Graph API
    if (action === "connect_instagram") {
      const igUserId = String(body.ig_user_id || "").trim();
      const igToken = String(body.ig_access_token || "").trim();
      if (!igUserId || !igToken) {
        return jsonResp({ ok: false, error: "Instagram Business Account ID aur Access Token dono required hain." }, 400);
      }

      const verifyRes = await fetch(
        `https://graph.facebook.com/v21.0/${encodeURIComponent(igUserId)}?fields=id,username,name&access_token=${encodeURIComponent(igToken)}`
      );
      const verifyData = await verifyRes.json().catch(() => ({}));
      if (!verifyRes.ok || !verifyData.id) {
        const msg = verifyData?.error?.message || `Meta Graph HTTP ${verifyRes.status}`;
        return jsonResp({ ok: false, error: `Instagram verify failed: ${msg}` }, 400);
      }

      const handle = verifyData.username ? `@${verifyData.username}` : igUserId;
      const name = verifyData.name || handle;
      const saveRes = await upsertChannelCredential(env, {
        key: `instagram:${niche}`,
        platform: "instagram",
        niche,
        account_name: name,
        account_handle: handle,
        account_id: String(verifyData.id),
        access_token: igToken,
        refresh_token: "",
      });
      if (!saveRes.ok) {
        return jsonResp({
          ok: false,
          table_missing: saveRes.missingTable,
          error: saveRes.missingTable
            ? "Supabase mein 'channel_credentials' table create nahi hui hai — SQL Editor mein migration run karo."
            : `Supabase save failed: ${saveRes.error}`,
        }, 502);
      }

      const loaded = await loadStudioSettings(env);
      const next = structuredClone(loaded.settings);
      if (niche === "universal") {
        next.platforms.instagram.default_account_handle = handle;
      } else if (next.categories[niche]) {
        next.categories[niche].ig_account_handle = handle;
        next.categories[niche].ig_account_id = String(verifyData.id);
        next.categories[niche].ig_enabled = true;
      }
      await saveStudioSettings(env, next);

      return jsonResp({
        ok: true,
        platform: "instagram",
        niche,
        account: { id: String(verifyData.id), handle, name },
        message: `Instagram ${handle} verified & connected for ${niche}!`,
      });
    }

    // 1B. Save Google OAuth App (Client ID + Client Secret) directly from UI into Supabase RLS table!
    if (action === "save_youtube_app") {
      const clientId = String(body.client_id || "").trim();
      const clientSecret = String(body.client_secret || "").trim();
      if (!clientId || !clientSecret) {
        return jsonResp({ ok: false, error: "Google OAuth Client ID aur Client Secret dono fill karo." }, 400);
      }
      if (!clientId.includes(".apps.googleusercontent.com")) {
        return jsonResp({ ok: false, error: "Client ID valid nahi lag raha (end mein .apps.googleusercontent.com hona chahiye)." }, 400);
      }
      const saveRes = await upsertChannelCredential(env, {
        key: "youtube_app:global",
        platform: "youtube_app",
        niche: "global",
        account_name: "Google OAuth App",
        account_handle: clientId.slice(0, 28),
        account_id: clientId,
        access_token: clientSecret,
        refresh_token: "",
      });
      if (!saveRes.ok) {
        return jsonResp({
          ok: false,
          table_missing: saveRes.missingTable,
          error: saveRes.missingTable
            ? "Supabase mein 'channel_credentials' table missing hai."
            : `Save failed: ${saveRes.error}`,
        }, 502);
      }
      return jsonResp({ ok: true, message: "Google OAuth App saved securely inside Studio! Ab 1-Click Google Login ready hai." });
    }

    // 2. Live-Verify & Connect YouTube via Refresh Token (directly inside UI!)
    if (action === "connect_youtube_token") {
      const refreshToken = String(body.refresh_token || "").trim();
      let cid = String(body.client_id || "").trim();
      let csec = String(body.client_secret || "").trim();
      if (cid && csec) {
        await upsertChannelCredential(env, {
          key: "youtube_app:global",
          platform: "youtube_app",
          niche: "global",
          account_name: "Google OAuth App",
          account_handle: cid.slice(0, 28),
          account_id: cid,
          access_token: csec,
          refresh_token: "",
        });
      } else {
        const ytApp = await getYoutubeOAuthApp(env);
        cid = ytApp.client_id;
        csec = ytApp.client_secret;
      }
      if (!cid || !csec) {
        return jsonResp({ ok: false, error: "Google OAuth Client ID aur Client Secret upar fill karo." }, 400);
      }
      if (!refreshToken) {
        return jsonResp({ ok: false, error: "YouTube Refresh Token empty hai." }, 400);
      }

      const tokRes = await fetch("https://oauth2.googleapis.com/token", {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({
          client_id: cid,
          client_secret: csec,
          refresh_token: refreshToken,
          grant_type: "refresh_token",
        }),
      });
      const tokData = await tokRes.json().catch(() => ({}));
      if (!tokRes.ok || !tokData.access_token) {
        return jsonResp({ ok: false, error: `Google OAuth verify failed: ${tokData.error_description || tokData.error || tokRes.status}` }, 400);
      }

      const chRes = await fetch("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", {
        headers: { Authorization: `Bearer ${tokData.access_token}` },
      });
      const chData = await chRes.json().catch(() => ({}));
      const ch = chData?.items?.[0];
      const chId = ch?.id || "";
      const chName = ch?.snippet?.title || "YouTube Channel";
      const chHandle = ch?.snippet?.customUrl || chName;

      const saveRes = await upsertChannelCredential(env, {
        key: `youtube:${niche}`,
        platform: "youtube",
        niche,
        account_name: chName,
        account_handle: chHandle,
        account_id: chId,
        access_token: "",
        refresh_token: refreshToken,
      });
      if (!saveRes.ok) {
        return jsonResp({ ok: false, table_missing: saveRes.missingTable, error: saveRes.error }, 502);
      }

      const loaded = await loadStudioSettings(env);
      const next = structuredClone(loaded.settings);
      if (niche === "universal") {
        next.platforms.youtube.default_channel_label = chName;
        next.platforms.youtube.default_channel_handle = chHandle;
      } else if (next.categories[niche]) {
        next.categories[niche].yt_channel_label = chName;
        next.categories[niche].yt_channel_handle = chHandle;
        next.categories[niche].yt_channel_id = chId;
        next.categories[niche].yt_enabled = true;
      }
      await saveStudioSettings(env, next);

      return jsonResp({
        ok: true,
        platform: "youtube",
        niche,
        account: { id: chId, handle: chHandle, name: chName },
        message: `YouTube channel "${chName}" (${chHandle}) verified & connected!`,
      });
    }

    // 3. Disconnect Channel
    if (action === "disconnect") {
      const platform = String(body.platform || "").trim().toLowerCase();
      if (!["youtube", "instagram"].includes(platform)) {
        return jsonResp({ ok: false, error: "Invalid platform" }, 400);
      }
      await deleteChannelCredential(env, `${platform}:${niche}`);
      const loaded = await loadStudioSettings(env);
      const next = structuredClone(loaded.settings);
      if (niche === "universal") {
        if (platform === "youtube") next.platforms.youtube.default_channel_handle = "";
        else next.platforms.instagram.default_account_handle = "";
      } else if (next.categories[niche]) {
        if (platform === "youtube") {
          next.categories[niche].yt_channel_handle = "";
          next.categories[niche].yt_channel_id = "";
        } else {
          next.categories[niche].ig_account_handle = "";
          next.categories[niche].ig_account_id = "";
        }
      }
      await saveStudioSettings(env, next);
      return jsonResp({ ok: true, message: `Disconnected ${platform} for ${niche}.` });
    }

    return jsonResp({ ok: false, error: `Unknown action: ${action}` }, 400);
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
