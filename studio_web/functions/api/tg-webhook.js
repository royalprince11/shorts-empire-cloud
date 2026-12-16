import {
  getGhConfig,
  getSbConfig,
  istNow,
  jsonResp,
  sbRest,
  sbStorageGetJson,
  sbStoragePutJson,
} from "../../_lib/backend.js";

const INPUT_MAP = {"action": "action", "niche": "niche", "topic": "topic", "style": "style", "cfg": "run_config_json", "cat": "custom_category"};
const INBOX_STATE_PATH = "_state/tg_inbox.json";
const CHAT_MEMORY_PATH = "_state/tg_chat_memory.json";
const BATCH_QUEUE_PATH = "_state/tg_batch_queue.json";
const VAULT_CFG_PATH = "_state/tg_vault_config.json";

function getTg(env) {
  return {
    token: String(env.TELEGRAM_BOT_TOKEN || "").trim(),
    chatId: String(env.TELEGRAM_CHAT_ID || "").trim(),
  };
}

function getGeminiKeys(env) {
  const raw = [
    env.GEMINI_API_KEY,
    env.GEMINI_API_KEYS,
    env.GEMINI_API_KEY_2,
    env.GEMINI_API_KEY_3,
  ].filter(Boolean).join(",");
  const seen = new Set();
  const out = [];
  for (const tok of raw.split(/[\s,;]+/)) {
    const k = tok.trim().replace(/^["']|["']$/g, "");
    if (k.length >= 16 && !seen.has(k)) {
      seen.add(k);
      out.push(k);
    }
  }
  return out;
}

function cleanPlainText(str) {
  return String(str || "")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/\*([^*\n]+)\*/g, "$1")
    .replace(/`([^`\n]+)`/g, "$1")
    .trim();
}

function bytesToBase64(bytes) {
  let bin = "";
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
  }
  return btoa(bin);
}

async function tgApi(token, method, payload) {
  if (!token) return { ok: false };
  const bodyObj = { ...(payload || {}) };
  if (method === "sendMessage" && typeof bodyObj.text === "string") {
    delete bodyObj.parse_mode;
    bodyObj.text = cleanPlainText(bodyObj.text);
  }
  const r = await fetch(`https://api.telegram.org/bot${token}/${method}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(bodyObj),
  });
  return r.json().catch(() => ({ ok: false }));
}

async function downloadTgFile(token, fileId, maxBytes = 16 * 1024 * 1024) {
  if (!token || !fileId) return null;
  const meta = await tgApi(token, "getFile", { file_id: fileId });
  const fp = meta?.result?.file_path;
  const fsize = Number(meta?.result?.file_size || 0);
  if (!fp || (fsize > 0 && fsize > maxBytes)) return null;
  const r = await fetch(`https://api.telegram.org/file/bot${token}/${fp}`);
  if (!r.ok) return null;
  const buf = new Uint8Array(await r.arrayBuffer());
  const ext = (fp.split(".").pop() || "bin").toLowerCase().replace(/[^a-z0-9]/g, "");
  return { bytes: buf, ext, filePath: fp, size: buf.byteLength };
}

async function uploadMediaToSupabase(env, bytes, mime, ext) {
  const cfg = getSbConfig(env);
  if (!cfg?.url || !cfg?.key || !bytes?.byteLength) return "";
  const cleanUrl = String(cfg.url).replace(/\/+$/, "");
  const name = `tg_${Date.now()}_${Math.random().toString(36).slice(2, 7)}.${ext || "bin"}`;
  const objPath = `_tg_inbox/${name}`;
  const r = await fetch(`${cleanUrl}/storage/v1/object/shorts-vault/${objPath}`, {
    method: "POST",
    headers: {
      apikey: cfg.key,
      Authorization: `Bearer ${cfg.key}`,
      "Content-Type": mime || "application/octet-stream",
      "x-upsert": "true",
    },
    body: bytes,
  });
  if (!r.ok) return "";
  return `${cleanUrl}/storage/v1/object/public/shorts-vault/${objPath}`;
}

async function loadRecentInbox(env) {
  try {
    const data = await sbStorageGetJson(env, INBOX_STATE_PATH);
    const items = Array.isArray(data?.items) ? data.items : [];
    const cutoff = Date.now() - 15 * 60 * 1000;
    return items.filter((x) => Number(x?.ts || 0) >= cutoff).slice(-6);
  } catch {
    return [];
  }
}

async function saveRecentInbox(env, items) {
  try {
    await sbStoragePutJson(env, INBOX_STATE_PATH, { items: (items || []).slice(-6), updated_at: Date.now() });
  } catch {}
}

async function loadChatMemory(env) {
  try {
    const data = await sbStorageGetJson(env, CHAT_MEMORY_PATH);
    return Array.isArray(data?.turns) ? data.turns.slice(-10) : [];
  } catch {
    return [];
  }
}

async function appendChatMemory(env, prevTurns, userMsg, botReply, actionTag = "") {
  try {
    const next = [
      ...(prevTurns || []),
      { role: "user", text: String(userMsg || "").slice(0, 320), ts: istNow().display },
      { role: "bot", text: String(botReply || "").slice(0, 360), action: actionTag, ts: istNow().display },
    ].slice(-12);
    await sbStoragePutJson(env, CHAT_MEMORY_PATH, { turns: next, updated_at: Date.now() });
  } catch {}
}

async function loadBatchQueue(env) {
  try {
    const data = await sbStorageGetJson(env, BATCH_QUEUE_PATH);
    return Array.isArray(data?.items) ? data.items.filter((x) => x && x.topic) : [];
  } catch {
    return [];
  }
}

async function saveBatchQueue(env, items) {
  try {
    await sbStoragePutJson(env, BATCH_QUEUE_PATH, { items: (items || []).slice(0, 20), updated_at: istNow().display });
  } catch {}
}

function getGhDetails(env) {
  const ghCfg = typeof getGhConfig === "function" ? getGhConfig(env) || {} : {};
  return {
    token: String(ghCfg.token || ghCfg.pat || env.GH_PAT || env.GITHUB_TOKEN || env.GH_TOKEN || "").trim(),
    repo: String(ghCfg.repo || env.GITHUB_REPO || "royalprince11/Social-Media-Automation").trim(),
    workflow: String(ghCfg.workflow || env.GITHUB_WORKFLOW || "daily_shorts_autopilot.yml").trim(),
  };
}

