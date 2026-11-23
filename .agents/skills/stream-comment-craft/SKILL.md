---
name: stream-comment-craft
description: Crafts and reviews live stream comments for idols and streamers, eliminating cringe anti-patterns (judgmental evaluators, vague excuses, whining, male-nerd slang) and generating smart, female-friendly comebacks based on women's lifestyle and idol media standards (ananweb, MERY, ViVi). Use this skill when asked to write or polish live stream comments, handle streamer sales pitches, or craft high-affinity responses in idol live interactions.
---

# Stream Comment Craft

女性アイドルやライバーの配信（SHOWROOM、TikTok LIVE、インスタライブ等）において、上から目線の審査員構図や男オタクスラング（草、ストロングスタイル、営業たすかる等）を排除し、女性誌・推し活トレンドメディア（ananweb、MERY、ViVi等）に準拠した「女子ウケのいいセンスあるコメント・切り返し」を作成・レビューするスキルです。

---

## 1. コア原則（女子ウケ3大ルール）

1. **男オタクスラング（草・ストロングスタイル・営業連呼）の完全排除**:
   - ネット掲示板発祥のスラングやチー牛感を一掃し、クリーンで親しみやすい言葉遣い（「笑」「！」）に徹する。
2. **「営業」を「アピール・愛嬌」に昇華する**:
   - 「フォローして！」「ライブ来て！」というグイグイ来る圧に対し、ビジネス的なツッコミではなく「アピール強くて可愛い笑」「推しの圧なら大歓迎すぎる」と愛嬌・プロ意識として肯定する。
3. **沼落ち共感とスマートな境界線**:
   - 「生で見たら絶対沼るやつだ…！」「こんなのフォローするしかないじゃん笑」など、相手の魅力・ビジュアルを最大化しながら、無理な約束（思わせぶりな嘘）を避けて境界線を保つ。

---

## 2. ワークフロー

### ステップ 1: シチュエーションと意図の確認
- アイドル・配信者からの投げかけ内容（例：「フォローして」「ライブ来てよ」「チケット買って」）
- ユーザーのスタンス（現場に行く気があるか、配信のみで見守りたいか、単にテンポよく流したいか）

### ステップ 2: 女子ウケフレーズの選定・生成
詳細なフレーズカタログは [comebacks.md](file:///Users/aobaiwaki/ai-workspace/.agents/skills/stream-comment-craft/references/comebacks.md) を参照：
- **沼落ち共感型**: 「こんなのフォローするしかないじゃん…！笑」「もうすでに沼落ちしかけてる笑」
- **ビジュ・熱量称賛型**: 「生で見たら絶対沼るやつだ…！」「画面越しでこんなに可愛いのに現場行ったら溶けそう笑」
- **愛されツッコミ型**: 「アピール強くて可愛い笑」「推しの圧なら大歓迎すぎる笑」

アンチパターンの詳細は [anti-patterns.md](file:///Users/aobaiwaki/ai-workspace/.agents/skills/stream-comment-craft/references/anti-patterns.md) を参照。

### ステップ 3: 静的リント検証
作成したコメント案をスクリプトでチェックします。

```bash
./.agents/skills/stream-comment-craft/scripts/check-comment.sh "<作成したコメント>"
```

---

## 3. リファレンス

- [anti-patterns.md](file:///Users/aobaiwaki/ai-workspace/.agents/skills/stream-comment-craft/references/anti-patterns.md) - キモいオタク構文および男オタクスラングの類型
- [comebacks.md](file:///Users/aobaiwaki/ai-workspace/.agents/skills/stream-comment-craft/references/comebacks.md) - 女子ウケ推し活メディア基準のフレーズ集
