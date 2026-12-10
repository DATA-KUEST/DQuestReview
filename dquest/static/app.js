/* DQuestReview front end — plain JS, no build step. */
"use strict";

const S = {
  token: localStorage.getItem("dq_token") || "",
  user: JSON.parse(localStorage.getItem("dq_user") || "null"),
  project: null,
  ai: null,
  skip: { ta: [], ft: [] },
  order: localStorage.getItem("dq_order") || "ml",
  showAI: localStorage.getItem("dq_showai") !== "0",
};
const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const app = $("#app");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function toast(msg, ms = 2600) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.remove("show"), ms);
}

async function api(method, path, body, isForm = false) {
  const opts = { method, headers: {} };
  if (S.token) opts.headers.Authorization = "Bearer " + S.token;
  if (body !== undefined) {
    if (isForm) opts.body = body;
    else { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
  }
  const r = await fetch(path, opts);
  if (r.status === 401 && path !== "/api/login") { logout(true); throw new Error("Signed out"); }
  const data = r.headers.get("content-type")?.includes("json") ? await r.json() : await r.text();
  if (!r.ok) {
    const msg = (data && data.detail) ? (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)) : r.statusText;
    toast(msg, 4500);
    throw new Error(msg);
  }
  return data;
}
const P = (path) => `/api/projects/${S.project.id}${path}`;
const dl = (path) => `${P(path)}${path.includes("?") ? "&" : "?"}token=${encodeURIComponent(S.token)}`;

function logout(silent) {
  if (!silent && S.token) fetch("/api/logout", { method: "POST", headers: { Authorization: "Bearer " + S.token } });
  S.token = ""; S.user = null;
  localStorage.removeItem("dq_token"); localStorage.removeItem("dq_user");
  location.hash = "#/login";
}

/* ------------------------------------------------------------ highlighting */
function termsRegex(str) {
  const terms = (str || "").split(/[,\n;]/).map((t) => t.trim()).filter(Boolean);
  if (!terms.length) return null;
  const parts = terms.map((t) => t.replace(/[.+?^${}()|[\]\\]/g, "\\$&").replace(/\*/g, "\\w*"));
  return new RegExp(`\\b(${parts.join("|")})`, "gi");
}
function highlight(text) {
  let h = esc(text);
  const ri = termsRegex(S.project.highlight_include), re = termsRegex(S.project.highlight_exclude);
  // mark with placeholders to avoid matching inside inserted tags
  if (re) h = h.replace(re, "\u0001$1\u0002");
  if (ri) h = h.replace(ri, (m) => (m.includes("\u0001") ? m : "\u0003" + m + "\u0004"));
  return h.replace(/\u0001/g, '<mark class="he">').replace(/\u0002/g, "</mark>")
          .replace(/\u0003/g, '<mark class="hi">').replace(/\u0004/g, "</mark>");
}
const pill = (s) => s ? `<span class="pill ${esc(s)}">${esc(String(s).replace("_", " "))}</span>` : "";

/* ------------------------------------------------------------ routing */
// [key, label, module that must not be "off"]
function projectTabs() {
  const m = S.project.method, scoping = S.project.review_type === "scoping_review";
  const tabs = [
    ["overview", "Overview"], ["protocol", "Protocol"], ["import", "Import"], ["duplicates", "Duplicates"],
    ["records", "Records"], ["screen", "Title/abstract"], ["fulltext", "Full text"], ["conflicts", "Conflicts"],
    ["rob", scoping ? "Critical appraisal" : "Risk of bias", "rob"], ["extraction", scoping ? "Data charting" : "Data extraction"],
    ["meta", "Meta-analysis", "meta"], ["grade", "GRADE", "grade"], ["map", "Evidence map", "map"],
    ["prisma", m.reporting === "PRISMA-ScR" ? "PRISMA-ScR flow" : "PRISMA flow"], ["reporting", "Reporting checklist"],
    ["export", "Export"], ["settings", "Settings"],
  ];
  return tabs.filter(([, , mod]) => !mod || m.modules[mod] !== "off").map(([k, l, mod]) =>
    [k, l + (mod && m.modules[mod] === "optional" ? ' <span class="muted small">(optional)</span>' : "")]);
}

window.addEventListener("hashchange", route);
window.addEventListener("load", route);

