/* DQuestReview — Records view (filter sidebar, record list, detail pane), labels, term highlighting. */
"use strict";

const PAGE = 50;
const nI = (n) => Number(n || 0).toLocaleString("en-US");
const RV = { pid: null, f: {}, page: 0, sel: new Set(), cur: null, ids: [], items: [], total: 0, facets: null, sugg: null };
const hideMeta = () => localStorage.getItem("dq_hidemeta") === "1";
const myVote = (r, stage) => (r.votes?.[stage] || []).find((v) => v.user_id === S.user?.id);
const statusLabel = (s) => ({ unscreened: "not screened", in_progress: "in progress" }[s] || String(s || "").replace("_", " "));

async function loadLabels(force) {
  if (force || !S.labels || S.labels.pid !== S.project.id) {
    const ls = await api("GET", P("/labels"));
    S.labels = Object.assign(ls, { pid: S.project.id });
  }
  return S.labels;
}
const labelChip = (l) => `<span class="lbl" style="--c:${esc(l.color)}">${esc(l.name)}</span>`;

/* Author/journal line, hidden on request to reduce bias while screening. */
function metaHTML(r, full = true, force = false) {
  if (hideMeta() && !force) return `<span class="muted">Authors and journal hidden</span> · <a href="#" data-showmeta>Show</a> · ${esc(r.year || "")}`;
  const au = (r.authors || "").split(";").map((a) => a.trim()).filter(Boolean);
  const auS = full ? au.slice(0, 6).join("; ") + (au.length > 6 ? " et al." : "") : au.slice(0, 3).join("; ") + (au.length > 3 ? " et al." : "");
  return `${esc(auS)}${full ? "<br>" : " · "}<i>${esc(r.journal || "")}</i> ${esc(r.year || "")}`
    + (full && r.doi ? ` · <a target="_blank" rel="noopener" href="https://doi.org/${esc(r.doi)}">doi:${esc(r.doi)}</a>` : "")
    + (full && r.pmid ? ` · <a target="_blank" rel="noopener" href="https://pubmed.ncbi.nlm.nih.gov/${esc(r.pmid)}/">PMID ${esc(r.pmid)}</a>` : "");
}
function bindShowMeta(el, r) {
  $$("[data-showmeta]", el).forEach((a) => (a.onclick = (e) => {
    e.preventDefault();
    el.innerHTML = metaHTML(r, true, true);
  }));
}

/* Labels on one record: chips plus a dropdown to tick labels or create one. */
async function renderLabelRow(el, r, onChange) {
  if (!el) return;
  const labels = await loadLabels();
  const has = new Set(r.labels || []);
  el.innerHTML = `<div class="row small" style="gap:6px">
    ${labels.filter((l) => has.has(l.id)).map(labelChip).join("")}
    <details class="lblmenu"><summary class="btn small">🏷 Labels</summary><div class="menu">
      ${labels.length ? labels.map((l) => `<label><input type="checkbox" data-lid="${l.id}" ${has.has(l.id) ? "checked" : ""}> ${labelChip(l)}</label>`).join("") : `<p class="muted small" style="margin:0 0 6px">No labels yet.</p>`}
      <form class="row" style="margin-top:6px;flex-wrap:nowrap"><input name="name" placeholder="New label" maxlength="60"><button class="small">Add</button></form>
    </div></details></div>`;
  const setL = async (body) => { const x = await api("PUT", P(`/refs/${r.id}/labels`), body); r.labels = x.labels; onChange && onChange(r); renderLabelRow(el, r, onChange); };
  $$("[data-lid]", el).forEach((c) => (c.onchange = () => setL(c.checked ? { add: [+c.dataset.lid] } : { remove: [+c.dataset.lid] })));
  $("form", el).onsubmit = async (e) => {
    e.preventDefault();
    const name = e.target.name.value.trim();
    if (!name) return;
    const l = await api("POST", P("/labels"), { name });
    await loadLabels(true);
    setL({ add: [l.id] });
  };
}

