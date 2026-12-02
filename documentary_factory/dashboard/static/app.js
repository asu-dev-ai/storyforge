async function api(path, opts = {}) {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
    ...opts,
  });
  const text = await res.text();
  let data;
  try { data = text ? JSON.parse(text) : null; } catch { data = { raw: text }; }
  if (!res.ok) {
    const detail = data && data.detail ? data.detail : data;
    const err = new Error(typeof detail === 'string' ? detail : JSON.stringify(detail, null, 2));
    err.detail = detail;
    err.status = res.status;
    throw err;
  }
  return data;
}

const el = (id) => document.getElementById(id);
const formMsg = el('form-msg');

function showMsg(kind, text) {
  formMsg.className = `msg ${kind}`;
  formMsg.textContent = text;
}
function clearMsg() { formMsg.className = 'msg'; formMsg.textContent = ''; }

function pretty(obj) { return JSON.stringify(obj, null, 2); }

async function loadHealth() {
  const pill = el('health-pill');
  try {
    const h = await api('/api/health');
    pill.textContent = 'API OK';
    pill.className = 'status-pill ok';
    pill.title = `jobs: ${h.jobs_dir}\noutput: ${h.output_dir}`;
  } catch (e) {
    pill.textContent = 'API error';
    pill.className = 'status-pill bad';
    pill.title = String(e);
  }
}

let categories = [];

async function loadTemplates() {
  categories = await api('/api/templates');
  const catSel = el('category');
  catSel.innerHTML = '<option value="">(none)</option>';
  for (const c of categories) {
    const opt = document.createElement('option');
    opt.value = c.id;
    opt.textContent = `${c.name} (${c.id})`;
    catSel.appendChild(opt);
  }
  await onCategoryChange();
}

async function onCategoryChange() {
  const catId = el('category').value;
  const varSel = el('variant');
  const info = el('template-info');
  varSel.innerHTML = '<option value="">(none)</option>';
  if (!catId) {
    info.textContent = 'Select a category to load its template/variant options from documentary_factory/templates/categories.';
    return;
  }
  try {
    const cat = await api(`/api/templates/${encodeURIComponent(catId)}`);
    const variants = cat.visual_template_variants || [];
    for (const v of variants) {
      const opt = document.createElement('option');
      opt.value = v.id;
      opt.textContent = `${v.name || v.id} (${v.id})`;
      varSel.appendChild(opt);
    }
    info.textContent = `${cat.name}: ${cat.description || ''}\nVariants: ${variants.map(v => v.id).join(', ')} | Pacing: ${typeof cat.pacing === 'object' ? JSON.stringify(cat.pacing) : cat.pacing}`;
  } catch (e) {
    info.textContent = `Failed to load category: ${e.message}`;
  }
}

async function loadSample() {
  const sample = await api('/api/sample-project');
  el('project-json').value = pretty(sample);
  if (!el('title').value) el('title').value = sample.title || '';
  clearMsg();
}

function validateJsonLocal() {
  const raw = el('project-json').value;
  try {
    const obj = JSON.parse(raw);
    if (!obj || typeof obj !== 'object' || Array.isArray(obj)) throw new Error('Top-level JSON must be an object');
    showMsg('ok', 'JSON syntax is valid. Server-side project validation runs on submit.');
    return obj;
  } catch (e) {
    showMsg('error', `JSON parse error: ${e.message}`);
    return null;
  }
}

function formatJobMeta(job) {
  const parts = [];
  if (job.created_at) parts.push(`created: ${job.created_at}`);
  if (job.updated_at) parts.push(`updated: ${job.updated_at}`);
  if (job.payload && job.payload.category_id) parts.push(`category: ${job.payload.category_id}`);
  if (job.payload && job.payload.variant_id) parts.push(`variant: ${job.payload.variant_id}`);
  if (job.artifacts && job.artifacts.output_dir) parts.push(`output: ${job.artifacts.output_dir}`);
  return parts.join(' · ');
}

function renderJobs(jobs) {
  const container = el('jobs');
  container.innerHTML = '';
  el('jobs-meta').textContent = `${jobs.length} job(s)`;
  const tpl = el('job-template');
  for (const job of jobs) {
    const node = tpl.content.firstElementChild.cloneNode(true);
    node.querySelector('.job-title').textContent = (job.payload && job.payload.title) || job.job_id;
    node.querySelector('.job-id').textContent = job.job_id;
    const status = node.querySelector('.job-status');
    status.textContent = job.status || 'unknown';
    status.classList.add(String(job.status || '').toLowerCase());
    node.querySelector('.job-meta').textContent = formatJobMeta(job);
    const err = job.error || (job.payload && job.payload.error_detail) || '';
    node.querySelector('.job-error').textContent = err ? String(err).slice(0, 1000) : '';

    const details = {
      artifacts: job.artifacts || {},
      qa_summary: job.qa_summary || null,
      scenes: job.scenes || [],
      error: job.error || null,
    };
    node.querySelector('.job-details').textContent = pretty(details);

    node.querySelector('.btn-retry').addEventListener('click', async () => {
      try {
        await api(`/api/jobs/${encodeURIComponent(job.job_id)}/retry`, { method: 'POST' });
        await refreshJobs();
      } catch (e) { alert(`Retry failed: ${e.message}`); }
    });
    node.querySelector('.btn-refresh').addEventListener('click', refreshJobs);
    container.appendChild(node);
  }
}

async function refreshJobs() {
  try {
    const jobs = await api('/api/jobs');
    renderJobs(jobs);
  } catch (e) {
    console.error(e);
  }
}

async function submitJob() {
  clearMsg();
  const raw = el('project-json').value;
  let project;
  try { project = JSON.parse(raw); } catch (e) { showMsg('error', `Invalid JSON: ${e.message}`); return; }

  const body = {
    idea: el('idea').value,
    title: el('title').value,
    category_id: el('category').value,
    variant_id: el('variant').value,
    output_dir: el('output-dir').value,
    project,
  };

  const btn = el('submit-job');
  btn.disabled = true;
  btn.textContent = 'Submitting...';
  try {
    const job = await api('/api/jobs', { method: 'POST', body: JSON.stringify(body) });
    showMsg('ok', `Job created: ${job.job_id}\nStatus: ${job.status}\nOutput: ${(job.artifacts && job.artifacts.output_dir) || ''}`);
    await refreshJobs();
  } catch (e) {
    const detail = e.detail;
    if (detail && typeof detail === 'object' && detail.errors) {
      showMsg('error', `Validation failed:\n- ${detail.errors.join('\n- ')}`);
    } else {
      showMsg('error', `Submit failed: ${e.message}`);
    }
  } finally {
    btn.disabled = false;
    btn.textContent = 'Submit Render Job';
  }
}

document.addEventListener('DOMContentLoaded', async () => {
  el('category').addEventListener('change', onCategoryChange);
  el('load-sample').addEventListener('click', () => loadSample().catch(e => showMsg('error', e.message)));
  el('validate-json').addEventListener('click', validateJsonLocal);
  el('submit-job').addEventListener('click', () => submitJob().catch(e => showMsg('error', e.message)));
  el('refresh-jobs').addEventListener('click', () => refreshJobs().catch(e => showMsg('error', e.message)));

  await loadHealth();
  await loadTemplates().catch(e => showMsg('error', `Template load failed: ${e.message}`));
  await loadSample().catch(e => console.error(e));
  await refreshJobs().catch(e => console.error(e));
  setInterval(() => { refreshJobs().catch(() => {}); }, 5000);
});
