"""주간·월간·분기 리포트 자동 생성.

data/reports/*.json 에 실제로 존재하는 일간 리포트 날짜를 기준으로
주간(월~일, 달력 월 기준 n주차)·월간(YYYY-MM)·분기(YYYY-Qn) 기간을 자동으로 계산한다.
기간마다 AI 총평(헤드라인)·핵심 흐름·주요 지표·비교표를 datareports 와
data/market_indices.json 에서 확인되는 값만으로 구성한다(수치를 지어내지 않는다).

- CURATED_PERIODS: 2026-12-11 까지 손으로 쓴 기간. 같은 기간이 그대로면(또는 pinned 면)
  손으로 쓴 내용을 그대로 쓴다(기존 ID·라벨·스키마 호환).
- 그 뒤에 새 일간 리포트가 쌓이면 기간 날짜가 늘어나 자동 본문으로 다시 만들고,
  손으로 쓴 핵심 흐름·비교표·겹치지 않는 지표는 뒤에 붙인다.
- 새 주·달·분기(예: 2027-01, 2027 Q1)는 일간 리포트가 생기는 대로 자동으로 만들어진다.
"""

NOV = [f"2026-11-{d:02d}" for d in range(18, 31)]
DEC = [f"2026-12-{d:02d}" for d in range(1, 12)]
DEC_W1 = [f"2026-12-{d:02d}" for d in range(1, 7)]
DEC_W2 = [f"2026-12-{d:02d}" for d in range(7, 12)]

