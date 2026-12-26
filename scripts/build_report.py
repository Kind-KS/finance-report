#!/usr/bin/env python3
"""금융AllOne — 브리핑 원문(.md) → 정적 웹앱 데이터(JSON) 빌더.

사용법
  python3 scripts/build_report.py                 # 등록된 전체 원문 다시 빌드 + index.json
  python3 scripts/build_report.py --md FILE --date 2026-12-12   # 새 원문 1건 추가
  python3 scripts/build_report.py --only 2026-12-11             # 특정 날짜만 다시 빌드
  python3 scripts/build_report.py --legacy-export               # 옛 data/index.json 호환본도 갱신

매일 아침 브리핑(scheduled-actions/my-day-preparation)이 끝난 뒤
`python3 scripts/build_report.py --md downloads/exaone_briefing_YYYYMMDD.md --date YYYY-MM-DD`
를 실행하고 commit/push 하면 Vercel 이 자동 재배포한다.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
RAW = os.path.join(DATA, "raw")
REPORTS = os.path.join(DATA, "reports")
PERIODS = os.path.join(DATA, "periods")
SRC_DIR = os.path.join(DATA, "sources")

WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"]

# ── 카테고리 ────────────────────────────────────────────────────────────────
CATEGORIES = [
    {"id": "market", "label": "시장·매크로", "short": "시장"},
    {"id": "regulator", "label": "금융당국", "short": "당국"},
    {"id": "bank", "label": "시중은행", "short": "시중은행"},
    {"id": "internet", "label": "인터넷은행", "short": "인뱅"},
]
CAT_IDS = [c["id"] for c in CATEGORIES]
CAT_LABEL = {c["id"]: c["label"] for c in CATEGORIES}

KEYWORDS = {
    "internet": {
        "카카오뱅크": 6, "토스뱅크": 6, "케이뱅크": 6, "인터넷은행": 5, "인터넷전문은행": 5,
        "인터넷銀": 5, "인뱅": 3,
    },
    "bank": {
        "우리은행": 5, "신한은행": 5, "하나은행": 5, "국민은행": 5, "NH농협은행": 5,
        "농협은행": 5, "시중은행": 4, "5대 은행": 4, "5대銀": 4, "은행권": 3, "은행": 2,
        "정기예금": 4, "주담대": 4, "주택담보대출": 4, "전세대출": 3, "신용대출": 3,
        "특판": 5, "수신금리": 4, "대출금리": 3, "예적금": 3, "금리 인하": 3,
    },
    "regulator": {
        "금융위": 5, "금융위원회": 5, "금감원": 5, "금융감독원": 5, "금통위": 4,
        "보도자료": 3, "보도참고": 3, "보도설명": 3, "감독규정": 4, "전자금융감독규정": 5,
        "제재": 3, "검사": 2, "법안": 2, "입법": 2, "규제": 3, "공시": 2,
        "증선위": 4, "증권선물위원회": 4, "자본시장": 2, "가계대출": 1.5, "가계부채": 2,
    },
    "market": {
        "코스피": 6, "코스닥": 5, "증시": 4, "환율": 4, "원/달러": 4, "국고채": 4,
        "美 증시": 4, "미국 증시": 4, "뉴욕증시": 4, "다우": 3, "나스닥": 3, "S&P500": 3,
        "FOMC": 5, "연준": 3, "Fed": 2, "기준금리": 3, "국채": 3, "채권": 2,
        "유가": 3, "WTI": 3, "브렌트": 3, "비트코인": 2, "수급": 3, "사이드카": 4,
        "VIX": 3, "필라델피아": 2, "투자자별": 2, "거래대금": 2,
    },
}

PART_PRIOR = {1: "market", 2: "regulator", 3: "bank", 4: "internet"}
SOURCE_RULES = [
    ("금융감독원", r"금감원|금융감독원"),
    ("금융위원회", r"금융위원회|금융위"),
    ("한국은행", r"한국은행|금통위"),
    ("금융보안원", r"금융보안원"),
]
OUTLETS = [
    "파이낸셜뉴스", "한국경제", "연합뉴스", "연합인포맥스", "조선비즈", "매일경제", "국민일보",
    "뉴스핌", "MTN", "대한경제", "이데일리", "머니투데이", "서울경제", "헤럴드경제", "한국일보",
    "아시아경제", "뉴시스", "SBS", "KBS", "MBC", "한겨레", "경향신문", "세종", "인포스탁",
    "아이뉴스24", "IT동아", "디지털타임스", "전자신문", "머니S", "비즈워치", "데일리한국",
    "WSJ", "로이터", "블룸버그", "CNBC", "FT",
]
OFFICIAL_URL = {
    "금융위원회": "https://www.fsc.go.kr",
    "금융감독원": "https://www.fss.or.kr",
    "한국은행": "https://www.bok.or.kr",
}

# 원문 위치(이 환경 기준). 새 날짜가 생기면 downloads/ 또는 attachments/ 에서 자동 탐색한다.
SOURCES: dict[str, str] = {}
for base in ("downloads", "attachments"):
    pass  # 실제 경로는 discover_sources() 참고

# ── AI Generated 헤드라인 ────────────────────────────────────────────────────
# 우선순위: downloads/exaone_headline_YYYYMMDD.txt → data/headlines/YYYY-MM-DD.txt
#          → HEADLINE_OVERRIDE → 당일 최다·핵심 이슈 자동 요약.
# 헤드라인의 본문은 항목 `summary`의 첫 문장을 그대로 쓰고(수치·표현 보존),
# 제목·건수 나열 문장은 만들지 않는다.
HEADLINE_MAX_CHARS = 205
HEADLINE_MIN_CHARS = 120
HEADLINE_FIRST_LIMIT = 130
HEADLINE_MORE_LIMIT = 100
HEADLINE_BANNED = (
    "이슈를 수집했습니다", "뒤를 이었습니다", "뒤를 잇는", "건이 뒤를",
    "리포트는", "개 이슈를",
)
SIGNAL_TERMS = (
    "금리", "대출", "예금", "실적", "특판", "FOMC", "보안", "규정", "가이드라인",
    "개편", "발표", "순이익", "증가", "인상", "하락", "상승", "적자", "흑자",
    "K-ICS", "가계부채", "MOU", "자본", "수급", "환율", "주담대", "적발", "제재",
)
# 핵심 항목(key) 선정에 쓰는 기존 감점 목록은 그대로 둔다(기간 리포트 구성이 바뀌지 않게).
KEY_NEGATIVE_TERMS = ("일정", "체크포인트", "점검 포인트", "관전 포인트", "챙길 것", "흐름 읽기")
# 헤드라인 순위에서는 '자료 없음·구분 필요' 같은 안내성 항목을 더 강하게 뒤로 보낸다.
HEADLINE_NEGATIVE_TERMS = KEY_NEGATIVE_TERMS + (
    "확인되지", "게시되지", "구분해야", "미게시", "부재", "유의사항",
)

HEADLINE_OVERRIDE = {
    "2026-12-11": "12월 11일은 간밤 나스닥이 -3.03% 급락한 가운데 금융위가 전금업·온투업 보안규율 개선책을 내놓은 날이다. 9월 말 이후 침해사고 47건 중 8건이 관리자 계정 탈취로 회사 자금 60억원이 무단이체됐고, 코스피는 5,351.09(+1.71%)로 올랐다.",
    "2026-12-10": "12월 10일은 12/9 FOMC가 기준금리를 4.00~4.25%로 0.25%p 올리고 점도표에서 2027년 말 4.625%를 가리킨 날이다. 11월 전 금융권 가계대출은 +5.8조원 늘었고, 카카오뱅크는 이날부터 세이프박스 1억원 한도를 없애고 초과분에 연 2.70%를 적용했다.",
    "2026-12-09": "12월 9일은 금융위·금감원이 투자성 상품 설명 가이드라인을 내놓은 날이다. 설명 방법 9개, 설명서 작성 3개, 내부통제 4개를 핵심 원칙으로 잡았고, 코스피는 5,328.41(+2.00%)로 올랐으며 카카오뱅크는 카드 결제 내역을 AI가 요약하는 'AI 소비분석'을 출시했다.",
    "2026-12-08": "12월 8일은 코스피가 5,223.94(-0.34%)로 약보합에 그친 가운데 필라델피아 반도체지수가 -3.96% 빠진 미국장이 부담이었다. 원/달러는 1,314.4원(-8.3원)으로 내렸고, 3분기 자산운용사 순이익은 1,740억원으로 전분기보다 93.5% 줄었다.",
    "2026-12-07": "12월 7일은 12/4 급락(-5.01%)의 여파와 미국 고용지표 충격이 겹친 주말 뒤 첫 아침이다. 금융위는 가상자산사업자 보안사고 대응 가이드라인을 내놨고, 11월 신규 주담대 평균금리는 5대 은행 5.116%·인터넷은행 4.883%로 0.233%p 차이를 보였다.",
    "2026-12-06": "12월 6일은 주간 기준 코스피가 +6.63%(11/27 4,915.68→12/4 5,241.55)를 쌓은 뒤 금요일 -5.01%로 끝난 주를 되짚었다. 금감원·한은 기후 스트레스 테스트에서는 2027~2028년 충격이 겹칠 때 GDP가 최대 -2.5% 줄고 5년 누적 손실이 31.4조원으로 추정됐다.",
    "2026-12-05": "12월 5일은 12/4 코스피가 5,241.55(-5.01%)로 밀리고 코스닥이 -5.92% 빠진 폭락장과 미국 11월 비농업 고용 -6,000명 충격을 정리한 날이다. 12/9 FOMC의 0.25%p 인상 확률은 매체별로 89.8~96.9%였고, 은행권은 정기예금 금리를 4%대까지 올리며 연말 수신 경쟁을 이어갔다.",
    "2026-12-04": "12월 4일은 12/3 코스피가 5,518.27(+3.17%)로 6거래일 연속 오른 마감분이 출발점이다. 3분기 증권사 순이익은 2조619억원으로 전분기보다 60.3% 줄었고, 5대 은행 정기예금 잔액은 1,037조7,630억원으로 4월 말보다 100조원 넘게 늘었다.",
}

# 검증된 지표만 수기로 넣는다(자동 추출은 오독 위험이 있어 쓰지 않는다).
INDICATORS = {
    "2026-12-04": [
        ["코스피", "5,518.27", "+3.17%", "12/3 종가"],
        ["코스닥", "756.13", "+3.27%", "12/3 종가"],
        ["원/달러", "1,321.30원", "-4.90원", "12/3 주간거래"],
        ["국고 3년", "3.766%", "+2.7bp", "12/3"],
        ["美 다우", "51,156.87", "-0.20%", "12/3 현지"],
    ],
    "2026-12-05": [
        ["코스피", "5,241.55", "-5.01%", "12/4 종가"],
        ["코스닥", "711.39", "-5.92%", "12/4 종가"],
        ["원/달러", "1,322.70원", "+1.4원", "12/4 주간거래"],
        ["美 비농업 고용", "-6,000명", "예상 +86,000명", "11월"],
        ["美 나스닥", "24,186.78", "-2.37%", "12/4 현지"],
    ],
    "2026-12-06": [
        ["코스피(주간)", "5,241.55", "+6.63%", "11/27→12/4"],
        ["코스닥(주간)", "711.39", "+0.34%", "11/27→12/4"],
        ["美 10년물", "5.021%", "-7bp", "12/4 현지"],
        ["기후손실 추정", "31.4조원", "5년 누적", "금감원·한은"],
        ["증안펀드", "10조7,600억원", "추가 확대", "11/30"],
    ],
    "2026-12-07": [
        ["코스피", "5,241.55", "-5.01%", "12/4 종가(주말 휴장)"],
        ["코스닥", "711.39", "-5.92%", "12/4 종가"],
        ["원/달러", "1,322.70원", "+1.40원", "12/4"],
        ["국고 3년", "3.741%", "-2.5bp", "12/4"],
        ["3분기 증권사 순이익", "2조619억원", "-60.3%", "전분기 대비"],
    ],
    "2026-12-08": [
        ["코스피", "5,223.94", "-0.34%", "12/7 종가"],
        ["코스닥", "707.27", "-0.58%", "12/7 종가"],
        ["원/달러", "1,314.40원", "-8.3원", "12/7"],
        ["美 나스닥", "23,826.04", "-1.49%", "12/7 현지"],
        ["필라델피아 반도체", "8,991.85", "-3.96%", "12/7 현지"],
    ],
    "2026-12-09": [
        ["코스피", "5,328.41", "+2.00%", "12/8 종가"],
        ["코스닥", "729.53", "+3.15%", "12/8 종가"],
        ["원/달러", "1,320.20원", "+5.8원", "12/8"],
        ["美 나스닥", "24,026.11", "+0.84%", "12/8 현지"],
        ["FOMC 인상확률", "94.6~95%", "25bp", "CME 페드워치"],
    ],
    "2026-12-10": [
        ["코스피", "5,260.88", "-1.27%", "12/9 종가"],
        ["코스닥", "724.63", "-0.67%", "12/9 종가"],
        ["원/달러", "1,319.90원", "-0.3원", "12/9"],
        ["美 기준금리", "4.00~4.25%", "+0.25%p", "12/9 FOMC"],
        ["K-ICS(9월말)", "214.9%", "-0.3%p", "전분기 대비"],
    ],
    "2026-12-11": [
        ["코스피", "5,351.09", "+1.71%", "12/10 종가"],
        ["코스닥", "733.78", "+1.26%", "12/10 종가"],
        ["원/달러", "1,321.20원", "+1.3원", "12/10"],
        ["美 나스닥", "23,334.34", "-3.03%", "12/10 현지"],
        ["11월 가계대출", "+5.8조원", "주담대 +4.1조", "전금융권"],
    ],
}


# ── 유틸 ────────────────────────────────────────────────────────────────────
def clean_md(text: str, drop_tables: bool = True) -> str:
    t = text
    if drop_tables:
        t = re.sub(r"\|[^\n]*\|", " ", t)
    else:
        t = t.replace("|", " ")
    t = re.sub(r"[#*`>]", "", t)
    t = re.sub(r"(?m)^\s*[-•]\s+", "", t)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def table_summary(body: str) -> str:
    rows = []
    for line in body.splitlines():
        s = line.strip()
        if not s.startswith("|") or re.fullmatch(r"\|[\s:\-|]+\|", s):
            continue
        cells = [c.strip() for c in s.strip("|").split("|") if c.strip()]
        if len(cells) >= 2:
            rows.append(cells[-1])
    if not rows:
        return ""
    head = rows[1:5] if len(rows) > 1 else rows
    return f"표 {len(rows)}행 — " + " · ".join(h if len(h) <= 42 else h[:40] + "…" for h in head[:3])


def summarize(body: str, limit: int = 190) -> str:
    t = clean_md(body)
    if len(t) < 45:
        alt = table_summary(body)
        if alt:
            return alt
    if len(t) <= limit:
        return t
    cut = t[: limit + 40]
    m = re.search(r"[.!?。]\s", cut[limit - 60:])
    if m:
        return cut[: limit - 60 + m.end()].strip()
    return t[:limit].rstrip(" ,·-") + "…"


# ── AI Generated 헤드라인 ────────────────────────────────────────────────────
def load_headline_file(date: str) -> str | None:
    """날짜별 수기 헤드라인 파일(있으면). '#'으로 시작하는 줄은 주석으로 본다."""
    ws = os.path.dirname(ROOT)
    compact = date.replace("-", "")
    cands = [
        os.path.join(ws, "downloads", f"exaone_headline_{compact}.txt"),
        os.path.join(ws, "downloads", "headlines", f"exaone_headline_{compact}.txt"),
        os.path.join(DATA, "headlines", f"{date}.txt"),
    ]
    for path in cands:
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                raw = f.read()
        except OSError as e:
            print(f"  ! 헤드라인 파일 무시({path}): {e}")
            continue
        lines = [l.strip() for l in raw.splitlines() if l.strip() and not l.strip().startswith("#")]
        text = " ".join(lines).strip()
        if text:
            return text
    return None


def _headline_clean(text: str) -> str:
    """헤드라인용 문장 다듬기: 번호 붙임·짧은 괄호·책갈피 인용부호만 걷어낸다."""
    t = clean_md(text)
    t = re.sub(r"^[①-⑳]\s*", "", t).strip()
    t = re.sub(r"^\(?\d{1,2}\)\s*", "", t).strip()
    t = re.sub(r"^[-•]\s*", "", t).strip()
    t = re.sub(r"\((?:[^()]{0,28})\)", lambda m: "" if ("%" not in m.group(0) and not re.match(r"\([+\-−]", m.group(0))) else m.group(0), t)
    t = re.sub(r"[「」『』]", "", t)
    t = re.sub(r"“([^”]{0,60})”", r"\1", t)
    t = re.sub(r"\s{2,}", " ", t)
    return t.strip()


def _clip_sentence(s: str, limit: int) -> str:
    """limit을 넘기면 단어 경계에서 자르고 말줄임표를 붙인다(단어 중간 절단 방지)."""
    if len(s) <= limit:
        return s
    cut = s[:limit]
    for sep in ("다. ", "고, ", "이며 ", "하고, ", "지만 ", "며, ", ", ", "·"):
        i = cut.rfind(sep)
        if i >= limit * 0.55:
            return cut[:i].rstrip(" ,·") + "…"
    i = cut.rfind(" ")  # 마지막 수단: 단어 단위로 끊는다
    if i >= limit * 0.55:
        return cut[:i].rstrip(" ,·") + "…"
    return cut.rstrip(" ,·") + "…"


BOILERPLATE_LEAD_RE = re.compile(
    r"(?:국내\s*정규장은\s*\d{1,2}:\d{2}\s*마감|작성\s*시점.*(?:개장\s*전|마감\s*전)|아직\s*개장\s*전|정규장\s*개장\s*전이다)"
)


def lead_sentence(summary: str, limit: int = HEADLINE_FIRST_LIMIT) -> str:
    """항목 summary의 첫 의미 문장(마감·개장 전 안내 제외)을 헤드라인 재료로 쓴다."""
    t = _headline_clean(summary)
    if not t:
        return ""
    sents = [s.strip() for s in re.split(r"(?<=[.!?。])\s+", t) if s.strip()]
    picked = ""
    for cand in sents:
        if BOILERPLATE_LEAD_RE.search(cand):
            continue
        picked = cand
        break
    if not picked:
        return ""
    return _clip_sentence(picked, limit)


def _too_similar(a: str, b: str) -> bool:
    """같은 사실을 두 번 쓰지 않도록 글자 4-gram 자카드로 겹침을 본다."""
    ga = {a[i:i + 4] for i in range(max(0, len(a) - 3))}
    gb = {b[i:i + 4] for i in range(max(0, len(b) - 3))}
    if not ga or not gb:
        return False
    return len(ga & gb) / len(ga | gb) > 0.35


def _signal_score(it: dict) -> float:
    title = it.get("title") or ""
    summary = it.get("summary") or ""
    s = min(it.get("chars", 0), 1200) * 0.004
    s += sum(7 for k in SIGNAL_TERMS if k in title)
    s += sum(2.5 for k in SIGNAL_TERMS if k in summary)
    s -= sum(30 for k in HEADLINE_NEGATIVE_TERMS if k in title)
    s -= sum(12 for k in ("현황", "지형", "목록", "전망", "예정", "비교", "정리") if k in title)
    if any(k in summary[:90] for k in ("확인되지 않", "게시되지 않", "공식 수치")):
        s -= 18
    if re.search(r"\d[\d,.]*(조|억|%p|%|원|명|건)", summary[:140]):
        s += 4
    return s


DATE_LEAD_RE = re.compile(r"^(?:\d{1,2}월\s*\d{1,2}일|\d{1,2}/\d{1,2}(?:~\(?\d{1,2}\)?)?|어제|오늘|간밤)")


def headline_rank(items: list[dict]) -> list[dict]:
    """최다 보도(붙은 언론사 기사 수) → 핵심 여부 → 신호 점수 → 분량 순."""
    return sorted(
        items,
        key=lambda it: (
            -len(it.get("sources") or []),
            -int(bool(it.get("key"))),
            -round(_signal_score(it), 3),
            -it.get("chars", 0),
        ),
    )


def auto_headline(items: list[dict], d: dt.date) -> str:
    """당일 최다·핵심 이슈의 실제 summary 첫 문장으로 2~3문장 요약을 만든다."""
    if not items:
        return f"{d.month}월 {d.day}일 리포트가 아직 준비되지 않았습니다."
    ranked = headline_rank(items)
    cands: list[tuple[dict, str]] = []
    for it in ranked:
        full = lead_sentence(it.get("summary") or "", 1000)  # 첫 문장을 그대로
        if len(full) >= 25:
            cands.append((it, full))
    if not cands:
        top = ranked[0]
        return f"{d.month}월 {d.day}일 핵심 이슈는 {top['title']}이다."

    # 첫 문장: 순위가 높은 이슈 중 문장이 limit에 들어오는 것을 우선(말줄임표 최소화)
    first_it, first_s = cands[0]
    for it, full in cands:
        if len(full) <= HEADLINE_FIRST_LIMIT:
            first_it, first_s = it, full
            break
    else:
        first_s = _clip_sentence(first_s, HEADLINE_FIRST_LIMIT)

    leads = [first_s]
    used_cats = {first_it.get("category")}
    # 두 번째·세 번째 문장: 다른 이슈, 다른 분야를 먼저, limit 이내
    for prefer_new_cat in (True, False):
        for it, full in cands:
            if len(leads) >= 3:
                break
            if full == first_s or len(full) > HEADLINE_MORE_LIMIT or len(full) < 25:
                continue
            if prefer_new_cat and it.get("category") in used_cats:
                continue
            if any(_too_similar(full, u) for u in leads):
                continue
            leads.append(full)
            used_cats.add(it.get("category"))
        if len(leads) >= 2:
            break

    # 첫 문장이 이미 '그날'을 가리키면 접두 날짜를 겹치지 않게 붙인다
    m = DATE_LEAD_RE.match(leads[0])
    same_day = bool(m) and m.group(0) in (
        f"{d.month}월 {d.day}일", f"{d.month}/{d.day}", f"{d.year}-{d.month:02d}-{d.day:02d}", "오늘",
    )
    head = "" if same_day else f"{d.month}월 {d.day}일 "
    out = head + leads[0]
    own_date_re = re.compile(rf"^(?:{d.month}월\s*{d.day}일|{d.month}/{d.day}|{d:%Y-%m-%d})\s*")
    for s in leads[1:]:
        if len(out) + 1 + len(s) > HEADLINE_MAX_CHARS:
            continue
        s = own_date_re.sub("", s) if own_date_re.match(s) else s  # 같은 날짜 반복 제거
        out = f"{out} {s}"
        if len(out) >= HEADLINE_MIN_CHARS:
            break
    return out


def headline_for(date: str, items: list[dict], d: dt.date) -> str:
    """파일 → 수기 override → 자동 요약 순으로 헤드라인을 정한다."""
    text = load_headline_file(date)
    if text:
        return text
    if HEADLINE_OVERRIDE.get(date):
        return HEADLINE_OVERRIDE[date]
    return auto_headline(items, d)


def classify(title: str, body: str, part: int | None) -> str:
    scores = {k: 0.0 for k in CAT_IDS}
    for cat, kws in KEYWORDS.items():
        for kw, w in kws.items():
            if kw in title:
                scores[cat] += w * 3
            n = body.count(kw)
            if n:
                scores[cat] += min(n, 4) * w * 0.45
    if part in PART_PRIOR:
        scores[PART_PRIOR[part]] += 10.0
    best = max(scores, key=lambda k: (scores[k], -CAT_IDS.index(k)))
    if scores[best] <= 0:
        return PART_PRIOR.get(part or 1, "market")
    return best


def infer_source(title: str, body: str) -> tuple[str, str]:
    """항목의 출처 표기. 제목에 기관명이 있으면 그 기관, 아니면 본문 언급량을 본다."""
    for label, pat in SOURCE_RULES:
        if re.search(pat, title):
            return label, OFFICIAL_URL.get(label, "")
    counts = []
    for label, pat in SOURCE_RULES:
        n = len(re.findall(pat, body))
        if n >= 3 and "보도자료" in body:
            counts.append((label, n))
    counts.sort(key=lambda x: -x[1])
    if counts and counts[0][1] >= 3:
        label = counts[0][0]
        return label, OFFICIAL_URL.get(label, "")
    outlets = [o for o in OUTLETS if o in body]
    if len(outlets) >= 2:
        return f"언론 보도 종합({len(outlets)}곳)", ""
    if outlets:
        return f"언론 보도({outlets[0]})", ""
    return "K-EXAONE 2.5 브리핑 원문", ""


PART_RE = re.compile(r"^##\s*(?:([1-4])\s*부|[ⅠⅡⅢⅣ]|[1-4]\.)\s*(.*)$")
HEAD_RE = re.compile(r"^(?:■|###|####)\s*(.+?)\s*$")
BOLD_ONLY_RE = re.compile(r"^\*\*(.+?)\*\*\s*$")
BOLD_LEAD_RE = re.compile(r"^\*\*(.+?)\*\*\s*(\S.*)$")
NUM_PREFIX_RE = re.compile(r"^\s*(?:\d+\s*-\s*\d+[.\u3001]?|\d+[\).]|[①-⑳]|[■-□●○]|[-•])\s*")


def normalize_title(raw: str) -> str:
    t = raw.strip().strip("*").strip()
    t = re.sub(r"^[■#]+\s*", "", t)
    t = NUM_PREFIX_RE.sub("", t).strip()
    t = re.sub(r"\s{2,}", " ", t)
    return t.rstrip(" :：").strip()


def is_heading_bold(bold: str) -> bool:
    b = bold.strip()
    if b.endswith(":"):
        return False
    if re.match(r"^(해석|왜 중요한가|참고|주\)|단,|다만)", b):
        return False
    return 8 <= len(b) <= 62


def parse_markdown(text: str) -> list[dict]:
    items: list[dict] = []
    part: int | None = None
    cur: dict | None = None

    def close():
        nonlocal cur
        if cur is not None:
            items.append(cur)
        cur = None

    def start(title: str, lead: str = ""):
        nonlocal cur
        close()
        cur = {"title": normalize_title(title), "body": lead.strip(), "part": part}

    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if s.startswith("# ") or s.startswith("K-EXAONE 2.5 원문"):
            i += 1
            continue
        if not s:
            if cur is not None and cur["body"]:
                cur["body"] += "\n\n"
            i += 1
            continue
        m = PART_RE.match(s)
        if m:
            close()
            raw = (m.group(1) or "") + " " + (m.group(2) or "")
            pm = re.search(r"([1-4])\s*부|([ⅠⅡⅢⅣ])|([1-4])\s*[.부]", raw)
            part = None
            if "1부" in raw or raw.startswith("1") or "Ⅰ" in raw:
                part = 1
            elif "2부" in raw or raw.startswith("2") or "Ⅱ" in raw:
                part = 2
            elif "3부" in raw or raw.startswith("3") or "Ⅲ" in raw:
                part = 3
            elif "4부" in raw or raw.startswith("4") or "Ⅳ" in raw:
                part = 4
            i += 1
            continue
        if s.startswith("---") or s.startswith("***"):
            close()
            i += 1
            continue
        m = HEAD_RE.match(s)
        if m:
            start(m.group(1))
            i += 1
            continue
        m = BOLD_ONLY_RE.match(s)
        if m and is_heading_bold(m.group(1)):
            start(m.group(1))
            i += 1
            continue
        m = BOLD_LEAD_RE.match(s)
        if m and is_heading_bold(m.group(1)):
            start(m.group(1), m.group(2))
            i += 1
            continue
        if cur is None:
            cur = {"title": "", "body": "", "part": part}
        cur["body"] += ("" if cur["body"].endswith("\n") or not cur["body"] else "\n") + s
        i += 1
    close()

    # 후처리: 본문 없는 항목 병합/제거, 긴 항목은 문단 단위로 나눔
    merged: list[dict] = []
    for it in items:
        body = it["body"].strip()
        if len(clean_md(body)) < 25:
            if merged and it["title"]:
                merged[-1]["body"] += "\n\n**" + it["title"] + "** " + body
            continue
        if not it["title"]:
            it["title"] = summarize(body, 52)
        merged.append({"title": it["title"], "body": body, "part": it["part"]})

    out: list[dict] = []
    for it in merged:
        if len(clean_md(it["body"])) <= 1250:
            out.append(it)
            continue
        paras = [p.strip() for p in re.split(r"\n\s*\n", it["body"]) if clean_md(p)]
        chunk: list[str] = []
        size = 0
        parts: list[list[str]] = []
        for p in paras:
            pl = len(clean_md(p))
            if size and size + pl > 1100:
                parts.append(chunk)
                chunk, size = [], 0
            chunk.append(p)
            size += pl
        if chunk:
            parts.append(chunk)
        for k, group in enumerate(parts):
            body = "\n\n".join(group)
            title = it["title"] if k == 0 else summarize(group[0], 56)
            out.append({"title": title, "body": body, "part": it["part"]})
    return out


# ── 언론사 원문 링크 ─────────────────────────────────────────────────────────
# 원칙: 저장하는 것은 언론사명·헤드라인·URL 세 가지뿐이다.
# 기사 본문이나 발췌문은 읽지도, 옮기지도 않는다(저작권).
# 입력 형식: downloads/exaone_sources_YYYYMMDD.json 또는 data/sources/YYYY-MM-DD.json
#   [{"part": 1..4, "category": "market|regulator|bank|internet", "press": "언론사명",
#     "headline": "기사 헤드라인", "url": "https://...", "keywords": ["..."]}]
SOURCE_FIELDS = ("press", "headline", "url")
MAX_SOURCES_PER_ITEM = 5
MIN_MATCH_SCORE = 8.0


def discover_source_files(date: str) -> list[str]:
    """한 날짜의 언론사 원문 목록 파일 후보(존재하는 것만)."""
    ws = os.path.dirname(ROOT)
    compact = date.replace("-", "")
    cands = [
        os.path.join(ws, "downloads", f"exaone_sources_{compact}.json"),
        os.path.join(ws, "downloads", "sources", f"exaone_sources_{compact}.json"),
        os.path.join(SRC_DIR, f"{date}.json"),
    ]
    return [p for p in cands if os.path.isfile(p)]


def read_source_file(path: str) -> list[dict]:
    """파일 1건을 읽어 press·headline·url만 남긴다. 형식이 틀린 항목은 버린다."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"  ! 언론사 원문 파일 무시({path}): {e}")
        return []
    if isinstance(data, dict):
        data = data.get("sources") or data.get("items") or []
    if not isinstance(data, list):
        print(f"  ! 언론사 원문 파일 형식 오류({path}): 목록이 아님")
        return []
    out = []
    for raw in data:
        if not isinstance(raw, dict):
            continue
        press = str(raw.get("press") or "").strip()
        headline = str(raw.get("headline") or "").strip()
        url = str(raw.get("url") or "").strip()
        # 확인되지 않은·추측 링크는 넣지 않는다: http(s) 절대주소만 통과
        if not press or not headline or not re.match(r"^https?://[^\s]+", url):
            continue
        cat = raw.get("category") if raw.get("category") in CAT_IDS else None
        part = raw.get("part") if raw.get("part") in (1, 2, 3, 4) else None
        if cat is None and part is not None:
            cat = PART_PRIOR.get(part)
        kws = [k.strip() for k in (raw.get("keywords") or []) if isinstance(k, str) and k.strip()]
        hint = str(raw.get("item_hint") or "").strip()
        out.append({"press": press, "headline": headline, "url": url,
                    "category": cat, "part": part, "keywords": kws, "item_hint": hint})
    return out


