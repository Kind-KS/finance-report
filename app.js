/* 금융AllOne — 정적 웹앱 (데이터: data/index.json, data/reports/*.json, data/periods/*.json) */
"use strict";

const CATS = [
  { id: "market", label: "시장·매크로" },
  { id: "regulator", label: "금융당국" },
  { id: "bank", label: "시중은행" },
  { id: "internet", label: "인터넷은행" },
];
const CAT_LABEL = Object.fromEntries(CATS.map((c) => [c.id, c.label]));
const VIEW_TITLE = {
  daily: { hero: "AI 리포트", archive: "과거 발행 리포트", unit: "회" },
  week: { hero: "주간 AI 리포트", archive: "주간 리포트 목록", unit: "주" },
  month: { hero: "월간 AI 리포트", archive: "월간 리포트 목록", unit: "개월" },
  quarter: { hero: "분기 AI 리포트", archive: "분기 리포트 목록", unit: "분기" },
};

const state = {
  index: null,
  app: "brief",
  view: "daily",
  id: null,
  report: null,
  tab: "all",
  query: "",
  tocExpanded: false,
};

let booted = false;
let bootFailed = false;
let loadSeq = 0;
let reportAbort = null;
let busyN = 0;

const $ = (sel) => document.querySelector(sel);
const el = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
};
const nf = (n) => (n == null ? "-" : n.toLocaleString("ko-KR"));

/* ── 마크다운 (표·굵게·목록·인용) ─────────────────────────── */
function esc(s) {
  return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}
