#!/usr/bin/env python3
"""금융AllOne — Playwright 렌더링/동작 검증.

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
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(ROOT, "data", "index.json"), encoding="utf-8") as f:
    INDEX = json.load(f)
LATEST_LABEL = INDEX["reports"][0]["label"]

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

        # 0) 브랜드·제목
        check("사이트 제목 금융AllOne", "금융AllOne" in page.title(), page.title())
        check("상단 로고 금융AllOne", "금융AllOne" in page.inner_text(".brand"), page.inner_text(".brand"))

        # 1) 최신 일간 리포트
        hl = page.inner_text("#headline")
        check("일간 리포트 로드", hl.startswith(INDEX["reports"][0]["headline"][:24]), hl[:60])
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

        # 6) 발행일 달력 (일간)
        trigger = page.locator("#calTrigger")
        check("달력 트리거 라벨", "2026년" in trigger.inner_text(), trigger.inner_text())
        page.locator("#calTrigger").click()
        page.wait_for_timeout(250)
        check("달력 열림", page.locator("#calPanel").is_visible() and trigger.get_attribute("aria-expanded") == "true")
        check("달력 타이틀", "년" in page.inner_text(".cal-title") and "월" in page.inner_text(".cal-title"),
              page.inner_text(".cal-title"))
        dows = page.locator(".cal-dow span").all_inner_texts()
        check("요일 7열(일~토)", dows == ["일", "월", "화", "수", "목", "금", "토"], " ".join(dows))
        cells = page.locator(".cal-grid > *")
        check("그리드 7의 배수", cells.count() % 7 == 0, f"{cells.count()}칸")
        avail = page.locator(".cal-grid button.cal-cell.has")
        check("발행일 표시", avail.count() >= 10, f"{avail.count()}일")
        check("비발행일 비활성", page.locator(".cal-grid button.cal-cell.off:disabled").count() >= 1)
        check("현재 날짜 강조", page.locator(".cal-grid .cal-cell.current").count() == 1)
        page.screenshot(path=os.path.join(OUT, "05-calendar.png"))

        # 6-1) 발행일 클릭 → 리포트 전환
        target_key = avail.nth(5).get_attribute("data-date")
        avail.nth(5).click()
        page.wait_for_timeout(800)
        meta = page.inner_text("#heroMeta")
        check("발행일 클릭 → 리포트 전환", target_key.replace("-", ".") in meta, f"{target_key} → {meta[:26]}")
        check("클릭 후 달력 닫힘", not page.locator("#calPanel").is_visible(), str(page.locator("#calPanel").is_visible()))
        check("해시 반영", target_key in page.url, page.url)

        # 6-2) 월 이동
        page.locator("#calTrigger").click()
        page.wait_for_timeout(200)
        title_before = page.inner_text(".cal-title")
        page.locator(".cal-nav").first.click()
        page.wait_for_timeout(200)
        title_after = page.inner_text(".cal-title")
        check("이전 달 이동", title_before != title_after, f"{title_before} → {title_after}")
        page.locator(".cal-nav").nth(1).click()
        page.wait_for_timeout(200)
        check("다음 달 복귀", page.inner_text(".cal-title") == title_before, page.inner_text(".cal-title"))

        # 6-3) 최신 발행일 빠른 이동
        page.locator(".cal-quick", has_text="최신 발행일").click()
        page.wait_for_timeout(800)
        check("최신 발행일 이동", trigger.inner_text() == LATEST_LABEL, f"{trigger.inner_text()} / {LATEST_LABEL}")
        page.screenshot(path=os.path.join(OUT, "05-other-date.png"))

        # 7) 검색
        page.fill("#searchInput", "가계대출")
        page.wait_for_timeout(350)
        body = page.inner_text("#tabBody")
        check("검색 동작", "검색 결과" in body, body.split("\n")[0][:50])
        page.screenshot(path=os.path.join(OUT, "06-search.png"))
        page.fill("#searchInput", "")
        page.wait_for_timeout(200)

        # 8) 주간·월간·분기 (기간 목록은 data/reports 날짜로 자동 생성되므로 index.json의 최신 기간을 기준으로 본다)
        latest_period = {v: (INDEX.get("periods", {}).get(v) or [None])[0] for v in ("week", "month", "quarter")}
        for view, label in [("week", "주간"), ("month", "월간"), ("quarter", "분기")]:
            latest = latest_period[view]
            check(f"{label} 기간 존재", latest is not None, str(latest and latest["id"]))
            if latest is None:
                continue
            expect = latest["label"]
            page.locator(f"#mainNav button[data-view='{view}']").click()
            page.wait_for_timeout(900)
            hl = page.inner_text("#headline")
            check(f"{label} 리포트 로드", expect in page.inner_text("#calTriggerLabel"), hl[:50])
            check(f"{label} 지표 표", page.locator("#indicatorsBody table.data").count() >= 1)
            check(f"{label} 카드", page.locator("#tabBody .card").count() >= 4,
                  f"{page.locator('#tabBody .card').count()}장")
            page.screenshot(path=os.path.join(OUT, f"07-{view}.png"))
            if view != "quarter":
                before = page.inner_text("#calTriggerLabel")
                page.locator("#calTrigger").click()
                page.wait_for_timeout(250)
                rows = page.locator("#calPanel .cal-period")
                check(f"{label} 기간 목록", rows.count() >= 2, f"{rows.count()}개")
                page.screenshot(path=os.path.join(OUT, f"07-{view}-picker.png"))
                rows.nth(1).click()
                page.wait_for_timeout(700)
                after = page.inner_text("#calTriggerLabel")
                check(f"{label} 기간 변경", after != before and not page.locator("#calPanel").is_visible(),
                      f"{before} → {after}")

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
        mob.locator("#modalClose").click()
        mob.wait_for_timeout(200)

        # 10-1) 모바일 달력
        mob.locator("#calTrigger").click()
        mob.wait_for_timeout(300)
        box = mob.locator("#calPanel").bounding_box()
        check("모바일 달력 열림", mob.locator("#calPanel").is_visible())
        check("모바일 달력 화면 안", bool(box) and box["x"] >= 0 and box["x"] + box["width"] <= 390
              and box["width"] >= 280, str(box))
        mavail = mob.locator(".cal-grid button.cal-cell.has")
        check("모바일 발행일 버튼", mavail.count() >= 10, f"{mavail.count()}일")
        cell_box = mavail.first.bounding_box()
        check("모바일 달력 터치 크기", bool(cell_box) and cell_box["height"] >= 34 and cell_box["width"] >= 30, str(cell_box))
        mob.screenshot(path=os.path.join(OUT, "11-mobile-calendar.png"))
        mkey = mavail.nth(4).get_attribute("data-date")
        mavail.nth(4).click()
        mob.wait_for_timeout(700)
        check("모바일 날짜 선택", mkey.replace("-", ".") in mob.inner_text("#heroMeta"),
              f"{mkey} → {mob.inner_text('#heroMeta')[:26]}")
        mob.screenshot(path=os.path.join(OUT, "12-mobile-selected.png"))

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
