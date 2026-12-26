# 금융AllOne · JK 전용 금융 리포트

**배포 주소: https://finance-report-kind-ks.vercel.app**


매일 아침 K-EXAONE 2.5 브리핑 원문과 금융위원회·금융감독원 보도자료를 정리해 보여 주는 **정적 웹앱**입니다.
서버·DB 없이 `data/` 아래 JSON만 읽고, 매일 브리핑이 끝나면 원문을 파싱해 JSON을 갱신하면 Vercel이 자동으로 다시 배포합니다. 비용 0원(Vercel Hobby).

## 화면

- **로딩 화면**: 첫 진입 시 인라인 스타일 스플래시(`#appSplash`)가 CSS·JS·`data/index.json`·최신 리포트 JSON을 기다리는 동안 바로 표시되고(최소 320ms, 실패·7초 지연 시 안내+다시 시도 버튼), 이후 부드럽게 페이드아웃됩니다. 날짜·주기 전환과 지수·금리 진입, 원문 탭 로드 중에는 상단 얇은 진행 바(`#topProgress`)와 카드형 쉬머 스켈레톤이 표시됩니다(`role="status"`·`aria-live="polite"`, `prefers-reduced-motion` 대응).
- **지수·금리**: 상단 `브리핑 / 지수·금리` 탭으로 오갑니다(`#indices` 딥링크, 종목별 `#indices/kospi`).
- **일간**: 발행일 달력(월 이동·오늘/최신 이동·발행일 표시) · `AI Generated` 총평 카드 · 분야 탭(전체·핵심 / 시장·매크로 / 금융당국 / 시중은행 / 인터넷은행 / 원문) · 이슈 카드 → 상세 모달 · 목차 보기 · 과거 발행 리포트(요약 보기, 원문 .md 다운로드)
- **주간 / 월간 / 분기**: 기간 선택(달력 패널의 기간 목록) · AI 총평 · 핵심 흐름 · 지표 비교표 · 분야별 카드 · 기간에 포함된(또는 근거) 일간 리포트 · 요약 원문(.md)
- 키워드 검색, 모바일/데스크톱 반응형, Pretendard 전수 적용.

## 구조

```
index.html                   화면
styles.css                   스타일(디자인 토큰은 파일 맨 위 :root)
app.js                       렌더러(마크다운 렌더 · 탭 · 모달 · 검색 · 발행일 달력)
favicon.svg                  사이트 아이콘(벡터)
favicon.ico · favicon-16x16.png · favicon-32x32.png · apple-touch-icon.png · icon-192.png · icon-512.png
site.webmanifest             홈 화면 추가용 매니페스트
scripts/make_favicons.py     파비콘 PNG/ICO 생성기(빨간 둥근 사각형 + 흰 막대 3개)
data/index.json              리포트 목록(일간·주간·월간·분기)
data/market_indices.json     지수·금리 탭 데이터(지수 8종 시계열 + 기초 금리)
data/reports/YYYY-MM-DD.json  일간 리포트 1건
data/headlines/YYYY-MM-DD.txt AI Generated 헤드라인 수기 지정(선택)
data/periods/*.json          주간·월간·분기 리포트
data/raw/*.md                브리핑 원문(다운로드 대상)
data/raw/periods/*.md        기간 리포트 요약 원문
scripts/periods.py           주간·월간·분기 자동 생성(일간 날짜 기준) + 12/11 이전 수기 기간
scripts/build_report.py      원문 → JSON 빌더 (일간 + 기간 + index.json)
scripts/fetch_market_data.py 지수·금리 수집기 (Yahoo · 한국은행 · 연준 · 은행연합회)
tests/verify.py              Playwright 화면·동작 검증
tests/verify_indices.py      Playwright 지수·금리 탭 검증
tests/test_periods.py        주간·월간·분기 자동 생성 단위 테스트(2027년 픽스처 포함)
vercel.json                  캐시·보안 헤더
```

## 매일 갱신 (자동화 연결점)

브리핑이 끝난 뒤 원문 파일을 받아 두고 빌더를 한 번 돌리면 됩니다.

```bash
# 원문 1건 추가 + 커밋·푸시(→ Vercel 자동 재배포)까지 한 번에
scripts/update_and_push.sh --md ../downloads/exaone_briefing_20261212.md --date 2026-12-12

# 데이터만 다시 만들기
python3 scripts/build_report.py            # 전체 재빌드 + 기간 리포트 + index.json
python3 scripts/build_report.py --periods-only     # 일간은 그대로 두고 주간·월간·분기와 index.json만 재생성
python3 scripts/build_report.py --only 2026-12-12   # 특정 날짜만 다시 빌드(기간 리포트도 함께 갱신)
```

