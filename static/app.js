let pipelineChart = null;
let phaseChart = null;
let ws = null;
let reconnectTimer = null;
let _allLeads = [];
let _objections = [];
let _activeObjCat = "Todos";

const PIPELINE_STAGES = [
  "Adicionado no CRM","Apresentação Enviada","Confirmação Enviada","Diagnóstico Feito",
  "Mensagem Campeão 1","Registrado no CRM 1","Doc DIAG Preenchido","Proposta Elaborada",
  "Confirmação Proposta","Proposta Apresentada","Mensagem Campeão 2","Registrado no CRM 2",
  "Confirmação Negociação","Negociação Iniciada","Mensagem Campeão 3","Contrato Formulado",
  "Registrado no CRM 3","Contrato Assinado"
];

// ─── WebSocket ────────────────────────────────────────────────
function connectWS() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${proto}://${location.host}/ws`);
  ws.onopen  = () => { setLive("connected","Ao vivo"); clearTimeout(reconnectTimer); };
  ws.onmessage = e => { const m = JSON.parse(e.data); if (m.type === "update") renderSummary(m.data); };
  ws.onclose = () => { setLive("error","Reconectando..."); reconnectTimer = setTimeout(connectWS, 5000); };
  ws.onerror = () => ws.close();
}
function setLive(s, l) {
  document.getElementById("live-dot").className = "live-dot " + s;
  document.getElementById("live-label").textContent = l;
}

// ─── Init ─────────────────────────────────────────────────────
async function init() {
  try {
    const data = await api("/api/dashboard");
    renderSummary(data);
    if (data.leads) { _allLeads = data.leads; renderLeadCards(_allLeads); }
    else { loadLeads(); }
  } catch(e) { console.error(e); }
  await loadObjections("Todos");
  connectWS();
}

// ─── Render summary (from WS or API) ─────────────────────────
function renderSummary(data) {
  document.getElementById("last-update").textContent =
    "Atualizado: " + new Date(data.generated_at).toLocaleTimeString("pt-BR");

  const demo = data.demo_mode;
  document.getElementById("demo-badge").classList.toggle("hidden", !demo);
  const srcBadge = document.getElementById("source-badge");
  if (!demo && data.source) {
    srcBadge.classList.remove("hidden");
    srcBadge.textContent = data.source;
  } else { srcBadge.classList.add("hidden"); }

  renderKPIs(data.totals);
  renderPipelineChart(data.stage_done);
  renderPhaseChart(data.phase_counts);
  renderLeaderboard(data.leaderboard);
  renderInsights(data.insights);
  loadHistory();

  // Lead cards come from full API call only (too heavy for WS)
}

// ─── KPIs ─────────────────────────────────────────────────────
function renderKPIs(t) {
  if (!t) return;
  const total = t.leads || 0;
  set("kpi-leads", fmt(t.leads));
  set("kpi-leads-sub", `Ativos: ${fmt(t.active)}`);
  set("kpi-diags", fmt(t.diags));
  set("kpi-diags-sub", total ? `${pct(t.diags, total)}% dos leads` : "");
  set("kpi-proposals", fmt(t.proposals));
  set("kpi-proposals-sub", total ? `${pct(t.proposals, total)}% dos leads` : "");
  set("kpi-closings", fmt(t.closings));
  set("kpi-closings-sub", total ? `${pct(t.closings, total)}% dos leads` : "");
  set("kpi-losts", fmt(t.losts));
  set("kpi-losts-sub", total ? `${pct(t.losts, total)}% dos leads` : "");
  set("kpi-conversion", `${t.conversion}%`);
  set("kpi-conversion-sub", `${t.closings || 0} de ${total} leads`);
}

// ─── Pipeline Chart ───────────────────────────────────────────
function renderPipelineChart(stageDone) {
  if (!stageDone) return;
  const ctx = document.getElementById("pipelineChart").getContext("2d");
  const labels = Object.keys(stageDone).map(s => s.length > 18 ? s.slice(0,17)+"…" : s);
  const values = Object.values(stageDone);
  const maxVal = Math.max(...values, 1);
  const colors = values.map(v => {
    const ratio = v / maxVal;
    return ratio >= 0.7 ? "#3fb950" : ratio >= 0.4 ? "#d29922" : "#f85149";
  });

  const cfg = {
    type: "bar",
    data: { labels, datasets: [{ data: values, backgroundColor: colors, borderRadius: 4, borderSkipped: false }] },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: { callbacks: { title: (i) => Object.keys(stageDone)[i[0].dataIndex] } } },
      scales: {
        x: { grid: { color: "#21262d" }, ticks: { color: "#7d8590", font: { size: 10 }, maxRotation: 35 } },
        y: { grid: { color: "#21262d" }, ticks: { color: "#7d8590", stepSize: 1 } },
      },
    },
  };
  if (pipelineChart) { pipelineChart.data = cfg.data; pipelineChart.update("active"); }
  else { pipelineChart = new Chart(ctx, cfg); }
}

