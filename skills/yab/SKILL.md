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

- MCP: `open` の直後に `show(tab)` を呼ぶ
- CLI: `show` はタブのメソッド。`show` した後の操作は、同じ `yab exec` の中で済ませる。別の `yab exec` からは、そのタブを ID で指定できない

  ```bash
  yab exec 'const t = open("https://example.com"); t.show(); return t.snapshot()'
  ```

- `yab "タスク"` で委譲する場合: タスク文に「開いたタブは show して表示する」と書く

表示したタブはユーザーのタブになる。`close` せずに残し、残したことを報告する。