async function getLiveGithubRuns(env) {
  const { token, repo, workflow } = getGhDetails(env);
  if (!token) return { activeCount: 0, activeRuns: [], lastRun: null };
  try {
    const r = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/${workflow}/runs?per_page=8`, {
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "ShortsEmpire-V12",
      },
      signal: AbortSignal.timeout(5000),
    });
    if (!r.ok) return { activeCount: 0, activeRuns: [], lastRun: null };
    const d = await r.json().catch(() => ({}));
    const runs = Array.isArray(d.workflow_runs) ? d.workflow_runs : [];
    const activeRuns = runs
      .filter((x) => ["in_progress", "queued", "waiting"].includes(String(x.status || "")))
      .map((x) => ({
        id: x.id,
        status: x.status,
        event: x.event,
        created_at: x.created_at,
      }));
    const lastCompleted = runs.find((x) => x.status === "completed") || null;
    return {
      activeCount: activeRuns.length,
      activeRuns,
      lastRun: lastCompleted ? { conclusion: lastCompleted.conclusion, created_at: lastCompleted.created_at } : null,
    };
  } catch {
    return { activeCount: 0, activeRuns: [], lastRun: null };
  }
}

async function dispatchWorkflow(env, { action = "auto_render", niche = "tech_ai", topic = "", style = "auto", runConfig = {} }) {
  const { token, repo, workflow } = getGhDetails(env);
  if (!token) return { ok: false, error: "GITHUB_TOKEN / GH_PAT missing in Cloudflare env" };

  const inputs = {};
  if (INPUT_MAP.action) inputs[INPUT_MAP.action] = action;
  if (INPUT_MAP.niche) inputs[INPUT_MAP.niche] = niche;
  if (INPUT_MAP.topic) inputs[INPUT_MAP.topic] = topic;
  if (INPUT_MAP.style) inputs[INPUT_MAP.style] = style;
  if (INPUT_MAP.cat) inputs[INPUT_MAP.cat] = niche;
  if (INPUT_MAP.cfg) inputs[INPUT_MAP.cfg] = JSON.stringify(runConfig);

  const r = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/${workflow}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "application/vnd.github+json",
      "Content-Type": "application/json",
      "User-Agent": "ShortsEmpire-V12",
    },
    body: JSON.stringify({ ref: "main", inputs }),
  });
  if (r.ok) return { ok: true };
  const txt = await r.text().catch(() => "");
  return { ok: false, error: `GH ${r.status}: ${txt.slice(0, 140)}` };
}

function detectNicheHeuristic(text) {
  const t = String(text || "").toLowerCase();
  if (/\b(cricket|ipl|bcci|kohli|rohit|dhoni|samson|rahul|bumrah|icc|odi|t20|vaibhav|tahir|football|sports)\b/.test(t)) return "cricket_sports";
  if (/\b(ai|openai|gemini|claude|nvidia|rtx|gpu|chip|dram|semiconductor|memory|samsung|micron|hynix|cxmt|tsmc|intel|amd|steam|gta|gaming|iphone|apple|android|tech|software|camera|nikon|sony|cyber|apache|robot)\b/.test(t)) return "tech_ai";
  if (/\b(rbi|repo|emi|nifty|sensex|stock|ipo|rupee|gdp|inflation|tax|startup|billion|crore|finance|bank|economy|business|spicejet|market)\b/.test(t)) return "finance_business";
  if (/\b(isro|nasa|black hole|space|bacteria|science|quantum|dna|mars|planet|mystery|universe|ocean|physics|psychology|love|relationship|tardigrade|everest)\b/.test(t)) return "science_mystery";
  if (/\b(ancient|history|fort|asi|excavat|mughal|maurya|harappa|empire|king|temple|archaeolog|alexander|underwater city|century)\b/.test(t)) return "history_untold";
  if (/\b(defence|defense|army|drdo|china|pakistan|russia|usa|israel|geopolitics|border|missile|navy|air force|diplomacy|exports|modi|parliament|baluchistan)\b/.test(t)) return "india_geopolitics";
  return "breaking_news";
}

function computeFutureIstIso(minutesFromNow) {
  const mins = Math.max(1, Math.min(10080, Number(minutesFromNow || 0)));
  const target = new Date(Date.now() + mins * 60000);
  const istMs = target.getTime() + 5.5 * 3600000;
  const d = new Date(istMs);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}T${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:00+05:30`;
}

function safeParseJson(raw) {
  if (!raw) return null;
  const cleaned = String(raw).replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/i, "").trim();
  try {
    return JSON.parse(cleaned);
  } catch {
    const m = cleaned.match(/\{[\s\S]*\}/);
    if (m) {
      try { return JSON.parse(m[0]); } catch {}
    }
    return null;
  }
}

async function loadLiveContext(env) {
  const [sp, sv, pb, vo, liveRuns, batchQueue, chatTurns, inbox] = await Promise.all([
    sbRest(env, "scheduled_posts?select=id,niche,topic,status,scheduled_for_ist&order=id.desc&limit=5"),
    sbRest(env, "studio_videos?select=id,content_mode,topic,created_at&order=id.desc&limit=4"),
    sbRest(env, "niche_playbooks?select=*&limit=10"),
    sbRest(env, "viral_outliers?select=*&order=id.desc&limit=12"),
    getLiveGithubRuns(env),
    loadBatchQueue(env),
    loadChatMemory(env),
    loadRecentInbox(env),
  ]);

  const scheduled = sp.ok && Array.isArray(sp.data) ? sp.data : [];
  const vault = sv.ok && Array.isArray(sv.data) ? sv.data : [];
  const drafts = scheduled.length
    ? scheduled.map((d) => ({ ...d, from_vault: false }))
    : vault.map((v) => ({ id: v.id, niche: v.content_mode || detectNicheHeuristic(v.topic), topic: v.topic, status: "vault_synced", from_vault: true }));

  const trendingPool = [];
  if (pb.ok && Array.isArray(pb.data)) {
    for (const row of pb.data) {
      let ideas = row.top_ideas;
      if (typeof ideas === "string") {
        try { ideas = JSON.parse(ideas); } catch { ideas = []; }
      }
      if (Array.isArray(ideas)) {
        for (const it of ideas.slice(0, 2)) {
          if (it?.topic) {
            trendingPool.push({ niche: row.niche || "breaking_news", topic: String(it.topic), style: it.style || "auto", source: "daily_playbook" });
          }
        }
      }
    }
  }
  if (vo.ok && Array.isArray(vo.data)) {
    for (const v of vo.data.slice(0, 8)) {
      const t = String(v.title || v.topic || "").trim();
      if (t) {
        trendingPool.push({ niche: v.niche || detectNicheHeuristic(t), topic: t, style: "auto", source: "youtube_outlier" });
      }
    }
  }

  return { drafts, scheduled, vault, trendingPool: trendingPool.slice(0, 18), liveRuns, batchQueue, chatTurns, inbox };
}

