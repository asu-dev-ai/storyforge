(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);

  /* ================================================================
   * Constants & state
   * ================================================================ */

  const DURATIONS = [
    { label: "30s", sec: 30 },
    { label: "45s", sec: 45 },
    { label: "1m", sec: 60 },
    { label: "2m", sec: 120 },
    { label: "3m", sec: 180 },
    { label: "4m", sec: 240 },
    { label: "5m", sec: 300 },
    { label: "6m", sec: 360 },
    { label: "7m", sec: 420 },
    { label: "8m", sec: 480 },
    { label: "9m", sec: 540 },
    { label: "10m", sec: 600 },
    { label: "15m", sec: 900 },
    { label: "20m", sec: 1200 },
  ];

  const STEPS = [
    { n: 1, label: "Idea" },
    { n: 2, label: "Duration" },
    { n: 3, label: "Category" },
    { n: 4, label: "Style" },
    { n: 5, label: "Format" },
    { n: 6, label: "Voice" },
  ];

  const TABS = ["overview", "script", "scenes", "seo", "voice", "thumb", "raw"];

  const state = {
    step: 1,
    maxStep: 1,
    durationSec: 60,
    category: null,
    templateVariant: null,
    styleMode: "dynamic",
    aspect: "16:9",
    voice: { language: "english", provider: "fish_audio", voice: "ethan" },
    templates: [],
    templatesLoaded: false,
    health: null,
    plan: null,
    activeTab: "overview",
  };

  /* ================================================================
   * Small helpers
   * ================================================================ */

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])
    );
  }

  let toastTimer = null;
  function toast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
  }

  function humanDuration(sec) {
    if (sec < 60) return `${sec} seconds`;
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return s ? `${sec} seconds (${m}m ${s}s)` : `${sec} seconds (${m} min)`;
  }

  function titleCaseId(id) {
    return String(id || "")
      .split(/[_\s-]+/)
      .filter(Boolean)
      .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
      .join(" ");
  }

  /* ================================================================
   * API layer (same pattern as before: localStorage sf_api_base + ?api=)
   * ================================================================ */

  function getApiBase() {
    const url = new URL(window.location.href);
    const q = url.searchParams.get("api");
    if (q !== null) {
      const v = q.trim().replace(/\/$/, "");
      localStorage.setItem("sf_api_base", v);
      return v;
    }
    return (localStorage.getItem("sf_api_base") || "").trim().replace(/\/$/, "");
  }

  function setApiBase(v) {
    localStorage.setItem("sf_api_base", (v || "").trim().replace(/\/$/, ""));
    updateApiMode();
  }

  function apiUrl(path) {
    const base = getApiBase();
    if (/^https?:\/\//i.test(path)) return path;
    return `${base}${path.startsWith("/") ? path : `/${path}`}`;
  }

  async function api(path, opts = {}) {
    const res = await fetch(apiUrl(path), {
      ...opts,
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    });
    const text = await res.text();
    let data;
    try { data = text ? JSON.parse(text) : null; } catch { data = { raw: text }; }
    if (!res.ok) {
      const err = new Error((data && data.error) || `HTTP ${res.status}`);
      err.status = res.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function updateApiMode() {
    const base = getApiBase();
    const el = $("apiMode");
    el.textContent = base ? `API: ${base}` : "same-origin /api/*";
    el.title = base ? `Cross-origin API base: ${base}` : "Same-origin /api/* (Pages Function proxy)";
  }

  /* ================================================================
   * Health
   * ================================================================ */

  function configuredProviders(health) {
    const list = (health && health.ai && health.ai.providers) || [];
    return list.filter((p) => p && p.configured);
  }

  function updateHealthChip(mode, data, message) {
    const dot = $("healthDot");
    const text = $("healthText");
    if (mode === "loading") {
      dot.className = "dot";
      text.textContent = "Checking API…";
      return;
    }
    if (mode !== "ok") {
      dot.className = "dot err";
      text.textContent = "API unreachable";
      $("healthBtn").title = message || "API unreachable";
      return;
    }
    const storage = (data.storage || "?").toUpperCase();
    const provs = configuredProviders(data);
    const def = data.ai && data.ai.default_provider;
    dot.className = `dot ${provs.length ? "ok" : "warn"}`;
    text.textContent = provs.length
      ? `${storage} · AI ✓ ${def || ""}`.trim()
      : `${storage} · AI not configured`;
    $("healthBtn").title = "Click for worker health details";
  }

  function renderHealthDetail(data) {
    const box = $("healthDetail");
    if (!data) {
      box.innerHTML = '<span class="muted">Health unavailable.</span>';
      return;
    }
    const provs = ((data.ai && data.ai.providers) || [])
      .map(
        (p) => `<div class="kv"><span>${esc(p.provider)}</span>
          <span class="badge ${p.configured ? "ok" : "soon"}">${p.configured ? "configured" : "not configured"}</span></div>`
      )
      .join("");
    const gh = data.github || {};
    box.innerHTML = `
      <div class="kv"><span>Status</span><span class="badge ${data.ok ? "ok" : "soon"}">${data.ok ? "OK" : "error"}</span></div>
      <div class="kv"><span>Storage</span><span>${esc(data.storage || "?")}</span></div>
      <div class="kv"><span>Plan storage</span><span>${esc(data.plan_storage || "?")}</span></div>
      <div class="kv"><span>Default AI provider</span><span>${esc((data.ai && data.ai.default_provider) || "—")}</span></div>
      ${provs}
      ${gh.repo ? `<div class="kv"><span>GitHub repo</span><span>${esc(gh.repo)}</span></div>` : ""}
      ${data.warning ? `<div class="pop-note">${esc(data.warning)}</div>` : ""}
    `;
  }

  async function loadHealth() {
    updateHealthChip("loading");
    try {
      const data = await api("/api/health");
      state.health = data;
      updateHealthChip("ok", data);
      renderHealthDetail(data);
      fillProviderSelect(data);
      renderProviderWarning(data);
    } catch (e) {
      state.health = null;
      updateHealthChip("error", null, e.message);
      $("healthDetail").innerHTML = `<span class="err">${esc(e.message)}</span>
        ${e.data && e.data.hint ? `<div class="pop-note">${esc(e.data.hint)}</div>` : ""}`;
      fillProviderSelect(null);
      renderProviderWarning(null, e.message);
    }
  }

  function renderProviderWarning(health, errMsg) {
    const box = $("providerWarn");
    if (errMsg && !health) {
      box.hidden = false;
      box.className = "error-box err";
      box.innerHTML = `<strong>API unreachable.</strong><span class="sub">${esc(errMsg)}</span>`;
      return;
    }
    const provs = configuredProviders(health || {});
    if (!(health && health.ok) || provs.length) {
      box.hidden = true;
      box.innerHTML = "";
      return;
    }
    box.hidden = false;
    box.className = "error-box";
    box.innerHTML = `<strong>AI provider configured nahi hai.</strong>
      <span class="sub">Generation fail hoga jab tak Worker par AI secret set na ho
      (OPENROUTER_API_KEY / NVIDIA_API_KEY / AI binding / AI_API_KEY+AI_BASE_URL).
      Worker health mein check karo, phir generate karo.</span>`;
  }

  function fillProviderSelect(health) {
    const sel = $("advProvider");
    if (!sel) return;
    const current = sel.value;
    const provs = (health && health.ai && health.ai.providers) || [];
    sel.innerHTML =
      `<option value="">Auto (default)</option>` +
      provs
        .map(
          (p) =>
            `<option value="${esc(p.provider)}"${p.configured ? "" : " disabled"}>${esc(p.provider)}${p.configured ? "" : " — not configured"}</option>`
        )
        .join("");
    sel.value = current;
    const def = health && health.ai && health.ai.default_provider;
    const okList = configuredProviders(health || {});
    $("providerMeta").textContent = health
      ? okList.length
        ? `Configured: ${okList.map((p) => p.provider).join(", ")} · default: ${def || "auto"}`
        : "No AI provider configured on the Worker yet."
      : "Worker health unavailable — provider list not loaded.";
  }

  /* ================================================================
   * Recent plans
   * ================================================================ */

  async function loadPlans() {
    try {
      const data = await api("/api/plans");
      const items = (data && data.items) || [];
      $("plansCount").textContent = String(items.length);
      const list = $("plansList");
      if (!items.length) {
        list.innerHTML = '<span class="muted">No plans yet — generate one first.</span>';
        return;
      }
      list.innerHTML = items
        .slice(0, 20)
        .map((p) => {
          const idea = (p.input && p.input.idea) || "Untitled idea";
          const when = (p.updated_at || p.created_at || "").replace("T", " ").slice(0, 16);
          const prov = (p.provider && p.provider.name) || "";
          return `<button type="button" class="plan-item" data-plan-id="${esc(p.id)}">
            <span class="plan-idea">${esc(String(idea).slice(0, 110))}</span>
            <span class="plan-meta"><span class="pill ${esc(p.status || "draft")}">${esc(p.status || "draft")}</span>
            ${when ? ` · ${esc(when)}` : ""}${prov ? ` · ${esc(prov)}` : ""}</span>
          </button>`;
        })
        .join("");
      list.querySelectorAll("[data-plan-id]").forEach((btn) => {
        btn.addEventListener("click", () => openPlan(btn.getAttribute("data-plan-id")));
      });
    } catch (e) {
      $("plansCount").textContent = "!";
      $("plansList").innerHTML = `<span class="err">${esc(e.message)}</span>`;
    }
  }

  async function openPlan(id) {
    closePopovers();
    try {
      const data = await api(`/api/plans/${encodeURIComponent(id)}`);
      if (!data || !data.plan) throw new Error("Plan not found");
      state.plan = data.plan;
      state.activeTab = "overview";
      showResult();
      toast("Plan loaded");
    } catch (e) {
      toast(`Could not load plan: ${e.message}`);
    }
  }

  /* ================================================================
   * Templates (step 3)
   * ================================================================ */

  async function loadTemplates() {
    const grid = $("categoryGrid");
    try {
      const data = await api("/api/templates");
      const items = (data && data.items) || [];
      state.templates = items;
      state.templatesLoaded = true;
      if (!items.length) {
        grid.innerHTML = '<span class="muted">No templates available — you can still continue without a category.</span>';
        return;
      }
      renderCategories();
    } catch (e) {
      state.templatesLoaded = true;
      state.templates = [];
      grid.innerHTML = `<span class="err">Could not load categories: ${esc(e.message)}</span>
        <span class="muted small"> You can still continue — category will be omitted.</span>`;
    }
  }

  function renderCategories() {
    const grid = $("categoryGrid");
    grid.innerHTML = state.templates
      .map((t) => {
        const selected = state.category === t.id;
        const count = t.variant_count || (t.variant_ids || []).length;
        return `<button type="button" class="card-opt${selected ? " selected" : ""}" data-cat="${esc(t.id)}">
          <span class="tick" aria-hidden="true">&#10003;</span>
          <span class="card-top"><strong>${esc(t.name || titleCaseId(t.id))}</strong>
            ${count ? `<span class="badge accent">${count} variant${count > 1 ? "s" : ""}</span>` : ""}</span>
          <span class="sub">${esc(t.description || "")}</span>
        </button>`;
      })
      .join("");
    grid.querySelectorAll("[data-cat]").forEach((btn) => {
      btn.addEventListener("click", () => selectCategory(btn.getAttribute("data-cat")));
    });
  }

  async function selectCategory(id) {
    const tmpl = state.templates.find((t) => t.id === id);
    state.category = id;
    state.templateVariant = null;
    renderCategories();

    const row = $("variantRow");
    row.hidden = true;
    $("variantChips").innerHTML = "";

    // Best effort: try /api/templates/<id> for richer variant data, fall back to list data.
    let variants = [];
    try {
      const detail = await api(`/api/templates/${encodeURIComponent(id)}`);
      variants = normalizeVariants(detail);
    } catch {
      variants = [];
    }
    if (!variants.length && tmpl) {
      variants = (tmpl.variant_ids || []).map((vid) => ({ id: vid, label: titleCaseId(vid) }));
    }
    if (!variants.length) return;

    const chips = $("variantChips");
    chips.innerHTML =
      `<button type="button" class="chip mini selected" data-variant="">Auto</button>` +
      variants
        .map(
          (v) =>
            `<button type="button" class="chip mini" data-variant="${esc(v.id)}">${esc(v.label)}${
              v.description ? ` <small>${esc(v.description)}</small>` : ""
            }</button>`
        )
        .join("");
    row.hidden = false;

    chips.querySelectorAll("[data-variant]").forEach((btn) => {
      btn.addEventListener("click", () => {
        chips.querySelectorAll("[data-variant]").forEach((b) => b.classList.remove("selected"));
        btn.classList.add("selected");
        state.templateVariant = btn.getAttribute("data-variant") || null;
      });
    });
  }

  function normalizeVariants(detail) {
    if (!detail || typeof detail !== "object") return [];
    const out = [];
    const push = (v) => {
      if (!v) return;
      if (typeof v === "string") out.push({ id: v, label: titleCaseId(v) });
      else if (typeof v === "object" && v.id) out.push({ id: v.id, label: v.name || titleCaseId(v.id), description: v.description || "" });
    };
    (detail.variants || []).forEach(push);
    (detail.items || []).forEach(push);
    (detail.variant_ids || []).forEach(push);
    return out;
  }

  /* ================================================================
   * Wizard navigation
   * ================================================================ */

  function renderStepper() {
    $("stepper").innerHTML = STEPS.map((s) => {
      const cls = s.n === state.step ? "active" : s.n < state.maxStep ? "done" : "";
      const dot = s.n < state.maxStep && s.n !== state.step ? "✓" : String(s.n);
      return `<li>
        <button type="button" class="step-item ${cls}" data-goto="${s.n}" ${s.n > state.maxStep ? "disabled" : ""}
          aria-current="${s.n === state.step ? "step" : "false"}">
          <span class="dot">${dot}</span><span class="label">${esc(s.label)}</span>
        </button>
      </li>`;
    }).join("");
    $("stepper").querySelectorAll("[data-goto]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = Number(btn.getAttribute("data-goto"));
        if (target === state.step || target > state.maxStep) return;
        if (target > state.step) {
          for (let i = state.step; i < target; i++) {
            if (!validateStep(i + 1)) {
              failToStep(i + 1);
              return;
            }
          }
        }
        showStep(target);
      });
    });
  }

  function showStep(n) {
    state.step = n;
    if (n > state.maxStep) state.maxStep = n;
    document.querySelectorAll(".step-panel").forEach((p) => {
      p.hidden = Number(p.getAttribute("data-step")) !== n;
    });
    $("stepError").hidden = true;
    $("genError").hidden = true;
    $("backBtn").disabled = n === 1;
    const next = $("nextBtn");
    next.innerHTML = n === STEPS.length ? "Generate plan &#10024;" : "Next &rarr;";
    next.classList.toggle("primary", true);
    renderStepper();
    const panel = document.querySelector(`.step-panel[data-step="${n}"]`);
    if (panel) {
      const focusable = panel.querySelector("textarea, input, select, button:not(:disabled)");
      if (focusable && n === 1) focusable.focus({ preventScroll: true });
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function showStepError(msg) {
    const el = $("stepError");
    el.textContent = msg;
    el.hidden = false;
  }

  function validateStep(n) {
    $("stepError").hidden = true;
    if (n === 1) {
      const v = $("idea").value.trim();
      if (!v) {
        showStepError("Pehle apna video idea likho.");
        return false;
      }
      if (v.length < 8) {
        showStepError("Idea thoda aur detail mein likho (kam se kam 8 characters).");
        return false;
      }
    }
    if (n === 3 && state.templatesLoaded && state.templates.length && !state.category) {
      showStepError("Ek category choose karo.");
      return false;
    }
    return true;
  }

  function validateAll() {
    for (let i = 1; i <= STEPS.length; i++) {
      if (!validateStep(i)) {
        failToStep(i);
        return false;
      }
    }
    return true;
  }

  // showStep() clears the step error, so re-run validation to display it.
  function failToStep(n) {
    showStep(n);
    validateStep(n);
  }

  /* ================================================================
   * Step inputs
   * ================================================================ */

  function renderDurationChips() {
    $("durationChips").innerHTML = DURATIONS.map(
      (d) =>
        `<button type="button" class="chip${d.sec === state.durationSec ? " selected" : ""}" role="radio"
          aria-checked="${d.sec === state.durationSec}" data-sec="${d.sec}">
          ${esc(d.label)}<small>${d.sec}s</small></button>`
    ).join("");
    $("durationChips").querySelectorAll("[data-sec]").forEach((btn) => {
      btn.addEventListener("click", () => setDuration(Number(btn.getAttribute("data-sec"))));
    });
    $("durationValue").textContent = `Selected: ${humanDuration(state.durationSec)}`;
  }

  function setDuration(sec) {
    state.durationSec = sec;
    renderDurationChips();
  }

  function bindOptionGroup(containerId, attr, apply) {
    const box = $(containerId);
    box.querySelectorAll(`[data-${attr}]`).forEach((btn) => {
      btn.addEventListener("click", () => {
        if (btn.disabled) return;
        box.querySelectorAll(`[data-${attr}]`).forEach((b) => b.classList.remove("selected"));
        btn.classList.add("selected");
        apply(btn.getAttribute(`data-${attr}`), btn);
      });
    });
  }

  /* ================================================================
   * Generate
   * ================================================================ */

  function buildRequestBody() {
    const body = {
      idea: $("idea").value.trim(),
      duration_seconds: state.durationSec,
      style_mode: state.styleMode,
      aspect_ratio: state.aspect,
      voiceover: { ...state.voice },
    };
    if (state.category) body.category = state.category;
    if (state.templateVariant) body.template_variant = state.templateVariant;
    if (state.styleMode === "reference") {
      const notes = $("referenceNotes").value.trim();
      if (notes) body.reference_notes = notes;
    }
    const platform = $("advPlatform").value.trim();
    if (platform) body.platform = platform;
    const tone = $("advTone").value.trim();
    if (tone) body.tone = tone;
    const seoLang = $("advSeoLanguage").value.trim();
    if (seoLang) {
      body.seo_language = seoLang;
      body.language = seoLang; // compat: current worker prompt-engine reads `language`
    }
    const provider = $("advProvider").value.trim();
    if (provider) body.provider = provider;
    const model = $("advModel").value.trim();
    if (model) body.model = model;
    return body;
  }

  function renderGenError(e) {
    const box = $("genError");
    box.hidden = false;
    const data = e.data || {};
    let html = `<strong>${esc(e.message)}</strong>`;
    if (data.hint) html += `<span class="sub">${esc(data.hint)}</span>`;
    if (data.required) html += `<span class="sub">Required: ${esc(data.required)}</span>`;
    if (Array.isArray(data.providers) && data.providers.length) {
      html += `<div class="prov-list">${data.providers
        .map(
          (p) =>
            `<span class="badge ${p.configured ? "ok" : "soon"}">${esc(p.provider)} ${p.configured ? "✓" : "✗"}</span>`
        )
        .join("")}</div>`;
    }
    if (e.status === 401) {
      html += `<span class="sub">Worker requires an auth token (API_AUTH_TOKEN). Set it on the Worker or remove it.</span>`;
    }
    box.innerHTML = html;
  }

  async function generatePlan() {
    if (!validateAll()) return;
    const btn = $("nextBtn");
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner" aria-hidden="true"></span> Generating…`;
    $("genError").hidden = true;
    try {
      const body = buildRequestBody();
      const data = await api("/api/generate/plan", { method: "POST", body: JSON.stringify(body) });
      if (!data || !data.plan) throw new Error("Unexpected response from server");
      state.plan = data.plan;
      state.activeTab = "overview";
      showResult();
      toast("Plan generated ✓");
      loadPlans();
    } catch (e) {
      renderGenError(e);
      const panel = document.querySelector('.step-panel[data-step="6"]');
      if (panel) panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } finally {
      btn.disabled = false;
      btn.innerHTML = state.step === STEPS.length ? "Generate plan &#10024;" : "Next &rarr;";
    }
  }

  /* ================================================================
   * Result view
   * ================================================================ */

  function showResult() {
    $("wizardView").hidden = true;
    $("resultView").hidden = false;
    $("renderLog").hidden = true;
    $("renderLog").innerHTML = "";
    renderResultHead();
    renderTab(state.activeTab);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function showWizard() {
    $("resultView").hidden = true;
    $("wizardView").hidden = false;
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function planDurationLabel(plan) {
    const scenes = (plan.plan && plan.plan.scenes) || [];
    if (scenes.length) {
      const sum = scenes.reduce((a, s) => a + (Number(s.duration_seconds) || 0), 0);
      if (sum) return `${sum}s total`;
    }
    return (plan.input && plan.input.duration) || "";
  }

  function renderResultHead() {
    const plan = state.plan;
    const p = (plan && plan.plan) || {};
    const seo = p.seo || {};
    const titles = p.title_options || [];
    const title = seo.title || titles[0] || (plan.input && plan.input.idea) || "Untitled plan";
    $("resultTitle").textContent = title;
    const bits = [
      `<span class="pill ${esc(plan.status || "draft")}">${esc(plan.status || "draft")}</span>`,
      `<code>${esc(plan.id)}</code>`,
    ];
    const dur = planDurationLabel(plan);
    if (dur) bits.push(`<span>${esc(dur)}</span>`);
    if (plan.provider && plan.provider.name) {
      bits.push(`<span>${esc(plan.provider.name)}${plan.provider.model ? " · " + esc(plan.provider.model) : ""}</span>`);
    }
    $("resultMeta").innerHTML = bits.join('<span aria-hidden="true">·</span>');
  }

  function renderTab(key) {
    state.activeTab = key;
    $("resultTabs").querySelectorAll(".tab").forEach((t) => {
      const active = t.getAttribute("data-tab") === key;
      t.classList.toggle("active", active);
      t.setAttribute("aria-selected", String(active));
    });
    $("tabPanels").innerHTML = `<div class="tab-panel">${tabContent(key)}</div>`;
  }

  function tabContent(key) {
    const plan = state.plan || {};
    const p = plan.plan || {};
    const seo = p.seo || {};
    const scenes = Array.isArray(p.scenes) ? p.scenes : [];
    const titles = Array.isArray(p.title_options) ? p.title_options : [];

    switch (key) {
      case "overview":
        return `
          ${section("Hook", p.hook)}
          ${section("Angle", p.angle)}
          ${section("Idea summary", p.idea_summary)}
          ${section("Target audience", p.target_audience)}
          ${titles.length ? `<h4>Title options</h4><ol class="title-list">${titles.map((t) => `<li>${esc(t)}</li>`).join("")}</ol>` : ""}
          ${section("Music / SFX notes", p.music_sfx_notes)}
        `;

      case "script":
        return p.script
          ? `<h4>Full script</h4><p>${esc(p.script)}</p>`
          : '<span class="muted">No script in this plan.</span>';

      case "scenes":
        if (!scenes.length) return '<span class="muted">No scenes in this plan.</span>';
        return `<h4>${scenes.length} scene${scenes.length > 1 ? "s" : ""}</h4>` + scenes.map(sceneCard).join("");

      case "seo":
        return `
          ${section("SEO title", seo.title)}
          ${section("Description", seo.description)}
          ${tagBlock("Tags", seo.tags, "")}
          ${tagBlock("Hashtags", seo.hashtags, "hash")}
          ${chapterBlock(seo.chapters)}
        `;

      case "voice":
        return `
          ${section("Voiceover script", p.voiceover_script)}
          ${p.captions && p.captions.length ? `<h4>Captions</h4><ol class="title-list">${p.captions.map((c) => `<li>${esc(c)}</li>`).join("")}</ol>` : ""}
          ${section("Music / SFX", p.music_sfx_notes)}
        `;

      case "thumb":
        return section("Thumbnail prompt", p.thumbnail_prompt) ||
          '<span class="muted">No thumbnail prompt in this plan.</span>';

      case "raw":
        return `<h4>Raw plan JSON</h4><pre class="raw-json">${esc(JSON.stringify(plan, null, 2))}</pre>`;

      default:
        return "";
    }
  }

  function section(label, value) {
    if (!value) return "";
    return `<h4>${esc(label)}</h4><p>${esc(value)}</p>`;
  }

  function tagBlock(label, arr, cls) {
    if (!Array.isArray(arr) || !arr.length) return "";
    return `<h4>${esc(label)}</h4><div class="tag-row">${arr
      .map((t) => `<span class="tag-chip ${cls}">${esc(t)}</span>`)
      .join("")}</div>`;
  }

  function chapterBlock(chapters) {
    if (!Array.isArray(chapters) || !chapters.length) return "";
    return `<h4>Chapters</h4><table class="chapters"><tbody>${chapters
      .map((c) => `<tr><td>${esc(c.time)}</td><td>${esc(c.title)}</td></tr>`)
      .join("")}</tbody></table>`;
  }

  function sceneCard(s, i) {
    const idx = s.index != null ? s.index : i + 1;
    return `
      <article class="scene">
        <header>
          <span class="scene-idx">${esc(idx)}</span>
          <strong>${esc(s.title || `Scene ${idx}`)}</strong>
          ${s.duration_seconds ? `<span class="pill">${esc(s.duration_seconds)}s</span>` : ""}
          ${s.on_screen_text ? `<span class="badge accent">${esc(s.on_screen_text)}</span>` : ""}
        </header>
        <p class="narration">${esc(s.narration || "")}</p>
        <div class="scene-grid">
          ${s.visual_prompt || s.image_prompt ? `<div><span class="k">Visual prompt</span><p>${esc(s.visual_prompt || s.image_prompt)}</p></div>` : ""}
          ${s.motion_camera ? `<div><span class="k">Camera / motion</span><p>${esc(s.motion_camera)}</p></div>` : ""}
          ${s.sfx_music_cue ? `<div><span class="k">Music / SFX</span><p>${esc(s.sfx_music_cue)}</p></div>` : ""}
          ${s.voiceover_notes ? `<div><span class="k">Voice direction</span><p>${esc(s.voiceover_notes)}</p></div>` : ""}
        </div>
      </article>`;
  }

  /* ---------- copy / download ---------- */

  function planToText(plan) {
    const p = (plan && plan.plan) || {};
    const seo = p.seo || {};
    const scenes = Array.isArray(p.scenes) ? p.scenes : [];
    const L = [];
    L.push(`TITLE: ${seo.title || (p.title_options || [])[0] || ""}`);
    if (p.hook) L.push(`HOOK: ${p.hook}`);
    if (p.angle) L.push(`ANGLE: ${p.angle}`);
    if (p.idea_summary) L.push(`SUMMARY: ${p.idea_summary}`);
    if (p.script) L.push("", "SCRIPT:", p.script);
    if (scenes.length) {
      L.push("", "SCENES:");
      scenes.forEach((s) => {
        L.push(`#${s.index} ${s.title || ""} (${s.duration_seconds || "?"}s)`);
        if (s.narration) L.push(`  ${s.narration}`);
        if (s.visual_prompt || s.image_prompt) L.push(`  Visual: ${s.visual_prompt || s.image_prompt}`);
        if (s.motion_camera) L.push(`  Camera: ${s.motion_camera}`);
        L.push("");
      });
    }
    if (seo.description) L.push("SEO DESCRIPTION:", seo.description);
    if ((seo.tags || []).length) L.push(`TAGS: ${seo.tags.join(", ")}`);
    if ((seo.hashtags || []).length) L.push(`HASHTAGS: ${seo.hashtags.join(" ")}`);
    if ((seo.chapters || []).length) {
      L.push("CHAPTERS:");
      seo.chapters.forEach((c) => L.push(`  ${c.time} ${c.title}`));
    }
    if (p.voiceover_script) L.push("", "VOICEOVER:", p.voiceover_script);
    if (p.thumbnail_prompt) L.push("", "THUMBNAIL PROMPT:", p.thumbnail_prompt);
    return L.join("\n");
  }

  async function copyPlan() {
    if (!state.plan) return;
    const text = planToText(state.plan);
    let ok = false;
    try {
      await navigator.clipboard.writeText(text);
      ok = true;
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      try { ok = document.execCommand("copy"); } catch { ok = false; }
      document.body.removeChild(ta);
    }
    toast(ok ? "Copied to clipboard" : "Copy failed — use Download JSON");
  }

  function downloadPlan() {
    if (!state.plan) return;
    const blob = new Blob([JSON.stringify(state.plan, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `storyforge-plan-${state.plan.id || "plan"}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 4000);
    toast("JSON downloaded");
  }

  /* ---------- send to render ---------- */

  function logLine(text, cls) {
    const log = $("renderLog");
    log.hidden = false;
    const div = document.createElement("div");
    div.className = `log-line${cls ? " " + cls : ""}`;
    div.innerHTML = text;
    log.appendChild(div);
    return div;
  }

  async function sendToRender() {
    const plan = state.plan;
    if (!plan) return;
    const btn = $("renderBtn");
    btn.disabled = true;
    $("renderLog").innerHTML = "";
    $("renderLog").hidden = false;

    // 1) Commit the plan JSON to the repo (render workflow reads content/plans/<id>.json).
    let committed = false;
    let line = logLine("… Committing plan to repo");
    try {
      const r = await api("/api/github/commit-plan", {
        method: "POST",
        body: JSON.stringify({ plan_id: plan.id }),
      });
      committed = true;
      const path = (r.plan && r.plan.github && r.plan.github.path) || `content/plans/${plan.id}.json`;
      line.className = "log-line ok";
      line.innerHTML = `✓ Plan committed: <code>${esc(path)}</code>`;
    } catch (e) {
      line.className = "log-line warn";
      line.innerHTML = `△ Commit skipped: ${esc(e.message)} <span class="sub">(render workflow needs the plan file in the repo — dispatch may fail)</span>`;
    }

    // 2) Create a render job carrying the plan id.
    line = logLine("… Creating render job");
    let jobId = null;
    try {
      const r = await api("/api/jobs", {
        method: "POST",
        body: JSON.stringify({
          type: "render",
          payload: { plan_id: plan.id },
          metadata: { plan_id: plan.id },
          max_retries: 2,
        }),
      });
      jobId = r.job && r.job.id;
      line.className = "log-line ok";
      line.innerHTML = `✓ Job created: <code>${esc(jobId)}</code>`;
    } catch (e) {
      line.className = "log-line err";
      line.innerHTML = `✗ Could not create job: ${esc(e.message)}`;
      if (e.status === 401) logLine("Worker has API_AUTH_TOKEN set — requests must be authorized.", "err");
      btn.disabled = false;
      return;
    }

    // 3) Dispatch the GitHub render workflow.
    line = logLine("… Dispatching render workflow");
    try {
      const r = await api(`/api/jobs/${encodeURIComponent(jobId)}/render-dispatch`, {
        method: "POST",
        body: JSON.stringify({ plan_id: plan.id }),
      });
      line.className = "log-line ok";
      line.innerHTML = `✓ Dispatched (${esc(r.dispatch_status || "ok")})${
        committed ? "" : ' <span class="sub">— warning: plan file was not committed</span>'
      }`;
      logLine("Render queued. Track it in Recent plans or the GitHub Actions tab.", "ok");
      loadPlans();
    } catch (e) {
      line.className = "log-line err";
      const detail = (e.data && (e.data.error || e.data.dispatch_status)) || e.message;
      line.innerHTML = `✗ Dispatch failed: ${esc(detail)}`;
      const extra = e.data && (e.data.hint || (e.data.dispatch && e.data.dispatch.message));
      if (extra) logLine(esc(String(extra)), "warn");
      if (e.status === 401) logLine("Worker has API_AUTH_TOKEN set — requests must be authorized.", "err");
      else if (!committed) logLine("Tip: commit the plan first so the workflow finds content/plans/&lt;id&gt;.json.", "warn");
    }
    btn.disabled = false;
  }

  /* ================================================================
   * Popovers / modal
   * ================================================================ */

  function closePopovers() {
    $("healthPopover").hidden = true;
    $("plansPopover").hidden = true;
    $("healthBtn").setAttribute("aria-expanded", "false");
    $("plansBtn").setAttribute("aria-expanded", "false");
  }

  function togglePopover(name) {
    const pop = $(name === "health" ? "healthPopover" : "plansPopover");
    const btn = $(name === "health" ? "healthBtn" : "plansBtn");
    const willOpen = pop.hidden;
    closePopovers();
    if (willOpen) {
      pop.hidden = false;
      btn.setAttribute("aria-expanded", "true");
      if (name === "plans") loadPlans();
    }
  }

  function openSettings() {
    $("apiBaseInput").value = getApiBase();
    $("settingsModal").hidden = false;
    $("settingsBtn").setAttribute("aria-expanded", "true");
    setTimeout(() => $("apiBaseInput").focus(), 30);
  }

  function closeSettings() {
    $("settingsModal").hidden = true;
    $("settingsBtn").setAttribute("aria-expanded", "false");
  }

  async function refreshAll() {
    await Promise.all([loadHealth(), loadTemplates(), loadPlans()]);
  }

  /* ================================================================
   * Init
   * ================================================================ */

  function init() {
    // preserve existing ?api= / localStorage pattern
    updateApiMode();

    renderDurationChips();
    renderStepper();
    showStep(1);

    // Step 1
    $("idea").addEventListener("input", () => { $("stepError").hidden = true; });

    // Step 4 — style
    bindOptionGroup("styleCards", "style", (val) => {
      state.styleMode = val;
      $("referenceRow").hidden = val !== "reference";
    });

    // Step 5 — aspect
    bindOptionGroup("aspectCards", "aspect", (val) => { state.aspect = val; });

    // Step 6 — voice
    bindOptionGroup("voiceCards", "language", (val, btn) => {
      state.voice = {
        language: btn.getAttribute("data-language"),
        provider: btn.getAttribute("data-provider"),
        voice: btn.getAttribute("data-voice"),
      };
      void val;
    });

    // nav
    $("backBtn").addEventListener("click", () => {
      if (state.step > 1) showStep(state.step - 1);
    });
    $("nextBtn").addEventListener("click", () => {
      if (state.step === STEPS.length) {
        generatePlan();
        return;
      }
      if (!validateStep(state.step + 1)) return;
      showStep(state.step + 1);
    });

    // result actions
    $("resultTabs").querySelectorAll(".tab").forEach((t) => {
      t.addEventListener("click", () => renderTab(t.getAttribute("data-tab")));
    });
    $("copyBtn").addEventListener("click", copyPlan);
    $("downloadBtn").addEventListener("click", downloadPlan);
    $("renderBtn").addEventListener("click", sendToRender);
    $("editBtn").addEventListener("click", showWizard);

    // bottom bar
    $("healthBtn").addEventListener("click", () => togglePopover("health"));
    $("plansBtn").addEventListener("click", () => togglePopover("plans"));
    $("healthRefresh").addEventListener("click", loadHealth);
    $("plansRefresh").addEventListener("click", loadPlans);
    $("settingsBtn").addEventListener("click", openSettings);

    // settings modal
    $("saveApiBase").addEventListener("click", () => {
      setApiBase($("apiBaseInput").value);
      closeSettings();
      toast("API base saved");
      refreshAll();
    });
    $("resetApiBase").addEventListener("click", () => {
      setApiBase("");
      $("apiBaseInput").value = "";
      closeSettings();
      toast("Using same-origin /api/*");
      refreshAll();
    });
    $("closeSettings").addEventListener("click", closeSettings);
    $("settingsModal").addEventListener("click", (e) => {
      if (e.target === $("settingsModal")) closeSettings();
    });

    // outside clicks / escape
    document.addEventListener("click", (e) => {
      if (e.target.closest(".popover") || e.target.closest(".bottombar")) return;
      closePopovers();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key !== "Escape") return;
      closePopovers();
      closeSettings();
    });

    refreshAll();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