def load_sources(date: str) -> list[dict]:
    """후보 파일을 모두 합치고 URL 기준으로 중복을 제거한다."""
    seen: set[str] = set()
    out: list[dict] = []
    for path in discover_source_files(date):
        for s in read_source_file(path):
            key = s["url"].split("#")[0].rstrip("/")
            if key in seen:
                continue
            seen.add(key)
            out.append(s)
    return out


def persist_sources(date: str, sources: list[dict]) -> None:
    """downloads/에서 읽은 목록을 저장소(data/sources/)에도 남겨 다음 빌드에서도 쓰게 한다."""
    if not sources:
        return
    payload = [
        {k: s[k] for k in ("part", "category", "press", "headline", "url", "keywords")}
        | ({"item_hint": s["item_hint"]} if s.get("item_hint") else {})
        for s in sources
    ]
    dst = os.path.join(SRC_DIR, f"{date}.json")
    if os.path.isfile(dst):
        try:
            with open(dst, encoding="utf-8") as f:
                if json.load(f) == payload:
                    return
        except (OSError, json.JSONDecodeError):
            pass
    os.makedirs(SRC_DIR, exist_ok=True)
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)


def match_sources(items: list[dict], sources: list[dict]) -> tuple[int, list[str]]:
    """언론사 원문을 같은 분야·부의 항목에 키워드 점수로 붙인다.

    - `item_hint`가 있으면 제목에 그 문구가 듣는 항목 하나에 바로 붙인다(같은 날 비슷한
      기사가 여러 개일 때 날짜·대상이 다른 기사가 엉뚱한 카드에 달리는 것을 막는 용도).
    - 나머지는 제목 키워드 일치 또는 본문 키워드 2가지 이상 일치가 있을 때만 붙인다.
      근거가 약한 기사는 버린다(관련 없는 기사를 카드에 달지 않기 위해).
    항목 dict에 sources=[{press, headline, url}, ...] 를 점수 높은 순으로 넣는다.
    """
    if not sources:
        return 0, []
    used: set[int] = set()
    per_item: dict[int, int] = {}
    attached = 0

    def attach(si: int, ii: int) -> bool:
        nonlocal attached
        if si in used or per_item.get(ii, 0) >= MAX_SOURCES_PER_ITEM:
            return False
        s = sources[si]
        items[ii].setdefault("sources", []).append({k: s[k] for k in SOURCE_FIELDS})
        used.add(si)
        per_item[ii] = per_item.get(ii, 0) + 1
        attached += 1
        return True

    # 1) item_hint 가 있는 기사는 제목이 맞는 항목 하나에 직행
    for si, s in enumerate(sources):
        hint = s.get("item_hint")
        if not hint:
            continue
        hits = [ii for ii, it in enumerate(items) if hint in (it.get("title") or "")]
        if len(hits) == 1:
            attach(si, hits[0])
        elif hits:
            print(f"  · 원문 힌트 '{hint}'가 여러 항목에 걸려 점수로 판단합니다")

    # 2) 나머지는 키워드 점수
    scored: list[tuple[float, int, int]] = []
    for si, s in enumerate(sources):
        if si in used or s.get("item_hint"):
            continue
        for ii, it in enumerate(items):
            same_cat = bool(s["category"]) and s["category"] == it["category"]
            same_part = bool(s["part"]) and s["part"] == it["part"]
            if not same_cat and not same_part:
                continue
            score = 3.0 if same_cat else 0.0
            if same_part:
                score += 1.0
            body = it.get("body") or ""
            title = it.get("title") or ""
            title_hits = body_hits = 0
            for kw in s["keywords"]:
                if kw in title:
                    score += 6.0
                    title_hits += 1
                n = body.count(kw)
                if n:
                    score += min(n, 3) * 2.0
                    body_hits += 1
            if title_hits == 0 and body_hits < 2:
                continue
            if score >= MIN_MATCH_SCORE:
                scored.append((score, -ii, si))
    scored.sort(reverse=True)
    for _score, neg_ii, si in scored:
        attach(si, -neg_ii)

    dropped = [sources[i]["headline"] for i in range(len(sources)) if i not in used]
    return attached, dropped