// 링크는 http(s) 주소만 허용한다(데이터에 javascript: 등이 섞여도 실행하지 않도록).
function safeHref(u) {
  const s = String(u == null ? "" : u).trim();
  return /^https?:\/\//i.test(s) && !/[\u0000-\u001f\u007f]/.test(s) ? s : "";
}
function inline(s) {
  return esc(s)
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\[([^\]]+)\]\((https?:[^)\s"'<>]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
}
function renderMd(md) {
  const lines = md.replace(/\r\n/g, "\n").split("\n");
  const out = [];
  let i = 0;
  const tableRow = (l) =>
    l.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());

  while (i < lines.length) {
    const line = lines[i];
    const t = line.trim();
    if (!t) { i++; continue; }

    if (/^\|/.test(t)) {
      const rows = [];
      while (i < lines.length && /^\|/.test(lines[i].trim())) { rows.push(lines[i].trim()); i++; }
      if (rows.length) {
        const body = rows.filter((r) => !/^\|[\s:\-|]+\|$/.test(r));
        const head = body.length ? body[0] : rows[0];
        const rest = body.slice(1);
        out.push("<table><thead><tr>" + tableRow(head).map((c) => `<th>${inline(c)}</th>`).join("") + "</tr></thead><tbody>" +
          rest.map((r) => "<tr>" + tableRow(r).map((c) => `<td>${inline(c)}</td>`).join("") + "</tr>").join("") +
          "</tbody></table>");
      }
      continue;
    }
    if (/^-{3,}$/.test(t) || /^\*{3,}$/.test(t)) { out.push("<hr />"); i++; continue; }
    if (/^####\s+/.test(t)) { out.push(`<h4>${inline(t.replace(/^####\s+/, ""))}</h4>`); i++; continue; }
    if (/^###\s+/.test(t)) { out.push(`<h3>${inline(t.replace(/^###\s+/, ""))}</h3>`); i++; continue; }
    if (/^##\s+/.test(t)) { out.push(`<h2>${inline(t.replace(/^##\s+/, ""))}</h2>`); i++; continue; }
    if (/^#\s+/.test(t)) { out.push(`<h1>${inline(t.replace(/^#\s+/, ""))}</h1>`); i++; continue; }
    if (/^[-*]\s+/.test(t)) {
      const items = [];
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(`<li>${inline(lines[i].trim().replace(/^[-*]\s+/, ""))}</li>`); i++;
      }
      out.push(`<ul>${items.join("")}</ul>`);
      continue;
    }
    if (/^>\s?/.test(t)) {
      const buf = [];
      while (i < lines.length && /^>\s?/.test(lines[i].trim())) { buf.push(lines[i].trim().replace(/^>\s?/, "")); i++; }
      out.push(`<blockquote>${inline(buf.join(" "))}</blockquote>`);
      continue;
    }
    const buf = [t];
    i++;
    while (i < lines.length) {
      const nt = lines[i].trim();
      if (!nt || /^[|#>\-*]/.test(nt)) break;
      buf.push(nt);
      i++;
    }
    out.push(`<p>${inline(buf.join(" "))}</p>`);
  }
  return out.join("\n");
}

/* ── 데이터 ───────────────────────────────────────────────── */
async function fetchJson(path, signal) {
  const res = await fetch(path, { cache: "no-cache", signal });
  if (!res.ok) throw new Error(`${path} ${res.status}`);
  return res.json();
}
function listFor(view) {
  if (view === "daily") return state.index.reports;
  return state.index.periods[view] || [];
}
function itemFor(id) {
  return listFor(state.view).find((x) => x.id === id);
}

/* ── 로딩 표시 (상단 진행 바 · 스켈레톤) ─────────────────── */
function startBusy() {
  busyN++;
  const bar = $("#topProgress");
  if (bar) { bar.classList.add("on"); bar.setAttribute("aria-hidden", "false"); }
  document.body.setAttribute("aria-busy", "true");
}
function endBusy() {
  busyN = Math.max(0, busyN - 1);
  if (busyN > 0) return;
  const bar = $("#topProgress");
  if (bar) { bar.classList.remove("on"); bar.setAttribute("aria-hidden", "true"); }
  document.body.removeAttribute("aria-busy");
}
function skel(cls) { return el("div", "skel" + (cls ? " " + cls : "")); }
function statusText(text) {
  const s = el("span", "sr-only", text);
  s.setAttribute("role", "status");
  s.setAttribute("aria-live", "polite");
  return s;
}
function skeletonCards() {
  const narrow = typeof window.matchMedia === "function" && window.matchMedia("(max-width: 680px)").matches;
  const n = narrow ? 4 : 6;
  const wrap = el("div", "cards skel-cards");
  wrap.setAttribute("aria-hidden", "true");
  for (let i = 0; i < n; i++) {
    const c = el("div", "card skel-card");
    c.append(skel("skel-pill"), skel("skel-line skel-title"), skel("skel-line"), skel("skel-line mid"), skel("skel-line"), skel("skel-box"));
    wrap.append(c);
  }
  return wrap;
}
function showReportSkeleton() {
  const block = $("#reportBlock");
  if (block) block.classList.add("is-loading");
  const meta = $("#heroMeta");
  if (meta) meta.textContent = "불러오는 중…";
  const hl = $("#headline");
  if (hl) {
    hl.textContent = "";
    hl.append(skel("skel-line skel-headline"), skel("skel-line skel-headline short"));
  }
  const note = $("#headlineNote"); if (note) note.textContent = "";
  const chip = $("#statusChip"); if (chip) chip.hidden = true;
  const ed = $("#editionChip"); if (ed && state.view !== "daily") ed.hidden = true;
  const tabs = $("#tabs"); if (tabs) tabs.classList.add("is-loading");
  const ind = $("#indicatorsBlock"); if (ind) ind.hidden = true;
  ["#tocBlock", "#archiveBlock"].forEach((sel) => { const n = $(sel); if (n) n.classList.add("is-updating"); });
  const body = $("#tabBody");
  if (body) {
    body.textContent = "";
    body.setAttribute("aria-busy", "true");
    body.append(statusText("리포트를 불러오고 있어요"), skeletonCards());
  }
}
function clearReportLoading() {
  const block = $("#reportBlock"); if (block) block.classList.remove("is-loading");
  const tabs = $("#tabs"); if (tabs) tabs.classList.remove("is-loading");
  ["#tocBlock", "#archiveBlock"].forEach((sel) => { const n = $(sel); if (n) n.classList.remove("is-updating"); });
  const body = $("#tabBody"); if (body) body.removeAttribute("aria-busy");
}
function showLoadError(msg) {
  clearReportLoading();
  const meta = $("#heroMeta"); if (meta) meta.textContent = "";
  const hl = $("#headline"); if (hl) hl.textContent = msg;
  const note = $("#headlineNote"); if (note) note.textContent = "";
  const ind = $("#indicatorsBlock"); if (ind) ind.hidden = true;
  const body = $("#tabBody");
  if (body) {
    body.textContent = "";
    const box = el("div", "empty");
    box.append(el("span", null, `${msg} 잠시 후 다시 시도해 주세요.`));
    const btn = el("button", "btn", "다시 불러오기");
    btn.type = "button";
    btn.addEventListener("click", () => load(state.id));
    box.append(el("br"), btn);
    body.append(box);
  }
}

async function load(id, pushHash = true) {
  const entry = itemFor(id);
  if (!entry) return;
  const seq = ++loadSeq;
  if (reportAbort) reportAbort.abort();
  const ac = new AbortController();
  reportAbort = ac;
  state.id = id;
  updateCalTrigger();
  try {
    startBusy();
    showReportSkeleton();
    const report = await fetchJson(entry.file, ac.signal);
    if (seq !== loadSeq) return;
    state.report = report;
    state.tab = "all";
    clearReportLoading();
    renderAll();
    if (pushHash) {
      history.replaceState(null, "", `#${state.view}/${state.id}`);
    }
  } catch (e) {
    if (e && e.name === "AbortError") return;
    if (seq !== loadSeq) return;
    console.error(e);
    showLoadError("리포트 데이터를 불러오지 못했습니다.");
    if (!booted) {
      bootFailed = true;
      if (window.__alloneSplash) window.__alloneSplash.fail("리포트를 불러오지 못했어요. 잠시 후 다시 시도해 주세요.");
    }
  } finally {
    endBusy();
  }
}

/* ── 렌더 ─────────────────────────────────────────────────── */
function renderAll() {
  renderHero();
  renderTabs();
  renderTabBody();
  renderIndicators();
  renderToc();
  renderArchive();
  $("#footStamp").textContent = "업데이트 " + (state.index.generated_at || "").replace("T", " ").slice(0, 16).replace(/-/g, ".");
  document.title = `${state.report.label} · 금융AllOne`;
}

function renderHero() {
  const r = state.report;
  if (state.view === "daily") {
    $("#heroMeta").textContent = `${r.short_label} ${r.edition} · 항목 ${nf(r.stats.items)}건 · ${nf(r.stats.chars)}자`;
  } else {
    const dayLabel = (r.days_label && r.days_label.includes("근거")) ? "근거 일간" : "일간";
    const base = `${r.range_short} · ${dayLabel} ${nf(r.stats.days)}일`;
    const isBasis = String(r.days_label || "").includes("근거");
    const total = (!isBasis && r.stats.total_items)
      ? ` · 수집 ${nf(r.stats.total_items)}건 중 핵심 ${nf(r.stats.items)}건`
      : ` · 항목 ${nf(r.stats.items)}건`;
    $("#heroMeta").textContent = base + total;
  }
  $("#headline").textContent = r.headline;
  const tagSub = $("#aiTagSub");
  if (tagSub) tagSub.textContent = state.view === "daily" ? "당일 최다 이슈" : "기간 총평";
  const notes = [];
  if (r.summary_note) notes.push(r.summary_note);
  if (r.status_note) notes.push(r.status_note);
  if (r.status === "draft") notes.push("아침 1차 요약 기준입니다. K-EXAONE 2.5 원문이 완료되면 같은 날짜 리포트로 갱신됩니다.");
  $("#headlineNote").textContent = notes.join(" ");
  const chip = $("#statusChip");
  if (r.status === "draft" || r.status === "ongoing") {
    chip.hidden = false;
    chip.className = "chip red";
    chip.textContent = r.status === "draft" ? "1차 요약 · 갱신 예정" : "진행 중";
  } else {
    chip.hidden = true;
  }
  const ed = $("#editionChip");
  ed.hidden = state.view !== "daily";
  ed.textContent = r.edition;
  $("#archiveTitle").textContent = VIEW_TITLE[state.view].archive;
  const n = listFor(state.view).length;
  $("#archiveMeta").textContent = `${n}${VIEW_TITLE[state.view].unit === "회" ? "건" : "개"} · 최신순`;
}

function tabDefs() {
  const r = state.report;
  const counts = Object.fromEntries((r.categories || []).map((c) => [c.id, c.count]));
  const tabs = [{ id: "all", label: state.view === "daily" ? "전체·핵심" : "핵심 요약", n: r.items.length }];
  for (const c of CATS) {
    const n = counts[c.id] || 0;
    if (state.view !== "daily" && n === 0) continue;
    tabs.push({ id: c.id, label: c.label, n });
  }
  tabs.push({ id: "raw", label: "원문", n: null });
  return tabs;
}

function renderTabs() {
  const wrap = $("#tabs");
  wrap.textContent = "";
  for (const t of tabDefs()) {
    const b = el("button", null);
    b.type = "button";
    b.setAttribute("role", "tab");
    b.setAttribute("aria-selected", String(state.tab === t.id));
    b.dataset.tab = t.id;
    b.append(document.createTextNode(t.label));
    if (t.n != null) b.append(el("span", "n", nf(t.n)));
    b.addEventListener("click", () => {
      state.tab = t.id;
      renderTabs();
      renderTabBody();
    });
    wrap.append(b);
  }
}

/* 관련 언론사 원문 — 언론사명 + 헤드라인 + 새 탭 링크만. 기사 본문·발췌는 넣지 않는다. */
function pressBlock(item, limit) {
  const list = Array.isArray(item.sources) ? item.sources.filter((s) => s && safeHref(s.url) && s.headline) : [];
  if (!list.length) return null;
  const box = el("div", "pressbox");
  box.append(el("div", "lbl", "관련 언론사 원문"));
  const show = limit ? list.slice(0, limit) : list;
  for (const s of show) {
    const a = el("a", "press-link");
    a.href = safeHref(s.url);
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.title = `${s.press} · ${s.headline}`;
    a.append(el("span", "p-press", s.press));
    a.append(el("span", "p-hl", s.headline));
    box.append(a);
  }
  if (limit && list.length > limit) {
    const more = el("button", "press-more", `외 ${list.length - limit}건 · 상세에서 보기`);
    more.type = "button";
    more.addEventListener("click", () => openModal(item));
    box.append(more);
  }
  box.append(el("div", "cnote", "헤드라인만 표시합니다. 기사 본문은 링크에서 확인하세요."));
  return box;
}

function itemCard(item) {
  const card = el("article", "card");
  const top = el("div", "card-top");
  top.append(el("span", `badge ${item.category}`, item.category_label));
  if (item.key) top.append(el("span", "badge key", "핵심"));
  top.append(el("span", "date", item.date));
  card.append(top);

  const h3 = el("h3");
  const btn = el("button", null, item.title);
  btn.type = "button";
  btn.addEventListener("click", () => openModal(item));
  h3.append(btn);
  card.append(h3);

  card.append(el("p", "sum", item.summary || ""));

  const box = el("div", "srcbox");
  box.append(el("div", "lbl", "관련 소스"));
  const row = el("button", "src-btn");
  row.type = "button";
  row.append(el("span", "tag", "원문"));
  row.append(el("span", "t", item.title.length > 46 ? item.title.slice(0, 44) + "…" : item.title));
  row.append(el("span", "d", item.date));
  row.addEventListener("click", () => openModal(item));
  box.append(row);

  if (safeHref(item.source_url)) {
    const a = el("a", "src-btn");
    a.href = safeHref(item.source_url);
    a.target = "_blank";
    a.rel = "noopener";
    a.append(el("span", "tag muted", "출처"));
    a.append(el("span", "t", item.source + " 바로가기"));
    a.append(el("span", "d", "↗"));
    box.append(a);
  }
  card.append(box);
  const press = pressBlock(item, 3);
  if (press) card.append(press);
  return card;
}

function tableBlock({ title, columns, rows, note }) {
  const wrap = el("div", "table-wrap");
  const table = el("table", "data");
  if (title) table.append(el("caption", null, title));
  const thead = el("thead");
  const trh = el("tr");
  for (const c of columns) trh.append(el("th", null, c));
  thead.append(trh);
  table.append(thead);
  const tb = el("tbody");
  for (const r of rows) {
    const tr = el("tr");
    r.forEach((c) => tr.append(el("td", null, String(c))));
    tb.append(tr);
  }
  table.append(tb);
  wrap.append(table);
  if (note) wrap.append(el("div", "cnote", note));
  return wrap;
}

function renderTabBody() {
  const r = state.report;
  const body = $("#tabBody");
  body.textContent = "";

  if (state.tab === "raw") {
    renderRaw(body);
    return;
  }

  const q = state.query.trim().toLowerCase();
  let items = r.items.slice();
  if (state.tab !== "all") items = items.filter((i) => i.category === state.tab);
  if (q) {
    items = items.filter((i) =>
      (i.title + " " + i.summary + " " + (i.body || "")).toLowerCase().includes(q)
    );
  }
  if (state.tab === "all" && !q) {
    items.sort((a, b) => Number(b.key || 0) - Number(a.key || 0));
  }

  if (state.tab === "all" && !q) {
    if (r.highlights && r.highlights.length) {
      const hl = el("div", "highlights");
      for (const h of r.highlights) {
        const box = el("div", "hl");
        box.append(el("div", "k", h.label));
        box.append(el("p", null, h.text));
        hl.append(box);
      }
      body.append(hl);
    }
    if (r.comparisons && r.comparisons.length) {
      const wrap = el("div", "comparisons");
      for (const c of r.comparisons) wrap.append(tableBlock(c));
      body.append(wrap);
      body.append(el("div", "note-line", "아래 카드는 이 기간에 수집된 이슈의 핵심 항목입니다. 전체 항목은 목차 보기에서 볼 수 있습니다."));
    }
  }

  if (q) {
    body.append(el("div", "note-line", `"${state.query}" 검색 결과 ${items.length}건`));
  }

  if (!items.length) {
    body.append(el("div", "empty", q ? "검색 결과가 없습니다. 다른 키워드로 찾아보세요." : "이 분야의 수집 항목이 없습니다."));
    return;
  }

  const grid = el("div", "cards");
  for (const it of items) grid.append(itemCard(it));
  body.append(grid);

  if (state.tab === "all" && !q) {
    const rest = r.items.length - items.filter((i) => i.key).length;
    if (rest > 0) body.append(el("div", "note-line", `카드에 담은 핵심 외 ${nf(rest)}건은 아래 ‘목차 보기’에서 확인할 수 있습니다.`));
    if (state.view !== "daily" && r.days && r.days.length) {
      body.append(el("div", "note-line", `이 기간의 분야별 카드는 분량·신호 기준 상위 항목만 담았습니다. 전체 수집분은 아래 일간 리포트에서 확인할 수 있습니다.`));
    }
  }
}

async function renderRaw(target) {
  const r = state.report;
  const panel = el("div", "raw-panel");
  const tools = el("div", "raw-tools");
  tools.append(el("span", "meta", r.raw ? `${nf(r.raw.chars)}자 · 마크다운` : "원문 없음"));
  const right = el("div", "right");
  if (r.raw) {
    const a = el("a", "btn", "원문(.md) 다운로드");
    a.href = r.raw.path;
    a.download = r.raw.path.split("/").pop();
    right.append(a);
  }
  tools.append(right);
  panel.append(tools);
  const md = el("div", "md");
  const skelBox = el("div", "raw-skel");
  skelBox.setAttribute("aria-hidden", "true");
  const widths = ["", "mid", "", "short", "", "mid", "", "short"];
  for (const w of widths) skelBox.append(skel("skel-line" + (w ? " " + w : "")));
  md.append(statusText("원문을 불러오고 있어요"), skelBox);
  panel.append(md);
  target.append(panel);
  if (!r.raw) { md.textContent = "이 리포트에는 원문 파일이 연결돼 있지 않습니다."; return; }
  const mySeq = loadSeq;
  startBusy();
  try {
    const res = await fetch(r.raw.path, { cache: "no-cache" });
    if (!res.ok) throw new Error(`${r.raw.path} ${res.status}`);
    const text = await res.text();
    if (mySeq !== loadSeq) return;
    md.innerHTML = renderMd(text);
  } catch (e) {
    if (mySeq === loadSeq) md.textContent = "원문을 불러오지 못했습니다.";
  } finally {
    endBusy();
  }
}

function renderIndicators() {
  const r = state.report;
  const block = $("#indicatorsBlock");
  if (!r.indicators || !r.indicators.length) { block.hidden = true; return; }
  block.hidden = false;
  $("#indicatorsMeta").textContent = r.indicators_title || "주요 지표";
  const body = $("#indicatorsBody");
  body.textContent = "";
  body.append(
    tableBlock({
      title: null,
      columns: r.indicators_columns || ["지표", "값", "변화", "기준"],
      rows: r.indicators,
    })
  );
  if (r.days && r.days.length) {
    const line = el("div", "note-line", `${r.days_label || "포함된 일간 리포트"}: ` +
      r.days.map((d) => d.date.slice(5).replace("-", "/")).join(" · "));
    body.append(line);
  }
}

function renderToc() {
  const r = state.report;
  const list = $("#tocList");
  list.textContent = "";
  const items = r.items.slice();
  $("#tocMeta").textContent = `${r.label} · 항목 ${nf(r.items.length)}건`;
  const show = state.tocExpanded ? items : items.slice(0, 8);
  for (const it of show) {
    const b = el("button", "toc-item");
    b.type = "button";
    b.append(el("div", "cat", it.category_label));
    const mid = el("div");
    mid.append(el("div", "ttl", it.title));
    mid.append(el("div", "sum", it.summary || ""));
    b.append(mid);
    b.append(el("div", "src", `${it.source} · ${it.date}`));
    b.addEventListener("click", () => openModal(it));
    list.append(b);
  }
  const btn = $("#tocAll");
  if (items.length <= 8) { btn.hidden = true; }
  else {
    btn.hidden = false;
    btn.textContent = state.tocExpanded ? "접기" : `전체 ${nf(items.length)}건 펼치기`;
  }
}

function renderArchive() {
  const grid = $("#archiveGrid");
  grid.textContent = "";
  for (const entry of listFor(state.view)) {
    const card = el("article", "arch");
    const d = el("div", "d", entry.label || entry.short_label);
    if (state.view === "daily") d.append(el("span", "ed", entry.edition || ""));
    if (entry.id === state.id) d.append(el("span", "ed", "· 열람 중"));
    card.append(d);
    const line = el("div", "line");
    if (state.view === "daily") {
      line.append(el("span", null, `항목 ${nf(entry.stats.items)}`));
      line.append(el("span", null, `${nf(entry.stats.chars)}자`));
      line.append(el("span", null, entry.status === "draft" ? "1차 요약" : "발행"));
    } else {
      line.append(el("span", null, entry.range_short));
      line.append(el("span", null, `일간 ${nf(entry.stats.days)}일`));
      line.append(el("span", null, `항목 ${nf(entry.stats.items)}`));
    }
    card.append(line);
    card.append(el("p", "sum", (entry.headline || "").slice(0, 90) + ((entry.headline || "").length > 90 ? "…" : "")));
    const acts = el("div", "acts");
    const open = el("button", null, "요약 보기");
    open.type = "button";
    open.addEventListener("click", () => {
      if (entry.id === state.id) { $("#reportBlock").scrollIntoView({ behavior: "smooth", block: "start" }); return; }
      load(entry.id);
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    acts.append(open);
    const rawLink = el("a", null, "원문(.md)");
    rawLink.href = entry.file;
    rawLink.addEventListener("click", async (ev) => {
      ev.preventDefault();
      const rep = await fetchJson(entry.file);
      if (rep.raw) {
        const a = document.createElement("a");
        a.href = rep.raw.path;
        a.download = rep.raw.path.split("/").pop();
        document.body.append(a);
        a.click();
        a.remove();
      }
    });
    acts.append(rawLink);
    card.append(acts);
    grid.append(card);
  }
}

/* ── 모달 ─────────────────────────────────────────────────── */
let lastFocus = null;
function openModal(item) {
  lastFocus = document.activeElement;
  const r = state.report;
  const badges = $("#modalBadges");
  badges.textContent = "";
  badges.append(el("span", `badge ${item.category}`, item.category_label));
  if (item.key) badges.append(el("span", "badge key", "핵심"));
  if (state.view !== "daily") badges.append(el("span", "badge", item.day || ""));
  $("#modalTitle").textContent = item.title;

  const meta = $("#modalMeta");
  meta.textContent = "";
  meta.append(el("span", null, `출처 ${item.source}`));
  meta.append(el("span", null, `${item.date} · ${nf(item.chars)}자`));
  if (safeHref(item.source_url)) {
    const a = el("a", null, "기관 사이트 ↗");
    a.href = safeHref(item.source_url);
    a.target = "_blank";
    a.rel = "noopener";
    meta.append(a);
  }

  $("#modalBody").innerHTML = renderMd(item.body || item.summary || "");
  const modalPress = $("#modalPress");
  modalPress.textContent = "";
  const pressEl = pressBlock(item, 0);
  if (pressEl) {
    modalPress.append(pressEl);
    modalPress.hidden = false;
  } else {
    modalPress.hidden = true;
  }
  const rawHref = $("#modalRaw");
  rawHref.href = r.raw ? r.raw.path : "#";
  rawHref.download = r.raw ? r.raw.path.split("/").pop() : "";
  $("#modal").hidden = false;
  $("#modal").classList.add("open");
  document.body.style.overflow = "hidden";
  $("#modalClose").focus();
}
function closeModal() {
  $("#modal").classList.remove("open");
  $("#modal").hidden = true;
  document.body.style.overflow = "";
  if (lastFocus && lastFocus.focus) lastFocus.focus();
}

/* ── 발행일 달력 ─────────────────────────────────────────── */
const CAL_DOW = ["일", "월", "화", "수", "목", "금", "토"];
const cal = { month: null, open: false, note: "" };
const pad2 = (n) => String(n).padStart(2, "0");
const ymOf = (dateKey) => String(dateKey || "").slice(0, 7);

function todayKey() {
  const d = new Date();
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
}
function dailyMap() {
  const m = new Map();
  for (const r of state.index.reports || []) m.set(r.date || r.id, r);
  return m;
}
function dailyMonths() {
  return Array.from(new Set((state.index.reports || []).map((r) => ymOf(r.date || r.id)))).sort();
}
function shiftMonth(month, delta) {
  const [y, m] = month.split("-").map(Number);
  const d = new Date(y, m - 1 + delta, 1);
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}`;
}
function monthLabel(month) {
  const [y, m] = month.split("-").map(Number);
  return `${y}년 ${m}월`;
}

function selectDay(key) {
  closeCal();
  if (key !== state.id) load(key);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function renderCal() {
  const panel = $("#calPanel");
  if (!panel) return;
  panel.textContent = "";
  if (state.view === "daily") renderCalDaily(panel);
  else renderCalPeriods(panel);
}

/* 일간 — 월 단위 달력 그리드 */
function renderCalDaily(panel) {
  const list = state.index.reports || [];
  const map = dailyMap();
  const months = dailyMonths();
  const month = cal.month || ymOf((map.get(state.id) || {}).date || todayKey());
  cal.month = month;
  const [y, m] = month.split("-").map(Number);
  const minMonth = months[0] || month;
  const maxMonth = months[months.length - 1] || month;

  const head = el("div", "cal-head");
  const prev = el("button", "cal-nav", "‹");
  prev.type = "button";
  prev.setAttribute("aria-label", "이전 달");
  prev.disabled = month <= minMonth;
  prev.addEventListener("click", () => { cal.month = shiftMonth(month, -1); cal.note = ""; renderCal(); });
  const next = el("button", "cal-nav", "›");
  next.type = "button";
  next.setAttribute("aria-label", "다음 달");
  next.disabled = month >= maxMonth;
  next.addEventListener("click", () => { cal.month = shiftMonth(month, 1); cal.note = ""; renderCal(); });
  head.append(prev, el("strong", "cal-title", monthLabel(month)), next);
  panel.append(head);

  const dow = el("div", "cal-dow");
  CAL_DOW.forEach((d, i) => dow.append(el("span", i === 0 ? "sun" : i === 6 ? "sat" : null, d)));
  panel.append(dow);

  const grid = el("div", "cal-grid");
  const startDow = new Date(y, m - 1, 1).getDay();
  const daysInMonth = new Date(y, m, 0).getDate();
  for (let i = 0; i < startDow; i++) grid.append(el("span", "cal-cell blank"));

  const tKey = todayKey();
  let count = 0;
  for (let day = 1; day <= daysInMonth; day++) {
    const key = `${y}-${pad2(m)}-${pad2(day)}`;
    const entry = map.get(key);
    let cell;
    if (entry) {
      count++;
      cell = el("button", "cal-cell has");
      cell.type = "button";
      cell.dataset.date = key;
      cell.title = `${entry.label} · 항목 ${nf(entry.stats.items)}건` +
        (entry.status === "draft" ? " · 1차 요약" : "");
      cell.setAttribute("aria-label", `${entry.label} 리포트 열기`);
      cell.append(el("span", "num", String(day)), el("i", "dot"));
      if (key === state.id) {
        cell.classList.add("current");
        cell.setAttribute("aria-current", "date");
      }
      cell.addEventListener("click", () => selectDay(key));
    } else {
      cell = el("button", "cal-cell off");
      cell.type = "button";
      cell.disabled = true;
      cell.append(el("span", "num", String(day)));
      cell.setAttribute("aria-label", `${monthLabel(month)} ${day}일 · 발행된 리포트 없음`);
    }
    if (key === tKey) cell.classList.add("today");
    grid.append(cell);
  }
  const tail = (7 - ((startDow + daysInMonth) % 7)) % 7;
  for (let i = 0; i < tail; i++) grid.append(el("span", "cal-cell blank"));
  panel.append(grid);

  const foot = el("div", "cal-foot");
  const today = el("button", "cal-quick", "오늘");
  today.type = "button";
  today.addEventListener("click", () => {
    const t = todayKey();
    if (map.has(t)) { selectDay(t); return; }
    cal.month = ymOf(t);
    cal.note = "오늘 발행된 리포트는 아직 없습니다.";
    renderCal();
  });
  const latest = el("button", "cal-quick primary", "최신 발행일");
  latest.type = "button";
  latest.disabled = !list.length || (list[0] && list[0].id === state.id);
  latest.addEventListener("click", () => { if (list.length) selectDay(list[0].id); });
  foot.append(today, latest);
  const legend = el("span", "cal-legend");
  legend.append(el("i", "dot"), document.createTextNode("발행된 날"));
  foot.append(legend);
  panel.append(foot);

  if (cal.note) panel.append(el("div", "cal-note", cal.note));
  panel.append(el("div", "cal-hint", count
    ? `이 달 발행 ${count}일 · 회색 날짜는 리포트가 없습니다.`
    : "이 달에는 발행된 리포트가 없습니다. 회색 날짜는 선택할 수 없습니다."));
}

/* 주간·월간·분기 — 같은 패널 안의 기간 목록 */
function renderCalPeriods(panel) {
  const list = listFor(state.view);
  panel.append(el("div", "cal-sub", VIEW_TITLE[state.view].archive));
  const wrap = el("div", "cal-periods");
  for (const entry of list) {
    const b = el("button", "cal-period");
    b.type = "button";
    if (entry.id === state.id) b.classList.add("current");
    b.append(el("span", "t", entry.label));
    b.append(el("span", "r", entry.range_short || ""));
    if (entry.id === state.id) b.append(el("span", "now", "열람 중"));
    b.addEventListener("click", () => {
      closeCal();
      if (entry.id !== state.id) load(entry.id);
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    wrap.append(b);
  }
  panel.append(wrap);
}

function updateCalTrigger() {
  const lbl = $("#calTriggerLabel");
  if (!lbl) return;
  const entry = state.id ? itemFor(state.id) : null;
  if (!entry) { lbl.textContent = "발행일 선택"; return; }
  lbl.textContent = state.view === "daily"
    ? entry.label
    : `${entry.label} (${entry.range_short || ""})`;
  if (state.view === "daily") cal.month = ymOf(entry.date || entry.id);
}

function openCal() {
  const panel = $("#calPanel");
  if (!panel) return;
  const entry = state.id ? itemFor(state.id) : null;
  if (state.view === "daily") cal.month = ymOf((entry && (entry.date || entry.id)) || todayKey());
  cal.note = "";
  renderCal();
  panel.hidden = false;
  $("#calWrap").classList.add("open");
  $("#calTrigger").setAttribute("aria-expanded", "true");
  cal.open = true;
}

function closeCal() {
  const panel = $("#calPanel");
  if (!panel || panel.hidden) { cal.open = false; return; }
  panel.hidden = true;
  $("#calWrap").classList.remove("open");
  $("#calTrigger").setAttribute("aria-expanded", "false");
  cal.open = false;
}

function toggleCal() { if (cal.open) closeCal(); else openCal(); }

function switchView(view) {  state.view = view;
  for (const b of document.querySelectorAll("#mainNav button")) {
    b.setAttribute("aria-selected", String(b.dataset.view === view));
  }
  const list = listFor(view);
  if (!list.length) return;
  state.query = "";
  $("#searchInput").value = "";
  closeCal();
  updateCalTrigger();
  load(list[0].id);
}

/* ── 화면 전환 (브리핑 ↔ 지수·금리) ─────────────────────── */
function setApp(app, push = true) {
  state.app = app;
  const isIdx = app === "indices";
  const tabs = document.querySelectorAll("#appNav button");
  for (const b of tabs) b.setAttribute("aria-selected", String(b.dataset.app === app));
  $("#briefView").hidden = isIdx;
  $("#indicesView").hidden = !isIdx;
  $("#mainNav").hidden = isIdx;
  const tools = document.querySelector(".tools");
  if (tools) tools.hidden = isIdx;
  closeCal();
  if (isIdx) {
    document.title = "지수·금리 · 금융AllOne";
    ensureMarket();
  } else if (state.report) {
    document.title = `${state.report.label} · 금융AllOne`;
  }
  if (push) {
    history.replaceState(null, "", isIdx ? `#indices/${MKT.sel}` : `#${state.view}/${state.id}`);
  }
  window.scrollTo({ top: 0, behavior: "auto" });
}

function step(delta) {
  const list = listFor(state.view);
  const idx = list.findIndex((x) => x.id === state.id);
  const next = list[idx + delta];
  if (next) load(next.id);
}

function downloadCurrentRaw() {
  if (!state.report || !state.report.raw) return;
  const a = document.createElement("a");
  a.href = state.report.raw.path;
  a.download = state.report.raw.path.split("/").pop();
  document.body.append(a);
  a.click();
  a.remove();
}

/* ── 초기화 ───────────────────────────────────────────────── */
async function boot() {
  const splash = window.__alloneSplash;
  try {
    state.index = await fetchJson("data/index.json");
  } catch (e) {
    $("#headline").textContent = "데이터를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.";
    console.error(e);
    bootFailed = true;
    if (splash) splash.fail("리포트 목록을 불러오지 못했어요. 잠시 후 다시 시도해 주세요.");
    return;
  }
  const hash = (location.hash || "").replace(/^#/, "");
  let [hv, hid] = hash.split("/");
  const startIdx = hv === "indices";
  if (["daily", "week", "month", "quarter"].includes(hv)) state.view = hv;
  const list = listFor(state.view);
  state.id = (hid && list.some((x) => x.id === hid)) ? hid : (list[0] && list[0].id);
  for (const b of document.querySelectorAll("#mainNav button")) {
    b.setAttribute("aria-selected", String(b.dataset.view === state.view));
  }
  updateCalTrigger();
  if (state.id) await load(state.id, false);

  $("#mainNav").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-view]");
    if (b) switchView(b.dataset.view);
  });
  $("#calTrigger").addEventListener("click", (e) => { e.stopPropagation(); toggleCal(); });
  document.addEventListener("click", (e) => {
    if (!cal.open) return;
    const t = e.target;
    // 패널을 다시 그리면 클릭한 버튼이 DOM에서 떨어져 closest()가 null이 된다 → 내부 클릭으로 본다
    if (t && t.closest && (t.closest("#calWrap") || !document.contains(t))) return;
    closeCal();
  });
  $("#prevBtn").addEventListener("click", () => step(1));
  $("#nextBtn").addEventListener("click", () => step(-1));
  $("#rawBtn").addEventListener("click", downloadCurrentRaw);
  $("#archiveBtn").addEventListener("click", () => $("#archiveBlock").scrollIntoView({ behavior: "smooth" }));
  $("#tocJump").addEventListener("click", () => $("#tocBlock").scrollIntoView({ behavior: "smooth" }));
  $("#tocAll").addEventListener("click", () => {
    state.tocExpanded = !state.tocExpanded;
    renderToc();
  });
  $("#searchInput").addEventListener("input", (e) => {
    state.query = e.target.value;
    state.tab = "all";
    renderTabs();
    renderTabBody();
  });
  $("#modalClose").addEventListener("click", closeModal);
  $("#modal").addEventListener("click", (e) => { if (e.target.id === "modal") closeModal(); });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if ($("#modal").classList.contains("open")) { closeModal(); return; }
    if (cal.open) { closeCal(); $("#calTrigger").focus(); }
  });
  $("#brandLink").addEventListener("click", (e) => { e.preventDefault(); window.scrollTo({ top: 0, behavior: "smooth" }); });

  // 화면 전환 탭 · 지수·금리 새로고침
  $("#appNav").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-app]");
    if (b && b.dataset.app !== state.app) setApp(b.dataset.app);
  });
  $("#idxReload").addEventListener("click", () => ensureMarket(true));

  if (startIdx) {
    if (hid) MKT.sel = hid;
    setApp("indices", false);
  }

  window.addEventListener("hashchange", () => {
    const h = (location.hash || "").replace(/^#/, "");
    const [v, id] = h.split("/");
    if (v === "indices") {
      if (state.app !== "indices") setApp("indices", false);
      if (id && MKT.data && MKT.data.indices.some((x) => x.id === id) && id !== MKT.sel) {
        MKT.sel = id;
        renderIdxCards();
        renderIdxChart();
      }
      return;
    }
    if (!["daily", "week", "month", "quarter"].includes(v)) return;
    if (state.app !== "brief") setApp("brief", false);
    const list = listFor(v);
    if (!list.length) return;
    const target = (id && list.some((x) => x.id === id)) ? id : list[0].id;
    if (v === state.view && target === state.id) return;
    state.view = v;
    for (const b of document.querySelectorAll("#mainNav button")) {
      b.setAttribute("aria-selected", String(b.dataset.view === v));
    }
    state.query = "";
    $("#searchInput").value = "";
    closeCal();
    load(target, false);
  });

  booted = true;
  if (!bootFailed && splash) splash.hide();
}

