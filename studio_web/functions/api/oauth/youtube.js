import {
  getYoutubeOAuthApp,
  jsonResp,
  loadStudioSettings,
  requirePin,
  saveStudioSettings,
  slugifyCategory,
  upsertChannelCredential,
} from "../../../_lib/backend.js";

function htmlBanner(title, msg, backUrl, ok = true) {
  const esc = (s) => String(s || "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  return new Response(
    `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">` +
      `<title>${esc(title)}</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#070a12;color:#f8fafc;font-family:-apple-system,BlinkMacSystemFont,Inter,sans-serif;padding:24px}` +
      `.card{max-width:460px;width:100%;background:rgba(15,23,42,.85);border:1px solid rgba(255,255,255,.14);border-radius:20px;padding:28px;text-align:center}` +
      `.btn{display:inline-block;margin-top:18px;padding:12px 22px;border-radius:12px;background:#3b82f6;color:#fff;text-decoration:none;font-weight:700}</style></head>` +
      `<body><div class="card"><h2>${ok ? "✅" : "⚠️"} ${esc(title)}</h2><p style="color:#cbd5e1;line-height:1.5">${esc(msg)}</p>` +
      `<a class="btn" href="${esc(backUrl)}">Back to Studio</a></div>` +
      (ok ? `<script>setTimeout(()=>{location.href=${JSON.stringify(backUrl)};},1200);</script>` : "") +
      `</body></html>`,
    { status: ok ? 200 : 400, headers: { "Content-Type": "text/html; charset=utf-8" } }
  );
}

// POST /api/oauth/youtube -> Authenticated start: builds Google OAuth consent URL
export async function onRequestPost({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  const url = new URL(request.url);
  const body = await request.json().catch(() => ({}));
  const rawNiche = String(body.niche || "universal").trim().toLowerCase();
  const niche = rawNiche === "universal" ? "universal" : slugifyCategory(rawNiche);
  const redirectUri = `${url.origin}/api/oauth/youtube`;

  const ytApp = await getYoutubeOAuthApp(env);
  const cid = ytApp.client_id;
  const csec = ytApp.client_secret;
  if (!cid || !csec) {
    return jsonResp({
      ok: false,
      setup_needed: true,
      redirect_uri: redirectUri,
      missing: [!cid ? "YT_CLIENT_ID" : null, !csec ? "YT_CLIENT_SECRET" : null].filter(Boolean),
      error: "Enter your Google OAuth Client ID & Client Secret right here in the Studio Connect popup (1-time setup).",
    }, 400);
  }

  const statePayload = btoa(JSON.stringify({ niche, ts: Date.now() })).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  const params = new URLSearchParams({
    client_id: cid,
    redirect_uri: redirectUri,
    response_type: "code",
    access_type: "offline",
    prompt: "consent select_account",
    include_granted_scopes: "true",
    scope: "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly",
    state: statePayload,
  });

  return jsonResp({
    ok: true,
    niche,
    redirect_uri: redirectUri,
    auth_url: `https://accounts.google.com/o/oauth2/v2/auth?${params.toString()}`,
  });
}

// GET /api/oauth/youtube -> Google OAuth callback
export async function onRequestGet({ request, env }) {
  const url = new URL(request.url);
  const backBase = `${url.origin}/?tab=channels`;
  const errParam = url.searchParams.get("error");
  if (errParam) {
    return htmlBanner("YouTube Connect Cancelled", `Google returned: ${errParam}`, backBase, false);
  }

  const code = String(url.searchParams.get("code") || "").trim();
  const stateRaw = String(url.searchParams.get("state") || "").trim();
  if (!code || !stateRaw) {
    return htmlBanner("Invalid OAuth Callback", "Missing authorization code or state.", backBase, false);
  }

  let niche = "universal";
  try {
    const b64 = stateRaw.replace(/-/g, "+").replace(/_/g, "/");
    const parsed = JSON.parse(atob(b64));
    if (parsed?.niche && parsed.niche !== "universal") niche = slugifyCategory(parsed.niche);
  } catch {}

  const ytApp = await getYoutubeOAuthApp(env);
  const cid = ytApp.client_id;
  const csec = ytApp.client_secret;
  const redirectUri = `${url.origin}/api/oauth/youtube`;
  if (!cid || !csec) {
    return htmlBanner("Server Config Missing", "YT_CLIENT_ID or YT_CLIENT_SECRET missing in Cloudflare Pages.", backBase, false);
  }

  try {
    const tokRes = await fetch("https://oauth2.googleapis.com/token", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        code,
        client_id: cid,
        client_secret: csec,
        redirect_uri: redirectUri,
        grant_type: "authorization_code",
      }),
    });
    const tokData = await tokRes.json().catch(() => ({}));
    if (!tokRes.ok || !tokData.access_token) {
      return htmlBanner("Google Token Exchange Failed", tokData.error_description || tokData.error || `HTTP ${tokRes.status}`, backBase, false);
    }
    if (!tokData.refresh_token) {
      return htmlBanner(
        "No Refresh Token Returned",
        "Google ne refresh_token nahi bheja. Apne Google Account -> Third-party access se app remove karke dobara Connect dabao.",
        backBase,
        false
      );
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
      refresh_token: tokData.refresh_token,
    });
    if (!saveRes.ok) {
      return htmlBanner(
        "Supabase Table Missing",
        saveRes.missingTable
          ? "Supabase SQL Editor mein 'channel_credentials' table create karo, phir dobara Connect dabao."
          : saveRes.error,
        backBase,
        false
      );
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

    return htmlBanner(
      "YouTube Channel Connected!",
      `"${chName}" (${chHandle}) successfully linked to ${niche}. Redirecting back to Studio...`,
      `${backBase}&connected=youtube&niche=${encodeURIComponent(niche)}`,
      true
    );
  } catch (err) {
    return htmlBanner("OAuth Error", String(err), backBase, false);
  }
}
