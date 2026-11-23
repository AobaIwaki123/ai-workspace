#!/usr/bin/env bash
set -euo pipefail

# check-reply.sh: 返信文言のアンチパターン静的チェックツール

if [ $# -eq 0 ]; then
  echo "Usage: $0 \"<返信文言>\""
  exit 1
fi

TEXT="$1"
HAS_ERROR=0

echo "=== 返信文言チェック開始 ==="
echo "対象テキスト: \"${TEXT}\""
echo ""

# 1. 生活・身体管理への介入チェック
if echo "${TEXT}" | grep -qE "休んで|寝て|無理しないで"; then
  echo "❌ [ERROR] 相手の生活・身体管理への介入が含まれています（「休んで」「寝て」「無理しないで」等）。"
  echo "   -> 相手の行動を指示せず、自分の行動や対等な挨拶で閉じるように修正してください。"
  HAS_ERROR=1
fi

# 2. 過剰な境界線アピールチェック
if echo "${TEXT}" | grep -qE "客席から|画面越しから"; then
  echo "❌ [ERROR] 過剰な境界線アピールが含まれています（「客席から」「画面越しから」等）。"
  echo "   -> 自明の事実を強調せず、単に「楽しみに観に行くね！」等に修正してください。"
  HAS_ERROR=1
fi

# 3. 敬語とタメ口の不自然な混在チェック
if echo "${TEXT}" | grep -qE "お疲れ様でした" && echo "${TEXT}" | grep -qE "ね！|だよ|！"; then
  echo "⚠️ [WARN] 「お疲れ様でした」とカジュアルな語尾（ね！、だよ）が混在している可能性があります。"
  echo "   -> トーンを揃えるため、「お疲れ様！」への統一を検討してください。"
fi

# 4. 事務的すぎる言葉の混入チェック
if echo "${TEXT}" | grep -qE "準備してくれた|対応してくれた"; then
  echo "⚠️ [WARN] 事務的な要約表現（「準備」「対応」等）が含まれている可能性があります。"
  echo "   -> 本人が使った動詞（「レッスンしてくれた」等）に近づけることを検討してください。"
fi

echo ""
if [ "${HAS_ERROR}" -eq 1 ]; then
  echo "🚨 チェック結果: 修正が必要なアンチパターンが検出されました。"
  exit 1
else
  echo "✅ チェック結果: 重大なアンチパターンは検出されませんでした。"
  exit 0
fi
