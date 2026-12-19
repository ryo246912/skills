# 自作スキルの管理と配布

正本は `.rulesync/skills/`。dotfiles から移した汎用の自作 skill 29 件を管理する。`pr-verify-dotfiles` などプロジェクト専用 skill は対象リポジトリに残す。

## 編集

1. `.rulesync/skills/<name>/` のソースを変更する。
2. `mise run generate` で `plugins/claude/skills/` と `plugins/codex/skills/` を再生成する。
3. ソースと生成物を一緒に commit する。生成物を直接編集しない。

Rulesync は mise.toml のバージョンに固定する。`claudecode.argument-hint` と `codexcli.policy` はそれぞれの生成先に保持する。生成処理は一時ディレクトリで実行し、ホームへ配置しない。

## ローカル

dotfiles の `apm/apm.yml` からこのリポジトリの2つの plugin を取り込む。Claude 用を claude、Codex 用を codex/cursor に限定し、同じ skill を二重に配置しない。APM lockfile に commit と content hash を固定する。

private リポジトリの read 権限がある GitHub 認証が必要。APM で利用できる GitHub token を環境へ渡す。token を manifest や skill に書かない。

## Claude Web

Customize → Plugins → Add → Add marketplace → Add from a repository から `ryo246912/skills` を登録し、`ryo-skills` を追加する。アカウントの GitHub 連携に、この private リポジトリへのアクセス権が必要。

marketplace は `.claude-plugin/marketplace.json`、Claude plugin は `plugins/claude/.claude-plugin/plugin.json` で定義する。組織の GitHub 自動同期を使う場合、plugin の version を上げて default branch へ PR を merge する。個人アカウントでの自動更新条件は未検証。

Web への登録でローカルの CLI・ファイル・MCP 接続が使えるようにはならない。`android-debug`、`tmux`、`pr-fix` などは実行環境が必要。Web での各 skill の実行は未検証。

## 環境固有のデータ

実際の接続先・認証情報・レビュー設定は commit しない。`config.example.md` や `work3.md.example` だけを管理する。dotfiles の `apm:install` / `apm:ci` は `apm:deploy` 経由で個人設定を退避・復元する。対象は動作確認 skill の `config.md` と `lessons/`、統合レビュー skill の `SKILL.md` 以外のルート Markdown。直接の `apm install -g` はこの保護を通らないため、先に個人設定を退避する。

## 検証

`mise run check` でソースから再生成して差分がないことを確かめる。既存の Python tests は各 skill の `tests/` で実行する。
