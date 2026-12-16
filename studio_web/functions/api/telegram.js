import {
  getSbConfig,
  istNow,
  jsonResp,
  requirePin,
  sbRest,
} from "../../_lib/backend.js";

function getTgConfig(env) {
  const token = String(env.TELEGRAM_BOT_TOKEN || "").trim();
  const chatId = String(env.TELEGRAM_CHAT_ID || "").trim();
  return { token, chatId, configured: Boolean(token && chatId) };
}

export async function onRequestGet({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;
  const cfg = getTgConfig(env);
  return jsonResp({
    ok: true,
    configured: cfg.configured,
    status: cfg.configured ? "Connected" : "Token/Setup Needed",
    missing: [
      !cfg.token ? "TELEGRAM_BOT_TOKEN" : null,
      !cfg.chatId ? "TELEGRAM_CHAT_ID" : null,
    ].filter(Boolean),
  });
}

export async function onRequestPost({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  const cfg = getTgConfig(env);
  if (!cfg.configured) {
    return jsonResp({
      ok: false,
      setup_needed: true,
      error: "Cloudflare Pages -> Settings -> Env Variables mein TELEGRAM_BOT_TOKEN aur TELEGRAM_CHAT_ID add karo (same as GitHub Secrets).",
    }, 400);
  }

  try {
    const body = await request.json().catch(() => ({}));
    const action = String(body.action || "send_video").trim().toLowerCase();
    const base = `https://api.telegram.org/bot${cfg.token}`;

    if (action === "send_video") {
      const videoUrl = String(body.video_url || "").trim();
      const title = String(body.title || body.topic || "Shorts Empire Video").trim();
      const niche = String(body.niche || "").trim();
      if (!videoUrl.startsWith("http")) {
        return jsonResp({ ok: false, error: "Valid public HTTPS video_url required." }, 400);
      }
      const caption = `🎬 [${(niche || "SHORT").toUpperCase()}] ${title}\n🕒 Saved to Telegram Storage • ${istNow().display}`.slice(0, 980);
      const vr = await fetch(`${base}/sendVideo`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          chat_id: cfg.chatId,
          video: videoUrl,
          caption,
          supports_streaming: true,
        }),
      });
      const vd = await vr.json().catch(() => ({}));
      if (vr.ok && vd.ok) {
        return jsonResp({ ok: true, mode: "video", message_id: vd.result?.message_id, message: "Video saved to Telegram Storage!" });
      }
      // Fallback: send clickable download card if file exceeds Telegram remote URL fetch limit
      const mr = await fetch(`${base}/sendMessage`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          chat_id: cfg.chatId,
          text: `${caption}\n\nMP4 Link: ${videoUrl}`,
        }),
      });
      const md = await mr.json().catch(() => ({}));
      if (mr.ok && md.ok) {
        return jsonResp({ ok: true, mode: "link_fallback", message_id: md.result?.message_id, message: "Video link sent to Telegram Storage!" });
      }
      return jsonResp({ ok: false, error: `Telegram error: ${vd.description || md.description || vr.status}` }, 502);
    }

    if (action === "send_brief") {
      const sbCfg = getSbConfig(env);
      const lines = [`📊 SHORTS EMPIRE BRIEF (${istNow().display})`, "────────────────────"];
      if (sbCfg.configured) {
        const pbRes = await sbRest(env, "niche_playbooks?select=niche,recommended_style,top_ideas_json&order=updated_at.desc&limit=7");
        if (pbRes.ok && Array.isArray(pbRes.data)) {
          for (const p of pbRes.data) {
            let ideas = [];
            try { ideas = typeof p.top_ideas_json === "string" ? JSON.parse(p.top_ideas_json) : (p.top_ideas_json || []); } catch {}
            const top = ideas[0]?.topic || "Run /scan for fresh ideas";
            lines.push(`• ${String(p.niche).toUpperCase()}: ${top}`);
          }
        }
      }
      const r = await fetch(`${base}/sendMessage`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ chat_id: cfg.chatId, text: lines.join("\n").slice(0, 3900) }),
      });
      const d = await r.json().catch(() => ({}));
      return jsonResp({ ok: Boolean(r.ok && d.ok), message: d.ok ? "Daily Brief sent to Telegram!" : (d.description || "Telegram send failed") }, d.ok ? 200 : 502);
    }

    return jsonResp({ ok: false, error: `Unknown telegram action: ${action}` }, 400);
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