/* Select a word or phrase in a record to add it to the highlight terms (review owner). */
function enableTermPicker(container, onChange) {
  if (!container || !isOwner()) return;
  let pop = $("#termpop");
  if (!pop) { pop = document.createElement("div"); pop.id = "termpop"; pop.className = "hidden"; document.body.appendChild(pop); }
  const hide = () => pop.classList.add("hidden");
  container.onmouseup = () => setTimeout(() => {
    const sel = window.getSelection(), t = sel ? sel.toString().replace(/\s+/g, " ").trim() : "";
    if (!t || t.length < 2 || t.length > 80 || !container.contains(sel.anchorNode)) return hide();
    const rect = sel.getRangeAt(0).getBoundingClientRect();
    pop.innerHTML = `<span class="small muted">Highlight “${esc(t.length > 30 ? t.slice(0, 30) + "…" : t)}” as</span>
      <button class="small inc" data-k="include">include term</button><button class="small exc" data-k="exclude">exclude term</button>`;
    pop.style.left = Math.max(8, Math.min(window.scrollX + rect.left, window.scrollX + document.documentElement.clientWidth - 360)) + "px";
    pop.style.top = (window.scrollY + rect.bottom + 6) + "px";
    pop.classList.remove("hidden");
    $$("button", pop).forEach((b) => (b.onmousedown = (e) => e.preventDefault()));
    $$("button", pop).forEach((b) => (b.onclick = async () => {
      const x = await api("POST", P("/highlight"), { term: t, kind: b.dataset.k });
      Object.assign(S.project, x);
      hide(); sel.removeAllRanges();
      toast(`Added “${t}” to ${b.dataset.k === "include" ? "inclusion" : "exclusion"} terms`);
      onChange && onChange();
    }));
  }, 0);
  if (!enableTermPicker.bound) { enableTermPicker.bound = true; document.addEventListener("mousedown", (e) => { if (!pop.contains(e.target)) hide(); }); }
}

/* Label manager (Settings). */
async function renderLabelManager(el) {
  if (!el) return;
  const labels = await loadLabels(true), own = isOwner();
  el.innerHTML = `<h2>Labels</h2>
    <p class="muted small">Labels organise records (e.g. “background”, “check with team”, “ML methods”). They are not screening decisions and do not affect the flow diagram. Any team member can add labels; the owner can rename or delete them.</p>
    ${labels.length ? `<table>${labels.map((l) => `<tr><td><input type="color" value="${esc(l.color)}" data-col="${l.id}" ${own ? "" : "disabled"} style="width:34px;height:28px;padding:0;border:0;background:none"></td>
      <td>${own ? `<input value="${esc(l.name)}" data-name="${l.id}">` : esc(l.name)}</td><td class="small muted">${l.n} records</td>
      <td>${own ? `<button class="small danger" data-del="${l.id}">Delete</button>` : ""}</td></tr>`).join("")}</table>` : `<p class="muted">No labels yet.</p>`}
    <form class="row" id="newlbl" style="margin-top:10px"><input name="name" placeholder="New label name" maxlength="60"><button>Add label</button></form>`;
  const re = () => renderLabelManager(el);
  $("#newlbl", el).onsubmit = async (e) => { e.preventDefault(); const name = e.target.name.value.trim(); if (name) { await api("POST", P("/labels"), { name }); re(); } };
  $$("[data-name]", el).forEach((i) => (i.onchange = async () => { await api("PATCH", P(`/labels/${i.dataset.name}`), { name: i.value }); toast("Label renamed"); loadLabels(true); }));
  $$("[data-col]", el).forEach((i) => (i.onchange = async () => { await api("PATCH", P(`/labels/${i.dataset.col}`), { color: i.value }); loadLabels(true); }));
  $$("[data-del]", el).forEach((b) => (b.onclick = async () => { if (confirm("Delete this label from every record?")) { await api("DELETE", P(`/labels/${b.dataset.del}`)); re(); } }));
}

