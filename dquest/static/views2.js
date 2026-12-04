/* DQuestReview: protocol, reporting, GRADE, meta-analysis, evidence map, search, stopping, settings. */
"use strict";

const fmtN = (x, pct) => (x == null || Number.isNaN(x) ? "–" : pct ? (100 * x).toFixed(1) + "%" : Math.abs(x) >= 100 ? x.toFixed(1) : x.toFixed(2));
const fmtP = (p) => (p == null ? "–" : p < 0.001 ? "< 0.001" : p.toFixed(3));
const pEq = (p) => (p != null && p < 0.001 ? "p < 0.001" : "p = " + fmtP(p));
const svgEl = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
function saveBlob(text, name, type = "text/plain") {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name; a.click();
}

/* ------------------------------------------------------------ protocol */
async function viewProtocol() {
  const p = S.project, m = p.method, own = isOwner(), dis = own ? "" : "disabled";
  if (!S.methods) S.methods = await api("GET", "/api/methods");
  const types = Object.entries(S.methods.review_types);
  app.innerHTML = `<div class="grid g2"><div class="panel"><h2>Review protocol</h2><form id="pf">
    <label>Title</label><input name="name" value="${esc(p.name)}" ${dis}>
    <label>Type of evidence synthesis</label><select name="review_type" ${dis}>${types.map(([k, t]) => `<option value="${k}" ${k === p.review_type ? "selected" : ""}>${esc(t.name)}</option>`).join("")}</select>
    <label>Protocol registration <span class="hint">e.g. PROSPERO CRD42024…, OSF DOI</span></label><input name="registration" value="${esc(p.registration || "")}" ${dis}>
    <h3 style="margin-top:16px">${esc(m.framework === "PCC" ? "Population – Concept – Context (PCC)" : m.framework === "PICO" ? "PICO" : "CoCoPop")}</h3>
    ${m.framework_fields.map(([k, label, hint]) => `<label>${esc(label)} <span class="hint">${esc(hint)}</span></label><textarea name="fw_${k}" rows="2" ${dis}>${esc(p.framework[k] || "")}</textarea>`).join("")}
    <label>Review question <span class="hint">one sentence</span></label><textarea name="question" ${dis}>${esc(p.question)}</textarea>
    <label>Inclusion criteria <span class="hint">used by relevance ranking and Claude</span></label><textarea name="criteria_include" rows="4" ${dis}>${esc(p.criteria_include)}</textarea>
    <label>Exclusion criteria</label><textarea name="criteria_exclude" rows="3" ${dis}>${esc(p.criteria_exclude)}</textarea>
    ${own ? `<div class="row" style="margin-top:14px"><button class="primary">Save protocol</button></div>` : ""}</form></div>
    <div><div class="panel"><h2>Methods for a ${esc(m.name.toLowerCase())}</h2>
      <dl class="kv"><dt>Question framework</dt><dd>${esc(m.framework)}</dd><dt>Reporting guideline</dt><dd>${esc(m.reporting)}</dd>
      <dt>Unit of inclusion</dt><dd>${esc(m.unit)}</dd>
      ${Object.entries(m.modules).map(([k, v]) => `<dt>${{ rob: "Critical appraisal", grade: "GRADE certainty", meta: "Meta-analysis", map: "Evidence map" }[k]}</dt><dd><span class="pill ${v === "required" ? "include" : v === "off" ? "exclude" : "maybe"}">${v}</span></dd>`).join("")}
      <dt>Suggested appraisal tools</dt><dd>${m.rob_tools.length ? esc(m.rob_tools.map((t) => ({ rob2: "RoB 2", robins_i: "ROBINS-I", nos_cohort: "Newcastle–Ottawa", quadas2: "QUADAS-2", casp_qual: "CASP qualitative" }[t] || t)).join(", ")) : "Custom tool (e.g. AMSTAR 2)"}</dd></dl>
      <h3 style="margin-top:14px">Exclusion reasons</h3><p class="small">${p.exclusion_reasons.map(esc).join(" · ")}</p>
      <p class="muted small">Based on ${esc(m.framework)}. ${own ? `Edit, add (e.g. a wrong analytical approach) or reorder them in <a href="#/p/${p.id}/settings">Settings</a>; full-text reasons appear word for word in the flow diagram.` : ""}</p>
      <h3 style="margin-top:14px">Standards applied</h3><ul class="small">${m.guidance.map((g) => `<li>${esc(g)}</li>`).join("")}</ul>
      <p class="muted small">Changing the review type changes the question framework, reporting checklist, flow-diagram wording and which modules appear. Existing data is kept.</p></div></div></div>`;
  if (!own) return;
  $("#pf").onsubmit = async (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    const framework = {};
    for (const k of Object.keys(f)) if (k.startsWith("fw_")) { framework[k.slice(3)] = f[k]; delete f[k]; }
    f.framework = { ...p.framework, ...framework };
    await api("PATCH", `/api/projects/${p.id}`, f);
    toast("Protocol saved");
    S.project = null; route();
  };
}

/* ------------------------------------------------------------ reporting checklist */
async function viewReporting() {
  const r = await api("GET", P("/reporting"));
  const done = r.items.filter((i) => i.status === "done" || i.status === "na").length;
  let sec = "";
  app.innerHTML = `<div class="panel"><div class="row"><h2 style="margin:0">${esc(r.checklist)} checklist</h2><span class="spacer"></span>
    <span class="muted">${done} / ${r.items.length} items addressed</span>
    <a class="btn" href="${dl("/export/reporting?fmt=xlsx")}">Excel</a><a class="btn" href="${dl("/export/reporting?fmt=csv")}">CSV</a></div>
    <div class="bar" style="margin:10px 0"><span style="width:${(100 * done) / r.items.length}%;background:var(--inc)"></span></div>
    <p class="muted small">Record where each item is reported in your manuscript. Changes save automatically. ${r.checklist === "PRISMA-ScR" ? "Items 12 and 16 (critical appraisal) are optional for scoping reviews." : ""}</p>
    <div class="scroll-x"><table><tr><th>#</th><th>Topic</th><th>Checklist item</th><th style="width:140px">Status</th><th style="width:220px">Location reported</th></tr>
    ${r.items.map((i) => {
      const head = i.section !== sec ? `<tr><td colspan="5" style="background:var(--bg)"><b>${esc((sec = i.section))}</b></td></tr>` : "";
      return head + `<tr data-item="${esc(i.item)}"><td><b>${esc(i.item)}</b></td><td>${esc(i.topic)}</td><td class="small">${esc(i.text)}</td>
        <td><select class="st">${[["", "–"], ["done", "Reported"], ["partial", "Partly"], ["na", "Not applicable"]].map(([v, l]) => `<option value="${v}" ${i.status === v ? "selected" : ""}>${l}</option>`).join("")}</select></td>
        <td><input class="loc" value="${esc(i.location)}" placeholder="e.g. Methods, p.5"></td></tr>`;
    }).join("")}</table></div></div>`;
  $$("tr[data-item]").forEach((tr) => {
    const save = async () => api("PUT", P(`/reporting/${encodeURIComponent(tr.dataset.item)}`), { status: $(".st", tr).value, location: $(".loc", tr).value });
    $(".st", tr).onchange = save;
    $(".loc", tr).onchange = save;
  });
}

/* ------------------------------------------------------------ GRADE */
const G_DOMAINS = [["risk_of_bias", "Risk of bias"], ["inconsistency", "Inconsistency"], ["indirectness", "Indirectness"], ["imprecision", "Imprecision"], ["publication_bias", "Publication bias"]];
const G_UP = [["large_effect", "Large effect", [0, 1, 2]], ["dose_response", "Dose–response gradient", [0, 1]], ["confounding", "Plausible confounding would reduce the effect", [0, 1]]];
const certClass = (c) => ({ High: "include", Moderate: "include", Low: "maybe", "Very low": "exclude" }[c]);