def extract_anchors(body: str) -> list[str]:
    found = []
    for m in re.finditer(r"\d{2}:\d{2}", body):
        found.append(m.group(0))
    return sorted(set(found))[:6]


def build_report(date: str, md_path: str, status: str = "complete") -> dict:
    with open(md_path, encoding="utf-8") as f:
        text = f.read()
    parsed = parse_markdown(text)
    d = dt.date.fromisoformat(date)
    cat_count = {c: 0 for c in CAT_IDS}
    items = []
    for idx, it in enumerate(parsed, start=1):
        cat = classify(it["title"], it["body"], it["part"])
        cat_count[cat] += 1
        src, src_url = infer_source(it["title"], it["body"])
        plain_chars = len(clean_md(it["body"], drop_tables=False))
        items.append(
            {
                "id": f"i{idx}",
                "no": idx,
                "part": it["part"],
                "category": cat,
                "category_label": CAT_LABEL[cat],
                "title": it["title"],
                "summary": summarize(it["body"]),
                "source": src,
                "source_url": src_url,
                "date": f"{d:%m.%d}",
                "time": (extract_anchors(it["body"])[:1] or [""])[0],
                "chars": plain_chars,
                "key": False,
                "body": it["body"],
            }
        )
    # 언론사 원문(헤드라인+링크만) 을 항목에 붙인다
    sources = load_sources(date)
    attached, dropped = match_sources(items, sources)
    persist_sources(date, sources)
    if dropped:
        print(f"  · {date} 언론사 원문 {len(dropped)}건은 붙일 항목을 찾지 못했습니다: "
              + " / ".join(h[:40] for h in dropped[:3]))

    # 핵심 항목: 카테고리별 중요도 점수 1위
    for cat in CAT_IDS:
        pool = [i for i in items if i["category"] == cat]
        if not pool:
            continue

        def score(it: dict) -> float:
            s = it["chars"] * 0.02
            s += sum(6 for k in SIGNAL_TERMS if k in it["title"])
            s += sum(2 for k in SIGNAL_TERMS if k in it["summary"])
            s -= sum(28 for k in KEY_NEGATIVE_TERMS if k in it["title"])
            return s

        max(pool, key=score)["key"] = True
    raw_name = f"{date}.md"
    os.makedirs(RAW, exist_ok=True)
    dst = os.path.join(RAW, raw_name)
    if os.path.abspath(md_path) != os.path.abspath(dst):
        shutil.copyfile(md_path, dst)
    chars = len(clean_md(text, drop_tables=False))
    headline = headline_for(date, items, d)
    return {
        "type": "daily",
        "id": date,
        "date": date,
        "weekday": WEEKDAYS[d.weekday()],
        "label": f"{d.year}년 {d.month}월 {d.day}일 ({WEEKDAYS[d.weekday()]})",
        "short_label": f"{d.year}.{d.month:02d}.{d.day:02d} ({WEEKDAYS[d.weekday()]})",
        "edition": "조간",
        "status": status,
        "headline": headline,
        "stats": {
            "items": len(items),
            "chars": chars,
            "read_min": max(1, round(chars / 900)),
            "sources": len({i["source"] for i in items}),
            "press_links": attached,
        },
        "categories": [dict(c, count=cat_count[c["id"]]) for c in CATEGORIES],
        "indicators": INDICATORS.get(date, []),
        "items": items,
        "raw": {"path": f"data/raw/{raw_name}", "chars": chars},
    }