/* ------------------------------------------------------------ Records view */
async function viewRecords() {
  if (RV.pid !== S.project.id) {
    let f = {};
    try { f = JSON.parse(sessionStorage.getItem("dq_rv_" + S.project.id) || "{}"); } catch {}
    Object.assign(RV, { pid: S.project.id, f: Object.assign({ stage: "ta", sort: "ml" }, f), page: 0, sel: new Set(), cur: null, sugg: null });
  }
  app.classList.add("wide");
  await loadLabels();
  app.innerHTML = `<div class="rv">
    <aside class="panel rv-side" id="rvside"></aside>
    <section class="panel rv-list">
      <div class="row" style="flex-wrap:nowrap"><input id="rvq" placeholder="Search title, abstract, authors, DOI…" value="${esc(RV.f.q || "")}">
        <select id="rvsort" style="max-width:170px">${[["ml", "Most relevant (ML)"], ["llm", "Claude relevance"], ["id", "Import order"], ["title", "Title"], ["year", "Year"]]
          .map(([k, l]) => `<option value="${k}" ${RV.f.sort === k ? "selected" : ""}>${l}</option>`).join("")}</select></div>
      <div class="row small" style="margin-top:8px"><label style="margin:0;font-weight:400"><input type="checkbox" id="rvall"> Select page</label>
        <span id="rvcount" class="muted"></span><span class="spacer"></span>
        <label style="margin:0;font-weight:400" title="Hide authors and journal names while screening to reduce bias"><input type="checkbox" id="rvhide" ${hideMeta() ? "checked" : ""}> Hide authors &amp; journals</label></div>
      <div id="rvbulk"></div>
      <div id="rvrows" class="rv-rows"></div>
      <div class="row small" style="margin-top:8px"><button class="small" id="rvprevp">‹</button><span id="rvpage" class="muted"></span><button class="small" id="rvnextp">›</button>
        <span class="spacer"></span><span class="muted">Keys: J/K next/previous · I/M/E decide · X select</span></div>
    </section>
    <section class="panel rv-detail" id="rvdet"><p class="muted">Select a record.</p></section></div>`;
  let t;
  $("#rvq").oninput = () => { clearTimeout(t); t = setTimeout(() => { setF("q", $("#rvq").value.trim()); }, 300); };
  $("#rvsort").onchange = () => setF("sort", $("#rvsort").value);
  $("#rvhide").onchange = () => { localStorage.setItem("dq_hidemeta", $("#rvhide").checked ? "1" : "0"); drawRows(); RV.cur && drawDetail(RV.cur); };
  $("#rvall").onchange = () => { RV.items.forEach((r) => (($("#rvall").checked) ? RV.sel.add(r.id) : RV.sel.delete(r.id))); drawRows(); drawBulk(); };
  $("#rvprevp").onclick = () => { if (RV.page > 0) { RV.page--; rvLoad(); } };
  $("#rvnextp").onclick = () => { if ((RV.page + 1) * PAGE < RV.total) { RV.page++; rvLoad(); } };
  document.onkeydown = rvKeys;
  await rvLoad();
  if (!RV.cur && RV.items.length) drawDetail(RV.items[0].id);
  else if (RV.cur) drawDetail(RV.cur);
}

function setF(k, v) {
  if (v === "" || v == null) delete RV.f[k]; else RV.f[k] = v;
  if (k === "stage") { delete RV.f.mine; delete RV.f.ft; }
  RV.page = 0;
  try { sessionStorage.setItem("dq_rv_" + S.project.id, JSON.stringify(RV.f)); } catch {}
  rvLoad();
}

async function rvLoad() {
  const f = RV.f, stage = f.stage || "ta";
  const q = new URLSearchParams({ facets: 1, ids: 1, limit: PAGE, offset: RV.page * PAGE, mine_stage: stage, sort: f.sort || "ml" });
  for (const k of ["q", "mine", "ta", "ft", "label", "term", "journal", "keyword", "year_from", "year_to", "has_abstract", "has_pdf"]) if (f[k]) q.set(k, f[k]);
  if (stage === "ft") q.set("ta", "include");
  const res = await api("GET", P(`/refs?${q}`));
  Object.assign(RV, { items: res.items, ids: res.ids, total: res.total, facets: res.facets });
  if (RV.page * PAGE >= RV.total && RV.page > 0) { RV.page = Math.floor((RV.total - 1) / PAGE); return rvLoad(); }
  drawSide(); drawRows(); drawBulk();
  $("#rvcount").textContent = `${nI(RV.total)} matching`;
  $("#rvpage").textContent = RV.total ? `${RV.page * PAGE + 1}–${Math.min(RV.total, (RV.page + 1) * PAGE)} of ${nI(RV.total)}` : "no records";
}

