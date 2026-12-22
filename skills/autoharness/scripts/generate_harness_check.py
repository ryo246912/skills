"""プロジェクトの .claude/rules/harness_check.py にコピーして設定するテンプレート。

このファイルを直接実行しても生成処理は行わない。チェックは argv 配列で指定し、
ファイル単位の実行を検証済みのチェックだけ FILE_CHECKS に登録する。
"""

import json
import shlex
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CHECKS = {
    # 例: "typecheck": ["python3", "-m", "mypy", "."]
    "typecheck": None,
    # 例: "lint": ["python3", "-m", "ruff", "check"]
    "lint": None,
    "test": None,
    "build": None,
}
FILE_CHECKS: set[str] = set()
TIMEOUT_SECONDS = 60
LOG_LIMIT = 10000


def bounded_log(output: str | bytes | None) -> tuple[str, bool]:
    """出力を文字列にし、長いログは冒頭と末尾を保存する。"""
    if isinstance(output, bytes):
        output = output.decode("utf-8", errors="replace")
    output = output or ""
    if len(output) <= LOG_LIMIT:
        return output, False
    half = LOG_LIMIT // 2
    return output[:half] + "\n... output truncated ...\n" + output[-half:], True


def run_check(name: str, cmd: list[str], files: list[str] | None = None) -> dict:
    """argv をシェルに渡さず実行し、失敗も JSON に格納できる結果として返す。"""
    outcome = {"passed": False, "command": "", "returncode": -1}
    stdout = stderr = ""
    try:
        if not isinstance(cmd, list) or not cmd or not all(isinstance(arg, str) for arg in cmd):
            raise ValueError("チェックは実行ファイルと引数の非空配列で指定してください")
        argv = list(cmd)
        if files and name in FILE_CHECKS:
            # Relative paths stay positional even when their basename starts with '-'.
            argv.extend(str(Path(file)) if Path(file).is_absolute() else "./" + file for file in files)
        outcome["command"] = shlex.join(argv)
        result = subprocess.run(
            argv, shell=False, cwd=PROJECT_ROOT, capture_output=True,
            text=True, errors="replace", timeout=TIMEOUT_SECONDS,
        )
        outcome.update(passed=result.returncode == 0, returncode=result.returncode)
        stdout, stderr = result.stdout, result.stderr
    except subprocess.TimeoutExpired as error:
        stdout = error.stdout
        partial = error.stderr or ""
        if isinstance(partial, bytes):
            partial = partial.decode("utf-8", errors="replace")
        stderr = partial + f"\nタイムアウト（{TIMEOUT_SECONDS}秒）"
    except (OSError, ValueError) as error:
        stderr = str(error)
    outcome["stdout"], outcome["stdout_truncated"] = bounded_log(stdout)
    outcome["stderr"], outcome["stderr_truncated"] = bounded_log(stderr)
    return outcome


def main() -> int:
    """設定済みチェックを実行し、一つの JSON と成功・失敗の終了コードを返す。"""
    files = sys.argv[1:]
    if files and files[0] in ("--help", "-h"):
        print("使い方: python3 .claude/rules/harness_check.py [--] [ファイルパス...]")
        print("引数なし: 全体を検証。ファイル指定: FILE_CHECKS のチェックだけ対象を限定。")
        return 0
    if files[:1] == ["--"]:
        files = files[1:]
    configured = {name: cmd for name, cmd in CHECKS.items() if cmd is not None}
    if not configured:
        print(json.dumps({"passed": False, "failed_checks": [], "results": {},
                          "error": "チェックが未設定です。autoharness-init で設定してください。"}, ensure_ascii=False))
        return 1
    results = {}
    for name, cmd in configured.items():
        print(f"[autoharness] {name} を実行中...", file=sys.stderr)
        results[name] = run_check(name, cmd, files)
    failed = [name for name, result in results.items() if not result["passed"]]
    print(json.dumps({"passed": not failed, "failed_checks": failed, "results": results},
                     indent=2, ensure_ascii=False))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
