/*
 * Empire Studio UI (v=12)
 * Linear / Vercel / Apple Pro Workspace — Synced Channels, Non-Blocking Trends, Queue, Schedule & Settings
 */

const $ = (id) => document.getElementById(id);

let channels = [];
let activeChannelId = "channel_01";
let activeTrendCategory = "all";
let activeTrendSubcategory = "all";
let hourlyTrendsCache = null;
let queueSnapshot = null;
let scheduleSnapshot = null;
let allLibraryTasks = [];
let studioPreferences = null;
let activeWorkspaceChannelId = null;
let activeWorkspaceData = null;
let activeChannelVideoGroup = "ready";
let queuePollTimer = null;
let lastActiveQueueTaskId = null;
let pendingModalScheduleMeta = { category: "", subcategory: "" };

let TREND_CATEGORIES = [
  { id: "all", label: "All Trends", subcategories: [] },
  {
    id: "cricket",
    label: "Cricket Knowledge",
    subcategories: [
      { id: "all", label: "All Cricket" },
      { id: "ipl", label: "IPL" },
      { id: "international", label: "International Cricket" },
      { id: "bcci", label: "BCCI" },
      { id: "icc", label: "ICC Tournaments" },
      { id: "tactics", label: "Match Tactics & Records" },
    ],
  },
  {
    id: "geopolitics",
    label: "Defence & Geopolitics",
    subcategories: [
      { id: "all", label: "All Geopolitics" },
      { id: "indian_defence", label: "Indian Defence" },
      { id: "global_conflicts", label: "Global Conflicts" },
      { id: "corridors", label: "Strategic Corridors" },
      { id: "weapons_tech", label: "Weapons & Tech" },
    ],
  },
  {
    id: "dark_psychology",
    label: "Dark Psychology",
    subcategories: [
      { id: "all", label: "All Psychology" },
      { id: "manipulation_bias", label: "Manipulation & Bias" },
      { id: "social_experiments", label: "Social Experiments" },
      { id: "human_behaviour", label: "Human Behaviour" },
      { id: "mind_hacks", label: "Mind Hacks" },
    ],
  },
  {
    id: "finance",
    label: "Finance & Business",
    subcategories: [
      { id: "all", label: "All Finance" },
      { id: "stock_market_ipos", label: "Stock Market & IPOs" },
      { id: "corporate_cases", label: "Corporate Case Studies" },
      { id: "scams_frauds", label: "Scams & Frauds" },
      { id: "personal_wealth", label: "Personal Wealth" },
    ],
  },
  {
    id: "tech_ai",
    label: "Tech & AI",
    subcategories: [
      { id: "all", label: "All Tech" },
      { id: "ai_breakthroughs", label: "AI Breakthroughs" },
      { id: "big_tech_wars", label: "Big Tech Wars" },
      { id: "gadgets_chips", label: "Gadgets & Chips" },
      { id: "future_tech", label: "Future Tech" },
    ],
  },
  {
    id: "history_mystery",
    label: "History & Mystery",
    subcategories: [
      { id: "all", label: "All History" },
      { id: "unsolved_mysteries", label: "Unsolved Mysteries" },
      { id: "ancient_india", label: "Ancient India" },
      { id: "cold_war_spies", label: "Cold War & Spies" },
      { id: "hidden_facts", label: "Hidden Facts" },
    ],
  },
  {
    id: "india_affairs",
    label: "India & Current Affairs",
    subcategories: [
      { id: "all", label: "All India" },
      { id: "policy_economy", label: "Policy & Economy" },
      { id: "infra_railways", label: "Infra & Railways" },
      { id: "viral_news", label: "Viral News" },
      { id: "exams_careers", label: "Exams & Careers" },
    ],
  },
];

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function getCategoryLabel(catId) {
  return TREND_CATEGORIES.find((c) => c.id === catId)?.label || catId || "General";
}

function getSubcategoryLabel(catId, subId) {
  const cat = TREND_CATEGORIES.find((c) => c.id === catId);
  return cat?.subcategories?.find((s) => s.id === subId)?.label || subId || "All";
}

function getDefaultIstLocalDatetime(hoursAhead = 1) {
  const target = new Date(Date.now() + hoursAhead * 3600 * 1000 + 5.5 * 3600 * 1000);
  return [
    target.getUTCFullYear(),
    String(target.getUTCMonth() + 1).padStart(2, "0"),
    String(target.getUTCDate()).padStart(2, "0"),
  ].join("-") + `T${String(target.getUTCHours()).padStart(2, "0")}:00`;
}

async function apiJson(url, options = {}) {
  const res = await fetch(url, options);
  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { detail: text || `HTTP ${res.status}` };
  }
  if (!res.ok) {
    throw new Error(data?.detail || data?.message || `HTTP ${res.status} on ${url}`);
  }
  return data;
}

function showToast(message, variant = "success", actionLabel = "", onAction = null) {
  const stack = $("studioToastContainer");
  if (!stack) return;
  const toast = document.createElement("div");
  const cls = variant === "error"
    ? "border-rose-500/35 bg-[#191114] text-rose-200"
    : "border-white/[0.12] bg-[#141418] text-zinc-100";
  toast.className = `pointer-events-auto flex items-center justify-between gap-3 px-4 py-3 rounded-xl border shadow-2xl text-xs ${cls}`;
  toast.innerHTML = `
    <span class="font-medium">${escapeHtml(message)}</span>
    ${actionLabel ? `<button type="button" class="toast-act px-2.5 py-1 rounded-md bg-zinc-100 text-zinc-950 font-semibold text-[11px] whitespace-nowrap">${escapeHtml(actionLabel)}</button>` : ""}
  `;
  if (actionLabel && onAction) {
    toast.querySelector(".toast-act").onclick = () => {
      onAction();
      toast.remove();
    };
  }
  stack.appendChild(toast);
  setTimeout(() => toast.remove(), 4200);
}

// ============================================================================
// INIT & RESPONSIVE NAVIGATION
// ============================================================================
document.addEventListener("DOMContentLoaded", () => {
  initNavigation();
  initEventListeners();
  if ($("createScheduleDatetime")) {
    $("createScheduleDatetime").value = getDefaultIstLocalDatetime(1);
  }
  renderCategoryBars();

  // Independent non-blocking initial fetches so slow probes never stall Trends or Studio
  loadChannels();
  loadStudioPreferences();
  loadHourlyTrends(activeTrendCategory, activeTrendSubcategory, false);
  refreshQueueAndSchedule();
  refreshKaggleWorkerStatus();

  setInterval(() => loadHourlyTrends(activeTrendCategory, activeTrendSubcategory, false), 60000);
  if (window.lucide) window.lucide.createIcons();
});

function openMobileDrawer(open) {
  const sidebar = $("studioSidebar");
  const backdrop = $("mobileDrawerBackdrop");
  if (!sidebar || !backdrop) return;
  if (open) {
    sidebar.classList.remove("-translate-x-full");
    backdrop.classList.remove("hidden");
  } else {
    sidebar.classList.add("-translate-x-full");
    backdrop.classList.add("hidden");
  }
}

function switchTab(targetViewId) {
  if (!targetViewId) return;
  openMobileDrawer(false);

  document.querySelectorAll(".nav-item").forEach((b) => {
    const match = b.getAttribute("data-target") === targetViewId;
    b.classList.toggle("active", match);
    b.classList.toggle("bg-white/[0.08]", match);
    b.classList.toggle("text-zinc-100", match);
    b.classList.toggle("border-white/[0.08]", match);
    b.classList.toggle("text-zinc-400", !match);
    b.classList.toggle("border-transparent", !match);
  });

  document.querySelectorAll(".mobile-nav-item").forEach((b) => {
    const match = b.getAttribute("data-target") === targetViewId;
    b.classList.toggle("text-zinc-100", match);
    b.classList.toggle("bg-white/[0.06]", match);
    b.classList.toggle("text-zinc-500", !match);
  });

  document.querySelectorAll(".view-panel").forEach((p) => p.classList.add("hidden"));
  $(targetViewId)?.classList.remove("hidden");

  const activeNav = document.querySelector(`.nav-item[data-target="${targetViewId}"]`);
  if ($("currentViewTitle")) {
    $("currentViewTitle").innerText = activeNav?.querySelector(".nav-label")?.innerText || "Studio";
  }

  if (targetViewId === "view-schedule-queue") refreshQueueAndSchedule();
  else if (targetViewId === "view-library") loadVideoLibrary();
  else if (targetViewId === "view-channels") {
    if (activeWorkspaceChannelId) openChannelWorkspace(activeWorkspaceChannelId);
    else renderChannelsTab();
  } else if (targetViewId === "view-settings") {
    loadSettings();
  } else if (targetViewId === "view-engine-health") {
    loadEngineHealthStatus();
  } else if (targetViewId === "view-publish-analytics") {
    loadPublishAndAnalyticsTab();
  }
  if (window.lucide) window.lucide.createIcons();
}

function initNavigation() {
  document.querySelectorAll(".nav-item, .mobile-nav-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.getAttribute("data-target");
      if (target === "view-channels" && btn.classList.contains("nav-item")) {
        activeWorkspaceChannelId = null;
      }
      switchTab(target);
    });
  });

  if ($("btnMobileMenu")) $("btnMobileMenu").onclick = () => openMobileDrawer(true);
  if ($("btnCloseMobileMenu")) $("btnCloseMobileMenu").onclick = () => openMobileDrawer(false);
  if ($("mobileDrawerBackdrop")) $("mobileDrawerBackdrop").onclick = () => openMobileDrawer(false);
}

function initEventListeners() {
  const topicInput = $("createTopicInput");
  const clearBtn = $("btnClearCreateTopic");
  if (topicInput && clearBtn) {
    topicInput.addEventListener("input", () => clearBtn.classList.toggle("hidden", !topicInput.value.trim()));
    clearBtn.onclick = () => {
      topicInput.value = "";
      clearBtn.classList.add("hidden");
    };
  }

  if ($("btnGoToSettingsFromStudio")) $("btnGoToSettingsFromStudio").onclick = () => switchTab("view-settings");
  if ($("btnAutoSuggestTopic")) $("btnAutoSuggestTopic").onclick = () => fetchChannelSuggestions();
  if ($("btnCloseSuggestions")) $("btnCloseSuggestions").onclick = () => $("channelSuggestionsPanel")?.classList.add("hidden");
  if ($("btnGenerateNow")) $("btnGenerateNow").onclick = () => generateCustomTopicNow();
  if ($("btnAddTopicToQueue")) $("btnAddTopicToQueue").onclick = () => enqueueCustomTopic();
  if ($("btnScheduleTopic")) $("btnScheduleTopic").onclick = () => scheduleCustomTopic();
  if ($("btnFilterRadarToChannel")) $("btnFilterRadarToChannel").onclick = () => filterTrendsToActiveChannel();
  if ($("btnRefreshTrends")) $("btnRefreshTrends").onclick = () => loadHourlyTrends(activeTrendCategory, activeTrendSubcategory, true);
  if ($("btnRefreshScheduleQueue")) $("btnRefreshScheduleQueue").onclick = () => refreshQueueAndSchedule();
  if ($("btnRefreshLibrary")) $("btnRefreshLibrary").onclick = () => loadVideoLibrary();
  if ($("librarySearchInput")) $("librarySearchInput").addEventListener("input", () => renderVideoLibraryGrid());
  if ($("libraryChannelFilter")) $("libraryChannelFilter").addEventListener("change", () => renderVideoLibraryGrid());
  if ($("libraryStatusFilter")) $("libraryStatusFilter").addEventListener("change", () => renderVideoLibraryGrid());

  // Channels Hub
  if ($("btnBackToChannels")) {
    $("btnBackToChannels").onclick = () => {
      activeWorkspaceChannelId = null;
      renderChannelsTab();
    };
  }
  document.querySelectorAll(".ch-vid-tab").forEach((btn) => {
    btn.onclick = () => {
      activeChannelVideoGroup = btn.getAttribute("data-group") || "ready";
      renderChannelWorkspaceVideos();
    };
  });
  if ($("btnChHubGenerateNow")) {
    $("btnChHubGenerateNow").onclick = () => {
      if (!activeWorkspaceChannelId) return;
      enqueueVideoJob({
        channel_id: activeWorkspaceChannelId,
        category: activeWorkspaceData?.channel?.category || "all",
        subcategory: activeWorkspaceData?.channel?.subcategory || "all",
        visual_style: activeWorkspaceData?.channel?.visual_style || $("createStyleSelect")?.value,
        priority: true,
        openQueue: true,
      });
    };
  }
  if ($("btnChHubQueueNow")) {
    $("btnChHubQueueNow").onclick = () => {
      if (!activeWorkspaceChannelId) return;
      enqueueVideoJob({
        channel_id: activeWorkspaceChannelId,
        category: activeWorkspaceData?.channel?.category || "all",
        subcategory: activeWorkspaceData?.channel?.subcategory || "all",
        visual_style: activeWorkspaceData?.channel?.visual_style || $("createStyleSelect")?.value,
      });
    };
  }
  if ($("btnChHubSchedule")) $("btnChHubSchedule").onclick = () => openScheduleModal({ channel_id: activeWorkspaceChannelId });
  if ($("btnChHubAddSchedule")) $("btnChHubAddSchedule").onclick = () => openScheduleModal({ channel_id: activeWorkspaceChannelId });
  if ($("btnSaveChannelWorkspace")) $("btnSaveChannelWorkspace").onclick = () => saveChannelWorkspaceSettings();

  if ($("chEditCategory")) {
    $("chEditCategory").onchange = () => populateSubcategorySelect($("chEditSubcategory"), $("chEditCategory").value, "all");
  }

  // Sidebar links
  if ($("sidebarKaggleCard")) $("sidebarKaggleCard").onclick = () => switchTab("view-settings");
  if ($("sidebarTrendsCard")) $("sidebarTrendsCard").onclick = () => switchTab("view-create");
  if ($("btnRefreshEngineHealth")) $("btnRefreshEngineHealth").onclick = () => loadEngineHealthStatus();
  document.querySelectorAll(".btn-run-block-test").forEach((btn) => {
    btn.addEventListener("click", () => runBlockUnitTest(btn.getAttribute("data-block") || ""));
  });
  if ($("btnRefreshPublishAnalytics")) $("btnRefreshPublishAnalytics").onclick = () => loadPublishAndAnalyticsTab();
  if ($("btnSyncChannelAnalytics")) $("btnSyncChannelAnalytics").onclick = () => syncSelectedChannelAnalytics();
  if ($("paChannelSelect")) $("paChannelSelect").addEventListener("change", () => loadPublishAndAnalyticsTab());

  // Modals
  if ($("btnCloseScheduleModal")) $("btnCloseScheduleModal").onclick = () => $("scheduleModal").classList.add("hidden");
  if ($("btnCancelScheduleModal")) $("btnCancelScheduleModal").onclick = () => $("scheduleModal").classList.add("hidden");
  if ($("btnConfirmScheduleModal")) $("btnConfirmScheduleModal").onclick = () => confirmModalSchedule();

  if ($("btnOpenNewChannelModal")) $("btnOpenNewChannelModal").onclick = () => $("newChannelModal").classList.remove("hidden");
  if ($("btnCloseNewChannelModal")) $("btnCloseNewChannelModal").onclick = () => $("newChannelModal").classList.add("hidden");
  if ($("btnCancelNewChannelModal")) $("btnCancelNewChannelModal").onclick = () => $("newChannelModal").classList.add("hidden");
  if ($("btnSubmitNewChannel")) $("btnSubmitNewChannel").onclick = () => createNewChannel();

  if ($("btnCloseVideoModal")) {
    $("btnCloseVideoModal").onclick = () => {
      const p = $("modalVideoPlayer");
      if (p) { p.pause(); p.src = ""; }
      $("videoModal").classList.add("hidden");
    };
  }

  // Settings
  if ($("btnSaveStudioPreferences")) $("btnSaveStudioPreferences").onclick = () => saveStudioPreferences();
  if ($("btnTestKaggleWorker")) $("btnTestKaggleWorker").onclick = () => testKaggleWorkerConnection();
  if ($("btnToggleSandbox")) $("btnToggleSandbox").onclick = () => toggleSandbox();
  if ($("btnToggleKillSwitch")) $("btnToggleKillSwitch").onclick = () => toggleKillSwitch();
  if ($("btnPurgeCachesSettings")) $("btnPurgeCachesSettings").onclick = () => purgeCachesFromSettings();
}