async function callGeminiDirector(env, { userText, replyText, inlineParts, ctx }) {
  const keys = getGeminiKeys(env);
  if (!keys.length) return null;

  const draftsSummary = (ctx.drafts || []).slice(0, 4).map((d) =>
    `- Draft #${d.id} [${d.status}] (${d.niche}): ${String(d.topic || "").slice(0, 85)}`
  ).join("\n") || "(none)";

  const trendSummary = (ctx.trendingPool || []).slice(0, 14).map((t, i) =>
    `${i + 1}. [${t.niche} | ${t.source}] ${t.topic}`
  ).join("\n") || "(none)";

  const queueSummary = (ctx.batchQueue || []).map((q, i) =>
    `${i + 1}. (${q.niche}) ${q.topic}`
  ).join("\n") || "(empty)";

  const historySummary = (ctx.chatTurns || []).slice(-8).map((t) =>
    `${t.role === "user" ? "PRINCE" : "BOT"} (${t.ts || ""}): ${t.text}${t.action ? ` [ACTION=${t.action}]` : ""}`
  ).join("\n") || "(first turn)";

  const inboxSummary = (ctx.inbox || []).map((m, i) =>
    `- Media #${i + 1} [${m.type}]: ${m.summary || m.caption || "creator media"}`
  ).join("\n") || "(none)";

  const systemPrompt = `You are Shorts Empire's Human AI Studio Manager on Telegram for Prince (male creator).
LANGUAGE & PERSONA:
- Talk in natural, crisp, masculine Hinglish (ALWAYS "kar raha hoon", "bhej raha hoon", "dekh raha hoon" — NEVER feminine "rahi hoon"!).
- NEVER use Markdown asterisks (* or **) or backticks in reply_hinglish — use clean plain text + emojis only.
- NEVER lie or guess about running jobs! Report ONLY real facts from LIVE ENGINE STATE below.

CURRENT IST TIME: ${istNow().display}

LIVE ENGINE STATE (100% REAL-TIME TRUTH):
- GitHub Actions Renders Currently Running/Queued: ${ctx.liveRuns.activeCount}
- Pending Videos in Batch Queue: ${ctx.batchQueue.length}
${queueSummary !== "(empty)" ? "Queued Topics:\n" + queueSummary : ""}

RECENT CONVERSATION MEMORY:
${historySummary}

LIVE TRENDING TOPICS POOL (YouTube Outliers + 7-Niche Playbook):
${trendSummary}

RECENT DRAFTS:
${draftsSummary}

RECENTLY UPLOADED CREATOR MEDIA (last 15 min):
${inboxSummary}

REPLIED-TO MESSAGE (FULL):
${replyText ? replyText.slice(0, 2800) : "(none)"}

DECIDE THE EXACT ACTION AND RETURN STRICT JSON ONLY:
{
  "intent": "create_video | create_batch | revise_video | store_media_wait | status | scan | approve | cancel | clear_queue | chat",
  "reply_hinglish": "Honest, sharp 1-3 line plain-text Hinglish reply (NO asterisks, masculine tone).",
  "topic": "Single topic title (for create_video)",
  "brief": "Complete factual brief preserving every detail requested",
  "niche": "tech_ai | finance_business | cricket_sports | india_geopolitics | science_mystery | history_untold | breaking_news",
  "style": "auto | tech_glass | mystery_dark | aevy_doc | finance_pro | viral_fast",
  "batch_items": [
    {"topic": "Exact Individual Topic 1", "niche": "breaking_news", "style": "auto", "brief": ""}
  ],
  "approval_mode": "approval_required | auto_publish | draft_only",
  "publish_immediately": false,
  "schedule_in_minutes": 0,
  "use_attached_media": true,
  "media_summary": "1-line description of attached photo/video if any",
  "target_draft_id": 0,
  "revision_feedback": "Exact edit requested for revise_video"
}

CRITICAL RULES:
1. MULTI-VIDEO BATCH ("create_batch"):
   - If Prince replies to the Daily Viral Brain Report (or a list) saying "in sab topic pe video bnao", "top 3 banao", "sab par alag-alag video banao", or names 2+ distinct topics -> set intent="create_batch" and extract EACH distinct topic as its own object inside "batch_items" (up to 14 items, or the exact subset he asked for).
   - NEVER merge multiple report topics into one combined title!
2. "YOUTUBE TRENDING TOPIC" REQUESTS:
   - If Prince says "YouTube ke trending topic pe video banao" or "koi naya informative trending topic banao" -> DO NOT make a video about YouTube's algorithm! Pick an ACTUAL fresh, high-curiosity topic from LIVE TRENDING TOPICS POOL above that isn't already in RECENT DRAFTS.
3. HONEST STATUS & QUESTIONS:
   - If Prince asks "abhi kitne videos bana rahe ho?", "kya chal raha hai?", or "sab alag banenge na?" -> check LIVE ENGINE STATE and RECENT CONVERSATION MEMORY. If he is asking a question (not ordering a new render), use intent="status" or intent="chat" and answer with 100% honesty.
4. AUTO-PUBLISH & TIMING:
   - "bina approval ke post kar do" / "direct post" / "abhi post kar do" / "5 minute me post kar do" -> approval_mode="auto_publish", publish_immediately=true, schedule_in_minutes=0.
   - "1 ghante baad" -> approval_mode="auto_publish", publish_immediately=false, schedule_in_minutes=60.
   - Otherwise default approval_mode="approval_required".
5. MEDIA-ONLY UPLOAD: If user sends ONLY a photo/video with no text, set intent="store_media_wait".
6. CLEAR QUEUE: If user says "queue cancel karo" or "baaki videos rok do", set intent="clear_queue".`;

  const userParts = [{ text: userText ? `PRINCE MESSAGE:\n${userText}` : "PRINCE MESSAGE: (Media attached without text caption)" }];
  for (const p of (inlineParts || [])) userParts.push(p);

  const models = ["gemini-flash-lite-latest", "gemini-flash-latest", "gemini-2.5-flash"];
  let attempts = 0;
  for (const model of models) {
    for (const key of keys) {
      if (attempts >= 3) break;
      attempts++;
      try {
        const r = await fetch(
          `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${encodeURIComponent(key)}`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            signal: AbortSignal.timeout(6500),
            body: JSON.stringify({
              systemInstruction: { parts: [{ text: systemPrompt }] },
              contents: [{ role: "user", parts: userParts }],
              generationConfig: {
                temperature: 0.2,
                maxOutputTokens: 1400,
                responseMimeType: "application/json",
                ...(model.includes("2.5") || model.includes("3.") ? { thinkingConfig: { thinkingBudget: 0 } } : {}),
              },
            }),
          }
        );
        if (!r.ok) continue;
        const d = await r.json();
        const txt = (d?.candidates?.[0]?.content?.parts || []).map((x) => x.text || "").join("").trim();
        const parsed = safeParseJson(txt);
        if (parsed && parsed.intent) return parsed;
      } catch {}
    }
  }
  return null;
}

