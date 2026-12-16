import {
  DEFAULT_CATEGORIES,
  getSbConfig,
  jsonResp,
  loadBrainSnapshot,
  loadStudioSettings,
  requirePin,
  sbRest,
  slugifyCategory,
} from "../../_lib/backend.js";

function decodeXml(str) {
  return String(str || "")
    .replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, "$1")
    .replace(/&amp;/g, "&")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/<[^>]+>/g, "")
    .trim();
}

export async function onRequestGet({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const url = new URL(request.url);
    const rawMode = (url.searchParams.get("niche") || url.searchParams.get("mode") || "tech_ai").trim();
    const niche = slugifyCategory(rawMode);

    const { settings } = await loadStudioSettings(env);
    const catCfg = settings.categories[niche] || DEFAULT_CATEGORIES[niche] || DEFAULT_CATEGORIES.tech_ai;
    const rawKw = catCfg.keywords;
    const kwList = Array.isArray(rawKw)
      ? rawKw.map((x) => String(x).trim()).filter(Boolean)
      : String(rawKw || catCfg.label || niche.replace(/_/g, " "))
          .split(",")
          .map((x) => x.trim())
          .filter(Boolean);
    const searchQuery = kwList.slice(0, 5).join(" OR ");

    const sbCfg = getSbConfig(env);
    let playbook = null;
    let outliers = [];
    let watchlist = [];
    let producedTopics = [];
    let playbookError = "";
    let brainSnapshot = null;

    if (sbCfg.configured) {
      const [pbRes, outRes, wlRes, prodRes, snap] = await Promise.all([
        sbRest(env, `niche_playbooks?select=*&niche=eq.${encodeURIComponent(niche)}&limit=1`),
        sbRest(env, `viral_outliers?select=*&niche=eq.${encodeURIComponent(niche)}&order=outlier_score.desc&limit=20`),
        sbRest(env, `watchlist_channels?select=*&niche=eq.${encodeURIComponent(niche)}&order=median_views.desc,handle`),
        sbRest(env, `produced_videos?select=topic,niche,created_at&order=id.desc&limit=60`),
        loadBrainSnapshot(env),
      ]);
      brainSnapshot = snap;
      if (pbRes.ok && Array.isArray(pbRes.data) && pbRes.data[0]) {
        const row = pbRes.data[0];
        const parseJson = (v, fb) => {
          if (typeof v !== "string") return v ?? fb;
          try { return JSON.parse(v); } catch { return fb; }
        };
        playbook = {
          niche: row.niche,
          recommended_style: row.recommended_style,
          winning_hooks: parseJson(row.winning_hooks_json, []),
          viral_angles: parseJson(row.viral_angles_json, []),
          avoid_patterns: parseJson(row.avoid_patterns_json, []),
          top_ideas: parseJson(row.top_ideas_json, []),
          updated_at: row.updated_at,
        };
      } else if (!pbRes.ok) {
        playbookError = pbRes.error;
      }
      if (outRes.ok && Array.isArray(outRes.data)) outliers = outRes.data;
      if (!outliers.length) {
        const allOut = await sbRest(env, "viral_outliers?select=*&order=outlier_score.desc&limit=15");
        if (allOut.ok && Array.isArray(allOut.data)) outliers = allOut.data;
      }
      if (wlRes.ok && Array.isArray(wlRes.data)) watchlist = wlRes.data;
      if (prodRes.ok && Array.isArray(prodRes.data)) producedTopics = prodRes.data.map((r) => String(r.topic || "").trim()).filter(Boolean);
    }

    const items = [];
    if (niche === "tech_ai") {
      try {
        const idsRes = await fetch("https://hacker-news.firebaseio.com/v0/topstories.json");
        if (idsRes.ok) {
          const ids = (await idsRes.json()).slice(0, 18);
          const stories = await Promise.all(
            ids.map((id) =>
              fetch(`https://hacker-news.firebaseio.com/v0/item/${id}.json`)
                .then((r) => r.json())
                .catch(() => null)
            )
          );
          const aiRe = /\b(ai|llm|gpt|claude|gemini|nvidia|agent|model|open[- ]source|robot|chip|gpu|openai|anthropic)\b/i;
          for (const s of stories) {
            if (s && s.title && (s.score || 0) >= 60 && aiRe.test(s.title)) {
              items.push({
                title: s.title.trim(),
                source: `HackerNews (${s.score} pts)`,
                url: s.url || `https://news.ycombinator.com/item?id=${s.id}`,
                already_made: producedTopics.some((t) => t.toLowerCase() === s.title.trim().toLowerCase()),
              });
            }
            if (items.length >= 6) break;
          }
        }
      } catch {}
    }

    try {
      const rssUrl = `https://news.google.com/rss/search?q=${encodeURIComponent(searchQuery)}&hl=en-IN&gl=IN&ceid=IN:en`;
      const rssRes = await fetch(rssUrl, { headers: { "User-Agent": "Mozilla/5.0" } });
      if (rssRes.ok) {
        const xml = await rssRes.text();
        const matches = [...xml.matchAll(/<item>([\s\S]*?)<\/item>/g)].slice(0, 12);
        for (const m of matches) {
          const block = m[1];
          const t = decodeXml((block.match(/<title>([\s\S]*?)<\/title>/) || [])[1] || "");
          const src = decodeXml((block.match(/<source[^>]*>([\s\S]*?)<\/source>/) || [])[1] || "Google News");
          const link = decodeXml((block.match(/<link>([\s\S]*?)<\/link>/) || [])[1] || "");
          const cleanTitle = t.replace(/\s+-\s+[^-]+$/, "").trim();
          if (cleanTitle.length >= 20) {
            items.push({
              title: cleanTitle,
              source: src,
              url: link,
              already_made: producedTopics.some((pt) => pt.toLowerCase() === cleanTitle.toLowerCase()),
            });
          }
        }
      }
    } catch {}

    return jsonResp({
      ok: true,
      mode: niche,
      niche,
      category_label: catCfg.label || niche,
      search_query: searchQuery,
      items: items.slice(0, 14),
      playbook,
      playbook_error: playbookError,
      outliers,
      watchlist_channels: watchlist,
      produced_count: producedTopics.length,
      storage_proof: {
        sqlite_db: "brain_data/brain_memory.db",
        supabase_tables: ["watchlist_channels", "viral_outliers", "niche_playbooks", "produced_videos", "scheduled_posts"],
        channels_watched: watchlist.length,
        outliers_tracked: outliers.length,
        playbook_updated_at: playbook?.updated_at || "",
        last_snapshot_at: brainSnapshot?.updated_at || "",
        before_after: brainSnapshot?.before_after || null,
      },
    });
  } catch (err) {
    return jsonResp({ ok: false, error: String(err), items: [] }, 500);
  }
}