- 원문이 `downloads/`·`attachments/` 어디에 있든 `exaone_briefing_YYYYMMDD.md` 이름이면 자동으로 찾습니다.
- 같은 날짜 원문이 `data/raw/`에만 있으면 `status: draft`(1차 요약)로 표시되고, 실제 원문이 들어오면 `complete`로 바뀝니다.
- **주간·월간·분기는 `scripts/periods.py`가 `data/reports/*.json`의 날짜 전체를 기준으로 자동으로 만듭니다.**
  - 주간: 달력 월 기준 n주차(1일이 든 월~일 주가 1주차, 예: 12월 1주차 `12/1~12/6`, 2주차 `12/7~12/13`), `week-YYYY-MM-wN`
  - 월간: `month-YYYY-MM`, 분기: `quarter-YYYY-qN`(분기 범위는 달력 분기 `YYYY-01-01 ~ …`)
  - 날짜가 있는 기간은 완료·진행 중 모두 만들고, 진행 중 기간은 `status: ongoing`으로 새 일간 리포트가 들어오면 같은 기간에 누적됩니다.
  - AI 총평은 그 기간 일간 리포트의 총평 첫 문장(언론사 원문이 많이 붙은 날부터, `data/headlines` 수기 헤드라인 우선)을 이어 붙이고, 핵심 흐름은 분야별 대표 핵심 항목의 첫 문장을 씁니다.
  - 주요 지표·증시 비교표는 `data/market_indices.json`(코스피·코스닥·원/달러·나스닥·VIX·미 10년물·한국은행·연준 기준금리)에서 계산하며, 시장 데이터가 없는 기간은 해당 표만 빠집니다.
  - 2026-12-11 이전에 손으로 쓴 기간(`CURATED_PERIODS`)은 날짜가 같으면 그대로 쓰고, 새 날짜가 붙으면 자동 본문에 수기 핵심 흐름·비교표·겹치지 않는 지표를 덧붙입니다(기존 ID·라벨·스키마 유지).
  - `scripts/update_and_push.sh` 한 번으로 시장 데이터 → 일간 → 주간·월간·분기 → `index.json`이 모두 갱신되고 `data/`가 커밋·푸시됩니다.
- `git add -A && git commit && git push` 하면 Vercel이 자동 재배포합니다.

## AI Generated 헤드라인(당일 최다 이슈)

상단 `AI Generated · 당일 최다 이슈` 문단은 그날 가장 많이 보도된 이슈와 핵심 이슈를 실제 항목 요약으로 엮은 2~3문장입니다.

1. `downloads/exaone_headline_YYYYMMDD.txt` 또는 `data/headlines/YYYY-MM-DD.txt`가 있으면 그 문장을 그대로 씁니다(첫 줄 `#`은 주석).
2. 없으면 `build_report.py`의 `HEADLINE_OVERRIDE`에 적힌 날짜의 문장을 씁니다.
3. 둘 다 없으면 자동 생성합니다: 붙은 언론사 기사 수(최다 보도) → 핵심 항목 → 신호 점수 → 분량 순으로 이슈를 고르고, 각 항목 `summary`의 첫 문장을 그대로 이어 120~200자 안팎으로 만듭니다. 제목·건수 나열 문장은 만들지 않습니다.

```bash
python3 scripts/build_report.py --only 2026-12-17   # 헤드라인만 바꿔 다시 빌드
```

## 관련 언론사 원문 링크

각 이슈 카드와 상세 모달에 **언론사명 + 기사 헤드라인 + 새 탭 링크**만 붙습니다(기사 본문·발췌는 넣지 않음 — 저작권).
링크를 붙이려면 같은 날짜의 원문 목록 파일을 두면 됩니다.

```
downloads/exaone_sources_YYYYMMDD.json   또는   data/sources/YYYY-MM-DD.json
[{"part": 1, "category": "market|regulator|bank|internet", "press": "연합뉴스",
  "headline": "기사 헤드라인", "url": "https://...", "keywords": ["코스피", "5351"],
  "item_hint": "뉴욕증시 12/9"}]   # item_hint는 선택: 제목에 이 문구가 든 항목에 바로 붙임
```

- `url`은 실제로 열리는 주소만 넣습니다. 확인하지 않은 추측 링크는 넣지 않습니다(빌더가 http(s)가 아니면 버립니다).
- 빌더는 `part`·`category`가 같은 항목 중에서 `keywords`가 제목에 있거나 본문에 2가지 이상 있는 항목에만 붙입니다. 근거가 약하면 붙이지 않습니다.
- 한 항목에 최대 5건. 카드에는 3건까지 보이고 나머지는 상세 모달에서 보입니다.
- `downloads/`에서 읽은 목록은 `data/sources/`에도 저장되어 다음 빌드에서도 쓰입니다.