function drawSide() {
  const f = RV.f, F = RV.facets, stage = f.stage || "ta", own = isOwner();
  const fct = (key, v, label, n) => `<a href="#" class="fct ${String(f[key] ?? "") === String(v) ? "on" : ""}" data-k="${key}" data-v="${esc(v)}"><span>${label}</span><span class="n">${nI(n)}</span></a>`;
  const sec = (title, body, open = true) => body ? `<details ${open ? "open" : ""}><summary>${title}</summary>${body}</details>` : "";
  const order = ["undecided", "include", "maybe", "exclude"];
  const mine = order.filter((k) => F.mine[k] != null).map((k) => fct("mine", k, k === "undecided" ? "Not decided by me" : `${pill(k)}`, F.mine[k])).join("");
  const stat = (key) => Object.entries(F[key]).sort((a, b) => b[1] - a[1]).map(([k, n]) => fct(key, k, statusLabel(k), n)).join("");
  const labs = S.labels.map((l) => [l, F.label[String(l.id)] || 0]).filter(([, n]) => n || String(f.label) === String(n)).map(([l, n]) => fct("label", l.id, labelChip(l), n)).join("")
    + (F.label.none ? fct("label", "none", "<span class='muted'>No label</span>", F.label.none) : "");
  const terms = (kind) => (F["terms_" + kind] || []).map(([tm, n]) => `<div class="fctrow">${fct("term", tm, `<mark class="${kind === "include" ? "hi" : "he"}">${esc(tm)}</mark>`, n)}${own ? `<button class="x" title="Remove this term" data-rmterm="${esc(tm)}" data-kind="${kind}">×</button>` : ""}</div>`).join("");
  const termBody = (F.terms_include?.length || F.terms_exclude?.length)
    ? `${F.terms_include.length ? `<div class="small muted" style="margin:4px 0 2px">Inclusion terms</div>${terms("include")}` : ""}
       ${F.terms_exclude.length ? `<div class="small muted" style="margin:6px 0 2px">Exclusion terms</div>${terms("exclude")}` : ""}`
    : `<p class="small muted" style="margin:4px 0">No highlight terms yet.${own ? " Select text in a record to add one." : ""}</p>`;
  const sugg = `<button class="small" id="rvsugg" title="Find words that separate records you included from records you excluded">💡 Suggest terms</button><div id="rvsuggest"></div>`;
  const years = Object.keys(F.year).map(Number).sort((a, b) => a - b);
  const active = Object.keys(f).filter((k) => !["stage", "sort", "q"].includes(k)).length;
  $("#rvside").innerHTML = `<div class="seg">${[["ta", "Title/abstract"], ["ft", "Full text"]].map(([k, l]) => `<button class="${stage === k ? "on" : ""}" data-stage="${k}">${l}</button>`).join("")}</div>
    ${active ? `<a href="#" id="rvclear" class="small">Clear ${active} filter${active > 1 ? "s" : ""}</a>` : ""}
    ${sec("My decisions", mine)}
    ${sec(stage === "ta" ? "Record status" : "Full-text status", stat(stage === "ta" ? "ta" : "ft"))}
    ${sec("Labels", labs || `<p class="small muted" style="margin:4px 0">No labels yet. Add them from a record.</p>`)}
    ${sec("Highlight terms", termBody + sugg)}
    ${years.length ? sec("Years", `<div class="row" style="flex-wrap:nowrap;margin-top:4px"><input id="yf" type="number" placeholder="${years[0]}" value="${esc(f.year_from || "")}" style="min-width:0">–<input id="yt" type="number" placeholder="${years[years.length - 1]}" value="${esc(f.year_to || "")}" style="min-width:0"><button class="small" id="yapply">Go</button></div>`) : ""}
    ${sec("Abstract", fct("has_abstract", "1", "Has abstract", F.has_abstract["1"] || 0) + fct("has_abstract", "0", "No abstract", F.has_abstract["0"] || 0), false)}
    ${stage === "ft" ? sec("PDF", fct("has_pdf", "1", "PDF attached", F.has_pdf["1"] || 0) + fct("has_pdf", "0", "No PDF", F.has_pdf["0"] || 0)) : ""}
    ${sec("Journals", F.journal.map(([j, n]) => fct("journal", j, esc(j), n)).join(""), !!f.journal)}
    ${sec("Keywords", F.keyword.map(([k, n]) => fct("keyword", k, esc(k), n)).join(""), !!f.keyword)}`;
  $$(".fct", $("#rvside")).forEach((a) => (a.onclick = (e) => { e.preventDefault(); const k = a.dataset.k, v = a.dataset.v; setF(k, String(f[k] ?? "") === v ? "" : v); }));
  $$("[data-stage]").forEach((b) => (b.onclick = () => setF("stage", b.dataset.stage)));
  $("#rvclear") && ($("#rvclear").onclick = (e) => { e.preventDefault(); RV.f = { stage, sort: f.sort, q: f.q }; setF("q", f.q); });
  $("#yapply") && ($("#yapply").onclick = () => { RV.f.year_from = $("#yf").value; setF("year_to", $("#yt").value); });
  $$("[data-rmterm]").forEach((b) => (b.onclick = async () => {
    const x = await api("POST", P("/highlight"), { term: b.dataset.rmterm, kind: b.dataset.kind, remove: true });
    Object.assign(S.project, x);
    if (f.term === b.dataset.rmterm) delete f.term;
    setF("term", f.term); RV.cur && drawDetail(RV.cur);
  }));
  $("#rvsugg").onclick = async () => { RV.sugg = await api("GET", P("/terms/suggest")); drawSugg(); };
  if (RV.sugg) drawSugg();
}

