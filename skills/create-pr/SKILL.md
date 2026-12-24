---
name: create-pr
description: 実装済みの変更を base から作ったブランチにまとめ、生成物の更新・lint・pr-author-all-review のローカルレビュー・commit・push・PR 作成までを行う skill。PR 作成後のレビュー指摘と CI への対応は pr-fix -w に任せ、PR を作った時点で終える。
targets:
  - claudecode
  - codexcli
claudecode:
  argument-hint: "[-s | --select] [--base <ブランチ>] [--draft] [PR にする内容の補足]"
codexcli:
  policy:
    allow_implicit_invocation: false
---

# PR を作る

base から作ったブランチに変更をコミットし、生成・lint・ローカルレビューを済ませてから push して PR を作る。PR を作ったら報告して終える。

## ヘルプ・引数

使い方: `/create-pr [-s | --select] [--base <ブランチ>] [--draft] [PR にする内容の補足]`

| 引数                | 意味                                                                      |
| ------------------- | ------------------------------------------------------------------------- |
| `-h`, `--help`      | この節を説明して終了する                                                  |
| `-s`, `--select`    | pr-author-all-review の `--select` として、実行するローカルレビューを選ぶ |
| `--base <ブランチ>` | PR の base。省略時はリポジトリの既定ブランチ                              |
| `--draft`           | draft PR として作る                                                       |
| 補足                | PR に含める範囲・目的。会話中の指示と合わせて範囲を決める                 |

ヘルプは他の引数より優先し、編集・commit・push・PR 作成を行わない。不明なオプションでも処理せずヘルプを表示する。

この skill の呼び出しは、PR 作成後のレビュー対応を `/pr-fix -w` に任せる指定として扱う。レビュー指摘・CI 失敗への対応、`watch_pull_request` などの監視、再レビュー待ちは行わない。

## 1. 範囲とブランチを決める

1. base を `--base` か `gh repo view --json defaultBranchRef -q .defaultBranchRef.name` で決め、`git fetch origin <base>` で最新化する
2. リポジトリの root、`git status --short`、現在のブランチ、`git log --oneline origin/<base>..HEAD` を確認する
3. PR に含める変更を、会話中の指示と補足から決める。関連するチケット（Linear・Jira・GitHub Issue など）の ID・URL が会話・補足・ブランチ名から分かれば控える。「同じ PR にまとめて」「別 PR で」などの指示があれば従う。指示がなく、目的の違う変更が混ざっていれば、分け方を示して確認する
4. 変更が複数のリポジトリにまたがる場合は、リポジトリごとに PR を分ける。マージ順に依存があれば、各 PR の本文に相手の `owner/repo#123` とマージ順を書く
5. ブランチを決める
   - 現在のブランチが base 以外で、`origin/<base>..HEAD` が今回のコミットだけなら、そのブランチを使う
   - それ以外（base 上、detached HEAD、別 PR のブランチ、無関係なコミットが混ざっている）は新しいブランチを作る。現在の checkout が別 PR のブランチのことがあるため、HEAD からは作らない
     1. 今回のコミットが HEAD にあれば、switch の前にその SHA を `git log origin/<base>..HEAD` で控える
     2. `git switch -c <type>/<内容のスラッグ> origin/<base>` で作る。`type` は `feat`・`fix`・`docs`・`chore`・`refactor` から選ぶ
     3. 控えたコミットを `git cherry-pick <SHA...>` で持ち込む
     4. `git switch` か `git cherry-pick` が未コミット変更や衝突で失敗したら、止めてユーザーに確認する
6. `gh pr list --head <決めたブランチ> --state all` で同じブランチの PR を確かめる
   - open の PR があれば、この skill では扱わず、その PR の更新は `/pr-fix` に任せると伝えて終える
   - closed の PR だけなら、別名の新しいブランチで作る。ユーザーが再オープンを望む場合は、再オープンして `/pr-fix` に任せて終える

## 2. 生成・コミット・検証

`mise tasks` と、リポジトリの `AGENTS.md`・`CLAUDE.md`・`docs/` で、生成・lint・check のタスクを確かめてから、次の順に進める。

1. ソースを編集し終えたら、生成物を作り直す
2. ソースと生成物を、作業単位ごとに同じコミットに入れる。コミットメッセージは `git log` の既存の書き方に合わせ、日本語の命令形で、本文に変更の理由を書く
3. コミット後に lint と check を実行する。整形だけの失敗は `mise run fix` などの修正タスクで直してコミットする