function extractReportTopicsFallback(reportText) {
  const items = [];
  let curNiche = "breaking_news";
  for (const rawLine of String(reportText || "").split(/\r?\n/)) {
    const ln = rawLine.trim();
    const nm = ln.match(/^\[([A-Z_]+)\]/);
    if (nm) {
      curNiche = nm[1].toLowerCase();
      continue;
    }
    const tm = ln.match(/^\d+\.\s*(?:\[\d+\/100\]\s*)?(.+)$/);
    if (tm && tm[1] && tm[1].length >= 12) {
      items.push({ topic: tm[1].trim(), niche: curNiche, style: "auto", brief: "" });
    }
  }
  return items.slice(0, 14);
}

function extractDraftId(text) {
  const m = String(text || "").match(/(?:draft\s*#|#)(\d{1,6})/i);
  return m ? Number(m[1]) : 0;
}

async function getDraftById(env, draftId, fallbackDrafts = []) {
  if (draftId > 0) {
    const res = await sbRest(env, `scheduled_posts?id=eq.${draftId}&limit=1`);
    if (res.ok && Array.isArray(res.data) && res.data[0]) return { ...res.data[0], from_vault: false };
  }
  if (fallbackDrafts.length) return fallbackDrafts[0];
  const latest = await sbRest(env, "scheduled_posts?order=id.desc&limit=1");
  if (latest.ok && Array.isArray(latest.data) && latest.data[0]) return { ...latest.data[0], from_vault: false };
  return null;
}

export async function onRequestGet({ env }) {
  const tg = getTg(env);
  return jsonResp({
    ok: true,
    route: "/api/tg-webhook",
    version: "v13.0_vault_enabled_brain",
    configured: Boolean(tg.token && tg.chatId),
    gemini_keys_loaded: getGeminiKeys(env).length,
    inputs_mapped: INPUT_MAP,
    time_ist: istNow().display,
  });
}

async function processTelegramUpdate(update, env) {
  const tg = getTg(env);
  if (!tg.token) return;
  const fallbackChatId = String(update?.message?.chat?.id || update?.callback_query?.message?.chat?.id || tg.chatId || "");

  try {
    // 0. TELEGRAM UNLIMITED VAULT CHANNEL AUTO-BIND & MANUAL ASSET INDEXING (channel_post)
    if (update.channel_post) {
      const cp = update.channel_post;
      const vChatId = String(cp.chat?.id || "");
      const vTitle = String(cp.chat?.title || "Media Vault").trim();
      const cpText = String(cp.text || cp.caption || "").trim();
      if (vChatId) {
        const prevCfg = (await sbStorageGetJson(env, VAULT_CFG_PATH).catch(() => null)) || {};
        const isFirstBind = String(prevCfg.vault_channel_id || "") !== vChatId;
        await sbStoragePutJson(env, VAULT_CFG_PATH, {
          vault_channel_id: vChatId,
          title: vTitle,
          bound_at: istNow().display,
        });
        if (isFirstBind || /hello|vault|connect|ready/i.test(cpText)) {
          await tgApi(tg.token, "sendMessage", {
            chat_id: vChatId,
            text: `✅ Shorts Empire Unlimited Media Vault CONNECTED!\nChannel: ${vTitle}\nID: ${vChatId}\nAb har ghante saare 7 niches ke real YouTube clips, photos aur verified facts yahin automatically archive honge!`,
          });
          if (tg.chatId && tg.chatId !== vChatId) {
            await tgApi(tg.token, "sendMessage", {
              chat_id: tg.chatId,
              text: `🗄️ Telegram Unlimited Vault Channel (${vTitle}) successfully connect ho gaya bhai! Ab har niche ke real creator clips & verified photos isi vault mein save aur reuse honge.`,
            });
          }
        }
        // If Prince manually drops a photo or video into the Vault Channel, auto-index it by niche!
        const hasV = Boolean(cp.video);
        const hasP = Array.isArray(cp.photo) && cp.photo.length > 0;
        if (hasV || hasP) {
          const fid = hasV ? String(cp.video.file_id || "") : String(cp.photo[cp.photo.length - 1].file_id || "");
          const nicheMatch = cpText.match(/#(breaking_news|cricket_sports|finance_business|tech_ai|india_geopolitics|science_mystery|history_untold)\b/i);
          const targetNiche = nicheMatch ? nicheMatch[1].toLowerCase() : detectNicheHeuristic(cpText);
          if (fid) {
            const idxPath = `_vault_index/${targetNiche}.json`;
            const idxData = (await sbStorageGetJson(env, idxPath).catch(() => null)) || { items: [] };
            const items = Array.isArray(idxData.items) ? idxData.items : [];
            if (!items.some((x) => x && x.file_id === fid)) {
              const tags = (cpText.toLowerCase().match(/[a-z0-9]{3,}/g) || []).slice(0, 10);
              items.push({
                file_id: fid,
                message_id: Number(cp.message_id || 0),
                niche: targetNiche,
                media_type: hasV ? "video" : "photo",
                topic: (cpText || "Creator Vault Media").slice(0, 120),
                tags,
                source: "CREATOR_VAULT",
                facts: cpText.slice(0, 240),
                quality_score: 95,
                added_at: istNow().display,
              });
              await sbStoragePutJson(env, idxPath, { niche: targetNiche, count: items.slice(-350).length, updated_at: istNow().display, items: items.slice(-350) });
            }
          }
        }
      }
      return;
    }

    // 1. INLINE BUTTONS
    if (update.callback_query) {
      const cq = update.callback_query;
      const chatId = String(cq.message?.chat?.id || cq.from?.id || "");
      if (tg.chatId && chatId !== tg.chatId) {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Unauthorized." });
        return;
      }
      const [cmd, idStr, extraArg] = String(cq.data || "").split(":");
      const draftId = Number(idStr || 0);
      const draft = await getDraftById(env, draftId);

      if (cmd === "approve") {
        if (draft && !draft.from_vault) {
          await sbRest(env, `scheduled_posts?id=eq.${draft.id}`, {
            method: "PATCH",
            body: { status: "approved", updated_at: new Date().toISOString() },
          });
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Approved #${draftId}!` });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: `✅ Draft #${draft?.id || draftId} APPROVED & LOCKED!\n📌 ${draft?.topic || "Latest Short"}\n🕒 Slot: ${draft?.scheduled_for_ist || "Next publish slot"}`,
        });
      } else if (cmd === "pubnow") {
        if (draft && !draft.from_vault) {
          await sbRest(env, `scheduled_posts?id=eq.${draft.id}`, {
            method: "PATCH",
            body: { status: "approved", updated_at: new Date().toISOString() },
          });
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Publishing #${draftId} now!` });
        const disp = await dispatchWorkflow(env, {
          action: "publish_due",
          niche: draft?.niche || "tech_ai",
          topic: draft?.topic || "",
          style: "auto",
          runConfig: { draft_id: draft?.id || draftId, publish_immediately: true, trigger_source: "telegram_pubnow" },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `🚀 Draft #${draft?.id || draftId} APPROVED & IMMEDIATE PUBLISH triggered!`
            : `❌ Publish dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "beatmenu") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Choose exact beat to fix" });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: `🎨 Draft #${draft?.id || draftId} — Kaunsa exact Beat fix karna hai?\n(Ya seedha reply likho: "Beat 3 mein photo hata kar radar sim lagao")`,
          reply_markup: {
            inline_keyboard: [
              [
                { text: "Beat 1 (Hook)", callback_data: `fixbeat:${draftId}:1` },
                { text: "Beat 2", callback_data: `fixbeat:${draftId}:2` },
                { text: "Beat 3", callback_data: `fixbeat:${draftId}:3` },
                { text: "Beat 4", callback_data: `fixbeat:${draftId}:4` },
              ],
              [
                { text: "Beat 5", callback_data: `fixbeat:${draftId}:5` },
                { text: "Beat 6", callback_data: `fixbeat:${draftId}:6` },
                { text: "Beat 7", callback_data: `fixbeat:${draftId}:7` },
                { text: "Beat 8", callback_data: `fixbeat:${draftId}:8` },
              ],
              [
                { text: "🔄 Replace ALL Weak Visuals (Fresh Media)", callback_data: `fixbeat:${draftId}:all` },
              ],
            ],
          },
        });
      } else if (cmd === "fixbeat") {
        const beatTag = String(extraArg || "all");
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Fixing Beat ${beatTag}...` });
        const fb = beatTag === "all"
          ? "CRITICAL REVISION: Replace EVERY weak, off-topic, or repetitive visual with 100% entity-accurate fresh photography or broadcast motion graphics (RadarCrossSection/TrueChart/WorldClock/CalendarBlocks/NationNodes). Keep narration strong."
          : `TARGETED BEAT REVISION: Keep all other beats intact. COMPLETELY REPLACE Beat ${beatTag}'s visual & archetype with a brand-new, 100% subject-accurate verified photo OR bespoke animated motion graphic (true_chart / radar_sim / world_clock / calendar_blocks / nation_nodes / editorial_highlight). Never reuse the old rejected visual for Beat ${beatTag}!`;
        const disp = await dispatchWorkflow(env, {
          action: "auto_render",
          niche: draft?.niche || "tech_ai",
          topic: draft?.topic || "",
          style: "auto",
          runConfig: {
            draft_id: draft?.from_vault ? 0 : (draft?.id || draftId),
            topic: draft?.topic || "",
            user_feedback: fb,
            force_duplicate: true,
            force_fresh_media: true,
            target_beat: beatTag,
            trigger_source: `telegram_fixbeat_${beatTag}`,
          },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `🎨 Targeted Fix LIVE for Draft #${draft?.id || draftId} → Beat ${beatTag.toUpperCase()}!\n📌 ${draft?.topic || "Latest"}\n⚡ Cloud script recall + fresh media forced — updated MP4 ~4-5 min mein aayega.`
            : `❌ Beat fix dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "upmotion") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Upgrading Motion Graphics!" });
        const disp = await dispatchWorkflow(env, {
          action: "auto_render",
          niche: draft?.niche || "tech_ai",
          topic: draft?.topic || "",
          style: "auto",
          runConfig: {
            draft_id: draft?.from_vault ? 0 : (draft?.id || draftId),
            topic: draft?.topic || "",
            user_feedback: "UPGRADE MOTION GRAPHICS: Convert at least 3 data/explanation beats into bespoke V17 animated motion scenes (radar_sim, true_chart with real chart_points, world_clock, calendar_blocks, nation_nodes, editorial_highlight). Zero flat text boxes!",
            force_duplicate: true,
            force_fresh_media: true,
            trigger_source: "telegram_upmotion",
          },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `📊 Motion Graphics Upgrade started for Draft #${draft?.id || draftId}!\n⏳ Bespoke V17 animated scenes render ho rahe hain (~4-5 min).`
            : `❌ Upgrade dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "rehook") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Rewriting Hook..." });
        const disp = await dispatchWorkflow(env, {
          action: "auto_render",
          niche: draft?.niche || "tech_ai",
          topic: draft?.topic || "",
          style: "auto",
          runConfig: {
            draft_id: draft?.from_vault ? 0 : (draft?.id || draftId),
            topic: draft?.topic || "",
            user_feedback: "REWRITE HOOK ONLY: Make Beat 1 opening 3 seconds 10x sharper with a shocking curiosity gap, bold verified hero visual, and instant tension. Keep the core facts intact.",
            force_duplicate: true,
            trigger_source: "telegram_rehook",
          },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `✍️ Viral Hook Rewrite started for Draft #${draft?.id || draftId}!\n⏳ Updated video ~4-5 min mein aayega.`
            : `❌ Rewrite dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "fastpace") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Switching to Fast Pace!" });
        const disp = await dispatchWorkflow(env, {
          action: "auto_render",
          niche: draft?.niche || "tech_ai",
          topic: draft?.topic || "",
          style: "auto",
          runConfig: {
            draft_id: draft?.from_vault ? 0 : (draft?.id || draftId),
            topic: draft?.topic || "",
            pace: "fast",
            user_feedback: "FASTER RETENTION PACE: Tighten every beat to punchy 7-beat rapid-fire pacing (~32-36 seconds total) with zero filler words and fast visual switches.",
            force_duplicate: true,
            trigger_source: "telegram_fastpace",
          },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `⚡ Fast-Pace Re-Render started for Draft #${draft?.id || draftId}!`
            : `❌ Fast-pace dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "autofix") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Auto-Fix started #${draftId}` });
        const disp = await dispatchWorkflow(env, {
          action: "auto_render",
          niche: draft?.niche || "tech_ai",
          topic: draft?.topic || "",
          style: "auto",
          runConfig: {
            draft_id: draft?.from_vault ? 0 : (draft?.id || draftId),
            topic: draft?.topic || "",
            user_feedback: "Auto-fix all weak or off-topic visuals with authentic real footage/photos and sharp pacing.",
            force_duplicate: true,
            trigger_source: "telegram_autofix",
          },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `🔧 Auto-Fix start kar diya Draft #${draft?.id || draftId} ke liye!\n📌 ${draft?.topic || "Auto"}\n⏳ ~4-5 min mein fixed HD Short yahin aayega.`
            : `❌ Auto-Fix dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "newidea") {
        if (draft && !draft.from_vault) {
          await sbRest(env, `scheduled_posts?id=eq.${draft.id}`, { method: "PATCH", body: { status: "cancelled" } });
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Picking fresh idea..." });
        const niche = draft?.niche || "tech_ai";
        const disp = await dispatchWorkflow(env, {
          action: "auto_render",
          niche,
          topic: "",
          style: "auto",
          runConfig: { trigger_source: "telegram_newidea" },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `💡 Purana Draft #${draftId} cancel karke '${niche}' par ek fresh viral Short start kar diya!`
            : `❌ Fresh idea dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "cancel") {
        if (draft && !draft.from_vault) {
          await sbRest(env, `scheduled_posts?id=eq.${draft.id}`, { method: "PATCH", body: { status: "cancelled" } });
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Cancelled #${draftId}.` });
        await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `🗑️ Draft #${draft?.id || draftId} cancel kar diya.` });
      }
      return;
    }

    // 2. HUMAN MULTIMODAL MESSAGE HANDLER
    const msg = update.message;
    if (!msg) return;
    const chatId = String(msg.chat?.id || "");
    if (tg.chatId && chatId !== tg.chatId) return;

    const userText = String(msg.text || msg.caption || "").trim();
    const replyText = String(msg.reply_to_message?.caption || msg.reply_to_message?.text || "").trim();
    const hasPhoto = Array.isArray(msg.photo) && msg.photo.length > 0;
    const hasImgDoc = Boolean(msg.document && String(msg.document.mime_type || "").startsWith("image/"));
    const hasVideo = Boolean(msg.video || (msg.document && String(msg.document.mime_type || "").startsWith("video/")));
    const hasVoice = Boolean(msg.voice || msg.audio);

    if (!userText && !hasPhoto && !hasImgDoc && !hasVideo && !hasVoice) return;

    tgApi(tg.token, "sendChatAction", { chat_id: chatId, action: "typing" }).catch(() => {});

    const low = userText.toLowerCase();
    if (!hasPhoto && !hasVideo && !hasVoice && (low === "/start" || low === "/help")) {
      const helpMsg = [
        "🤖 Shorts Empire V12.0 — Autonomous Studio Manager LIVE hai!",
        "",
        "Seedha insaan ki tarah Hinglish mein bolo — koi command syntax nahi:",
        "🔥 Trending Video: 'Koi naya trending topic pe video banao'",
        "📦 Multi-Video Batch: Daily Report par reply karke bolo 'Top 3 par alag-alag video banao' ya 'In sab pe video banao'",
        "📸 Photo / Screenshot / Video: Bhej kar bol do 'Ispe video bana kar bina approval ke post kar do'",
        "📊 Live Check: 'Abhi kitne video ban rahe hain?' ya 'Queue clear kar do'",
      ].join("\n");
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: helpMsg });
      return;
    }

    // Download & persist attached media
    const inlineParts = [];
    const newMediaItems = [];
    if (hasPhoto || hasImgDoc) {
      const fileId = hasPhoto ? msg.photo[msg.photo.length - 1].file_id : msg.document.file_id;
      const mime = hasImgDoc ? (msg.document.mime_type || "image/jpeg") : "image/jpeg";
      const dl = await downloadTgFile(tg.token, fileId, 8 * 1024 * 1024);
      if (dl) {
        const pubUrl = await uploadMediaToSupabase(env, dl.bytes, mime, dl.ext || "jpg");
        if (pubUrl) newMediaItems.push({ url: pubUrl, type: "image", caption: userText, ts: Date.now() });
        if (dl.size <= 4 * 1024 * 1024) inlineParts.push({ inlineData: { mimeType: mime, data: bytesToBase64(dl.bytes) } });
      }
    }
    if (hasVideo) {
      const vObj = msg.video || msg.document;
      const vMime = vObj.mime_type || "video/mp4";
      const dlVid = await downloadTgFile(tg.token, vObj.file_id, 18 * 1024 * 1024);
      if (dlVid) {
        const pubUrl = await uploadMediaToSupabase(env, dlVid.bytes, vMime, dlVid.ext || "mp4");
        if (pubUrl) newMediaItems.push({ url: pubUrl, type: "video", caption: userText, ts: Date.now() });
        if (dlVid.size <= 3.5 * 1024 * 1024) inlineParts.push({ inlineData: { mimeType: vMime, data: bytesToBase64(dlVid.bytes) } });
      }
      const thumbId = vObj.thumbnail?.file_id || vObj.thumb?.file_id;
      if (thumbId && !inlineParts.length) {
        const dlTh = await downloadTgFile(tg.token, thumbId, 2 * 1024 * 1024);
        if (dlTh) inlineParts.push({ inlineData: { mimeType: "image/jpeg", data: bytesToBase64(dlTh.bytes) } });
      }
    }
    if (hasVoice) {
      const aObj = msg.voice || msg.audio;
      const dlAud = await downloadTgFile(tg.token, aObj.file_id, 5 * 1024 * 1024);
      if (dlAud) inlineParts.push({ inlineData: { mimeType: aObj.mime_type || "audio/ogg", data: bytesToBase64(dlAud.bytes) } });
    }

    const ctx = await loadLiveContext(env);
    const combinedInbox = [...(ctx.inbox || []), ...newMediaItems].slice(-6);
    ctx.inbox = combinedInbox;

    let decision = await callGeminiDirector(env, { userText, replyText, inlineParts, ctx });

    // Smart deterministic fallback if Gemini rate-limits
    if (!decision) {
      if (!userText && newMediaItems.length) {
        decision = { intent: "store_media_wait", reply_hinglish: "📸 Media save kar liya bhai! Ab batao ispe video banana hai ya aur photo bhejoge?" };
      } else if (replyText.includes("DAILY VIRAL BRAIN REPORT") && /(sab|all|top\s*\d|alag)/i.test(userText)) {
        const repItems = extractReportTopicsFallback(replyText);
        decision = { intent: "create_batch", reply_hinglish: `🔥 Done bhai! Report ke ${repItems.length} alag-alag videos queue kar raha hoon.`, batch_items: repItems };
      } else if (/(status|kitne|chal raha|running|queue)/i.test(userText)) {
        decision = { intent: "status", reply_hinglish: "" };
      } else if (low.includes("scan")) {
        decision = { intent: "scan", reply_hinglish: "🛰️ 7 niches ka fresh Radar Scan start kar raha hoon!" };
      } else {
        const cleanTopic = userText.replace(/^\/\w+\s*/i, "").replace(/^<+|>+$/g, "").split(/\r?\n/)[0].slice(0, 110);
        const autoPub = /(?:bina\s+approval|direct\s+post|auto\s*publish|abhi\s+post|turant\s+post|5\s*min)/i.test(userText);
        decision = {
          intent: msg.reply_to_message ? "revise_video" : "create_video",
          reply_hinglish: "🎬 Samajh gaya bhai, start kar raha hoon!",
          topic: cleanTopic,
          brief: userText,
          niche: detectNicheHeuristic(userText),
          style: "auto",
          approval_mode: autoPub ? "auto_publish" : "approval_required",
          publish_immediately: autoPub,
          schedule_in_minutes: 0,
          use_attached_media: combinedInbox.length > 0,
          revision_feedback: userText,
          target_draft_id: extractDraftId(userText) || extractDraftId(replyText),
        };
      }
    }

    const intent = String(decision.intent || "chat").trim().toLowerCase();
    let finalReply = "";

    if (intent === "store_media_wait") {
      const taggedNew = newMediaItems.map((m) => ({ ...m, summary: decision.media_summary || m.caption || "" }));
      await saveRecentInbox(env, [...(ctx.inbox || []).slice(0, -newMediaItems.length), ...taggedNew]);
      finalReply = decision.reply_hinglish || "📸 Media save ho gaya bhai! Ab batao ispe video banana hai ya kuch aur add karna hai?";
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText || "[Media upload]", finalReply, "store_media_wait");
      return;
    }

    if (intent === "clear_queue") {
      const prevCount = ctx.batchQueue.length;
      await saveBatchQueue(env, []);
      finalReply = prevCount > 0
        ? `🧹 Batch Queue clear kar diya bhai (${prevCount} pending videos hata diye). Jo video abhi render ho raha hai sirf wahi complete hoga.`
        : "✅ Batch Queue pehle se khali hai bhai!";
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText, finalReply, "clear_queue");
      return;
    }

    if (intent === "status") {
      const lines = [
        `📊 Shorts Empire Live Status (${istNow().display})`,
        `🎬 Currently Rendering on GitHub: ${ctx.liveRuns.activeCount} video(s)`,
        `📦 Waiting in Batch Queue: ${ctx.batchQueue.length} video(s)`,
        `⏰ Daily Autopilot: 8:00 AM Scan | 10:00 AM, 4:00 PM & 8:30 PM Auto-Render`,
      ];
      if (ctx.batchQueue.length) {
        lines.push("", "Next in Batch Queue:");
        for (const [i, q] of ctx.batchQueue.slice(0, 5).entries()) {
          lines.push(`${i + 1}. (${q.niche}) ${String(q.topic || "").slice(0, 58)}`);
        }
        if (ctx.batchQueue.length > 5) lines.push(`... +${ctx.batchQueue.length - 5} more`);
      }
      if (ctx.scheduled.length) {
        lines.push("", "Latest Drafts:");
        for (const d of ctx.scheduled.slice(0, 4)) {
          lines.push(`• #${d.id} [${d.status}] (${d.niche}) ${String(d.topic || "").slice(0, 52)}`);
        }
      }
      if (ctx.vault.length) {
        lines.push("", "Latest Completed Vault Videos:");
        for (const v of ctx.vault.slice(0, 3)) {
          lines.push(`• (${v.content_mode || "short"}) ${String(v.topic || "").slice(0, 54)}`);
        }
      }
      finalReply = lines.join("\n");
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText, `Active=${ctx.liveRuns.activeCount}, Queued=${ctx.batchQueue.length}`, "status");
      return;
    }

    if (intent === "scan") {
      const disp = await dispatchWorkflow(env, { action: "daily_scan", niche: "all", topic: "", style: "auto", runConfig: { trigger_source: "telegram_scan" } });
      finalReply = disp.ok ? (decision.reply_hinglish || "🛰️ 7 niches ka fresh YouTube + News Radar Scan start kar diya bhai! ~2 min mein report aayegi.") : `❌ Scan failed: ${disp.error}`;
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText, finalReply, "scan");
      return;
    }

    if (intent === "approve" || intent === "cancel") {
      const dId = Number(decision.target_draft_id || 0) || extractDraftId(userText) || extractDraftId(replyText);
      const draft = await getDraftById(env, dId, ctx.drafts);
      if (draft && !draft.from_vault) {
        await sbRest(env, `scheduled_posts?id=eq.${draft.id}`, {
          method: "PATCH",
          body: { status: intent === "approve" ? "approved" : "cancelled", updated_at: new Date().toISOString() },
        });
      }
      finalReply = decision.reply_hinglish || (intent === "approve" ? `✅ Draft #${draft?.id || dId} approve kar diya bhai!` : `🗑️ Draft #${draft?.id || dId} cancel kar diya bhai.`);
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText, finalReply, intent);
      return;
    }

    // --- MULTI-VIDEO BATCH EXECUTION (Separate Video Per Topic, Auto-Chained Sequentially!) ---
    if (intent === "create_batch") {
      let items = Array.isArray(decision.batch_items) ? decision.batch_items.filter((x) => x && String(x.topic || "").trim().length >= 6) : [];
      if (!items.length && replyText.includes("DAILY VIRAL BRAIN REPORT")) {
        items = extractReportTopicsFallback(replyText);
      }
      if (!items.length) {
        finalReply = "⚠️ Batch ke liye clear topics nahi mile bhai. Daily Report par reply karke batao kaunse topics par video banana hai.";
        await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
        return;
      }

      const approvalMode = ["auto_publish", "approval_required", "draft_only"].includes(decision.approval_mode) ? decision.approval_mode : "approval_required";
      const pubNow = Boolean(decision.publish_immediately) && approvalMode === "auto_publish";

      const normItems = items.slice(0, 14).map((it) => {
        const tp = String(it.topic || "").replace(/^<+|>+$/g, "").trim().slice(0, 120);
        const ni = String(it.niche || detectNicheHeuristic(tp)).trim();
        const st = String(it.style || "auto").trim();
        const br = String(it.brief || "").trim().slice(0, 800);
        return {
          topic: tp,
          niche: ni,
          style: st,
          runConfig: {
            topic: tp,
            approval_mode: approvalMode,
            publish_immediately: pubNow,
            force_duplicate: true,
            trigger_source: "telegram_batch_queue",
            ...(br ? { user_feedback: `Cover these exact facts: ${br}` } : {}),
          },
        };
      });

      const mergedQueue = [...ctx.batchQueue];
      let startedNow = null;
      let dispatchErr = "";

      if (ctx.liveRuns.activeCount === 0 && normItems.length > 0) {
        const first = normItems.shift();
        const dRes = await dispatchWorkflow(env, {
          action: "auto_render",
          niche: first.niche,
          topic: first.topic,
          style: first.style,
          runConfig: first.runConfig,
        });
        if (dRes.ok) startedNow = first;
        else {
          dispatchErr = dRes.error || "dispatch failed";
          normItems.unshift(first);
        }
      }

      const finalQueue = [...mergedQueue, ...normItems].slice(0, 20);
      await saveBatchQueue(env, finalQueue);

      const previewList = [
        ...(startedNow ? [`▶️ [STARTED NOW] (${startedNow.niche}) ${startedNow.topic}`] : []),
        ...normItems.slice(0, 6).map((q, i) => `${i + (startedNow ? 2 : 1)}. [QUEUED] (${q.niche}) ${q.topic}`),
        ...(normItems.length > 6 ? [`... aur ${normItems.length - 6} aur videos queue mein hain`] : []),
      ].join("\n");

      finalReply = [
        decision.reply_hinglish || `🔥 Done bhai! Total ${(startedNow ? 1 : 0) + normItems.length} alag-alag videos ka sequential batch lock kar diya hai.`,
        "",
        previewList,
        "",
        startedNow
          ? "⚡ Jaise hi Video #1 complete hoga, agla video automatically start ho jayega (ek-ke-baad-ek, bina collision ke)!"
          : (dispatchErr ? `⚠️ Direct start error (${dispatchErr}), queue mein save kar diya hai.` : `⏳ Abhi ${ctx.liveRuns.activeCount} video already render ho raha hai — uske khatam hote hi ye queue apne aap start ho jayegi!`),
        `📦 Total Queue Size: ${finalQueue.length} | Rokne ke liye bolo: 'Queue clear kar do'`,
      ].join("\n");

      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText, `Batch started=${startedNow ? 1 : 0}, queued=${normItems.length}`, "create_batch");
      return;
    }

    // --- SINGLE NEW VIDEO ---
    if (intent === "create_video") {
      const topic = String(decision.topic || userText.split(/\r?\n/)[0] || "Trending Story").replace(/^<+|>+$/g, "").trim().slice(0, 120);
      const brief = String(decision.brief || userText || "").trim().slice(0, 1200);
      const niche = String(decision.niche || detectNicheHeuristic(`${topic} ${brief}`)).trim();
      const style = String(decision.style || "auto").trim();
      const approvalMode = ["auto_publish", "approval_required", "draft_only"].includes(decision.approval_mode) ? decision.approval_mode : "approval_required";
      const pubNow = Boolean(decision.publish_immediately) && approvalMode === "auto_publish";
      const schedMins = Number(decision.schedule_in_minutes || 0);
      const schedIst = (!pubNow && schedMins > 0) ? computeFutureIstIso(schedMins) : "";

      const attachedMedia = decision.use_attached_media !== false
        ? combinedInbox.map((m) => ({ url: m.url, type: m.type, caption: m.summary || m.caption || topic }))
        : [];

      const runCfg = {
        topic,
        approval_mode: approvalMode,
        publish_immediately: pubNow,
        force_duplicate: true,
        trigger_source: "telegram_human_director",
      };
      if (schedIst) runCfg.schedule_for_ist = schedIst;
      if (brief) runCfg.user_feedback = `Cover EVERY fact, entity, and exact angle requested by the creator: ${brief}`;
      if (attachedMedia.length) runCfg.user_media_urls = attachedMedia;

      const disp = await dispatchWorkflow(env, { action: "auto_render", niche, topic, style, runConfig: runCfg });
      if (disp.ok && attachedMedia.length) await saveRecentInbox(env, []);

      const modeBadge = approvalMode === "auto_publish"
        ? (pubNow ? "🚀 Auto-Publish (Bina approval turant post hoga)" : `⏰ Auto-Publish Scheduled (${schedMins} min baad)`)
        : (approvalMode === "draft_only" ? "📝 Draft Only" : "👀 Preview Approval Mode");

      finalReply = disp.ok
        ? `${decision.reply_hinglish || "🎬 Done bhai! Video production start kar diya hai."}\n\n📌 Topic: ${topic}\n🎯 Niche: ${niche} | Style: ${style}\n${modeBadge}${attachedMedia.length ? `\n🖼️ Creator Media Locked: ${attachedMedia.length} file(s)` : ""}`
        : `❌ Render dispatch failed: ${disp.error}`;

      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText, `Started single video: ${topic} (${niche})`, "create_video");
      return;
    }

    // --- REVISE EXISTING VIDEO ---
    if (intent === "revise_video") {
      const dId = Number(decision.target_draft_id || 0) || extractDraftId(userText) || extractDraftId(replyText);
      const draft = await getDraftById(env, dId, ctx.drafts);
      if (!draft) {
        finalReply = "⚠️ Koi pichla draft nahi mila bhai. Bas naya topic ya photo bhej kar bol do, naya HD Short bana dunga!";
        await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
        return;
      }
      const attachedMedia = newMediaItems.map((m) => ({ url: m.url, type: m.type, caption: decision.media_summary || userText }));
      const runCfg = {
        draft_id: draft.from_vault ? 0 : draft.id,
        topic: draft.topic || "",
        user_feedback: String(decision.revision_feedback || userText).slice(0, 900),
        force_duplicate: true,
        force_fresh_media: true,
        trigger_source: "telegram_human_revision",
      };
      if (attachedMedia.length) runCfg.user_media_urls = attachedMedia;
      if (["auto_publish", "approval_required", "draft_only"].includes(decision.approval_mode)) {
        runCfg.approval_mode = decision.approval_mode;
        runCfg.publish_immediately = Boolean(decision.publish_immediately);
      }

      const disp = await dispatchWorkflow(env, {
        action: "auto_render",
        niche: draft.niche || detectNicheHeuristic(draft.topic),
        topic: draft.topic || "",
        style: String(decision.style || "auto"),
        runConfig: runCfg,
      });

      finalReply = disp.ok
        ? `${decision.reply_hinglish || "🛠️ Revision start kar diya bhai!"}\n\n📌 Video: #${draft.id} — ${draft.topic}\n✍️ Change: ${runCfg.user_feedback.slice(0, 180)}${attachedMedia.length ? `\n🖼️ New Media Attached: ${attachedMedia.length}` : ""}`
        : `❌ Revision dispatch failed: ${disp.error}`;
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText, `Revised #${draft.id}: ${runCfg.user_feedback.slice(0, 120)}`, "revise_video");
      return;
    }

    // --- GENERAL CHAT ---
    finalReply = decision.reply_hinglish || "Bol bhai, kis topic par video banana hai?";
    await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
    await appendChatMemory(env, ctx.chatTurns, userText, finalReply, "chat");
  } catch (err) {
    console.error("[tg-webhook-v120]", err);
    if (fallbackChatId && (!tg.chatId || fallbackChatId === tg.chatId)) {
      await tgApi(tg.token, "sendMessage", {
        chat_id: fallbackChatId,
        text: `⚠️ Bot error: ${String(err?.message || err).slice(0, 160)}`,
      }).catch(() => {});
    }
  }
}

export async function onRequestPost({ request, env, waitUntil }) {
  const tg = getTg(env);
  if (!tg.token) return jsonResp({ ok: true, skipped: "no_token" });
  const update = await request.json().catch(() => ({}));
  if (typeof waitUntil === "function") {
    waitUntil(processTelegramUpdate(update, env));
    return jsonResp({ ok: true, ack: "instant_bg" });
  }
  await processTelegramUpdate(update, env);
  return jsonResp({ ok: true, ack: "sync" });
}