# ── 손으로 쓴 기간(2026-12-11 기준, 12/11 이전 기간 호환용) ─────────────────
CURATED_PERIODS = [
    # ── 주간 ────────────────────────────────────────────────────────────
    {
        "type": "week",
        "id": "week-2026-12-w2",
        "label": "2026년 12월 2주차",
        "short_label": "12월 2주차",
        "range": "2026-12-07 ~ 2026-12-11",
        "range_short": "12.07~12.11",
        "mode": "key",
        "limit_per_cat": 3,
        "dates": DEC_W2,
        "headline": "12월 2주차(12/7~12/11)는 반도체 급락과 FOMC 인상 사이에서 코스피가 5,223.94(12/7)에서 5,351.09(12/10)로 반등한 주입니다. 금융위의 투자성 상품 설명 가이드라인·전금업 보안대책, 11월 가계대출 +5.8조원, 5대 은행 4%대 무우대 특판이 정책과 수신 양쪽의 축이었습니다.",
        "highlights": [
            {"label": "시장·매크로", "text": "코스피 12/7 5,223.94(-0.34%) → 12/8 5,328.41(+2.00%) → 12/9 5,260.88(-1.27%) → 12/10 5,351.09(+1.71%). 12/11 개장 전 간밤 나스닥 -3.03%(23,334.34)로 갭다운 위험이 커졌습니다."},
            {"label": "시장·매크로", "text": "12/10(현지) FOMC가 기준금리를 4.00~4.25%로 0.25%p 인상(12-0 만장일치). SEP 중간값은 내년 말 4.6%, 한·미 금리차는 상단 기준 0.75%p에서 1.00%p로 확대됐습니다."},
            {"label": "금융당국", "text": "12/8 투자성 상품 설명 가이드라인(3개 핵심원칙·16개 준수기준) → 12/9 증선위 자본시장 조치 → 12/10 중소 금융권 보안관리 강화 방안으로 당국 자료가 이어졌습니다."},
            {"label": "금융당국", "text": "11월 전금융권 가계대출 +5.8조원(은행권 +4.7조·주담대 +4.1조). 다주택·고DSR·고LTV 주담대 위험가중치는 2027년 1분기부터 2~4배 높일 방침입니다."},
            {"label": "시중은행", "text": "NH올원e예금 1년 3.65→3.75%(12/9), 하나의 정기예금 3.70%(12/7), 우리 첫거래우대 4.05%. 5대 은행 정기예금 잔액은 11월 말 1,037조7,630억원(+7조2,750억원)입니다."},
            {"label": "인터넷은행", "text": "카카오뱅크가 12/10 세이프박스 1억원 계좌 한도를 폐지(1억 초과분 연 2.70%), 토스뱅크는 12/3 애플페이를 출시했습니다. 3사 주담대 평균 4.883%는 5대 은행 5.116%보다 0.233%p 낮습니다."},
        ],
        "indicators_title": "주간 주요 지표",
        "indicators_columns": ["지표", "주간 말", "주간 변화", "비고"],
        "indicators": [
            ["코스피", "5,351.09", "+2.09%", "12/10 종가 (12/4 5,241.55 대비)"],
            ["코스닥", "733.78", "+3.15%", "12/10 종가"],
            ["원/달러", "1,321.20원", "-1.5원", "12/10 주간거래"],
            ["美 나스닥", "23,334.34", "-3.52%", "12/10 현지 (12/4 대비)"],
            ["美 기준금리", "4.00~4.25%", "+0.25%p", "12/9 FOMC"],
            ["11월 가계대출", "+5.8조원", "주담대 +4.1조", "금융위 12/10 발표"],
        ],
        "comparisons": [
            {
                "title": "인터넷은행 3사 3분기 누적 실적 비교",
                "note": "2026년 3분기 누적 기준. 토스뱅크 수치는 하나금융지주 반영치입니다.",
                "columns": ["항목", "카카오뱅크", "케이뱅크", "토스뱅크"],
                "rows": [
                    ["순이익", "4,698억원 (+25.3%)", "1,021억원 (-1.3%)", "992억원 (+21.9%)"],
                    ["3분기 단독 순이익", "—", "421억원 (+119.2%)", "—"],
                    ["ROE", "9.40%", "5.59%", "7.80%"],
                    ["NIM", "—", "—", "2.60%"],
                    ["연체율 / NPL", "—", "—", "1.05% / 0.83%"],
                    ["9월 말 수신 잔액", "71조8,054억원 (+9.2%)", "29조3,942억원 (-3.3%)", "28조6,831억원 (-5.6%)"],
                    ["수수료·비이자", "순수수료이익 350억6,000만원(3사 중 유일 흑자)", "BC카드 수수료 비중 70.2%", "비이자이익 163억원(누적 첫 흑자)"],
                ],
            }
        ],
    },
    {
        "type": "week",
        "id": "week-2026-12-w1",
        "label": "2026년 12월 1주차",
        "short_label": "12월 1주차",
        "range": "2026-12-01 ~ 2026-12-06",
        "range_short": "12.01~12.06",
        "mode": "key",
        "limit_per_cat": 3,
        "dates": DEC_W1,
        "headline": "12월 1주차(12/1~12/6)는 코스피가 주간 +6.63%(11/27 4,915.68 → 12/4 5,241.55)를 쌓은 뒤 12/4 '오픈AI 쇼크'로 하루 -5.01%를 반납하며 끝난 주입니다. 자본시장 대전환위원회 출범(12/3)과 12월 FOMC 경계, 예금금리 4%대 재진입이 함께 움직였습니다.",
        "highlights": [
            {"label": "시장·매크로", "text": "12/3 코스피 5,518.27(+3.17%)로 6거래일 연속 상승, 12/4 5,241.55(-5.01%)·코스닥 711.39(-5.92%)로 급락. 12/4 매도 사이드카가 코스닥 14:13, 코스피 14:43에 동시 발동됐습니다."},
            {"label": "시장·매크로", "text": "미국 11월 고용보고서(12/4 22:30)는 비농업 고용 -6,000명(예상 +86,000명), 실업률 4.0%. 미 10년물은 5.021%(-7bp)로 오히려 하락했습니다."},
            {"label": "시장·매크로", "text": "12/4 외국인 순매도는 KRX 기준 -9,264.8억원, 뉴스핌·MTN 집계 -1조3,378억원으로 매체별 수치가 갈렸습니다. 확인 기준은 KRX 투자자별 매매동향입니다."},
            {"label": "금융당국", "text": "12/3 자본시장 대전환위원회가 출범(김용범 위원장, 위원 9명)했고, 12/4 금융위는 '130만명·100조 빚 탕감' 보도를 사실이 아니라고 반박했습니다."},
            {"label": "금융당국", "text": "12/4 금감원·한은·기상청 기후금융 컨퍼런스에서 2030년까지 5년간 은행 17개사·보험 22개사 추가 손실이 누적 31조4,000억원으로 추정됐습니다."},
            {"label": "시중은행", "text": "12월 예·적금 특판 경쟁이 다시 붙었습니다. 5대 은행 정기예금 잔액은 11월 말 1,037조7,630억원으로 전월 대비 7조2,750억원 늘었습니다."},
        ],
        "indicators_title": "주간 주요 지표",
        "indicators_columns": ["지표", "주간 말", "주간 변화", "비고"],
        "indicators": [
            ["코스피", "5,241.55", "+6.63%", "12/4 종가 (11/27 4,915.68 대비)"],
            ["코스닥", "711.39", "+0.34%", "12/4 종가"],
            ["원/달러", "1,322.70원", "-15.2원", "12/4 주간거래"],
            ["美 나스닥", "24,186.78", "-2.37%", "12/4 현지 일간"],
            ["美 비농업 고용", "-6,000명", "예상 +86,000명", "11월 고용보고서"],
            ["한국 기준금리", "3.25%", "11/26 +0.25%p", "금통위 5:2"],
        ],
        "comparisons": [
            {
                "title": "12월 1주차 국내 증시 흐름",
                "note": "종가 기준. 12/5~12/6은 주말 휴장입니다.",
                "columns": ["일자", "코스피", "등락", "코스닥"],
                "rows": [
                    ["11/27 (금)", "4,915.68", "+4.34%", "708.99 (+8.13%)"],
                    ["12/3 (목)", "5,518.27", "+3.17%", "756.13 (+3.27%)"],
                    ["12/4 (금)", "5,241.55", "-5.01%", "711.39 (-5.92%)"],
                ],
            }
        ],
    },
    # ── 월간 ────────────────────────────────────────────────────────────
    {
        "type": "month",
        "id": "month-2026-12",
        "label": "2026년 12월",
        "short_label": "2026년 12월",
        "range": "2026-12-01 ~ 2026-12-11",
        "range_short": "12.01~12.11 (진행 중)",
        "mode": "key",
        "limit_per_cat": 3,
        "dates": DEC,
        "status_note": "12월 11일까지 수집분 기준(진행 중)입니다. 매일 아침 브리핑이 추가되면 같은 달 리포트에 자동으로 합산됩니다.",
        "headline": "12월(1~11일)은 코스피가 5,241.55(12/4)에서 5,351.09(12/10)로 반등한 달의 초입입니다. 12/9 FOMC 0.25%p 인상(4.00~4.25%)과 투자성 상품 설명 가이드라인, 11월 가계대출 +5.8조원, 5대 은행 4%대 무우대 특판이 주요 축입니다.",
        "highlights": [
            {"label": "시장·매크로", "text": "12/10 코스피 5,351.09(+1.71%)·코스닥 733.78(+1.26%). 11/27 종가(4,915.68) 대비 +8.86%이나, 12/10(현지) 미장 나스닥 -3.03%로 12/11 갭다운 위험이 남아 있습니다."},
            {"label": "시장·매크로", "text": "12/9(현지) FOMC는 기준금리를 4.00~4.25%로 0.25%p 인상(12-0). SEP 내년 말 전망은 4.1%→4.6%, 한·미 금리차 상단은 0.75%p에서 1.00%p로 벌어졌습니다."},
            {"label": "금융당국", "text": "12/8 투자성 상품 설명 가이드라인(설명 방법 9·설명서 3·내부통제 4 = 3원칙 16준수기준). 은행·보험사는 2027년 3월까지 도입하고 2027년 1분기 본격 시행합니다."},
            {"label": "금융당국", "text": "11월 전금융권 가계대출 +5.8조원(은행권 +4.7조·주담대 +4.1조). 2027년 1분기부터 다주택·고DSR·고LTV 주담대 위험가중치를 2~4배 높입니다."},
            {"label": "시중은행", "text": "우리은행 '우리VIP 정기예금'이 우대조건 없이 연 4.0%(3조 한도, 6·13개월) — 5대 은행 4%대 무우대 특판. 신한 My플러스 3.75%(최고 +0.50%p), NH올원e 3.75%, 하나 3.70%로 동반 상승했습니다."},
            {"label": "인터넷은행", "text": "카카오뱅크 세이프박스 1억원 한도 폐지(12/10, 1억 초과 연 2.70%), 토스뱅크 애플페이 출시(12/3), 케이뱅크 개인사업자대출 +88.6%. 3사 누적 순이익 6,711억원입니다."},
        ],
        "indicators_title": "12월 주요 지표",
        "indicators_columns": ["지표", "최신값", "변화", "기준"],
        "indicators": [
            ["코스피", "5,351.09", "+1.71%", "12/10 종가"],
            ["코스닥", "733.78", "+1.26%", "12/10 종가"],
            ["원/달러", "1,321.20원", "+1.3원", "12/10"],
            ["美 나스닥", "23,334.34", "-3.03%", "12/10 현지"],
            ["美 기준금리", "4.00~4.25%", "+0.25%p", "12/9 FOMC"],
            ["11월 가계대출", "+5.8조원", "주담대 +4.1조", "금융위 12/10"],
            ["5대 은행 정기예금", "1,037조7,630억원", "+7조2,750억원", "11월 말"],
        ],
        "comparisons": [
            {
                "title": "5대 은행 정기예금 금리 (12월 둘째 주)",
                "note": "우대조건 포함 최고금리 기준. 우리VIP 정기예금은 우대조건 없는 기본금리 4.0%입니다.",
                "columns": ["은행", "상품", "1년 금리", "변경"],
                "rows": [
                    ["우리은행", "우리VIP 정기예금(6·13개월)", "4.00% (우대 없음)", "3조 한도 특판"],
                    ["우리은행", "우리 첫거래우대 정기예금", "4.05% (최고)", "3.80% → 4.05%"],
                    ["신한은행", "My플러스", "3.75% (최고 +0.50%p)", "12월 인상"],
                    ["NH농협은행", "NH올원e예금", "3.75%", "3.65% → 3.75% (12/9)"],
                    ["하나은행", "하나의 정기예금", "3.70%", "3.60% → 3.70% (12/7)"],
                    ["KB국민은행", "KB Star 정기예금", "3.40% (6~12개월)", "3.25% → 3.40% (11/30)"],
                ],
            }
        ],
    },
    {
        "type": "month",
        "id": "month-2026-11",
        "label": "2026년 11월",
        "short_label": "2026년 11월",
        "range": "2026-11-18 ~ 2026-11-30",
        "range_short": "11.18~11.30 수집분",
        "mode": "key",
        "limit_per_cat": 3,
        "dates": NOV,
        "status_note": "11월 18일~30일 수집분 기준입니다. 11월 1~17일 원문은 이 환경에 보관돼 있지 않아 월간 흐름은 수집분과 확인된 지표로만 구성했습니다.",
        "headline": "2026년 11월은 한은이 11/26 기준금리를 3.00%에서 3.25%로 올린 달입니다(5:2, 올해 세 번째 인상). 11/30 증안펀드 10조7,600억원 캐피털콜이 결정되고 코스피는 5,221.17(+6.21%)로 5,200선을 회복했습니다.",
        "highlights": [
            {"label": "통화정책", "text": "11/26 금통위 기준금리 3.00→3.25%(5:2, 황건일·이수형 동결 소수의견). 수정전망은 2026 GDP 3.9%·2027 4.1%, CPI 2026 2.7%·2027 2.4%, 점도표 중간값 3.50%입니다."},
            {"label": "통화정책", "text": "0.25%p 인상 시 가계 약 3조3,000억원·기업 약 3조6,000억원의 이자 부담이 늘어난다는 한은 9월 추산이 함께 제시됐습니다."},
            {"label": "시장·매크로", "text": "코스피 11/27 4,915.68(+4.34%) → 11/30 5,221.17(+6.21%), 3거래일 누적 +11.1%. 11/30 증안펀드 투자관리위원회가 기존 약정 10조7,600억원에 대한 캐피털콜을 결정했습니다."},
            {"label": "금융당국", "text": "3분기 가계신용은 +9조8,000억원(잔액 2,030조5,000억원)으로 1년 반 만에 최소 증가폭, 주담대는 +9조6,000억원(1,202조3,000억원)이었습니다."},
            {"label": "시중은행", "text": "5대 은행 10월 평균 가계대출 금리는 5.120%로 전월 대비 +0.056%p. 우리은행만 가산금리를 3.00→2.76%로 낮춰 4.95→4.77%로 내렸습니다."},
            {"label": "인터넷은행", "text": "3사 3분기 누적 순이익 6,711억원 — 카카오뱅크 4,698억원(+25.3%), 케이뱅크 1,021억원(-1.3%), 토스뱅크 992억원(+21.9%). 2·3위 격차는 29억원입니다."},
        ],
        "indicators_title": "11월 주요 지표",
        "indicators_columns": ["지표", "값", "변화", "기준"],
        "indicators": [
            ["코스피", "5,221.17", "+6.21%", "11/30 종가"],
            ["코스닥", "736.55", "+3.89%", "11/30 종가"],
            ["한국 기준금리", "3.25%", "+0.25%p", "11/26 금통위"],
            ["증안펀드", "10조7,600억원", "캐피털콜 결정", "11/30"],
            ["3분기 가계신용", "+9조8,000억원", "잔액 2,030.5조원", "한은 11/18"],
            ["3분기 증권사 순이익", "2조619억원", "-60.3%", "금감원 12/4"],
        ],
        "comparisons": [
            {
                "title": "5대 은행 10월 가감조정금리·가계대출 금리",
                "note": "가감조정금리는 우대금리를 반영한 실질 조정 폭입니다. 평균 가계대출 금리는 9월 5.064% → 10월 5.120%.",
                "columns": ["은행", "9월 가감조정", "10월 가감조정", "비고"],
                "rows": [
                    ["하나은행", "2.05%", "2.23%", "가산금리 3.55→3.67%"],
                    ["NH농협은행", "1.70%", "1.79%", "가산금리 3.48→3.59%"],
                    ["우리은행", "0.97%", "1.04%", "가산금리 3.00→2.76%, 가계대출 4.95→4.77%"],
                    ["KB국민은행", "1.53%", "1.54%", "—"],
                    ["신한은행", "1.06%", "1.07%", "—"],
                    ["5대 은행 평균", "1.462%", "1.534%", "4개월 연속 축소 후 반등"],
                ],
            }
        ],
    },
    # ── 분기 ────────────────────────────────────────────────────────────
    {
        "type": "quarter",
        "id": "quarter-2026-q4",
        "label": "2026년 4분기",
        "short_label": "2026 Q4",
        "range": "2026-10-01 ~ 2026-12-31",
        "range_short": "10~12월 (진행 중)",
        "mode": "key",
        "limit_per_cat": 4,
        "dates": NOV + DEC,
        "status_note": "4분기 진행 중(11월 18일~12월 11일 수집분)입니다. 분기 마감 후 같은 리포트에 계속 합산됩니다.",
        "headline": "2026년 4분기(10~12월, 진행 중)는 11/26 기준금리 3.25% 인상과 12/9 FOMC 4.00~4.25% 인상이 겹친 분기입니다. 12/10 11월 가계대출 +5.8조원, 12/11 전금업·온투업 보안대책까지 당국 규제가 연말에 집중됐습니다.",
        "highlights": [
            {"label": "금리", "text": "한은 11/26 3.00→3.25%(올해 세 번째 인상) → 미 FOMC 12/9 4.00~4.25%(12-0, SEP 내년 말 4.6%). 한·미 금리차 상단은 0.75%p에서 1.00%p로 확대됐습니다."},
            {"label": "시장·매크로", "text": "코스피는 11/27 4,915.68 → 11/30 5,221.17 → 12/3 5,518.27 → 12/4 5,241.55 → 12/10 5,351.09로, 4분기 안에서 두 차례 급등·급락을 반복했습니다."},
            {"label": "금융당국", "text": "증안펀드 10조7,600억원 캐피털콜(11/30), 투자성 상품 설명 가이드라인(12/8), 중소 금융권 보안관리 강화(12/10), 전금업·온투업 보안대책(12/11)이 분기 후반에 몰렸습니다."},
            {"label": "금융당국", "text": "가계부채 관리가 강화됐습니다. 11월 전금융권 가계대출 +5.8조원에 대해 2027년 1분기부터 다주택·고DSR·고LTV 주담대 위험가중치를 2~4배 높입니다."},
            {"label": "시중은행", "text": "4분기 예금금리는 다시 4%대로 올라섰습니다. 우리은행 우대조건 없는 4.0% 특판(3조 한도)과 NH올원e 3.75%, 5대 은행 정기예금 잔액 1,037.8조원이 그 결과입니다."},
            {"label": "인터넷은행", "text": "3분기 누적 순이익 6,711억원을 낸 3사는 4분기에 카카오뱅크 세이프박스 한도 폐지, 토스뱅크 애플페이, 케이뱅크 개인사업자대출 확대(+88.6%)로 영업 범위를 넓혔습니다."},
        ],
        "indicators_title": "4분기 주요 지표",
        "indicators_columns": ["지표", "최신값", "변화", "기준"],
        "indicators": [
            ["한국 기준금리", "3.25%", "+0.25%p", "11/26 금통위"],
            ["美 기준금리", "4.00~4.25%", "+0.25%p", "12/9 FOMC"],
            ["코스피", "5,351.09", "+1.71%", "12/10 종가"],
            ["11월 가계대출", "+5.8조원", "주담대 +4.1조", "금융위 12/10"],
            ["5대 은행 정기예금", "1,037조7,630억원", "+7조2,750억원", "11월 말"],
            ["3분기 인뱅 3사 순이익", "6,711억원", "카카오 4,698억", "3분기 누적"],
        ],
        "comparisons": [
            {
                "title": "4분기 금리 경로",
                "columns": ["일자", "이벤트", "결과", "비고"],
                "rows": [
                    ["2026-10", "한은 금통위", "동결 (3.00% 유지)", "7·8월 인상 후"],
                    ["2026-11-26", "한은 금통위", "3.00 → 3.25% (+0.25%p)", "5:2, 올해 세 번째"],
                    ["2026-12-09 (현지)", "美 FOMC", "4.00~4.25% (+0.25%p)", "12-0 만장일치, SEP 내년 말 4.6%"],
                    ["2026-12-10", "채권시장 코멘트", "단기채 중심 접근 유효", "미래대응기금 등 새 매수 주체"],
                ],
            },
            {
                "title": "규제 시행 캘린더",
                "note": "원문에 시행 시점이 명시된 항목만 정리했습니다.",
                "columns": ["시행·예정", "내용", "근거"],
                "rows": [
                    ["2026-12 중", "보험회사 경영공시 시행세칙 개정", "금감원 보도자료(12/9)"],
                    ["2027-01-01", "한국형 녹색채권 지침서 개정 시행", "금융위(12/3 게시)"],
                    ["2027-1분기", "다주택·고DSR·고LTV 주담대 위험가중치 2~4배 상향", "금융위(12/10)"],
                    ["2027-1분기", "투자성 상품 설명 가이드라인 본격 시행", "금융위·금감원(12/8), 은행·보험사 2027-03까지 도입"],
                    ["2027-02", "2027년 가계대출 총량 목표 확정", "5대 은행"],
                    ["2028년", "상속·증여세법 개정('주가 누르기 방지법') 적용", "12/2 국회 본회의 통과"],
                ],
            },
        ],
    },
    {
        "type": "quarter",
        "id": "quarter-2026-q3",
        "pinned": True,
        "label": "2026년 3분기",
        "short_label": "2026 Q3",
        "range": "2026-07-01 ~ 2026-09-30",
        "range_short": "7~9월",
        "mode": "filter",
        "any": ["3분기", "K-ICS", "2분기", "반기"],
        "limit_per_cat": 3,
        "dates": NOV + DEC,
        "days_label": "근거 일간 리포트",
        "status_note": "7~9월 원문 브리핑은 이 환경에 보관돼 있지 않아, 11~12월 원문에 정리된 3분기 실적·건전성 수치로 구성했습니다. 지수 흐름 등 분기 중 시장 데이터는 포함하지 않았습니다.",
        "headline": "2026년 3분기는 인터넷은행 3사 누적 순이익 6,711억원, 보험사 K-ICS 214.9%로 마감됐습니다. 증권사 순이익은 전분기 대비 -60.3%(2조619억원), 자산운용사는 -93.5%(1,740억원)로 업권별 편차가 컸습니다.",
        "highlights": [
            {"label": "인터넷은행", "text": "3분기 누적 순이익 6,711억원(카카오 4,698억·케이 1,021억·토스 992억원). 2·3위 격차가 29억원까지 좁혀졌고, 카카오뱅크 순수수료이익 350억6,000만원은 3사 중 유일한 흑자입니다."},
            {"label": "은행", "text": "인터넷은행 신규 주담대 평균 4.883%는 5대 시중은행 5.116%(10월 신규취급액)보다 0.233%p 낮습니다. 중·저신용자 신규 신용대출 비중 목표는 32%에서 34%로 조정됐습니다."},
            {"label": "보험", "text": "9월 말 보험회사 K-ICS는 경과조치 적용 후 214.9%로 전분기 215.2% 대비 0.3%p 하락했습니다(생보 206.0%, 손보 230.7%)."},
            {"label": "증권·운용", "text": "증권 61사 3분기 순이익 2조619억원(-60.3%), 선물 3사 258억원(-29.9%), 자산운용사 1,740억원(-93.5%). 자산운용 518개사 중 321개사(62.0%)가 적자였습니다."},
        ],
        "indicators_title": "3분기 주요 지표",
        "indicators_columns": ["지표", "값", "변화", "기준"],
        "indicators": [
            ["인뱅 3사 누적 순이익", "6,711억원", "카카오 +25.3%", "3분기 누적"],
            ["보험 K-ICS", "214.9%", "-0.3%p", "26.9월말"],
            ["생보 K-ICS", "206.0%", "-0.8%p", "26.9월말"],
            ["손보 K-ICS", "230.7%", "-0.2%p", "26.9월말"],
            ["증권사 순이익", "2조619억원", "-60.3%", "3분기"],
            ["자산운용사 순이익", "1,740억원", "-93.5%", "3분기"],
            ["3분기 가계신용", "+9조8,000억원", "잔액 2,030.5조원", "한은 11/18"],
        ],
        "comparisons": [
            {
                "title": "인터넷은행 3사 3분기 실적·건전성",
                "note": "2026년 3분기 누적 기준. 토스뱅크 수치는 하나금융지주 반영치입니다.",
                "columns": ["항목", "카카오뱅크", "케이뱅크", "토스뱅크"],
                "rows": [
                    ["순이익", "4,698억원 (+25.3%)", "1,021억원 (-1.3%)", "992억원 (+21.9%)"],
                    ["3분기 단독", "—", "421억원 (+119.2%)", "—"],
                    ["ROE", "9.40%", "5.59%", "7.80%"],
                    ["NIM", "—", "—", "2.60%"],
                    ["연체율 / NPL", "—", "—", "1.05% / 0.83%"],
                    ["수신 잔액", "71조8,054억원 (+9.2%)", "29조3,942억원 (-3.3%)", "28조6,831억원 (-5.6%)"],
                ],
            },
            {
                "title": "보험사 지급여력(K-ICS, 26.9월말)",
                "columns": ["구분", "K-ICS", "전분기 대비"],
                "rows": [
                    ["전체", "214.9%", "-0.3%p"],
                    ["생명보험", "206.0%", "-0.8%p"],
                    ["손해보험", "230.7%", "-0.2%p"],
                ],
            },
            {
                "title": "증권·자산운용 3분기 실적",
                "columns": ["업권", "3분기 순이익", "전분기 대비", "비고"],
                "rows": [
                    ["증권 61사", "2조619억원", "-60.3%", "수수료 -2조9,575억원"],
                    ["선물 3사", "258억원", "-29.9%", "—"],
                    ["자산운용 518사", "1,740억원", "-93.5%", "적자 321사(62.0%), ROE 3.2%"],
                ],
            },
        ],
    },
]