async function viewGrade(editId) {
  const list = await api("GET", P("/grade"));
  app.innerHTML = `<div class="panel"><div class="row"><h2 style="margin:0">GRADE: Summary of findings</h2><span class="spacer"></span>
    <a class="btn" href="${dl("/export/grade?fmt=xlsx")}">Excel</a><a class="btn" href="${dl("/export/grade?fmt=csv")}">CSV</a><button class="primary" id="addg">+ Outcome</button></div>
    <p class="muted small">Certainty starts High for randomised trials and Low for observational studies, is rated down for serious (−1) or very serious (−2) concerns, and may be rated up (mainly for observational evidence). Give a reason for every judgment.</p>
    ${list.length ? `<div class="scroll-x"><table><tr><th>Outcome</th><th>Studies (participants)</th><th>Design</th>${G_DOMAINS.map(([, l]) => `<th>${l}</th>`).join("")}<th>Effect</th><th>Certainty</th></tr>
    ${list.map((g) => `<tr class="click" data-g="${g.id}"><td><b>${esc(g.outcome)}</b><br><span class="muted small">${esc(g.importance || "")}</span></td>
      <td>${esc(g.n_studies || "–")} (${esc(g.n_participants || "–")})</td><td class="small">${g.design === "obs" ? "Observational" : "RCTs"}</td>
      ${G_DOMAINS.map(([k]) => { const l = +(g.domains?.[k]?.level || 0); return `<td class="small" title="${esc(g.domains?.[k]?.reason || "")}">${["Not serious", "Serious", "Very serious"][l]}</td>`; }).join("")}
      <td class="small">${esc(g.effect_relative || "")}<br>${esc(g.effect_absolute || "")}</td>
      <td><span style="font-size:1.1em;letter-spacing:1px">${g.symbols}</span> <span class="pill ${certClass(g.certainty)}">${g.certainty}</span></td></tr>`).join("")}</table></div>`
    : `<p>No outcomes yet. Add one per critical or important outcome (usually up to 7).</p>`}</div><div id="gform"></div>`;
  $("#addg").onclick = () => gradeForm(null);
  $$("tr[data-g]").forEach((tr) => (tr.onclick = () => gradeForm(list.find((g) => g.id === +tr.dataset.g))));
  if (editId) gradeForm(list.find((g) => g.id === editId));
}

function gradeForm(g) {
  g = g || { design: "rct", domains: {}, upgrades: {} };
  const lvl = (k) => +(g.domains?.[k]?.level || 0);
  $("#gform").innerHTML = `<div class="panel"><h3>${g.id ? "Edit outcome" : "New outcome"}</h3><form id="gf">
    <div class="grid g2"><div><label>Outcome</label><input name="outcome" value="${esc(g.outcome || "")}" required placeholder="e.g. Pain intensity at 12 weeks"></div>
    <div><label>Importance</label><select name="importance">${["Critical", "Important", "Not important"].map((x) => `<option ${g.importance === x ? "selected" : ""}>${x}</option>`).join("")}</select></div>
    <div><label>No. of studies</label><input name="n_studies" value="${esc(g.n_studies || "")}"></div>
    <div><label>No. of participants</label><input name="n_participants" value="${esc(g.n_participants || "")}"></div>
    <div><label>Study design</label><select name="design"><option value="rct" ${g.design !== "obs" ? "selected" : ""}>Randomised trials (start High)</option><option value="obs" ${g.design === "obs" ? "selected" : ""}>Observational studies (start Low)</option></select></div></div>
    <h3 style="margin-top:14px">Rating down</h3>
    ${G_DOMAINS.map(([k, l]) => `<div class="row" style="margin:6px 0"><span style="width:150px">${l}</span>
      <select name="d_${k}" style="max-width:190px">${["Not serious", "Serious (−1)", "Very serious (−2)"].map((t, i) => `<option value="${i}" ${lvl(k) === i ? "selected" : ""}>${t}</option>`).join("")}</select>
      <input name="r_${k}" placeholder="Reason / footnote" value="${esc(g.domains?.[k]?.reason || "")}"></div>`).join("")}
    <h3 style="margin-top:14px">Rating up</h3>
    ${G_UP.map(([k, l, opts]) => `<div class="row" style="margin:6px 0"><span style="width:330px">${l}</span><select name="u_${k}" style="max-width:120px">${opts.map((o) => `<option value="${o}" ${+(g.upgrades?.[k] || 0) === o ? "selected" : ""}>${o ? "+" + o : "No"}</option>`).join("")}</select></div>`).join("")}
    <div class="grid g2"><div><label>Relative effect (95% CI)</label><input name="effect_relative" value="${esc(g.effect_relative || "")}" placeholder="e.g. RR 0.49 (0.34 to 0.70)"></div>
    <div><label>Absolute effect</label><input name="effect_absolute" value="${esc(g.effect_absolute || "")}" placeholder="e.g. 23 fewer per 1,000 (from 30 to 14 fewer)"></div></div>
    <label>Other footnotes</label><textarea name="footnotes">${esc(g.footnotes || "")}</textarea>
    <p id="gcert" class="ai-box"></p>
    <div class="row"><button class="primary">Save</button>${g.id ? `<button type="button" class="danger" id="gdel">Delete</button>` : ""}</div></form></div>`;
  const collect = () => {
    const f = Object.fromEntries(new FormData($("#gf")));
    const d = { outcome: f.outcome, importance: f.importance, n_studies: f.n_studies, n_participants: f.n_participants, design: f.design,
      effect_relative: f.effect_relative, effect_absolute: f.effect_absolute, footnotes: f.footnotes, domains: {}, upgrades: {} };
    G_DOMAINS.forEach(([k]) => (d.domains[k] = { level: +f["d_" + k], reason: f["r_" + k] }));
    G_UP.forEach(([k]) => (d.upgrades[k] = +f["u_" + k]));
    return d;
  };
  const live = () => {
    const d = collect();
    const start = d.design === "obs" ? 2 : 4;
    const down = G_DOMAINS.reduce((a, [k]) => a + d.domains[k].level, 0);
    const up = G_UP.reduce((a, [k]) => a + d.upgrades[k], 0);
    const lv = Math.max(1, Math.min(4, start - down + up));
    $("#gcert").innerHTML = `Certainty: <b style="font-size:1.1em">${"⊕".repeat(lv)}${"◯".repeat(4 - lv)} ${["", "Very low", "Low", "Moderate", "High"][lv]}</b>
      <span class="muted small">(start ${["", "", "Low", "", "High"][start]}, −${down}, +${up})</span>`;
  };
  $("#gf").oninput = live; live();
  $("#gform").scrollIntoView({ behavior: "smooth" });
  $("#gf").onsubmit = async (e) => {
    e.preventDefault();
    const d = collect();
    if (g.id) await api("PUT", P(`/grade/${g.id}`), { data: d }); else await api("POST", P("/grade"), { data: d });
    toast("Saved"); viewGrade();
  };
  $("#gdel") && ($("#gdel").onclick = async () => { if (confirm("Delete this outcome?")) { await api("DELETE", P(`/grade/${g.id}`)); viewGrade(); } });
}

/* ------------------------------------------------------------ meta-analysis */
async function viewMeta(openId) {
  const L = await api("GET", P("/ma"));
  S.maMeta = L;
  const types = { binary: "Dichotomous (events / totals)", continuous: "Continuous (mean, SD, N)", proportion: "Single proportions (prevalence)", generic: "Generic inverse variance (estimate + CI)" };
  app.innerHTML = `<div class="split" style="grid-template-columns:300px 1fr"><div>
    <div class="panel"><h3>Analyses</h3>${L.analyses.length ? `<table>${L.analyses.map((a) => `<tr class="click" data-a="${a.id}"><td><b>${esc(a.name)}</b><br><span class="muted small">${esc(L.measures[a.data_type][a.measure])} · k=${a.k}</span></td></tr>`).join("")}</table>` : `<p class="muted">None yet.</p>`}</div>
    <div class="panel"><h3>New analysis</h3><form id="maf"><label>Outcome / analysis name</label><input name="name" required placeholder="e.g. Pain at 12 weeks">
      <label>Data type</label><select name="data_type" id="mdt">${Object.entries(types).map(([k, l]) => `<option value="${k}">${l}</option>`).join("")}</select>
      <label>Effect measure</label><select name="measure" id="mms"></select>
      <p class="muted small">Rows are created for every included study; enter the numbers in the grid.</p>
      <button class="primary">Create</button></form></div></div>
    <div id="mamain"><div class="panel"><p class="muted">Select or create an analysis. Random-effects models use REML by default (as R's meta/metafor); DerSimonian–Laird, fixed effect and the Hartung–Knapp adjustment are available. Every analysis can be exported as an R or Stata script that reproduces it.</p></div></div></div>`;
  const fillMs = () => ($("#mms").innerHTML = Object.entries(L.measures[$("#mdt").value]).map(([k, l]) => `<option value="${k}">${l}</option>`).join(""));
  $("#mdt").onchange = fillMs; fillMs();
  if (S.project.review_type === "prevalence_review") { $("#mdt").value = "proportion"; fillMs(); }
  $("#maf").onsubmit = async (e) => {
    e.preventDefault();
    const r = await api("POST", P("/ma"), Object.fromEntries(new FormData(e.target)));
    viewMeta(r.id);
  };
  $$("tr[data-a]").forEach((tr) => (tr.onclick = () => openAnalysis(+tr.dataset.a)));
  if (openId) openAnalysis(openId);
}

