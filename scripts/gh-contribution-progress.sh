#!/usr/bin/env bash
#
# GitHub contribution progress reporter.
#
# Usage:
#   ./scripts/gh-contribution-progress.sh
#   ./scripts/gh-contribution-progress.sh --from 2026-10-27 --to 2026-11-03 --goal 1000
#
# The report intentionally separates:
#   - contribution calendar: commits, pull requests, issues, reviews, etc.
#   - GitHub commit contributions: commits counted by GitHub's contribution model.
#

set -euo pipefail

DEFAULT_FROM="${GITHUB_PROGRESS_FROM:-2026-10-27}"
DEFAULT_TO="${GITHUB_PROGRESS_TO:-2026-11-03}"
DEFAULT_GOAL="${GITHUB_PROGRESS_GOAL:-1000}"
DEFAULT_TZ_OFFSET="${GITHUB_PROGRESS_TZ_OFFSET:-+09:00}"

FROM_DATE="$DEFAULT_FROM"
TO_DATE="$DEFAULT_TO"
GOAL="$DEFAULT_GOAL"
TZ_OFFSET="$DEFAULT_TZ_OFFSET"
LOGIN=""

usage() {
  cat <<'EOF'
Usage:
  scripts/gh-contribution-progress.sh [options]

Options:
  --from DATE       開始日（YYYY-MM-DD、既定: 2026-10-27）
  --to DATE         終了日（YYYY-MM-DD、既定: 2026-11-03）
  --goal NUMBER     目標件数（既定: 1000）
  --login USER      GitHubユーザー名（既定: gh api user で取得）
  --tz-offset OFFSET
                   日付解釈のUTCオフセット（既定: +09:00）
  -h, --help        ヘルプを表示

Examples:
  scripts/gh-contribution-progress.sh
  scripts/gh-contribution-progress.sh --from 2026-11-01 --to 2026-11-30 --goal 2000
EOF
}

error() {
  echo "Error: $*" >&2
  exit 1
}

require_value() {
  [[ $# -ge 2 && -n "${2:-}" ]] || error "$1 requires a value"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --from)
      require_value "$1" "${2:-}"
      FROM_DATE="$2"
      shift 2
      ;;
    --to)
      require_value "$1" "${2:-}"
      TO_DATE="$2"
      shift 2
      ;;
    --goal)
      require_value "$1" "${2:-}"
      GOAL="$2"
      shift 2
      ;;
    --login)
      require_value "$1" "${2:-}"
      LOGIN="$2"
      shift 2
      ;;
    --tz-offset)
      require_value "$1" "${2:-}"
      TZ_OFFSET="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      error "unknown option: $1"
      ;;
  esac
done

command -v gh >/dev/null 2>&1 || error "gh CLI is required"

[[ "$FROM_DATE" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || error "invalid --from date: $FROM_DATE"
[[ "$TO_DATE" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || error "invalid --to date: $TO_DATE"
[[ "$FROM_DATE" < "$TO_DATE" || "$FROM_DATE" == "$TO_DATE" ]] || error "--from must be earlier than or equal to --to"
[[ "$GOAL" =~ ^[0-9]+$ && "$GOAL" -gt 0 ]] || error "--goal must be a positive integer"
[[ "$TZ_OFFSET" =~ ^[+-][0-9]{2}:[0-9]{2}$ ]] || error "invalid --tz-offset: $TZ_OFFSET"

if [[ -z "$LOGIN" ]]; then
  LOGIN="$(gh api user --jq '.login')"
fi
[[ -n "$LOGIN" ]] || error "GitHub login could not be determined"

FROM_ISO="${FROM_DATE}T00:00:00${TZ_OFFSET}"
TO_ISO="${TO_DATE}T23:59:59${TZ_OFFSET}"

# The GraphQL variables and jq variable are intentionally single-quoted.
# shellcheck disable=SC2016
GRAPHQL_QUERY='query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){contributionsCollection(from:$from,to:$to){totalCommitContributions,contributionCalendar{weeks{contributionDays{date,contributionCount}}}}}}'

# shellcheck disable=SC2016
RAW_RESULT="$(gh api graphql \
  -f query="$GRAPHQL_QUERY" \
  -f login="$LOGIN" \
  -f from="$FROM_ISO" \
  -f to="$TO_ISO" \
  --jq '
    .data.user.contributionsCollection as $c |
    ["TOTAL", ($c.totalCommitContributions | tostring)] | @tsv,
    ($c.contributionCalendar.weeks[].contributionDays[] |
      ["DAY", .date, (.contributionCount | tostring)] | @tsv)
  ' )"

printf '%s\n' "$RAW_RESULT" | sort -t $'\t' -k2,2 | awk \
  -F '\t' \
  -v from="$FROM_DATE" \
  -v to="$TO_DATE" \
  -v goal="$GOAL" \
  -v login="$LOGIN" \
  '
  BEGIN {
    day_count = 0
    contribution_total = 0
    commit_total = 0
  }

  $1 == "TOTAL" {
    commit_total = $2
    next
  }

  $1 == "DAY" && $2 >= from && $2 <= to {
    dates[++day_count] = $2
    counts[$2] = $3
    contribution_total += $3
    next
  }

  END {
    contribution_remaining = goal - contribution_total
    if (contribution_remaining < 0) {
      contribution_remaining = 0
    }

    contribution_rate = (contribution_total / goal) * 100
    commit_rate = (commit_total / goal) * 100

    printf "対象: %s\n", login
    printf "期間: %s 〜 %s\n", from, to
    printf "目標: %d件\n\n", goal

    printf "GitHub総貢献数: %d / %d (%.1f%%)\n", contribution_total, goal, contribution_rate
    printf "残り総貢献数: %d件\n", contribution_remaining
    printf "GitHubコミット貢献数: %d / %d (%.1f%%)\n\n", commit_total, goal, commit_rate

    print "日別の総貢献数"
    for (i = 1; i <= day_count; i++) {
      printf "  %s\t%d\n", dates[i], counts[dates[i]]
    }
  }
  '
