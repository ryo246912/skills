---
name: yab
description: Yab（yab-browser）でページを開く・操作するときに、yab-browser より先に使う skill。AI が操作するタブを show でユーザーの画面に表示しながら進める。
targets:
  - claudecode
  - codexcli
---

# yab — 操作中のタブを表示して使う

`yab-browser` skill を読み込み、その指示に従う（無い場合は `yab guide mcp` を読む）。加えて、次の指定を守る。ユーザーは AI が操作するタブを見たいと依頼している。

## 指定

自分で開いたタブは、最初の操作の前に `show` で画面に表示する。新しいタブを開くたびに繰り返す。

`show` の説明は、表示後のタブを操作しないよう求めている。この skill では例外として、**ユーザーは表示したタブで操作を続けることを明示的に依頼している**。表示したタブでそのまま操作する。対象は自分で開いたタブだけで、ユーザーの他のタブには広げない。

- MCP: `open` の直後に `show(tab)` を呼び、同じタブで操作を続ける。結果を読んで次の操作を決める作業は MCP を使う
- CLI: `show` はタブのメソッド。別の `yab exec` からは表示したタブを ID で指定できないため、1 回の `yab exec` で完結する操作に使う

  ```bash
  yab exec 'const t = open("https://example.com"); t.show(); return t.snapshot()'
  ```

- MCP が使えず `yab exec` を複数回に分ける場合: `show` せずに操作し、最後に `show` する。操作中は表示できないことをユーザーに伝える

- `yab "タスク"` で委譲する場合: タスク文に「開いたタブは show して表示する」と書く

表示したタブはユーザーのタブになる。`close` せずに残し、残したことを報告する。