async function openAnalysis(aid, preloaded) {
  const a = preloaded || await api("GET", P(`/ma/${aid}`));
  const L = S.maMeta, cols = L.inputs[a.data_type], res = a.result, st = a.settings;
  const pct = a.data_type === "proportion";
  const errs = Object.fromEntries(res.errors.map((e) => [e.label, e.error]));
  $("#mamain").innerHTML = `<div class="panel"><div class="row"><h2 style="margin:0">${esc(a.name)}</h2><span class="spacer"></span>
      <a class="btn" href="${dl(`/ma/${a.id}/script?lang=r`)}">R script</a><a class="btn" href="${dl(`/ma/${a.id}/script?lang=stata`)}">Stata do-file</a>
      <a class="btn" href="${dl("/export/meta?fmt=xlsx")}">Results (Excel)</a><button class="danger" id="madel">Delete</button></div>
    <div class="row" style="margin-top:10px">
      <select id="mmeasure" style="max-width:300px">${Object.entries(L.measures[a.data_type]).map(([k, l]) => `<option value="${k}" ${k === a.measure ? "selected" : ""}>${l}</option>`).join("")}</select>
      <select id="mmethod" style="max-width:300px">${[["REML", "Random effects: REML"], ["DL", "Random effects: DerSimonian–Laird"], ["FE", "Fixed effect (inverse variance)"]].map(([k, l]) => `<option value="${k}" ${st.method === k ? "selected" : ""}>${l}</option>`).join("")}</select>
      <label class="small" style="margin:0;font-weight:400"><input type="checkbox" id="mhk" ${st.hksj ? "checked" : ""}> Hartung–Knapp CI</label></div></div>
    <div class="panel"><h3>Data</h3><div class="scroll-x"><table id="grid"><tr><th>Use</th><th>Study</th><th>Subgroup</th>${cols.map(([, l]) => `<th>${esc(l)}</th>`).join("")}<th></th></tr>
      ${a.rows.map((r) => gridRow(r, cols, errs[r.label])).join("")}</table></div>
      <div class="row" style="margin-top:10px"><button id="addrow">+ Row</button><button id="paste" title="Paste tab-separated rows copied from Excel: study, subgroup, then the data columns">Paste from Excel</button><span class="spacer"></span><button class="primary" id="run">Save & run</button></div></div>
    <div id="mares"></div>`;
  const bindDel = () => $$("#grid .rmrow").forEach((b) => (b.onclick = () => b.closest("tr").remove()));
  bindDel();
  $("#addrow").onclick = () => { $("#grid").insertAdjacentHTML("beforeend", gridRow({ label: "", subgroup: "", included: 1, data: {} }, cols)); bindDel(); };
  $("#paste").onclick = () => {
    const t = prompt("Paste rows (tab-separated): study, subgroup, " + cols.map(([, l]) => l).join(", "));
    if (!t) return;
    t.trim().split(/\r?\n/).forEach((line) => {
      const c = line.split("\t");
      const data = {}; cols.forEach(([k], i) => (data[k] = (c[i + 2] || "").trim()));
      $("#grid").insertAdjacentHTML("beforeend", gridRow({ label: c[0] || "", subgroup: c[1] || "", included: 1, data }, cols));
    });
    bindDel();
  };
  const save = async () => {
    await api("PATCH", P(`/ma/${a.id}`), { measure: $("#mmeasure").value, settings: { method: $("#mmethod").value, hksj: $("#mhk").checked } });
    const rows = $$("#grid tr[data-row]").map((tr) => ({
      ref_id: tr.dataset.ref ? +tr.dataset.ref : null, label: $(".lab", tr).value, subgroup: $(".sg", tr).value, included: $(".inc", tr).checked,
      data: Object.fromEntries(cols.map(([k]) => [k, $(`[data-k="${k}"]`, tr).value])),
    }));
    const r = await api("PUT", P(`/ma/${a.id}/rows`), { rows });
    openAnalysis(a.id, r);
  };
  $("#run").onclick = save;
  ["#mmeasure", "#mmethod", "#mhk"].forEach((s) => ($(s).onchange = save));
  $("#madel").onclick = async () => { if (confirm("Delete this analysis?")) { await api("DELETE", P(`/ma/${a.id}`)); viewMeta(); } };
  renderMetaResults(a, res, pct);
}

function gridRow(r, cols, err) {
  return `<tr data-row ${r.ref_id ? `data-ref="${r.ref_id}"` : ""} ${err ? `title="${esc(err)}" style="background:var(--exc-bg)"` : ""}>
    <td><input type="checkbox" class="inc" ${r.included !== 0 ? "checked" : ""}></td>
    <td><input class="lab" value="${esc(r.label)}" style="min-width:130px"></td><td><input class="sg" value="${esc(r.subgroup || "")}" style="width:110px"></td>
    ${cols.map(([k]) => `<td><input data-k="${k}" value="${esc(r.data[k] ?? "")}" inputmode="decimal" style="width:90px"></td>`).join("")}
    <td><button class="small danger rmrow" title="Remove row">✕</button>${err ? `<div class="small" style="color:var(--exc)">${esc(err)}</div>` : ""}</td></tr>`;
}

