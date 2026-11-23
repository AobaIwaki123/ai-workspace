# Codex 起動時に 1Password CLI が呼び出される経路と一時停止方法

本ノートは、Codex 起動時に 1Password CLI へのアクセスが発生した事象について、確認できた設定、呼び出し経路、一時停止方法、復旧手順を記録する。

## 1. 背景と現象の観察

Codex を起動すると、当面利用する予定のない 1Password CLI にアクセスしようとする挙動が発生した。

確認した範囲では、Codex の設定に 1Password 専用 MCP サーバーや、シェル起動時に直接 `op` を実行する設定は存在しなかった。一方で、Codex の AWS MCP サーバーと、AWS CLI の認証設定に次の連携が存在した。

- `~/.codex/config.toml`
  - `[mcp_servers.aws-mcp]` が有効になっていた。
  - 起動コマンドは `uvx mcp-proxy-for-aws@latest ...` だった。
- `~/.aws/config`
  - `[default]` プロファイルに `credential_process` が設定されていた。
  - 実行先は `~/.aws/op-credential-process.sh` だった。

## 2. 構造分析 / メカニズム

AWS CLI / AWS SDK の `credential_process` は、AWS 認証情報を外部コマンドから取得するための設定である。AWS 側の仕様では、設定されたコマンドを実行し、その標準出力から認証情報 JSON を読む。

したがって、今回の構成では次の経路が成立する。

1. Codex が起動時に `aws-mcp` を初期化する。
2. AWS MCP が AWS 側へ接続するために AWS 認証情報を解決する。
3. AWS の `default` プロファイルにある `credential_process` が呼び出される。
4. `~/.aws/op-credential-process.sh` が 1Password CLI を呼び出す。

これは、Codex が直接 1Password を連携しているというより、起動時に AWS MCP を有効化した結果、AWS の外部認証プロセス経由で 1Password CLI に到達する構成である。実行中プロセスの監視は macOS の権限制限で確認できなかったため、上記は設定から確認できた呼び出し経路に基づく分析として扱う。

## 3. 実施した一時停止

`~/.codex/config.toml` の `[mcp_servers.aws-mcp]` に次を追加した。

```toml
[mcp_servers.aws-mcp]
enabled = false
```

`command` と `args` は削除せず残している。これにより、AWS MCP の設定を保持したまま、Codex 起動時の AWS MCP 初期化を一時停止できる。

Codex の設定リファレンスには、`mcp_servers.<id>.enabled` で MCP サーバーを無効化できると記載されている。

## 4. 運用ルールと復旧手順

### 4.1 反映

設定変更後は、Codex を完全に終了してから再起動する。すでに起動済みの Codex プロセスには、設定変更前に初期化された MCP が残っている可能性がある。

### 4.2 AWS MCP を再び使うとき

`~/.codex/config.toml` の設定を次のいずれかに戻す。

```toml
enabled = true
```

または `enabled` 行を削除して、既定の有効状態に戻す。そのうえで Codex を再起動する。

### 4.3 注意点

この変更が止めるのは、Codex 起動時の `aws-mcp` 経由の認証プロセスである。別のツールや手動の AWS CLI 実行が `default` プロファイルを使えば、`credential_process` から 1Password CLI が呼び出される可能性は残る。

## 5. 検証結果

- `~/.codex/config.toml` の `aws-mcp` に `enabled = false` を追加した。
- `codex --version` は `codex-cli 0.164.0` として正常に読み込めた。
- Codex の設定ファイル、ユーザーのシェル起動ファイルには、1Password 専用 MCP や直接の `op` 呼び出しは確認できなかった。
- 実行中プロセスの有無は macOS の `ps` 実行権限制限により未確認である。

---

## 参考文献 (Authoritative References)

- [OpenAI: Configuration Reference](https://learn.chatgpt.com/docs/config-file/config-reference) - Codex の `config.toml` と `mcp_servers.<id>.enabled` の仕様
- [OpenAI: Advanced Configuration](https://learn.chatgpt.com/docs/config-file/config-advanced) - Codex のユーザー設定、MCP サーバー、設定読み込みの仕様
- [AWS CLI: Configuration Variables](https://docs.aws.amazon.com/cli/latest/topic/config-vars.html) - `credential_process` が外部コマンドを実行して認証情報を取得する仕様
- [AWS CLI: Sourcing credentials with an external process](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sourcing-external.html) - 外部プロセス認証の設定と出力形式
- [1Password Developer: Load secrets into scripts](https://developer.1password.com/docs/cli/secrets-scripts) - 1Password CLI の `op run`、`op read`、`op inject` などによるスクリプト連携
