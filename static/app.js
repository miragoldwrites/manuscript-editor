/* Manuscript Editor — front end (no build step) */
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const words = (t) => (String(t).match(/\b[\w'’-]+\b/g) || []).length;
const fmt = (n) => Number(n || 0).toLocaleString();
const when = (ts) => new Date(ts * 1000).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

const S = {
  meta: null, settings: null, project: null, chapterId: null, chapter: null,
  dirty: false, sel: { start: 0, end: 0 }, steamMode: "expand", running: null, splitDraft: null,
};

async function api(path, opts = {}) {
  const o = { ...opts, headers: { ...(opts.headers || {}) } };
  if (o.body && !(o.body instanceof FormData) && typeof o.body !== "string") {
    o.body = JSON.stringify(o.body);
    o.headers["Content-Type"] = "application/json";
  }
  const r = await fetch(path, o);
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail || msg; } catch {}
    throw new Error(msg);
  }
  const ct = r.headers.get("content-type") || "";
  return ct.includes("json") ? r.json() : r;
}

function toast(msg, err = false, ms = 3600) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast" + (err ? " err" : "");
  t.hidden = false;
  clearTimeout(toast._t);
  toast._t = setTimeout(() => (t.hidden = true), ms);
}
const fail = (e) => toast(e.message || String(e), true, 7000);

/* In-app yes/no and text questions (browser pop-ups can be blocked, which made buttons do nothing). */
function ask(message, { okLabel = "OK", input = null } = {}) {
  return new Promise((resolve) => {
    const m = $("#modalAsk");
    $("#askMsg").textContent = message;
    const inp = $("#askInput");
    inp.hidden = input === null;
    inp.value = input ?? "";
    $("#askOk").textContent = okLabel;
    m.hidden = false;
    setTimeout(() => (input !== null ? inp.select() : $("#askOk").focus()), 30);
    const done = (v) => { m.hidden = true; m.onclick = null; $("#askOk").onclick = null; inp.onkeydown = null; document.removeEventListener("keydown", esc_); resolve(v); };
    const esc_ = (e) => { if (e.key === "Escape") done(input !== null ? null : false); };
    document.addEventListener("keydown", esc_);
    $("#askOk").onclick = () => done(input !== null ? inp.value : true);
    inp.onkeydown = (e) => { if (e.key === "Enter") done(inp.value); };
    m.onclick = (e) => { if (e.target === m || e.target.closest("[data-ask-cancel]")) done(input !== null ? null : false); };
  });
}
const askText = (message, value = "") => ask(message, { input: value, okLabel: "Save" });

function show(view) {
  for (const v of ["viewHome", "viewSplit", "viewWork"]) $("#" + v).hidden = v !== view;
  const inProj = view === "viewWork";
  $("#btnBible").hidden = !inProj;
  $("#btnReimport").hidden = !inProj;
  $("#exportWrap").hidden = !inProj;
  $("#projName").textContent = inProj && S.project ? S.project.name : "";
}

/* ---------------- theme ---------------- */
function setTheme(t) {
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem("wf-theme", t); } catch {}
}
const THEMES = ["vscode", "dark", "light", "forge"];
const THEME_NAMES = { vscode: "VS Code dark", dark: "Warm dark", light: "Light", forge: "The Forge 🔥" };
try { setTheme(localStorage.getItem("wf-theme") || "vscode"); } catch { setTheme("vscode"); }
$("#btnTheme").onclick = () => {
  const t = THEMES[(THEMES.indexOf(document.documentElement.dataset.theme) + 1) % THEMES.length];
  setTheme(t);
  toast(t === "forge" ? "Theme: The Forge 🔥  The fire's lit." : `Theme: ${THEME_NAMES[t]}`);
};
const isForge = () => document.documentElement.dataset.theme === "forge";

/* The Forge's running commentary while a pass works (only shown in that theme) */
const FORGE_LINES = {
  line_edit: ["Hammering each line into shape…", "Grinding off the rough edges…", "Checking the edge against the light…"],
  copy_edit: ["Checking every rivet…", "Tightening loose bolts in the grammar…", "Polishing out the scratches…"],
  ai_isms: ["Skimming the slag off the prose…", "Melting down stock phrases…", "Tossing the scrap metal…"],
  transitions: ["Welding the scenes together…", "Smoothing the seams…"],
  intrusion: ["Tempering the narrator…", "Hammering the story back into the moment…"],
  grammar: ["Straightening bent modifiers…", "Truing up crooked sentences…"],
  expand: ["Drawing out the metal…", "Folding in more steel…", "Stretching it without thinning it…"],
  dramatize: ["Pumping the bellows…", "Turning the summary into sparks…"],
  dev_notes: ["Inspecting the blade…", "Testing the balance…", "Looking for cracks in the steel…"],
  custom: ["Working your order at the anvil…", "Following the smith's instructions…"],
  steam: ["Stoking the fire…", "Raising the heat…", "Working it while it's red-hot…"],
  summary: ["Stamping the maker's mark…", "Taking notes by the forge…"],
};
const FORGE_ALWAYS = ["Sparks flying…", "Heating the chapter in the forge…", "The smith is hard at work…", "Keeping the coals hot…"];
function forgeCommentary(task) {
  const el = $("#streamFlavor");
  if (!el) return () => {};
  const lines = (FORGE_LINES[task] || []).concat(FORGE_ALWAYS);
  let n = 0;
  const say = () => { el.textContent = isForge() ? lines[n++ % lines.length] : ""; };
  say();
  const id = setInterval(say, 6500);
  return () => { clearInterval(id); el.textContent = ""; };
}

/* ---------------- dropdowns & modals ---------------- */
document.addEventListener("click", (e) => {
  const dd = e.target.closest(".dropdown");
  $$(".dropdown.open").forEach((d) => d !== dd && d.classList.remove("open"));
  if (dd && e.target.closest("button") && e.target.closest("button").parentElement === dd) dd.classList.toggle("open");
  else if (dd && e.target.closest(".menu a")) dd.classList.remove("open");
});
$$(".modal").forEach((m) => {
  m.addEventListener("click", (e) => { if (e.target === m || e.target.closest("[data-close]")) m.hidden = true; });
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") $$(".modal").forEach((m) => (m.hidden = true));
  if ((e.metaKey || e.ctrlKey) && e.key === "s" && !$("#viewWork").hidden) { e.preventDefault(); saveChapter(); }
});

/* ---------------- home ---------------- */
async function loadHome() {
  show("viewHome");
  S.project = null;
  const [list, loc] = await Promise.all([api("/api/projects"), api("/api/data-location")]);
  $("#dataLoc").textContent = `Your projects are saved in ${loc.path.replace(/^\/Users\/[^/]+/, "~")}. Closing Terminal or updating the app never removes them. App version: ${loc.version}.`;
  if (loc.recovered && !loadHome._told) { loadHome._told = true; toast(`Brought over ${loc.recovered} project${loc.recovered === 1 ? "" : "s"} from an older copy of the app.`, false, 7000); }
  const el = $("#projectList");
  if (!list.length) { el.innerHTML = `<p class="muted">No projects yet. Import a manuscript to start.</p>`; return; }
  el.innerHTML = list.map((p) => `
    <div class="proj-item" data-id="${p.id}">
      <div><div class="nm">${esc(p.name)}</div>
      <div class="muted small">${p.chapters} chapters · ${fmt(p.words)} words · ${when(p.updated)}</div></div>
      <button class="ghost small del" data-del="${p.id}" title="Delete project">✕</button>
    </div>`).join("");
  $$(".proj-item", el).forEach((it) => it.onclick = async (e) => {
    const del = e.target.closest("[data-del]");
    if (del) {
      e.stopPropagation();
      if (!(await ask("Delete this project? It moves to the app's data/trash folder."))) return;
      await api(`/api/projects/${del.dataset.del}`, { method: "DELETE" }).catch(fail);
      return loadHome();
    }
    openProject(it.dataset.id);
  });
}
$("#btnNewEmpty").onclick = () => {
  $("#newBookName").value = "";
  $("#modalNewBook").hidden = false;
  setTimeout(() => $("#newBookName").focus(), 50);
};
$("#newBookName").addEventListener("keydown", (e) => { if (e.key === "Enter") $("#btnNewBookGo").click(); });
$("#btnNewBookGo").onclick = async () => {
  const name = $("#newBookName").value.trim();
  if (!name) return toast("Give the book a name first.", true);
  $("#modalNewBook").hidden = true;
  try {
    const p = await api("/api/projects", { method: "POST", body: { name: name.trim(), empty: true } });
    await openProject(p.id);
    $("#modalBible").hidden = false;
    fillBible();
    toast("Empty book ready. Type or paste Chapter 1, and use the + between chapters to add more.");
  } catch (e) { fail(e); }
};
$("#homeLink").onclick = async () => { if (await leaveChapterOk()) loadHome(); };
$("#btnRepetition").onclick = async () => {
  if (S.running) return toast("A pass is still running. Let it finish (or stop it) first, so its work isn't lost.", true, 6000);
  if (await leaveChapterOk()) location.href = "/repetition";
};