async function route() {
  document.onkeydown = null;
  const parts = location.hash.replace(/^#\/?/, "").split("?")[0].split("/");
  $("#userbox").innerHTML = S.user ? `${esc(S.user.display_name)} · <a href="#" id="lo">Sign out</a>` : "";
  if ($("#lo")) $("#lo").onclick = (e) => { e.preventDefault(); logout(); };
  if (!S.token && !S.triedLocal) {  // desktop app: the person at this computer is signed in automatically
    S.triedLocal = true;
    try {
      const r = await fetch("/api/local-session", { method: "POST" });
      if (r.ok) { const d = await r.json(); S.token = d.token; S.user = d.user; localStorage.setItem("dq_token", S.token); localStorage.setItem("dq_user", JSON.stringify(S.user)); return route(); }
    } catch {}
  }
  if (!S.token) { $("#tabs").classList.add("hidden"); $("#crumb").textContent = ""; return viewAuth(); }
  if (!S.ai) S.ai = await api("GET", "/api/ai/status").catch(() => ({ llm_available: false }));
  if (parts[0] !== "p" || !parts[1]) {
    S.project = null; $("#tabs").classList.add("hidden"); $("#crumb").textContent = "";
    return viewProjects();
  }
  const pid = +parts[1], tab = parts[2] || "overview";
  if (!S.project || S.project.id !== pid || ["settings", "overview", "protocol"].includes(tab)) {
    try { S.project = await api("GET", `/api/projects/${pid}`); } catch { location.hash = "#/"; return; }
  }
  $("#crumb").innerHTML = `/ <b>${esc(S.project.name)}</b> <span class="pill">${esc(S.project.method.name)}</span> <span class="muted small">(${S.project.my_role})</span>`;
  $("#tabs").classList.remove("hidden");
  $("#tabs").innerHTML = projectTabs().map(([k, l]) => `<a href="#/p/${pid}/${k}" class="${k === tab ? "active" : ""}">${l}</a>`).join("");
  app.innerHTML = `<p class="muted">Loading…</p>`;
  app.classList.toggle("wide", tab === "records");
  const views = { overview: viewOverview, import: viewImport, duplicates: viewDuplicates, screen: () => viewScreen("ta"),
    fulltext: () => viewScreen("ft"), conflicts: viewConflicts, rob: viewRob, extraction: viewExtraction,
    prisma: viewPrisma, export: viewExport, settings: viewSettings, protocol: viewProtocol, reporting: viewReporting,
    grade: viewGrade, meta: viewMeta, map: viewMap, records: viewRecords };
  try { await (views[tab] || viewOverview)(); } catch (e) { console.error(e); }
}
const isOwner = () => S.project?.my_role === "owner";

/* ------------------------------------------------------------ auth */
async function viewAuth() {
  const reg0 = await api("GET", "/api/registration").catch(() => ({ mode: "open" }));
  const mode = reg0.mode;
  const inviteFromLink = (location.hash.match(/[?&]invite=([\w-]+)/) || [])[1] || "";
  app.innerHTML = `<div class="panel auth">
    <img class="auth-logo" src="/static/dquest-icon.svg" alt="">
    <h2 id="ah">Sign in to DQuestReview</h2>
    <form id="f">
      <label>Username</label><input name="username" autocomplete="username" required>
      <label>Password</label><input name="password" type="password" autocomplete="current-password" required>
      <div id="dn" class="hidden"><label>Display name</label><input name="display_name">
        ${mode === "invite" ? `<label>Invite code <span class="hint">from the administrator of this site</span></label><input name="invite" value="${esc(inviteFromLink)}">` : ""}
      </div>
      <div class="row" style="margin-top:14px"><button class="primary" id="go">Sign in</button>
      ${mode === "closed" ? "" : `<a href="#" id="sw" class="small">Create an account</a>`}</div>
      ${mode === "closed" ? `<p class="muted small">New accounts are switched off on this site. Ask the administrator.</p>`
        : mode === "invite" ? `<p class="muted small">New accounts need an invite code from the administrator.</p>` : ""}
    </form></div>`;
  let reg = false;
  const setReg = (on) => {
    reg = on;
    $("#dn").classList.toggle("hidden", !reg);
    $("#ah").textContent = reg ? "Create your DQuestReview account" : "Sign in to DQuestReview";
    $("#go").textContent = reg ? "Create account" : "Sign in";
    $("#sw").textContent = reg ? "I already have an account" : "Create an account";
    $("[name=password]").autocomplete = reg ? "new-password" : "current-password";
  };
  if ($("#sw")) $("#sw").onclick = (e) => { e.preventDefault(); setReg(!reg); };
  if (inviteFromLink && $("#sw")) setReg(true);
  $("#f").onsubmit = async (e) => {
    e.preventDefault();
    const fd = Object.fromEntries(new FormData(e.target));
    if (!reg) { delete fd.invite; delete fd.display_name; }
    const res = await api("POST", reg ? "/api/register" : "/api/login", fd);
    S.token = res.token; S.user = res.user;
    localStorage.setItem("dq_token", S.token); localStorage.setItem("dq_user", JSON.stringify(S.user));
    location.hash = "#/";
    route();
  };
}

/* ------------------------------------------------------------ share online for testing (desktop) */
async function renderOnlineShare(el, wasOn) {
  const d = await api("GET", "/api/desktop").catch(() => null);
  if (!el.isConnected || !d || !d.desktop || !d.local) return;
  const t = d.tunnel || { status: "off" };
  el.classList.remove("hidden");
  const busy = t.status === "starting" || t.status === "downloading";
  el.innerHTML = `<h2>Share online for testing</h2>
    <p class="small">Gives this computer a temporary public web address so testers outside your network can use DQuestReview in their browser. Free, no account needed (Cloudflare quick tunnel).</p>
    <ul class="small" style="margin:4px 0 10px;padding-left:18px">
      <li>It works only while this computer is on and DQuestReview is running. The address changes each time you start sharing.</li>
      <li>While sharing is on, sign-up is <b>invite-only</b>: create invite links below and send them with the address. Visitors must sign in; they never get your account.</li>
      <li>Testers see only the reviews you add them to (Settings → Team). Use a test review, not confidential data.</li></ul>
    ${t.status === "on" ? `<div class="ai-box"><b>Online at:</b> <a href="${esc(t.url)}" target="_blank" rel="noopener">${esc(t.url)}</a>
        <div class="row" style="margin-top:8px"><button class="small" id="tcopy">Copy address</button><button class="small danger" id="tstop">Stop sharing</button></div></div>`
      : busy ? `<p class="small"><b>${t.status === "downloading" ? `Downloading the tunnel program (once only)… ${t.progress || 0}%` : "Starting… this takes up to 30 seconds."}</b></p>
        <button class="small" id="tstop">Cancel</button>`
      : `${t.status === "error" ? `<p class="small" style="color:var(--bad,#b42318)">Could not start: ${esc(t.error)}</p>` : ""}
        <button class="primary" id="tstart">Start sharing online</button>`}`;
  const again = () => renderOnlineShare(el, t.status === "on");
  if ($("#tstart")) $("#tstart").onclick = async () => {
    if (!confirm("Make DQuestReview reachable from the internet while it runs?\n\nSign-up becomes invite-only. Testers sign in with their own accounts and see only reviews you add them to.")) return;
    await api("POST", "/api/desktop/tunnel"); again();
  };
  if ($("#tstop")) $("#tstop").onclick = async () => { await api("DELETE", "/api/desktop/tunnel"); viewProjects(); };
  if ($("#tcopy")) $("#tcopy").onclick = async () => { try { await navigator.clipboard.writeText(t.url); toast("Address copied"); } catch { prompt("Copy this address:", t.url); } };
  if (busy) setTimeout(() => el.isConnected && again(), 1500);
  else if (t.status === "on" && !wasOn) {   // the invite panel appears now that sign-up is invite-only
    const inv = $("#invites");
    if (inv) renderInvites(inv);
    else if (S.user?.is_admin) { el.insertAdjacentHTML("afterend", `<div class="panel" id="invites" style="margin-top:16px"></div>`); renderInvites($("#invites")); }
  }
}

/* ------------------------------------------------------------ invites (site admin) */
async function renderInvites(el) {
  const d = await api("GET", "/api/invites").catch(() => null);
  if (!el.isConnected) return;
  if (!d || d.mode === "open") { el.remove(); return; }
  const desk = await api("GET", "/api/desktop").catch(() => null);
  if (!el.isConnected) return;
  const base = desk?.tunnel?.status === "on" ? desk.tunnel.url : location.origin;
  const link = (c) => `${base}/#/join?invite=${c}`;
  el.innerHTML = `<h2>Invite people</h2>
    <p class="small">${d.mode === "invite" ? `Sign-up on this site needs an invite. Each code works once and expires after ${d.days} days. Send the link to the person; after they have an account, add them to a review in Settings → Team.`
      : "Sign-up is switched off on this site (DQUEST_REGISTRATION=closed). Invite codes are not accepted while it is closed."}</p>
    <form id="invf" class="row"><input name="note" placeholder="Who is it for? (optional, e.g. Jane, second reviewer)"><button class="primary">Create invite</button></form>
    <div id="newinv"></div>
    ${d.invites.length ? `<table class="small" style="margin-top:10px"><tr><th>For</th><th>Code</th><th>Status</th><th></th></tr>${d.invites.map((i) => `<tr>
      <td>${esc(i.note || "—")}</td><td><code>${esc(i.code)}</code></td>
      <td>${i.used_by ? `used by <b>@${esc(i.used_by)}</b>` : i.active ? `open · expires ${esc(i.expires_at.slice(0, 10))}` : "expired"}</td>
      <td>${i.active ? `<button class="small" data-copy="${esc(i.code)}">Copy link</button> <button class="small danger" data-rev="${esc(i.code)}">Revoke</button>` : ""}</td></tr>`).join("")}</table>` : ""}`;
  const copy = async (c) => { try { await navigator.clipboard.writeText(link(c)); toast("Invite link copied"); } catch { prompt("Copy this invite link:", link(c)); } };
  el.querySelector("#invf").onsubmit = async (e) => {
    e.preventDefault();
    const inv = await api("POST", "/api/invites", Object.fromEntries(new FormData(e.target)));
    await renderInvites(el);
    el.querySelector("#newinv").innerHTML = `<div class="ai-box small" style="margin-top:10px">Invite link: <b>${esc(link(inv.code))}</b><br>Or the code <code>${esc(inv.code)}</code> on the "Create an account" page.
      <div class="row" style="margin-top:6px"><button class="small" id="cpnew">Copy link</button></div></div>`;
    el.querySelector("#cpnew").onclick = () => copy(inv.code);
  };
  el.querySelectorAll("[data-copy]").forEach((b) => (b.onclick = () => copy(b.dataset.copy)));
  el.querySelectorAll("[data-rev]").forEach((b) => (b.onclick = async () => { await api("DELETE", `/api/invites/${b.dataset.rev}`); renderInvites(el); }));
}

/* ------------------------------------------------------------ projects */
async function viewProjects() {
  const [ps, M, me] = await Promise.all([api("GET", "/api/projects"), api("GET", "/api/methods"), api("GET", "/api/me").catch(() => null)]);
  S.methods = M;
  if (me && S.user) { S.user.is_admin = !!me.is_admin; localStorage.setItem("dq_user", JSON.stringify(S.user)); }
  const types = Object.entries(M.review_types);
  app.innerHTML = `<div class="grid g2">
    <div class="panel"><h2>Your reviews</h2>
      ${ps.length ? `<table>${ps.map((p) => `<tr class="click" data-id="${p.id}"><td><b>${esc(p.name)}</b><br>
        <span class="muted small">${esc(p.method.name)} · ${esc(p.method.reporting)}</span></td>
        <td class="small">${p.n_refs} records</td><td>${pill(p.my_role)}</td></tr>`).join("")}</table>`
        : `<p class="muted">No reviews yet. Create one to start.</p>`}
    </div>
    <div class="panel"><h2>New review</h2><form id="np">
      <label>Name</label><input name="name" required placeholder="e.g. Exercise for chronic low back pain">
      <label>Type of evidence synthesis</label>
      <select name="review_type" id="rtype">${types.map(([k, t]) => `<option value="${k}">${esc(t.name)}</option>`).join("")}</select>
      <div id="rtinfo" class="ai-box"></div>
      <div class="row" style="margin-top:14px"><button class="primary">Create</button></div></form></div></div>
    <div class="panel hidden" id="online" style="margin-top:16px"></div>
    ${S.user?.is_admin ? `<div class="panel" id="invites" style="margin-top:16px"></div>` : ""}`;
  renderOnlineShare($("#online"));
  if ($("#invites")) renderInvites($("#invites"));
  const info = () => {
    const t = M.review_types[$("#rtype").value];
    const mods = Object.entries(t.modules).map(([k, v]) => `${{ rob: "Critical appraisal", grade: "GRADE", meta: "Meta-analysis", map: "Evidence map" }[k]}: <b>${v}</b>`).join(" · ");
    $("#rtinfo").innerHTML = `<b>${esc(t.framework)}</b> question framework · reports to <b>${esc(t.reporting)}</b> · ${t.reviewers} reviewer(s) per record by default<br>
      <span class="small">${mods}</span><ul class="small" style="margin:6px 0 0;padding-left:18px">${t.guidance.map((g) => `<li>${esc(g)}</li>`).join("")}</ul>
      <p class="small muted" style="margin:6px 0 0">Starting exclusion reasons: ${t.exclusion_reasons.map(esc).join(" · ")} (editable later)</p>`;
  };
  $("#rtype").onchange = info; info();
  $$("tr[data-id]").forEach((tr) => (tr.onclick = () => (location.hash = `#/p/${tr.dataset.id}/overview`)));
  $("#np").onsubmit = async (e) => {
    e.preventDefault();
    const p = await api("POST", "/api/projects", Object.fromEntries(new FormData(e.target)));
    location.hash = `#/p/${p.id}/protocol`;
  };
}

/* ------------------------------------------------------------ overview */
async function viewOverview() {
  const st = await api("GET", P("/stats"));
  const ta = st.ta, ft = st.ft;
  const n = Object.values(ta).reduce((a, b) => a + b, 0);
  const seg = (o, total) => total ? [["include", "var(--inc)"], ["exclude", "var(--exc)"], ["conflict", "var(--may)"], ["in_progress", "var(--accent)"]]
    .map(([k, c]) => `<span style="width:${100 * (o[k] || 0) / total}%;background:${c}" title="${k}: ${o[k] || 0}"></span>`).join("") : "";
  const ftN = Object.values(ft).reduce((a, b) => a + b, 0);
  app.innerHTML = `
  <div class="grid g4">
    <div class="stat"><span class="muted">Imported</span><b>${st.total_imported}</b></div>
    <div class="stat"><span class="muted">Duplicates removed</span><b>${st.duplicates}</b></div>
    <div class="stat"><span class="muted">Unique records</span><b>${n}</b></div>
    <div class="stat"><span class="muted">Conflicts</span><b>${(ta.conflict || 0) + (ft.conflict || 0)}</b></div>
    <div class="stat"><span class="muted">Included</span><b>${ft.include || 0}</b></div>
  </div><br>
  <div class="grid g2">
    <div class="panel"><h3>Title/abstract screening</h3><div class="bar">${seg(ta, n)}</div>
      <p class="small">${["unscreened", "in_progress", "conflict", "include", "exclude"].map((k) => `${pill(k)} ${ta[k] || 0}`).join(" &nbsp; ")}</p>
      <h3>Full-text screening</h3><div class="bar">${seg(ft, ftN)}</div>
      <p class="small">${["unscreened", "in_progress", "conflict", "include", "exclude"].map((k) => `${pill(k)} ${ft[k] || 0}`).join(" &nbsp; ")}</p>
      <p class="muted small">"In progress" = fewer than ${S.project.reviewers_required} reviewer(s) have voted.</p></div>
    <div class="panel"><h3>Reviewers</h3><table><tr><th>Reviewer</th><th>T/A votes</th><th>Full-text votes</th></tr>
      ${st.reviewers.map((r) => `<tr><td>${esc(r.name)}</td><td>${r.ta_votes}</td><td>${r.ft_votes}</td></tr>`).join("")}</table>
      ${st.kappa.length ? `<h3 style="margin-top:14px">Inter-rater agreement</h3><table><tr><th>Stage</th><th>Pair</th><th>n</th><th>% agree</th><th>Cohen's κ</th></tr>
      ${st.kappa.map((k) => `<tr><td>${k.stage.toUpperCase()}</td><td>${esc(k.a)} / ${esc(k.b)}</td><td>${k.n}</td><td>${Math.round(k.agreement * 100)}%</td><td>${k.kappa ?? "–"}</td></tr>`).join("")}</table>` : ""}
    </div></div>
  <div class="panel"><div class="row"><h3 style="margin:0">Records</h3><span class="spacer"></span>
    <input id="q" placeholder="Search title, abstract, author, DOI" style="max-width:320px">
    <select id="fta" style="max-width:190px"><option value="">T/A: any</option>${["unscreened", "in_progress", "conflict", "include", "exclude"].map((s) => `<option>${s}</option>`).join("")}</select>
    <select id="ffs" style="max-width:190px"><option value="">Full text: any</option>${["unscreened", "in_progress", "conflict", "include", "exclude"].map((s) => `<option>${s}</option>`).join("")}</select>
    <select id="srt" style="max-width:170px"><option value="id">Sort: import order</option><option value="ml">Sort: ML relevance</option><option value="llm">Sort: Claude relevance</option><option value="year">Sort: year</option><option value="title">Sort: title</option></select>
  </div><div id="reclist"></div></div>`;
  let offset = 0;
  const load = async () => {
    const qs = new URLSearchParams({ q: $("#q").value, ta: $("#fta").value, ft: $("#ffs").value, sort: $("#srt").value, offset, limit: 50 });
    const res = await api("GET", P(`/refs?${qs}`));
    $("#reclist").innerHTML = `<p class="muted small">${res.total} matching</p><div class="scroll-x"><table>
      <tr><th>Title</th><th>Year</th><th>T/A</th><th>Full text</th><th>ML</th><th>Claude</th></tr>
      ${res.items.map((r) => `<tr class="click" data-id="${r.id}"><td>${esc(r.title)}<br><span class="muted small">${esc((r.authors || "").split(";").slice(0, 3).join(";"))} · ${esc(r.journal)}</span></td>
      <td>${esc(r.year)}</td><td>${pill(r.ta_status)}</td><td>${pill(r.ft_status)}</td>
      <td>${r.ml_score != null ? Math.round(r.ml_score * 100) : ""}</td><td>${r.llm_score != null ? Math.round(r.llm_score * 100) : ""}</td></tr>`).join("")}
      </table></div><div class="row"><button id="prev" ${offset ? "" : "disabled"}>‹ Prev</button><button id="next" ${offset + 50 < res.total ? "" : "disabled"}>Next ›</button></div>`;
    $("#prev").onclick = () => { offset = Math.max(0, offset - 50); load(); };
    $("#next").onclick = () => { offset += 50; load(); };
    $$("#reclist tr[data-id]").forEach((tr) => (tr.onclick = () => showRecord(+tr.dataset.id)));
  };
  let t;
  $("#q").oninput = () => { clearTimeout(t); t = setTimeout(() => { offset = 0; load(); }, 250); };
  ["#fta", "#ffs", "#srt"].forEach((s) => ($(s).onchange = () => { offset = 0; load(); }));
  load();
}

async function showRecord(rid) {
  const r = await api("GET", P(`/refs/${rid}`));
  const votes = r.all_votes || r.votes || { ta: [], ft: [] };
  const vt = (arr) => arr.length ? arr.map((v) => `${esc(v.user)}: ${pill(v.decision)} ${esc(v.reason || "")} ${v.note ? `<span class="muted">“${esc(v.note)}”</span>` : ""}`).join("<br>") : `<span class="muted">none visible</span>`;
  app.innerHTML = `<div class="panel screen-card"><a href="#" id="bk">‹ Back</a>
    <div class="title">${esc(r.title)}</div><p class="muted">${esc(r.authors)}</p>
    <dl class="kv"><dt>Journal</dt><dd>${esc(r.journal)} ${esc(r.year)} ${esc(r.volume)}${r.issue ? `(${esc(r.issue)})` : ""} ${esc(r.pages)}</dd>
    <dt>DOI</dt><dd>${r.doi ? `<a target="_blank" rel="noopener" href="https://doi.org/${esc(r.doi)}">${esc(r.doi)}</a>` : "–"}</dd>
    <dt>PMID</dt><dd>${esc(r.pmid) || "–"}</dd><dt>Keywords</dt><dd>${esc(r.keywords) || "–"}</dd>
    <dt>T/A status</dt><dd>${pill(r.ta_status)}</dd><dt>T/A votes</dt><dd>${vt(votes.ta)}</dd>
    <dt>Full-text status</dt><dd>${pill(r.ft_status) || "–"}</dd><dt>Full-text votes</dt><dd>${vt(votes.ft)}</dd>
    <dt>PDF</dt><dd>${r.pdf_name ? `<a target="_blank" href="${dl(`/refs/${r.id}/pdf`)}">${esc(r.pdf_name)}</a>` : "–"}</dd>
    ${r.llm_reason ? `<dt>Claude</dt><dd>${Math.round(r.llm_score * 100)}/100 ${pill(r.llm_decision)} ${esc(r.llm_reason)}</dd>` : ""}</dl>
    <h3 style="margin-top:14px">Abstract</h3><div class="abstract">${highlight(r.abstract || "(no abstract)")}</div></div>`;
  $("#bk").onclick = (e) => { e.preventDefault(); route(); };
}

/* ------------------------------------------------------------ import */
async function viewImport() {
  const imps = await api("GET", P("/imports"));
  app.innerHTML = `<div class="grid g2"><div>${searchPanelHTML()}<div class="panel"><h2>Import a file</h2>
    <p class="muted small">RIS (EndNote, Zotero, Mendeley, Scopus, Embase, Web of Science), BibTeX, PubMed/MEDLINE (.nbib) or CSV. Import each database search as a separate file so the PRISMA diagram can count sources.</p>
    <form id="imf"><label>File(s)</label><input type="file" name="file" multiple required accept=".ris,.bib,.bibtex,.nbib,.txt,.csv,.tsv,.enw">
    <label>Source name</label><input name="source_name" placeholder="e.g. MEDLINE (Ovid), Embase, CENTRAL">
    <label>Source type (PRISMA)</label><select name="source_type"><option value="database">Database</option><option value="register">Register (e.g. ClinicalTrials.gov)</option><option value="other">Other (citation searching, websites…)</option></select>
    <div class="row" style="margin-top:14px"><button class="primary">Import</button><span id="imst" class="muted"></span></div></form></div></div>
    <div class="panel"><h2>Imported searches</h2>${imps.length ? `<table><tr><th>Source</th><th>Type</th><th>File / query</th><th>Records</th><th></th></tr>
    ${imps.map((i) => `<tr><td>${esc(i.source_name)}</td><td>${esc(i.source_type)}</td><td class="small">${i.search_query ? `<code>${esc(i.search_query)}</code><br><span class="muted">${esc(i.search_date || "")}</span>` : esc(i.filename)}</td><td>${i.record_count}</td>
    <td>${isOwner() ? `<button class="danger small" data-del="${i.id}">Delete</button>` : ""}</td></tr>`).join("")}</table>
    <p><a href="#/p/${S.project.id}/duplicates">Next: remove duplicates ›</a></p>` : `<p class="muted">Nothing imported yet.</p>`}<div id="absnote"></div></div></div>`;
  bindSearchPanel(viewImport);
  renderAbstractNote($("#absnote"), viewImport, true);
  $("#imf").onsubmit = async (e) => {
    e.preventDefault();
    const form = e.target;
    let total = 0;
    for (const f of form.file.files) {
      $("#imst").textContent = `Importing ${f.name}…`;
      const fd = new FormData();
      fd.append("file", f);
      fd.append("source_name", form.source_name.value || f.name);
      fd.append("source_type", form.source_type.value);
      const r = await api("POST", P("/import"), fd, true);
      total += r.count;
    }
    toast(`Imported ${total} records`);
    viewImport();
  };
  $$("[data-del]").forEach((b) => (b.onclick = async () => {
    if (!confirm("Delete this import and all its records (including votes)?")) return;
    await api("DELETE", P(`/imports/${b.dataset.del}`));
    viewImport();
  }));
}

/* ------------------------------------------------------------ duplicates */
async function viewDuplicates() {
  app.innerHTML = `<div class="panel"><p class="muted">Scanning for duplicates…</p></div>`;
  const d = await api("GET", P("/duplicates"));
  const F = ["title", "authors", "year", "journal", "doi", "pmid", "abstract"];
  const rec = (r, o) => F.map((f) => {
    const v = f === "abstract" ? (r[f] || "").slice(0, 300) + ((r[f] || "").length > 300 ? "…" : "") : r[f];
    const differs = (r[f] || "").toLowerCase() !== (o[f] || "").toLowerCase();
    return `<div class="${differs && r[f] ? "diff" : ""}"><span class="muted small">${f}:</span> ${esc(v) || "<span class='muted'>–</span>"}</div>`;
  }).join("");
  app.innerHTML = `<div class="panel"><div class="row"><h2 style="margin:0">Duplicates</h2><span class="spacer"></span>
    <span class="muted">${d.pairs.length} candidate pairs · ${d.certain} near-certain</span>
    <button class="primary" id="auto" ${d.certain ? "" : "disabled"}>Auto-merge ${d.certain} near-certain</button></div>
    <p class="muted small">Matched by DOI, PMID, or fuzzy title (same/adjacent year, first author checked). Merging keeps the more complete record, fills its missing fields from the duplicate and carries over votes. Highlighted fields differ.</p></div>
    ${d.pairs.slice(0, 100).map((p, i) => `<div class="panel" data-i="${i}"><div class="row"><b>${esc(p.reason)}</b> <span class="pill">${p.score}%</span>${p.certain ? `<span class="pill include">near-certain</span>` : ""}<span class="spacer"></span>
      <button data-act="keepa">Keep left</button><button data-act="keepb">Keep right</button><button data-act="no">Not duplicates</button></div>
      <div class="pair" style="margin-top:8px"><div class="rec">${rec(p.ref_a, p.ref_b)}</div><div class="rec">${rec(p.ref_b, p.ref_a)}</div></div></div>`).join("")}
    ${d.pairs.length > 100 ? `<p class="muted">Showing first 100 — resolve these to see more.</p>` : ""}
    ${!d.pairs.length ? `<div class="panel"><p>No duplicate candidates. <a href="#/p/${S.project.id}/screen">Start screening ›</a></p></div>` : ""}`;
  $("#auto") && ($("#auto").onclick = async () => {
    const r = await api("POST", P("/duplicates/auto"));
    toast(`Merged ${r.merged} duplicates`);
    viewDuplicates();
  });
  $$("[data-i]").forEach((el) => {
    const p = d.pairs[+el.dataset.i];
    $$("button[data-act]", el).forEach((b) => (b.onclick = async () => {
      const act = b.dataset.act;
      if (act === "no") await api("POST", P("/duplicates/dismiss"), { a: p.a, b: p.b });
      else await api("POST", P("/duplicates/merge"), { a: p.a, b: p.b, keep: act === "keepa" ? p.a : p.b });
      el.remove();
    }));
  });
}

/* ------------------------------------------------------------ screening (ta / ft) */
async function viewScreen(stage) {
  const pid = S.project.id;
  const res = await api("GET", P(`/screen/next?stage=${stage}&order=${S.order}&exclude=${S.skip[stage].join(",")}`));
  const hist = await api("GET", P(`/screen/history?stage=${stage}&limit=15`));
  const r = res.ref;
  const reasons = S.project.exclusion_reasons;
  const pct = res.eligible ? Math.round((100 * res.done_by_me) / res.eligible) : 0;
  const toolbar = `<div class="panel"><div class="row">
    <b>${stage === "ta" ? "Title & abstract screening" : "Full-text screening"}</b>
    <span class="muted small">${res.done_by_me} screened by you · ${res.remaining_for_me} left for you · ${res.eligible} eligible</span>
    <span class="spacer"></span>
    <select id="ord" style="max-width:220px">${[["ml", "Order: most relevant first (ML)"], ["llm", "Order: Claude relevance"], ["random", "Order: random"], ["title", "Order: title"], ["year", "Order: year"]].concat(stage === "ta" ? [["stopcheck", "Order: stopping-check sample"]] : [])
      .map(([k, l]) => `<option value="${k}" ${S.order === k ? "selected" : ""}>${l}</option>`).join("")}</select>
    <button id="rerank" title="Retrain the relevance model on decisions made so far">↻ Re-rank</button>
    ${S.ai.llm_available && stage === "ta" ? `<button id="llm" title="Ask Claude to score the next 25 unscreened records against your criteria">✦ Claude score next 25</button>` : ""}
    <label class="small" style="margin:0;font-weight:400"><input type="checkbox" id="showai" ${S.showAI ? "checked" : ""}> show AI hints</label>
    <label class="small" style="margin:0;font-weight:400" title="Hide authors and journal names to reduce bias"><input type="checkbox" id="hidemeta" ${hideMeta() ? "checked" : ""}> hide authors &amp; journals</label>
    </div><div class="bar" style="margin-top:10px"><span style="width:${pct}%;background:var(--accent)"></span></div>
    ${S.project.reviewers_effective < S.project.reviewers_required ? `<p class="small" style="margin:10px 0 0">ℹ This review is set to ${S.project.reviewers_required} independent reviewers per record, but you are the only team member, so your decision moves each record on. Add a teammate in <a href="#/p/${pid}/settings">Settings</a> and records will also need their vote.</p>` : ""}
    ${stage === "ta" ? `<div id="absnote"></div><div id="stoppanel" style="margin-top:10px"></div>` : `<div class="row" style="margin-top:10px"><button id="oapdf" title="Look up legal open-access copies via OpenAlex${" "}(and Unpaywall if you saved a contact email) and attach them">Find open-access PDFs</button><span class="muted small">for records at full-text stage without a PDF</span></div><div id="oares"></div>`}</div>`;

  if (!r) {
    app.innerHTML = toolbar + `<div class="panel screen-card"><h2>Nothing left for you here 🎉</h2>
      <p class="muted">${stage === "ta" ? "Records pass to full-text screening once they are included or resolved." : S.project.review_type === "scoping_review" ? "Included sources of evidence appear in Data charting and the Evidence map." : "Included studies appear in Risk of bias and Data extraction."}
      Other reviewers may still be working; check <a href="#/p/${pid}/conflicts">Conflicts</a>.</p>
      ${S.skip[stage].length ? `<button id="unskip">Show ${S.skip[stage].length} skipped record(s) again</button>` : ""}</div>` + historyPanel(hist, stage);
    bindToolbar(stage);
    $("#unskip") && ($("#unskip").onclick = () => { S.skip[stage] = []; viewScreen(stage); });
    bindHistory(stage);
    return;
  }
  const meta = metaHTML(r);
  const aiBox = S.showAI && (r.ml_score != null || r.llm_score != null) ? `<div class="ai-box">
    ${r.ml_score != null ? `ML relevance <b>${Math.round(r.ml_score * 100)}</b>/100` : ""}
    ${r.llm_score != null ? ` · Claude <b>${Math.round(r.llm_score * 100)}</b>/100 suggests ${pill(r.llm_decision)} — ${esc(r.llm_reason)}` : ""}
    <span class="muted small"> (advisory only)</span></div>` : "";
  const card = `<div class="panel screen-card">
    <div class="title">${highlight(r.title)}</div><div class="muted small" id="smeta">${meta}</div>
    <div id="slabels" style="margin-top:8px"></div>
    ${aiBox}
    <div class="abstract" style="margin-top:12px">${highlight(r.abstract || "(no abstract available)")}</div>
    ${isSnippet(r.abstract) ? `<div class="row small" style="margin-top:8px"><span class="muted">${r.abstract ? "This looks like a shortened search-engine snippet." : "No abstract in the imported file."}</span>
      <button class="small" id="fullabs">Fetch full abstract</button></div>` : ""}
    ${r.keywords ? `<p class="small muted" style="margin-top:12px">Keywords: ${highlight(r.keywords)}</p>` : ""}
    <div class="decide">
      <div class="row"><select id="reason" style="max-width:320px"><option value="">${stage === "ft" ? "Exclusion reason (required to exclude)" : "Exclusion reason (optional)"}</option>
        ${reasons.map((x) => `<option>${esc(x)}</option>`).join("")}</select>
        <input id="note" placeholder="Note (optional, visible to adjudicator)"></div>
      <div class="row" style="margin-top:10px">
        <button class="inc" data-d="include">Include<kbd>I</kbd></button>
        ${stage === "ta" ? `<button class="may" data-d="maybe">Maybe<kbd>M</kbd></button>` : ""}
        <button class="exc" data-d="exclude">Exclude<kbd>E</kbd></button>
        <span class="spacer"></span><button id="skip">Skip<kbd>S</kbd></button>
        ${hist.length ? `<button id="undo">Undo last<kbd>U</kbd></button>` : ""}
        <span class="muted small">${stage === "ta" ? "1–9 picks an exclusion reason" : ""}</span>
      </div></div></div>`;
  const pdfPane = stage === "ft" ? `<div class="panel">${r.pdf_name
      ? `<div class="row"><b>${esc(r.pdf_name)}</b><span class="spacer"></span><a class="btn" target="_blank" href="${dl(`/refs/${r.id}/pdf`)}">Open in new tab</a><button id="rmpdf" class="danger">Remove</button></div>
         <iframe class="pdf" style="margin-top:8px" src="${dl(`/refs/${r.id}/pdf`)}"></iframe>`
      : `<h3>Full text</h3><p class="muted">No PDF yet. Upload one (text is extracted for search and AI-assisted extraction).</p>`}
      <form id="pdff" class="row" style="margin-top:8px"><input type="file" name="file" accept="application/pdf" required><button>Upload PDF</button></form>
      <p class="small muted">Can't obtain it? Exclude with reason “Full text not retrievable” — it's counted as “Reports not retrieved” in PRISMA.</p></div>` : "";

  app.innerHTML = toolbar + (stage === "ft" ? `<div class="split"><div>${card}</div><div>${pdfPane}</div></div>` : card) + historyPanel(hist, stage);
  bindToolbar(stage);
  bindShowMeta($("#smeta"), r);
  renderLabelRow($("#slabels"), r);
  enableTermPicker($(".screen-card"), () => {
    $(".screen-card .title").innerHTML = highlight(r.title);
    $(".screen-card .abstract").innerHTML = highlight(r.abstract || "(no abstract available)");
  });
  $("#fullabs") && ($("#fullabs").onclick = async () => {
    $("#fullabs").disabled = true; $("#fullabs").textContent = "Looking up…";
    const x = await api("POST", P("/abstracts/complete"), { ref_ids: [r.id] }).catch(() => null);
    if (x && x.updated) { S.skip[stage] = S.skip[stage].filter((i) => i !== r.id); toast("Full abstract added"); viewScreen(stage); }
    else { $("#fullabs").textContent = "Not found in PubMed or OpenAlex"; }
  });
  bindHistory(stage);

  const cast = async (decision) => {
    const reason = $("#reason").value, note = $("#note").value;
    if (stage === "ft" && decision === "exclude" && !reason) { toast("Choose an exclusion reason"); $("#reason").focus(); return; }
    await api("POST", P(`/refs/${r.id}/vote`), { stage, decision, reason: decision === "exclude" ? reason : "", note });
    S.votesSinceRank = (S.votesSinceRank || 0) + 1;
    if (stage === "ta" && S.votesSinceRank >= 10) {  // keep the relevance model fresh as decisions accumulate
      S.votesSinceRank = 0;
      await api("POST", P("/rank/ml")).catch(() => {});
    }
    viewScreen(stage);
  };
  $$("button[data-d]").forEach((b) => (b.onclick = () => cast(b.dataset.d)));
  $("#skip").onclick = () => { S.skip[stage].push(r.id); viewScreen(stage); };
  const undo = async () => {
    if (!hist.length) return;
    await api("DELETE", P(`/refs/${hist[0].ref_id}/vote?stage=${stage}`));
    S.skip[stage] = S.skip[stage].filter((x) => x !== hist[0].ref_id);
    toast("Undone: " + hist[0].title.slice(0, 60));
    viewScreen(stage);
  };
  $("#undo") && ($("#undo").onclick = undo);
  if ($("#pdff")) $("#pdff").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    await api("POST", P(`/refs/${r.id}/pdf`), fd, true);
    toast("PDF uploaded");
    viewScreen(stage);
  };
  if ($("#rmpdf")) $("#rmpdf").onclick = async () => { if (confirm("Remove this PDF?")) { await api("DELETE", P(`/refs/${r.id}/pdf`)); viewScreen(stage); } };
  document.onkeydown = (e) => {
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName) || e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key.toLowerCase();
    if (k === "i") cast("include");
    else if (k === "e") cast("exclude");
    else if (k === "m" && stage === "ta") cast("maybe");
    else if (k === "s") $("#skip").click();
    else if (k === "u") undo();
    else if (/^[1-9]$/.test(k) && reasons[+k - 1]) { $("#reason").value = reasons[+k - 1]; toast("Reason: " + reasons[+k - 1], 1200); }
    else return;
    e.preventDefault();
  };
}