function populateSubcategorySelect(selEl, catId, selectedSub = "all") {
  if (!selEl) return;
  const cat = TREND_CATEGORIES.find((c) => c.id === catId) || TREND_CATEGORIES.find((c) => c.id !== "all");
  const subs = (cat && Array.isArray(cat.subcategories) && cat.subcategories.length)
    ? cat.subcategories
    : [{ id: "all", label: "All" }];
  selEl.innerHTML = subs.map((s) => `<option value="${escapeHtml(s.id)}">${escapeHtml(s.label)}</option>`).join("");
  if (subs.some((s) => s.id === selectedSub)) selEl.value = selectedSub;
}

// ============================================================================
// CHANNELS + PER-CHANNEL HUB + SYNCED STUDIO DEFAULTS
// ============================================================================
async function loadChannels() {
  try {
    const data = await apiJson("/api/channels");
    channels = Array.isArray(data) ? data : (data.channels || []);
    if (channels.length && !channels.some((c) => c.channel_id === activeChannelId)) {
      activeChannelId = channels[0].channel_id;
    }
    populateChannelSelects();
    syncActiveChannelAcrossStudio(false);
    if (!$("view-channels")?.classList.contains("hidden") && !activeWorkspaceChannelId) {
      renderChannelsTab();
    }
  } catch (err) {
    console.error("Channels load failed:", err);
  }
}

function populateChannelSelects() {
  const optsHtml = channels.map((ch) => `<option value="${escapeHtml(ch.channel_id)}">${escapeHtml(ch.name)} (${escapeHtml(getCategoryLabel(ch.category))})</option>`).join("");
  if ($("activeChannelSelect")) {
    $("activeChannelSelect").innerHTML = optsHtml || `<option value="channel_01">Default Channel</option>`;
    $("activeChannelSelect").value = activeChannelId;
    $("activeChannelSelect").onchange = (e) => {
      activeChannelId = e.target.value;
      syncActiveChannelAcrossStudio(true);
    };
  }
  if ($("modalScheduleChannel")) {
    $("modalScheduleChannel").innerHTML = optsHtml;
    $("modalScheduleChannel").value = activeChannelId;
  }
  if ($("libraryChannelFilter")) {
    const prev = $("libraryChannelFilter").value || "ALL";
    $("libraryChannelFilter").innerHTML = `<option value="ALL">All Channels</option>` +
      channels.map((ch) => `<option value="${escapeHtml(ch.channel_id)}">${escapeHtml(ch.name)}</option>`).join("");
    $("libraryChannelFilter").value = prev;
  }
}

function renderStudioDefaultsBanner() {
  const el = $("studioDefaultsBanner");
  if (!el) return;
  const ch = channels.find((c) => c.channel_id === activeChannelId);
  const p = studioPreferences || {};
  const lang = ch?.default_language || p.default_language || "Hinglish";
  const dur = p.target_duration || "45-55s";
  const pace = p.voice_pace || "Energetic +15%";
  const subs = p.subtitle_style || "Bold Kinetic";
  const wm = p.default_watermark ? ` • ${p.default_watermark}` : "";
  el.innerText = `${lang} • ${dur} • ${pace} • ${subs}${wm}`;
}

function normalizeProductionMode(raw) {
  const s = String(raw || "").trim().toLowerCase();
  if (s === "pure_documentary" || s === "documentary" || s === "paper_documentary" || s === "geo_map_explainer") {
    return "pure_documentary";
  }
  if (s === "pure_3d_explainer" || s === "three_d_explainer" || s === "3d_explainer" || s === "3d_ai_broll") {
    return "pure_3d_explainer";
  }
  return "smart_hybrid";
}

function syncActiveChannelAcrossStudio(userTriggered = false) {
  const ch = channels.find((c) => c.channel_id === activeChannelId);
  const name = ch ? ch.name : "Active Studio";
  const catLabel = ch ? getCategoryLabel(ch.category) : "General";

  if ($("activeChannelNichePill")) {
    $("activeChannelNichePill").innerText = catLabel;
  }
  if ($("headerChannelBadge")) {
    $("headerChannelBadge").innerText = `${name} • ${catLabel}`;
  }
  if ($("createStyleSelect")) {
    const chStyle = ch?.visual_style;
    if (userTriggered && chStyle) {
      $("createStyleSelect").value = normalizeProductionMode(chStyle);
    } else if (!userTriggered) {
      $("createStyleSelect").value = (chStyle && chStyle !== "paper_documentary")
        ? normalizeProductionMode(chStyle)
        : "smart_hybrid";
    }
  }
  if ($("btnFilterRadarToChannel") && ch) {
    $("btnFilterRadarToChannel").innerText = `Filter: ${catLabel}`;
  }
  renderStudioDefaultsBanner();

  if (userTriggered && !$("channelSuggestionsPanel")?.classList.contains("hidden")) {
    fetchChannelSuggestions();
  }
}

function filterTrendsToActiveChannel() {
  const ch = channels.find((c) => c.channel_id === activeChannelId);
  if (!ch || !ch.category) return;
  activeTrendCategory = ch.category;
  activeTrendSubcategory = ch.subcategory || "all";
  renderCategoryBars();
  loadHourlyTrends(activeTrendCategory, activeTrendSubcategory, false);
}

function selectBestChannelForCategory(catId) {
  if (!catId || catId === "all" || !channels.length) return activeChannelId;
  const current = channels.find((c) => c.channel_id === activeChannelId);
  if (current?.category === catId) return current.channel_id;
  const byExact = channels.find((c) => c.category === catId);
  if (byExact) {
    activeChannelId = byExact.channel_id;
    if ($("activeChannelSelect")) $("activeChannelSelect").value = activeChannelId;
    syncActiveChannelAcrossStudio(false);
    return byExact.channel_id;
  }
  return activeChannelId;
}

async function fetchChannelSuggestions() {
  const btn = $("btnAutoSuggestTopic");
  const panel = $("channelSuggestionsPanel");
  const listEl = $("channelSuggestionsList");
  const headingEl = $("channelSuggestionsHeading");
  if (!panel || !listEl) return;

  panel.classList.remove("hidden");
  listEl.innerHTML = `<div class="py-4 text-xs text-zinc-500 font-mono">Finding ready-to-shoot topics for this channel...</div>`;
  if (btn) btn.disabled = true;

  try {
    const data = await apiJson(`/api/trends/suggest?channel_id=${encodeURIComponent(activeChannelId)}&limit=5`);
    const items = Array.isArray(data.suggestions) ? data.suggestions : [];
    if (headingEl) {
      headingEl.innerText = `${data.channel_name || activeChannelId} • ${data.category_label || "Niche"} Ideas`;
    }
    listEl.innerHTML = "";
    if (!items.length) {
      listEl.innerHTML = `<div class="py-3 text-xs text-zinc-500">No suggestions available right now.</div>`;
      return;
    }

    items.forEach((s) => {
      const row = document.createElement("div");
      row.className = "py-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5";
      row.innerHTML = `
        <div class="min-w-0 flex-1 space-y-0.5">
          <div class="text-xs font-medium text-zinc-100 leading-snug">${escapeHtml(s.title)}</div>
          <div class="text-[11px] text-zinc-400 line-clamp-1">${escapeHtml(s.hook)}</div>
        </div>
        <div class="flex items-center gap-1.5 shrink-0">
          <button type="button" class="btn-sug-use studio-btn-ghost px-2.5 py-1 text-[11px]">Use</button>
          <button type="button" class="btn-sug-queue studio-btn-secondary px-2.5 py-1 text-[11px]">+ Queue</button>
          <button type="button" class="btn-sug-gen studio-btn-primary px-2.5 py-1 text-[11px]">Generate</button>
        </div>
      `;

      row.querySelector(".btn-sug-use").onclick = () => {
        if ($("createTopicInput")) {
          $("createTopicInput").value = s.title;
          $("btnClearCreateTopic")?.classList.remove("hidden");
          $("createTopicInput").focus();
        }
      };
      row.querySelector(".btn-sug-queue").onclick = () => enqueueVideoJob({
        channel_id: activeChannelId,
        topic: s.title,
        category: s.category,
        subcategory: s.subcategory,
      });
      row.querySelector(".btn-sug-gen").onclick = () => enqueueVideoJob({
        channel_id: activeChannelId,
        topic: s.title,
        category: s.category,
        subcategory: s.subcategory,
        priority: true,
        openQueue: true,
      });
      listEl.appendChild(row);
    });
  } catch (err) {
    listEl.innerHTML = `<div class="py-3 text-xs text-rose-400">${escapeHtml(err.message)}</div>`;
    showToast(err.message, "error");
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function createNewChannel() {
  const name = ($("inputNewChannelName")?.value || "").trim();
  const niche = $("inputNewChannelNiche")?.value || "Documentary & Current Affairs";
  const style = ($("inputNewChannelStyle")?.value || "Hinglish Documentary, Fast Pacing").trim();
  if (!name) {
    showToast("Enter a channel name first", "error");
    return;
  }
  try {
    await apiJson("/api/channels", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, niche, tone_and_style: style }),
    });
    $("newChannelModal").classList.add("hidden");
    if ($("inputNewChannelName")) $("inputNewChannelName").value = "";
    await Promise.all([loadChannels(), refreshQueueAndSchedule()]);
    renderChannelsTab();
    showToast(`Created channel "${name}"`);
  } catch (err) {
    showToast(err.message, "error");
  }
}