/* Coming from the Repetition Report: open that chapter with the line selected. */
async function openFromReport() {
  let to = null;
  try { to = JSON.parse(sessionStorage.getItem("repetition-open")); sessionStorage.removeItem("repetition-open"); } catch {}
  if (!to) return;
  await openProject(to.pid);
  if (S.chapterId !== to.cid) await openChapter(to.cid);
  // same length after straightening quotes, so positions still fit the real text
  const plain = (s) => s.replace(/['‘’ʼ]/g, "’");
  const ed = $("#editor"), text = plain(ed.value);
  let at = text.indexOf(plain(to.before + to.match));
  if (at >= 0) at += to.before.length; else at = text.indexOf(plain(to.match));
  if (at < 0 || $("#editorWrap").hidden) return;
  ed.focus();
  ed.setSelectionRange(at, at);
  ed.blur(); ed.focus(); // makes the browser scroll to the cursor
  ed.setSelectionRange(at, at + to.match.length);
}

$("#splitMode").onchange = () => ($("#targetWrap").hidden = $("#splitMode").value !== "length");
const drop = $("#drop");
drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
drop.addEventListener("dragleave", () => drop.classList.remove("over"));
drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("over"); if (e.dataTransfer.files[0]) importFile(e.dataTransfer.files[0]); });
$("#fileInput").onchange = (e) => e.target.files[0] && importFile(e.target.files[0]);

async function importFile(file) {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("mode", $("#splitMode").value);
  fd.append("target_words", $("#targetWords").value || "3000");
  try {
    toast("Reading " + file.name + "…");
    const r = await api("/api/split", { method: "POST", body: fd });
    S.splitDraft = r;
    $("#newProjName").value = r.name;
    renderSplit();
    show("viewSplit");
  } catch (e) { fail(e); }
  $("#fileInput").value = "";
}

/* ---------------- split review ---------------- */
function renderSplit() {
  const chs = S.splitDraft.chapters;
  const total = chs.reduce((a, c) => a + words(c.text), 0);
  const warn = S.splitDraft.warning;
  $("#splitSummary").innerHTML = (warn ? `<div class="warn" style="border:1px solid #f48771;border-radius:6px;padding:8px 10px;margin-bottom:8px">⚠ ${esc(warn)}</div>` : "") +
    esc(`${chs.length} ${warn ? "sections" : "chapters"} found · ${fmt(total)} words. Rename, merge, split or delete before creating the project.`);
  const sizes = chs.map((c) => words(c.text)).sort((a, b) => a - b);
  const median = sizes[Math.floor(sizes.length / 2)] || 0;
  const tooBig = (w) => chs.length > 2 && w > Math.max(median * 2, 4000);
  $("#splitList").innerHTML = chs.map((c, i) => {
    const w = words(c.text);
    const big = tooBig(w);
    return `<div class="split-item ${w < 300 ? "tiny" : ""} ${big ? "big" : ""}" data-i="${i}">
      <div class="num">${i + 1}</div>
      <div>
        <div class="fields"><input value="${esc(c.title)}" data-f="title"><input class="pov" value="${esc(c.pov)}" placeholder="POV" data-f="pov"></div>
        <div class="preview">${esc(c.text.slice(0, 320))}</div>
        <div class="muted small" style="margin-top:4px">${fmt(w)} words${w < 300 ? " · short: front matter or a missed split?" : ""}${big ? ` · <span class="bignote">much longer than the others: may be more than one chapter</span>` : ""} · <a class="link" data-a="read">Read full chapter</a></div>
      </div>
      <div class="acts">
        ${big ? `<button class="small" data-a="find">Find chapters inside</button>` : ""}
        <button class="ghost small" data-a="split">Split…</button>
        <button class="ghost small" data-a="merge" ${i === chs.length - 1 ? "disabled" : ""}>Merge with next</button>
        <button class="ghost small danger" data-a="del">Delete</button>
      </div>
    </div>`;
  }).join("");
  $$(".split-item input").forEach((inp) => inp.oninput = () => {
    const i = +inp.closest(".split-item").dataset.i;
    chs[i][inp.dataset.f] = inp.value;
  });
  $$(".split-item [data-a]").forEach((b) => b.onclick = async () => {
    const i = +b.closest(".split-item").dataset.i;
    const a = b.dataset.a;
    if (a === "read") {
      $("#readTitle").textContent = chs[i].title;
      $("#readHint").hidden = false;
      $("#readBody").innerHTML = chs[i].text.split(/\n\s*\n/).map((p) =>
        `<p class="read-para">${esc(p)}${p.length <= 120 ? `<button class="ghost small mark-head" data-head="${esc(p)}">This is a chapter heading</button>` : ""}</p>`).join("");
      $$("#readBody [data-head]").forEach((b) => b.onclick = () => resplitByExample(b.dataset.head));
      $("#modalRead").hidden = false;
      $("#readBody").scrollTop = 0;
    } else if (a === "find") {
      findInside(i);
    } else if (a === "merge") {
      chs[i].text = chs[i].text + "\n\n" + chs[i + 1].text;
      chs.splice(i + 1, 1);
      renderSplit();
    } else if (a === "del") {
      if (chs.length === 1) return toast("Keep at least one chapter.", true);
      if (words(chs[i].text) > 300 && !(await ask(`Delete "${chs[i].title}" (${fmt(words(chs[i].text))} words)?`))) return;
      chs.splice(i, 1);
      renderSplit();
    } else if (a === "split") {
      openParaSplit(chs[i].text, (k) => {
        const paras = chs[i].text.split(/\n\s*\n/);
        const first = paras.slice(0, k).join("\n\n"), second = paras.slice(k).join("\n\n");
        chs[i].text = first;
        chs.splice(i + 1, 0, { title: `${chs[i].title} (part 2)`, pov: chs[i].pov, text: second });
        renderSplit();
      });
    }
  });
}

async function resplitByExample(example) {
  try {
    const r = await api("/api/split/by-example", { method: "POST", body: { example, chapters: S.splitDraft.chapters } });
    S.splitDraft.chapters = r.chapters.map(({ title, pov, text }) => ({ title, pov, text }));
    S.splitDraft.warning = "";
    $("#modalRead").hidden = true;
    renderSplit();
    toast(`Found ${r.found} headings written like “${example.slice(0, 40)}” and re-split the book. Check the list below.`);
  } catch (e) { fail(e); }
}

async function findInside(i) {
  const chs = S.splitDraft.chapters;
  let r;
  try { r = await api("/api/split/find-inside", { method: "POST", body: { text: chs[i].text } }); } catch (e) { return fail(e); }
  if (!r.candidates.length) {
    return toast("No heading-like lines inside this one. Use Split… to cut it by hand, or Read full chapter → This is a chapter heading.", true);
  }
  $("#findList").innerHTML = r.candidates.map((c, n) =>
    `<label class="find-row"><input type="checkbox" data-n="${n}" ${c.strong ? "checked" : ""}><span><b>${esc(c.text)}</b><br><span class="why">${esc(c.reason)} · paragraph ${c.index + 1}</span></span></label>`).join("");
  $("#btnApplyFind").onclick = () => {
    const picks = $$("#findList input:checked").map((b) => r.candidates[+b.dataset.n]).sort((a, b) => a.index - b.index);
    if (!picks.length) return toast("Tick at least one line.", true);
    const paras = chs[i].text.split(/\n\s*\n/);
    const pieces = [{ title: chs[i].title, pov: chs[i].pov, text: paras.slice(0, picks[0].index).join("\n\n") }];
    picks.forEach((p, n) => {
      const end = n + 1 < picks.length ? picks[n + 1].index : paras.length;
      pieces.push({ title: p.text, pov: "", text: paras.slice(p.index + 1, end).join("\n\n") });
    });
    chs.splice(i, 1, ...pieces.filter((x, n) => n === 0 || x.text.trim()));
    $("#modalFindInside").hidden = true;
    renderSplit();
    toast(`Split into ${pieces.length} chapters.`);
  };
  $("#modalFindInside").hidden = false;
}

function openParaSplit(text, onPick) {
  const paras = text.split(/\n\s*\n/);
  const el = $("#splitParas");
  el.innerHTML = paras.map((p, k) => (k ? `<div class="cut" data-k="${k}"></div>` : "") + `<p>${esc(p)}</p>`).join("");
  $$(".cut", el).forEach((c) => c.onclick = () => { $("#modalSplitPara").hidden = true; onPick(+c.dataset.k); });
  $("#modalSplitPara").hidden = false;
}

$("#btnCancelSplit").onclick = () => { S.splitDraft = null; loadHome(); };
$("#btnCreateProject").onclick = async () => {
  try {
    const p = await api("/api/projects", { method: "POST", body: { name: $("#newProjName").value.trim() || "Untitled", chapters: S.splitDraft.chapters } });
    S.splitDraft = null;
    await openProject(p.id);
    $("#modalBible").hidden = false;
    fillBible();
    toast("Project created. Fill in the story bible so every pass knows the book.");
  } catch (e) { fail(e); }
};

/* ---------------- project & chapters ---------------- */
async function openProject(id) {
  S.project = await api(`/api/projects/${id}`);
  show("viewWork");
  renderChapterList();
  const first = S.project.chapters.find((c) => c.title !== "Front Matter") || S.project.chapters[0];
  await openChapter(first.id);
  updateModelLines();
  updateHeat();
  queueRec("edit");
}