function historyPanel(hist, stage) {
  if (!hist.length) return "";
  return `<div class="panel screen-card"><h3>Your recent decisions</h3><table>
    ${hist.map((h) => `<tr><td>${pill(h.decision)}</td><td>${esc(h.title)}<br><span class="muted small">${esc(h.reason || "")}</span></td>
    <td><button class="small" data-redo="${h.ref_id}">Change</button></td></tr>`).join("")}</table></div>`;
}
function bindHistory(stage) {
  $$("[data-redo]").forEach((b) => (b.onclick = async () => {
    await api("DELETE", P(`/refs/${b.dataset.redo}/vote?stage=${stage}`));
    // put it first in the queue by temporarily removing others' skip state
    S.skip[stage] = S.skip[stage].filter((x) => x !== +b.dataset.redo);
    toast("Vote removed — record returned to your queue");
    viewScreen(stage);
  }));
}
function bindToolbar(stage) {
  if (stage === "ta") { renderStopping($("#stoppanel")); renderAbstractNote($("#absnote"), () => viewScreen(stage)); }
  $("#oapdf") && ($("#oapdf").onclick = () => findOAPdfs($("#oapdf")));
  $("#ord").onchange = () => { S.order = $("#ord").value; localStorage.setItem("dq_order", S.order); viewScreen(stage); };
  $("#hidemeta").onchange = () => { localStorage.setItem("dq_hidemeta", $("#hidemeta").checked ? "1" : "0"); viewScreen(stage); };
  $("#showai").onchange = () => { S.showAI = $("#showai").checked; localStorage.setItem("dq_showai", S.showAI ? "1" : "0"); viewScreen(stage); };
  $("#rerank").onclick = async () => {
    const r = await api("POST", P("/rank/ml"));
    toast(`Re-ranked ${r.scored} records — ${r.mode}`, 4500);
    viewScreen(stage);
  };
  $("#llm") && ($("#llm").onclick = async (e) => {
    e.target.disabled = true; e.target.textContent = "Claude is reading…";
    try {
      const r = await api("POST", P("/rank/llm"), { limit: 25, order: S.order === "random" ? "random" : "ml" });
      toast(`Claude scored ${r.scored} records${r.failed ? `, ${r.failed} failed` : ""}`, 4000);
    } finally { viewScreen(stage); }
  });
}