function renderChannelsTab() {
  $("channelsListSection")?.classList.remove("hidden");
  $("channelDetailSection")?.classList.add("hidden");

  const grid = $("channelsGrid");
  if (!grid) return;
  grid.innerHTML = "";
  const rulesByChannel = Object.fromEntries(((scheduleSnapshot?.autopilot_rules) || []).map((r) => [r.channel_id, r]));

  if (!channels.length) {
    grid.innerHTML = `<div class="col-span-full py-10 text-center text-xs text-zinc-500">No channels configured.</div>`;
    return;
  }

  channels.forEach((ch) => {
    const rule = rulesByChannel[ch.channel_id];
    const catId = ch.category || rule?.category || "india_affairs";
    const subId = ch.subcategory || rule?.subcategory || "all";
    const catLabel = getCategoryLabel(catId);
    const subLabel = getSubcategoryLabel(catId, subId);
    const apOn = Boolean(ch.autopilot_enabled || rule?.enabled);
    const vpd = Number(ch.videos_per_day || 1);
    const modeVal = normalizeProductionMode(ch.production_mode || ch.visual_style);
    const ytConnected = Boolean(ch.oauth_connected);
    const slotTime = rule?.daily_time_ist || (ch.publish_times_ist && ch.publish_times_ist[0]) || (ch.posting_schedule && ch.posting_schedule[0]) || "18:00";

    const card = document.createElement("div");
    card.className = "studio-panel studio-panel-interactive p-5 space-y-3.5 cursor-pointer";
    card.innerHTML = `
      <div class="flex items-start justify-between gap-2">
        <div class="min-w-0">
          <div class="text-[10px] font-mono text-zinc-500 uppercase">${escapeHtml(ch.channel_id)} • ${escapeHtml(ch.default_language || "Hinglish")}</div>
          <h4 class="text-sm font-semibold text-zinc-100 truncate mt-0.5">${escapeHtml(ch.name)}</h4>
          <p class="text-xs text-zinc-400 line-clamp-1 mt-0.5">${escapeHtml(ch.niche)}</p>
        </div>
        <div class="flex flex-col items-end gap-1 shrink-0">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono tabular border ${apOn ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30" : "bg-[#18181b] text-zinc-400 border-white/[0.08]"}">
            ${apOn ? `AUTO ${escapeHtml(slotTime)}` : "MANUAL"}
          </span>
          <span class="px-2 py-0.5 rounded text-[10px] font-mono border ${ytConnected ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/25" : "bg-amber-500/10 text-amber-300 border-amber-500/25"}">
            ${ytConnected ? "YT OAuth Connected" : "YT Dry-Run Ready"}
          </span>
        </div>
      </div>

      <div class="flex items-center gap-1.5 flex-wrap text-[11px]">
        <span class="px-2 py-0.5 rounded bg-[#18181b] text-zinc-200 border border-white/[0.08]">${escapeHtml(catLabel)}</span>
        <span class="px-2 py-0.5 rounded bg-transparent text-zinc-400 border border-white/[0.06]">${escapeHtml(subLabel)}</span>
      </div>

      <!-- Inline Phase 5 Auto-Pilot Controls -->
      <div class="ch-ap-controls p-2.5 rounded-lg bg-[#0d0d10] border border-white/[0.06] flex flex-wrap items-center gap-2 text-[11px]">
        <label class="flex items-center gap-1.5 cursor-pointer select-none">
          <input type="checkbox" class="ch-card-ap-toggle w-3.5 h-3.5 accent-emerald-400 cursor-pointer" ${apOn ? "checked" : ""}>
          <span class="text-zinc-200 font-medium">Auto-Pilot</span>
        </label>
        <select class="ch-card-vpd studio-input px-2 py-1 text-[11px] cursor-pointer">
          ${[1, 2, 3, 4].map((n) => `<option value="${n}" ${vpd === n ? "selected" : ""}>${n}/day</option>`).join("")}
        </select>
        <select class="ch-card-mode studio-input px-2 py-1 text-[11px] cursor-pointer">
          <option value="smart_hybrid" ${modeVal === "smart_hybrid" ? "selected" : ""}>Smart Hybrid</option>
          <option value="pure_documentary" ${modeVal === "pure_documentary" ? "selected" : ""}>Pure Doc</option>
          <option value="pure_3d_explainer" ${modeVal === "pure_3d_explainer" ? "selected" : ""}>Pure 3D</option>
        </select>
        <button type="button" class="btn-ch-connect-yt studio-btn-ghost px-2 py-1 text-[10px] ml-auto border border-white/[0.08]">
          ${ytConnected ? "YT Connected ✓" : "Connect YouTube"}
        </button>
      </div>

      <div class="flex items-center justify-between pt-2 border-t border-white/[0.06] text-xs">
        <span class="text-[11px] font-mono text-zinc-500 truncate">${escapeHtml(ch.social_handle || "No handle linked")}</span>
        <span class="text-xs font-medium text-zinc-200">Open Hub →</span>
      </div>
    `;

    card.querySelector(".ch-ap-controls")?.addEventListener("click", (e) => e.stopPropagation());
    const syncQuickAutopilot = async () => {
      try {
        await apiJson(`/api/channels/${encodeURIComponent(ch.channel_id)}/autopilot`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            autopilot_enabled: Boolean(card.querySelector(".ch-card-ap-toggle")?.checked),
            videos_per_day: Number(card.querySelector(".ch-card-vpd")?.value || 1),
            publish_times_ist: [slotTime],
            production_mode: card.querySelector(".ch-card-mode")?.value || "smart_hybrid",
          }),
        });
        await loadChannels();
        showToast(`Updated Auto-Pilot for ${ch.name}`);
      } catch (err) {
        showToast(err.message, "error");
      }
    };
    card.querySelector(".ch-card-ap-toggle")?.addEventListener("change", syncQuickAutopilot);
    card.querySelector(".ch-card-vpd")?.addEventListener("change", syncQuickAutopilot);
    card.querySelector(".ch-card-mode")?.addEventListener("change", syncQuickAutopilot);
    card.querySelector(".btn-ch-connect-yt")?.addEventListener("click", (e) => {
      e.stopPropagation();
      showToast(
        ytConnected
          ? `OAuth token active at data/tokens/${ch.channel_id}.json`
          : `Place OAuth token at data/tokens/${ch.channel_id}.json to enable live uploads (dry-run READY_FOR_UPLOAD works automatically).`,
        ytConnected ? "success" : "info",
      );
    });

    card.onclick = () => openChannelWorkspace(ch.channel_id);
    grid.appendChild(card);
  });
}

async function openChannelWorkspace(channelId) {
  activeWorkspaceChannelId = channelId;
  $("channelsListSection")?.classList.add("hidden");
  $("channelDetailSection")?.classList.remove("hidden");
  if ($("chHubVideosList")) {
    $("chHubVideosList").innerHTML = `<div class="py-8 text-center text-xs text-zinc-500 font-mono">Loading channel hub...</div>`;
  }

  try {
    const data = await apiJson(`/api/channels/${encodeURIComponent(channelId)}/workspace`);
    activeWorkspaceData = data;
    renderChannelWorkspaceDetail(data);
  } catch (err) {
    showToast(`Failed loading channel hub: ${err.message}`, "error");
  }
}

function renderChannelWorkspaceDetail(data) {
  const ch = data.channel || {};
  const ov = data.overview || {};
  const rule = ch.autopilot_rule || {};
  const catLabel = getCategoryLabel(ch.category);
  const subLabel = getSubcategoryLabel(ch.category, ch.subcategory);

  if ($("chHubName")) $("chHubName").innerText = ch.name || ch.channel_id;
  if ($("chHubNicheBadge")) $("chHubNicheBadge").innerText = `${catLabel} / ${subLabel}`;
  if ($("chHubHandle")) $("chHubHandle").innerText = `${ch.channel_id} • ${ch.social_handle || "Set @handle in Channel Settings"}`;
  if ($("chHubAutopilotBadge")) {
    const on = Boolean(ov.autopilot_enabled);
    $("chHubAutopilotBadge").innerText = on ? `AUTO-PILOT ON • ${rule.daily_time_ist || "18:00"} IST` : "AUTO-PILOT OFF";
    $("chHubAutopilotBadge").className = on
      ? "px-2 py-0.5 rounded text-[10px] font-mono tabular bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
      : "px-2 py-0.5 rounded text-[10px] font-mono tabular bg-[#18181b] text-zinc-400 border border-white/[0.08]";
  }

  if ($("chHubReadyCount")) $("chHubReadyCount").innerText = String(ov.ready_count || 0);
  if ($("chHubPostedCount")) $("chHubPostedCount").innerText = String(ov.posted_count || 0);
  if ($("chHubLastPost")) $("chHubLastPost").innerText = ov.last_post_at || "No posts yet";
  if ($("chHubNextSched")) $("chHubNextSched").innerText = ov.next_scheduled_at || "Not scheduled";

  if ($("chTabReadyNum")) $("chTabReadyNum").innerText = String((data.videos?.ready || []).length);
  if ($("chTabSchedNum")) $("chTabSchedNum").innerText = String((data.videos?.scheduled || []).length);
  if ($("chTabPostedNum")) $("chTabPostedNum").innerText = String((data.videos?.posted || []).length);

  renderChannelWorkspaceVideos();
  renderChannelWorkspaceSchedule(data.upcoming_schedule || [], rule);

  const catSel = $("chEditCategory");
  if (catSel) {
    catSel.innerHTML = TREND_CATEGORIES.filter((c) => c.id !== "all")
      .map((c) => `<option value="${escapeHtml(c.id)}">${escapeHtml(c.label)}</option>`)
      .join("");
    catSel.value = ch.category || rule.category || "india_affairs";
  }
  populateSubcategorySelect($("chEditSubcategory"), catSel?.value || ch.category, ch.subcategory || rule.subcategory || "all");
  if ($("chEditName")) $("chEditName").value = ch.name || "";
  if ($("chEditHandle")) $("chEditHandle").value = ch.social_handle || "";
  if ($("chEditLanguage")) $("chEditLanguage").value = ch.default_language || "Hinglish";
  if ($("chEditVisualStyle")) $("chEditVisualStyle").value = normalizeProductionMode(ch.production_mode || ch.visual_style || "smart_hybrid");
  if ($("chEditTone")) $("chEditTone").value = ch.tone_and_style || "";
  if ($("chEditHashtags")) $("chEditHashtags").value = ch.default_hashtags || "";
  if ($("chEditAutopilotEnabled")) $("chEditAutopilotEnabled").checked = Boolean(ch.autopilot_enabled || rule.enabled);
  if ($("chEditVideosPerDay")) $("chEditVideosPerDay").value = String(ch.videos_per_day || rule.videos_per_day || 1);
  if ($("chEditAutopilotTime")) $("chEditAutopilotTime").value = rule.daily_time_ist || "18:00";

  if (window.lucide) window.lucide.createIcons();
}