function renderChapterList() {
  const p = S.project;
  $("#totalWords").textContent = fmt(p.chapters.reduce((a, c) => a + (c.words || 0), 0)) + " words";
  $("#chapterList").innerHTML = `<div class="ins" data-ins-start title="Add a chapter at the start"></div>` + p.chapters.map((c) => `
    <div draggable="true" class="ch-item ${c.id === S.chapterId ? "on" : ""} ${S.running && S.running.cid === c.id ? "running" : ""}" data-id="${c.id}" title="${esc(c.title)}">
      <span class="t">${esc(c.title || "Untitled")}</span>
      ${S.queue && S.queue.has(c.id) ? `<span class="queued" title="Queued">queued</span>` : ""}
      ${c.has_proposal ? `<span class="badge prop" title="Suggestions waiting"></span>` : ""}
      ${c.has_notes ? `<span class="badge notes" title="Has notes"></span>` : ""}
      ${c.summary ? `<span class="badge summ" title="Summarized"></span>` : ""}
      <span class="w">${fmt(c.words)}</span>
    </div><div class="ins" data-ins-after="${c.id}" title="Add a chapter here"></div>`).join("");
  $$("#chapterList .ins").forEach((z) => z.onclick = () => {
    if (z.dataset.insStart !== undefined) openAdd("start", null);
    else openAdd("after", z.dataset.insAfter);
  });
  // drag to reorder
  let dragId = null;
  $$("#chapterList .ch-item").forEach((it) => {
    it.addEventListener("dragstart", (e) => { dragId = it.dataset.id; it.classList.add("dragging"); e.dataTransfer.effectAllowed = "move"; });
    it.addEventListener("dragend", () => { it.classList.remove("dragging"); $$(".ch-item").forEach((x) => x.classList.remove("drop-above", "drop-below")); });
    it.addEventListener("dragover", (e) => {
      if (!dragId || dragId === it.dataset.id) return;
      e.preventDefault();
      const r = it.getBoundingClientRect(), above = e.clientY < r.top + r.height / 2;
      it.classList.toggle("drop-above", above); it.classList.toggle("drop-below", !above);
    });
    it.addEventListener("dragleave", () => it.classList.remove("drop-above", "drop-below"));
    it.addEventListener("drop", async (e) => {
      e.preventDefault();
      const above = it.classList.contains("drop-above");
      it.classList.remove("drop-above", "drop-below");
      if (!dragId || dragId === it.dataset.id) return;
      const ids = S.project.chapters.map((c) => c.id).filter((x) => x !== dragId);
      ids.splice(ids.indexOf(it.dataset.id) + (above ? 0 : 1), 0, dragId);
      dragId = null;
      try { S.project = await api(`/api/projects/${S.project.id}/order`, { method: "PUT", body: { ids } }); renderChapterList(); }
      catch (err) { fail(err); }
    });
  });
  $$(".ch-item").forEach((it) => it.onclick = async () => { if (it.dataset.id !== S.chapterId && await leaveChapterOk()) openChapter(it.dataset.id); });
}

async function leaveChapterOk() {
  if (!S.dirty) return true;
  await saveChapter();
  return true;
}

async function openChapter(cid, data) {
  S.chapterId = cid;
  const d = data || await api(`/api/projects/${S.project.id}/chapters/${cid}`);
  S.chapter = d;
  const i = S.project.chapters.findIndex((c) => c.id === cid);
  if (i >= 0) S.project.chapters[i] = d.chapter;
  $("#chTitle").value = d.chapter.title;
  $("#chPov").value = d.chapter.pov || "";
  $("#editor").value = d.text;
  S.dirty = false;
  S.sel = { start: 0, end: 0 };
  setSaveState("");
  $("#chWords").textContent = fmt(words(d.text)) + " words";
  $("#summaryText").value = d.chapter.summary || "";
  renderReview();
  renderNotes();
  renderVersions();
  renderChapterList();
  updateSelInfo();
}

function setSaveState(s) { $("#saveState").textContent = s; }

$("#editor").addEventListener("input", () => {
  S.dirty = true;
  setSaveState("Unsaved");
  $("#chWords").textContent = fmt(words($("#editor").value)) + " words";
  clearTimeout(S._autosave);
  S._autosave = setTimeout(saveChapter, 2500);
});
for (const ev of ["select", "keyup", "mouseup", "focus"]) {
  $("#editor").addEventListener(ev, () => {
    const ed = $("#editor");
    S.sel = { start: ed.selectionStart, end: ed.selectionEnd };
    updateSelInfo();
  });
}

async function saveChapter() {
  clearTimeout(S._autosave);
  if (!S.chapterId) return;
  const body = {};
  const ch = S.chapter.chapter;
  if ($("#chTitle").value !== ch.title) body.title = $("#chTitle").value;
  if ($("#chPov").value !== (ch.pov || "")) body.pov = $("#chPov").value;
  if (S.dirty) body.text = $("#editor").value;
  if (!Object.keys(body).length) return;
  try {
    setSaveState("Saving…");
    const d = await api(`/api/projects/${S.project.id}/chapters/${S.chapterId}`, { method: "PUT", body });
    S.chapter = d;
    const i = S.project.chapters.findIndex((c) => c.id === S.chapterId);
    S.project.chapters[i] = d.chapter;
    S.dirty = false;
    setSaveState("Saved");
    renderChapterList();
    renderVersions();
    if (d.proposal) renderReview();
  } catch (e) { setSaveState("Not saved"); fail(e); }
}
$("#chTitle").onchange = saveChapter;
$("#chPov").onchange = saveChapter;

/* chapter menu */
$("#mSplit").onclick = async () => {
  await saveChapter();
  try {
    const r = await api(`/api/projects/${S.project.id}/chapters/${S.chapterId}/split`, { method: "POST", body: { offset: S.sel.start } });
    S.project = r.project;
    await openChapter(S.chapterId);
    toast("Split. The second half is now the next chapter.");
  } catch (e) { fail(e); }
};
$("#mMerge").onclick = async () => {
  await saveChapter();
  const i = S.project.chapters.findIndex((c) => c.id === S.chapterId);
  const next = S.project.chapters[i + 1];
  if (!next) return toast("This is the last chapter.", true);
  if (!(await ask(`Merge "${next.title}" into this chapter?`))) return;
  try { S.project = await api(`/api/projects/${S.project.id}/chapters/${S.chapterId}/merge-next`, { method: "POST" }); await openChapter(S.chapterId); }
  catch (e) { fail(e); }
};
$("#mAdd").onclick = () => openAdd("after", S.chapterId);
$("#mAddBefore").onclick = () => openAdd("before", S.chapterId);
async function move(delta) {
  const ids = S.project.chapters.map((c) => c.id);
  const i = ids.indexOf(S.chapterId), j = i + delta;
  if (j < 0 || j >= ids.length) return;
  [ids[i], ids[j]] = [ids[j], ids[i]];
  try { S.project = await api(`/api/projects/${S.project.id}/order`, { method: "PUT", body: { ids } }); renderChapterList(); }
  catch (e) { fail(e); }
}
$("#mUp").onclick = () => move(-1);
$("#mDown").onclick = () => move(1);
$("#mDelete").onclick = async () => {
  if (!(await ask(`Delete "${S.chapter.chapter.title}"? It moves to the app's trash folder.`))) return;
  try {
    const i = S.project.chapters.findIndex((c) => c.id === S.chapterId);
    S.project = await api(`/api/projects/${S.project.id}/chapters/${S.chapterId}`, { method: "DELETE" });
    S.dirty = false;
    await openChapter(S.project.chapters[Math.max(0, i - 1)].id);
  } catch (e) { fail(e); }
};

/* ---------------- add chapters anywhere ---------------- */
let ADD = { pos: "end", ref: null, mode: "empty", fileChapters: null };
function openAdd(pos, ref) {
  ADD = { pos, ref, mode: "empty", fileChapters: null };
  const refCh = ref && S.project.chapters.find((c) => c.id === ref);
  $("#addWhere").textContent = pos === "start" ? "New chapters go at the start of the book."
    : pos === "before" && refCh ? `New chapters go right before “${refCh.title}”.`
    : pos === "after" && refCh ? `New chapters go right after “${refCh.title}”.` : "New chapters go at the end of the book.";
  const n = S.project.chapters.length + 1;
  $("#addTitle").value = `Chapter ${n}`; $("#addPov").value = ""; $("#addText").value = "";
  $("#addFile").value = ""; $("#addFileInfo").textContent = ""; $("#addOneChapter").checked = false;
  setAddMode("empty");
  $("#modalAdd").hidden = false;
  setTimeout(() => $("#addTitle").select(), 50);
}
function setAddMode(m) {
  ADD.mode = m;
  $$("#addMode button").forEach((b) => b.classList.toggle("on", b.dataset.mode === m));
  $("#addSingle").hidden = m === "file";
  $("#addPasteWrap").hidden = m !== "paste";
  $("#addFileWrap").hidden = m !== "file";
}
$$("#addMode button").forEach((b) => b.onclick = () => setAddMode(b.dataset.mode));
async function readAddFile() {
  const f = $("#addFile").files[0];
  ADD.fileChapters = null;
  if (!f) return;
  const fd = new FormData();
  fd.append("file", f); fd.append("mode", "auto"); fd.append("target_words", "3000");
  $("#addFileInfo").textContent = "Reading…";
  try {
    const r = await api("/api/split", { method: "POST", body: fd });
    let chs = r.chapters;
    if ($("#addOneChapter").checked || chs.length === 1) {
      chs = [{ title: chs.length === 1 && chs[0].title !== "Chapter 1" ? chs[0].title : r.name, pov: chs[0].pov || "", text: chs.map((c) => (c.title && chs.length > 1 ? c.title + "\n\n" : "") + c.text).join("\n\n") }];
    }
    ADD.fileChapters = chs;
    $("#addFileInfo").innerHTML = `Found ${chs.length} chapter${chs.length === 1 ? "" : "s"}: ` + chs.slice(0, 8).map((c) => `<b>${esc(c.title)}</b> (${fmt(words(c.text))})`).join(", ") + (chs.length > 8 ? "…" : "");
  } catch (e) { $("#addFileInfo").innerHTML = `<span class="warn">${esc(e.message)}</span>`; }
}
$("#addFile").onchange = readAddFile;
$("#addOneChapter").onchange = readAddFile;
$("#btnAddGo").onclick = async () => {
  let chapters;
  if (ADD.mode === "file") {
    if (!ADD.fileChapters) return toast("Choose a file first.", true);
    chapters = ADD.fileChapters;
  } else {
    if (ADD.mode === "paste" && !$("#addText").value.trim()) return toast("Paste the chapter text first.", true);
    chapters = [{ title: $("#addTitle").value.trim() || "New chapter", pov: $("#addPov").value.trim(), text: ADD.mode === "paste" ? $("#addText").value : "" }];
  }
  await saveChapter();
  try {
    const r = await api(`/api/projects/${S.project.id}/insert`, { method: "POST", body: { position: ADD.pos, ref: ADD.ref, chapters } });
    S.project = r.project;
    $("#modalAdd").hidden = true;
    await openChapter(r.new_ids[0]);
    toast(`Added ${chapters.length} chapter${chapters.length === 1 ? "" : "s"}.`);
  } catch (e) { fail(e); }
};
$("#btnAddEnd").onclick = () => openAdd("end", null);

