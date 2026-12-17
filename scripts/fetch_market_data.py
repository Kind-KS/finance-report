#!/usr/bin/env python3
"""금융AllOne — 시장 지수·기초 금리 수집기.

data/market_indices.json 을 실제 공식·공개 출처에서 받아 만든다.

출처
  · 시장 지수·VIX·환율·미국채 10년물 : Yahoo Finance chart API (키 없이 공개)
      https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=10y&interval=1d
  · 한국은행 기준금리 변동 이력   : 한국은행 「한국은행 기준금리 추이」
      https://www.bok.or.kr/portal/singl/baseRate/list.do?dataSeCd=01&menuNo=200643
  · 미국 연준 기준금리(목표범위) : 미국 연방준비제도 「Open Market Operations」
      https://www.federalreserve.gov/monetarypolicy/openmarket.htm
  · COFIX(신규취급액·잔액·신잔액): 전국은행연합회 COFIX 공시
      https://m.kfb.or.kr/eng/cofix/cofix.php?BasicYear=YYYY

사용법
  python3 scripts/fetch_market_data.py            # 수집 후 data/market_indices.json 저장
  python3 scripts/fetch_market_data.py --check    # 저장 없이 수집 결과 요약만
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
from zoneinfo import ZoneInfo

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(ROOT, "data", "market_indices.json")
KST = timezone(timedelta(hours=9))

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

# 지수 정의 — 야후 심볼, 표기, 단위, 소수 자릿수, 등락 색 기준
SYMBOLS = [
    {"id": "kospi", "symbol": "^KS11", "name": "코스피", "short": "KOSPI",
     "market": "한국거래소", "unit": "pt", "dp": 2, "primary": True},
    {"id": "kosdaq", "symbol": "^KQ11", "name": "코스닥", "short": "KOSDAQ",
     "market": "한국거래소", "unit": "pt", "dp": 2, "primary": True},
    {"id": "sp500", "symbol": "^GSPC", "name": "S&P 500", "short": "S&P 500",
     "market": "뉴욕증권거래소", "unit": "pt", "dp": 2, "primary": True},
    {"id": "nasdaq", "symbol": "^IXIC", "name": "나스닥", "short": "NASDAQ",
     "market": "나스닥", "unit": "pt", "dp": 2, "primary": True},
    {"id": "dow", "symbol": "^DJI", "name": "다우존스", "short": "DOW",
     "market": "뉴욕증권거래소", "unit": "pt", "dp": 2, "primary": True},
    {"id": "vix", "symbol": "^VIX", "name": "VIX", "short": "VIX",
     "market": "CBOE 변동성지수", "unit": "pt", "dp": 2, "primary": True},
    {"id": "usdkrw", "symbol": "KRW=X", "name": "원/달러", "short": "USD/KRW",
     "market": "외환시장", "unit": "원", "dp": 2, "primary": True},
    {"id": "ust10y", "symbol": "^TNX", "name": "미국채 10년물", "short": "US 10Y",
     "market": "미국 국채", "unit": "%", "dp": 3, "primary": False},
]

DAILY_KEEP = 520      # 일간 보관 거래일 수(약 2년)
HISTORY_YEARS = 7     # 주간·월간·분기간·연간은 최근 7년치를 그대로 보관 (2019.12~)
WEEKLY_KEEP = 420     # 7년 주간(약 365주) + 여유
MONTHLY_KEEP = 96     # 8년
QUARTER_KEEP = 32     # 8년(분기)
ANNUAL_KEEP = 9       # 8년

# 국고채 금리 — 공식 일별 OpenAPI 가 없어 채권시장 종가를 직접 확인해 넣는다.
#   출처: 금융투자협회 채권정보센터(한국은행 ECOS 시장금리와 동일 수치), 연합뉴스 2026-12-15 종가 기사
#   갱신 시 이 값의 'date' 를 함께 바꾼다. 7일이 지나면 경고를 찍는다.
KOREA_BOND_LAST = {
    "date": "2026-12-15",
    "items": [
        {"id": "ktb3y", "name": "국고채 3년물", "value": 3.531, "prev": 3.558,
         "source": "금융투자협회 채권정보센터"},
        {"id": "ktb10y", "name": "국고채 10년물", "value": 3.588, "prev": 3.623,
         "source": "금융투자협회 채권정보센터"},
    ],
    "note": "국고채는 일별 시계열 OpenAPI 가 없어 최신 종가만 표시합니다.",
}


# ── 공통 ────────────────────────────────────────────────────────────────
def fetch(url: str, tries: int = 4, timeout: int = 30) -> str:
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers={"User-Agent": UA, "Accept": "*/*"},
                             timeout=timeout)
            if r.status_code == 200 and r.text.strip():
                return r.text
            last = f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            last = str(e)
        time.sleep(1.2 * (i + 1))
    raise RuntimeError(f"{url} → {last}")


def _f(v):
    return None if v is None else float(v)


# ── Yahoo Finance ──────────────────────────────────────────────────────
def fetch_yahoo(symbol: str) -> dict:
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(symbol, safe='')}"
           f"?range=10y&interval=1d&includePrePost=false")
    data = json.loads(fetch(url))
    res = (data.get("chart") or {}).get("result")
    if not res:
        raise RuntimeError(f"{symbol}: chart 결과 없음")
    r = res[0]
    meta = r.get("meta") or {}
    tzname = meta.get("exchangeTimezoneName") or "UTC"
    try:
        tz = ZoneInfo(tzname)
    except Exception:  # noqa: BLE001
        tz = timezone.utc
    ts = r.get("timestamp") or []
    q = ((r.get("indicators") or {}).get("quote") or [{}])[0]
    closes = q.get("close") or []
    out = []
    for t, c in zip(ts, closes):
        c = _f(c)
        if c is None:
            continue
        d = datetime.fromtimestamp(t, tz=timezone.utc).astimezone(tz).strftime("%Y-%m-%d")
        out.append((d, c))
    # 하루 안에 같은 날짜가 두 번 오는 경우(프리마켓 등) 마지막 값 사용
    merged: dict[str, float] = {}
    for d, c in out:
        merged[d] = c
    series = sorted(merged.items())
    if len(series) < 30:
        raise RuntimeError(f"{symbol}: 데이터 {len(series)}건뿐")

    # 일봉이 아직 확정되지 않았거나(종가 null) 차트에 당일 봉이 빠졌는데 meta 에는
    # 당일 종가(regularMarketPrice)가 들어오는 경우가 있다(예: 코스피·코스닥).
    # 그때는 regularMarketTime 을 거래소 타임존의 날짜로 바꿔 마지막 봉으로 붙인다.
    # 이렇게 해야 value 의 날짜(date)와 직전 봉(prev_date)이 일봉과 어긋나지 않는다.
    price = _f(meta.get("regularMarketPrice"))
    market_time = meta.get("regularMarketTime")
    if price and price > 0 and market_time:
        market_date = (datetime.fromtimestamp(market_time, tz=timezone.utc)
                       .astimezone(tz).strftime("%Y-%m-%d"))
        last_d, last_c = series[-1]
        if market_date > last_d:
            gap = (datetime.strptime(market_date, "%Y-%m-%d")
                   - datetime.strptime(last_d, "%Y-%m-%d")).days
            # 휴장으로 며칠 비는 것은 정상이지만, 오래된 시계열에 동떨어진 값은 붙이지 않는다
            if gap <= 14 and last_c > 0 and 0.25 <= price / last_c <= 4.0:
                series.append((market_date, price))
    return {
        "series": series,
        "meta": {
            "currency": meta.get("currency"),
            "exchange": meta.get("fullExchangeName"),
            "tz": tzname,
            "market_time": market_time,
            "price": price,
            "pct": _f(meta.get("regularMarketChangePercent")),
            "last_date": series[-1][0],
        },
    }


# 거래소별 정규장 시간(현지시각) — '장중' 표시 판단용
SESSIONS = {
    "Asia/Seoul": (9 * 60, 15 * 60 + 30),
    "America/New_York": (9 * 60 + 30, 16 * 60),
    "America/Chicago": (8 * 60 + 30, 15 * 60 + 15),
}


def is_intraday(tzname: str, last_date: str, market_time: float | None) -> bool:
    if not market_time:
        return False
    try:
        tz = ZoneInfo(tzname)
    except Exception:  # noqa: BLE001
        tz = timezone.utc
    now = datetime.now(tz)
    if now.strftime("%Y-%m-%d") != last_date:
        return False
    if time.time() - market_time > 3600:
        return False
    win = SESSIONS.get(tzname)
    if not win:
        return True
    cur = now.hour * 60 + now.minute
    return win[0] <= cur <= win[1]


def _week_key(d: str) -> str:
    y, m, dd = map(int, d.split("-"))
    iso = datetime(y, m, dd).isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def _quarter_key(d: str) -> str:
    y, m = map(int, d.split("-")[:2])
    return f"{y}-Q{(m - 1) // 3 + 1}"


def resample(series: list[tuple[str, float]]) -> dict:
    """일간은 최근 2년, 주간·월간·분기·연간은 최근 7년치(HISTORY_YEARS)를 남긴다."""
    # 7년 기준일 (마지막 거래일에서 역산)
    ly, lm, ld = map(int, series[-1][0].split("-"))
    cutoff = f"{ly - HISTORY_YEARS:04d}-{lm:02d}-{ld:02d}"
    win = [(d, v) for d, v in series if d >= cutoff] or series

    def agg(keyfn: "callable") -> list:
        bucket: dict[str, tuple[str, float]] = {}
        for d, v in win:
            bucket[keyfn(d)] = (d, v)  # 날짜 오름차순 입력이라 마지막 값이 남는다
        return [[d, round(v, 6)] for _, (d, v) in sorted(bucket.items())]

    daily = [[d, round(v, 6)] for d, v in series][-DAILY_KEEP:]
    weekly = agg(_week_key)[-WEEKLY_KEEP:]
    monthly = agg(lambda d: d[:7])[-MONTHLY_KEEP:]
    quarterly = agg(_quarter_key)[-QUARTER_KEEP:]
    annual = agg(lambda d: d[:4])[-ANNUAL_KEEP:]
    return {
        "daily": daily,
        "weekly": weekly,
        "monthly": monthly,
        "quarterly": quarterly,
        "annual": annual,
        "start": win[0][0],
        "end": series[-1][0],
    }


def build_index(defn: dict) -> dict:
    raw = fetch_yahoo(defn["symbol"])
    meta = raw["meta"]
    series = raw["series"]
    rs = resample(series)
    last_d, last_v = series[-1]
    prev_d, prev_v = series[-2]

    # 호가창과 같은 전일 대비를 쓰기 위해 야후 meta 의 현재가·등락률을 우선한다.
    price = meta.get("price") or last_v
    pct = meta.get("pct")
    if pct is not None and (1 + pct / 100) != 0:
        prev = price / (1 + pct / 100)
        change = price - prev
    else:
        prev, change = prev_v, price - prev_v
        pct = (change / prev_v * 100) if prev_v else 0.0

    # 마지막 봉이 지금 진행 중인 세션인지
    intraday = is_intraday(meta.get("tz") or "UTC", meta.get("last_date") or series[-1][0],
                           meta.get("market_time"))
    # 마지막 일봉 값을 현재가로 맞춰 카드와 차트 끝을 일치시킨다
    if series[-1][0] == meta.get("last_date") and abs(last_v - price) / price < 0.02:
        series[-1] = (series[-1][0], price)
        rs = resample(series)

    year = [v for d, v in series
            if d >= (datetime.now(KST) - timedelta(days=365)).strftime("%Y-%m-%d")]
    spark = [round(v, 6) for _, v in series[-30:]]
    return {
        "id": defn["id"], "symbol": defn["symbol"], "name": defn["name"],
        "short": defn["short"], "market": defn["market"], "unit": defn["unit"],
        "dp": defn["dp"], "primary": defn["primary"],
        "value": round(price, 6), "prev": round(prev, 6),
        "change": round(change, 6), "pct": round(pct, 3),
        "date": last_d, "prev_date": prev_d, "intraday": intraday,
        "high52": round(max(year), 6) if year else None,
        "low52": round(min(year), 6) if year else None,
        "spark": spark,
        "series": {k: v for k, v in rs.items() if isinstance(v, list)},
        "counts": {k: len(v) for k, v in rs.items() if isinstance(v, list)},
        "history_start": rs["start"],
        "history_end": rs["end"],
        "source": "Yahoo Finance",
        "source_url": f"https://finance.yahoo.com/quote/{quote(defn['symbol'], safe='')}",
    }


# ── 한국은행 기준금리 ──────────────────────────────────────────────────
def fetch_bok_base_rate() -> dict:
    html = fetch("https://www.bok.or.kr/portal/singl/baseRate/list.do?dataSeCd=01&menuNo=200643")
    i = html.find("<caption>한국은행 기준금리 추이</caption>")
    if i < 0:
        raise RuntimeError("BOK: 기준금리 표를 찾지 못함")
    seg = html[i:i + 20000]
    changes = []
    for row in re.findall(r"<tr>(.*?)</tr>", seg, re.S):
        cells = [re.sub(r"<[^>]+>", "", c).strip()
                 for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if len(cells) >= 3 and re.fullmatch(r"\d{4}", cells[0]):
            m = re.fullmatch(r"(\d{1,2})월\s*(\d{1,2})일", cells[1])
            if not m:
                continue
            date = f"{cells[0]}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
            try:
                rate = float(cells[2])
            except ValueError:
                continue
            changes.append([date, rate])
    changes.sort()
    if len(changes) < 20:
        raise RuntimeError(f"BOK: 변동 이력 {len(changes)}건뿐")
    return {
        "id": "bok", "name": "한국은행 기준금리", "unit": "%", "dp": 2,
        "changes": changes,
        "decision_note": "2026년 정례 금통위 종료 · 다음 결정회의 일정은 미공표",
        "value": changes[-1][1], "prev": changes[-2][1],
        "change": round(changes[-1][1] - changes[-2][1], 4),
        "date": changes[-1][0], "prev_date": changes[-2][0],
        "source": "한국은행 기준금리 추이",
        "source_url": "https://www.bok.or.kr/portal/singl/baseRate/list.do?dataSeCd=01&menuNo=200643",
    }


# ── 미국 연준 기준금리 ────────────────────────────────────────────────
FED_MONTHS = {m: i + 1 for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July",
     "August", "September", "October", "November", "December"])}


def fetch_fed_rate() -> dict:
    html = fetch("https://www.federalreserve.gov/monetarypolicy/openmarket.htm")
    text = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S)
    text = re.sub(r"<[^>]+>", "|", text)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"(\s*\|\s*)+", " | ", text)
    text = re.sub(r"\s+", " ", text)
    body = text[text.find("FOMC's target federal funds rate"):]
    body = body.split("Basis points")[0]
    changes = []
    year = None
    for chunk in re.split(r"\|", body):
        c = chunk.strip()
        if re.fullmatch(r"(19|20)\d\d", c):
            year = int(c)
            continue
        m = re.fullmatch(r"([A-Z][a-z]+)\s+(\d{1,2})", c)
        if m and m.group(1) in FED_MONTHS and year:
            pending = (year, FED_MONTHS[m.group(1)], int(m.group(2)))
            changes.append(pending)
            continue
        m = re.fullmatch(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", c)
        if m and changes and isinstance(changes[-1], tuple):
            y, mo, d = changes.pop()
            lo, hi = float(m.group(1)), float(m.group(2))
            changes.append([f"{y}-{mo:02d}-{d:02d}", lo, hi, round((lo + hi) / 2, 4)])
    changes = [c for c in changes if isinstance(c, list)]
    changes.sort()
    if len(changes) < 10:
        raise RuntimeError(f"Fed: 변동 이력 {len(changes)}건뿐")
    last = changes[-1]
    prev = changes[-2]
    return {
        "id": "fed", "name": "미국 연준 기준금리", "unit": "%", "dp": 2,
        "changes": changes,
        "value": last[3], "low": last[1], "high": last[2],
        "prev": prev[3], "change": round(last[3] - prev[3], 4),
        "date": last[0], "prev_date": prev[0],
        "range_label": f"{last[1]:.2f}~{last[2]:.2f}",
        "decision_note": "FOMC 목표범위 · 중간값 기준 추이",
        "source": "미국 연방준비제도(Fed) FOMC",
        "source_url": "https://www.federalreserve.gov/monetarypolicy/openmarket.htm",
    }


# ── COFIX ─────────────────────────────────────────────────────────────
def fetch_cofix(years: list[int]) -> dict:
    rows = {}   # "YYYY-MM"(대상월) → dict
    short = []
    for y in years:
        html = fetch(f"https://m.kfb.or.kr/eng/cofix/cofix.php?BasicYear={y}&BasicYear2=")
        blocks = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
        for b in blocks:
            cells = [re.sub(r"<[^>]+>", " ", c)
                     for c in re.findall(r"<td[^>]*>(.*?)</td>", b, re.S)]
            cells = [re.sub(r"\s+", " ", c).strip() for c in cells]
            if len(cells) >= 4 and re.fullmatch(r"\d{4}/\d{2}/\d{2}", cells[0]):
                try:
                    rows[cells[1].replace("/", "-")] = {
                        "announced": cells[0].replace("/", "-"),
                        "new": float(cells[2]), "balance": float(cells[3]),
                        "new_balance": float(cells[4]) if len(cells) > 4 else None,
                    }
                except ValueError:
                    continue
        # 단기 코픽스(주간)
        for b in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)[:40]:
            cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
                     for c in re.findall(r"<td[^>]*>(.*?)</td>", b, re.S)]
            if len(cells) >= 3 and re.fullmatch(r"\d{4}/\d{2}/\d{2}", cells[0] or ""):
                try:
                    short.append([cells[0].replace("/", "-"), float(cells[1]), cells[2]])
                except ValueError:
                    pass
        time.sleep(0.4)
    if not rows:
        raise RuntimeError("COFIX: 표를 찾지 못함")
    months = sorted(rows)
    last_m = months[-1]
    prev_m = months[-2]
    cur, pre = rows[last_m], rows[prev_m]
    short.sort()
    return {
        "id": "cofix", "name": "COFIX(자금조달비용지수)", "unit": "%", "dp": 2,
        "announced": cur["announced"], "month": last_m,
        "values": [
            {"id": "new", "name": "신규취급액 기준", "value": cur["new"],
             "prev": pre["new"], "change": round(cur["new"] - pre["new"], 4),
             "key": "new"},
            {"id": "balance", "name": "잔액 기준", "value": cur["balance"],
             "prev": pre["balance"], "change": round(cur["balance"] - pre["balance"], 4),
             "key": "balance"},
            {"id": "new_balance", "name": "신잔액 기준", "value": cur["new_balance"],
             "prev": pre["new_balance"],
             "change": round((cur["new_balance"] or 0) - (pre["new_balance"] or 0), 4),
             "key": "new_balance"},
        ],
        "short_term": ({"date": short[-1][0], "value": short[-1][1],
                        "period": short[-1][2]} if short else None),
        "monthly": [[m, rows[m]["new"], rows[m]["balance"], rows[m]["new_balance"]]
                    for m in months[-MONTHLY_KEEP:]],
        "source": "전국은행연합회 COFIX 공시",
        "source_url": "https://m.kfb.or.kr/eng/cofix/cofix.php",
    }


# ── 월별 스텝 시계열(정책금리 → 월말 기준값) ────────────────────────────
def monthly_step(changes: list, months: list[str], pick) -> list:
    out = []
    for m in months:
        end = m + "-31"
        val = None
        rate = None
        for ch in changes:
            if ch[0] <= end:
                rate = pick(ch)
            else:
                break
        if rate is not None:
            out.append([m, rate])
    return out


def month_range(last_month: str, n: int) -> list[str]:
    y, m = map(int, last_month.split("-"))
    out = []
    for _ in range(n):
        out.append(f"{y}-{m:02d}")
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return sorted(out)


def build_rates(indices: list[dict], years: list[int]) -> dict:
    bok = fetch_bok_base_rate()
    fed = fetch_fed_rate()
    cofix = fetch_cofix(years)

    tnx = next((i for i in indices if i["id"] == "ust10y"), None)
    # 정책금리·COFIX·국채 모두 최근 7년(84개월)을 같은 x축에 올린다
    months = month_range(datetime.now(KST).strftime("%Y-%m"), HISTORY_YEARS * 12)

    bok_series = monthly_step(bok["changes"], months, lambda ch: ch[1])
    fed_series = monthly_step(fed["changes"], months, lambda ch: ch[3])
    cofix_new = [[m, n] for m, n, *_ in cofix["monthly"]]
    cofix_bal = [[m, b] for m, _, b, _ in cofix["monthly"]]
    cofix_newbal = [[m, nb] for m, _, _, nb in cofix["monthly"] if nb is not None]
    tnx_series = [[d[:7], v] for d, v in (tnx["series"]["monthly"] if tnx else [])]

    bond_stale = (datetime.now(KST).date()
                  - datetime.strptime(KOREA_BOND_LAST["date"], "%Y-%m-%d").date()).days > 7
    bonds = []
    for it in KOREA_BOND_LAST["items"]:
        bonds.append({
            "id": it["id"], "name": it["name"], "value": it["value"],
            "prev": it["prev"], "change": round(it["value"] - it["prev"], 4),
            "date": KOREA_BOND_LAST["date"], "source": it["source"],
            "series": [],
        })

    return {
        "generated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "policy": [bok, fed],
        "cofix": cofix,
        "bonds": bonds,
        "bonds_note": KOREA_BOND_LAST["note"] + (" (값이 7일 이상 지났습니다 — 갱신 필요)" if bond_stale else ""),
        "comparison": {
            "months": months,
            "series": [
                {"id": "bok", "name": "한국은행 기준금리", "unit": "%", "color": "#d0342c",
                 "data": [r for r in bok_series if r[0] in months]},
                {"id": "fed", "name": "미국 연준(중간값)", "unit": "%", "color": "#3182f6",
                 "data": [r for r in fed_series if r[0] in months]},
                {"id": "cofix_new", "name": "COFIX 신규취급액", "unit": "%", "color": "#00a661",
                 "data": [r for r in cofix_new if r[0] in months]},
                {"id": "cofix_balance", "name": "COFIX 잔액", "unit": "%", "color": "#7a5af8",
                 "data": [r for r in cofix_bal if r[0] in months]},
                {"id": "cofix_new_balance", "name": "COFIX 신잔액", "unit": "%", "color": "#f5a623",
                 "data": [r for r in cofix_newbal if r[0] in months]},
                {"id": "ust10y", "name": "미국채 10년물", "unit": "%", "color": "#8b95a1",
                 "data": [r for r in tnx_series if r[0] in months]},
            ],
        },
    }


# ── main ───────────────────────────────────────────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="저장하지 않고 요약만 출력")
    args = ap.parse_args()

    errors = []
    indices = []
    for defn in SYMBOLS:
        try:
            idx = build_index(defn)
            indices.append(idx)
            print(f"OK  {defn['short']:<9} {idx['value']:>12,.3f}  {idx['date']}  "
                  f"{'▲' if idx['change'] > 0 else '▼' if idx['change'] < 0 else '–'}"
                  f"{abs(idx['pct']):.2f}%  (일 {idx['counts']['daily']}·주 {idx['counts']['weekly']}"
                  f"·월 {idx['counts']['monthly']}·분기 {idx['counts']['quarterly']}·연 {idx['counts']['annual']})")
        except Exception as e:  # noqa: BLE001
            errors.append(f"{defn['short']}: {e}")
            print(f"ERR {defn['short']}: {e}")

    years = list(range(datetime.now(KST).year - HISTORY_YEARS, datetime.now(KST).year + 1))
    try:
        rates = build_rates(indices, years)
        bok = rates["policy"][0]
        fed = rates["policy"][1]
        print(f"OK  한국은행 기준금리 {bok['value']:.2f}% ({bok['date']}, 직전 {bok['prev_date']} {bok['prev']:.2f}%)")
        print(f"OK  미국 연준 {fed['range_label']}% ({fed['date']})")
        c = rates["cofix"]
        print("OK  COFIX " + " · ".join(f"{v['name']} {v['value']:.2f}%" for v in c["values"])
              + f" (공시 {c['announced']}, 대상월 {c['month']}, {len(c['monthly'])}개월)")
        print("OK  국고채 " + " · ".join(f"{b['name']} {b['value']:.3f}%" for b in rates["bonds"])
              + f" ({rates['bonds'][0]['date']})")
    except Exception as e:  # noqa: BLE001
        errors.append(f"rates: {e}")
        print(f"ERR rates: {e}")
        rates = None

    if errors:
        print("\n실패 항목:", "; ".join(errors))
        if rates is None or len(indices) < len(SYMBOLS):
            print("필수 데이터가 빠져 저장하지 않습니다.")
            return 1

    payload = {
        "generated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "as_of": max(i["date"] for i in indices),
        "history": {
            "years": HISTORY_YEARS,
            "start": min(i["history_start"] for i in indices),
            "end": max(i["history_end"] for i in indices),
            "daily_from": min(i["series"]["daily"][0][0] for i in indices),
        },
        "indices": indices,
        "rates": rates,
        "disclaimer": "Yahoo Finance·한국은행·미국 연준·전국은행연합회 공개 자료를 그대로 옮긴 참고용 수치입니다.",
    }
    if args.check:
        print("\n--check: 저장 생략")
        return 0
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"\n저장 {OUT_PATH} ({os.path.getsize(OUT_PATH)/1024:.0f}KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