function renderChannelWorkspaceVideos() {
  const listEl = $("chHubVideosList");
  if (!listEl || !activeWorkspaceData) return;

  document.querySelectorAll(".ch-vid-tab").forEach((btn) => {
    const active = btn.getAttribute("data-group") === activeChannelVideoGroup;
    btn.classList.toggle("active", active);
  });

  const rows = activeWorkspaceData.videos?.[activeChannelVideoGroup] || [];
  listEl.innerHTML = "";
  if (!rows.length) {
    listEl.innerHTML = `<div class="py-8 text-center text-xs text-zinc-500 font-mono">No videos in "${escapeHtml(activeChannelVideoGroup)}" for this channel.</div>`;
    return;
  }

  rows.forEach((v) => {
    const card = document.createElement("div");
    card.className = "p-4 rounded-xl bg-[#0d0d10] border border-white/[0.08] grid grid-cols-1 md:grid-cols-12 gap-4";
    const isPosted = activeChannelVideoGroup === "posted";
    card.innerHTML = `
      <div class="md:col-span-3 flex flex-col gap-2">
        <div class="vid-preview-box w-full h-48 md:h-52 rounded-lg overflow-hidden bg-black relative border border-white/[0.08] cursor-pointer flex items-center justify-center">
          ${v.thumbnail_url ? `<img src="${escapeHtml(v.thumbnail_url)}" onerror="this.style.display='none';" class="w-full h-full object-cover">` : ""}
          <div class="absolute inset-0 bg-black/35 flex items-center justify-center hover:bg-black/20 transition">
            <span class="w-9 h-9 rounded-full bg-zinc-900/80 border border-white/20 flex items-center justify-center text-zinc-100 text-xs">▶</span>
          </div>
          <span class="absolute top-2 left-2 px-1.5 py-0.5 rounded bg-black/80 text-[10px] font-mono tabular text-emerald-400">QA ${v.qa_score || "--"} • Vir ${v.virality_score || "--"}</span>
          <span class="absolute bottom-2 right-2 px-1.5 py-0.5 rounded bg-black/80 text-[10px] font-mono tabular text-zinc-200">${v.duration_sec || "--"}s</span>
        </div>
        ${v.video_url ? `<a href="${escapeHtml(v.video_url)}" download class="studio-btn-secondary py-1.5 text-[11px]">Download MP4 ↓</a>` : ""}
      </div>

      <div class="md:col-span-9 space-y-2.5 text-xs">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="font-mono text-[11px] text-zinc-400">${escapeHtml(v.task_id)}</span>
          <span class="font-mono tabular text-[11px] text-zinc-500">${escapeHtml(isPosted ? `Posted: ${v.published_time}` : `Created: ${v.created_at}`)}</span>
        </div>

        <div>
          <label class="block text-[10px] uppercase tracking-wider text-zinc-500 mb-1">Title / Hook</label>
          <input type="text" class="v-title studio-input w-full px-3 py-1.5 text-xs" value="${escapeHtml(v.caption_title || v.topic)}">
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          <div>
            <label class="block text-[10px] uppercase tracking-wider text-zinc-500 mb-1">Caption</label>
            <textarea class="v-desc studio-input w-full p-2.5 text-xs h-16 resize-none">${escapeHtml(v.caption_description || "")}</textarea>
          </div>
          <div>
            <label class="block text-[10px] uppercase tracking-wider text-zinc-500 mb-1">Hashtags</label>
            <textarea class="v-tags studio-input w-full p-2.5 text-xs font-mono h-16 resize-none">${escapeHtml(v.caption_hashtags || "")}</textarea>
          </div>
        </div>

        <div>
          <label class="block text-[10px] uppercase tracking-wider text-zinc-500 mb-1">Published Post URL (YouTube / Instagram)</label>
          <div class="flex gap-2">
            <input type="url" class="v-url studio-input flex-1 px-3 py-1.5 text-xs font-mono" placeholder="https://youtube.com/shorts/..." value="${escapeHtml(v.published_url || "")}">
            <button type="button" class="btn-open-url studio-btn-secondary px-3 py-1.5 text-xs shrink-0">Open ↗</button>
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-2 pt-1">
          <button type="button" class="btn-copy-caption studio-btn-secondary px-3 py-1.5 text-[11px]">Copy Caption Pack</button>
          <button type="button" class="btn-save-meta studio-btn-secondary px-3 py-1.5 text-[11px]">Save Caption &amp; Link</button>
          ${!isPosted ? `<button type="button" class="btn-mark-posted studio-btn-primary px-3.5 py-1.5 text-[11px] ml-auto">Mark as Posted ✓</button>` : ""}
        </div>
      </div>
    `;

    card.querySelector(".vid-preview-box").onclick = () => {
      if (v.video_url) openVideoModal(v.task_id, v.caption_title || v.topic);
    };
    card.querySelector(".btn-open-url").onclick = () => {
      const link = card.querySelector(".v-url").value.trim();
      if (link) window.open(link, "_blank", "noopener");
      else showToast("Paste a post URL first", "error");
    };
    card.querySelector(".btn-copy-caption").onclick = () => {
      const text = [
        card.querySelector(".v-title").value.trim(),
        card.querySelector(".v-desc").value.trim(),
        card.querySelector(".v-tags").value.trim(),
      ].filter(Boolean).join("\n\n");
      navigator.clipboard.writeText(text);
      showToast("Copied Title, Caption & Hashtags");
    };

    const saveMeta = async (markPosted = false) => {
      try {
        await apiJson(`/api/channels/${encodeURIComponent(v.channel_id)}/videos/${encodeURIComponent(v.task_id)}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            caption_title: card.querySelector(".v-title").value.trim(),
            caption_description: card.querySelector(".v-desc").value.trim(),
            caption_hashtags: card.querySelector(".v-tags").value.trim(),
            published_url: card.querySelector(".v-url").value.trim(),
            mark_posted: markPosted,
          }),
        });
        showToast(markPosted ? "Marked video as Posted" : "Saved caption & post URL");
        openChannelWorkspace(v.channel_id);
      } catch (err) {
        showToast(err.message, "error");
      }
    };

    card.querySelector(".btn-save-meta").onclick = () => saveMeta(false);
    card.querySelector(".btn-mark-posted")?.addEventListener("click", () => saveMeta(true));
    listEl.appendChild(card);
  });
}

function renderChannelWorkspaceSchedule(upcoming, rule) {
  const el = $("chHubScheduleList");
  if (!el) return;
  el.innerHTML = "";

  if (rule?.enabled) {
    const apCard = document.createElement("div");
    apCard.className = "p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/25 text-xs";
    apCard.innerHTML = `
      <div class="font-medium text-emerald-400">Daily Auto-Pilot Active • <span class="font-mono tabular">${escapeHtml(rule.daily_time_ist || "18:00")} IST</span></div>
      <div class="text-[11px] text-zinc-400 mt-0.5">${escapeHtml(getCategoryLabel(rule.category))} / ${escapeHtml(getSubcategoryLabel(rule.category, rule.subcategory))}</div>
    `;
    el.appendChild(apCard);
  }

  if (!upcoming.length) {
    const empty = document.createElement("div");
    empty.className = "py-4 text-xs text-zinc-500 font-mono";
    empty.innerText = "No upcoming one-off scheduled topics.";
    el.appendChild(empty);
    return;
  }

  upcoming.forEach((sj) => {
    const row = document.createElement("div");
    row.className = "p-3 rounded-lg bg-[#0d0d10] border border-white/[0.08] flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs";
    row.innerHTML = `
      <div class="min-w-0">
        <div class="font-medium text-zinc-100 truncate">${escapeHtml(sj.topic)}</div>
        <div class="text-[11px] font-mono tabular text-amber-400 mt-0.5">${escapeHtml(sj.run_at_ist_label || sj.run_at_iso)}</div>
      </div>
      <div class="flex items-center gap-1.5 shrink-0">
        <button type="button" class="btn-ch-run studio-btn-primary px-2.5 py-1 text-[11px]">Run Now</button>
        <button type="button" class="btn-ch-cancel studio-btn-ghost px-2.5 py-1 text-[11px] text-rose-400">Cancel</button>
      </div>
    `;
    row.querySelector(".btn-ch-run").onclick = async () => {
      try {
        await apiJson(`/api/schedule/run-now/${encodeURIComponent(sj.id)}`, { method: "POST" });
        showToast("Moved into render queue");
        openChannelWorkspace(activeWorkspaceChannelId);
        refreshQueueAndSchedule();
      } catch (err) { showToast(err.message, "error"); }
    };
    row.querySelector(".btn-ch-cancel").onclick = async () => {
      try {
        await apiJson(`/api/schedule/cancel/${encodeURIComponent(sj.id)}`, { method: "POST" });
        showToast("Cancelled scheduled video");
        openChannelWorkspace(activeWorkspaceChannelId);
        refreshQueueAndSchedule();
      } catch (err) { showToast(err.message, "error"); }
    };
    el.appendChild(row);
  });
}

async function saveChannelWorkspaceSettings() {
  if (!activeWorkspaceChannelId) return;
  const catId = $("chEditCategory")?.value || "india_affairs";
  const subId = $("chEditSubcategory")?.value || "all";
  const timeVal = $("chEditAutopilotTime")?.value || "18:00";
  const enabledVal = Boolean($("chEditAutopilotEnabled")?.checked);
  const videosPerDay = Number($("chEditVideosPerDay")?.value || 1);
  const modeVal = normalizeProductionMode($("chEditVisualStyle")?.value || "smart_hybrid");
  const subLabel = getSubcategoryLabel(catId, subId);

  try {
    await apiJson(`/api/channels/${encodeURIComponent(activeWorkspaceChannelId)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: ($("chEditName")?.value || "").trim(),
        niche: getCategoryLabel(catId),
        sub_niches: subLabel && !subLabel.startsWith("All ") ? [subLabel] : undefined,
        category: catId,
        subcategory: subId,
        default_language: $("chEditLanguage")?.value || "Hinglish",
        visual_style: modeVal,
        tone_and_style: ($("chEditTone")?.value || "").trim(),
        default_hashtags: ($("chEditHashtags")?.value || "").trim(),
        social_handle: ($("chEditHandle")?.value || "").trim(),
        posting_schedule: [timeVal],
      }),
    });

    await apiJson(`/api/channels/${encodeURIComponent(activeWorkspaceChannelId)}/autopilot`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        autopilot_enabled: enabledVal,
        videos_per_day: videosPerDay,
        publish_times_ist: [timeVal],
        production_mode: modeVal,
      }),
    });

    await Promise.all([loadChannels(), refreshQueueAndSchedule()]);
    await openChannelWorkspace(activeWorkspaceChannelId);
    showToast("Channel settings & 24x7 Auto-Pilot synced");
  } catch (err) {
    showToast(err.message, "error");
  }
}

// ============================================================================
// STUDIO: LIVE HOURLY TRENDS + QUEUE / GENERATE NOW / SCHEDULE
// ============================================================================
function renderCategoryBars() {
  const catBar = $("createCategoryBar");
  const subBar = $("createSubcategoryBar");
  if (catBar) {
    catBar.innerHTML = "";
    TREND_CATEGORIES.forEach((cat) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = cat.id === activeTrendCategory
        ? "studio-chip active px-3 py-1.5 text-xs"
        : "studio-chip px-3 py-1.5 text-xs";
      btn.innerText = cat.label;
      btn.onclick = () => {
        activeTrendCategory = cat.id;
        activeTrendSubcategory = "all";
        renderCategoryBars();
        loadHourlyTrends(activeTrendCategory, activeTrendSubcategory, false);
      };
      catBar.appendChild(btn);
    });
  }

  const activeSpec = TREND_CATEGORIES.find((c) => c.id === activeTrendCategory);
  const subs = (activeSpec && Array.isArray(activeSpec.subcategories)) ? activeSpec.subcategories : [];
  if (subBar) {
    subBar.innerHTML = "";
    if (!subs.length) {
      subBar.classList.add("hidden");
    } else {
      subBar.classList.remove("hidden");
      subs.forEach((sub) => {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = sub.id === activeTrendSubcategory
          ? "studio-subchip active px-2.5 py-1 text-[11px]"
          : "studio-subchip px-2.5 py-1 text-[11px]";
        chip.innerText = sub.label;
        chip.onclick = () => {
          activeTrendSubcategory = sub.id;
          renderCategoryBars();
          loadHourlyTrends(activeTrendCategory, activeTrendSubcategory, false);
        };
        subBar.appendChild(chip);
      });
    }
  }
}

function formatTrendAgo(data) {
  if (!data || !data.last_refreshed_ts) return "Live Cache";
  const mins = Number(data.minutes_ago ?? 0);
  if (mins <= 0) return "Updated <1m ago";
  if (mins < 60) return `Updated ${mins}m ago`;
  return `Updated ${Math.floor(mins / 60)}h ago`;
}

async function loadHourlyTrends(
  category = activeTrendCategory,
  subcategory = activeTrendSubcategory,
  forceRefresh = false,
) {
  const btn = $("btnRefreshTrends");
  if (forceRefresh && btn) btn.disabled = true;
  try {
    const qs = `category=${encodeURIComponent(category || "all")}&subcategory=${encodeURIComponent(subcategory || "all")}`;
    const data = await apiJson(forceRefresh ? `/api/trends/refresh?${qs}` : `/api/trends/hourly?${qs}`, {
      method: forceRefresh ? "POST" : "GET",
    });
    if (Array.isArray(data.categories) && data.categories.length) {
      TREND_CATEGORIES = data.categories;
      renderCategoryBars();
    }
    hourlyTrendsCache = data;
    renderTrendsUI(data);
  } catch (err) {
    console.error("Trends load error:", err);
    if ($("createTrendsAgoBadge")) $("createTrendsAgoBadge").innerText = "Offline Fallback";
    if ($("sidebarTrendsStatus")) {
      $("sidebarTrendsStatus").innerText = "RETRY";
      $("sidebarTrendsStatus").className = "font-mono tabular text-[10px] text-amber-400";
    }
  } finally {
    if (forceRefresh && btn) btn.disabled = false;
  }
}

function renderTrendsUI(data) {
  if (!data) return;
  const items = Array.isArray(data.items) ? data.items : [];
  const agoText = formatTrendAgo(data);

  if ($("sidebarTrendsDot") && $("sidebarTrendsStatus")) {
    const live = items.length > 0;
    $("sidebarTrendsDot").className = live ? "w-1.5 h-1.5 rounded-full dot-live" : "w-1.5 h-1.5 rounded-full bg-amber-400";
    $("sidebarTrendsStatus").innerText = live ? `${data.minutes_ago ?? 0}m ago` : "WARMING";
    $("sidebarTrendsStatus").className = live ? "font-mono tabular text-[10px] text-emerald-400" : "font-mono tabular text-[10px] text-amber-400";
  }
  if ($("createTrendsAgoBadge")) {
    $("createTrendsAgoBadge").innerText = `${agoText} • ${items.length} topics`;
  }

  const grid = $("createTrendsGrid");
  if (!grid) return;
  grid.innerHTML = "";
  if (!items.length) {
    grid.innerHTML = `<div class="col-span-full py-10 text-center text-xs text-zinc-500">No trends in this view yet. Click Refresh above.</div>`;
    return;
  }

  items.slice(0, 12).forEach((item) => {
    const card = document.createElement("div");
    card.className = "studio-panel studio-panel-interactive p-4 flex flex-col justify-between gap-3";
    const subTag = item.subcategory_label && !String(item.subcategory_label).startsWith("All ")
      ? `<span class="px-1.5 py-0.5 rounded bg-[#18181b] text-zinc-400 border border-white/[0.06] truncate">${escapeHtml(item.subcategory_label)}</span>`
      : "";
    card.innerHTML = `
      <div class="space-y-2">
        <div class="flex items-center justify-between gap-2 text-[10px]">
          <div class="flex items-center gap-1.5 min-w-0">
            <span class="px-1.5 py-0.5 rounded bg-[#18181b] text-zinc-200 border border-white/[0.08] font-medium truncate">${escapeHtml(item.niche_label || "Trending")}</span>
            ${subTag}
          </div>
          <span class="font-mono tabular text-zinc-400 shrink-0">${Math.round(Number(item.trend_score || 85))}</span>
        </div>
        <div class="text-xs font-medium text-zinc-100 leading-snug line-clamp-2">${escapeHtml(item.title || "")}</div>
        <p class="text-[11px] text-zinc-400 leading-relaxed line-clamp-2">${escapeHtml(item.hook_idea || item.why_trending || "")}</p>
      </div>
      <div class="flex items-center gap-1.5 pt-2.5 border-t border-white/[0.06]">
        <button type="button" class="btn-trend-gen studio-btn-primary py-1.5 px-2.5 text-[11px]">Generate</button>
        <button type="button" class="btn-trend-queue studio-btn-secondary flex-1 py-1.5 px-2.5 text-[11px]">+ Queue</button>
        <button type="button" class="btn-trend-sched studio-btn-ghost py-1.5 px-2 text-[11px]">Schedule</button>
      </div>
    `;

    card.querySelector(".btn-trend-gen").onclick = () => {
      const chId = selectBestChannelForCategory(item.niche_key) || activeChannelId;
      enqueueVideoJob({
        topic: item.title,
        channel_id: chId,
        category: item.niche_key || activeTrendCategory,
        subcategory: item.subcategory_key || activeTrendSubcategory,
        priority: true,
        openQueue: true,
      });
    };

    const qBtn = card.querySelector(".btn-trend-queue");
    qBtn.onclick = async () => {
      const chId = selectBestChannelForCategory(item.niche_key) || activeChannelId;
      qBtn.disabled = true;
      try {
        const res = await enqueueVideoJob({
          topic: item.title,
          channel_id: chId,
          category: item.niche_key || activeTrendCategory,
          subcategory: item.subcategory_key || activeTrendSubcategory,
        });
        if (res) {
          qBtn.innerText = `#${res.queue_position} Added ✓`;
          setTimeout(() => { qBtn.innerText = "+ Queue"; qBtn.disabled = false; }, 1600);
          return;
        }
      } catch {}
      qBtn.disabled = false;
    };

    card.querySelector(".btn-trend-sched").onclick = () => openScheduleModal(item);
    grid.appendChild(card);
  });
}

