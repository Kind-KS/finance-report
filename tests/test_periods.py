#!/usr/bin/env python3
"""주간·월간·분기 자동 생성 단위 검증(파일을 쓰지 않고 메모리에서만 확인).

  python3 -m unittest tests/test_periods.py -v
"""
import copy
import datetime as dt
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import periods  # noqa: E402


def _load_real():
    rd = sorted(
        n[:-5] for n in os.listdir(os.path.join(ROOT, "data", "reports"))
        if n.endswith(".json") and len(n) == 15
    )
    reports = {}
    for d in rd:
        with open(os.path.join(ROOT, "data", "reports", f"{d}.json"), encoding="utf-8") as f:
            reports[d] = json.load(f)
    with open(os.path.join(ROOT, "data", "market_indices.json"), encoding="utf-8") as f:
        market = json.load(f)
    return rd, reports, market


class PeriodAutoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dates, cls.reports, cls.market = _load_real()
        cls.specs = periods.build_period_specs(cls.dates, reports=cls.reports, market=cls.market)
        cls.by_id = {s["id"]: s for s in cls.specs}

    # ── 기존 기간 호환 ──────────────────────────────────────────────────────
    def test_frozen_curated_periods_unchanged(self):
        curated = {c["id"]: c for c in periods.CURATED_PERIODS}
        for pid in ("week-2026-12-w1", "month-2026-11", "quarter-2026-q3"):
            self.assertIn(pid, self.by_id)
            self.assertEqual(self.by_id[pid], curated[pid], pid)

    def test_existing_ids_and_labels_kept(self):
        self.assertEqual(self.by_id["week-2026-12-w1"]["label"], "2026년 12월 1주차")
        self.assertEqual(self.by_id["week-2026-12-w2"]["label"], "2026년 12월 2주차")
        self.assertEqual(self.by_id["week-2026-12-w2"]["short_label"], "12월 2주차")
        self.assertEqual(self.by_id["month-2026-12"]["label"], "2026년 12월")
        self.assertEqual(self.by_id["month-2026-11"]["label"], "2026년 11월")
        self.assertEqual(self.by_id["quarter-2026-q4"]["label"], "2026년 4분기")
        self.assertEqual(self.by_id["quarter-2026-q4"]["short_label"], "2026 Q4")
        self.assertEqual(self.by_id["quarter-2026-q3"]["label"], "2026년 3분기")

    # ── 12/12 이후 데이터가 새 주·달·분기에 반영 ────────────────────────────
    def test_new_periods_filled_through_latest(self):
        for pid in ("week-2026-12-w3", "week-2026-12-w4", "month-2026-12", "quarter-2026-q4"):
            self.assertIn(pid, self.by_id)
        w2 = self.by_id["week-2026-12-w2"]
        self.assertEqual(w2["dates"][0], "2026-12-07")
        self.assertEqual(w2["dates"][-1], "2026-12-13")   # 12-12·12-13 일간 리포트까지 2주차
        w3 = self.by_id["week-2026-12-w3"]
        self.assertEqual((w3["dates"][0], w3["dates"][-1]), ("2026-12-14", "2026-12-20"))
        self.assertEqual(w3["status"], "closed")
        w4 = self.by_id["week-2026-12-w4"]
        self.assertEqual((w4["dates"][0], w4["dates"][-1]), ("2026-12-21", "2026-12-26"))
        self.assertEqual(w4["status"], "ongoing")
        m12 = self.by_id["month-2026-12"]
        self.assertEqual(m12["range"], "2026-12-01 ~ 2026-12-26")
        self.assertEqual(m12["status"], "ongoing")
        q4 = self.by_id["quarter-2026-q4"]
        self.assertEqual(q4["range"], "2026-10-01 ~ 2026-12-31")
        self.assertEqual((q4["dates"][0], q4["dates"][-1]), ("2026-11-18", "2026-12-26"))
        self.assertEqual(len(q4["dates"]), len(self.dates))

    def test_auto_content_is_grounded(self):
        for pid in ("week-2026-12-w3", "week-2026-12-w4", "month-2026-12", "quarter-2026-q4"):
            sp = self.by_id[pid]
            self.assertTrue(sp["headline"].startswith(sp["label"] + "("), pid)
            self.assertLessEqual(len(sp["headline"]), periods.HEADLINE_MAX, pid)
            self.assertGreaterEqual(len(sp["highlights"]), 4, pid)
            self.assertGreaterEqual(len(sp["indicators"]), 4, pid)
            self.assertGreaterEqual(len(sp["comparisons"]), 1, pid)
            labels = [r[0] for r in sp["indicators"]]
            self.assertEqual(len(labels), len(set(labels)), f"지표 이름 중복: {labels}")
        # 시장 지표 값은 market_indices.json 의 일별 종가와 같아야 한다.
        kp, _dp = periods._daily_series(self.market, "kospi")
        last = kp[-1]
        ind = dict((r[0], r) for r in self.by_id["month-2026-12"]["indicators"])
        self.assertEqual(ind["코스피"][1], f"{last[1]:,.2f}")
        self.assertIn("12/24", ind["코스피"][3])

    def test_build_period_specs_does_not_mutate_curated(self):
        before = copy.deepcopy(periods.CURATED_PERIODS)
        periods.build_period_specs(self.dates, reports=self.reports, market=self.market)
        self.assertEqual(before, periods.CURATED_PERIODS)

    # ── 주차 규칙 ───────────────────────────────────────────────────────────
    def test_month_week_rule(self):
        cases = {
            "2026-12-01": 1, "2026-12-06": 1, "2026-12-07": 2, "2026-12-13": 2,
            "2026-12-14": 3, "2026-12-20": 3, "2026-12-21": 4, "2026-12-27": 4,
            "2026-12-28": 5, "2026-12-31": 5, "2027-01-01": 1, "2027-01-03": 1, "2027-01-04": 2,
        }
        for s, w in cases.items():
            self.assertEqual(periods.month_week(dt.date.fromisoformat(s)), w, s)

    # ── 2027년 1월·1분기 자동 추가(가짜 픽스처, 실제 파일은 건드리지 않음) ──
    def _fake_report(self, date, headline, summary):
        return {
            "id": date, "date": date, "headline": headline,
            "stats": {"items": 1, "chars": 100, "press_links": 1},
            "items": [{
                "id": "i1", "no": 1, "part": 1, "category": "market", "category_label": "시장·매크로",
                "title": "가짜 항목", "summary": summary, "source": "테스트", "source_url": "",
                "date": date[5:].replace("-", "."), "time": "", "chars": 100, "key": True,
                "body": summary, "sources": [],
            }],
        }

    def test_2027_january_and_q1_auto_created(self):
        extra = {
            "2027-01-04": ("2027년 1월 4일은 새해 첫 거래일로 코스피가 5,300선을 회복한 날이다.",
                           "2027년 1월 4일 코스피는 5,312.50(+1.26%)으로 올랐고 거래대금도 늘었다."),
            "2027-01-05": ("2027년 1월 5일은 한은 금통위가 기준금리를 동결한 날이다.",
                           "2027년 1월 5일 금통위는 기준금리를 3.25%로 동결했다."),
            "2027-03-31": ("2027년 3월 31일은 1분기 마지막 거래일로 코스피가 분기를 마감한 날이다.",
                           "2027년 3월 31일 코스피는 5,400.00(+0.50%)으로 1분기를 마쳤다."),
            "2027-04-01": ("2027년 4월 1일은 2분기 첫 거래일로 외국인이 순매수한 날이다.",
                           "2027년 4월 1일 코스피는 5,410.25(+0.19%)로 2분기를 시작했다."),
        }
        dates = self.dates + sorted(extra)
        reports = dict(self.reports)
        for d, (hl, sm) in extra.items():
            reports[d] = self._fake_report(d, hl, sm)
        # 시장 지수는 2026년까지만 있는 그대로 둔다(2027년 지표가 없어도 생성돼야 한다).
        specs = periods.build_period_specs(dates, reports=reports, market=self.market)
        by_id = {s["id"]: s for s in specs}
        for pid in ("week-2027-01-w2", "month-2027-01", "quarter-2027-q1",
                    "week-2027-03-w5", "month-2027-03", "quarter-2027-q2", "month-2027-04"):
            self.assertIn(pid, by_id)
        self.assertEqual(by_id["week-2027-01-w2"]["label"], "2027년 1월 2주차")
        self.assertEqual(by_id["week-2027-01-w2"]["status"], "closed")
        jan = by_id["month-2027-01"]
        self.assertEqual(jan["label"], "2027년 1월")
        self.assertEqual(jan["range"], "2027-01-04 ~ 2027-01-05")
        self.assertEqual(jan["status"], "closed")
        q1 = by_id["quarter-2027-q1"]
        self.assertEqual(q1["label"], "2027년 1분기")
        self.assertEqual(q1["short_label"], "2027 Q1")
        self.assertEqual(q1["range"], "2027-01-01 ~ 2027-03-31")
        self.assertEqual(q1["status"], "closed")
        self.assertEqual(q1["dates"], ["2027-01-04", "2027-01-05", "2027-03-31"])
        q2 = by_id["quarter-2027-q2"]
        self.assertEqual(q2["status"], "ongoing")
        self.assertEqual(q2["range_short"], "4~6월 (진행 중)")
        self.assertEqual(by_id["month-2027-04"]["status"], "ongoing")
        # 2027년 시장 지수 데이터는 아직 없으므로 지수 행은 빠지고, 기준금리(현행)만 남는다.
        self.assertEqual({r[0] for r in jan["indicators"]}, {"한국은행 기준금리", "美 연준 기준금리"})
        self.assertIn("2026-11-26", jan["indicators"][0][3])
        self.assertEqual(jan["comparisons"], [])
        self.assertTrue(jan["headline"].startswith("2027년 1월(01.04~01.05) — "))
        self.assertGreaterEqual(len(jan["highlights"]), 1)
        # 기존 12월 기간은 그대로(닫힘) 유지된다.
        self.assertEqual(by_id["month-2026-12"]["status"], "closed")
        self.assertEqual(by_id["quarter-2026-q4"]["status"], "closed")

    def test_empty_input(self):
        self.assertEqual(periods.build_period_specs([]), [c for c in periods.CURATED_PERIODS if c.get("pinned")])


if __name__ == "__main__":
    unittest.main()
