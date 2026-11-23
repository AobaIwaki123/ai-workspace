# 01. スコープ・前提・用語

> 更新日: 2026-11-05

> **このノートの結論**
>
> 初期レビューで固定するのは、クラウド側の制御と会場側のBluetooth SIG Mesh実行を分離することです。AWSサービス、機器型番、命令形式はまだ固定しません。

## 1. 今回決めること

この検討の対象は、次の粒度です。

> 管理画面や観客画面から受けた指示を、現地のBluetooth SIG Mesh側へ届けられるサーバー基盤

今回の資料では、次の順で整理します。

1. どこに責務の境界を置くか
2. どの通信経路が必要か
3. どのインフラ候補を比較するか

## 2. 固定する前提

### 2.1 体験上の前提

- 水上のLED機器は約20台です。
- Bluetooth SIG Meshを使って個別制御する予定です。正式採用は機器・SDK確認後に確定します。
- 管理画面からタイムライン、発光タイミング、色などを変更します。
- 観客画面からの操作も想定します。
- 実演中の動的変更が必要です。

### 2.2 インフラ上の前提

- 現地に、クラウドとBluetooth SIG Meshを橋渡しする機器を置きます。
- クラウド側は利用者の操作、演出状態、現地への配送を担当します。
- 現地側はBluetooth SIG Mesh通信と、必要に応じたローカル演出実行を担当します。
- Web ClientはLED機器へ直接接続せず、クラウド側の制御層を経由します。
- クラウドとゲートウェイ間のpayloadと、SIG Meshのモデルメッセージは別層として扱います。具体的な変換方法は未定です。
- 現地ゲートウェイへの通信方式は、IoT Core、HTTPS、WebSocketなどから比較します。

## 3. 今回は固定しないこと

以下は、インフラの全体像をレビューした後に決めます。

- LED機器、ゲートウェイ、GPSの具体的な型番
- Bluetooth SIG Meshのネットワーク設計
- SIG Meshで使うモデル、メッセージフィールド、バージョン、再送識別子
- BLE RouterとESP32の間で独自バイト列を使う範囲
- 管理者・観客・自動演出の競合ルール
- 接近検知の方式
- 通信断時に演出を継続するか
- 必要な遅延、同期精度、可用性

これらは未決定ですが、初期の論理アーキテクチャを描くために必須ではありません。

## 4. 用語

| 用語 | 意味 | 主な責務 |
|---|---|---|
| Web Client | 管理画面または観客画面 | 操作入力、状態表示 |
| OIDC | 利用者の認証・認可基盤 | 利用者識別 |
| Control Server | クラウド側の制御アプリ | API、権限、演出制御 |
| State Store | 永続的な状態保存先 | 演出、履歴、機器状態 |
| Device Channel | クラウドと現地の論理通信層 | 命令配送、状態報告 |
| Venue Gateway | **図中のBLE Routerと同じ役割名** | 会場内のクラウド接続とSIG Mesh制御 |
| LED Node | 水上に浮かべるLED機器。SIG Mesh Nodeを想定 | 発光、状態報告 |
| GPS Module | GPSを使う場合の補助機器 | 時刻・位置情報。用途は未定 |

`Venue Gateway` は新しい機器を追加する名称ではありません。現在の図の `BLE Router` が、クラウド接続、ローカル実行、Bluetooth SIG Mesh制御まで担当する場合の論理的な呼び名です。

## 5. 初期レビューで確認する4項目

| 確認項目 | 判断を分ける理由 |
|---|---|
| ゲートウェイで任意の常駐プログラムを動かせるか | IoT Core、HTTPS、WebSocketの実装可能性が変わる |
| 通信断中も演出を続けるか | ローカルスケジューラとキャッシュの要否が変わる |
| 1会場から複数会場へ展開するか | 機器ID、証明書、フリート管理の要否が変わる |
| 送信成功だけか、実発光結果まで必要か | ACK、テレメトリ、状態保存の深さが変わる |

## 6. 参考資料

- [QRQueue](https://github.com/kindai-micon/QRQueue) — Webアプリ、SignalR、PostgreSQL、Nginx、systemdの参考。
- [How AWS IoT works](https://docs.aws.amazon.com/iot/latest/developerguide/aws-iot-how-it-works.html) — IoT Coreとデバイス接続の公式資料。
- [Amazon ECSとは](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/Welcome.html) — ECSの位置付けを確認する公式資料。
- [AWS IoT Coreの通信プロトコル](https://docs.aws.amazon.com/iot/latest/developerguide/protocols.html) — Device Channel候補の公式資料。