async function generateCustomTopicNow() {
  const topic = ($("createTopicInput")?.value || "").trim();
  const data = await enqueueVideoJob({ topic, priority: true, openQueue: true });
  if (data && topic && $("createTopicInput")) {
    $("createTopicInput").value = "";
    $("btnClearCreateTopic")?.classList.add("hidden");
  }
}

async function enqueueCustomTopic() {
  const topic = ($("createTopicInput")?.value || "").trim();
  const data = await enqueueVideoJob({ topic });
  if (data && topic && $("createTopicInput")) {
    $("createTopicInput").value = "";
    $("btnClearCreateTopic")?.classList.add("hidden");
  }
}

async function enqueueVideoJob(overrides = {}) {
  try {
    const selectedMode = normalizeProductionMode(overrides.production_mode || overrides.visual_style || $("createStyleSelect")?.value);
    const data = await apiJson("/api/queue/enqueue", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        channel_id: overrides.channel_id || activeChannelId || "channel_01",
        mode: "AUTO",
        production_mode: selectedMode,
        visual_style: selectedMode,
        topic_suggestion: overrides.topic || undefined,
        category: overrides.category || activeTrendCategory || "",
        subcategory: overrides.subcategory || activeTrendSubcategory || "",
        priority: Boolean(overrides.priority),
      }),
    });
    showToast(
      overrides.priority ? `Started render (#${data.queue_position} in queue)` : `Added to Queue (#${data.queue_position})`,
      "success",
      overrides.openQueue ? "" : "Open Queue",
      overrides.openQueue ? null : () => switchTab("view-schedule-queue"),
    );
    await refreshQueueAndSchedule();
    if (overrides.openQueue) switchTab("view-schedule-queue");
    return data;
  } catch (err) {
    showToast(err.message, "error");
    throw err;
  }
}

async function scheduleCustomTopic() {
  const topic = ($("createTopicInput")?.value || "").trim();
  const runAt = $("createScheduleDatetime")?.value || getDefaultIstLocalDatetime(1);
  if (!topic) {
    showToast("Enter a topic before scheduling", "error");
    return;
  }
  const ok = await createScheduleRequest({
    channel_id: activeChannelId,
    topic,
    run_at_iso: runAt,
    category: activeTrendCategory,
    subcategory: activeTrendSubcategory,
  });
  if (ok && $("createTopicInput")) {
    $("createTopicInput").value = "";
    $("btnClearCreateTopic")?.classList.add("hidden");
  }
}

function openScheduleModal(item = {}) {
  pendingModalScheduleMeta = {
    category: item.niche_key || activeTrendCategory || "",
    subcategory: item.subcategory_key || activeTrendSubcategory || "",
  };
  const chId = item.channel_id || selectBestChannelForCategory(item.niche_key) || activeChannelId;
  if ($("modalScheduleTopic")) $("modalScheduleTopic").value = item.title || "";
  if ($("modalScheduleChannel")) $("modalScheduleChannel").value = chId;
  if ($("modalScheduleDatetime")) $("modalScheduleDatetime").value = getDefaultIstLocalDatetime(1);
  $("scheduleModal")?.classList.remove("hidden");
}

async function confirmModalSchedule() {
  const topic = ($("modalScheduleTopic")?.value || "").trim();
  const channelId = $("modalScheduleChannel")?.value || activeChannelId;
  const runAt = $("modalScheduleDatetime")?.value || "";
  if (!topic || !runAt) {
    showToast("Topic and schedule time required", "error");
    return;
  }
  const ok = await createScheduleRequest({
    channel_id: channelId,
    topic,
    run_at_iso: runAt,
    category: pendingModalScheduleMeta.category,
    subcategory: pendingModalScheduleMeta.subcategory,
  });
  if (ok) {
    $("scheduleModal")?.classList.add("hidden");
    if (activeWorkspaceChannelId === channelId) openChannelWorkspace(channelId);
  }
}

async function createScheduleRequest(payload) {
  try {
    const selectedMode = normalizeProductionMode($("createStyleSelect")?.value);
    const data = await apiJson("/api/schedule/create", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...payload,
        production_mode: selectedMode,
        visual_style: selectedMode,
      }),
    });
    showToast(`Scheduled: ${data.job?.run_at_ist_label || "Saved"}`, "success", "View Schedule", () => switchTab("view-schedule-queue"));
    await refreshQueueAndSchedule();
    return true;
  } catch (err) {
    showToast(err.message, "error");
    return false;
  }
}

// ============================================================================
// QUEUE & SCHEDULE + AUTO-PILOT
// ============================================================================
async function refreshQueueAndSchedule() {
  try {
    const [qRes, sRes] = await Promise.all([fetch("/api/queue/list"), fetch("/api/schedule/list")]);
    if (qRes.ok) {
      const qData = await qRes.json();
      const prevActive = lastActiveQueueTaskId;
      lastActiveQueueTaskId = qData.active ? qData.active.task_id : null;
      queueSnapshot = qData;
      if (prevActive && prevActive !== lastActiveQueueTaskId) {
        if (!$("view-library")?.classList.contains("hidden")) loadVideoLibrary();
        if (activeWorkspaceChannelId && !$("view-channels")?.classList.contains("hidden")) openChannelWorkspace(activeWorkspaceChannelId);
      }
    }
    if (sRes.ok) {
      scheduleSnapshot = await sRes.json();
    }
    renderQueueAndScheduleUI();
    scheduleNextQueuePoll();
  } catch (err) {
    console.warn("Queue/Schedule poll warning:", err);
    scheduleNextQueuePoll();
  }
}

function scheduleNextQueuePoll() {
  if (queuePollTimer) clearTimeout(queuePollTimer);
  const pending = Number(queueSnapshot?.pending_count || 0);
  queuePollTimer = setTimeout(() => refreshQueueAndSchedule(), pending > 0 ? 2500 : 12000);
}

