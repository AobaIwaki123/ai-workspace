# 水上LED演出システム BalloonMesh Firmware 規約 (AGENTS.md)

このワークスペースは、**水上LED演出システム BalloonMesh Firmware** に関する調査・設計・検証・自動化を推進するための協業領域です。

---

## ディレクトリ構成と役割

```
space/water-led-balloonmesh-firmware/
├── AGENTS.md             # 本規約ファイル（スコープ・開発ルール）
├── discussion.md         # 議論の方向性、要件定義、進捗管理、アクションアイテム
├── note/                 # 調査・検証・技術メモ（01_xxx.md 形式で蓄積）
├── adr/                  # 確定した方針・アーキテクチャ選定 (0001-xxx.md)
└── scripts/              # 本テーマ専用のスクリプト・ツール・自動化コード
```

---

## 運用ルール

1. **進捗・議論の記録 (`discussion.md`)**
   - 議論の前提、目的、課題、ネクストアクションを常に最新に保ちます。
2. **知見の蓄積 (`note/`)**
   - 調査した仕様や技術検証の結果は `note/` に連番付きマークダウンで記録します。
3. **意思決定の記録 (`adr/`)**
   - 設計方針やアーキテクチャの選定理由は `adr/` に記録します。
4. **再現性の確保 (`scripts/`)**
   - 検証用スクリプトや実行手順は `scripts/` 配下にコード化して残します。

---

## スコープ

このWorkspaceでは、[actbit/BalloonMesh](https://github.com/actbit/BalloonMesh) のESP32-C3 Firmware、GPS基準局、Mesh Gateway、Protocol A/Bの実装確認と検証を扱います。AWS、ASP.NET Core、Web UIの詳細は、必要な通信境界だけを確認し、主題はFirmware側に置きます。

回答や資料では、次の順序で事実を区別します。

1. 会話で確定した引継ぎ仕様
2. BalloonMeshの現在のソースコード
3. `docs/decisions.md` の暫定実装値
4. まだ実機で確認していない推測・提案

ソースコードにある暫定値を、確定仕様として扱わないこと。Firmwareを変更する場合は、既存のLED時刻、キュー、測位サイクル、Mesh転送の振る舞いを意図せず変更しないようにします。
