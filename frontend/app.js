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

  const TABS = ["overview", "script", "scenes", "assets", "seo", "voice", "thumb", "raw"];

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

  function humanSize(bytes) {
    const n = Number(bytes);
    if (!isFinite(n) || n <= 0) return "";
    if (n < 1024) return `${n} B`;
    const units = ["KB", "MB", "GB", "TB"];
    let v = n / 1024;
    let i = 0;
    while (v >= 1024 && i < units.length - 1) {
      v /= 1024;
      i++;
    }
    return `${v >= 10 ? v.toFixed(0) : v.toFixed(1)} ${units[i]}`;
  }

  function relTime(iso) {
    if (!iso) return "";
    const t = Date.parse(iso);
    if (Number.isNaN(t)) return "";
    const s = Math.max(0, Math.round((Date.now() - t) / 1000));
    if (s < 60) return "updated just now";
    const m = Math.floor(s / 60);
    if (m < 60) return `updated ${m}m ago`;
    const h = Math.floor(m / 60);
    if (h < 24) return `updated ${h}h ago`;
    const d = Math.floor(h / 24);
    return `updated ${d}d ago`;
  }

  /* ---- shared clipboard helper (used by every Copy button) ---- */

  const copyStore = new Map();
  let copySeq = 0;

  async function copyText(text) {
    if (text == null || text === "") return false;
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      let ok = false;
      try { ok = document.execCommand("copy"); } catch { ok = false; }
      document.body.removeChild(ta);
      return ok;
    }
  }

  // Registers the payload and returns a small Copy button that reads it back via [data-copy].
  function copyBtnHTML(text, label) {
    const key = `c${++copySeq}`;
    copyStore.set(key, text == null ? "" : String(text));
    return `<button type="button" class="btn-copy" data-copy="${key}" aria-label="Copy ${esc(label || "content")}">Copy</button>`;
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
    box.innerHTML = `<strong>AI provider is not configured.</strong>
      <span class="sub">Generation will fail until an AI secret is set on the Worker
      (OPENROUTER_API_KEY / NVIDIA_API_KEY / AI binding / AI_API_KEY+AI_BASE_URL).
      Check Worker health first, then generate.</span>`;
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
          // Validate every step being left (state.step .. target-1), not the
          // destination step — the destination is where the user is going to
          // fill things in, so it must not block the jump.
          for (let i = state.step; i < target; i++) {
            if (!validateStep(i)) {
              failToStep(i);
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
        showStepError("First, write your video idea.");
        return false;
      }
      if (v.length < 8) {
        showStepError("Add a little more detail to your idea (at least 8 characters).");
        return false;
      }
    }
    if (n === 3 && state.templatesLoaded && state.templates.length && !state.category) {
      showStepError("Choose a category.");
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
    $("titleCopySlot").innerHTML = copyBtnHTML(title, "plan title");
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
    if (key === "assets") loadAssets();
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
          ${titles.length ? `<div class="sec-head"><h4>Title options</h4>${copyBtnHTML(titles.join("\n"), "title options")}</div><ol class="title-list">${titles.map((t) => `<li>${esc(t)}</li>`).join("")}</ol>` : ""}
          ${section("Music / SFX notes", p.music_sfx_notes)}
        `;

      case "script":
        return p.script
          ? `<div class="sec-head"><h4>Full script</h4>${copyBtnHTML(p.script, "script")}</div><p>${esc(p.script)}</p>`
          : '<span class="muted">No script in this plan.</span>';

      case "scenes":
        if (!scenes.length) return '<span class="muted">No scenes in this plan.</span>';
        return `<h4>${scenes.length} scene${scenes.length > 1 ? "s" : ""}</h4>` + scenes.map(sceneCard).join("");

      case "assets":
        return '<div class="assets-body"><span class="muted">Loading assets&hellip;</span></div>';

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
          ${p.captions && p.captions.length ? `<div class="sec-head"><h4>Captions</h4>${copyBtnHTML(p.captions.join("\n"), "captions")}</div><ol class="title-list">${p.captions.map((c) => `<li>${esc(c)}</li>`).join("")}</ol>` : ""}
          ${section("Music / SFX", p.music_sfx_notes)}
        `;

      case "thumb":
        return section("Thumbnail prompt", p.thumbnail_prompt) ||
          '<span class="muted">No thumbnail prompt in this plan.</span>';

      case "raw":
        return `<div class="sec-head"><h4>Raw plan JSON</h4>${copyBtnHTML(JSON.stringify(plan, null, 2), "raw JSON")}</div><pre class="raw-json">${esc(JSON.stringify(plan, null, 2))}</pre>`;

      default:
        return "";
    }
  }

  function section(label, value) {
    if (!value) return "";
    return `<div class="sec-head"><h4>${esc(label)}</h4>${copyBtnHTML(value, label)}</div><p>${esc(value)}</p>`;
  }

  function tagBlock(label, arr, cls) {
    if (!Array.isArray(arr) || !arr.length) return "";
    const joined = arr.join(cls === "hash" ? " " : ", ");
    return `<div class="sec-head"><h4>${esc(label)}</h4>${copyBtnHTML(joined, label)}</div><div class="tag-row">${arr
      .map((t) => `<span class="tag-chip ${cls}">${esc(t)}</span>`)
      .join("")}</div>`;
  }

  function chapterBlock(chapters) {
    if (!Array.isArray(chapters) || !chapters.length) return "";
    const text = chapters.map((c) => `${c.time} ${c.title}`).join("\n");
    return `<div class="sec-head"><h4>Chapters</h4>${copyBtnHTML(text, "chapters")}</div><table class="chapters"><tbody>${chapters
      .map((c) => `<tr><td>${esc(c.time)}</td><td>${esc(c.title)}</td></tr>`)
      .join("")}</tbody></table>`;
  }

  function sceneField(label, value) {
    if (!value) return "";
    return `<div class="scene-cell">
      <div class="scene-cell-head"><span class="k">${esc(label)}</span>${copyBtnHTML(value, label)}</div>
      <p>${esc(value)}</p>
    </div>`;
  }

  function sceneCard(s, i) {
    const idx = s.index != null ? s.index : i + 1;
    return `
      <article class="scene">
        <header>
          <span class="scene-idx">${esc(idx)}</span>
          <strong>${esc(s.title || `Scene ${idx}`)}</strong>
          ${s.duration_seconds ? `<span class="pill">${esc(s.duration_seconds)}s</span>` : ""}
          ${s.on_screen_text ? `<span class="badge accent">${esc(s.on_screen_text)}</span>${copyBtnHTML(s.on_screen_text, `scene ${idx} on-screen text`)}` : ""}
          ${s.narration ? `<span class="scene-head-copy">${copyBtnHTML(s.narration, `scene ${idx} narration`)}</span>` : ""}
        </header>
        ${s.narration ? `<p class="narration">${esc(s.narration)}</p>` : ""}
        <div class="scene-grid">
          ${sceneField("Visual prompt", s.visual_prompt)}
          ${sceneField("Image prompt", s.image_prompt)}
          ${sceneField("Camera / motion", s.motion_camera)}
          ${sceneField("Music / SFX", s.sfx_music_cue)}
          ${sceneField("Voice direction", s.voiceover_notes)}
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
    const ok = await copyText(text);
    toast(ok ? "Copied ✓" : "Copy failed — use Download JSON");
  }

  function downloadBlob(filename, content, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  function downloadPlan() {
    if (!state.plan) return;
    downloadBlob(
      `storyforge-plan-${state.plan.id || "plan"}.json`,
      JSON.stringify(state.plan, null, 2),
      "application/json"
    );
    toast("JSON downloaded");
  }

  /* ---------- copy all prompts / download markdown ---------- */

  function planTitle(plan) {
    const p = (plan && plan.plan) || {};
    const seo = p.seo || {};
    const titles = Array.isArray(p.title_options) ? p.title_options : [];
    return seo.title || titles[0] || (plan && plan.input && plan.input.idea) || "Untitled plan";
  }

  function allPromptsText() {
    const plan = state.plan;
    if (!plan) return "";
    const p = plan.plan || {};
    const scenes = Array.isArray(p.scenes) ? p.scenes : [];
    const L = [`PROMPTS — ${planTitle(plan)}`, ""];
    scenes.forEach((s, i) => {
      const idx = s.index != null ? s.index : i + 1;
      L.push(`Scene ${idx}${s.title ? ` — ${s.title}` : ""}`);
      if (s.narration) L.push(`Narration: ${s.narration}`);
      if (s.image_prompt) L.push(`Image prompt: ${s.image_prompt}`);
      if (s.visual_prompt) L.push(`Visual prompt: ${s.visual_prompt}`);
      if (s.motion_camera) L.push(`Camera / motion: ${s.motion_camera}`);
      L.push("");
    });
    if (p.thumbnail_prompt) L.push("Thumbnail prompt:", p.thumbnail_prompt, "");
    return L.join("\n").trim();
  }

  async function copyAllPrompts() {
    const text = allPromptsText();
    if (!text) {
      toast("No prompts in this plan");
      return;
    }
    const ok = await copyText(text);
    toast(ok ? "Copied ✓" : "Copy failed — try Download prompts (.md)");
  }

  function planToMarkdown(plan) {
    const p = (plan && plan.plan) || {};
    const seo = p.seo || {};
    const scenes = Array.isArray(p.scenes) ? p.scenes : [];
    const titles = Array.isArray(p.title_options) ? p.title_options : [];
    const L = [];

    L.push(`# ${planTitle(plan)}`, "");
    if (p.hook) L.push(`**Hook:** ${p.hook}`, "");
    if (p.angle) L.push(`**Angle:** ${p.angle}`, "");
    if (p.idea_summary) L.push(`**Idea summary:** ${p.idea_summary}`, "");
    if (p.target_audience) L.push(`**Target audience:** ${p.target_audience}`, "");
    if (titles.length) {
      L.push("## Title options", "");
      titles.forEach((t, i) => L.push(`${i + 1}. ${t}`));
      L.push("");
    }
    if (p.script) L.push("## Script", "", p.script, "");

    if (scenes.length) {
      L.push(`## Scenes (${scenes.length})`, "");
      scenes.forEach((s, i) => {
        const idx = s.index != null ? s.index : i + 1;
        L.push(`### Scene ${idx}${s.title ? ` — ${s.title}` : ""}`);
        if (s.duration_seconds) L.push(`**Duration:** ${s.duration_seconds}s`);
        if (s.narration) L.push(`**Narration:** ${s.narration}`);
        if (s.visual_prompt) L.push(`**Visual prompt:** ${s.visual_prompt}`);
        if (s.image_prompt) L.push(`**Image prompt:** ${s.image_prompt}`);
        if (s.motion_camera) L.push(`**Camera / motion:** ${s.motion_camera}`);
        if (s.sfx_music_cue) L.push(`**Music / SFX:** ${s.sfx_music_cue}`);
        if (s.on_screen_text) L.push(`**On-screen text:** ${s.on_screen_text}`);
        if (s.voiceover_notes) L.push(`**Voice direction:** ${s.voiceover_notes}`);
        L.push("");
      });
    }

    if (seo.title || seo.description || (seo.tags || []).length || (seo.hashtags || []).length || (seo.chapters || []).length) {
      L.push("## SEO", "");
      if (seo.title) L.push(`**Title:** ${seo.title}`, "");
      if (seo.description) L.push(`**Description:** ${seo.description}`, "");
      if ((seo.tags || []).length) L.push(`**Tags:** ${seo.tags.join(", ")}`, "");
      if ((seo.hashtags || []).length) L.push(`**Hashtags:** ${seo.hashtags.join(" ")}`, "");
      if ((seo.chapters || []).length) {
        L.push("**Chapters:**", "");
        seo.chapters.forEach((c) => L.push(`- ${c.time} ${c.title}`));
        L.push("");
      }
    }

    if (p.voiceover_script || (p.captions || []).length || p.music_sfx_notes) {
      L.push("## Voiceover", "");
      if (p.voiceover_script) L.push(p.voiceover_script, "");
      if ((p.captions || []).length) {
        L.push("**Captions:**", "");
        p.captions.forEach((c) => L.push(`- ${c}`));
        L.push("");
      }
      if (p.music_sfx_notes) L.push(`**Music / SFX:** ${p.music_sfx_notes}`, "");
    }

    if (p.thumbnail_prompt) L.push("## Thumbnail prompt", "", p.thumbnail_prompt, "");
    if (p.music_sfx_notes && !p.voiceover_script) L.push(`## Music / SFX notes`, "", p.music_sfx_notes, "");

    return L.join("\n").trim() + "\n";
  }

  function downloadPromptsMd() {
    if (!state.plan) return;
    const name = `${state.plan.id || "plan"}-prompts.md`;
    downloadBlob(name, planToMarkdown(state.plan), "text/markdown;charset=utf-8");
    toast("Prompts (.md) downloaded");
  }

  /* ================================================================
   * Assets gallery (tab)
   * ================================================================ */

  const ASSETS_EMPTY = "No assets yet — render the plan to get video, voiceover and images here.";

  function assetKind(item) {
    const t = String((item && item.type) || "").toLowerCase();
    if (t === "video" || t === "image" || t === "audio" || t === "other") return t;
    const ct = String((item && item.content_type) || "").toLowerCase();
    if (ct.startsWith("video/")) return "video";
    if (ct.startsWith("image/")) return "image";
    if (ct.startsWith("audio/")) return "audio";
    return "other";
  }

  function assetMeta(item) {
    const name = (item && item.name) || (item && item.key) || "file";
    const size = humanSize(item && item.size);
    return `<span class="asset-info"><span class="asset-name">${esc(name)}</span>${
      size ? `<span class="asset-size">${esc(size)}</span>` : ""
    }</span>`;
  }

  function assetDownload(item) {
    const url = (item && item.url) || "";
    if (!url) return "";
    const name = (item && item.name) || (item && item.key) || "file";
    return `<a class="btn ghost" href="${esc(url)}" download="${esc(name)}">Download</a>`;
  }

  function assetRow(item, kind) {
    const url = (item && item.url) || "";
    let media = "";
    if (url && kind === "video") {
      media = `<video class="asset-media" controls preload="metadata" src="${esc(url)}"></video>`;
    } else if (url && kind === "audio") {
      media = `<audio class="asset-media" controls preload="metadata" src="${esc(url)}"></audio>`;
    }
    const kindTag = `<span class="badge accent">${esc(kind)}</span>`;
    const note = !url
      ? `<span class="muted small">Download unavailable</span>`
      : kind === "other"
        ? `<span class="muted small">${esc((item && item.content_type) || "file")}</span>`
        : "";
    return `<div class="asset-row">
      ${media}
      ${assetMeta(item)}
      ${kindTag}
      ${note}
      ${assetDownload(item)}
    </div>`;
  }

  function assetCard(item) {
    const url = (item && item.url) || "";
    const name = (item && item.name) || (item && item.key) || "image";
    return `<div class="asset-card">
      ${
        url
          ? `<a class="asset-thumb" href="${esc(url)}" target="_blank" rel="noopener noreferrer" aria-label="Open ${esc(name)}">
              <img src="${esc(url)}" alt="${esc(name)}" loading="lazy" />
            </a>`
          : `<div class="asset-thumb missing muted small">Preview unavailable</div>`
      }
      ${assetMeta(item)}
      <div class="asset-card-actions">${assetDownload(item)}</div>
    </div>`;
  }

  function renderAssets(items) {
    const groups = [
      { label: "Videos", kind: "video" },
      { label: "Images", kind: "image" },
      { label: "Audio", kind: "audio" },
      { label: "Files", kind: "other" },
    ];
    return groups
      .map((g) => {
        const list = items.filter((it) => assetKind(it) === g.kind);
        if (!list.length) return "";
        const body =
          g.kind === "image"
            ? `<div class="asset-grid">${list.map(assetCard).join("")}</div>`
            : list.map((it) => assetRow(it, g.kind)).join("");
        return `<div class="asset-group"><h4>${g.label} <span class="muted">(${list.length})</span></h4>${body}</div>`;
      })
      .join("");
  }

  async function loadAssets() {
    const planId = state.plan && state.plan.id;
    const findBody = () => document.querySelector("#tabPanels .assets-body");
    const body = findBody();
    if (!body) return;
    if (!planId) {
      body.innerHTML = `<span class="muted">${esc(ASSETS_EMPTY)}</span>`;
      return;
    }
    try {
      const data = await api(`/api/artifacts?plan_id=${encodeURIComponent(planId)}`);
      if (state.activeTab !== "assets") return;
      const target = findBody();
      if (!target) return;
      const items = (data && data.items) || [];
      target.innerHTML = items.length
        ? renderAssets(items)
        : `<span class="muted">${esc(ASSETS_EMPTY)}</span>`;
    } catch {
      // Endpoint missing or unreachable — show the friendly empty state, never an error.
      if (state.activeTab !== "assets") return;
      const target = findBody();
      if (target) target.innerHTML = `<span class="muted">${esc(ASSETS_EMPTY)}</span>`;
    }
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
   * Tasks panel (jobs popover)
   * ================================================================ */

  const TASK_BADGE = {
    queued: "task-queued",
    running: "task-running",
    completed: "task-completed",
    failed: "task-failed",
    cancelled: "task-cancelled",
  };

  const TASKS_EMPTY = "No tasks yet — send a plan to render and its jobs will show up here.";
  const TASKS_UNAVAILABLE = "Tasks API not available yet";

  let tasksTimer = null;

  function taskRowHTML(job) {
    const id = (job && job.id) || "";
    const st = String((job && job.status) || "queued");
    const type = (job && job.type) || "job";
    const meta = (job && job.metadata) || {};
    const planId = meta.plan_id || "";
    const runUrl = meta.run_url || "";
    const badgeCls = TASK_BADGE[st] || "task-queued";
    const canResume = st === "failed" || st === "cancelled" || st === "queued";
    const canCancel = st === "queued" || st === "running";
    return `<div class="task-row" data-task-id="${esc(id)}" data-task-status="${esc(st)}">
      <div class="task-top">
        <span class="badge ${badgeCls}">${esc(st)}</span>
        <span class="task-type">${esc(type)}</span>
        <span class="task-time">${esc(relTime(job.updated_at || job.created_at))}</span>
      </div>
      <span class="task-plan"><code>${esc(id)}</code>${planId ? ` &middot; plan <code>${esc(planId)}</code>` : ""}</span>
      <div class="task-actions">
        ${canResume ? `<button type="button" class="btn ghost" data-task-action="resume" aria-label="Resume job ${esc(id)}">Resume</button>` : ""}
        ${canCancel ? `<button type="button" class="btn ghost" data-task-action="cancel" aria-label="Cancel job ${esc(id)}">Cancel</button>` : ""}
        ${runUrl ? `<a class="task-run" href="${esc(runUrl)}" target="_blank" rel="noopener noreferrer">View run &#8599;</a>` : ""}
      </div>
    </div>`;
  }

  async function loadTasks() {
    const list = $("tasksList");
    if (!list) return;
    try {
      const data = await api("/api/jobs?limit=20");
      const items = (data && data.items) || [];
      $("tasksCount").textContent = String(items.length);
      if (!items.length) {
        list.innerHTML = `<span class="muted">${esc(TASKS_EMPTY)}</span>`;
        return;
      }
      list.innerHTML = items.map(taskRowHTML).join("");
      list.querySelectorAll("[data-task-action]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const row = btn.closest("[data-task-id]");
          if (!row) return;
          runTaskAction(
            row.getAttribute("data-task-id"),
            btn.getAttribute("data-task-action"),
            row.getAttribute("data-task-status")
          );
        });
      });
    } catch (e) {
      $("tasksCount").textContent = "!";
      list.innerHTML =
        e.status === 404
          ? `<span class="muted">${esc(TASKS_UNAVAILABLE)}</span>`
          : `<span class="muted">Could not load tasks right now — use Refresh to try again.</span>`;
    }
  }

  async function runTaskAction(jobId, action, status) {
    if (!jobId || (action !== "resume" && action !== "cancel")) return;
    const label = action === "resume" ? "Resume" : "Cancel";
    const question =
      action === "resume"
        ? `Resume this job?\n\n${jobId} (status: ${status})`
        : `Cancel this job?\n\n${jobId} (status: ${status})`;
    if (!window.confirm(question)) return;
    try {
      const r = await api(`/api/jobs/${encodeURIComponent(jobId)}/${action}`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      const newStatus = (r && r.job && r.job.status) || "unknown";
      toast(`${label} requested — status: ${newStatus}`);
    } catch (e) {
      toast(`${label} failed: ${e.message}`);
    }
    loadTasks();
  }

  function startTasksAutoRefresh() {
    stopTasksAutoRefresh();
    tasksTimer = setInterval(() => {
      if (!$("tasksPopover").hidden) loadTasks();
    }, 15000);
  }

  function stopTasksAutoRefresh() {
    if (tasksTimer) {
      clearInterval(tasksTimer);
      tasksTimer = null;
    }
  }

  function openTasks() {
    loadTasks();
    startTasksAutoRefresh();
  }

  /* ================================================================
   * Popovers / modal
   * ================================================================ */

  const POPOVERS = {
    health: { pop: "healthPopover", btn: "healthBtn" },
    plans: { pop: "plansPopover", btn: "plansBtn" },
    tasks: { pop: "tasksPopover", btn: "tasksBtn" },
  };

  function closePopovers() {
    Object.keys(POPOVERS).forEach((name) => {
      $(POPOVERS[name].pop).hidden = true;
      $(POPOVERS[name].btn).setAttribute("aria-expanded", "false");
    });
    stopTasksAutoRefresh();
  }

  function togglePopover(name) {
    const cfg = POPOVERS[name];
    if (!cfg) return;
    const pop = $(cfg.pop);
    const btn = $(cfg.btn);
    const willOpen = pop.hidden;
    closePopovers();
    if (willOpen) {
      pop.hidden = false;
      btn.setAttribute("aria-expanded", "true");
      if (name === "plans") loadPlans();
      if (name === "tasks") openTasks();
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
      // Validate the step we are ON before leaving it. Validating step+1 here
      // made the next step's error (e.g. "Choose a category.") appear while the
      // current panel (Duration) was still visible.
      if (!validateStep(state.step)) return;
      showStep(state.step + 1);
    });

    // result actions
    $("resultTabs").querySelectorAll(".tab").forEach((t) => {
      t.addEventListener("click", () => renderTab(t.getAttribute("data-tab")));
    });
    $("copyBtn").addEventListener("click", copyPlan);
    $("copyPromptsBtn").addEventListener("click", copyAllPrompts);
    $("downloadBtn").addEventListener("click", downloadPlan);
    $("downloadMdBtn").addEventListener("click", downloadPromptsMd);
    $("renderBtn").addEventListener("click", sendToRender);
    $("editBtn").addEventListener("click", showWizard);

    // every Copy button in the result view (registered via copyBtnHTML)
    document.addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-copy]");
      if (!btn) return;
      const text = copyStore.get(btn.getAttribute("data-copy"));
      if (text == null) return;
      const ok = await copyText(text);
      if (!ok) {
        toast("Copy failed — try Download JSON");
        return;
      }
      const prev = btn.textContent;
      btn.textContent = "Copied ✓";
      btn.classList.add("copied");
      toast("Copied ✓");
      setTimeout(() => {
        btn.textContent = prev;
        btn.classList.remove("copied");
      }, 1600);
    });

    // bottom bar
    $("healthBtn").addEventListener("click", () => togglePopover("health"));
    $("plansBtn").addEventListener("click", () => togglePopover("plans"));
    $("tasksBtn").addEventListener("click", () => togglePopover("tasks"));
    $("healthRefresh").addEventListener("click", loadHealth);
    $("plansRefresh").addEventListener("click", loadPlans);
    $("tasksRefresh").addEventListener("click", loadTasks);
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
