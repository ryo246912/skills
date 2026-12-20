#!/usr/bin/env python3
# ZIP と manifest の検証は、配布先の skill だけで実行できるよう単独スクリプトにする。
"""manifest の会話 ZIP 全パートを検証し、変換用 conversations.json を作る。"""

import argparse
import json
import re
import sys
import tempfile
import uuid
import zipfile
import zlib
from pathlib import Path
from urllib.parse import urlsplit

from convert import publish, cleanup


def conversation_files(manifest):
    if not isinstance(manifest, dict) or manifest.get("version") != "1.0":
        raise ValueError("unsupported manifest version")
    files = manifest.get("data_files")
    if not isinstance(files, list) or manifest.get("total_files") != len(files):
        raise ValueError("manifest file count mismatch")
    selected = []
    for item in files:
        if not isinstance(item, dict):
            raise ValueError("invalid manifest entry")
        if item.get("category") != "conversations":
            continue
        part = item.get("part")
        if type(part) is not int or part < 0:
            raise ValueError("invalid conversation part")
        if item.get("filename") != f"conversations-{part:03d}.zip":
            raise ValueError("unexpected conversation filename")
        url = urlsplit(item.get("export_url", ""))
        if (url.scheme != "https" or url.netloc != "claude.ai"
                or not url.path.startswith("/export/") or "/download/" not in url.path):
            raise ValueError("unexpected export URL origin or path")
        selected.append(item)
    selected.sort(key=lambda item: item["part"])
    if not selected or [item["part"] for item in selected] != list(range(len(selected))):
        raise ValueError("conversation parts must be unique and contiguous from zero")
    return selected


def read_parts(files, downloads):
    conversations = []
    seen = set()
    for item in files:
        try:
            read_part(item, downloads, conversations, seen)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile, RuntimeError, EOFError, zlib.error):
            print(f"Failed conversation ZIP: {item['filename']}", file=sys.stderr)
            raise
    return conversations


def read_part(item, downloads, conversations, seen):
    # extractall は使わず、必要な JSON だけを読む。ZIP 内のパスを出力先に使わない。
    with zipfile.ZipFile(downloads / item["filename"]) as archive:
        members = [info for info in archive.infolist()
                   if not info.is_dir() and re.fullmatch(
                       r"conversations(?:-[0-9]+)?\.json", Path(info.filename).name)]
        if not members:
            raise ValueError("conversation JSON missing from a ZIP")
        for member in members:
            with archive.open(member) as stream:
                data = json.load(stream)
            if not isinstance(data, list):
                raise ValueError("conversation JSON must be an array")
            for conversation in data:
                if not isinstance(conversation, dict) or not isinstance(conversation.get("chat_messages"), list):
                    raise ValueError("invalid conversation record")
                sid = str(uuid.UUID(conversation["uuid"]))
                if sid in seen:
                    raise ValueError("duplicate conversation UUID across export parts")
                seen.add(sid)
                conversations.append({**conversation, "uuid": sid})


def prepare(files, downloads, output):
    conversations = read_parts(files, downloads)
    # 全パートを読めた場合だけ公開し、元データも既存の出力も上書きしない。
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent,
                                         prefix=".export-", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(conversations, stream, ensure_ascii=False)
        publish(temporary, output)
    finally:
        if temporary is not None:
            cleanup(temporary)
    return len(conversations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--list", action="store_true", help="必要な ZIP 名だけを表示（URL・本文は表示しない）")
    parser.add_argument("--downloads", type=Path, help="ブラウザで保存した ZIP のディレクトリ")
    parser.add_argument("--output", type=Path, help="新しく作る conversations.json（既存なら拒否）")
    args = parser.parse_args()
    if sys.version_info < (3, 9):
        parser.error("Python 3.9 or later is required")
    if not args.list and (args.downloads is None or args.output is None):
        parser.error("--downloads and --output are required unless --list is used")
    try:
        with args.manifest.expanduser().open(encoding="utf-8") as stream:
            files = conversation_files(json.load(stream))
        if args.list:
            for item in files:
                print(item["filename"])
            return 0
        output = args.output.expanduser().absolute()
        if output.exists():
            raise ValueError("output already exists; choose a new path")
        count = prepare(files, args.downloads.expanduser(), output)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile, RuntimeError, EOFError, zlib.error):
        # 例外に会話本文や期限付き URL が含まれ得るため、そのまま出力しない。
        print("Export preparation failed: check manifest, all conversation ZIPs and a new output path.", file=sys.stderr)
        return 1
    print(f"parts={len(files)} conversations={count} output={output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
