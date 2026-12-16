export async function onRequestGet({ request, env }) {
  try {
    const url = new URL(request.url);
    const fileId = String(url.searchParams.get("file_id") || "").trim();
    const dl = url.searchParams.get("dl") === "1";
    const fname = String(url.searchParams.get("name") || "short.mp4").replace(/[^a-zA-Z0-9._-]/g, "_");
    const token = String(env.TELEGRAM_BOT_TOKEN || "").trim();

    if (!fileId) return new Response(JSON.stringify({ ok: false, error: "file_id required" }), { status: 400, headers: { "Content-Type": "application/json" } });
    if (!token) return new Response(JSON.stringify({ ok: false, error: "TELEGRAM_BOT_TOKEN missing" }), { status: 500, headers: { "Content-Type": "application/json" } });

    const metaRes = await fetch(`https://api.telegram.org/bot${token}/getFile?file_id=${encodeURIComponent(fileId)}`);
    const meta = await metaRes.json().catch(() => ({}));
    const filePath = meta?.result?.file_path;
    if (!metaRes.ok || !filePath) {
      return new Response(JSON.stringify({ ok: false, error: meta?.description || "Telegram getFile failed" }), { status: 404, headers: { "Content-Type": "application/json" } });
    }

    const mediaRes = await fetch(`https://api.telegram.org/file/bot${token}/${filePath}`);
    if (!mediaRes.ok) {
      return new Response(JSON.stringify({ ok: false, error: `Telegram file HTTP ${mediaRes.status}` }), { status: 502, headers: { "Content-Type": "application/json" } });
    }

    const headers = new Headers();
    headers.set("Content-Type", filePath.endsWith(".jpg") || filePath.endsWith(".jpeg") ? "image/jpeg" : "video/mp4");
    headers.set("Cache-Control", "public, max-age=3600");
    headers.set("Accept-Ranges", "bytes");
    if (dl) headers.set("Content-Disposition", `attachment; filename="${fname}"`);
    return new Response(mediaRes.body, { status: 200, headers });
  } catch (err) {
    return new Response(JSON.stringify({ ok: false, error: String(err?.message || err) }), { status: 500, headers: { "Content-Type": "application/json" } });
  }
}