function drawSugg() {
  const s = RV.sugg, el = $("#rvsuggest"), own = isOwner();
  if (!el) return;
  const chip = (t, kind, extra) => `<div class="fctrow"><a href="#" class="fct" data-sterm="${esc(t)}"><span>${esc(t)}</span><span class="n">${extra}</span></a>
    ${own ? `<button class="x" title="Add as ${kind} term" data-add="${esc(t)}" data-kind="${kind}">+</button>` : ""}</div>`;
  if (s.mode === "none" || (!s.include.length && !s.exclude.length)) { el.innerHTML = `<p class="small muted">No suggestions yet.</p>`; return; }
  el.innerHTML = s.mode === "frequent"
    ? `<p class="small muted" style="margin:6px 0 2px">${esc(s.note)} Frequent phrases for now:</p>${s.include.map(([t, n]) => chip(t, "include", n)).join("")}`
    : `<p class="small muted" style="margin:6px 0 2px">More common in records voted <b>include</b> (inc/exc counts):</p>${s.include.map(([t, a, b]) => chip(t, "include", `${a}/${b}`)).join("") || "<p class='small muted'>none</p>"}
       <p class="small muted" style="margin:6px 0 2px">More common in records voted <b>exclude</b>:</p>${s.exclude.map(([t, a, b]) => chip(t, "exclude", `${a}/${b}`)).join("") || "<p class='small muted'>none</p>"}`;
  $$("[data-sterm]", el).forEach((a) => (a.onclick = (e) => { e.preventDefault(); setF("q", a.dataset.sterm); $("#rvq").value = a.dataset.sterm; }));
  $$("[data-add]", el).forEach((b) => (b.onclick = async () => {
    const x = await api("POST", P("/highlight"), { term: b.dataset.add, kind: b.dataset.kind });
    Object.assign(S.project, x);
    RV.sugg.include = RV.sugg.include.filter((r) => r[0] !== b.dataset.add);
    RV.sugg.exclude = RV.sugg.exclude.filter((r) => r[0] !== b.dataset.add);
    toast(`Added “${b.dataset.add}”`); rvLoad(); RV.cur && drawDetail(RV.cur);
  }));
}

