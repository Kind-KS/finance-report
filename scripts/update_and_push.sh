#!/usr/bin/env bash
# 매일 아침 브리핑 뒤에 실행: 원문을 데이터로 바꾸고 커밋·푸시한다(Vercel 자동 재배포).
#
#   scripts/update_and_push.sh                                   # 자동 탐색한 원문 전체 재빌드
#   scripts/update_and_push.sh --md ../downloads/exaone_briefing_20261212.md --date 2026-12-12
#   scripts/update_and_push.sh --only 2026-12-12                 # 특정 날짜만
set -euo pipefail
cd "$(dirname "$0")/.."

python3 scripts/build_report.py "$@"

# 지수·금리 탭 데이터(하루 1회). 실패해도 리포트 갱신은 계속 진행한다.
if python3 scripts/fetch_market_data.py; then
  echo "시장 지수·금리 데이터 갱신 완료"
else
  echo "경고: 시장 지수·금리 수집 실패 — 이전 값을 그대로 둡니다." >&2
fi

if [[ -z "$(git status --porcelain)" ]]; then
  echo "변경 없음 — 커밋하지 않습니다."
  exit 0
fi

git add data
git commit -m "리포트 데이터 갱신 $(date '+%Y-%m-%d %H:%M')"
git push origin main
echo "푸시 완료 — Vercel 이 자동 재배포합니다."