# ── 자동 기간 생성 ──────────────────────────────────────────────────────────
import calendar
import copy
import datetime as dt
import re

CATEGORIES = [
    {"id": "market", "label": "시장·매크로"},
    {"id": "regulator", "label": "금융당국"},
    {"id": "bank", "label": "시중은행"},
    {"id": "internet", "label": "인터넷은행"},
]
CAT_LABEL = {c["id"]: c["label"] for c in CATEGORIES}
CAT_ORDER = [c["id"] for c in CATEGORIES]
WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"]

PERIOD_LIMITS = {"week": 3, "month": 3, "quarter": 4}
PERIOD_UNIT = {"week": "주", "month": "달", "quarter": "분기"}

# build_report.py 의 일간 헤드라인 선정 기준과 같은 목록을 쓴다.
SIGNAL_TERMS = (
    "금리", "대출", "예금", "실적", "특판", "FOMC", "보안", "규정", "가이드라인",
    "개편", "발표", "순이익", "증가", "인상", "하락", "상승", "적자", "흑자",
    "K-ICS", "가계부채", "MOU", "자본", "수급", "환율", "주담대", "적발", "제재",
)
NEGATIVE_TERMS = (
    "일정", "체크포인트", "점검 포인트", "관전 포인트", "챙길 것", "흐름 읽기",
    "확인되지", "게시되지", "구분해야", "미게시", "부재", "유의사항",
)