/* ══ 지수·금리 화면 ═══════════════════════════════════════════ */
const IDX_PERIODS = [
  { id: "daily", label: "일간", win: 66, kind: "daily", span: "최근 3개월" },
  { id: "weekly", label: "주간", win: 104, kind: "weekly", span: "최근 2년" },
  { id: "monthly", label: "월간", win: 60, kind: "monthly", span: "최근 5년" },
  { id: "quarterly", label: "분기간", win: 29, kind: "quarterly", span: "최근 7년" },
  { id: "annual", label: "연간", win: 0, kind: "annual", span: "최근 7년" },
];
const MKT = {
  data: null,
  sel: "kospi",
  period: "daily",
  rateMonths: 84,
  off: new Set(),
  charts: [],
};

function fmtNum(v, dp = 2) {
  if (v == null || !isFinite(v)) return "-";
  return Number(v).toLocaleString("ko-KR", { minimumFractionDigits: dp, maximumFractionDigits: dp });
}
function fmtSigned(v, dp = 2) {
  if (v == null || !isFinite(v)) return "-";
  const s = Math.abs(v).toLocaleString("ko-KR", { minimumFractionDigits: dp, maximumFractionDigits: dp });
  return (v > 0 ? "▲ " : v < 0 ? "▼ " : "– ") + s;
}
const dirOf = (v) => (v > 0 ? "up" : v < 0 ? "down" : "flat");
const idxById = (id) => (MKT.data ? MKT.data.indices.find((x) => x.id === id) : null);

