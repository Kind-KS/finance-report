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
  view: "daily",
  id: null,
  report: null,
  tab: "all",
  query: "",
  tocExpanded: false,
};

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
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
function inline(s) {
  return esc(s)
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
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
async function fetchJson(path) {
  const res = await fetch(path, { cache: "no-cache" });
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

async function load(id, pushHash = true) {
  const entry = itemFor(id);
  if (!entry) return;
  state.id = id;
  updateCalTrigger();
  try {
    state.report = await fetchJson(entry.file);
  } catch (e) {
    $("#headline").textContent = "리포트 데이터를 불러오지 못했습니다.";
    console.error(e);
    return;
  }
  state.tab = "all";
  renderAll();
  if (pushHash) {
    history.replaceState(null, "", `#${state.view}/${state.id}`);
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
  const list = Array.isArray(item.sources) ? item.sources.filter((s) => s && s.url && s.headline) : [];
  if (!list.length) return null;
  const box = el("div", "pressbox");
  box.append(el("div", "lbl", "관련 언론사 원문"));
  const show = limit ? list.slice(0, limit) : list;
  for (const s of show) {
    const a = el("a", "press-link");
    a.href = s.url;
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
  top.append(el("span", "date", state.view === "daily" ? `12.${item.date.split(".")[1]}` : item.date));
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

  if (item.source_url) {
    const a = el("a", "src-btn");
    a.href = item.source_url;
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
  const md = el("div", "md", "원문을 불러오는 중…");
  panel.append(md);
  target.append(panel);
  if (!r.raw) { md.textContent = "이 리포트에는 원문 파일이 연결돼 있지 않습니다."; return; }
  try {
    const res = await fetch(r.raw.path, { cache: "no-cache" });
    const text = await res.text();
    md.innerHTML = renderMd(text);
  } catch (e) {
    md.textContent = "원문을 불러오지 못했습니다.";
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
  if (item.source_url) {
    const a = el("a", null, "기관 사이트 ↗");
    a.href = item.source_url;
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

function switchView(view) {
  state.view = view;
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
  try {
    state.index = await fetchJson("data/index.json");
  } catch (e) {
    $("#headline").textContent = "데이터를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.";
    console.error(e);
    return;
  }
  const hash = (location.hash || "").replace(/^#/, "");
  let [hv, hid] = hash.split("/");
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

  window.addEventListener("hashchange", () => {
    const h = (location.hash || "").replace(/^#/, "");
    const [v, id] = h.split("/");
    if (!["daily", "week", "month", "quarter"].includes(v)) return;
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
}

boot();