function renderMetaResults(a, res, pct) {
  const box = $("#mares");
  if (!res.overall) { box.innerHTML = `<div class="panel"><p class="muted">Enter data for at least one study and press “Save & run”.</p></div>`; return; }
  const ov = res.overall, key = a.settings.method === "FE" ? "fixed" : "random", m = ov[key];
  const modelName = { REML: "Random effects (REML)", DL: "Random effects (DerSimonian–Laird)", FE: "Fixed effect (inverse variance)" }[a.settings.method] + (a.settings.hksj && key === "random" ? " with Hartung–Knapp CI" : "");
  const est = (v) => fmtN(v, pct);
  const smallK = ov.k < 10;
  box.innerHTML = `<div class="panel"><h3>Pooled result</h3>
    <div class="grid g4"><div class="stat"><span class="muted">${esc(res.measure_name)}</span><b>${est(m.est_bt)}</b><span class="small">95% CI ${est(m.lo_bt)} to ${est(m.hi_bt)}</span></div>
    <div class="stat"><span class="muted">Studies</span><b>${ov.k}</b><span class="small">${pEq(m.p)} (${m.dist || "z"} test)</span></div>
    <div class="stat"><span class="muted">I²</span><b>${ov.I2.toFixed(1)}%</b><span class="small">τ² = ${ov.tau2.toFixed(4)} · Q = ${ov.Q.toFixed(2)}, df = ${ov.df}, ${pEq(ov.pQ)}</span></div>
    <div class="stat"><span class="muted">95% prediction interval</span><b style="font-size:1.2rem">${m.pi_lo_bt != null ? `${est(m.pi_lo_bt)} to ${est(m.pi_hi_bt)}` : "–"}</b><span class="small">${m.pi_lo_bt != null ? "t distribution, k − 2 df" : "needs ≥ 3 studies"}</span></div></div>
    <p class="small muted">${esc(modelName)}${res.measure === "PFT" ? ` · back-transformed with Miller's formula (harmonic mean N = ${res.n_harmonic.toFixed(0)})` : ""}${res.ratio ? " · pooled on the log scale" : ""}</p>
    <div class="scroll-x" style="margin-top:10px">${forestSVG(res, key, pct)}</div>
    <div class="row"><button id="dlforest">Download forest plot (SVG)</button></div></div>
    <div class="grid g2"><div class="panel"><h3>Small-study effects</h3>${funnelSVG(res)}
      ${res.egger ? `<p class="small">Egger's test: intercept ${res.egger.intercept.toFixed(2)} (SE ${res.egger.se.toFixed(2)}), t = ${res.egger.t.toFixed(2)}, df = ${res.egger.df}, ${pEq(res.egger.p)}</p>` : ""}
      ${smallK ? `<p class="small" style="color:var(--may)">⚠ Fewer than 10 studies: funnel plots and Egger's test have too little power to be informative (Cochrane Handbook 13.3.5.4).</p>` : ""}</div>
    <div class="panel"><h3>Sensitivity: leave-one-out</h3>${res.leave_one_out.length ? `<table><tr><th>Omitted</th><th>Estimate (95% CI)</th><th>I²</th></tr>
      ${res.leave_one_out.map((l) => `<tr><td>${esc(l.omitted)}</td><td>${est(l.est)} (${est(l.lo)} to ${est(l.hi)})</td><td>${l.I2.toFixed(0)}%</td></tr>`).join("")}</table>` : `<p class="muted">Needs ≥ 3 studies.</p>`}
      <p class="muted small">For risk-of-bias sensitivity analyses, untick high-risk studies in the data grid and re-run.</p></div></div>
    ${res.subgroups ? `<div class="panel"><h3>Subgroup analysis</h3><table><tr><th>Subgroup</th><th>k</th><th>Estimate (95% CI)</th><th>I²</th></tr>
      ${res.subgroups.groups.map((g) => `<tr><td>${esc(g.subgroup)}</td><td>${g.k}</td><td>${est(g.est_bt)} (${est(g.lo_bt)} to ${est(g.hi_bt)})</td><td>${g.I2.toFixed(0)}%</td></tr>`).join("")}</table>
      <p class="small">Test for subgroup differences: Q = ${res.subgroups.Q_between.toFixed(2)}, df = ${res.subgroups.df}, ${pEq(res.subgroups.p)}</p></div>` : ""}`;
  $("#dlforest").onclick = () => saveBlob(forestSVG(res, key, pct, true), `${a.name.replace(/\W+/g, "_")}_forest.svg`, "image/svg+xml");
}

function niceTicks(lo, hi, n = 5) {
  const span = hi - lo || 1, step0 = span / n, mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((x) => x * mag).find((x) => span / x <= n) || mag * 10;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}

function forestSVG(res, key, pct, standalone) {
  const studies = res.studies, ov = res.overall, m = ov[key];
  const log = res.ratio;
  const T = (v) => (log ? Math.log(v) : v);
  const vals = studies.flatMap((s) => [s.lo, s.hi]).concat([m.lo_bt, m.hi_bt]).filter((v) => v != null && Number.isFinite(T(v)));
  let lo = Math.min(...vals.map(T)), hi = Math.max(...vals.map(T));
  if (res.null != null) { lo = Math.min(lo, T(res.null)); hi = Math.max(hi, T(res.null)); }
  const pad = (hi - lo) * 0.05 || 0.1; lo -= pad; hi += pad;
  const W = 900, LW = 210, PW = 380, RW = 310, top = 38, rh = 22;
  const groups = res.subgroups ? res.subgroups.groups.map((g) => g.subgroup) : [null];
  const rows = [];
  groups.forEach((g) => {
    if (g) rows.push({ type: "head", label: g });
    studies.filter((s) => !g || s.subgroup === g).forEach((s) => rows.push({ type: "study", s }));
    if (g) { const sg = res.subgroups.groups.find((x) => x.subgroup === g); rows.push({ type: "sub", g: sg }); }
  });
  if (res.subgroups) studies.filter((s) => !s.subgroup).forEach((s) => rows.push({ type: "study", s }));
  const H = top + rows.length * rh + 95;
  const x = (v) => LW + ((T(v) - lo) / (hi - lo)) * PW;
  const clampX = (v) => Math.max(LW, Math.min(LW + PW, x(v)));
  const maxW = Math.max(...studies.map((s) => (key === "fixed" ? s.w_fixed : s.w_random)));
  const ink = standalone ? "#1d2433" : "var(--ink)", muted = standalone ? "#64708a" : "var(--muted)", line = standalone ? "#c9ced8" : "var(--line)", mark = standalone ? "#2f5fd0" : "var(--accent)";
  let ticks = log ? [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100].filter((t) => Math.log(t) >= lo && Math.log(t) <= hi) : niceTicks(lo, hi);
  if (ticks.length < 2 && log) ticks = [Math.exp(lo), Math.exp(hi)].map((v) => +v.toPrecision(2));
  const diamond = (est, l, h, y, fill) => `<polygon points="${clampX(l)},${y} ${x(est)},${y - 7} ${clampX(h)},${y} ${x(est)},${y + 7}" fill="${fill}"/>`;
  const f = (v) => fmtN(v, pct);
  let out = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" font-family="system-ui, Arial, sans-serif" font-size="12">
    ${standalone ? `<rect width="100%" height="100%" fill="#fff"/>` : ""}
    <text x="4" y="20" font-weight="600" fill="${ink}">Study</text>
    <text x="${LW + PW + 12}" y="20" font-weight="600" fill="${ink}">${svgEl(res.measure_name.split(" (")[0])} [95% CI]</text>
    <text x="${W - 4}" y="20" text-anchor="end" font-weight="600" fill="${ink}">Weight</text>`;
  if (res.null != null) out += `<line x1="${x(res.null)}" y1="${top - 6}" x2="${x(res.null)}" y2="${top + rows.length * rh + 40}" stroke="${muted}" stroke-dasharray="3 3"/>`;
  rows.forEach((r, i) => {
    const y = top + i * rh + rh / 2;
    if (r.type === "head") out += `<text x="4" y="${y + 4}" font-weight="600" font-style="italic" fill="${ink}">${svgEl(r.label)}</text>`;
    if (r.type === "sub") out += `${diamond(r.g.est_bt, r.g.lo_bt, r.g.hi_bt, y, muted)}<text x="14" y="${y + 4}" font-style="italic" fill="${ink}">Subtotal (I² = ${r.g.I2.toFixed(0)}%)</text><text x="${LW + PW + 12}" y="${y + 4}" fill="${ink}">${f(r.g.est_bt)} [${f(r.g.lo_bt)}, ${f(r.g.hi_bt)}]</text>`;
    if (r.type === "study") {
      const s = r.s, w = key === "fixed" ? s.w_fixed : s.w_random, sz = 4 + 8 * Math.sqrt(w / maxW);
      const l = clampX(s.lo), h = clampX(s.hi);
      out += `<g><title>${svgEl(s.label)}: ${f(s.est)} (${f(s.lo)} to ${f(s.hi)}), weight ${w.toFixed(1)}%</title>
        <rect x="0" y="${y - rh / 2}" width="${W}" height="${rh}" fill="transparent"/>
        <text x="${res.subgroups ? 14 : 4}" y="${y + 4}" fill="${ink}">${svgEl(s.label)}</text>
        <line x1="${l}" y1="${y}" x2="${h}" y2="${y}" stroke="${ink}" stroke-width="1.5"/>
        ${x(s.lo) < LW ? `<path d="M${LW + 6},${y - 4} L${LW},${y} L${LW + 6},${y + 4}" fill="none" stroke="${ink}"/>` : ""}
        ${x(s.hi) > LW + PW ? `<path d="M${LW + PW - 6},${y - 4} L${LW + PW},${y} L${LW + PW - 6},${y + 4}" fill="none" stroke="${ink}"/>` : ""}
        <rect x="${x(s.est) - sz / 2}" y="${y - sz / 2}" width="${sz}" height="${sz}" fill="${mark}"/>
        <text x="${LW + PW + 12}" y="${y + 4}" fill="${ink}" font-variant-numeric="tabular-nums">${f(s.est)} [${f(s.lo)}, ${f(s.hi)}]</text>
        <text x="${W - 4}" y="${y + 4}" text-anchor="end" fill="${muted}">${w.toFixed(1)}%</text></g>`;
    }
  });
  const yp = top + rows.length * rh + 16;
  out += `<line x1="0" y1="${yp - 10}" x2="${W}" y2="${yp - 10}" stroke="${line}"/>
    ${diamond(m.est_bt, m.lo_bt, m.hi_bt, yp, ink)}
    <text x="4" y="${yp + 4}" font-weight="600" fill="${ink}">${key === "fixed" ? "Fixed-effect model" : "Random-effects model"}</text>
    <text x="${LW + PW + 12}" y="${yp + 4}" font-weight="600" fill="${ink}">${f(m.est_bt)} [${f(m.lo_bt)}, ${f(m.hi_bt)}]</text>
    <text x="${W - 4}" y="${yp + 4}" text-anchor="end" fill="${muted}">100%</text>`;
  if (m.pi_lo_bt != null && key === "random") out += `<line x1="${clampX(m.pi_lo_bt)}" y1="${yp + 14}" x2="${clampX(m.pi_hi_bt)}" y2="${yp + 14}" stroke="${ink}" stroke-width="1.5" stroke-dasharray="5 3"><title>95% prediction interval ${f(m.pi_lo_bt)} to ${f(m.pi_hi_bt)}</title></line>
    <text x="4" y="${yp + 18}" fill="${muted}">Prediction interval</text><text x="${LW + PW + 12}" y="${yp + 18}" fill="${muted}">[${f(m.pi_lo_bt)}, ${f(m.pi_hi_bt)}]</text>`;
  const ya = yp + 34;
  out += `<line x1="${LW}" y1="${ya}" x2="${LW + PW}" y2="${ya}" stroke="${muted}"/>` +
    ticks.map((t) => `<line x1="${x(t)}" y1="${ya}" x2="${x(t)}" y2="${ya + 4}" stroke="${muted}"/><text x="${x(t)}" y="${ya + 16}" text-anchor="middle" fill="${muted}">${pct ? Math.round(t * 100) + "%" : t}</text>`).join("") +
    `<text x="4" y="${ya + 30}" fill="${muted}">Heterogeneity: I² = ${ov.I2.toFixed(0)}%, τ² = ${ov.tau2.toFixed(4)}, Q = ${ov.Q.toFixed(2)} (df = ${ov.df}, ${pEq(ov.pQ)})${res.subgroups ? ` · Subgroup differences: ${pEq(res.subgroups.p)}` : ""}</text></svg>`;
  return out;
}

