---
name: posthog
description: PostHog の公式 CLI（hog）でフィーチャーフラグを作成・更新・削除する skill。`/posthog c <フラグ名>` のようにサブコマンドとフラグのキーを渡す。作成・更新の条件は config.md に書いておける。
targets:
  - claudecode
  - codexcli
claudecode:
  argument-hint: "<c|create|u|update|d|delete> <フラグ名> [変更内容]"
codexcli:
  policy:
    allow_implicit_invocation: false
---

# posthog — フィーチャーフラグを CLI で操作する

`hog api call` でフラグを読み、書き込む内容をユーザーに承認してもらってから作成・更新・削除する。まず下の「前提」を確かめる。

## 使い方

```text
/posthog c <フラグ名> [作成する内容]
/posthog u <フラグ名> <変更内容>
/posthog d <フラグ名>
```

例:

```text
/posthog c new-checkout 社内ユーザーだけに出す
/posthog u new-checkout ロールアウトを 50% にする
/posthog d old-banner
```

| サブコマンド   | 操作                   |
| -------------- | ---------------------- |
| `c` / `create` | フラグを作成する       |
| `u` / `update` | 既存のフラグを更新する |
| `d` / `delete` | フラグを削除する       |

フラグ名はフラグの `key` として扱う。サブコマンドかフラグ名が無い、またはサブコマンドが上記以外なら、この節を示して終了する。Claude Code では `/posthog`、Codex では `$posthog` で呼ぶ。

## 前提

- PostHog の公式 CLI `hog` を使う。廃止予定の `posthog-cli` は使わない。`hog` が無ければ導入方法（`npm:hog` を mise で入れるなど）を示して終了する
- 最初に `hog auth status` でログイン済みか、`hog api access` で `feature_flag:write` の scope があるかを確かめる。下の「設定」の `host` があれば、この確認にも付ける。無ければ `hog auth login` または `hog auth add` をユーザーに案内して終了する
- API は `hog api call <tool> - < <JSONファイル>` のように、入力を stdin から渡して呼ぶ。JSON はユーザー入力をコマンド文字列に埋め込まず、ファイルに書き出してから渡す。フラグ名や説明に `'` などが含まれてもシェルの構文として解釈されないようにするため。入力の形は `hog api info <tool>` と `hog api schema <tool> <field>` で確認し、推測で書かない。書き込む tool は、呼ぶ前に `hog api info <tool> -o text` の注意（必須の入力、使ってはいけない条件）を読んで従う

## 設定

この SKILL.md と同じディレクトリの `config.md` を読む。無ければ設定なしで進める。個人設定なので配置先にだけ置き、`config.md.example` から作る。

- frontmatter の `project_id` が空でなければ、すべての `hog api call` に `--project-id <project_id>` を付ける。`host` が空でなければ、認証の確認を含むすべての `hog` コマンドで `hog --host <host> api call ...` のように `hog` の直後に付ける。空の値は付けず、ログイン先の既定を使う
- 本文の「作成時の条件」は `c`、「更新時の条件」は `u` のときに守る。ユーザーの指示と条件が食い違う場合は、書き込む前にどちらを優先するか確認する

## 共通の流れ

1. `feature-flag-get-definition-by-key` で `{"key": "<フラグ名>"}` を読み、`id`・`version`・`filters`・`active`・`experiment_set_metadata` を得る。既存のフラグを更新・削除する tool には、この `version` を常に送る。作成ではフラグが無いため送らない
2. 書き込む JSON を組み立て、`--dry-run` で schema に合うか確かめる
3. 呼び出す tool・JSON・変更前後の差分をユーザーに示し、承認を得てから実行する
4. 実行後にもう一度フラグを読み、意図どおりか確かめて結果を報告する

## c — 作成

1. 手順 1 でフラグが見つかったら作成せず、既存のフラグの内容を示して終了する
2. `create-feature-flag` の入力を組み立てる。`key` はフラグ名、`name` はユーザーの説明から付ける。設定の「作成時の条件」（タグ、命名、初期ロールアウトなど）を反映する
3. `filters.groups` は空にできない。対象の指定が無ければ、誰にも出さない `{"groups": [{"properties": [], "rollout_percentage": 0}]}` にする

## u — 更新

1. フラグが見つからなければ終了する
2. 専用の tool で表せる変更はそれを使う。`filters` を送らないため、他人の同時編集を上書きしない
   - 有効化・無効化: `feature-flag-enable` / `feature-flag-disable`
   - 1 つのリリース条件の割合: `feature-flag-set-release-condition-rollout`
   - 全員に配信: `feature-flag-roll-out-to-everyone`
3. 専用の tool で表せない変更は `update-feature-flag` を使う。`filters` は丸ごと置き換わるため、読んだ `filters` に変更を合成し、残す条件の `condition_id` をそのまま送る。`filters.version` が 2 のフラグは読んだ `version` を必ず送り、`filters` は送らない。このフラグのリリース条件を専用の tool で表せない形に変えるなら、`hog api search feature flag rules` で対応する tool を探し、無ければ書き込まずにユーザーへ伝える
4. 既存の条件にプロパティの絞り込みを足すと、今見えている人から外れる人が出る。対象を広げたいのか絞りたいのかが曖昧なら、書き込む前に確認する
5. 設定の「更新時の条件」を守る
6. 409 が返ったら、フラグを読み直して最新の内容で手順 2 からやり直す

## d — 削除

1. フラグが見つからなければ終了する
2. 手順 1 で読んだ `experiment_set_metadata` から、このフラグを使う experiment をすべて示す。実行中の experiment があると削除できない
3. `filters.version` が 2 のフラグは削除後に復元できないことを伝える
4. 承認を得てから、`delete-feature-flag` を `{"id": <id>, "version": <version>}` と `--confirm` 付きで呼ぶ
5. `filters.version` が 2 でなければ、`feature-flag-restore` で復元できることを報告に添える。2 なら復元できないことを報告に書く