function renderQueueAndScheduleUI() {
  const q = queueSnapshot || {};
  const s = scheduleSnapshot || {};
  const pending = Number(q.pending_count || 0);
  const upcomingSched = Number(s.upcoming_count || 0);
  const badgeTotal = pending + upcomingSched;

  if ($("sidebarQueueBadge")) {
    $("sidebarQueueBadge").innerText = String(badgeTotal);
    $("sidebarQueueBadge").className = badgeTotal > 0
      ? "ml-auto font-mono tabular text-[10px] px-1.5 py-0.5 rounded bg-zinc-100 text-zinc-950 font-semibold"
      : "ml-auto font-mono tabular text-[10px] px-1.5 py-0.5 rounded bg-white/[0.05] text-zinc-400 border border-white/[0.08]";
  }
  if ($("mobileQueueBadge")) {
    $("mobileQueueBadge").innerText = String(badgeTotal);
    $("mobileQueueBadge").classList.toggle("hidden", badgeTotal <= 0);
  }

  if ($("headerActiveStatus")) {
    $("headerActiveStatus").innerText = q.active
      ? `Rendering ${(q.active.topic || "").slice(0, 28)} (${Math.round(q.active.progress_percent || 0)}%)`
      : (pending > 0 ? `${pending} queued` : (upcomingSched > 0 ? `${upcomingSched} scheduled` : "Ready"));
  }

  const active = q.active || null;
  if ($("queueStateBadge")) {
    $("queueStateBadge").innerText = active ? "RENDERING" : (pending > 0 ? "QUEUED" : "IDLE");
    $("queueStateBadge").className = active
      ? "text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
      : "text-[10px] font-mono px-2 py-0.5 rounded bg-[#18181b] text-zinc-300 border border-white/[0.08]";
  }
  if ($("queueStatsSummary")) {
    $("queueStatsSummary").innerText = `${active ? 1 : 0} active • ${q.queued_count || 0} queued • ${q.completed_count || 0} completed`;
  }

  const activeBox = $("queueActiveContainer");
  if (activeBox) {
    if (!active) {
      activeBox.innerHTML = `<div class="py-1 text-xs text-zinc-500 font-mono">Queue is idle. Select Generate Now or + Add to Queue in Studio.</div>`;
    } else {
      const pct = Math.max(4, Math.min(100, Math.round(active.progress_percent || 5)));
      const stages = [
        ["step-research", "Research"],
        ["step-script", "Script"],
        ["step-narrator", "Voice"],
        ["step-visuals", "Visuals"],
        ["step-builder", "Render"],
        ["step-critic", "QC"],
      ];
      let cur = active.current_step || "step-research";
      if (cur === "step-storyboard") cur = "step-script";
      if (cur === "step-editor") cur = "step-critic";
      const curIdx = Math.max(0, stages.findIndex(([k]) => k === cur));
      const pills = stages.map(([, label], idx) => {
        const cls = idx < curIdx
          ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-400"
          : (idx === curIdx ? "bg-zinc-100 border-zinc-100 text-zinc-950 font-semibold" : "bg-[#111114] border-white/[0.08] text-zinc-500");
        return `<div class="px-2.5 py-1.5 rounded-lg border text-[11px] text-center truncate ${cls}">${escapeHtml(label)}</div>`;
      }).join("");

      activeBox.innerHTML = `
        <div class="space-y-3">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div class="min-w-0">
              <div class="text-sm font-semibold text-zinc-100 truncate">${escapeHtml(active.topic || active.task_id)}</div>
              <div class="text-xs font-mono text-zinc-400 mt-0.5">${escapeHtml(active.current_step_label || "Rendering...")}</div>
            </div>
            <div class="flex items-center gap-3 font-mono tabular text-xs shrink-0">
              <span class="text-zinc-400">${Math.round(active.elapsed_sec || 0)}s</span>
              <span class="font-semibold text-zinc-100">${pct}%</span>
            </div>
          </div>
          <div class="w-full h-1.5 rounded-full bg-zinc-900 overflow-hidden border border-white/[0.06]">
            <div class="h-full bg-zinc-100 transition-all duration-300" style="width:${pct}%"></div>
          </div>
          <div class="grid grid-cols-3 sm:grid-cols-6 gap-2">${pills}</div>
        </div>
      `;
    }
  }

  const pendEl = $("queuePendingList");
  if (pendEl) {
    const queued = Array.isArray(q.queued) ? q.queued : [];
    pendEl.innerHTML = "";
    if (!queued.length) {
      pendEl.innerHTML = `<div class="py-2 text-xs text-zinc-500 font-mono">No queued jobs waiting.</div>`;
    } else {
      queued.forEach((job) => {
        const row = document.createElement("div");
        row.className = "p-3 rounded-lg bg-[#0d0d10] border border-white/[0.08] flex items-center justify-between gap-3";
        row.innerHTML = `
          <div class="flex items-center gap-3 min-w-0">
            <span class="px-2 py-0.5 rounded bg-amber-500/10 text-amber-400 border border-amber-500/25 font-mono tabular text-[11px]">#${job.queue_position}</span>
            <div class="min-w-0">
              <div class="text-xs font-medium text-zinc-100 truncate">${escapeHtml(job.topic || "Autonomous Topic")}</div>
              <div class="text-[11px] font-mono text-zinc-500 truncate">${escapeHtml(job.channel_id)} • ${escapeHtml(job.visual_style || "paper_documentary")}</div>
            </div>
          </div>
          <button type="button" class="btn-q-cancel studio-btn-ghost px-2.5 py-1 text-[11px] text-rose-400 shrink-0">Cancel</button>
        `;
        row.querySelector(".btn-q-cancel").onclick = async () => {
          try {
            await apiJson(`/api/queue/cancel/${encodeURIComponent(job.task_id)}`, { method: "POST" });
            showToast("Cancelled queued job");
            refreshQueueAndSchedule();
          } catch (err) { showToast(err.message, "error"); }
        };
        pendEl.appendChild(row);
      });
    }
  }

  const recEl = $("queueRecentList");
  if (recEl) {
    const recent = (Array.isArray(q.recent) ? q.recent : []).slice(0, 6);
    recEl.innerHTML = "";
    if (!recent.length) {
      recEl.innerHTML = `<div class="py-2 text-xs text-zinc-500 font-mono">No recent runs yet.</div>`;
    } else {
      recent.forEach((job) => {
        const st = String(job.status || "").toLowerCase();
        const badgeCls = st === "completed"
          ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/25"
          : (st === "cancelled" ? "bg-[#18181b] text-zinc-400 border-white/[0.08]" : "bg-rose-500/10 text-rose-400 border-rose-500/25");
        const row = document.createElement("div");
        row.className = "p-3 rounded-lg bg-[#0d0d10] border border-white/[0.08] flex flex-wrap items-center justify-between gap-2";
        row.innerHTML = `
          <div class="min-w-0 flex-1">
            <div class="flex items-center gap-2">
              <span class="px-1.5 py-0.5 rounded border font-mono text-[10px] uppercase ${badgeCls}">${escapeHtml(st)}</span>
              <span class="text-xs font-medium text-zinc-100 truncate">${escapeHtml(job.topic || job.task_id)}</span>
            </div>
            <div class="text-[11px] font-mono tabular text-zinc-500 truncate mt-0.5">${escapeHtml(st === "completed" ? `${Math.round(job.duration_sec || 0)}s • QA ${job.qa_score || "--"}` : (job.error_message || st))}</div>
          </div>
          <div class="flex items-center gap-1.5 shrink-0">
            ${st === "completed"
              ? `<button type="button" class="btn-q-play studio-btn-secondary px-2.5 py-1 text-[11px]">Play</button>
                 <a href="/api/storage/task-media/${encodeURIComponent(job.task_id)}.mp4" download class="studio-btn-primary px-2.5 py-1 text-[11px]">MP4</a>`
              : `<button type="button" class="btn-q-retry studio-btn-secondary px-2.5 py-1 text-[11px]">Retry</button>`}
          </div>
        `;
        row.querySelector(".btn-q-play")?.addEventListener("click", () => openVideoModal(job.task_id, job.topic));
        row.querySelector(".btn-q-retry")?.addEventListener("click", async () => {
          try {
            await apiJson(`/api/queue/retry/${encodeURIComponent(job.task_id)}`, { method: "POST" });
            showToast("Re-queued job");
            refreshQueueAndSchedule();
          } catch (err) { showToast(err.message, "error"); }
        });
        recEl.appendChild(row);
      });
    }
  }

  if ($("scheduleServerClock")) $("scheduleServerClock").innerText = s.server_time_ist || "--";
  const schedListEl = $("scheduledJobsList");
  if (schedListEl) {
    const jobs = Array.isArray(s.scheduled_jobs) ? s.scheduled_jobs : [];
    schedListEl.innerHTML = "";
    if (!jobs.length) {
      schedListEl.innerHTML = `<div class="py-4 text-center text-xs text-zinc-500 font-mono">No scheduled posts yet.</div>`;
    } else {
      jobs.forEach((sj) => {
        const isOpen = sj.status === "scheduled";
        const badgeCls = isOpen
          ? "bg-amber-500/10 text-amber-400 border-amber-500/25"
          : (sj.status === "enqueued" ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/25" : "bg-[#18181b] text-zinc-400 border-white/[0.08]");
        const row = document.createElement("div");
        row.className = "p-3 rounded-lg bg-[#0d0d10] border border-white/[0.08] flex flex-col sm:flex-row sm:items-center justify-between gap-2.5";
        row.innerHTML = `
          <div class="min-w-0 space-y-0.5">
            <div class="flex items-center gap-2 flex-wrap">
              <span class="px-1.5 py-0.5 rounded border font-mono text-[10px] uppercase ${badgeCls}">${escapeHtml(sj.status)}</span>
              <span class="text-xs font-medium text-zinc-100 truncate">${escapeHtml(sj.topic)}</span>
            </div>
            <div class="text-[11px] font-mono tabular text-zinc-500">${escapeHtml(sj.channel_name)} • ${escapeHtml(sj.run_at_ist_label || sj.run_at_iso)}</div>
          </div>
          ${isOpen ? `
            <div class="flex items-center gap-1.5 shrink-0">
              <button type="button" class="btn-sched-run studio-btn-primary px-2.5 py-1 text-[11px]">Run Now</button>
              <button type="button" class="btn-sched-cancel studio-btn-ghost px-2.5 py-1 text-[11px] text-rose-400">Cancel</button>
            </div>
          ` : ""}
        `;
        row.querySelector(".btn-sched-run")?.addEventListener("click", async () => {
          try {
            await apiJson(`/api/schedule/run-now/${encodeURIComponent(sj.id)}`, { method: "POST" });
            showToast("Moved into render queue");
            refreshQueueAndSchedule();
          } catch (err) { showToast(err.message, "error"); }
        });
        row.querySelector(".btn-sched-cancel")?.addEventListener("click", async () => {
          try {
            await apiJson(`/api/schedule/cancel/${encodeURIComponent(sj.id)}`, { method: "POST" });
            showToast("Cancelled scheduled post");
            refreshQueueAndSchedule();
          } catch (err) { showToast(err.message, "error"); }
        });
        schedListEl.appendChild(row);
      });
    }
  }

  const apEl = $("autopilotRulesList");
  if (apEl) {
    const rules = Array.isArray(s.autopilot_rules) ? s.autopilot_rules : [];
    const catOpts = TREND_CATEGORIES.filter((c) => c.id !== "all");
    apEl.innerHTML = "";
    rules.forEach((rule) => {
      const catLabel = getCategoryLabel(rule.category);
      const subLabel = getSubcategoryLabel(rule.category, rule.subcategory);
      const card = document.createElement("div");
      card.className = "p-4 rounded-xl bg-[#0d0d10] border border-white/[0.08] space-y-3";
      card.innerHTML = `
        <div class="flex items-start justify-between gap-2">
          <div class="min-w-0">
            <div class="text-xs font-semibold text-zinc-100 truncate">${escapeHtml(rule.channel_name)}</div>
            <div class="text-[11px] text-zinc-400 mt-0.5">Daily <span class="font-mono tabular text-zinc-200">${escapeHtml(rule.daily_time_ist)} IST</span> → ${escapeHtml(catLabel)} / ${escapeHtml(subLabel)}</div>
          </div>
          <button type="button" class="btn-ap-toggle px-2.5 py-1 rounded text-[10px] font-mono border shrink-0 ${rule.enabled ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30" : "bg-[#18181b] text-zinc-400 border-white/[0.08]"}">
            ${rule.enabled ? "ON" : "OFF"}
          </button>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs">
          <select class="ap-cat studio-input px-2.5 py-1.5 text-[11px] cursor-pointer">
            ${catOpts.map((c) => `<option value="${escapeHtml(c.id)}" ${c.id === rule.category ? "selected" : ""}>${escapeHtml(c.label)}</option>`).join("")}
          </select>
          <select class="ap-sub studio-input px-2.5 py-1.5 text-[11px] cursor-pointer"></select>
          <input type="time" class="ap-time studio-input px-2.5 py-1.5 text-[11px] font-mono tabular" value="${escapeHtml(rule.daily_time_ist || "18:00")}">
        </div>
        <div class="flex items-center justify-between text-[11px] text-zinc-500 font-mono">
          <span>${rule.last_run_date ? `Last run: ${escapeHtml(rule.last_run_date)}` : "Waiting for IST slot"}</span>
          <button type="button" class="btn-ap-save text-zinc-200 hover:text-white font-medium">Save Rule</button>
        </div>
      `;

      const catSel = card.querySelector(".ap-cat");
      const subSel = card.querySelector(".ap-sub");
      populateSubcategorySelect(subSel, catSel.value, rule.subcategory);
      catSel.onchange = () => populateSubcategorySelect(subSel, catSel.value, "all");

      const saveRule = async (enabledVal) => {
        try {
          await apiJson("/api/schedule/autopilot", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              channel_id: rule.channel_id,
              category: catSel.value,
              subcategory: subSel.value || "all",
              daily_time_ist: card.querySelector(".ap-time").value || "18:00",
              enabled: enabledVal,
            }),
          });
          showToast(`Auto-Pilot ${enabledVal ? "enabled" : "paused"} for ${rule.channel_name}`);
          refreshQueueAndSchedule();
        } catch (err) { showToast(err.message, "error"); }
      };

      card.querySelector(".btn-ap-toggle").onclick = () => saveRule(!rule.enabled);
      card.querySelector(".btn-ap-save").onclick = () => saveRule(rule.enabled);
      apEl.appendChild(card);
    });
  }
}

// ============================================================================
// LIBRARY
// ============================================================================
function extractSocialPackText(task) {
  const sp = task?.research_notes?.social_pack || {};
  const title = sp.viral_title || task.topic || "Empire Documentary Short";
  const desc = sp.description || task.hook || "";
  const tags = Array.isArray(sp.hashtags) ? sp.hashtags.join(" ") : (sp.hashtags || "#Shorts #Reels");
  return [title, desc, tags].filter(Boolean).join("\n\n");
}

async function loadVideoLibrary() {
  try {
    const data = await apiJson("/api/pipeline/tasks");
    const raw = Array.isArray(data) ? data : (data.tasks || []);
    allLibraryTasks = raw.filter((t) => t.video_path && String(t.video_path).trim() !== "");
    renderVideoLibraryGrid();
  } catch (err) {
    console.error("Library load failed:", err);
  }
}

function renderVideoLibraryGrid() {
  const grid = $("videoLibraryGrid");
  if (!grid) return;
  const search = ($("librarySearchInput")?.value || "").trim().toLowerCase();
  const chFilter = $("libraryChannelFilter")?.value || "ALL";
  const stFilter = $("libraryStatusFilter")?.value || "ALL";
  const chMap = Object.fromEntries(channels.map((c) => [c.channel_id, c.name]));

  const filtered = allLibraryTasks.filter((t) => {
    if (chFilter !== "ALL" && t.channel_id !== chFilter) return false;
    const st = String(t.stage || "ready").toLowerCase();
    const normSt = st === "published" ? "posted" : st;
    if (stFilter !== "ALL" && normSt !== stFilter) return false;
    if (search && !String(t.topic || "").toLowerCase().includes(search)) return false;
    return true;
  });

  if ($("libraryTotalCount")) $("libraryTotalCount").innerText = `${filtered.length} Videos`;
  grid.innerHTML = "";
  if (!filtered.length) {
    grid.innerHTML = `<div class="col-span-full py-12 text-center text-zinc-500 text-xs font-mono">No matching videos in library.</div>`;
    return;
  }

  filtered.forEach((t) => {
    const card = document.createElement("div");
    card.className = "studio-panel studio-panel-interactive p-3.5 flex flex-col justify-between gap-3";
    const thumbUrl = `/api/storage/task-media/${encodeURIComponent(t.task_id)}_thumb.jpg`;
    const mp4Url = `/api/storage/task-media/${encodeURIComponent(t.task_id)}.mp4`;
    const qaScore = t.audit?.overall_score != null ? Math.round(t.audit.overall_score) : (t.virality_score != null ? Math.round(t.virality_score) : "--");
    const virScore = t.virality_score != null ? Math.round(t.virality_score) : "--";
    const dur = t.duration_sec ? `${t.duration_sec}s` : "--";
    const st = String(t.stage || "ready").toLowerCase();
    const stLabel = st === "posted" || st === "published" ? "POSTED" : (st === "scheduled" ? "SCHEDULED" : "READY");

    card.innerHTML = `
      <div class="space-y-2.5">
        <div class="lib-preview w-full h-48 rounded-lg overflow-hidden bg-black relative flex items-center justify-center cursor-pointer border border-white/[0.06]">
          <img src="${thumbUrl}" onerror="this.style.display='none';" class="w-full h-full object-cover">
          <div class="absolute inset-0 bg-black/35 flex items-center justify-center opacity-0 hover:opacity-100 transition">
            <span class="w-10 h-10 rounded-full bg-zinc-900/80 border border-white/20 flex items-center justify-center text-zinc-100 text-sm">▶</span>
          </div>
          <span class="absolute top-2 left-2 px-1.5 py-0.5 rounded bg-black/80 text-[10px] font-mono tabular text-emerald-400">QA ${qaScore} • Vir ${virScore}</span>
          <span class="absolute top-2 right-2 px-1.5 py-0.5 rounded bg-black/80 text-[9px] font-mono text-zinc-300">${stLabel}</span>
          <span class="absolute bottom-2 right-2 px-1.5 py-0.5 rounded bg-black/80 text-[10px] font-mono tabular text-zinc-200">${dur}</span>
        </div>
        <div>
          <div class="font-medium text-xs text-zinc-100 line-clamp-2 leading-snug">${escapeHtml(t.topic || "Documentary Short")}</div>
          <div class="text-[11px] text-zinc-500 mt-1 font-mono truncate">${escapeHtml(chMap[t.channel_id] || t.channel_id || "")}</div>
        </div>
      </div>
      <div class="flex items-center gap-1.5 pt-2.5 border-t border-white/[0.06]">
        <button type="button" class="btn-lib-copy studio-btn-secondary flex-1 py-1.5 text-[11px]">Copy Social</button>
        <a href="${mp4Url}" download class="studio-btn-primary px-3 py-1.5 text-[11px]">MP4 ↓</a>
      </div>
    `;

    card.querySelector(".lib-preview").onclick = () => openVideoModal(t.task_id, t.topic);
    const copyBtn = card.querySelector(".btn-lib-copy");
    copyBtn.onclick = () => {
      navigator.clipboard.writeText(extractSocialPackText(t));
      copyBtn.innerText = "Copied ✓";
      setTimeout(() => { copyBtn.innerText = "Copy Social"; }, 1600);
    };
    grid.appendChild(card);
  });
}