function funnelSVG(res) {
  const st = res.studies;
  if (st.length < 3) return `<p class="muted">Needs ≥ 3 studies.</p>`;
  const W = 420, H = 300, L = 50, B = 36, Tp = 10, R = 10;
  const center = res.overall.fixed.est;
  const maxSe = Math.max(...st.map((s) => s.se)) * 1.1;
  const ys = st.map((s) => s.yi).concat([center - 1.96 * maxSe, center + 1.96 * maxSe]);
  const lo = Math.min(...ys), hi = Math.max(...ys);
  const x = (v) => L + ((v - lo) / (hi - lo)) * (W - L - R), y = (se) => Tp + (se / maxSe) * (H - Tp - B);
  const ticks = niceTicks(lo, hi, 5);
  const lab = (t) => (res.ratio ? +Math.exp(t).toPrecision(2) : res.measure === "PLO" ? Math.round(100 / (1 + Math.exp(-t))) + "%" : +t.toFixed(2));
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" style="max-width:${W}px" font-family="system-ui, Arial, sans-serif" font-size="11">
    <polygon points="${x(center)},${y(0)} ${x(center - 1.96 * maxSe)},${y(maxSe)} ${x(center + 1.96 * maxSe)},${y(maxSe)}" fill="var(--bg)" stroke="var(--line)"/>
    <line x1="${x(center)}" y1="${y(0)}" x2="${x(center)}" y2="${y(maxSe)}" stroke="var(--muted)" stroke-dasharray="3 3"/>
    ${st.map((s) => `<circle cx="${x(s.yi)}" cy="${y(s.se)}" r="5" fill="var(--accent)" stroke="var(--panel)" stroke-width="2"><title>${svgEl(s.label)}: SE ${s.se.toFixed(3)}</title></circle>`).join("")}
    <line x1="${L}" y1="${H - B}" x2="${W - R}" y2="${H - B}" stroke="var(--muted)"/>
    ${ticks.map((t) => `<text x="${x(t)}" y="${H - B + 14}" text-anchor="middle" fill="var(--muted)">${lab(t)}</text>`).join("")}
    <text x="${(L + W) / 2}" y="${H - 4}" text-anchor="middle" fill="var(--muted)">${svgEl(res.measure_name.split(" (")[0])}${res.ratio ? " (log scale)" : res.measure === "PFT" ? " (double-arcsine scale)" : ""}</text>
    <text transform="translate(12 ${(H - B) / 2}) rotate(-90)" text-anchor="middle" fill="var(--muted)">Standard error</text>
    ${niceTicks(0, maxSe, 4).map((t) => `<text x="${L - 6}" y="${y(t) + 4}" text-anchor="end" fill="var(--muted)">${t}</text>`).join("")}
  </svg>`;
}

/* ------------------------------------------------------------ evidence map */
async function viewMap() {
  const ov = await api("GET", P("/extraction"));
  const F = ov.fields;
  const value = (sid, fid) => {
    const e = ov.entries.find((x) => x.ref_id === sid && x.user_id === 0) || ov.entries.find((x) => x.ref_id === sid);
    return e ? String(e.data[fid] ?? "").trim() : "";
  };
  const split = (v) => v.split(/;|\n/).map((x) => x.trim()).filter(Boolean);
  const guess = (re) => (F.find((f) => re.test(f.name)) || F[0] || {}).id;
  app.innerHTML = `<div class="panel"><h2>Evidence map</h2>
    <p class="muted small">Built from ${S.project.review_type === "scoping_review" ? "charted" : "extracted"} data of the ${ov.studies.length} included ${esc(S.project.method.unit)} (consensus values where available). Separate several values in one field with “;”.</p>
    ${!F.length || !ov.studies.length ? `<p>Add ${S.project.review_type === "scoping_review" ? "charting" : "extraction"} fields and data for included studies first.</p>` : ""}</div>
    ${F.length && ov.studies.length ? `<div class="grid g2">
      <div class="panel"><div class="row"><h3 style="margin:0">Distribution</h3><span class="spacer"></span><select id="mf1" style="max-width:240px">${F.map((f) => `<option value="${f.id}">${esc(f.name)}</option>`).join("")}</select></div><div id="dist"></div></div>
      <div class="panel"><h3>Publications per year</h3><div id="years"></div></div></div>
    <div class="panel"><div class="row"><h3 style="margin:0">Evidence and gap map</h3><span class="spacer"></span>
      Rows <select id="gr" style="max-width:220px">${F.map((f) => `<option value="${f.id}">${esc(f.name)}</option>`).join("")}</select>
      Columns <select id="gc" style="max-width:220px">${F.map((f) => `<option value="${f.id}">${esc(f.name)}</option>`).join("")}</select>
      <button id="gcsv">CSV</button></div><div id="gap" class="scroll-x" style="margin-top:10px"></div>
      <p class="muted small">Cell = number of ${esc(S.project.method.unit)}. Empty cells are evidence gaps.</p></div>` : ""}`;
  if (!F.length || !ov.studies.length) return;
  $("#mf1").value = guess(/country|region/i);
  $("#gr").value = guess(/intervention|concept/i);
  $("#gc").value = (F.find((f) => /outcome/i.test(f.name)) || F[1] || F[0]).id;
  const bars = (counts, el, unit) => {
    const ent = Object.entries(counts).sort((a, b) => b[1] - a[1]);
    const max = Math.max(1, ...ent.map((e) => e[1]));
    el.innerHTML = ent.length ? `<table>${ent.map(([k, n]) => `<tr title="${esc(k)}: ${n} ${unit}"><td class="cell-trunc" style="max-width:180px">${esc(k)}</td>
      <td style="width:60%"><div style="height:14px;width:${(100 * n) / max}%;background:var(--accent);border-radius:0 4px 4px 0"></div></td><td class="small" style="text-align:right">${n}</td></tr>`).join("")}</table>` : `<p class="muted">No values yet.</p>`;
  };
  const dist = () => {
    const c = {};
    ov.studies.forEach((s) => split(value(s.id, $("#mf1").value)).forEach((v) => (c[v] = (c[v] || 0) + 1)));
    bars(c, $("#dist"), S.project.method.unit);
  };
  const years = {};
  ov.studies.forEach((s) => { const y = (s.label.match(/(\d{4})/) || [])[1] || "n.d."; years[y] = (years[y] || 0) + 1; });
  const ymax = Math.max(1, ...Object.values(years));
  const yk = Object.keys(years).sort();
  $("#years").innerHTML = `<div style="display:flex;align-items:flex-end;gap:2px;height:150px;border-bottom:1px solid var(--line)">${yk.map((y) => `<div title="${y}: ${years[y]}" style="flex:1;background:var(--accent);height:${(100 * years[y]) / ymax}%;border-radius:4px 4px 0 0;min-width:6px"></div>`).join("")}</div>
    <div class="row small muted" style="justify-content:space-between"><span>${yk[0] || ""}</span><span>${yk[yk.length - 1] || ""}</span></div>`;
  let cross = null;
  const gap = () => {
    const rf = $("#gr").value, cf = $("#gc").value, cells = {}, R = new Set(), C = new Set();
    ov.studies.forEach((s) => {
      const rv = split(value(s.id, rf)), cv = split(value(s.id, cf));
      rv.forEach((r) => { R.add(r); cv.forEach((c) => { C.add(c); (cells[r + "\u0000" + c] ||= []).push(s.label); }); });
      cv.forEach((c) => C.add(c));
    });
    const rows = [...R].sort(), cols = [...C].sort();
    const max = Math.max(1, ...Object.values(cells).map((v) => v.length));
    cross = [[F.find((f) => f.id == rf).name + " \\ " + F.find((f) => f.id == cf).name, ...cols], ...rows.map((r) => [r, ...cols.map((c) => (cells[r + "\u0000" + c] || []).length)])];
    $("#gap").innerHTML = rows.length && cols.length ? `<table style="width:auto"><tr><th></th>${cols.map((c) => `<th style="max-width:120px">${esc(c)}</th>`).join("")}</tr>
      ${rows.map((r) => `<tr><th style="max-width:200px">${esc(r)}</th>${cols.map((c) => { const l = cells[r + "\u0000" + c] || []; const a = l.length / max;
        return `<td title="${esc(l.join(", ")) || "No evidence: gap"}" style="text-align:center;min-width:56px;background:${l.length ? `color-mix(in srgb, var(--accent) ${Math.round(15 + 70 * a)}%, transparent)` : "transparent"};${l.length ? "" : "outline:1px dashed var(--line);outline-offset:-4px;"}">${l.length || ""}</td>`; }).join("")}</tr>`).join("")}</table>`
      : `<p class="muted">The selected fields have no values yet.</p>`;
  };
  $("#mf1").onchange = dist; $("#gr").onchange = gap; $("#gc").onchange = gap;
  $("#gcsv").onclick = () => cross && saveBlob(cross.map((r) => r.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(",")).join("\n"), "evidence_gap_map.csv", "text/csv");
  dist(); gap();
}

/* ------------------------------------------------------------ literature search (import tab) */
function searchPanelHTML() {
  return `<div class="panel"><h2>Search a database</h2>
    <p class="muted small">Run the search here and import the results directly. The exact query and date are stored with the import for your search-strategy reporting (PRISMA item 7).</p>
    <form id="sq"><label>Source</label><select name="source"><option value="pubmed">PubMed (MEDLINE)</option><option value="openalex">OpenAlex</option></select>
    <label>Query <span class="hint" id="qhint">PubMed syntax, e.g. ("low back pain"[MeSH] OR "back pain"[tiab]) AND exercise[tiab] AND randomized controlled trial[pt]</span></label>
    <textarea name="query" rows="4" required></textarea>
    <div class="grid g2"><div><label>Import at most</label><input name="max_records" type="number" value="5000" min="1" max="20000"></div>
    <div><label>Source name in PRISMA</label><input name="source_name" placeholder="PubMed"></div></div>
    <div class="row" style="margin-top:12px"><button type="button" id="sqc">Count results</button><button class="primary">Import results</button><span id="sqs" class="muted"></span></div></form></div>`;
}
function bindSearchPanel(reload) {
  const f = $("#sq");
  f.source.onchange = () => {
    $("#qhint").textContent = f.source.value === "pubmed" ? 'PubMed syntax, e.g. ("low back pain"[MeSH] OR "back pain"[tiab]) AND exercise[tiab]'
      : "Free text (searches titles, abstracts and full text), or an OpenAlex filter such as title_and_abstract.search:(exercise AND \"back pain\"),publication_year:>2014";
    f.source_name.placeholder = f.source.value === "pubmed" ? "PubMed" : "OpenAlex";
  };
  const body = () => ({ source: f.source.value, query: f.query.value, max_records: +f.max_records.value, source_name: f.source_name.value });
  $("#sqc").onclick = async () => {
    $("#sqs").textContent = "Counting…";
    const r = await api("POST", P("/search/count"), body()).catch(() => null);
    $("#sqs").innerHTML = r ? `<b>${r.count.toLocaleString()}</b> records${r.translation ? ` <span class="small">(${esc(r.translation.slice(0, 200))})</span>` : ""}${r.note ? `<br><span class="small">${esc(r.note)}</span>` : ""}` : "";
  };
  f.onsubmit = async (e) => {
    e.preventDefault();
    $("#sqs").textContent = "Searching and importing… large searches take a minute";
    f.querySelector("button.primary").disabled = true;
    try { const r = await api("POST", P("/search/import"), body()); toast(`Imported ${r.count} records`); reload(); }
    catch { $("#sqs").textContent = ""; } finally { f.querySelector("button.primary").disabled = false; }
  };
}

/* ------------------------------------------------------------ stopping rules (screening tab) */
async function renderStopping(el) {
  const s = await api("GET", P("/stopping")).catch(() => null);
  if (!s || !el) return;
  const lvl = { stop: "include", consider: "maybe", continue: "" }[s.level];
  el.innerHTML = `<details ${S.stopOpen ? "open" : ""} id="stopd"><summary><b>When can we stop screening?</b> <span class="pill ${lvl}">${{ stop: "safe to stop", consider: "consider checking", continue: "keep screening" }[s.level]}</span></summary>
    <div class="grid g4" style="margin-top:10px">
      <div class="stat"><span class="muted">Relevant found</span><b>${s.relevant_found}</b><span class="small">${s.screened} of ${s.total} screened</span></div>
      <div class="stat"><span class="muted">Estimated relevant left</span><b>${s.model ? s.model.expected_remaining : "–"}</b><span class="small">${s.model ? `range ${s.model.range[0]}–${s.model.range[1]} (model-based)` : "needs includes and excludes"}</span></div>
      <div class="stat"><span class="muted">Estimated recall</span><b>${s.model?.estimated_recall != null ? Math.round(s.model.estimated_recall * 100) + "%" : "–"}</b><span class="small">heuristic</span></div>
      <div class="stat"><span class="muted">Excludes in a row</span><b>${s.consecutive_excludes}</b><span class="small">since the last include/maybe</span></div></div>
    ${s.sample ? `<div class="ai-box"><b>Random-sample stopping test</b> (target recall ${Math.round(s.target * 100)}%, α = ${s.alpha}): ${s.sample.drawn_screened} of ${s.sample.pool} sampled records screened, ${s.sample.relevant_in_sample} relevant · p = ${s.sample.p_value}
      ${s.sample.reject ? " ✓" : ""}</div>` : ""}
    <p class="small"><b>${esc(s.advice)}</b></p>
    <p class="muted small">${esc(s.systematic_note)} The random-sample test follows Callaghan &amp; Müller-Hansen (Systematic Reviews, 2020): after prioritised screening, a random sample of the remaining records is screened and a hypergeometric test checks whether recall could still be below the target.</p>
    <div class="row">${isOwner() ? (s.sample ? `<button id="stopclr" class="danger">Discard sample</button>` : `<button id="stopstart">Start stopping-check sample</button>`) : ""}
      ${s.sample ? `<button id="stopuse">Screen the sample now</button>` : ""}</div></details>`;
  $("#stopd").ontoggle = () => (S.stopOpen = $("#stopd").open);
  $("#stopstart") && ($("#stopstart").onclick = async () => {
    if (!confirm("Draw a random sample of all unscreened records? Screening it (in the 'Stopping check sample' order) tests whether recall has reached the target.")) return;
    await api("POST", P("/stopping/sample")); S.order = "stopcheck"; S.stopOpen = true; viewScreen("ta");
  });
  $("#stopuse") && ($("#stopuse").onclick = () => { S.order = "stopcheck"; viewScreen("ta"); });
  $("#stopclr") && ($("#stopclr").onclick = async () => { await api("DELETE", P("/stopping/sample")); if (S.order === "stopcheck") S.order = "ml"; viewScreen("ta"); });
}

/* ------------------------------------------------------------ open-access PDFs (full-text tab) */
async function findOAPdfs(btn) {
  btn.disabled = true; btn.textContent = "Looking up open-access copies…";
  try {
    const r = await api("POST", P("/pdfs/find"), { limit: 40 });
    const box = $("#oares");
    box.innerHTML = `<div class="ai-box"><b>${r.found.length}</b> PDFs attached out of ${r.checked} checked.
      ${r.missing.length ? `<details><summary>${r.missing.length} without a downloadable open-access PDF</summary><ul class="small">${r.missing.map((m) => `<li>${esc(m.title)} — <a target="_blank" rel="noopener" href="${esc(m.landing)}">open article page</a></li>`).join("")}</ul></details>` : ""}
      ${r.no_doi.length ? `<p class="small muted">${r.no_doi.length} records have no DOI and were skipped.</p>` : ""}</div>`;
    if (r.found.length) toast(`Attached ${r.found.length} open-access PDFs`);
  } finally { btn.disabled = false; btn.textContent = "Find open-access PDFs"; }
}

/* ------------------------------------------------------------ settings */
async function viewSettings() {
  const p = S.project, own = isOwner(), dis = own ? "" : "disabled";
  const [me, desk] = await Promise.all([api("GET", "/api/me/settings"), api("GET", "/api/desktop").catch(() => ({ desktop: false }))]);
  app.innerHTML = `<div class="grid g2"><div><div class="panel"><h2>Screening</h2><form id="sf">
    <label>Highlight: inclusion terms <span class="hint">comma-separated, * wildcard, e.g. random*, trial, low back pain</span></label><input name="highlight_include" value="${esc(p.highlight_include)}" ${dis}>
    <label>Highlight: exclusion terms</label><input name="highlight_exclude" value="${esc(p.highlight_exclude)}" ${dis}>
    <label>Exclusion reasons <span class="hint">one per line; keys 1–9 select them while screening</span></label><textarea name="exclusion_reasons" rows="7" ${dis}>${esc(p.exclusion_reasons.join("\n"))}</textarea>
    <div class="grid g2"><div><label>Reviewers per record</label><select name="reviewers_required" ${dis}>${[1, 2, 3].map((n) => `<option ${p.reviewers_required === n ? "selected" : ""}>${n}</option>`).join("")}</select></div>
    <div><label>Blind mode</label><select name="blind" ${dis}><option value="1" ${p.blind ? "selected" : ""}>On: reviewers can't see each other's decisions</option><option value="0" ${!p.blind ? "selected" : ""}>Off: decisions visible to all</option></select></div></div>
    ${own ? `<div class="row" style="margin-top:14px"><button class="primary">Save</button></div>` : ""}</form></div>
    <div class="panel"><h2>Your account</h2><form id="mef">
      <label>Display name</label><input name="display_name" value="${esc(me.display_name)}">
      <label>Contact email for literature databases <span class="hint">optional; sent only to PubMed, OpenAlex and Unpaywall as their "polite use" contact, and enables Unpaywall PDF lookups</span></label><input name="contact_email" value="${esc(me.contact_email)}" placeholder="you@university.edu">
      <label>OpenAlex API key <span class="hint">optional and free; needed only to import more than 10,000 OpenAlex records ${me.openalex_key_set ? "· a key is saved" : ""}</span></label><input name="openalex_key" type="password" placeholder="${me.openalex_key_set ? "•••••• (leave blank to keep)" : ""}">
      <label>New password <span class="hint">${desk.desktop && me.username === "owner" ? "set one to sign in from other computers when sharing on the network (username: owner)" : "leave blank to keep"}</span></label><input name="password" type="password" autocomplete="new-password">
      <div class="row" style="margin-top:12px"><button class="primary">Save account</button></div></form></div></div>
    <div><div class="panel"><h2>Team</h2><table>${p.members.map((m) => `<tr><td>${esc(m.display_name)} <span class="muted small">@${esc(m.username)}</span></td><td>${pill(m.role)}</td>
      <td>${own && m.id !== S.user.id ? `<button class="small danger" data-rm="${m.id}">Remove</button>` : ""}</td></tr>`).join("")}</table>
      ${own ? `<form id="mf" class="row" style="margin-top:10px"><input name="username" placeholder="Username of a registered user" required>
      <select name="role" style="max-width:130px"><option value="reviewer">Reviewer</option><option value="owner">Owner</option></select><button>Add</button></form>
      <p class="muted small">Teammates create their own account on the sign-in page${desk.desktop ? " (they open the network address below in their browser)" : ""}, then you add them here. Owners resolve conflicts, set consensus and edit forms.</p>` : ""}</div>
      ${desk.desktop && desk.local ? `<div class="panel"><h2>Share on your network</h2>
        <p class="small">Let teammates on the same office or home network screen in this review from their own browser, using this computer's database.</p>
        <label class="small" style="font-weight:400"><input type="checkbox" id="share" ${desk.share ? "checked" : ""}> Allow other computers on my network to connect</label>
        ${desk.share ? `<p class="small">Teammates open: ${(desk.addresses || []).map((a) => `<b>http://${a}:${desk.port}</b>`).join(" or ") || "(no network address found)"}<br>Keep DQuestReview running on this computer while they work. Windows may ask you to allow it through the firewall.</p>` : ""}
        <p class="muted small">Changes take effect the next time you start DQuestReview. Data folder: ${esc(desk.data_dir)}</p></div>` : ""}
      <div class="panel"><h2>AI assistance</h2><p class="small">Relevance ranking: <b>always on</b>. A local model retrains from your decisions.</p>
      <div id="keypanel"></div>
      <p class="muted small">AI output is advisory only: it never counts as a reviewer vote or a saved extraction.</p></div>
      <div class="panel" id="labelmgr"></div>
      ${own ? `<div class="panel"><h2>Danger zone</h2><button class="danger" id="delp">Delete this review</button></div>` : ""}</div></div>`;
  renderLabelManager($("#labelmgr"));
  $("#mef").onsubmit = async (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    if (!f.password) delete f.password;
    if (!f.openalex_key) delete f.openalex_key;
    await api("PUT", "/api/me/settings", f);
    S.user.display_name = f.display_name; localStorage.setItem("dq_user", JSON.stringify(S.user));
    toast("Account saved"); route();
  };
  renderKeyPanel($("#keypanel"));
  $("#share") && ($("#share").onchange = async () => { await api("PUT", "/api/desktop", { share: $("#share").checked }); toast("Saved. Restart DQuestReview to apply.", 4000); viewSettings(); });
  if (!own) return;
  $("#sf").onsubmit = async (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    f.exclusion_reasons = f.exclusion_reasons.split("\n").map((x) => x.trim()).filter(Boolean);
    f.reviewers_required = +f.reviewers_required;
    f.blind = f.blind === "1";
    await api("PATCH", `/api/projects/${p.id}`, f);
    toast("Settings saved"); S.project = null; route();
  };
  $("#mf").onsubmit = async (e) => { e.preventDefault(); await api("POST", P("/members"), Object.fromEntries(new FormData(e.target))); S.project = null; route(); };
  $$("[data-rm]").forEach((b) => (b.onclick = async () => { await api("DELETE", P(`/members/${b.dataset.rm}`)); S.project = null; route(); }));
  $("#delp").onclick = async () => {
    if (prompt(`Type the review name to delete it permanently:\n${p.name}`) !== p.name) return;
    await api("DELETE", `/api/projects/${p.id}`);
    location.hash = "#/";
  };
}

/* ------------------------------------------------------------ complete truncated abstracts */
function isSnippet(t) {
  t = (t || "").trim();
  return !t || /^(\.\.\.|…)|(\.\.\.|…)$|\s(\.\.\.|…)\s/.test(t);
}
async function renderAbstractNote(el, reload, always) {
  if (!el) return;
  const s = await api("GET", P("/abstracts/status")).catch(() => null);
  if (!s || (!s.incomplete && !always) || !s.total) { el.innerHTML = ""; return; }
  el.innerHTML = `<div class="ai-box" style="margin-top:10px"><b>Abstracts:</b> ${s.total - s.missing - s.snippet} of ${s.total} complete${s.snippet ? ` · <b>${s.snippet}</b> shortened snippets (typical of Google Scholar exports)` : ""}${s.missing ? ` · <b>${s.missing}</b> missing` : ""}
    ${s.incomplete ? `<div class="row" style="margin-top:8px"><button id="absgo" class="primary">Complete abstracts from PubMed / OpenAlex</button><span id="absst" class="muted small">Matches by PMID, DOI or exact title. Takes about a minute per 1,000 records.</span></div>` : ""}</div>`;
  $("#absgo") && ($("#absgo").onclick = async () => {
    $("#absgo").disabled = true; $("#absst").textContent = "Looking up full records…";
    try {
      const r = await api("POST", P("/abstracts/complete"), {});
      toast(`Completed ${r.updated} of ${r.checked} records${r.not_found ? ` · ${r.not_found} not found` : ""}`, 5000);
      reload();
    } catch { $("#absgo").disabled = false; $("#absst").textContent = ""; }
  });
}

/* ------------------------------------------------------------ Claude bulk charting / extraction */
function renderAIPanel(el, st, reload) {
  if (!el || !st) return;
  const charting = S.project.review_type === "scoping_review";
  const verb = charting ? "chart" : "extract";
  if (!st.available) {
    el.innerHTML = `<div class="ai-box"><b>✦ Let Claude ${verb} your studies.</b> Claude reads each included paper (the PDF if uploaded, otherwise the abstract), fills in your form and quotes the sentence each value came from, so you check and save instead of typing.
      <a href="#/p/${S.project.id}/settings">Add an Anthropic API key in Settings</a> to run it here, or use your Claude subscription below.</div>`;
    renderPackPanel(el, st, reload, true);
    return;
  }
  const job = st.job, left = st.included - st.done, noPdf = st.included - st.with_pdf;
  const est = (n) => { const pdfShare = st.included ? st.with_pdf / st.included : 0; const usd = n * (pdfShare * 0.25 + (1 - pdfShare) * 0.03); return usd < 1 ? "under $1" : `about $${Math.ceil(usd)}`; };
  if (job && job.running) {
    el.innerHTML = `<div class="ai-box"><b>✦ Claude is ${verb}ing studies…</b> ${job.done} of ${job.total} done${job.failed.length ? ` · ${job.failed.length} failed` : ""}.
      <div class="bar" style="margin:8px 0"><span style="width:${job.total ? (100 * job.done) / job.total : 0}%;background:var(--accent)"></span></div>
      <span class="muted small">You can keep working; results appear as they finish. About 20–60 seconds per paper, 4 at a time.</span> <button class="small" id="aistop">Stop</button></div>`;
    $("#aistop").onclick = async () => { await api("POST", P("/extraction/ai/cancel")); toast("Stopping after the papers in progress"); };
    clearTimeout(S.aiPoll);
    S.aiPoll = setTimeout(async () => {
      if (!document.body.contains(el)) return;  // user left the page
      const nst = await api("GET", P("/extraction/ai")).catch(() => null);
      if (!nst) return;
      if (nst.job && !nst.job.running && $("#xf")) {  // finished while a form is open: don't wipe it
        toast(`Claude finished: ${nst.job.done - nst.job.failed.length} of ${nst.job.total} studies`, 5000);
        renderAIPanel(el, nst, reload);
        el.insertAdjacentHTML("beforeend", `<button class="small" id="aishow">Show Claude's values in the table</button>`);
        $("#aishow").onclick = reload;
      } else if (nst.job && !nst.job.running) { toast(`Claude finished: ${nst.job.done - nst.job.failed.length} of ${nst.job.total} studies`, 5000); reload(); }
      else renderAIPanel(el, nst, reload);
    }, 3000);
    return;
  }
  el.innerHTML = `<div class="ai-box"><div class="row"><b>✦ Claude:</b> <span>${st.done} of ${st.included} included studies ${charting ? "charted" : "extracted"}${st.done ? " (to verify)" : ""}.</span><span class="spacer"></span>
      ${left ? `<button class="primary" id="airun">✦ ${charting ? "Chart" : "Extract"} ${left} ${left === 1 ? "study" : "studies"} with Claude</button>` : ""}
      ${st.done ? `<button id="airedo" title="Run again on every included study, e.g. after changing the form">Re-run all</button>` : ""}</div>
    <p class="small" style="margin:6px 0 0">${st.with_pdf} of ${st.included} have a PDF; Claude reads the whole PDF (including tables) for those and only the abstract for the rest.
      ${noPdf ? `Upload PDFs or use <a href="#/p/${S.project.id}/fulltext">Find open-access PDFs</a> first for better results.` : ""}
      Estimated cost: ${est(left || st.included)} on your Anthropic account (${esc(st.model)}).</p>
    ${job && job.stopped_reason ? `<p class="small" style="color:var(--exc)">⚠ ${esc(job.stopped_reason)}</p>` : ""}
    ${job && job.failed.length ? `<details class="small"><summary>${job.failed.length} failed in the last run</summary><ul>${job.failed.map((f) => `<li>${esc(f.title)}: ${esc(f.error)}</li>`).join("")}</ul></details>` : ""}
    <p class="muted small" style="margin:6px 0 0">Claude's values are suggestions: they count only after a reviewer checks and saves them. Report the use of AI-assisted ${charting ? "charting" : "extraction"} with human verification in your methods (PRISMA${charting ? "-ScR item 10" : " 2020 item 9"}).</p></div>`;
  const go = async (redo) => {
    const r = await api("POST", P("/extraction/ai/run"), { redo });
    if (!r.total) { toast("Nothing to do"); return; }
    toast(`Claude started on ${r.total} ${r.total === 1 ? "study" : "studies"}`); reload();
  };
  renderPackPanel(el, st, reload, false);
  $("#airun") && ($("#airun").onclick = () => go(false));
  $("#airedo") && ($("#airedo").onclick = () => confirm(`Run Claude again on all ${st.included} studies? This replaces Claude's earlier suggestions (not anything you saved). Estimated cost: ${est(st.included)}.`) && go(true));
}

