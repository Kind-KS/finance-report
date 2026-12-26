#!/usr/bin/env bash
# 매일 아침 브리핑 뒤에 실행: 원문을 데이터로 바꾸고 커밋·푸시한다(Vercel 자동 재배포).
#
#   scripts/update_and_push.sh                                   # 자동 탐색한 원문 전체 재빌드
#   scripts/update_and_push.sh --md ../downloads/exaone_briefing_20261212.md --date 2026-12-12
#   scripts/update_and_push.sh --only 2026-12-12                 # 특정 날짜만
#
# build_report.py 가 일간 리포트를 만든 뒤 data/reports/*.json 의 날짜 전체를 기준으로
# 주간·월간·분기(data/periods/*.json, data/raw/periods/*.md)와 data/index.json 을
# 매번 다시 계산한다. 새 날짜가 생기면 새 주·달·분기 기간도 자동으로 추가된다.
set -euo pipefail
cd "$(dirname "$0")/.."

# 지수·금리 탭 데이터(하루 1회)를 먼저 갱신해 기간 리포트 지표에도 반영한다.
# 실패해도 리포트 갱신은 계속 진행한다.
if python3 scripts/fetch_market_data.py; then
  echo "시장 지수·금리 데이터 갱신 완료"
else
  echo "경고: 시장 지수·금리 수집 실패 — 이전 값을 그대로 둡니다." >&2
fi

python3 scripts/build_report.py "$@"

if [[ -z "$(git status --porcelain)" ]]; then
  echo "변경 없음 — 커밋하지 않습니다."
  exit 0
fi

git add data
git commit -m "리포트 데이터 갱신 $(date '+%Y-%m-%d %H:%M')"
git push origin main
echo "푸시 완료 — Vercel 이 자동 재배포합니다."