function ptLabel(d, kind) {
  const [y, m] = String(d).split("-");
  if (kind === "daily") return `${+m}.${+String(d).split("-")[2]}`;
  if (kind === "weekly" || kind === "monthly") return `${y.slice(2)}.${m}`;
  if (kind === "quarterly") return `${y.slice(2)} ${Math.floor((+m - 1) / 3) + 1}Q`;
  return y;
}
function ptFull(d, kind) {
  const [y, m, dd] = String(d).split("-");
  if (kind === "daily") return `${y}년 ${+m}월 ${+dd}일`;
  if (kind === "weekly") return `${y}년 ${+m}월 ${+dd}일 주간 종가`;
  if (kind === "monthly") return `${y}년 ${+m}월`;
  if (kind === "quarterly") return `${y}년 ${Math.floor((+m - 1) / 3) + 1}분기`;
  return `${y}년`;
}
function ptShort(d, kind) {
  const [y, m, dd] = String(d).split("-");
  if (kind === "monthly") return `${y.slice(2)}.${m}`;
  if (kind === "quarterly") return `${y.slice(2)} ${Math.floor((+m - 1) / 3) + 1}Q`;
  if (kind === "annual") return y;
  return `${+m}.${+dd}`;
}

/* ── 공용 라인 차트 (SVG · 크로스헤어 · 툴팁) ────────────── */
const CHART_OBS = new WeakMap();
function lineChart(host, series, opt = {}) {
  host.textContent = "";
  const wrap = host;
  const tip = el("div", "chart-tip");
  wrap.append(tip);
  const o = { dp: 2, kind: "daily", area: series.length === 1, unit: "", ...opt };
  let lastIdx = -1;

  const draw = () => {
    const W = Math.max(260, wrap.clientWidth || 680);
    const H = Math.max(160, wrap.clientHeight || 300);
    const pad = { l: 56, r: 14, t: 14, b: 26 };
    const pw = Math.max(10, W - pad.l - pad.r);
    const ph = Math.max(10, H - pad.t - pad.b);
    const live = series.filter((s) => s.data && s.data.length);
    wrap.querySelectorAll("svg").forEach((n) => n.remove());
    wrap.querySelectorAll(".chart-empty").forEach((n) => n.remove());
    if (!live.length) {
      wrap.insertBefore(el("div", "chart-empty", "표시할 데이터가 없습니다."), tip);
      return;
    }

    // x축은 모든 계열이 공유하는 라벨 목록(월 등)으로 맞춘다
    const xList = o.xList && o.xList.length ? o.xList : live[0].data.map((p) => p[0]);
    const xPos = new Map(xList.map((d, i) => [d, i]));
    const nx = xList.length;
    const maps = live.map((s) => new Map(s.data.map((p) => [p[0], p[1]])));

    const all = [];
    live.forEach((s, si) => {
      for (const p of s.data) if (maps[si].has(p[0])) all.push(p[1]);
    });
    let lo = Math.min(...all), hi = Math.max(...all);
    if (hi === lo) { hi += Math.abs(hi || 1) * 0.01; lo -= Math.abs(lo || 1) * 0.01; }
    const m = (hi - lo) * 0.08;
    lo -= m; hi += m;
    const X = (i) => pad.l + (nx <= 1 ? pw / 2 : (i / (nx - 1)) * pw);
    const Y = (v) => pad.t + ph - ((v - lo) / (hi - lo)) * ph;

    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.setAttribute("width", W);
    svg.setAttribute("height", H);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", o.ariaLabel || "추이 그래프");
    const add = (tag, attrs, parent) => {
      const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
      for (const k in attrs) node.setAttribute(k, attrs[k]);
      (parent || svg).append(node);
      return node;
    };

    // 가로 눈금
    const ticks = 4;
    for (let i = 0; i <= ticks; i++) {
      const v = lo + ((hi - lo) * i) / ticks;
      const y = Y(v);
      add("line", { x1: pad.l, x2: W - pad.r, y1: y, y2: y, stroke: i === 0 ? "#e5e8eb" : "#eef1f4", "stroke-width": 1 });
      const t = add("text", {
        x: pad.l - 9, y: y + 3.5, "text-anchor": "end",
        "font-size": "10.5", fill: "#8b95a1", "font-weight": "600",
      });
      t.textContent = fmtNum(v, o.dp);
    }

    // 시간축 눈금 (최대 5개)
    const xCount = Math.min(5, nx);
    const seen = new Set();
    for (let i = 0; i < xCount; i++) {
      const idx = xCount === 1 ? 0 : Math.round((i / (xCount - 1)) * (nx - 1));
      if (seen.has(idx)) continue;
      seen.add(idx);
      const t = add("text", {
        x: X(idx), y: H - 8, "text-anchor": i === 0 ? "start" : i === xCount - 1 ? "end" : "middle",
        "font-size": "10.5", fill: "#8b95a1", "font-weight": "600",
      });
      t.textContent = ptLabel(xList[idx], o.kind);
    }

    // 선
    live.forEach((s, si) => {
      const pts = s.data.map((p, i) => [X(xPos.has(p[0]) ? xPos.get(p[0]) : i), Y(p[1])]);
      if (!pts.length) return;
      if (o.area && pts.length > 1) {
        const gid = `g-${s.id}-${Math.random().toString(36).slice(2, 8)}`;
        const grad = add("linearGradient", { id: gid, x1: 0, y1: 0, x2: 0, y2: 1 });
        add("stop", { offset: "0%", "stop-color": s.color, "stop-opacity": 0.16 }, grad);
        add("stop", { offset: "100%", "stop-color": s.color, "stop-opacity": 0 }, grad);
        const dArea = `M${pts[0][0]},${pad.t + ph} ` + pts.map((p) => `L${p[0]},${p[1]}`).join(" ") +
          ` L${pts[pts.length - 1][0]},${pad.t + ph} Z`;
        add("path", { d: dArea, fill: `url(#${gid})`, stroke: "none" });
      }
      const d = pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(2)},${p[1].toFixed(2)}`).join(" ");
      add("path", {
        d, fill: "none", stroke: s.color, "stroke-width": o.area ? 2.2 : 2,
        "stroke-linejoin": "round", "stroke-linecap": "round",
      });
      const last = pts[pts.length - 1];
      add("circle", { cx: last[0], cy: last[1], r: 3.4, fill: "#fff", stroke: s.color, "stroke-width": 2.2 });
    });

    // 크로스헤어 + 툴팁
    const cross = add("g", { opacity: 0 });
    const vline = add("line", { y1: pad.t, y2: pad.t + ph, stroke: "#b0b8c1", "stroke-width": 1, "stroke-dasharray": "3 3" }, cross);
    const dots = live.map((s) => add("circle", { r: 4, fill: "#fff", stroke: s.color, "stroke-width": 2, opacity: 0 }, cross));
    const hit = add("rect", {
      x: pad.l, y: pad.t, width: pw, height: ph, fill: "transparent", style: "cursor:crosshair",
    });

    const move = (ev) => {
      const rect = svg.getBoundingClientRect();
      const px = ((ev.clientX - rect.left) / rect.width) * W;
      let idx = Math.round(((px - pad.l) / pw) * (nx - 1));
      idx = Math.max(0, Math.min(nx - 1, idx));
      lastIdx = idx;
      const label = xList[idx];
      const x = X(idx);
      vline.setAttribute("x1", x);
      vline.setAttribute("x2", x);
      let anchorY = null;
      live.forEach((s, si) => {
        const v = maps[si].get(label);
        if (v == null) { dots[si].setAttribute("opacity", 0); return; }
        dots[si].setAttribute("cx", x);
        dots[si].setAttribute("cy", Y(v));
        dots[si].setAttribute("opacity", 1);
        if (anchorY == null) anchorY = Y(v);
      });
      cross.setAttribute("opacity", 1);
      let html = `<div class="d">${esc(ptFull(label, o.kind))}</div>`;
      live.forEach((s, si) => {
        const v = maps[si].get(label);
        if (v == null) return;
        html += `<div class="row"><i style="background:${esc(s.color)}"></i>${fmtNum(v, o.dp)}${esc(o.unit)}` +
          (live.length > 1 ? `<span style="font-weight:600;color:#8b95a1;font-size:11px">${esc(s.name)}</span>` : "") + `</div>`;
      });
      tip.innerHTML = html;
      tip.classList.add("on");
      const left = Math.min(Math.max(x, 76), Math.max(76, W - 76));
      tip.style.left = `${left}px`;
      tip.style.top = `${Math.max(52, (anchorY == null ? pad.t : anchorY) - 10)}px`;
    };
    const leave = () => {
      cross.setAttribute("opacity", 0);
      tip.classList.remove("on");
    };
    hit.addEventListener("pointermove", move);
    hit.addEventListener("pointerdown", move);
    hit.addEventListener("pointerleave", leave);
    wrap.append(svg);
    wrap.appendChild(tip);
  };

  draw();
  let raf = 0;
  const prev = CHART_OBS.get(wrap);
  if (prev) prev.disconnect();
  const mo = new ResizeObserver(() => {
    cancelAnimationFrame(raf);
    raf = requestAnimationFrame(draw);
  });
  mo.observe(wrap);
  CHART_OBS.set(wrap, mo);
}

/* ── 데이터 로드 ─────────────────────────────────────────── */
function showIndicesSkeleton() {
  const cards = $("#idxCards");
  if (cards) {
    cards.textContent = "";
    cards.append(statusText("시장 지표를 불러오고 있어요"));
    for (let i = 0; i < 8; i++) {
      const c = el("div", "idx-card skel-idx");
      c.setAttribute("aria-hidden", "true");
      c.append(skel("skel-pill"), skel("skel-line skel-num"), skel("skel-pill"), skel("skel-spark"), skel("skel-line mid"));
      cards.append(c);
    }
  }
  const chartBlock = $("#idxChartBlock");
  if (chartBlock) chartBlock.classList.add("is-loading");
  const title = $("#idxChartTitle"); if (title) title.textContent = "시장 지수";
  const chartMeta = $("#idxChartMeta"); if (chartMeta) chartMeta.textContent = "";
  const price = $("#idxPrice"); if (price) price.textContent = "–";
  const delta = $("#idxDelta"); if (delta) { delta.textContent = ""; delta.className = "delta"; }
  const seg = $("#idxSeg"); if (seg) seg.textContent = "";
  const stats = $("#idxStats"); if (stats) stats.textContent = "";
  const host = $("#idxHost");
  if (host) { host.textContent = ""; host.append(skel("skel-chart")); }
  const note = $("#idxNote"); if (note) note.textContent = "";
  const ratesMeta = $("#ratesMeta"); if (ratesMeta) ratesMeta.textContent = "";
  const rates = $("#ratesBody");
  if (rates) {
    rates.textContent = "";
    const g = el("div", "rate-grid");
    g.setAttribute("aria-hidden", "true");
    for (let i = 0; i < 8; i++) {
      const c = el("div", "rate-card skel-rate");
      c.append(skel("skel-line mid"), skel("skel-line skel-num-sm"), skel("skel-line short"));
      g.append(c);
    }
    rates.append(g);
  }
}
function clearIndicesSkeleton() {
  const chartBlock = $("#idxChartBlock");
  if (chartBlock) chartBlock.classList.remove("is-loading");
}

async function ensureMarket(force = false) {
  if (MKT.data && !force) { renderIndices(); return; }
  const meta = $("#idxMeta");
  if (meta) meta.textContent = "시장 데이터를 불러오는 중…";
  const first = !MKT.data;
  startBusy();
  if (first) showIndicesSkeleton();
  try {
    MKT.data = await fetchJson(`data/market_indices.json${force ? `?v=${Date.now()}` : ""}`);
  } catch (e) {
    console.error(e);
    clearIndicesSkeleton();
    if (meta) meta.textContent = "시장 데이터를 불러오지 못했습니다.";
    const body = $("#idxCards");
    if (body) { body.textContent = ""; body.append(el("div", "empty", "data/market_indices.json 을 불러오지 못했습니다. 새로고침을 눌러 다시 시도해 주세요.")); }
    return;
  } finally {
    endBusy();
  }
  if (MKT.data.indices && !MKT.data.indices.some((i) => i.id === MKT.sel)) MKT.sel = MKT.data.indices[0].id;
  renderIndices();
}

function renderIndices() {
  if (!MKT.data) return;
  clearIndicesSkeleton();
  const d = MKT.data;
  const doc = $("#idxMeta");
  if (doc) {
    const latest = d.indices.reduce((a, b) => (a.date > b.date ? a : b));
    const h = d.history || {};
    doc.textContent = `기준 ${latest.date.replace(/-/g, ".")} · 지수 ${d.indices.length}종` +
      (h.start ? ` · ${h.start.slice(0, 7).replace("-", ".")}~ (${h.years}년치)` : "") +
      ` · 수집 ${String(d.generated_at || "").slice(0, 16).replace("T", " ").replace(/-/g, ".")}`;
  }
  renderIdxCards();
  renderIdxChart();
  renderRates();
}

function sparkSvg(vals, dir) {
  const w = 100, h = 30;
  if (!vals || vals.length < 2) return "";
  const min = Math.min(...vals), max = Math.max(...vals);
  const rng = max - min || 1;
  const xy = vals.map((v, i) => [
    (i / (vals.length - 1)) * w,
    h - 3 - ((v - min) / rng) * (h - 6),
  ]);
  const line = xy.map((p) => `${p[0].toFixed(2)},${p[1].toFixed(2)}`).join(" ");
  const area = `0,${h} ` + line + ` ${w},${h}`;
  const color = dir === "down" ? "#2f6fd0" : dir === "up" ? "#d0342c" : "#8b95a1";
  return `<svg class="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true">` +
    `<polygon points="${area}" fill="${color}" opacity="0.08"></polygon>` +
    `<polyline points="${line}" fill="none" stroke="${color}" stroke-width="1.6" ` +
    `vector-effect="non-scaling-stroke" stroke-linejoin="round" stroke-linecap="round"></polyline></svg>`;
}

function renderIdxCards() {
  const box = $("#idxCards");
  if (!box) return;
  box.textContent = "";
  for (const it of MKT.data.indices) {
    const dir = dirOf(it.change);
    const card = el("button", "idx-card");
    card.type = "button";
    card.dataset.id = it.id;
    card.setAttribute("aria-pressed", String(it.id === MKT.sel));
    card.setAttribute("aria-label", `${it.name} ${it.value} ${fmtSigned(it.change, it.dp)} ${fmtNum(it.pct, 2)}%`);

    const head = el("div", "head");
    const nm = el("span", "nm", it.name);
    nm.append(el("em", null, it.short));
    head.append(nm);
    if (it.intraday) head.append(el("span", "live", "장중"));
    card.append(head);

    const val = el("div", "val", fmtNum(it.value, it.dp));
    val.append(el("span", "u", it.unit));
    card.append(val);

    card.append(el("div", `chg ${dir}`, `${fmtSigned(it.change, it.dp)} (${fmtNum(it.pct, 2)}%)`));
    card.insertAdjacentHTML("beforeend", sparkSvg(it.spark, dir));
    const foot = el("div", "foot");
    foot.append(el("span", null, it.market));
    foot.append(el("span", null, it.date.slice(5).replace("-", ".")));
    card.append(foot);

    card.addEventListener("click", () => {
      if (MKT.sel === it.id) return;
      MKT.sel = it.id;
      renderIdxCards();
      renderIdxChart();
      history.replaceState(null, "", `#indices/${it.id}`);
    });
    box.append(card);
  }
}