function drawRows() {
  const stage = RV.f.stage || "ta", lab = Object.fromEntries(S.labels.map((l) => [l.id, l]));
  $("#rvrows").innerHTML = RV.items.length ? RV.items.map((r) => {
    const mv = myVote(r, stage);
    return `<div class="rv-row ${r.id === RV.cur ? "cur" : ""}" data-id="${r.id}">
      <input type="checkbox" data-sel="${r.id}" ${RV.sel.has(r.id) ? "checked" : ""} aria-label="Select record">
      <div><div class="t">${highlight(r.title)}</div>
        <div class="small muted">${hideMeta() ? esc(r.year || "") : metaHTML(r, false)}</div>
        ${(r.labels || []).length ? `<div class="row" style="gap:4px;margin-top:3px">${r.labels.map((i) => lab[i] ? labelChip(lab[i]) : "").join("")}</div>` : ""}</div>
      <div>${mv ? pill(mv.decision) : `<span class="pill" title="You have not decided">—</span>`}</div></div>`;
  }).join("") : `<p class="muted" style="padding:10px">No records match these filters.</p>`;
  $$(".rv-row").forEach((row) => (row.onclick = (e) => { if (e.target.matches("input,a")) return; drawDetail(+row.dataset.id); }));
  $$("[data-sel]").forEach((c) => (c.onchange = () => { c.checked ? RV.sel.add(+c.dataset.sel) : RV.sel.delete(+c.dataset.sel); drawBulk(); }));
  $("#rvall").checked = RV.items.length > 0 && RV.items.every((r) => RV.sel.has(r.id));
}

function drawBulk() {
  const n = RV.sel.size, stage = RV.f.stage || "ta", el = $("#rvbulk");
  if (!n) { el.innerHTML = ""; return; }
  const allOnPage = RV.items.length && RV.items.every((r) => RV.sel.has(r.id));
  el.innerHTML = `<div class="bulkbar"><div class="row small"><b>${nI(n)} selected</b>
    ${allOnPage && RV.total > n ? `<a href="#" id="selall">Select all ${nI(RV.total)} matching</a>` : ""}<span class="spacer"></span><a href="#" id="selnone">Clear selection</a></div>
    <div class="row small" style="margin-top:6px">
      <button class="small inc" data-bulk="include">Include</button>${stage === "ta" ? `<button class="small may" data-bulk="maybe">Maybe</button>` : ""}<button class="small exc" data-bulk="exclude">Exclude</button>
      <select id="bulkreason" style="max-width:200px"><option value="">${stage === "ft" ? "Reason (required to exclude)" : "Reason (optional)"}</option>${S.project.exclusion_reasons.map((x) => `<option>${esc(x)}</option>`).join("")}</select></div>
    <div class="row small" style="margin-top:6px"><select id="bulklabel" style="max-width:200px"><option value="">Label…</option>${S.labels.map((l) => `<option value="${l.id}">${esc(l.name)}</option>`).join("")}</select>
      <button class="small" id="bladd">Add label</button><button class="small" id="blrm">Remove label</button></div>
    <p class="muted small" style="margin:6px 0 0">Bulk decisions are recorded as your own votes; other reviewers still screen these records independently.</p></div>`;
  $("#selall") && ($("#selall").onclick = (e) => { e.preventDefault(); RV.ids.forEach((i) => RV.sel.add(i)); drawRows(); drawBulk(); });
  $("#selnone").onclick = (e) => { e.preventDefault(); RV.sel.clear(); drawRows(); drawBulk(); };
  const run = async (body, msg) => { const x = await api("POST", P("/refs/bulk"), Object.assign({ ref_ids: [...RV.sel] }, body)); toast(`${msg}: ${nI(x.updated)} records`); RV.sel.clear(); await rvLoad(); RV.cur && drawDetail(RV.cur); };
  $$("[data-bulk]").forEach((b) => (b.onclick = () => {
    const reason = $("#bulkreason").value, d = b.dataset.bulk;
    if (stage === "ft" && d === "exclude" && !reason) { toast("Choose an exclusion reason"); return; }
    if (n > 20 && !confirm(`Record your decision “${d}” for ${n} records?`)) return;
    run({ action: "vote", decision: d, reason: d === "exclude" ? reason : "", stage }, `Marked ${d}`);
  }));
  const lab = (action) => { const id = $("#bulklabel").value; if (!id) { toast("Choose a label"); return; } run({ action, label_id: +id }, action === "label_add" ? "Label added" : "Label removed"); };
  $("#bladd").onclick = () => lab("label_add");
  $("#blrm").onclick = () => lab("label_remove");
}