function openVideoModal(taskId, title) {
  const mp4Url = `/api/storage/task-media/${encodeURIComponent(taskId)}.mp4`;
  if ($("modalVideoPlayer")) {
    $("modalVideoPlayer").src = mp4Url;
    $("modalVideoPlayer").play().catch(() => {});
  }
  if ($("modalVideoTitle")) $("modalVideoTitle").innerText = title || "Master Video";
  if ($("modalVideoDownload")) $("modalVideoDownload").href = mp4Url;
  $("videoModal")?.classList.remove("hidden");
}

// ============================================================================
// SETTINGS
// ============================================================================
let currentSettings = { sandbox_mode: true, kill_switch_active: false };

async function loadStudioPreferences() {
  try {
    const p = await apiJson("/api/settings/preferences");
    studioPreferences = p;
    if ($("prefDefaultLanguage")) $("prefDefaultLanguage").value = p.default_language || "Hinglish";
    if ($("prefTargetDuration")) $("prefTargetDuration").value = p.target_duration || "45-55s";
    if ($("prefVoicePace")) $("prefVoicePace").value = p.voice_pace || "Energetic +15%";
    if ($("prefSubtitleStyle")) $("prefSubtitleStyle").value = p.subtitle_style || "Bold Kinetic";
    if ($("prefWatermark")) $("prefWatermark").value = p.default_watermark || "@EmpireStudio";
    if ($("prefTimezone")) $("prefTimezone").value = p.default_timezone || "IST +05:30";
    if ($("prefAutopilotGlobal")) $("prefAutopilotGlobal").checked = Boolean(p.autopilot_global_enabled);
    if ($("prefMaxDailyRenders")) $("prefMaxDailyRenders").value = String(p.max_daily_renders || 12);
    if ($("prefAutoCleanup")) $("prefAutoCleanup").checked = Boolean(p.auto_cleanup_temp);
    renderStudioDefaultsBanner();
  } catch (err) {
    console.warn("Studio preferences load notice:", err);
  }
}

async function saveStudioPreferences() {
  try {
    const data = await apiJson("/api/settings/preferences", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        default_language: $("prefDefaultLanguage")?.value || "Hinglish",
        target_duration: $("prefTargetDuration")?.value || "45-55s",
        voice_pace: $("prefVoicePace")?.value || "Energetic +15%",
        subtitle_style: $("prefSubtitleStyle")?.value || "Bold Kinetic",
        default_watermark: ($("prefWatermark")?.value || "").trim(),
        default_timezone: $("prefTimezone")?.value || "IST +05:30",
        autopilot_global_enabled: Boolean($("prefAutopilotGlobal")?.checked),
        max_daily_renders: Number($("prefMaxDailyRenders")?.value || 12),
        auto_cleanup_temp: Boolean($("prefAutoCleanup")?.checked),
      }),
    });
    studioPreferences = data.preferences || data;
    renderStudioDefaultsBanner();
    showToast("Studio preferences saved & synced");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function loadSettings() {
  try {
    loadStudioPreferences();
    refreshKaggleWorkerStatus();
    const data = await apiJson("/api/supervisor/status");
    currentSettings.sandbox_mode = Boolean(data.sandbox_mode);
    currentSettings.kill_switch_active = Boolean(data.kill_switch_active);
    updateSettingsUI();
  } catch (err) {
    console.error("Failed loading settings:", err);
  }
}

function updateKaggleWorkerUI(data) {
  const online = Boolean(data?.online);
  const url = data?.worker_url || "";
  const health = data?.health || {};

  if ($("inputKaggleWorkerUrl") && url && !$("inputKaggleWorkerUrl").value) {
    $("inputKaggleWorkerUrl").value = url;
  }

  if ($("sidebarKaggleDot") && $("sidebarKaggleStatus")) {
    $("sidebarKaggleDot").className = online ? "w-1.5 h-1.5 rounded-full dot-live" : "w-1.5 h-1.5 rounded-full bg-rose-500";
    $("sidebarKaggleStatus").innerText = online ? "ONLINE" : "OFFLINE";
    $("sidebarKaggleStatus").className = online ? "font-mono text-[10px] text-emerald-400" : "font-mono text-[10px] text-zinc-500";
  }

  if ($("kaggleWorkerStatusBadge")) {
    $("kaggleWorkerStatusBadge").innerText = online ? (health.gpu_summary || "ONLINE") : "OFFLINE";
    $("kaggleWorkerStatusBadge").className = online
      ? "ml-auto mr-2 px-2 py-0.5 rounded text-[10px] font-mono bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
      : "ml-auto mr-2 px-2 py-0.5 rounded text-[10px] font-mono bg-[#18181b] text-zinc-400 border border-white/[0.08]";
  }

  if ($("kaggleWorkerHealthDetails")) {
    $("kaggleWorkerHealthDetails").innerText = online
      ? `Connected: ${url} | VRAM: ${health.vram_free_gb || 28}GB / ${health.vram_total_gb || 32}GB`
      : (url ? `Unreachable (${url}): local CPU fallback active.` : "No tunnel configured. Local photos & Edge-TTS active.");
  }
}

async function refreshKaggleWorkerStatus() {
  try {
    updateKaggleWorkerUI(await apiJson("/api/kaggle/worker"));
  } catch {
    updateKaggleWorkerUI({ online: false });
  }
}

async function testKaggleWorkerConnection() {
  const btn = $("btnTestKaggleWorker");
  const url = ($("inputKaggleWorkerUrl")?.value || "").trim();
  if (btn) btn.disabled = true;
  try {
    const res = await apiJson("/api/kaggle/test-worker", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ worker_url: url }),
    });
    updateKaggleWorkerUI(res);
    showToast(res.online ? "Kaggle GPU Connected" : "Kaggle GPU Offline", res.online ? "success" : "error");
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    if (btn) btn.disabled = false;
  }
}

function updateSettingsUI() {
  const sb = $("btnToggleSandbox");
  if (sb) {
    sb.innerText = currentSettings.sandbox_mode ? "ACTIVE" : "DISABLED";
    sb.className = currentSettings.sandbox_mode
      ? "px-3 py-1.5 rounded-lg bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 font-mono text-[11px] font-medium"
      : "px-3 py-1.5 rounded-lg bg-[#18181b] text-zinc-400 border border-white/[0.10] font-mono text-[11px] font-medium";
  }
  const ks = $("btnToggleKillSwitch");
  if (ks) {
    ks.innerText = currentSettings.kill_switch_active ? "ACTIVE" : "OFF";
    ks.className = currentSettings.kill_switch_active
      ? "px-3 py-1.5 rounded-lg bg-rose-500/10 text-rose-400 border border-rose-500/30 font-mono text-[11px] font-medium"
      : "px-3 py-1.5 rounded-lg bg-[#18181b] text-zinc-300 border border-white/[0.10] font-mono text-[11px] font-medium";
  }
}

async function toggleSandbox() {
  try {
    const data = await apiJson("/api/supervisor/toggle-sandbox", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enabled: !currentSettings.sandbox_mode }),
    });
    currentSettings.sandbox_mode = Boolean(data.sandbox_mode);
    updateSettingsUI();
  } catch (err) { showToast(err.message, "error"); }
}

async function toggleKillSwitch() {
  try {
    const data = await apiJson("/api/supervisor/toggle-kill-switch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enabled: !currentSettings.kill_switch_active }),
    });
    currentSettings.kill_switch_active = Boolean(data.kill_switch);
    updateSettingsUI();
  } catch (err) { showToast(err.message, "error"); }
}

async function purgeCachesFromSettings() {
  const btn = $("btnPurgeCachesSettings");
  const out = $("purgeCacheResultText");
  if (btn) btn.disabled = true;
  try {
    const data = await apiJson("/api/storage/purge-caches", { method: "POST" });
    if (out) {
      out.classList.remove("hidden");
      out.innerText = `Cleared ${data.deleted_files ?? 0} files (${data.freed_mb ?? 0} MB freed).`;
    }
    showToast(`Cleared ${data.deleted_files ?? 0} cached files`);
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    if (btn) btn.disabled = false;
  }
}

// ============================================================================
// PHASE 4: ENGINE HEALTH & 1-UNIT BLOCK TESTER
// ============================================================================
async function loadEngineHealthStatus() {
  const grid = $("engineHealthGrid");
  const updated = $("engineHealthUpdatedText");
  const btn = $("btnRefreshEngineHealth");
  if (!grid) return;
  if (btn) btn.disabled = true;
  try {
    const data = await apiJson("/api/health/engines");
    const order = ["research", "tts", "block_a_media", "block_b_map", "block_c_t2v_gpu", "remotion"];
    grid.innerHTML = order
      .map((key) => {
        const eng = data.engines?.[key] || data[key] || { status: "OFFLINE", online: false, label: key, details: "Unavailable" };
        const isOn = Boolean(eng.online);
        const badgeCls = isOn
          ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30"
          : "bg-rose-500/15 text-rose-400 border-rose-500/30";
        return `
          <div class="p-3.5 rounded-xl bg-[#0d0d10] border border-white/[0.08] space-y-2">
            <div class="flex items-center justify-between gap-2">
              <span class="text-xs font-medium text-zinc-100 truncate">${escapeHtml(eng.label || key)}</span>
              <span class="px-2 py-0.5 rounded border text-[10px] font-mono ${badgeCls}">${escapeHtml(eng.status || (isOn ? "ONLINE" : "OFFLINE"))}</span>
            </div>
            <div class="text-[11px] font-mono text-zinc-400 break-words">${escapeHtml(eng.details || "")}</div>
          </div>
        `;
      })
      .join("");
    if (updated && data.checked_at) {
      updated.innerText = `Last checked: ${data.checked_at}`;
    }
  } catch (err) {
    grid.innerHTML = `<div class="col-span-full text-xs text-rose-400 font-mono">Failed to query /api/health/engines: ${escapeHtml(err.message)}</div>`;
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function runBlockUnitTest(block) {
  const inputMap = {
    research: { inId: "testInputResearch", outId: "testResultResearch" },
    tts: { inId: "testInputTts", outId: "testResultTts" },
    map: { inId: "testInputMap", outId: "testResultMap" },
    t2v: { inId: "testInputT2v", outId: "testResultT2v" },
  };
  const cfg = inputMap[block];
  if (!cfg) return;
  const outEl = $(cfg.outId);
  const sampleInput = ($(cfg.inId)?.value || "").trim();
  const btn = document.querySelector(`.btn-run-block-test[data-block="${block}"]`);
  if (btn) btn.disabled = true;
  if (outEl) {
    outEl.classList.remove("hidden");
    outEl.innerHTML = `<div class="text-zinc-400 font-mono">Running isolated ${escapeHtml(block)} test...</div>`;
  }
  try {
    const res = await apiJson("/api/test-block", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ block, sample_input: sampleInput }),
    });
    if (!outEl) return;

    if (!res.ok) {
      const msg = res.error || res.message || res.status || "Block test failed";
      const extra = res.normalized_text ? `<div class="text-zinc-400 mt-1">Normalized: <span class="text-zinc-200">${escapeHtml(res.normalized_text)}</span></div>` : "";
      outEl.innerHTML = `<div class="text-rose-400 font-mono">${escapeHtml(msg)}</div>${extra}`;
      return;
    }

    if (block === "research") {
      const beatsHtml = (res.sample_beats || [])
        .map(
          (b, i) => `
          <div class="p-2 rounded bg-[#0b0b0e] border border-white/[0.06]">
            <div class="text-zinc-100 font-medium">Beat ${i + 1}: ${escapeHtml(b.headline || b.entity || "")} (${escapeHtml(b.year || "N/A")})</div>
            <div class="text-zinc-400 mt-0.5">${escapeHtml(b.fact || "")}</div>
          </div>`
        )
        .join("");
      outEl.innerHTML = `
        <div class="text-emerald-400 font-mono">Sources: ${res.source_count ?? 0} • Facts: ${res.fact_count ?? 0} (${res.elapsed_sec ?? 0}s)</div>
        ${beatsHtml || '<div class="text-zinc-400">No structured facts returned.</div>'}
      `;
    } else if (block === "tts") {
      const audioTag = res.audio_url
        ? `<audio controls class="w-full h-8 mt-1" src="${escapeHtml(res.audio_url)}"></audio>`
        : "";
      outEl.innerHTML = `
        <div class="text-emerald-400 font-mono">Synthesized ${res.duration_sec ?? 0}s (${escapeHtml(res.provider || "edge-tts")})</div>
        <div class="text-zinc-300">Normalized: ${escapeHtml(res.normalized_text || "")}</div>
        ${audioTag}
      `;
    } else if (block === "map") {
      const imgTag = res.preview_url
        ? `<img src="${escapeHtml(res.preview_url)}" alt="Map preview" class="w-40 rounded-lg border border-white/[0.10] mt-1">`
        : "";
      outEl.innerHTML = `
        <div class="text-emerald-400 font-mono">${escapeHtml(res.title || "Map Rendered")} • Markers: ${escapeHtml((res.markers || []).join(", "))}</div>
        ${imgTag}
      `;
    } else if (block === "t2v") {
      const vidTag = res.video_url
        ? `<video controls autoplay loop muted playsinline class="w-40 rounded-lg border border-white/[0.10] mt-1" src="${escapeHtml(res.video_url)}"></video>`
        : "";
      outEl.innerHTML = `
        <div class="text-emerald-400 font-mono">OK (${escapeHtml(res.provider || "")} • ${escapeHtml(res.engine_used || "")})</div>
        ${vidTag}
      `;
    }
  } catch (err) {
    if (outEl) {
      outEl.innerHTML = `<div class="text-rose-400 font-mono">Error: ${escapeHtml(err.message)}</div>`;
    }
  } finally {
    if (btn) btn.disabled = false;
  }
}