/* ---------------- update from a revised manuscript ---------------- */
$("#btnReimport").onclick = async () => { await saveChapter(); $("#reFile").value = ""; $("#reReport").innerHTML = ""; $("#modalReimport").hidden = false; };
$("#btnReGo").onclick = async () => {
  const f = $("#reFile").files[0];
  if (!f) return toast("Choose the revised manuscript first.", true);
  const fd = new FormData();
  fd.append("file", f); fd.append("mode", "auto"); fd.append("target_words", "3000");
  $("#reReport").textContent = "Reading and matching chapters…";
  try {
    const sp = await api("/api/split", { method: "POST", body: fd });
    const mode = $$('input[name="reMode"]').find((x) => x.checked).value;
    const r = await api(`/api/projects/${S.project.id}/reimport`, { method: "POST", body: { chapters: sp.chapters, mode } });
    S.project = r.project;
    const rp = r.report;
    const li = (label, arr) => arr.length ? `<li><b>${label} (${arr.length}):</b> ${arr.map(esc).join(", ")}</li>` : "";
    $("#reReport").innerHTML = `<ul class="report">${li(mode === "review" ? "Changes waiting for your review" : "Updated", rp.updated)}${li("Added", rp.added)}${li("No changes", rp.unchanged)}${li("Only in this project (left alone)", rp.untouched)}</ul>`
      + (mode === "review" && rp.updated.length ? `<p class="muted">Chapters with an orange dot have the new text waiting. Open each one to accept or reject the changes.</p>` : "");
    renderChapterList();
    await openChapter(S.chapterId && S.project.chapters.some((c) => c.id === S.chapterId) ? S.chapterId : S.project.chapters[0].id);
  } catch (e) { $("#reReport").innerHTML = `<span class="warn">${esc(e.message)}</span>`; }
};

/* ---------------- tabs ---------------- */
$$("#tabs button").forEach((b) => b.onclick = () => {
  $$("#tabs button").forEach((x) => x.classList.toggle("on", x === b));
  $$(".tab").forEach((t) => (t.hidden = t.dataset.pane !== b.dataset.tab));
  if (b.dataset.tab === "edit" || b.dataset.tab === "steam") queueRec(b.dataset.tab);
});
function openTab(name) { $(`#tabs button[data-tab="${name}"]`).click(); }

/* ---------------- quotes ---------------- */
async function quotesChapter(style) {
  if (!S.chapterId) return;
  await saveChapter();
  if (S.chapter.proposal && !(await ask("This chapter already has suggestions waiting. Replace them with the quote conversion?"))) return;
  try {
    const d = await api(`/api/projects/${S.project.id}/chapters/${S.chapterId}/quotes`, { method: "POST", body: { style } });
    await openChapter(S.chapterId, d);
    toast(`Every quote made ${style}. Review the changes, then apply.`);
  } catch (e) { fail(e); }
}
$("#btnQuotesCurly").onclick = () => quotesChapter("curly");
$("#btnQuotesStraight").onclick = () => quotesChapter("straight");
$("#btnQuotesBook").onclick = async () => {
  const style = await ask("Convert quotes in every chapter? Each changed chapter gets suggestions to review. Chapters that already have suggestions waiting are skipped. Type curly or straight:", { okLabel: "Convert", input: "curly" });
  if (!style) return;
  const st = String(style).trim().toLowerCase();
  if (!["curly", "straight"].includes(st)) return toast("Type curly or straight.", true);
  await saveChapter();
  try {
    const r = await api(`/api/projects/${S.project.id}/quotes`, { method: "POST", body: { style: st } });
    await openProject(S.project.id);
    toast(`${r.changed} chapter${r.changed === 1 ? "" : "s"} now have ${st}-quote suggestions to review${r.skipped ? ` (${r.skipped} skipped: suggestions already waiting)` : ""}.`, false, 8000);
  } catch (e) { fail(e); }
};

/* ---------------- model lines ---------------- */
function providerName(id) {
  if (id === "local") {
    const pr = S.meta.local_presets[S.settings.local.preset];
    return pr ? pr.name : "Local";
  }
  const c = S.meta.cloud.find((x) => x.id === id);
  return c ? c.name : id;
}
function routeLine(task) {
  const r = S.settings.routing[task];
  if (!r.model) return `<span class="warn">No model chosen.</span> <a class="link" data-open-settings>Choose one</a>`;
  return `Model: <b>${esc(providerName(r.provider))} · ${esc(r.model)}</b> <a class="link" data-open-settings>change</a>`;
}
function updateModelLines() {
  if (!S.settings) return;
  $("#editModel").innerHTML = routeLine("edit");
  $("#steamModel").innerHTML = routeLine("steam");
  $("#summModel").innerHTML = routeLine("summary");
  $$("[data-open-settings]").forEach((a) => (a.onclick = openSettings));
}

/* ---------------- edit tab ---------------- */
function fillPassSelects() {
  const opts = Object.entries(S.meta.passes).map(([k, v]) => `<option value="${k}">${esc(v.label)}</option>`).join("");
  $("#passSel").innerHTML = opts;
  $("#batchPass").innerHTML = opts + `<option value="steam">Steam: whole chapter</option>`;
}
$("#passSel").addEventListener("change", () => queueRec("edit"));
$("#passSel").onchange = () => ($("#instrHint").textContent = $("#passSel").value === "custom" ? "(required: this is the whole pass)" : "(optional, added to this pass)");
$("#btnRunEdit").onclick = async () => {
  const pass = $("#passSel").value;
  if (pass === "custom" && !$("#customInstr").value.trim()) return toast("Write the instruction first.", true);
  await runTask({ task: pass, instruction: $("#customInstr").value }, S.meta.passes[pass].label);
};

/* ---------------- steam tab ---------------- */
$$("#steamMode button").forEach((b) => b.onclick = () => {
  $$("#steamMode button").forEach((x) => x.classList.toggle("on", x === b));
  S.steamMode = b.dataset.mode;
  updateSelInfo();
  queueRec("steam");
});
function heatCeiling() { return +(S.project?.bible?.heat_ceiling || 5); }
function updateHeat() {
  const h = $("#heat");
  h.max = heatCeiling();
  if (+h.value > heatCeiling()) h.value = heatCeiling();
  const lv = S.meta.heat_levels[h.value];
  $("#heatVal").textContent = `${h.value} · ${lv.name}`;
  $("#heatDesc").textContent = lv.desc + (heatCeiling() < 5 ? ` (This book's ceiling is ${heatCeiling()}.)` : "");
}
$("#heat").oninput = () => { updateHeat(); queueRec("steam"); };
function updateSelInfo() {
  const el = $("#selInfo");
  const t = $("#editor").value;
  if (S.steamMode === "expand") {
    const s = t.slice(S.sel.start, S.sel.end);
    el.innerHTML = s.trim()
      ? `Selected ${fmt(words(s))} words: “${esc(s.trim().slice(0, 110))}${s.length > 110 ? "…" : ""}”`
      : `Select a passage in the chapter to expand it.`;
  } else if (S.steamMode === "insert") {
    const before = t.slice(Math.max(0, S.sel.start - 90), S.sel.start).trim();
    el.innerHTML = S.sel.start ? `New passage goes after: “…${esc(before)}”` : `Click in the chapter where the new passage should go.`;
  } else el.textContent = "The whole chapter is revised; you review every change.";
}
$("#btnRunSteam").onclick = async () => {
  const t = $("#editor").value;
  let { start, end } = S.sel;
  if (S.steamMode === "expand" && !t.slice(start, end).trim()) return toast("Select the passage to expand first.", true);
  if (S.steamMode === "expand") {
    // widen to whole paragraphs so no sentence fragments are left behind
    while (end > start && /\s/.test(t[end - 1])) end--;
    const a = t.lastIndexOf("\n\n", start);
    start = a < 0 ? 0 : a + 2;
    const b = t.indexOf("\n\n", end);
    end = b < 0 ? t.length : b;
  }
  if (S.steamMode === "insert") {
    // snap the insertion point to the nearest paragraph break
    const a = t.lastIndexOf("\n\n", start), b = t.indexOf("\n\n", start);
    start = end = [a, b].filter((x) => x >= 0).sort((x, y) => Math.abs(x - start) - Math.abs(y - start))[0] ?? t.length;
  }
  await runTask({
    task: "steam",
    steam: { mode: S.steamMode, heat: +$("#heat").value, direction: $("#steamDir").value, target_words: +$("#steamWords").value || 0, sel_start: start, sel_end: end },
  }, "Steam · " + S.meta.heat_levels[$("#heat").value].name, { start, end, mode: S.steamMode });
};