# ── 기간 리포트 ─────────────────────────────────────────────────────────────
def items_for(dates: list[str]) -> list[dict]:
    out = []
    for date in dates:
        p = os.path.join(REPORTS, f"{date}.json")
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as f:
            rep = json.load(f)
        for it in rep["items"]:
            if not it.get("key"):
                continue
            out.append(
                dict(
                    it,
                    id=f"{date}-{it['id']}",
                    day=date,
                    date_label=rep["label"],
                    date_short=rep["short_label"],
                )
            )
    return out


def sort_key_period(items: list[dict]) -> list[dict]:
    order = {c: i for i, c in enumerate(CAT_IDS)}
    rank = {"internet": 0, "bank": 1, "regulator": 2, "market": 3}
    return sorted(items, key=lambda x: (rank.get(x["category"], 9), -x["chars"]))


def build_period(spec: dict, status: str = "complete") -> dict:
    dates = spec["dates"]
    items = items_for(dates)
    if spec.get("mode") == "filter":
        keys = spec.get("any", [])
        items = [i for i in items if any(k in (i["title"] + i["body"]) for k in keys)]
    items = sort_key_period(items)
    limit = spec.get("limit_per_cat")
    if limit:
        kept: list[dict] = []
        seen: dict[str, int] = {}
        for it in sorted(items, key=lambda x: -x["chars"]):
            c = it["category"]
            if seen.get(c, 0) >= limit:
                continue
            seen[c] = seen.get(c, 0) + 1
            kept.append(it)
        items = sort_key_period(kept)
    cat_count = {c: 0 for c in CAT_IDS}
    for it in items:
        cat_count[it["category"]] += 1
    days = []
    chars = 0
    total_items = 0
    for date in dates:
        p = os.path.join(REPORTS, f"{date}.json")
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as f:
            rep = json.load(f)
        chars += rep["stats"]["chars"]
        total_items += rep["stats"]["items"]
        days.append(
            {
                "date": date,
                "label": rep["label"],
                "short_label": rep["short_label"],
                "items": rep["stats"]["items"],
                "headline": rep["headline"],
                "file": f"data/reports/{date}.json",
            }
        )
    summary = {
        "type": spec["type"],
        "id": spec["id"],
        "label": spec["label"],
        "short_label": spec["short_label"],
        "range": spec["range"],
        "range_short": spec["range_short"],
        "status": status,
        "status_note": spec.get("status_note", ""),
        "headline": spec["headline"],
        "summary_note": spec.get("summary_note", ""),
        "stats": {
            "days": len(days),
            "items": len(items),
            "total_items": total_items,
            "chars": chars,
            "read_min": max(1, round(chars / 900)),
        },
        "categories": [dict(c, count=cat_count[c["id"]]) for c in CATEGORIES],
        "indicators_title": spec.get("indicators_title", "기간 주요 지표"),
        "indicators_columns": spec.get("indicators_columns", ["지표", "값", "변화", "기준"]),
        "indicators": spec.get("indicators", []),
        "highlights": spec.get("highlights", []),
        "comparisons": spec.get("comparisons", []),
        "items": items,
        "days": days,
        "days_label": spec.get("days_label", "포함된 일간 리포트"),
        "raw": None,
    }
    md = render_period_md(summary)
    os.makedirs(os.path.join(RAW, "periods"), exist_ok=True)
    raw_name = f"{spec['id']}.md"
    with open(os.path.join(RAW, "periods", raw_name), "w", encoding="utf-8") as f:
        f.write(md)
    summary["raw"] = {
        "path": f"data/raw/periods/{raw_name}",
        "chars": len(clean_md(md)),
    }
    return summary


