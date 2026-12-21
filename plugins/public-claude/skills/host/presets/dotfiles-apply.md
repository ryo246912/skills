---
description: dotfiles を指定の ref にして mise bootstrap dotfiles apply する
args: "<ref> [path]"
worktree: false
---
1. `~/dotfiles` で `git status --short` を確認する。変更があれば、このスレッドで質問して待つ
2. `git fetch origin` を実行し、`{ref}` を detached で checkout する。`origin/{ref}` が存在するブランチ名なら `origin/{ref}` を、タグやコミットならそのまま使う
3. `mise bootstrap dotfiles diff {path}` を確認する。アプリで編集した内容が消えるなら、このスレッドで質問して待つ
4. `mise bootstrap dotfiles apply {path}` を実行する
