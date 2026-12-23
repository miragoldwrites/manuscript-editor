/* Repetition Report page. The counting itself is in repetition-engine.js (RR). */
"use strict";
(function () {
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const nf = (n) => Number(n || 0).toLocaleString();
  const sum = (a) => a.reduce((x, y) => x + y, 0);
  const TABS = [["habits", "Habits"], ["phrases", "Phrases"], ["words", "Words"], ["names", "Names"], ["kept", "Kept"]];
  const PAGE = 100;
  const store = (box, key, value) => { try { if (value === undefined) return JSON.parse(box.getItem(key)); box.setItem(key, JSON.stringify(value)); } catch {} return null; };
  try { document.documentElement.dataset.theme = localStorage.getItem("wf-theme") || "vscode"; } catch {}

  // books: { title, chapters: [{ title, text, id? }], pid? }
  let books = [], counted = [], report = null, all = [], busy = false;
  const ui = { tab: "habits", search: "", scope: -1, per: false, limit: PAGE, id: null, book: 0, chapter: null };

  function toast(msg, err) {
    const t = $("#toast");
    t.textContent = msg; t.className = "toast" + (err ? " err" : ""); t.hidden = false;
    clearTimeout(toast.t); toast.t = setTimeout(() => (t.hidden = true), 6000);
  }
  async function api(path, opts) {
    const r = await fetch(path, opts);
    if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch {} throw new Error(m); }
    return r.json();
  }

  /* ---- choosing books ---- */
  async function readProject(id) {
    const p = await api(`/api/projects/${id}`);
    const chapters = [];
    for (const c of p.chapters) chapters.push({ id: c.id, title: c.title || "Chapter", text: (await api(`/api/projects/${id}/chapters/${c.id}`)).text || "" });
    return { pid: id, title: (p.bible && p.bible.title) || p.name, chapters: chapters.filter((c) => c.text.trim()) };
  }
  async function add(jobs) {
    if (busy) return;
    busy = true; drawBooks();
    const bad = [];
    for (const [name, load] of jobs) {
      try { const b = await load(); b.chapters.length ? books.push(b) : bad.push(name); }
      catch (e) { bad.push(`${name} (${e.message})`); }
    }
    busy = false; report = null;
    if (bad.length) toast("Could not read: " + bad.join(", "), true);
    draw();
  }
  $("#btnFiles").onclick = () => $("#files").click();
  $("#files").onchange = async (e) => {
    const files = [...e.target.files].sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
    e.target.value = "";
    await add(files.map((f) => [f.name, async () => {
      const fd = new FormData();
      fd.append("file", f); fd.append("mode", "auto"); fd.append("target_words", "3000");
      const r = await api("/api/split", { method: "POST", body: fd });
      if (r.warning) toast(`${r.name}: no chapter headings were found, so it is counted in sections of about 3,000 words.`, true);
      return { title: r.name, chapters: r.chapters.map((c) => ({ title: c.title, text: c.text })).filter((c) => c.text.trim()) };
    }]));
  };
  $("#btnProjects").onclick = async () => {
    const box = $("#picker");
    if (!box.hidden) { box.hidden = true; return; }
    try {
      const have = new Set(books.map((b) => b.pid));
      const list = (await api("/api/projects")).filter((p) => p.words && !have.has(p.id)).sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
      $("#pickList").innerHTML = list.map((p) => `<label><input type="checkbox" value="${esc(p.id)}" data-name="${esc(p.name)}"><span class="nm">${esc(p.name)}</span><span class="muted small">${nf(p.words)} words</span></label>`).join("") ||
        `<p class="muted" style="padding:0 10px">No other projects with writing in them yet.</p>`;
      box.hidden = false;
    } catch (e) { toast(e.message, true); }
  };
  $("#btnPickAll").onclick = () => document.querySelectorAll("#pickList input").forEach((i) => (i.checked = true));
  $("#btnPickClose").onclick = () => ($("#picker").hidden = true);
  $("#btnAddPicked").onclick = () => {
    const picked = [...document.querySelectorAll("#pickList input:checked")];
    if (!picked.length) return toast("Tick at least one book first.", true);
    $("#picker").hidden = true;
    add(picked.map((i) => [i.dataset.name, () => readProject(i.value)]));
  };
  $("#books").onclick = (e) => {
    const b = e.target.closest("button"); if (!b || busy) return;
    const i = +b.dataset.i, j = i + (b.dataset.do === "up" ? -1 : 1);
    if (b.dataset.do === "x") books.splice(i, 1); else [books[i], books[j]] = [books[j], books[i]];
    draw();
  };
  $("#btnChange").onclick = () => { report = null; draw(); };

  function drawBooks() {
    $("#btnFiles").disabled = $("#btnProjects").disabled = busy;
    $("#btnRun").hidden = !books.length || !!report; $("#btnRun").disabled = busy;
    $("#btnFiles").hidden = $("#btnProjects").hidden = $("#btnChange").hidden = false;
    if (report) $("#btnFiles").hidden = $("#btnProjects").hidden = true; else $("#btnChange").hidden = true;
    $("#btnCsv").hidden = !report;
    $("#hint").hidden = !!books.length;
    $("#summary").textContent = busy ? "Reading…" : report ? `${counted.length} ${counted.length === 1 ? "book" : "books"}, ${nf(report.totalWords)} words` : "";
    const ol = $("#books");
    ol.hidden = !books.length || !!report;
    ol.innerHTML = books.map((b, i) => `<li><span class="muted">${i + 1}</span><span class="nm">${esc(b.title)}</span><span class="muted small">${b.chapters.length} ${b.chapters.length === 1 ? "chapter" : "chapters"}</span>
      <button class="ghost small" data-do="up" data-i="${i}" ${i ? "" : "disabled"} aria-label="Move ${esc(b.title)} up">↑</button>
      <button class="ghost small" data-do="down" data-i="${i}" ${i < books.length - 1 ? "" : "disabled"} aria-label="Move ${esc(b.title)} down">↓</button>
      <button class="ghost small" data-do="x" data-i="${i}" aria-label="Remove ${esc(b.title)}">✕</button></li>`).join("");
  }

  /* ---- the report ---- */
  async function run() {
    busy = true; drawBooks();
    const bar = $("#progress"); bar.hidden = false; bar.value = 0;
    try {
      const ready = RR.prepareBooks(books);
      report = await RR.buildReport(ready, (p) => (bar.value = Math.round(p * 100)));
      // prepareBooks drops ids; put them back so a line can open its chapter
      counted = ready.map((b, i) => ({ ...b, pid: books[i].pid, chapters: b.chapters.map((c, k) => ({ ...c, id: books[i].chapters[k].id })) }));
      Object.assign(ui, { tab: "habits", search: "", scope: -1, limit: PAGE, id: null, book: 0, chapter: null });
      $("#search").value = "";
      $("#scope").innerHTML = `<option value="-1">Rank by whole series</option>` + counted.map((b, i) => `<option value="${i}">Rank by book ${i + 1}, ${esc(b.title)}</option>`).join("");
      $("#scope").hidden = counted.length < 2;
      recount();
    } catch (e) { console.error(e); toast("The report could not be made. Try fewer books at once.", true); report = null; }
    busy = false; bar.hidden = true;
    draw();
  }
  $("#btnRun").onclick = run;

  let keep = [], kept = new Set(), bookWords = [];
  function recount() {
    keep = RR.parseList($("#keep").value);
    all = [...RR.countWatched(counted, RR.parseList($("#watch").value)), ...report.items];
    kept = new Set(all.filter((i) => RR.isKept(i, keep)).map((i) => i.id));
    bookWords = report.words.map(sum);
  }
  const lists = store(localStorage, "repetition-report-lists") || {};
  $("#keep").value = lists.keep || ""; $("#watch").value = lists.watch || "";
  const listsChanged = () => { store(localStorage, "repetition-report-lists", { keep: $("#keep").value, watch: $("#watch").value }); if (report) { recount(); drawReport(); } };
  let wait; for (const id of ["#keep", "#watch"]) $(id).oninput = () => { clearTimeout(wait); wait = setTimeout(listsChanged, 300); };

  const rate = (n, w) => (ui.per ? Math.round((n / Math.max(w, 1)) * 100000) / 10 : n);
  const value = (i) => (ui.scope < 0 ? rate(i.total, report.totalWords) : rate(RR.bookTotal(i, ui.scope), bookWords[ui.scope]));
  const track = (share) => `<span class="track" aria-hidden="true"><i style="width:${Math.max(share * 100, share > 0 ? 1 : 0)}%"></i></span>`;

  function rows() {
    const q = ui.search.trim().toLowerCase().replace(/'/g, "’");
    const kind = { phrases: "phrase", words: "word", names: "name" }[ui.tab];
    return all.filter((i) => (ui.tab === "kept" ? kept.has(i.id) : !kept.has(i.id) && (ui.tab === "habits" ? i.kind === "habit" || i.kind === "watch" : i.kind === kind)))
      .filter((i) => i.text.toLowerCase().includes(q) && (ui.scope < 0 || RR.bookTotal(i, ui.scope) > 0 || i.kind === "watch"))
      .map((i) => [i, value(i)]).sort((a, b) => b[1] - a[1]);
  }
  function drawList() {
    $("#tabs").innerHTML = TABS.map(([id, name]) => `<button data-tab="${id}" class="${ui.tab === id ? "on" : ""}" aria-pressed="${ui.tab === id}">${name}</button>`).join("");
    const r = rows();
    const groups = ui.tab !== "habits" ? [["", r.slice(0, ui.limit)]]
      : [...new Set(all.filter((i) => i.group).map((i) => i.group))].map((g) => [g, r.filter(([i]) => i.group === g)]).filter((g) => g[1].length);
    $("#list").innerHTML = (r.length ? "" : `<p class="muted" style="padding:0 12px">${ui.tab === "kept" ? "Nothing kept yet. Add words above, or use “Keep this” on any word." : "Nothing in this list matches."}</p>`) +
      groups.map(([g, list]) => {
        const most = Math.max(...list.map((x) => x[1]), 1e-9);
        return (g ? `<h3>${esc(g)}</h3>` : "") + list.map(([i, v]) => `<button class="item" data-id="${esc(i.id)}" aria-pressed="${i.id === ui.id}"><span class="top"><span>${esc(i.text)}</span><span class="num">${nf(v)}</span></span>${track(v / most)}</button>`).join("");
      }).join("") + (ui.tab !== "habits" && r.length > ui.limit ? `<button id="more" style="margin:12px">Show more (${nf(r.length - ui.limit)} left)</button>` : "");
  }
  const chapterLabel = (t) => { const m = /^(?:chapter\s+)?(\d+)\b/i.exec(t); return m ? `Ch ${m[1]}` : t.replace(/^chapter\s+(?=\S)/i, ""); };
  function drawDetail() {
    const i = all.find((x) => x.id === ui.id), box = $("#detail");
    if (!i) { box.innerHTML = `<p class="muted" style="margin:0">Pick a word or phrase to see each book and chapter.</p>`; return; }
    const many = counted.length > 1, vals = counted.map((_, b) => rate(RR.bookTotal(i, b), bookWords[b])), top = Math.max(...vals, 1e-9);
    const b = counted[ui.book], ch = i.counts[ui.book], most = Math.max(...ch, 1);
    let h = `<div class="row" style="justify-content:space-between;align-items:flex-start;flex-wrap:nowrap;gap:10px"><div><h2 style="font-size:22px">${esc(i.text)}</h2>
      <div class="muted">${nf(rate(i.total, report.totalWords))} ${ui.per ? "per 10,000 words" : many ? "in the series" : "in the book"}</div></div>
      ${i.kind === "habit" || i.kind === "watch" ? "" : `<button id="keepBtn">${kept.has(i.id) ? "Stop keeping" : "Keep this"}</button>`}</div>`;
    if (many) h += `<h3>By book</h3>` + counted.map((k, n) => `<button class="bk" data-book="${n}" aria-pressed="${n === ui.book}"><span title="${esc(k.title)}">${n + 1}. ${esc(k.title)}</span>${track(vals[n] / top)}<span class="num">${nf(vals[n])}</span></button>`).join("");
    h += `<h3>${many ? `${esc(b.title)}, by chapter` : "By chapter"}</h3><div class="chs">` + ch.map((n, c) => {
      const t = b.chapters[c].title;
      return `<button data-ch="${c}" ${n ? "" : "disabled"} title="${esc(t)}" aria-label="${esc(t)}: ${n}" aria-pressed="${ui.chapter === c}" ${n ? `style="background:hsl(24 80% 50% / ${0.1 + (n / most) * 0.4})"` : ""}><span>${esc(chapterLabel(t))}</span><b class="num">${n}</b></button>`;
    }).join("") + `</div>`;
    if (ui.chapter == null) h += `<p class="muted">Click a chapter to read the lines.</p>`;
    else {
      const c = b.chapters[ui.chapter], found = RR.findLines(c.text, i), open = b.pid && c.id;
      h += `<h3>${esc(c.title)}</h3><ul class="lines">` + found.map((l, n) => `<li><span class="tx">${esc(l.before)}<mark>${esc(l.match)}</mark>${esc(l.after)}</span>${open ? `<button class="small" data-open="${n}">Edit</button>` : ""}</li>`).join("") + `</ul>`;
      if (found.length < ch[ui.chapter]) h += `<p class="muted small">Showing the first ${found.length}.</p>`;
    }
    box.innerHTML = h;
  }
  function drawReport() { drawList(); drawDetail(); }
  function draw() { drawBooks(); $("#report").hidden = !report; if (report) drawReport(); }

  $("#tabs").onclick = (e) => { const t = e.target.closest("[data-tab]"); if (t) { ui.tab = t.dataset.tab; ui.limit = PAGE; drawList(); $("#list").scrollTop = 0; } };
  $("#search").oninput = (e) => { ui.search = e.target.value; ui.limit = PAGE; drawList(); };
  $("#scope").onchange = (e) => { ui.scope = +e.target.value; if (ui.scope >= 0) { ui.book = ui.scope; ui.chapter = null; } drawReport(); };
  $("#per").onchange = (e) => { ui.per = e.target.checked; drawReport(); };
  $("#list").onclick = (e) => {
    if (e.target.id === "more") { ui.limit += PAGE; return drawList(); }
    const b = e.target.closest(".item"); if (!b) return;
    const i = all.find((x) => x.id === b.dataset.id), totals = counted.map((_, n) => RR.bookTotal(i, n));
    ui.id = i.id; ui.book = ui.scope >= 0 ? ui.scope : totals.indexOf(Math.max(...totals)); ui.chapter = null;
    document.querySelectorAll(".item").forEach((x) => x.setAttribute("aria-pressed", x === b));
    drawDetail();
    if (matchMedia("(max-width: 900px)").matches) $("#detail").scrollIntoView();
  };
  $("#detail").onclick = (e) => {
    const b = e.target.closest("button"); if (!b) return;
    if (b.id === "keepBtn") {
      const i = all.find((x) => x.id === ui.id), cover = keep.filter((k) => RR.isKept(i, [k]));
      $("#keep").value = (cover.length ? keep.filter((k) => !cover.includes(k)) : [...keep, i.text]).join(", ");
      return listsChanged();
    }
    if (b.dataset.book) { ui.book = +b.dataset.book; ui.chapter = null; }
    else if (b.dataset.ch) ui.chapter = +b.dataset.ch;
    else if (b.dataset.open) {
      const bk = counted[ui.book], c = bk.chapters[ui.chapter], i = all.find((x) => x.id === ui.id), l = RR.findLines(c.text, i)[+b.dataset.open];
      const clean = (s) => s.replace(/…/g, "");
      // remember the books and the place, so coming back shows the same report with fresh counts
      store(sessionStorage, "repetition-report-place", { pids: counted.map((x) => x.pid || null), ui });
      store(sessionStorage, "repetition-open", { pid: bk.pid, cid: c.id, before: clean(l.before).slice(-60), match: l.match });
      location.href = "/";
      return;
    }
    drawDetail();
  };
  $("#btnCsv").onclick = () => {
    const f = document.createElement("form");
    f.method = "post"; f.action = "/api/repetition-csv"; f.hidden = true;
    const t = document.createElement("textarea"); t.name = "csv"; t.value = RR.reportToCsv(counted, all);
    f.append(t); document.body.append(f); f.submit(); f.remove();
  };

  draw();
  (async () => {
    const place = store(sessionStorage, "repetition-report-place");
    try { sessionStorage.removeItem("repetition-report-place"); } catch {}
    const pids = place ? place.pids.filter(Boolean) : [];
    if (!pids.length) return;
    await add(pids.map((id) => ["a saved book", () => readProject(id)]));
    if (pids.length < place.pids.length) return toast("Books you added from files need to be added again.", true);
    if (books.length !== pids.length) return;
    await run();
    if (!report) return;
    Object.assign(ui, place.ui);
    $("#search").value = ui.search; $("#per").checked = ui.per; $("#scope").value = String(ui.scope);
    if (ui.chapter != null && !counted[ui.book].chapters[ui.chapter]) ui.chapter = null;
    drawReport();
  })();
})();
