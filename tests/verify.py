#!/usr/bin/env python3
"""금융피커 리포트 — Playwright 렌더링/동작 검증.

사용법
  python3 -m http.server 8811 &         (저장소 루트에서)
  python3 tests/verify.py [http://127.0.0.1:8811]
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8811"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")
os.makedirs(OUT, exist_ok=True)

errors: list[str] = []
checks: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    checks.append((name, ok, detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  — {detail}" if detail else ""))


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=1)
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type in ("error",) else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.goto(BASE + "/index.html", wait_until="networkidle")
        page.wait_for_timeout(700)

        # 1) 최신 일간 리포트
        hl = page.inner_text("#headline")
        check("일간 리포트 로드", "뉴욕증시 급락" in hl, hl[:60])
        check("히어로 메타", "항목" in page.inner_text("#heroMeta"), page.inner_text("#heroMeta"))
        cards = page.locator("#tabBody .card")
        check("핵심 카드 렌더", cards.count() >= 4, f"{cards.count()}장")
        check("목차 렌더", page.locator("#tocList .toc-item").count() >= 6)
        check("아카이브 렌더", page.locator("#archiveGrid .arch").count() >= 10)
        tabs = page.locator("#tabs button")
        labels = [tabs.nth(i).inner_text().replace("\n", " ") for i in range(tabs.count())]
        check("탭 6종", len(labels) == 6, " | ".join(labels))
        page.screenshot(path=os.path.join(OUT, "01-daily-top.png"))

        # 2) 분야 탭 전환
        for name in ["시장·매크로", "금융당국", "시중은행", "인터넷은행"]:
            page.locator("#tabs button", has_text=name).first.click()
            page.wait_for_timeout(250)
            n = page.locator("#tabBody .card").count()
            sel = page.locator("#tabs button[aria-selected='true']").first.inner_text()
            check(f"탭 전환 · {name}", name in sel and n >= 1, f"{n}장")
        page.screenshot(path=os.path.join(OUT, "02-tab-internet.png"))

        # 3) 원문 탭
        page.locator("#tabs button", has_text="원문").first.click()
        page.wait_for_timeout(700)
        md = page.inner_text("#tabBody .md")
        check("원문 탭 렌더", "K-EXAONE" in md or "코스피" in md, md[:50])
        check("원문 다운로드 링크", page.locator("#tabBody a[download]").count() >= 1)
        page.screenshot(path=os.path.join(OUT, "03-raw-tab.png"))

        # 4) 카드 상세 모달
        page.locator("#tabs button", has_text="전체·핵심").first.click()
        page.wait_for_timeout(250)
        page.locator("#tabBody .card h3 button").first.click()
        page.wait_for_timeout(350)
        check("모달 열림", page.locator("#modal.open").count() == 1)
        check("모달 본문", len(page.inner_text("#modalBody")) > 80, page.inner_text("#modalBody")[:60])
        page.screenshot(path=os.path.join(OUT, "04-modal.png"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        check("모달 닫힘", page.locator("#modal.open").count() == 0)

        # 5) 목차 항목 → 모달
        page.locator("#tocList .toc-item").nth(2).click()
        page.wait_for_timeout(300)
        check("목차 → 모달", page.locator("#modal.open").count() == 1)
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)

        # 6) 날짜 변경 (일간)
        picker = page.locator("#periodPicker")
        opts = picker.locator("option")
        check("날짜 셀렉트 옵션", opts.count() >= 20, f"{opts.count()}개")
        picker.select_option(index=6)
        page.wait_for_timeout(800)
        check("날짜 변경 반영", page.inner_text("#heroMeta").startswith("2026"), page.inner_text("#heroMeta"))
        page.screenshot(path=os.path.join(OUT, "05-other-date.png"))

        # 7) 검색
        page.fill("#searchInput", "가계대출")
        page.wait_for_timeout(350)
        body = page.inner_text("#tabBody")
        check("검색 동작", "검색 결과" in body, body.split("\n")[0][:50])
        page.screenshot(path=os.path.join(OUT, "06-search.png"))
        page.fill("#searchInput", "")
        page.wait_for_timeout(200)

        # 8) 주간·월간·분기
        for view, label, expect in [
            ("week", "주간", "12월 2주차"),
            ("month", "월간", "2026년 12월"),
            ("quarter", "분기", "2026년 4분기"),
        ]:
            page.locator(f"#mainNav button[data-view='{view}']").click()
            page.wait_for_timeout(900)
            hl = page.inner_text("#headline")
            check(f"{label} 리포트 로드", expect in page.inner_text("#periodPicker"), hl[:50])
            check(f"{label} 지표 표", page.locator("#indicatorsBody table.data").count() >= 1)
            check(f"{label} 카드", page.locator("#tabBody .card").count() >= 4,
                  f"{page.locator('#tabBody .card').count()}장")
            page.screenshot(path=os.path.join(OUT, f"07-{view}.png"))
            if view != "quarter":
                page.locator("#periodPicker").select_option(index=1)
                page.wait_for_timeout(700)
                check(f"{label} 기간 변경", page.inner_text("#periodPicker") != "", page.inner_text("#periodPicker"))

        # 9) 분기 원문(요약 md) + 지표 비교표
        page.locator("body").press("End")
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(OUT, "08-quarter-bottom.png"))

        # 10) 모바일
        mob = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        mob.goto(BASE + "/index.html#daily/2026-12-10", wait_until="networkidle")
        mob.wait_for_timeout(800)
        check("모바일 렌더", mob.locator("#tabBody .card").count() >= 3)
        mob.screenshot(path=os.path.join(OUT, "09-mobile.png"), full_page=False)
        mob.locator("#modalClose").is_visible()
        mob.locator("#tabBody .card h3 button").first.click()
        mob.wait_for_timeout(300)
        check("모바일 모달", mob.locator("#modal.open").count() == 1)
        mob.screenshot(path=os.path.join(OUT, "10-mobile-modal.png"))

        # 11) 404/리소스 오류 확인
        page.goto(BASE + "/index.html", wait_until="networkidle")
        page.wait_for_timeout(500)
        browser.close()

    check("콘솔 에러 0건", len(errors) == 0, "; ".join(errors[:3]))
    failed = [c for c in checks if not c[1]]
    print(f"\n{len(checks) - len(failed)}/{len(checks)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
