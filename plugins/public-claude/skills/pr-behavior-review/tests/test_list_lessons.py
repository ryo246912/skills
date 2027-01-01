import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/list_lessons.py"
spec = importlib.util.spec_from_file_location("list_lessons", SCRIPT)
lessons = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lessons)


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.config = Path(self.temp.name) / "config.md"
        self.config.write_text("")
        self.directory = self.config.parent / "lessons/owner/repo"
        self.directory.mkdir(parents=True)

    def write_lesson(self, name, environment, version=2):
        fields = {
            "schema_version": version,
            "title": name,
            "summary": "summary",
            "repository": "owner/repo",
            "environment": environment,
            "status": "active",
            "created_at": "2027-01-01",
            "updated_at": "2027-01-01",
            "tags": [],
            "evidence": [],
        }
        content = "\n".join(
            f"{key}: {json.dumps(value)}" for key, value in fields.items()
        )
        (self.directory / f"{name}.md").write_text(
            f"---\n{content}\n---\nprivate body\n"
        )

    def titles(self, environment=None):
        result = lessons.lesson_index(self.config, "owner/repo", environment)
        self.assertEqual(result["warnings"], [])
        return {row["title"] for row in result["lessons"]}

    def test_staging_lesson_excludes_local(self):
        self.write_lesson("preview", ["staging"])
        self.write_lesson("common", ["all"])
        self.assertEqual(self.titles("local"), {"common"})
        self.assertEqual(self.titles("staging"), {"preview", "common"})

    def test_legacy_and_all_environment_duplicate_search(self):
        for environment in ["local", "staging", "all"]:
            self.write_lesson(environment, environment, version=1)
        self.assertEqual(self.titles("staging"), {"staging", "all"})
        self.assertEqual(self.titles(), {"local", "staging", "all"})

    def test_cli_multiple_filters_returns_union_once(self):
        self.write_lesson("common", ["local", "staging"])
        self.write_lesson("preview", "staging", version=1)
        self.write_lesson("local", ["local"])
        run = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--config",
                str(self.config),
                "--repo",
                "owner/repo",
                "--environment",
                "local",
                "--environment",
                "staging",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        result = json.loads(run.stdout)
        self.assertEqual(
            [row["title"] for row in result["lessons"]], ["common", "local", "preview"]
        )
        self.assertNotIn("private body", run.stdout)

    def test_cli_rejects_third_environment(self):
        run = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--config",
                str(self.config),
                "--repo",
                "owner/repo",
                "--environment",
                "shared-dev",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(run.returncode, 2)
        self.assertIn("invalid choice", run.stderr)

    def test_invalid_environment_metadata_warns_without_crashing(self):
        invalid = [
            [],
            ["all", "local"],
            ["local", "local"],
            ["unknown"],
            ["shared-dev"],
            [1],
            [{}],
            None,
            "staging",
        ]
        for index, value in enumerate(invalid):
            self.write_lesson(str(index), value)
        self.write_lesson("legacy-array", ["staging"], version=1)
        result = lessons.lesson_index(self.config, "owner/repo")
        self.assertEqual(result["lessons"], [])
        self.assertEqual(len(result["warnings"]), len(invalid) + 1)

    def test_future_schema_stops_even_outside_selected_environment(self):
        self.write_lesson("future", ["staging"], version=3)
        with self.assertRaises(lessons.UnsupportedSchemaVersionError):
            self.titles("local")


if __name__ == "__main__":
    unittest.main()