/* ------------------------------------------------------------ conflicts */
async function viewConflicts() {
  const stage = new URLSearchParams(location.hash.split("?")[1] || "").get("stage") || "ta";
  let list;
  try { list = await api("GET", P(`/conflicts?stage=${stage}`)); }
  catch { app.innerHTML = `<div class="panel"><p>Blind mode is on: only project owners can view and resolve conflicts.</p></div>`; return; }
  const reasons = S.project.exclusion_reasons;
  app.innerHTML = `<div class="panel"><div class="row"><h2 style="margin:0">Conflicts</h2><span class="spacer"></span>
    <a class="btn ${stage === "ta" ? "primary" : ""}" href="#/p/${S.project.id}/conflicts?stage=ta">Title/abstract</a>
    <a class="btn ${stage === "ft" ? "primary" : ""}" href="#/p/${S.project.id}/conflicts?stage=ft">Full text</a></div>
    <p class="muted small">Records where reviewers disagree${stage === "ft" ? " or voted maybe" : ""}. ${isOwner() ? "As owner you make the final call." : "Only owners can resolve."}</p></div>
    ${list.length ? "" : `<div class="panel"><p>No conflicts at this stage.</p></div>`}
    ${list.map((r) => `<div class="panel" data-id="${r.id}"><div class="title" style="font-weight:600">${highlight(r.title)}</div>
      <div class="muted small">${esc(r.authors.split(";").slice(0, 3).join(";"))} · ${esc(r.journal)} ${esc(r.year)}</div>
      <details style="margin:8px 0"><summary class="small">Abstract</summary><div class="abstract">${highlight(r.abstract || "(none)")}</div></details>
      <table>${r.votes[stage].map((v) => `<tr><td style="width:180px">${esc(v.user)}</td><td>${pill(v.decision)}</td><td>${esc(v.reason)}</td><td class="muted">${esc(v.note)}</td></tr>`).join("")}</table>
      ${isOwner() ? `<div class="row" style="margin-top:10px">
        ${stage === "ft" ? `<select class="rs" style="max-width:300px"><option value="">Exclusion reason…</option>${reasons.map((x) => `<option>${esc(x)}</option>`).join("")}</select>` : ""}
        <button class="inc" data-res="include">Include</button><button class="exc" data-res="exclude">Exclude</button>
        ${stage === "ft" && r.pdf_name ? `<a class="btn" target="_blank" href="${dl(`/refs/${r.id}/pdf`)}">Open PDF</a>` : ""}</div>` : ""}</div>`).join("")}`;
  $$("[data-res]").forEach((b) => (b.onclick = async () => {
    const box = b.closest("[data-id]");
    const reason = $(".rs", box)?.value || "";
    await api("POST", P(`/refs/${box.dataset.id}/resolve`), { stage, decision: b.dataset.res, reason });
    box.remove();
    toast("Resolved");
  }));
}