| リポジトリ             | 生成                                                                                                                                                                 | 検証                                                                                                                             |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| skills・skills-private | `mise run generate` で `plugins/` と `.claude-plugin/` を作り直す。`lefthook install` 済みなら、`skills/` を commit するときに pre-commit hook が生成して stage する | `mise run check`（再生成で差分が出ない）と `mise run lint`。check は未コミットの生成物があると失敗するため、コミット後に実行する |
| その他                 | リポジトリのルールに従う                                                                                                                                             | リポジトリのルールに従う                                                                                                         |

- `marketplace.json` などの生成物がマージで衝突したら、手で直さず、片側を取ったうえで生成し直す
- 実行できなかった検証は、PR 本文の確認欄に「未確認」と理由を書く

## 3. ローカルレビュー

pr-author-all-review を PR 作成前に呼ぶ。`-s` / `--select` が指定されていれば渡す。呼ぶときは次を伝える。

- 比較範囲は `origin/<base>...HEAD`（base SHA は `git rev-parse origin/<base>`）と、残っている未コミット差分
- 控えたチケットの ID・URL（pr-spec-review が要件との照合に使う）
- push は次節で行うため、レビューでの修正は commit までにとどめる

自律的に決められない指摘（設計の変更、矛盾する指摘など）が残ったら、push の前に、項目・根拠・選択肢・推奨案をまとめて確認する。

## 4. push と PR 作成

1. push の直前に `git fetch origin <base>` で base を再取得する。base が進んでいれば取り込み、検証とローカルレビューをやり直す。`git ls-remote --exit-code origin refs/heads/<ブランチ>` が失敗する（未 push）なら `git rebase origin/<base>`、成功する（push 済み）なら force push を避けるため `git merge origin/<base>` で取り込む
2. `git push -u origin <ブランチ>` で push する。push 前の CodeRabbit hook が止めた場合は、pr-author-all-review の段階一覧にある CodeRabbit の扱いに従う
3. T3 Code では `pull_request_create` で PR を作る。使えない場合は対象リポジトリの作業ツリーで `gh pr create --base <base> --head <ブランチ> --title <タイトル> --body-file <本文ファイル>` を実行する。`--repo` は hook に拒否されるため付けない。`gh` で作った PR は、作成直後に `link_pull_request` で T3 Code のスレッドに結び付ける
4. `--draft` の指定があれば draft にする（`gh pr create` では `--draft` を付け、`pull_request_create` では draft を指定する）

### タイトル

`type(scope): 日本語の説明` にする。`scope` は変わった skill・ツール・ディレクトリの名前にする。

### 本文の構成

`.github/pull_request_template.md` があれば、見出しの文言と順番をそのまま使う。無ければ次の構成にする。

```markdown
## 概要

何ができるようになるか、なぜ変えるかを 1〜3 文で書く。

## 変更点

- 変更を、レビューで読む順に箇条書きにする

## 確認

- [x] 実際に実行したコマンドと結果
- [ ] 実行できなかった確認（理由）
```

- 確認欄にチェックを付けるのは、実際に実行して結果を見たものだけにする
- 本文は scratchpad などの一時ファイルに書いて `--body-file` で渡す

### 本文に書くこと・書かないこと

- 配置・移行・切り戻しの手順や注意（例: `mise run skills:sync` の再実行、配置先に残る旧ファイルの手動削除）は、恒常的な `docs/` ではなく PR 本文に書く
- 関連するチケット・PR・Issue を書く
- bot へのメンション（`@pullfrog` など）は本文に書かない。bot がブランチへ push を始めることがあるため

## 5. 作成後の確認と報告

1. `gh pr view <PR> --json url,baseRefName,headRefName` で、base と head が意図どおりか確かめる
2. リポジトリのルールが PR 作成後の確認を求める場合は従う
3. 次をまとめて報告する
   - PR へのリンク、base とブランチ
   - コミットの一覧と、実行した検証の結果・未確認の項目
   - ローカルレビューの指摘と処置（修正した・見送り・判断待ち）
   - レビュー対応は `/pr-fix -w` で監視すること

## 失敗しやすい点

- zsh では変数名に `path`・`status` を使わない。`PATH` や読み取り専用の変数と衝突してコマンドが失敗する
