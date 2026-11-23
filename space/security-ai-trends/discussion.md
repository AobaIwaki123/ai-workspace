# AI・サイバーセキュリティ・情報漏洩動向調査 ディスカッション & 進捗管理 (discussion.md)

このドキュメントでは、AI・サイバーセキュリティ・情報漏洩動向調査に関する目的、ロードマップ、議論の経緯、進捗を記録・管理します。

---

## 目的・ゴール

- 2025年〜2026年における最新のAI技術革新（AIエージェント、推論モデル、MCP規格等）の動向把握
- IPA情報セキュリティ10大脅威をはじめとするサイバー攻撃トレンドおよびAI特有のセキュリティ脅威の分析
- パーク24（タイムズカー）等に代表される国内・海外の大規模不正アクセス・個人情報漏洩（特に免許証等の本人確認情報）の事例把握とリスク対策の整理

---

## 調査成果物 (Notes)

- [01_recent_trends_ai_security_leaks.md](file:///Users/aobaiwaki/ai-workspace/space/security-ai-trends/note/01_recent_trends_ai_security_leaks.md): 最近のAI・サイバーセキュリティ・情報漏洩動向まとめ (2025-2026)
- [02_cve_2026_111497_brotli_decoder_vulnerability.md](file:///Users/aobaiwaki/ai-workspace/space/security-ai-trends/note/02_cve_2026_111497_brotli_decoder_vulnerability.md): Brotli デコーダの境界外書き込み脆弱性（CVE-2026-111497）の構造と影響分析

---

## ロードマップ / タスク

| Step | 項目 | 内容 | 状況 |
| :--- | :--- | :--- | :--- |
| **Step 1** | **一次調査・全体整理** | 最新AI動向、IPA 10大脅威、重大情報漏洩事例の調査・ノート作成 | 完了 |
| **Step 2** | **脅威分析・深掘り** | AIエージェントセキュリティ（MCP脆弱性・プロンプトインジェクション）の詳細検証 | 計画中 |
| **Step 3** | **防衛スクリプト・自動化** | 情報漏洩・脆弱性監視ツールの検討 | 計画中 |

---

## 決定事項 (ADR一覧)

- なし（随時追加）

---

## 直近のネクストアクション

- [x] 2025年〜2026年の主要動向を `note/01_recent_trends_ai_security_leaks.md` に集約
- [ ] 継続的なセキュリティ・インシデント速報のウォッチ体制の整備