// ─── Phase Chart ──────────────────────────────────────────────
function renderPhaseChart(phaseCounts) {
  if (!phaseCounts) return;
  const ctx = document.getElementById("phaseChart").getContext("2d");
  const phaseColors = {
    "Prospecção":  "#58a6ff",
    "Diagnóstico": "#bc8cff",
    "Proposta":    "#d29922",
    "Negociação":  "#6366f1",
    "Fechamento":  "#3fb950",
    "Lost":        "#f85149",
  };
  const labels = Object.keys(phaseCounts);
  const values = Object.values(phaseCounts);
  const colors = labels.map(l => phaseColors[l] || "#7d8590");

  const cfg = {
    type: "doughnut",
    data: { labels, datasets: [{ data: values, backgroundColor: colors, borderColor: "#161b22", borderWidth: 2, hoverOffset: 4 }] },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { position: "bottom", labels: { color: "#7d8590", font: { size: 11 }, padding: 12, boxWidth: 10 } } },
    },
  };
  if (phaseChart) { phaseChart.data = cfg.data; phaseChart.update("active"); }
  else { phaseChart = new Chart(ctx, cfg); }
}

// ─── Leaderboard ──────────────────────────────────────────────
function renderLeaderboard(lb) {
  if (!lb) return;
  const maxTotal = lb[0]?.total || 1;
  document.getElementById("leaderboard").innerHTML = lb.map((m, i) => {
    const pctVal = Math.round((m.total / maxTotal) * 100);
    const medal = i===0?"🥇":i===1?"🥈":i===2?"🥉":m.rank;
    return `<div class="leaderboard-item">
      <span class="rank ${i<3?`rank-${i+1}`:""}"> ${medal}</span>
      <span class="lb-name">${esc(m.source)}</span>
      <div class="lb-bar-wrap"><div class="lb-bar"><div class="lb-bar-fill" style="width:${pctVal}%"></div></div></div>
      <span class="lb-score">${m.total}L</span>
      <span class="lb-tag closed">${m.closed}✓</span>
      <span class="lb-tag lost">${m.lost}✗</span>
    </div>`;
  }).join("");
}

// ─── Insights ─────────────────────────────────────────────────
const ICONS = {
  trophy:`<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/></svg>`,
  alert:`<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`,
  check:`<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg>`,
  info:`<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`,
  target:`<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>`,
  "trending-up":`<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/></svg>`,
};
function renderInsights(ins) {
  if (!ins) return;
  document.getElementById("insights").innerHTML = ins.map(i => `
    <div class="insight-item ${i.type}">
      <div class="insight-icon">${ICONS[i.icon]||""}</div>
      <div><div class="insight-title">${i.title}</div><div class="insight-msg">${i.message}</div></div>
    </div>`).join("");
}

// ─── Lead Cards ───────────────────────────────────────────────
async function loadLeads() {
  try {
    _allLeads = await api("/api/leads");
    renderLeadCards(_allLeads);
  } catch(e) { console.error(e); }
}

function filterLeads() {
  const filter = document.getElementById("lead-filter").value;
  if (filter === "all") return renderLeadCards(_allLeads);
  if (filter === "active")  return renderLeadCards(_allLeads.filter(l => !l.is_closed && !l.is_lost));
  if (filter === "closed")  return renderLeadCards(_allLeads.filter(l => l.is_closed));
  if (filter === "lost")    return renderLeadCards(_allLeads.filter(l => l.is_lost));
}