def render_period_md(p: dict) -> str:
    lines = [f"# {p['label']} — 금융AllOne", "", f"기간: {p['range']}", ""]
    if p.get("status_note"):
        lines += [f"> {p['status_note']}", ""]
    lines += ["## AI 총평", "", p["headline"], ""]
    if p.get("highlights"):
        lines += ["## 핵심 흐름", ""]
        for h in p["highlights"]:
            lines.append(f"- **{h['label']}** {h['text']}")
        lines.append("")
    if p.get("indicators"):
        cols = p["indicators_columns"]
        lines += [f"## {p['indicators_title']}", "", "| " + " | ".join(cols) + " |",
                  "|" + "---|" * len(cols)]
        for row in p["indicators"]:
            lines.append("| " + " | ".join(str(c) for c in row) + " |")
        lines.append("")
    for comp in p.get("comparisons", []):
        cols = comp["columns"]
        lines += [f"## {comp['title']}", ""]
        if comp.get("note"):
            lines += [comp["note"], ""]
        lines.append("| " + " | ".join(cols) + " |")
        lines.append("|" + "---|" * len(cols))
        for row in comp["rows"]:
            lines.append("| " + " | ".join(str(c) for c in row) + " |")
        lines.append("")
    if p.get("days"):
        lines += [f"## {p.get('days_label', '포함된 일간 리포트')}", ""]
        for d in p["days"]:
            lines.append(f"- {d['label']} · {d['items']}건 · {d['headline'][:60]}")
        lines.append("")
    if p.get("items"):
        lines += ["## 수집 항목", ""]
        for it in p["items"]:
            lines += [f"### [{it['category_label']}] {it['title']}", it["summary"], ""]
    return "\n".join(lines)


