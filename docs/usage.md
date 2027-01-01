# スキルの管理と配布

正本は `skills/<name>/SKILL.md` です。添付ファイルも同じディレクトリへ置きます。

生成物の `plugins/` は直接編集しません。`mise run check` で再生成後の差分がないことを確認します。

1. 正本を編集する。
2. `mise run generate` で Claude / Codex 向けの plugin を生成する。`lefthook install` を一度実行すると、`skills/` か `scripts/generate.py` を commit するときに自動で生成して stage する。
3. ソースと生成物を一緒に commit し、PR を `main` へマージする。マージごとに patch を 1 つ上げた `vX.Y.Z` のタグと GitHub Release が自動で付く。minor / major を上げるときは手動でタグを付ける。
4. dotfiles の `mise.toml` にある、このリポジトリの固定 SHA を新しいコミットへ変更する。

## 手元へのインストール

dotfiles の `mise run skills:sync` を使います。固定 SHA で `~/Programming/private/skills` と `~/Programming/private/skills-private` を checkout し、Rulesync が `~/.claude/skills` と `~/.agents/skills` へ生成します。本文を dotfiles にコピーして編集しません。skills-private の `private` と `work3` も同じ同期で配置されます。

| やること         | 操作                                                       |
| ---------------- | ---------------------------------------------------------- |
| 初回配置・再同期 | `mise run skills:sync`                                     |
| スキル本体の変更 | このリポジトリで編集・commit・push                         |
| 配布版の更新     | dotfiles の `mise.toml` の固定 SHA を変更し、`skills:sync` |
| 個人設定の編集   | `mise run skills:config`                                   |
| スキルの削除     | このリポジトリから削除後、配置先を確認して手動で削除       |

配置先は Rulesync の `delete: false` により、配布元にないファイルを削除しません。タグは Claude / Codex のクラウド登録で選ぶ目印で、dotfiles の同期には使いません。

## GitHub からクラウドへ登録

Claude の Plugins → Add marketplace → Add from repository に、この GitHub リポジトリを指定し、末尾が `-claude` の plugin を選びます。
Codex / ChatGPT は workspace の Admin → Plugins → Import marketplace から登録し、末尾が `-codex` の plugin を選びます。管理権限・対応するプラン・GitHub の read 権限が必要です。
`.claude-plugin/marketplace.json` は双方で取り込める形式です。同じグループの Claude / Codex 両方を同じサービスへ追加すると重複します。

空のグループは marketplace に掲載しません。スキル追加後の generate で掲載されます。
クラウド側の同期は dotfiles の lockfile と独立しています。Codex で import 元を指定するときはリリースタグを選び、更新時は import 元の ref を新しいタグへ変更してから同期を行います。
Claude の組織用 GitHub 同期は private / internal repo が対象です。public repo の個人用 marketplace 登録と区別してください。
GitHub の非公開設定は workspace 内のアクセス制限を保証しません。非公開 plugin の利用対象はサービス側でも設定してください。

## 実行環境

`planning`、`memo`、レビュー手順なども、必要なファイルや GitHub 接続がある環境で使います。
`host` / `tmux` / `android-debug` / `chrome-capture` はホスト、Mac、USB、ブラウザ等の環境が必要です。`delegate` / `delegate-list` は T3 のツール、検索系は Agent-Reach 等の接続が必要です。
marketplace 登録だけではこれらは追加されません。各 SKILL.md の前提条件を満たすものだけ有効にしてください。クラウド UI での登録・実行は別途実環境で確認します。

## 動作確認の知見

`pr-behavior-review` は設定と独立した `~/.local/share/agent-lessons/behavor/<owner>/<repo>/` に知見を保存します。Claude / Codex の配布先が異なっても同じ知見を参照します。ディレクトリ名は `behavor` です。

保存先は private の agent-lessons リポジトリです。dotfiles の `mise run lessons:setup` で初期化し、保存後は `mise run lessons:sync` で秘密情報の検査・同期・Basic Memory の再索引を行います。このスキルの配布だけでは同期タスクは追加されません。知見はローカル保存と読み直しまで行い、同期は今回の会話で明示的に依頼された場合だけ実行します。

形式・保存先検査・旧設定からの移行は [知見ファイルの保存と参照](../skills/pr-behavior-review/references/lesson-format.md) を参照してください。認証情報・操作権限を含む設定は引き続き Git 除外対象で、知見へコピーしません。

## 個人設定

`config.md` や `work3.md` の実データを公開スキルに追加しません。非公開の補助手順は skills-private の独立スキルとして管理してください。

個人設定は、配置先の `config.md` などを `mise run skills:config` で選んで編集します。編集は即反映され、再同期は不要です。Claude 側と Codex 側の設定は別ファイルです。配布元にも存在する `SKILL.md` などを配置先で編集すると、次の同期で上書きされます。本体の変更はこのリポジトリへ反映してください。

## 参照

- [Claude plugins](https://support.claude.com/en/articles/13837440-use-plugins-in-claude)
- [Codex marketplace import](https://learn.chatgpt.com/docs/enterprise/plugin-management)

## 設定例と Git の除外

設定例は正本と生成 plugin の両方で追跡・配布します。以下のコピー先は、実際に呼び出すスキルの `SKILL.md` がある配置先を基準にします。正本の `skills/` 内に個人設定を作っても生成時に除外されます。plugin を使う場合は、その plugin の配置先で `host/config.md` や `host/presets/work3-dev.md` を作ります。たとえばローカルの Rulesync 配置なら `~/.claude/skills/host/` または `~/.agents/skills/host/` が基準です。

| 設定例                                         | 個人用のコピー先                                      |
| ---------------------------------------------- | ----------------------------------------------------- |
| `skills/pr-behavior-review/config.example.md`  | 利用するスキルの配置先の `config.md`                  |
| `skills/pr-author-all-review/work3.md.example` | 利用するスキルの配置先の `work3.md`                   |
| `skills/host/config.md.example`                | 利用するスキルの配置先の `config.md`                  |
| `skills/posthog/config.md.example`             | 利用するスキルの配置先の `config.md`                  |
| `skills/host/presets/work3-dev.md.example`     | 利用する host スキルの配置先の `presets/work3-dev.md` |

リポジトリの `.gitignore` は `config.md`、作者・レビュアー向け統合レビューの環境別 Markdown（`SKILL.md` と example を除く）、`pr-behavior-review/lessons/`、host のプリセット（`host/presets/*.md`。公開する `dotfiles-apply.md` を除く）、ルートの `.pr-reviewer-artifacts/` を除外します。スキルの除外規則は `skills/` と `plugins/` の双方に適用します。`*.example.md`・`*.md.example` は公開可能な雛形だけを置き、実際の値を記入しません。

この除外は利用者の global ignore 設定に依存しません。生成処理も `.gitignore` に合致する添付ファイルを配布対象から除きます。すでに追跡済みの個人設定は Git が自動で追跡解除しないため、追加前に `git check-ignore --no-index -v <path>` と staged diff を確認してください。