/* ------------------------------------------------------------ risk of bias */
function tlClass(j) {
  const s = (j || "").toLowerCase();
  if (!s) return "na";
  if (/^(low|yes|★★?|good|high quality)$/.test(s) || s === "★") return "low";
  if (/critical/.test(s)) return "crit";
  if (/^(high|serious|no|no star|poor|low quality)$/.test(s)) return "high";
  if (/no information|unclear|can't tell/.test(s)) return "na";
  return "some";
}
const domLabel = (d) => (/^D\d+\b/.test(d.name) ? d.name.split(" ")[0] : d.key.toUpperCase());
const tlSym = { low: "+", some: "!", high: "−", crit: "×", na: "?" };

async function viewRob(selected) {
  const tpls = await api("GET", P("/rob/templates"));
  const key = S.robTpl && tpls.find((t) => t.key === S.robTpl) ? S.robTpl : tpls[0].key;
  S.robTpl = key;
  const ov = await api("GET", P(`/rob?template=${encodeURIComponent(key)}`));
  const t = ov.template;
  const pick = (rid) => ov.assessments.find((a) => a.ref_id === rid && a.user_id === 0) || ov.assessments.find((a) => a.ref_id === rid && a.user_id === S.user.id);
  app.innerHTML = `<div class="panel"><div class="row"><h2 style="margin:0">Risk of bias</h2><span class="spacer"></span>
    <select id="tpl" style="max-width:380px">${tpls.map((x) => `<option value="${esc(x.key)}" ${x.key === key ? "selected" : ""}>${esc(x.name)}</option>`).join("")}</select>
    ${isOwner() ? `<button id="newtpl">+ Custom tool</button>` : ""}</div>
    <p class="muted small">Included studies only. Summary shows the consensus judgment where one exists, otherwise yours. <span class="tl-legend">
    ${["low", "some", "high", "crit", "na"].map((c) => `<span><span class="tl ${c}">${tlSym[c]}</span></span>`).join("")}</span></p>
    ${ov.studies.length ? `<div class="scroll-x"><table><tr><th>Study</th>${t.domains.map((d) => `<th title="${esc(d.name)}">${esc(domLabel(d))}</th>`).join("")}<th>Overall</th><th>Reviewers</th></tr>
    ${ov.studies.map((s) => { const a = pick(s.id); const who = ov.assessments.filter((x) => x.ref_id === s.id).map((x) => x.reviewer);
      return `<tr class="click" data-id="${s.id}"><td><b>${esc(s.label)}</b><br><span class="muted small cell-trunc" style="display:inline-block">${esc(s.title)}</span></td>
      ${t.domains.map((d) => { const j = a?.answers[d.key]?.judgment; return `<td><span class="tl ${tlClass(j)}" title="${esc(j || "not assessed")}">${tlSym[tlClass(j)]}</span></td>`; }).join("")}
      <td>${a?.overall ? `<span class="tl ${tlClass(a.overall)}" title="${esc(a.overall)}">${tlSym[tlClass(a.overall)]}</span>` : ""}</td><td class="small">${esc(who.join(", "))}</td></tr>`; }).join("")}
    </table></div>
    <p class="small muted">${t.domains.map((d) => `<b>${esc(domLabel(d))}</b> ${esc(d.name.replace(/^D\d+\s+/, ""))}`).join(" · ")}</p>`
    : `<p class="muted">No included studies yet — finish full-text screening first.</p>`}</div><div id="robform"></div>`;
  $("#tpl").onchange = () => { S.robTpl = $("#tpl").value; viewRob(); };
  $("#newtpl") && ($("#newtpl").onclick = robTemplateForm);
  $$("tr[data-id]").forEach((tr) => (tr.onclick = () => robForm(ov, +tr.dataset.id)));
  if (selected) robForm(ov, selected);
}

function robForm(ov, rid) {
  const t = ov.template, s = ov.studies.find((x) => x.id === rid);
  const mine = ov.assessments.find((a) => a.ref_id === rid && a.user_id === S.user.id);
  const cons = ov.assessments.find((a) => a.ref_id === rid && a.user_id === 0);
  const others = ov.assessments.filter((a) => a.ref_id === rid && a.user_id !== S.user.id && a.user_id !== 0);
  const base = mine || cons;
  $("#robform").innerHTML = `<div class="panel"><div class="row"><h3 style="margin:0">${esc(s.label)} — ${esc(t.name)}</h3><span class="spacer"></span>
    ${s.has_pdf ? `<a class="btn" target="_blank" href="${dl(`/refs/${rid}/pdf`)}">Open PDF</a>` : ""}</div>
    <p class="muted small">${esc(s.title)}</p>
    <form id="rf">${t.domains.map((d) => `<div style="border-top:1px solid var(--line);padding:8px 0">
      <label style="margin-top:0">${esc(d.name)} ${d.hint ? `<span class="hint">— ${esc(d.hint)}</span>` : ""}</label>
      <div class="row"><select name="j_${d.key}" style="max-width:220px"><option value="">—</option>${t.judgments.map((j) => `<option ${base?.answers[d.key]?.judgment === j ? "selected" : ""}>${esc(j)}</option>`).join("")}</select>
      <input name="s_${d.key}" placeholder="Support for judgment (quote / page)" value="${esc(base?.answers[d.key]?.support || "")}"></div>
      ${others.concat(cons && mine ? [cons] : []).map((o) => o.answers[d.key]?.judgment ? `<div class="small muted">${esc(o.reviewer)}: <span class="tl ${tlClass(o.answers[d.key].judgment)}">${tlSym[tlClass(o.answers[d.key].judgment)]}</span> ${esc(o.answers[d.key].judgment)} ${esc(o.answers[d.key].support || "")}</div>` : "").join("")}
      </div>`).join("")}
      <label>Overall judgment</label><select name="overall" style="max-width:260px"><option value="">—</option>${t.overall.map((j) => `<option ${base?.overall === j ? "selected" : ""}>${esc(j)}</option>`).join("")}</select>
      <div class="row" style="margin-top:14px"><button class="primary" data-c="0">Save my assessment</button>
      ${isOwner() ? `<button data-c="1">Save as consensus</button>` : ""}</div></form></div>`;
  $("#robform").scrollIntoView({ behavior: "smooth" });
  $$("#rf button[data-c]").forEach((b) => (b.onclick = async (e) => {
    e.preventDefault();
    const fd = new FormData($("#rf"));
    const answers = {};
    t.domains.forEach((d) => (answers[d.key] = { judgment: fd.get("j_" + d.key), support: fd.get("s_" + d.key) }));
    await api("PUT", P(`/refs/${rid}/rob`), { template: t.key, answers, overall: fd.get("overall"), consensus: b.dataset.c === "1" });
    toast("Saved");
    viewRob(rid);
  }));
}

function robTemplateForm() {
  $("#robform").innerHTML = `<div class="panel"><h3>Custom appraisal tool</h3><form id="ctf">
    <label>Name</label><input name="name" required placeholder="e.g. AMSTAR 2">
    <label>Domains / items <span class="hint">one per line; optional hint after “|”</span></label><textarea name="domains" rows="6" placeholder="Sample frame appropriate? | Was the sample frame appropriate to address the target population?"></textarea>
    <label>Judgment options <span class="hint">comma-separated</span></label><input name="judgments" value="Yes, No, Unclear, Not applicable">
    <label>Overall options <span class="hint">comma-separated</span></label><input name="overall" value="Include, Exclude, Seek further info">
    <div class="row" style="margin-top:12px"><button class="primary">Create tool</button></div></form></div>`;
  $("#ctf").onsubmit = async (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    const domains = f.domains.split("\n").map((l) => l.split("|")).filter((x) => x[0].trim()).map(([n, h]) => ({ name: n.trim(), hint: (h || "").trim() }));
    const split = (s) => s.split(",").map((x) => x.trim()).filter(Boolean);
    const r = await api("POST", P("/rob/templates"), { name: f.name, domains, judgments: split(f.judgments), overall: split(f.overall) });
    S.robTpl = r.key;
    viewRob();
  };
}

/* ------------------------------------------------------------ data extraction */
async function viewExtraction(selected) {
  const [ov, aix] = await Promise.all([api("GET", P("/extraction")), api("GET", P("/extraction/ai")).catch(() => null)]);
  const F = ov.fields;
  ov.ai = Object.fromEntries((aix?.items || []).map((a) => [a.ref_id, a]));
  const pick = (rid) => ov.entries.find((e) => e.ref_id === rid && e.user_id === 0) || ov.entries.find((e) => e.ref_id === rid && e.user_id === S.user.id);
  const charting = S.project.review_type === "scoping_review";
  const aiVal = (rid, fid) => ov.ai[rid]?.data?.[fid]?.value ?? "";
  app.innerHTML = `<div class="panel"><div class="row"><h2 style="margin:0">${charting ? "Data charting" : "Data extraction"}</h2><span class="spacer"></span>
    <a class="btn" href="${dl("/export/extraction?fmt=csv")}">Export CSV</a><a class="btn" href="${dl("/export/extraction?fmt=xlsx")}">Export Excel</a>
    ${isOwner() ? `<button id="fm">Edit form</button>` : ""}</div>
    <p class="muted small">Table shows consensus values (✓) where they exist, otherwise yours, otherwise Claude's suggestions (<i>✦ italics</i>, not yet checked). Click a study to ${charting ? "chart" : "extract"} it.</p>
    ${F.length && ov.studies.length ? `<div id="aipanel"></div>` : ""}
    ${!F.length ? `<p>No fields defined yet. ${isOwner() ? `<button id="std">Add standard fields</button> (country, design, sample size, PICO, outcomes, results…) or <a href="#" id="fm2">build your own</a>.` : "Ask an owner to set up the extraction form."}</p>` : ""}
    ${F.length && ov.studies.length ? `<div class="scroll-x"><table><tr><th>Study</th><th>Status</th>${F.map((f) => `<th>${esc(f.name)}</th>`).join("")}</tr>
      ${ov.studies.map((s) => { const e = pick(s.id); const a = !e && ov.ai[s.id];
        const status = e?.user_id === 0 ? `<span class="pill include">consensus</span>` : e ? `<span class="pill maybe">yours</span>` : a ? `<span class="pill" title="Claude's values from the ${esc(a.source)}; open the study to check and save them">✦ to verify</span>` : `<span class="muted small">not started</span>`;
        return `<tr class="click" data-id="${s.id}"><td><b>${esc(s.label)}</b></td><td>${status}</td>
      ${F.map((f) => { const v = e ? e.data[f.id] ?? "" : aiVal(s.id, f.id); return `<td class="cell-trunc" title="${esc(v)}">${a && v ? `<i class="muted">✦ ${esc(v)}</i>` : esc(v)}</td>`; }).join("")}</tr>`; }).join("")}</table></div>`
      : F.length ? `<p class="muted">No included studies yet.</p>` : ""}</div><div id="xform"></div>`;
  $("#std") && ($("#std").onclick = async () => { await api("POST", P("/fields/template")); viewExtraction(); });
  [$("#fm"), $("#fm2")].forEach((b) => b && (b.onclick = (e) => { e.preventDefault(); fieldManager(F); }));
  $$("tr[data-id]").forEach((tr) => (tr.onclick = () => extractionForm(ov, +tr.dataset.id)));
  renderAIPanel($("#aipanel"), aix, () => viewExtraction());
  if (selected) extractionForm(ov, selected);
}

function fieldInput(f, val) {
  const v = esc(val ?? "");
  const n = `f_${f.id}`;
  if (f.ftype === "longtext") return `<textarea name="${n}" rows="3">${v}</textarea>`;
  if (f.ftype === "number") return `<input name="${n}" value="${v}" inputmode="decimal">`;
  if (f.ftype === "boolean") return `<select name="${n}"><option></option>${["Yes", "No", "NR"].map((o) => `<option ${val === o ? "selected" : ""}>${o}</option>`).join("")}</select>`;
  if (f.ftype === "select") return `<select name="${n}"><option></option>${[...f.options, "NR", "Other"].map((o) => `<option ${val === o ? "selected" : ""}>${esc(o)}</option>`).join("")}</select>`;
  return `<input name="${n}" value="${v}">`;
}

function extractionForm(ov, rid) {
  const s = ov.studies.find((x) => x.id === rid);
  const mine = ov.entries.find((e) => e.ref_id === rid && e.user_id === S.user.id);
  const cons = ov.entries.find((e) => e.ref_id === rid && e.user_id === 0);
  const others = ov.entries.filter((e) => e.ref_id === rid && e.user_id !== S.user.id);
  const base = mine || cons;
  const aiRec = ov.ai?.[rid];
  const aiFill = (f) => {  // Claude's value mapped onto the field's input type
    let v = aiRec?.data?.[f.id]?.value ?? "";
    if (f.ftype === "select" && v && !f.options.includes(v)) v = /^nr$/i.test(v) ? "NR" : "Other";
    if (f.ftype === "boolean" && v && !["Yes", "No", "NR"].includes(v)) v = "";
    return v;
  };
  const aiNote = (f) => { const a = aiRec?.data?.[f.id]; return a && a.value ? `✦ Claude (${esc(aiRec.source)}): <b>${esc(a.value)}</b>${a.evidence ? ` — “${esc(a.evidence)}”` : ""}` : ""; };
  $("#xform").innerHTML = `<div class="${s.has_pdf ? "split" : ""}"><div class="panel"><div class="row"><h3 style="margin:0">${esc(s.label)}</h3><span class="spacer"></span>
    ${S.ai.llm_available ? `<button id="aix">${aiRec ? "✦ Re-run Claude on this study" : "✦ Suggest with Claude"}</button>` : ""}</div>
    <p class="muted small">${esc(s.title)} ${s.doi ? `· doi:${esc(s.doi)}` : ""}</p>
    ${aiRec && !base ? `<div class="ai-box small">✦ Claude's values from the <b>${esc(aiRec.source)}</b> are filled in below. Check each one against the paper (quotes are shown under each field), correct anything wrong, then save. Nothing counts until you save.</div>` : ""}
    <form id="xf">${ov.fields.map((f) => `<label>${esc(f.name)} ${f.hint ? `<span class="hint">— ${esc(f.hint)}</span>` : ""}</label>
      ${fieldInput(f, base ? base.data[f.id] : aiFill(f))}<div class="evidence small" id="ev_${f.id}">${aiNote(f)}</div>
      ${others.filter((o) => o.data[f.id]).map((o) => `<div class="small muted">${esc(o.reviewer)}: ${esc(o.data[f.id])}</div>`).join("")}`).join("")}
    <div class="row" style="margin-top:14px"><button class="primary" data-c="0">${S.project.review_type === "scoping_review" ? "Save my charting" : "Save my extraction"}</button>
      ${isOwner() ? `<button data-c="1">Save as consensus</button>` : ""}</div></form></div>
    ${s.has_pdf ? `<div class="panel"><iframe class="pdf" src="${dl(`/refs/${rid}/pdf`)}"></iframe></div>` : ""}</div>`;
  $("#xform").scrollIntoView({ behavior: "smooth" });
  $$("#xf button[data-c]").forEach((b) => (b.onclick = async (e) => {
    e.preventDefault();
    const fd = new FormData($("#xf"));
    const data = {};
    ov.fields.forEach((f) => (data[f.id] = (fd.get("f_" + f.id) || "").trim()));
    await api("PUT", P(`/refs/${rid}/extraction`), { data, consensus: b.dataset.c === "1" });
    toast("Saved");
    viewExtraction(rid);
  }));
  $("#aix") && ($("#aix").onclick = async (e) => {
    e.target.disabled = true; e.target.textContent = "Reading…";
    try {
      const r = await api("POST", P(`/refs/${rid}/extraction/ai`));
      ov.ai[rid] = { data: r.suggestions, source: r.source };
      ov.fields.forEach((f) => {
        const sug = r.suggestions[f.id];
        if (!sug) return;
        const el = $(`[name="f_${f.id}"]`);
        if (el && !el.value) {
          if (el.tagName === "SELECT" && ![...el.options].some((o) => o.text === sug.value)) el.value = /^nr$/i.test(sug.value) ? "NR" : "Other";
          else el.value = sug.value;
        }
        $(`#ev_${f.id}`).textContent = `AI (${r.source}): ${sug.value}${sug.evidence ? ` — “${sug.evidence}”` : ""}`;
      });
      toast("Suggestions filled into empty fields — check each against the paper before saving", 4500);
    } finally { e.target.disabled = false; e.target.textContent = "✦ Suggest with AI"; }
  });
}

