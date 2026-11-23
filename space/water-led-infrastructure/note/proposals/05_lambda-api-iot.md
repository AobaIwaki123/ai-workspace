# 提案05: Lambda + API Gateway + IoT Core

> **一言でいうと**
>
> Web APIをLambda、機器接続をIoT Core、永続データをDynamoDBなどに分割し、常駐サーバーを減らす案です。

## 1. 構成図

```mermaid
flowchart LR
  subgraph users["利用者"]
    web["Web Client (Browser)"]
    oidc["OIDCプロバイダー"]
  end

  subgraph aws["AWS"]
    subgraph hosting["静的Web配信"]
      cdn["CloudFront"]
      assets[("S3: Static Web Assets")]
    end
    api["API Gateway"]
    lambda["Lambda Control API"]
    db[("DynamoDB or RDB")]
    iot["AWS IoT Core"]
  end

  subgraph venue["会場"]
    gateway["BLE Router / Venue Gateway"]
    local["Local Scheduler"]
    mesh["Bluetooth SIG Mesh"]
    leds["LED Nodes"]
  end

  web -->|"HTML / CSS / JavaScript"| cdn
  cdn -->|"static files"| assets
  web -->|"API HTTPS"| api
  web -->|"login"| oidc
  api -->|"invoke"| lambda
  lambda -->|"read and write"| db
  lambda <-->|"publish and receive"| iot
  iot <-->|"device connection"| gateway
  gateway -->|"execute locally"| local
  local -->|"Bluetooth SIG Mesh"| mesh
  mesh <-->|"wireless"| leds
```

## 2. この図の読み方

1. Web Clientはブラウザで動き、HTML、CSS、JavaScriptなどの静的ファイルをCloudFront経由でS3から取得します。
2. Web ClientからのAPI要求はAPI GatewayからLambdaへ渡ります。Lambdaは静的ファイルを配信する役割を持ちません。
3. Lambdaは演出登録、操作受付、状態更新を処理します。
4. LambdaはIoT Coreへ機器向けの指示を送ります。
5. Venue GatewayはIoT Coreから受け取った指示を現地で実行します。
6. 常駐サーバーを置かない代わりに、状態と実行履歴を外部サービスで管理します。

ここでの静的Web配信は、EC2やECSのような常駐インスタンスではありません。S3がファイルを保存し、CloudFrontが利用者へ配信するマネージド構成です。Lambdaとは別の経路として図に表しています。

## 3. 自分たちが設計するもの

- Lambdaの関数分割と状態遷移
- API Gatewayの認証、レート制限、公開範囲
- IoT Coreの証明書、ポリシー、Topic
- DynamoDBまたはRDBのデータモデル
- LambdaとIoT Core間の再送・重複・失敗処理
- Venue Gatewayのローカル実行と再接続

## 4. 向いている要求

- APIアクセスが断続的で、常時稼働のWebサーバーを減らしたい
- AWSのマネージドサービスを組み合わせて運用負担を減らしたい
- 会場数やゲートウェイ数が増えても、アプリをイベント駆動にしたい
- Control Serverを小さな責務へ分割したい

## 5. 弱くなる要求

- 長時間接続や常駐プロセスをControl Server自身で保持したい
- 一つのアプリケーションとしてデバッグしたい
- 演出処理の状態をプロセス内メモリで持ちたい
- AWSサービスの組み合わせを増やしたくない

## 6. 今回の論点

この案は、LambdaをECSの代替として単純に置き換える案ではありません。API、状態保存、機器通信を分割するため、運用対象のサーバーは減りますが、サービス間の状態遷移と障害処理は増えます。

## 7. 参考資料

- [AWS Lambda](https://docs.aws.amazon.com/lambda/latest/dg/welcome.html)
- [Amazon API Gateway](https://docs.aws.amazon.com/apigateway/latest/developerguide/welcome.html)
- [How AWS IoT works](https://docs.aws.amazon.com/iot/latest/developerguide/aws-iot-how-it-works.html)
- [Amazon DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html)