/* ---------------- running a task ---------------- */
function cleanOutput(t) {
  let s = String(t);
  s = s.replace(/<think>[\s\S]*?(<\/think>|$)/g, "");
  s = s.replace(/^\s*```[a-z]*\n?|\n?```\s*$/g, "");
  s = s.replace(/^\s*(?:CHAPTER TEXT|PART TEXT|SELECTED PASSAGE|STORY BIBLE|PREVIOUS CHAPTER SUMMARY|POV character|CHAPTER|TEXT (?:BEFORE|AFTER)[^:\n]*)\s*:.*$/gm, "");
  s = s.replace(/^\s*(?:<<<|>>>)\s*$/gm, "");
  s = s.replace(/\n\n\[\[TRUNCATED\]\]\s*$/, "");
  s = s.replace(/^(here is|here's)[^\n]{0,120}:\s*\n/i, "");
  return s.replace(/\r\n/g, "\n").replace(/\n{3,}/g, "\n\n").trim();
}

async function streamTask(payload, onText, onLog) {
  const ctrl = new AbortController();
  S.running = { ...S.running, ctrl };
  const r = await fetch("/api/generate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload), signal: ctrl.signal });
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail; } catch {} throw new Error(m); }
  const reader = r.body.getReader();
  const dec = new TextDecoder();
  let buf = "", text = "", model = "", truncated = false, final = false;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let nl;
    while ((nl = buf.indexOf("\n")) >= 0) {
      const line = buf.slice(0, nl); buf = buf.slice(nl + 1);
      if (!line.trim()) continue;
      const ev = JSON.parse(line);
      if (ev.t === "chunk") { text += ev.v; onText && onText(text); }
      else if (ev.t === "final") { text = ev.v; final = true; }
      else if (ev.t === "model") model = ev.v;
      else if (ev.t === "log") onLog && onLog(ev.v);
      else if (ev.t === "error") throw new Error(ev.v);
    }
  }
  if (!final && text.includes("[[TRUNCATED]]")) truncated = true;
  return { text, model, truncated };
}

async function runTask(payload, label, steamCtx) {
  if (S.running) return toast("Wait for the current job to finish (or stop it).", true);
  await saveChapter();
  if (S.chapter.proposal && !(await ask("This chapter already has suggestions waiting. Replace them with a new run?"))) return;
  const pid = S.project.id, cid = S.chapterId;
  const kind = payload.task === "summary" ? "summary" : payload.task === "steam" ? "rewrite" : S.meta.passes[payload.task].kind;
  const baseText = $("#editor").value;
  S.running = { cid };
  renderChapterList();
  const panel = $("#stream"), body = $("#streamBody");
  panel.hidden = false;
  $("#streamTitle").textContent = label + " · " + S.chapter.chapter.title;
  body.textContent = "";
  const t0 = Date.now();
  const tick = setInterval(() => ($("#streamMeta").textContent = `${Math.round((Date.now() - t0) / 1000)}s`), 1000);
  const stopCommentary = forgeCommentary(payload.task);
  try {
    const { text, model, truncated } = await streamTask({ project_id: pid, chapter_id: cid, ...payload },
      (t) => { body.textContent = t; body.scrollTop = body.scrollHeight; },
      (m) => { body.textContent += (body.textContent ? "\n" : "") + "· " + m; });
    const out = cleanOutput(text);
    if (!out) throw new Error("The model returned nothing, even after the app raised its token budget automatically. It is most likely declining this content; try a different model for this pass (Settings → Model routing).");
    let d;
    if (kind === "notes") {
      d = await api(`/api/projects/${pid}/chapters/${cid}/notes`, { method: "POST", body: { label, model, text: out } });
    } else if (kind === "summary") {
      d = await api(`/api/projects/${pid}/chapters/${cid}`, { method: "PUT", body: { summary: out } });
    } else {
      let proposed = out;
      if (steamCtx && steamCtx.mode !== "chapter") {
        const before = baseText.slice(0, steamCtx.start).replace(/\s+$/, "");
        const after = baseText.slice(steamCtx.end).replace(/^\s+/, "");
        proposed = [before, out, after].filter(Boolean).join("\n\n");
      } else if (payload.task === "steam" && words(out) < words(baseText)) {
        if (!(await ask(`Steam came back SHORTER (${fmt(words(out))} words vs your ${fmt(words(baseText))}). That usually means the model is too small for a whole-chapter pass. Review it anyway?`))) throw new Error("Discarded a short reply.");
      } else if (words(out) < words(baseText) * 0.6) {
        if (!(await ask(`The model returned ${fmt(words(out))} words for a ${fmt(words(baseText))}-word chapter, so it may have cut or summarized. Review the result anyway?`))) throw new Error("Discarded a short reply.");
      }
      d = await api(`/api/projects/${pid}/chapters/${cid}/proposal`, { method: "POST", body: { proposed, label, model } });
    }
    if (truncated) toast("The model hit its output limit, so the end may be missing. Raise Max tokens or use a model with a longer output.", true, 9000);
    if (S.chapterId === cid) {
      await openChapter(cid, d);
      if (kind === "notes") openTab("notes");
      if (kind === "summary") toast(isForge() ? "Summary stamped and saved." : "Summary saved.");
      else if (isForge()) toast(kind === "notes" ? "Fresh off the anvil: your notes are ready." : "Forged! Your changes are cooling on the anvil. Review them below.");
    } else {
      const i = S.project.chapters.findIndex((c) => c.id === cid);
      S.project.chapters[i] = d.chapter;
      toast(`${label} finished for “${d.chapter.title}”.`);
    }
    panel.hidden = true;
  } catch (e) {
    if (e.name === "AbortError") { toast("Stopped."); panel.hidden = true; }
    else { body.textContent += "\n\n⚠ " + e.message; fail(e); }
  } finally {
    clearInterval(tick);
    stopCommentary();
    S.running = null;
    renderChapterList();
  }
}
$("#btnStop").onclick = () => { if (S.running?.ctrl) S.running.ctrl.abort(); else $("#stream").hidden = true; };

/* ---------------- review / diff ---------------- */
function renderReview() {
  const prop = S.chapter.proposal;
  $("#editorWrap").hidden = !!prop;
  $("#reviewWrap").hidden = !prop;
  if (!prop) return;
  $("#revLabel").textContent = prop.label;
  const st = prop.stats;
  const delta = st.new_words - st.old_words;
  $("#revMeta").textContent = `${prop.model ? prop.model + " · " : ""}${st.changed} change${st.changed === 1 ? "" : "s"} · ${fmt(st.old_words)} → ${fmt(st.new_words)} words (${delta >= 0 ? "+" : ""}${fmt(delta)})`;
  $("#revStale").hidden = !prop.stale;
  const flags = prop.flags || [];
  const fl = $("#revFlags");
  fl.hidden = !flags.length;
  if (flags.length) {
    const total = flags.reduce((a, f) => a + f.count, 0);
    fl.innerHTML = `⚠ The model added ${total} stock phrase${total === 1 ? "" : "s"}: ` +
      flags.map((f) => `<mark class="aiism">${esc(f.phrase)}</mark>${f.count > 1 ? " ×" + f.count : ""}`).join(", ");
  }
  const nn = prop.new_names || [];
  if (nn.length) {
    fl.hidden = false;
    fl.innerHTML = (flags.length ? fl.innerHTML + "<br>" : "") +
      `⚠ New names or places that aren't in the original or the story bible: ${nn.map((w) => `<mark class="aiism">${esc(w)}</mark>`).join(", ")}. Check that the scene didn't wander.`;
  }
  const flagRe = flags.length ? new RegExp("(" + flags.map((f) => f.phrase.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).sort((a, b) => b.length - a.length).join("|") + ")", "gi") : null;
  const markAI = (html) => flagRe ? html.replace(flagRe, '<mark class="aiism">$1</mark>') : html;
  $("#revApply").disabled = !!prop.stale;
  const html = [];
  for (const h of prop.hunks) {
    if (h.type === "equal") {
      if (h.old.length > 4) {
        html.push(`<div class="para eq">${esc(h.old[0])}</div>`);
        html.push(`<div class="collapsed" data-expand="${h.id}">… ${h.old.length - 2} unchanged paragraphs …</div>`);
        html.push(`<div class="para eq">${esc(h.old[h.old.length - 1])}</div>`);
      } else h.old.forEach((p) => html.push(`<div class="para eq">${esc(p)}</div>`));
      continue;
    }
    let body;
    if (h.type === "replace") body = h.words.map(([op, t]) => op === "=" ? esc(t) : op === "-" ? `<del>${esc(t)}</del>` : `<ins>${markAI(esc(t))}</ins>`).join("");
    else if (h.type === "insert") body = `<ins>${markAI(esc(h.new.join("\n\n")))}</ins>`;
    else body = `<del>${esc(h.old.join("\n\n"))}</del>`;
    const kind = { replace: "Changed", insert: "Added", delete: "Removed" }[h.type];
    html.push(`<div class="hunk" data-h="${h.id}"><input type="checkbox" checked><div class="kind">${kind}</div><div class="txt">${body}</div></div>`);
  }
  $("#diff").innerHTML = html.join("");
  $$("#diff .hunk input").forEach((c) => c.onchange = () => c.closest(".hunk").classList.toggle("off", !c.checked));
  $$("#diff [data-expand]").forEach((el) => el.onclick = () => {
    const h = prop.hunks[+el.dataset.expand];
    el.outerHTML = h.old.slice(1, -1).map((p) => `<div class="para eq">${esc(p)}</div>`).join("");
  });
}
$("#revAllOn").onclick = () => $$("#diff .hunk input").forEach((c) => { c.checked = true; c.onchange(); });
$("#revAllOff").onclick = () => $$("#diff .hunk input").forEach((c) => { c.checked = false; c.onchange(); });
$("#revDiscard").onclick = async () => {
  try { await openChapter(S.chapterId, await api(`/api/projects/${S.project.id}/chapters/${S.chapterId}/proposal`, { method: "DELETE" })); }
  catch (e) { fail(e); }
};
$("#revApply").onclick = async () => {
  const boxes = $$("#diff .hunk input");
  const accepted = boxes.filter((c) => c.checked).map((c) => +c.closest(".hunk").dataset.h);
  const all = accepted.length === boxes.length;
  try {
    const d = await api(`/api/projects/${S.project.id}/chapters/${S.chapterId}/proposal/apply`, { method: "POST", body: { accepted: all ? "all" : accepted } });
    await openChapter(S.chapterId, d);
    toast(`Applied ${accepted.length} of ${boxes.length} changes. The previous text is in History.`);
  } catch (e) { fail(e); }
};

