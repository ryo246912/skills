---
name: autoharness-update
description: 設定済み AutoHarness の検証漏れや過剰な規則を、実際のチェック失敗・訂正フィードバックに基づいて改善するときに使う。
targets:
  - claudecode
  - codexcli
---

# AutoHarness の更新

同じパッケージ内の [autoharness/SKILL.md](../autoharness/SKILL.md) を読み、「更新」の手順を実行する。
Claude Code では `/autoharness-update`、Codex では `$autoharness-update` で呼び出す。
設定がない場合は更新できたと報告せず、必要な初期設定を説明する。