async function drawDetail(id) {
  RV.cur = id;
  $$(".rv-row").forEach((x) => x.classList.toggle("cur", +x.dataset.id === id));
  const r = await api("GET", P(`/refs/${id}`));
  if (RV.cur !== id) return;
  const stage = RV.f.stage || "ta", mv = myVote(r, stage), idx = RV.ids.indexOf(id);
  const canFt = stage === "ta" || r.ta_status === "include";
  const others = (r.all_votes || r.votes)?.[stage]?.filter((v) => v.user_id !== S.user?.id) || [];
  const auto = localStorage.getItem("dq_rv_auto") !== "0";
  $("#rvdet").innerHTML = `<div class="row small"><span class="muted">${idx >= 0 ? `Record ${nI(idx + 1)} of ${nI(RV.ids.length)}` : "Not in current filter"}</span><span class="spacer"></span>
      <button class="small" id="dprev">‹ Previous<kbd>K</kbd></button><button class="small" id="dnext">Next ›<kbd>J</kbd></button></div>
    <div class="title" style="font-size:1.15rem;font-weight:650;margin:10px 0 4px" id="dtitle">${highlight(r.title)}</div>
    <div class="muted small" id="dmeta">${metaHTML(r)}</div>
    <div class="row small" style="margin-top:8px;gap:6px">Title/abstract: ${pill(statusLabel(r.ta_status)) || "—"} ${r.ft_status ? `· Full text: ${pill(statusLabel(r.ft_status))}` : ""}
      ${others.length ? `· Others: ${others.map((v) => `${esc(v.user)} ${pill(v.decision)}`).join(" ")}` : (S.project.blind && !isOwner() ? `<span class="muted">· blind mode: others' votes hidden</span>` : "")}
      ${stage === "ft" && r.pdf_name ? `· <a target="_blank" href="${dl(`/refs/${r.id}/pdf`)}">Open PDF</a>` : ""}</div>
    <div id="dlabels" style="margin-top:8px"></div>
    ${S.showAI && (r.ml_score != null || r.llm_score != null) ? `<div class="ai-box small">${r.ml_score != null ? `ML relevance <b>${Math.round(r.ml_score * 100)}</b>/100` : ""}${r.llm_score != null ? ` · Claude <b>${Math.round(r.llm_score * 100)}</b>/100 ${pill(r.llm_decision)} ${esc(r.llm_reason || "")}` : ""} <span class="muted">(advisory)</span></div>` : ""}
    <div class="abstract" id="dabs" style="margin-top:12px">${highlight(r.abstract || "(no abstract available)")}</div>
    ${isSnippet(r.abstract) ? `<div class="row small" style="margin-top:8px"><span class="muted">${r.abstract ? "Shortened search-engine snippet." : "No abstract in the imported file."}</span><button class="small" id="dfull">Fetch full abstract</button></div>` : ""}
    ${r.keywords ? `<p class="small muted" id="dkw">Keywords: ${highlight(r.keywords)}</p>` : ""}
    <div class="decide">${canFt ? `
      <div class="row"><select id="dreason" style="max-width:260px"><option value="">${stage === "ft" ? "Exclusion reason (required to exclude)" : "Exclusion reason (optional)"}</option>
        ${S.project.exclusion_reasons.map((x) => `<option ${mv?.reason === x ? "selected" : ""}>${esc(x)}</option>`).join("")}</select>
        <input id="dnote" placeholder="Note (optional)" value="${esc(mv?.note || "")}"></div>
      <div class="row" style="margin-top:10px">
        <button class="inc ${mv?.decision === "include" ? "chosen" : ""}" data-dd="include">Include<kbd>I</kbd></button>
        ${stage === "ta" ? `<button class="may ${mv?.decision === "maybe" ? "chosen" : ""}" data-dd="maybe">Maybe<kbd>M</kbd></button>` : ""}
        <button class="exc ${mv?.decision === "exclude" ? "chosen" : ""}" data-dd="exclude">Exclude<kbd>E</kbd></button>
        ${mv ? `<button class="small" id="dclear">Clear my decision</button>` : ""}<span class="spacer"></span>
        <label class="small" style="margin:0;font-weight:400"><input type="checkbox" id="dauto" ${auto ? "checked" : ""}> Go to next after deciding</label></div>`
      : `<p class="muted">This record reaches full-text screening after it is included at title/abstract.</p>`}</div>`;
  bindShowMeta($("#dmeta"), r);
  renderLabelRow($("#dlabels"), r, () => rvLoad());
  enableTermPicker($("#rvdet"), () => { $("#dtitle").innerHTML = highlight(r.title); $("#dabs").innerHTML = highlight(r.abstract || "(no abstract available)"); $("#dkw") && ($("#dkw").innerHTML = "Keywords: " + highlight(r.keywords)); rvLoad(); });
  $("#dprev").onclick = () => rvStep(-1);
  $("#dnext").onclick = () => rvStep(1);
  $("#dauto") && ($("#dauto").onchange = () => localStorage.setItem("dq_rv_auto", $("#dauto").checked ? "1" : "0"));
  $("#dfull") && ($("#dfull").onclick = async () => {
    $("#dfull").disabled = true; $("#dfull").textContent = "Looking up…";
    const x = await api("POST", P("/abstracts/complete"), { ref_ids: [r.id] }).catch(() => null);
    if (x && x.updated) { toast("Full abstract added"); drawDetail(id); } else $("#dfull").textContent = "Not found in PubMed or OpenAlex";
  });
  $$("[data-dd]").forEach((b) => (b.onclick = () => rvDecide(r, b.dataset.dd)));
  $("#dclear") && ($("#dclear").onclick = async () => { await api("DELETE", P(`/refs/${r.id}/vote?stage=${stage}`)); await rvLoad(); drawDetail(r.id); });
}

async function rvDecide(r, decision) {
  const stage = RV.f.stage || "ta", reason = $("#dreason")?.value || "", note = $("#dnote")?.value || "";
  if (stage === "ft" && decision === "exclude" && !reason) { toast("Choose an exclusion reason"); $("#dreason").focus(); return; }
  const i = RV.ids.indexOf(r.id), next = RV.ids[i + 1] ?? null;
  await api("POST", P(`/refs/${r.id}/vote`), { stage, decision, reason: decision === "exclude" ? reason : "", note });
  S.votesSinceRank = (S.votesSinceRank || 0) + 1;
  if (stage === "ta" && S.votesSinceRank >= 10) { S.votesSinceRank = 0; api("POST", P("/rank/ml")).catch(() => {}); }
  const auto = localStorage.getItem("dq_rv_auto") !== "0";
  await rvLoad();
  const target = auto ? (next && RV.ids.includes(next) ? next : (RV.ids.includes(r.id) ? RV.ids[RV.ids.indexOf(r.id) + 1] : RV.ids[Math.min(i, RV.ids.length - 1)])) : r.id;
  if (target != null) { rvShowPageOf(target); drawDetail(target); } else drawDetail(r.id);
}

async function rvShowPageOf(id) {
  const i = RV.ids.indexOf(id);
  if (i < 0) return;
  const pg = Math.floor(i / PAGE);
  if (pg !== RV.page) { RV.page = pg; await rvLoad(); }
}

async function rvStep(d) {
  const i = RV.ids.indexOf(RV.cur), j = i < 0 ? 0 : i + d;
  if (j < 0 || j >= RV.ids.length) return;
  await rvShowPageOf(RV.ids[j]);
  drawDetail(RV.ids[j]);
  const row = $(`.rv-row[data-id="${RV.ids[j]}"]`);
  row && row.scrollIntoView({ block: "nearest" });
}

function rvKeys(e) {
  if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName) || e.ctrlKey || e.metaKey || e.altKey) return;
  const k = e.key.toLowerCase();
  if (k === "j" || k === "arrowdown") rvStep(1);
  else if (k === "k" || k === "arrowup") rvStep(-1);
  else if (["i", "e", "m"].includes(k)) { const b = $(`[data-dd="${{ i: "include", e: "exclude", m: "maybe" }[k]}"]`); if (!b) return; b.click(); }
  else if (k === "x" && RV.cur) { RV.sel.has(RV.cur) ? RV.sel.delete(RV.cur) : RV.sel.add(RV.cur); drawRows(); drawBulk(); }
  else return;
  e.preventDefault();
}