export async function onRequestPost({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const body = await request.json().catch(() => ({}));
    const action = String(body.action || "add_creator").trim().toLowerCase();
    if (action === "add_creator") {
      const niche = slugifyCategory(body.niche || "tech_ai");
      let handle = String(body.handle || "").trim().replace(/^https?:\/\/(www\.)?youtube\.com\//i, "").split(/[/?#]/)[0];
      if (!handle) return jsonResp({ ok: false, error: "YouTuber @handle enter karo (e.g. @ThinkSchool)" }, 400);
      if (!handle.startsWith("@")) handle = "@" + handle;
      const displayName = String(body.display_name || handle.replace(/^@/, "")).trim();
      const res = await sbRest(env, "watchlist_channels?on_conflict=handle", {
        method: "POST",
        prefer: "resolution=merge-duplicates,return=minimal",
        body: {
          handle,
          channel_id: "",
          niche,
          display_name: displayName,
          median_views: 0,
          last_scanned_at: "",
        },
      });
      if (!res.ok) return jsonResp({ ok: false, error: res.error || "Supabase save failed" }, 502);
      return jsonResp({ ok: true, handle, niche, message: `Added ${handle} to ${niche} spy watchlist! Next scan will learn from them.` });
    }
    return jsonResp({ ok: false, error: `Unknown trends action: ${action}` }, 400);
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
