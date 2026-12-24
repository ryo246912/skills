---
name: create-pr
description: 個人リポジトリ（dotfiles・skills・skills-private など）で、実装済みの変更を base から作ったブランチにまとめ、生成物の更新・lint・pr-author-all-review のローカルレビュー・commit・push・PR 作成までを行う skill。PR 作成後のレビュー指摘と CI への対応は pr-fix -w に任せ、PR を作った時点で終える。
targets:
  - claudecode
  - codexcli
claudecode:
  argument-hint: "[-s | --select] [--base <ブランチ>] [--draft] [PR にする内容の補足]"
codexcli:
  policy:
    allow_implicit_invocation: false
---

# 個人リポジトリの PR を作る

base から作ったブランチに変更をコミットし、生成・lint・ローカルレビューを済ませてから push して PR を作る。PR を作ったら報告して終え、その後のレビュー対応は `/pr-fix -w` に任せる。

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

1. リポジトリの root、`git status --short`、現在のブランチ、`git log --oneline <base>..HEAD` を確認する。base は `--base` か `gh repo view --json defaultBranchRef` の値を使い、`git fetch origin <base>` で最新化する
2. PR に含める変更を、会話中の指示と補足から決める。「同じ PR にまとめて」「別 PR で」などの指示があれば従う。指示がなく、目的の違う変更が混ざっていれば、分け方を示して確認する
3. 変更が複数のリポジトリにまたがる場合は、リポジトリごとに PR を分ける。マージ順に依存があれば、各 PR の本文に相手の `owner/repo#123` とマージ順を書く
4. 新しいブランチは `git switch -c <type>/<内容のスラッグ> origin/<base>` で作る。`type` は `feat`・`fix`・`docs`・`chore`・`refactor` から選ぶ。現在の checkout が別 PR のブランチや detached HEAD のことがあるため、HEAD からは作らない
5. 既存ブランチを使う場合は、`git log origin/<base>..HEAD` に今回の変更と関係ないコミットがないことを確かめる。混ざっていれば、origin/<base> から新しいブランチを作り、必要なコミットだけを cherry-pick する
6. `gh pr list --head <ブランチ> --state all` で同じブランチの PR を確かめる。open の PR があれば新しく作らず、その PR への push として扱う。closed の PR を再オープンするかはユーザーに確認する

## 2. コミットする

- 未コミット変更は、作業単位ごとに分けてコミットする。ステージ前後に `git diff`・`git diff --cached`・`git diff --cached --check` を確認し、他者の変更や無関係なファイルを含めない
- コミットメッセージは `git log` の既存の書き方に合わせ、日本語の命令形で書く。本文には変更の理由を書く。実行環境が帰属行（`Co-Authored-By:` など）を指定していれば末尾に付ける
- 生成物は、ソースと同じコミットに含める（次節）

## 3. 生成物の更新と検証

`mise tasks` と、リポジトリの `AGENTS.md`・`CLAUDE.md`・`docs/` で、生成・lint・check のタスクを確かめてから実行する。

| リポジトリ             | 生成物                                                                                                         | 検証                                                                                                                 |
| ---------------------- | -------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| skills・skills-private | `mise run generate` で `plugins/` と `.claude-plugin/` を作り直し、ソースと一緒にコミットする                  | コミット後に `mise run check`（再生成で差分が出ない）と `mise run lint`。未コミットの間は check が失敗する           |
| dotfiles               | `.rulesync/` を変えたら `rulesync generate` で `CLAUDE.md`・`AGENTS.md` などを作り直す。生成物は直接編集しない | 変更に応じた `mise run lint:*`。テストファイルは追加しない。`mise bootstrap dotfiles apply` は worktree で実行しない |
| その他                 | リポジトリのルールに従う                                                                                       | リポジトリのルールに従う                                                                                             |

- `marketplace.json` などの生成物がマージで衝突したら、手で直さず、片側を取ったうえで生成し直す
- lint が整形だけで失敗したら `mise run fix` などの修正タスクで直し、同じコミットか整形のコミットに入れる
- 実行できなかった検証は、PR 本文の確認欄に「未確認」と理由を書く

## 4. ローカルレビュー

1. pr-author-all-review を、PR がまだ無い状態で呼ぶ。同 skill は PR が無いとき、ローカルで実行できる段階だけを行う。`-s` / `--select` が指定されていれば渡す
2. 妥当な指摘は修正・検証・コミットし、影響する段階をやり直す。採用した指摘は lessons-record で記録する
3. 自律的に決められない指摘（設計の変更、矛盾する指摘など）が残ったら、push の前に、項目・根拠・選択肢・推奨案をまとめて確認する
4. PR 対応の段階（pr-fix）と CI・再レビュー待ちは、PR 作成後に `/pr-fix -w` が担当するため、ここでは未実施として扱う

## 5. push と PR 作成

1. push の直前に `git fetch origin <base>` で base を再取得する。base が進んでいて、まだ push していないブランチなら、`git rebase origin/<base>` で取り込み、検証をやり直す。push 済みのブランチは rebase せず、force push もしない
2. 初回は `git push -u origin <ブランチ>` で push する。`git commit`・`git push`・`gh pr create` は、`&&` やパイプで他のコマンドとつながず、1 回の呼び出しで 1 つだけ実行する
3. push 前の CodeRabbit hook が指摘を返して push を止めたら、妥当な指摘を直してコミットし、push し直す。hook の記録を消したり無効にしたりして通さない
4. T3 Code では `pull_request_create` で PR を作る。使えない場合は対象リポジトリの作業ツリーで `gh pr create --base <base> --head <ブランチ> --title <タイトル> --body-file <本文ファイル>` を実行する。`--repo` は hook に拒否されるため付けない。`gh` で作った PR は、作成直後に `link_pull_request` で T3 Code のスレッドに結び付ける
5. `--draft` の指定がなければ、通常の PR として作る

### タイトル

`type(scope): 日本語の説明` にする。`scope` は変わった skill・ツール・ディレクトリの名前にする。

### 本文の構成

- `.github/pull_request_template.md` があれば、見出しの文言と順番をそのまま使う。無ければ次の構成にする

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
- 関連する PR・Issue は `#123`、別リポジトリは `owner/repo#123` と書き、前後を半角スペースか行頭・行末にする
- bot へのメンション（`@pullfrog` など）は本文に書かない。bot がブランチへ push を始めることがあるため
- 実行環境が PR 本文の帰属行（`Generated with` など）を指定していれば、本文の末尾に付ける

## 6. 作成後の確認と報告

1. `gh pr view <PR> --json url,baseRefName,headRefName,commits` で、base・head と、今回の変更と関係ないコミットが混ざっていないことを確かめる。混ざっていれば、正しいブランチで PR を作り直し、元の PR を close する前にユーザーに確認する
2. リポジトリのルールが PR 作成後の確認を求める場合は従う（例: dotfiles の `pr-verify-dotfiles`）
3. 次をまとめて報告する
   - PR へのリンク（`[#123](https://github.com/<owner>/<repo>/pull/123)` の形）、base とブランチ
   - コミットの一覧と、実行した検証の結果・未確認の項目
   - ローカルレビューの指摘と処置（修正した・見送り・判断待ち）
   - レビュー対応は `/pr-fix -w` で監視すること

## 失敗しやすい点

- zsh では変数名に `path`・`status` を使わない。`PATH` や読み取り専用の変数と衝突してコマンドが失敗する
- 上流を設定せずに `git push` すると失敗する。初回は `-u origin <ブランチ>` を付ける
- worktree の中では、別の checkout へ `cd` してから commit・push しない。対象の作業ツリーで実行する