def discover_sources() -> dict[str, str]:
    """downloads/·attachments/ 아래 exaone_briefing_YYYYMMDD(_humanized).md 를 날짜→경로로 모은다.

    같은 날짜의 원문이 여러 곳에 있으면 downloads/ → attachments/ → data/raw/ 순으로,
    같은 위치(또는 동일 날짜)에서는 `_humanized.md`를 일반 `.md`보다 우선한다.
    """
    out: dict[str, str] = {}
    score: dict[str, tuple[int, int]] = {}
    ws = os.path.dirname(ROOT)
    for base in ("attachments", "downloads"):
        d = os.path.join(ws, base)
        if not os.path.isdir(d):
            continue
        for entry in sorted(os.listdir(d)):
            p = os.path.join(d, entry)
            if os.path.isfile(p):
                cands = [p]
            elif os.path.isdir(p):
                cands = [os.path.join(p, x) for x in sorted(os.listdir(p))]
            else:
                cands = []
            for c in cands:
                m = re.search(r"exaone_briefing_(\d{8})(_humanized)?\.md$", c)
                if m:
                    date = f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:]}"
                    is_hum = 1 if m.group(2) else 0
                    is_dl = 1 if base == "downloads" else 0
                    cand_score = (is_hum, is_dl)
                    if date not in out or cand_score > score[date]:
                        out[date] = c
                        score[date] = cand_score
    if os.path.isdir(RAW):
        for entry in sorted(os.listdir(RAW)):
            m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})\.md", entry)
            if m and m.group(1) not in out:
                out[m.group(1)] = os.path.join(RAW, entry)
    return out


