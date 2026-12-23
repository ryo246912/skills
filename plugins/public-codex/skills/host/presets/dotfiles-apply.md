---
description: dotfiles を指定の ref にして mise bootstrap dotfiles apply する
args: "<ref> [path]"
worktree: false
---

1. `~/dotfiles` で `git status --short` を確認する。変更があれば、このスレッドで質問して待つ
2. `path={path:sh}` が `-` で始まる場合は、オプションとして解釈されるため依頼せず、`./` から始まる相対パスなどに直してもらう。`git fetch --prune origin` を実行し、非 0 なら失敗を報告して停止する。`ref={ref:sh}` で値を保持する。先頭の `origin/` を 1 回除いた名前、または裸のブランチ名に対応する `refs/remotes/origin/<名前>` が存在すれば、それを `candidate` とする。`origin/` を明示したのに対応する remote branch が無ければ停止する。それ以外は `refs/tags/<ref>` が存在するタグ、または 4〜40 桁の16進数の commit ID の場合だけ候補とする。commit ID は `git rev-parse --disambiguate="$ref"` の候補を `git cat-file -t` で確認し、commit が一意に特定できる場合だけ完全な SHA を使う。ローカル branch やリビジョン式へフォールバックしない。branch・tag の存在確認は、完全修飾名を引用した `git show-ref --verify --quiet -- "$candidate"` の成功でのみ判定する。存在確認に `rev-parse` を使わず、`main~1`・`tag^0` などのリビジョン式は拒否する。存在確認と解決には常に引用した変数を使う。`git rev-parse --verify --end-of-options "$candidate^{{commit}}"` で commit SHA に解決し、非 0 なら停止する。解決した SHA を `target` に保持し、`git checkout --no-overwrite-ignore --detach "$target" --` を実行する。checkout が非 0 なら失敗を報告し、diff・apply に進まず停止する。置換値をシェルコードとして再評価しない
3. `mise bootstrap dotfiles diff {path:sh}` を実行して終了コードと差分を確認する。非 0 で終了したら apply に進まず、失敗内容を示してこのスレッドで質問して待つ。終了コードが 0 で無出力なら差分なしとして次へ進む。アプリで編集した内容が消えるなら、このスレッドで質問して待つ
4. `mise bootstrap dotfiles apply {path:sh}` を実行する