function fieldManager(F) {
  $("#xform").innerHTML = `<div class="panel"><h3>Extraction form</h3>
    <table><tr><th>Field</th><th>Type</th><th>Options (select)</th><th>Hint</th><th></th></tr>
    ${F.map((f) => `<tr data-f="${f.id}"><td><input class="fn" value="${esc(f.name)}"></td>
      <td><select class="ft">${["text", "longtext", "number", "select", "boolean"].map((t) => `<option ${f.ftype === t ? "selected" : ""}>${t}</option>`).join("")}</select></td>
      <td><input class="fo" value="${esc(f.options.join(", "))}"></td><td><input class="fh" value="${esc(f.hint)}"></td>
      <td class="row"><button class="small fs">Save</button><button class="small danger fd">✕</button></td></tr>`).join("")}
    <tr><td><input id="nn" placeholder="New field name, e.g. Mean age"></td><td><select id="nt">${["text", "longtext", "number", "select", "boolean"].map((t) => `<option>${t}</option>`).join("")}</select></td>
      <td><input id="no" placeholder="comma-separated"></td><td><input id="nh"></td><td><button class="primary" id="add">Add</button></td></tr></table>
    <p class="row"><button id="std2">Add standard fields</button><button id="done">Done</button></p></div>`;
  const opts = (s) => s.split(",").map((x) => x.trim()).filter(Boolean);
  $("#add").onclick = async () => {
    if (!$("#nn").value.trim()) return;
    await api("POST", P("/fields"), { name: $("#nn").value, ftype: $("#nt").value, options: opts($("#no").value), hint: $("#nh").value });
    fieldManager(await api("GET", P("/fields")));
  };
  $$("tr[data-f]").forEach((tr) => {
    const id = tr.dataset.f;
    $(".fs", tr).onclick = async () => { await api("PATCH", P(`/fields/${id}`), { name: $(".fn", tr).value, ftype: $(".ft", tr).value, options: opts($(".fo", tr).value), hint: $(".fh", tr).value }); toast("Saved"); };
    $(".fd", tr).onclick = async () => { if (confirm("Delete this field? Extracted values for it will no longer be shown.")) { await api("DELETE", P(`/fields/${id}`)); fieldManager(await api("GET", P("/fields"))); } };
  });
  $("#std2").onclick = async () => { await api("POST", P("/fields/template")); fieldManager(await api("GET", P("/fields"))); };
  $("#done").onclick = () => viewExtraction();
}

