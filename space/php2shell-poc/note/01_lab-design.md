# PHP2Shell 隔離ラボ設計

## 目的

PHP2Shell（CVE-2026-109618 / CVE-2026-109619）について、RCEペイロードを用いず、脆弱版と修正版の実行条件・観測可能な差分・証跡収集方法を確認する。

## 対象バージョン

本ラボは同じ8.2系の以下を比較対象とする。

| 役割 | PHPイメージ | 意味 |
| --- | --- | --- |
| 脆弱版 | `php:8.2.34-apache` | 修正版より前の8.2系 |
| 修正版 | `php:8.2.35-apache` | PHP公式が修正を含むと案内した版 |

IPAは、8.2系では8.2.35より前、8.3系では8.3.36より前、8.4系では8.4.27より前、8.5系では8.5.12より前を影響範囲としている。PHP 8.1以前はPHPプロジェクトのサポート終了版であるため、利用する場合はディストリビューションやベンダーのバックポート有無を別途確認する。

## 隔離方針

- HTTP公開先は `127.0.0.1` のみ。
- ComposeネットワークはIPv6を無効化した専用bridgeにし、アプリケーション自体に外部通信処理を持たせない。Docker Desktopでは `internal: true` を付けると今回のCompose環境でHostPortが反映されなかったため、完全なegress遮断が必要な検証では別途VMまたはホスト側ファイアウォールを使う。
- アプリケーションは読み取り専用のbind mountにする。
- コンテナにはホストのDockerソケットや個人データをマウントしない。
- `no-new-privileges`、危険度の高いcapabilityの削除、メモリ上限、PID上限を設定する。
- 証跡は `lab/artifacts/` に保存し、Gitには登録しない。

## 検証範囲

`index.php`でPHPバージョン、SAPI、PID、関連INI値を確認し、`upload.php`で通常のmultipartリクエストの処理結果を確認する。PoCの判定材料は、脆弱版と修正版での応答、ワーカーPID、プロセス終了・再起動、PHP/Apacheログの差分とする。

この検証だけでRCEの成立を断定しない。RCEを実証する場合は、別途承認済みの使い捨て環境と、検証用ペイロードの安全性・封じ込め条件を先に定義する。

## 初回基準検証

2026年10月24日にDocker Desktop上で初回起動を確認した。

- Docker Server: 29.9.2
- Docker Compose: v5.6.1
- ベースOS: Debian GNU/Linux 13.7 (trixie)
- PHP 8.2.34イメージ: `php@sha256:1650dcb528360aad05d6ed2f83cb403a2a39c31bd14552efd9a747b2207dea86`
- PHP 8.2.35イメージ: `php@sha256:fa8966fbaaa06981e549e7a33eb8a68f4cf677d6a82e1d6350adc5d85fe8f740`
- 公開ポート: 脆弱版 `127.0.0.1:18082`、修正版 `127.0.0.1:18083`
- 両方のSAPI: `apache2handler`
- 両方の `session.upload_progress.enabled`: `1`
- 両方の `memory_limit`: `128M`
- 初回の基準GETでは、両方から同じPID `17` が返った。複数回のPID再利用は `scripts/observe-worker-reuse.sh` で追加観測する。

初回の通常リクエストとmultipart uploadは両方とも成功した。これはラボの起動と観測経路の確認であり、RCE成立や実環境の安全性を証明する結果ではない。

5回の連続GETでは、脆弱版・修正版の両方でPID列 `19, 20, 21, 17, 18` を観測した。Apache preforkの複数ワーカーがリクエストを処理していることを確認できた。観測ファイルは `lab/artifacts/20261023T220806Z-worker-reuse/` に保存されている。

公式アドバイザリは、mod_phpではリクエスト開始時のOOM後にもshutdown処理が走り得ること、stale global state側では同じワーカーが複数リクエストを処理することを成立条件として説明している。本ラボの初期観測ではApache mod_phpと複数のprefork PID再利用を確認したが、OOMを発生させる攻撃入力やRCEペイロードはまだ実行していない。

## 参照

- [IPA: PHPの脆弱性対策について](https://www.ipa.go.jp/security/security-alert/2026/alert20261022.html)
- [PHP公式: Security advisory](https://www.php.net/?p=6419)
- [GHSA-w8hw-w9fx-j79w: RCE via OOM corruption](https://github.com/php/php-src/security/advisories/GHSA-w8hw-w9fx-j79w)
- [GHSA-6wmf-4rv5-p3rp: RCE via stale global state](https://github.com/php/php-src/security/advisories/GHSA-6wmf-4rv5-p3rp)