BOILERPLATE_LEAD_RE = re.compile(
    r"(?:국내\s*정규장은\s*\d{1,2}:\d{2}\s*마감|작성\s*시점.*(?:개장\s*전|마감\s*전)"
    r"|아직\s*개장\s*전|정규장\s*개장\s*전이다|작성\s*시점은)"
)

HEADLINE_MAX = 290
HEADLINE_FIRST = 130
HEADLINE_MORE = 100
HIGHLIGHT_MAX = 175

# 지표 표에 담는 시장 지수(순서 고정). kind: pct=등락률, fx=원, bp=금리차
INDEX_ROWS = [
    ("kospi", "코스피", "pct", "kr"),
    ("kosdaq", "코스닥", "pct", "kr"),
    ("usdkrw", "원/달러", "fx", "kr"),
    ("nasdaq", "美 나스닥", "pct", "us"),
    ("vix", "VIX", "pct", "us"),
    ("ust10y", "美 10년물", "bp", "us"),
]
# 손으로 쓴 기간의 지표 이름과 자동 지표 이름이 다를 때 중복으로 보는 쌍
INDICATOR_ALIASES = {"美 기준금리": "美 연준 기준금리", "한국 기준금리": "한국은행 기준금리"}


def _d(s: str) -> dt.date:
    return dt.date.fromisoformat(str(s))