/* ------------------------------------------------------------ PRISMA */
function prismaSVG(d) {
  const ex = d.extra || {};
  const scr = d.reporting === "PRISMA-ScR", Rp = scr ? "Full-text sources" : "Reports", rp = scr ? "full-text sources" : "reports";
  const W = 900, colL = 110, colR = 520, bw = 340, lh = 17, pad = 10;
  const boxes = [];
  const box = (x, y, lines, bold0 = false) => {
    const h = lines.length * lh + pad * 2;
    boxes.push({ x, y, w: bw, h, lines, bold0 });
    return { x, y, w: bw, h };
  };
  const wrap = (s, n = 46) => { const out = []; let cur = ""; for (const w of String(s).split(" ")) { if ((cur + " " + w).trim().length > n) { out.push(cur); cur = w; } else cur = (cur + " " + w).trim(); } if (cur) out.push(cur); return out; };
  const srcLines = ["Records identified from:"];
  d.databases.forEach((s) => srcLines.push(`  ${s.name} (n = ${s.n})`));
  const totalDb = d.databases.reduce((a, s) => a + s.n, 0);
  if (d.databases.length > 1 || !d.databases.length) srcLines.push(`  Databases total (n = ${totalDb})`);
  srcLines.push(`  Registers (n = ${d.registers.reduce((a, s) => a + s.n, 0)})`);
  d.other_sources.forEach((s) => srcLines.push(`  ${s.name} (n = ${s.n})`));
  const autom = +ex.automation_ineligible || 0, otherRm = +ex.other_removed || 0;
  let y = 20;
  const a1 = box(colL, y, srcLines.flatMap((l) => wrap(l)));
  const a2 = box(colR, y, ["Records removed before screening:", `  Duplicate records (n = ${d.duplicates_removed})`,
    `  Marked ineligible by automation tools (n = ${autom})`, `  Removed for other reasons (n = ${otherRm})`]);
  y += Math.max(a1.h, a2.h) + 40;
  const screened = d.screened - autom - otherRm;
  const b1 = box(colL, y, [`Records screened (n = ${screened})`].concat(d.ta_pending ? [`  awaiting decision (n = ${d.ta_pending})`] : []));
  const b2 = box(colR, y, [`Records excluded (n = ${d.ta_excluded})`]);
  y += Math.max(b1.h, b2.h) + 40;
  const c1 = box(colL, y, [`${Rp} sought for retrieval (n = ${d.sought})`]);
  const c2 = box(colR, y, [`${Rp} not retrieved (n = ${d.not_retrieved})`]);
  y += Math.max(c1.h, c2.h) + 40;
  const exLines = [`${Rp} excluded:`].concat(d.ft_excluded.flatMap((e) => wrap(`  ${e.reason} (n = ${e.n})`)));
  if (!d.ft_excluded.length) exLines.push("  (none yet)");
  const d1 = box(colL, y, [`${Rp} assessed for eligibility (n = ${d.assessed})`].concat(d.ft_pending ? [`  awaiting decision (n = ${d.ft_pending})`] : []));
  const d2 = box(colR, y, exLines);
  y += Math.max(d1.h, d2.h) + 40;
  const reports = ex.reports_included !== undefined && ex.reports_included !== "" ? ex.reports_included : d.included;
  const studies = ex.studies_included !== undefined && ex.studies_included !== "" ? ex.studies_included : d.included;
  const e1 = box(colL, y, scr ? [`Sources of evidence included (n = ${studies})`].concat(+reports !== +studies ? [`Reports of included sources (n = ${reports})`] : []) : [`Studies included in review (n = ${studies})`, `Reports of included studies (n = ${reports})`]);
  e1.h = boxes[boxes.length - 1].h = Math.max(e1.h, 90);
  y += e1.h + 20;
  const arrows = [[a1, b1, "v"], [b1, c1, "v"], [c1, d1, "v"], [d1, e1, "v"], [a1, a2, "h"], [b1, b2, "h"], [c1, c2, "h"], [d1, d2, "h"]];
  const phases = [["Identification", 20, a1.y + Math.max(a1.h, a2.h)], ["Screening", b1.y, d1.y + Math.max(d1.h, d2.h)], ["Included", e1.y, e1.y + e1.h]];
  const T = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${y}" width="${W}" height="${y}" font-family="Arial, Helvetica, sans-serif" font-size="13">
  <defs><marker id="ah" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8 z" fill="#333"/></marker></defs>
  <rect width="100%" height="100%" fill="#fff"/>
  ${phases.map(([n, y0, y1]) => `<rect x="20" y="${y0}" width="60" height="${y1 - y0}" rx="6" fill="#a9c4e8"/><text transform="translate(55 ${(y0 + y1) / 2}) rotate(-90)" text-anchor="middle" font-weight="bold" fill="#1d2433">${n}</text>`).join("")}
  ${boxes.map((b) => `<rect x="${b.x}" y="${b.y}" width="${b.w}" height="${b.h}" fill="#fff" stroke="#333"/>${b.lines.map((l, i) => `<text x="${b.x + pad}" y="${b.y + pad + 13 + i * lh}" fill="#111" xml:space="preserve">${T(l)}</text>`).join("")}`).join("")}
  ${arrows.map(([f, t, dir]) => dir === "v" ? `<line x1="${f.x + f.w / 2}" y1="${f.y + f.h}" x2="${t.x + t.w / 2}" y2="${t.y - 2}" stroke="#333" stroke-width="1.5" marker-end="url(#ah)"/>`
    : `<line x1="${f.x + f.w}" y1="${f.y + Math.min(f.h, t.h) / 2}" x2="${t.x - 2}" y2="${f.y + Math.min(f.h, t.h) / 2}" stroke="#333" stroke-width="1.5" marker-end="url(#ah)"/>`).join("")}
  </svg>`;
}

async function viewPrisma() {
  const d = await api("GET", P("/prisma"));
  const ex = d.extra || {};
  const svg = prismaSVG(d);
  app.innerHTML = `<div class="panel"><div class="row"><h2 style="margin:0">${d.reporting === "PRISMA-ScR" ? "PRISMA-ScR flow diagram (selection of sources of evidence)" : "PRISMA 2020 flow diagram"}</h2><span class="spacer"></span>
    <button id="dsvg">Download SVG</button><button id="dpng">Download PNG</button><a class="btn" href="${dl("/export/prisma?fmt=csv")}">Counts (CSV)</a></div>
    <p class="muted small">Counts update live from imports, de-duplication and screening decisions. Full-text exclusions use the reviewers' reasons; “${esc("Full text not retrievable")}” is counted as not retrieved.</p>
    <div class="prisma-wrap">${svg}</div></div>
    <div class="panel"><h3>Manual adjustments</h3>${isOwner() ? `<form id="pxf" class="grid g4">
      <div><label>Marked ineligible by automation tools</label><input name="automation_ineligible" type="number" min="0" value="${esc(ex.automation_ineligible ?? "")}"></div>
      <div><label>Removed for other reasons</label><input name="other_removed" type="number" min="0" value="${esc(ex.other_removed ?? "")}"></div>
      <div><label>Studies included (if ≠ reports)</label><input name="studies_included" type="number" min="0" value="${esc(ex.studies_included ?? "")}"></div>
      <div><label>Reports of included studies</label><input name="reports_included" type="number" min="0" value="${esc(ex.reports_included ?? "")}"></div>
      <div><button class="primary" style="margin-top:30px">Save</button></div></form>` : `<p class="muted">Owners can adjust these.</p>`}</div>`;
  const blob = () => new Blob([svg], { type: "image/svg+xml" });
  const save = (b, name) => { const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = name; a.click(); };
  $("#dsvg").onclick = () => save(blob(), "prisma_flow.svg");
  $("#dpng").onclick = () => {
    const img = new Image();
    img.onload = () => { const c = document.createElement("canvas"); c.width = img.width * 2; c.height = img.height * 2; const g = c.getContext("2d"); g.scale(2, 2); g.drawImage(img, 0, 0); c.toBlob((b) => save(b, "prisma_flow.png")); };
    img.src = URL.createObjectURL(blob());
  };
  $("#pxf") && ($("#pxf").onsubmit = async (e) => {
    e.preventDefault();
    const extra = {};
    for (const [k, v] of new FormData(e.target)) if (v !== "") extra[k] = +v;
    await api("PATCH", `/api/projects/${S.project.id}`, { prisma_extra: extra });
    S.project.prisma_extra = extra;
    viewPrisma();
  });
}

/* ------------------------------------------------------------ export */
function viewExport() {
  const item = (title, desc, links) => `<div class="panel"><h3>${title}</h3><p class="muted small">${desc}</p><div class="row">${links.map(([l, h]) => `<a class="btn" href="${dl(h)}">${l}</a>`).join("")}</div></div>`;
  app.innerHTML = `<div class="grid g2">
    ${item("Complete workbook", "One Excel file with flow-diagram counts, screening decisions, extraction, appraisal, meta-analysis, GRADE and the reporting checklist.", [["Excel (.xlsx)", "/export/workbook"]])}
    ${item("Screening log", "Every unique record with title/abstract and full-text status, each reviewer's votes and reasons, and AI scores.", [["CSV", "/export/screening?fmt=csv"], ["Excel", "/export/screening?fmt=xlsx"]])}
    ${item("Data extraction table", "One row per study per reviewer (plus consensus rows).", [["CSV", "/export/extraction?fmt=csv"], ["Excel", "/export/extraction?fmt=xlsx"], ["Consensus only (CSV)", "/export/extraction?fmt=csv&consensus_only=true"], ["Consensus only (Excel)", "/export/extraction?fmt=xlsx&consensus_only=true"]])}
    ${item("Risk of bias", "Long format: study × reviewer × domain with judgment and support.", [["CSV", "/export/rob?fmt=csv"], ["Excel", "/export/rob?fmt=xlsx"]])}
    ${item("PRISMA counts", "Numbers for every box of the PRISMA 2020 flow diagram.", [["CSV", "/export/prisma?fmt=csv"], ["Excel", "/export/prisma?fmt=xlsx"]])}
    ${S.project.method.modules.meta !== "off" ? item("Meta-analysis", "Study-level data and effects with pooled results for every analysis; R (meta/metafor) and Stata scripts are on the Meta-analysis tab.", [["CSV", "/export/meta?fmt=csv"], ["Excel", "/export/meta?fmt=xlsx"]]) : ""}
    ${S.project.method.modules.grade !== "off" ? item("GRADE summary of findings", "Certainty of evidence per outcome with reasons for rating down or up.", [["CSV", "/export/grade?fmt=csv"], ["Excel", "/export/grade?fmt=xlsx"]]) : ""}
    ${item(`${esc(S.project.method.reporting)} checklist`, "Reporting checklist with status and manuscript location for each item.", [["CSV", "/export/reporting?fmt=csv"], ["Excel", "/export/reporting?fmt=xlsx"]])}
    ${item("Included studies", "References of included studies for your reference manager.", [["RIS", "/export/included.ris"]])}
  </div>`;
}

/* ------------------------------------------------------------ settings */
