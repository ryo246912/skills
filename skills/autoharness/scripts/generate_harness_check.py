"""プロジェクトの .claude/rules/harness_check.py にコピーして設定するテンプレート。

このファイルを直接実行しても生成処理は行わない。チェックは argv 配列で指定し、
ファイル単位の実行を検証済みのチェックだけ FILE_CHECKS に登録する。
"""

import codecs
import json
import os
import shlex
import signal
import subprocess
import sys
import threading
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


class LogBuffer:
    """読み取り中も冒頭・末尾だけを保持し、文字数上限内で結果を返す。"""

    def __init__(self):
        """ストリームごとの固定サイズバッファを用意する。"""
        self.limit = max(0, LOG_LIMIT)
        self.head = ""
        self.tail = ""
        self.total = 0
        self.lock = threading.Lock()

    def feed(self, text: str) -> None:
        """チャンクを取り込み、保持量をストリームの長さに依存させない。"""
        with self.lock:
            self.total += len(text)
            self.head += text[:max(0, self.limit - len(self.head))]
            self.tail = (self.tail + text)[-self.limit:] if self.limit else ""

    def result(self) -> tuple[str, bool]:
        """省略表示も上限に含め、短いログはそのまま返す。"""
        with self.lock:
            if self.total <= self.limit:
                return self.head, False
            marker = "\n... output truncated ...\n"[:self.limit]
            room = self.limit - len(marker)
            head_size = (room + 1) // 2
            tail_size = room // 2
            tail = self.tail[-tail_size:] if tail_size else ""
            return self.head[:head_size] + marker + tail, True


def drain(stream, buffer: LogBuffer, errors: list[str]) -> None:
    """パイプを排出し、UTF-8 の文字がチャンク間で分かれても正しく復号する。"""
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    try:
        with stream:
            while chunk := stream.read1(65536):
                buffer.feed(decoder.decode(chunk))
            buffer.feed(decoder.decode(b"", final=True))
    except OSError as error:
        errors.append(str(error))


def stop_check(process) -> None:
    """タイムアウトしたチェックを停止し、POSIX では同じグループの子も止める。"""
    try:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
    except ProcessLookupError:
        pass
    process.wait()


def run_check(name: str, cmd: list[str], files: list[str] | None = None) -> dict:
    """argv をシェルに渡さず実行し、固定量のログと終了状態を返す。"""
    outcome = {"passed": False, "command": "", "returncode": -1}
    stdout, stderr = LogBuffer(), LogBuffer()
    errors = []
    try:
        if not isinstance(cmd, list) or not cmd or not all(isinstance(arg, str) for arg in cmd):
            raise ValueError("チェックは実行ファイルと引数の非空配列で指定してください")
        argv = list(cmd)
        if files and name in FILE_CHECKS:
            # Relative paths stay positional even when their basename starts with '-'.
            argv.extend(str(Path(file)) if Path(file).is_absolute() else "./" + file for file in files)
        outcome["command"] = shlex.join(argv)
        process = subprocess.Popen(argv, shell=False, cwd=PROJECT_ROOT,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   start_new_session=os.name == "posix")
        workers = [threading.Thread(target=drain, args=(stream, buffer, errors), daemon=True)
                   for stream, buffer in [(process.stdout, stdout), (process.stderr, stderr)]]
        for worker in workers:
            worker.start()
        try:
            process.wait(timeout=TIMEOUT_SECONDS)
            for worker in workers:
                worker.join(timeout=0.1)
            if any(worker.is_alive() for worker in workers):
                # The parent has finished; inherited pipes are cleanup, not a timeout.
                stop_check(process)
                for worker in workers:
                    worker.join(timeout=1)
            outcome.update(passed=process.returncode == 0, returncode=process.returncode)
        except subprocess.TimeoutExpired:
            stop_check(process)
            for worker in workers:
                worker.join(timeout=1)
            stderr.feed(f"\nタイムアウト（{TIMEOUT_SECONDS}秒）")
        if errors:
            outcome["passed"] = False
            stderr.feed("\nログ読み取り失敗: " + "; ".join(errors))
    except (OSError, ValueError) as error:
        stderr.feed(str(error))
    outcome["stdout"], outcome["stdout_truncated"] = stdout.result()
    outcome["stderr"], outcome["stderr_truncated"] = stderr.result()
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