def _mmdd(s: str) -> str:
    d = _d(s)
    return f"{d.month:02d}/{d.day:02d}"


def month_week(day: dt.date) -> int:
    """달력 월 기준 n주차. 1일이 든 주(월~일)가 1주차다(2026-12-01 화 → 1주차, 12-07 월 → 2주차)."""
    first = day.replace(day=1)
    return (day.day + first.weekday() - 1) // 7 + 1


def _week_bounds(day: dt.date) -> tuple[dt.date, dt.date]:
    monday = day - dt.timedelta(days=day.weekday())
    sunday = monday + dt.timedelta(days=6)
    mstart = day.replace(day=1)
    mend = day.replace(day=calendar.monthrange(day.year, day.month)[1])
    return max(monday, mstart), min(sunday, mend)


def _month_bounds(day: dt.date) -> tuple[dt.date, dt.date]:
    return day.replace(day=1), day.replace(day=calendar.monthrange(day.year, day.month)[1])


def _quarter_of(day: dt.date) -> int:
    return (day.month - 1) // 3 + 1


def _quarter_bounds(day: dt.date) -> tuple[dt.date, dt.date]:
    q = _quarter_of(day)
    sm = 3 * (q - 1) + 1
    em = sm + 2
    return dt.date(day.year, sm, 1), dt.date(day.year, em, calendar.monthrange(day.year, em)[1])


def _base_spec(kind: str, pid: str, dates: list[str], latest: dt.date) -> dict:
    first, last = _d(dates[0]), _d(dates[-1])
    if kind == "week":
        m = re.fullmatch(r"week-(\d{4})-(\d{2})-w(\d+)", pid)
        y, mo, w = int(m.group(1)), int(m.group(2)), int(m.group(3))
        cs, ce = _week_bounds(first)
        label, short = f"{y}년 {mo}월 {w}주차", f"{mo}월 {w}주차"
        rng = f"{first.isoformat()} ~ {last.isoformat()}"
        rs = f"{first:%m.%d}~{last:%m.%d}"
    elif kind == "month":
        m = re.fullmatch(r"month-(\d{4})-(\d{2})", pid)
        y, mo = int(m.group(1)), int(m.group(2))
        cs, ce = _month_bounds(first)
        label, short = f"{y}년 {mo}월", f"{y}년 {mo}월"
        rng = f"{first.isoformat()} ~ {last.isoformat()}"
        rs = f"{first:%m.%d}~{last:%m.%d}"
    else:
        m = re.fullmatch(r"quarter-(\d{4})-q(\d)", pid)
        y, q = int(m.group(1)), int(m.group(2))
        cs, ce = _quarter_bounds(first)
        sm, em = cs.month, ce.month
        label, short = f"{y}년 {q}분기", f"{y} Q{q}"
        rng = f"{cs.isoformat()} ~ {ce.isoformat()}"
        rs = f"{sm}~{em}월"
    ongoing = ce >= latest
    if ongoing:
        rs += " (진행 중)"
    return {
        "type": kind,
        "id": pid,
        "label": label,
        "short_label": short,
        "range": rng,
        "range_short": rs,
        "status": "ongoing" if ongoing else "closed",
        "limit_per_cat": PERIOD_LIMITS[kind],
        "dates": list(dates),
        "_cal_start": cs.isoformat(),
        "_cal_end": ce.isoformat(),
    }


def _period_groups(dates: list[str]) -> dict[str, dict[str, list[str]]]:
    groups: dict[str, dict[str, list[str]]] = {"week": {}, "month": {}, "quarter": {}}
    for s in dates:
        d = _d(s)
        groups["week"].setdefault(f"week-{d.year:04d}-{d.month:02d}-w{month_week(d)}", []).append(s)
        groups["month"].setdefault(f"month-{d.year:04d}-{d.month:02d}", []).append(s)
        groups["quarter"].setdefault(f"quarter-{d.year:04d}-q{_quarter_of(d)}", []).append(s)
    return groups


# ── 기간 본문 재료 ──────────────────────────────────────────────────────────
def period_items(dates: list[str], reports: dict[str, dict]) -> list[dict]:
    """기간에 든 일간 리포트의 핵심 항목(key)을 날짜와 함께 모은다."""
    out = []
    for d in dates:
        rep = reports.get(d)
        if not rep:
            continue
        for it in rep.get("items", []):
            if not it.get("key"):
                continue
            out.append(dict(it, day=d))
    return out


def _sig_score(it: dict) -> float:
    title = it.get("title") or ""
    summary = it.get("summary") or ""
    s = min(it.get("chars", 0), 1200) * 0.004
    s += sum(7 for k in SIGNAL_TERMS if k in title)
    s += sum(2.5 for k in SIGNAL_TERMS if k in summary)
    s -= sum(30 for k in NEGATIVE_TERMS if k in title)
    s -= sum(12 for k in ("현황", "지형", "목록", "전망", "예정", "비교", "정리") if k in title)
    if any(k in summary[:90] for k in ("확인되지 않", "게시되지 않", "공식 수치")):
        s -= 18
    if re.search(r"\d[\d,.]*(조|억|%p|%|원|명|건)", summary[:140]):
        s += 4
    return s