def build_index() -> dict:
    reports = []
    for name in sorted(os.listdir(REPORTS)):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(REPORTS, name), encoding="utf-8") as f:
            r = json.load(f)
        reports.append(
            {
                "id": r["id"],
                "date": r["date"],
                "weekday": r["weekday"],
                "label": r["label"],
                "short_label": r["short_label"],
                "edition": r["edition"],
                "status": r["status"],
                "headline": r["headline"],
                "stats": r["stats"],
                "file": f"data/reports/{name}",
            }
        )
    reports.sort(key=lambda r: r["date"], reverse=True)
    periods: dict[str, list] = {"week": [], "month": [], "quarter": []}
    for name in sorted(os.listdir(PERIODS)):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(PERIODS, name), encoding="utf-8") as f:
            p = json.load(f)
        periods[p["type"]].append(
            {
                "id": p["id"],
                "label": p["label"],
                "short_label": p["short_label"],
                "range": p["range"],
                "range_short": p["range_short"],
                "status": p["status"],
                "headline": p["headline"],
                "stats": p["stats"],
                "file": f"data/periods/{name}",
            }
        )
    for key in periods:
        periods[key].sort(key=lambda p: p["range"], reverse=True)
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec="seconds")
    return {
        "service": "금융AllOne",
        "generated_at": now,
        "latest": reports[0]["date"] if reports else None,
        "reports": reports,
        "periods": periods,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--md")
    ap.add_argument("--date")
    ap.add_argument("--only")
    ap.add_argument("--no-periods", action="store_true")
    ap.add_argument("--periods-only", action="store_true", help="일간은 그대로 두고 주간·월간·분기와 index.json만 다시 만든다")
    args = ap.parse_args()

    srcs = discover_sources()
    if args.md and args.date:
        srcs[args.date] = args.md
    dates = sorted(d for d in srcs if len(d) == 10)
    if args.only:
        dates = [d for d in dates if d == args.only]
    os.makedirs(REPORTS, exist_ok=True)
    built = []
    if not args.periods_only:
        for date in dates:
            src = srcs[date]
            is_draft = os.path.abspath(src).startswith(os.path.abspath(RAW))
            rep = build_report(date, src, status="draft" if is_draft else "complete")
            with open(os.path.join(REPORTS, f"{date}.json"), "w", encoding="utf-8") as f:
                json.dump(rep, f, ensure_ascii=False, indent=1)
            built.append((date, rep["stats"]["items"], rep["stats"]["chars"], rep["status"]))
    for date, n, c, st in built:
        print(f"  {date}  items={n:3d}  chars={c:6d}  {st}")

    if not args.no_periods:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from periods import build_period_specs

        # 기간은 data/reports/*.json 에 실제로 있는 날짜 전체를 기준으로 계산한다.
        report_dates = sorted(
            n[:-5] for n in os.listdir(REPORTS) if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", n)
        )
        reports = {}
        for d in report_dates:
            with open(os.path.join(REPORTS, f"{d}.json"), encoding="utf-8") as f:
                reports[d] = json.load(f)
        market = None
        mpath = os.path.join(DATA, "market_indices.json")
        if os.path.isfile(mpath):
            try:
                with open(mpath, encoding="utf-8") as f:
                    market = json.load(f)
            except (OSError, json.JSONDecodeError) as e:
                print(f"  ! market_indices.json 무시: {e}")
        specs = build_period_specs(report_dates, reports=reports, market=market)

        os.makedirs(PERIODS, exist_ok=True)
        for spec in specs:
            status = spec.get("status") or ("ongoing" if "진행 중" in spec.get("range_short", "") else "closed")
            p = build_period(spec, status=status)
            with open(os.path.join(PERIODS, f"{spec['id']}.json"), "w", encoding="utf-8") as f:
                json.dump(p, f, ensure_ascii=False, indent=1)
            print(f"  {spec['id']:22s} days={p['stats']['days']:2d} items={p['stats']['items']:3d}  {status}")

    idx = build_index()
    with open(os.path.join(DATA, "index.json"), "w", encoding="utf-8") as f:
        json.dump(idx, f, ensure_ascii=False, indent=1)
    print(f"  index.json  reports={len(idx['reports'])} latest={idx['latest']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
