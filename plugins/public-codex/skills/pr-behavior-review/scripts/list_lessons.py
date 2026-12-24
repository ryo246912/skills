"""知見のfrontmatterだけを一覧し、必要な本文を選べるようにする。追加依存なし。

    python3 list_lessons.py --repo owner/repo --environment local

frontmatterの値はJSON互換のスカラーまたは1行配列。本文は出力しない。
pathはagent-lessons基準の相対POSIXパス（behavor/...）を返す。
--configは旧保存先の移行確認専用（lessons/...を返す）。
"""

import argparse
import json
import re
from pathlib import Path


class UnsupportedSchemaVersionError(ValueError):
    """新しい形式の知見を読み飛ばした一覧は返さない。"""


def metadata(path: Path) -> dict:
    result = {}
    with path.open("rb") as stream:
        opening = stream.readline(6)
        if opening.strip() != b"---":
            raise ValueError("frontmatterの開始がない")
        size = len(opening)
        for _ in range(128):
            raw = stream.readline(32768 - size + 1)
            if not raw:
                break
            size += len(raw)
            if size > 32768:
                raise ValueError("frontmatterが長すぎる")
            line = raw.decode("utf-8")
            if line.strip() == "---":
                return result
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            key, separator, value = line.partition(":")
            if not separator or not re.fullmatch(r"[a-z_]+", key) or key in result:
                raise ValueError("frontmatterのキーが不正・重複")
            try:
                result[key] = json.loads(value)
            except ValueError:
                raise ValueError(
                    "frontmatterの値は引用符付き文字列・数値・1行配列で記述する"
                ) from None
    raise ValueError("frontmatterの終端がない、または行数が多すぎる")


def repository_directories(root: Path, components: list[str]) -> list[Path]:
    """旧表記のディレクトリも検索し、repo境界をsymlinkで越えない。"""
    directories = [root] if root.exists() else []
    for component in components:
        matches = []
        for parent in directories:
            for candidate in parent.iterdir():
                if candidate.name.casefold() != component.casefold():
                    continue
                if candidate.is_symlink():
                    raise ValueError("owner/repoの知見ディレクトリにsymlinkは使えない")
                if not candidate.is_dir() or not candidate.resolve().is_relative_to(
                    root
                ):
                    raise ValueError("owner/repoの知見ディレクトリが不正")
                matches.append(candidate)
        directories = sorted(matches)
    return directories


def repository_components(repository: str) -> list[str]:
    components = repository.split("/")
    if len(components) != 2 or any(
        part in {".", ".."} or not re.fullmatch(r"[A-Za-z0-9_.-]+", part)
        for part in components
    ):
        raise ValueError(f"repoはowner/repoで指定する: {repository}")
    return components


def validate_metadata(item: dict, repository: str, *, require_permalink: bool) -> None:
    version = item.get("schema_version")
    if type(version) is int and version > 1:
        raise UnsupportedSchemaVersionError(
            f"schema_version={version}は未対応"
        )
    if require_permalink and (
        not isinstance(item.get("permalink"), str) or not item["permalink"].strip()
    ):
        raise ValueError("permalinkは空でない引用符付き文字列にする")
    for key in (
        "title",
        "summary",
        "repository",
        "environment",
        "status",
        "created_at",
        "updated_at",
    ):
        if not isinstance(item.get(key), str) or not item[key].strip():
            raise ValueError(f"frontmatterの{key}は空でない文字列にする")
    if type(item.get("schema_version")) is not int or item["schema_version"] != 1:
        raise ValueError("未対応のschema_version")
    if item["environment"] not in {"local", "staging", "all"} or item["status"] not in {
        "active",
        "retired",
    }:
        raise ValueError("environmentまたはstatusが不正")
    for key in ("tags", "evidence"):
        if not isinstance(item.get(key), list) or any(
            not isinstance(value, str) for value in item[key]
        ):
            raise ValueError(f"frontmatterの{key}は文字列配列にする")
    if item["repository"].casefold() != repository.casefold():
        raise ValueError("配置先とrepositoryが一致しない")


def lesson_root(config: Path | None, lessons_dir: Path | None) -> Path:
    if config is not None and lessons_dir is not None:
        raise ValueError("--configと--lessons-dirは同時に指定できない")
    if config is not None:
        parent = config.resolve(strict=True).parent
        directory = parent / "lessons"
    else:
        directory = lessons_dir or Path.home() / ".local/share/agent-lessons/behavor"
        directory = directory.expanduser().absolute()
        if directory.name != "behavor":
            raise ValueError(
                "--lessons-dirはagent-lessonsのbehavorディレクトリを指定する"
            )
        parent = directory.parent.resolve(strict=True)
    if not parent.is_dir():
        raise ValueError("知見cloneの親がディレクトリではない")
    if directory.is_symlink():
        raise ValueError("知見ルートにsymlinkは使えない")
    root = directory.resolve()
    if root != parent / directory.name:
        raise ValueError("知見ルートのsymlinkで保存先を変更できない")
    if config is None and not root.exists():
        raise ValueError("知見ルートが未初期化。lessons:setupで初期化する")
    if root.exists() and not root.is_dir():
        raise ValueError("知見ルートがディレクトリではない")
    return root