def _rank_key(it: dict):
    """일간 헤드라인 순위와 같은 기준: 언론사 원문 수 → 신호 점수 → 분량."""
    return (-len(it.get("sources") or []), -round(_sig_score(it), 3), -int(it.get("chars", 0)))


def _sentences(summary: str) -> list[str]:
    t = re.sub(r"\s+", " ", str(summary or "")).strip()
    return [s.strip() for s in re.split(r"(?<=[.!?。])\s+", t) if s.strip()]


def _clip(s: str, limit: int) -> str:
    if len(s) <= limit:
        return s
    cut = s[:limit]
    for sep in ("다. ", "고, ", "이며 ", "하고, ", "지만 ", "며, ", ", ", "·"):
        i = cut.rfind(sep)
        if i >= limit * 0.55:
            return cut[:i].rstrip(" ,·") + "…"
    i = cut.rfind(" ")
    if i >= limit * 0.55:
        return cut[:i].rstrip(" ,·") + "…"
    return cut.rstrip(" ,·") + "…"


ENUM_PREFIX_RE = re.compile(r"^\s*(?:[①-⑳]|\(?\d{1,2}\)|\[?\d{1,2}\]|\d{1,2}\.\s+|[■□●○•])\s*")


def _strip_enum(s: str) -> str:
    """앞머리 번호(1) · 3. · ① 등)만 걷어낸다. 수치·날짜는 건드리지 않는다."""
    return ENUM_PREFIX_RE.sub("", s).strip()


def _lead_text(summary: str, limit: int = HEADLINE_FIRST) -> str:
    """요약의 첫 의미 문장(작성 시점·개장 전 안내는 건너뜀)을 그대로 쓴다."""
    for s in _sentences(summary):
        if BOILERPLATE_LEAD_RE.search(s) or len(s) < 12:
            continue
        s = _strip_enum(s)
        if len(s) < 12:
            continue
        return _clip(s, limit)
    return ""


def _too_similar(a: str, b: str) -> bool:
    ga = {a[i:i + 4] for i in range(max(0, len(a) - 3))}
    gb = {b[i:i + 4] for i in range(max(0, len(b) - 3))}
    if not ga or not gb:
        return False
    return len(ga & gb) / len(ga | gb) > 0.35


def _plain_range(base: dict) -> str:
    return base["range_short"].replace(" (진행 중)", "")


def _day_headline_leads(dates: list[str], reports: dict[str, dict]) -> list[tuple[str, str]]:
    """기간 안 일간 리포트의 AI 총평 첫 문장 후보. 그날 언론사 원문이 많이 붙은 날을 앞세운다."""
    cands = []
    for d in dates:
        rep = reports.get(d) or {}
        text = _lead_text(rep.get("headline") or "", 1000)
        if len(text) < 25:
            continue
        st = rep.get("stats") or {}
        weight = int(st.get("press_links") or 0) * 10 + int(st.get("items") or 0)
        cands.append((d, weight, text))
    cands.sort(key=lambda x: x[0], reverse=True)   # 같은 무게면 최근 날짜 먼저
    cands.sort(key=lambda x: x[1], reverse=True)
    return [(d, text) for d, _w, text in cands]


def _auto_headline(base: dict, items: list[dict], dates: list[str], reports: dict[str, dict]) -> str:
    """기간 총평. 그날그날의 AI 총평 첫 문장(이미 정리된 문장)을 골라 이어 붙인다.

    일간 총평이 없으면 기간 핵심 항목 요약의 첫 문장을 쓴다. 수치·표현은 그대로 둔다.
    """
    cands: list[tuple[str, str]] = _day_headline_leads(dates, reports)
    if not cands:
        for it in sorted(items, key=_rank_key):
            full = _lead_text(it.get("summary") or "", 1000)
            if len(full) >= 25:
                cands.append((it.get("day") or "", full))
    if not cands:
        return f"{base['label']}({_plain_range(base)}) 기간의 일간 리포트 {len(dates)}일분입니다."

    first_s = ""
    for _d0, full in cands:
        if len(full) <= HEADLINE_FIRST:
            first_s = full
            break
    if not first_s:
        first_s = _clip(cands[0][1], HEADLINE_FIRST)
    leads = [first_s]
    for _d0, full in cands[1:]:
        if len(leads) >= 3:
            break
        if len(full) > 170:
            full = _clip(full, HEADLINE_MORE + 10)
        if full == first_s or len(full) < 25:
            continue
        if any(_too_similar(full, u) for u in leads):
            continue
        leads.append(full)

    out = f"{base['label']}({_plain_range(base)}) — {leads[0]}"
    for s in leads[1:]:
        if len(out) + 1 + len(s) > HEADLINE_MAX:
            continue
        out = f"{out} {s}"
    return out


DATE_MD_RE = re.compile(r"(?<![\d.])(\d{1,2})/(\d{1,2})(?![\d.])")
DATE_KO_RE = re.compile(r"(?<!\d)(\d{1,2})월\s*(\d{1,2})일")
DATE_ISO_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


def _fresh_for_new(text: str, cutoff: str, day: str) -> bool:
    """새 구간 자동 핵심 흐름이 손글 구간(≤ cutoff)의 옛 소식만 다시 말하지 않게 거른다.

    글에 날짜가 있으면 그중 하나라도 cutoff 이상이면 새 소식으로 본다.
    날짜가 없으면 그대로 둔다.
    """
    cut = _d(cutoff)
    ref = _d(day).year if day else cut.year
    found: list[dt.date] = []
    for y, m, d in DATE_ISO_RE.findall(text):
        try:
            found.append(dt.date(int(y), int(m), int(d)))
        except ValueError:
            pass
    for m, d in DATE_MD_RE.findall(DATE_ISO_RE.sub(" ", text)) + DATE_KO_RE.findall(text):
        try:
            cand = dt.date(ref, int(m), int(d))
        except ValueError:
            continue
        if day and cand > _d(day) + dt.timedelta(days=7):
            try:
                cand = dt.date(ref - 1, int(m), int(d))
            except ValueError:
                continue
        found.append(cand)
    if not found:
        return True
    return any(c >= cut for c in found)


def _auto_highlights(items: list[dict], max_n: int = 4, keep=None) -> list[dict]:
    """분야별로 가장 많이 보도된 핵심 항목의 첫 문장을 핵심 흐름으로 뽑는다."""
    ranked = sorted(items, key=_rank_key)
    chosen: list[dict] = []
    used: set[int] = set()

    def add(idx: int) -> bool:
        txt = _lead_text(ranked[idx].get("summary") or "", 1000)
        if len(txt) < 25:
            return False
        txt = _clip(txt, HIGHLIGHT_MAX)
        if any(_too_similar(txt, c["text"]) for c in chosen):
            return False
        it = ranked[idx]
        if keep is not None and not keep(txt, it):
            return False
        chosen.append({"label": CAT_LABEL.get(it.get("category"), it.get("category_label") or ""), "text": txt})
        used.add(idx)
        return True

    for cat in CAT_ORDER:
        if len(chosen) >= max_n:
            break
        for idx, it in enumerate(ranked):
            if idx in used or it.get("category") != cat:
                continue
            if add(idx):
                break
    for idx in range(len(ranked)):
        if len(chosen) >= max_n:
            break
        if idx in used:
            continue
        add(idx)
    return chosen


