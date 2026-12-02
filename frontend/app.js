(() => {
  const $ = (id) => document.getElementById(id);
  const out = {
    health: $("healthOut"),
    templates: $("templatesOut"),
    jobs: $("jobsOut"),
    create: $("createOut"),
    generate: $("generateOut"),
    plan: $("planOut"),
    plans: $("plansOut"),
  };

  function getApiBase() {
    const url = new URL(window.location.href);
    const q = url.searchParams.get("api");
    if (q !== null) {
      const v = q.trim().replace(/\/$/, "");
      localStorage.setItem("sf_api_base", v);
      return v;
    }
    const stored = (localStorage.getItem("sf_api_base") || "").trim().replace(/\/$/, "");
    return stored; // empty means same-origin /api/*
  }

  function setApiBase(v) {
    localStorage.setItem("sf_api_base", (v || "").trim().replace(/\/$/, ""));
    $("apiBase").value = getApiBase();
  }

  function apiUrl(path) {
    const base = getApiBase();
    if (/^https?:\/\//i.test(path)) return path;
    return `${base}${path.startsWith("/") ? path : `/${path}`}`;
  }

  async function api(path, opts = {}) {
    const res = await fetch(apiUrl(path), {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    const text = await res.text();
    let data;
    try { data = text ? JSON.parse(text) : null; } catch { data = { raw: text }; }
    if (!res.ok) {
      const err = new Error(data?.error || `HTTP ${res.status}`);
      err.status = res.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function esc(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function fmtJson(obj) { return esc(JSON.stringify(obj, null, 2)); }
  function setStatus(el, msg, cls = "muted") { el.innerHTML = `<span class="${cls}">${msg}</span>`; }

  async function loadHealth() {
    setStatus(out.health, "Loading health...", "muted");
    try {
      const data = await api("/api/health");
      out.health.innerHTML = `<pre>${fmtJson(data)}</pre>`;
      $("apiStatus").textContent = data.ok ? `API OK (${data.storage})` : "API error";
      $("apiStatus").className = data.ok ? "ok" : "err";
    } catch (e) {
      $("apiStatus").textContent = "API unreachable";
      $("apiStatus").className = "err";
      out.health.innerHTML = `<pre class="err">${fmtJson({ error: e.message, data: e.data })}</pre>`;
    }
  }

  async function loadTemplates() {
    setStatus(out.templates, "Loading templates...", "muted");
    try {
      const data = await api("/api/templates");
      const items = data.items || [];
      if (!items.length) { out.templates.innerHTML = '<div class="muted">No templates.</div>'; return; }
      out.templates.innerHTML = `<div class="list"><table><thead><tr><th>ID</th><th>Name</th><th>Variants</th><th>Pacing</th></tr></thead><tbody>${items.map(t => `<tr><td><code>${esc(t.id)}</code></td><td>${esc(t.name)}<div class="small">${esc(t.description || "")}</div></td><td>${esc((t.variant_ids||[]).join(", "))}</td><td class="small">${esc(t.pacing?.overall || "")}</td></tr>`).join("")}</tbody></table></div>`;
    } catch (e) {
      out.templates.innerHTML = `<pre class="err">${fmtJson({ error: e.message, data: e.data })}</pre>`;
    }
  }

  async function loadJobs() {
    setStatus(out.jobs, "Loading jobs...", "muted");
    try {
      const data = await api("/api/jobs");
      const items = data.items || [];
      if (!items.length) { out.jobs.innerHTML = '<div class="muted">No jobs yet. Create one from the API panel.</div>'; return; }
      out.jobs.innerHTML = `<div class="list"><table><thead><tr><th>Job</th><th>Status</th><th>Type</th><th>Updated</th><th></th></tr></thead><tbody>${items.map(j => `<tr><td><code>${esc(j.id)}</code><div class="small">attempts ${esc(j.attempts)}/${esc(j.max_retries)}</div></td><td><span class="pill ${esc(j.status)}">${esc(j.status)}</span>${j.error ? `<div class="small err">${esc(j.error)}</div>` : ""}</td><td>${esc(j.type)}</td><td class="small">${esc(j.updated_at || "")}</td><td><button class="secondary" data-retry="${esc(j.id)}">Retry</button></td></tr>`).join("")}</tbody></table></div>`;
      out.jobs.querySelectorAll("[data-retry]").forEach(btn => btn.addEventListener("click", () => retryJob(btn.getAttribute("data-retry"))));
    } catch (e) {
      out.jobs.innerHTML = `<pre class="err">${fmtJson({ error: e.message, data: e.data })}</pre>`;
    }
  }

  function renderPlan(plan) {
    if (!plan) { out.plan.innerHTML = '<div class="muted">No plan generated yet.</div>'; return; }
    const p = plan.plan || {};
    const seo = p.seo || {};
    const scenes = Array.isArray(p.scenes) ? p.scenes : [];
    const titleOptions = Array.isArray(p.title_options) ? p.title_options : [];
    out.plan.innerHTML = `
      <div class="small muted">Plan <code>${esc(plan.id)}</code> · status <span class="pill ${esc(plan.status || 'draft')}">${esc(plan.status || 'draft')}</span></div>
      <p><strong>Hook:</strong> ${esc(p.hook || '')}</p>
      <p><strong>Angle:</strong> ${esc(p.angle || '')}</p>
      <p><strong>Title options:</strong> ${titleOptions.length ? '<ul>' + titleOptions.map(t => `<li>${esc(t)}</li>`).join('') + '</ul>' : '<span class="muted">none</span>'}</p>
      <p><strong>Thumbnail prompt:</strong> ${esc(p.thumbnail_prompt || '')}</p>
      <p><strong>Scenes:</strong> ${scenes.length}</p>
      ${scenes.length ? `<div class="list"><table><thead><tr><th>#</th><th>Scene</th><th>Duration</th><th>On-screen</th></tr></thead><tbody>${scenes.map(s => `<tr><td>${esc(s.index)}</td><td><strong>${esc(s.title || '')}</strong><div class="small">${esc((s.narration || '').slice(0,140))}</div></td><td>${esc(s.duration_seconds)}s</td><td class="small">${esc(s.on_screen_text || '')}</td></tr>`).join('')}</tbody></table></div>` : ''}
      <details style="margin-top:10px;"><summary>SEO package</summary><pre>${fmtJson(seo)}</pre></details>
      <details style="margin-top:10px;"><summary>Voiceover / captions</summary><pre>${fmtJson({ voiceover_script: p.voiceover_script, captions: p.captions, music_sfx_notes: p.music_sfx_notes })}</pre></details>
      <details style="margin-top:10px;"><summary>Raw plan JSON</summary><pre>${fmtJson(plan)}</pre></details>
    `;
  }

  async function loadPlans() {
    if (!out.plans) return;
    setStatus(out.plans, "Loading plans...", "muted");
    try {
      const data = await api("/api/plans");
      const items = data.items || [];
      if (!items.length) { out.plans.innerHTML = '<div class="muted">No plans yet.</div>'; return; }
      out.plans.innerHTML = `<div class="list"><table><thead><tr><th>Plan</th><th>Status</th><th>Idea</th><th>Updated</th></tr></thead><tbody>${items.map(p => `<tr><td><code>${esc(p.id)}</code><div class="small">${esc(p.provider?.name || '')} ${esc(p.provider?.model || '')}</div></td><td><span class="pill ${esc(p.status)}">${esc(p.status)}</span></td><td class="small">${esc((p.input?.idea || '').slice(0,80))}</td><td class="small">${esc(p.updated_at || '')}</td></tr>`).join('')}</tbody></table></div>`;
    } catch (e) {
      out.plans.innerHTML = `<pre class="err">${fmtJson({ error: e.message, data: e.data })}</pre>`;
    }
  }

  async function generatePlan() {
    const btn = $("generatePlanBtn");
    if (btn) btn.disabled = true;
    setStatus(out.generate, "Generating plan... this may take a bit depending on provider.", "muted");
    try {
      const body = {
        idea: $("planIdea").value.trim(),
        audience: $("planAudience").value.trim() || undefined,
        duration: $("planDuration").value.trim() || undefined,
        platform: $("planPlatform").value.trim() || undefined,
        tone: $("planTone").value.trim() || undefined,
        provider: $("planProvider").value.trim() || undefined,
        model: $("planModel").value.trim() || undefined,
      };
      if (!body.idea) throw new Error("Idea is required");
      const data = await api("/api/generate/plan", { method: "POST", body: JSON.stringify(body) });
      out.generate.innerHTML = `<span class="ok">Plan generated: <code>${esc(data.plan?.id || "")}</code></span>`;
      renderPlan(data.plan);
      await loadPlans();
    } catch (e) {
      out.generate.innerHTML = `<pre class="err">${fmtJson({ error: e.message, data: e.data })}</pre>`;
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function createJob() {
    $("createBtn").disabled = true;
    setStatus(out.create, "Creating job...", "muted");
    try {
      const payloadText = $("jobPayload").value.trim();
      let payload = {};
      if (payloadText) payload = JSON.parse(payloadText);
      const body = {
        type: $("jobType").value.trim() || "render",
        payload,
        max_retries: Number($("jobRetries").value || 2),
        github: {
          repo: $("ghRepo").value.trim() || undefined,
          workflow: $("ghWorkflow").value.trim() || undefined,
          ref: $("ghRef").value.trim() || undefined,
          dispatch: $("ghDispatch").checked,
        },
      };
      const data = await api("/api/jobs", { method: "POST", body: JSON.stringify(body) });
      out.create.innerHTML = `<pre>${fmtJson(data)}</pre>`;
      await loadJobs();
    } catch (e) {
      out.create.innerHTML = `<pre class="err">${fmtJson({ error: e.message, data: e.data, hint: "Payload must be valid JSON." })}</pre>`;
    } finally {
      $("createBtn").disabled = false;
    }
  }

  async function retryJob(id) {
    if (!id) return;
    setStatus(out.create, `Retrying ${id}...`, "muted");
    try {
      const data = await api(`/api/jobs/${encodeURIComponent(id)}/retry`, { method: "POST", body: "{}" });
      out.create.innerHTML = `<pre>${fmtJson(data)}</pre>`;
      await loadJobs();
    } catch (e) {
      out.create.innerHTML = `<pre class="err">${fmtJson({ error: e.message, data: e.data })}</pre>`;
    }
  }

  async function refreshAll() {
    await Promise.all([loadHealth(), loadTemplates(), loadJobs(), loadPlans()]);
  }

  document.addEventListener("DOMContentLoaded", () => {
    $("apiBase").value = getApiBase();
    $("saveApiBase").addEventListener("click", () => { setApiBase($("apiBase").value); refreshAll(); });
    $("resetApiBase").addEventListener("click", () => { setApiBase(""); refreshAll(); });
    $("refreshBtn").addEventListener("click", refreshAll);
    $("createBtn").addEventListener("click", createJob);
    const genBtn = $("generatePlanBtn");
    if (genBtn) genBtn.addEventListener("click", generatePlan);
    const loadPlansBtn = $("loadPlansBtn");
    if (loadPlansBtn) loadPlansBtn.addEventListener("click", loadPlans);
    $("jobPayload").value = JSON.stringify({
      project: "sample_project",
      title: "Demo Documentary",
      notes: "Control-plane metadata only; heavy rendering runs outside Worker."
    }, null, 2);
    refreshAll();
  });
})();