function renderIdxChart() {
  const it = idxById(MKT.sel);
  if (!it) return;
  const seg = $("#idxSeg");
  if (seg && !seg.childElementCount) {
    for (const p of IDX_PERIODS) {
      const b = el("button", null, p.label);
      b.type = "button";
      b.dataset.period = p.id;
      b.setAttribute("role", "tab");
      b.setAttribute("aria-selected", String(p.id === MKT.period));
      b.addEventListener("click", () => {
        MKT.period = p.id;
        seg.querySelectorAll("button").forEach((x) => x.setAttribute("aria-selected", String(x.dataset.period === p.id)));
        renderIdxChart();
      });
      seg.append(b);
    }
  }
  if (seg) seg.querySelectorAll("button").forEach((x) => x.setAttribute("aria-selected", String(x.dataset.period === MKT.period)));

  const pdef = IDX_PERIODS.find((p) => p.id === MKT.period) || IDX_PERIODS[0];
  const raw = (it.series && it.series[pdef.kind]) || [];
  const data = pdef.win > 0 ? raw.slice(-pdef.win) : raw;

  $("#idxChartTitle").textContent = it.name;
  $("#idxChartMeta").textContent = `${it.symbol} · ${it.market}`;
  const price = $("#idxPrice");
  price.textContent = fmtNum(it.value, it.dp);
  price.append(el("span", "u", it.unit));
  const delta = $("#idxDelta");
  const dir = dirOf(it.change);
  delta.className = `delta ${dir}`;
  delta.textContent = "";
  delta.append(el("span", null, `${fmtSigned(it.change, it.dp)} (${fmtNum(it.pct, 2)}%)`));
  delta.append(el("span", "txt", `${it.intraday ? "장중 기준" : `${it.date.replace(/-/g, ".")} 종가`} · 전일 ${fmtNum(it.prev, it.dp)}`));

  // 기간 통계
  const stats = $("#idxStats");
  stats.textContent = "";
  let pdir = dirOf(it.change);
  if (data.length) {
    const vals = data.map((p) => p[1]);
    const first = data[0][1], last = data[data.length - 1][1];
    const diff = last - first;
    const pct = first ? (diff / first) * 100 : 0;
    pdir = dirOf(diff);
    let hi = data[0], lowI = data[0];
    for (const p of data) { if (p[1] > hi[1]) hi = p; if (p[1] < lowI[1]) lowI = p; }
    const cell = (k, v, sub, cls) => {
      const s = el("div", "st");
      s.append(el("div", "k", k));
      s.append(el("div", `v ${cls || ""}`, v));
      if (sub) s.append(el("div", "d", sub));
      return s;
    };
    stats.append(cell("기간 변동", `${fmtSigned(diff, it.dp)}`, `${fmtNum(pct, 2)}%`, dirOf(diff)));
    stats.append(cell("기간 최고", fmtNum(hi[1], it.dp), ptShort(hi[0], pdef.kind)));
    stats.append(cell("기간 최저", fmtNum(lowI[1], it.dp), ptShort(lowI[0], pdef.kind)));
    stats.append(cell("기간 시작", fmtNum(first, it.dp), ptShort(data[0][0], pdef.kind)));
    stats.append(cell("52주 최고", fmtNum(it.high52, it.dp), `최저 ${fmtNum(it.low52, it.dp)} · 최근 1년`));
  }

  const color = pdir === "down" ? "#2f6fd0" : pdir === "up" ? "#d0342c" : "#8b95a1";
  lineChart($("#idxHost"), [{
    id: it.id, name: it.name, color,
    data: data.map((p) => [p[0], p[1]]),
  }], { kind: pdef.kind, dp: it.dp, unit: it.unit === "pt" ? "" : it.unit, area: true, ariaLabel: `${it.name} ${pdef.label} 추이` });

  $("#idxNote").textContent = "";
  const noteTxt = `${pdef.label} ${data.length}개 지점 · ${pdef.span} (${data.length ? data[0][0].slice(0, 7).replace("-", ".") : "-"}~` +
    `${data.length ? data[data.length - 1][0].slice(0, 7).replace("-", ".") : "-"}) · 기준 ${it.date}${it.intraday ? " (장중)" : " 종가"} · 출처 `;
  const note = el("span");
  note.textContent = noteTxt;
  $("#idxNote").append(note);
  const srcUrl = safeHref(it.source_url);
  if (srcUrl) {
    const a = el("a", null, `${it.source} ↗`);
    a.href = srcUrl;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    $("#idxNote").append(a);
  }
}