def _auto_status_note(base: dict, dates: list[str]) -> str:
    first, last = _d(dates[0]), _d(dates[-1])
    cs = _d(base["_cal_start"])
    parts = []
    if cs < first:
        parts.append(
            f"{cs.month}월 {cs.day}일 이전 원문은 보관돼 있지 않아 "
            f"{first.month}월 {first.day}일~{last.month}월 {last.day}일 수집분 기준입니다."
        )
    if base.get("status") == "ongoing":
        parts.append(
            f"{last.month}월 {last.day}일까지 수집분 기준(진행 중)입니다. "
            f"매일 아침 브리핑이 추가되면 같은 {PERIOD_UNIT[base['type']]} 리포트에 자동으로 합산됩니다."
        )
    return " ".join(parts)


# ── 시장 데이터(data/market_indices.json)에서 지표·비교표 만들기 ─────────────
def _daily_series(market: dict, idx_id: str) -> tuple[list[tuple[str, float]], int]:
    for i in (market or {}).get("indices", []) or []:
        if i.get("id") == idx_id:
            pts = (i.get("series") or {}).get("daily") or []
            out = []
            for p in pts:
                if isinstance(p, (list, tuple)) and len(p) >= 2 and p[1] is not None:
                    out.append((str(p[0]), float(p[1])))
            out.sort(key=lambda x: x[0])
            return out, int(i.get("dp", 2))
    return [], 2


def _period_change(pts: list[tuple[str, float]], cs: str, ce: str):
    base_pt = end_pt = None
    for d, v in pts:
        if d < cs:
            base_pt = (d, v)
        elif d <= ce:
            end_pt = (d, v)
        else:
            break
    return base_pt, end_pt


def _fmt_val(v: float, dp: int, kind: str) -> str:
    if kind == "fx":
        return f"{v:,.{dp}f}원"
    if kind == "bp":
        return f"{v:.{dp}f}%"
    return f"{v:,.{dp}f}"


def _auto_indicators(base: dict, market: dict) -> list[list[str]]:
    cs, ce = base["_cal_start"], base["_cal_end"]
    rows: list[list[str]] = []
    for idx_id, label, kind, region in INDEX_ROWS:
        pts, dp = _daily_series(market, idx_id)
        base_pt, end_pt = _period_change(pts, cs, ce)
        if not end_pt:
            continue
        d, v = end_pt
        where = ("현지 " if region == "us" else "") + ("주간거래" if kind == "fx" else "종가")
        if base_pt:
            bd, bv = base_pt
            if kind == "fx":
                diff = v - bv
                pct = diff / bv * 100 if bv else 0.0
                chg = f"{diff:+.2f}원 ({pct:+.2f}%)"
            elif kind == "bp":
                chg = f"{(v - bv) * 100:+.1f}bp"
            else:
                pct = (v / bv - 1) * 100 if bv else 0.0
                chg = f"{pct:+.2f}%"
            note = f"{_mmdd(d)} {where} ({_mmdd(bd)} {_fmt_val(bv, dp, kind)} 대비)"
        else:
            chg = "—"
            note = f"{_mmdd(d)} {where}"
        rows.append([label, _fmt_val(v, dp, kind), chg, note])

    for p in ((market or {}).get("rates") or {}).get("policy", []) or []:
        changes = p.get("changes") or []
        cur = prev = None
        for entry in changes:
            if str(entry[0]) <= ce:
                prev, cur = cur, entry
            else:
                break
        if not cur:
            continue
        changed = cs <= str(cur[0]) <= ce
        cd = _d(cur[0])
        dlabel = f"{cd:%m/%d}" if cd.year == _d(cs).year else f"{cd.year}-{cd:%m-%d}"
        if p.get("id") == "bok":
            v = float(cur[1])
            pv = float(prev[1]) if prev else v
            rows.append([
                "한국은행 기준금리", f"{v:.2f}%",
                f"{v - pv:+.2f}%p" if changed and prev else "변동 없음",
                f"{dlabel} 금통위" + ("" if changed else " (기준)"),
            ])
        elif p.get("id") == "fed":
            low, high = float(cur[1]), float(cur[2])
            phigh = float(prev[2]) if prev else high
            rows.append([
                "美 연준 기준금리", f"{low:.2f}~{high:.2f}%",
                f"{high - phigh:+.2f}%p" if changed and prev else "변동 없음",
                f"{dlabel} FOMC" + ("" if changed else " (기준)"),
            ])
    return rows


def _kospi_kosdaq(market: dict):
    kp, _ = _daily_series(market, "kospi")
    kq, _ = _daily_series(market, "kosdaq")
    return kp, kq, {d: (i, v) for i, (d, v) in enumerate(kq)}


def _kq_at(kq: list[tuple[str, float]], day: str):
    """day 이하 마지막 코스닥 종가와 그 전 거래일 종가."""
    idx = None
    for i, (d, _v) in enumerate(kq):
        if d <= day:
            idx = i
        else:
            break
    if idx is None:
        return None
    v = kq[idx][1]
    prev = kq[idx - 1][1] if idx > 0 else None
    return v, prev


def _row_for_day(kp, kq, i: int, prev_i: int | None = None):
    """i번째 거래일 종가 행. 등락은 prev_i(기본: 직전 거래일) 종가 대비."""
    d, v = kp[i]
    pj = i - 1 if prev_i is None else prev_i
    prev = kp[pj][1] if pj is not None and pj >= 0 else None
    pct = (v / prev - 1) * 100 if prev else 0.0
    qtxt = "—"
    q = _kq_at(kq, d)
    if q:
        qv = q[0]
        qprev = None
        if pj is not None and pj >= 0:
            qp = _kq_at(kq, kp[pj][0])
            qprev = qp[0] if qp else None
        qtxt = f"{qv:,.2f} ({((qv / qprev - 1) * 100):+.2f}%)" if qprev else f"{qv:,.2f}"
    dd = _d(d)
    return dd, v, pct, qtxt


def _last_idx_before(kp, day: str) -> int | None:
    idx = None
    for i, (d, _v) in enumerate(kp):
        if d < day:
            idx = i
        else:
            break
    return idx


def _compare_week(base: dict, market: dict) -> dict | None:
    kp, kq, _qmap = _kospi_kosdaq(market)
    lo, hi = base["dates"][0], base["dates"][-1]   # 그 주에 실제로 리포트가 있는 날짜 범위
    rows = []
    for i, (d, _v) in enumerate(kp):
        if d < lo or d > hi:
            continue
        dd, v, pct, qtxt = _row_for_day(kp, kq, i)
        rows.append([f"{dd:%m/%d} ({WEEKDAYS[dd.weekday()]})", f"{v:,.2f}", f"{pct:+.2f}%", qtxt])
    if not rows:
        return None
    return {
        "title": f"{base['short_label']} 국내 증시 흐름",
        "note": "코스피·코스닥 종가 기준, 거래일만 담았습니다.",
        "columns": ["일자", "코스피", "등락", "코스닥"],
        "rows": rows,
    }


