---
description: dotfiles を指定の ref にして mise bootstrap dotfiles apply する
args: "<ref> [path]"
worktree: false
---
1. `~/dotfiles` で `git status --short` を確認する。変更があれば、このスレッドで質問して待つ
2. `git fetch origin` を実行し、`ref={ref:sh}` で値を保持する。`origin/` 付きの ref はそのまま使い、裸のブランチ名に対応する remote branch が存在すれば `origin/` を付ける。存在しなければタグ・コミットとしてそのまま使う。候補を `candidate` に保持し、remote branch の存在確認にも常に引用した変数（`"$ref"` や `"origin/$ref"`）を使う。`git rev-parse --verify --end-of-options "$candidate^{{commit}}"` で commit SHA に解決する。失敗したら停止する。解決した SHA を `target` に保持し、`git checkout --detach "$target" --` を実行する。置換値をシェルコードとして再評価しない
3. `mise bootstrap dotfiles diff {path:sh}` を実行して終了コードと差分を確認する。非 0 で終了したら apply に進まず、失敗内容を示してこのスレッドで質問して待つ。終了コードが 0 で無出力なら差分なしとして次へ進む。アプリで編集した内容が消えるなら、このスレッドで質問して待つ
4. `mise bootstrap dotfiles apply {path:sh}` を実行する