// ============================================================================
// PHASE 5: PUBLISH & ANALYTICS FEEDBACK LOOP
// ============================================================================
async function syncSelectedChannelAnalytics() {
  const chSel = $("paChannelSelect")?.value || "ALL";
  const cid = chSel && chSel !== "ALL" ? chSel : (activeChannelId || "channel_01");
  const btn = $("btnSyncChannelAnalytics");
  if (btn) btn.disabled = true;
  try {
    const res = await apiJson(`/api/analytics/sync/${encodeURIComponent(cid)}`, { method: "POST" });
    showToast(
      res.synced_count > 0
        ? `Synced ${res.synced_count} YouTube analytics rows`
        : (res.reason || "Analytics sync completed"),
      res.synced_count > 0 ? "success" : "info",
    );
    await loadPublishAndAnalyticsTab();
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function loadPublishAndAnalyticsTab() {
  const chSelect = $("paChannelSelect");
  if (chSelect) {
    const curVal = chSelect.value || "ALL";
    const chOpts = channels
      .map((c) => `<option value="${escapeHtml(c.channel_id)}">${escapeHtml(c.name)}</option>`)
      .join("");
    chSelect.innerHTML = `<option value="ALL">All Channels</option>${chOpts}`;
    chSelect.value = channels.some((c) => c.channel_id === curVal) ? curVal : "ALL";
  }

  const cidFilter = chSelect?.value || "ALL";
  const targetCid = cidFilter !== "ALL" ? cidFilter : (activeChannelId || "channel_01");

  try {
    const [sumData, chRules, pubData] = await Promise.all([
      apiJson(`/api/analytics/summary?channel_id=${encodeURIComponent(cidFilter)}`),
      apiJson(`/api/analytics/channel/${encodeURIComponent(targetCid)}`),
      apiJson(`/api/publish/list?channel_id=${encodeURIComponent(cidFilter)}`),
    ]);

    const ov = sumData.overall || {};
    if ($("paTotalViews")) $("paTotalViews").innerText = Number(ov.total_views || 0).toLocaleString();
    if ($("paAvgRetention")) $("paAvgRetention").innerText = `${Number(ov.avg_retention_pct || 0).toFixed(1)}%`;
    const topV = ov.top_video || chRules.top_video;
    if ($("paTopVideo")) {
      $("paTopVideo").innerText = topV && topV.topic
        ? `${topV.topic} (${Number(topV.views || 0).toLocaleString()} views • ${Number(topV.average_view_percentage || 0).toFixed(1)}%)`
        : "No analytics synced yet";
    }

    const rulesEl = $("paOptimizationRulesPanel");
    if (rulesEl) {
      const hookStyles = (chRules.winning_hook_styles || []).join(", ") || "Pending data";
      const angles = (chRules.top_angles || []).join(", ") || "Pending data";
      const avoid = (chRules.avoid_topics || []).join(", ") || "None flagged";
      rulesEl.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="text-[11px] font-semibold text-zinc-200">Active AI Feedback Rules Guiding Research Brain (${escapeHtml(targetCid)})</div>
          <span class="px-2 py-0.5 rounded text-[10px] font-mono ${chRules.rules_active ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/25" : "bg-[#18181b] text-zinc-400 border border-white/[0.08]"}">
            ${chRules.rules_active ? `${chRules.sample_count} VIDEOS ANALYZED` : "WARMING UP"}
          </span>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2 pt-1 text-[11px]">
          <div class="p-2 rounded bg-[#09090b] border border-white/[0.06]"><span class="text-zinc-500 block text-[10px]">Winning Hooks</span><span class="text-zinc-200 font-mono">${escapeHtml(hookStyles)}</span></div>
          <div class="p-2 rounded bg-[#09090b] border border-white/[0.06]"><span class="text-zinc-500 block text-[10px]">Optimal Duration</span><span class="text-zinc-200 font-mono">${escapeHtml(String(chRules.optimal_duration_sec || 45))}s</span></div>
          <div class="p-2 rounded bg-[#09090b] border border-white/[0.06]"><span class="text-zinc-500 block text-[10px]">Top Niche Angles</span><span class="text-zinc-200 font-mono">${escapeHtml(angles)}</span></div>
          <div class="p-2 rounded bg-[#09090b] border border-white/[0.06]"><span class="text-zinc-500 block text-[10px]">Avoid Weak Angles</span><span class="text-rose-300 font-mono">${escapeHtml(avoid)}</span></div>
        </div>
        <div class="text-[11px] font-mono text-zinc-400 pt-1">${escapeHtml(chRules.prompt_guidance || "")}</div>
      `;
    }

    const pkgs = pubData.packages || [];
    if ($("paPackagesCount")) $("paPackagesCount").innerText = `${pkgs.length} Video${pkgs.length === 1 ? "" : "s"}`;
    const listEl = $("paPublishList");
    if (!listEl) return;

    if (!pkgs.length) {
      listEl.innerHTML = `<div class="py-8 text-center text-xs text-zinc-500 font-mono">No completed videos packaged yet. Generate a video in Studio to auto-package SEO metadata.</div>`;
      return;
    }

    listEl.innerHTML = "";
    pkgs.forEach((p) => {
      const card = document.createElement("div");
      card.className = "p-4 rounded-xl bg-[#0d0d10] border border-white/[0.08] grid grid-cols-1 md:grid-cols-12 gap-4 text-xs";
      const st = String(p.upload_status || "READY_FOR_UPLOAD");
      const stCls = st === "PUBLISHED"
        ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30"
        : st === "SCHEDULED"
        ? "bg-amber-500/15 text-amber-300 border-amber-500/30"
        : st === "BLOCKED_AUDIT_FAILED"
        ? "bg-rose-500/15 text-rose-400 border-rose-500/30"
        : "bg-[#18181b] text-zinc-200 border-white/[0.10]";
      card.innerHTML = `
        <div class="md:col-span-3 flex flex-col gap-2">
          <div class="w-full h-44 rounded-lg overflow-hidden bg-black border border-white/[0.08] relative flex items-center justify-center">
            ${p.thumbnail_url ? `<img src="${escapeHtml(p.thumbnail_url)}" onerror="this.style.display='none';" class="w-full h-full object-cover">` : `<span class="text-[11px] font-mono text-zinc-500">9:16 Preview</span>`}
            <span class="absolute top-2 left-2 px-1.5 py-0.5 rounded bg-black/80 text-[10px] font-mono ${p.post_render_audit === "PASS" ? "text-emerald-400" : "text-rose-400"}">Audit: ${escapeHtml(p.post_render_audit || "UNKNOWN")}</span>
          </div>
          ${p.video_url ? `<a href="${escapeHtml(p.video_url)}" download class="studio-btn-secondary py-1.5 text-[11px] text-center">Download MP4 ↓</a>` : ""}
        </div>

        <div class="md:col-span-9 space-y-2.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="font-mono text-[11px] text-zinc-400">${escapeHtml(p.channel_name || p.channel_id)} • ${escapeHtml(p.task_id)}</span>
            <span class="px-2 py-0.5 rounded border text-[10px] font-mono ${stCls}">${escapeHtml(st)}</span>
          </div>

          <div>
            <div class="flex items-center justify-between mb-1">
              <label class="text-[10px] uppercase tracking-wider text-zinc-500">SEO Shorts Title (&lt;= 60 chars)</label>
              <span class="pa-title-len text-[10px] font-mono text-zinc-400">${(p.title || "").length}/60</span>
            </div>
            <input type="text" maxlength="60" class="pa-title studio-input w-full px-3 py-1.5 text-xs" value="${escapeHtml(p.title || "")}">
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div>
              <label class="block text-[10px] uppercase tracking-wider text-zinc-500 mb-1">Description + #Shorts</label>
              <textarea class="pa-desc studio-input w-full p-2 text-xs h-20 resize-none">${escapeHtml(p.description || "")}</textarea>
            </div>
            <div class="space-y-2">
              <div>
                <label class="block text-[10px] uppercase tracking-wider text-zinc-500 mb-1">Focused Tags</label>
                <textarea class="pa-tags studio-input w-full p-2 text-xs font-mono h-12 resize-none">${escapeHtml(p.tags_text || (p.tags || []).join(", "))}</textarea>
              </div>
              <div class="grid grid-cols-2 gap-2">
                <select class="pa-privacy studio-input px-2 py-1 text-[11px] cursor-pointer">
                  <option value="public" ${p.privacy_status === "public" ? "selected" : ""}>Public</option>
                  <option value="unlisted" ${p.privacy_status === "unlisted" ? "selected" : ""}>Unlisted</option>
                  <option value="private" ${p.privacy_status === "private" || !p.privacy_status ? "selected" : ""}>Private</option>
                </select>
                <input type="datetime-local" class="pa-sched studio-input px-2 py-1 text-[10px] font-mono">
              </div>
            </div>
          </div>

          ${p.youtube_url ? `<div class="text-[11px] font-mono text-emerald-400 truncate">YouTube: <a href="${escapeHtml(p.youtube_url)}" target="_blank" rel="noopener" class="underline">${escapeHtml(p.youtube_url)}</a></div>` : ""}

          <div class="flex flex-wrap items-center gap-2 pt-1">
            <button type="button" class="btn-pa-save studio-btn-secondary px-3 py-1.5 text-[11px]">Save Metadata</button>
            <button type="button" class="btn-pa-schedule studio-btn-secondary px-3 py-1.5 text-[11px]">Schedule Drop</button>
            <button type="button" class="btn-pa-publish studio-btn-primary px-3.5 py-1.5 text-[11px] ml-auto">Publish Now ↗</button>
          </div>
        </div>
      `;

      const titleIn = card.querySelector(".pa-title");
      const lenLbl = card.querySelector(".pa-title-len");
      titleIn?.addEventListener("input", () => {
        if (lenLbl) lenLbl.innerText = `${titleIn.value.length}/60`;
      });

      card.querySelector(".btn-pa-save").onclick = async () => {
        try {
          await apiJson(`/api/publish/package/${encodeURIComponent(p.task_id)}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              title: titleIn?.value || "",
              description: card.querySelector(".pa-desc")?.value || "",
              tags: card.querySelector(".pa-tags")?.value || "",
              privacy_status: card.querySelector(".pa-privacy")?.value || "private",
            }),
          });
          showToast("Saved SEO publish package");
        } catch (err) {
          showToast(err.message, "error");
        }
      };

      const doUpload = async (useSchedule = false) => {
        const dtRaw = (card.querySelector(".pa-sched")?.value || "").trim();
        const pubAt = useSchedule && dtRaw ? `${dtRaw}:00+05:30` : undefined;
        if (useSchedule && !dtRaw) {
          showToast("Pick a schedule date/time first", "error");
          return;
        }
        try {
          const res = await apiJson(`/api/publish/upload/${encodeURIComponent(p.task_id)}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              title: titleIn?.value || "",
              description: card.querySelector(".pa-desc")?.value || "",
              tags: card.querySelector(".pa-tags")?.value || "",
              privacy_status: card.querySelector(".pa-privacy")?.value || "public",
              publish_at: pubAt,
            }),
          });
          showToast(
            res.dry_run
              ? (res.message || "Saved as READY_FOR_UPLOAD (OAuth not connected)")
              : `Published: ${res.youtube_url || res.status}`,
            res.ok ? "success" : "error",
          );
          loadPublishAndAnalyticsTab();
        } catch (err) {
          showToast(err.message, "error");
        }
      };

      card.querySelector(".btn-pa-publish").onclick = () => doUpload(false);
      card.querySelector(".btn-pa-schedule").onclick = () => doUpload(true);
      listEl.appendChild(card);
    });
  } catch (err) {
    showToast(`Failed loading Publish & Analytics: ${err.message}`, "error");
  }
}
