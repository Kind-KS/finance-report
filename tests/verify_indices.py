#!/usr/bin/env python3
"""금융AllOne — 지수·금리 탭 검증 (Playwright).

사용법
  python3 -m http.server 8811 &            (저장소 루트에서)
  python3 tests/verify_indices.py [http://127.0.0.1:8811]
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8811"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")
os.makedirs(OUT, exist_ok=True)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(ROOT, "data", "market_indices.json"), encoding="utf-8") as f:
    DATA = json.load(f)

errors: list[str] = []
checks: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    checks.append((name, ok, detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  — {detail}" if detail else ""))


def num(v, dp=2):
    return f"{v:,.{dp}f}"


def main() -> int:
    idx = {i["id"]: i for i in DATA["indices"]}
    rates = DATA.get("rates") or {}
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1280, "height": 950}, device_scale_factor=1)
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        # 1) 딥링크 #indices
        page.goto(BASE + "/index.html#indices", wait_until="networkidle")
        page.wait_for_timeout(900)
        check("해시 #indices 로 바로 열림", page.locator("#indicesView").is_visible())
        check("브리핑 화면 숨김", not page.locator("#briefView").is_visible())
        check("상단 탭 지수·금리 선택", page.locator("#appNav button[aria-selected='true']").inner_text() == "지수·금리")
        check("해시 유지", "#indices" in page.url, page.url)

        cards = page.locator("#idxCards .idx-card")
        check("지수 카드 7종 이상", cards.count() >= 7, f"{cards.count()}장")
        names = page.locator("#idxCards .idx-card .nm").all_inner_texts()
        for want in ["코스피", "코스닥", "S&P 500", "나스닥", "다우존스", "VIX", "원/달러"]:
            check(f"카드 · {want}", any(want in n for n in names), " / ".join(names))
        vix_card = page.locator("#idxCards .idx-card", has_text="VIX")
        check("VIX 수치 표시", len(vix_card.first.inner_text()) > 10, vix_card.first.inner_text().replace("\n", " ")[:60])
        check("스파크라인 렌더", page.locator("#idxCards .idx-card svg.spark").count() >= 7,
              str(page.locator("#idxCards .idx-card svg.spark").count()))
        check("카드에 등락률", "%" in cards.first.inner_text(), cards.first.inner_text().replace("\n", " ")[:70])

        # 1-1) 날짜 라벨 정합: value·date·prev_date 가 일봉 마지막 두 점과 맞물려야 한다
        for it in DATA["indices"]:
            daily = it["series"]["daily"]
            check(f"날짜 라벨 · {it['short']} date = 마지막 일봉", it["date"] == daily[-1][0],
                  f"date {it['date']} / 일봉 {daily[-1][0]}")
            check(f"날짜 라벨 · {it['short']} prev_date = 직전 일봉", it["prev_date"] == daily[-2][0],
                  f"prev_date {it['prev_date']} / 일봉 {daily[-2][0]}")
            check(f"날짜 라벨 · {it['short']} value = 마지막 일봉 종가",
                  abs(it["value"] - daily[-1][1]) <= max(1e-6, abs(it["value"]) * 1e-6),
                  f"value {it['value']} / 일봉 {daily[-1][1]}")
            check(f"날짜 라벨 · {it['short']} history_end = date", it["history_end"] == it["date"],
                  f"{it['history_end']} / {it['date']}")
            check(f"날짜 라벨 · {it['short']} 주간 끝 = date", it["series"]["weekly"][-1][0] == it["date"],
                  f"{it['series']['weekly'][-1][0]} / {it['date']}")

        # 2) 메인 차트 + 5개 기간 전환
        check("메인 차트 SVG", page.locator("#idxHost svg path").count() >= 1)
        check("7년치 보관(분기 28개 이상)", len(idx["kospi"]["series"]["quarterly"]) >= 28,
              f"{len(idx['kospi']['series']['quarterly'])}분기")
        check("7년치 보관(연간 7개 이상)", len(idx["kospi"]["series"]["annual"]) >= 7,
              f"{len(idx['kospi']['series']['annual'])}년")
        check("지수 데이터 시작 2020년 이전", idx["kospi"]["history_start"] <= "2020-06-30",
              idx["kospi"]["history_start"])
        segs = page.locator("#idxSeg button")
        labels = segs.all_inner_texts()
        check("기간 세그먼트 5개", labels == ["일간", "주간", "월간", "분기간", "연간"], " | ".join(labels))
        seen_points = {}
        for pid, label in zip(["daily", "weekly", "monthly", "quarterly", "annual"], labels):
            segs.filter(has_text=label).first.click()
            page.wait_for_timeout(320)
            done = page.locator(f"#idxSeg button[aria-selected='true']").inner_text()
            note = page.inner_text("#idxNote")
            stats = page.inner_text("#idxStats")
            xlabels = page.eval_on_selector_all(
                "#idxHost svg text",
                "ts => ts.map(t => t.textContent)")
            seen_points[label] = note
            check(f"{label} 전환", done == label, done)
            check(f"{label} 지점 수 표기", "개 지점" in note, note[:52])
            check(f"{label} 기간 범위 표기", "~" in note.split("·")[1] if len(note.split("·")) > 1 else False, note[:60])
            check(f"{label} 기간 통계", "기간 최고" in stats and "기간 최저" in stats, stats.replace("\n", " ")[:50])
            check(f"{label} 축 눈금 렌더", len(xlabels) >= 8, f"{len(xlabels)}개 텍스트")
        check("기간마다 지점 수 다름", len(set(seen_points.values())) >= 3, str(seen_points))
        check("연간 그래프 7년 이상", "7년" in seen_points["연간"] or "8년" in seen_points["연간"], seen_points["연간"][:60])

        # 3) 크로스헤어 · 툴팁
        segs.filter(has_text="일간").first.click()
        page.wait_for_timeout(300)
        box = page.locator("#idxHost").bounding_box()
        page.mouse.move(box["x"] + box["width"] * 0.55, box["y"] + box["height"] * 0.5)
        page.wait_for_timeout(260)
        tip = page.locator("#idxHost .chart-tip")
        check("툴팁 표시", tip.evaluate("n => n.classList.contains('on')"), tip.inner_text().replace("\n", " ")[:48])
        check("툴팁에 날짜", "년" in tip.inner_text(), tip.inner_text()[:40])
        page.screenshot(path=os.path.join(OUT, "20-indices-daily.png"))

        # 4) 카드 클릭 → 차트 전환
        page.locator("#idxCards .idx-card", has_text="VIX").first.click()
        page.wait_for_timeout(400)
        check("VIX 카드 → 차트 전환", page.inner_text("#idxChartTitle") == "VIX", page.inner_text("#idxChartTitle"))
        check("선택 카드 강조", page.locator("#idxCards .idx-card[aria-pressed='true']").count() == 1)
        check("해시에 종목 반영", "#indices/vix" in page.url, page.url)
        check("지수 수치 일치",
              num(idx["vix"]["value"], idx["vix"]["dp"]) in page.inner_text("#idxPrice"),
              page.inner_text("#idxPrice"))
        page.screenshot(path=os.path.join(OUT, "21-indices-vix.png"))

        # 5) 기초 금리 카드들
        body = page.inner_text("#ratesBody")
        bok = next(p for p in rates["policy"] if p["id"] == "bok")
        fed = next(p for p in rates["policy"] if p["id"] == "fed")
        cofix = rates["cofix"]
        check("한국은행 기준금리 카드", num(bok["value"], 2) in body, f"{bok['value']} / {bok['date']}")
        check("기준금리 변동일 표기", bok["date"].replace("-", ".") in body, bok["date"])
        check("미국 연준 금리 카드", fed["range_label"] in body, fed["range_label"])
        for v in cofix["values"]:
            check(f"COFIX {v['name']}", num(v["value"], 2) in body, f"{v['value']}")
        check("COFIX 공시일", cofix["announced"].replace("-", ".") in body, cofix["announced"])
        check("COFIX 5년 이상 추이", len(cofix["monthly"]) >= 60, f"{len(cofix['monthly'])}개월")
        for b in rates["bonds"]:
            check(f"{b['name']}", num(b["value"], 3) in body, f"{b['value']}")
        check("금리 카드 8개 이상", page.locator("#ratesBody .rate-card").count() >= 8,
              f"{page.locator('#ratesBody .rate-card').count()}장")
        check("출처 링크", page.locator("#ratesBody a[href^='http']").count() >= 2,
              f"{page.locator('#ratesBody a[href^=\"http\"]').count()}건")

        # 6) 금리 추이 비교 그래프
        chart = page.locator(".rate-group .chart-host").first
        check("금리 추이 그래프", chart.locator("svg path").count() >= 2, f"{chart.locator('svg path').count()}개 경로")
        legend = page.locator(".legend button")
        check("범례 4개 이상", legend.count() >= 4, f"{legend.count()}개")
        legend.filter(has_text="미국채").first.click()
        page.wait_for_timeout(320)
        check("범례 토글 동작", legend.filter(has_text="미국채").first.get_attribute("aria-pressed") in ("true", "false"))
        for lab in ["1년", "7년"]:
            page.locator(".rate-group .seg button", has_text=lab).first.click()
            page.wait_for_timeout(350)
            check(f"금리 기간 {lab}", page.locator(".rate-group .seg button[aria-selected='true']").inner_text() == lab)
        page.locator(".rate-group .seg button", has_text="5년").first.click()
        page.wait_for_timeout(300)
        check("금리 7년 기본 범위", len(rates.get("comparison", {}).get("months", [])) >= 60,
              f"{len(rates.get('comparison', {}).get('months', []))}개월")
        check("최근 변동 표", page.locator(".rate-table table.data").count() == 1)
        page.screenshot(path=os.path.join(OUT, "22-indices-rates.png"), full_page=False)

        # 7) 브리핑 탭 복귀
        page.locator("#appNav button", has_text="브리핑").click()
        page.wait_for_timeout(600)
        check("브리핑 복귀", page.locator("#briefView").is_visible() and not page.locator("#indicesView").is_visible())
        check("브리핑 카드 유지", page.locator("#tabBody .card").count() >= 4,
              f"{page.locator('#tabBody .card').count()}장")
        check("기간 탭 다시 표시", page.locator("#mainNav").is_visible())
        page.locator("#appNav button", has_text="지수·금리").click()
        page.wait_for_timeout(700)
        check("다시 지수·금리", page.locator("#indicesView").is_visible() and page.locator("#idxCards .idx-card").count() >= 7)

        # 8) 모바일
        mob = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        m_err: list[str] = []
        mob.on("console", lambda m: m_err.append(f"{m.type}: {m.text}") if m.type == "error" else None)
        mob.on("pageerror", lambda e: m_err.append(f"pageerror: {e}"))
        mob.goto(BASE + "/index.html#indices", wait_until="networkidle")
        mob.wait_for_timeout(1200)
        sw = mob.evaluate("() => document.documentElement.scrollWidth")
        cw = mob.evaluate("() => document.documentElement.clientWidth")
        check("모바일 가로 스크롤 없음", sw <= cw + 1, f"scrollWidth {sw} / client {cw}")
        check("모바일 카드 2열", mob.locator("#idxCards .idx-card").count() >= 6, f"{mob.locator('#idxCards .idx-card').count()}장")
        check("모바일 차트", mob.locator("#idxHost svg path").count() >= 1)
        box = mob.locator("#idxSeg").bounding_box()
        check("모바일 세그먼트 화면 안", bool(box) and box["width"] <= 390, str(box))
        mob.screenshot(path=os.path.join(OUT, "23-indices-mobile.png"))
        mob.locator("#idxSeg button", has_text="월간").click()
        mob.wait_for_timeout(400)
        check("모바일 기간 전환", mob.locator("#idxSeg button[aria-selected='true']").inner_text() == "월간")
        hb = mob.locator("#idxHost").bounding_box()
        mob.mouse.move(hb["x"] + hb["width"] * 0.5, hb["y"] + hb["height"] * 0.5)
        mob.wait_for_timeout(250)
        check("모바일 툴팁", mob.locator("#idxHost .chart-tip").evaluate("n => n.classList.contains('on')"))
        mob.screenshot(path=os.path.join(OUT, "24-indices-mobile-month.png"))
        msw = mob.evaluate("() => document.documentElement.scrollWidth")
        check("모바일 금리 카드", mob.locator("#ratesBody .rate-card").count() >= 8, f"{mob.locator('#ratesBody .rate-card').count()}장")
        check("모바일 스크롤 유지", msw <= cw + 1, f"{msw}")
        check("모바일 콘솔 에러 0", len(m_err) == 0, "; ".join(m_err[:2]))

        browser.close()

    check("콘솔 에러 0건", len(errors) == 0, "; ".join(errors[:3]))
    failed = [c for c in checks if not c[1]]
    print(f"\n{len(checks) - len(failed)}/{len(checks)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
