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

        # 1-1) 관련 언론사 원문 (헤드라인 + 새 탭 링크, 본문 없음)
        press_links = page.locator("#tabBody .press-link")
        check("카드에 관련 언론사 원문", press_links.count() >= 4, f"{press_links.count()}건")
        check("‘관련 언론사 원문’ 라벨", page.locator("#tabBody .pressbox .lbl").count() >= 1,
              page.locator("#tabBody .pressbox .lbl").first.inner_text() if press_links.count() else "")
        attrs = press_links.first.evaluate("a => ({href:a.getAttribute('href'),target:a.getAttribute('target'),rel:a.getAttribute('rel'),press:a.querySelector('.p-press')?.textContent,hl:a.querySelector('.p-hl')?.textContent,text:a.textContent})")
        check("원문 링크 http(s)", str(attrs["href"]).startswith("http"), str(attrs["href"])[:70])
        check("원문 링크 새 탭", attrs["target"] == "_blank", str(attrs["target"]))
        check("원문 링크 rel", "noopener" in (attrs["rel"] or "") and "noreferrer" in (attrs["rel"] or ""), str(attrs["rel"]))
        check("언론사명 + 헤드라인만", bool(attrs["press"].strip()) and 0 < len(attrs["hl"].strip()) <= 120
              and len(attrs["text"].strip()) <= 140, f"{attrs['press']} / {attrs['hl'][:40]}")
        bad_links = press_links.evaluate_all("as => as.filter(a => !/^https?:/.test(a.getAttribute('href')||'') || !a.getAttribute('rel')?.includes('noopener')).length")
        check("모든 원문 링크 형식", bad_links == 0, f"잘못된 링크 {bad_links}건")
        long_text = page.locator("#tabBody .pressbox").evaluate_all("bs => bs.map(b => b.innerText.length).sort((x,y)=>y-x)[0] || 0")
        check("원문 영역에 본문·발췌 없음", long_text <= 600, f"가장 긴 영역 {long_text}자")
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
        page.locator("#tabBody .card:has(.pressbox) h3 button").first.click()
        page.wait_for_timeout(350)
        check("모달 열림", page.locator("#modal.open").count() == 1)
        check("모달 본문", len(page.inner_text("#modalBody")) > 80, page.inner_text("#modalBody")[:60])
        modal_press = page.locator("#modalPress .press-link")
        check("모달에 관련 언론사 원문", modal_press.count() >= 1, f"{modal_press.count()}건")
        if modal_press.count():
            m = modal_press.first.evaluate("a => ({href:a.getAttribute('href'),target:a.getAttribute('target'),rel:a.getAttribute('rel')})")
            check("모달 원문 링크 형식", m["href"].startswith("http") and m["target"] == "_blank" and "noreferrer" in (m["rel"] or ""),
                  f"{m['href'][:60]}")
            # 클릭하면 새 탭으로 언론사 원문이 열린다
            href = m["href"]
            with page.context.expect_page() as popup_info:
                modal_press.first.click()
            popup = popup_info.value
            try:
                popup.wait_for_load_state("domcontentloaded", timeout=15000)
            except Exception:
                pass
            check("원문 링크 클릭 → 새 탭", popup.url.startswith("http"), popup.url[:80])
            popup.close()
            page.bring_to_front()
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
        mob.goto(BASE + "/index.html#daily/2026-12-11", wait_until="networkidle")
        mob.wait_for_timeout(800)
        check("모바일 렌더", mob.locator("#tabBody .card").count() >= 3)
        mob.screenshot(path=os.path.join(OUT, "09-mobile.png"), full_page=False)
        mob.locator("#modalClose").is_visible()
        mob.locator("#tabBody .card:has(.pressbox) h3 button").first.click()
        mob.wait_for_timeout(300)
        check("모바일 모달", mob.locator("#modal.open").count() == 1)
        check("모바일 모달 원문 링크", mob.locator("#modalPress .press-link").count() >= 1)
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
