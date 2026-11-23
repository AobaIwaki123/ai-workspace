---
name: monologue-reply-craft
description: Generates and refines replies to complex, multi-vector SNS monologues and stream-of-consciousness posts (e.g. from idols, creators, colleagues) by decomposing conflicting vectors, applying abstract ACK (受領通知), and anchoring to final landing points without overstepping boundaries. Also guides event report/impression post crafting under cognitive deadlocks.
---

# Monologue Reply & Event Post Craft

SNSの長文独白、発話ベースの未整理な投稿、葛藤や相反する感情（排他的論点）が同居したメッセージに対し、認知的デッドロックを回避しながら誠実で境界線を守った返信文言を生成・推敲するスキルです。また、イベント参加後の感想・現場レポポストにおいて、低クオリティ企画や遅延トラブルに伴う多重制約（思考停止拒絶×義理×他者配慮）を解体し、ノイズを削ぎ落とした文面を設計するプロトコルも提供します。

---

## 1. コア原則（2ステップ・プロトコル）

1. **ステップ1：文脈の受領通知（抽象ACK）**
   - 個別の対立論点（どちらが正しいか、どうすべきか）の判定レースには参加しない。
   - 「いろんなことを考えながらも」「色々思うこともある中で」などの抽象度の高いフレーズを用い、複雑な背景を丸ごと認識・受領したシグナルを提示する。
2. **ステップ2：着地点（最後の行動・結論）への同期**
   - 発信者が文章の末尾で自力で選んだ「現実への着地点（直近の予定、行動事実）」にのみ接続する。
   - 相手の私生活に介入せず、自分側の一次情報（「楽しみに観に行く」「応援している」等の行動と感情）で完結させる。

---

## 2. ワークフロー

### ステップ 1: 元投稿の性質判定
元コメントの着地点と感情ベクトルを分析し、最適な型を選択します。
詳細な類型とフォーマットは [formats.md](./references/formats.md) を参照：
- **類型1：葛藤・前向き着地型**: 葛藤を抱えつつ最後に自力で前を向いている（最も標準的）
- **類型2：純粋疲労・弱音吐露型**: 前向きな結びがなく疲弊を受け止める
- **類型3：節目・達成報告型**: 周年・新体制・イベント終了などの祝意と共有
- **類型4：問いかけ・不安混じり型**: 承認の揺らぎに対する安心感の提供

### ステップ 2: 時系列と語彙のファクトチェック
- **時系列の同期**: 深夜投稿（就寝前）の「明日」は、朝読む側にとっては「今日（本日）」である。投稿時刻と現在の時間差を正確に反映する。
- **本人の動詞の尊重**: 本人が使った動詞（例：「レッスンした」）を「準備した」などの事務的な抽象語へ勝手に言い換えない。

### ステップ 3: 2ステップ文面のドラフト生成
選択したフォーマットに基づき、ノイズを削ぎ落としたシンプルな文面を作成します。

### ステップ 4: アンチパターンのセルフチェック
過去のユーザーレビューから蓄積されたNGパターンを検証します。
詳細は [review-log.md](./references/review-log.md) を参照：
- **生活介入の排除**: 「よく休んでね」「寝てね」などの相手の身体・行動への指示が入っていないか。
- **過剰な境界線アピールの排除**: 「客席から」「画面越しから」といった自明な立場を自意識過剰に明記していないか。
- **トーンの統一**: 「おはよう！」や「〜だね」と「お疲れ様でした」などの敬語がチグハグに混ざっていないか。

### ステップ 5: 静的リント実行
作成した文面をスクリプトでチェックします。

```bash
./.agents/skills/monologue-reply-craft/scripts/check-reply.sh "<作成した文面>"
```

---

## 3. リファレンス

- [formats.md](./references/formats.md) - 元投稿の性質別 抽象返信フォーマットカタログ
- [review-log.md](./references/review-log.md) - ユーザーレビュー結果と蓄積アンチパターン集
- [Note 34: 多重論点・独白発言における認知的デッドロックの解体と受領通知プロトコル](file:///Users/aobaiwaki/ai-workspace/private/space/interpersonal-communication/note/34_multi_vector_monologue_ack_format_and_boundary_review.md)
- [Note 35: イベント感想ポストにおける3重デッドロックの解体、評価の分離、およびノイズ除去プロトコル](file:///Users/aobaiwaki/ai-workspace/private/space/interpersonal-communication/note/35_event_report_deadlock_noise_pruning_and_boundary_protocol.md)
- [Note 36: 現代語「死ぬ」の認知意味論的解体、3段構成による絶対肯定、および要素保存型文字数最適化プロトコル](file:///Users/aobaiwaki/ai-workspace/private/space/interpersonal-communication/note/36_slang_shinu_semantics_three_tier_affirmation_and_character_pruning.md)