def lesson_index(
    config: Path | None,
    repository: str,
    environment: str | None = None,
    query: str = "",
    *,
    lessons_dir: Path | None = None,
) -> dict:
    components = repository_components(repository)
    root = lesson_root(config, lessons_dir)
    directory = root
    prefix = directory.name
    directories = repository_directories(root, components)
    rows, warnings = [], []
    paths = sorted(
        (path, directory)
        for directory in directories
        for path in directory.iterdir()
        if path.suffix == ".md"
    )
    for path, directory in paths:
        relative_path = (Path(prefix) / path.relative_to(root)).as_posix()
        try:
            if (
                path.is_symlink()
                or not path.is_file()
                or path.resolve().parent != directory.resolve()
            ):
                raise ValueError("知見ファイルの実体が対象repoの外にある")
            item = metadata(path)
            validate_metadata(item, repository, require_permalink=config is None)
            if item["status"] == "retired":
                continue
            if environment and item["environment"] not in {environment, "all"}:
                continue
            search = " ".join(
                [item["title"], item["summary"], *item["tags"]]
            ).casefold()
            if query.casefold() not in search:
                continue
            rows.append(
                {
                    "path": relative_path,
                    **{
                        key: item[key]
                        for key in (
                            "title",
                            "summary",
                            "environment",
                            "tags",
                            "updated_at",
                        )
                    },
                }
            )
        except UnsupportedSchemaVersionError as error:
            raise UnsupportedSchemaVersionError(
                f"{relative_path}: {error}。一覧取得を停止する"
            ) from error
        except (ValueError, OSError, UnicodeError) as error:
            warnings.append({"path": relative_path, "reason": str(error)})
    return {"lessons": rows, "warnings": warnings}


def check_permalinks(lessons_dir: Path | None = None) -> dict:
    """本文を返さず、全repo・全環境・retiredを含む実値の一意性を検査する。"""
    root = lesson_root(None, lessons_dir)
    seen = {}
    for owner in sorted(root.iterdir()):
        if owner.is_symlink() or not owner.is_dir():
            raise ValueError("知見ownerが通常ディレクトリではない")
        for repository in sorted(owner.iterdir()):
            if repository.is_symlink() or not repository.is_dir():
                raise ValueError("知見repoが通常ディレクトリではない")
            repository_name = f"{owner.name}/{repository.name}"
            repository_components(repository_name)
            for path in sorted(repository.iterdir()):
                if path.suffix != ".md":
                    continue
                if path.is_symlink() or not path.is_file():
                    raise ValueError("permalink検査対象が通常ファイルではない")
                try:
                    item = metadata(path)
                    validate_metadata(item, repository_name, require_permalink=True)
                except UnsupportedSchemaVersionError as error:
                    raise UnsupportedSchemaVersionError(
                        f"{path.relative_to(root).as_posix()}: {error}。permalink検査を停止する"
                    ) from error
                permalink = item["permalink"]
                if permalink in seen:
                    raise ValueError(
                        f"permalinkが重複: {seen[permalink]} / {path.relative_to(root)}"
                    )
                seen[permalink] = path.relative_to(root).as_posix()
    return {
        "permalinks": [
            {"path": f"behavor/{path}", "permalink": value}
            for value, path in seen.items()
        ]
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--config", type=Path, help="移行確認用の旧config.md")
    source.add_argument(
        "--lessons-dir",
        type=Path,
        help="知見ルート（既定: ~/.local/share/agent-lessons/behavor）",
    )
    parser.add_argument("--repo")
    parser.add_argument(
        "--check-permalinks",
        action="store_true",
        help="全知見のpermalink一意性だけを検査する",
    )
    parser.add_argument("--environment", choices=("local", "staging"))
    parser.add_argument("--query", default="")
    args = parser.parse_args()
    try:
        if args.check_permalinks:
            if args.config or args.repo or args.environment or args.query:
                parser.error(
                    "permalink検査に--config・--repo・--environment・--queryは指定できない"
                )
            result = check_permalinks(args.lessons_dir)
        elif not args.repo:
            parser.error("一覧には--repoが必要")
        else:
            result = lesson_index(
                args.config,
                args.repo,
                args.environment,
                args.query,
                lessons_dir=args.lessons_dir,
            )
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