/* Charting pack: run the extraction in Claude Code or claude.ai (subscription) and import the filled CSV. */
function renderPackPanel(el, st, reload, open) {
  const charting = S.project.review_type === "scoping_review", task = charting ? "charting" : "extraction";
  el.insertAdjacentHTML("beforeend", `<details class="panel" id="packbox" style="margin-top:10px" ${open || S.packOpen ? "open" : ""}>
    <summary><b>Use your Claude subscription (Claude Code or claude.ai)</b> <span class="muted small">no API key needed</span></summary>
    <ol class="small" style="margin:10px 0 0;padding-left:20px;line-height:1.7">
      <li><b>Download the ${task} pack</b>: a zip with the PDFs of your included studies (${st.with_pdf} of ${st.included} have one${st.included - st.with_pdf ? `; the other ${st.included - st.with_pdf} go in as abstracts. <a href="#/p/${S.project.id}/fulltext">Find open-access PDFs</a> first for better results` : ""}),
        a CSV template with your exact field names and study IDs, and a ready-made prompt.
        <div class="row" style="margin:6px 0"><a class="btn" id="packdl" href="${dl("/extraction/pack")}">⬇ Download ${task} pack</a></div></li>
      <li><b>Run it in Claude.</b> Claude Code: unzip, run <code>claude</code> in the folder and type <i>Follow the instructions in PROMPT.md for every study.</i>
        claude.ai: upload the CSV, PROMPT.md and 5–10 PDFs per chat, and ask for those rows back as a CSV. The pack's README has the details.</li>
      <li><b>Import Claude's results.</b> Upload the filled CSV. Values appear as <b>✦ to verify</b> with their quotes, exactly like the built-in feature, and count only after a reviewer checks and saves each study. You can import batches one after another.
        <form id="packup" class="row" style="margin:6px 0"><input type="file" name="file" accept=".csv,text/csv" required><button class="primary">Import Claude's results</button></form>
        <div id="packres"></div></li></ol></details>`);
  $("#packbox").ontoggle = () => (S.packOpen = $("#packbox").open);
  $("#packdl").onclick = () => toast(`Preparing the pack${st.with_pdf > 20 ? " (this can take a moment with many PDFs)" : ""}…`);
  $("#packup").onsubmit = async (e) => {
    e.preventDefault();
    const btn = $("button", e.target); btn.disabled = true; btn.textContent = "Importing…";
    const x = await api("POST", P("/extraction/pack/import"), new FormData(e.target), true).catch(() => null);
    btn.disabled = false; btn.textContent = "Import Claude's results";
    if (!x) return;
    const parts = [];
    if (x.missing_fields.length) parts.push(`<p class="small">⚠ Columns not in the file (left empty): ${x.missing_fields.map(esc).join(", ")}</p>`);
    if (x.unknown_columns.length) parts.push(`<p class="small">⚠ Columns that don't match a field and were ignored: ${x.unknown_columns.map(esc).join(", ")}. If you renamed a field, download a new pack.</p>`);
    if (x.skipped.length) parts.push(`<details class="small"><summary>${x.skipped.length} row(s) skipped</summary><ul>${x.skipped.map((s) => `<li>Row ${s.row} (${esc(s.study)}): ${esc(s.reason)}</li>`).join("")}</ul></details>`);
    S.packMsg = `<p class="small"><b>Imported ${x.imported} ${x.imported === 1 ? "study" : "studies"}</b> as ✦ to verify.</p>` + parts.join("");
    toast(`Imported Claude's values for ${x.imported} studies`);
    S.packOpen = true;
    reload();
  };
  if (S.packMsg) { $("#packres").innerHTML = S.packMsg; S.packMsg = ""; }
}