/* ---------------- notes ---------------- */
function md(src) {
  const lines = esc(src).split("\n");
  let out = "", list = null;
  const close = () => { if (list) { out += `</${list}>`; list = null; } };
  const inline = (s) => s.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/(^|[^*])\*(?!\s)(.+?)\*(?!\*)/g, "$1<i>$2</i>");
  for (const l of lines) {
    let m;
    if ((m = l.match(/^\s*#{1,4}\s+(.*)/))) { close(); out += `<h4>${inline(m[1])}</h4>`; }
    else if ((m = l.match(/^\s*[-*•]\s+(.*)/))) { if (list !== "ul") { close(); out += "<ul>"; list = "ul"; } out += `<li>${inline(m[1])}</li>`; }
    else if ((m = l.match(/^\s*\d+[.)]\s+(.*)/))) { if (list !== "ol") { close(); out += "<ol>"; list = "ol"; } out += `<li>${inline(m[1])}</li>`; }
    else if (!l.trim()) close();
    else { close(); out += `<p>${inline(l)}</p>`; }
  }
  close();
  return out;
}
function renderNotes() {
  const notes = S.chapter.notes || [];
  $("#notesList").innerHTML = notes.length ? notes.map((n) => `
    <div class="note">
      <div class="note-head"><span>${esc(n.label)} · ${when(n.created)}${n.model ? " · " + esc(n.model) : ""}</span><a class="link danger" data-del-note="${n.id}">delete</a></div>
      <div class="note-body">${md(n.text)}</div>
    </div>`).join("") : `<p class="muted small">No notes yet. Run “Developmental notes” from the Edit tab.</p>`;
  $$("[data-del-note]").forEach((a) => a.onclick = async () => {
    try { await openChapter(S.chapterId, await api(`/api/projects/${S.project.id}/chapters/${S.chapterId}/notes/${a.dataset.delNote}`, { method: "DELETE" })); openTab("notes"); }
    catch (e) { fail(e); }
  });
}

/* ---------------- summary ---------------- */
$("#btnSaveSummary").onclick = async () => {
  try { await openChapter(S.chapterId, await api(`/api/projects/${S.project.id}/chapters/${S.chapterId}`, { method: "PUT", body: { summary: $("#summaryText").value } })); toast("Saved."); }
  catch (e) { fail(e); }
};
$("#btnGenSummary").onclick = () => runTask({ task: "summary" }, "Summary");

/* ---------------- history ---------------- */
function renderVersions() {
  const vs = S.chapter.versions || [];
  const row = (id, label, created, w) => `
    <div class="version"><div><div class="lbl">${esc(label)}</div><div class="when">${created ? when(created) + " · " : ""}${w != null ? fmt(w) + " words" : ""}</div></div>
    <div class="row gap"><a class="link small" data-view="${id}">view</a><a class="link small" data-restore="${id}">restore</a></div></div>`;
  $("#versionList").innerHTML = vs.map((v) => row(v.id, v.label, v.created, v.words)).join("") + row("original", "Original import", null, null);
  $$("[data-view]").forEach((a) => a.onclick = async () => {
    const r = await api(`/api/projects/${S.project.id}/chapters/${S.chapterId}/versions/${a.dataset.view}`);
    $("#streamTitle").textContent = "Earlier version";
    $("#streamMeta").textContent = fmt(words(r.text)) + " words";
    $("#streamBody").textContent = r.text;
    $("#stream").hidden = false;
  });
  $$("[data-restore]").forEach((a) => a.onclick = async () => {
    if (!(await ask("Restore this version? The current text is saved to History first."))) return;
    try { await openChapter(S.chapterId, await api(`/api/projects/${S.project.id}/chapters/${S.chapterId}/versions/${a.dataset.restore}/restore`, { method: "POST" })); toast("Restored."); }
    catch (e) { fail(e); }
  });
}

/* ---------------- batch ---------------- */
$("#btnBatch").onclick = async () => {
  await saveChapter();
  $("#batchChapters").innerHTML = S.project.chapters.map((c) => `<label><input type="checkbox" value="${c.id}" ${c.title === "Front Matter" ? "" : "checked"}> ${esc(c.title)} <span class="muted small">${fmt(c.words)}</span></label>`).join("");
  $("#batchStatus").textContent = "";
  batchModeUI();
  $("#modalBatch").hidden = false;
};
function batchModeUI() {
  const steam = $("#batchPass").value === "steam";
  $("#batchEditOpts").hidden = steam;
  $("#batchSteamOpts").hidden = !steam;
  const h = $("#batchHeat");
  h.max = heatCeiling();
  if (+h.value > heatCeiling()) h.value = heatCeiling();
  const lv = S.meta.heat_levels[h.value];
  $("#batchHeatVal").textContent = `${h.value} · ${lv.name}`;
}
$("#batchPass").addEventListener("change", () => {
  batchModeUI();
  if ($("#batchPass").value === "steam") $$("#batchChapters input").forEach((c) => (c.checked = false)); // pick the steamy ones
});
$("#batchHeat").oninput = batchModeUI;
$("#batchAll").onclick = () => $$("#batchChapters input").forEach((c) => (c.checked = true));
$("#batchNone").onclick = () => $$("#batchChapters input").forEach((c) => (c.checked = false));
$("#btnBatchRun").onclick = () => {
  const ids = $$("#batchChapters input:checked").map((c) => c.value);
  if (!ids.length) return toast("Tick the chapters to queue first.", true);
  const steam = $("#batchPass").value === "steam"
    ? { mode: "chapter", heat: +$("#batchHeat").value, direction: $("#batchDir").value, grow: +$("#batchGrow").value || 0 } : null;
  runBatch($("#batchPass").value, $("#batchInstr").value, ids, $("#batchSkip").checked, steam);
};
$("#btnSummAll").onclick = async () => {
  await saveChapter();
  const ids = S.project.chapters.filter((c) => !c.summary && c.title !== "Front Matter").map((c) => c.id);
  if (!ids.length) return toast("Every chapter already has a summary.");
  if (!(await ask(`Summarize ${ids.length} chapter${ids.length === 1 ? "" : "s"} in order? Each summary is fed to the next chapter's passes.`))) return;
  runBatch("summary", "", ids, false);
};

async function runBatch(task, instruction, ids, skipPending, steam) {
  if (S.running) return toast("A job is already running.", true);
  if (task === "custom" && !instruction.trim()) return toast("Write the instruction first.", true);
  const label = task === "summary" ? "Summary" : task === "steam" ? `Steam · ${S.meta.heat_levels[steam.heat].name}` : S.meta.passes[task].label;
  const kind = task === "summary" ? "summary" : task === "steam" ? "rewrite" : S.meta.passes[task].kind;
  S.queue = new Set(ids);
  $("#modalBatch").hidden = true;
  let shorter = [];
  const status = $("#batchStatus");
  const panel = $("#stream"), body = $("#streamBody");
  $("#btnBatchRun").disabled = true;
  let done = 0, failed = 0, stopped = false;
  panel.hidden = false;
  try {
    for (const cid of ids) {
      const ch = S.project.chapters.find((c) => c.id === cid);
      if (!ch) continue;
      if (skipPending && kind === "rewrite" && ch.has_proposal) { S.queue.delete(cid); continue; }
      S.queue.delete(cid);
      S.running = { cid };
      renderChapterList();
      const msg = `${label}: ${done + failed + 1} of ${ids.length} · ${ch.title}`;
      status.textContent = msg;
      $("#streamTitle").textContent = msg;
      body.textContent = "";
      try {
        const payload = { project_id: S.project.id, chapter_id: cid, task, instruction };
        if (steam) payload.steam = { mode: "chapter", heat: steam.heat, direction: steam.direction,
                                     target_words: steam.grow ? Math.round(ch.words * (1 + steam.grow / 100)) : 0 };
        const { text, model } = await streamTask(payload,
          (t) => { body.textContent = t; body.scrollTop = body.scrollHeight; },
          (m) => { body.textContent += "\n· " + m; });
        const out = cleanOutput(text);
        if (!out) throw new Error("empty reply");
        if (steam && words(out) < ch.words) shorter.push(ch.title);
        let d;
        if (kind === "notes") d = await api(`/api/projects/${S.project.id}/chapters/${cid}/notes`, { method: "POST", body: { label, model, text: out } });
        else if (kind === "summary") d = await api(`/api/projects/${S.project.id}/chapters/${cid}`, { method: "PUT", body: { summary: out } });
        else d = await api(`/api/projects/${S.project.id}/chapters/${cid}/proposal`, { method: "POST", body: { proposed: out, label, model } });
        const i = S.project.chapters.findIndex((c) => c.id === cid);
        S.project.chapters[i] = d.chapter;
        if (cid === S.chapterId) await openChapter(cid, d);
        done++;
      } catch (e) {
        if (e.name === "AbortError") { stopped = true; break; }
        failed++;
        if (/safety filter|content filter|declin/i.test(e.message)) {  // the same model would refuse every chapter in the queue
          toast(`${e.message} The queue was stopped; pick another model and run it again.`, true, 12000);
          stopped = true;
          break;
        }
        toast(`${ch.title}: ${e.message}`, true, 6000);
      }
    }
  } finally {
    S.running = null;
    S.queue = null;
    $("#btnBatchRun").disabled = false;
    panel.hidden = true;
    renderChapterList();
    status.textContent = `${stopped ? "Stopped. " : ""}Done: ${done}${failed ? ` · failed: ${failed}` : ""}.` + (kind === "rewrite" ? " Chapters with an orange dot have suggestions to review." : "")
      + (shorter.length ? ` Came back shorter than the original (check these): ${shorter.join(", ")}.` : "");
    toast(status.textContent, !!shorter.length, 9000);
  }
}

/* ---------------- bible ---------------- */
function fillBible() {
  const b = S.project.bible;
  $$("[data-b]").forEach((el) => (el.value = b[el.dataset.b] ?? ""));
}
$("#btnBible").onclick = () => { fillBible(); $("#modalBible").hidden = false; };
$("#btnSaveBible").onclick = async () => {
  const bible = {};
  $$("[data-b]").forEach((el) => (bible[el.dataset.b] = el.dataset.b === "heat_ceiling" ? +el.value : el.value));
  try {
    S.project = await api(`/api/projects/${S.project.id}`, { method: "PUT", body: { bible } });
    $("#modalBible").hidden = true;
    updateHeat();
    toast("Story bible saved.");
  } catch (e) { fail(e); }
};

/* ---------------- export ---------------- */
$$("#exportMenu a").forEach((a) => a.onclick = async () => {
  await saveChapter();
  window.location = `/api/projects/${S.project.id}/export?format=${a.dataset.fmt}`;
});

/* ---------------- settings ---------------- */
async function openSettings() {
  S.settings = await api("/api/settings");
  S.meta = await api("/api/meta");
  renderSettings();
  $("#modalSettings").hidden = false;
}
$("#btnSettings").onclick = openSettings;

const modelCache = {};
async function loadModels(prov, force) {
  if (modelCache[prov] && !force) return modelCache[prov];
  const r = await api(`/api/providers/${prov}/models`);
  modelCache[prov] = r;
  return r;
}

function renderSettings() {
  const s = S.settings;
  // local server
  const presets = Object.entries(S.meta.local_presets).map(([k, v]) => `<option value="${k}" ${s.local.preset === k ? "selected" : ""}>${esc(v.name)}</option>`).join("");
  const keyRows = S.meta.cloud.map((c) => {
    const k = s.keys[c.id] || {};
    return `<div class="prov" data-key="${c.id}">
      <div><div class="nm">${esc(c.name)}</div><a class="link small" href="${esc(c.key_url)}" target="_blank" rel="noopener">get a key</a></div>
      <input type="password" placeholder="${k.set ? "Saved (" + esc(k.hint) + "). Paste to replace." : "Paste API key"}">
      <div class="row gap"><button class="small" data-save>Save</button>${k.set ? `<button class="small" data-test>Test</button><button class="ghost small danger" data-remove>Remove</button>` : ""}</div>
      <div class="status" data-status></div>
    </div>`;
  }).join("");
  $("#providerList").innerHTML = `
    <div class="prov" id="localRow">
      <div><div class="nm">Local server</div><span class="muted small">free, on this computer</span></div>
      <div class="row gap" style="flex-wrap:nowrap"><select id="localPreset" style="width:170px">${presets}</select><input id="localUrl" value="${esc(s.local.base_url)}"></div>
      <button class="small" id="btnTestLocal">Test</button>
      <div class="status" id="localStatus"></div>
    </div>
    ${keyRows}`;
  $("#localPreset").onchange = () => ($("#localUrl").value = S.meta.local_presets[$("#localPreset").value].url);
  $("#btnTestLocal").onclick = async () => {
    await saveLocal();
    $("#localStatus").textContent = "Checking…";
    try {
      const r = await loadModels("local", true);
      $("#localStatus").textContent = `${r.models.length} model(s) available: ${r.models.slice(0, 6).join(", ")}${r.models.length > 6 ? "…" : ""}`;
      renderRouting();
    } catch (e) { $("#localStatus").innerHTML = `<span class="warn">${esc(e.message)}</span>`; }
  };
  $$("[data-key]").forEach((row) => {
    const id = row.dataset.key;
    $("[data-save]", row).onclick = async () => {
      const key = $("input", row).value.trim();
      if (!key) return toast("Paste the key first.", true);
      try { await api(`/api/keys/${id}`, { method: "PUT", body: { key } }); delete modelCache[id]; S.settings = await api("/api/settings"); renderSettings(); toast("Key saved."); }
      catch (e) { fail(e); }
    };
    const tb = $("[data-test]", row);
    if (tb) tb.onclick = async () => {
      // test the model this provider is routed to (from the routing rows above), if any
      let model = "";
      $$("[data-route]").forEach((r) => { if ($('[data-f="provider"]', r).value === id && $('[data-f="model"]', r).value) model = model || $('[data-f="model"]', r).value; });
      const st_ = $("[data-status]", row);
      st_.textContent = model ? `Testing ${model}…` : "Checking the key…";
      try {
        const r = await api(`/api/providers/${id}/test`, { method: "POST", body: { model } });
        st_.innerHTML = `<span class="${r.ok ? "v-best" : "v-poor"}">${r.ok ? "✓" : "✗"} ${esc(r.message)}</span>`;
      } catch (e) { st_.innerHTML = `<span class="v-poor">✗ ${esc(e.message)}</span>`; }
    };
    const rm = $("[data-remove]", row);
    if (rm) rm.onclick = async () => { await api(`/api/keys/${id}`, { method: "DELETE" }); S.settings = await api("/api/settings"); renderSettings(); };
  });
  $("#numCtx").value = s.num_ctx;
  $("#localTimeout").value = s.local.timeout_seconds || 900;
  $("#chunkMode").value = s.chunk_mode || "auto";
  $("#quoteStyle").value = s.quotes || "keep";
  $("#aiIsms").value = (s.ai_isms || []).join("\n");
  renderRouting();
}

async function saveLocal() {
  S.settings = await api("/api/settings", { method: "PUT", body: { local: { preset: $("#localPreset").value, base_url: $("#localUrl").value.trim() } } });
}

const TASKS = { edit: "Editing", steam: "Steam", summary: "Summaries" };
// Names of local models that reason before answering (mirrors local.THINKING_MODEL)
const THINKING_MODEL = /r1\b|deepseek-r|qwen3(?!.*instruct)|qwq|gpt-oss|magistral|phi-?4[-\w]*reasoning|reason|thinking|think\b|exaone-deep|cogito|smallthinker|marco-o1/i;

function renderRouting() {
  const s = S.settings;
  const provOpts = (cur) => [`<option value="local" ${cur === "local" ? "selected" : ""}>Local (${esc(providerName("local"))})</option>`]
    .concat(S.meta.cloud.filter((c) => s.keys[c.id]?.set || c.id === cur).map((c) => `<option value="${c.id}" ${cur === c.id ? "selected" : ""}>${esc(c.name)}</option>`)).join("");
  $("#routing").innerHTML = `<label class="check small" style="margin:0 0 6px"><input type="checkbox" id="settingsFreeOnly" ${FREE_ONLY ? "checked" : ""}> Free models only</label><div class="route"><span></span><span class="hdr">Provider</span><span class="hdr">Model</span><span class="hdr">Temp</span><span class="hdr">Max tokens</span><span class="hdr" title="Local models only: how much a thinking model may reason before writing">Thinking</span></div>` +
    Object.entries(TASKS).map(([k, label]) => {
      const r = s.routing[k];
      return `<div class="route" data-route="${k}">
        <span class="lbl">${label}</span>
        <select data-f="provider">${provOpts(r.provider)}</select>
        <div class="row gap" style="flex-wrap:nowrap"><select data-f="model" style="flex:1;min-width:0"><option value="${esc(r.model)}">${esc(r.model || "— choose —")}</option></select><button class="ghost small" data-load title="Load model list">↻</button></div>
        <input data-f="temperature" placeholder="auto" value="${r.temperature ?? ""}">
        <input data-f="max_tokens" placeholder="auto" value="${r.max_tokens ?? ""}">
        <select data-f="thinking" title="Local models only. Off is fastest and avoids empty or cut-off edits on thinking models.">${["off", "low", "medium", "high"].map((v) => `<option value="${v}" ${(r.thinking || "off") === v ? "selected" : ""}>${v[0].toUpperCase() + v.slice(1)}</option>`).join("")}</select>
      </div><div class="muted small" data-note="${k}" style="margin:-2px 0 6px 98px"></div>`;
    }).join("");
  $$("[data-route]").forEach((row) => {
    const task = row.dataset.route;
    const provSel = $('[data-f="provider"]', row), modelSel = $('[data-f="model"]', row);
    const note = $(`[data-note="${task}"]`);
    const fill = async (force) => {
      note.textContent = "Loading models…";
      try {
        const r = await loadModels(provSel.value, force);
        const cur = s.routing[task].provider === provSel.value ? s.routing[task].model : "";
        const free = (m) => provSel.value === "local" || ["groq", "nvidia"].includes(provSel.value) || m.endsWith(":free") || (r.info?.[m]?.cost === "free");
        const shown = $("#settingsFreeOnly")?.checked ? r.models.filter(free) : r.models;
        modelSel.innerHTML = `<option value="">— choose —</option>` + shown.map((m) => `<option value="${esc(m)}" ${m === cur ? "selected" : ""}>${esc(m)}${free(m) && provSel.value !== "local" ? " (free)" : ""}</option>`).join("");
        if (cur && !r.models.includes(cur)) modelSel.insertAdjacentHTML("beforeend", `<option selected>${esc(cur)}</option>`);
        showNote();
      } catch (e) { note.innerHTML = `<span class="warn">${esc(e.message)}</span>`; }
    };
    const thinkSel = $('[data-f="thinking"]', row);
    const showNote = () => {
      const info = modelCache[provSel.value]?.info?.[modelSel.value];
      let text = info ? info.note || "" : "";
      const isLocal = provSel.value === "local";
      thinkSel.disabled = !isLocal;
      if (isLocal && THINKING_MODEL.test(modelSel.value || "")) {
        const tip = task === "summary" ? "Off is plenty for summaries."
          : "Suggested: Off for edits and steam (fastest, no empty or cut-off results). Try Low if the writing feels shallow; Medium or High are slow on most computers.";
        text = (text ? text + " " : "") + `This looks like a thinking model. ${tip}`;
      }
      note.textContent = text;
    };
    thinkSel.onchange = showNote;
    provSel.onchange = () => fill(false);
    row._fill = fill;
    modelSel.onchange = showNote;
    $("[data-load]", row).onclick = () => fill(true);
    fill(false);
  });
  $("#settingsFreeOnly").onchange = (e) => { setFreeOnly(e.target.checked); $$("[data-route]").forEach((row) => row._fill && row._fill(false)); };
}

$("#btnSaveSettings").onclick = async () => {
  const routing = {};
  $$("[data-route]").forEach((row) => {
    const r = {};
    $$("[data-f]", row).forEach((el) => (r[el.dataset.f] = el.value));
    routing[row.dataset.route] = r;
  });
  try {
    S.settings = await api("/api/settings", {
      method: "PUT",
      body: {
        local: { preset: $("#localPreset").value, base_url: $("#localUrl").value.trim(), timeout_seconds: Math.max(60, +$("#localTimeout").value || 900) },
        routing, num_ctx: +$("#numCtx").value || 24576, chunk_mode: $("#chunkMode").value, quotes: $("#quoteStyle").value,
        ai_isms: $("#aiIsms").value.split("\n"),
      },
    });
    $("#modalSettings").hidden = true;
    updateModelLines();
    const on = $("#tabs button.on")?.dataset.tab;
    if (on === "edit" || on === "steam") queueRec(on);
    toast("Settings saved.");
  } catch (e) { fail(e); }
};

/* ---------------- recommended models ---------------- */
let FREE_ONLY = false;
try { FREE_ONLY = localStorage.getItem("wf-free-only") === "1"; } catch {}
function setFreeOnly(v) {
  FREE_ONLY = v;
  try { localStorage.setItem("wf-free-only", v ? "1" : "0"); } catch {}
  $$(".free-toggle").forEach((b) => b.classList.toggle("on", v));
}
const VERDICT = { best: "✓ Great fit", good: "✓ Good fit", ok: "~ Works, with caveats", poor: "⚠ Poor fit" };
function recContext(which) {
  if (which === "steam") return { el: $("#recSteam"), task: "steam", mode: S.steamMode, heat: +$("#heat").value,
    label: { expand: "expanding a passage", insert: "inserting a new beat", chapter: "steaming a whole chapter" }[S.steamMode] + ` at heat ${$("#heat").value}` };
  const pass = $("#passSel").value;
  return { el: $("#recEdit"), task: pass, mode: "", heat: 0, label: (S.meta.passes[pass] || {}).label || pass };
}
async function refreshRec(which) {
  if (!S.meta || !S.settings) return;
  const c = recContext(which);
  refreshRec._t = refreshRec._t || {};
  const token = (refreshRec._t[which] = (refreshRec._t[which] || 0) + 1);
  c.el.innerHTML = `<div class="rec-head"><span>Recommended for ${esc(c.label)}</span><button class="free-toggle ${FREE_ONLY ? "on" : ""}">FREE</button></div><div class="muted">Checking your models…</div>`;
  let r;
  try { r = await api(`/api/recommend?task=${encodeURIComponent(c.task)}&mode=${encodeURIComponent(c.mode)}&heat=${c.heat}&free_only=${FREE_ONLY ? 1 : 0}`); }
  catch (e) { c.el.innerHTML = `<div class="muted">${esc(e.message)}</div>`; return; }
  if (token !== refreshRec._t[which]) return;  // a newer request replaced this one
  const name = (x) => `${esc(providerName(x.provider))} · ${esc(x.model)}`;
  const tag = (x) => `<span class="tag ${x.free ? "free" : ""}">${esc(x.cost)}</span>`;
  let html = `<div class="rec-head"><span>Recommended for ${esc(c.label)}</span><button class="free-toggle ${FREE_ONLY ? "on" : ""}" title="Show only free models">FREE</button></div>`;
  if (r.current) {
    html += `<div class="cur"><span class="v-${r.current.verdict}">Your current model: ${VERDICT[r.current.verdict]}</span><div class="muted">${esc(r.current.why)}</div></div>`;
  }
  const picks = r.picks.filter((x) => !(r.current && x.provider === r.current.provider && x.model === r.current.model));
  if (!picks.length && FREE_ONLY) html += `<div class="muted">No free model among yours fits this job well. Try OpenRouter (models ending in :free), NVIDIA, Groq for editing, or a bigger model in LM Studio.</div>`;
  else if (!picks.length) html += `<div class="muted">No better fits among your models. Add API keys or load a bigger local model in LM Studio, then reopen this tab.</div>`;
  html += picks.map((x, i) => `<div class="item">
      <div class="nm"><span class="v-${x.verdict}">●</span> ${name(x)}${tag(x)}</div>
      <button class="ghost use" data-use="${i}">Use</button>
      <div class="why">${esc(x.why)}</div></div>`).join("");
  c.el.innerHTML = html;
  $(".free-toggle", c.el).onclick = () => { setFreeOnly(!FREE_ONLY); refreshRec(which); };
  $$("[data-use]", c.el).forEach((b) => b.onclick = async () => {
    const x = picks[+b.dataset.use];
    try {
      S.settings = await api("/api/settings", { method: "PUT", body: { routing: { [r.route]: { provider: x.provider, model: x.model } } } });
      updateModelLines();
      toast(`${r.route === "steam" ? "Steam" : r.route === "summary" ? "Summaries" : "Editing"} now uses ${x.model}.`);
      refreshRec(which);
    } catch (e) { fail(e); }
  });
}
let _recTimer;
function queueRec(which) { clearTimeout(_recTimer); _recTimer = setTimeout(() => refreshRec(which), 350); }

/* ---------------- saved prompts ---------------- */
async function loadPrompts(data) {
  S.prompts = data || await api("/api/prompts");
  $$(".saved-row").forEach((row) => {
    const sel = $(".saved-sel", row);
    const keep = sel.value;
    const list = S.prompts[row.dataset.kind] || [];
    sel.innerHTML = `<option value="">Saved prompts… (${list.length})</option>` +
      list.map((p) => `<option value="${p.id}">${esc(p.name)}</option>`).join("");
    if (list.some((p) => p.id === keep)) sel.value = keep;
  });
}
$$(".saved-row").forEach((row) => {
  const sel = $(".saved-sel", row), target = $(row.dataset.target), kind = row.dataset.kind;
  sel.onchange = async () => {
    const p = (S.prompts[kind] || []).find((x) => x.id === sel.value);
    if (!p) return;
    if (target.value.trim() && target.value.trim() !== p.text && !(await ask("Replace what's in the box with this saved prompt?"))) { sel.value = ""; return; }
    target.value = p.text;
    target.dispatchEvent(new Event("input"));
  };
  const saveBtn = $("[data-save-prompt]", row);
  if (saveBtn) saveBtn.onclick = async () => {
    const text = target.value.trim();
    if (!text) return toast("Type the prompt in the box first, then Save.", true);
    const cur = (S.prompts[kind] || []).find((x) => x.id === sel.value);
    const name = await askText("Name for this saved prompt (the same name replaces it):", cur ? cur.name : text.slice(0, 40));
    if (!name || !name.trim()) return;
    try { await loadPrompts(await api("/api/prompts", { method: "POST", body: { kind, name, text } })); toast("Saved."); }
    catch (e) { fail(e); }
  };
  const delBtn = $("[data-del-prompt]", row);
  if (delBtn) delBtn.onclick = async () => {
    const cur = (S.prompts[kind] || []).find((x) => x.id === sel.value);
    if (!cur) return toast("Pick a saved prompt from the list first.", true);
    if (!(await ask(`Delete the saved prompt “${cur.name}”?`))) return;
    try { sel.value = ""; await loadPrompts(await api(`/api/prompts/${kind}/${cur.id}`, { method: "DELETE" })); }
    catch (e) { fail(e); }
  };
});

/* ---------------- boot ---------------- */
(async function boot() {
  try {
    [S.meta, S.settings] = await Promise.all([api("/api/meta"), api("/api/settings")]);
    fillPassSelects();
    updateHeat();
    loadPrompts().catch(fail);
    await loadHome();
    await openFromReport();
    const anyModel = Object.values(S.settings.routing).some((r) => r.model);
    if (!anyModel) toast("First stop: Settings, to pick the models for editing and steam.", false, 6000);
  } catch (e) { fail(e); }
})();
