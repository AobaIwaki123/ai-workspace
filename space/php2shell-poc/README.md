# PHP2Shell 隔離ラボPoC

PHP2Shell（CVE-2026-109618 / CVE-2026-109619）の影響条件を、PHP 8.2.34と8.2.35のApache構成で比較するための専用ワークスペース。

このラボはlocalhostだけに公開し、RCEペイロードや外部ホストへの検証は行わない。通常リクエスト、通常のmultipart upload、PHP/Apacheログ、ワーカーPIDを証跡化する。

## 実行

```bash
cd /Users/aobaiwaki/ai-workspace/space/php2shell-poc
./scripts/verify-compose.sh
./scripts/lab-up.sh
./scripts/compare-baseline.sh
./scripts/observe-worker-reuse.sh
./scripts/collect-evidence.sh
```

アクセス先は脆弱版が `http://127.0.0.1:18082/`、修正版が `http://127.0.0.1:18083/`。

ログを人間が確認する場合は、別ターミナルで次を実行する。

```bash
docker compose logs -f vulnerable patched
```

終了時は次を実行する。

```bash
./scripts/lab-down.sh
```

証跡は `lab/artifacts/` に保存されるが、Gitには登録しない。