function rateCard({ k, sub, value, unit = "%", change, changeText, note, source, url, soft }) {
  const card = el("div", `rate-card${soft ? " soft" : ""}`);
  const head = el("div", "k", k);
  if (sub) head.append(el("em", null, sub));
  card.append(head);
  const v = el("div", "v", value);
  if (unit) v.append(el("span", "u", unit));
  card.append(v);
  if (changeText) card.append(el("div", `c ${dirOf(change || 0)}`, changeText));
  if (note) card.append(el("div", "s", note));
  if (source && safeHref(url)) {
    const s = el("div", "s");
    const a = el("a", null, `${source} ↗`);
    a.href = safeHref(url);
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    s.append(a);
    card.append(s);
  }
  return card;
}

function renderRates() {
  const r = MKT.data.rates;
  const body = $("#ratesBody");
  if (!body) return;
  body.textContent = "";
  if (!r) {
    body.append(el("div", "empty", "금리 데이터가 없습니다."));
    return;
  }
  $("#ratesMeta").textContent = `한국은행·미국 연준·은행연합회·금융투자협회 공시 기준`;

  // 1) 정책금리
  const g1 = el("div", "rate-group");
  g1.append(el("h3", null, "정책금리"));
  const g1grid = el("div", "rate-grid");
  for (const p of r.policy || []) {
    if (p.id === "bok") {
      const up = p.change > 0;
      g1grid.append(rateCard({
        k: p.name, sub: "한국은행",
        value: fmtNum(p.value, p.dp),
        change: p.change,
        changeText: `${fmtSigned(p.change, 2)}%p · ${p.date.replace(/-/g, ".")} ${up ? "인상" : p.change < 0 ? "인하" : "동결"}`,
        note: p.decision_note || "",
        source: p.source, url: p.source_url,
      }));
    } else if (p.id === "fed") {
      g1grid.append(rateCard({
        k: p.name, sub: "FOMC",
        value: (p.range_label || fmtNum(p.value, 2)).replace("~", "~"),
        change: p.change,
        changeText: `${fmtSigned(p.change, 2)}%p · ${p.date.replace(/-/g, ".")} ${p.change > 0 ? "인상" : p.change < 0 ? "인하" : "동결"}`,
        note: `중간값 ${fmtNum(p.value, 3)}% · 목표범위 ${p.range_label}%`,
        source: p.source, url: p.source_url,
      }));
    }
  }
  g1.append(g1grid);
  body.append(g1);

  // 2) COFIX
  const c = r.cofix;
  if (c) {
    const g2 = el("div", "rate-group");
    const h = el("h3", null, "COFIX · 자금조달비용지수");
    h.append(el("span", "meta", `${c.month.replace("-", "년 ")}월 기준 · ${c.announced.replace(/-/g, ".")} 공시`));
    g2.append(h);
    const grid = el("div", "rate-grid");
    for (const v of c.values) {
      grid.append(rateCard({
        k: v.name, sub: "COFIX",
        value: fmtNum(v.value, 2),
        change: v.change,
        changeText: `${fmtSigned(v.change, 2)}%p 전월 대비`,
        note: `직전 ${fmtNum(v.prev, 2)}% · 공시 ${c.announced.replace(/-/g, ".")}`,
      }));
    }
    if (c.short_term) {
      grid.append(rateCard({
        k: "단기 COFIX", sub: "주간",
        value: fmtNum(c.short_term.value, 2),
        change: 0,
        changeText: `공시 ${c.short_term.date.replace(/-/g, ".")}`,
        note: `대상 ${String(c.short_term.period).replace(/\//g, ".")}`,
        soft: true,
      }));
    }
    g2.append(grid);
    g2.append(el("div", "chart-note",
      "COFIX는 매월 15일 15시 은행연합회가 공시하며, 공시값은 다음 영업일부터 다음 공시 전일까지 적용됩니다. " +
      `공시 이력은 ${c.monthly.length}개월(${c.monthly[0][0].replace("-", ".")}~` +
      `${c.monthly[c.monthly.length - 1][0].replace("-", ".")})까지 보관합니다.`));
    body.append(g2);
  }

  // 3) 시장금리 (국고채 + 미국채 10년)
  const g3 = el("div", "rate-group");
  g3.append(el("h3", null, "시장금리"));
  const grid3 = el("div", "rate-grid");
  for (const b of r.bonds || []) {
    grid3.append(rateCard({
      k: b.name, sub: "KTB",
      value: fmtNum(b.value, 3),
      change: b.change,
      changeText: `${fmtSigned(b.change * 100, 1)}bp · ${b.date.replace(/-/g, ".")} 종가`,
      source: b.source, url: "https://www.kofiabond.or.kr/",
    }));
  }
  const ust = idxById("ust10y");
  if (ust) {
    grid3.append(rateCard({
      k: "미국채 10년물", sub: "US 10Y",
      value: fmtNum(ust.value, 3),
      change: ust.change,
      changeText: `${fmtSigned(ust.change * 100, 1)}bp · ${ust.date.replace(/-/g, ".")}`,
      note: "국채 금리 추이 그래프에 함께 표시됩니다.",
      source: "Yahoo Finance", url: ust.source_url,
    }));
  }
  g3.append(grid3);
  if (r.bonds_note) g3.append(el("div", "chart-note", r.bonds_note));
  body.append(g3);

  // 4) 추이 비교 그래프
  if (r.comparison && r.comparison.series && r.comparison.series.length) {
    const g4 = el("div", "rate-group");
    const h = el("h3", null, "금리 추이 비교");
    const seg = el("div", "seg");
    seg.setAttribute("role", "tablist");
    seg.setAttribute("aria-label", "금리 추이 기간");
    for (const [m, label] of [[12, "1년"], [36, "3년"], [60, "5년"], [84, "7년"]]) {
      const b = el("button", null, label);
      b.type = "button";
      b.dataset.months = m;
      b.setAttribute("aria-selected", String(MKT.rateMonths === m));
      b.addEventListener("click", () => {
        MKT.rateMonths = m;
        renderRates();
      });
      seg.append(b);
    }
    h.append(seg);
    g4.append(h);

    const card = el("div", "chart-card");
    const legend = el("div", "legend");
    const visible = r.comparison.series.filter((s) => s.data.length && !MKT.off.has(s.id));
    for (const s of r.comparison.series) {
      if (!s.data.length) continue;
      const b = el("button");
      b.type = "button";
      b.setAttribute("aria-pressed", String(!MKT.off.has(s.id)));
      const dot = el("i");
      dot.style.background = s.color;
      b.append(dot, document.createTextNode(s.name));
      b.addEventListener("click", () => {
        if (MKT.off.has(s.id)) MKT.off.delete(s.id);
        else if (r.comparison.series.filter((x) => x.data.length && !MKT.off.has(x.id)).length > 1) MKT.off.add(s.id);
        renderRates();
      });
      legend.append(b);
    }
    card.append(legend);
    const host = el("div", "chart-host");
    host.style.height = "300px";
    card.append(host);
    const months = r.comparison.months.slice(-MKT.rateMonths);
    card.append(el("div", "chart-note",
      `월 기준 ${months[0].replace("-", ".")}~${months[months.length - 1].replace("-", ".")} (${months.length}개월) · ` +
      "한국은행 기준금리와 연준 목표범위(중간값)는 월말 적용값, COFIX는 공시된 대상월 값, 미국채 10년물은 월말 종가입니다."));
    g4.append(card);
    body.append(g4);

    const series = visible.map((s) => ({
      id: s.id, name: s.name, color: s.color,
      data: s.data.filter((p) => p[0] >= months[0]),
    })).filter((s) => s.data.length);
    lineChart(host, series, { kind: "monthly", dp: 2, unit: "%", xList: months, ariaLabel: "금리 추이 비교 그래프" });
  }

  // 5) 최근 변동 이력 표
  const bok = (r.policy || []).find((p) => p.id === "bok");
  const fed = (r.policy || []).find((p) => p.id === "fed");
  if (bok || fed) {
    const rows = [];
    const bokCh = (bok && bok.changes ? bok.changes.slice(-5).reverse() : []);
    const fedCh = (fed && fed.changes ? fed.changes.slice(-5).reverse() : []);
    for (let i = 0; i < Math.max(bokCh.length, fedCh.length); i++) {
      const b = bokCh[i], f = fedCh[i];
      rows.push([
        b ? `한국은행 · ${b[0].replace(/-/g, ".")}` : "",
        b ? `${fmtNum(b[1], 2)}%` : "",
        f ? `연준 · ${f[0].replace(/-/g, ".")}` : "",
        f ? `${fmtNum(f[1], 2)}~${fmtNum(f[2], 2)}%` : "",
      ]);
    }
    const box = el("div", "rate-table");
    const cap = el("div", "cap", "최근 기준금리 변동");
    cap.append(el("span", null, "한국은행 기준금리 추이 · 연준 FOMC 목표범위"));
    box.append(cap);
    box.append(tableBlock({
      title: null,
      columns: ["한국은행", "기준금리", "미국 연준", "목표범위"],
      rows,
    }));
    body.append(box);
  }
}

boot();
