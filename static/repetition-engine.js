/* Repetition Report: the counting. Runs in the browser: no AI, and the manuscript goes nowhere.
   Built from src/utils/repetitionReport.ts in the Writing Forge platform, so both give the same numbers. */
var RR = (() => {
  var __defProp = Object.defineProperty;
  var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
  var __getOwnPropNames = Object.getOwnPropertyNames;
  var __hasOwnProp = Object.prototype.hasOwnProperty;
  var __export = (target, all) => {
    for (var name in all)
      __defProp(target, name, { get: all[name], enumerable: true });
  };
  var __copyProps = (to, from, except, desc) => {
    if (from && typeof from === "object" || typeof from === "function") {
      for (let key of __getOwnPropNames(from))
        if (!__hasOwnProp.call(to, key) && key !== except)
          __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
    }
    return to;
  };
  var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);
  var repetitionReport_exports = {};
  __export(repetitionReport_exports, {
    HABITS: () => HABITS,
    bookMinimum: () => bookMinimum,
    bookTotal: () => bookTotal,
    buildReport: () => buildReport,
    chaptersFromProject: () => chaptersFromProject,
    countWatched: () => countWatched,
    findLines: () => findLines,
    isKept: () => isKept,
    normalizeText: () => normalizeText,
    parseList: () => parseList,
    patternFor: () => patternFor,
    phraseMinimum: () => phraseMinimum,
    prepareBooks: () => prepareBooks,
    reportToCsv: () => reportToCsv
  });
  const HABITS = [
    { group: "Filler", text: "very", pattern: /\bvery\b/gi },
    { group: "Filler", text: "just", pattern: /\bjust\b/gi },
    { group: "Filler", text: "really / actually", pattern: /\b(?:really|actually)\b/gi },
    { group: "Filler", text: "then", pattern: /\bthen\b/gi },
    { group: "Filler", text: "suddenly", pattern: /\bsuddenly\b/gi },
    { group: "Filler", text: "slowly / quietly / softly", pattern: /\b(?:slowly|quietly|softly)\b/gi },
    { group: "Filler", text: "exactly / absolutely / entirely", pattern: /\b(?:exactly|absolutely|entirely)\b/gi },
    { group: "Stock phrases", text: "“Of course she did”", pattern: /\bof course (?:i|he|she|it|they|we|you|there|that)\b/gi },
    { group: "Stock phrases", text: "never once", pattern: /\bnever once\b/gi },
    { group: "Stock phrases", text: "the kind of", pattern: /\bthe kind of\b/gi },
    { group: "Stock phrases", text: "the only thing / one", pattern: /\bthe only (?:thing|one)\b/gi },
    { group: "Stock phrases", text: "something like / something in", pattern: /\bsomething (?:like|in)\b/gi },
    { group: "Stock phrases", text: "not X, but Y", pattern: /\bnot [a-z]+(?: [a-z]+){0,4}, but\b/gi },
    { group: "Stock phrases", text: "nobody / somebody", pattern: /\b(?:nobody|somebody)\b/gi },
    { group: "Silence beats", text: "didn’t say anything / didn’t answer", pattern: /\b(?:didn’t|did not) (?:say anything|answer|reply|respond)\b/gi },
    { group: "Silence beats", text: "for a long time / moment", pattern: /\bfor a (?:long )?(?:time|moment|while|beat)\b/gi },
    { group: "Silence beats", text: "went still / quiet", pattern: /\bwent (?:very |completely |absolutely |utterly |quite )?(?:still|quiet|silent)\b/gi },
    { group: "Body and gesture", text: "let out a breath", pattern: /\b(?:let|blew|breathed) out\b[^.!?\n]{0,14}\bbreath\b|\bbreath (?:he|she|i|they) (?:hadn’t|didn’t|had not|did not)\b/gi },
    { group: "Body and gesture", text: "looked at", pattern: /\blook(?:s|ed|ing)? at\b/gi },
    { group: "Body and gesture", text: "eyes met / widened / narrowed / closed", pattern: /\beyes (?:met|widened|narrowed|closed|darkened|flashed|softened)\b/gi },
    { group: "Body and gesture", text: "in his / her / my chest", pattern: /\bin (?:my|his|her|their) chest\b/gi },
    { group: "Body and gesture", text: "jaw clenched / tightened", pattern: /\bjaw (?:clenched|tightened|set|ticked|flexed|worked)\b/gi },
    { group: "Dialogue tags", text: "full name in a tag (“said Jane Doe”)", pattern: /\b(?:said|asked) (?!(?:Mr|Mrs|Ms|Dr|Miss|Captain|Sir|Lady|Lord|Aunt|Uncle|Officer|Detective|Doctor|Father|Mother)\b)[A-Z][\p{L}’]+ [A-Z][\p{L}’]+/gu },
    { group: "Dialogue tags", text: "said", pattern: /\b(?:said|says)\b/gi },
    { group: "Dialogue tags", text: "tag with an -ly word (“said softly”)", pattern: /\b(?:said|asked|replied|whispered)(?: (?:he|she|i|they|[A-Z][\p{L}’]+))? [a-z]+ly\b/gu }
  ];
  const STOP = new Set("the a an and or but nor of to in on at for with from by as is was were are be been being am had has have having do does did not it its i he she they we you my his her hers their our your me him them us this that these those which who whom whose what there here then than so if when where while up down out into onto over off back one all no any some could would will can shall should may might must about like because how too just only now before after again more most very own same other such through still even also each i’m i’d i’ll i’ve he’s he’d she’s she’d it’s that’s don’t didn’t wasn’t isn’t can’t couldn’t wouldn’t won’t you’re they’re we’re there’s what’s let’s".split(" "));
  const normalizeText = (text) => String(text || "").replace(/['‘ʼ]/g, "’").replace(/\r\n?/g, "\n").normalize("NFC");
  const WORD = /[\p{L}\p{N}]+(?:’[\p{L}]+)*(?:-[\p{L}\p{N}]+)*/gu;
  const BREAK = /[.!?…:;—–“”"()\n]/;
  const emptyCounts = (books) => books.map((b) => new Array(b.chapters.length).fill(0));
  const sum = (counts) => counts.reduce((a, b) => a + b.reduce((x, y) => x + y, 0), 0);
  const bookTotal = (item, book) => item.counts[book]?.reduce((a, b) => a + b, 0) ?? 0;
  const escapeRegex = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  function patternFor(entry) {
    const clean = normalizeText(entry).trim().replace(/\s+/g, " ");
    if (!/[\p{L}\p{N}]/u.test(clean)) return null;
    const body = clean.split("*").map(escapeRegex).join("[\\p{L}\\p{N}’]*").replace(/ /g, "\\s+");
    return new RegExp(`(?<![\\p{L}\\p{N}’])${body}(?![\\p{L}\\p{N}])`, "giu");
  }
  const parseList = (text) => [...new Set(text.split(/[,\n]/).map((s) => normalizeText(s).trim().replace(/\s+/g, " ")).filter((s) => /[\p{L}\p{N}]/u.test(s)))];
  function isKept(item, keep) {
    if (item.kind === "watch" || item.kind === "habit") return false;
    const text = item.text.toLowerCase();
    return keep.some((k) => {
      const p = patternFor(k);
      if (!p) return false;
      const m = p.exec(text);
      return !!m && (item.kind !== "word" || m[0].length === text.length);
    });
  }
  function countPattern(books, pattern) {
    const re = new RegExp(pattern.source, pattern.flags.includes("g") ? pattern.flags : `${pattern.flags}g`);
    return books.map((b) => b.chapters.map((c) => (c.text.match(re) || []).length));
  }
  function countWatched(books, entries) {
    return entries.flatMap((entry) => {
      const pattern = patternFor(entry);
      if (!pattern) return [];
      const counts = countPattern(books, pattern);
      return [{ id: `watch:${entry.toLowerCase()}`, text: entry, kind: "watch", group: "Your watch list", total: sum(counts), counts }];
    });
  }
  const pause = () => new Promise((resolve) => setTimeout(resolve, 0));
  const phraseMinimum = (words) => Math.min(40, Math.max(4, Math.round(words / 4e4) + 3));
  const bookMinimum = (words) => Math.max(4, Math.round(words / 9e3));
  function prepareBooks(books) {
    return books.map((b) => ({ title: b.title, chapters: b.chapters.map((c) => ({ title: c.title, text: normalizeText(c.text) })).filter((c) => c.text.trim()) })).filter((b) => b.chapters.length);
  }
  async function buildReport(books, onProgress) {
    const ids = /* @__PURE__ */ new Map();
    const vocab = [];
    const capital = [];
    const lower = [];
    const words = emptyCounts(books);
    const streams = [];
    let totalWords = 0;
    for (let b = 0; b < books.length; b++) {
      streams.push([]);
      for (let c = 0; c < books[b].chapters.length; c++) {
        const text = books[b].chapters[c].text;
        const stream = [];
        let end = 0;
        let starts2 = true;
        for (const m of text.matchAll(WORD)) {
          const at = m.index ?? 0;
          if (end && BREAK.test(text.slice(end, at))) {
            stream.push(-1);
            starts2 = true;
          }
          const raw = m[0];
          const key = raw.toLowerCase();
          let id = ids.get(key);
          if (id === void 0) {
            id = vocab.length;
            ids.set(key, id);
            vocab.push(key);
            capital.push(0);
            lower.push(0);
          }
          if (!starts2 && raw.length > 1) (/^\p{Lu}/u.test(raw) ? capital : lower)[id]++;
          stream.push(id);
          words[b][c]++;
          starts2 = false;
          end = at + raw.length;
        }
        totalWords += words[b][c];
        streams[b].push(Int32Array.from(stream));
      }
      onProgress?.((b + 1) / books.length * 0.4);
      await pause();
    }
    const isName = (id) => capital[id] > 3 && capital[id] > lower[id] * 1.5;
    const items = [];
    for (const h of HABITS) {
      const counts = countPattern(books, h.pattern);
      const total2 = sum(counts);
      if (total2) items.push({ id: `habit:${h.text}`, text: h.text, kind: "habit", group: h.group, total: total2, counts });
    }
    onProgress?.(0.5);
    await pause();
    const wordTotals = new Float64Array(vocab.length);
    const heavyInOneBook = new Uint8Array(vocab.length);
    const bookWords = words.map((w) => w.reduce((a, b) => a + b, 0));
    streams.forEach((b, bi) => {
      const inBook = new Uint32Array(vocab.length);
      b.forEach((s) => s.forEach((id) => {
        if (id >= 0) inBook[id]++;
      }));
      const enough = Math.max(5, Math.round(bookWords[bi] / 3e3));
      inBook.forEach((n, id) => {
        wordTotals[id] += n;
        if (n >= enough) heavyInOneBook[id] = 1;
      });
    });
    const wordMinimum = Math.max(5, Math.round(totalWords / 8e3));
    const wanted = /* @__PURE__ */ new Map();
    vocab.forEach((text, id) => {
      if (wordTotals[id] < wordMinimum && !heavyInOneBook[id] || STOP.has(text) || text.length < 3) return;
      const kind = isName(id) ? "name" : "word";
      wanted.set(id, { id: `word:${text}`, text: kind === "name" ? text.replace(/^\p{L}/u, (x) => x.toUpperCase()) : text, kind, total: wordTotals[id], counts: emptyCounts(books) });
    });
    streams.forEach((b, bi) => b.forEach((s, ci) => s.forEach((id) => {
      const it = id >= 0 && wanted.get(id);
      if (it) it.counts[bi][ci]++;
    })));
    items.push(...wanted.values());
    onProgress?.(0.6);
    await pause();
    const minimum = phraseMinimum(totalWords);
    const minimums = bookWords.map(bookMinimum);
    const lowest = Math.min(minimum, ...minimums);
    const V = vocab.length + 1;
    const found = [];
    let starts = streams.map((b) => b.map((s) => Int32Array.from(s)));
    let known = vocab.map((_, id) => [id]);
    for (let n = 2; n <= 6; n++) {
      const tally = /* @__PURE__ */ new Map();
      streams.forEach((b, bi) => b.forEach((s, ci) => {
        const from = starts[bi][ci];
        for (let i = 0; i + n <= s.length; i++) {
          const next = s[i + n - 1];
          if (from[i] < 0 || next < 0) continue;
          const key = from[i] * V + next;
          tally.set(key, (tally.get(key) || 0) + 1);
        }
      }));
      await pause();
      const candidate = /* @__PURE__ */ new Map();
      tally.forEach((total2, key) => {
        if (total2 >= lowest) candidate.set(key, candidate.size);
      });
      const perBook = new Uint32Array(candidate.size * books.length);
      streams.forEach((b, bi) => b.forEach((s, ci) => {
        const from = starts[bi][ci];
        for (let i = 0; i + n <= s.length; i++) {
          const next = s[i + n - 1];
          if (from[i] < 0 || next < 0) continue;
          const p = candidate.get(from[i] * V + next);
          if (p !== void 0) perBook[p * books.length + bi]++;
        }
      }));
      const number = /* @__PURE__ */ new Map();
      const phrases2 = [];
      candidate.forEach((c, key) => {
        const total2 = tally.get(key) || 0;
        if (total2 < minimum && !minimums.some((m, b) => perBook[c * books.length + b] >= m)) return;
        number.set(key, phrases2.length);
        phrases2.push({ ids: [...known[Math.floor(key / V)], key % V], total: total2, counts: n >= 3 ? emptyCounts(books) : [] });
      });
      starts = streams.map((b, bi) => b.map((s, ci) => {
        const from = starts[bi][ci];
        const out = new Int32Array(s.length).fill(-1);
        for (let i = 0; i + n <= s.length; i++) {
          const next = s[i + n - 1];
          if (from[i] < 0 || next < 0) continue;
          const p = number.get(from[i] * V + next);
          if (p !== void 0) {
            out[i] = p;
            if (n >= 3) phrases2[p].counts[bi][ci]++;
          }
        }
        return out;
      }));
      known = phrases2.map((p) => p.ids);
      if (n >= 3) found.push(...phrases2);
      onProgress?.(0.6 + n / 6 * 0.35);
      await pause();
      if (!phrases2.length) break;
    }
    const total = new Map(found.map((p) => [p.ids.join(" "), p.total]));
    const covered = /* @__PURE__ */ new Set();
    for (const p of found) {
      for (let n = 3; n < p.ids.length; n++) {
        for (let i = 0; i + n <= p.ids.length; i++) {
          const part = p.ids.slice(i, i + n).join(" ");
          if ((total.get(part) || 0) <= p.total * 1.25) covered.add(part);
        }
      }
    }
    const phrases = found.filter((p) => !covered.has(p.ids.join(" ")) && p.ids.some((id) => !STOP.has(vocab[id]))).map((p) => {
      const text = p.ids.map((id) => isName(id) ? vocab[id].replace(/^\p{L}/u, (x) => x.toUpperCase()) : vocab[id].replace(/^i(?=$|’)/, "I")).join(" ");
      return { id: `phrase:${text}`, text, kind: p.ids.some(isName) ? "name" : "phrase", total: p.total, counts: p.counts };
    }).sort((a, b) => b.total - a.total).slice(0, 6e3);
    items.push(...phrases);
    onProgress?.(1);
    return { items, words, totalWords };
  }
  function findLines(text, item, limit = 60) {
    const habit = item.kind === "habit" ? HABITS.find((h) => h.text === item.text)?.pattern : null;
    const pattern = habit ?? (item.kind === "watch" ? patternFor(item.text) : new RegExp(`(?<![\\p{L}\\p{N}’-])${item.text.split(" ").map(escapeRegex).join('[^\\p{L}\\p{N}.!?…:;—–“”"()\\n]+')}(?![\\p{L}\\p{N}-]|’\\p{L})`, "giu"));
    if (!pattern) return [];
    const out = [];
    for (const m of text.matchAll(new RegExp(pattern.source, pattern.flags))) {
      const at = m.index ?? 0;
      const end = at + m[0].length;
      const lineStart = text.lastIndexOf("\n", at - 1) + 1;
      const lineEnd = text.indexOf("\n", end) < 0 ? text.length : text.indexOf("\n", end);
      const from = Math.max(lineStart, at - 110);
      const to = Math.min(lineEnd, end + 110);
      out.push({ before: (from > lineStart ? "…" : "") + text.slice(from, at), match: m[0], after: text.slice(end, to) + (to < lineEnd ? "…" : "") });
      if (out.length >= limit) break;
    }
    return out;
  }
  function reportToCsv(books, items) {
    const cell = (v) => {
      const s = String(v).replace(/^([=+\-@\t])/, "'$1");
      return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const rows = [["Type", "Word or phrase", "Total", ...books.map((b) => b.title)], ...items.map((i) => [i.kind, i.text, i.total, ...books.map((_, b) => bookTotal(i, b))])];
    return "\uFEFF" + rows.map((r) => r.map(cell).join(",")).join("\r\n");
  }
  function chaptersFromProject(data) {
    const plain = (s) => {
      const t = typeof s === "string" ? s : "";
      return /<\/?(?:p|br|div|em|strong|i|b|h\d|span)\b/i.test(t) ? t.replace(/<br\s*\/?>|<\/(?:p|div|h\d|li)>/gi, "\n").replace(/<[^>]+>/g, "").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/&(?:quot|ldquo|rdquo);/g, '"').replace(/&(?:#39|rsquo|lsquo|apos);/g, "’") : t;
    };
    const read = (source) => {
      if (!source || typeof source !== "object") return [];
      const entries = Array.isArray(source) ? source.map((v, i) => [String(i + 1), v]) : Object.entries(source).sort(([a], [b]) => a.localeCompare(b, void 0, { numeric: true }));
      return entries.flatMap(([key, v]) => {
        const o = v && typeof v === "object" ? v : {};
        const text = plain(typeof v === "string" ? v : o.content || o.prose || o.text);
        if (!text.trim()) return [];
        const number = o.chapterNumber || o.number || key;
        return [{ title: o.title ? `${number}. ${String(o.title).replace(/^chapter\s+\d+\s*[:.\-–—]?\s*/i, "") || `Chapter ${number}`}` : `Chapter ${number}`, text }];
      });
    };
    for (const key of ["chapters", "chapterProseContent", "generatedChapters"]) {
      const list = read(data?.[key]);
      if (list.length) return list;
    }
    const whole = plain(data?.manuscript || data?.content || data?.story);
    return whole.trim() ? [{ title: "Full text", text: whole }] : [];
  }
  return __toCommonJS(repetitionReport_exports);
})();
