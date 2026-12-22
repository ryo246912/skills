---
name: autoharness-init
description: プロジェクトに AutoHarness の自然言語ルールと検証スクリプトを初めて設定するときに使う。
targets:
  - claudecode
  - codexcli
---

# AutoHarness の初期化

同じパッケージ内の [autoharness/SKILL.md](../autoharness/SKILL.md) を読み、「初期化」の手順を実行する。
共通テンプレートはその skill の `scripts/generate_harness_check.py` にある。
Claude Code では `/autoharness-init`、Codex では `$autoharness-init` で呼び出す。