function renderLeadCards(leads) {
  document.getElementById("lead-count").textContent = `${leads.length} leads`;
  const grid = document.getElementById("lead-grid");
  if (!leads.length) { grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1">Nenhum lead encontrado.</div>`; return; }
  grid.innerHTML = leads.map(l => leadCard(l)).join("");
}

function leadCard(l) {
  const statusClass = l.is_closed ? "closed" : l.is_lost ? "lost" : "";
  const phaseLabel = l.phase || "Prospecção";

  // Mini pipeline bars (18 stages)
  const miniBars = PIPELINE_STAGES.map(stage => {
    const val = (l.stages[stage] || "").toLowerCase();
    const isDone = ["realizado","enviado","efetuado"].includes(val);
    const isLost = val === "lost";
    return `<div class="pipeline-mini-step ${isDone?"done":isLost?"lost":""}"></div>`;
  }).join("");

  const barClass = l.progress_pct >= 80 ? "high" : l.progress_pct >= 40 ? "mid" : "low";

  return `<div class="lead-card ${statusClass}">
    <div class="lead-card-header">
      <div>
        <div class="lead-company">${esc(l.company)}</div>
        <div class="lead-contact">${esc(l.contact)}</div>
      </div>
      <span class="phase-badge phase-${esc(phaseLabel)}">${esc(phaseLabel)}</span>
    </div>

    <div class="pipeline-mini">${miniBars}</div>

    <div class="lead-progress">
      <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--text-muted)">
        <span>${l.done_count} de ${PIPELINE_STAGES.length} etapas</span>
        <span>${l.progress_pct}%</span>
      </div>
      <div class="lead-progress-bar"><div class="lead-progress-fill ${barClass}" style="width:${l.progress_pct}%"></div></div>
    </div>

    <div class="lead-meta">
      ${l.source ? `<span class="lead-chip">Origem: <span>${esc(l.source)}</span></span>` : ""}
      ${l.phone  ? `<span class="lead-chip">Tel: <span>${esc(l.phone)}</span></span>` : ""}
      ${l.furthest_stage ? `<span class="lead-chip">Etapa: <span>${esc(l.furthest_stage)}</span></span>` : ""}
    </div>
  </div>`;
}

// ─── History ──────────────────────────────────────────────────
async function loadHistory() {
  try {
    const rows = await api("/api/history?limit=10");
    const el = document.getElementById("history-list");
    if (!rows.length) { el.innerHTML = `<div class="empty-state">Nenhum snapshot ainda.</div>`; return; }
    el.innerHTML = rows.map(row => {
      const t = row.totals;
      const ts = new Date(row.timestamp).toLocaleString("pt-BR");
      const ins = row.insights?.[0]?.message || "";
      return `<div class="history-item">
        <span class="history-time">${ts}</span>
        <div class="history-metrics">
          <span class="history-metric">Leads: <strong>${fmt(t.leads)}</strong></span>
          <span class="history-metric">Diags: <strong>${fmt(t.diags)}</strong></span>
          <span class="history-metric">Propostas: <strong>${fmt(t.proposals)}</strong></span>
          <span class="history-metric">Fechados: <strong>${fmt(t.closings)}</strong></span>
          <span class="history-metric">Perdidos: <strong>${fmt(t.losts)}</strong></span>
        </div>
        <span class="history-insight">${esc(ins)}</span>
      </div>`;
    }).join("");
  } catch(e) { console.error(e); }
}

// ─── Objections ───────────────────────────────────────────────
async function loadObjections(category) {
  if (category !== undefined) _activeObjCat = category;
  const url = _activeObjCat && _activeObjCat !== "Todos"
    ? `/api/objections?category=${encodeURIComponent(_activeObjCat)}`
    : "/api/objections";
  try {
    _objections = await api(url);
    renderObjections(_objections);
  } catch(e) { console.error(e); }
}

function filterObjections(btn) {
  document.querySelectorAll(".obj-filter-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  loadObjections(btn.dataset.cat);
}

function renderObjections(list) {
  const grid = document.getElementById("obj-grid");
  if (!list.length) {
    grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1">Nenhuma objeção cadastrada. Clique em "Nova Objeção" para começar.</div>`;
    return;
  }
  grid.innerHTML = list.map(o => objCard(o)).join("");
}

function objCard(o) {
  const editIcon = `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>`;
  const delIcon  = `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/></svg>`;
  const upIcon   = `<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="18 15 12 9 6 15"/></svg>`;
  const resp = o.response
    ? `<div class="obj-response-wrap"><div class="obj-response-label">Como contornar</div><div class="obj-response-text">${esc(o.response)}</div></div>`
    : "";
  return `<div class="obj-card" id="obj-${o.id}">
    <div class="obj-card-top">
      <span class="obj-cat-badge cat-${esc(o.category)}">${esc(o.category)}</span>
      <div class="obj-actions">
        <button class="obj-btn edit" onclick="openEditObj(${o.id})">${editIcon}</button>
        <button class="obj-btn delete" onclick="deleteObj(${o.id})">${delIcon}</button>
      </div>
    </div>
    <div class="obj-text">${esc(o.text)}</div>
    ${resp}
    <div class="obj-footer">
      <span class="obj-reporter">${o.reported_by ? "por " + esc(o.reported_by) : ""}</span>
      <div class="obj-freq-wrap">
        <button class="obj-upvote" onclick="upvoteObj(${o.id})">${upIcon} +1</button>
        <span class="obj-freq-count" id="freq-${o.id}">${o.frequency}x</span>
      </div>
    </div>
  </div>`;
}

function openObjModal() {
  document.getElementById("modal-title").textContent = "Nova Objeção";
  ["obj-edit-id","obj-text","obj-reported-by","obj-response"].forEach(id => set(id, ""));
  document.getElementById("obj-category").value = "Preço";
  document.getElementById("obj-frequency").value = "1";
  document.getElementById("obj-modal").classList.remove("hidden");
  document.getElementById("obj-text").focus();
}

function openEditObj(id) {
  const o = _objections.find(x => x.id === id);
  if (!o) return;
  document.getElementById("modal-title").textContent = "Editar Objeção";
  document.getElementById("obj-edit-id").value = id;
  document.getElementById("obj-text").value = o.text;
  document.getElementById("obj-category").value = o.category;
  document.getElementById("obj-frequency").value = o.frequency;
  document.getElementById("obj-reported-by").value = o.reported_by || "";
  document.getElementById("obj-response").value = o.response || "";
  document.getElementById("obj-modal").classList.remove("hidden");
}

function closeObjModal(e) {
  if (e && e.target !== document.getElementById("obj-modal")) return;
  document.getElementById("obj-modal").classList.add("hidden");
}

async function saveObjection() {
  const text = document.getElementById("obj-text").value.trim();
  if (!text) { showToast("Preencha o campo de objeção."); return; }
  const data = {
    text,
    category: document.getElementById("obj-category").value,
    frequency: parseInt(document.getElementById("obj-frequency").value) || 1,
    reported_by: document.getElementById("obj-reported-by").value.trim(),
    response: document.getElementById("obj-response").value.trim(),
  };
  const editId = document.getElementById("obj-edit-id").value;
  try {
    if (editId) { await api(`/api/objections/${editId}`, "PUT", data); showToast("Objeção atualizada."); }
    else { await api("/api/objections", "POST", data); showToast("Objeção cadastrada."); }
    document.getElementById("obj-modal").classList.add("hidden");
    loadObjections();
  } catch(e) { showToast("Erro ao salvar."); }
}

async function deleteObj(id) {
  if (!confirm("Excluir esta objeção?")) return;
  try { await api(`/api/objections/${id}`, "DELETE"); showToast("Excluída."); loadObjections(); }
  catch(e) { showToast("Erro ao excluir."); }
}

async function upvoteObj(id) {
  try {
    const updated = await api(`/api/objections/${id}/upvote`, "POST");
    const el = document.getElementById(`freq-${id}`);
    if (el) { el.textContent = `${updated.frequency}x`; el.style.color = "var(--red)"; setTimeout(() => el.style.color = "", 700); }
    const o = _objections.find(x => x.id === id);
    if (o) o.frequency = updated.frequency;
  } catch(e) { console.error(e); }
}

// ─── Force Refresh ────────────────────────────────────────────
async function forceRefresh() {
  showToast("Atualizando planilha...");
  try {
    const r = await api("/api/refresh", "POST");
    showToast(`Atualizado! ${r.leads} leads carregados.`);
    loadLeads();
  } catch(e) { showToast("Erro ao atualizar."); }
}

// ─── Utils ────────────────────────────────────────────────────
async function api(url, method = "GET", body = null) {
  const opts = { method, headers: { "Content-Type": "application/json" } };
  if (body) opts.body = JSON.stringify(body);
  const res = await fetch(url, opts);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}
function fmt(n)   { return (n===undefined||n===null) ? "—" : Number(n).toLocaleString("pt-BR"); }
function pct(a,b) { return b ? Math.round(a/b*100) : 0; }
function set(id, val) { const el = document.getElementById(id); if (el) el.value !== undefined && el.tagName !== "SPAN" && el.tagName !== "DIV" ? el.value = val : el.textContent = val; }
function esc(s)   { return String(s||"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;"); }
function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg; el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 3000);
}

init();
