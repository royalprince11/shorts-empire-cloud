export default {
  async scheduled(event, env, ctx) {
    const token = String(env.GH_PAT || "").trim();
    const repo = String(env.GITHUB_REPO || "royalprince11/Social-Media-Automation").trim();
    if (!token) {
      console.error("Missing GH_PAT secret in Cloudflare Worker!");
      return;
    }
    const resp = await fetch(
      `https://api.github.com/repos/${repo}/actions/workflows/hourly_intel_scout.yml/dispatches`,
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "application/vnd.github+json",
          "User-Agent": "ShortsEmpire-HourlyCron",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ ref: "main" }),
      }
    );
    console.log("Hourly Scout Trigger HTTP:", resp.status, "at", new Date().toISOString());
  },
  async fetch(request, env) {
    return new Response(JSON.stringify({ ok: true, service: "shorts-empire-hourly-cron", schedule: "0 * * * *" }), {
      headers: { "Content-Type": "application/json" },
    });
  },
};