async function renderKeyPanel(el) {
  if (!el) return;
  const k = await api("GET", "/api/ai/key").catch(() => null);
  if (!k) return;
  const status = k.source === "settings" ? `<b>on</b>, using the key saved here (${esc(k.saved_hint)})`
    : k.source === "environment" ? "<b>on</b>, using the ANTHROPIC_API_KEY environment variable" : k.source ? "<b>on</b>" : "<b>off</b>";
  el.innerHTML = `<p class="small">Claude (${esc(k.model)}): ${status}. It scores records with reasons while screening and ${S.project?.review_type === "scoping_review" ? "charts" : "extracts data from"} included studies.</p>
    ${k.can_edit ? `<form id="keyf" class="row"><input name="key" type="password" autocomplete="off" placeholder="${k.source === "settings" ? "Paste a new key to replace it" : "Paste your Anthropic API key (sk-ant-…)"}" style="flex:1">
      <button class="primary">Save key</button>${k.source === "settings" ? `<button type="button" id="keyrm" class="danger">Remove</button>` : ""}</form>
      <p class="muted small">Get a key at <a href="https://platform.claude.com/settings/keys" target="_blank" rel="noopener">platform.claude.com</a> (a Claude Console account, billed by usage, separate from a claude.ai subscription). The key is checked, then stored only in DQuestReview's database on this computer.</p>`
    : `<p class="muted small">On a shared server the administrator sets the key (ANTHROPIC_API_KEY).</p>`}`;
  const save = async (key) => {
    try { await api("PUT", "/api/ai/key", { key }); } catch { return; }
    S.ai = await api("GET", "/api/ai/status").catch(() => S.ai);
    toast(key ? "Key saved: Claude is on" : "Key removed"); renderKeyPanel(el);
  };
  $("#keyf") && ($("#keyf").onsubmit = (e) => { e.preventDefault(); const v = e.target.key.value.trim(); if (v) save(v); });
  $("#keyrm") && ($("#keyrm").onclick = () => confirm("Remove the saved API key?") && save(""));
}