## 디자인

- 색은 역할 단위 토큰(`:root`의 `--accent`·`--ink`·`--muted`·`--line`·`--bg`)으로만 쓰고, 레드 강조색은 브랜드 마크·선택일·핵심 표시·주요 버튼에만 씁니다.
- 바탕은 `#f9fafb`, 카드는 흰 면 + `--shadow-1`, 모서리는 16px 하나를 기준으로 파생(작은 컨트롤 12px, 팝오버 20px, 모달 24px)합니다.
- 타이포는 Pretendard Variable, 숫자는 `font-variant-numeric: tabular-nums`로 고정폭.
- 발행일 달력은 원형 셀 · 발행일 점 · 선택일 채움 · 오늘 테두리를 유지합니다(달력 기능은 `app.js`, 모양은 `styles.css`).
- 파비콘을 바꿀 때는 `favicon.svg`와 `scripts/make_favicons.py`의 도형을 함께 고치고 `python3 scripts/make_favicons.py`로 PNG/ICO를 다시 만듭니다.
- 참고: [Ilbie/Toss-Design-Skill](https://github.com/Ilbie/Toss-Design-Skill) `references/visual-style.md`(색·타이포·여백·라운드·컴포넌트·모션 기준). 상표·로고 등 토스 전용 자산은 쓰지 않습니다.

## 로컬에서 보기

```bash
python3 -m http.server 8811      # 이 폴더에서
# 브라우저에서 http://127.0.0.1:8811/index.html
```

`index.html`을 파일로 직접 열면 `fetch`가 막히므로 위처럼 간이 서버로 엽니다.

## 검증

```bash
python3 -m unittest tests/test_periods.py -v             # 기간 자동 생성 단위 테스트(2027년 픽스처 포함)
python3 -m http.server 8811 &
python3 tests/verify.py http://127.0.0.1:8811          # 브리핑 화면 66개
python3 tests/verify_indices.py http://127.0.0.1:8811  # 지수·금리 탭 75개
```

탭 전환 · 발행일 달력(월 이동·발행일 클릭·비발행일 비활성) · 검색 · 모달 · 원문 탭 · 지표 표 · 모바일 렌더 · 콘솔 에러 0건을 확인하고 `tests/shots/`에 스크린샷을 남깁니다.

## 지수·금리 탭

```bash
python3 scripts/fetch_market_data.py          # 수집 → data/market_indices.json
python3 scripts/fetch_market_data.py --check  # 저장 없이 수치만 확인
```

- **지수 8종**: 코스피(`^KS11`) · 코스닥(`^KQ11`) · S&P 500(`^GSPC`) · 나스닥(`^IXIC`) · 다우존스(`^DJI`) · VIX(`^VIX`) · 원/달러(`KRW=X`) · 미국채 10년물(`^TNX`). Yahoo Finance chart API(키 없음)에서 일봉을 받아 **최근 7년치(2019.12~)**를 주간·월간·분기간·연간으로 묶어 두고, 일간은 최근 2년을 보관합니다. 화면은 일간(최근 3개월)·주간(최근 2년)·월간(최근 5년)·분기간(최근 7년)·연간(최근 7년)으로 잘라 보여 줍니다.
- **기초 금리**: 한국은행 기준금리 변동 이력(1999~, 7년 구간은 2020.01~) · 미국 연준 목표범위(Fed OMO 표) · COFIX 신규취급액/잔액/신잔액 + 단기 COFIX(은행연합회 공시, 90개월) · 국고채 3년·10년 종가(금융투자협회 채권정보센터). 금리 추이 비교는 1년·3년·5년·7년.
- 국고채는 일별 OpenAPI 가 없어 최신 종가만 넣습니다(`scripts/fetch_market_data.py`의 `KOREA_BOND_LAST`, 값과 날짜를 함께 갱신).
- 지수 카드의 값·전일 대비는 Yahoo quote 와 같은 기준(현재가·등락률)이고, 장중이면 `장중` 표시가 붙습니다.
- `scripts/update_and_push.sh` 가 하루 한 번 자동으로 수집합니다(실패해도 리포트 갱신은 계속).

## 데이터 출처

K-EXAONE 2.5 아침 브리핑 원문(금융위원회·금융감독원·한국은행 보도자료와 주요 금융 보도 요약). 신문사 지면 PDF는 저작권 문제로 쓰지 않습니다.
지수·금리는 Yahoo Finance · 한국은행 · 미국 연방준비제도 · 전국은행연합회 · 금융투자협회 공개 자료를 그대로 옮긴 참고용 수치입니다.
