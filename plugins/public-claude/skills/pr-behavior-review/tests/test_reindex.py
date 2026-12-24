"""Basic Memory実行環境がある場合、文書の保存例を実際に再索引して検証する。"""

import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
BINARY = os.environ.get("BEHAVIOR_BASIC_MEMORY_BIN") or shutil.which("basic-memory")
spec = importlib.util.spec_from_file_location(
    "behavior_reindex", SKILL / "scripts/list_lessons.py"
)
lessons = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lessons)


@unittest.skipUnless(
    BINARY, "Basic Memory未導入。BEHAVIOR_BASIC_MEMORY_BINで実行ファイルを指定できる"
)
class ReindexTest(unittest.TestCase):
    def test_documented_note_remains_readable_after_reindex(self):
        example = (
            (SKILL / "references/lesson-format.md")
            .read_text(encoding="utf-8")
            .split("```markdown\n", 1)[1]
            .split("\n```", 1)[0]
        )
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            clone = base / "clone"
            root = clone / "behavor"
            note = root / "example-org/example-app/preview-login-per-origin.md"
            note.parent.mkdir(parents=True)
            note.write_text(example, encoding="utf-8")
            expected = note.read_bytes()
            env = dict(
                os.environ,
                BASIC_MEMORY_CONFIG_DIR=str(base / "config"),
                HF_HOME=str(base / "hf-cache"),
                XDG_CACHE_HOME=str(base / "cache"),
                BASIC_MEMORY_HOME=str(base / "default"),
                BASIC_MEMORY_SEMANTIC_SEARCH_ENABLED="false",
                BASIC_MEMORY_AUTO_UPDATE="false",
                PYTHONIOENCODING="utf-8",
            )
            for args in (
                ["project", "add", "behavior-test", str(clone), "--no-wait"],
                ["reindex", "--search", "-p", "behavior-test"],
            ):
                result = subprocess.run(
                    [BINARY, *args],
                    env=env,
                    check=False,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=180,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(
                note.read_bytes(), expected, "再索引によって保存形式が変更された"
            )
            search = subprocess.run(
                [
                    BINARY,
                    "tool",
                    "search-notes",
                    "agent-lessons/behavor/example-org/example-app/preview-login-per-origin",
                    "--permalink",
                    "--json",
                    "--project",
                    "behavior-test",
                ],
                env=env,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=180,
            )
            self.assertEqual(search.returncode, 0, search.stdout + search.stderr)
            matches = json.loads(search.stdout)["results"]
            expected_permalink = (
                "agent-lessons/behavor/example-org/example-app/preview-login-per-origin"
            )
            indexed = [
                item for item in matches if item.get("permalink") == expected_permalink
            ]
            self.assertEqual(len(indexed), 1, search.stdout)
            self.assertEqual(
                indexed[0]["file_path"],
                "behavor/example-org/example-app/preview-login-per-origin.md",
            )
            self.assertIn("別originのpreview環境", indexed[0]["content"])
            result = lessons.lesson_index(
                None, "example-org/example-app", lessons_dir=root
            )
            self.assertEqual(result["warnings"], [])
            self.assertEqual(len(result["lessons"]), 1)


if __name__ == "__main__":
    unittest.main()