def _compare_month(base: dict, market: dict) -> dict | None:
    kp, kq, _qmap = _kospi_kosdaq(market)
    weeks: dict[int, list[int]] = {}
    for i, (d, _v) in enumerate(kp):
        if d < base["_cal_start"] or d > base["_cal_end"]:
            continue
        weeks.setdefault(month_week(_d(d)), []).append(i)
    rows = []
    mo = _d(base["_cal_start"]).month
    prev_last: int | None = _last_idx_before(kp, base["_cal_start"])
    for wk in sorted(weeks):
        i = weeks[wk][-1]  # 그 주차 마지막 거래일
        dd, v, pct, qtxt = _row_for_day(kp, kq, i, prev_last)
        rows.append([f"{mo}월 {wk}주차 ({dd:%m/%d})", f"{v:,.2f}", f"{pct:+.2f}%", qtxt])
        prev_last = i
    if not rows:
        return None
    return {
        "title": f"{_d(base['_cal_start']).year}년 {mo}월 주차별 국내 증시",
        "note": "각 주차 마지막 거래일 종가 기준, 등락은 직전 주 마지막 거래일 대비입니다.",
        "columns": ["주차", "코스피", "등락", "코스닥"],
        "rows": rows,
    }


def _compare_quarter(base: dict, market: dict) -> dict | None:
    kp, kq, _qmap = _kospi_kosdaq(market)
    cs, ce = _d(base["_cal_start"]), _d(base["_cal_end"])
    rows = []
    prev_last: int | None = _last_idx_before(kp, base["_cal_start"])
    for mo in range(cs.month, ce.month + 1):
        idxs = [i for i, (d, _v) in enumerate(kp) if _d(d).year == cs.year and _d(d).month == mo and cs <= _d(d) <= ce]
        if not idxs:
            continue
        i = idxs[-1]
        dd, v, pct, qtxt = _row_for_day(kp, kq, i, prev_last)
        rows.append([f"{mo}월 ({dd:%m/%d})", f"{v:,.2f}", f"{pct:+.2f}%", qtxt])
        prev_last = i
    if not rows:
        return None
    q = _quarter_of(cs)
    return {
        "title": f"{cs.year}년 {q}분기 월별 국내 증시",
        "note": "각 달 마지막 거래일 종가 기준, 등락은 전달 마지막 거래일 대비입니다.",
        "columns": ["월", "코스피", "등락", "코스닥"],
        "rows": rows,
    }


def _auto_comparisons(base: dict, market: dict) -> list[dict]:
    fn = {"week": _compare_week, "month": _compare_month, "quarter": _compare_quarter}[base["type"]]
    block = fn(base, market)
    return [block] if block else []


def _auto_spec(base: dict, reports: dict[str, dict], market: dict) -> dict:
    items = period_items(base["dates"], reports)
    kind = base["type"]
    if kind == "week":
        ind_title, ind_cols = "주간 주요 지표", ["지표", "주간 말", "주간 변화", "비고"]
    elif kind == "month":
        ind_title, ind_cols = f"{_d(base['_cal_start']).month}월 주요 지표", ["지표", "최신값", "변화", "기준"]
    else:
        ind_title, ind_cols = f"{_quarter_of(_d(base['_cal_start']))}분기 주요 지표", ["지표", "최신값", "변화", "기준"]
    spec = {
        "type": kind,
        "id": base["id"],
        "label": base["label"],
        "short_label": base["short_label"],
        "range": base["range"],
        "range_short": base["range_short"],
        "status": base["status"],
        "status_note": _auto_status_note(base, base["dates"]),
        "summary_note": "",
        "limit_per_cat": PERIOD_LIMITS[kind],
        "dates": list(base["dates"]),
        "headline": _auto_headline(base, items, base["dates"], reports),
        "highlights": _auto_highlights(items, 4),
        "indicators_title": ind_title,
        "indicators_columns": ind_cols,
        "indicators": _auto_indicators(base, market),
        "comparisons": _auto_comparisons(base, market),
        "days_label": "포함된 일간 리포트",
    }
    return spec


def _extend_with_curated(spec: dict, curated: dict, reports: dict[str, dict]) -> None:
    """새 날짜가 붙은 손글 기간: 새 구간의 자동 핵심 흐름과 기존 수기 자료를 합친다."""
    cutoff = max(curated.get("dates") or ["0000-00-00"])
    new_dates = [d for d in spec["dates"] if d > cutoff]
    base_hls = list(curated.get("highlights", []))
    if new_dates:
        fresh = _auto_highlights(
            period_items(new_dates, reports), 4,
            keep=lambda txt, it: _fresh_for_new(txt, cutoff, it.get("day") or ""),
        )
        # 이미 손으로 쓴 흐름과 같은 사실이면 덧붙이지 않는다.
        fresh = [h for h in fresh if not any(_too_similar(h["text"], c["text"]) for c in base_hls)]
        base_hls += fresh
    spec["highlights"] = base_hls

    auto_labels = {r[0] for r in spec.get("indicators", [])}
    extras = []
    for row in curated.get("indicators", []):
        if INDICATOR_ALIASES.get(row[0], row[0]) in auto_labels or row[0] in auto_labels:
            continue
        extras.append(row)
    spec["indicators"] = list(spec.get("indicators", [])) + extras[:3]
    spec["comparisons"] = list(spec.get("comparisons", [])) + list(curated.get("comparisons", []))


def build_period_specs(report_dates, reports: dict[str, dict] | None = None, market: dict | None = None) -> list[dict]:
    """실제 존재하는 일간 리포트 날짜 → 주간·월간·분기 기간 스펙 목록.

    - 날짜가 있는 기간은 모두 만든다(닫힌 기간·진행 중 기간 포함).
    - CURATED_PERIODS 의 기간과 날짜가 같으면 손으로 쓴 스펙을 그대로 쓴다.
      날짜가 늘어났으면 자동 스펙으로 다시 만들고 수기 자료를 덧붙인다.
    - pinned 수기 기간(quarter-2026-q3)은 보고 있는 날짜가 없어도 그대로 유지한다.
    """
    reports = reports or {}
    market = market or {}
    dates = sorted({str(d) for d in (report_dates or []) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d))})
    curated = {s["id"]: s for s in CURATED_PERIODS}
    specs: list[dict] = []
    dynamic_ids: set[str] = set()
    if dates:
        latest = _d(dates[-1])
        groups = _period_groups(dates)
        for kind in ("week", "month", "quarter"):
            for pid, ds in sorted(groups[kind].items(), key=lambda kv: (kv[1][-1], kv[0]), reverse=True):
                dynamic_ids.add(pid)
                base = _base_spec(kind, pid, ds, latest)
                c = curated.get(pid)
                if c is not None and sorted(c.get("dates") or []) == ds:
                    specs.append(copy.deepcopy(c))
                elif c is not None and not c.get("pinned"):
                    spec = _auto_spec(base, reports, market)
                    _extend_with_curated(spec, c, reports)
                    specs.append(spec)
                elif c is not None:
                    specs.append(copy.deepcopy(c))
                else:
                    specs.append(_auto_spec(base, reports, market))
    for c in CURATED_PERIODS:
        if c.get("pinned") and c["id"] not in dynamic_ids:
            specs.append(copy.deepcopy(c))
    return specs
